#!/usr/bin/env python3
"""Independent safety and behavior tests for /usr/bin/moos-storectl."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "system_files/usr/bin/moos-storectl"
STORE_QML = ROOT / "system_files/usr/share/moos/apps/store/main.qml"
LOADER = importlib.machinery.SourceFileLoader("moos_storectl_tested", str(SCRIPT))
SPEC = importlib.util.spec_from_loader(LOADER.name, LOADER)
assert SPEC is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[LOADER.name] = MODULE
LOADER.exec_module(MODULE)


class FakeRunner:
    def __init__(self, result=None):
        self.spawned: list[list[str]] = []
        self.commands: list[list[str]] = []
        self.probes: list[list[str]] = []
        self.guard_calls = 0
        self.result = result or MODULE.CommandResult(0)

    def spawn(self, argv):
        self.spawned.append(list(argv))

    def gpu_guard(self):
        self.guard_calls += 1

    def capture(self, argv, timeout=30):
        self.probes.append(list(argv))
        return MODULE.CommandResult(
            0, "", False,
            "Session:\tRUNNING\nContainer:\tRUNNING\n",
        )

    def run_cancellable(self, argv, should_cancel):
        self.commands.append(list(argv))
        if should_cancel():
            return MODULE.CommandResult(143, "cancelled", True)
        return self.result


class FakeAdapter:
    def __init__(
        self,
        *,
        user=(),
        system=(),
        fail=(),
        updates=(),
        candidates=(),
        candidates_error=None,
    ):
        self.user = set(user)
        self.system = set(system)
        self.fail = set(fail)
        self.updates = list(updates)
        self.candidates = list(candidates)
        self.candidates_error = candidates_error
        self.installs: list[list[str]] = []
        self.removes: list[str] = []
        self.launches: list[str] = []
        self.refreshes = 0

    def is_user_installed(self, app_id):
        return app_id in self.user

    def is_system_installed(self, app_id):
        return app_id in self.system

    def install_many(self, ids, events, should_cancel):
        ids = list(ids)
        self.installs.append(ids)
        events.plan(len(ids))
        for index, app_id in enumerate(ids):
            if should_cancel():
                raise MODULE.CancelledError("cancelled")
            ref = f"app/{app_id}/x86_64/stable"
            events.started(ref, "Downloading")
            events.progress(ref, 50, "Downloading", int(index * 100 / len(ids) + 25))
            if app_id in self.fail:
                events.error(ref, "network failed")
            else:
                events.done(ref)

    def remove(self, app_id, events, should_cancel):
        self.removes.append(app_id)
        ref = f"app/{app_id}/x86_64/stable"
        events.plan(1)
        events.started(ref, "Removing")
        events.progress(ref, 70, "Removing", 70)
        events.done(ref)

    def update_refs(self):
        return list(self.updates)

    def update_candidates(self):
        if self.candidates_error:
            raise MODULE.StoreError(self.candidates_error)
        return [dict(item) for item in self.candidates]

    def update_many(self, refs, events, should_cancel):
        events.plan(len(refs))
        for name, ref in refs:
            events.started(ref, "Updating")
            events.progress(ref, 80, "Updating", 80)
            events.done(ref)

    def refresh_index(self, events, should_cancel):
        self.refreshes += 1
        events.plan(1)
        events.started("app/flathub/current/index", "Refreshing")
        events.progress("app/flathub/current/index", 64, "Refreshing", 64)
        events.done("app/flathub/current/index")

    def launch(self, app_id):
        self.launches.append(app_id)


class StoreTestCase(unittest.TestCase):
    ISOLATED = ("HOME", "XDG_CACHE_HOME", "XDG_RUNTIME_DIR", "XDG_DATA_HOME", "XDG_STATE_HOME",
                "XDG_CONFIG_HOME", "XDG_DATA_DIRS", "DBUS_SESSION_BUS_ADDRESS", "DISPLAY",
                "WAYLAND_DISPLAY", "PATH")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.saved_environment = {name: os.environ.get(name) for name in self.ISOLATED}
        self.addCleanup(self._restore_environment)
        os.environ["HOME"] = str(self.base / "home")
        os.environ["XDG_CACHE_HOME"] = str(self.base / "cache")
        # A job publishes its Island marker under $XDG_RUNTIME_DIR/moos-store. Left at the
        # real session's value, `just check` on a MoOS desktop parked "Installing First"
        # in the owner's Island for good (A1, 2026-09-18).
        os.environ["XDG_RUNTIME_DIR"] = str(self.base / "run")
        # Launchers, records and settings land in this test's home, and nothing here can reach
        # the session bus, a display or the menu tools of the desktop running the tests.
        os.environ["XDG_DATA_HOME"] = str(self.base / "home/.local/share")
        os.environ["XDG_STATE_HOME"] = str(self.base / "home/.local/state")
        os.environ["XDG_CONFIG_HOME"] = str(self.base / "home/.config")
        os.environ["XDG_DATA_DIRS"] = str(self.base / "system-share")
        os.environ["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=/nonexistent"
        os.environ.pop("DISPLAY", None)
        os.environ.pop("WAYLAND_DISPLAY", None)
        os.environ["PATH"] = str(self.base / "no-tools")
        (self.base / "home").mkdir()
        (self.base / "run").mkdir(mode=0o700)

    def _restore_environment(self):
        for name, value in self.saved_environment.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value

    def store(self):
        return MODULE.JobStore(self.base / "cache/moos-store")

    def catalog(self, apps):
        path = self.base / "catalog.json"
        path.write_text(json.dumps({"apps": apps}), encoding="utf-8")
        return path

    def controller(self, apps, adapter=None, runner=None):
        selected = adapter or FakeAdapter()
        return (
            MODULE.Controller(
                self.store(),
                adapter_factory=lambda: selected,
                runner=runner or FakeRunner(),
                catalog_path=self.catalog(apps),
            ),
            selected,
        )

    def assert_schema(self, document):
        # `message` is human prose the UI shows verbatim; `message_key` is the
        # stable identifier it translates. The key is optional at both levels --
        # dynamic prose from Flatpak and real error text deliberately carry no
        # key -- so it is an allowed extra rather than a required field. Keeping
        # the rest exact still catches a stray field or a dropped one.
        required = {
            "schema",
            "job_id",
            "action",
            "state",
            "progress",
            "current_id",
            "message",
            "items",
            "started_at",
            "updated_at",
        }
        self.assertEqual(set(document) - {"message_key"}, required)
        self.assertEqual(document["schema"], 1)
        for item in document["items"]:
            self.assertEqual(
                set(item) - {"message_key"}, {"id", "state", "progress", "message"}
            )


class ValidationTests(StoreTestCase):
    def test_a_successful_silent_command_has_no_invented_failure_reason(self):
        result = MODULE.CommandRunner().run_cancellable(
            ["/bin/true"], lambda: False
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.reason, "")

    def test_reverse_dns_validation_is_strict_and_compatible(self):
        valid = (
            "org.mozilla.firefox",
            "io.podman_desktop.PodmanDesktop",
            "com.jetbrains.IntelliJ-IDEA-Community",
            "org.telegram.desktop",
            "com.mattermost.Desktop",
            "com.VK.Messenger",
        )
        invalid = (
            "firefox",
            "org.firefox",
            "org..Firefox",
            "org.example.-App",
            "org.example.App/",
            "org.example.App//stable",
            "org.example.App;touch",
            "org.example." + "a" * 244,
        )
        for app_id in valid:
            self.assertTrue(MODULE.validate_flatpak_id(app_id), app_id)
        for app_id in invalid:
            self.assertFalse(MODULE.validate_flatpak_id(app_id), app_id)

    def test_batch_limit_is_enforced_before_an_adapter_exists(self):
        controller, adapter = self.controller([])
        with self.assertRaises(MODULE.StoreError):
            controller.install(["org.example.App"] * 65)
        self.assertEqual(adapter.installs, [])

    def test_subprocess_calls_never_enable_a_shell(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("shell" + "=True", source)

    def test_store_ui_treats_android_as_a_normal_runnable_app(self):
        # main.qml first, then the Store's view files (the cards and the app page call the
        # lifecycle helpers too).
        files = sorted((p for p in STORE_QML.parent.rglob("*")
                        if p.is_file() and p.suffix in (".qml", ".js")),
                       key=lambda p: (p != STORE_QML, p.relative_to(STORE_QML.parent).as_posix()))
        source = "\n".join(path.read_text(encoding="utf-8") for path in files)
        self.assertIn("function hasAndroidLifecycle(app)", source)
        self.assertIn("function hasRunnableLifecycle(app)", source)
        self.assertIn("if (!win.hasRunnableLifecycle(app)) return", source)
        self.assertNotIn("if (!win.hasFlatpakLifecycle(app)) return", source)
        # Mo Store 2 decides an app's one button in ONE place, where the old window counted eight
        # scattered calls: primaryAction() offers Open only for what hasRunnableLifecycle() can
        # run (Android included), every Get/Open/Update button is a ProgressButton that asks
        # primaryAction() and presses performPrimary(), and Open goes through runSelected()'s
        # guard above. A surface with its own Flatpak-only Open would have to leave that chain.

        def body(signature):
            start = source.index(signature)
            return source[start:source.index("\n    }\n", start)]

        self.assertIn("win.hasAndroidLifecycle(app)", body("function hasRunnableLifecycle(app)"))
        self.assertIn('return win.hasRunnableLifecycle(app) ? "open"', body("function primaryAction(app)"))
        self.assertIn('if (action === "open") win.runSelected(app)', body("function performPrimary(app)"))
        button = (STORE_QML.parent / "ProgressButton.qml").read_text(encoding="utf-8")
        self.assertIn("win.primaryAction(button.app)", button)
        self.assertIn("win.performPrimary(button.app)", button)
        for view in ("AppCard.qml", "AppPage.qml", "HeroCarousel.qml", "LibraryPage.qml"):
            self.assertIn("ProgressButton {", (STORE_QML.parent / view).read_text(encoding="utf-8"),
                          f"{view} must offer its app's one button through ProgressButton")

    def test_transaction_continues_only_for_nonfatal_operation_errors(self):
        self.assertFalse(
            MODULE.continue_after_transaction_error(
                details=0, nonfatal_flag=1, cancelled=False
            )
        )
        self.assertTrue(
            MODULE.continue_after_transaction_error(
                details=1, nonfatal_flag=1, cancelled=False
            )
        )
        self.assertFalse(
            MODULE.continue_after_transaction_error(
                details=1, nonfatal_flag=1, cancelled=True
            )
        )

    def test_fake_remote_named_flathub_is_never_trusted(self):
        class Remote:
            def __init__(self, name, url, verified):
                self.name, self.url, self.verified = name, url, verified

            def get_name(self):
                return self.name

            def get_url(self):
                return self.url

            def get_gpg_verify(self):
                return self.verified

            def get_disabled(self):
                return False

            def get_nodeps(self):
                return False

        class UserInstallation:
            def __init__(self):
                self.remotes = [
                    Remote("flathub", "https://attacker.invalid/repo/", True)
                ]
                self.added = []

            def list_remotes(self, _cancellable):
                return list(self.remotes)

            def add_remote(self, remote, _if_needed, _cancellable):
                # libflatpak only exposes the effective GPG verification bit
                # after the parsed repository has been added.
                remote.verified = True
                self.remotes.append(remote)
                self.added.append(remote)
                return True

            def get_remote_by_name(self, name, _cancellable):
                return next(remote for remote in self.remotes if remote.name == name)

        class RemoteFactory:
            @staticmethod
            def new_from_file(name, _data):
                return Remote(name, MODULE.FLATHUB_REPO_BASE, False)

        class BytesFactory:
            @staticmethod
            def new(data):
                return data

        class FlatpakNamespace:
            Remote = RemoteFactory

        class GLibNamespace:
            Bytes = BytesFactory

        adapter = object.__new__(MODULE.FlatpakAdapter)
        adapter.user = UserInstallation()
        adapter.Flatpak = FlatpakNamespace
        adapter.GLib = GLibNamespace
        adapter._repo_data = lambda: b"trusted flatpakrepo"

        selected = adapter.ensure_flathub()
        self.assertEqual(selected, "moos-flathub")
        self.assertEqual([remote.name for remote in adapter.user.added], ["moos-flathub"])

    def test_libflatpak_install_is_queued_with_a_resolved_full_ref(self):
        class Ref:
            def __init__(self, branch):
                self.branch = branch

            def get_name(self):
                return "org.example.App"

            def get_kind(self):
                return 0

            def get_arch(self):
                return "x86_64"

            def get_branch(self):
                return self.branch

            def format_ref(self):
                return f"app/org.example.App/x86_64/{self.branch}"

        class User:
            def list_remote_refs_sync(self, remote, _cancellable):
                self.remote = remote
                return [Ref("beta"), Ref("stable")]

        class FlatpakNamespace:
            class RefKind:
                APP = 0

            @staticmethod
            def get_default_arch():
                return "x86_64"

        queued = []

        class Transaction:
            def add_install(self, remote, ref, subpaths):
                queued.append((remote, ref, subpaths))
                return True

        adapter = object.__new__(MODULE.FlatpakAdapter)
        adapter.user = User()
        adapter.Flatpak = FlatpakNamespace
        adapter.ensure_flathub = lambda: "flathub"
        adapter._transaction = (
            lambda configure, _events, _cancel: configure(Transaction())
        )
        # This test owns transaction selection; font discovery has its own
        # private native controls, never the real desktop's app homes.
        font_refresh = []
        adapter._refresh_fonts = lambda _events: font_refresh.append('after-install')
        adapter.install_many(["org.example.App"], object(), lambda: False)
        self.assertEqual(
            queued,
            [("flathub", "app/org.example.App/x86_64/stable", None)],
        )
        self.assertEqual(font_refresh, ['after-install'])

    def test_libflatpak_remove_is_queued_with_the_installed_full_ref(self):
        class Installed:
            @staticmethod
            def format_ref():
                return "app/org.example.App/x86_64/stable"

        class User:
            @staticmethod
            def get_current_installed_app(_app_id, _cancellable):
                return Installed()

        queued = []

        class Transaction:
            @staticmethod
            def add_uninstall(ref):
                queued.append(ref)
                return True

        adapter = object.__new__(MODULE.FlatpakAdapter)
        adapter.user = User()
        adapter._transaction = (
            lambda configure, _events, _cancel: configure(Transaction())
        )
        adapter.remove("org.example.App", object(), lambda: False)
        self.assertEqual(queued, ["app/org.example.App/x86_64/stable"])

    def test_libflatpak_launch_uses_the_installed_arch_and_branch(self):
        class Installed:
            @staticmethod
            def get_arch():
                return "aarch64"

            @staticmethod
            def get_branch():
                return "stable"

        class Installation:
            def __init__(self):
                self.launches = []

            @staticmethod
            def get_current_installed_app(app_id, _cancellable):
                self.assertEqual(app_id, "org.example.App")
                return Installed()

            def launch(self, *args):
                self.launches.append(args)
                return True

        installation = Installation()
        adapter = object.__new__(MODULE.FlatpakAdapter)
        adapter.user = installation
        adapter.system = object()
        adapter.is_user_installed = lambda _app_id: True
        adapter.is_system_installed = lambda _app_id: False

        adapter.launch("org.example.App")

        self.assertEqual(
            installation.launches,
            [("org.example.App", "aarch64", "stable", None, None)],
        )


class StatusAndLockTests(StoreTestCase):
    def test_atomic_job_file_is_never_observed_as_partial_json(self):
        store = self.store()
        job = MODULE.Job(store, "install", ["org.example.App"])
        errors = []
        stop = threading.Event()

        def reader():
            while not stop.is_set():
                try:
                    json.loads(store.path.read_text(encoding="utf-8"))
                except FileNotFoundError:
                    continue
                except Exception as error:  # pragma: no cover - failure payload
                    errors.append(error)
                    return

        thread = threading.Thread(target=reader)
        thread.start()
        for percent in range(101):
            job.update(
                state="running",
                progress=percent,
                current_id="org.example.App",
                message=f"{percent}%",
            )
        stop.set()
        thread.join()
        self.assertEqual(errors, [])
        self.assert_schema(store.read())
        leftovers = list(store.directory.glob(".job.json.*.tmp"))
        self.assertEqual(leftovers, [])

    def test_global_lock_is_nonblocking_and_does_not_clobber_job(self):
        store = self.store()
        first = MODULE.GlobalLock(store).acquire()
        self.addCleanup(first.release)
        MODULE.Job(store, "install", ["org.example.First"])
        before = store.path.read_bytes()
        with self.assertRaises(MODULE.BusyError):
            MODULE.GlobalLock(store).acquire()
        self.assertEqual(store.path.read_bytes(), before)

    def test_a_job_publishes_its_island_marker_only_inside_the_test(self):
        real = self.saved_environment["XDG_RUNTIME_DIR"]
        before = sorted(Path(real, "moos-store").glob("job-*")) if real else []
        MODULE.Job(self.store(), "install", ["org.example.Isolated"])
        self.assertTrue(list((self.base / "run/moos-store").glob("job-install-*org.example.Isolated")))
        if real:
            self.assertEqual(sorted(Path(real, "moos-store").glob("job-*")), before,
                             "a test job reached the real session's Island")

    def test_cancel_marker_is_scoped_to_job_id(self):
        store = self.store()
        store.request_cancel("abc")
        self.assertTrue(store.cancel_requested("abc"))
        self.assertFalse(store.cancel_requested("other"))


class InstallTests(StoreTestCase):
    def test_dotted_android_catalog_id_reaches_the_android_installer(self):
        from unittest import mock

        recipe = {
            "id": "org.fdroid.fdroid",
            "source": "moos",
            "install": {
                "kind": "android",
                "package": "org.fdroid.fdroid",
            },
        }
        controller, _ = self.controller([recipe])

        def installed(job, app_id, selected):
            self.assertEqual(app_id, "org.fdroid.fdroid")
            self.assertEqual(selected, recipe)
            job.update_item(app_id, state="done", progress=100, message="Installed")

        with mock.patch.object(
            controller, "_install_pinned_android", side_effect=installed
        ) as android_install:
            code, result = controller.install(["org.fdroid.fdroid"])
        self.assertEqual(code, 0, result)
        self.assertEqual(result["state"], "success")
        android_install.assert_called_once()

    def test_android_install_uses_store_job_and_propagates_result(self):
        from unittest import mock
        import types
        import importlib
        sys.path.insert(0, str(ROOT / "system_files/usr/lib/moos"))
        appdrop = importlib.import_module("moos_appdrop")
        fixture_spec = importlib.util.spec_from_file_location(
            "storectl_apk_fixture", ROOT / "tests/test_moos_android_apk.py")
        fixture = importlib.util.module_from_spec(fixture_spec)
        sys.modules[fixture_spec.name] = fixture
        fixture_spec.loader.exec_module(fixture)
        for result, expected in ((MODULE.CommandResult(0), "success"),
                                 (MODULE.CommandResult(1, "rejected"), "failed"),
                                 (MODULE.CommandResult(143, "interrupted", True), "cancelled")):
            with self.subTest(expected=expected):
                runner = FakeRunner(result)
                controller, _ = self.controller([], runner=runner)
                plan = types.SimpleNamespace(kind="android", supported=False,
                    path=self.base / "download with spaces.apk", slug="android-test")
                plan.path.write_bytes(fixture.apk("org.example.test", 1, "1.0"))
                capture = runner.capture
                def installed_package(argv, timeout=30):
                    if list(argv[1:]) == ["app", "list"]:
                        return MODULE.CommandResult(0, output="packageName: org.example.test\n")
                    return capture(argv, timeout)
                runner.capture = installed_package
                with mock.patch.object(appdrop, "inspect", return_value=plan):
                    code, document = controller.install_file(str(plan.path))
                self.assertEqual(document["state"], expected, document)
                self.assertEqual(document["action"], "install")
                self.assertEqual(len(runner.commands), 1)
                argv = runner.commands[0]
                self.assertEqual(argv[:3], ["/usr/bin/waydroid", "app", "install"])
                snapshot = Path(argv[3])
                self.assertNotEqual(snapshot, plan.path)
                self.assertTrue(snapshot.name.startswith("android-file-"))
                self.assertFalse(snapshot.exists(), "the owned snapshot was not retired")
                self.assertTrue(plan.path.is_file(), "the source file belongs to the person")
                self.assertEqual(code == 0, expected == "success")
                self.assertEqual(runner.spawned, [], "installation must not launch a second desktop")

    def test_xapk_installs_its_parts_together_and_its_game_data_where_android_looks(self):
        from unittest import mock
        import types
        import importlib
        import zipfile
        sys.path.insert(0, str(ROOT / "system_files/usr/lib/moos"))
        appdrop = importlib.import_module("moos_appdrop")
        fixture_spec = importlib.util.spec_from_file_location(
            "storectl_xapk_fixture", ROOT / "tests/test_moos_android_apk.py")
        fixture = importlib.util.module_from_spec(fixture_spec)
        sys.modules[fixture_spec.name] = fixture
        fixture_spec.loader.exec_module(fixture)
        package = "com.example.game"
        obb = f"main.7.{package}.obb"

        def build(path, obb_name=obb):
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("base.apk", fixture.apk(package, 7, "1.0"))
                archive.writestr("config.ar.apk", fixture.apk(package, 7, "1.0", split="config.ar"))
                archive.writestr(f"Android/obb/x/{obb_name}", b"game-data" * 100)

        for case in ("whole", "other package", "short copy"):
            with self.subTest(case=case):
                class Android(FakeRunner):
                    def capture(inner, argv, timeout=30):
                        inner.probes.append(list(argv))
                        tail = list(argv[1:])
                        if tail == ["status"]:
                            return MODULE.CommandResult(0, output="Session:\tRUNNING\nIP address:\t192.168.240.112\n")
                        if argv[0] == "/usr/bin/ip":
                            return MODULE.CommandResult(0, output='[{"dst":"192.168.240.112","dev":"waydroid0"}]')
                        if "get-state" in argv:
                            return MODULE.CommandResult(0, output="device\n")
                        if tail == ["app", "list"]:
                            return MODULE.CommandResult(0, output=f"packageName: {package}\n")
                        if argv[-3:-1] == ["-c", "%s"]:
                            size = 900 if case == "whole" else 899
                            return MODULE.CommandResult(0, output=f"{size}\n")
                        return MODULE.CommandResult(0, output="")
                runner = Android(MODULE.CommandResult(0))
                controller, _ = self.controller([], runner=runner)
                plan = types.SimpleNamespace(kind="xapk", supported=True, name="Game",
                                             path=self.base / f"game {case}.xapk", slug="android-game")
                build(plan.path, obb if case != "other package" else "main.7.org.other.app.obb")
                with mock.patch.object(appdrop, "inspect", return_value=plan), \
                        mock.patch("shutil.which", return_value="/usr/bin/adb"):
                    code, document = controller.install_file(str(plan.path))
                commands = [" ".join(c) for c in runner.commands]
                if case == "other package":
                    self.assertEqual(document["state"], "failed", document)
                    self.assertEqual(runner.commands, [], "nothing is installed for data of another package")
                    continue
                installs = [c for c in runner.commands if "install-multiple" in c]
                self.assertEqual(len(installs), 1, commands)
                self.assertEqual(installs[0][-3:-2], ["-r"], installs[0])
                pushes = [c for c in runner.commands if "push" in c]
                self.assertEqual([c[-1] for c in pushes], [f"/sdcard/Android/obb/{package}/{obb}"], commands)
                self.assertIn(["/usr/bin/adb", "-H", "localhost", "-P", "5037", "-s", "192.168.240.112:5555",
                               "shell", "mkdir", "-p", f"/sdcard/Android/obb/{package}"], runner.probes)
                self.assertEqual(document["state"], "success" if case == "whole" else "failed", document)
                # Android keeps the app even when its game data did not arrive whole: so does the
                # Store, so the app can still be opened, updated or removed from MoOS.
                self.assertTrue(MODULE.android_record_path(package).is_file(), case)
                MODULE.android_record_path(package).unlink()
                self.assertTrue(plan.path.is_file(), "the source file belongs to the person")

    def test_android_removal_is_what_android_reports_not_waydroids_exit(self):
        # Measured on the V3 (2026-12-01): `waydroid app remove` printed "Failed with code: -3"
        # for every file-installed app, exited 0, and the app stayed; `pm uninstall` removed it.
        # Only Android's own list decides: never waydroid's or pm's exit, never an unreadable list.
        from unittest import mock
        package = "com.example.kept"
        refused = MODULE.CommandResult(0, "[02:40:18] Failed with code: -3\n"
                                          "[02:40:18] Failed to uninstall package: " + package)
        cases = {
            # case: (waydroid's answer, adb, list readable, pm exit, reads still listing it, removed?)
            "waydroid refuses, pm removes": (refused, True, True, 0, 0, True),
            "no debugging connection": (refused, False, True, 0, 0, False),
            "pm exits non-zero, Android no longer lists it": (refused, True, True, 1, 0, True),
            "Android publishes the removal late": (MODULE.CommandResult(0), True, True, 0, 3, True),
            "the list cannot be read": (MODULE.CommandResult(0), True, False, 0, 0, False),
        }
        for case, (answer, adb_available, readable, pm_exit, late, removed) in cases.items():
            with self.subTest(case=case):
                state = {"installed": True, "late": late, "pm": 0}

                class Android(FakeRunner):
                    def run_cancellable(inner, argv, should_cancel):
                        inner.commands.append(list(argv))
                        if argv[1:3] == ["app", "remove"] and answer.returncode == 0 and "Failed" not in answer.reason:
                            state["installed"] = False
                        return answer

                    def capture(inner, argv, timeout=30):
                        inner.probes.append(list(argv))
                        tail = list(argv[1:])
                        if tail == ["app", "list"]:
                            if not readable:
                                return MODULE.CommandResult(1, output="")
                            if not state["installed"] and state["late"]:
                                state["late"] -= 1
                                return MODULE.CommandResult(0, output=f"packageName: {package}\n")
                            return MODULE.CommandResult(0, output=f"packageName: {package}\n" if state["installed"] else "")
                        if tail == ["status"]:
                            return MODULE.CommandResult(0, output="Session:\tRUNNING\nIP address:\t192.168.240.112\n")
                        if argv[0] == "/usr/bin/ip":
                            return MODULE.CommandResult(0, output='[{"dst":"192.168.240.112","dev":"waydroid0"}]')
                        if "get-state" in argv:
                            return MODULE.CommandResult(0, output="device\n")
                        if argv[-3:-1] == ["pm", "uninstall"]:
                            state["pm"] += 1
                            state["installed"] = False
                            return MODULE.CommandResult(pm_exit, output="Success\n" if pm_exit == 0
                                                        else "Failure [DELETE_FAILED_INTERNAL_ERROR]\n")
                        return MODULE.CommandResult(0, output="Session:\tRUNNING\n")

                runner = Android(answer)
                controller, _ = self.controller([], runner=runner)
                record = MODULE.android_record_path(package)
                record.parent.mkdir(parents=True, exist_ok=True)
                record.write_text('{"schema": 1, "package": "%s"}' % package)
                job = mock.MagicMock()
                with mock.patch.object(controller, "_ensure_android_session"), \
                        mock.patch.object(MODULE, "ANDROID_REMOVE_CONFIRM_SECONDS", 0.2), \
                        mock.patch.object(MODULE, "ANDROID_ADB_READY_SECONDS", 0.05), \
                        mock.patch.object(MODULE, "ANDROID_READBACK_STEP", 0.0), \
                        mock.patch("shutil.which", return_value="/usr/bin/adb" if adb_available else None), \
                        mock.patch.object(MODULE.Path, "is_file", lambda self: False if str(self) == "/usr/bin/adb" else MODULE.Path.exists(self)):
                    if removed:
                        controller._remove_android_package(job, package, package)
                        self.assertFalse(record.exists(), "the record leaves only with the app")
                    else:
                        with self.assertRaises(MODULE.StoreError):
                            controller._remove_android_package(job, package, package)
                        self.assertTrue(record.exists(), "an app Android may still have keeps its record")
                if case == "Android publishes the removal late":
                    self.assertEqual(state["pm"], 0, "a removal published late is not removed twice")
                if case == "the list cannot be read":
                    self.assertEqual(state["pm"], 1, "pm is tried, and its Success alone is not believed")

    def test_adb_reaches_only_local_android_and_waits_for_one_that_is_starting(self):
        # adb starts its own server only for the name "localhost" (127.0.0.1 counts as remote),
        # and a container that has just started has no address and no adbd for a few seconds.
        from unittest import mock
        device = "192.168.240.112:5555"
        cases = {
            # case: (reads without an address, reads with adbd offline, route device, outcome)
            "ready": (0, 0, "waydroid0", "adb"),
            "starting": (2, 2, "waydroid0", "adb"),
            "never starts": (10 ** 6, 0, "waydroid0", "refused"),
            "another network": (0, 0, "eth0", "refused at once"),
        }
        for case, (no_address, offline, dev, outcome) in cases.items():
            with self.subTest(case=case):
                state = {"no_address": no_address, "offline": offline}

                class Android(FakeRunner):
                    def capture(inner, argv, timeout=30):
                        inner.probes.append(list(argv))
                        if list(argv[1:]) == ["status"]:
                            if state["no_address"]:
                                state["no_address"] -= 1
                                return MODULE.CommandResult(0, output="Session:\tRUNNING\n")
                            return MODULE.CommandResult(0, output="Session:\tRUNNING\nIP address:\t192.168.240.112\n")
                        if argv[0] == "/usr/bin/ip":
                            return MODULE.CommandResult(0, output='[{"dst":"192.168.240.112","dev":"%s"}]' % dev)
                        if "get-state" in argv:
                            if state["offline"]:
                                state["offline"] -= 1
                                return MODULE.CommandResult(1, output="error: device offline\n")
                            return MODULE.CommandResult(0, output="device\n")
                        return MODULE.CommandResult(0, output="")

                runner = Android()
                controller, _ = self.controller([], runner=runner)
                with mock.patch.object(MODULE, "ANDROID_ADB_READY_SECONDS", 0.3), \
                        mock.patch.object(MODULE, "ANDROID_READBACK_STEP", 0.0), \
                        mock.patch("shutil.which", return_value="/usr/bin/adb"), \
                        mock.patch.object(MODULE.Path, "is_file", lambda self: False if str(self) == "/usr/bin/adb" else MODULE.Path.exists(self)):
                    if outcome == "adb":
                        self.assertEqual(controller._android_adb(),
                                         ["/usr/bin/adb", "-H", "localhost", "-P", "5037", "-s", device])
                        self.assertIn(["/usr/bin/adb", "-H", "localhost", "-P", "5037", "start-server"], runner.probes)
                        self.assertFalse(any("127.0.0.1" in p for probe in runner.probes for p in probe),
                                         "adb never starts a server for 127.0.0.1")
                    else:
                        with self.assertRaises(Exception) as caught:
                            controller._android_adb()
                        self.assertEqual(getattr(caught.exception, "code", None), "split_connection")
                statuses = sum(1 for p in runner.probes if list(p[1:]) == ["status"])
                if outcome == "refused at once":
                    self.assertEqual(statuses, 1, "a route off the local bridge is never retried")
                    self.assertFalse(any("connect" in p for p in runner.probes), "nothing is connected")
                elif case == "starting":
                    self.assertEqual(statuses, 5, "two reads without an address, two with adbd offline, one ready")
                elif case == "never starts":
                    self.assertGreater(statuses, 1, "a starting Android is waited for")

    def test_system_install_is_treated_as_installed_without_user_duplicate(self):
        adapter = FakeAdapter(system={"org.example.App"})
        controller, _ = self.controller([], adapter=adapter)
        code, result = controller.install(["org.example.App"])
        self.assertEqual(code, 0)
        self.assertEqual(result["state"], "success")
        self.assertEqual(result["items"][0]["state"], "skipped")
        self.assertIn("system-wide", result["items"][0]["message"])
        self.assertEqual(adapter.installs, [])

    def test_duplicate_ids_are_transacted_once_and_partial_is_honest(self):
        adapter = FakeAdapter(fail={"org.example.Bad"})
        controller, _ = self.controller([], adapter=adapter)
        code, result = controller.install(
            ["org.example.Good", "org.example.Bad", "org.example.Good"]
        )
        self.assertEqual(code, 1)
        self.assertEqual(result["state"], "partial")
        self.assertEqual(adapter.installs, [["org.example.Good", "org.example.Bad"]])
        self.assertEqual(
            [item["state"] for item in result["items"]], ["done", "failed"]
        )
        self.assert_schema(result)

    def test_npm_uses_catalog_allowlist_user_prefix_and_no_invented_progress(self):
        runner = FakeRunner()
        recipe = {
            "id": "codex",
            "source": "moos",
            "install": {
                "kind": "npm",
                "pkg": "@openai/codex",
                "bin": "codex",
                "requires_review": True,
                "risk": "runs-package-scripts",
            },
        }
        controller, _ = self.controller([recipe], runner=runner)
        code, result = controller.install(["codex"])
        self.assertEqual(code, 0)
        self.assertEqual(
            runner.commands,
            [
                [
                    "/usr/bin/npm",
                    "install",
                    "--global",
                    "--prefix",
                    str(self.base / "home/.local"),
                    "--no-audit",
                    "--no-fund",
                    "--",
                    "@openai/codex",
                ]
            ],
        )
        self.assertEqual(result["items"][0]["progress"], 100)
        self.assertIn("runs-package-scripts", result["items"][0]["message"])

    def test_web_opens_only_fixed_catalog_url_and_reports_opened(self):
        runner = FakeRunner()
        recipe = {
            "id": "cursor",
            "source": "moos",
            "install": {
                "kind": "web",
                "url": "https://www.cursor.com/downloads",
                "requires_review": True,
                "risk": "external-download",
                "external": True,
            },
        }
        controller, _ = self.controller([recipe], runner=runner)
        code, result = controller.install(["cursor"])
        self.assertEqual(code, 0)
        self.assertEqual(
            runner.spawned,
            [["/usr/bin/xdg-open", "https://www.cursor.com/downloads"]],
        )
        self.assertEqual(result["items"][0]["state"], "opened")
        self.assertIn("external-download", result["items"][0]["message"])

    def test_npm_remove_uses_the_symmetric_global_user_uninstall(self):
        # A curated npm tool must be removable. `remove` used to hit the
        # Flatpak-ID validator ("Invalid Flatpak app ID: codex") and fail, so the
        # tool showed as installed for ever. It now reverses _install_npm exactly.
        runner = FakeRunner()
        recipe = {
            "id": "codex",
            "source": "moos",
            "install": {"kind": "npm", "pkg": "@openai/codex", "bin": "codex"},
        }
        controller, _ = self.controller([recipe], runner=runner)
        code, result = controller.remove("codex")
        self.assertEqual(code, 0)
        self.assertEqual(
            runner.commands,
            [
                [
                    "/usr/bin/npm",
                    "uninstall",
                    "--global",
                    "--prefix",
                    str(self.base / "home/.local"),
                    "--no-audit",
                    "--no-fund",
                    "--",
                    "@openai/codex",
                ]
            ],
        )
        self.assertEqual(result["items"][0]["state"], "done")

    def test_appimage_remove_deletes_the_installed_file(self):
        recipe = {
            "id": "cursor",
            "source": "moos",
            "install": {
                "kind": "appimage",
                "url": "https://example.test/Cursor.AppImage",
                "sha256": "0" * 64,
                "bin": "cursor",
                "external": True,
            },
        }
        installed = self.base / "home/.local/bin/cursor.AppImage"
        installed.parent.mkdir(parents=True)
        installed.write_bytes(b"#!/bin/true\n")
        controller, _ = self.controller([recipe])
        code, result = controller.remove("cursor")
        self.assertEqual(code, 0)
        self.assertEqual(result["items"][0]["state"], "done")
        self.assertFalse(installed.exists(),
                         "the AppImage must be gone from ~/.local/bin after remove")

    def test_web_remove_is_a_harmless_skip(self):
        # A web entry only opened a vendor page; there is nothing of ours on disk,
        # so remove must not error — it reports nothing-to-remove.
        recipe = {
            "id": "cursor-web",
            "source": "moos",
            "install": {"kind": "web", "url": "https://www.cursor.com/downloads",
                        "external": True},
        }
        controller, _ = self.controller([recipe])
        code, result = controller.remove("cursor-web")
        self.assertEqual(result["items"][0]["state"], "skipped")
        self.assertEqual(code, 0)

    def test_the_retired_appimage_kind_is_refused_and_says_why(self):
        # A bare file in ~/.local/bin with no launcher: retired for App Drop's `appdrop` kind.
        recipe = {
            "id": "cursor",
            "source": "moos",
            "install": {
                "kind": "appimage",
                "url": "https://example.test/Cursor.AppImage",
                "sha256": "0" * 64,
                "bin": "cursor",
                "external": True,
                "requires_review": True,
                "risk": "downloaded-executable",
            },
        }
        runner = FakeRunner()
        controller, _ = self.controller([recipe], runner=runner)
        code, result = controller.install(["cursor"])
        self.assertEqual(code, 1)
        self.assertEqual(result["state"], "failed")
        self.assertEqual(result["items"][0]["message_key"], "unsupported_kind")
        self.assertFalse((self.base / "home/.local/bin/cursor.AppImage").exists())
        self.assertNotIn("_install_pinned_appimage", SCRIPT.read_text(encoding="utf-8"))


class LifecycleTests(StoreTestCase):
    def test_remove_refuses_system_only_install(self):
        adapter = FakeAdapter(system={"org.example.App"})
        controller, _ = self.controller([], adapter=adapter)
        code, result = controller.remove("org.example.App")
        self.assertEqual(code, 1)
        self.assertEqual(result["state"], "failed")
        self.assertIn("system-wide", result["message"])
        self.assertEqual(adapter.removes, [])

    def test_run_is_flatpak_only_and_calls_fixed_gpu_guard_boundary(self):
        runner = FakeRunner()
        adapter = FakeAdapter(user={"org.example.App"})
        controller, _ = self.controller([], adapter=adapter, runner=runner)
        code, result = controller.run("org.example.App")
        self.assertEqual(code, 0)
        self.assertEqual(runner.guard_calls, 1)
        self.assertEqual(adapter.launches, ["org.example.App"])
        self.assertEqual(result["state"], "success")

    def test_android_catalog_app_has_one_complete_hidden_lifecycle(self):
        runner = FakeRunner()
        recipe = {
            "id": "org.fdroid.fdroid",
            "source": "moos",
            "install": {
                "kind": "android",
                "package": "org.fdroid.fdroid",
            },
        }
        controller, _ = self.controller([recipe], runner=runner)

        code, result = controller.run("org.fdroid.fdroid")
        self.assertEqual(code, 0, result)
        self.assertEqual(result["state"], "success")
        self.assertEqual(runner.guard_calls, 1)
        self.assertEqual(
            runner.probes,
            [["/usr/bin/waydroid", "status"], ["/usr/bin/waydroid", "app", "list"]],
        )
        self.assertEqual(
            runner.commands,
            [["/usr/bin/waydroid", "app", "launch", "org.fdroid.fdroid"]],
        )

        runner.commands.clear()
        runner.probes.clear()
        code, result = controller.remove("org.fdroid.fdroid")
        self.assertEqual(code, 0, result)
        self.assertEqual(result["state"], "success")
        self.assertEqual(
            runner.commands,
            [["/usr/bin/waydroid", "app", "remove", "org.fdroid.fdroid"]],
        )

    def test_android_catalog_id_and_package_must_be_the_same_valid_id(self):
        for app_id, package in (
            ("fdroid", "org.fdroid.fdroid"),
            ("org.fdroid.fdroid", "org.fdroid.other"),
            ("org.fdroid.fdroid", "org.fdroid.fdroid;touch"),
        ):
            with self.subTest(app_id=app_id, package=package):
                recipe = {
                    "id": app_id,
                    "source": "moos",
                    "install": {"kind": "android", "package": package},
                }
                self.assertFalse(
                    MODULE.Controller._curated_id_is_valid(app_id, recipe)
                )

    def test_refresh_rebuilds_the_unified_index_with_fixed_argv(self):
        runner = FakeRunner()
        adapter = FakeAdapter()
        controller, _ = self.controller([], adapter=adapter, runner=runner)
        code, result = controller.refresh_index()
        self.assertEqual(code, 0)
        self.assertEqual(adapter.refreshes, 1)
        self.assertEqual(
            runner.commands,
            [
                [
                    "/usr/bin/moos-store-index",
                    "--desktop-apps",
                    "--catalog",
                    str(controller.catalog_path),
                    "--output",
                    str(controller.store.directory / "index.json"),
                ]
            ],
        )
        self.assertEqual(result["state"], "success")

    def test_open_engine_commands_are_fixed_argv(self):
        for name, expected in MODULE.ENGINE_COMMANDS.items():
            with self.subTest(name=name):
                runner = FakeRunner()
                adapter = FakeAdapter(
                    user={"com.github.tchx84.Flatseal"}
                    if name == "permissions"
                    else set()
                )
                controller, _ = self.controller(
                    [], adapter=adapter, runner=runner
                )
                code, result = controller.open_engine(name)
                self.assertEqual(code, 0)
                if name == "bazaar":
                    self.assertEqual(adapter.installs, [[MODULE.BAZAAR_ID]])
                    self.assertEqual(adapter.launches, [MODULE.BAZAAR_ID])
                    self.assertEqual(runner.commands, [[MODULE.ONE_STORE]])
                    self.assertEqual(runner.spawned, [])
                else:
                    self.assertEqual(runner.spawned, [list(expected)])
                self.assertEqual(result["items"][0]["state"], "opened")
        controller, _ = self.controller(
            [], adapter=FakeAdapter(), runner=FakeRunner()
        )
        code, result = controller.open_engine("permissions")
        self.assertEqual(code, 1)
        self.assertIn("not installed", result["message"])
        controller, _ = self.controller([])
        with self.assertRaises(MODULE.StoreError):
            controller.open_engine("../../bin/sh")


class CheckUpdatesTests(StoreTestCase):
    """The Updates page's read-only source of truth.

    An app store that cannot say what is pending is not one, but a *wrong*
    answer here is worse than none: it either nags about updates that do not
    exist or hides ones that do. These pin the honest behaviour.
    """

    APP = {
        "id": "org.kde.okular",
        "ref": "app/org.kde.okular/x86_64/stable",
        "kind": "app",
        "branch": "stable",
        "arch": "x86_64",
        "origin": "flathub",
        "name": "Okular",
        "version": "24.2",
        "installed_size": 1024,
    }
    RUNTIME = dict(APP, id="org.kde.Platform", kind="runtime", name="KDE Platform")

    def test_check_updates_never_touches_job_json_or_the_global_lock(self):
        # It must stay answerable while a transaction runs, and the UI
        # correlates job.json against a request IT made — a read-only check
        # writing there would be indistinguishable from a real job.
        controller, _ = self.controller([], adapter=FakeAdapter(candidates=[self.APP]))
        store = controller.store
        lock = MODULE.GlobalLock(store).acquire()
        self.addCleanup(lock.release)
        code, document = controller.check_updates()
        self.assertEqual(code, 0)
        self.assertFalse(store.path.exists(), "check-updates wrote job.json")
        self.assertTrue(store.updates_path.exists())

    def test_pending_updates_are_reported_with_apps_counted_separately(self):
        controller, _ = self.controller(
            [], adapter=FakeAdapter(candidates=[self.APP, self.RUNTIME])
        )
        code, document = controller.check_updates()
        self.assertEqual(code, 0)
        self.assertEqual(document["state"], "success")
        self.assertEqual(document["count"], 2)
        # Runtimes update alongside apps but are not apps: a user told "2 apps
        # have updates" when one is a shared runtime has been misled.
        self.assertEqual(document["app_count"], 1)
        written = json.loads(controller.store.updates_path.read_text(encoding="utf-8"))
        self.assertEqual(written, document)
        self.assertEqual(written["action"], "check-updates")

    def test_nothing_pending_is_reported_as_success_not_as_an_error(self):
        controller, _ = self.controller([], adapter=FakeAdapter(candidates=[]))
        code, document = controller.check_updates()
        self.assertEqual(code, 0)
        self.assertEqual(document["state"], "success")
        self.assertEqual(document["count"], 0)
        self.assertEqual(document["app_count"], 0)
        self.assertEqual(document["items"], [])

    def test_a_failed_check_is_written_as_failed_not_as_zero_updates(self):
        # Offline, "could not check" must never render as "up to date".
        controller, _ = self.controller(
            [], adapter=FakeAdapter(candidates_error="no network")
        )
        code, document = controller.check_updates()
        self.assertEqual(code, 2)
        self.assertEqual(document["state"], "failed")
        self.assertIn("no network", document["message"])
        written = json.loads(controller.store.updates_path.read_text(encoding="utf-8"))
        self.assertEqual(written["state"], "failed")
        self.assertEqual(written["count"], 0)

    def test_the_updates_document_is_published_atomically(self):
        controller, _ = self.controller([], adapter=FakeAdapter(candidates=[self.APP]))
        path = controller.store.updates_path
        for _ in range(25):
            controller.check_updates()
            # A partially written document would raise here; the UI polls this
            # file while it is being replaced.
            json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_cli_exposes_check_updates_without_arguments(self):
        adapter = FakeAdapter(candidates=[self.APP])
        code = MODULE.main(
            ["check-updates"],
            store=self.store(),
            adapter_factory=lambda: adapter,
            runner=FakeRunner(),
        )
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
