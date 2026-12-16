#!/usr/bin/env python3
"""One registry decides what MoOS can run, and what it calls those things.

MoOS runs programs written for other systems: Windows programs through a Windows
runtime, Android apps through an Android container, Linux apps through Flatpak.
The owner's requirement is that none of that is their problem — they press
install, or drop a file, and it runs. So two things have to stay true, and
neither of them is visible by reading any single file:

1. THE ENGINE NEVER SAYS ITS NAME. A person who downloaded a `.exe` wants
   "Windows programs". Wine, Bottles, Waydroid and Proton are implementation,
   and an implementation detail in a dialog is a system admitting it is several
   systems. Every user-facing string in the registry and in the runner is
   checked here against the brands they are allowed to hide.

2. WHAT THE IMAGE SHIPS AND WHAT THE RUNNER USES MUST BE THE SAME SET. This is
   the defect that prompted the registry. `build.sh` installs wine on every
   desktop edition with the comment "so any .exe the user downloads actually
   runs" — and `moos-run-foreign` knew only about Bottles, so the first `.exe` on
   a fresh MoOS offered a large download on a machine that could already run the
   file. Both halves read green on their own; only comparing them shows it.

The resolver is also exercised for real, because a registry nothing reads is a
document, not a contract.
"""
from __future__ import annotations

import json
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import struct
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "system_files/usr/share/moos/app-engines.json"
RESOLVER = ROOT / "system_files/usr/libexec/moos-app-engine"
RUNNER = ROOT / "system_files/usr/bin/moos-run-foreign"
MIMEAPPS = ROOT / "system_files/etc/xdg/mimeapps.list"
BUILD = ROOT / "build_files/build.sh"
CURATE = ROOT / "build_files/curate_app_menu.sh"

# The words that must never reach a person. Each is a real engine or vendor whose
# name would tell the owner they are using something other than MoOS.
ENGINE_BRANDS = ("wine", "bottles", "waydroid", "proton", "lutris",
                 "flatpak", "wayland", "kwin", "plasma", "qemu", "bubblewrap")

# The subset that is never legitimate in MoOS's voice, anywhere.
#
# The full list above is right for the registry and the file-manager runner, which
# are pure MoOS voice. Across the wider product one word needs a different rule.
# "Flatpak" is not only a runtime; it is a FILE FORMAT a person can physically
# hold — `.flatpak`, `.flatpakref` — exactly like `.exe`. "This Flatpak file is
# not valid" names the thing in their hand, and refusing to name it would make
# the message useless. Wine, Bottles, Waydroid, Proton and Lutris are different:
# nobody ever holds one, so naming one only tells a person MoOS is several
# systems wearing a coat.
#
# That exemption is for FILES ONLY, and it was quietly paying for SENTENCES: the
# storefront said "Flatpaks install for your user only" and "· AppImage", which
# name the mechanism, not anything a person holds. The copy is rewritten and
# test_the_storefront_names_a_file_but_never_the_mechanism below
# now holds the narrower line, so this
# constant stays a named subset instead of a shorter list.
RUNTIME_BRANDS = tuple(brand for brand in ENGINE_BRANDS
                       if brand not in ("flatpak", "wayland", "kwin", "plasma"))

DOCUMENT = json.loads(REGISTRY.read_text(encoding="utf-8"))

# Mo Store is main.qml plus the view components beside it; every one of them is Store voice.
STORE = ROOT / "system_files/usr/share/moos/apps/store"


def store_qml_files() -> list[Path]:
    """main.qml first, then every other .qml/.js file of the Store by name."""
    return sorted((p for p in STORE.rglob("*") if p.is_file() and p.suffix in (".qml", ".js")),
                  key=lambda p: (p != STORE / "main.qml", p.relative_to(STORE).as_posix()))


