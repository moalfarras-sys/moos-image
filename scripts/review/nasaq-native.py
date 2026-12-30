#!/usr/bin/env python3
"""Prove Nasaq's snap layouts, Snap Assist and memory on a private native KWin.

Owner steering, 2026-11-29: "two, three or four sections; I choose which program
goes into which section, not the system; make it smart, with memory, and let me
make shortcuts for programs that work together."

This starts a private `kwin_wayland --virtual` (its own bus, runtime, HOME and XDG
directories, no service activation), loads the SOURCE declarative script and the
source org.moos.ui module, opens real Wayland client windows with their own
desktop file names, and drives the actual surfaces with real pointer events through the private
compositor's EIS endpoint (the libei client Mawj uses), never a host input device.
KWin gives a script's window no keyboard focus (InternalWindow::acceptsFocus), so
the surfaces are pointer/touch surfaces and their positions come from review-only
markers that the private configuration switches on:

  1. Meta+Z's registered action opens the picker for the active window (picture);
  2. a click chooses "halves", left section; Snap Assist offers the other windows,
     and a click places the first offer on the right (pictures);
  3. KWin's own custom tiles hold both windows (window.tile), at the padded halves;
  4. the memory file holds the group by desktop file name, never a window title;
  5. closing and reopening the partner restores the remembered halves by itself;
  6. "Three columns" fills three sections, the other two through Snap Assist;
  8. a real title-bar drag towards the top reveals the layout strip, and releasing over
     a strip section tiles the window there and opens Snap Assist (pictures);
  9. four windows fill "Quarters", then "Main and two" keeps the main window and the two
     chosen ones while the unchosen fourth is released, never left stacked in a section;
  7. a negative control: the same source with RememberGroups forced off records
     nothing and does not restore;
 10. a second window of a program already in the restored group, opened after the
     restore settled, rearranges nothing, and the automatic restore is not a use;
 11. closing a placed window while Snap Assist still offers a section leaves no
     memory of the unfinished arrangement;
 12. on two monitors, a window carried to the top of the second one gets that
     monitor's strip and is tiled there; the same drag with the old strip (fixed to
     the first monitor) never shows one.

--fit WIDTH HEIGHT ar|en tests six saved groups inside a private seat.
NASAQ_PACKAGE=<dir> runs the same proof against another package (an old-source control).

Software compositor evidence only: no physical display, touch or owner session.

    python3 scripts/review/nasaq-native.py [--keep]
"""
import json
import os
import pathlib
import resource
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
PACKAGE = pathlib.Path(os.environ.get("NASAQ_PACKAGE") or ROOT / "system_files/usr/share/kwin/scripts/moos-nasaq")
QML_SOURCE = ROOT / "system_files/usr/lib64/qt6/qml"
QDBUS = "/usr/lib64/qt6/bin/qdbus"

# A crash in a private compositor or client must not reach the owner's crash reporter:
# a one-byte core limit makes the kernel abort a piped core (AGENTS.md).
resource.setrlimit(resource.RLIMIT_CORE, (1, 1))
r = pathlib.Path(tempfile.mkdtemp(prefix="moos-nasaq-native-"))
print(r, flush=True)
for d in ("home", "runtime", "config", "cache", "data"):
    (r / d).mkdir(mode=0o700)
# The signed host may install enabled copies; only the named source runs here.
(r / "config/kwinrc").write_text("[Plugins]\nmoos-arrangeEnabled=false\nmoos-nasaqEnabled=false\nmoos-glideEnabled=false\n"
                                "\n[Script-nasaq_on]\nReviewMarkers=true\n\n[Script-nasaq_off]\nReviewMarkers=true\n"
                                "\n[Script-nasaq_two]\nReviewMarkers=true\n\n[Script-nasaq_two_old]\nReviewMarkers=true\n")
(r / "bus.conf").write_text(
    "<busconfig><type>session</type><listen>unix:path=" + str(r / "bus") + "</listen><auth>EXTERNAL</auth>"
    '<policy context="default"><allow send_destination="*"/><allow receive_sender="*"/><allow own="*"/>'
    "</policy></busconfig>")
env = {k: v for k, v in os.environ.items()
       if not k.startswith(("WAYLAND", "DBUS", "XDG_", "QT_", "DISPLAY", "KDE", "PLASMA", "QML"))}
