#!/usr/bin/env python3
"""The on-screen keyboard stays away while a physical keyboard is connected.

Owner steering 2026-11-24: "when a keyboard is connected I don't want it to appear".
Measured on V3 1187 the same day: KWin ran with VirtualKeyboardMode 2 (any input) and
tabletMode true from the cover switch while a Compx 2.4G USB keyboard was in use, so the
panel appeared on every focused field; the cover switch cannot see a USB keyboard.

Pure checks: device classification from a private sysfs (USB/Bluetooth external, i8042
internal, uinput/unknown virtual), the decision table and the owner's opt-out.
Native journey: the real moos-keyboard-policy against a fake KWin on a PRIVATE bus (its
org.kde.kwin.VirtualKeyboard, InputDeviceManager and TabletModeManager with their real
property and signal names): a USB keyboard hides the panel, removing it restores the
replaced mode, the internal keyboard counts only outside tablet mode, ydotoold never
counts, a Never the person chose is never undone, and the opt-out restores what the
policy changed. A mutant that also counts virtual devices must fail. Nothing here
reaches the owner's KWin, bus or config.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "system_files/usr/libexec/moos-keyboard-policy"
UNIT = ROOT / "system_files/usr/lib/systemd/user/moos-keyboard-policy.service"
loader = importlib.machinery.SourceFileLoader("moos_keyboard_policy", str(SCRIPT))
spec = importlib.util.spec_from_loader("moos_keyboard_policy", loader)
P = importlib.util.module_from_spec(spec)
loader.exec_module(P)


def fake_sysfs(root: Path, devices: dict[str, tuple[int, bool]]) -> Path:
    """class/input/<event>/device -> a device dir with id/bustype; virtual ones under devices/virtual."""
    for name, (bus, virtual) in devices.items():
        target = root / ("devices/virtual/input" if virtual else "devices/pci0000:00/usb1/1-1") / name
        (target / "id").mkdir(parents=True)
        (target / "id/bustype").write_text(f"{bus:04x}\n")
        link = root / "class/input" / name
        link.mkdir(parents=True)
        os.symlink(target, link / "device")
    return root


class Classification(unittest.TestCase):
    def test_bus_and_path_decide_the_kind(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = fake_sysfs(Path(tmp), {"event8": (0x03, False), "event9": (0x05, False),
                                          "event2": (0x11, False), "event22": (0x06, True),
                                          "event30": (0x03, True)})
            self.assertEqual(P.classify("event8", root), "external")
            self.assertEqual(P.classify("event9", root), "external")
            self.assertEqual(P.classify("event2", root), "internal")
            self.assertEqual(P.classify("event22", root), "virtual")
            self.assertEqual(P.classify("event30", root), "virtual", "a uinput USB look-alike is virtual")
            self.assertEqual(P.classify("event99", root), "virtual", "unknown provenance never hides the keyboard")

    def test_which_keyboards_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = fake_sysfs(Path(tmp), {"event8": (0x03, False), "event2": (0x11, False),
                                          "event22": (0x06, True), "event7": (0x18, False)})
            usb = {"sysName": "event8", "alphaNumericKeyboard": True, "enabled": True}
            at = {"sysName": "event2", "alphaNumericKeyboard": True, "enabled": True}
            ydotool = {"sysName": "event22", "alphaNumericKeyboard": True, "enabled": True}
            touchpad = {"sysName": "event7", "alphaNumericKeyboard": False, "enabled": True}
            self.assertTrue(P.physical_keyboard([usb], tablet_mode=True, root=root))
            self.assertFalse(P.physical_keyboard([at], tablet_mode=True, root=root))
            self.assertTrue(P.physical_keyboard([at], tablet_mode=False, root=root))
            self.assertFalse(P.physical_keyboard([ydotool, touchpad], tablet_mode=False, root=root))
            self.assertFalse(P.physical_keyboard([dict(usb, enabled=False)], tablet_mode=True, root=root))


class Decision(unittest.TestCase):
    def test_manual_launch_and_provider_selection_are_separate(self):
        defaults = ROOT / "system_files/etc/xdg/kwinrc"
        self.assertIn("[Wayland]\nInputMethod[$e]=/usr/share/applications/org.kde.plasma.keyboard.desktop",
                      defaults.read_text())
        self.assertEqual(P.decide(0, True, {}, tablet_touch=True), (None, {}))
        self.assertEqual(P.decide(0, False, {"managed": True, "restore": 1}, tablet_touch=True)[0], 1)
        self.assertEqual(P.decide(0, False, {}, tablet_touch=True), (None, {}))
        self.assertEqual(P.decide(1, True, {}, tablet_touch=True)[0], 0)
        self.assertNotIn("VirtualKeyboardMode", (ROOT / "system_files/usr/bin/moos-apply-theme").read_text())
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            for name in ("notify-send", "busctl", "moos-open"):
                tool = root / name
                tool.write_text("""#!/bin/sh