class WindowsFilePreflight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        loader = importlib.machinery.SourceFileLoader("engine_preflight", str(RESOLVER))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        cls.engine = importlib.util.module_from_spec(spec)
        loader.exec_module(cls.engine)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        cpu = mock.patch.object(self.engine.platform, "machine", return_value="x86_64")
        cpu.start()
        self.addCleanup(cpu.stop)

    def test_steam_lookup_keeps_external_ratings_separate_from_moos(self):
        import io
        with mock.patch.object(self.engine, "REGISTRY", REGISTRY), mock.patch(
                "urllib.request.urlopen") as fetch:
            offline = self.engine.game_compatibility("3405690")
            self.assertEqual(offline["moos"]["status"], "unsupported")
            self.assertNotIn("steam_deck", offline)
            for invalid in ("0", "042", "-1", "٤٢", "4294967296", "steam://run/620"):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    self.engine.game_compatibility(invalid, with_valve=True)
            fetch.assert_not_called()
            for data, expected in (
                ({"success": 1, "results": {"appid": 620, "resolved_category": 3}}, "verified"),
                ({"success": 1, "results": []}, "unrated"),
                ({"success": 1, "results": {"appid": 42, "resolved_category": 3}}, "unavailable"),
                ({"success": 1, "results": {"appid": 620, "resolved_category": True}}, "unavailable"),
                ({"success": 1, "results": {"appid": 620, "resolved_category": 7}}, "unavailable"),
                ({"success": 0, "results": []}, "unavailable"),
            ):
                with self.subTest(data=data):
                    fetch.return_value = io.BytesIO(json.dumps(data).encode())
                    report = self.engine.game_compatibility("620", with_valve=True)
                    self.assertEqual(report["moos"]["status"], "not-assessed")
                    self.assertEqual(report["steam_deck"]["rating"], expected)
            for payload in (b"{}", b"bad json", b" " * 65537):
                fetch.return_value = io.BytesIO(payload)
                self.assertEqual(self.engine.game_compatibility("620", with_valve=True)
                                 ["steam_deck"]["rating"], "unavailable")
            fetch.side_effect = TimeoutError()
            self.assertEqual(self.engine.game_compatibility("3405690", with_valve=True)["moos"],
                             offline["moos"])

    def test_file_launcher_uses_one_decision_and_preserves_folder_consent(self):
        target = self.root / "program.exe"
        target.touch()
        calls = self.root / "calls"
        for name, script in {
            "resolve-once": """echo resolve >> "$MOOS_TEST_CALLS"
echo '{"name":{"ar":"اختبار","en":"Test"},"ready":true,"chosen":{"id":"com.usebottles.bottles","sandboxed":true},"preflight":{"status":"unknown","architecture":"x86_64"}}'
""",
            "kdialog": 'echo consent >> "$MOOS_TEST_CALLS"; exit 0',
            "flatpak": 'echo unexpected-launch >> "$MOOS_TEST_CALLS"; exit 1',
        }.items():
            executable = self.root / name
            executable.write_text("#!/bin/sh\n" + script + "\n")
            executable.chmod(0o755)
        result = subprocess.run([str(RUNNER), str(target)], capture_output=True, timeout=10,
                                env={**os.environ, "PATH": str(self.root) + ":/usr/bin:/bin",
                                     "MOOS_TEST_CALLS": str(calls),
                                     "MOOS_APP_ENGINE": str(self.root / "resolve-once")})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls.read_text().splitlines(), ["resolve", "consent"])

    def test_gaming_profile_first_use_readback_and_personal_profiles(self):
        import runpy
        profile = runpy.run_path(str(RESOLVER.with_name("moos-windows-game-profile")))
        ready = {"Name": "MoOS Windows", "Path": "MoOS-Windows", "Environment": "Gaming",
                 "Arch": "win64", "Runner": "r", "DXVK": "dx", "VKD3D": "vk",
                 "Parameters": {"dxvk": True, "vkd3d": True}}
        def reply(rows):
            return subprocess.CompletedProcess([], 0, json.dumps(rows).encode(), b"")
        missing = subprocess.CompletedProcess([], 1, b"", b"FileNotFoundError: [Errno 2] No such file or directory: '/var/data/bottles/bottles'\n")
        with mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": str(self.root)}), mock.patch(
                "subprocess.run") as run:
            for rows in ({'MoOS Windows': dict(ready, Environment='Application')},
                         {'Personal': dict(ready, Name='Personal')}):
                run.reset_mock()
                run.return_value = reply(rows)
                self.assertEqual(profile["main"](["prepare"]), 1)
                self.assertEqual(run.call_count, 1)
            run.reset_mock()
            run.side_effect = [missing, reply({}), reply({'MoOS Windows': ready})]
            self.assertEqual(profile["main"](["prepare"]), 0)
            self.assertIn("new", run.call_args_list[1].args[0])
            run.reset_mock()
            run.side_effect = [reply({'MoOS Windows': ready})]
            self.assertEqual(profile["main"](["prepare"]), 0)
            self.assertEqual(run.call_count, 1)
            run.side_effect = [reply({}), reply({}), reply({})]
            self.assertEqual(profile["main"](["prepare"]), 1)

    def test_dolphin_game_action_uses_managed_profile_only_after_folder_consent(self):
        import configparser
        menu = configparser.ConfigParser(interpolation=None)
        menu.read(ROOT / 'system_files/usr/share/kio/servicemenus/moos-play-windows.desktop')
        self.assertEqual(menu['Desktop Action moosPlayWindows']['Exec'], 'moos-run-foreign --game %f')
        target = self.root / 'لعبة test.exe'
        target.touch()
        calls = self.root / "calls"
        scripts = {"profile": 'echo "$1" >> "$CALLS"',
                   "kdialog": 'exit "$CHOICE"',
                   "notify-send": "exit 0",
                   "flatpak": 'printf "%s\\n" "$@" >> "$CALLS"',
                   "resolve": """echo '{"name":{"ar":"ويندوز","en":"Windows"},"chosen":{"id":"com.usebottles.bottles"},"preflight":{"architecture":"x86_64"}}'"""}
        for name, script in scripts.items():
            f = self.root / name
            f.write_text("#!/bin/sh\n" + script + "\n")
            f.chmod(0o755)
        env = dict(os.environ, PATH=str(self.root) + ":/usr/bin:/bin", CALLS=str(calls),
                   MOOS_APP_ENGINE=str(self.root/"resolve"), MOOS_GAME_PROFILE=str(self.root/"profile"))
        for choice in ("0", "1"):
            calls.write_text("")
            result = subprocess.run([str(RUNNER), "--game", str(target)], env=dict(env, CHOICE=choice),
                                    capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)
            expected = ["check"] if choice == "0" else [
                "check", "run", "--filesystem=" + str(self.root) + ":ro", "--command=bottles-cli",
                "com.usebottles.bottles", "run", "-b", "MoOS Windows", "-e", str(target)]
            self.assertEqual(calls.read_text().splitlines(), expected)

    def test_android_readiness_requires_a_successful_known_status(self):
        for code, stdout, stderr, ready in (
            (0, 'Session:\tSTOPPED\nVendor type:\tMAINLINE\n', '', True),
            (0, 'Session:\tRUNNING\nContainer:\tRUNNING\n', '', True),
            (1, '', 'ERROR: failed to connect to service', False),
            (1, 'Session:\tSTOPPED\n', '', False),
            (0, '', '', False),
            (0, 'unknown response', '', False),
            (0, 'Session: RUNNING\n', 'ERROR: failed connection', False),
            (0, 'Session: RUNNING\nSession: STOPPED\n', '', False),
            (0, '', 'WayDroid is not initialized', False),
        ):
            with self.subTest(code=code, stdout=stdout, stderr=stderr), mock.patch.object(
                    self.engine.subprocess, 'run', return_value=subprocess.CompletedProcess(
                        ['waydroid', 'status'], code, stdout, stderr)):
                self.assertEqual(self.engine.waydroid_initialized(), ready)

    def pe(self, name="sample.exe", machine=0x14c, magic=0x10b):
        data = bytearray(128)
        data[:2] = b"MZ"
        struct.pack_into("<I", data, 60, 64)
        data[64:68] = b"PE\0\0"
        struct.pack_into("<H", data, 68, machine)
        struct.pack_into("<H", data, 84, 2)
        struct.pack_into("<H", data, 88, magic)
        path = self.root / name
        path.write_bytes(data)
        return path

    def test_architecture_comes_from_both_pe_fields_not_name(self):
        for machine, magic, expected in [(0x14c, 0x10b, "x86"),
                                         (0x8664, 0x20b, "x86_64"),
                                         (0xaa64, 0x20b, "arm64"),
                                         (0x14c, 0x20b, "unknown")]:
            self.assertEqual(self.engine.pe_architecture(
                self.pe("misleading.txt", machine, magic)), expected)

    def test_processor_mismatch_is_refused_before_selecting_a_runtime(self):
        definition = next(e for e in DOCUMENT["engines"] if e["id"] == "windows")
        for runtime in ("wine", "com.usebottles.bottles"):
            def state(item):
                return {"id": item["id"], "ready": item["id"] == runtime, "needs_setup": False}
            for host, machine, magic in [("aarch64",0x8664,0x20b),("x86_64",0xaa64,0x20b),
                                         ("x86_64",0x166,0x10b)]:
                with self.subTest(runtime=runtime,host=host,machine=machine), \
                     mock.patch.object(self.engine.platform,"machine",return_value=host), \
                     mock.patch.object(self.engine,"runtime_state",side_effect=state):
                    result = self.engine.describe(definition,str(self.pe(machine=machine,magic=magic)))
                self.assertFalse(result["ready"])
                self.assertIsNone(result["chosen"])
                self.assertFalse(result["needs_setup"])
                self.assertEqual(result["preflight"]["code"],"unsupported-windows-architecture")

    def test_unavailable_runtime_does_not_offer_setup_for_an_unsupported_processor(self):
        windows = next(row for row in DOCUMENT["engines"] if row["id"] == "windows")
        unavailable = {"ready": False, "needs_setup": False}
        target = self.pe(machine=0x8664, magic=0x20b)
        with mock.patch.object(self.engine, "runtime_state", return_value=unavailable):
            with mock.patch.object(self.engine.platform, "machine", return_value="aarch64"):
                decision = self.engine.describe(windows, str(target))
                self.assertEqual(decision["preflight"]["code"], "unsupported-windows-architecture")
                self.assertFalse(decision["ready"])
                self.assertIsNone(decision["provision_route"])
            with mock.patch.object(self.engine.platform, "machine", return_value="x86_64"):
                decision = self.engine.describe(windows, str(target))
                self.assertEqual(decision["preflight"]["status"], "unknown")
                self.assertEqual(decision["provision_route"], "moos://do/setup-windows")

    def test_malformed_and_unavailable_inputs_are_unknown(self):
        path = self.pe()
        original = path.read_bytes()
        for data in [b"", b"MZ", original[:88], original.replace(b"PE\0\0", b"NOPE")]:
            path.write_bytes(data)
            self.assertEqual(self.engine.pe_architecture(path), "unknown")
        data = bytearray(original)
        struct.pack_into("<I", data, 60, 0xffffffff)
        path.write_bytes(data)
        self.assertEqual(self.engine.pe_architecture(path), "unknown")
        self.assertEqual(self.engine.pe_architecture(self.root / "missing.exe"), "unknown")
        fifo = self.root / "fifo.exe"
        os.mkfifo(fifo)
        self.assertEqual(self.engine.pe_architecture(fifo), "unknown")
        self.assertEqual(self.engine.pe_architecture(self.root), "unknown")

    def test_missing_32bit_payload_blocks_before_launch_or_setup(self):
        definition = next(e for e in DOCUMENT["engines"] if e["id"] == "windows")
        def state(runtime):
            present = runtime["id"] == "wine"
            return {"id": runtime["id"], "ready": present, "needs_setup": False}
        with mock.patch.object(self.engine, "runtime_state", side_effect=state), \
                mock.patch.object(self.engine, "wine_x86_payload", return_value="missing"):
            answer = self.engine.describe(definition, str(self.pe()))
        self.assertFalse(answer["ready"])
        self.assertFalse(answer["needs_setup"])
        self.assertIsNone(answer["chosen"])
        self.assertEqual(answer["preflight"]["code"], "missing-windows-x86-runtime")
        self.assertEqual(set(answer["preflight"]["reason"]), {"ar", "en"})

    def test_new_wow64_is_not_rejected_for_missing_multilib(self):
        with mock.patch.object(self.engine, "wine_x86_payload", return_value="wow64"):
            answer = self.engine.file_preflight(str(self.pe()), {"id": "wine"})
        self.assertEqual(answer["status"], "available")

    def test_64bit_and_other_runtimes_do_not_inherit_32bit_failure(self):
        with mock.patch.object(self.engine, "wine_x86_payload", side_effect=AssertionError):
            answer = self.engine.file_preflight(str(self.pe(machine=0x8664, magic=0x20b)), {"id": "wine"})
            self.assertEqual(answer["status"], "unknown")
            answer = self.engine.file_preflight(str(self.pe()), {"id": "com.usebottles.bottles"})
            self.assertEqual(answer["status"], "unknown")

    def test_actual_payload_layouts_not_package_names_decide(self):
        def architecture(path):
            return "x86" if "i386-windows" in str(path) else "x86_64"
        with mock.patch.object(self.engine.shutil, "which", return_value="/usr/bin/wine"), \
                mock.patch.object(Path, "resolve", return_value=Path("/usr/bin/wine64")), \
                mock.patch.object(self.engine, "pe_architecture", side_effect=architecture), \
                mock.patch.object(Path, "is_file", side_effect=lambda: False):
            self.assertEqual(self.engine.wine_x86_payload(), "missing")
        with mock.patch.object(self.engine.shutil, "which", return_value="/usr/bin/wine"), \
                mock.patch.object(Path, "resolve", return_value=Path("/usr/bin/wine64")), \
                mock.patch.object(self.engine, "pe_architecture", side_effect=architecture), \
                mock.patch.object(Path, "is_file", autospec=True,
                                  side_effect=lambda p: "x86_64-unix" in str(p)):
            self.assertEqual(self.engine.wine_x86_payload(), "wow64")

    def test_unknown_custom_runtime_layout_is_not_claimed_missing(self):
        with mock.patch.object(self.engine.shutil, "which", return_value="/opt/custom/wine"):
            self.assertEqual(self.engine.wine_x86_payload(), "unknown")