env.update(HOME=str(r / "home"), XDG_RUNTIME_DIR=str(r / "runtime"), XDG_CONFIG_HOME=str(r / "config"),
           XDG_CACHE_HOME=str(r / "cache"), XDG_DATA_HOME=str(r / "data"), XDG_CONFIG_DIRS=str(r / "config"),
           DBUS_SESSION_BUS_ADDRESS="unix:path=" + str(r / "bus"), WAYLAND_DISPLAY="wayland-nasaq-native",
           QT_QPA_PLATFORM="wayland", LIBGL_ALWAYS_SOFTWARE="1", KWIN_WAYLAND_NO_PERMISSION_CHECKS="1",
           KWIN_COMPOSE="O2", QT_QUICK_BACKEND="software", LANG="C.UTF-8",
           QML_IMPORT_PATH=str(QML_SOURCE), QT_FORCE_STDERR_LOGGING="1", QT_LOGGING_TO_CONSOLE="1")
procs = []
fit = sys.argv[1:2] == ["--fit"]
width, height = 1280, 800
if fit:
    from PySide6.QtCore import QSettings
    width, height = map(int, sys.argv[2:4])
    assert 360 <= width <= 2560 and 480 <= height <= 1800 and sys.argv[4] in ("ar", "en")
    env["LC_ALL"] = "ar_SA.UTF-8" if sys.argv[4] == "ar" else "C.UTF-8"
    env["LANGUAGE"] = sys.argv[4]
    env["LANG"] = env["LC_ALL"]
    settings = QSettings(str(r / "data/moos/nasaq/memory.conf"), QSettings.IniFormat)
    groups = [{"key": f"a{i}|b{i}", "layout": "halves", "uses": 2, "pinned": True,
               "last": int(time.time()*1000) - i,
               "apps": [{"app": f"a{i}", "zone": 0}, {"app": f"b{i}", "zone": 1}]}
              for i in range(6)]
    settings.setValue("Memory/groups", json.dumps(groups))
    settings.sync()
    assert settings.status() == QSettings.NoError


def qdbus(*args):
    return subprocess.run([QDBUS, *args], env=env, text=True, capture_output=True, timeout=8)


SCRIPTS_LOADED = [0]


def script(name, source):
    # KWin refuses a second script with a loaded name and returns no error, so a repeated
    # helper (activating the same window twice) would silently do nothing: number them all.
    SCRIPTS_LOADED[0] += 1
    name = f"{name}_{SCRIPTS_LOADED[0]}"
    path = r / (name + ".js")
    path.write_text(source)
    out = qdbus("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.loadScript", str(path), name)
    if out.returncode:
        raise RuntimeError(out.stderr)
    qdbus("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.start")
    time.sleep(0.4)


def invoke(action):
    out = qdbus("org.kde.kglobalaccel", "/component/kwin", "org.kde.kglobalaccel.Component.invokeShortcut", action)
    if out.returncode:
        raise RuntimeError(out.stderr)


def window(title, app):
    client = r / (title + ".py")
    client.write_text(
        "from PySide6.QtWidgets import QApplication, QWidget\n"
        "from PySide6.QtGui import QGuiApplication\n"
        "a = QApplication([])\n"
        f"QGuiApplication.setDesktopFileName({app!r})\n"
        f"w = QWidget(); w.setWindowTitle({title!r}); w.resize(460, 320); w.show()\n"
        "a.exec()\n")
    proc = subprocess.Popen([sys.executable, str(client)], env=env,
                            stdout=(r / (title + ".log")).open("w"), stderr=subprocess.STDOUT)
    procs.append(proc)
    time.sleep(1.5)
    return proc


READ = ('const out = workspace.windowList().filter(w => /^NASAQ_/.test(w.caption)).map(w => {'
        'const g = w.frameGeometry; return {title: w.caption, app: w.desktopFileName, tiled: !!w.tile,'
        'g: [Math.round(g.x), Math.round(g.y), Math.round(g.width), Math.round(g.height)]}; });'
        'console.info("NASAQ_READ_{tag} " + JSON.stringify(out));')


def read(tag):
    script("read_" + tag, READ.replace("{tag}", tag))
    for line in reversed((r / "kwin.log").read_text(errors="replace").splitlines()):
        if "NASAQ_READ_" + tag + " " in line:
            return {w["title"]: w for w in json.loads(line.split("NASAQ_READ_" + tag + " ", 1)[1])}
    raise RuntimeError("no geometry for " + tag)


def activate(title):
    script("activate_" + title, "for (const w of workspace.windowList()) if (w.caption === "
           + json.dumps(title) + ") workspace.activeWindow = w;")


