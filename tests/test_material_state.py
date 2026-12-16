#!/usr/bin/env python3
"""Executable material protocol and event-policy regression tests; no desktop bus."""
import importlib.machinery
import importlib.util
from pathlib import Path
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "system_files/usr/libexec/moos-material-state"
loader = importlib.machinery.SourceFileLoader("material_state", str(SOURCE))
spec = importlib.util.spec_from_loader(loader.name, loader)
module = importlib.util.module_from_spec(spec)
loader.exec_module(module)


class MaterialStateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.publisher = module.Publisher(self.temp.name)
        self.jobs = {}
        self.serial = 0
        self.answer = True
        self.probes = 0
        def probe():
            self.probes += 1
            if isinstance(self.answer, Exception):
                raise self.answer
            return self.answer
        def schedule(delay, callback):
            self.serial += 1
            self.jobs[self.serial] = (delay, callback)
            return self.serial
        self.state = module.State(self.publisher, probe, schedule, lambda key: self.jobs.pop(key))
        self.addCleanup(self.state.close)

    def names(self):
        return {"state-" + p.name.split("-", 2)[2] for p in self.publisher.directory.iterdir()}

    def tick(self):
        key = min(self.jobs)
        return self.jobs.pop(key)[1]()

    def test_startup_is_private_and_off(self):
        self.assertEqual(self.names(), {"state-off-clear"})
        self.assertEqual(self.publisher.directory.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.probes, 0)

    def test_event_debounce_and_one_finite_retry(self):
        for _ in range(20):
            self.state.changed()
        self.assertEqual(len(self.jobs), 1)
        self.assertFalse(self.tick())
        self.assertEqual(self.names(), {"state-on-clear"})
        self.assertEqual(len(self.jobs), 1)
        self.assertFalse(self.tick())
        self.assertEqual(self.probes, 2)
        self.assertFalse(self.jobs, "no recurring poll may remain")

    def test_event_immediately_invalidates_previous_on(self):
        self.publisher.publish(True)
        self.state.changed()
        self.assertEqual(self.names(), {"state-off-clear"})

    def test_failure_unknown_and_false_are_off(self):
        for answer in (False, None, "true", 1, RuntimeError("bus lost")):
            self.answer = answer
            self.state.refresh(False)
            self.assertEqual(self.names(), {"state-off-clear"})

    def test_reload_race_second_probe_corrects_result(self):
        self.state.changed()
        self.tick()
        self.answer = False
        self.tick()
        self.assertEqual(self.names(), {"state-off-clear"})

    def test_close_removes_markers_and_cancels_events(self):
        self.state.changed()
        self.state.close()
        self.assertEqual(self.names(), set())
        self.assertFalse(self.jobs)
        self.state.changed()
        self.state.refresh()
        self.assertEqual(self.names(), set())

    def test_symlink_directory_is_refused(self):
        with tempfile.TemporaryDirectory() as runtime:
            (Path(runtime) / "moos-material").symlink_to(self.publisher.directory)
            with self.assertRaises(RuntimeError):
                module.Publisher(runtime)

    def test_symlink_marker_is_not_followed(self):
        target = Path(self.temp.name) / "private"
        target.write_text("untouched")
        (self.publisher.directory / "state-1-on-clear").symlink_to(target)
        with self.assertRaises(OSError):
            self.publisher.publish(True)
        self.assertEqual(target.read_text(), "untouched")

    def test_clarity_is_one_valid_marker_and_follows_events(self):
        selected = "clear"
        self.state.clarity_probe = lambda: selected
        self.state.refresh(False)
        self.assertEqual(self.names(), {"state-on-clear"})
        selected = "solid"
        self.state.changed()
        self.tick()
        self.assertEqual(self.names(), {"state-on-solid"})

    def test_invalid_clarity_falls_back_to_clear(self):
        self.state.clarity_probe = lambda: "transparent-ish"
        self.state.refresh(False)
        self.assertEqual(self.names(), {"state-on-clear"})

    def test_xdg_clarity_reader_is_read_only_and_prioritised(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            user = root / "user"
            system = root / "system"
            user.mkdir()
            system.mkdir()
            (system / "moos-appearancerc").write_text(
                "[Material]\nClarity=balanced\n", encoding="utf-8")
            old = dict(os.environ)
            try:
                os.environ["XDG_CONFIG_HOME"] = str(user)
                os.environ["XDG_CONFIG_DIRS"] = str(system)
                self.assertEqual(module.read_clarity_preference(), "balanced")
                self.assertFalse((user / "moos-appearancerc").exists())
                (user / "moos-appearancerc").write_text(
                    "[Material]\nClarity=solid\n", encoding="utf-8")
                self.assertEqual(module.read_clarity_preference(), "solid")
            finally:
                os.environ.clear()
                os.environ.update(old)


class NativeService(unittest.TestCase):
    """The real service on a private session bus. SIGTERM must stop it through its GLib
    signal source, which removes the markers and exits 0, with no deprecation on stderr.
    GLib 2.80 moved that source to GLibUnix, and PyGObject printed a warning about the old
    name at every session start. A planted copy with the old call first proves this runtime
    prints that warning; without that, a clean stderr would prove nothing."""

    WARNING = "unix_signal_add is deprecated"

    def setUp(self):
        if not shutil.which("dbus-daemon"):
            self.skipTest("dbus-daemon is not installed")
        try:
            import gi  # noqa: F401  (the service itself imports it)
        except ImportError:
            self.skipTest("PyGObject is not installed")
        self.tmp = Path(tempfile.mkdtemp(prefix="moos-material-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.run_dir = self.tmp / "run"
        self.run_dir.mkdir(mode=0o700)
        conf = self.tmp / "bus.conf"
        conf.write_text(f'<busconfig><type>session</type><listen>unix:path={self.run_dir}/bus</listen>'
                        '<auth>EXTERNAL</auth><policy context="default"><allow send_destination="*"/>'
                        '<allow receive_sender="*"/><allow own="*"/></policy></busconfig>', encoding="utf-8")
        bus = subprocess.Popen(["dbus-daemon", "--nofork", f"--config-file={conf}"],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.stop, bus)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not (self.run_dir / "bus").is_socket():
            time.sleep(0.05)
        self.assertTrue((self.run_dir / "bus").is_socket(), "the private bus never started")
        self.env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C.UTF-8",
                    "HOME": str(self.tmp), "XDG_CONFIG_HOME": str(self.tmp / "config"),
                    "XDG_CONFIG_DIRS": str(self.tmp / "no-system-config"),
                    "XDG_RUNTIME_DIR": str(self.run_dir),
                    "DBUS_SESSION_BUS_ADDRESS": f"unix:path={self.run_dir}/bus"}

    @staticmethod
    def stop(process):
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    def serve_then_terminate(self, script):
        log = self.tmp / f"{script.name}.stderr"
        with log.open("w", encoding="utf-8") as stderr:
            process = subprocess.Popen([sys.executable, "-s", "-B", str(script)], env=self.env,
                                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=stderr)
        self.addCleanup(lambda: process.poll() is None and self.stop(process))
        markers = self.run_dir / "moos-material"
        # The first marker is published before the signal sources exist. Every later one, and
        # any marker still present two seconds on, is published after them.
        first, deadline = None, time.monotonic() + 15
        while time.monotonic() < deadline and process.poll() is None:
            names = [path.name for path in markers.glob("state-*")] if markers.is_dir() else []
            if names and first is None:
                first, settled = names[0], time.monotonic() + 2
            elif names and (names[0] != first or time.monotonic() >= settled):
                break
            time.sleep(0.02)
        self.assertIsNone(process.poll(), f"{script.name} exited early: {log.read_text(encoding='utf-8')}")
        self.assertIsNotNone(first, f"{script.name} never published its state")
        process.send_signal(signal.SIGTERM)
        self.assertEqual(process.wait(timeout=10), 0, f"{script.name} did not stop through its handler")
        self.assertEqual(list(markers.glob("state-*")), [], f"{script.name} left its markers behind")
        return log.read_text(encoding="utf-8")

    def test_sigterm_stops_cleanly_without_a_deprecated_signal_source(self):
        fixed = "    signal_add = unix_signal_add()\n"
        source = SOURCE.read_text(encoding="utf-8")
        self.assertEqual(source.count(fixed), 1, "the signal-source line this test plants against has changed")
        mutant = self.tmp / "old-signal-source"
        mutant.write_text(source.replace(fixed, "    signal_add = GLib.unix_signal_add\n"), encoding="utf-8")
        old = self.serve_then_terminate(mutant)
        current = self.serve_then_terminate(SOURCE)
        if self.WARNING not in old:
            self.skipTest("this PyGObject does not deprecate GLib.unix_signal_add")
        self.assertNotIn(self.WARNING, current)


if __name__ == "__main__":
    unittest.main()