class NativeX86CapabilityProbe(unittest.TestCase):
    """Run the shell probe with fixed stubs: cache, invalidation and argv are behavior."""

    def test_probe_uses_only_the_built_in_file_and_rechecks_after_an_image_update(self):
        source = RUNNER.read_text(encoding="utf-8")
        start = source.index("native_x86_ready() {")
        function = source[start:source.index("\nusage()", start)]
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            bindir = root / "bin"
            cache = root / "cache"
            bindir.mkdir()
            probe = root / "moos-command.exe"
            probe.write_bytes(b"MoOS-owned probe fixture")
            for shipped in (
                    "/usr/lib64/wine-wow64/wine/i386-windows/cmd.exe",
                    "/usr/lib64/wine/i386-windows/cmd.exe",
                    "/usr/lib/wine/i386-windows/cmd.exe"):
                function = function.replace(shipped, str(probe))

            rpm = bindir / "rpm-ostree"
            rpm.write_text(
                "#!/bin/sh\nprintf '{\"deployments\":[{\"booted\":true,"
                "\"checksum\":\"%s\"}]}' \"$CHECKSUM\"\n", encoding="utf-8")
            wine = bindir / "wine"
            wine.write_text(
                "#!/bin/sh\nprintf '%s\\n' \"$*\" >>\"$WINE_LOG\"\n"
                "exit \"$WINE_EXIT\"\n", encoding="utf-8")
            rpm.chmod(0o755)
            wine.chmod(0o755)
            harness = root / "probe.sh"
            harness.write_text(
                "#!/bin/bash\nset -uo pipefail\n" + function
                + "\nnative_x86_ready\ncode=$?\nprintf 'code=%s\\n' \"$code\"\nexit 0\n",
                encoding="utf-8")
            harness.chmod(0o755)
            log = root / "wine.log"
            env = dict(os.environ, PATH=f"{bindir}:/usr/bin:/bin",
                       XDG_CACHE_HOME=str(cache), WINE_LOG=str(log),
                       CHECKSUM="revision-a", WINE_EXIT="1")

            first = subprocess.run([str(harness)], env=env, text=True,
                                   capture_output=True, check=True)
            second = subprocess.run([str(harness)], env=env, text=True,
                                    capture_output=True, check=True)
            self.assertIn("code=1", first.stdout)
            self.assertIn("code=1", second.stdout)
            self.assertEqual(len(log.read_text(encoding="utf-8").splitlines()), 1,
                             "a blocked answer was not cached for this deployment")

            env.update(CHECKSUM="revision-b", WINE_EXIT="0")
            updated = subprocess.run([str(harness)], env=env, text=True,
                                     capture_output=True, check=True)
            calls = log.read_text(encoding="utf-8").splitlines()
            self.assertIn("code=0", updated.stdout)
            self.assertEqual(len(calls), 2, "an image update inherited a stale blocked result")
            self.assertTrue(all(call == f"{probe} /c exit" for call in calls), calls)


