#!/usr/bin/env python3
"""Prove which window movements MoOS Glide animates, on a private native KWin.

Code review of PR #348 (2026-11-30): the first Glide animated every geometry change
that was not an interactive move, so a tablet turned in the hand, the on-screen
keyboard making room, a program growing its own window and leaving fullscreen all
played the arrangement's slide-and-settle.

This starts a private `kwin_wayland --virtual` (its own bus, runtime, HOME and XDG
directories, no service activation), installs the SOURCE effect into the private
data directory with its review-only decision markers switched on, opens real
Wayland client windows and reads each decision Glide makes:

  1. a window moved by a script (as Nasaq, Arrange or a tile move it) glides;
  2. a program resizing its own window (KWin keeps its centre): no glide;
  3. entering and leaving fullscreen: no glide (the old rules bounced the entry);
  4. a window quick-tiled to the right half when the output's scale changes live
     (kscreen-doctor, the path Display Settings uses; a turned tablet re-lays out its
     tiles the same way): no glide while the screens settle;
  5. a negative control: the same file with those three rules disabled glides in
     2, 3 and 4, so the markers prove the rules and not a quiet log.

Software compositor evidence only: no physical display, rotation sensor or owner session.

    python3 scripts/review/glide-native.py
"""
import json
import os
import pathlib
import resource
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "system_files/usr/share/kwin/effects/moos-glide"
QDBUS = "/usr/lib64/qt6/bin/qdbus"

# A crash in a private compositor or client must not reach the owner's crash reporter:
# a one-byte core limit makes the kernel abort a piped core (AGENTS.md).
resource.setrlimit(resource.RLIMIT_CORE, (1, 1))
r = pathlib.Path(tempfile.mkdtemp(prefix="moos-glide-native-"))
print(r, flush=True)
for d in ("home", "runtime", "config", "cache", "data/kwin/effects"):
    (r / d).mkdir(mode=0o700, parents=True)
# Only the named source effects run here, never an installed or user-local copy.
(r / "config/kwinrc").write_text(
    "[Plugins]\nmoos-arrangeEnabled=false\nmoos-nasaqEnabled=false\nmoos-glideEnabled=false\n"
    # Each variant runs alone, loaded explicitly; neither may start with the compositor.
    "moos-glide-fixedEnabled=false\nmoos-glide-oldEnabled=false\n"
    "\n[Effect-moos-glide-fixed]\nReviewMarkers=true\n\n[Effect-moos-glide-old]\nReviewMarkers=true\n")
(r / "bus.conf").write_text(
    "<busconfig><type>session</type><listen>unix:path=" + str(r / "bus") + "</listen><auth>EXTERNAL</auth>"
    '<policy context="default"><allow send_destination="*"/><allow receive_sender="*"/><allow own="*"/>'
    "</policy></busconfig>")
env = {k: v for k, v in os.environ.items()
       if not k.startswith(("WAYLAND", "DBUS", "XDG_", "QT_", "DISPLAY", "KDE", "PLASMA", "QML", "KSCREEN"))}
env.update(HOME=str(r / "home"), XDG_RUNTIME_DIR=str(r / "runtime"), XDG_CONFIG_HOME=str(r / "config"),
           XDG_CACHE_HOME=str(r / "cache"), XDG_DATA_HOME=str(r / "data"), XDG_CONFIG_DIRS=str(r / "config"),
           DBUS_SESSION_BUS_ADDRESS="unix:path=" + str(r / "bus"), WAYLAND_DISPLAY="wayland-glide-native",
           QT_QPA_PLATFORM="wayland", LIBGL_ALWAYS_SOFTWARE="1", KWIN_WAYLAND_NO_PERMISSION_CHECKS="1",
           KWIN_COMPOSE="O2", QT_QUICK_BACKEND="software", LANG="C.UTF-8",
           KSCREEN_BACKEND="KWayland", KSCREEN_BACKEND_INPROCESS="1",
           QT_FORCE_STDERR_LOGGING="1", QT_LOGGING_TO_CONSOLE="1")
procs = []


