#!/usr/bin/env python3
"""The motion system must match the machine — proven against fake hardware.

/etc/xdg/kwinrc ships one profile for every MoOS install: blur 15, magic lamp,
the full set. That is right on the maintainer's RTX 2080 SUPER and wrong on a
cloud VPS drawing in software, where each blur pass is CPU work per frame.
moos-visual-tier reads the hardware and picks the profile.

These tests build fake /sys, /proc and /dev trees and run the REAL probe against
them, so the thing under test is the classification a user actually gets — not a
string in a file. The contract they hold:

  * a machine with no render node is `essential`, whatever else it has
  * blur is never written above 15 (higher has shipped unreadable surfaces)
  * AnimationDurationFactor is never written as 0 (Kirigami's longDuration
    floors at 1, so 0 is not "off", it is "an animation with a wrong duration")
  * applying twice changes nothing the second time
  * a setting the user changed afterwards is never taken back
"""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import re
import unittest
from unittest import mock


ROOT = Path(os.environ.get("MOOS_TEST_ROOT", Path(__file__).resolve().parents[1])).resolve()
TIER = ROOT / "system_files/usr/bin/moos-visual-tier"


def load_module(fake_root: Path):
    """Import the shipped script with MOOS_TIER_ROOT pointed at a fake tree."""
    os.environ["MOOS_TIER_ROOT"] = str(fake_root)
    spec = importlib.util.spec_from_loader(
        "moos_visual_tier",
        importlib.machinery.SourceFileLoader("moos_visual_tier", str(TIER)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


import importlib.machinery  # noqa: E402  (used by load_module above)


class FakeMachine:
    """Builds the handful of files the probe is allowed to read."""

    def __init__(self, root: Path):
        self.root = root

    def write(self, rel: str, text: str) -> None:
        path = self.root / rel.lstrip("/")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def gpu(self, card: str, driver: str, *, vram_bytes: int | None = None) -> "FakeMachine":
        device = self.root / f"sys/class/drm/{card}/device"
        device.mkdir(parents=True, exist_ok=True)
        driver_dir = self.root / f"sys/bus/pci/drivers/{driver}"
        driver_dir.mkdir(parents=True, exist_ok=True)
        link = device / "driver"
        if not link.exists():
            os.symlink(driver_dir, link)
        if vram_bytes is not None:
            (device / "mem_info_vram_total").write_text(str(vram_bytes), encoding="utf-8")
        return self

    def render_node(self, name: str = "renderD128") -> "FakeMachine":
        self.write(f"dev/dri/{name}", "")
        return self

    def cpu(self, cores: int) -> "FakeMachine":
        self.write("proc/cpuinfo",
                   "".join(f"processor\t: {i}\nmodel name\t: Fake CPU\n\n"
                           for i in range(cores)))
        return self

    def memory(self, gib: float) -> "FakeMachine":
        self.write("proc/meminfo", f"MemTotal:       {int(gib * 1024 * 1024)} kB\n")
        return self

    def battery(self) -> "FakeMachine":
        self.write("sys/class/power_supply/BAT0/type", "Battery\n")
        return self

    def display(self, width: int, height: int) -> "FakeMachine":
        self.write("sys/class/drm/card0-HDMI-A-1/modes", f"{width}x{height}\n")
        return self


class Classification(unittest.TestCase):
    def tier_of(self, build) -> tuple[str, dict]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build(FakeMachine(root))
            module = load_module(root)
            facts = module.probe()
            tier, _ = module.classify(facts)
            return tier, facts

    def test_the_maintainers_desktop_is_flagship(self) -> None:
        """RTX 2080 SUPER, 16 cores, 16 GB reporting 15.4 GiB, 4K."""
        tier, facts = self.tier_of(lambda m: m
                                   .gpu("card1", "nvidia").render_node()
                                   .cpu(16).memory(15.4).display(3840, 2160))
        self.assertEqual(facts["gpu_class"], "discrete")
        self.assertEqual(tier, "flagship",
                         "a 16 GB machine reports 15.4 GiB — a literal 16 floor "
                         "excluded the maintainer's own desktop")

    def test_a_vps_with_no_render_node_is_essential(self) -> None:
        """moos-cloud: plenty of cores, no GPU. Blur would be CPU work."""
        tier, facts = self.tier_of(lambda m: m.cpu(16).memory(32))
        self.assertEqual(facts["gpu_class"], "software")
        self.assertEqual(facts["render_nodes"], 0)
        self.assertEqual(tier, "essential",
                         "cores and RAM must never buy motion a software "
                         "renderer has to pay for per frame")

    def test_the_real_moos_cloud_vps_is_essential(self) -> None:
        """The cloud box as it ACTUALLY is, which is not what the test above modelled.

        `test_a_vps_with_no_render_node_is_essential` builds a VPS with no
        render node and passes. The real MoOS Cloud server has one, because
        moos-cloud-desktop loads vgem on purpose so KWin's virtual backend will
        offer OpenGL. Read off the live machine:

            /sys/class/drm/card0 -> bochs-drm      (QEMU emulated VGA, no 3D)
            /sys/class/drm/card1 -> faux_driver    (vgem, renders nothing)
            /dev/dri/renderD128                    (published by vgem)
            glxinfo: llvmpipe (LLVM 22.1.8, 256 bits)

        Neither name was matched — `bochs` is not `bochs-drm`, and faux_driver
        was absent — so both counted as real GPUs and the probe answered
        "integrated graphics with 8 cores and 15.6 GiB" -> balanced -> blur on
        at strength 9, in software, for three concurrent Plasma sessions.

        The green gate above is why that survived: it asserted the right answer
        about the wrong machine.
        """
        tier, facts = self.tier_of(lambda m: m
                                   .gpu("card0", "bochs-drm")
                                   .gpu("card1", "faux_driver").render_node()
                                   .cpu(8).memory(15.6).display(1920, 1080))
        self.assertEqual(facts["gpu_class"], "virtual",
                         "a render node published by vgem is not a GPU")
        self.assertEqual(tier, "essential",
                         "llvmpipe must not be asked to pay for blur")

    def test_a_drm_suffixed_driver_is_matched_like_its_bare_name(self) -> None:
        """The suffix is the whole bug: `bochs-drm` must resolve to `bochs`."""
        module = load_module(Path(tempfile.gettempdir()))
        for raw, bare in (("bochs-drm", "bochs"), ("bochs", "bochs"),
                          ("nvidia", "nvidia"), ("virtio_gpu", "virtio_gpu")):
            with self.subTest(driver=raw):
                self.assertEqual(module._driver_key(raw), bare)

    def test_oracle_arm_drm_transport_stays_essential_after_cpu_expansion(self) -> None:
        """Oracle A1 exposes virtio-pci through the DRM card's driver link.

        Live on 2026-09-05: card0/device/driver -> pci/drivers/virtio-pci
        (PCI 1AF4:1050), card1 -> faux_driver, two render nodes, and KWin
        VirtualBackend using llvmpipe. Two cores masked the missed driver;
        four or more cores must not enable software-rendered blur.
        """
        for cores in (2, 4, 8):
            with self.subTest(cores=cores):
                tier, facts = self.tier_of(lambda m: m
                                           .gpu("card0", "virtio-pci")
                                           .gpu("card1", "faux_driver")
                                           .render_node("renderD128")
                                           .render_node("renderD129")
                                           .cpu(cores).memory(11.6)
                                           .display(1920, 1080))
                self.assertEqual(facts["gpu_class"], "virtual")
                self.assertEqual(tier, "essential")

    def test_a_real_gpu_beside_virtio_pci_keeps_its_tier(self) -> None:
        for driver, expected in (("nvidia", "flagship"), ("i915", "balanced")):
            with self.subTest(driver=driver):
                tier, _ = self.tier_of(lambda m: m
                                       .gpu("card0", "virtio-pci")
                                       .gpu("card1", driver).render_node()
                                       .cpu(16).memory(15.4))
                self.assertEqual(tier, expected)

    def test_a_real_gpu_beside_vgem_is_still_a_real_gpu(self) -> None:
        """vgem is loadable anywhere; it must never demote real hardware."""
        tier, facts = self.tier_of(lambda m: m
                                   .gpu("card1", "nvidia")
                                   .gpu("card2", "faux_driver").render_node()
                                   .cpu(16).memory(15.4).display(3840, 2160))
        self.assertEqual(facts["gpu_class"], "discrete")
        self.assertEqual(tier, "flagship")

    def test_a_virtual_adapter_without_acceleration_is_essential(self) -> None:
        tier, facts = self.tier_of(lambda m: m
                                   .gpu("card0", "virtio_gpu").cpu(8).memory(16))
        self.assertEqual(facts["gpu_class"], "software")
        self.assertEqual(tier, "essential")

    def test_a_virtual_adapter_WITH_a_render_node_is_not_condemned(self) -> None:
        """virgl/venus give a real context; the render node is what decides."""
        tier, facts = self.tier_of(lambda m: m
                                   .gpu("card0", "virtio_gpu").render_node()
                                   .cpu(8).memory(16))
        self.assertEqual(facts["gpu_class"], "virtual")
        self.assertEqual(tier, "essential",
                         "a virtual adapter still gets the cheap profile, but "
                         "the reason must be the adapter, not a missing node")

    def test_an_integrated_laptop_is_balanced(self) -> None:
        tier, facts = self.tier_of(lambda m: m
                                   .gpu("card0", "i915").render_node()
                                   .cpu(8).memory(16).battery())
        self.assertEqual(facts["gpu_class"], "integrated")
        self.assertTrue(facts["battery"])
        self.assertEqual(tier, "balanced")

    def test_a_small_machine_is_essential_even_with_a_gpu(self) -> None:
        for cores, memory in ((2, 16), (8, 4)):
            with self.subTest(cores=cores, memory=memory):
                tier, _ = self.tier_of(lambda m, c=cores, g=memory: m
                                       .gpu("card0", "amdgpu", vram_bytes=8 * 1024 ** 3)
                                       .render_node().cpu(c).memory(g))
                self.assertEqual(tier, "essential")

    def test_a_big_amd_card_counts_as_discrete_by_its_vram(self) -> None:
        tier, facts = self.tier_of(lambda m: m
                                   .gpu("card0", "amdgpu", vram_bytes=8 * 1024 ** 3)
                                   .render_node().cpu(16).memory(32))
        self.assertEqual(facts["gpu_class"], "discrete")
        self.assertEqual(tier, "flagship")

    def test_an_amd_apu_with_a_small_carveout_is_integrated(self) -> None:
        tier, facts = self.tier_of(lambda m: m
                                   .gpu("card0", "amdgpu", vram_bytes=512 * 1024 ** 2)
                                   .render_node().cpu(8).memory(16))
        self.assertEqual(facts["gpu_class"], "integrated",
                         "an APU's small VRAM carve-out is not a discrete card")
        self.assertEqual(tier, "balanced")

    def test_a_connector_directory_is_never_read_as_a_device(self) -> None:
        """card0-DP-1 is a connector; treating it as a card invents a GPU."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            m = FakeMachine(root)
            m.write("sys/class/drm/card0-DP-1/modes", "3840x2160\n")
            m.cpu(16).memory(32)
            module = load_module(root)
            facts = module.probe()
            self.assertEqual(facts["gpu_drivers"], [],
                             "a connector must not contribute a driver")
            self.assertEqual(facts["gpu_class"], "software")

    def test_classification_is_deterministic(self) -> None:
        build = (lambda m: m.gpu("card1", "nvidia").render_node()
                 .cpu(16).memory(32).display(3840, 2160))
        self.assertEqual(self.tier_of(build)[0], self.tier_of(build)[0])


class Profiles(unittest.TestCase):
    def setUp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.module = load_module(Path(tmp))

    def test_no_profile_exceeds_the_blur_ceiling(self) -> None:
        for tier, profile in self.module.PROFILES.items():
            blur = profile.get("kwinrc", {}).get("Effect-blur/BlurStrength")
            if blur is not None:
                with self.subTest(tier=tier):
                    self.assertLessEqual(
                        int(blur), self.module.BLUR_CEILING,
                        "blur above 15 has shipped unreadable surfaces")

    def test_essential_turns_blur_off_rather_than_turning_it_down(self) -> None:
        essential = self.module.PROFILES["essential"]["kwinrc"]
        self.assertEqual(essential["Plugins/blurEnabled"], "false")
        self.assertNotIn("Effect-blur/BlurStrength", essential,
                         "a disabled effect must not also carry a strength — "
                         "that reads as 'blur, but weak' to the next reader")

    def test_no_tier_writes_a_zero_animation_factor(self) -> None:
        for tier, profile in self.module.PROFILES.items():
            factor = float(profile["kdeglobals"]["KDE/AnimationDurationFactor"])
            with self.subTest(tier=tier):
                self.assertGreater(
                    factor, 0.0,
                    "Kirigami's longDuration floors at 1, so 0 is not 'off' — "
                    "it is an animation running with a nonsense duration. Off "
                    "is the user's own setting.")
                self.assertLessEqual(factor, 1.0)

    def test_every_tier_is_covered_and_the_minimize_slot_holds_one(self) -> None:
        self.assertEqual(set(self.module.PROFILES), set(self.module.TIERS))
        for tier, profile in self.module.PROFILES.items():
            kwin = profile["kwinrc"]
            with self.subTest(tier=tier):
                # KWin's minimize slot is exclusive: magiclamp vs squash.
                self.assertNotEqual(
                    (kwin["Plugins/magiclampEnabled"], kwin["Plugins/squashEnabled"]),
                    ("true", "true"),
                    "magiclamp and squash share KWin's exclusive minimize slot")

    def test_richer_hardware_never_gets_less_motion(self) -> None:
        order = {t: i for i, t in enumerate(self.module.TIERS)}
        factors = {t: float(p["kdeglobals"]["KDE/AnimationDurationFactor"])
                   for t, p in self.module.PROFILES.items()}
        ranked = sorted(self.module.TIERS, key=lambda t: order[t])
        for lower, higher in zip(ranked, ranked[1:]):
            self.assertLessEqual(factors[lower], factors[higher],
                                 f"{higher} must not animate less than {lower}")


class ApplyIsHonest(unittest.TestCase):
    """apply() must be idempotent and must yield to the user."""

    def run_apply(self, tier: str, state: dict | None, live: dict) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            os.environ["MOOS_TIER_STATE_HOME"] = str(root / "state")
            os.environ["MOOS_TIER_CONFIG_HOME"] = str(root / "config")
            module = load_module(root)
            if state is not None:
                path = module.state_path()
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(state), encoding="utf-8")
            wrote: dict[str, str] = {}
            module._kreadconfig = lambda f, g, k: live.get(f"{f}/{g}/{k}", "")
            def fake_write(f, g, k, v):
                wrote[f"{f}/{g}/{k}"] = v
                return True
            module._kwriteconfig = fake_write
            module._reconfigure_kwin = lambda: None
            result = module.apply(tier)
            result["_wrote"] = wrote
            return result

    def run_apply_motion(self, tier: str, state: dict | None, live_motion: str) -> dict:
        """apply() with the motion helpers stubbed, so the real desktop is never driven."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            os.environ["MOOS_TIER_STATE_HOME"] = str(root / "state")
            os.environ["MOOS_TIER_CONFIG_HOME"] = str(root / "config")
            module = load_module(root)
            if state is not None:
                path = module.state_path()
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(state), encoding="utf-8")
            asked: list[str] = []
            module._kreadconfig = lambda f, g, k: ""
            module._kwriteconfig = lambda f, g, k, v: True
            module._reconfigure_kwin = lambda: None
            module._current_motion = lambda: live_motion
            def fake_apply_motion(policy: str) -> bool:
                asked.append(policy)
                return True
            module._apply_motion = fake_apply_motion
            result = module.apply(tier)
            result["_asked"] = asked
            return result

    def test_the_tier_actually_sets_the_motion_it_declares(self) -> None:
        """The profile has always DECLARED motion; nothing ever applied it.

        Measured on the MoOS Cloud server: tier `essential` (profile "still")
        with all three desktops running `gentle` — a moving wallpaper drawn in
        software, on the machine whose whole purpose is to be streamed. The
        capture is damage-driven, so an animated background is the one thing
        guaranteed to stop the encoder ever being idle.
        """
        result = self.run_apply_motion("essential", None, "gentle")
        self.assertEqual(result["_asked"], ["still"],
                         "an essential machine must be asked for still motion")
        self.assertEqual(result["motion_written"], "still")

    def test_motion_already_correct_is_not_rewritten(self) -> None:
        result = self.run_apply_motion("essential", None, "still")
        self.assertEqual(result["_asked"], [], "nothing to do must do nothing")

    def test_a_motion_the_user_chose_is_left_alone(self) -> None:
        """Same ownership rule as every other key: theirs wins, permanently."""
        state = {"tier": "essential", "written": {}, "motion_written": "still"}
        result = self.run_apply_motion("essential", state, "alive")
        self.assertEqual(result["_asked"], [],
                         "a motion policy the user changed must never be taken back")
        self.assertIn("motion", result["skipped"])
        self.assertEqual(result["motion_written"], "still")

    def test_a_fresh_machine_gets_the_whole_profile(self) -> None:
        result = self.run_apply("flagship", None, {})
        self.assertGreater(result["changed"], 0)
        self.assertEqual(result["_wrote"]["kwinrc/Effect-blur/BlurStrength"], "15")

    def test_reapplying_the_same_tier_writes_nothing(self) -> None:
        first = self.run_apply("flagship", None, {})
        live = {key.replace("kwinrc/", "kwinrc/").replace("kdeglobals/", "kdeglobals/"): value
                for key, value in first["_wrote"].items()}
        second = self.run_apply(
            "flagship",
            {"tier": "flagship", "written": first["written"]},
            live)
        self.assertEqual(second["changed"], 0,
                         "a settled machine must not be rewritten every login")

    def test_a_setting_the_user_changed_is_left_alone(self) -> None:
        first = self.run_apply("flagship", None, {})
        live = dict(first["_wrote"])
        live["kwinrc/Effect-blur/BlurStrength"] = "4"   # the user turned blur down
        second = self.run_apply(
            "flagship",
            {"tier": "flagship", "written": first["written"]},
            live)
        self.assertIn("kwinrc/Effect-blur/BlurStrength", second["skipped"],
                      "a key the user changed after we wrote it is theirs")
        self.assertNotIn("kwinrc/Effect-blur/BlurStrength", second["_wrote"])

    def test_apply_refuses_a_profile_that_breaks_the_blur_ceiling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            os.environ["MOOS_TIER_STATE_HOME"] = str(root / "state")
            os.environ["MOOS_TIER_CONFIG_HOME"] = str(root / "config")
            module = load_module(root)
            module.PROFILES["flagship"]["kwinrc"]["Effect-blur/BlurStrength"] = "40"
            module._kreadconfig = lambda f, g, k: ""
            module._kwriteconfig = lambda f, g, k, v: True
            module._reconfigure_kwin = lambda: None
            with self.assertRaises(SystemExit):
                module.apply("flagship")


class Override(unittest.TestCase):
    def test_a_pinned_tier_beats_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            FakeMachine(root).cpu(16).memory(32)          # would detect essential
            os.environ["MOOS_TIER_CONFIG_HOME"] = str(root / "config")
            os.environ["MOOS_TIER_STATE_HOME"] = str(root / "state")
            module = load_module(root)
            module.override_path().parent.mkdir(parents=True, exist_ok=True)
            module.override_path().write_text("flagship\n", encoding="utf-8")
            decision = module.resolve()
            self.assertEqual(decision["tier"], "flagship")
            self.assertEqual(decision["detected"], "essential")
            self.assertTrue(decision["pinned"],
                            "the user's pin must be visible in the report, not silent")

    def test_a_nonsense_override_falls_back_to_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            FakeMachine(root).cpu(16).memory(32)
            os.environ["MOOS_TIER_CONFIG_HOME"] = str(root / "config")
            os.environ["MOOS_TIER_STATE_HOME"] = str(root / "state")
            module = load_module(root)
            module.override_path().parent.mkdir(parents=True, exist_ok=True)
            module.override_path().write_text("ultra\n", encoding="utf-8")
            decision = module.resolve()
            self.assertEqual(decision["tier"], "essential")
            self.assertFalse(decision["pinned"])


class MotionReachesTheSession(unittest.TestCase):
    """Two bugs measured live on 2026-09-06, both invisible to file-level gates."""

    def setUp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.module = load_module(Path(tmp))
        self.source = TIER.read_text(encoding="utf-8")

    def test_every_config_write_notifies_the_running_session(self) -> None:
        """kwriteconfig6 without --notify edits a file and tells nobody.

        KConfig's change signal is never emitted, so KWin and Plasma keep the
        values they read at session start and the whole tier profile lands only
        at the NEXT login. Measured: kdeglobals said AnimationDurationFactor=0.4
        and kwinrc said scale/squash/slide/dimscreen were enabled, while KWin's
        loadedEffects held not one animation effect. Same trap as the keyboard
        migration, which KWin 6 watches through KConfigWatcher.
        """
        writer = self.source.split("def _kwriteconfig(", 1)[1].split("\ndef ", 1)[0]
        code = "\n".join(l for l in writer.splitlines()
                          if not l.lstrip().startswith("#"))
        code = code.split('"""', 2)[-1]
        self.assertIn('"--notify"', code,
                      "kwriteconfig6 must notify, or the profile only applies "
                      "at the next login and every file-level gate stays green")

    def test_a_written_key_sends_its_notification_through_a_flushing_sender(self) -> None:
        """kwriteconfig6 --notify can exit before its signal leaves.

        Under CPU load 3 of 300 of its ConfigChanged signals never reached a private
        bus, while busctl delivered 300 of 300 of the byte-identical a{saay} signal
        (kf6-kconfig 6.32, 2026-11-30). A successful write sends it again; a failed
        write sends nothing; a failed send never turns a written key into a skipped
        one; and a fake root (every test here) never reaches a real bus.
        """
        calls = []

        def answer(code=0, raises=None):
            def run(argv, **_kwargs):
                calls.append(list(argv))
                if raises and argv[0] == "busctl":
                    raise raises
                return subprocess.CompletedProcess(argv, code if argv[0] == "kwriteconfig6" else 0)
            return run

        key = b"AnimationDurationFactor"
        emit = ["busctl", "--user", "emit", "/kdeglobals", "org.kde.kconfig.notify",
                "ConfigChanged", "a{saay}", "1", "KDE", "1", str(len(key)),
                *(str(byte) for byte in key)]
        write = ["kwriteconfig6", "--notify", "--file", "kdeglobals", "--group", "KDE",
                 "--key", "AnimationDurationFactor", "0.5"]
        session = {k: v for k, v in os.environ.items() if k != "MOOS_TIER_ROOT"}
        cases = (("session", session, answer(), True, [write, emit]),
                 ("failed write", session, answer(code=1), False, [write]),
                 ("no session bus", session, answer(raises=OSError("no bus")), True, [write, emit]),
                 ("fake root", {**session, "MOOS_TIER_ROOT": "/nonexistent"}, answer(), True, [write]))
        for label, environ, runner, result, expected in cases:
            with self.subTest(label), mock.patch.dict(os.environ, environ, clear=True), \
                    mock.patch.object(self.module.subprocess, "run", runner):
                calls.clear()
                self.assertIs(self.module._kwriteconfig("kdeglobals", "KDE",
                                                        "AnimationDurationFactor", "0.5"), result)
                self.assertEqual(calls, expected)

    def test_essential_keeps_the_cheap_motion_and_still_refuses_blur(self) -> None:
        """"Essential" must mean "nothing per-frame", not "nothing at all".

        The tier used to disable every effect including the scripted ones, so a
        weak machine lost the entire MoOS motion identity for no measurable
        saving: idle kwin_wayland on the live A1 sits at ~1% of one core with
        these on, because the real cost there is Remote's screen capture.
        """
        kwin = self.module.PROFILES["essential"]["kwinrc"]
        for cheap in ("Plugins/scaleEnabled", "Plugins/squashEnabled",
                      "Plugins/slideEnabled", "Plugins/dimscreenEnabled"):
            self.assertEqual(kwin[cheap], "true",
                             f"{cheap} is a scripted, single-window animation; "
                             f"disabling it costs identity and saves nothing")
        self.assertEqual(kwin["Plugins/blurEnabled"], "false",
                         "blur is the per-frame full-screen pass a software "
                         "renderer must never be asked to pay for")
        self.assertEqual(kwin["Plugins/magiclampEnabled"], "false",
                         "the showy minimise stays for real GPUs; squash owns "
                         "the exclusive minimise slot here")

    def test_essential_never_exceeds_balanced(self) -> None:
        """Cheaper hardware may match richer hardware, never out-animate it."""
        essential = self.module.PROFILES["essential"]["kwinrc"]
        balanced = self.module.PROFILES["balanced"]["kwinrc"]
        for key, value in essential.items():
            if value == "true":
                self.assertEqual(
                    balanced.get(key), "true",
                    f"essential enables {key} while balanced does not")


class Budget(unittest.TestCase):
    """The capability block extends the SAME probe past the compositor.

    moos-visual-tier is the one place that answers "what is this machine"; the
    tier is only the motion slice. `budget()` derives file-indexing, update
    fan-out, the Mo AI default route and the Remote software-encode ceiling from
    the same facts, so a consumer reads one answer instead of re-deriving "weak
    or streamed box" with its own thresholds. It is advisory — this tool never
    writes baloofilerc, moai config or the Remote encoder.
    """

    def budget_of(self, build) -> tuple[str, dict, dict]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build(FakeMachine(root))
            module = load_module(root)
            facts = module.probe()
            tier, _ = module.classify(facts)
            return tier, facts, module.budget(facts, tier)

    def test_the_maintainers_desktop_gets_the_full_budget(self) -> None:
        tier, _, b = self.budget_of(lambda m: m
                                    .gpu("card1", "nvidia").render_node()
                                    .cpu(16).memory(15.4).display(3840, 2160))
        self.assertEqual(tier, "flagship")
        # ai_default is "cloud" even here, and deliberately so. It used to be
        # "local" on a machine this size, from sound reasoning about RAM and
        # GPU -- but stage C2b retired the local engine outright, so that value
        # advertised a route the OS no longer has. moai-config has no local mode
        # and tests/test_moai_cloud_only.py asserts "the one door to a local
        # engine is closed". Nothing consumed the key, which is the only reason
        # it never surfaced as a bug. If a local engine ever returns it arrives
        # with its own policy and its own gates.
        self.assertEqual(b, {
            "file_indexing": "content",
            "update_concurrency": 4,
            "ai_default": "cloud",
            "remote_encode": "1920x1080@60",
        })

    def test_oracle_a1_gets_the_minimal_budget(self) -> None:
        """virtual GPU, 2 cores, 11.6 GiB — the live moos-arm-oracle shape."""
        tier, _, b = self.budget_of(lambda m: m
                                    .gpu("card0", "virtio-pci")
                                    .gpu("card1", "faux_driver").render_node()
                                    .cpu(2).memory(11.6).display(1920, 1080))
        self.assertEqual(tier, "essential")
        self.assertEqual(b["file_indexing"], "filenames")
        self.assertEqual(b["update_concurrency"], 1)
        self.assertEqual(b["ai_default"], "cloud")
        self.assertEqual(b["remote_encode"], "1280x720@30")

    def test_a_streamed_box_never_defaults_mo_ai_to_a_local_model(self) -> None:
        """No GPU render node -> no local model default, whatever the cores/RAM."""
        _, _, b = self.budget_of(lambda m: m.cpu(32).memory(64))
        self.assertEqual(b["ai_default"], "cloud",
                         "a local model on llvmpipe is exactly the trap the "
                         "tier table already refuses for blur")
        self.assertEqual(b["remote_encode"], "1280x720@30")

    def test_indexing_is_never_turned_off_entirely(self) -> None:
        """No machine loses file search; the weak ones stop extracting CONTENT.

        Measured on the live Oracle A1 (2026-09-06): baloo idle at 0.0% CPU,
        12,323 files indexed, 70 MB index. The filename index is cheap and it is
        what powers the launcher's file results and the Places page's "file
        search covers your home folder" promise. An earlier revision of this
        table answered "off" for a 2-core streamed box, which would have deleted
        a shipped feature from exactly the machines that are used remotely.
        `only basic indexing` in /etc/xdg/baloofilerc is the real knob, and it
        has two states, so this budget has two values.
        """
        shapes = (
            ("2-core streamed A1", lambda m: m.gpu("card0", "virtio-pci")
             .gpu("card1", "faux_driver").render_node().cpu(2).memory(11.6)),
            ("small real laptop", lambda m: m.gpu("card0", "i915")
             .render_node().cpu(2).memory(4)),
            ("no render node at all", lambda m: m.cpu(32).memory(64)),
        )
        for label, build in shapes:
            with self.subTest(machine=label):
                tier, _, b = self.budget_of(build)
                self.assertEqual(tier, "essential")
                self.assertEqual(b["file_indexing"], "filenames")
        # Read the CODE of budget(), not its prose: the docstring and comments
        # discuss "off" precisely because it must never be a returned value.
        body = (ROOT / "system_files/usr/bin/moos-visual-tier").read_text(
            encoding="utf-8").split("def budget(", 1)[1].split("\ndef ", 1)[0]
        body = body.split('"""', 2)[-1]
        code_only = "\n".join(
            line.split("#", 1)[0] for line in body.splitlines())
        self.assertNotIn(
            '"off"', code_only,
            "the budget must not reintroduce an indexing-off state")

    def test_the_budget_is_a_pure_function_of_facts_and_tier(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            FakeMachine(root).gpu("card1", "nvidia").render_node().cpu(12).memory(16)
            module = load_module(root)
            facts = module.probe()
            first = module.budget(facts, "balanced")
            second = module.budget(dict(facts), "balanced")
            self.assertEqual(first, second)
            # A different tier on the same facts may legitimately differ.
            self.assertNotEqual(module.budget(facts, "essential")["remote_encode"],
                                module.budget(facts, "flagship")["remote_encode"])

    def test_resolve_and_apply_carry_the_budget(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            FakeMachine(root).gpu("card1", "nvidia").render_node().cpu(16).memory(15.4)
            os.environ["MOOS_TIER_CONFIG_HOME"] = str(root / "config")
            os.environ["MOOS_TIER_STATE_HOME"] = str(root / "state")
            module = load_module(root)
            decision = module.resolve()
            self.assertIn("budget", decision)
            applied = module.apply(decision["tier"], dry_run=True,
                                   machine_budget=decision["budget"])
            self.assertEqual(applied["budget"], decision["budget"])



class BudgetHasReaders(unittest.TestCase):
    """The budget is advisory, but advice nobody reads is a comment with extra steps.

    `remote_encode` shipped for weeks described in its own source as "Mo PC Remote
    software-encode ceiling" with NO consumer anywhere in the tree. On the maintainer's
    2-core Oracle A1 the recorded state said "1280x720@30" while the agent's log said
    `Video stream: 1920x1080` and the portal helper sat at ~15% of one core of two,
    continuously — the OS had computed the right answer and Remote was not listening.

    So each budget key must be reachable from something that runs. This checks the wiring
    end to end for the Remote ceiling: the agent reads the state file, puts the value in
    `hello`, and the controller bounds its automatic choice with it.
    """

    def test_remote_encode_reaches_the_remote_agent_and_controller(self) -> None:
        root = Path(__file__).resolve().parents[1]
        host_budget = (root / "moremote/agent/Core/HostBudget.cs").read_text(encoding="utf-8")
        self.assertIn("moos-visual-tier.json", host_budget,
                      "the agent must read the state file moos-visual-tier actually writes")
        self.assertIn('"remote_encode"', host_budget,
                      "the agent must read the budget key by name")

        session = (root / "moremote/agent/Web/StreamSession.cs").read_text(encoding="utf-8")
        self.assertIn("HostBudget.RemoteEncode()", session,
                      "hello must carry the host ceiling; only the host can read its own state")

        # The controller half, with comments stripped so prose cannot satisfy it.
        remote = (root / "moremote/controller/src/ui/RemoteScreen.tsx").read_text(encoding="utf-8")
        code = re.sub(r"/\*[\s\S]*?\*/", "", remote)
        code = "\n".join(l for l in code.splitlines() if not l.lstrip().startswith("//"))
        self.assertIn("presetEncodeCeiling(p.width, hostEncodeRef.current, autoRef.current)", code,
                      "the controller must apply its preset and automatic host encode ceilings")
        self.assertIn("autoPresetLimit(QUALITY_PRESETS, hostEncodeRef.current,", code,
                      "the automatic quality ladder must read its host and browser ceiling")
        quality = (root / "moremote/controller/src/lib/quality.ts").read_text(encoding="utf-8")
        self.assertIn("return auto ? hostEncodeCeiling(ceiling, host) : ceiling;", quality,
                      "the preset ceiling must reach the host budget in Auto mode")
        self.assertIn("return hostMaxPreset(presets, host, fallback);", quality,
                      "the browser policy must still enforce the host's encode budget")

    def test_the_keys_without_a_reader_are_known_and_named(self) -> None:
        """Which budget keys are still advice nobody takes — stated, not discovered later.

        `remote_encode` is wired (above). `ai_default` is documented in budget() itself as a
        constant with no consumer left, because the local engine was retired. That leaves
        `file_indexing`, which moos-index-policy owns, and `update_concurrency`, which nothing
        reads: `moai-do update` does not consult it, so a 32-core machine and a 2-core Oracle A1
        fan out identically. That is a real gap tracked in docs/DEVELOPMENT_PLAN.md P5.1 rather than
        quietly tolerated; this test fails if the set of unwired keys CHANGES, in either
        direction, so wiring one or adding another both come back here.
        """
        root = Path(__file__).resolve().parents[1]
        module = load_module(Path("/"))
        keys = set(module.budget({"cores": 2, "memory_gib": 8.0, "gpu_class": "virtual"},
                                 "essential"))
        readers = {
            "remote_encode": [root / "moremote/agent/Core/HostBudget.cs"],
            "file_indexing": [root / "system_files/usr/libexec/moos-index-policy"],
        }
        # Keys that deliberately have no consumer, each with the reason in budget()'s own source.
        known_unwired = {"ai_default", "update_concurrency"}

        wired = set()
        for key, paths in readers.items():
            text = "\n".join(p.read_text(encoding="utf-8") for p in paths if p.is_file())
            if key in text:
                wired.add(key)
        self.assertEqual(wired, set(readers),
                         "a key listed with a reader must actually be named in that reader")
        self.assertEqual(keys - wired, known_unwired,
                         "the set of budget keys nobody reads changed; wire it, or update this "
                         "test and docs/DEVELOPMENT_PLAN.md together")


class DisplayToolsNeverRunWithoutADisplay(unittest.TestCase):
    """Measured 2026-09-12 on the daily driver: 44 kdialog and 9 kscreen-doctor core dumps
    in one boot. The root unit ran kreadconfig6 with HOME=/ (KConfig spawned kdialog to
    warn that "//.config" is unwritable) and kscreen-doctor with no display; moai-control
    ran it at login before the compositor. Qt fell back to xcb and aborted each time."""

    def setUp(self) -> None:
        from unittest.mock import patch
        self.patch = patch
        with tempfile.TemporaryDirectory() as tmp:
            self.module = load_module(Path(tmp))
        self.calls: list[tuple[list[str], dict]] = []

    def record(self, stdout: str = ""):
        def run(argv, **kwargs):
            self.calls.append((argv, kwargs))
            return self.module.subprocess.CompletedProcess(argv, 0, stdout, "")
        return run

    def test_kscreen_doctor_needs_a_reachable_wayland_socket(self) -> None:
        outputs = json.dumps({"outputs": [{"enabled": True, "currentModeId": "1",
                                           "modes": [{"id": "1", "size": {"width": 3840, "height": 2160}}]}]})
        with tempfile.TemporaryDirectory() as runtime:
            cases = (({}, 0, False),
                     ({"WAYLAND_DISPLAY": "wayland-0"}, 0, False),
                     ({"WAYLAND_DISPLAY": "wayland-0", "XDG_RUNTIME_DIR": runtime}, 0, False),
                     ({"WAYLAND_DISPLAY": "wayland-0", "XDG_RUNTIME_DIR": runtime}, 3840 * 2160, True))
            for env, pixels, create_socket in cases:
                with self.subTest(env=env, socket=create_socket):
                    self.calls.clear()
                    socket = Path(runtime) / "wayland-0"
                    if create_socket:
                        socket.write_text("")
                    base = {k: v for k, v in os.environ.items()
                            if k not in ("MOOS_TIER_ROOT", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR")}
                    with self.patch.dict(os.environ, {**base, **env}, clear=True), \
                            self.patch.object(self.module.subprocess, "run", side_effect=self.record(outputs)):
                        self.assertEqual(self.module._pixels_from_compositor(), pixels)
                    if create_socket:
                        self.assertEqual([argv for argv, _ in self.calls], [["kscreen-doctor", "--json"]])
                        self.assertEqual(self.calls[0][1]["env"]["QT_QPA_PLATFORM"], "wayland",
                                         "never let Qt fall back to xcb, which aborts here")
                    else:
                        self.assertEqual(self.calls, [], "no display: kscreen-doctor must not start")

    def test_root_reads_kconfig_with_a_private_writable_home(self) -> None:
        for euid, home, private in ((0, "/", True), (0, "", True), (0, "/root", False), (1000, "/", False)):
            with self.subTest(euid=euid, home=home):
                self.calls.clear()
                with self.patch.object(self.module.os, "geteuid", return_value=euid), \
                        self.patch.object(self.module.os, "makedirs"), \
                        self.patch.dict(os.environ, {"HOME": home}), \
                        self.patch.object(self.module.subprocess, "run", side_effect=self.record("value\n")):
                    self.assertEqual(self.module._kreadconfig("kwinrc", "Plugins", "blurEnabled"), "value")
                kwargs = self.calls[0][1]
                if private:
                    self.assertEqual((kwargs["env"]["HOME"], kwargs["env"]["XDG_CONFIG_HOME"]),
                                     ("/run/moos-visual-tier", "/run/moos-visual-tier/config"))
                else:
                    self.assertNotIn("env", kwargs, "a real home must keep the caller's environment")


def tearDownModule() -> None:
    for key in ("MOOS_TIER_ROOT", "MOOS_TIER_STATE_HOME", "MOOS_TIER_CONFIG_HOME"):
        os.environ.pop(key, None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