class UnifiedProductVoice(unittest.TestCase):
    def test_ordinary_surfaces_do_not_expose_compatibility_implementation_names(self):
        surfaces = {
            "Mo AI": ROOT / "system_files/usr/share/moos/apps/moai/main.qml",
            # MoOS's settings are the System Settings modules plus the helper that labels them.
            "Settings": [*sorted((ROOT / "moos-settings-kcm").rglob("*.qml")),
                         ROOT / "system_files/usr/libexec/moos-settings-status"],
            "Store": store_qml_files(),
            "first run": ROOT / "system_files/usr/bin/moos-firstrun",
            "app setup": ROOT / "system_files/usr/bin/moos-setup",
        }
        forbidden = ("title: \"Bottles\"", "title: \"Waydroid\"",
                     "Setup Windows Apps (Bottles)", "Setup Android (Waydroid)",
                     "MoOS desktop · Wayland", "Update Flatpak apps",
                     "حدّث تطبيقات Flatpak هنا", "Update Flatpaks now",
                     "Optional Flatpak engine",
                     "waydroid app install <file>")
        offenders = []
        for label, path in surfaces.items():
            paths = path if isinstance(path, list) else [path]
            self.assertTrue(paths and all(p.is_file() for p in paths), f"{label} moved")
            text = "\n".join(p.read_text(encoding="utf-8") for p in paths)
            for phrase in forbidden:
                if phrase in text:
                    offenders.append(f"{label}: {phrase}")
        self.assertEqual(offenders, [], "implementation names escaped into product UI")


def user_facing_strings(node, path="") -> list[tuple[str, str]]:
    """Every string a person could read: `name` and `reason` values, recursively.

    Explicitly NOT `id`, `probe` or `_`: an engine's identifier has to be its
    real name for the resolver to find it, and `_` is a note to whoever reads the
    file next. Only what is rendered is policed.
    """
    found: list[tuple[str, str]] = []
    if isinstance(node, dict):
        for key, value in node.items():
            here = f"{path}.{key}" if path else key
            if key in ("name", "reason") and isinstance(value, dict):
                for language, text in value.items():
                    found.append((f"{here}.{language}", str(text)))
            else:
                found.extend(user_facing_strings(value, here))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            found.extend(user_facing_strings(value, f"{path}[{index}]"))
    return found


class TheRegistryIsWellFormed(unittest.TestCase):
    def test_schema_and_required_shape(self):
        self.assertEqual(DOCUMENT.get("schema"), 1)
        self.assertTrue(DOCUMENT.get("engines"), "no engines are declared")
        seen = set()
        for engine in DOCUMENT["engines"]:
            for field in ("id", "name", "claims", "runtimes"):
                self.assertIn(field, engine, f"engine {engine.get('id')} has no {field}")
            self.assertNotIn(engine["id"], seen, "two engines share an id")
            seen.add(engine["id"])
            self.assertEqual(set(engine["name"]), {"ar", "en"},
                             f"{engine['id']} must be named in both languages")
            self.assertTrue(engine["runtimes"],
                            f"{engine['id']} claims files it has nothing to run them with")
            for runtime in engine["runtimes"]:
                self.assertIn(runtime.get("carrier"), ("image", "flatpak"),
                              f"{engine['id']}/{runtime.get('id')} has no known carrier")

    def test_no_extension_is_claimed_by_two_engines(self):
        """Two engines claiming `.exe` is a coin toss the owner experiences as chaos."""
        owner: dict[str, str] = {}
        for engine in DOCUMENT["engines"]:
            for extension in engine["claims"].get("extensions", []):
                self.assertNotIn(
                    extension.lower(), owner,
                    f".{extension} is claimed by both {owner.get(extension.lower())} "
                    f"and {engine['id']}")
                owner[extension.lower()] = engine["id"]

    def test_what_cannot_be_run_is_written_down_with_a_reason(self):
        """"Can MoOS run Mac apps?" gets one answer, in the file, in both languages."""
        unsupported = {entry["id"]: entry for entry in DOCUMENT.get("unsupported", [])}
        self.assertIn("macos", unsupported,
                      "macOS must be listed as unsupported with a reason, not omitted — "
                      "an unanswered question gets re-answered differently every time")
        for entry in unsupported.values():
            self.assertEqual(set(entry.get("reason", {})), {"ar", "en"},
                             f"{entry['id']} must say WHY, in both languages")
            self.assertGreater(len(entry["reason"]["en"]), 60,
                               f"{entry['id']}'s reason is too short to be a reason")


