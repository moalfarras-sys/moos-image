#!/usr/bin/env python3
"""A program that dies while reading the file index must not make the index grow for ever.

WHY THIS EXISTS

On the Oracle A1 on 2026-12-16 a timeout killed `balooctl6 status` while it read Baloo's
index. Its LMDB reader slot stayed behind, pinning one snapshot, so LMDB could reuse no page
freed after it. A full test run then churned thousands of files: the index grew from 3.0 GB
to 76 GB in under an hour, /var reached zero bytes free and the browser crashed. Baloo clears
dead slots only when baloo_file opens the index (baloo 6.32 src/engine/database.cpp), so the
growth lasts until the indexer restarts. The rebuilt index held the same home in 17.7 MB.

`moos-index-policy --release-readers` runs LMDB's own check from outside the indexer, every
quarter hour while kde-baloo.service runs (moos-index-readers.timer).

HOW THIS PROVES IT

A private LMDB environment laid out like Baloo's (one file plus `-lock`, MDB_NOSUBDIR) and the
real liblmdb. This process is the indexer: it writes and deletes the same records in rounds.
A child process opens a read transaction and is killed, exactly as the timeout killed
balooctl6. Then:

  * with no dead reader the file stays the same size round after round;
  * after the kill it grows every round, and keeps growing while nobody releases the slot;
  * the real helper releases exactly that one slot and the growth stops;
  * a LIVE reader is never released: the helper stays quiet and the snapshot it holds stays
    pinned, which is LMDB's contract, until that reader itself exits.

This is evidence about LMDB and the helper. It is not a native Baloo journey; the incident
above is the native observation.
"""
from __future__ import annotations

import ctypes
import os
import signal
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "system_files/usr/libexec/moos-index-policy"
UNITS = ROOT / "system_files/usr/lib/systemd/user"
LMDB = ("liblmdb.so.0.0.0", "liblmdb.so.0")  # Fedora ships only the full SONAME

MDB_NOSUBDIR, MDB_NOSYNC, MDB_RDONLY, MDB_NOMETASYNC = 0x4000, 0x10000, 0x20000, 0x40000
RECORDS, VALUE = 200, 1024
QUIET_GROWTH = 64 * 1024        # a settled file may still move by a page or two
PINNED_GROWTH = 1024 * 1024     # 20 pinned rounds of 200 KiB of records: well over 1 MiB


class Static(unittest.TestCase):
    def test_the_timer_runs_only_with_the_indexer(self):
        link = UNITS / "kde-baloo.service.wants/moos-index-readers.timer"
        self.assertTrue(link.is_symlink())
        self.assertEqual(os.readlink(link), "../moos-index-readers.timer")
        timer = (UNITS / "moos-index-readers.timer").read_text(encoding="utf-8")
        for line in ("PartOf=kde-baloo.service", "WantedBy=kde-baloo.service", "OnUnitActiveSec=15min",
                     "ConditionUser=!@system"):
            self.assertIn(line, timer)
        service = (UNITS / "moos-index-readers.service").read_text(encoding="utf-8")
        self.assertIn("ExecStart=/usr/libexec/moos-index-policy --release-readers", service)
        self.assertIn("Type=oneshot", service)

    def test_the_login_policy_unit_is_unchanged(self):
        # The quarter-hour job must never reach the policy path, which may stop and purge Baloo.
        policy = (UNITS / "moos-index-policy.service").read_text(encoding="utf-8")
        self.assertIn("ExecStart=/usr/libexec/moos-index-policy --purge", policy)
        source = HELPER.read_text(encoding="utf-8")
        self.assertIn("    if args.release_readers:\n        return release_readers_command()\n\n"
                      "    wanted_budget = read_budget()", source)


def lmdb_name() -> str | None:
    for name in LMDB:
        try:
            ctypes.CDLL(name)
        except OSError:
            continue
        return name
    return None


class Val(ctypes.Structure):
    _fields_ = [("mv_size", ctypes.c_size_t), ("mv_data", ctypes.c_void_p)]


READER = textwrap.dedent("""
    import ctypes, sys, time
    lmdb = ctypes.CDLL(sys.argv[2])
    env, txn = ctypes.c_void_p(), ctypes.c_void_p()
    assert lmdb.mdb_env_create(ctypes.byref(env)) == 0
    lmdb.mdb_env_set_mapsize(env, ctypes.c_size_t(1 << 30))
    assert lmdb.mdb_env_open(env, sys.argv[1].encode(), 0x4000 | 0x20000, 0o664) == 0
    assert lmdb.mdb_txn_begin(env, None, 0x20000, ctypes.byref(txn)) == 0
    print("reading", flush=True)
    time.sleep(600)
""")


