#!/usr/bin/env python3
"""Open every bundled MoOS app on a private KWin and capture what it draws.

    python3 scripts/review/apps-native.py OUT_DIR [--look org.moos.ui2] [--lang ar|en]
        [--logical 1280x800] [--scale 1.0] [--app store --app settings ...] [--source]
        [--settle 6] [--timeout 45]

WHY THIS EXISTS

The owner asked that every app MoOS ships share one visual identity. That is a
property of pixels across apps, and no gate looked at more than one app at a
time. This harness puts the bundled apps side by side under one look and one
language, and writes a contact sheet that shows them together.

HOW IT STAYS OFF THE OWNER'S DESKTOP

Each app starts through its installed launcher, as its menu entry starts it. It
runs inside bubblewrap with no network, a private HOME and XDG tree, and a
private session bus with no service activation. There is no system bus, and the
owner's runtime directory is hidden. So no app can reach the owner's Remote,
assistant gateway, portal or polkit agent. A private `kwin_wayland --virtual`
shows the windows, and KWin's ScreenShot2 captures each one with its
decoration. The compositor and every app run with a one-byte core limit.

--source binds this tree's app QML, launchers, the community client and the org.moos
QML modules over the installed ones, so a change can be reviewed before it is built. Natively
compiled parts always come from the installed image: Settings KCMs, MoPlayer
and the Mira runtime.

WHAT IT IS NOT

Software rendering, a virtual output and every app in its first-run state. This
is review evidence for composition, palette, typography and RTL. It is never
evidence of input, performance, a GPU or a signed installation. result.json
records each app's windows, the seconds to its first window, and the QML
complaints from its log.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILES = ROOT / "system_files"
QML = Path("/usr/lib64/qt6/qml")
QDBUS = "/usr/lib64/qt6/bin/qdbus"
SOCKET = "wayland-apps"

# Every bundled app with a window of its own, started as its menu entry starts it.
# Left out on purpose:
#   - Mo PC Remote and Fast Remote: the owner's only screen on Oracle, with their own review tools.
#   - The installer: it refuses outside a live boot.
#   - App Drop and Run Foreign: they need a file and open an install confirmation.
#   - The URL handler: it has no window.
APPS: dict[str, list[str]] = {
    "store": ["moos-store"],
    "welcome": ["moos-welcome"],
    "assistant": ["moai"],
    "settings": ["moos-settings"],
    "appearance": ["moos-settings", "--section=appearance"],
    "update": ["moos-settings", "--section=update"],
    "recovery": ["moos-settings", "--section=recovery"],
    "whats-new": ["moos-settings", "--section=whats-new"],
    "player": ["moplayer"],
    "community": ["moos-community"],
}

# The shapes a QML or Python failure takes in an app's log; `<file>.qml:<line>:` is the
# generic shape every QML diagnostic carries.
COMPLAINT = re.compile(
    r"ReferenceError|TypeError|SyntaxError|Unable to assign|Cannot assign|Cannot read propert"
    r"|is not a type|is not defined|is not installed|Binding loop|Failed to load|File not found"
    r"|Traceback|\.qml:\d+:")


def no_core() -> None:
    """A private process that crashes must not leave a core with the host collector."""
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (1, 1))


def look_profile(look: str) -> dict:
    data = json.loads((FILES / "usr/share/moos/theme-profiles.json").read_text(encoding="utf-8"))
    for entry in data["profiles"]:
        if entry.get("id") == look:
            return entry
    raise SystemExit(f"unknown look {look!r}; see system_files/usr/share/moos/theme-profiles.json")


def write_look(cfg: Path, look_id: str, look: dict) -> None:
    """The keys applying a Global Theme writes, in the private account only."""
    scheme = look["scheme"]
    colors = FILES / f"usr/share/color-schemes/{scheme}.colors"
    if not colors.is_file():
        colors = Path(f"/usr/share/color-schemes/{scheme}.colors")
    (cfg / "kdeglobals").write_text(
        colors.read_text(encoding="utf-8")
        + f"\n[General]\nColorScheme={scheme}\n"
        f"[KDE]\nLookAndFeelPackage={look_id}\nAnimationDurationFactor=0\n"
        f"[Icons]\nTheme={look['icons']}\n", encoding="utf-8")
    (cfg / "plasmarc").write_text(f"[Theme]\nname={look['style']}\n", encoding="utf-8")
    # Blur stays off: a software compositor is the low tier, which MoOS draws opaque.
    (cfg / "kwinrc").write_text(
        "[org.kde.kdecoration2]\nlibrary=org.kde.kwin.aurorae.v2\n"
        f"theme=__aurorae__svg__{look['decoration']}\n"
        "[Plugins]\nblurEnabled=false\n", encoding="utf-8")


def write_output(cfg: Path, logical: tuple[int, int], scale: float) -> None:
    """KWin takes the scale from its output config, not from --scale (window-frames-native.py)."""
    width, height = round(logical[0] * scale), round(logical[1] * scale)
    (cfg / "kwinoutputconfig.json").write_text(json.dumps([
        {"name": "outputs", "data": [{"connectorName": "Virtual-0", "scale": scale,
                                      "mode": {"basic": {"width": width, "height": height,
                                                         "refreshRate": 60000}, "flags": 1},
                                      "transform": "Normal", "overscan": 0, "rgbRange": "Automatic",
                                      "vrrPolicy": "Never"}]},
        {"name": "setups", "data": [{"lidClosed": False, "outputs": [
            {"enabled": True, "outputIndex": 0, "position": {"x": 0, "y": 0}, "priority": 1,
             "replicationSource": ""}]}]}]), encoding="utf-8")


def source_binds(argv0s: set[str]) -> list[str]:
    """Bind this tree's QML apps, their launchers and the org.moos modules over the image's."""
    binds = ["--ro-bind", str(FILES / "usr/share/moos/apps"), "/usr/share/moos/apps"]
    for src in sorted(p for p in (FILES / "usr/lib64/qt6/qml/org/moos").iterdir() if p.is_dir()):
        if (QML / "org/moos" / src.name).is_dir():
            binds += ["--ro-bind", str(src), str(QML / "org/moos" / src.name)]
    for name in sorted(argv0s):
        launcher = FILES / "usr/bin" / name
        if launcher.is_file() and Path("/usr/bin", name).exists():
            binds += ["--ro-bind", str(launcher), f"/usr/bin/{name}"]
    if "moos-community" in argv0s:
        # The community client runs from its own staged tree; bind exactly what staging copies.
        spec = importlib.util.spec_from_file_location("stage_client", ROOT / "community/stage_client.py")
        stage = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(stage)
        for name in stage.RUNTIME:
            binds += ["--ro-bind", str(ROOT / "community" / name), f"/usr/lib/moos-community/community/{name}"]
    return binds


class PrivateKWin:
    """A private session bus and `kwin_wayland --virtual`, with script and capture helpers."""

    def __init__(self, base: Path, env: dict, logical: tuple[int, int], scale: float):
        self.base, self.env = base, env
        self.run = Path(env["XDG_RUNTIME_DIR"])
        self.log = base / "kwin.log"
        self.scripts = 0
        self.procs: list[subprocess.Popen] = []
        bus_conf = base / "bus.conf"
        bus_conf.write_text(
            '<busconfig><type>session</type><listen>unix:path=' + str(self.run / "bus") +
            '</listen><auth>EXTERNAL</auth><policy context="default"><allow send_destination="*"/>'
            '<allow receive_sender="*"/><allow own="*"/></policy></busconfig>', encoding="utf-8")
        self.procs.append(subprocess.Popen(["dbus-daemon", "--nofork", "--config-file=" + str(bus_conf)],
                                           env=env, stdout=(base / "bus.log").open("w"),
                                           stderr=subprocess.STDOUT))
        self.wait_socket(self.run / "bus", "private bus")
        kwin = subprocess.Popen(
            ["kwin_wayland", "--virtual", "--width", str(logical[0]), "--height", str(logical[1]),
             "--scale", str(scale), "--socket", SOCKET, "--no-lockscreen", "--no-global-shortcuts",
             "--no-kactivities"],
            env=env, stdout=self.log.open("w"), stderr=subprocess.STDOUT, preexec_fn=no_core)
        self.procs.append(kwin)
        self.wait_socket(self.run / SOCKET, "private Wayland socket", kwin)
        import dbus
        session = dbus.bus.BusConnection("unix:path=" + str(self.run / "bus"))
        names = dbus.Interface(session.get_object("org.freedesktop.DBus", "/org/freedesktop/DBus"),
                               "org.freedesktop.DBus")
        for _ in range(150):  # the Wayland socket comes before KWin's bus name
            if names.NameHasOwner("org.kde.KWin"):
                break
            if kwin.poll() is not None:
                raise RuntimeError(f"KWin exited {kwin.returncode}")
            time.sleep(0.1)
        else:
            raise RuntimeError("KWin never claimed its bus name")
        self.shot = dbus.Interface(session.get_object("org.kde.KWin", "/org/kde/KWin/ScreenShot2"),
                                   "org.kde.KWin.ScreenShot2")
        self.unix_fd = dbus.types.UnixFd

    @staticmethod
    def wait_socket(path: Path, what: str, process: subprocess.Popen | None = None) -> None:
        for _ in range(150):
            if path.is_socket():
                return
            if process is not None and process.poll() is not None:
                raise RuntimeError(f"{what}: its process exited {process.returncode}")
            time.sleep(0.1)
        raise RuntimeError(f"{what} never appeared")

    def script(self, body: str) -> list:
        """Run a KWin script that prints one JSON value, and return it.

        KWin silently refuses a second script with an already-loaded name, so every
        script gets a new number."""
        self.scripts += 1
        name = f"moos-apps-{self.scripts}"
        marker = f"MOOS_APPS_{self.scripts} "
        path = self.base / f"{name}.js"
        path.write_text(body.replace("MARKER", json.dumps(marker)), encoding="utf-8")
        for call in (["loadScript", str(path), name], ["start"]):
            out = subprocess.run([QDBUS, "org.kde.KWin", "/Scripting", f"org.kde.kwin.Scripting.{call[0]}",
                                  *call[1:]], env=self.env, text=True, capture_output=True, timeout=10)
            if out.returncode:
                raise RuntimeError(f"KWin scripting {call[0]}: {out.stderr.strip()}")
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            for line in self.log.read_text(encoding="utf-8", errors="replace").splitlines():
                if marker in line:
                    return json.loads(line.split(marker, 1)[1])
            time.sleep(0.1)
        raise RuntimeError(f"KWin script {name} printed nothing")

    def windows(self) -> list[dict]:
        return self.script(
            "const out = [];\n"
            "for (const w of workspace.windowList()) {\n"
            "  if (!w.normalWindow && !w.dialog) continue;\n"
            "  const f = w.frameGeometry;\n"
            "  out.push({id: String(w.internalId), caption: w.caption, pid: w.pid,\n"
            "            resourceClass: String(w.resourceClass), dialog: w.dialog,\n"
            "            frame: {x: f.x, y: f.y, width: f.width, height: f.height}});\n"
            "}\n"
            "console.warn(MARKER + JSON.stringify(out));\n")

    def close_all(self) -> list:
        return self.script(
            "const closed = [];\n"
            "for (const w of workspace.windowList()) {\n"
            "  if (w.normalWindow || w.dialog) { closed.push(w.caption); w.closeWindow(); }\n"
            "}\n"
            "console.warn(MARKER + JSON.stringify(closed));\n")

    def capture(self, window_id: str, path: Path) -> tuple[int, int]:
        from PySide6.QtGui import QImage
        read, write = os.pipe()
        try:
            meta = self.shot.CaptureWindow(window_id, {"include-decoration": True, "include-shadow": False,
                                                       "native-resolution": True, "include-cursor": False},
                                           self.unix_fd(write))
        finally:
            os.close(write)
        data = bytearray()
        with os.fdopen(read, "rb") as stream:
            while chunk := stream.read(1 << 20):
                data += chunk
        width, height, stride, fmt = (int(meta[k]) for k in ("width", "height", "stride", "format"))
        QImage(bytes(data), width, height, stride, QImage.Format(fmt)).copy().save(str(path))
        return width, height

    def stop(self) -> None:
        for process in reversed(self.procs):
            stop_group(process, own_group=False)


def stop_group(process: subprocess.Popen, own_group: bool = True) -> None:
    """Terminate a process (and its group when it leads one), then make sure it is gone."""
    if process.poll() is None:
        try:
            if own_group:
                os.killpg(process.pid, signal.SIGTERM)
            else:
                process.terminate()
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            if own_group:
                os.killpg(process.pid, signal.SIGKILL)
            else:
                process.kill()
            process.wait()
    if own_group:
        try:  # helpers the launcher left behind in its group
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def complaints(log: Path, base: Path) -> dict[str, int]:
    found: dict[str, int] = {}
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        if COMPLAINT.search(line):
            line = line.replace(str(base) + "/", "").replace(str(FILES) + "/", "")[:300]
            found[line] = found.get(line, 0) + 1
    return found


def check_frame(path: Path) -> None:
    """A mapped window can still contain only a dark startup frame."""
    from PySide6.QtGui import QImage
    frame = QImage(str(path))
    if frame.isNull():
        raise RuntimeError(f"unreadable capture: {path.name}")
    # Exclude shadows and the title bar. Sample all three channels so that
    # saturated icons on a dark background still count as content.
    w, h = frame.width(), frame.height()
    sample = frame.copy(w // 8, h // 8, max(1, w * 3 // 4), max(1, h * 3 // 4)).scaled(64, 64)
    if all(max(sample.pixelColor(x, y).getRgb()[:3]) < 16 for y in range(64) for x in range(64)):
        raise RuntimeError(f"near-black capture: {path.name}, inspect and repeat with a longer --settle")


def run_app(kwin: PrivateKWin, key: str, argv: list[str], wrap: list[str], env: dict,
            out: Path, settle: float, timeout: float) -> dict:
    log = out / f"{key}.log"
    before = {w["id"] for w in kwin.windows()}  # a window an earlier app failed to close is not this app's
    started = time.monotonic()
    app = subprocess.Popen(wrap + argv, env=env, stdin=subprocess.DEVNULL, stdout=log.open("w"),
                           stderr=subprocess.STDOUT, start_new_session=True, preexec_fn=no_core)
    result: dict = {"argv": argv, "windows": []}

    def new_windows() -> list[dict]:
        return [w for w in kwin.windows() if w["caption"] and w["id"] not in before]

    try:
        seen: list[dict] = []
        exited = None
        while time.monotonic() - started < timeout:
            seen = new_windows()
            if seen:
                result["first_window_s"] = round(time.monotonic() - started, 2)
                break
            # A launcher may hand over to a child and exit; give that child a moment.
            if app.poll() is not None:
                exited = exited or time.monotonic()
                if time.monotonic() - exited > 8:
                    break
            time.sleep(0.5)
        if not seen:
            result["error"] = (f"launcher exited {app.returncode} without a window" if app.poll() is not None
                               else f"no window within {timeout:.0f} s")
            return result
        time.sleep(settle)  # first paint, fonts and asynchronous models settle
        for index, window in enumerate(new_windows()):
            name = f"{key}-{index}.png"
            window["size"] = kwin.capture(window["id"], out / name)
            check_frame(out / name)
            window["file"] = name
            result["windows"].append(window)
        result["alive_after_settle"] = app.poll() is None
    finally:
        try:
            kwin.close_all()
        except RuntimeError as exc:
            result["close_error"] = str(exc)
        time.sleep(1.0)
        stop_group(app)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and new_windows():
            time.sleep(0.3)
        result["complaints"] = complaints(log, kwin.base)
    return result


def contact_sheet(results: dict, out: Path, title: str) -> None:
    """Every captured window, labelled, on one canvas in the MoOS graphite ground."""
    from PySide6.QtCore import QRect, Qt
    from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter
    _app = QGuiApplication.instance() or QGuiApplication([sys.argv[0], "-platform", "offscreen"])
    cells = [(key, w) for key, r in results.items() for w in r.get("windows", [])]
    missing = [key for key, r in results.items() if not r.get("windows")]
    cell_w, cell_h, label_h, pad, cols = 560, 380, 44, 24, 3
    rows = max(1, -(-len(cells) // cols))
    sheet = QImage(pad + cols * (cell_w + pad), 72 + rows * (cell_h + label_h + pad) + (40 if missing else 0),
                   QImage.Format_ARGB32)
    sheet.fill(QColor("#14191C"))
    paint = QPainter(sheet)
    paint.setRenderHint(QPainter.Antialiasing)
    paint.setRenderHint(QPainter.SmoothPixmapTransform)
    paint.setPen(QColor("#E8F1EF"))
    paint.setFont(QFont("Meyar Sans", 16, QFont.DemiBold))
    paint.drawText(QRect(pad, 16, sheet.width() - 2 * pad, 40), Qt.AlignVCenter | Qt.AlignLeft, title)
    paint.setFont(QFont("Meyar Sans", 11))
    for index, (key, window) in enumerate(cells):
        x = pad + (index % cols) * (cell_w + pad)
        y = 72 + (index // cols) * (cell_h + label_h + pad)
        image = QImage(str(out / window["file"]))
        scaled = image.scaled(cell_w, cell_h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        paint.drawImage(x + (cell_w - scaled.width()) // 2, y, scaled)
        paint.setPen(QColor("#9CAFAC"))
        label = f"{key} · {window['caption']}"
        paint.drawText(QRect(x, y + cell_h + 6, cell_w, label_h - 6), Qt.AlignTop | Qt.AlignLeft | Qt.TextWordWrap,
                       label)
    if missing:
        paint.setPen(QColor("#FF7D88"))
        paint.drawText(QRect(pad, sheet.height() - 36, sheet.width() - 2 * pad, 28), Qt.AlignLeft,
                       "no window: " + ", ".join(missing))
    paint.end()
    sheet.save(str(out / "sheet.png"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("out")
    ap.add_argument("--look", default="org.moos.ui2")
    ap.add_argument("--lang", choices=("ar", "en"), default="ar")
    ap.add_argument("--logical", default="1280x800", help="logical WIDTHxHEIGHT of the virtual output")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--app", action="append", choices=sorted(APPS), help="repeat to choose apps (default: all)")
    ap.add_argument("--source", action="store_true", help="review this tree's QML and launchers, not the image's")
    ap.add_argument("--settle", type=float, default=6.0, help="seconds between the first window and capture")
    ap.add_argument("--timeout", type=float, default=45.0, help="seconds an app has to show a window")
    args = ap.parse_args()
    for tool in ("bwrap", "dbus-daemon", "kwin_wayland", QDBUS):
        if not shutil.which(tool):
            ap.error(f"{tool} is required")
    logical = tuple(int(v) for v in args.logical.split("x"))
    look = look_profile(args.look)
    chosen = args.app or list(APPS)
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    # Unix socket paths are short, so the private tree lives directly under /tmp.
    base = Path(tempfile.mkdtemp(prefix="moos-apps-", dir="/tmp"))
    for name in ("home", "config", "cache", "data", "xdg", "run", "tmp"):
        (base / name).mkdir(mode=0o700)
    write_look(base / "config", args.look, look)
    write_output(base / "config", logical, args.scale)
    lang = {"ar": "ar_SA.UTF-8", "en": "en_US.UTF-8"}[args.lang]
    etc_xdg = f"{FILES / 'etc/xdg'}:/etc/xdg" if args.source else "/etc/xdg"
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("WAYLAND", "DBUS", "XDG_", "QT_", "QML", "KDE", "DISPLAY", "XAUTHORITY",
                                "LANG", "LC_", "GDK", "GTK", "ELECTRON", "VSCODE"))}
    env.update(HOME=str(base / "home"), XDG_RUNTIME_DIR=str(base / "run"),
               XDG_CONFIG_HOME=str(base / "config"), XDG_CACHE_HOME=str(base / "cache"),
               XDG_DATA_HOME=str(base / "data"), XDG_CONFIG_DIRS=f"{base / 'xdg'}:{etc_xdg}",
               XDG_DATA_DIRS="/usr/local/share:/usr/share",
               DBUS_SESSION_BUS_ADDRESS="unix:path=" + str(base / "run/bus"),
               DBUS_SYSTEM_BUS_ADDRESS="unix:path=" + str(base / "absent-system-bus"),
               LIBGL_ALWAYS_SOFTWARE="1", GALLIUM_DRIVER="llvmpipe", LP_NUM_THREADS="2",
               KWIN_WAYLAND_NO_PERMISSION_CHECKS="1", QT_FORCE_STDERR_LOGGING="1",
               LANG=lang, LC_ALL=lang, LANGUAGE=args.lang)
    app_env = dict(env, WAYLAND_DISPLAY=SOCKET, QT_QPA_PLATFORM="wayland", GDK_BACKEND="wayland",
                   XDG_SESSION_TYPE="wayland", XDG_CURRENT_DESKTOP="KDE", KDE_FULL_SESSION="true",
                   KDE_SESSION_VERSION="6", QML_DISABLE_DISK_CACHE="1", PYTHONDONTWRITEBYTECODE="1",
                   TMPDIR=str(base / "tmp"),  # bubblewrap mounts / read-only
                   QT_LOGGING_RULES="*.debug=false;qml.warning=true")
    wrap = ["bwrap", "--die-with-parent", "--unshare-net", "--ro-bind", "/", "/", "--dev-bind", "/dev", "/dev",
            "--tmpfs", "/run/user", "--bind", str(base), str(base)]
    if args.source:
        wrap += source_binds({APPS[key][0] for key in chosen})

    report: dict = {"look": args.look, "lang": args.lang, "logical": list(logical), "scale": args.scale,
                    "source": args.source, "apps": {}}
    kwin = None
    try:
        kwin = PrivateKWin(base, env, logical, args.scale)
        for key in chosen:
            print(f"apps-native: {key} …", flush=True)
            try:
                report["apps"][key] = run_app(kwin, key, APPS[key], wrap, app_env, out, args.settle, args.timeout)
            except RuntimeError as exc:
                report["apps"][key] = {"argv": APPS[key], "windows": [], "error": str(exc)}
        contact_sheet(report["apps"], out, f"MoOS apps · {look['displayName']} · {args.lang} · "
                                           f"{logical[0]}×{logical[1]} @ {args.scale:g}"
                                           + (" · source" if args.source else " · installed"))
    finally:
        if kwin is not None:
            kwin.stop()
        if (base / "kwin.log").exists():
            shutil.copy2(base / "kwin.log", out / "kwin.log")
        shutil.rmtree(base, ignore_errors=True)
    (out / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    missing = [key for key, r in report["apps"].items() if not r.get("windows")]
    for key, r in report["apps"].items():
        state = (f"{len(r['windows'])} window(s), first after {r.get('first_window_s')} s"
                 if r.get("windows") else r.get("error", "no window"))
        print(f"  {key:11} {state}; {len(r.get('complaints', {}))} complaint line(s)")
    print(f"apps-native: {out / 'sheet.png'}")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