class TheEngineNeverSaysItsName(unittest.TestCase):
    def test_no_user_facing_string_in_the_registry_names_an_engine(self):
        offenders = []
        for where, text in user_facing_strings(DOCUMENT):
            lowered = text.lower()
            for brand in ENGINE_BRANDS:
                # macOS's reason is allowed to discuss what does not work and why;
                # it is an explanation, not a label on a button.
                if where.startswith("unsupported"):
                    continue
                if re.search(rf"\b{brand}\b", lowered):
                    offenders.append(f"{where}: {text!r} names {brand!r}")
        self.assertEqual(offenders, [],
                         "these strings are shown to a person and name the engine:\n  "
                         + "\n  ".join(offenders))

    def test_the_runner_shows_the_kind_of_program_not_the_runtime(self):
        """Every dialog and popup string in moos-run-foreign, checked as text."""
        source = RUNNER.read_text(encoding="utf-8")
        # Only the arguments of the two functions that reach a screen.
        shown = re.findall(r'(?:notify|ask)\s+"((?:[^"\\]|\\.)*)"', source)
        self.assertTrue(shown, "found no user-facing strings in the runner to check")
        offenders = []
        for text in shown:
            for brand in ENGINE_BRANDS:
                if re.search(rf"\b{brand}\b", text.lower()):
                    offenders.append(f"{text!r} names {brand!r}")
        self.assertEqual(offenders, [],
                         "moos-run-foreign says these to a person:\n  " + "\n  ".join(offenders))

    def test_moos_own_voice_never_names_a_runtime_anywhere_it_speaks(self):
        """The rule, applied to every surface — not just the two it started on.

        The gate first read only the registry and the file-manager runner, and an
        audit found the same brands sitting on Mo Store's front page and in App
        Drop's dialogs. The rule was never about those two files; it is about
        MoOS's VOICE.

        The line is drawn at authorship. A catalogue entry's `en`/`ar` is a third
        party's own product name — calling Bottles something else would be a lie,
        and it is exempt. Everything else in these files is MoOS talking: the
        descriptions it writes, the dialogs it shows, the labels on its controls.
        MoOS does not get to tell a person that a runtime is how they run their
        Windows programs, because that is MoOS's own job now.
        """
        catalogue = json.loads(
            (ROOT / "system_files/usr/share/moos/store/catalog.json")
            .read_text(encoding="utf-8"))
        offenders = []
        for app in catalogue.get("apps", []):
            for field in ("desc_en", "desc_ar"):
                text = str(app.get(field, ""))
                for brand in RUNTIME_BRANDS:
                    if re.search(rf"\b{brand}\b", text.lower()):
                        offenders.append(
                            f"catalog.json {app['id']}.{field}: {text!r} names {brand!r}")
        self.assertEqual(
            offenders, [],
            "MoOS wrote these descriptions, so they are MoOS speaking:\n  "
            + "\n  ".join(offenders))

    def test_the_store_and_app_drop_speak_the_same_way(self):
        """Two more surfaces the rule always covered and the gate could not see."""
        surfaces = {
            # Arabic and English literals the Store renders, in main.qml and every view file.
            **{f"store/{path.relative_to(STORE).as_posix()}": (path, r'"([^"\\]{4,}?)"')
               for path in store_qml_files()},
            "moos-app-drop": (
                ROOT / "system_files/usr/bin/moos-app-drop",
                r'"([^"\\]{4,}?)"'),
        }
        offenders = []
        for name, (path, pattern) in surfaces.items():
            source = path.read_text(encoding="utf-8")
            # Strip comments: a note to the next engineer explaining WHY a runtime
            # is hidden must be allowed to name it.
            stripped = re.sub(r"(?m)^\s*(#|//).*$", "", source)
            for text in re.findall(pattern, stripped):
                if "/" in text or text.startswith("org.") or text.startswith("com."):
                    continue          # a path or an application id, not prose
                for brand in RUNTIME_BRANDS:
                    if re.search(rf"\b{brand}\b", text.lower()):
                        offenders.append(f"{name}: {text!r} names {brand!r}")
        self.assertEqual(
            offenders, [],
            "these are strings MoOS shows a person:\n  " + "\n  ".join(offenders))

    def test_the_storefront_names_a_file_but_never_the_mechanism(self):
        """Where MoOS sells and installs apps, packaging may only name a FILE.

        RUNTIME_BRANDS lets "flatpak" through everywhere because a person can
        physically hold a `.flatpakref`, and a message about the file in their
        hand has to name it. An audit found that exemption covering sentences it
        was never written for: Mo Store's install sheet read "Flatpaks install
        for your user only", its review line appended "· AppImage", and MoAI
        described installing an app as "in sandboxed Flatpak container". None of
        those is a file; each is the mechanism, which is the one thing the owner
        asked never to see.

        So on these surfaces the packaging word is allowed only inside a file
        name -- `.flatpak`, `.flatpakref`, `.appimage`. Prose may not carry it.
        `appimage` is checked here and not in ENGINE_BRANDS because it is a
        format rather than a vendor: `install.kind === "appimage"` is code MoOS
        must keep, and only the rendered sentence is the offence.

        App Drop is deliberately NOT one of these surfaces, and that is not a
        hole. Its entire job is the file a person just dropped on the desk, so
        "This Flatpak file is not valid" and "this AppImage could not be
        unpacked" are the file in their hand, named -- the exact case the
        exemption exists for. Refusing the word there would leave a person
        holding a file MoOS will not name. The storefront is the opposite: there
        no file is in anyone's hand until MoOS puts it there, so the word can
        only be the mechanism. The older voice gate still holds App Drop to
        RUNTIME_BRANDS, so wine, Bottles and Waydroid stay hidden in both.
        """
        PACKAGING = ("flatpak", "flatpaks", "appimage")
        surfaces = {
            **{f"store/{path.relative_to(STORE).as_posix()}": path for path in store_qml_files()},
            "welcome/main.qml": ROOT / "system_files/usr/share/moos/apps/welcome/main.qml",
            "moai/main.qml": ROOT / "system_files/usr/share/moos/apps/moai/main.qml",
        }
        offenders = []
        for name, path in surfaces.items():
            source = path.read_text(encoding="utf-8")
            stripped = re.sub(r"(?m)^\s*(#|//).*$", "", source)
            for text in re.findall(r'"([^"\\]{4,}?)"', stripped):
                lowered = text.lower()
                if " " not in text:
                    continue          # an id, an enum value or a path -- not prose
                if "/" in text:
                    continue          # a path
                if "`" in text or ("<" in text and ">" in text):
                    # MoAI's system prompt tells the MODEL which command to run.
                    # `moai-do install <flatpak-id>` has to be the real command
                    # or the tool call fails; no person reads this line.
                    continue
                if re.search(r"\.(flatpak|flatpakref|appimage)\b", lowered):
                    continue          # names a file, which is the whole exemption
                for brand in PACKAGING:
                    if re.search(rf"\b{brand}\b", lowered):
                        offenders.append(f"{name}: {text!r} names {brand!r}")
        self.assertEqual(
            offenders, [],
            "MoOS says these to a person, and they name the packaging rather "
            "than a file:\n  " + "\n  ".join(offenders))
    def test_the_android_menu_surfaces_are_hidden_or_renamed(self):
        """The launcher is not the only place a brand can sit.

        Every string gate in this file reads MoOS's own files, and all of them
        were green while the application menu on the station showed a folder
        called "Waydroid" containing a launcher called "Waydroid". Neither came
        from a MoOS file -- both ship inside the waydroid package, and the menu
        folder is the one that matters, because `waydroid.menu` collects every
        `X-WayDroid-App` into it, so it is where EVERY Android app the owner
        installs ends up.

        build.sh hides the launcher and relabels the folder to "Android apps"
        (the platform an app came from, which Mo Store's own category already
        says) with a MoOS icon, and fails the build if the files it edits are
        not where it expects or the edit did not take. This checks that all of
        that is still in build.sh -- deleting any half would silently return the
        brand to the menu.
        """
        build = BUILD.read_text(encoding="utf-8")
        for needle, why in (
            ("/usr/share/applications/Waydroid.desktop",
             "the container's own launcher must be masked"),
            ("/usr/share/desktop-directories/waydroid.directory",
             "the menu folder every Android app lands in must be relabelled"),
            ("s|^Name=.*|Name=Android apps|",
             "the folder must be named for the platform, not the engine"),
            ("Name[ar]=\u062a\u0637\u0628\u064a\u0642\u0627\u062a \u0623\u0646\u062f\u0631\u0648\u064a\u062f",
             "an Arabic session must not fall back to the English label"),
            ("Icon=moos-android-apps-symbolic",
             "the folder must not wear the engine's icon either"),
            ("GATE FAIL: the Android container's own launcher is still in the menu",
             "the build must fail, not warn, if the mask did not take"),
            ("GATE FAIL: the Android app folder still wears the engine's name",
             "the build must fail if the relabel did not take"),
        ):
            # assertIn would print all 5,000 lines of build.sh into the CI
            # log on failure, burying the one sentence that says what broke.
            self.assertTrue(needle in build, f"build.sh no longer has {needle!r}: {why}")
        icon = ROOT / ("system_files/usr/share/icons/MoOSUI2Aurora/moos/actions"
                       "/scalable/moos-android-apps-symbolic.svg")
        self.assertTrue(icon.is_file(),
                        "build.sh points the folder at an icon the image does not ship, "
                        "which would leave the folder blank instead of branded")

    def test_the_app_menu_carries_no_other_desktop_name(self):
        """ONE settings app, and no foreign names, in the owner's menu — on every edition.

        build.sh once hid only `kdesystemsettings.desktop`, the base's DUPLICATE settings
        launcher, and left `systemsettings.desktop` visible: "MoOS Settings" and "System
        Settings" side by side. It was then hidden and a second launcher,
        org.moos.settings.desktop, stood in for it — but the window that opens is
        systemsettings (Wayland app_id "systemsettings"), so the dock grouped it under the
        hidden entry with another icon. Decision D2 (2026-09-24) inverts it:
        systemsettings.desktop IS the one visible entry, named "MoOS Settings" /
        "إعدادات MoOS", with the MoOS icon, and Exec=moos-settings. The contract is not
        weaker: still exactly one, still MoOS-named, still a MoOS icon, and the build still
        FAILS on a second one. Beside it, "Dolphin", "KDE Connect", "KDE Partition Manager"
        and "Info Center" get MoOS's names; the reached-only-through-Settings ones leave.

        The curation moved to build_files/curate_app_menu.sh, one script written for every
        edition; build.sh runs it, and wiring it into build-arm.sh is handed to that file's
        owner (tests/test_foreign_app_menus.py checks the handed-off change against today's
        build-arm.sh). That test executes the script on a fixture and proves each rule of its
        gate bites; this checks the declarations a reviewer reads.
        """
        build = CURATE.read_text(encoding="utf-8")
        self.assertIn("moos_rebrand_entry()", build,
                      "the helper that puts MoOS's name on a kept entry is gone")
        self.assertIn('line.startswith("GenericName=")', build,
                      "the base launcher's secondary name can leak another desktop's "
                      "identity even after Name= was rewritten")
        self.assertIn("bash /ctx/curate_app_menu.sh / || exit 1",
                      BUILD.read_text(encoding="utf-8"),
                      "build.sh no longer runs the one menu curation")
        rebrands = [line for line in build.splitlines() if line.startswith("moos_rebrand_entry ")]
        for entry, english in (
            ("org.kde.dolphin.desktop", '"Files"'),
            ("org.kde.kdeconnect.app.desktop", '"Phone"'),
            ("org.kde.partitionmanager.desktop", '"Disks"'),
            ("systemsettings.desktop", '"MoOS Settings"'),
            ("org.kde.kinfocenter.desktop", '"System Report"'),
            ("nvidia-settings.desktop", '"Graphics Card"'),
        ):
            line = next((l for l in rebrands if f"/{entry}\"" in l), "")
            self.assertTrue(line, f"{entry} is no longer rebranded")
            self.assertIn(english, line,
                          f"{entry} must carry MoOS's English name")
            self.assertIn("moos-", line,
                          f"{entry} must carry a MoOS icon, not the vendor's")
        # THE one settings entry: shown, MoOS's full-colour control-centre icon, Arabic name.
        settings = next(l for l in rebrands if '/systemsettings.desktop"' in l)
        self.assertIn('"إعدادات MoOS"', settings)
        self.assertIn('"moos-control-center"', settings.split(),
                      "the one settings entry wears the MoOS Settings icon")
        self.assertEqual(settings.split()[-1], "show",
                         "systemsettings.desktop is the one visible settings entry (D2)")
        self.assertIn('"Exec": ["Exec=moos-settings"]', build,
                      "the one settings entry must open MoOS inside System Settings")
        # The ones only ever reached THROUGH MoOS Settings leave the menu.
        for entry in ("org.kde.kinfocenter.desktop", "nvidia-settings.desktop"):
            line = next((l for l in rebrands if f"/{entry}\"" in l), "")
            self.assertIn("hide", line.split(),
                          f"{entry} must be hidden: MoOS Settings is the one settings app")
        nvidia_line = next(l for l in rebrands if "/nvidia-settings.desktop" in l)
        self.assertTrue(nvidia_line.rstrip().endswith("hide strip-metadata"),
                        "the hidden NVIDIA launcher must drop translated vendor/X11 "
                        "comments and keywords, not only replace Name=")
        self.assertIn('metadata == "strip-metadata"', build)
        for field in ('line.startswith("Comment=")', 'line.startswith("Comment[")',
                      'line.startswith("Keywords=")', 'line.startswith("Keywords[")'):
            self.assertIn(field, build,
                          f"the metadata scrub no longer covers {field}")
        for entry in ("org.kde.dolphin.desktop", "org.kde.partitionmanager.desktop"):
            line = next((l for l in rebrands if f"/{entry}\"" in l), "")
            self.assertTrue(line.rstrip().endswith("show"),
                            f"{entry} is a tool a person needs; renaming it is the fix, "
                            f"not removing it from the menu")
        self.assertIn("GATE FAIL: the menu must hold exactly one settings entry, ", build,
                      "the build must FAIL on a second settings app, not warn about it")
        self.assertIn('if settings_entries != ["systemsettings.desktop"]:', build,
                      "the gate must demand exactly one visible settings entry, and that it "
                      "is systemsettings.desktop")
        self.assertIn("still wears another desktop's name in the menu", build,
                      "the build must fail if a rebrand did not take")
        self.assertIn("must wear MoOS's name and icon", build,
                      "the build must fail if the one settings entry loses MoOS's name/icon")

    def test_the_runner_does_not_hint_a_terminal_command_at_the_owner(self):
        """"try: waydroid app install …" is the engine's name AND its CLI."""
        source = RUNNER.read_text(encoding="utf-8")
        for brand in ("waydroid", "wine", "flatpak"):
            self.assertNotRegex(
                source, rf'echo\s+"[^"]*\b{brand}\b[^"]*"',
                f"the runner echoes a {brand} command at the owner; a person who "
                f"double-clicked a file is not holding a terminal")


