#!/usr/bin/env python3
"""MoUI.TabStrip: one page-tab control for first-party MoOS windows, proven in a real engine.

WHY THIS EXISTS

The 2026-12-16 census of every bundled app (scripts/review/apps-native.py) showed MoOS
Community drawing its page tabs with the platform style: grey rectangles with a top rule,
beside the Store's accent chips and the welcome screen's language capsules. The shared
org.moos.ui module had buttons and cards but no tabs, so each window made its own.

TabStrip keeps Qt's TabBar/TabButton templates for behaviour and draws the MoOS capsule.
This test drives it through a real QQuickView with real key and mouse events:

  * the arrow keys follow READING order, so in Arabic Left moves forward;
  * a disabled tab is skipped, Home and End reach the ends, the ends do not wrap;
  * a click chooses a tab;
  * extra width is shared evenly, a narrow strip scrolls instead of eliding a name;
  * the chosen tab, and only it, is filled with the accent.

The static half refuses a platform TabBar in a first-party window again.
"""
from __future__ import annotations

import os
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMPORTS = ROOT / "system_files/usr/lib64/qt6/qml"
MODULE = IMPORTS / "org/moos/ui"

# First-party windows (not Plasma applets, which draw Plasma's own themed tabs).
WINDOWS = [ROOT / "community/main.qml",
           *sorted((ROOT / "system_files/usr/share/moos/apps").rglob("*.qml")),
           *sorted((ROOT / "mira").rglob("*.qml"))]

FIXTURE = """
import QtQuick
import org.moos.ui as MoUI

Item {
    width: 900; height: 120
    LayoutMirroring.enabled: %(rtl)s
    LayoutMirroring.childrenInherit: true
    MoUI.TabStrip {
        objectName: "strip"
        x: 20; y: 20
        width: implicitWidth
        motionEnabled: false
        labels: ["First", "Second", "Third", "Fourth"]
    }
}
"""


class Static(unittest.TestCase):
    def test_the_module_registers_the_strip(self):
        self.assertIn("TabStrip 1.0 TabStrip.qml", (MODULE / "qmldir").read_text(encoding="utf-8"))
        source = (MODULE / "TabStrip.qml").read_text(encoding="utf-8")
        self.assertIn("T.TabBar", source)
        self.assertIn("T.TabButton", source)
        self.assertNotIn("Animation.Infinite", source)
        self.assertNotIn("Timer {", source)

    def test_no_first_party_window_draws_a_platform_tab_bar(self):
        offenders = []
        for path in WINDOWS:
            source = re.sub(r"(?m)//.*$", "", path.read_text(encoding="utf-8"))
            if re.search(r"\b(QQC2|Controls|Kirigami)\.Tab(Bar|Button)\b|^\s*Tab(Bar|Button)\s*\{",
                         source, re.MULTILINE):
                offenders.append(str(path.relative_to(ROOT)))
        self.assertEqual(offenders, [], "use MoUI.TabStrip for page tabs in a first-party window")

    def test_community_uses_the_shared_strip(self):
        source = (ROOT / "community/main.qml").read_text(encoding="utf-8")
        self.assertIn("MoUI.TabStrip {", source)


def native_qt():
    try:
        import PySide6.QtQuick  # noqa: F401
        import PySide6.QtTest  # noqa: F401
    except ImportError:
        return False
    return (Path("/usr/lib64/qt6/qml/org/kde/kirigami").is_dir()
            or Path("/usr/lib/qt6/qml/org/kde/kirigami").is_dir())


@unittest.skipUnless(native_qt(), "native Qt for Python and Kirigami required; this runner reports the "
                                  "TabStrip interaction probe as unavailable")