def capture(name):
    import dbus
    from PySide6.QtGui import QImage
    session = dbus.bus.BusConnection("unix:path=" + str(r / "bus"))
    shot = dbus.Interface(session.get_object("org.kde.KWin", "/org/kde/KWin/ScreenShot2"), "org.kde.KWin.ScreenShot2")
    rd, wr = os.pipe()
    try:
        meta = shot.CaptureActiveScreen({"native-resolution": True, "include-cursor": False}, dbus.types.UnixFd(wr))
    finally:
        os.close(wr)
    data = bytearray()
    with os.fdopen(rd, "rb") as fh:
        while chunk := fh.read(1 << 20):
            data += chunk
    w, h, stride, fmt = (int(meta[k]) for k in ("width", "height", "stride", "format"))
    QImage(bytes(data), w, h, stride, QImage.Format(fmt)).copy().save(str(r / name))
    return str(r / name)


def memory():
    path = r / "data/moos/nasaq/memory.conf"
    if not path.exists():
        return []
    import configparser
    raw = path.read_text()
    for line in raw.splitlines():
        if line.startswith("groups="):
            value = line.split("=", 1)[1]
            # QSettings escapes the JSON as a quoted string with \" escapes.
            if value.startswith('"') and value.endswith('"'):
                value = value[1:-1].replace('\\"', '"').replace("\\\\", "\\")
            return json.loads(value)
    return []


def near(a, b, tolerance=2):
    return all(abs(x - y) <= tolerance for x, y in zip(a, b))


