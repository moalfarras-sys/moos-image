#!/usr/bin/env python3
"""A disabled MoOS button is dimmed once, and its label stays readable on every scheme.

WHY THIS EXISTS

The 2026-12-16 census of every bundled app (scripts/review/apps-native.py) found the label of
Community's disabled "دخول" button all but gone. MoUI.Button dims a disabled control to
`Tokens.disabledOpacity`, but under the real KDE owner its colours were already disabled:
qqc2-desktop-style's PlasmaDesktopTheme::syncColors answers a disabled item with the Disabled
colour group, which every MoOS scheme fades 65% toward the background ([ColorEffects:Disabled]).
The old default label, that group's `disabledTextColor`, was therefore faded twice: the native
probe below measures it at 1.33:1 on BloomLight and 1.28:1 on Midnight, where the same ink dimmed
once measures 3.74:1 and 7.38:1. A first fix that only switched the label to `textColor` still
measured 1.40:1 on BloomLight, because a disabled item's `Kirigami.Theme.textColor` is the
Disabled group too.

A disabled control does not have to meet the 4.5:1 of body text (WCAG 1.4.3 exempts inactive
components), but a person still has to read what it would do. The button now takes its default
ink from the Active group of its own palette, matched to its Kirigami colour set, and is dimmed
once, by its opacity. Callers that pass their own colours (Mo Store, Mo AI) are dimmed once too.
This gate:

  * composites each scheme's text at `Tokens.disabledOpacity` over its Window, View and Button
    backgrounds and requires DISABLED_FLOOR, so a fainter token or palette fails by name;
  * refuses the disabled role, or a caller's muted override, under that opacity again;
  * renders buttons under the actual KDE owner (the kde platform theme, org.kde.desktop and a
    private kdeglobals holding the scheme), proves that owner is live, and requires each disabled
    label to match reference text dimmed once in the same scene. Qt's raster text path does not
    blend a translucent glyph at exactly its opacity (0.48 measured about 0.65), so the reference
    is text drawn the same way, not arithmetic. The original button and a wrong owner are run as
    negative controls and must fail the same measurements.
"""
from __future__ import annotations

import configparser
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMPORTS = ROOT / "system_files/usr/lib64/qt6/qml"
MODULE = IMPORTS / "org/moos/ui"
SCHEMES = ROOT / "system_files/usr/share/color-schemes"
# Visible but plainly inactive: Material's 38% on-surface label measures about 2.7:1 on white.
DISABLED_FLOOR = 2.5
# The label and the reference are drawn by the same raster path but not at the same subpixel
# offset; they measured within 4% of each other.
SAME_INK = 0.12
NATIVE_SCHEMES = ("MoOSUI2BloomLight", "MoOSUI2Bloom", "MoOSUI2Light", "MoOSUI2Midnight")
FIRST_PARTY_QML = [ROOT / "community/main.qml",
                   *sorted((ROOT / "system_files/usr/share/moos/apps").rglob("*.qml")),
                   *sorted((ROOT / "mira").rglob("*.qml")),
                   *sorted((ROOT / "moos-settings-kcm").rglob("*.qml")),
                   *sorted(MODULE.glob("*.qml"))]
# The original defaults, which the old-button control restores in a private copy of the module.
ORIGINAL_DEFAULTS = {
    "property color surfaceColor: enabled ? Kirigami.Theme.backgroundColor : activeGroup.background":
        "property color surfaceColor: Kirigami.Theme.backgroundColor",
    "property color textColor: enabled ? Kirigami.Theme.textColor : activeGroup.text":
        "property color textColor: Kirigami.Theme.textColor",
    "property color mutedTextColor: textColor":
        "property color mutedTextColor: Kirigami.Theme.disabledTextColor",
}


def disabled_opacity() -> float:
    tokens = (MODULE / "Tokens.qml").read_text(encoding="utf-8")
    return float(re.search(r"readonly property real disabledOpacity:\s*([0-9.]+)", tokens).group(1))


