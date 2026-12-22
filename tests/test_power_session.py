#!/usr/bin/env python3
"""Check AC-only defaults and the concurrent desktop/headless login transaction."""
import configparser
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

OVERLAY = Path(__file__).resolve().parents[1] / "system_files"
UNITS = OVERLAY / "usr/lib/systemd/user"
WATCH = "drkonqi-sentry-postman.path"
DROP = UNITS / (WATCH + ".d/30-moos-path-ordering.conf")
POLICY = OVERLAY / "etc/xdg/powerdevilrc"
SERVICES = ("moai-control.service", "moai-gateway.service")


class PowerSession(unittest.TestCase):
    def test_ac_only_without_lock_or_lid_changes(self):
        config = configparser.ConfigParser(interpolation=None)
        config.optionxform = str
        config.read(POLICY)
        self.assertEqual({name: dict(config[name]) for name in config.sections()}, {
            "AC][Display": {"DimDisplayWhenIdle": "false", "TurnOffDisplayWhenIdle": "false"},
            "AC][SuspendAndShutdown": {"AutoSuspendAction": "0"},
        })

    @unittest.skipUnless(shutil.which("kreadconfig6"), "requires native KDE configuration")
    def test_native_config_respects_personal_and_battery_policy(self):
        with tempfile.TemporaryDirectory() as home:
            cfg = Path(home) / ".config"
            cfg.mkdir()
            env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=str(cfg),
                       XDG_CONFIG_DIRS=str(POLICY.parent), DBUS_SESSION_BUS_ADDRESS="unix:path=/missing")
            def read(profile, group, key):
                return subprocess.check_output(
                    ["kreadconfig6", "--file", "powerdevilrc", "--group", profile,
                     "--group", group, "--key", key, "--default", "unset"],
                    text=True, env=env, timeout=5).strip()
            for profile in ("AC", "Battery", "LowBattery"):
                for key in ("DimDisplayWhenIdle", "TurnOffDisplayWhenIdle"):
                    self.assertEqual(read(profile, "Display", key), "false" if profile == "AC" else "unset")
                self.assertEqual(read(profile, "SuspendAndShutdown", "AutoSuspendAction"),
                                 "0" if profile == "AC" else "unset")
            personal = cfg / "powerdevilrc"
            contents = "[AC][Display]\nTurnOffDisplayWhenIdle=true\n[Battery][Display]\nDimDisplayWhenIdle=true\n"
            personal.write_text(contents)
            self.assertEqual(read("AC", "Display", "TurnOffDisplayWhenIdle"), "true")
            self.assertEqual(read("AC", "Display", "DimDisplayWhenIdle"), "false")
            self.assertEqual(read("Battery", "Display", "DimDisplayWhenIdle"), "true")
            self.assertEqual(personal.read_text(), contents)

    def test_keep_vendor_path_watch_and_shutdown(self):
        drop = configparser.ConfigParser(interpolation=None)
        drop.read(DROP)
        self.assertEqual(drop.sections(), ["Unit"])
        self.assertEqual(dict(drop["Unit"]), {
            "defaultdependencies": "no", "before": "shutdown.target", "conflicts": "shutdown.target"})

    @unittest.skipUnless(shutil.which("systemd-analyze"), "requires the native systemd solver")
    def test_login_transaction(self):
        # The V3 starts both targets together. Each old edge can discard a job
        # while verify still returns success. No unit runs on the session bus.
        units = {
            "session-proof.target": "Wants=default.target plasma-workspace.target",
            "default.target": "Requires=basic.target\nAfter=basic.target",
            "basic.target": "Wants=paths.target\nAfter=paths.target",
            "shutdown.target": "DefaultDependencies=no",
            "paths.target": "",
            "graphical-session.target": "Requires=basic.target",
            "plasma-workspace.target": "Requires=plasma-core.target graphical-session.target\n"
                                       "Wants=plasma-powerdevil.service\nBefore=graphical-session.target",
            "plasma-core.target": "Wants=" + WATCH + " drkonqi-coredump-cleanup.service",
            "plasma-powerdevil.service": "PartOf=graphical-session.target\nAfter=plasma-core.target",
            "drkonqi-coredump-cleanup.service": "PartOf=plasma-core.target\nAfter=default.target",
            WATCH: "After=default.target\nPartOf=plasma-core.target\n[Path]\nPathExistsGlob=%C/drkonqi/sentry-envelopes/*",
            "drkonqi-sentry-postman.service": "After=plasma-core.target",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, edges in units.items():
                body = "[Unit]\n" + edges + "\n"
                if name.endswith(".service"):
                    body += "[Service]\nExecStart=/usr/bin/true\n"
                (root / name).write_text(body)
            wants = root / "default.target.wants"
            wants.mkdir()
            for name in SERVICES:
                (wants / name).symlink_to(root / name)
            drop = root / DROP.relative_to(UNITS)
            drop.parent.mkdir()
            env = dict(os.environ, SYSTEMD_UNIT_PATH=tmp, HOME=tmp, XDG_RUNTIME_DIR=tmp, LC_ALL="C",
                       DBUS_SESSION_BUS_ADDRESS="unix:path=/missing")
            for old in (*SERVICES, WATCH, None):
                with self.subTest(old=old):
                    for name in SERVICES:
                        source = (UNITS / name).read_text()
                        self.assertIn("WantedBy=default.target", source)
                        # Use actual dependencies without requiring installed executables.
                        edges = source.split("[Service]")[0]
                        if old == name:
                            edges += "\nAfter=graphical-session.target\n"
                        (root / name).write_text(edges + "\n[Service]\nExecStart=/usr/bin/true\n")
                    if old == WATCH:
                        drop.unlink(missing_ok=True)
                    else:
                        shutil.copyfile(DROP, drop)
                    result = subprocess.run(
                        ["systemd-analyze", "--user", "verify", "--man=no", "--generators=no",
                         str(root / "session-proof.target")],
                        env=env, capture_output=True, text=True, timeout=15)
                    log = result.stderr + result.stdout
                    self.assertEqual(result.returncode, 0, log)
                    self.assertEqual("Found ordering cycle" in log, old is not None, log)
                    self.assertEqual("deleted to break ordering cycle" in log, old is not None, log)
                    if old:
                        self.assertIn(old, log)


if __name__ == "__main__":
    unittest.main()
