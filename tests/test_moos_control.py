#!/usr/bin/env python3
"""Gate: everyday control — moos-control, its moos:// routes and Mo AI's buttons.

WHY THIS EXISTS
Mo AI could repair, update and install, but could not do what people ask an
assistant for every day: turn the volume down, dim the screen, night light on,
take a screenshot. `moos-control` adds those as fixed, reversible, user-level
actions. Three promises are gated here:

1. Every action runs ONE fixed argv, and any other input — out of range, extra
   words, shell syntax — is refused before a single command runs.
2. moos-open accepts only the exact route shapes, and Wi-Fi OFF (which cuts the
   internet, Mo AI and remote control) never runs without the user's Yes — with
   no dialog tool it fails closed.
3. Mo AI shows control commands as buttons and never runs model text by itself.

Measured live on the daily driver, 2026-09-12: `moos-control volume 40` read back
0.40, `moos://control/volume/35` read back 0.35, `moos://control/volume/35;reboot`
exited 2 with the volume unchanged, and `brightness 95` set the Philips monitor
to 9500/10000 over Plasma's ScreenBrightness service.
"""
import json
import importlib.util
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTROL = ROOT / "system_files/usr/bin/moos-control"
OPEN = ROOT / "system_files/usr/bin/moos-open"
MOAI = ROOT / "system_files/usr/share/moos/apps/moai/main.qml"

# One write per call: detached actions (a theme, an app) record while the next
# command records, and three separate appends interleaved into "moos-themelogger".
RECORDER = r'''#!/bin/sh
line="${0##*/}"
for arg in "$@"; do line="$line$(printf '\t%s' "$arg")"; done
printf '%s\n' "$line" >> "$STUB_LOG"
'''

# The desktop's own services, isolated: every D-Bus answer comes from this stub, and the two
# states a verb changes (do not disturb, the power profile) live in files under the stub root,
# so a test proves the READ-BACK as well as the call. Nothing here reaches a real bus.
STUBS = {
    "wpctl": '''case "$1 $2" in
  "get-volume @DEFAULT_AUDIO_SOURCE@") echo "Volume: 1.00 [MUTED]";;
  get-volume*) echo "Volume: 0.40";;
esac
''',
    "busctl": '''case "$*" in
  *" emit "*) if [ "${STUB_EMIT_FAILS:-0}" = 1 ]; then
                echo "Failed to connect to user scope bus via local transport: No such file or directory" >&2
                exit 1; fi;;
  *DisplaysDBusNames*) echo '{"type":"as","data":["display0"]}';;
  *MaxBrightness*) echo '{"type":"i","data":10000}';;
  *SetBrightness*) previous=; last=; for arg in "$@"; do previous="$last"; last="$arg"; done
                    printf '%s\n' "$previous" > "$STUB_ROOT/brightness";;
  *get-property*Brightness*) value=5000
                            if [ -f "$STUB_ROOT/brightness" ]; then read -r value < "$STUB_ROOT/brightness"; fi
                            echo "{\\"type\\":\\"i\\",\\"data\\":$value}";;
  *GetAll*NightLight*)
    if [ -n "${STUB_NIGHT_REPLY:-}" ]; then printf '%s\\n' "$STUB_NIGHT_REPLY"; exit 0; fi
    on=1; mode=1; read -r on < "$STUB_ROOT/nightlight" 2>/dev/null
    read -r mode < "$STUB_ROOT/nightlight-mode" 2>/dev/null
    if [ "$on" = 1 ]; then enabled=true; else enabled=false; fi
    running="$enabled"; [ "${STUB_NIGHT_INHIBITED:-0}" = 1 ] && running=false
    printf '{"type":"a{sv}","data":[{"enabled":{"type":"b","data":%s},"running":{"type":"b","data":%s},"available":{"type":"b","data":true},"mode":{"type":"u","data":%s}}]}\\n' "$enabled" "$running" "$mode";;
  *NightLight*running*) echo '{"type":"b","data":true}';;
  *NightLight*enabled*) on=0; read -r on < "$STUB_ROOT/nightlight" 2>/dev/null
                        if [ "$on" = 1 ]; then echo '{"type":"b","data":true}'; else echo '{"type":"b","data":false}'; fi;;
  *NameHasOwner*org.bluez*) echo '{"type":"b","data":[true]}';;
  *"/component/kwin"*shortcutNames*) echo '{"type":"as","data":[["Overview","Grid View","Show Desktop","MoOS Arrange: halves","MoOS Arrange: thirds","MoOS Arrange: quarters","MoOS Arrange: main","MoOS Arrange: centre"]]}';;
  *"/component/plasmashell"*shortcutNames*) echo '{"type":"as","data":[["activate application launcher","toggle do not disturb"]]}';;
  *"toggle do not disturb"*) dnd=0; read -r dnd < "$STUB_ROOT/dnd" 2>/dev/null
                              if [ "$dnd" = 1 ]; then echo 0 > "$STUB_ROOT/dnd"; else echo 1 > "$STUB_ROOT/dnd"; fi;;
  *Notifications*Inhibited*) dnd=0; read -r dnd < "$STUB_ROOT/dnd" 2>/dev/null
                             if [ "$dnd" = 1 ]; then echo '{"type":"b","data":true}'; else echo '{"type":"b","data":false}'; fi;;
  *getLayoutsList*) echo '{"type":"a(sss)","data":[[["ara","ع","Arabic"],["de","DE","German"]]]}';;
  *getLayout*) echo '{"type":"u","data":[0]}';;
  *profileChoices*) echo '{"type":"as","data":[["power-saver","balanced","performance"]]}';;
  *setProfile*) for last in "$@"; do :; done; echo "$last" > "$STUB_ROOT/profile";;
  *currentProfile*) profile=balanced; read -r profile < "$STUB_ROOT/profile" 2>/dev/null
                    echo "{\\"type\\":\\"s\\",\\"data\\":[\\"$profile\\"]}";;
esac
''',
    # KWin's NightColor file and what KWin itself applied are separate states. KWin applies
    # only a notified change; STUB_KWIN_IGNORES keeps it off whatever the file says.
    "kwriteconfig6": '''case "$*" in
  *NightColor*Mode*) if [ "${STUB_KWIN_MODE_IGNORES:-0}" != 1 ]; then
                       for last in "$@"; do :; done
                       if [ "$last" = Constant ]; then echo 0; else echo 1; fi > "$STUB_ROOT/nightlight-mode"; fi;;
  *NightColor*Active*) for last in "$@"; do :; done; printf '%s\\n' "$last" > "$STUB_ROOT/nightlight-file"
                       case "$*" in *--notify*) if [ "${STUB_KWIN_IGNORES:-0}" != 1 ]; then
                         if [ "$last" = true ]; then echo 1; else echo 0; fi > "$STUB_ROOT/nightlight"; fi;; esac;;
  *) file=; group=; key=; prev=; last=
     for arg in "$@"; do
       case "$prev" in --file) file="$arg";; --group) group="$arg";; --key) key="$arg";; esac
       prev="$arg"; last="$arg"
     done
     if [ -n "$key" ]; then printf '%s\\n' "$last" > "$STUB_ROOT/kcfg-$file-$group-$key"; fi;;
esac
''',
    "kreadconfig6": '''case "$*" in
  *NightColor*Active*) value=false; read -r value < "$STUB_ROOT/nightlight-file" 2>/dev/null; echo "$value";;
  *AutomaticLookAndFeel*) echo false;;
  *LookAndFeelPackage*) echo org.moos.ui2.nova.light;;
  *) file=; group=; key=; prev=
     for arg in "$@"; do
       case "$prev" in --file) file="$arg";; --group) group="$arg";; --key) key="$arg";; esac
       prev="$arg"
     done
     if [ -f "$STUB_ROOT/kcfg-$file-$group-$key" ]; then
       read -r value < "$STUB_ROOT/kcfg-$file-$group-$key"; printf '%s\\n' "$value"; fi;;
esac
''',
    "nmcli": 'case "$*" in "radio wifi") echo enabled;; esac\n',
    "bluetoothctl": 'case "$1" in show) echo "Powered: yes";; esac\n',
    "rfkill": "",
    "spectacle": "",
    "logger": "",
    "moos-theme": "",
    "gtk-launch": "",
    # Mo Store opens what it installed (web apps, Windows programs…) and refuses the rest, with its
    # job document on the last line as the real backend prints it. STUB_RUN_DOC and STUB_RUN_CODE
    # stand in for any other answer.
    "moos-storectl": 'if [ -n "${STUB_RUN_DOC:-}" ]; then\n'
                     '    printf "%s\\n" "$STUB_RUN_DOC"; exit "${STUB_RUN_CODE:-1}"\n'
                     'fi\n'
                     'for id in "$@"; do :; done\n'
                     'case "$1 $id" in\n'
                     '  "run chatgpt") echo \'{"schema":1,"action":"run","state":"success",'
                     '"message_key":"app_opened"}\'; exit 0;;\n'
                     '  run*) echo \'{"schema":1,"action":"run","state":"failed",'
                     '"message_key":"invalid_id"}\'; exit 2;;\n'
                     'esac\n',
    # The apps/run route asks for GPU headroom first; the real one unloads the owner's local model.
    "moos-gpu-headroom": "",
    # No real manager or desktop: execute only this fixture's recording commands.
    "moai-open": '[ "$1" = --app ] && shift\n[ "$1" = --wait ] && shift\n'
                 '[ "${STUB_LAUNCH_REFUSED:-0}" = 0 ] || exit 1\nexec "$@"\n',
    "flatpak": 'case "$1 $2" in "info org.mozilla.firefox") exit 0;; info*) exit 1;; esac\n'
               'case "$1" in run) exit "${STUB_APP_EXIT:-0}";; esac\n',
    # The pages' own hosts, as the settings registry names them. STUB_PAGE_EXIT makes the
    # window die at once, STUB_PAGE_STAYS keeps it open past moos-control's settle window.
    "systemsettings": '[ -n "$STUB_PAGE_STAYS" ] && sleep "$STUB_PAGE_STAYS"\n'
                      'exit "${STUB_PAGE_EXIT:-0}"\n',
    "moos-settings": 'exit "${STUB_PAGE_EXIT:-0}"\n',
    "kinfocenter": 'exit "${STUB_PAGE_EXIT:-0}"\n',
    "notify-send": "",
    "xdg-user-dir": 'echo "$STUB_PICTURES"\n',
    "moos-control": "",
    "moos-open": "",
    "kdialog": 'case "$*" in *warningyesno*) exit "${KDIALOG_ANSWER:-1}";; esac\n',
}


