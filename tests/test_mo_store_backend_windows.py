#!/usr/bin/env python3
"""A portable Windows program from Mo Store's catalogue: its own folder, its own prefix, no window.

  WindowsPortable   moos-storectl's windows-portable kind with a recording runtime: the pinned
                    download, the PE32+ check (a 32-bit program is refused by name), a prefix
                    created once with a clean environment that cannot reach a display or the
                    session bus, the density, the launcher, the record, updates that keep the
                    prefix, and a removal that never follows the prefix's links into home;
  RunForeignApp     `moos-run-foreign --app <id>` itself, with a stub runtime on PATH: every
                    path recomputed from the id, the program confined to its folder, its own log;
  RealRuntimeProof  opt-in (MOOS_WINDOWS_PROOF_EXE=<a 64-bit .exe>): the real runtime creates and
                    removes a prefix in a private home. The program itself is never started.
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import shlex
import struct
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest import mock
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "system_files/usr/bin/moos-storectl"
RUNNER = ROOT / "system_files/usr/bin/moos-run-foreign"
LOADER = importlib.machinery.SourceFileLoader("moos_storectl_backend_windows", str(SCRIPT))
SPEC = importlib.util.spec_from_loader(LOADER.name, LOADER)
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[LOADER.name] = MODULE
LOADER.exec_module(MODULE)
sys.path.insert(0, str(ROOT / "system_files/usr/lib/moos"))
import moos_appdrop as appdrop  # noqa: E402

APP = "tinyterm"


def pe(machine: int = 0x8664, magic: int = 0x20b, tail: bytes = b"") -> bytes:
    data = bytearray(256)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 60, 64)
    data[64:68] = b"PE\0\0"
    struct.pack_into("<H", data, 68, machine)
    struct.pack_into("<H", data, 84, 2)          # the optional header's size: its magic, no more
    struct.pack_into("<H", data, 88, magic)
    return bytes(data) + tail


def zipped(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as bundle:
        for name, data in members.items():
            bundle.writestr(name, data)
    return buffer.getvalue()


class Response(io.BytesIO):
    def __init__(self, url: str, body: bytes):
        super().__init__(body)
        self.url = url
        self.headers = {"Content-Length": str(len(body))}

    def geturl(self):
        return self.url


class Opener:
    def __init__(self):
        self.files: dict[str, bytes] = {}

    def open(self, request, timeout=30):
        return Response(request.full_url, self.files[request.full_url])


class Runtime:
    """Records the runtime's argv. `wineboot` makes the prefix files a real one would leave; the
    template's copy is made by the real `cp`, exactly as the backend asked for it."""

    def __init__(self, dpi: str = "240", version: str = "wine-11.0 (Staging)"):
        self.commands: list[list[str]] = []
        self.probes: list[list[str]] = []
        self.spawned: list[list[str]] = []
        self.cancel_on: str | None = None
        self.dpi = dpi
        self.version = version

    @staticmethod
    def environment(argv: list[str]) -> dict[str, str]:
        start = argv.index("-i") + 1
        values = {}
        for part in argv[start:]:
            if "=" not in part or part.startswith("/"):
                break
            key, _, value = part.partition("=")
            values[key] = value
        return values

    def run_cancellable(self, argv, should_cancel):
        argv = list(argv)
        self.commands.append(argv)
        if self.cancel_on and self.cancel_on in argv:
            return MODULE.CommandResult(143, "cancelled", True)
        if argv[0] == MODULE.CP_TOOL:
            done = subprocess.run(argv, capture_output=True, text=True, timeout=60)
            return MODULE.CommandResult(done.returncode, done.stderr.strip())
        if "wineboot" in argv:
            prefix = Path(self.environment(argv)["WINEPREFIX"])
            (prefix / "drive_c/users/me").mkdir(parents=True, exist_ok=True)
            (prefix / "drive_c/windows/system32").mkdir(parents=True, exist_ok=True)
            (prefix / "drive_c/windows/system32/kernel32.dll").write_bytes(b"MZ" + b"\0" * 4094)
            for name in ("system.reg", "user.reg", "userdef.reg"):
                (prefix / name).write_text("WINE REGISTRY Version 2\n", encoding="utf-8")
        return MODULE.CommandResult(0)

    def capture(self, argv, timeout=30):
        self.probes.append(list(argv))
        if argv[0] == MODULE.XRDB:
            return MODULE.CommandResult(0, "", False, f"Xft.dpi:\t{self.dpi}\n")
        if argv[-2:] == [MODULE.WINE, "--version"]:
            return MODULE.CommandResult(0, "", False, f"{self.version}\n")
        return MODULE.CommandResult(0, "", False, "")

    def spawn(self, argv):
        self.spawned.append(list(argv))

    def gpu_guard(self):
        pass


class Isolated(unittest.TestCase):
    ISOLATED = ("HOME", "XDG_CACHE_HOME", "XDG_RUNTIME_DIR", "XDG_DATA_HOME", "XDG_STATE_HOME",
                "XDG_CONFIG_HOME", "XDG_DATA_DIRS", "DBUS_SESSION_BUS_ADDRESS", "DISPLAY",
                "WAYLAND_DISPLAY", "PATH", "LANG")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.home = self.base / "home"
        self.home.mkdir()
        saved = {name: os.environ.get(name) for name in self.ISOLATED}

        def restore():
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
        self.addCleanup(restore)
        os.environ.update(
            HOME=str(self.home), XDG_CACHE_HOME=str(self.home / ".cache"),
            XDG_RUNTIME_DIR=str(self.base / "run"), XDG_DATA_HOME=str(self.home / ".local/share"),
            XDG_STATE_HOME=str(self.home / ".local/state"), XDG_CONFIG_HOME=str(self.home / ".config"),
            XDG_DATA_DIRS=str(self.base / "system-share"),
            DBUS_SESSION_BUS_ADDRESS="unix:path=/nonexistent",
            # What the Store window would pass on: these must NOT reach the runtime's setup.
            DISPLAY=":0", WAYLAND_DISPLAY="wayland-0", LANG="ar_SA.UTF-8",
            PATH=str(self.base / "no-tools"),
        )
        (self.base / "run").mkdir(mode=0o700)
        self.windows = self.home / ".local/share/moos/windows-apps"