class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = tempfile.TemporaryDirectory(prefix="moos-tabstrip-")
        base = Path(cls.home.name)
        for name in ("config", "cache", "data", "run"):
            (base / name).mkdir(mode=0o700)
        os.environ.update(QT_QPA_PLATFORM="offscreen", HOME=str(base), XDG_CONFIG_HOME=str(base / "config"),
                          XDG_CACHE_HOME=str(base / "cache"), XDG_DATA_HOME=str(base / "data"),
                          XDG_RUNTIME_DIR=str(base / "run"), QML_DISABLE_DISK_CACHE="1",
                          DBUS_SESSION_BUS_ADDRESS="unix:path=" + str(base / "absent-bus"))
        from PySide6.QtGui import QGuiApplication
        cls.app = QGuiApplication.instance() or QGuiApplication(["tabstrip"])

    @classmethod
    def tearDownClass(cls):
        cls.home.cleanup()

    def load(self, rtl: bool):
        from PySide6.QtCore import QUrl
        from PySide6.QtQuick import QQuickItem, QQuickView
        qml = Path(self.home.name) / f"fixture-{int(rtl)}.qml"
        qml.write_text(FIXTURE % {"rtl": "true" if rtl else "false"}, encoding="utf-8")
        view = QQuickView()
        view.engine().addImportPath(str(IMPORTS))
        warnings = []
        view.engine().warnings.connect(lambda found: warnings.extend(w.toString() for w in found))
        view.setSource(QUrl.fromLocalFile(str(qml)))
        self.assertEqual(view.status(), QQuickView.Ready, [e.toString() for e in view.errors()])
        view.show()
        self.settle()
        self.addCleanup(view.deleteLater)
        strip = view.rootObject().findChild(QQuickItem, "strip")
        self.assertIsNotNone(strip)
        self.tab(strip, 2).setEnabled(False)
        self.settle()
        self.assertEqual(warnings, [])
        return view, strip

    def settle(self):
        from PySide6.QtCore import QCoreApplication, QEventLoop
        for _ in range(5):
            QCoreApplication.processEvents(QEventLoop.AllEvents, 20)

    def tab(self, strip, index):
        """TabBar.itemAt is a C++ invokable; Qt for Python cannot convert its QML list property."""
        from PySide6.QtCore import Q_ARG, Q_RETURN_ARG, QMetaObject
        item = QMetaObject.invokeMethod(strip, "itemAt", Q_RETURN_ARG("QQuickItem*"), Q_ARG(int, index))
        self.assertIsNotNone(item)
        return item

    def key(self, view, key):
        from PySide6.QtTest import QTest
        QTest.keyClick(view, key)
        self.settle()

    def walk(self, rtl):
        from PySide6.QtCore import Qt
        view, strip = self.load(rtl)
        self.tab(strip, 0).forceActiveFocus()
        self.settle()
        forward, back = (Qt.Key_Left, Qt.Key_Right) if rtl else (Qt.Key_Right, Qt.Key_Left)
        seen = [strip.property("currentIndex")]
        for key in (forward, forward, forward, back, Qt.Key_End, Qt.Key_Home, back):
            self.key(view, key)
            seen.append(strip.property("currentIndex"))
        return view, strip, seen

    def test_arrows_follow_reading_order_and_skip_a_disabled_tab(self):
        for rtl in (False, True):
            with self.subTest(rtl=rtl):
                _view, strip, seen = self.walk(rtl)
                # 0 -> 1 -> 3 (2 is disabled) -> 3 (no wrap) -> 1 -> End 3 -> Home 0 -> 0 (no wrap)
                self.assertEqual(seen, [0, 1, 3, 3, 1, 3, 0, 0])
                self.assertTrue(self.tab(strip, 0).hasActiveFocus())

    def test_arabic_places_the_first_tab_at_the_right(self):
        from PySide6.QtCore import QPointF
        _view, strip = self.load(rtl=True)
        first, last = self.tab(strip, 0), self.tab(strip, 3)
        self.assertGreater(first.mapToItem(strip, QPointF(0, 0)).x(), last.mapToItem(strip, QPointF(0, 0)).x())

    def test_a_click_chooses_a_tab(self):
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtTest import QTest
        view, strip = self.load(rtl=False)
        target = self.tab(strip, 1)
        centre = target.mapToScene(QPointF(target.width() / 2, target.height() / 2))
        QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, QPoint(round(centre.x()), round(centre.y())))
        self.settle()
        self.assertEqual(strip.property("currentIndex"), 1)
        disabled = self.tab(strip, 2)
        centre = disabled.mapToScene(QPointF(disabled.width() / 2, disabled.height() / 2))
        QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, QPoint(round(centre.x()), round(centre.y())))
        self.settle()
        self.assertEqual(strip.property("currentIndex"), 1, "a disabled tab must not be chosen")

    def test_extra_width_is_shared_and_a_narrow_strip_scrolls(self):
        _view, strip = self.load(rtl=False)
        tabs = [self.tab(strip, i) for i in range(4)]
        natural = [t.implicitWidth() for t in tabs]
        self.assertEqual([t.width() for t in tabs], natural)
        strip.setWidth(strip.width() + 400)
        self.settle()
        self.assertEqual([round(t.width() - n, 3) for t, n in zip(tabs, natural)], [100.0] * 4)
        strip.setWidth(strip.property("implicitWidth") / 2)
        self.settle()
        self.assertEqual([t.width() for t in tabs], natural, "a narrow strip must not squeeze a name")
        self.assertTrue(strip.property("contentItem").property("interactive"))

    def test_only_the_chosen_tab_is_filled_with_the_accent(self):
        _view, strip = self.load(rtl=False)
        accent = strip.property("accentColor")
        fills = [self.tab(strip, i).property("background").property("color") for i in range(4)]
        self.assertEqual(fills[0], accent)
        self.assertTrue(all(fill != accent for fill in fills[1:]))
        self.assertTrue(all(fill.alpha() == 0 for fill in fills[1:]), "resting tabs are clear glass")


if __name__ == "__main__":
    unittest.main()
