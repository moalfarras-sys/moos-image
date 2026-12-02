#!/usr/bin/env python3
"""The installer fit gate stays wired, and still looks at what it claims to look at.

build_files/verify_installer_fit.py renders every installer page at the live-USB sizes and
refuses content drawn under the header or the Back/Next row (Dec 1: 65 such items at 640x400
and 640x480, including the hold-to-erase button). It needs Qt, Kirigami and the MoOS QML
modules, so it runs inside both image builds, not on a source-only runner. This source gate
keeps it from being dropped or blinded: both builds call it after the timezone gate, every
primary action it reaches for by objectName exists in the installer, and the short live-USB
sizes are still in its list.
"""
from __future__ import annotations

import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "build_files/verify_installer_fit.py"
QML = ROOT / "system_files/usr/share/moos/apps/installer/main.qml"


def constant(name: str):
    tree = ast.parse(GATE.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"{name} is not a literal in the fit gate")


class InstallerFitGate(unittest.TestCase):
    def test_both_image_builds_run_it_after_the_timezone_gate(self):
        for script in ("build_files/build.sh", "build_files/build-arm.sh"):
            text = (ROOT / script).read_text(encoding="utf-8")
            zones = text.find("python3 /ctx/verify_installer_timezones.py --native")
            fit = text.find("python3 /ctx/verify_installer_fit.py --native")
            self.assertGreater(zones, 0, script)
            self.assertGreater(fit, zones, f"{script} must run the fit gate after the timezone gate")

    def test_every_primary_action_it_checks_exists(self):
        qml = QML.read_text(encoding="utf-8")
        names = set(re.findall(r'objectName: "([A-Za-z]+)"', qml))
        for step, name in constant("PRIMARY").items():
            self.assertIn(name, names, f"step {step}'s primary action {name} is not in the installer")

    def test_the_short_live_usb_sizes_are_measured(self):
        sizes = constant("SIZES")
        for size in ((640, 400), (640, 480), (800, 500), (1920, 1080)):
            self.assertIn(size, sizes)


if __name__ == "__main__":
    unittest.main(verbosity=2)