class WindowsFixture(Isolated):
    def setUp(self):
        super().setUp()
        tools = self.base / "image-tools"
        tools.mkdir()
        patches = {}
        for name in ("WINE", "WINESERVER", "TIMEOUT_TOOL", "ENV_TOOL", "XRDB"):
            path = tools / name.lower()
            path.write_text("#!/bin/false\n", encoding="utf-8")
            patches[name] = str(path)
        for name, value in patches.items():
            patcher = mock.patch.object(MODULE, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        for target, value in ((MODULE, "running_arch"), (appdrop, "_refresh_menu")):
            patcher = mock.patch.object(target, value, (lambda: "x86_64") if value == "running_arch"
                                        else (lambda: None))
            patcher.start()
            self.addCleanup(patcher.stop)
        self.opener = Opener()
        self.runtime = Runtime()

    def recipe(self, body: bytes, *, exe: str = "TinyTerm/tinyterm.exe", version: str = "1.0",
               **extra) -> dict:
        url = f"https://publisher.example/tinyterm-{version}-{len(body)}.bin"
        self.opener.files[url] = body
        install = {"kind": "windows-portable", "version": version, "exe": exe,
                   "downloads": {"x86_64": {"url": url, "sha256": hashlib.sha256(body).hexdigest(),
                                            "size": len(body)}},
                   "risk": "downloaded-executable", "requires_review": True, "external": True}
        install.update(extra)
        return {"id": APP, "source": "moos", "en": "Tiny Term", "ar": "تايني تيرم", "cat": "win",
                "engine": "windows", "arch": ["x86_64"], "install": install}

    def controller(self, recipe: dict) -> MODULE.Controller:
        path = self.base / "catalog.json"
        path.write_text(json.dumps({"apps": [recipe]}), encoding="utf-8")
        return MODULE.Controller(MODULE.JobStore(self.home / ".cache/moos-store"),
                                 adapter_factory=lambda: None, runner=self.runtime,
                                 catalog_path=path, opener=self.opener)

class WindowsPortable(WindowsFixture):
    def test_older_lettered_catalogue_keeps_newer_windows_install(self):
        current = self.controller(self.recipe(pe(tail=b"installed"), exe="tinyterm.exe", version="5.13.2"))
        self.assertEqual(current.install([APP])[0], 0)
        program = self.windows / APP / "app/tinyterm.exe"
        receipt = self.windows / f"{APP}.json"
        before = (program.read_bytes(), receipt.read_bytes())
        older = self.controller(self.recipe(pe(tail=b"previous"), exe="tinyterm.exe", version="5.13.1b"))
        self.assertIsNone(older._pin_update_row(APP, older._catalog()[APP]))
        code, result = older.update(APP)
        self.assertEqual((code, result["state"]), (0, "success"), result)
        self.assertEqual((program.read_bytes(), receipt.read_bytes()), before)

    def test_program_outlives_its_catalogue_recipe(self):
        recipe = self.recipe(zipped({"TinyTerm/tinyterm.exe": pe()}))
        controller = self.controller(recipe)
        self.assertEqual(controller.install([APP])[0], 0)
        controller.catalog_path.write_text('{"apps": []}')
        self.assertEqual(controller.run(APP)[0], 0)
        self.assertEqual(self.runtime.spawned[-1], [MODULE.RUN_FOREIGN, "--app", APP])
        with self.assertRaises(MODULE.StoreError) as error:
            controller.update(APP)
        self.assertEqual(error.exception.message_key, "unsupported_kind")
        self.assertEqual(controller.remove(APP)[0], 0)
        self.assertFalse((self.windows / f"{APP}.json").exists())
        self.assertTrue((self.windows / APP / "prefix/system.reg").is_file())

    def test_kept_files_of_a_retired_program_are_listed_and_deleted_only_on_request(self):
        # Measured on the V3 (2026-11-29): two removed programs kept 2 GB that no Store page
        # showed and no Store action could reach once their catalogue entries were gone.
        recipe = self.recipe(zipped({"TinyTerm/tinyterm.exe": pe(), "TinyTerm/notes.txt": b"mine"}))
        controller = self.controller(recipe)
        self.assertEqual(controller.install([APP])[0], 0)
        self.assertEqual(controller.remove(APP)[0], 0)
        base = self.windows / APP
        self.assertTrue((base / "retained-app/TinyTerm/notes.txt").is_file())
        controller.catalog_path.write_text('{"apps": []}')
        portable = controller._library("moos_windows_portable")
        self.assertTrue(portable.retained_record(MODULE.data_home(), APP))
        self.assertGreater(portable.retained_bytes(MODULE.data_home(), APP), 0)
        # An ordinary remove never reaches kept files.
        with self.assertRaises(MODULE.StoreError):
            controller.remove(APP)
        self.assertTrue((base / "retained-app/TinyTerm/notes.txt").is_file())
        code, result = controller.remove(APP, delete_data=True)
        self.assertEqual((code, result["state"]), (0, "success"), result)
        self.assertFalse(base.exists())
        # Code review, 2026-11-30: a program whose folder was already gone keeps its prefix
        # with a receipt but no retained-app. Those files are kept files too: listed, and
        # deleted on request once the catalogue no longer offers the program.
        controller.catalog_path.write_text(json.dumps({"apps": [recipe]}))
        self.assertEqual(controller.install([APP])[0], 0)
        shutil.rmtree(base / "app")
        self.assertEqual(controller.remove(APP)[0], 0)
        self.assertTrue((base / ".retained.json").is_file())
        self.assertFalse((base / "retained-app").exists())
        self.assertTrue((base / "prefix/system.reg").is_file())
        self.assertTrue(portable.retained_record(MODULE.data_home(), APP))
        controller.catalog_path.write_text('{"apps": []}')
        code, result = controller.remove(APP, delete_data=True)
        self.assertEqual((code, result["state"]), (0, "success"), result)
        self.assertFalse(base.exists())
        # A linked kept folder is still unknown data.
        linked = self.windows / "linked"
        linked.mkdir()
        (linked / "retained-app").symlink_to(self.windows)
        (linked / ".retained.json").write_text('{"schema": 1, "id": "linked"}')
        self.assertFalse(portable.retained_record(MODULE.data_home(), "linked"))
        # Unknown data is never adopted as MoOS's own: a foreign receipt stays.
        stranger = self.windows / "stranger"
        (stranger / "retained-app").mkdir(parents=True)
        (stranger / ".retained.json").write_text('{"schema": 1, "id": "someone-else"}')
        self.assertFalse(portable.retained_record(MODULE.data_home(), "stranger"))

    def test_a_64bit_program_gets_its_own_prefix_launcher_and_record(self):
        recipe = self.recipe(zipped({"TinyTerm/tinyterm.exe": pe(), "TinyTerm/readme.txt": b"hi"}))
        code, result = self.controller(recipe).install([APP])
        self.assertEqual((code, result["state"]), (0, "success"), result)
        base = self.windows / APP
        self.assertTrue((base / "app/TinyTerm/tinyterm.exe").is_file())
        self.assertTrue((base / "prefix/system.reg").is_file())

        runtime_calls = [argv for argv in self.runtime.commands if MODULE.ENV_TOOL in argv]
        self.assertEqual([argv[argv.index(MODULE.ENV_TOOL) + 2 + len(Runtime.environment(argv)):][:2]
                          for argv in runtime_calls],
                         [[MODULE.WINE, "wineboot"], [MODULE.WINE, "reg"], [MODULE.WINESERVER, "--wait"]])
        # The settings folder is made ONCE, as the template, in a staging folder; the program's own
        # folder is a copy of it that can share its extents.
        version_probe = next(argv for argv in self.runtime.probes if argv[-1:] == ["--version"])
        self.assertEqual(version_probe[3:5], [MODULE.ENV_TOOL, "-i"])
        self.assertIn([MODULE.CP_TOOL, "-a", "--reflink=auto", "--no-target-directory", "--",
                       str(self.windows / ".template"), str(base / "prefix")], self.runtime.commands)
        self.assertEqual(json.loads((self.windows / ".template.json").read_text())["wine"],
                         "wine-11.0 (Staging)")
        for argv in runtime_calls + [version_probe]:
            self.assertEqual(argv[:4], [MODULE.TIMEOUT_TOOL, "--kill-after=10", argv[2], MODULE.ENV_TOOL])
            self.assertEqual(argv[4], "-i", "the runtime inherited the session's environment")
            environment = Runtime.environment(argv)
            for leaked in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR"):
                self.assertNotIn(leaked, environment, f"{leaked} reached the runtime's setup")
            self.assertEqual(environment["DBUS_SESSION_BUS_ADDRESS"], "unix:path=/nonexistent")
        for argv in runtime_calls:
            environment = Runtime.environment(argv)
            self.assertEqual(environment["WINEPREFIX"], str(self.windows / ".template.new"))
            self.assertEqual(environment["HOME"], str(self.home))
            self.assertIn("winemenubuilder.exe=d", environment["WINEDLLOVERRIDES"])
            self.assertIn("mscoree,mshtml=", environment["WINEDLLOVERRIDES"])
            self.assertIn("winex11.drv,winewayland.drv=d", environment["WINEDLLOVERRIDES"])
            self.assertEqual((environment["WINEDEBUG"], environment["LANG"]), ("-all", "ar_SA.UTF-8"))
        density = next(argv for argv in runtime_calls if "reg" in argv)
        self.assertEqual(density[-7:], ["/v", "LogPixels", "/t", "REG_DWORD", "/d", "192", "/f"])
        self.assertEqual((self.home / f".local/state/moos-foreign/{APP}/windows-dpi").read_text(), "192\n")

        launcher = (self.home / f".local/share/applications/org.moos.windows.{APP}.desktop")
        lines = launcher.read_text(encoding="utf-8").splitlines()
        for expected in (f"Exec=/usr/bin/moos-run-foreign --app {APP}", "Name=Tiny Term",
                         "Name[ar]=تايني تيرم", "StartupWMClass=tinyterm.exe",
                         f"Icon={MODULE.WINDOWS_FALLBACK_ICON}", f"X-MoOS-WindowsApp={APP}"):
            self.assertIn(expected, lines)
        self.assertFalse(any(line.startswith("Exec=") and "tinyterm.exe" in line for line in lines),
                         "the launcher names a file to run instead of the id")
        record = json.loads((self.windows / f"{APP}.json").read_text(encoding="utf-8"))
        self.assertEqual({key: record[key] for key in ("schema", "id", "version", "sha256", "exe")},
                         {"schema": 1, "id": APP, "version": "1.0",
                          "sha256": recipe["install"]["downloads"]["x86_64"]["sha256"],
                          "exe": "TinyTerm/tinyterm.exe"})
        self.assertIn("installed_at", record)
        self.assertEqual(list((self.home / ".cache/moos-store/downloads").iterdir()), [])

        code, opened = self.controller(recipe).run(APP)
        self.assertEqual(self.runtime.spawned, [[MODULE.GTK_LAUNCH, f"org.moos.windows.{APP}.desktop"]])

    def test_a_single_exe_download_works_too(self):
        recipe = self.recipe(pe(), exe="tinyterm.exe", wm_class="TinyTerm")
        code, result = self.controller(recipe).install([APP])
        self.assertEqual(result["state"], "success", result)
        self.assertTrue((self.windows / APP / "app/tinyterm.exe").is_file())
        self.assertIn("StartupWMClass=TinyTerm", (self.home / f".local/share/applications/"
                      f"org.moos.windows.{APP}.desktop").read_text(encoding="utf-8").splitlines())

    def test_an_exe_name_with_plus_signs_is_its_window_class(self):
        # Found live on 2026-10-14: Notepad++'s default window class, "notepad++.exe", was
        # refused as invalid, so the catalogue's Notepad++ could not be installed at all.
        recipe = self.recipe(pe(), exe="notepad++.exe")
        code, result = self.controller(recipe).install([APP])
        self.assertEqual(result["state"], "success", result)
        self.assertIn("StartupWMClass=notepad++.exe", (self.home / f".local/share/applications/"
                      f"org.moos.windows.{APP}.desktop").read_text(encoding="utf-8").splitlines())

    def test_a_32bit_program_is_refused_by_name_and_leaves_nothing(self):
        recipe = self.recipe(zipped({"TinyTerm/tinyterm.exe": pe(0x14c, 0x10b)}))
        code, result = self.controller(recipe).install([APP])
        self.assertEqual(result["state"], "failed")
        self.assertEqual(result["items"][0]["message_key"], "windows_legacy_program")
        self.assertFalse((self.windows / APP).exists())
        self.assertFalse((self.windows / f"{APP}.json").exists())
        self.assertFalse((self.home / f".local/share/applications/org.moos.windows.{APP}.desktop").exists())
        self.assertFalse(any("wineboot" in argv for argv in self.runtime.commands),
                         "a prefix was created for a program that cannot run")

    def test_a_program_path_outside_its_folder_is_refused(self):
        for exe, body in (("../tinyterm.exe", pe()), ("TinyTerm/missing.exe", zipped({"TinyTerm/x.exe": pe()})),
                          ("TinyTerm/notes.txt", zipped({"TinyTerm/notes.txt": b"hi"})),
                          ("/tinyterm.exe", pe())):
            with self.subTest(exe=exe):
                code, result = self.controller(self.recipe(body, exe=exe)).install([APP])
                self.assertEqual(result["state"], "failed", result)
                self.assertFalse((self.windows / APP).exists())
        link = io.BytesIO()
        with zipfile.ZipFile(link, "w") as bundle:
            info = zipfile.ZipInfo("TinyTerm/tinyterm.exe")
            info.external_attr = (0o120777 << 16)
            bundle.writestr(info, "../../../../etc/passwd")
        code, result = self.controller(self.recipe(link.getvalue())).install([APP])
        self.assertEqual(result["state"], "failed")
        self.assertIn("unsafe_archive", result["items"][0]["message"])

    def test_an_update_keeps_the_prefix_and_swaps_the_program(self):
        first = self.recipe(zipped({"TinyTerm/tinyterm.exe": pe(tail=b"one")}))
        self.controller(first).install([APP])
        settings = self.windows / APP / "prefix/user.reg"
        settings.write_text("the person's settings\n", encoding="utf-8")
        second = self.recipe(zipped({"TinyTerm/tinyterm.exe": pe(tail=b"two")}), version="1.1")
        controller = self.controller(second)
        with mock.patch.object(controller, "_adapter", type("NoFlatpaks", (), {
                "update_candidates": staticmethod(lambda: [])})()):
            pending = controller.check_updates()[1]["items"]
        self.assertEqual(pending, [{"id": APP, "kind": "pin", "name": "Tiny Term", "version": "1.1",
                                    "installed_version": "1.0"}])
        self.runtime.commands.clear()
        code, result = controller.update(APP)
        self.assertEqual((result["state"], result["items"][0]["message_key"]), ("success", "updated"), result)
        self.assertTrue((self.windows / APP / "app/TinyTerm/tinyterm.exe").read_bytes().endswith(b"two"))
        self.assertEqual(settings.read_text(encoding="utf-8"), "the person's settings\n")
        self.assertFalse(any("wineboot" in argv for argv in self.runtime.commands),
                         "an update recreated the prefix and lost the program's settings")
        self.assertEqual(json.loads((self.windows / f"{APP}.json").read_text())["version"], "1.1")

    def test_remove_ends_its_processes_and_follows_no_link_into_home(self):
        self.controller(self.recipe(pe(), exe="tinyterm.exe")).install([APP])
        documents = self.home / "Documents"
        documents.mkdir()
        (documents / "letter.txt").write_text("keep me", encoding="utf-8")
        users = self.windows / APP / "prefix/drive_c/users/me"
        (users / "Documents").symlink_to(documents)
        (self.windows / APP / "prefix/dosdevices").mkdir()
        (self.windows / APP / "prefix/dosdevices/z:").symlink_to("/")
        self.runtime.commands.clear()
        code, result = self.controller(self.recipe(pe(), exe="tinyterm.exe")).remove(APP, delete_data=True)
        self.assertEqual((result["state"], result["items"][0]["message_key"]), ("success", "removed_with_data"), result)
        kill = self.runtime.commands[0]
        self.assertEqual(kill[-2:], [MODULE.WINESERVER, "--kill"])
        self.assertEqual(Runtime.environment(kill)["WINEPREFIX"], str(self.windows / APP / "prefix"))
        self.assertEqual((documents / "letter.txt").read_text(encoding="utf-8"), "keep me")
        self.assertFalse((self.windows / APP).exists())
        self.assertFalse((self.windows / f"{APP}.json").exists())
        self.assertFalse((self.home / f".local/share/applications/org.moos.windows.{APP}.desktop").exists())
        self.assertFalse((self.home / f".local/state/moos-foreign/{APP}").exists())

    def test_remove_keeps_prefix_documents_until_deleting_data_is_chosen(self):
        recipe = self.recipe(pe(), exe="tinyterm.exe")
        controller = self.controller(recipe)
        code, result = controller.install([APP])
        self.assertEqual((code, result["state"]), (0, "success"), result)
        saved = self.windows / APP / "prefix/drive_c/users/me/saved-document.txt"
        saved.write_text("the person's document", encoding="utf-8")
        code, result = controller.remove(APP)
        self.assertEqual((code, result["state"]), (0, "success"), result)
        self.assertEqual(saved.read_text(encoding="utf-8"), "the person's document")
        self.assertFalse((self.windows / APP / "app").exists())
        self.assertFalse((self.windows / f"{APP}.json").exists())
        self.runtime.commands.clear()
        code, result = controller.install([APP])
        self.assertEqual((code, result["state"]), (0, "success"), result)
        self.assertEqual(saved.read_text(encoding="utf-8"), "the person's document")
        self.assertFalse(any("wineboot" in argv for argv in self.runtime.commands))
        code, result = controller.remove(APP, delete_data=True)
        self.assertEqual((code, result["state"]), (0, "success"), result)
        self.assertFalse(saved.exists())

    def test_remove_does_not_adopt_an_unmarked_application_directory(self):
        manual = self.windows / APP
        manual.mkdir(parents=True)
        canary = manual / "owner-handmade-file.txt"
        canary.write_text("not written by Mo Store", encoding="utf-8")
        code, result = self.controller(self.recipe(pe(), exe="tinyterm.exe")).remove(APP)
        self.assertEqual((code, result["items"][0]["message_key"]), (0, "not_installed"), result)
        self.assertEqual(canary.read_text(encoding="utf-8"), "not written by Mo Store")
        self.assertEqual(self.runtime.commands, [])

    def test_a_failed_second_rename_restores_the_working_program(self):
        first = self.recipe(pe(tail=b"working-v1"), exe="tinyterm.exe")
        self.controller(first).install([APP])
        app = self.windows / APP / "app"
        before = (app / "tinyterm.exe").read_bytes()
        second = self.recipe(pe(tail=b"new-v2"), exe="tinyterm.exe", version="2.0")
        original = Path.rename
        def fail_staging(path, target):
            if path.name == ".app.installing":
                raise OSError("private injected second rename failure")
            return original(path, target)
        with mock.patch.object(Path, "rename", fail_staging):
            code, result = self.controller(second).install([APP])
        self.assertEqual((code, result["state"]), (1, "failed"), result)
        self.assertEqual((app / "tinyterm.exe").read_bytes(), before)
        self.assertFalse((self.windows / APP / ".app.previous").exists())

    def test_an_interrupted_swap_is_recovered_before_a_failed_download(self):
        recipe = self.recipe(pe(tail=b"working-v1"), exe="tinyterm.exe")
        controller = self.controller(recipe)
        controller.install([APP])
        app = self.windows / APP / "app"
        previous = self.windows / APP / ".app.previous"
        before = (app / "tinyterm.exe").read_bytes()
        app.rename(previous)
        with mock.patch.object(controller, "_download_pinned", side_effect=MODULE.StoreError("offline")):
            code, result = controller.install([APP])
        self.assertEqual((code, result["state"]), (1, "failed"), result)
        self.assertEqual((app / "tinyterm.exe").read_bytes(), before)
        self.assertFalse(previous.exists())

    def test_a_cancelled_first_setup_leaves_nothing_behind(self):
        self.runtime.cancel_on = "wineboot"
        code, result = self.controller(self.recipe(pe(), exe="tinyterm.exe")).install([APP])
        self.assertEqual((code, result["state"]), (130, "cancelled"), result)
        self.assertFalse((self.windows / APP).exists())
        self.assertFalse((self.home / f".local/share/applications/org.moos.windows.{APP}.desktop").exists())
        self.assertEqual(sorted(path.name for path in self.windows.iterdir() if path.name != ".locks"), [],
                         "a half-made template or its record was left behind")
        lock = self.windows / ".locks" / f"{APP}.lock"
        self.assertEqual(lock.stat().st_size, 0, "only the stable coordination inode may survive")

    def test_only_a_64bit_pc_installs_windows_programs(self):
        recipe = self.recipe(pe(), exe="tinyterm.exe")
        controller = self.controller(recipe)
        job = MODULE.Job(controller.store, "install", [APP])
        with mock.patch.object(MODULE, "running_arch", lambda: "aarch64"), \
                self.assertRaises(MODULE.StoreError) as refused:
            controller._install_windows_portable(job, APP, recipe)
        self.assertEqual(refused.exception.message_key, "unsupported_arch")

    def test_the_density_follows_moos_run_foreign_exactly(self):
        source = RUNNER.read_text(encoding="utf-8")
        start = source.index("wine_display_dpi() {")
        function = source[start:source.index("\n}\n", start) + 3]
        # The X resource reply is a shell function, not a freshly written
        # executable: a full gate run once read the default 96 for 120-254 while
        # the same file passed every standalone run. Executing a file written a
        # moment earlier can meet ETXTBSY from any concurrent fork, and the
        # function silences xrdb's error, so the parse under test never ran.
        stub = 'xrdb() { printf "Xft.dpi:\\t%s\\n" "$XFT_DPI"; }\n'
        controller = self.controller(self.recipe(pe(), exe="tinyterm.exe"))
        for raw in ("72", "96", "120", "144", "168.4", "240", "254"):
            with self.subTest(dpi=raw):
                shell = subprocess.run(["bash", "-c", stub + function + "\nwine_display_dpi\n"], text=True,
                                       capture_output=True, check=True,
                                       env={"PATH": "/usr/bin:/bin", "XFT_DPI": raw})
                self.runtime.dpi = raw
                self.assertEqual(controller._display_dpi(), int(shell.stdout.strip()))


class PortableData(WindowsFixture):
    """Real filesystem transactions; downloads/runtime are recorded, no owner data or GUI."""

    def installed(self):
        recipe = self.recipe(zipped({"TinyTerm/tinyterm.exe": pe(tail=b"one"),
                                     "TinyTerm/readme.txt": b"publisher"}))
        controller = self.controller(recipe)
        self.assertEqual(controller.install([APP])[0], 0)
        return MODULE.windows_paths(APP), controller

    def second(self, **files):
        return self.recipe(zipped({"TinyTerm/tinyterm.exe": pe(tail=b"two"),
                                   "TinyTerm/readme.txt": b"new publisher", **files}), version="2.0")

    def test_two_updates_remove_and_reinstall_keep_portable_data_and_permissions(self):
        paths, _ = self.installed()
        doc = "TinyTerm/مستند عربي.txt"
        (paths.app / doc).write_bytes("معيار MoOS".encode())
        (paths.app / "preferences.ini").write_bytes(b"private preference")
        (paths.app / "preferences.ini").chmod(0o600)
        (paths.app / "private").mkdir(mode=0o700)
        (paths.app / "private/token.txt").write_bytes(b"synthetic private data")
        paths.app.chmod(0o700)
        for version in ("2.0", "3.0"):
            recipe = self.second(); recipe["install"]["version"] = version
            controller = self.controller(recipe)
            self.assertEqual(controller.install([APP])[0], 0)
            self.assertEqual((paths.app / doc).read_bytes(), "معيار MoOS".encode())
            self.assertEqual((paths.app / "preferences.ini").stat().st_mode & 0o777, 0o600)
            self.assertEqual((paths.app / "private").stat().st_mode & 0o777, 0o700)
            self.assertEqual(paths.app.stat().st_mode & 0o777, 0o700)
            manifest = json.loads(paths.record.read_text())["publisher_files"]
            self.assertNotIn(doc, manifest)
            self.assertNotIn("preferences.ini", manifest)
        self.assertEqual(len(list((paths.base / "recovery").iterdir())), 2)
        self.assertEqual(controller.remove(APP)[0], 0)
        self.assertFalse(paths.record.exists())
        self.assertFalse(paths.launcher.exists())
        self.assertEqual((paths.base / "retained-app" / doc).read_bytes(), "معيار MoOS".encode())
        self.assertEqual(controller.install([APP])[0], 0)
        self.assertEqual((paths.app / doc).read_bytes(), "معيار MoOS".encode())
        self.assertEqual(paths.app.stat().st_mode & 0o777, 0o700)
        self.assertEqual(controller.remove(APP, delete_data=True)[0], 0)
        self.assertFalse(paths.base.exists())

    def test_modified_publisher_file_is_protected_and_conflicting_update_refused(self):
        paths, _ = self.installed()
        changed = paths.app / "TinyTerm/readme.txt"
        changed.write_bytes(b"the person's edited readme")
        receipt = paths.record.read_bytes()
        result = self.controller(self.second()).install([APP])
        self.assertEqual((result[0], result[1]["items"][0]["message_key"]), (1, "windows_data_conflict"))
        self.assertEqual(changed.read_bytes(), b"the person's edited readme")
        self.assertEqual(paths.record.read_bytes(), receipt)

    def test_legacy_inventory_is_not_invented_and_remove_reinstall_never_erases_it(self):
        paths, controller = self.installed()
        record = json.loads(paths.record.read_text()); record.pop("publisher_files")
        paths.record.write_text(json.dumps(record))
        (paths.app / "owner.txt").write_bytes(b"unknown legacy data")
        result = self.controller(self.second()).install([APP])
        self.assertEqual(result[1]["items"][0]["message_key"], "windows_data_unknown")
        self.assertEqual(controller.remove(APP)[0], 0)
        retained = paths.base / "retained-app/owner.txt"
        self.assertEqual(retained.read_bytes(), b"unknown legacy data")
        self.assertEqual(controller.install([APP])[0], 1)
        self.assertEqual(retained.read_bytes(), b"unknown legacy data")
        self.assertEqual(controller.remove(APP, delete_data=True)[0], 0)
        self.assertFalse(paths.base.exists())

    def test_casefold_file_directory_and_ancestor_collisions_refuse_without_loss(self):
        paths, _ = self.installed()
        (paths.app / "Preferences.ini").write_bytes(b"owner")
        (paths.app / "owner-directory").mkdir()
        (paths.app / "owner-directory/data.txt").write_bytes(b"owner nested")
        (paths.app / "owner-file").write_bytes(b"owner parent")
        before = MODULE.Controller._library("moos_windows_portable").snapshot(paths.app)
        for files in ({"PREFERENCES.INI": b"publisher"}, {"owner-directory": b"publisher"},
                      {"owner-file/child": b"publisher"}):
            with self.subTest(files=files):
                result = self.controller(self.second(**files)).install([APP])
                self.assertEqual(result[1]["items"][0]["message_key"], "windows_data_conflict", result)
                self.assertEqual(MODULE.Controller._library("moos_windows_portable").snapshot(paths.app), before)

    def test_links_hardlinks_and_unknown_partial_trees_refuse_before_update(self):
        paths, _ = self.installed()
        for kind in ("symlink", "hardlink", "partial", "previous"):
            with self.subTest(kind=kind):
                target = paths.app / "owner.txt"
                if kind == "symlink":
                    target.symlink_to(self.home / "outside")
                elif kind == "hardlink":
                    outside = self.home / "outside"; outside.write_bytes(b"outside")
                    os.link(outside, target)
                else:
                    target = paths.base / (".app.installing" if kind == "partial" else ".app.previous")
                    target.mkdir(); (target / "owner.txt").write_bytes(b"interrupted data")
                result = self.controller(self.second()).install([APP])
                self.assertEqual(result[0], 1, result)
                self.assertTrue(target.exists() or target.is_symlink())
                if target.is_dir(): shutil.rmtree(target)
                else: target.unlink()

    def test_malformed_inventory_never_adopts_live_files(self):
        paths, _ = self.installed()
        record = json.loads(paths.record.read_text())
        for manifest in ({}, {"../escape": {}}, {"TinyTerm/tinyterm.exe": {"kind": "file"}}, []):
            with self.subTest(manifest=manifest):
                record["publisher_files"] = manifest
                paths.record.write_text(json.dumps(record))
                before = paths.record.read_bytes()
                result = self.controller(self.second()).install([APP])
                self.assertEqual(result[1]["items"][0]["message_key"], "windows_data_unknown", result)
                self.assertEqual(paths.record.read_bytes(), before)

    def test_copy_failure_and_cancellation_keep_program_data_and_receipt(self):
        paths, _ = self.installed()
        portable = MODULE.Controller._library("moos_windows_portable")
        (paths.app / "owner.txt").write_bytes(b"retain me")
        before = portable.snapshot(paths.app); receipt = paths.record.read_bytes()
        controller = self.controller(self.second())
        with mock.patch.object(portable.shutil, "copyfileobj", side_effect=OSError(28, "injected ENOSPC")):
            self.assertEqual(controller.install([APP])[0], 1)
        self.assertEqual(portable.snapshot(paths.app), before)
        self.assertEqual(paths.record.read_bytes(), receipt)
        original = portable.carry
        # Execute the real cancellation predicate without reaching a system/runtime action.
        with mock.patch.object(controller, "_cancelled", side_effect=lambda job: (paths.base / "cancel").exists()):
            def mark_cancel(*args):
                result = original(*args); (paths.base / "cancel").touch(); return result
            with mock.patch.object(portable, "carry", side_effect=mark_cancel):
                result = controller.install([APP])
        self.assertEqual((result[0], result[1]["state"]), (130, "cancelled"), result)
        self.assertEqual(portable.snapshot(paths.app), before)
        self.assertEqual(paths.record.read_bytes(), receipt)

    def test_record_write_failure_restores_exact_old_receipt_launcher_and_data(self):
        paths, _ = self.installed()
        (paths.app / "owner.txt").write_bytes(b"retain me")
        before = {p: p.read_bytes() for p in (paths.record, paths.launcher, paths.app / "owner.txt")}
        write = MODULE._write_json
        def refuse_record(path, *args, **kwargs):
            if path == paths.record:
                raise OSError("injected receipt publication refusal")
            return write(path, *args, **kwargs)
        with mock.patch.object(MODULE, "_write_json", side_effect=refuse_record):
            self.assertEqual(self.controller(self.second()).install([APP])[0], 1)
        for p, data in before.items(): self.assertEqual(p.read_bytes(), data)
        self.assertTrue((paths.app / "TinyTerm/tinyterm.exe").read_bytes().endswith(b"one"))

    def test_actual_open_only_writer_and_shared_lease_refuse_remove_before_kill(self):
        paths, controller = self.installed()
        portable = MODULE.Controller._library("moos_windows_portable")
        with portable.lease(paths.base, exclusive=False):
            self.runtime.commands.clear()
            self.assertEqual(controller.remove(APP, delete_data=True)[0], 1)
            self.assertEqual(self.runtime.commands, [])
        target = paths.app / "owner.txt"; target.write_bytes(b"live")
        child = subprocess.Popen([sys.executable, "-c",
            "import sys; f=open(sys.argv[1],'r+b'); print('OPEN',flush=True); sys.stdin.read()", str(target)],
            cwd="/", stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(child.stdout.readline().strip(), "OPEN")
            self.runtime.commands.clear()
            result = controller.remove(APP, delete_data=True)
            self.assertEqual(result[1]["items"][0]["message_key"], "vendor_app_in_use", result)
            self.assertEqual(self.runtime.commands, [])
            self.assertEqual(target.read_bytes(), b"live")
        finally:
            child.communicate("", timeout=10)

    def test_mount_preflight_refuses_before_any_tree_walk(self):
        portable = MODULE.Controller._library("moos_windows_portable")
        root = self.base / "mounted"
        root.mkdir()
        (root / "canary").write_bytes(b"keep")
        mountinfo = f"9 1 0:1 / {root}/nested rw - tmpfs tmpfs rw\n"
        original = Path.read_text
        def read(path, *args, **kwargs):
            return mountinfo if str(path) == "/proc/self/mountinfo" else original(path, *args, **kwargs)
        with mock.patch.object(Path, "read_text", read), \
                mock.patch.object(os, "listdir", side_effect=AssertionError("walked before mount refusal")):
            with self.assertRaises(portable.Error): portable.snapshot(root)
        self.assertEqual((root / "canary").read_bytes(), b"keep")

    def test_occupied_recovery_path_refuses_before_publishing_new_version(self):
        paths, _ = self.installed()
        (paths.app / "owner.txt").write_bytes(b"owner data")
        occupied = paths.base / "recovery"; occupied.write_bytes(b"unknown occupied bytes")
        before = {p: p.read_bytes() for p in (paths.record, paths.launcher,
                  paths.app / "TinyTerm/tinyterm.exe", paths.app / "owner.txt", occupied)}
        result = self.controller(self.second()).install([APP])
        self.assertEqual(result[0], 1, result)
        for p, data in before.items(): self.assertEqual(p.read_bytes(), data)
        self.assertFalse((paths.base / ".app.previous").exists())

    def test_failed_recovery_rename_rolls_back_published_metadata_and_program(self):
        paths, _ = self.installed()
        (paths.app / "owner.txt").write_bytes(b"owner data")
        before = {p: p.read_bytes() for p in (paths.record, paths.launcher,
                  paths.app / "TinyTerm/tinyterm.exe", paths.app / "owner.txt")}
        original = Path.rename
        def refuse_archive(path, target):
            if path.name == ".app.previous" and Path(target).parent.parent.name == "recovery":
                raise OSError("injected recovery archive rename failure")
            return original(path, target)
        with mock.patch.object(Path, "rename", refuse_archive):
            result = self.controller(self.second()).install([APP])
        self.assertEqual(result[0], 1, result)
        for p, data in before.items(): self.assertEqual(p.read_bytes(), data)
        self.assertFalse((paths.base / ".app.previous").exists())


class LegacyInventory(WindowsFixture):
    """Same publisher pin, real files/locks/rollback; no host install or publisher requests."""

    def legacy(self):
        recipe = self.recipe(zipped({"TinyTerm/tinyterm.exe": pe(tail=b"one"),
                                     "TinyTerm/readme.txt": b"publisher"}))
        controller = self.controller(recipe)
        self.assertEqual(controller.install([APP])[0], 0)
        paths = MODULE.windows_paths(APP)
        record = json.loads(paths.record.read_text())
        record.pop("publisher_files")
        paths.record.write_text(json.dumps(record))
        return paths, controller, recipe

    @contextlib.contextmanager
    def authority(self, controller, recipe, *, unsafe=None):
        """Only the private catalogue's root metadata is simulated, not its reads.

        A non-root test cannot chown its fixtures. All directory-FD traversal,
        no-follow opens, file bytes, stability checks and pin verification are real.
        Negative controls independently remove ownership or writable-mode trust.
        """
        catalogue = self.base / "immutable/usr/share/moos/store/catalog.json"
        catalogue.parent.mkdir(parents=True, exist_ok=True)
        catalogue.write_text(json.dumps({"apps": [recipe]}))
        nodes = {(q.stat().st_dev, q.stat().st_ino): q for q in (catalogue, *catalogue.parents)}
        real_fstat = os.fstat
        def fixture_stat(fd):
            s = real_fstat(fd)
            path = nodes.get((s.st_dev, s.st_ino))
            if path is None:
                return s
            values = {name: getattr(s, name) for name in dir(s) if name.startswith("st_")}
            values.update(st_uid=0, st_mode=s.st_mode & ~0o022)
            if unsafe is not None:
                unsafe(path, catalogue, values)
            return SimpleNamespace(**values)
        original = controller.catalog_path
        controller.catalog_path = catalogue
        try:
            with mock.patch.object(MODULE, "DEFAULT_CATALOG", catalogue), \
                    mock.patch.object(os, "fstat", side_effect=fixture_stat):
                yield catalogue
        finally:
            controller.catalog_path = original

    def state(self, paths):
        portable = MODULE.Controller._library("moos_windows_portable")
        return (portable.snapshot(paths.app), paths.app.stat().st_mode & 0o777,
                paths.record.read_bytes(), paths.launcher.read_bytes(),
                (paths.prefix / "user.reg").read_bytes())

    def test_same_pin_migrates_before_overlay_and_next_update_keeps_data(self):
        paths, controller, recipe = self.legacy()
        document = paths.app / "مستند عربي.txt"
        document.write_text("معيار MoOS")
        settings = paths.app / "preferences.ini"
        settings.write_bytes(b"private settings"); settings.chmod(0o600)
        (paths.app / "private").mkdir(mode=0o700)
        (paths.app / "private/nested.txt").write_bytes(b"private nested data")
        paths.app.chmod(0o700)
        before = self.state(paths)
        with self.authority(controller, recipe):
            result = controller.install([APP])
        self.assertEqual(result[0], 0, result)
        after = self.state(paths)
        self.assertEqual(after[:2], before[:2])
        self.assertEqual(after[3:], before[3:])
        inventory = json.loads(paths.record.read_text())["publisher_files"]
        self.assertEqual(set(inventory), {"TinyTerm", "TinyTerm/tinyterm.exe", "TinyTerm/readme.txt"})
        recovery, = (paths.base / "recovery").iterdir()
        self.assertEqual(json.loads((recovery / "receipt.json").read_text()), json.loads(before[2]))
        portable = MODULE.Controller._library("moos_windows_portable")
        self.assertEqual(portable.snapshot(recovery / "app"), before[0])
        newer = self.recipe(zipped({"TinyTerm/tinyterm.exe": pe(tail=b"two"),
                                    "TinyTerm/readme.txt": b"new publisher"}), version="2.0")
        self.assertEqual(self.controller(newer).install([APP])[0], 0)
        self.assertEqual(document.read_text(), "معيار MoOS")
        self.assertEqual(settings.read_bytes(), b"private settings")
        self.assertEqual(settings.stat().st_mode & 0o777, 0o600)
        self.assertEqual(paths.app.stat().st_mode & 0o777, 0o700)
        self.assertNotIn("preferences.ini", json.loads(paths.record.read_text())["publisher_files"])

    def test_every_mismatched_legacy_identity_field_refuses_before_download(self):
        paths, controller, recipe = self.legacy()
        record = json.loads(paths.record.read_text())
        mismatches = {"schema": True, "id": "other", "launcher": "other.desktop",
                      "exe": "other.exe", "version": "0.9", "url": "https://other.example/app.zip",
                      "sha256": "0" * 64}
        with self.authority(controller, recipe), mock.patch.object(self.opener, "open") as download:
            for key, value in mismatches.items():
                with self.subTest(field=key):
                    paths.record.write_text(json.dumps({**record, key: value}))
                    before = self.state(paths)
                    result = controller.install([APP])
                    self.assertEqual(result[1]["items"][0]["message_key"], "windows_data_unknown", result)
                    self.assertEqual(self.state(paths), before)
            download.assert_not_called()

    def test_present_invalid_manifest_is_not_treated_as_legacy(self):
        paths, controller, recipe = self.legacy()
        record = json.loads(paths.record.read_text())
        with self.authority(controller, recipe), mock.patch.object(self.opener, "open") as download:
            for invalid in (None, {}, [], {"../escape": {}}):
                with self.subTest(manifest=invalid):
                    paths.record.write_text(json.dumps({**record, "publisher_files": invalid}))
                    before = self.state(paths)
                    result = controller.install([APP])
                    self.assertEqual(result[1]["items"][0]["message_key"], "windows_data_unknown", result)
                    self.assertEqual(self.state(paths), before)
            download.assert_not_called()

    def test_different_old_pin_cannot_be_reconstructed_from_new_publisher(self):
        paths, _, _ = self.legacy()
        newer = self.recipe(zipped({"TinyTerm/tinyterm.exe": pe(tail=b"two")}), version="2.0")
        controller = self.controller(newer)
        before = self.state(paths)
        with self.authority(controller, newer), mock.patch.object(self.opener, "open") as download:
            result = controller.install([APP])
            self.assertEqual(result[1]["items"][0]["message_key"], "windows_data_unknown", result)
            download.assert_not_called()
        self.assertEqual(self.state(paths), before)

    def test_custom_catalogue_and_recipe_drift_cannot_authorize_a_baseline(self):
        paths, controller, recipe = self.legacy()
        before = self.state(paths)
        with self.authority(controller, recipe) as catalogue, \
                mock.patch.object(self.opener, "open") as download:
            custom = self.base / "copied-catalogue.json"
            custom.write_bytes(catalogue.read_bytes())
            controller.catalog_path = custom
            result = controller.install([APP])
            self.assertEqual(result[1]["items"][0]["message_key"], "windows_data_unknown", result)
            controller.catalog_path = catalogue
            with mock.patch.object(controller, "_catalog", return_value={APP: {**recipe, "en": "changed"}}):
                result = controller.install([APP])
            self.assertEqual(result[1]["items"][0]["message_key"], "windows_data_unknown", result)
            # Python's ordinary object equality considers 1 and True equal;
            # the full authoritative JSON recipe must retain their distinction.
            typed_recipe = {**recipe, "review_revision": 1}
            catalogue.write_text(json.dumps({"apps": [typed_recipe]}))
            with mock.patch.object(controller, "_catalog", return_value={APP: {**typed_recipe, "review_revision": True}}):
                result = controller.install([APP])
            self.assertEqual(result[1]["items"][0]["message_key"], "windows_data_unknown", result)
            download.assert_not_called()
        self.assertEqual(self.state(paths), before)

    def test_catalogue_and_parent_require_root_ownership_and_safe_modes(self):
        paths, controller, recipe = self.legacy()
        before = self.state(paths)
        for target in ("file", "parent"):
            for field in ("owner", "writable"):
                with self.subTest(target=target, field=field):
                    def unsafe(path, catalogue, values):
                        if path == (catalogue if target == "file" else catalogue.parent):
                            if field == "owner": values["st_uid"] = 12345
                            else: values["st_mode"] |= 0o020
                    with self.authority(controller, recipe, unsafe=unsafe), \
                            mock.patch.object(self.opener, "open") as download:
                        result = controller.install([APP])
                        self.assertEqual(result[1]["items"][0]["message_key"], "windows_data_unknown", result)
                        download.assert_not_called()
                    self.assertEqual(self.state(paths), before)

    def test_catalogue_symlink_and_linked_ancestor_are_refused(self):
        paths, controller, recipe = self.legacy()
        before = self.state(paths)
        for parent_link in (False, True):
            with self.subTest(parent_link=parent_link), self.authority(controller, recipe) as catalogue:
                target = catalogue.parent if parent_link else catalogue
                moved = target.with_name(target.name + ".saved")
                target.rename(moved); target.symlink_to(moved.name)
                try:
                    with mock.patch.object(self.opener, "open") as download:
                        result = controller.install([APP])
                        self.assertEqual(result[1]["items"][0]["message_key"], "windows_data_unknown", result)
                        download.assert_not_called()
                finally:
                    target.unlink(); moved.rename(target)
                self.assertEqual(self.state(paths), before)

    def test_modified_publisher_and_casefold_collision_are_preserved(self):
        paths, controller, recipe = self.legacy()
        changed = paths.app / "TinyTerm/readme.txt"
        with self.authority(controller, recipe):
            for casefold in (False, True):
                with self.subTest(casefold=casefold):
                    if casefold: changed.rename(changed.with_name("README.txt"))
                    else: changed.write_bytes(b"the person's edited readme")
                    before = self.state(paths)
                    result = controller.install([APP])
                    self.assertEqual(result[1]["items"][0]["message_key"], "windows_data_conflict", result)
                    self.assertEqual(self.state(paths), before)

    def test_shared_lease_refuses_legacy_reinstall_before_download(self):
        paths, controller, recipe = self.legacy()
        portable = MODULE.Controller._library("moos_windows_portable")
        before = self.state(paths)
        with self.authority(controller, recipe), portable.lease(paths.base, exclusive=False), \
                mock.patch.object(self.opener, "open") as download:
            result = controller.install([APP])
            self.assertEqual(result[1]["items"][0]["message_key"], "vendor_app_in_use", result)
            download.assert_not_called()
        self.assertEqual(self.state(paths), before)

    def test_failed_download_cancel_and_publication_preserve_legacy_bytes(self):
        paths, controller, recipe = self.legacy()
        (paths.app / "مستند.txt").write_bytes(b"private document")
        before = self.state(paths)
        portable = MODULE.Controller._library("moos_windows_portable")
        with self.authority(controller, recipe):
            url = recipe["install"]["downloads"]["x86_64"]["url"]
            body = self.opener.files[url]
            self.opener.files[url] = b"X" + body[1:]
            self.assertEqual(controller.install([APP])[0], 1)
            self.assertEqual(self.state(paths), before)
            self.opener.files[url] = body
            carry = portable.carry
            cancelled = self.base / "cancel"
            def cancel_after_copy(*args):
                result = carry(*args); cancelled.touch(); return result
            with mock.patch.object(controller, "_cancelled", side_effect=lambda job: cancelled.exists()), \
                    mock.patch.object(portable, "carry", side_effect=cancel_after_copy):
                result = controller.install([APP])
            cancelled.unlink()
            self.assertEqual((result[0], result[1]["state"]), (130, "cancelled"), result)
            self.assertEqual(self.state(paths), before)
            write = MODULE._write_json
            def fail_record(path, *args, **kwargs):
                if path == paths.record: raise OSError("injected publication failure")
                return write(path, *args, **kwargs)
            with mock.patch.object(MODULE, "_write_json", side_effect=fail_record):
                self.assertEqual(controller.install([APP])[0], 1)
            self.assertEqual(self.state(paths), before)

    def test_receipt_or_tree_changes_during_download_are_refused_without_reverting_them(self):
        paths, controller, recipe = self.legacy()
        download = controller._download_pinned
        with self.authority(controller, recipe):
            for receipt_change in (True, False):
                with self.subTest(receipt_change=receipt_change):
                    changed = {}
                    def mutate(*args, **kwargs):
                        archive = download(*args, **kwargs)
                        if receipt_change:
                            record = json.loads(paths.record.read_text()); record["name"] = "external edit"
                            paths.record.write_text(json.dumps(record))
                        else:
                            (paths.app / "external.txt").write_bytes(b"external data")
                        changed["state"] = self.state(paths)
                        return archive
                    with mock.patch.object(controller, "_download_pinned", side_effect=mutate):
                        result = controller.install([APP])
                    self.assertEqual(result[1]["items"][0]["message_key"], "windows_data_unsafe", result)
                    self.assertEqual(self.state(paths), changed["state"])

    def test_late_receipt_change_is_refused_before_swap_and_preserved(self):
        paths, controller, recipe = self.legacy()
        portable = MODULE.Controller._library("moos_windows_portable")
        carry = portable.carry
        changed = {}
        def late_change(*args):
            result = carry(*args)
            record = json.loads(paths.record.read_text()); record["name"] = "late external edit"
            paths.record.write_text(json.dumps(record))
            changed["state"] = self.state(paths)
            return result
        with self.authority(controller, recipe), mock.patch.object(portable, "carry", side_effect=late_change):
            result = controller.install([APP])
        self.assertEqual(result[1]["items"][0]["message_key"], "windows_data_unsafe", result)
        self.assertEqual(self.state(paths), changed["state"])

    def test_retained_and_interrupted_legacy_trees_remain_ineligible(self):
        paths, controller, recipe = self.legacy()
        with self.authority(controller, recipe), mock.patch.object(self.opener, "open") as download:
            previous = paths.base / ".app.previous"
            paths.app.rename(previous)
            receipt = paths.record.read_bytes()
            result = controller.install([APP])
            self.assertEqual(result[1]["items"][0]["message_key"], "windows_data_unknown", result)
            self.assertTrue(previous.is_dir()); self.assertFalse(paths.app.exists())
            self.assertEqual(paths.record.read_bytes(), receipt)
            previous.rename(paths.app)
            self.assertEqual(controller.remove(APP)[0], 0)
            retained = paths.base / "retained-app"
            marker = (paths.base / ".retained.json").read_bytes()
            result = controller.install([APP])
            self.assertEqual(result[1]["items"][0]["message_key"], "windows_data_unknown", result)
            self.assertTrue(retained.is_dir())
            self.assertEqual((paths.base / ".retained.json").read_bytes(), marker)
            download.assert_not_called()


@unittest.skipUnless(Path("/bin/bash").exists() and shutil.which("python3", path="/usr/bin:/bin"),
                     "needs bash and python3")
class RunForeignApp(Isolated):
    def setUp(self):
        super().setUp()
        self.bindir = self.base / "bin"
        self.bindir.mkdir()
        self.calls = self.base / "calls.log"
        stubs = {
            "wine": 'printf "wine|%s|%s|%s|%s\\n" "$WINEPREFIX" "$WINEDLLOVERRIDES" "$PWD" "$*" >>"$CALLS"\n'
                    'touch "$WINEPREFIX/user.reg"\nexit "${WINE_EXIT:-0}"\n',
            "xrdb": 'printf "Xft.dpi:\\t240\\n"\n',
            "notify-send": 'printf "notify|%s\\n" "${@: -1}" >>"$CALLS"\n',
        }
        for name, body in stubs.items():
            (self.bindir / name).write_text("#!/bin/bash\n" + body, encoding="utf-8")
            (self.bindir / name).chmod(0o755)

    def install_layout(self, exe: str = "TinyTerm/tinyterm.exe", identifier: str = APP) -> Path:
        base = self.windows / identifier
        (base / "app/TinyTerm").mkdir(parents=True)
        (base / "app/TinyTerm/tinyterm.exe").write_bytes(pe())
        (base / "prefix").mkdir()
        (base / "prefix/system.reg").write_text("x", encoding="utf-8")
        (self.windows / f"{identifier}.json").write_text(
            json.dumps({"schema": 1, "id": identifier, "exe": exe}), encoding="utf-8")
        return base

    def run_app(self, *argv: str, **extra) -> subprocess.CompletedProcess:
        environment = {"HOME": str(self.home), "PATH": f"{self.bindir}:/usr/bin:/bin",
                       "XDG_DATA_HOME": str(self.home / ".local/share"),
                       "XDG_STATE_HOME": str(self.home / ".local/state"),
                       "CALLS": str(self.calls), **extra}
        source = self.base / "source-runner"
        helper = ROOT / "system_files/usr/lib/moos/moos_windows_portable.py"
        adapted = RUNNER.read_text().replace('"/usr/lib/moos/moos_windows_portable.py"', repr(str(helper)))
        source.write_text(adapted.replace(" -I /usr/lib/moos/moos_windows_portable.py run ",
                          " -I " + shlex.quote(str(helper)) + " run "))
        return subprocess.run(["bash", str(source), *argv], env=environment, text=True,
                              capture_output=True, timeout=60)

    def logged(self) -> list[str]:
        return self.calls.read_text(encoding="utf-8").splitlines() if self.calls.exists() else []

    def test_the_program_runs_in_its_own_prefix_from_its_own_folder(self):
        base = self.install_layout()
        done = self.run_app("--app", APP)
        self.assertEqual(done.returncode, 0, done.stderr)
        runs = [line for line in self.logged() if line.startswith("wine|") and "LogPixels" not in line]
        self.assertEqual(len(runs), 1, self.logged())
        _tag, prefix, overrides, cwd, args = runs[0].split("|", 4)
        self.assertEqual(prefix, str(base / "prefix"))
        self.assertIn("winemenubuilder.exe=d", overrides)
        self.assertEqual(cwd, str((base / "app/TinyTerm").resolve()))
        self.assertEqual(args, str((base / "app/TinyTerm/tinyterm.exe").resolve()))
        self.assertTrue((self.home / f".local/state/moos-foreign/{APP}.log").exists())
        density = [line for line in self.logged() if "LogPixels" in line]
        self.assertEqual(len(density), 1)
        self.assertTrue(density[0].endswith("/d 192 /f"))
        self.run_app("--app", APP)
        self.assertEqual(len([line for line in self.logged() if "LogPixels" in line]), 1,
                         "the density was rewritten although it had not changed")

    def test_every_path_is_recomputed_and_confined(self):
        for label, exe in (("escape", "../prefix/system.reg"), ("absolute", "/usr/bin/true"),
                           ("missing", "TinyTerm/gone.exe")):
            with self.subTest(label):
                shutil.rmtree(self.windows, ignore_errors=True)
                self.calls.unlink(missing_ok=True)
                self.install_layout(exe)
                done = self.run_app("--app", APP)
                self.assertEqual(done.returncode, 2)
                self.assertFalse([line for line in self.logged() if line.startswith("wine|")
                                  and "LogPixels" not in line], "a program outside its folder ran")
        shutil.rmtree(self.windows, ignore_errors=True)
        base = self.install_layout()
        (base / "app/TinyTerm/tinyterm.exe").unlink()
        (base / "app/TinyTerm/tinyterm.exe").symlink_to("/usr/bin/true")
        self.assertEqual(self.run_app("--app", APP).returncode, 2)
        # Each bad id names a complete, runnable layout: only the id check stands in the way.
        for bad in ("../escape", "Tiny", "a b", "x" * 70):
            with self.subTest(identifier=bad):
                shutil.rmtree(self.windows, ignore_errors=True)
                shutil.rmtree(self.home / ".local/share/moos/escape", ignore_errors=True)
                self.calls.unlink(missing_ok=True)
                self.install_layout(identifier=bad)
                self.assertEqual(self.run_app("--app", bad).returncode, 2)
                self.assertFalse([line for line in self.logged() if line.startswith("wine|")],
                                 f"a program ran for the id {bad!r}")
        self.assertEqual(self.run_app("--app", "-x").returncode, 2)
        self.assertEqual(self.run_app("--app").returncode, 2)

    def test_a_program_that_is_not_installed_is_said_plainly(self):
        done = self.run_app("--app", APP)
        self.assertEqual(done.returncode, 2)
        notices = [line for line in self.logged() if line.startswith("notify|")]
        self.assertEqual(len(notices), 1)
        self.assertIn("Mo Store", notices[0])
        for word in ("wine", "prefix", "bottles"):
            self.assertNotIn(word, notices[0].lower())

    def test_a_failing_program_says_so_without_naming_the_runtime(self):
        self.install_layout()
        done = self.run_app("--app", APP, WINE_EXIT="3")
        self.assertEqual(done.returncode, 3)
        notices = [line for line in self.logged() if line.startswith("notify|")]
        self.assertEqual(len(notices), 1)
        self.assertNotIn("wine", notices[0].lower())


@unittest.skipUnless(os.environ.get("MOOS_WINDOWS_PROOF_EXE"),
                     "opt-in: MOOS_WINDOWS_PROOF_EXE=<a 64-bit .exe> runs the real runtime")
class RealRuntimeProof(Isolated):
    """Install and remove a real portable program with the image's own runtime, headless.

    The program is never started: its prefix is created, its icon read in the sandbox, and a saved
    file survives ordinary removal and reinstall until explicit data removal. Run on a MoOS host inside a private HOME; see the report for the
    measured times and sizes.
    """

    def test_install_and_remove_for_real(self):
        exe = Path(os.environ["MOOS_WINDOWS_PROOF_EXE"])
        body = exe.read_bytes()
        os.environ.pop("DISPLAY", None)
        os.environ.pop("WAYLAND_DISPLAY", None)
        os.environ["PATH"] = "/usr/bin:/bin"
        url = "https://publisher.example/" + exe.name
        opener = Opener()
        opener.files[url] = body
        recipe = {"id": APP, "source": "moos", "en": "Proof", "ar": "إثبات", "cat": "win",
                  "engine": "windows", "arch": ["x86_64"],
                  "install": {"kind": "windows-portable", "version": "1", "exe": exe.name,
                              "downloads": {"x86_64": {"url": url, "sha256": hashlib.sha256(body).hexdigest(),
                                                       "size": len(body)}},
                              "risk": "downloaded-executable", "requires_review": True, "external": True}}
        path = self.base / "catalog.json"
        path.write_text(json.dumps({"apps": [recipe]}), encoding="utf-8")
        controller = MODULE.Controller(MODULE.JobStore(self.home / ".cache/moos-store"),
                                       adapter_factory=lambda: None, catalog_path=path, opener=opener)
        started = time.monotonic()
        with mock.patch.object(appdrop, "_refresh_menu", lambda: None):
            code, result = controller.install([APP])
        took = time.monotonic() - started
        self.assertEqual(result["state"], "success", result)
        base = self.windows / APP
        size = subprocess.run(["du", "-sm", str(base / "prefix")], capture_output=True, text=True).stdout.split()[0]
        launcher = (self.home / f".local/share/applications/org.moos.windows.{APP}.desktop").read_text(encoding="utf-8")
        icon = base / "icon.png"
        print(f"\nreal install: {took:.1f}s, prefix {size} MB, icon extracted: {icon.is_file()}",
              file=sys.stderr)
        self.assertTrue((base / "prefix/system.reg").is_file())
        self.assertIn(f"Exec=/usr/bin/moos-run-foreign --app {APP}", launcher)
        if icon.is_file():
            self.assertEqual(icon.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
            self.assertIn(f"Icon={icon}", launcher)
        saved = base / "prefix/drive_c/MoOS-proof.txt"
        saved.write_text("اختبار حفظ البيانات", encoding="utf-8")
        desktop = self.home / f".local/share/applications/org.moos.windows.{APP}.desktop"
        with mock.patch.object(appdrop, "_refresh_menu", lambda: None):
            code, result = controller.remove(APP)
            self.assertEqual((code, result["state"]), (0, "success"), result)
            self.assertFalse(desktop.exists())
            self.assertFalse((self.windows / f"{APP}.json").exists())
            self.assertFalse((base / "app" / exe.name).exists())
            self.assertEqual(saved.read_text(encoding="utf-8"), "اختبار حفظ البيانات")
            code, result = controller.install([APP])
            self.assertEqual((code, result["state"]), (0, "success"), result)
            self.assertEqual(saved.read_text(encoding="utf-8"), "اختبار حفظ البيانات")
            code, result = controller.remove(APP, delete_data=True)
            self.assertEqual((code, result["state"]), (0, "success"), result)
        self.assertFalse(base.exists())
        leftovers = subprocess.run(["pgrep", "-f", str(base)], capture_output=True, text=True).stdout
        self.assertEqual(leftovers.strip(), "", "a runtime process outlived the removal")


if __name__ == "__main__":
    unittest.main(verbosity=2)