# A display name for the tests that need a desktop session. It names no real display, and no
# test runs a real window: every program that could draw one is a recording stub.
DISPLAY_NAME = "wayland-moos-test"


class StubMachine:
    def __init__(self, omit=()):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.log = self.root / "calls.log"
        self.log.touch()
        self.pictures = self.root / "Pictures"
        for name, body in STUBS.items():
            if name in omit:
                continue
            path = self.bin / name
            path.write_text(RECORDER + body)
            path.chmod(0o755)

    def env(self, **extra):
        return {
            "PATH": str(self.bin),
            "HOME": str(self.root),
            "STUB_LOG": str(self.log),
            "STUB_ROOT": str(self.root),
            "STUB_PICTURES": str(self.pictures),
            "XDG_DATA_HOME": str(self.root / "share"),
            "XDG_DATA_DIRS": str(self.root / "system-share"),
            "LANG": "C.UTF-8",
            **extra,
        }

    def calls(self, settle=0.0):
        deadline = time.monotonic() + settle
        while True:
            lines = [line.split("\t") for line in self.log.read_text().splitlines()]
            if time.monotonic() >= deadline:
                return lines
            time.sleep(0.05)

    def close(self):
        self.dir.cleanup()


class NightLightWriteFailure(unittest.TestCase):
    @unittest.skipUnless(shutil.which("kwriteconfig6") and shutil.which("kreadconfig6"),
                         "Native KConfig tools unavailable")
    def test_native_failed_write_or_notification_never_persists_an_opposite_pulse(self):
        source = CONTROL.read_text()
        seam = ('    run([*write, "--key", "Active", "--type", "bool", "--notify", "true" if wanted else "false"])\n'
                '    night_light_notify()\n')
        self.assertEqual(source.count(seam), 1)
        old = ('    stored = run(["kreadconfig6", "--file", "kwinrc", "--group", "NightColor",\n'
               '                  "--key", "Active", "--default", "false"]).strip() == "true"\n'
               '    if stored == wanted:\n'
               '        run([*write, "--key", "Active", "--type", "bool", "--notify",\n'
               '             "false" if wanted else "true"])\n'
               '    run([*write, "--key", "Active", "--type", "bool", "--notify", "true" if wanted else "false"])\n')
        with tempfile.TemporaryDirectory(prefix="moos-night-write-failure-") as temporary:
            root = Path(temporary)
            config = root / "config"
            config.mkdir()
            env = {**os.environ, "HOME": str(root), "XDG_CONFIG_HOME": str(config),
                   "DBUS_SESSION_BUS_ADDRESS": "unix:path=" + str(root / "absent-private-bus")}
            fixed = runpy.run_path(str(CONTROL), run_name="night_write_failure")
            old_path = root / "old-pulse-control.py"
            old_path.write_text(source.replace(seam, old, 1))
            previous = runpy.run_path(str(old_path), run_name="old_pulse_control")
            for requested in ("on", "off"):
                wanted = requested == "on"
                for version, module, fault in (("old", previous, "write"),
                                               ("fixed", fixed, "write"),
                                               ("fixed", fixed, "emit")):
                    with self.subTest(requested=requested, version=version, fault=fault):
                        personal = ('[NightColor]\nActive=' + str(wanted).lower()
                                    + '\nMode=Constant\nNightTemperature=3900\nDayTemperature=6300\n')
                        (config / "kwinrc").write_text(personal)
                        calls = []

                        def native(argv, **kwargs):
                            calls.append(argv)
                            if argv[0] == "busctl":
                                if fault == "emit" and "emit" in argv:
                                    raise module["Unavailable"]("injected notification failure")
                                return ""
                            if (fault == "write" and argv[0] == "kwriteconfig6"
                                    and "Active" in argv and argv[-1] == str(wanted).lower()):
                                raise module["Unavailable"]("injected desired policy write failure")
                            result = subprocess.run(argv, env=env, text=True, capture_output=True,
                                                    check=True, timeout=5)
                            return result.stdout

                        change = module["night_light"]
                        snapshot = {"available": True, "enabled": not wanted, "running": False, "mode": 0}
                        with mock.patch.dict(change.__globals__, run=native,
                                             night_light_state=lambda **kw: snapshot):
                            with self.assertRaisesRegex(module["Unavailable"], "injected"):
                                change(requested)
                        active = subprocess.check_output(["kreadconfig6", "--file", "kwinrc",
                            "--group", "NightColor", "--key", "Active"], env=env, text=True,
                            timeout=5).strip()
                        self.assertEqual(active, str(not wanted if version == "old" else wanted).lower())
                        if version == "fixed":
                            self.assertEqual((config / "kwinrc").read_text(), personal)
                            self.assertFalse(any(call[0] == "kwriteconfig6" and "Active" in call
                                and call[-1] != str(wanted).lower() for call in calls))