class TheImageAndTheRunnerAgree(unittest.TestCase):
    @staticmethod
    def installed_packages(build: str) -> set[str]:
        """Every package name build.sh puts into an install list.

        Collected from the `+=(...)` accumulators and the dnf5 install lines
        rather than matched loosely against the whole file, so a runtime that is
        only MENTIONED in a comment does not read as installed.
        """
        names: set[str] = set()
        for block in re.findall(r"\+=\(([^)]*)\)", build):
            names.update(re.findall(r"[\w.+-]+", block))
        for block in re.findall(r"dnf5[^\n]*install([^\n]*)", build):
            names.update(re.findall(r"[\w.+-]+", block))
        return names

    def test_every_shipped_runtime_is_actually_installed_by_the_build(self):
        """The defect the registry exists for, stated as a check.

        A runtime declared `carrier: image` is a promise that it is IN the signed
        image. If the build stops installing it, the runner silently falls
        through to offering a download on a machine that used to just work.
        """
        build = BUILD.read_text(encoding="utf-8")
        for engine in DOCUMENT["engines"]:
            for runtime in engine["runtimes"]:
                if runtime.get("carrier") != "image":
                    continue
                probe = runtime.get("probe") or runtime["id"]
                origin = runtime.get("from")
                self.assertIn(
                    origin, ("build", "base", "overlay"),
                    f"{engine['id']}/{probe} must say where it comes from, so this "
                    f"gate knows whether build.sh is supposed to install it")
                if origin == "overlay":
                    # MoOS's own tools: they are in the tree or they are not.
                    self.assertTrue(
                        (ROOT / "system_files/usr/bin" / probe).exists()
                        or (ROOT / "system_files/usr/libexec" / probe).exists(),
                        f"{engine['id']} declares the overlay tool {probe!r}, which "
                        f"system_files does not carry")
                    continue
                if origin == "base":
                    # From ghcr.io/ublue-os/kinoite-main; build.sh does not install
                    # it and this gate cannot see inside the base image. The image
                    # build's own gates are where a missing base tool surfaces.
                    continue
                self.assertIn(
                    probe, self.installed_packages(build),
                    f"{engine['id']} declares the shipped runtime {probe!r}, but "
                    f"build.sh never installs it — the registry would promise a "
                    f"runtime the image does not carry")

    def test_every_mime_routed_to_the_runner_is_claimed_by_an_engine(self):
        """mimeapps sends these to moos-run-foreign; something must know what they are."""
        mimeapps = MIMEAPPS.read_text(encoding="utf-8")
        routed = set(re.findall(r"(?m)^([\w.+-]+/[\w.+-]+)=org\.moos\.runforeign\.desktop",
                                mimeapps))
        self.assertTrue(routed, "nothing is routed to the MoOS runner any more")
        claimed = {mime.lower()
                   for engine in DOCUMENT["engines"]
                   for mime in engine["claims"].get("mime", [])}
        # Office documents go to the runner too and are opened by an application,
        # not by an engine; they are out of scope here and covered elsewhere.
        program_like = {mime for mime in routed
                        if "officedocument" not in mime and "opendocument" not in mime
                        and mime not in ("text/csv",)
                        and not mime.startswith("application/msword")
                        and not mime.startswith("application/vnd.ms-")
                        and not mime.startswith("text/rtf")
                        and not mime.startswith("application/rtf")}
        missing = sorted(mime for mime in program_like if mime.lower() not in claimed)
        self.assertEqual(
            missing, [],
            "mimeapps.list hands these to the runner but no engine claims them, so the "
            "resolver returns nothing and a double-click does nothing:\n  "
            + "\n  ".join(missing))

    def test_the_runner_asks_the_resolver_instead_of_deciding_alone(self):
        """Deciding in two places is how the two places came to disagree."""
        source = RUNNER.read_text(encoding="utf-8")
        self.assertIn("moos-app-engine", source,
                      "the runner must resolve through the shared registry")
        # The old shape: a hardcoded runtime id driving the decision.
        self.assertNotIn('BOTTLES_ID=', source,
                         "the runner still carries a hardcoded runtime constant")
        self.assertIn('engine_field "$decision" preflight_reason', source,
                      "the resolver can block an incompatible file, but the runner hides why")
        self.assertIn('engine_field "$decision" preflight_architecture', source,
                      "the runner cannot gate the real PE32 capability without the parsed header")
        self.assertIn('native_x86_ready', source,
                      "payload presence alone did not prove that PE32 mappings work")
        self.assertIn('wine "$probe" /c exit', source,
                      "the capability probe must execute MoOS's own file, never the download")
        self.assertIn('The file was not launched.', source,
                      "a failed PE32 probe must tell the owner the target did not run")
        self.assertIn('--warningyesno "$1"', source,
                      "pressing Enter on a runner consent dialog must remain No")
        self.assertIn('--wine-run', source)
        self.assertIn('windows-last.log', source,
                      "a detached Windows failure must leave evidence instead of stderr=/dev/null")

    def test_windows_programs_follow_the_moos_display_density(self):
        """A sharp 96-DPI Win32 dialog is still unusable on the 4K desktop."""
        source = RUNNER.read_text(encoding="utf-8")
        self.assertIn("wine_prepare_display", source)
        self.assertIn('Xft.dpi:', source,
                      "the runner no longer reads the density of the active MoOS desktop")
        self.assertIn('if (dpi < 96) dpi = 96', source)
        self.assertIn('if (dpi > 192) dpi = 192', source,
                      "fixed legacy dialogs can grow off-screen without the 200% ceiling")
        self.assertIn("/v LogPixels", source)
        self.assertLess(source.index('wine_prepare_display "$prefix" "$state_dir"'),
                        source.index('wine "$target" >"$log"'),
                        "the density is applied after the program has already started")

    def test_windows_density_is_clamped_and_not_rewritten_every_launch(self):
        source = RUNNER.read_text(encoding="utf-8")
        start = source.index("wine_display_dpi() {")
        functions = source[start:source.index("\n# A yes/no", start)]
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            bindir = root / "bin"
            prefix = root / "prefix"
            state = root / "state"
            bindir.mkdir()
            prefix.mkdir()
            state.mkdir()
            (bindir / "xrdb").write_text(
                '#!/bin/sh\nprintf "Xft.dpi:\\t%s\\n" "$XFT_DPI"\n', encoding="utf-8")
            (bindir / "wine").write_text(
                '#!/bin/sh\nprintf "%s\\n" "$*" >>"$WINE_CALLS"\n'
                'touch "$WINEPREFIX/user.reg"\n', encoding="utf-8")
            for command in (bindir / "xrdb", bindir / "wine"):
                command.chmod(0o755)
            harness = root / "dpi.sh"
            harness.write_text(
                "#!/bin/bash\nset -uo pipefail\n" + functions
                + f'\nwine_prepare_display "{prefix}" "{state}"\n', encoding="utf-8")
            harness.chmod(0o755)
            calls = root / "calls"
            env = {**os.environ, "PATH": f"{bindir}:/usr/bin:/bin",
                   "WINE_CALLS": str(calls), "XFT_DPI": "254"}

            subprocess.run([str(harness)], env=env, check=True)
            subprocess.run([str(harness)], env=env, check=True)
            self.assertEqual((state / "windows-dpi").read_text().strip(), "192")
            self.assertEqual(len(calls.read_text().splitlines()), 1,
                             "unchanged density rewrote the prefix on every launch")

            env["XFT_DPI"] = "72"
            subprocess.run([str(harness)], env=env, check=True)
            self.assertEqual((state / "windows-dpi").read_text().strip(), "96")
            self.assertEqual(len(calls.read_text().splitlines()), 2)
            self.assertTrue(calls.read_text().splitlines()[0].endswith("/d 192 /f"))
            self.assertTrue(calls.read_text().splitlines()[1].endswith("/d 96 /f"))

    def test_opening_a_windows_program_emits_one_status_popup(self):
        source = RUNNER.read_text(encoding="utf-8")
        self.assertEqual(source.count('notify "يشغّل $ar | opening $en"'), 2,
                         "there must be one popup in each Windows runtime route")


