#!/usr/bin/env python3
"""Every installer page fits its own area, at every size the installer opens at.

WHY THIS EXISTS

Pages centred one column with `anchors.centerIn: parent`. When a column was taller than the
space between the header and the navigation row, centring pushed it UP under the header and
DOWN under the Back/Next buttons instead of scrolling: on Dec 1 a 640x480 native render
showed the "One system" title drawn through the step dots, the erase warning cut off under
the header, the success check drawn through the dots, the last warning line under the Back
button, and the "beside my system" card under both buttons. Every source gate passed,
because none of them measures pixels at a small window.

This gate loads the real installer QML (offscreen, software renderer, private profile) with
a fixture disk selected, walks all nine steps in Arabic and English at 640x400, 640x480, 800x500,
1024x640, 1280x800 and 1920x1080, and refuses a painted item (text, image, filled or bordered
rectangle) that leaves its page's own rectangle unless an ancestor clips it, i.e. it sits
inside a scrolling area that a person (or the keyboard viewport) can bring into view. It
also requires each page's primary action to be reachable: inside the window, or inside a
scrollable area.

  verify_installer_fit.py --native              # in the image build
  verify_installer_fit.py --native --qml SRC/main.qml --import SRC_QML_DIR   # from source
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

# 640x400 and 800x500 are what a 640x480 / 800x600 live session leaves the window once the
# title bar and the dock take their share; the others are the common real displays.
SIZES = ((640, 400), (640, 480), (800, 500), (1024, 640), (1280, 800), (1920, 1080))
PAINTED = ("QQuickText", "QQuickImage", "QQuickRectangle", "QQuickTextInput", "QQuickTextEdit",
           "QQuickShape")
# Each step's primary action, by objectName: it must be on screen or inside a scrolling area.
PRIMARY = {0: "installerWelcomeBegin", 1: "installerSellNext", 2: "installerNavNext",
           3: "installerNavNext", 4: "installerNavNext", 5: "installerNavNext",
           6: "installerConfirmHold", 8: "installerSuccessReboot"}
DISKS = {"liveNode": "/dev/sdb", "disks": [
    {"node": "/dev/nvme0n1", "name": "nvme0n1", "model": "Samsung SSD 990 PRO 1TB", "sizeH": "931.5 GiB",
     "kind": "nvme", "hasData": True, "hasOS": True, "osName": "Windows", "tooSmall": False, "isLive": False},
    {"node": "/dev/sda", "name": "sda", "model": "WD Blue SA510", "sizeH": "465.8 GiB",
     "kind": "ssd", "hasData": False, "hasOS": False, "osName": "", "tooSmall": False, "isLive": False},
    {"node": "/dev/sdb", "name": "sdb", "model": "SanDisk Ultra USB", "sizeH": "28.7 GiB",
     "kind": "usb", "hasData": True, "hasOS": False, "osName": "", "tooSmall": False, "isLive": True}]}


def is_painted(item) -> bool:
    meta = item.metaObject()
    names = []
    while meta is not None:
        names.append(meta.className())
        meta = meta.superClass()
    if not any(name in PAINTED for name in names):
        return False
    if "QQuickRectangle" in names and "QQuickText" not in names:
        from PySide6.QtQml import QQmlProperty
        color = item.property("color")
        bordered = (QQmlProperty(item, "border.width").read() or 0) > 0
        if (color is None or color.alpha() == 0) and not bordered:
            return False
    if "QQuickText" in names and not str(item.property("text") or "").strip():
        return False
    if "QQuickImage" in names:
        source = item.property("source")
        if not (source.toString() if hasattr(source, "toString") else str(source or "")):
            return False
    return True


MOTION_SCENE = """
import QtQuick
Item {
    width: 800; height: 600
    LiquidBackdrop { objectName: "backdrop"; anchors.fill: parent; alive: true
                     base: "#101820"; accent: "#3daee9"; second: "#9b6cf0"; third: "#2bd1c4" }
    GlassMark { objectName: "mark"; width: 200; height: 200; motionAllowed: true; alive: true
                accent: "#3daee9"; accent2: "#9b6cf0" }
}
"""


def motion_rests(qml: Path, engine, app, pump) -> list[str]:
    """The setup glass moves when woken, rests when its cycles end, wakes again on the next
    interaction, keeps moving only while the install runs, and never moves with animations
    off. A page left alone must do no animation work (tests/test_moos_app_visual_polish.py
    holds the installer page itself to that; these are the components it now uses)."""
    from PySide6.QtCore import QObject, QUrl
    from PySide6.QtQml import QQmlComponent
    problems = []
    component = QQmlComponent(engine)
    component.setData(MOTION_SCENE.encode(), QUrl.fromLocalFile(str(qml.parent / "motion-probe.qml")))
    scene = component.create()
    if scene is None:
        return ["the glass components did not load: " + "; ".join(e.toString() for e in component.errors())]
    pump(0.3)
    backdrop = scene.findChild(QObject, "backdrop")
    mark = scene.findChild(QObject, "mark")
    drifts = backdrop.findChildren(QObject, "moosBackdropDrift")
    glint = mark.findChild(QObject, "moosGlassGlint")
    breath = mark.findChild(QObject, "moosGlassBreath")
    if len(drifts) != 3 or glint is None or breath is None:
        return [f"motion probe could not find the animations ({len(drifts)} drifts)"]
    if not all(a.property("running") for a in drifts) or not glint.property("running"):
        problems.append("woken glass does not move")
    # The finite cycles end: everything rests. The mark's three glints are left to end on
    # their own (about 14 s; Qt's complete() does not end a woken multi-loop group); the
    # pools' single 46-52 s drift is completed.
    for animation in drifts:
        animation.complete()
    import time as _time
    started = _time.monotonic()
    while glint.property("running") and _time.monotonic() - started < 20:
        pump(0.25)
    pump(0.2)
    if any(a.property("running") for a in (*drifts, glint, breath)):
        problems.append("the glass keeps animating after its cycles ended (a resting page does work)")
    if mark.property("awake"):
        problems.append("the mark did not come to rest")
    # A person acts: one more cycle.
    backdrop.metaObject().invokeMethod(backdrop, "wake")
    mark.setProperty("alive", False); pump(0.05); mark.setProperty("alive", True)
    pump(0.2)
    if not all(a.property("running") for a in drifts) or not glint.property("running"):
        problems.append("an interaction does not wake the glass again")
    # The install runs: it keeps moving through any number of cycles.
    backdrop.setProperty("sustain", True); mark.setProperty("sustain", True)
    pump(0.2)
    if glint.property("loops") != -1 or any(a.property("loops") != -1 for a in drifts):
        problems.append("the glass does not keep moving while the install runs")
    # Animations off: nothing moves at all.
    mark.setProperty("motionAllowed", False)
    pump(0.2)
    if glint.property("running") or breath.property("running"):
        problems.append("the mark moves with animations off")
    scene.deleteLater()
    return problems


def probe(qml: Path, imports: list[str], language: str, disks: Path, output: Path | None) -> dict:
    from PySide6.QtCore import QEvent, QLocale, QRectF, qInstallMessageHandler
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuick import QQuickItem, QQuickWindow  # noqa: F401  (types for the root window)
    QLocale.setDefault(QLocale("ar_SA" if language == "ar" else "en_US"))
    app = QGuiApplication(["moos-installer-fit", "--disks=" + str(disks), "--cache=" + str(disks.parent)])
    app.setLayoutDirection(QLocale().textDirection())
    warnings: list[str] = []
    previous = qInstallMessageHandler(lambda mode, context, message: warnings.append(message))
    engine = QQmlApplicationEngine()
    for path in imports:
        engine.addImportPath(path)
    engine.setInitialProperties({"lang": language})
    report = {"language": language, "checked": 0, "violations": [], "unreachable": []}
    try:
        engine.load(str(qml))
        assert engine.rootObjects(), warnings
        root = engine.rootObjects()[0]

        def pump(seconds: float) -> None:
            limit = time.monotonic() + seconds
            while time.monotonic() < limit:
                app.processEvents()
                time.sleep(0.01)

        def walk(item):
            yield item
            for child in item.childItems():
                yield from walk(child)

        def find(predicate):
            for item in walk(root.contentItem()):
                if predicate(item):
                    return item
            return None

        pump(0.5)
        root.setProperty("probing", False)
        root.setProperty("targetNode", "/dev/sda")
        root.setProperty("acctFull", "Mo Alfarras" if language == "en" else "مو الفراس")
        stack = find(lambda i: i.metaObject().className() == "QQuickStackLayout")
        assert stack is not None, "the installer page stack was not found"
        for width, height in SIZES:
            root.setWidth(width)
            root.setHeight(height)
            for step in range(9):
                root.setProperty("step", step)
                pump(0.9)
                page = stack.childItems()[step]
                page_rect = page.mapRectToScene(QRectF(0, 0, page.width(), page.height()))
                window_rect = QRectF(0, 0, root.width(), root.height())
                assert window_rect.contains(page_rect.adjusted(1, 1, -1, -1)), \
                    f"step {step} page leaves the window at {width}x{height}"

                # The timeline is a sibling of the page stack. Mirrored anchors can
                # move the label across the divider even when the page itself fits.
                if root.property("showRail"):
                    rows = [i for i in walk(root.contentItem()) if i.objectName() == "installerRailStep"]
                    assert len(rows) == 9, f"expected nine timeline rows, found {len(rows)}"
                    for row in rows:
                        label, = (i for i in row.childItems() if i.objectName() == "installerRailLabel")
                        bounds = QRectF(0, 0, row.width(), row.height())
                        text = QRectF(label.x(), label.y(), label.width(), label.height())
                        if (not label.isVisible() or not bounds.adjusted(-1, -1, 1, 1).contains(text)
                                or label.property("contentWidth") > text.width() + 1
                                or label.property("contentHeight") > text.height() + 1):
                            report["violations"].append({
                                "size": f"{width}x{height}", "step": step,
                                "item": "timeline: " + label.property("text"),
                                "rect": list(text.getRect()), "page": list(bounds.getRect())})

                def check(item, clip, card=None):
                    if not item.isVisible() or item.opacity() <= 0.01:
                        return
                    rect = item.mapRectToScene(QRectF(0, 0, item.width(), item.height()))
                    shown = rect.intersected(clip) if clip is not None else rect
                    names = []
                    meta = item.metaObject()
                    while meta is not None:
                        names.append(meta.className()); meta = meta.superClass()
                    # A fitting card can still clip its contents: text inside a painted card or
                    # button must stay inside it (Dec 1: an Arabic sample line ran out of the
                    # language card, Arabic lines being taller than the Latin ones it was sized for).
                    if card is not None and "QQuickText" in names and is_painted(item) \
                            and shown.width() > 1 and shown.height() > 1 \
                            and not card[0].adjusted(-1, -1, 1, 1).contains(shown):
                        report["violations"].append(
                            {"size": f"{width}x{height}", "step": step,
                             "item": "text leaves its card: " + str(item.property("text"))[:40],
                             "rect": [round(shown.x()), round(shown.y()), round(shown.width()), round(shown.height())],
                             "page": [round(card[0].x()), round(card[0].y()), round(card[0].width()), round(card[0].height())]})
                    if item is not page and is_painted(item) and shown.width() > 1 and shown.height() > 1:
                        report["checked"] += 1
                        if not page_rect.adjusted(-1, -1, 1, 1).contains(shown):
                            label = str(item.property("text") or item.objectName() or item.metaObject().className())
                            report["violations"].append(
                                {"size": f"{width}x{height}", "step": step, "item": label[:60],
                                 "rect": [round(shown.x()), round(shown.y()), round(shown.width()), round(shown.height())],
                                 "page": [round(page_rect.x()), round(page_rect.y()),
                                          round(page_rect.width()), round(page_rect.height())]})
                    child_clip = clip
                    if item.clip():
                        child_clip = rect if clip is None else rect.intersected(clip)
                    child_card = card
                    if "QQuickRectangle" in names and "QQuickText" not in names and is_painted(item) \
                            and item.width() > 40 and item.height() > 24:
                        child_card = (rect,)
                    for child in item.childItems():
                        check(child, child_clip, child_card)

                check(page, None)
                name = PRIMARY.get(step)
                if name:
                    action = find(lambda i, n=name: i.objectName() == n and i.isVisible())
                    if action is None:
                        report["unreachable"].append({"size": f"{width}x{height}", "step": step,
                                                      "action": name, "why": "not found"})
                    else:
                        rect = action.mapRectToScene(QRectF(0, 0, action.width(), action.height()))
                        scrollable = False
                        parent = action.parentItem()
                        while parent is not None:
                            if parent.metaObject().className() in ("QQuickFlickable", "QQuickListView") or \
                                    parent.inherits("QQuickFlickable"):
                                scrollable = parent.property("contentHeight") > parent.height() + 1 or \
                                    window_rect.contains(rect)
                                break
                            parent = parent.parentItem()
                        if not window_rect.contains(rect) and not scrollable:
                            report["unreachable"].append({"size": f"{width}x{height}", "step": step,
                                                          "action": name, "rect": [round(rect.x()), round(rect.y())]})
                if output is not None:
                    frame = root.grabWindow()
                    frame.save(str(output / f"fit-{language}-{width}x{height}-step{step}.png"))
        report["motion"] = motion_rests(qml, engine, app, pump)
        faults = [w for w in warnings if any(word in w for word in
                  ("ReferenceError", "TypeError", "Binding loop", "binding loop", "Unable to assign"))]
        report["qml_faults"] = faults[:20]
        root.close()
    finally:
        for window in engine.rootObjects():
            window.close()
        engine.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        qInstallMessageHandler(previous)
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--qml", type=Path, default=Path("/usr/share/moos/apps/installer/main.qml"))
    parser.add_argument("--import", dest="imports", action="append", default=[])
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--probe", choices=("ar", "en"))
    parser.add_argument("--disks", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.probe:
        report = probe(args.qml.resolve(), args.imports, args.probe, args.disks, args.output)
        args.report.write_text(json.dumps(report, ensure_ascii=False))
        return 0
    if not args.native:
        parser.error("--native or --probe is required")
    failures = []
    for language in ("ar", "en"):
        with tempfile.TemporaryDirectory(prefix="moos-installer-fit-") as profile:
            base = Path(profile)
            for name in ("home", "runtime", "cache", "data", "config"):
                (base / name).mkdir(mode=0o700)
            disks = base / "cache" / "disks.json"
            disks.write_text(json.dumps(DISKS))
            env = {"PATH": os.environ["PATH"], "HOME": str(base / "home"),
                   "XDG_RUNTIME_DIR": str(base / "runtime"), "XDG_CACHE_HOME": str(base / "cache"),
                   "XDG_CONFIG_HOME": str(base / "config"), "XDG_DATA_HOME": str(base / "data"),
                   "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software",
                   "QT_QUICK_CONTROLS_STYLE": "Basic", "QML_DISABLE_DISK_CACHE": "1",
                   "QML_XHR_ALLOW_FILE_READ": "1", "PYTHONDONTWRITEBYTECODE": "1",
                   "LANG": "ar_SA.UTF-8" if language == "ar" else "en_US.UTF-8"}
            report_path = base / "report.json"
            command = ["dbus-run-session", "--", sys.executable, "-B", str(Path(__file__).resolve()),
                       "--qml", str(args.qml.resolve()), "--probe", language, "--disks", str(disks),
                       "--report", str(report_path)]
            for path in args.imports:
                command += ["--import", str(Path(path).resolve())]
            if args.output:
                args.output.mkdir(parents=True, exist_ok=True)
                command += ["--output", str(args.output.resolve())]
            subprocess.run(command, env=env, check=True, timeout=900)
            report = json.loads(report_path.read_text())
            print(json.dumps({"language": language, "painted_items_checked": report["checked"],
                              "violations": len(report["violations"]), "unreachable": len(report["unreachable"]),
                              "qml_faults": len(report["qml_faults"]),
                              "motion_problems": len(report.get("motion", [None]))}, ensure_ascii=False))
            if report["checked"] < 200:
                failures.append(f"{language}: only {report['checked']} painted items were measured")
            for v in report["violations"][:25]:
                failures.append(f"{language} {v['size']} step {v['step']}: '{v['item']}' at {v['rect']} "
                                f"leaves its page {v['page']}")
            for u in report["unreachable"]:
                failures.append(f"{language} {u['size']} step {u['step']}: {u['action']} unreachable")
            for fault in report["qml_faults"]:
                failures.append(f"{language}: QML fault: {fault}")
            for problem in report.get("motion", ["the motion probe did not run"]):
                failures.append(f"{language}: motion: {problem}")
    if failures:
        print("MoOS installer fit gate failed:")
        for failure in failures:
            print(" - " + failure)
        return 1
    print("MoOS installer fit gate passed: 9 steps x 6 sizes x 2 languages, every painted item inside "
          "its page or a scrolling area, every primary action reachable; the glass moves only when woken "
          "or installing and rests otherwise")
    return 0


if __name__ == "__main__":
    sys.exit(main())
