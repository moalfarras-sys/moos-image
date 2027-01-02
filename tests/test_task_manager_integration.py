#!/usr/bin/env python3
"""Mirsad and the native System Monitor, reached from the launcher, shortcut and Store.

The router uses an inert setsid substitute. Signal checks target only a
disposable child. File checks use an isolated temporary directory.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "system_files/usr/share/applications/org.kde.plasma-systemmonitor.desktop"
ROUTER = ROOT / "system_files/usr/bin/moos-open"


class TaskManager(unittest.TestCase):
    def test_native_monitor_keeps_one_upstream_launcher(self):
        self.assertFalse(DESKTOP.exists(), "native System Monitor is integrated without forking its launcher")
        self.assertFalse((DESKTOP.parent / "org.moos.task-manager.desktop").exists(),
                         "a second launcher would duplicate the same native application")

    def route(self, url, *, legacy=False):
        with tempfile.TemporaryDirectory(prefix="moos-task-manager-") as raw:
            home = Path(raw)
            bin_dir = home / "bin"
            bin_dir.mkdir()
            calls = home / "calls"
            stub = bin_dir / "setsid"
            # Publish only a complete argv. A detached writer can be preempted
            # after truncating the file and before printf writes the first byte.
            stub.write_text('#!/bin/sh\n'
                            'printf "%s\\n" "$@" > "$MOOS_PROBE_CALLS.tmp" && '
                            'mv "$MOOS_PROBE_CALLS.tmp" "$MOOS_PROBE_CALLS"\n')
            stub.chmod(0o755)
            silent = '#!/bin/sh\nexit 0\n'
            for name in ("notify-send", "kdialog"):
                p = bin_dir / name
                p.write_text(silent)
                p.chmod(0o755)
            env = {"HOME": str(home), "PATH": str(bin_dir) + ":/usr/bin:/bin",
                   "LANG": "C.UTF-8", "MOOS_PROBE_CALLS": str(calls),
                   "DBUS_SESSION_BUS_ADDRESS": "unix:path=" + str(home / "no-bus")}
            router = ROUTER
            if legacy:
                router = bin_dir / "moos-open"
                shutil.copy(ROUTER, router)
            result = subprocess.run(["bash", str(router), url], env=env,
                                    capture_output=True, text=True, timeout=5)
            end = time.monotonic() + 1
            while result.returncode == 0 and not calls.exists() and time.monotonic() < end:
                time.sleep(.01)
            return result.returncode, calls.read_text().splitlines() if calls.exists() else []

    def test_store_route_opens_the_real_native_apps_page_without_a_terminal(self):
        code, argv = self.route("moos://app/task-manager", legacy=True)
        self.assertEqual(code, 0)
        self.assertEqual(argv, ["plasma-systemmonitor", "--page-id", "applications.page"])

    def test_store_opens_the_installed_mirsad_without_arguments(self):
        code, argv = self.route("moos://app/task-manager")
        self.assertEqual((code, argv), (0, [str(ROUTER.with_name("moos-mirsad"))]))
        entry = DESKTOP.with_name("org.moos.mirsad.desktop")
        self.assertIn("X-KDE-Shortcuts=Ctrl+Shift+Esc,Alt+Shift+Del", entry.read_text())
        self.assertEqual((entry.parents[1] / "kglobalaccel" / entry.name).resolve(), entry)

    def test_url_cannot_supply_a_process_or_arbitrary_command(self):
        code, argv = self.route("moos://app/task-manager/kill-all")
        self.assertEqual((code, argv), (2, []))

    def test_my_apps_exposes_the_same_fixed_route(self):
        ui = ROOT / "system_files/usr/share/moos/apps/store"
        self.assertIn('"task-manager": "moos://app/task-manager"', (ui / "main.qml").read_text())
        self.assertIn('openSystemRoute("task-manager")', (ui / "LibraryPage.qml").read_text())


class Mirsad(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import sys
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(ROOT / "system_files/usr/share/moos/mirsad"))
        import mirsad_linux
        cls.linux = mirsad_linux

    def test_only_the_confirmed_process_may_receive_a_signal(self):
        from unittest.mock import patch
        linux = self.linux
        # The fixture has no app.slice in a CI container. Simulate only
        # admission of this disposable child and use a real pidfd.
        with subprocess.Popen(["sleep", "30"]) as child:
            try:
                current = dict(linux.process(child.pid), allowed=True)
                with patch.object(linux, "process", return_value=current):
                    for key in ("key", "exe", "name", "allowed"):
                        with self.assertRaises(PermissionError):
                            linux.signal_process({**current, key: False})
                        self.assertIsNone(child.poll())
                    linux.signal_process(current)
                    self.assertEqual(child.wait(timeout=3), -15)
            finally:
                if child.poll() is None:
                    child.terminate()

    def test_protected_processes_and_file_operations(self):
        linux = self.linux
        self.assertFalse(linux.process(os.getpid())["allowed"])
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            path = root / "سلام # ?.txt"
            path.write_text("before")
            alias = root / "alias"
            os.link(path, alias)
            link = root / "link"
            link.symlink_to(path)
            for invalid in (root, link, Path("relative")):
                with self.assertRaises(ValueError):
                    linux.file_identity(invalid)
            identity = linux.file_identity(path)
            key = linux.process(os.getpid())["key"]
            with alias.open():
                self.assertIn(key, linux.holders(path, identity)[0])
            self.assertNotIn(key, linux.holders(path, identity)[0])
            self.assertEqual(linux.file_target(path, identity, None), "trash:/")
            with self.assertRaises(FileExistsError):
                linux.file_target(path, identity, root)
            path.write_text("different file size")
            with self.assertRaises(PermissionError):
                linux.file_target(path, identity, None)

    def test_live_sample_has_no_invented_startup_cpu_or_bandwidth(self):
        sampler = self.linux.Sampler()
        first = sampler.sample()
        self.assertEqual([first[k] for k in ("cpu", "disk", "network")], [-1] * 3)
        second = sampler.sample()
        self.assertTrue(0 <= second["cpu"] <= 100)
        self.assertTrue(0 <= second["memory"] <= 100)
        self.assertTrue(any(row["pid"] == os.getpid() for row in second["rows"]))


if __name__ == "__main__":
    unittest.main()