echo "$0 $*" >> "$CALLS"
case "$*" in
    *available) echo "b $AVAILABLE" ;;
    *visible) echo "b $VISIBLE" ;;
    *) echo "b true" ;;
esac
""")
                tool.chmod(0o755)
            log = root / "calls"
            env = dict(PATH=f"{root}:/usr/bin:/bin", CALLS=str(log), HOME=raw,
                       AVAILABLE="false", VISIBLE="true")
            command = [str(ROOT / "system_files/usr/bin/moos-touch-keyboard")]
            subprocess.run(command, env=env, check=True, capture_output=True)
            self.assertIn("moos-open moos://settings/virtual-keyboard", log.read_text())
            self.assertNotIn("forceActivate", log.read_text())
            env["AVAILABLE"] = "true"
            log.write_text("")
            subprocess.run(command, env=env, check=True, capture_output=True)
            self.assertEqual(log.read_text().count("forceActivate"), 1)
            self.assertNotIn("set-property", log.read_text())
            self.assertEqual(subprocess.run(command + ["--unknown"], env=env).returncode, 2)
            env["VISIBLE"] = "false"
            self.assertNotEqual(subprocess.run(command, env=env, capture_output=True).returncode, 0)
            self.assertIn("notify-send", log.read_text())
            self.assertIn("--hint=string:desktop-entry:systemsettings", log.read_text())

    def test_table(self):
        self.assertEqual(P.decide(1, True, {}), (0, {"managed": True, "restore": 1}))
        self.assertEqual(P.decide(2, True, {}), (0, {"managed": True, "restore": 2}))
        self.assertEqual(P.decide(0, True, {}), (None, {}), "a person's own Never is left alone")
        self.assertEqual(P.decide(0, False, {"managed": True, "restore": 2}), (2, {"managed": False}))
        self.assertEqual(P.decide(0, False, {"managed": True, "restore": 7}), (1, {"managed": False}))
        self.assertEqual(P.decide(0, False, {}), (None, {}), "a Never the policy did not set stays")
        self.assertEqual(P.decide(1, False, {"managed": True, "restore": 1}), (None, {"managed": False}),
                         "the person changed the mode meanwhile: theirs wins")

    def test_desktop_touch_bar_table(self):
        # With the desktop Touch Bar on, a keyboard lets the panel appear as the bar alone.
        self.assertEqual(P.decide(1, True, {}, True), (2, {"managed": True, "restore": 1, "set": 2}))
        self.assertEqual(P.decide(0, True, {"managed": True, "restore": 1}, True),
                         (2, {"managed": True, "restore": 1, "set": 2}), "an older release's 0 becomes the bar")
        self.assertEqual(P.decide(0, True, {}, True), (None, {}), "a person's own Never still wins")
        self.assertEqual(P.decide(2, True, {}, True), (None, {}), "a person's own 2 is theirs, not managed")
        self.assertEqual(P.decide(2, False, {"managed": True, "restore": 1, "set": 2}, True), (1, {"managed": False}))
        self.assertEqual(P.decide(2, True, {"managed": True, "restore": 1, "set": 2}, False),
                         (0, {"managed": True, "restore": 1}), "turning the bar off hides the panel again")
        self.assertEqual(P.decide(1, True, {"managed": True, "restore": 1, "set": 2}, True), (None, {"managed": False}),
                         "a mode the person picked while the policy held one is left to them")
        # KWin's overlay option: written only when wanted, removed only when this policy wrote it.
        self.assertEqual(P.overlay_plan(True, "", {}), ("true", {"overlay": True}))
        self.assertEqual(P.overlay_plan(True, "true", {}), (None, {}))
        self.assertEqual(P.overlay_plan(False, "true", {"overlay": True, "managed": True}), ("", {"managed": True}))
        self.assertEqual(P.overlay_plan(False, "true", {}), (None, {}), "a person's own overlay stays")
        self.assertEqual(P.overlay_plan(True, "false", {}), (None, {}), "a person's own explicit false stays")
        # The active program: an id, never a title or anything else.
        self.assertEqual(P.active_app("org.kde.konsole"), "org.kde.konsole")
        for bad in ("Mail — inbox", "a/b", "", "x" * 129, "kate\n"):
            self.assertEqual(P.active_app(bad), "", bad)

    def test_owner_opt_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp)
            self.assertTrue(P.enabled_by_owner(config))
            (config / "moos-keyboardrc").write_text("[Policy]\nHideWithPhysicalKeyboard=false\n")
            self.assertFalse(P.enabled_by_owner(config))

    def test_the_unit_is_a_graphical_user_service_outside_the_greeter(self):
        unit = UNIT.read_text()
        for needle in ("ConditionUser=!@system", "ExecStart=/usr/libexec/moos-keyboard-policy",
                       "WantedBy=graphical-session.target", "PartOf=graphical-session.target"):
            self.assertIn(needle, unit)
        for path in ("build_files/build.sh", "build_files/build-arm.sh"):
            self.assertIn("moos-keyboard-policy.service", (ROOT / path).read_text())
        self.assertTrue(os.access(SCRIPT, os.X_OK))


FAKE_KWIN = r'''
import sys
import warnings
warnings.simplefilter("ignore", DeprecationWarning)
from gi.repository import Gio, GLib
XML = """<node>
<interface name="org.freedesktop.DBus.Properties"><method name="Get"><arg type="s" direction="in"/>
 <arg type="s" direction="in"/><arg type="v" direction="out"/></method></interface>