@unittest.skipIf(not os.access("/usr/bin/python3", os.X_OK), "no python3")
class TheResolverAnswers(unittest.TestCase):
    """Run the real resolver, because a registry nothing reads is a document."""

    def resolve(self, name: str):
        with tempfile.TemporaryDirectory() as raw:
            target = Path(raw) / name
            target.touch()
            result = subprocess.run(
                ["python3", str(RESOLVER), "resolve", str(target)],
                capture_output=True, text=True, timeout=60,
                env={**os.environ, "MOOS_APP_ENGINES": str(REGISTRY),
                     "PATH": "/usr/bin:/bin"})
        return result.returncode, json.loads(result.stdout or "{}")

    def test_each_claimed_extension_resolves_to_its_own_engine(self):
        for engine in DOCUMENT["engines"]:
            for extension in engine["claims"].get("extensions", []):
                code, answer = self.resolve(f"sample.{extension}")
                self.assertEqual(code, 0, f".{extension} did not resolve")
                self.assertEqual(answer.get("engine"), engine["id"],
                                 f".{extension} resolved to the wrong engine")
                self.assertEqual(set(answer.get("name", {})), {"ar", "en"})

    def test_linux_file_routes_report_the_running_apps_permissions(self):
        """An isolated extractor does not sandbox its generated desktop entry.

        Flatpak being installed also cannot make an AppImage ready. Exercise the
        real selection with both tools present and each missing in turn.
        """
        loader = importlib.machinery.SourceFileLoader("linux_file_engine", str(RESOLVER))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        resolver = importlib.util.module_from_spec(spec)
        loader.exec_module(resolver)
        linux = next(e for e in DOCUMENT["engines"] if e["id"] == "linux")
        for available in ({"flatpak", "moos-app-drop"}, {"flatpak"},
                          {"moos-app-drop"}, set()):
            for extension, expected, sandboxed in (
                    ("AppImage", "moos-app-drop", False),
                    ("flatpakref", "flatpak", True)):
                with self.subTest(available=available, extension=extension), \
                     mock.patch.object(resolver.shutil, "which",
                                       side_effect=lambda name: "/bin/" + name
                                       if name in available else None), \
                     mock.patch.object(resolver.subprocess, "run") as execute:
                    result = resolver.describe(linux, "ملف." + extension)
                self.assertEqual([r["id"] for r in result["runtimes"]], [expected])
                self.assertEqual(result["ready"], expected in available)
                self.assertEqual(result["runtimes"][0]["sandboxed"], sandboxed)
                self.assertFalse(result["needs_setup"])
                if expected in available:
                    self.assertEqual(result["chosen"]["id"], expected)
                    self.assertEqual(result["chosen"]["sandboxed"], sandboxed)
                else:
                    self.assertIsNone(result["chosen"])
                execute.assert_not_called()

        with mock.patch.object(resolver.shutil, "which", return_value="/bin/present"):
            inventory = resolver.describe(linux)
        self.assertEqual({r["id"]: r["sandboxed"] for r in inventory["runtimes"]},
                         {"flatpak": True, "moos-app-drop": False})

    def test_a_file_no_engine_claims_says_so_instead_of_guessing(self):
        code, answer = self.resolve("notes.txt")
        self.assertEqual(code, 3)
        self.assertIsNone(answer.get("engine"))

    def test_the_answer_distinguishes_ready_from_needs_setup(self):
        """Three states, because 'installed' and 'can take a file' differ."""
        code, answer = self.resolve("program.exe")
        self.assertEqual(code, 0)
        for field in ("ready", "needs_setup", "runtimes", "chosen"):
            self.assertIn(field, answer)
        self.assertIsInstance(answer["ready"], bool)
        if answer["ready"]:
            self.assertIsNotNone(answer["chosen"])
            self.assertFalse(answer["needs_setup"],
                             "an engine cannot be both ready and awaiting setup")


if __name__ == "__main__":
    unittest.main(verbosity=2)