@unittest.skipUnless(lmdb_name(), "the LMDB library is required; it ships with Baloo")
class Native(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="moos-index-readers-")
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name) / "data"
        (self.data / "baloo").mkdir(parents=True)
        self.index = self.data / "baloo/index"
        lmdb = self.lmdb = ctypes.CDLL(lmdb_name())
        lmdb.mdb_env_create.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
        lmdb.mdb_env_set_mapsize.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
        lmdb.mdb_env_open.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint, ctypes.c_uint]
        lmdb.mdb_txn_begin.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint,
                                       ctypes.POINTER(ctypes.c_void_p)]
        lmdb.mdb_dbi_open.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint,
                                      ctypes.POINTER(ctypes.c_uint)]
        lmdb.mdb_put.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.POINTER(Val), ctypes.POINTER(Val),
                                 ctypes.c_uint]
        lmdb.mdb_del.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.POINTER(Val), ctypes.POINTER(Val)]
        lmdb.mdb_txn_commit.argtypes = [ctypes.c_void_p]
        lmdb.mdb_env_close.argtypes = [ctypes.c_void_p]
        lmdb.mdb_env_close.restype = None
        self.env = ctypes.c_void_p()
        self.assertEqual(lmdb.mdb_env_create(ctypes.byref(self.env)), 0)
        lmdb.mdb_env_set_mapsize(self.env, 1 << 30)
        self.assertEqual(lmdb.mdb_env_open(self.env, os.fsencode(self.index),
                                           MDB_NOSUBDIR | MDB_NOSYNC | MDB_NOMETASYNC, 0o664), 0)
        self.addCleanup(lmdb.mdb_env_close, self.env)
        self.value = ctypes.create_string_buffer(b"m" * VALUE, VALUE)
        self.readers: list[subprocess.Popen] = []
        self.addCleanup(self.stop_readers)

    def stop_readers(self):
        for reader in self.readers:
            if reader.poll() is None:
                reader.kill()
            reader.wait()
            reader.stdout.close()

    def txn(self, body):
        txn, dbi = ctypes.c_void_p(), ctypes.c_uint()
        self.assertEqual(self.lmdb.mdb_txn_begin(self.env, None, 0, ctypes.byref(txn)), 0)
        self.assertEqual(self.lmdb.mdb_dbi_open(txn, None, 0, ctypes.byref(dbi)), 0)
        body(txn, dbi)
        self.assertEqual(self.lmdb.mdb_txn_commit(txn), 0)

    def churn(self, rounds: int) -> int:
        """Write then delete the same records, as an indexer does for files that come and go."""
        keys = [ctypes.create_string_buffer(b"file-%06d" % i, 11) for i in range(RECORDS)]

        def put(txn, dbi):
            for key in keys:
                k, v = Val(11, ctypes.cast(key, ctypes.c_void_p)), Val(VALUE, ctypes.cast(self.value, ctypes.c_void_p))
                self.assertEqual(self.lmdb.mdb_put(txn, dbi, ctypes.byref(k), ctypes.byref(v), 0), 0)

        def delete(txn, dbi):
            for key in keys:
                k = Val(11, ctypes.cast(key, ctypes.c_void_p))
                self.assertEqual(self.lmdb.mdb_del(txn, dbi, ctypes.byref(k), None), 0)

        for _ in range(rounds):
            self.txn(put)
            self.txn(delete)
        return self.index.stat().st_size

    def reader(self) -> subprocess.Popen:
        child = subprocess.Popen([sys.executable, "-I", "-c", READER, str(self.index), lmdb_name()],
                                 stdout=subprocess.PIPE, text=True)
        self.readers.append(child)
        self.assertEqual(child.stdout.readline().strip(), "reading")
        return child

    def release(self) -> subprocess.CompletedProcess:
        env = dict(os.environ, XDG_DATA_HOME=str(self.data))
        return subprocess.run([sys.executable, "-I", str(HELPER), "--release-readers"], env=env,
                              capture_output=True, text=True, timeout=30)

    def test_a_dead_reader_grows_the_index_until_it_is_released(self):
        settled = self.churn(20)
        self.assertLess(self.churn(20) - settled, QUIET_GROWTH, "no reader: the file must stay put")

        killed = self.reader()
        killed.send_signal(signal.SIGKILL)  # what `timeout` did to balooctl6, minus the polite part
        killed.wait()
        pinned = self.churn(20)
        self.assertGreater(pinned - settled, PINNED_GROWTH, "a dead reader must pin the snapshot (old)")
        still = self.churn(20)
        self.assertGreater(still - pinned, PINNED_GROWTH, "nothing releases it on its own")

        result = self.release()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("released 1 index snapshot(s) left by programs that exited", result.stdout)
        released = self.churn(5)
        self.assertLess(self.churn(20) - released, QUIET_GROWTH, "after release the pages are reused")

        quiet = self.release()
        self.assertEqual((quiet.returncode, quiet.stdout), (0, ""), "a second run has nothing to say")

    def test_a_live_reader_is_left_alone(self):
        settled = self.churn(20)
        live = self.reader()
        result = self.release()
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)
        self.assertIsNone(live.poll())
        held = self.churn(20)
        self.assertGreater(held - settled, PINNED_GROWTH, "a live reader keeps its snapshot")
        live.kill()
        live.wait()
        self.assertIn("released 1", self.release().stdout)

    def test_no_index_is_nothing_to_do(self):
        env = dict(os.environ, XDG_DATA_HOME=str(Path(self.tmp.name) / "empty"))
        result = subprocess.run([sys.executable, "-I", str(HELPER), "--release-readers"], env=env,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_an_unreadable_index_is_a_failure_not_silence(self):
        broken = Path(self.tmp.name) / "broken"
        (broken / "baloo").mkdir(parents=True)
        (broken / "baloo/index").write_bytes(b"not an LMDB environment\n" * 512)
        (broken / "baloo/index-lock").write_bytes(b"")
        env = dict(os.environ, XDG_DATA_HOME=str(broken))
        result = subprocess.run([sys.executable, "-I", str(HELPER), "--release-readers"], env=env,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("could not check", result.stdout)

if __name__ == "__main__":
    unittest.main()