def install(effect_id: str, disable_rules: bool) -> None:
    target = r / "data/kwin/effects" / effect_id
    shutil.copytree(PACKAGE, target)
    meta = json.loads((target / "metadata.json").read_text())
    meta["KPlugin"]["Id"] = effect_id
    (target / "metadata.json").write_text(json.dumps(meta))
    if disable_rules:
        code = target / "contents/code/main.js"
        text = code.read_text()
        old = text
        for rule, off in (('return "screens-changing";', "/* disabled for the negative control */"),
                          ('return "leaving-fullscreen";', "/* disabled for the negative control */"),
                          ('return "anchored-resize";', "/* disabled for the negative control */"),
                          (': "resize-in-place";', ': "";')):
            if text.count(rule) != 1:
                raise RuntimeError("cannot build the old-rules negative: " + rule)
            text = text.replace(rule, off)
        if text == old:
            raise RuntimeError("the negative control changed nothing")
        code.write_text(text)


def qdbus(*args):
    return subprocess.run([QDBUS, *args], env=env, text=True, capture_output=True, timeout=8)


def script(name, source):
    path = r / (name + ".js")
    path.write_text(source)
    out = qdbus("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.loadScript", str(path), name)
    if out.returncode:
        raise RuntimeError(out.stderr)
    qdbus("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.start")
    time.sleep(0.4)


def client(title, actions):
    """A real Wayland window; `actions` are (delay ms, Python statement on `w`)."""
    path = r / (title + ".py")
    timers = "".join(f"QTimer.singleShot({delay}, lambda: {statement})\n" for delay, statement in actions)
    path.write_text(
        "from PySide6.QtWidgets import QApplication, QWidget\n"
        "from PySide6.QtGui import QGuiApplication\n"
        "from PySide6.QtCore import QTimer\n"
        "a = QApplication([])\n"
        "QGuiApplication.setDesktopFileName('org.moos.test.glide')\n"
        f"w = QWidget(); w.setWindowTitle({title!r}); w.resize(460, 320); w.show()\n"
        + timers + "a.exec()\n")
    proc = subprocess.Popen([sys.executable, str(path)], env=env,
                            stdout=(r / (title + ".log")).open("w"), stderr=subprocess.STDOUT)
    procs.append(proc)
    return proc


def log_lines():
    return (r / "kwin.log").read_text(errors="replace").splitlines()


details = []


def decisions(title, after):
    found = []
    for line in log_lines()[after:]:
        if "MOOS_GLIDE " in line:
            item = json.loads(line.split("MOOS_GLIDE ", 1)[1])
            if item.get("caption") == title:
                found.append(item["decision"])
                details.append(item)
    return found


def effect_loaded(effect_id):
    out = qdbus("org.kde.KWin", "/Effects", "org.kde.kwin.Effects.isEffectLoaded", effect_id)
    return out.stdout.strip() == "true"


def kscreen(*args):
    tool = shutil.which("kscreen-doctor")
    if not tool:
        return None
    return subprocess.run([tool, *args], env=env, text=True, capture_output=True, timeout=20)