def luminance(colour) -> float:
    def channel(value: float) -> float:
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4
    return 0.2126 * channel(colour[0]) + 0.7152 * channel(colour[1]) + 0.0722 * channel(colour[2])


def contrast(one, other) -> float:
    high, low = sorted((luminance(one), luminance(other)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def over(foreground, background, alpha: float):
    return tuple(foreground[i] * alpha + background[i] * (1 - alpha) for i in range(3))


def scheme(path: Path, colour_set: str = "Colors:Window"):
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = str
    parser.read(path, encoding="utf-8")
    rgb = lambda key: tuple(int(v) for v in parser[colour_set][key].split(","))[:3]  # noqa: E731
    return rgb("ForegroundNormal"), rgb("BackgroundNormal")


def hex_colour(colour) -> str:
    return "#%02x%02x%02x" % tuple(int(round(v)) for v in colour)


class Arithmetic(unittest.TestCase):
    def test_every_scheme_keeps_a_disabled_label_readable(self):
        alpha = disabled_opacity()
        paths = sorted(SCHEMES.glob("*.colors"))
        self.assertGreaterEqual(len(paths), 18)
        failures, worst = [], (99.0, "")
        for path in paths:
            for colour_set in ("Colors:Window", "Colors:View", "Colors:Button"):
                text, background = scheme(path, colour_set)
                value = contrast(over(text, background, alpha), background)
                worst = min(worst, (value, f"{path.stem} {colour_set}"))
                if value < DISABLED_FLOOR:
                    failures.append(f"{path.stem} {colour_set}: {value:.2f}:1")
        self.assertEqual(failures, [], f"disabled label below {DISABLED_FLOOR}:1 at opacity {alpha}")
        print(f"disabled label floor {DISABLED_FLOOR}:1 holds; worst {worst[0]:.2f}:1 ({worst[1]})")


class Static(unittest.TestCase):
    def test_the_shared_button_dims_its_active_ink_once(self):
        source = (MODULE / "Button.qml").read_text(encoding="utf-8")
        for line in (*ORIGINAL_DEFAULTS, "const group = palette.active",
                     "foregroundColor: !enabled ? mutedTextColor",
                     "opacity: enabled ? 1 : Tokens.disabledOpacity"):
            self.assertIn(line, source)
        for original in ORIGINAL_DEFAULTS.values():
            self.assertNotIn(original + "\n", source)

    def test_no_shared_control_fades_the_disabled_role_again(self):
        offenders = []
        for path in sorted(MODULE.glob("*.qml")):
            code = re.sub(r"(?m)//.*$", "", path.read_text(encoding="utf-8"))
            if "Tokens.disabledOpacity" in code and "disabledTextColor" in code:
                offenders.append(path.name)
        self.assertEqual(offenders, [])

    def test_no_first_party_window_overrides_the_muted_label(self):
        offenders = []
        for path in FIRST_PARTY_QML:
            code = re.sub(r"(?m)//.*$", "", path.read_text(encoding="utf-8"))
            if path.name != "Button.qml" and re.search(r"^\s*mutedTextColor\s*:", code, re.MULTILINE):
                offenders.append(str(path.relative_to(ROOT)))
        self.assertEqual(offenders, [], "a muted override is dimmed again by the disabled opacity")


FIXTURE = """
import QtQuick
import org.kde.kirigami as Kirigami
import org.moos.ui as MoUI

Rectangle {
    width: 1100; height: 120
    color: Kirigami.Theme.backgroundColor
    function report() {
        return JSON.stringify({ enabledInk: String(enabledButton.Kirigami.Theme.textColor),
                                disabledThemeInk: String(disabledButton.Kirigami.Theme.textColor),
                                disabledInk: String(disabledButton.foregroundColor) })
    }
    Row {
        x: 20; y: 30; spacing: 24
        MoUI.Button { id: enabledButton; objectName: "enabled"; label: "دخول Sign in"; motionEnabled: false }
        MoUI.Button { id: disabledButton; objectName: "disabled"; label: "دخول Sign in"
                      enabled: false; motionEnabled: false }
        MoUI.Button { objectName: "primary"; primary: true; label: "دخول Sign in"
                      enabled: false; motionEnabled: false }
        MoUI.Button { objectName: "explicit"; label: "دخول Sign in"; enabled: false; motionEnabled: false
                      textColor: "%(text)s"; surfaceColor: "%(background)s" }
        Text { objectName: "once"; text: "دخول Sign in"; color: "%(text)s"
               opacity: MoUI.Tokens.disabledOpacity
               font.pixelSize: MoUI.Tokens.typeSecondary; font.weight: Font.DemiBold }
    }
}
"""
DISABLED_LABELS = ("disabled", "primary", "explicit")


def native_driver(name: str, imports: str) -> None:
    """Runs in a child whose environment selects the KDE owner; prints what it measured."""
    from PySide6.QtCore import QCoreApplication, QEventLoop, QMetaObject, QPointF, QUrl, Q_RETURN_ARG
    from PySide6.QtQuick import QQuickItem, QQuickView
    from PySide6.QtWidgets import QApplication

    app = QApplication(["disabled-ink"])  # noqa: F841 - the KDE platform theme needs the widget application
    text, background = scheme(SCHEMES / f"{name}.colors")
    work = Path(os.environ["HOME"])
    qml = work / "fixture.qml"
    qml.write_text(FIXTURE % {"text": hex_colour(text), "background": hex_colour(background)}, encoding="utf-8")
    view = QQuickView()
    view.engine().addImportPath(imports)
    if view.engine().importPathList()[0] != imports:
        raise SystemExit("the module under test is not the first import path")
    warnings = []
    view.engine().warnings.connect(lambda found: warnings.extend(w.toString() for w in found))
    view.setSource(QUrl.fromLocalFile(str(qml)))
    if view.status() != QQuickView.Ready:
        raise SystemExit("fixture did not load: " + "; ".join(e.toString() for e in view.errors()))
    view.show()
    for _ in range(8):
        QCoreApplication.processEvents(QEventLoop.AllEvents, 25)
    image = view.grabWindow()
    root = view.rootObject()

    def strongest(item) -> float:
        origin, best = item.mapToScene(QPointF(0, 0)), 1.0
        for y in range(int(origin.y()), int(origin.y() + item.height())):
            for x in range(int(origin.x()), int(origin.x() + item.width())):
                pixel = image.pixelColor(x, y)
                best = max(best, contrast((pixel.red(), pixel.green(), pixel.blue()), background))
        return round(best, 3)

    found = json.loads(QMetaObject.invokeMethod(root, "report", Q_RETURN_ARG("QVariant")))
    found["labels"] = {label: strongest(root.findChild(QQuickItem, label).property("contentItem"))
                       for label in ("enabled", *DISABLED_LABELS)}
    found["labels"]["once"] = strongest(root.findChild(QQuickItem, "once"))
    found["warnings"] = warnings
    found["imports"] = imports
    print(json.dumps(found))


def native_owner_available() -> bool:
    try:
        import PySide6.QtQuick  # noqa: F401
        import PySide6.QtWidgets  # noqa: F401
    except ImportError:
        return False
    for libdir in ("/usr/lib64", "/usr/lib"):
        if (Path(libdir, "qt6/qml/org/kde/desktop").is_dir() and Path(libdir, "qt6/qml/org/kde/kirigami").is_dir()
                and Path(libdir, "qt6/plugins/platformthemes/KDEPlasmaPlatformTheme6.so").is_file()):
            return True
    return False


@unittest.skipUnless(native_owner_available(), "native PySide6, Kirigami, org.kde.desktop and the KDE platform "
                                               "theme required; this runner reports the disabled-label pixel "
                                               "probe as unavailable")
class Native(unittest.TestCase):
    def run_driver(self, name: str, imports: Path, owner: bool = True) -> dict:
        with tempfile.TemporaryDirectory(prefix="moos-disabled-ink-") as tmp:
            config = Path(tmp) / "config"
            config.mkdir()
            colours = (SCHEMES / f"{name}.colors").read_text(encoding="utf-8")
            (config / "kdeglobals").write_text(colours + "\n[KDE]\nAnimationDurationFactor=0\n", encoding="utf-8")
            env = dict(PATH="/usr/bin:/bin", HOME=tmp, XDG_CONFIG_HOME=str(config), XDG_CONFIG_DIRS=str(config),
                       XDG_CURRENT_DESKTOP="KDE", XDG_DATA_HOME=tmp + "/data", XDG_CACHE_HOME=tmp + "/cache",
                       XDG_RUNTIME_DIR=tmp, DBUS_SESSION_BUS_ADDRESS="unix:path=" + tmp + "/absent",
                       LANG="en_US.UTF-8", QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software",
                       QML_DISABLE_DISK_CACHE="1")
            if owner:
                env.update(QT_QPA_PLATFORMTHEME="kde", QT_QUICK_CONTROLS_STYLE="org.kde.desktop")
            else:
                env.update(QT_QUICK_CONTROLS_STYLE="Basic")
            result = subprocess.run([sys.executable, "-B", __file__, "--native-driver", name, str(imports)],
                                    env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        found = json.loads(result.stdout.strip().splitlines()[-1])
        self.assertEqual(found["imports"], str(imports))
        self.assertEqual(found["warnings"], [])
        return found

    def assert_owner(self, name: str, found: dict):
        text, _ = scheme(SCHEMES / f"{name}.colors")
        # The KDE owner read the private kdeglobals, and it answers a disabled item with the
        # Disabled group: the hazard this gate exists for is live in the fixture.
        self.assertEqual(found["enabledInk"], hex_colour(text), "the KDE colour owner is not live")
        self.assertNotEqual(found["disabledThemeInk"], hex_colour(text), "the Disabled group is not live")

    def dimmed_once(self, found: dict) -> list[str]:
        labels, failures = found["labels"], []
        for label in DISABLED_LABELS:
            if abs(labels[label] - labels["once"]) > SAME_INK * labels["once"]:
                failures.append(f"{label} {labels[label]:.2f}:1 where dimmed once is {labels['once']:.2f}:1")
            if labels[label] >= labels["enabled"]:
                failures.append(f"{label} {labels[label]:.2f}:1 does not look inactive")
        return failures

    def test_a_disabled_label_is_its_active_ink_dimmed_once(self):
        for name in NATIVE_SCHEMES:
            with self.subTest(scheme=name):
                found = self.run_driver(name, IMPORTS)
                self.assert_owner(name, found)
                self.assertEqual(self.dimmed_once(found), [], found)
                print(f"{name}: " + " ".join(f"{k} {v:.2f}" for k, v in found["labels"].items()))

    def test_the_original_button_fails_the_same_measurement(self):
        with tempfile.TemporaryDirectory(prefix="moos-original-button-") as tmp:
            module = Path(tmp) / "org/moos/ui"
            shutil.copytree(MODULE, module)
            source = (module / "Button.qml").read_text(encoding="utf-8")
            for fixed, original in ORIGINAL_DEFAULTS.items():
                self.assertEqual(source.count(fixed), 1, fixed)
                source = source.replace(fixed, original)
            (module / "Button.qml").write_text(source, encoding="utf-8")
            for name in ("MoOSUI2BloomLight", "MoOSUI2Midnight"):
                with self.subTest(scheme=name):
                    found = self.run_driver(name, Path(tmp))
                    self.assert_owner(name, found)
                    failures = self.dimmed_once(found)
                    self.assertIn("disabled", " ".join(failures), found)
                    print(f"original {name}: " + " ".join(f"{k} {v:.2f}" for k, v in found["labels"].items()))

    def test_a_wrong_owner_fails_the_owner_check(self):
        found = self.run_driver("MoOSUI2BloomLight", IMPORTS, owner=False)
        with self.assertRaisesRegex(AssertionError, "the KDE colour owner is not live"):
            self.assert_owner("MoOSUI2BloomLight", found)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--native-driver"]:
        native_driver(sys.argv[2], sys.argv[3])
    else:
        unittest.main()