<interface name="org.kde.kwin.VirtualKeyboard"><property name="mode" type="i" access="readwrite"/><property name="visible" type="b" access="read"/><property name="active" type="b" access="readwrite"/></interface>
<interface name="org.kde.KWin.InputDeviceManager"><property name="devicesSysNames" type="as" access="read"/>
 <signal name="deviceAdded"><arg type="s"/></signal><signal name="deviceRemoved"><arg type="s"/></signal></interface>
<interface name="org.kde.KWin.InputDevice"><property name="sysName" type="s" access="read"/>
 <property name="touch" type="b" access="read"/><property name="alphaNumericKeyboard" type="b" access="read"/><property name="enabled" type="b" access="read"/></interface>
<interface name="org.kde.KWin.TabletModeManager"><property name="tabletMode" type="b" access="read"/>
 <signal name="tabletModeChanged"><arg type="b"/></signal></interface>
<interface name="org.kde.KWin"><method name="reconfigure"/></interface>
<interface name="org.kde.kwin.Scripting"><method name="isScriptLoaded"><arg type="s" direction="in"/><arg type="b" direction="out"/></method>
 <method name="unloadScript"><arg type="s" direction="in"/><arg type="b" direction="out"/></method><method name="start"/></interface>
<interface name="org.freedesktop.ScreenSaver"><method name="GetActive"><arg type="b" direction="out"/></method>
 <signal name="ActiveChanged"><arg type="b"/></signal></interface>
<interface name="org.moos.Test"><method name="Add"><arg type="s" direction="in"/><arg type="b" direction="in"/></method>
 <method name="Remove"><arg type="s" direction="in"/></method><method name="Tablet"><arg type="b" direction="in"/></method>
 <method name="SetMode"><arg type="i" direction="in"/></method><method name="Mode"><arg type="i" direction="out"/></method>
 <method name="Lock"><arg type="b" direction="in"/></method></interface>