def run(variant, effect_id):
    out = qdbus("org.kde.KWin", "/Effects", "org.kde.kwin.Effects.loadEffect", effect_id)
    time.sleep(0.8)
    if not effect_loaded(effect_id):
        raise RuntimeError(f"KWin did not load {effect_id}: {out.stdout} {out.stderr}")
    tag = variant.upper()
    result = {"variant": variant}

    # 1. A script moves a window, as an arrangement does.
    moved = f"GLIDE_{tag}_moved"
    client(moved, [])
    time.sleep(1.8)
    mark = len(log_lines())
    script("move_" + variant, "for (const w of workspace.windowList()) if (w.caption === " + json.dumps(moved)
           + ") w.frameGeometry = {x: 700, y: 360, width: 460, height: 320};")
    time.sleep(0.8)
    result["moved"] = decisions(moved, mark)

    # 2. The program grows its own window.
    grown = f"GLIDE_{tag}_grown"
    mark = len(log_lines())
    client(grown, [(2500, "w.resize(760, 520)")])
    time.sleep(4.0)
    result["grown"] = decisions(grown, mark)

    # 3. Fullscreen and back.
    full = f"GLIDE_{tag}_full"
    mark = len(log_lines())
    client(full, [(2500, "w.showFullScreen()"), (4500, "w.showNormal()")])
    time.sleep(6.0)
    result["full"] = decisions(full, mark)

    # 4. A window tiled to the right half, then the output's scale changes, as a turned
    #    tablet or a new monitor does: KWin lays the tile out again on the changed screen.
    tiled = f"GLIDE_{tag}_tiled"
    client(tiled, [])
    time.sleep(1.8)
    script("tile_" + variant, "for (const w of workspace.windowList()) if (w.caption === " + json.dumps(tiled)
           + ") { workspace.activeWindow = w; workspace.slotWindowQuickTileRight(); }")
    time.sleep(1.0)
    outputs = kscreen("--json")
    names = []
    if outputs is not None and outputs.returncode == 0:
        try:
            names = [o["name"] for o in json.loads(outputs.stdout).get("outputs", []) if o.get("enabled")]
        except ValueError:
            names = []
    result["outputs"] = names
    if names:
        mark = len(log_lines())
        scale = "1.25" if variant == "fixed" else "1"
        change = kscreen(f"output.{names[0]}.scale.{scale}")
        result["scaleChange"] = {"code": change.returncode, "stderr": change.stderr[-300:]}
        time.sleep(1.2)
        result["screens"] = {title: decisions(title, mark) for title in (moved, grown, full, tiled)}
    qdbus("org.kde.KWin", "/Effects", "org.kde.kwin.Effects.unloadEffect", effect_id)
    for proc in list(procs):
        if proc.args and "GLIDE_" + tag in str(proc.args[-1]) and proc.poll() is None:
            proc.terminate()
    time.sleep(1.0)
    return result


try:
    install("moos-glide-fixed", disable_rules=False)
    install("moos-glide-old", disable_rules=True)
    bus = subprocess.Popen(["dbus-daemon", "--nofork", "--config-file=" + str(r / "bus.conf")], env=env,
                           stdout=(r / "bus.log").open("w"), stderr=subprocess.STDOUT)
    procs.append(bus)
    time.sleep(0.3)
    kwin = subprocess.Popen(["kwin_wayland", "--virtual", "--width", "1280", "--height", "800",
                             "--socket", env["WAYLAND_DISPLAY"], "--no-lockscreen", "--no-kactivities"],
                            env=env, stdout=(r / "kwin.log").open("w"), stderr=subprocess.STDOUT)
    procs.append(kwin)
    for _ in range(100):
        if (r / "runtime" / env["WAYLAND_DISPLAY"]).is_socket():
            break
        if kwin.poll() is not None:
            raise RuntimeError("KWin exited " + str(kwin.returncode))
        time.sleep(0.1)
    else:
        raise RuntimeError("no private Wayland socket")
    time.sleep(0.8)

    fixed = run("fixed", "moos-glide-fixed")
    old = run("old", "moos-glide-old")
    errors = [ln for ln in log_lines() if "moos-glide" in ln and ("rror" in ln or "TypeError" in ln)]
    print(json.dumps({"fixed": fixed, "old": old, "errors": errors}, indent=1), flush=True)

    assert "glide" in fixed["moved"], fixed
    assert fixed["grown"] and "glide" not in fixed["grown"], fixed
    assert {"resize-in-place", "anchored-resize"} & set(fixed["grown"]), fixed
    assert fixed["full"] and "glide" not in fixed["full"], fixed
    assert "glide" in old["moved"], old
    assert "glide" in old["grown"], "the negative control must glide when a program grows its window"
    assert "glide" in old["full"], "the negative control must glide when leaving fullscreen"
    screens = "not measured: kscreen-doctor could not reach the private compositor"
    if fixed.get("screens") is not None:
        changed = fixed["screens"]["GLIDE_FIXED_tiled"]
        assert changed and "glide" not in changed and "screens-changing" in changed, fixed["screens"]
        assert "glide" in old["screens"]["GLIDE_OLD_tiled"], \
            "the negative control must glide while the screens settle: " + json.dumps(old["screens"])
        screens = "measured"
    assert not errors, errors
    receipt = {"result": "PASS", "fixed": fixed, "old": old, "screenChange": screens,
               "scope": "private virtual KWin 6.8, native Wayland clients; no physical display, "
                        "rotation sensor or owner session"}
    (r / "result.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"result": "PASS", "screenChange": screens}), flush=True)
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
