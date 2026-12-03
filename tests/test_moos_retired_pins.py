#!/usr/bin/env python3
"""Pins MoOS retired from its dock seed leave every EXISTING dock once (Mawj, 2026-11-30).

The dock reconcile only ever adds, so removing org.moos.remote.desktop from moos-bar.conf's
seed changes new profiles only. `moos-bar-apply retire-pins` takes exactly the retired pins off
every icontasks widget through Plasma's own scripting API; moos-apply-theme calls it once per
account (a marker), so a person who pins Mawj again keeps it.

The real script runs against a recorded plasmashell: a `gdbus` stub executes the very
evaluateScript JavaScript the tool sends under Node, with Plasma's scripting objects
(panels(), widgets(type), read/writeConfig, reloadConfig) faked over a JSON dock. It must remove
only the retired pin, keep every other launcher in order, read back "left=0", and fail (no
marker) when plasmashell does not answer. Nothing reaches the owner's shell.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BAR_APPLY = ROOT / "system_files/usr/bin/moos-bar-apply"
BAR_CONF = ROOT / "system_files/usr/share/moos/moos-bar.conf"
APPLY_THEME = ROOT / "system_files/usr/bin/moos-apply-theme"
POST_UPDATE = ROOT / "tests/post-update-check.sh"

FAKE_SHELL = r'''
const fs = require("fs");
const vm = require("vm");
const [script, dockPath] = process.argv.slice(2);
const dock = JSON.parse(fs.readFileSync(dockPath, "utf8"));
const printed = [];
function widget(w) {
    return {
        type: w.type, currentConfigGroup: [],
        readConfig: (key, fallback) => (w.config[key] !== undefined ? w.config[key] : fallback),
        writeConfig: (key, value) => { w.config[key] = value; },
        reloadConfig: () => { w.reloaded = (w.reloaded || 0) + 1; },
    };
}
const sandbox = {
    print: (s) => printed.push(String(s)),
    panels: () => dock.panels.map(p => ({ widgets: (type) => p.widgets.filter(w => !type || w.type === type).map(widget) })),
};
vm.createContext(sandbox);
vm.runInContext(script, sandbox);
fs.writeFileSync(dockPath, JSON.stringify(dock));
process.stdout.write("('" + printed.join("\n") + "',)\n");
'''

GDBUS = '''#!/bin/sh
[ -e "$FAKE_SHELL_DOWN" ] && { echo "Error: GDBus.Error:org.freedesktop.DBus.Error.ServiceUnknown" >&2; exit 1; }
for last in "$@"; do :; done
exec node "$FAKE_SHELL_JS" "$last" "$FAKE_DOCK"
'''


class RetiredPins(unittest.TestCase):
    def setUp(self):
        if shutil.which("node") is None:
            self.skipTest("node is not installed")
        self.tmp = Path(tempfile.mkdtemp(prefix="moos-retired-pins-"))
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "gdbus").write_text(GDBUS)
        (bin_dir / "gdbus").chmod(0o755)
        (self.tmp / "shell.js").write_text(FAKE_SHELL)
        (self.tmp / "run").mkdir(mode=0o700)
        self.dock = self.tmp / "dock.json"
        self.dock.write_text(json.dumps({"panels": [
            {"widgets": [
                {"type": "org.moos.brand", "config": {}},
                {"type": "org.kde.plasma.icontasks", "config": {"launchers": ",".join([
                    "applications:org.moos.moai.desktop", "applications:org.moos.remote.desktop",
                    "preferred://browser", "applications:org.kde.konsole.desktop"])}},
            ]},
            {"widgets": [{"type": "org.kde.plasma.icontasks", "config": {"launchers": "applications:org.moos.remote.desktop"}}]},
        ]}))
        self.env = {"PATH": f"{bin_dir}:{os.environ.get('PATH', '/usr/bin:/bin')}", "HOME": str(self.tmp),
                    "XDG_RUNTIME_DIR": str(self.tmp / "run"), "XDG_STATE_HOME": str(self.tmp / "state"),
                    "XDG_CONFIG_HOME": str(self.tmp / "config"), "MOOS_BAR_CONF": str(BAR_CONF),
                    "FAKE_SHELL_JS": str(self.tmp / "shell.js"), "FAKE_DOCK": str(self.dock),
                    "FAKE_SHELL_DOWN": str(self.tmp / "down"), "LANG": "C.UTF-8"}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_tool(self):
        return subprocess.run(["bash", str(BAR_APPLY), "retire-pins"], env=self.env, capture_output=True,
                              text=True, timeout=60)

    def launchers(self):
        dock = json.loads(self.dock.read_text())
        return [w["config"].get("launchers") for p in dock["panels"] for w in p["widgets"]
                if w["type"] == "org.kde.plasma.icontasks"]

    def test_only_the_retired_pin_leaves_every_dock(self):
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("removed=2 left=0", result.stdout)
        self.assertEqual(self.launchers(), [
            "applications:org.moos.moai.desktop,preferred://browser,applications:org.kde.konsole.desktop", ""])
        # Run again: nothing left to remove, still confirmed.
        again = self.run_tool()
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
        self.assertIn("removed=0 left=0", again.stdout)

    def test_an_unreachable_shell_is_a_failure_so_the_marker_waits(self):
        (self.tmp / "down").touch()
        result = self.run_tool()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("did not answer", result.stdout)
        self.assertIn("applications:org.moos.remote.desktop", self.launchers()[0])

    def test_the_seed_and_the_one_time_caller_agree(self):
        bar = BAR_CONF.read_text()
        seed = next(line for line in bar.splitlines() if line.startswith("defaultLaunchers="))
        self.assertNotIn("org.moos.remote.desktop", seed, "Mawj is no longer seeded")
        tool = BAR_APPLY.read_text()
        self.assertIn('RETIRED_PINS="applications:org.moos.remote.desktop"', tool)
        theme = APPLY_THEME.read_text()
        caller = theme[theme.index('retired_pins_marker="${state_dir}/moos-dock-retired-pins.v1"'):]
        caller = caller[:caller.index("\nfi\n") + 4]
        self.assertIn('if [ ! -e "$retired_pins_marker" ]', caller, "once per account")
        self.assertIn('if moos-bar-apply retire-pins >>"$log" 2>&1; then', caller, "marked only on success")
        self.assertLess(theme.index("retired_pins_marker="), theme.index('\nif [ -e "$marker" ]; then'),
                        "runs before the revision fast path, so a failed attempt retries at the next login")

    def test_post_update_accepts_mawj_retirement_and_personal_repinning(self):
        source = POST_UPDATE.read_text()
        start = source.index('head_ "The dock actually has MoOS')
        end = source.index('head_ "The disk cannot fill itself"', start)
        dock_check = source[start:end]
        commands = r'''
head_() { :; }
ok() { :; }
bad() { printf '%s\n' "$1"; failures=$((failures + 1)); }
kreadconfig6() { printf '%s\n' "$DOCK_LAUNCHERS"; }
failures=0
'''
        seed = next(line for line in BAR_CONF.read_text().splitlines() if line.startswith("defaultLaunchers="))
        default_pins = seed.split("=", 1)[1]
        moai = "applications:org.moos.moai.desktop"
        moplayer = "applications:org.moos.moplayer.desktop"
        mawj = "applications:org.moos.remote.desktop"
        cases = [
            (default_pins, None),
            (f"{default_pins},{mawj}", None),
            (f"{moai},{mawj}", "org.moos.moplayer"),
            (moplayer, "org.moos.moai"),
        ]
        for launchers, missing_app in cases:
            with self.subTest(launchers=launchers):
                result = subprocess.run(
                    ["bash", "-c", commands + dock_check + 'exit "$failures"'],
                    env={**self.env, "DOCK_LAUNCHERS": launchers},
                    capture_output=True, text=True, timeout=5,
                )
                self.assertEqual(result.returncode, int(missing_app is not None), result.stdout + result.stderr)
                if missing_app:
                    self.assertIn(missing_app + " is NOT in the dock", result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