def main(variant):
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    sys.path.insert(0, str(ROOT / "moremote/agent-linux"))
    from mo_remote_eis import EisInput

    source = PACKAGE / "contents/ui/main.qml"
    if variant == "off":
        # The negative control: identical source, memory switched off at its one switch.
        copy = r / "off-package"
        subprocess.run(["cp", "-a", str(PACKAGE), str(copy)], check=True)
        text = (copy / "contents/ui/main.qml").read_text()
        forced = text.replace('if (!setting("RememberGroups", true))', "if (true)")
        if forced == text:
            raise RuntimeError("cannot construct the memory-off negative")
        (copy / "contents/ui/main.qml").write_text(forced)
        source = copy / "contents/ui/main.qml"
    out = qdbus("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.loadDeclarativeScript",
                str(source), "nasaq_" + variant)
    if out.returncode:
        raise RuntimeError(out.stderr)
    qdbus("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.start")
    time.sleep(1.2)

    bus = Gio.DBusConnection.new_for_address_sync(
        "unix:path=" + str(r / "bus"),
        Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
    eis = EisInput(bus, Gio, GLib)
    deadline = time.monotonic() + 8
    while not eis.ready and time.monotonic() < deadline:
        eis.dispatch()
        time.sleep(0.05)
    if not eis.ready:
        raise RuntimeError("the private EIS devices never resumed")

    def park():
        # The pointer rests in a corner, away from the picker, so only the keyboard chooses.
        eis.absolute(0.01, 0.98)
        time.sleep(0.2)

    def click(x, y):
        eis.absolute(x / 1280, y / 800)
        time.sleep(0.25)
        eis.send("NotifyPointerButton", (272, 1), None)
        time.sleep(0.06)
        eis.send("NotifyPointerButton", (272, 0), None)
        time.sleep(0.2)

    def markers(kind, after=0):
        tag = "NASAQ_MARKERS_" + kind + " "
        for _ in range(30):
            lines = [ln for ln in (r / "kwin.log").read_text(errors="replace").splitlines() if tag in ln]
            if len(lines) > after:
                return json.loads(lines[-1].split(tag, 1)[1]), len(lines)
            time.sleep(0.2)
        raise RuntimeError("no " + kind + " markers")

    def pick_layout(layout, zone_fraction_x, seen):
        found, seen = markers("PICKER", seen)
        tile = next(t for t in found["tiles"] if t["layout"] == layout)
        click(tile["x"] + tile["w"] * zone_fraction_x, tile["y"] + tile["h"] / 2)
        return seen

    def drag_to_strip(title, layout, fraction_x, seen):
        frame = read(f"DRAGFROM_{variant.upper()}_" + layout.upper().replace("-", "_") + "_" + str(seen))[title]["g"]
        grab = (frame[0] + frame[2] / 2, frame[1] + 14)
        eis.absolute(grab[0] / 1280, grab[1] / 800)
        time.sleep(0.2)
        eis.send("NotifyPointerButton", (272, 1), None)
        time.sleep(0.15)
        # Travel in steps, as a hand does: KWin starts the move after a few pixels.
        target = (640, 120)
        for step in range(1, 13):
            x = grab[0] + (target[0] - grab[0]) * step / 12
            y = grab[1] + (target[1] - grab[1]) * step / 12
            eis.absolute(x / 1280, y / 800)
            time.sleep(0.05)
        found, seen = markers("STRIP", seen)
        glyph = next(g for g in found["glyphs"] if g["layout"] == layout)
        point = (glyph["x"] + glyph["w"] * fraction_x, glyph["y"] + glyph["h"] / 2)
        for step in range(1, 7):
            x = target[0] + (point[0] - target[0]) * step / 6
            y = target[1] + (point[1] - target[1]) * step / 6
            eis.absolute(x / 1280, y / 800)
            time.sleep(0.05)
        time.sleep(0.4)
        picture = capture(f"{variant}-7-strip.png")
        eis.send("NotifyPointerButton", (272, 0), None)
        time.sleep(1.2)
        return picture, seen

    def pick_offer(seen):
        found, seen = markers("ASSIST", seen)
        first = min(found["offers"], key=lambda o: o["index"])
        click(first["x"] + first["w"] / 2, first["y"] + first["h"] / 2)
        return found, seen

    result = {"variant": variant}
    try:
        tag = variant.upper()
        if fit:
            saved = (r / "data/moos/nasaq/memory.conf").read_bytes()
            window("NASAQ_FIT", "org.moos.test.fit")
            park()
            activate("NASAQ_FIT")
            invoke("Nasaq: Choose layout")
            time.sleep(1)
            capture("start.png")
            first, count = markers("PICKER")
            assert len(first["groups"]) == 6 and len(first["tiles"]) >= 5, first
            print("initial bottom", max(g["y"] + g["h"] for g in first["groups"]), flush=True)
            for tile in first["tiles"]:
                assert 0 <= tile["x"] < tile["x"] + tile["w"] <= width, tile
            last = first
            assert first["rtl"] == (sys.argv[4] == "ar")
            assert first["viewport"]["offset"] == 0
            if first["viewport"]["extent"] > first["viewport"]["height"]:
                eis.absolute(0.5, 0.5)
                time.sleep(.25)
                for _ in range(12):
                    eis.send("NotifyPointerAxis", (0.0, 120.0), None)
                    time.sleep(.07)
                time.sleep(.6)
                capture("end.png")
                last, count = markers("PICKER", count)
            for group in last["groups"]:
                assert 0 <= group["x"] < group["x"] + group["w"] <= width, group
            view = last["viewport"]
            group = last["groups"][-1]
            assert view["offset"] + view["height"] >= view["extent"] - 2, view
            assert 0 <= view["top"] <= group["y"] < group["y"] + group["h"] <= view["top"] + view["height"] <= height, last
            invoke("Nasaq: Choose layout")
            time.sleep(.5)
            invoke("Nasaq: Choose layout")
            time.sleep(.8)
            reopened, _ = markers("PICKER", count)
            assert reopened["viewport"]["offset"] == 0 and len(reopened["groups"]) == 6
            assert (r / "data/moos/nasaq/memory.conf").read_bytes() == saved
            for line in (r / "kwin.log").read_text(errors="replace").splitlines():
                assert "Picker.qml:" not in line, line
            print("FIT PASS", width, height, sys.argv[4], flush=True)
            return last
        opened = {name: window(f"NASAQ_{tag}_{name}", "org.moos.test." + name)
                  for name in ("alpha", "beta", "gamma")}
        park()
        activate(f"NASAQ_{tag}_alpha")
        invoke("Nasaq: Choose layout")
        time.sleep(1.0)
        result["picker"] = capture(f"{variant}-1-picker.png")
        picker_seen = pick_layout("halves", 0.25, 0)    # halves, the left section
        time.sleep(1.2)
        result["assist"] = capture(f"{variant}-2-assist.png")
        offers, assist_seen = pick_offer(0)             # the first offer takes the right section
        result["firstOffers"] = offers
        time.sleep(1.2)
        result["halves"] = capture(f"{variant}-3-halves.png")
        halves = read(f"HALVES_{tag}")
        result["halvesGeometry"] = halves
        result["memoryAfterHalves"] = memory()
        # With no memory yet, Snap Assist offers the top-most window first.
        partner = min(offers["offers"], key=lambda o: o["index"])["app"].rsplit(".", 1)[1]
        result["partner"] = partner
        opened[partner].terminate()
        opened[partner].wait(timeout=5)
        time.sleep(0.8)
        # Move alpha away so a restore is visible, then reopen the partner.
        script("float_" + tag, "for (const w of workspace.windowList()) if (w.caption === "
               + json.dumps(f"NASAQ_{tag}_alpha") + ") { if (w.tile) w.tile.unmanage(w); w.frameGeometry = {x: 300, y: 200, width: 420, height: 300}; }")
        time.sleep(0.6)
        opened[partner] = window(f"NASAQ_{tag}_{partner}", "org.moos.test." + partner)
        time.sleep(1.4)
        result["restored"] = read(f"RESTORED_{tag}")
        result["restoredPicture"] = capture(f"{variant}-4-restored.png")
        result["memoryAfterRestore"] = memory()
        # A second window of a program already in the restored group, after the restore
        # settled (5 s): the screen stays as it is.
        time.sleep(5.5)
        second = window(f"NASAQ_{tag}_alpha2", "org.moos.test.alpha")
        time.sleep(1.4)
        result["afterSecondWindow"] = read(f"SECOND_{tag}")
        second.terminate()
        second.wait(timeout=5)
        time.sleep(0.8)

        # Thirds: Right ×2 walks halves' second section then wide-left's first; walk on
        # to "thirds" (layout 3), its first section, and fill the rest through Snap Assist.
        park()
        activate(f"NASAQ_{tag}_gamma")
        invoke("Nasaq: Choose layout")
        time.sleep(1.0)
        result["pickerThirds"] = capture(f"{variant}-5-picker-thirds.png")
        picker_seen = pick_layout("thirds", 1 / 6, picker_seen)
        time.sleep(1.2)
        _offers, assist_seen = pick_offer(assist_seen)
        time.sleep(1.0)
        _offers, assist_seen = pick_offer(assist_seen)
        time.sleep(1.2)
        result["thirds"] = read(f"THIRDS_{tag}")
        result["thirdsPicture"] = capture(f"{variant}-6-thirds.png")
        result["memoryFinal"] = memory()

        # Drag the beta window by its title bar towards the top and drop it on the
        # right half of "halves" in the strip.
        script("untile_" + tag, "const spots = {alpha: 20, beta: 450, gamma: 880};"
               "for (const w of workspace.windowList()) if (/^NASAQ_/.test(w.caption)) {"
               " if (w.tile) w.tile.unmanage(w);"
               " w.frameGeometry = {x: spots[w.caption.split('_').pop()], y: 420, width: 380, height: 300}; }")
        time.sleep(0.8)
        result["stripPicture"], _seen = drag_to_strip(f"NASAQ_{tag}_beta", "halves", 0.75, 0)
        result["afterDrag"] = read(f"DRAGGED_{tag}")
        result["assistAfterDrag"] = capture(f"{variant}-8-assist-after-drag.png")
        invoke("Nasaq: Choose layout")     # Meta+Z during Snap Assist ends it
        time.sleep(0.6)

        # Quarters with a fourth window, then a different layout over them.
        opened["delta"] = window(f"NASAQ_{tag}_delta", "org.moos.test.delta")
        park()
        activate(f"NASAQ_{tag}_alpha")
        invoke("Nasaq: Choose layout")
        time.sleep(1.0)
        found, picker_seen = markers("PICKER", picker_seen)
        tile = next(t for t in found["tiles"] if t["layout"] == "quarters")
        click(tile["x"] + tile["w"] * 0.25, tile["y"] + tile["h"] * 0.25)
        time.sleep(1.2)
        for _ in range(3):
            _offers, assist_seen = pick_offer(assist_seen)
            time.sleep(1.0)
        result["quarters"] = read(f"QUARTERS_{tag}")
        result["quartersPicture"] = capture(f"{variant}-9-quarters.png")
        park()
        activate(f"NASAQ_{tag}_beta")
        invoke("Nasaq: Choose layout")
        time.sleep(1.0)
        found, picker_seen = markers("PICKER", picker_seen)
        tile = next(t for t in found["tiles"] if t["layout"] == "main-left")
        click(tile["x"] + tile["w"] * 0.3, tile["y"] + tile["h"] * 0.5)
        time.sleep(1.2)
        for _ in range(2):
            _offers, assist_seen = pick_offer(assist_seen)
            time.sleep(1.0)
        result["mainLeft"] = read(f"MAINLEFT_{tag}")
        result["mainLeftPicture"] = capture(f"{variant}-10-main-left.png")

        # "Two and main" for gamma, one section filled through Snap Assist, then that window
        # closes while Snap Assist offers the last section.
        park()
        activate(f"NASAQ_{tag}_gamma")
        invoke("Nasaq: Choose layout")
        time.sleep(1.0)
        found, picker_seen = markers("PICKER", picker_seen)
        tile = next(t for t in found["tiles"] if t["layout"] == "main-right")
        click(tile["x"] + tile["w"] * 0.8, tile["y"] + tile["h"] * 0.5)
        time.sleep(1.2)
        offers, assist_seen = pick_offer(assist_seen)
        time.sleep(1.0)
        _waiting, assist_seen = markers("ASSIST", assist_seen)
        closed = min(offers["offers"], key=lambda o: o["index"])["app"].rsplit(".", 1)[1]
        result["closedDuringAssist"] = closed
        opened[closed].terminate()
        opened[closed].wait(timeout=5)
        time.sleep(1.2)
        result["memoryAfterClose"] = memory()
        result["closePicture"] = capture(f"{variant}-11-closed-during-assist.png")
    finally:
        eis.close()
        qdbus("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.unloadScript", "nasaq_" + variant)
        for proc in list(procs):
            if proc.args and str(proc.args[-1]).endswith(".py") and "NASAQ_" in str(proc.args[-1]) and proc.poll() is None:
                proc.terminate()
        time.sleep(1.0)
    return result


def two_screens(variant, package):
    """A window carried to the top of the second monitor, dropped on its strip."""
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    sys.path.insert(0, str(ROOT / "moremote/agent-linux"))
    from mo_remote_eis import EisInput, ABSOLUTE

    out = qdbus("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.loadDeclarativeScript",
                str(package / "contents/ui/main.qml"), "nasaq_" + variant)
    if out.returncode:
        raise RuntimeError(out.stderr)
    qdbus("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.start")
    time.sleep(1.2)
    bus = Gio.DBusConnection.new_for_address_sync(
        "unix:path=" + str(r / "bus"),
        Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
    eis = EisInput(bus, Gio, GLib)
    deadline = time.monotonic() + 8
    while not eis.ready and time.monotonic() < deadline:
        eis.dispatch()
        time.sleep(0.05)
    if not eis.ready:
        raise RuntimeError("the private EIS devices never resumed")

    def move(gx, gy):
        # The helper's absolute() addresses the first output only; pick the region holding
        # this global point instead (the shipped Remote module is left as it is).
        with eis.lock:
            device = eis.device(ABSOLUTE)
            index = 0
            while True:
                region = eis.lib.ei_device_get_region(device, index)
                if not region:
                    raise RuntimeError(f"no input region holds {gx},{gy}")
                left, top = eis.lib.ei_region_get_x(region), eis.lib.ei_region_get_y(region)
                width, height = eis.lib.ei_region_get_width(region), eis.lib.ei_region_get_height(region)
                if left <= gx < left + width and top <= gy < top + height:
                    eis.lib.ei_device_pointer_motion_absolute(device, float(gx), float(gy))
                    eis.frame(device)
                    return
                index += 1

    def strip_lines():
        return [ln for ln in (r / "kwin.log").read_text(errors="replace").splitlines()
                if "NASAQ_MARKERS_STRIP " in ln]

    def strip_markers(after):
        # Only a strip shown during this drag counts, never an earlier variant's line.
        for _ in range(15):
            lines = strip_lines()
            if len(lines) > after:
                return json.loads(lines[-1].split("NASAQ_MARKERS_STRIP ", 1)[1])
            time.sleep(0.2)
        return None

    tag = variant.upper()
    result = {"variant": variant}
    proc = None
    try:
        script("screens_" + variant, 'console.info("NASAQ_SCREENS_' + tag + ' " + JSON.stringify('
               "workspace.screens.map(s => { const g = s.geometry; return [g.x, g.y, g.width, g.height]; })));")
        line = next(ln for ln in reversed((r / "kwin.log").read_text(errors="replace").splitlines())
                    if "NASAQ_SCREENS_" + tag + " " in ln)
        screens = sorted(json.loads(line.split("NASAQ_SCREENS_" + tag + " ", 1)[1]))
        result["screens"] = screens
        if len(screens) != 2:
            raise RuntimeError("the private compositor did not make two outputs: " + json.dumps(screens))
        first, second = screens
        title = f"NASAQ_{tag}_carried"
        proc = window(title, "org.moos.test.carried")
        script("place_" + variant, "for (const w of workspace.windowList()) if (w.caption === " + json.dumps(title)
               + ") w.frameGeometry = {x: " + str(first[0] + 300) + ", y: 420, width: 380, height: 300};")
        time.sleep(0.6)
        frame = read("CARRY_FROM_" + tag)[title]["g"]
        shown_before = len(strip_lines())
        grab = (frame[0] + frame[2] / 2, frame[1] + 14)
        move(*grab)
        time.sleep(0.2)
        eis.send("NotifyPointerButton", (272, 1), None)
        time.sleep(0.15)
        target = (second[0] + second[2] / 2, second[1] + 120)
        for step in range(1, 25):
            move(grab[0] + (target[0] - grab[0]) * step / 24, grab[1] + (target[1] - grab[1]) * step / 24)
            time.sleep(0.05)
        found = strip_markers(shown_before)
        result["strip"] = found
        if found:
            glyph = next(g for g in found["glyphs"] if g["layout"] == "halves")
            point = (glyph["x"] + glyph["w"] * 0.75, glyph["y"] + glyph["h"] / 2)
            for step in range(1, 7):
                move(target[0] + (point[0] - target[0]) * step / 6, target[1] + (point[1] - target[1]) * step / 6)
                time.sleep(0.05)
            time.sleep(0.4)
            result["stripPicture"] = capture(f"{variant}-12-second-monitor-strip.png")
        eis.send("NotifyPointerButton", (272, 0), None)
        time.sleep(1.2)
        result["after"] = read("CARRY_AFTER_" + tag)[title]
    finally:
        eis.close()
        qdbus("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.unloadScript", "nasaq_" + variant)
        if proc and proc.poll() is None:
            proc.terminate()
        time.sleep(0.8)
    return result


def start_kwin(outputs):
    command = ["kwin_wayland", "--virtual", "--width", str(width), "--height", str(height),
               "--socket", env["WAYLAND_DISPLAY"], "--no-lockscreen", "--no-kactivities"]
    if outputs > 1:
        command[4:4] = ["--output-count", str(outputs)]
    process = subprocess.Popen(command, env=env, stdout=(r / "kwin.log").open("w"), stderr=subprocess.STDOUT)
    procs.append(process)
    for _ in range(100):
        if (r / "runtime" / env["WAYLAND_DISPLAY"]).is_socket():
            break
        if process.poll() is not None:
            raise RuntimeError("KWin exited " + str(process.returncode))
        time.sleep(0.1)
    else:
        raise RuntimeError("no private Wayland socket")
    time.sleep(0.8)
    return process


def stop_kwin(process, keep_log):
    process.terminate()
    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
    (r / "kwin.log").rename(r / keep_log)
    for _ in range(50):
        if not (r / "runtime" / env["WAYLAND_DISPLAY"]).exists():
            break
        time.sleep(0.1)


try:
    bus = subprocess.Popen(["dbus-daemon", "--nofork", "--config-file=" + str(r / "bus.conf")], env=env,
                           stdout=(r / "bus.log").open("w"), stderr=subprocess.STDOUT)
    procs.append(bus)
    time.sleep(0.3)
    kwin = start_kwin(1)

    on = main("on")
    if fit:
        raise SystemExit(0)
    errors = [ln for ln in (r / "kwin.log").read_text(errors="replace").splitlines()
              if ("moos-nasaq" in ln and ("warn" in ln.lower() or "error" in ln.lower()))
              or "nasaq_on" in ln and "failed" in ln.lower()
              or (".qml:" in ln and ("Error" in ln or "TypeError" in ln or "ReferenceError" in ln))]
    tagged = {k: v for k, v in on.items()}
    h = on["halvesGeometry"]
    partner = on["partner"]
    left, right = h["NASAQ_ON_alpha"], h["NASAQ_ON_" + partner]
    assert left["tiled"] and right["tiled"], h
    assert near(left["g"], [8, 8, 628, 784]) and near(right["g"], [644, 8, 628, 784]), h
    remembered = on["memoryAfterHalves"]
    assert len(remembered) == 1 and remembered[0]["layout"] == "halves", remembered
    assert sorted(a["app"] for a in remembered[0]["apps"]) == sorted(
        ["org.moos.test.alpha", "org.moos.test." + partner]), remembered
    assert {a["app"]: a["zone"] for a in remembered[0]["apps"]}["org.moos.test.alpha"] == 0, remembered
    assert "NASAQ" not in json.dumps(remembered), "a window title reached the memory file"
    restored = on["restored"]
    assert restored["NASAQ_ON_alpha"]["tiled"] and near(restored["NASAQ_ON_alpha"]["g"], [8, 8, 628, 784]), restored
    assert near(restored["NASAQ_ON_" + partner]["g"], [644, 8, 628, 784]), restored
    thirds = sorted(w["g"] for w in on["thirds"].values() if w["tiled"])
    assert len(thirds) == 3 and all(abs(g[2] - 416) <= 3 for g in thirds), on["thirds"]

    # The negative control starts from an empty memory, as a fresh account would.
    (r / "data/moos/nasaq/memory.conf").unlink(missing_ok=True)
    dragged = on["afterDrag"]["NASAQ_ON_beta"]
    assert dragged["tiled"] and near(dragged["g"], [644, 8, 628, 784]), on["afterDrag"]
    quarters = sorted(tuple(w["g"]) for w in on["quarters"].values() if w["tiled"])
    assert len(quarters) == 4 and all(near(g[2:], [628, 388]) for g in quarters), on["quarters"]
    assert len({g[:2] for g in quarters}) == 4, on["quarters"]
    main_left = on["mainLeft"]
    tiled = sorted(tuple(w["g"]) for w in main_left.values() if w["tiled"])
    assert len(tiled) == 3, main_left
    assert near(main_left["NASAQ_ON_beta"]["g"], [8, 8, 756, 784]), main_left
    assert all(near(g[2:], [500, 388]) for g in tiled if g[0] > 700), main_left
    assert len({g for g in tiled}) == 3, "two windows share one section"
    # The 2026-11-30 review findings are collected, so one old-source run shows each of them.
    problems = []
    second = on["afterSecondWindow"]
    if not (second["NASAQ_ON_alpha"]["tiled"] and near(second["NASAQ_ON_alpha"]["g"], [8, 8, 628, 784])
            and not second["NASAQ_ON_alpha2"]["tiled"]):
        problems.append("a second window of a grouped program rearranged the screen: " + json.dumps(second))
    if [g.get("uses") for g in on["memoryAfterRestore"]] != [1]:
        problems.append("an automatic restore counted as a use: " + json.dumps(on["memoryAfterRestore"]))
    if any(g["layout"] == "main-right" for g in on["memoryAfterClose"]):
        problems.append("a window closed during Snap Assist was remembered: " + json.dumps(on["memoryAfterClose"]))
    off = main("off")
    assert off["memoryAfterHalves"] == [] and off["memoryFinal"] == [], off["memoryFinal"]
    assert not near(off["restored"]["NASAQ_OFF_alpha"]["g"], [8, 8, 628, 784]), off["restored"]
    assert on["thirds"] and off["halvesGeometry"]["NASAQ_OFF_alpha"]["tiled"], off["halvesGeometry"]

    # Two monitors: a fresh private compositor with two outputs, the fixed strip and a copy
    # whose strip stays on the first monitor (the code before the 2026-11-30 review).
    stop_kwin(kwin, "kwin-one-output.log")
    kwin = start_kwin(2)
    fixed_two = two_screens("two", PACKAGE)
    old_two_package = r / "two-old-package"
    subprocess.run(["cp", "-a", str(PACKAGE), str(old_two_package)], check=True)
    strip_qml = old_two_package / "contents/ui/DragStrip.qml"
    text = strip_qml.read_text()
    pinned = text.replace("        if (under && under !== output)\n            retarget(under)\n", "")
    if pinned == text and "retarget(" in text:
        raise RuntimeError("cannot construct the first-monitor-only strip")
    strip_qml.write_text(pinned)
    old_two = two_screens("two_old", old_two_package)
    errors += [ln for ln in (r / "kwin.log").read_text(errors="replace").splitlines()
               if ("moos-nasaq" in ln and ("warn" in ln.lower() or "error" in ln.lower()))
               or (".qml:" in ln and ("Error" in ln or "TypeError" in ln or "ReferenceError" in ln))]
    right = fixed_two["screens"][1]
    if not (fixed_two["strip"] and all(g["x"] >= right[0] for g in fixed_two["strip"]["glyphs"])
            and fixed_two["after"]["tiled"]
            and near(fixed_two["after"]["g"], [right[0] + 644, right[1] + 8, 628, 784])):
        problems.append("the second monitor got no strip or no tile: " + json.dumps(fixed_two))
    assert old_two["strip"] is None and not old_two["after"]["tiled"], old_two
    if problems:
        print("NASAQ FAILED\n" + "\n".join(problems), flush=True)
        raise SystemExit(1)

    receipt = {"result": "PASS", "on": on, "off": off, "twoMonitors": fixed_two,
               "twoMonitorsOldStrip": old_two, "scriptErrors": errors,
               "scope": "private virtual KWin 6.8, native Wayland clients, private EIS keyboard; "
                        "no physical display, touch or owner session"}
    (r / "result.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"result": "PASS", "pictures": sorted(str(p) for p in r.glob("*.png")),
                      "scriptErrors": errors}, indent=2), flush=True)
finally:
    for proc in reversed(procs):
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    print("EVIDENCE " + str(r), flush=True)