</node>"""
node = Gio.DBusNodeInfo.new_for_xml(XML)
iface = {i.name: i for i in node.interfaces}
state = {"mode": int(sys.argv[1]), "tablet": sys.argv[2] == "1", "devices": {}, "locked": False}
open(sys.argv[3], "a").close()
bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
registrations = {}

def get_property(conn, sender, path, interface, name):
    if interface == "org.kde.kwin.VirtualKeyboard": return GLib.Variant("i", state["mode"]) if name == "mode" else GLib.Variant("b", state.get("active", True))
    if interface == "org.kde.KWin.InputDeviceManager": return GLib.Variant("as", list(state["devices"]))
    if interface == "org.kde.KWin.TabletModeManager": return GLib.Variant("b", state["tablet"])
    sys_name = path.rsplit("/", 1)[1]
    alnum = state["devices"][sys_name]
    return {"touch": GLib.Variant("b", sys_name in ("event4", "event22")),
            "sysName": GLib.Variant("s", sys_name), "alphaNumericKeyboard": GLib.Variant("b", alnum),
            "enabled": GLib.Variant("b", True)}[name]

def set_property(conn, sender, path, interface, name, value):
    state[name] = value.unpack()
    print("MODE", state["mode"], flush=True)
    return True

def register(path, name):
    registrations[path] = bus.register_object(path, iface[name], method_call, get_property, set_property)

def method_call(conn, sender, path, interface, method, params, invocation):
    args = params.unpack()
    if path == "/org/kde/KWin/InputDevice" and method == "Get":
        invocation.return_dbus_error("org.freedesktop.DBus.Error.UnknownObject", "No such object path")
        return
    if method in ("isScriptLoaded", "unloadScript"):
        with open(sys.argv[3], "a") as log:
            log.write(f"{method} {args[0]}\n")
        invocation.return_value(GLib.Variant("(b)", (True,))); return
    if method == "start":
        with open(sys.argv[3], "a") as log:
            log.write("start\n")
        invocation.return_value(None); return
    if method == "GetActive":
        invocation.return_value(GLib.Variant("(b)", (state["locked"],))); return
    if method == "Lock":
        state["locked"] = args[0]
        bus.emit_signal(None, "/ScreenSaver", "org.freedesktop.ScreenSaver", "ActiveChanged",
                        GLib.Variant("(b)", (args[0],)))
    elif method == "reconfigure":
        print("RECONFIGURE", flush=True)
        with open(sys.argv[3], "a") as log:
            log.write("reconfigure\n")
    elif method == "Add":
        state["devices"][args[0]] = args[1]
        register(f"/org/kde/KWin/InputDevice/{args[0]}", "org.kde.KWin.InputDevice")
        bus.emit_signal(None, "/org/kde/KWin/InputDevice", "org.kde.KWin.InputDeviceManager", "deviceAdded",
                        GLib.Variant("(s)", (args[0],)))
    elif method == "Remove":
        state["devices"].pop(args[0], None)
        bus.unregister_object(registrations.pop(f"/org/kde/KWin/InputDevice/{args[0]}"))
        bus.emit_signal(None, "/org/kde/KWin/InputDevice", "org.kde.KWin.InputDeviceManager", "deviceRemoved",
                        GLib.Variant("(s)", (args[0],)))
    elif method == "Tablet":
        state["tablet"] = args[0]
        bus.emit_signal(None, "/org/kde/KWin", "org.kde.KWin.TabletModeManager", "tabletModeChanged",
                        GLib.Variant("(b)", (args[0],)))
    elif method == "SetMode":
        state["mode"] = args[0]
    elif method == "Mode":
        invocation.return_value(GLib.Variant("(i)", (state["mode"],))); return
    invocation.return_value(None)

register("/VirtualKeyboard", "org.kde.kwin.VirtualKeyboard")
register("/org/kde/KWin/InputDevice", "org.kde.KWin.InputDeviceManager"
         if sys.argv[4] == "libinput" else "org.freedesktop.DBus.Properties")
register("/org/kde/KWin", "org.kde.KWin.TabletModeManager")
register("/test", "org.moos.Test")
register("/KWin", "org.kde.KWin")
register("/ScreenSaver", "org.freedesktop.ScreenSaver")
register("/Scripting", "org.kde.kwin.Scripting")
Gio.bus_own_name_on_connection(bus, "org.freedesktop.ScreenSaver", Gio.BusNameOwnerFlags.NONE, None, None)
Gio.bus_own_name_on_connection(bus, "org.kde.KWin", Gio.BusNameOwnerFlags.NONE, None, None)
print("FAKE_KWIN_READY", flush=True)
GLib.MainLoop().run()
'''


def native_available() -> str | None:
    if not shutil.which("dbus-daemon"):
        return "dbus-daemon is not installed"
    if importlib.util.find_spec("gi") is None:
        return "PyGObject is not installed"
    return None


class NativeJourney(unittest.TestCase):
    def setUp(self):
        reason = native_available()
        if reason:
            if os.environ.get("MOOS_REQUIRE_NATIVE_KEYBOARD_POLICY") == "1":
                self.fail(f"native keyboard-policy journey required but {reason}")
            self.skipTest(reason)
        self.tmp = Path(tempfile.mkdtemp(prefix="moos-kbpolicy-"))
        self.processes = []
        for name in ("home", "config", "state", "run"):
            (self.tmp / name).mkdir(mode=0o700)
        self.sysfs = fake_sysfs(self.tmp / "sys", {"event4": (0x18, False), "event8": (0x03, False), "event2": (0x11, False),
                                                   "event22": (0x06, True)})
        conf = self.tmp / "bus.conf"
        conf.write_text(f'<busconfig><type>session</type><listen>unix:path={self.tmp}/run/bus</listen>'
                        '<auth>EXTERNAL</auth><policy context="default"><allow send_destination="*"/>'
                        '<allow receive_sender="*"/><allow own="*"/></policy></busconfig>')
        self.env = {k: v for k, v in os.environ.items() if k in ("PATH", "LANG")}
        self.env.update(HOME=str(self.tmp / "home"), XDG_CONFIG_HOME=str(self.tmp / "config"),
                        XDG_STATE_HOME=str(self.tmp / "state"), XDG_RUNTIME_DIR=str(self.tmp / "run"),
                        DBUS_SESSION_BUS_ADDRESS=f"unix:path={self.tmp}/run/bus",
                        DBUS_SYSTEM_BUS_ADDRESS=f"unix:path={self.tmp}/no-system-bus",
                        MOOS_KEYBOARD_POLICY_SYSFS=str(self.sysfs))
        stubs = self.tmp / "bin"
        stubs.mkdir()
        (stubs / "kreadconfig6").write_text(
            '#!/bin/sh\necho "kreadconfig6 $*" >> "$STUB_LOG"\n[ -f "$STUB_OVERLAY" ] && cat "$STUB_OVERLAY"\nexit 0\n')
        (stubs / "kwriteconfig6").write_text(
            '#!/bin/sh\necho "kwriteconfig6 $*" >> "$STUB_LOG"\n'
            '[ -e "$STUB_KWRITE_FAILS" ] && exit 1\n'
            # Expose the gap between changing KWin's option and committing the policy record.
            'case "$*" in *--delete*) rm -f "$STUB_OVERLAY"; sleep 0.25;; *) for last in "$@"; do :; done; echo "$last" > "$STUB_OVERLAY";; esac\n')
        for stub in stubs.iterdir():
            stub.chmod(0o755)
        self.env.update(PATH=f"{stubs}:{self.env.get('PATH', '/usr/bin:/bin')}",
                        STUB_LOG=str(self.tmp / "kconfig.log"), STUB_OVERLAY=str(self.tmp / "overlay"),
                        STUB_KWRITE_FAILS=str(self.tmp / "kwrite-fails"))
        self.start(["dbus-daemon", "--nofork", f"--config-file={conf}"])
        for _ in range(50):
            if (self.tmp / "run/bus").is_socket():
                break
            time.sleep(0.1)

    def tearDown(self):
        for process in reversed(self.processes):
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def start(self, argv, **kwargs):
        process = subprocess.Popen(argv, env=self.env, stdin=subprocess.DEVNULL, text=True, **kwargs)
        self.processes.append(process)
        return process

    def fake(self, mode=1, tablet=True, backend="libinput"):
        (self.tmp / "fake.py").write_text(FAKE_KWIN)
        process = self.start([sys.executable, "-s", "-B", str(self.tmp / "fake.py"), str(mode), "1" if tablet else "0",
                              str(self.tmp / "kwin-calls.log"), backend],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        seen = []
        for line in process.stdout:
            seen.append(line)
            if "FAKE_KWIN_READY" in line:
                return
        self.fail("fake KWin did not start: " + "".join(seen))

    def call(self, method, *args):
        signature = {"Add": "sb", "Remove": "s", "Tablet": "b", "SetMode": "i", "Mode": "", "Lock": "b"}[method]
        argv = ["gdbus", "call", "--session", "--dest", "org.kde.KWin", "--object-path", "/test",
                "--method", f"org.moos.Test.{method}", *[("true" if a else "false") if isinstance(a, bool) else str(a) for a in args]]
        out = subprocess.run(argv, env=self.env, capture_output=True, text=True, timeout=10)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout

    def mode(self) -> int:
        return int(self.call("Mode").strip().strip("(),"))

    def wait_mode(self, expected, timeout=6.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.mode() == expected:
                return
            time.sleep(0.1)
        self.fail(f"mode stayed {self.mode()}, expected {expected}")

    def policy(self, script=SCRIPT):
        return self.start([sys.executable, "-s", "-B", str(script)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def no_desktop_bar(self):
        (self.tmp / "config/moos-keyboardrc").write_text("[TouchBar]\ndesktopBar=false\n")

    def test_authenticated_remote_pause_disconnect_and_reconnect(self):
        self.no_desktop_bar()
        self.fake(mode=2, tablet=True)
        self.policy()
        self.remote_cycle()

    def test_virtual_backend_remote_releases_the_visible_panel_and_restores_mode_on_pause(self):
        self.no_desktop_bar()
        self.fake(mode=1, tablet=False, backend="virtual")
        self.policy()
        self.remote_cycle(restore=1)

    def remote_cycle(self, restore=2):
        time.sleep(0.4)
        directory = self.tmp / "run/mo-remote"
        directory.mkdir(mode=0o700)
        active = directory / "presence-active-1"
        paused = directory / "presence-paused-1"
        active.write_text("1\n")
        self.wait_mode(0)
        visible = subprocess.check_output(["gdbus", "call", "--session", "--dest", "org.kde.KWin",
            "--object-path", "/VirtualKeyboard", "--method", "org.freedesktop.DBus.Properties.Get",
            "org.kde.kwin.VirtualKeyboard", "visible"], env=self.env, text=True)
        self.assertEqual(visible.strip(), "(<false>,)")
        active.rename(paused)
        self.wait_mode(restore)
        paused.rename(active)
        self.wait_mode(0)
        active.unlink()
        self.wait_mode(restore)

    def test_a_connected_keyboard_hides_the_panel_and_its_removal_restores_it(self):
        if not shutil.which("gdbus"):
            self.skipTest("gdbus is not installed")
        self.fake(mode=2, tablet=True)
        self.call("Add", "event22", True)       # ydotoold: virtual, never counts
        self.policy()
        time.sleep(1.0)
        self.assertEqual(self.mode(), 2, "a virtual keyboard must not hide the panel")
        self.call("Add", "event8", True)        # the Compx USB receiver
        self.wait_mode(0)
        def presence():
            return subprocess.check_output([
                "gdbus", "call", "--session", "--dest", "org.moos.KeyboardPolicy", "--object-path", "/KeyboardPolicy",
                "--method", "org.freedesktop.DBus.Properties.Get", "org.moos.KeyboardPolicy", "PhysicalKeyboard"
            ], env=self.env, text=True).strip()
        self.assertEqual(presence(), "(<true>,)")
        visible = subprocess.check_output(["gdbus", "call", "--session", "--dest", "org.kde.KWin",
            "--object-path", "/VirtualKeyboard", "--method", "org.freedesktop.DBus.Properties.Get",
            "org.kde.kwin.VirtualKeyboard", "visible"], env=self.env, text=True)
        self.assertEqual(visible.strip(), "(<false>,)", "the already open panel closes too")
        state = json.loads((self.tmp / "state/moos/keyboard-policy.json").read_text())
        self.assertEqual(state, {"managed": True, "restore": 2})
        self.call("Remove", "event8")
        self.wait_mode(2)
        self.assertEqual(presence(), "(<false>,)")
        # The internal keyboard counts only with the cover on (tablet mode off).
        self.call("Add", "event2", True)
        time.sleep(1.0)
        self.assertEqual(self.mode(), 2, "the internal keyboard in tablet mode does not count")
        self.call("Tablet", False)
        self.wait_mode(0)
        self.call("Tablet", True)
        self.wait_mode(2)

    def test_direct_touch_keyboard_priority_and_remote_pointer(self):
        self.no_desktop_bar()
        self.fake(mode=2, tablet=True)
        self.call("Add", "event4", False)       # local I2C touchscreen
        self.call("Add", "event2", True)        # built-in keyboard, cover off
        self.policy()
        self.wait_mode(1)
        self.call("Add", "event8", True)        # receiver trumps tablet posture
        self.wait_mode(0)
        directory = self.tmp / "run/mo-remote"
        directory.mkdir(mode=0o700, exist_ok=True)
        active = directory / "presence-active-1"
        active.write_text("1\n")
        self.call("Remove", "event8")
        self.wait_mode(1)                       # touch, never remote pointer focus
        self.call("Tablet", False)
        self.wait_mode(0)
        self.call("Tablet", True)
        self.wait_mode(1)
        self.call("Add", "event22", False)      # virtual touch cannot replace local
        self.call("Remove", "event4")
        self.wait_mode(0)
        active.unlink()
        self.wait_mode(2)                       # no local touchscreen, restore preference

    def test_a_never_the_person_chose_is_kept_and_the_opt_out_restores(self):
        if not shutil.which("gdbus"):
            self.skipTest("gdbus is not installed")
        self.no_desktop_bar()
        self.fake(mode=0, tablet=True)          # the person chose Never in System Settings
        self.policy()
        self.call("Add", "event8", True)
        self.call("Remove", "event8")
        time.sleep(1.2)
        self.assertEqual(self.mode(), 0, "a Never the policy did not set is never undone")
        self.call("SetMode", 1)
        self.call("Add", "event8", True)
        self.wait_mode(0)
        (self.tmp / "config/moos-keyboardrc").write_text("[Policy]\nHideWithPhysicalKeyboard=false\n"
                                                         "[TouchBar]\ndesktopBar=false\n")
        self.call("Tablet", True)               # any event re-reads the opt-out
        self.wait_mode(1)

    def test_a_policy_that_counts_virtual_devices_is_refused(self):
        if not shutil.which("gdbus"):
            self.skipTest("gdbus is not installed")
        mutant = self.tmp / "mutant"
        text = SCRIPT.read_text()
        old = 'if kind == "external" or (kind == "internal" and not tablet_mode):'
        self.assertEqual(text.count(old), 1)
        mutant.write_text(text.replace(old, 'if kind in ("external", "virtual") or (kind == "internal" and not tablet_mode):'))
        self.no_desktop_bar()
        self.fake(mode=1, tablet=True)
        self.call("Add", "event22", True)
        self.policy(mutant)
        time.sleep(1.2)
        self.assertEqual(self.mode(), 0, "control: the mutant hides the panel for ydotoold")


    def test_a_keyboard_brings_the_desktop_touch_bar_and_its_removal_restores_everything(self):
        if not shutil.which("gdbus"):
            self.skipTest("gdbus is not installed")
        (self.tmp / "config/moos-keyboardrc").write_text("[TouchBar]\ndesktopBar=true\n")
        self.fake(mode=1, tablet=True)
        self.policy()
        time.sleep(0.6)
        self.assertFalse((self.tmp / "overlay").exists(), "no keyboard: KWin's overlay option untouched")
        self.call("Add", "event8", True)
        self.wait_mode(2)

        def wait_overlay(expected):
            # Mode changes are published first. The overlay and its ownership
            # record only agree once the KConfig and reconfigure calls return.
            path = self.tmp / "state/moos/keyboard-policy.json"
            overlay = self.tmp / "overlay"
            deadline = time.monotonic() + 5
            while True:
                state = json.loads(path.read_text()) if path.exists() else None
                value = overlay.read_text().strip() if overlay.exists() else None
                wanted = "true" if expected.get("overlay") else None
                if (state, value) == (expected, wanted) or time.monotonic() >= deadline:
                    break
                time.sleep(0.05)
            self.assertEqual(value, wanted)
            self.assertEqual(state, expected)

        attached = {"managed": True, "restore": 1, "set": 2, "overlay": True}
        wait_overlay(attached)
        self.assertIn("kwriteconfig6 --file kwinrc --group Wayland --key OverlayVirtualKeyboardOnWindows --type bool true",
                      (self.tmp / "kconfig.log").read_text())
        calls = (self.tmp / "kwin-calls.log").read_text()
        self.assertIn("reconfigure", calls, "KWin re-reads its options")
        self.assertIn("unloadScript moos-touchbar-context\nstart\n", calls,
                      "a new policy reloads the context script so the focused program is sent again")
        # The focused program reaches the bar as an id only.
        def app(*args):
            argv = ["gdbus", "call", "--session", "--dest", "org.moos.KeyboardPolicy", "--object-path",
                    "/KeyboardPolicy", "--method", *args]
            return subprocess.check_output(argv, env=self.env, text=True).strip()
        app("org.moos.KeyboardPolicy.SetActiveApp", "org.kde.konsole")
        self.assertEqual(app("org.freedesktop.DBus.Properties.Get", "org.moos.KeyboardPolicy", "ActiveApp"),
                         "(<'org.kde.konsole'>,)")
        app("org.moos.KeyboardPolicy.SetActiveApp", "Inbox — 3 unread")
        self.assertEqual(app("org.freedesktop.DBus.Properties.Get", "org.moos.KeyboardPolicy", "ActiveApp"), "(<''>,)",
                         "a window title is never carried")
        # A locked screen shows nothing on a computer with a keyboard; unlocking brings the
        # bar back, and KWin's overlay option stays through the lock.
        self.call("Lock", True)
        self.wait_mode(0)
        self.assertEqual((self.tmp / "overlay").read_text().strip(), "true")
        self.call("Lock", False)
        self.wait_mode(2)
        # Turning the desktop bar off keeps the panel away again, as before the Touch Bar.
        (self.tmp / "config/moos-keyboardrc").write_text("[TouchBar]\ndesktopBar=false\n")
        self.wait_mode(0)
        wait_overlay({"managed": True, "restore": 1})
        (self.tmp / "config/moos-keyboardrc").write_text("[TouchBar]\ndesktopBar=true\n")
        self.wait_mode(2)
        wait_overlay(attached)
        self.call("Remove", "event8")
        self.wait_mode(1)
        wait_overlay({"managed": False})

    def test_a_failed_overlay_write_never_loses_the_mode_record(self):
        if not shutil.which("gdbus"):
            self.skipTest("gdbus is not installed")
        (self.tmp / "kwrite-fails").touch()
        (self.tmp / "config/moos-keyboardrc").write_text("[TouchBar]\ndesktopBar=true\n")
        self.fake(mode=1, tablet=True)
        self.policy()
        time.sleep(0.6)
        self.call("Add", "event8", True)
        self.wait_mode(2)
        deadline = time.monotonic() + 5
        state = {}
        while time.monotonic() < deadline:
            path = self.tmp / "state/moos/keyboard-policy.json"
            state = json.loads(path.read_text()) if path.exists() else {}
            if state.get("set") == 2:
                break
            time.sleep(0.1)
        self.assertEqual(state, {"managed": True, "restore": 1, "set": 2}, "the mode record survives the overlay failure")
        self.call("Remove", "event8")
        self.wait_mode(1)

    def test_the_presence_object_answers_without_a_deprecated_registration(self):
        """GLib 2.84 deprecated the closure registration PyGObject names register_object, and
        every session start printed that warning into the owner's journal. The object must
        answer through register_object_with_closures2 with no warning. A planted copy with the
        old call first proves this runtime prints the warning at all; without it the clean
        stderr would prove nothing."""
        if not shutil.which("gdbus"):
            self.skipTest("gdbus is not installed")
        self.no_desktop_bar()
        self.fake(mode=1, tablet=True)
        fixed = "register = getattr(self.bus, \"register_object_with_closures2\", None) or self.bus.register_object\n"
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertEqual(source.count(fixed), 1, "the registration line this test plants against has changed")
        mutant = self.tmp / "old-registration"
        mutant.write_text(source.replace(fixed, "register = self.bus.register_object\n"), encoding="utf-8")

        def answer(script, name):
            log = self.tmp / f"{name}.stderr"
            with log.open("w", encoding="utf-8") as stderr:
                process = self.start([sys.executable, "-s", "-B", str(script)],
                                     stdout=subprocess.DEVNULL, stderr=stderr)
            argv = ["gdbus", "call", "--session", "--dest", "org.moos.KeyboardPolicy", "--object-path",
                    "/KeyboardPolicy", "--method"]
            deadline, got = time.monotonic() + 10, None
            while time.monotonic() < deadline and got is None:
                out = subprocess.run(argv + ["org.freedesktop.DBus.Properties.Get", "org.moos.KeyboardPolicy",
                                             "PhysicalKeyboard"], env=self.env, capture_output=True, text=True,
                                     timeout=10)
                got = out.stdout.strip() if out.returncode == 0 else None
                if got is None:
                    time.sleep(0.1)
            self.assertEqual(got, "(<false>,)", f"{name}: the presence object never answered")
            subprocess.run(argv + ["org.moos.KeyboardPolicy.SetActiveApp", "org.kde.dolphin"], env=self.env,
                           check=True, capture_output=True, timeout=10)
            out = subprocess.run(argv + ["org.freedesktop.DBus.Properties.Get", "org.moos.KeyboardPolicy",
                                         "ActiveApp"], env=self.env, capture_output=True, text=True, timeout=10)
            self.assertEqual(out.stdout.strip(), "(<'org.kde.dolphin'>,)", f"{name}: the method closure")
            process.terminate()
            process.wait(timeout=5)
            return log.read_text(encoding="utf-8")

        warning = "register_object is deprecated"
        if warning not in answer(mutant, "old"):
            self.skipTest("this PyGObject/GLib does not deprecate register_object")
        self.assertNotIn(warning, answer(SCRIPT, "fixed"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