class NightLightReadback(unittest.TestCase):
    def test_native_reply_shapes_remain_unknown_instead_of_becoming_true(self):
        module = runpy.run_path(str(CONTROL), run_name="night_light_readback_test")
        read = module["night_light_state"]
        valid = {"type": "a{sv}", "data": [{
            "enabled": {"type": "b", "data": True}, "running": {"type": "b", "data": False},
            "available": {"type": "b", "data": True}, "mode": {"type": "u", "data": 1}}]}
        with mock.patch.dict(read.__globals__, run=lambda *a, **k: json.dumps(valid)):
            self.assertEqual(read(), {"enabled": True, "running": False, "available": True, "mode": 1})
        invalid = ["not json", [], {}, {"type": "a{sv}", "data": []},
                   {"type": "s", "data": valid["data"]}]
        for key, wrong in (("enabled", {"type": "b", "data": 1}),
                           ("running", {"type": "s", "data": "false"}),
                           ("available", {"type": "b", "data": None}),
                           ("mode", {"type": "u", "data": True}),
                           ("mode", {"type": "u", "data": 2}),
                           ("mode", {"type": "i", "data": 1})):
            doc = json.loads(json.dumps(valid))
            doc["data"][0][key] = wrong
            invalid.append(doc)
        missing = json.loads(json.dumps(valid))
        missing["data"][0].pop("mode")
        invalid.append(missing)
        for document in invalid:
            with self.subTest(document=document), mock.patch.dict(read.__globals__,
                    run=lambda *a, **k: json.dumps(document) if document != "not json" else document):
                with self.assertRaises(module["Unavailable"]):
                    read()

    @unittest.skipUnless(importlib.util.find_spec("gi") and shutil.which("dbus-run-session")
                         and shutil.which("busctl") and shutil.which("kwriteconfig6")
                         and shutil.which("kreadconfig6"), "Native DBus/KConfig tools unavailable")
    def test_private_native_bus_and_config_old_fixed_mode_acknowledgement(self):
        with tempfile.TemporaryDirectory(prefix="moos-night-light-native-") as temporary:
            root = Path(temporary)
            for folder in ("config", "data", "cache", "runtime"):
                (root / folder).mkdir(mode=0o700)
            config = root / "bus.conf"
            config.write_text('<busconfig><type>session</type><listen>unix:tmpdir=/tmp</listen>'
                '<auth>EXTERNAL</auth><policy context="default"><allow send_destination="*"/>'
                '<allow receive_sender="*"/><allow own="*"/></policy></busconfig>')
            env = {**os.environ, "HOME": str(root), "XDG_CONFIG_HOME": str(root / "config"),
                   "XDG_DATA_HOME": str(root / "data"), "XDG_DATA_DIRS": str(root / "data"),
                   "XDG_CACHE_HOME": str(root / "cache"), "XDG_RUNTIME_DIR": str(root / "runtime")}
            result = subprocess.run(["dbus-run-session", "--config-file", str(config), "--",
                sys.executable, __file__, "--native-night-light"], env=env,
                capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("PASS native Night Light old/fixed mode", result.stdout)


def native_night_light():
    """A typed native peer and real KConfig tools on a private bus, never KWin's owner bus.

    This proves the client transaction/API contract, not physical colour output.
    No bus activation directories are configured by the caller.
    """
    import configparser
    import threading
    from gi.repository import Gio, GLib

    config = Path(os.environ["XDG_CONFIG_HOME"])
    kwinrc = config / "kwinrc"
    kdeglobals = config / "kdeglobals"
    kdeglobals.write_text('[KDE]\nLookAndFeelPackage=org.moos.ui2.bloom\n')
    personal_theme = kdeglobals.read_bytes()
    personal = '[NightColor]\nActive=true\nMode=DarkLight\nNightTemperature=3900\nDayTemperature=6300\n'
    kwinrc.write_text(personal)
    peer = {"enabled": True, "running": False, "available": True, "mode": 1,
            "ignore_mode": False, "ignore_active": False}
    connection = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    loop = GLib.MainLoop()
    xml = '<node><interface name="org.kde.KWin.NightLight">' + ''.join(
        '<property name="' + key + '" type="' + ('u' if key == 'mode' else 'b') + '" access="read"/>'
        for key in ('enabled', 'running', 'available', 'mode')) + '</interface></node>'

    def get_property(c, sender, path, interface, name):
        parser = configparser.ConfigParser()
        parser.read(kwinrc)
        if not peer['ignore_active']:
            peer['enabled'] = parser.getboolean('NightColor', 'Active')
        if not peer['ignore_mode']:
            peer['mode'] = {'Constant': 0, 'DarkLight': 1}[parser.get('NightColor', 'Mode')]
        return GLib.Variant('u' if name == 'mode' else 'b', peer[name])

    registration = connection.register_object('/org/kde/KWin/NightLight',
        Gio.DBusNodeInfo.new_for_xml(xml).interfaces[0], None, get_property, None)
    reconfigure_xml = '<node><interface name="org.kde.KWin"><method name="reconfigure"/></interface></node>'
    registration2 = connection.register_object('/KWin',
        Gio.DBusNodeInfo.new_for_xml(reconfigure_xml).interfaces[0],
        lambda c, s, p, i, m, a, invocation: invocation.return_value(GLib.Variant('()', ())), None, None)
    owned = threading.Event()
    owner = Gio.bus_own_name_on_connection(connection, 'org.kde.KWin', Gio.BusNameOwnerFlags.NONE,
                                         lambda *a: owned.set(), None)
    worker = threading.Thread(target=loop.run, daemon=True)
    worker.start()
    assert owned.wait(3), 'private native peer did not own its name'
    module = runpy.run_path(str(CONTROL), run_name='night_native_control')
    change = module['night_light']
    change.__globals__['NIGHT_LIGHT_BUDGET'] = 0.35
    proof = {'scope': 'private native bus and KConfig client contract; not owner KWin or physical colour',
             'old_enabled_only': [], 'fixed_mode_refusals': []}
    try:
        # Real busctl serializes the typed a{sv} response, including a legitimate
        # enabled policy with a currently inhibited filter.
        measured = module['night_light_state']()
        assert measured == {'enabled': True, 'running': False, 'available': True, 'mode': 1}, measured
        proof['native_inhibited_policy'] = measured
        assert 'automatic' in change('auto')
        assert 'on' in change('on')
        assert module['night_light_state']()['mode'] == 0
        assert 'off' in change('off')
        parser = configparser.ConfigParser()
        parser.read(kwinrc)
        assert parser.get('NightColor', 'Mode') == 'Constant', 'off erased personal mode'
        assert parser.get('NightColor', 'NightTemperature') == '3900'
        assert parser.get('NightColor', 'DayTemperature') == '6300'
        assert kdeglobals.read_bytes() == personal_theme

        # Preserve the old enabled-only success against exactly the same peer:
        # Active applies while the native compositor refuses Mode.
        old_source = CONTROL.read_text()
        seam = 'if measured["enabled"] == wanted and (not wanted or measured["mode"] == wanted_mode):'
        assert old_source.count(seam) == 1
        old_source = old_source.replace(seam, 'if measured["enabled"] == wanted:', 1)
        old_path = config.parent / 'old-enabled-only-control.py'
        old_path.write_text(old_source)
        old = runpy.run_path(str(old_path), run_name='old_enabled_only')
        old['night_light'].__globals__['NIGHT_LIGHT_BUDGET'] = 0.35
        for wanted, retained in (('on', 1), ('auto', 0)):
            peer.update(ignore_mode=True, mode=retained)
            old_result = old['night_light'](wanted)
            assert wanted in old_result.lower().replace('automatic', 'auto')
            proof['old_enabled_only'].append({'request': wanted, 'retained_mode': retained, 'result': old_result})
            try:
                change(wanted)
            except module['Unavailable'] as error:
                assert 'did not apply' in str(error)
                proof['fixed_mode_refusals'].append({'request': wanted, 'retained_mode': retained, 'error': str(error)})
            else:
                raise AssertionError('wrong mode was accepted from enabled alone')
        peer['available'] = False
        before = kwinrc.read_bytes()
        try:
            change('on')
        except module['Unavailable']:
            pass
        else:
            raise AssertionError('unavailable preflight was accepted')
        assert kwinrc.read_bytes() == before, 'unavailable preflight mutated personal config'
        peer.update(available=True, mode=2, ignore_mode=True)
        try:
            module['night_light_state']()
        except module['Unavailable']:
            pass
        else:
            raise AssertionError('unknown native enum was accepted')
        # An older peer exporting only the running flag is not an off policy
        # and cannot authorize even a configuration write.
        connection.unregister_object(registration)
        old_xml = '<node><interface name="org.kde.KWin.NightLight"><property name="running" type="b" access="read"/></interface></node>'
        registration = connection.register_object('/org/kde/KWin/NightLight',
            Gio.DBusNodeInfo.new_for_xml(old_xml).interfaces[0], None, get_property, None)
        before = kwinrc.read_bytes()
        try:
            change('off')
        except module['Unavailable']:
            pass
        else:
            raise AssertionError('older running-only peer was accepted as measured policy')
        assert kwinrc.read_bytes() == before, 'older backend preflight changed personal mode'
        proof.update(unavailable_zero_writes=True, older_backend_zero_writes=True,
                     unknown_enum_refused=True, off_preserves_mode=True,
                     personal_temperatures_and_theme_unchanged=True)
    finally:
        Gio.bus_unown_name(owner)
        connection.unregister_object(registration)
        connection.unregister_object(registration2)
        loop.quit()
        worker.join(timeout=3)
    print(json.dumps(proof, ensure_ascii=False))
    print('PASS native Night Light old/fixed mode, inhibited policy, unknown enum, older backend, zero-write refusal and personal policy')


class BrightnessReadback(unittest.TestCase):
    def setUp(self):
        module = runpy.run_path(str(CONTROL), run_name="brightness_readback_test")
        self.change = module["brightness"]
        self.scope = self.change.__globals__
        self.unavailable = module["Unavailable"]
        self.calls = []
        self.current = {"display0": 5000, "display1": 2000}
        self.maximum = {"display0": 10000, "display1": 4000}
        self.active = ["display0", "display1"]
        self.timeouts = []

    def displays(self, timeout):
        self.timeouts.append(timeout)
        return list(self.active)

    def read(self, name, prop, timeout):
        self.timeouts.append(timeout)
        return self.maximum[name] if prop == "MaxBrightness" else self.current[name]

    def write(self, argv, timeout):
        self.calls.append(argv)
        self.timeouts.append(timeout)
        self.current[argv[4].rsplit("/", 1)[1]] = int(argv[-2])

    def fixture(self, **overrides):
        return mock.patch.dict(self.scope, {"displays": self.displays,
            "display_value": self.read, "run": self.write,
            "BRIGHTNESS_BUDGET": .18, **overrides})

    def test_every_display_is_read_back_in_its_native_range(self):
        with self.fixture():
            answer = self.change("70")
        self.assertIn("display0: 70%", answer)
        self.assertIn("display1: 70%", answer)
        self.assertEqual(self.current, {"display0": 7000, "display1": 2800})
        self.assertEqual(len(self.calls), 2)
        self.assertTrue(all(0 < t <= .18 for t in self.timeouts))

    def test_output_uses_native_quantization_instead_of_echoing_the_request(self):
        self.active = ["display0"]
        self.maximum["display0"] = 3
        self.current["display0"] = 1
        with self.fixture():
            answer = self.change("70")
        self.assertIn("display0: 67%", answer)
        self.assertNotIn("70%", answer)

    def test_exit_zero_with_unchanged_state_is_not_success(self):
        started = time.monotonic()
        with self.fixture(run=lambda argv, timeout: self.calls.append(argv)):
            with self.assertRaisesRegex(self.unavailable, "readback"):
                self.change("70")
        self.assertLess(time.monotonic() - started, .6)
        self.assertEqual(len(self.calls), 2, "readback must never retry the writes")

    def test_delayed_native_state_can_complete_within_the_shared_budget(self):
        self.active = ["display0"]
        reads = 0
        def delayed(name, prop, timeout):
            nonlocal reads
            if prop == "Brightness":
                reads += 1
                return 7000 if reads >= 3 else 5000
            return 10000
        with self.fixture(run=lambda argv, timeout: self.calls.append(argv), display_value=delayed):
            self.assertIn("70%", self.change("70"))
        self.assertEqual(len(self.calls), 1)

    def test_disappearance_and_range_change_refuse_confirmation(self):
        for failure in ("removed", "range"):
            with self.subTest(failure=failure):
                self.setUp()
                def changed(argv, timeout):
                    self.write(argv, timeout)
                    if failure == "removed" and "display0" in self.active: self.active.remove("display0")
                    else: self.maximum["display0"] = 20000
                with self.fixture(run=changed):
                    with self.assertRaises(self.unavailable): self.change("70")

    def test_invalid_initial_snapshot_cannot_partially_write(self):
        self.current["display1"] = 5000
        with self.fixture():
            with self.assertRaisesRegex(self.unavailable, "range"):
                self.change("70")
        self.assertEqual(self.calls, [])

    def test_native_reply_types_are_validated(self):
        for value in (True, "7000", [7000], -1, 2147483648):
            with self.subTest(value=value), mock.patch.dict(self.scope, {"busctl_data": lambda *args, **kw: value}):
                with self.assertRaises(self.unavailable): self.scope["display_value"]("display0", "Brightness")
        for names in ("display0", ["display0", "display0"], ["../bad"], [None]):
            with self.subTest(names=names), mock.patch.dict(self.scope, {"busctl_data": lambda *args, **kw: names}):
                with self.assertRaises(self.unavailable): self.scope["displays"]()

    def test_ordinary_setter_failure_is_preserved(self):
        with self.fixture(run=mock.Mock(side_effect=self.unavailable("provider refused"))):
            with self.assertRaisesRegex(self.unavailable, "provider refused"):
                self.change("70")


class MoosControlTests(unittest.TestCase):
    def setUp(self):
        self.machine = StubMachine()

    def tearDown(self):
        self.machine.close()

    def control(self, *args, machine=None, **env):
        machine = machine or self.machine
        return subprocess.run([sys.executable, str(CONTROL), *args], env=machine.env(**env),
                              capture_output=True, text=True, timeout=30)

    def test_volume_sets_exact_level_unmutes_and_audits(self):
        result = self.control("volume", "40")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.machine.calls()
        self.assertIn(["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", "0.40"], calls)
        self.assertIn(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"], calls)
        self.assertIn(["logger", "-t", "moos-control", "volume 40"], calls)
        self.assertIn("40%", result.stdout)

    def test_volume_steps_are_relative_and_capped(self):
        self.assertEqual(self.control("volume", "down").returncode, 0)
        self.assertIn(["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", "10%-"],
                      self.machine.calls())

    def test_invalid_requests_run_nothing(self):
        for args in (("volume", "101"), ("volume", "-1"), ("volume", "4O"),
                     ("volume", "30;reboot"), ("volume", "30", "extra"), ("brightness", "4"),
                     ("night-light", "maybe"), ("wifi", "toggle"), ("theme", "rm"),
                     ("open", "../etc"), ("reboot",), ()):
            with self.subTest(args=args):
                result = self.control(*args)
                self.assertEqual(result.returncode, 2, (args, result.stdout, result.stderr))
        acting = [call for call in self.machine.calls() if call[0] != "flatpak"]
        self.assertEqual(acting, [], "an invalid request reached a real command")

    def test_brightness_targets_every_display_through_screen_brightness(self):
        self.assertEqual(self.control("brightness", "70").returncode, 0)
        self.assertIn(["busctl", "--user", "call", "org.kde.ScreenBrightness",
                       "/org/kde/ScreenBrightness/display0", "org.kde.ScreenBrightness.Display",
                       "SetBrightness", "iu", "7000", "0"], self.machine.calls())

    def test_brightness_up_is_relative_to_the_current_level(self):
        self.assertEqual(self.control("brightness", "up").returncode, 0)
        sets = [call for call in self.machine.calls() if "SetBrightness" in call]
        self.assertEqual(sets[-1][-2:], ["6000", "0"])

    def test_night_light_modes_notify_kwin_and_read_it_back(self):
        write = ["kwriteconfig6", "--file", "kwinrc", "--group", "NightColor"]
        reconfigure = ["busctl", "--user", "--expect-reply=no", "call", "org.kde.KWin",
                       "/KWin", "org.kde.KWin", "reconfigure"]
        notify = ["busctl", "--user", "emit", "/kwinrc", "org.kde.kconfig.notify",
                  "ConfigChanged", "a{saay}", "1", "NightColor", "2", "6", "65", "99", "116",
                  "105", "118", "101", "4", "77", "111", "100", "101"]
        active = lambda value: [*write, "--key", "Active", "--type", "bool", "--notify", value]
        expected = {
            "on": [[*write, "--key", "Mode", "--notify", "Constant"], active("true"), notify, reconfigure],
            "off": [active("false"), notify, reconfigure],
            # The file already says on while KWin is off: force a real change notification.
            "auto": [[*write, "--key", "Mode", "--notify", "DarkLight"], active("true"), notify, reconfigure],
        }
        root = self.machine.root
        for mode, calls in expected.items():
            with self.subTest(mode=mode):
                if mode == "auto":
                    (root / "nightlight-file").write_text("true\n")
                    (root / "nightlight").write_text("0\n")
                self.machine.log.write_text("")
                result = self.control("night-light", mode)
                self.assertEqual(result.returncode, 0, result.stderr)
                acting = [call[:9] if call[0] == "busctl" and "emit" not in call else call
                          for call in self.machine.calls() if call[0] != "logger"]
                acting = [call for call in acting if "GetAll" not in call]
                self.assertEqual(acting, calls)
                self.assertEqual((root / "nightlight").read_text().strip(), "0" if mode == "off" else "1")

    def test_desktop_settings_send_their_kconfig_notification_through_a_flushing_sender(self):
        # kwriteconfig6 --notify sends KConfig's signal and exits without flushing its D-Bus
        # connection: under CPU load 3 of 300 never reached a private bus, busctl delivered
        # 300 of 300 of the identical signal (kf6-kconfig 6.32, 2026-11-30). After the
        # readback each setting sends that native notification again; nothing else changes.
        def emit(file, group, key):
            data = key.encode()
            return ["busctl", "--user", "emit", "/" + file, "org.kde.kconfig.notify",
                    "ConfigChanged", "a{saay}", "1", group, "1", str(len(data)),
                    *(str(byte) for byte in data)]
        def setting(file, group, key, value, kind=None):
            return [["kwriteconfig6", "--notify", "--file", file, "--group", group, "--key", key,
                     *(["--type", kind] if kind else []), value],
                    ["kreadconfig6", "--file", file, "--group", group, "--key", key],
                    emit(file, group, key)]
        reconfigure = ["busctl", "--user", "--expect-reply=no", "call", "org.kde.KWin",
                       "/KWin", "org.kde.KWin", "reconfigure"]
        configure = ["busctl", "--user", "--expect-reply=no", "call", "org.kde.screensaver",
                     "/ScreenSaver", "org.kde.screensaver", "configure"]
        expected = {
            ("animations", "off"): [*setting("kdeglobals", "KDE", "AnimationDurationFactor", "0"),
                                    reconfigure],
            ("click", "single"): setting("kdeglobals", "KDE", "SingleClick", "true", "bool"),
            ("screen-lock", "5"): [*setting("kscreenlockerrc", "Daemon", "Autolock", "true", "bool"),
                                   *setting("kscreenlockerrc", "Daemon", "Timeout", "5"), configure],
        }
        for args, calls in expected.items():
            with self.subTest(args=args):
                self.machine.log.write_text("")
                result = self.control(*args)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual([call for call in self.machine.calls() if call[0] != "logger"], calls)

    def test_a_verified_setting_survives_a_resend_that_reaches_no_session_bus(self):
        # The resend only helps a desktop that is listening; without a session bus busctl
        # fails while kwriteconfig6 itself stays quiet. A write that read back correctly is
        # not a failure, and screen-lock still writes Timeout after Autolock (PR349 review).
        for args, stored in ((("click", "single"), {"kdeglobals-KDE-SingleClick": "true"}),
                             (("screen-lock", "5"), {"kscreenlockerrc-Daemon-Autolock": "true",
                                                     "kscreenlockerrc-Daemon-Timeout": "5"})):
            with self.subTest(args=args):
                self.machine.log.write_text("")
                result = self.control(*args, STUB_EMIT_FAILS="1")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                for name, value in stored.items():
                    self.assertEqual((self.machine.root / ("kcfg-" + name)).read_text().strip(), value)
                emitted = [call for call in self.machine.calls() if call[:3] == ["busctl", "--user", "emit"]]
                self.assertEqual(len(emitted), len(stored))

    def test_night_light_refuses_success_when_kwin_does_not_apply(self):
        (self.machine.root / "nightlight").write_text("0\n")
        result = self.control("night-light", "on", STUB_KWIN_IGNORES="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Night light on", result.stdout)
        self.assertIn("KWin did not apply", result.stdout + result.stderr)

    def test_night_light_refuses_enabled_with_the_wrong_native_mode(self):
        for requested, measured in (("on", 1), ("auto", 0)):
            with self.subTest(requested=requested):
                (self.machine.root / "nightlight").write_text("1\n")
                (self.machine.root / "nightlight-mode").write_text(str(measured) + "\n")
                result = self.control("night-light", requested, STUB_KWIN_MODE_IGNORES="1")
                self.assertEqual(result.returncode, 69, result.stdout + result.stderr)
                self.assertIn("KWin did not apply", result.stderr)

    def test_night_light_inhibition_does_not_change_the_requested_policy(self):
        result = self.control("night-light", "auto", STUB_NIGHT_INHIBITED="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(any("uninhibit" in call for call in self.machine.calls()))

    def test_night_light_off_preserves_mode_and_unknown_preflight_never_writes(self):
        root = self.machine.root
        (root / "nightlight-mode").write_text("0\n")
        result = self.control("night-light", "off")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((root / "nightlight-mode").read_text(), "0\n")
        self.assertFalse(any("Mode" in call for call in self.machine.calls()))
        reply = {"type": "a{sv}", "data": [{"enabled": {"type": "b", "data": True}}]}
        self.machine.log.write_text("")
        result = self.control("night-light", "on", STUB_NIGHT_REPLY=json.dumps(reply))
        self.assertEqual(result.returncode, 69, result.stderr)
        self.assertFalse(any(call[0] in ("kwriteconfig6", "kreadconfig6", "logger")
                             for call in self.machine.calls()))

    def test_radios_and_screenshot_use_fixed_commands(self):
        self.assertEqual(self.control("wifi", "off").returncode, 0)
        self.assertEqual(self.control("bluetooth", "on").returncode, 0)
        result = self.control("screenshot", WAYLAND_DISPLAY=DISPLAY_NAME)
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.machine.calls()
        self.assertIn(["nmcli", "radio", "wifi", "off"], calls)
        self.assertIn(["rfkill", "unblock", "bluetooth"], calls)
        self.assertIn(["bluetoothctl", "power", "on"], calls)
        shot = [call for call in calls if call[0] == "spectacle"][0]
        self.assertEqual(shot[1:5], ["--background", "--nonotify", "--fullscreen", "--output"])
        self.assertTrue(shot[5].startswith(str(self.machine.pictures / "Screenshots" / "MoOS-")))

    def test_theme_and_open_reuse_the_existing_fixed_actions(self):
        self.assertEqual(self.control("theme", "nova").returncode, 0)
        opened = self.control("open", "org.mozilla.firefox", WAYLAND_DISPLAY=DISPLAY_NAME)
        self.assertEqual(opened.returncode, 0, opened.stderr)
        calls = self.machine.calls(settle=1.0)
        self.assertIn(["moos-theme", "nova"], calls)
        self.assertIn(["flatpak", "run", "org.mozilla.firefox"], calls)
        missing = self.control("open", "org.example.NotInstalled", WAYLAND_DISPLAY=DISPLAY_NAME)
        self.assertEqual(missing.returncode, 69)
        # Anything Mo Store installed that is not a Flatpak opens through Mo Store itself.
        web = self.control("open", "chatgpt", WAYLAND_DISPLAY=DISPLAY_NAME)
        self.assertEqual(web.returncode, 0, web.stderr)
        self.assertIn(["moos-storectl", "run", "chatgpt"], self.machine.calls(settle=0.5))
        self.assertEqual(self.control("open", "not-installed", WAYLAND_DISPLAY=DISPLAY_NAME).returncode, 69)

    # What Mo Store answers, and what moos-control must say for it. Every failure used to be "app is
    # not installed": said of an installed web app while the scheduled updater held the Store's
    # lock, and of an installed command-line tool, and Mo AI repeated it to the owner.
    STORE_ANSWERS = (
        ("75", {"state": "busy", "message_key": "busy"},
         "متجر MoOS مشغول بعملية أخرى — حاول بعد قليل | "
         "Mo Store is busy with another operation — try again shortly"),
        ("1", {"state": "failed", "message_key": "not_installed"},
         "التطبيق غير مثبّت | app is not installed: whatsapp"),
        ("2", {"state": "failed", "message_key": "invalid_id"},
         "التطبيق غير مثبّت | app is not installed: whatsapp"),
        ("2", {"state": "failed", "message_key": "unsupported_kind"},
         "لا نافذة لهذا التطبيق يفتحها متجر MoOS؛ أدوات سطر الأوامر تعمل في الطرفية | "
         "Mo Store has no window to open for this app; command-line tools run in a terminal"),
        ("1", {"state": "failed", "message": "Could not open the application"},
         "تعذّر فتح هذا التطبيق | This app could not be opened: whatsapp"),
        ("0", {"state": "failed"},
         "تعذّر فتح هذا التطبيق | This app could not be opened: whatsapp"),
        ("0", "not a document",
         "تعذّر فتح هذا التطبيق | This app could not be opened: whatsapp"),
    )

    def test_open_says_what_mo_store_answered(self):
        for code, document, said in self.STORE_ANSWERS:
            with self.subTest(code=code, document=document):
                self.machine.log.write_text("")
                answer = document if isinstance(document, str) else json.dumps(
                    {"schema": 1, "action": "run", **document})
                done = self.control("open", "whatsapp", WAYLAND_DISPLAY=DISPLAY_NAME,
                                    STUB_RUN_DOC=answer, STUB_RUN_CODE=code)
                self.assertEqual(done.returncode, 69, done.stdout)
                self.assertEqual(done.stderr, f"moos-control: {said}\n")
                self.assertEqual(done.stdout, "", "a refusal must not also claim success")
        # The owner's own request may start Android app support: no --no-android-start here.
        self.assertIn(["moos-storectl", "run", "whatsapp"], self.machine.calls())
        opened = self.control("open", "whatsapp", WAYLAND_DISPLAY=DISPLAY_NAME, STUB_RUN_CODE="0",
                              STUB_RUN_DOC='{"schema":1,"action":"run","state":"success"}')
        self.assertEqual((opened.returncode, opened.stdout), (0, "🚀 فتح whatsapp | Opening whatsapp\n"))

    def test_settings_opens_only_the_pages_mo_ai_offers(self):
        """Each page opens with the registry's own command — the one moos-open's arm runs."""
        for page, argv in (("night-light", ["systemsettings", "kcm_nightlight"]),
                           ("update", ["moos-settings", "--section=update"]),
                           ("storage", ["kinfocenter", "kcm_block_devices"])):
            with self.subTest(page=page):
                self.machine.log.write_text("")
                result = self.control("settings", page, WAYLAND_DISPLAY=DISPLAY_NAME)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(argv, self.machine.calls(settle=0.5))
        self.machine.log.write_text("")
        for page in ("kcm/../x", "reboot", "Display", "display;reboot", "full"):
            with self.subTest(page=page):
                self.assertEqual(self.control("settings", page,
                                              WAYLAND_DISPLAY=DISPLAY_NAME).returncode, 2)
        opened = [call for call in self.machine.calls(settle=0.5)
                  if call[0] in ("moos-open", "systemsettings", "moos-settings", "kinfocenter")]
        self.assertEqual(opened, [])

    def test_windows_fail_loudly_without_a_desktop_session(self):
        """Neither WAYLAND_DISPLAY nor DISPLAY: nothing is started and the verb says no.

        Mo AI's tool runner once started before the session and had neither variable; the
        page, the app and the screenshot each died looking for a display while the detached
        start printed "Opening…" (measured on the station, 2026-09-24).
        """
        for args in (("settings", "display"), ("open", "org.mozilla.firefox"), ("screenshot",)):
            with self.subTest(args=args):
                self.machine.log.write_text("")
                result = self.control(*args)
                self.assertEqual(result.returncode, 69, (result.stdout, result.stderr))
                self.assertIn("no desktop session", result.stderr)
                self.assertEqual(result.stdout, "", "a refusal must not also claim success")
                started = [call for call in self.machine.calls(settle=0.3)
                           if call[0] in ("systemsettings", "spectacle", "gtk-launch", "logger")
                           or call[:2] == ["flatpak", "run"]]
                self.assertEqual(started, [], "a window was started with no desktop to show it")
        # An X11-only session (DISPLAY without WAYLAND_DISPLAY) is still a desktop session.
        self.assertEqual(self.control("settings", "display", DISPLAY=":0").returncode, 0)

    def test_a_window_that_dies_at_once_is_a_failure_not_a_success(self):
        page = self.control("settings", "display", WAYLAND_DISPLAY=DISPLAY_NAME,
                            STUB_PAGE_EXIT="1")
        self.assertEqual(page.returncode, 69, page.stderr)
        self.assertIn("stopped at once", page.stderr)
        self.assertEqual(page.stdout, "")
        app = self.control("open", "org.mozilla.firefox", WAYLAND_DISPLAY=DISPLAY_NAME,
                           STUB_APP_EXIT="1")
        self.assertEqual(app.returncode, 69, app.stderr)
        self.assertIn("stopped at once", app.stderr)
        # A window that is still open after the settle window has opened: answered at once,
        # without waiting for the person to close it.
        began = time.monotonic()
        stays = self.control("settings", "display", WAYLAND_DISPLAY=DISPLAY_NAME,
                             STUB_PAGE_STAYS="4")
        self.assertEqual(stays.returncode, 0, stays.stderr)
        self.assertLess(time.monotonic() - began, 3.5, "moos-control waited for the window")

    def test_settings_use_the_canonical_application_owner(self):
        result = self.control("settings", "display", WAYLAND_DISPLAY=DISPLAY_NAME)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(["moai-open", "--app", "--wait", "systemsettings", "kcm_kscreen"],
                      self.machine.calls())

    def test_refused_launcher_never_starts_a_direct_window(self):
        result = self.control("settings", "display", WAYLAND_DISPLAY=DISPLAY_NAME,
                              STUB_LAUNCH_REFUSED="1")
        self.assertEqual(result.returncode, 69, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertFalse(any(c[0] == "systemsettings" for c in self.machine.calls()))

    def test_missing_launcher_never_falls_back_to_a_direct_child(self):
        control = runpy.run_path(str(CONTROL), run_name="control_launch_test")
        # Omitting a PATH stub could select the host's real launcher. Model a
        # genuinely missing helper here without running any host command.
        with mock.patch.object(control["shutil"], "which",
                               side_effect=lambda name: None if name == "moai-open" else "/fixture/" + name), \
                mock.patch.object(control["subprocess"], "Popen") as child:
            with self.assertRaises(control["Unavailable"]):
                control["spawn"](["systemsettings", "kcm_kscreen"])
            child.assert_not_called()

    def test_missing_tool_is_reported_as_unavailable(self):
        bare = StubMachine(omit=("wpctl",))
        try:
            result = self.control("volume", "40", machine=bare)
            self.assertEqual(result.returncode, 69)
            self.assertIn("wpctl", result.stderr)
        finally:
            bare.close()

    def test_status_is_read_only_json(self):
        result = self.control("status")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {
            "volume": 40, "muted": False, "brightness": 50,
            "night_light": True, "night_light_enabled": True, "night_light_available": True,
            "night_light_mode": 1, "wifi": True, "bluetooth": True,
            "theme": "nova-light", "dnd": False, "mic_muted": True,
            "power_profile": "balanced",
            # W9.10: the media and desktop probes have no stub bus answer here, so they report
            # unknown — which is what a machine with no player or an unreadable VDM does.
            "media": None, "desktop": None})
        self.assertFalse([call for call in self.machine.calls() if call[0] == "logger"],
                         "status must not write an audit entry")

    def test_status_never_waits_on_a_probe_that_does_not_answer(self):
        """A hanging probe must cost the budget, not the answer.

        Measured on the Oracle A1 (2026-09-17): that host has no Bluetooth
        hardware, `bluetoothctl show` activated bluez and then waited for an
        adapter that never appeared, and `moos-control status` did not return.
        Every other probe answered in under 20 ms. The old gate could not see
        this because its bluetoothctl stub answers instantly -- a stub is not
        evidence that the real command returns.
        """
        machine = StubMachine()
        try:
            # An absolute path: the stub PATH holds only the stub directory,
            # so a bare `sleep` would simply not be found and the probe would
            # fail fast -- passing this test without ever hanging.
            sleep = shutil.which("sleep")
            self.assertIsNotNone(sleep, "this test needs a real sleep to hang on")
            for name in ("bluetoothctl", "nmcli", "wpctl"):
                hang = machine.bin / name
                hang.write_text(f"#!/bin/sh\nexec {sleep} 600\n")
                hang.chmod(0o755)
            started = time.monotonic()
            result = subprocess.run([sys.executable, str(CONTROL), "status"],
                                    env=machine.env(), capture_output=True,
                                    text=True, timeout=120)
            elapsed = time.monotonic() - started
        finally:
            machine.close()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(elapsed, 30, f"status took {elapsed:.1f}s; it must stay bounded")
        # Unanswered is unknown, never an invented value.
        self.assertEqual(json.loads(result.stdout)["bluetooth"], None)
        self.assertEqual(json.loads(result.stdout)["wifi"], None)

    def test_status_reports_a_machine_without_bluez_as_unknown(self):
        """No bluez on the bus means no Bluetooth to report -- not "off".

        "off" would have Mo AI offer a switch that turns nothing on, and it must
        not run bluetoothctl at all: that is the call that hangs.
        """
        machine = StubMachine()
        try:
            busctl = machine.bin / "busctl"
            busctl.write_text(RECORDER + '''case "$*" in
  *NameHasOwner*org.bluez*) echo '{"type":"b","data":[false]}';;
  *NightLight*running*) echo '{"type":"b","data":true}';;
esac
''')
            busctl.chmod(0o755)
            result = subprocess.run([sys.executable, str(CONTROL), "status"],
                                    env=machine.env(), capture_output=True,
                                    text=True, timeout=60)
            calls = machine.calls()
        finally:
            machine.close()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["bluetooth"], None)
        self.assertFalse([call for call in calls if call[0] == "bluetoothctl"],
                         "status asked bluetoothctl although bluez is not on the bus")


class DesktopVerbTests(unittest.TestCase):
    """SPEC D4: the window manager and the desktop, through their own fixed actions."""

    def setUp(self):
        self.machine = StubMachine()

    def tearDown(self):
        self.machine.close()

    def control(self, *args):
        return subprocess.run([sys.executable, str(CONTROL), *args], env=self.machine.env(),
                              capture_output=True, text=True, timeout=30)

    def acting(self):
        return [call for call in self.machine.calls()
                if call[0] != "logger" and "shortcutNames" not in call
                and "get-property" not in call and "getLayoutsList" not in call
                and "getLayout" not in call and "currentProfile" not in call
                and "profileChoices" not in call]

    def invoke(self, component, name):
        return ["busctl", "--user", "call", "org.kde.kglobalaccel", f"/component/{component}",
                "org.kde.kglobalaccel.Component", "invokeShortcut", "s", name]

    def test_window_and_arrange_invoke_exact_named_actions(self):
        for args, name in ((("window", "overview"), "Overview"),
                           (("window", "grid"), "Grid View"),
                           (("window", "show-desktop"), "Show Desktop"),
                           (("arrange", "halves"), "MoOS Arrange: halves"),
                           (("arrange", "thirds"), "MoOS Arrange: thirds"),
                           (("arrange", "quarters"), "MoOS Arrange: quarters"),
                           (("arrange", "main"), "MoOS Arrange: main"),
                           (("arrange", "centre"), "MoOS Arrange: centre")):
            with self.subTest(args=args):
                self.machine.log.write_text("")
                result = self.control(*args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.acting(), [self.invoke("kwin", name)])

    def test_an_action_the_desktop_does_not_list_is_unavailable_not_invoked(self):
        busctl = self.machine.bin / "busctl"
        busctl.write_text(RECORDER + '''case "$*" in
  *shortcutNames*) echo '{"type":"as","data":[["Overview"]]}';;
esac
''')
        busctl.chmod(0o755)
        result = self.control("arrange", "halves")
        self.assertEqual(result.returncode, 69, result.stderr)
        self.assertFalse([call for call in self.machine.calls() if "invokeShortcut" in call])

    def test_desktop_steps_call_the_two_fixed_methods(self):
        for value, method in (("next", "nextDesktop"), ("previous", "previousDesktop")):
            with self.subTest(value=value):
                self.machine.log.write_text("")
                self.assertEqual(self.control("desktop", value).returncode, 0)
                self.assertEqual(self.acting(), [["busctl", "--user", "call", "org.kde.KWin",
                                                  "/KWin", "org.kde.KWin", method]])

    def test_dnd_presses_the_applets_toggle_only_when_the_state_differs(self):
        toggle = self.invoke("plasmashell", "toggle do not disturb")
        self.assertEqual(self.control("dnd", "off").returncode, 0)
        self.assertEqual(self.acting(), [], "already off: a toggle would turn it ON")
        result = self.control("dnd", "on")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.acting(), [toggle])
        self.assertEqual((self.machine.root / "dnd").read_text().strip(), "1",
                         "the state was not read back on")
        self.machine.log.write_text("")
        self.assertEqual(self.control("dnd", "on").returncode, 0)
        self.assertEqual(self.acting(), [], "already on: pressing the toggle would turn it OFF")
        self.assertEqual(self.control("dnd", "off").returncode, 0)
        self.assertEqual(self.acting(), [toggle])
        self.assertEqual((self.machine.root / "dnd").read_text().strip(), "0")

    def test_dnd_that_does_not_change_is_reported_not_claimed(self):
        busctl = self.machine.bin / "busctl"
        busctl.write_text(RECORDER + '''case "$*" in
  *"/component/plasmashell"*shortcutNames*) echo '{"type":"as","data":[["toggle do not disturb"]]}';;
  *Inhibited*) echo '{"type":"b","data":false}';;
esac
''')
        busctl.chmod(0o755)
        result = self.control("dnd", "on")
        self.assertEqual(result.returncode, 69)
        self.assertIn("did not change", result.stderr)

    def test_mic_keyboard_motion_clarity_use_their_owners(self):
        expected = {
            ("mic", "mute"): [["wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "1"]],
            ("mic", "unmute"): [["wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "0"]],
            ("keyboard-layout", "next"): [["busctl", "--user", "call", "org.kde.keyboard",
                                           "/Layouts", "org.kde.KeyboardLayouts",
                                           "switchToNextLayout"]],
            ("motion", "still"): [["moos-theme", "motion", "still"]],
            ("clarity", "solid"): [["moos-theme", "clarity", "solid"]],
        }
        for args, calls in expected.items():
            with self.subTest(args=args):
                self.machine.log.write_text("")
                result = self.control(*args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.acting(), calls)
        self.assertIn("Arabic", self.control("keyboard-layout", "next").stdout)

    def test_power_profile_is_set_and_read_back(self):
        result = self.control("power-profile", "power-saver")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(["busctl", "--user", "call", "org.kde.Solid.PowerManagement",
                       "/org/kde/Solid/PowerManagement/Actions/PowerProfile",
                       "org.kde.Solid.PowerManagement.Actions.PowerProfile",
                       "setProfile", "s", "power-saver"], self.machine.calls())
        self.assertEqual((self.machine.root / "profile").read_text().strip(), "power-saver")

    def test_invalid_desktop_requests_run_nothing(self):
        for args in (("window", "close"), ("window", "Overview"), ("arrange", "grid"),
                     ("arrange", "halves;reboot"), ("desktop", "3"), ("dnd", "toggle"),
                     ("mic", "off"), ("keyboard-layout", "previous"), ("keyboard-layout", "de"),
                     ("motion", "fast"), ("clarity", "opaque"), ("power-profile", "turbo"),
                     ("window",), ("dnd", "on", "now")):
            with self.subTest(args=args):
                self.assertEqual(self.control(*args).returncode, 2, args)
        self.assertEqual(self.acting(), [], "an invalid request reached a real command")

    def test_nothing_can_load_a_script_close_a_window_or_replace_the_compositor(self):
        code = "\n".join(line for line in CONTROL.read_text(encoding="utf-8").splitlines()
                         if not line.lstrip().startswith("#"))
        for forbidden in ("loadScript", "/Scripting", "killWindow", '"replace"', "unloadScript",
                          "showDebugConsole", "shell=True"):
            self.assertNotIn(forbidden, code)


class MoosOpenControlRouteTests(unittest.TestCase):
    def setUp(self):
        self.machine = StubMachine()

    def tearDown(self):
        self.machine.close()

    def open(self, url, **env):
        environment = self.machine.env(**env)
        environment["PATH"] = f"{self.machine.bin}:/usr/bin:/bin"
        return subprocess.run(["bash", str(OPEN), url], env=environment,
                              capture_output=True, text=True, timeout=30)

    def control_calls(self):
        return [call[1:] for call in self.machine.calls() if call[0] == "moos-control"]

    def test_exact_routes_reach_moos_control(self):
        for url, argv in (("moos://control/volume/35", ["volume", "35"]),
                          ("moos://control/volume/up", ["volume", "up"]),
                          ("moos://control/brightness/80", ["brightness", "80"]),
                          ("moos://control/night-light/auto", ["night-light", "auto"]),
                          ("moos://control/bluetooth/on", ["bluetooth", "on"]),
                          ("moos://control/mute", ["mute"]),
                          ("moos://control/screenshot", ["screenshot"]),
                          ("moos://control/window/overview", ["window", "overview"]),
                          ("moos://control/window/show-desktop", ["window", "show-desktop"]),
                          ("moos://control/arrange/centre", ["arrange", "centre"]),
                          ("moos://control/desktop/previous", ["desktop", "previous"]),
                          ("moos://control/dnd/off", ["dnd", "off"]),
                          ("moos://control/mic/mute", ["mic", "mute"]),
                          ("moos://control/keyboard-layout/next", ["keyboard-layout", "next"]),
                          ("moos://control/motion/gentle", ["motion", "gentle"]),
                          ("moos://control/clarity/balanced", ["clarity", "balanced"]),
                          ("moos://control/power-profile/performance",
                           ["power-profile", "performance"]),
                          # Reconnecting never turns an off remote on (try-restart), and Fast
                          # Remote OFF only restores what ON saved: both run at once.
                          ("moos://control/remote/restart", ["remote", "restart"]),
                          ("moos://control/fast-remote/off", ["fast-remote", "off"])):
            with self.subTest(url=url):
                self.machine.log.write_text("")
                self.open(url)
                self.assertEqual(self.control_calls(), [argv])

    def test_malformed_routes_never_reach_moos_control(self):
        for url in ("moos://control/volume/350", "moos://control/volume/35;reboot",
                    "moos://control/volume/", "moos://control/brightness/-5",
                    "moos://control/night-light/party", "moos://control/reboot",
                    "moos://control/window/close", "moos://control/arrange/halves/extra",
                    "moos://control/dnd", "moos://control/keyboard-layout/de",
                    "moos://control/power-profile/turbo", "moos://control/motion/$(id)"):
            with self.subTest(url=url):
                self.open(url)
        self.assertEqual(self.control_calls(), [])

    # Wi-Fi off cuts the owner off, Bluetooth off cuts a wireless keyboard, and turning the
    # microphone back on undoes a privacy choice. moos: is a public scheme, so a web page or
    # a link can hand any of these to the router: each one waits for the person's yes.
    ASKS_FIRST = (("moos://control/wifi/off", ["wifi", "off"]),
                  ("moos://control/bluetooth/off", ["bluetooth", "off"]),
                  ("moos://control/mic/unmute", ["mic", "unmute"]),
                  # Plasma keeps it on until manually disabled: every notification silenced.
                  ("moos://control/dnd/on", ["dnd", "on"]),
                  # A paired phone drives this computer after every restart / whoever drives
                  # it now is cut off / blur, motion and the keyboard layout change until off.
                  ("moos://control/remote/on", ["remote", "on"]),
                  ("moos://control/remote/off", ["remote", "off"]),
                  ("moos://control/fast-remote/on", ["fast-remote", "on"]))

    def test_disruptive_values_require_the_users_yes(self):
        for url, argv in self.ASKS_FIRST:
            with self.subTest(url=url):
                self.machine.log.write_text("")
                self.open(url, KDIALOG_ANSWER="1")
                self.assertEqual(self.control_calls(), [], f"{url} ran without confirmation")
                self.open(url, KDIALOG_ANSWER="0")
                self.assertEqual(self.control_calls(), [argv])

    def notices(self):
        return [call[-1] for call in self.machine.calls() if call[0] == "notify-send"]

    def test_apps_run_says_what_mo_store_answered(self):
        """A link opens what Mo Store installed and says what Mo Store answered; it said "not
        installed" for a busy Store and for an installed command-line tool."""
        answers = (*MoosControlTests.STORE_ANSWERS,
                   ("2", {"state": "failed", "message_key": "android_not_running"},
                    "دعم تطبيقات أندرويد غير مشغّل الآن؛ افتح هذا التطبيق من متجر MoOS | "
                    "Android app support is not running right now; open this app from Mo Store"))
        for code, document, said in answers:
            with self.subTest(code=code, document=document):
                self.machine.log.write_text("")
                answer = document if isinstance(document, str) else json.dumps(
                    {"schema": 1, "action": "run", **document})
                done = self.open("moos://apps/run/whatsapp", STUB_RUN_DOC=answer, STUB_RUN_CODE=code)
                self.assertEqual(done.returncode, 2)
                self.assertEqual(self.notices(), [said])
                # Any web page can hand the router this URL: it never starts Android app support.
                self.assertIn(["moos-storectl", "run", "--no-android-start", "whatsapp"],
                              self.machine.calls())
        self.machine.log.write_text("")
        opened = self.open("moos://apps/run/chatgpt")
        self.assertEqual((opened.returncode, self.notices()), (0, []))

    def test_disruptive_values_fail_closed_without_a_dialog_tool(self):
        (self.machine.bin / "kdialog").unlink()
        environment = self.machine.env()
        environment["PATH"] = str(self.machine.bin)
        for url, _argv in self.ASKS_FIRST:
            with self.subTest(url=url):
                subprocess.run(["/bin/bash", str(OPEN), url], env=environment,
                               capture_output=True, text=True, timeout=30)
                self.assertEqual(self.control_calls(), [])

    # W9.10's hands (a window by name, a reminder, a URL, the lock, the media keys) are reached
    # ONLY through Mo AI's structured tool loop, never as a moos:// route, because moos: is a
    # public scheme and a window title or a URL is free text a web page must never hand the
    # router. So their command verbs are deliberately absent from moos-open.
    # A web link must not change the virtual display either. Only the tool loop asks.
    STRUCTURED_ONLY_VERBS = frozenset({
        "desktop-size",
        "window-do", "window-move", "go-desktop", "desktops", "media", "lock", "remind",
        "reminders", "open-url", "open-folder", "animations", "screen-lock", "click", "windows",
    })

    def test_the_router_asks_for_exactly_what_mo_ai_asks_for(self):
        """One list of values that need a yes: Mo AI's confirm_values ARE the router's asks.

        Bluetooth off shipped confirmed in Mo AI and instant on the public scheme; a second
        hand-kept list is how that happens. Every control arm that asks, and every schema
        value that needs a card, must be the same route — for the verbs that HAVE a moos://
        route. The structured-only verbs are checked separately: they must not be on moos:// at
        all, so their card lives only in Mo AI's tool loop.
        """
        sys.path.insert(0, str(ROOT / "system_files/usr/lib/moai"))
        import moai_tool_schemas as schemas
        code = "\n".join(line for line in OPEN.read_text(encoding="utf-8").splitlines()
                         if not line.lstrip().startswith("#"))
        asking, instant = set(), set()
        for labels, body in re.findall(r"(?ms)^    (control/[^\s)]+)\)(.*?);;", code):
            for label in labels.split("|"):
                (asking if re.search(r"\bconfirm\s", body) else instant).add(label)
        self.assertIn("control/wifi/off", asking, "the arm parser found nothing")
        # No structured-only verb may appear on the public scheme, asking or instant.
        routed_verbs = {label.split("/")[1] for label in asking | instant}
        self.assertEqual(routed_verbs & self.STRUCTURED_ONLY_VERBS, set(),
                         "a structured-only W9.10 verb leaked onto the moos:// scheme")
        carded = set()
        for tool in schemas.ALL_TOOLS:
            meta = tool["_moos"]
            if meta["executor"] != "moos-control" or meta["command"] in self.STRUCTURED_ONLY_VERBS:
                continue
            for values in (meta.get("confirm_values") or {}).values():
                carded.update(f"control/{meta['command']}/{value}" for value in values)
        self.assertEqual(sorted(asking), sorted(carded))
        self.assertEqual(sorted(carded & instant), [], "a carded value also has an instant arm")

    def test_the_structured_hands_confirm_only_in_the_tool_loop(self):
        """Disruptive structured actions are carded by the schema, and absent from moos://."""
        sys.path.insert(0, str(ROOT / "system_files/usr/lib/moai"))
        import moai_tool_schemas as schemas
        self.assertTrue(schemas.needs_confirmation("window_action",
                                                   {"action": "close", "target": "x"}))
        self.assertTrue(schemas.needs_confirmation("set_screen_lock", {"after_minutes": 0}))
        for profile in ("live-phone", "live-portrait", "live-desk"):
            self.assertTrue(schemas.needs_confirmation("desktop_size", {"value": profile}))
        opener = OPEN.read_text(encoding="utf-8")
        for verb in self.STRUCTURED_ONLY_VERBS:
            self.assertNotRegex(opener, rf"\n\s*control/{re.escape(verb)}\b",
                                f"{verb} must not be a moos:// route")


class MoosOpenProjectRouteTests(unittest.TestCase):
    """moos://dev/<agent>/<project id>: a coding agent in a Workbench project (Mira's Workbench).

    The id is looked up in the person's own Mo AI workspace and must name a folder inside their
    home; the URL is never a path. Anything else opens nothing and says why."""

    PROJECT = "0123456789abcdef0123"
    OUTSIDE = "aaaaaaaaaaaaaaaaaaaa"

    def setUp(self):
        self.machine = StubMachine()
        konsole = self.machine.bin / "konsole"
        konsole.write_text(RECORDER)
        konsole.chmod(0o755)
        self.home = self.machine.root
        self.folder = self.home / "code" / "my app"
        self.folder.mkdir(parents=True)
        workspace = self.home / ".config/moai-agent/workspace.json"
        workspace.parent.mkdir(parents=True)
        workspace.write_text(json.dumps({"projects": {
            self.PROJECT: {"path": str(self.folder)},
            self.OUTSIDE: {"path": "/etc"}}}), encoding="utf-8")

    def tearDown(self):
        self.machine.close()

    def open(self, url):
        environment = self.machine.env()
        environment["PATH"] = f"{self.machine.bin}:/usr/bin:/bin"
        return subprocess.run(["bash", str(OPEN), url], env=environment,
                              capture_output=True, text=True, timeout=30)

    def terminals(self, *, expect_launch=False):
        # The URL handler returns after detaching Konsole. Observe its actual
        # receipt before checking argv on a busy runner.
        deadline = time.monotonic() + (5 if expect_launch else 0.3)
        while True:
            calls = [call[1:] for call in self.machine.calls() if call[0] == "konsole"]
            if calls or time.monotonic() >= deadline:
                return calls
            time.sleep(0.05)

    def test_a_registered_project_opens_its_agent_there(self):
        for agent, argv in (("claude", ["moai-code", "--agent", "claude"]),
                            ("opencode", ["moai-code", "--agent", "opencode"]),
                            ("code", ["moai-code"])):
            with self.subTest(agent=agent):
                self.machine.log.write_text("")
                done = self.open(f"moos://dev/{agent}/{self.PROJECT}")
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(self.terminals(expect_launch=True), [["--hold", "-e", *argv, str(self.folder)]])

    def test_anything_else_opens_nothing(self):
        for url in (f"moos://dev/claude/{self.OUTSIDE}",          # registered, outside home
                    "moos://dev/claude/0123456789abcdef0124",     # not registered
                    "moos://dev/claude/..%2F..%2Fetc", "moos://dev/claude/../../etc",
                    f"moos://dev/claude/{self.PROJECT}/extra",
                    f"moos://dev/bash/{self.PROJECT}", f"moos://dev/claude/{self.PROJECT.upper()}"):
            with self.subTest(url=url):
                self.machine.log.write_text("")
                self.assertEqual(self.open(url).returncode, 2)
                self.assertEqual(self.terminals(), [])


class MoaiControlButtonTests(unittest.TestCase):
    def setUp(self):
        self.qml = MOAI.read_text(encoding="utf-8")

    def test_control_commands_become_buttons_not_automatic_actions(self):
        self.assertIn("const ctl = /moos-control\\s+(volume", self.qml)
        self.assertIn('return "moos://control/" + parts.join("/")', self.qml)
        self.assertIn("root.launch(root.controlUrl(modelData), root.controlLabel(modelData))",
                      self.qml)
        # The only caller of controlUrl is a button's onClicked: model text never
        # turns into an action on its own.
        callers = [line for line in self.qml.splitlines()
                   if "controlUrl(" in line and "function controlUrl" not in line]
        self.assertTrue(callers)
        self.assertTrue(all("root.launch(root.controlUrl(modelData)" in line for line in callers),
                        callers)
        self.assertNotIn("autoRunControls", self.qml)

    def test_prompt_teaches_the_same_closed_grammar(self):
        self.assertIn("`moos-control volume 40`", self.qml)
        self.assertIn("`moos-control wifi on|off` (Wi-Fi off also asks first", self.qml)

    def test_settings_pages_agree_across_grammar_prompt_control_and_moos_open(self):
        # Review of PR #85: the prompt taught `moos-control settings <page>`, which
        # moos-control did not implement; the button worked and the command did not.
        # The pages are the ONE registry's Mo AI tokens (SPEC D3); Mo AI's text grammar is
        # still a hand copy of them, so it must name exactly those pages.
        import runpy
        pages = set(runpy.run_path(str(CONTROL), run_name="moos_control_pages")["SETTINGS_PAGES"])
        self.assertGreaterEqual(len(pages), 45, "the settings registry was not read")
        grammar = re.search(r"settings\\s\+\(\?:([a-z|-]+)\)", self.qml)
        self.assertIsNotNone(grammar, "Mo AI's control grammar lost its settings pages")
        self.assertEqual(set(grammar.group(1).split("|")), pages)
        start = self.qml.index("settings <page>` for the exact settings page (")
        listed = self.qml[start:self.qml.index(")", start)].split("(", 1)[1]
        listed = re.sub(r'"\s*\+\s*"', "", listed)
        self.assertLessEqual({page.strip() for page in listed.split(",")}, pages)
        opener = OPEN.read_text(encoding="utf-8")
        for page in sorted(pages):
            self.assertRegex(opener, rf"\n\s*settings/{re.escape(page)}\)", page)


if __name__ == "__main__":
    if sys.argv[1:] == ["--native-night-light"]:
        native_night_light()
    else:
        unittest.main(verbosity=2)
