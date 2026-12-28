#!/usr/bin/env python3
"""Regression gates for the single signed MoOS image-update authority."""

from __future__ import annotations

from contextlib import contextmanager, redirect_stderr, redirect_stdout
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "system_files/usr/libexec/moos-image-update"
BUILD_SH = ROOT / "build_files/build.sh"
UNIT_DIR = ROOT / "system_files/usr/lib/systemd/system"
NOTIFIER = ROOT / "system_files/usr/libexec/moos-update-ready"
USER_UNITS = ROOT / "system_files/usr/lib/systemd/user"
BASH = "/usr/bin/bash" if Path("/usr/bin/bash").exists() else "bash"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import journal_isolation  # noqa: E402

# publish_state() logs every state it reaches with `logger -t moos-update`, and the owner
# reads that journal as the machine's update history. On 2026-09-24 one gate run on the
# station wrote 22 records with invented digests there. They go to this process's recording
# logger instead, and the state file it writes beside them goes to a folder of this test's.
journal_isolation.install()

loader = importlib.machinery.SourceFileLoader("moos_image_update", str(BACKEND))
spec = importlib.util.spec_from_loader(loader.name, loader)
assert spec is not None
UPDATE = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = UPDATE
loader.exec_module(UPDATE)
_STATE_FOLDER = tempfile.TemporaryDirectory(prefix="moos-test-update-state-")
UPDATE.STATE_DIR = _STATE_FOLDER.name
UPDATE.STATE_FILE = f"{UPDATE.STATE_DIR}/update-state.json"

errors: list[str] = []


def check(condition: bool, message: str) -> None:
    if not condition:
        errors.append(message)


NEW = "sha256:" + "d" * 64
NEWEST = "sha256:" + "e" * 64
OLD = "sha256:" + "b" * 64


def signed(edition: str, digest: str, *, transport: str = "signed") -> str:
    return (
        f"ostree-image-{transport}:docker://ghcr.io/moalfarras-sys/"
        f"{edition}@{digest}"
    )


@contextmanager
def no_lock():
    yield


def run_automatic(
    *,
    booted_ref: str,
    registry: str | list[str] = NEW,
    registry_version: str | list[str] = "44.20260907.2",
    transaction: str | list[str] | None = None,
    staged_ref: str = "",
    staged_version: str = "44.20260906.1",
    booted_version: str = "44.20260829.1",
    status_payload: str | None = None,
    status_failure: bool = False,
    registry_failure: bool = False,
    missing_tool: str = "",
    booted_resolved_digest: str = "",
) -> tuple[int, list[tuple[str, ...]], str, str]:
    deployments = []
    if staged_ref:
        deployments.append({
            "booted": False,
            "staged": True,
            "version": staged_version,
            "container-image-reference": staged_ref,
        })
    booted_deployment = {
        "booted": True,
        "staged": False,
        "version": booted_version,
        "container-image-reference": booted_ref,
    }
    if booted_resolved_digest:
        booted_deployment["container-image-reference-digest"] = booted_resolved_digest
    deployments.append(booted_deployment)
    status = status_payload if status_payload is not None else json.dumps({
        "transaction": transaction,
        "deployments": deployments,
    })
    digests = list(registry) if isinstance(registry, list) else [registry]
    versions = list(registry_version) if isinstance(registry_version, list) else [registry_version]
    rebases: list[tuple[str, ...]] = []

    def fake_run(*argv: str, timeout: int = 60) -> str:
        del timeout
        if argv[:3] == (UPDATE.RPM_OSTREE, "status", "--json"):
            if status_failure:
                raise UPDATE.UpdateError("rpm-ostree failed", code=3)
            return status
        if argv[:2] == (UPDATE.SKOPEO, "inspect"):
            if registry_failure:
                raise UPDATE.UpdateError("network unavailable", code=3)
            digest = digests.pop(0) if len(digests) > 1 else digests[0]
            version = versions.pop(0) if len(versions) > 1 else versions[0]
            return json.dumps({
                "Digest": digest,
                "Labels": {"org.opencontainers.image.version": version},
            })
        if argv[:2] == (UPDATE.RPM_OSTREE, "rebase"):
            rebases.append(tuple(argv))
            return ""
        raise AssertionError(f"unexpected subprocess argv: {argv!r}")

    old_run = UPDATE.run
    old_access = UPDATE.os.access
    old_geteuid = UPDATE.os.geteuid
    old_lock = UPDATE.deployment_lock
    old_deferral = UPDATE.auto_deferral_reason
    UPDATE.run = fake_run
    UPDATE.os.access = lambda path, _mode: str(path) != missing_tool
    UPDATE.os.geteuid = lambda: 0
    UPDATE.deployment_lock = no_lock
    UPDATE.auto_deferral_reason = lambda: ""
    stdout = io.StringIO()
    stderr = io.StringIO()
    try:
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = UPDATE.automatic()
    finally:
        UPDATE.run = old_run
        UPDATE.os.access = old_access
        UPDATE.os.geteuid = old_geteuid
        UPDATE.deployment_lock = old_lock
        UPDATE.auto_deferral_reason = old_deferral
    return rc, rebases, stdout.getvalue(), stderr.getvalue()


# Happy path: only an exact signed target derived by the authority reaches rebase.
rc, rebases, _out, err = run_automatic(booted_ref=signed("moos-nvidia", OLD))
check(rc == 0, f"happy-path auto update failed: {err}")
check(
    rebases == [(UPDATE.RPM_OSTREE, "rebase", signed("moos-nvidia", NEW))],
    f"the backend must construct one exact signed rebase; got {rebases!r}",
)

# A bootc switch tracks `:latest` as the origin and records the immutable pulled
# digest in a separate rpm-ostree field.  This is the exact shape read from the
# first physical NVIDIA boot; it must resolve as current, not blocked-downgrade.
tag_origin = "ostree-image-signed:docker://ghcr.io/moalfarras-sys/moos-nvidia:latest"
rc, rebases, out, err = run_automatic(
    booted_ref=tag_origin,
    booted_resolved_digest=NEW,
    registry=NEW,
    booted_version="44.20260913.819",
    registry_version="44.20260913.819",
)
check(rc == 0 and not rebases and "already current" in out,
      "a tag-tracked boot must compare its resolved deployment digest; "
      f"got rc={rc}, rebases={rebases!r}, out={out!r}, err={err!r}")

# All product editions share the same policy, without prefix confusion.
for edition in UPDATE.EDITIONS:
    rc, rebases, _out, err = run_automatic(booted_ref=signed(edition, OLD))
    check(rc == 0, f"{edition}: auto update failed: {err}")
    check(rebases == [(UPDATE.RPM_OSTREE, "rebase", signed(edition, NEW))],
          f"{edition}: wrong target {rebases!r}")

for edition in UPDATE.EDITIONS:
    check(UPDATE.official_edition(signed(edition, OLD)) == edition,
          f"the exact {edition} origin must be recognized")
for refused in (
    signed("moos", OLD, transport="unverified"),
    f"ostree-image-signed:docker://ghcr.io/moalfarras-sys/moos.evil@{OLD}",
    f"ostree-image-signed:docker://ghcr.io/moalfarras-sys/moos-nvidia.evil@{OLD}",
    f"ostree-image-signed:docker://evil/moos@{OLD}",
    f"ostree-image-signed:docker://ghcr.io/moalfarras-sys/moos@{OLD}suffix",
):
    check(UPDATE.official_edition(refused) is None,
          f"a foreign/lookalike/unverified origin must be refused: {refused}")
    rc, rebases, _out, _err = run_automatic(booted_ref=refused)
    check(rc == 0 and not rebases,
          f"automatic updates must leave an unmanaged origin untouched: {refused}")

# Current, busy, and already-staged are clean no-op states.
rc, rebases, out, _err = run_automatic(
    booted_ref=signed("moos", OLD), registry=OLD)
check(rc == 0 and not rebases and "already current" in out,
      "an already-current machine must be a clean no-op")
for transaction in ("rebase", ["rebase", "target"]):
    rc, rebases, _out, _err = run_automatic(
        booted_ref=signed("moos", OLD), transaction=transaction)
    check(rc == 0 and not rebases, "a busy sysroot must never be raced")
rc, rebases, out, _err = run_automatic(
    booted_ref=signed("moos-cloud", OLD),
    staged_ref=signed("moos-cloud", NEW),
)
check(rc == 0 and not rebases and "already staged" in out,
      "the latest already-staged image must not be rebased again")

# A first-boot NVIDIA edition switch and the automatic generic-image update can
# overlap.  The physical ISO install did exactly that on 2026-09-13: the NVIDIA
# switch completed, then the generic updater replaced its staged deployment,
# while both front ends reported success.  A staged, signed different edition
# is intentional state and must win until reboot; it is never an "old update"
# for the booted edition to overwrite.
rc, rebases, out, err = run_automatic(
    booted_ref=signed("moos", OLD),
    staged_ref=signed("moos-nvidia", NEW),
)
check(rc == 0 and not rebases and "edition switch already staged" in out,
      "an automatic update must preserve a staged signed edition switch; "
      f"got rc={rc}, rebases={rebases!r}, out={out!r}, err={err!r}")

# A mutable production tag may move backwards after a bad promotion or manual
# registry edit. Digest inequality does not mean newer: never auto-downgrade a
# running machine, and report the refusal as a clean no-op.
for published in ("44.20260823.650", "44.20260829.1"):
    rc, rebases, out, err = run_automatic(
        booted_ref=signed("moos-nvidia", OLD),
        booted_version="44.20260829.1",
        registry_version=published,
    )
    check(rc == 0 and not rebases and "refusing downgrade" in out,
          f"a non-newer production tag must never stage: {published}: {err}")

# An older staged deployment does not hide a newer candidate.
rc, rebases, _out, err = run_automatic(
    booted_ref=signed("moos-cloud", OLD),
    staged_ref=signed("moos-cloud", NEW),
    registry=NEWEST,
)
check(rc == 0 and rebases == [
    (UPDATE.RPM_OSTREE, "rebase", signed("moos-cloud", NEWEST))
], f"the newer candidate must replace an older staged image: {err} {rebases!r}")

# The inverse is more important: production can move backwards after a failed
# promotion. A candidate newer than BOOTED but older than STAGED must not replace
# the staged deployment and turn Restart into a silent downgrade.
rc, rebases, out, err = run_automatic(
    booted_ref=signed("moos-cloud", OLD),
    booted_version="44.20260901.1",
    staged_ref=signed("moos-cloud", NEWEST),
    staged_version="44.20260910.3",
    registry=NEW,
    registry_version="44.20260908.2",
)
check(rc == 0 and not rebases and "refusing downgrade" in out,
      "production older than the staged deployment must not supersede it; "
      f"got rc={rc}, rebases={rebases!r}, out={out!r}, err={err!r}")

# A version label is immutable. The same release version resolving to different
# bytes is a security/release error, not an update.
rc, rebases, _out, err = run_automatic(
    booted_ref=signed("moos", OLD),
    staged_ref=signed("moos", NEW),
    staged_version="44.20260910.3",
    registry=NEWEST,
    registry_version="44.20260910.3",
)
check(rc == 5 and not rebases and "same release version" in err,
      "same-version/different-digest must fail closed")

# TOCTOU regression: if :latest moves after confirmation, do not silently stage it.
rc, rebases, _out, err = run_automatic(
    booted_ref=signed("moos", OLD), registry=[NEW, NEWEST])
check(rc == 76 and not rebases and "changed after confirmation" in err,
      "a candidate change between resolve and stage must fail closed")

# Malformed/security state is red; ordinary registry unavailability is deferred.
for bad in ("latest", "sha256:" + "a" * 63, "sha256:" + "A" * 64, " " + NEW):
    rc, rebases, _out, _err = run_automatic(
        booted_ref=signed("moos", OLD), registry=bad)
    check(rc == 5 and not rebases, f"invalid registry digest must fail: {bad!r}")
for bad_version in ("", "44.latest", "44.2026097.1", "44.20260907.-1"):
    rc, rebases, _out, _err = run_automatic(
        booted_ref=signed("moos", OLD), registry_version=bad_version)
    check(rc == 5 and not rebases,
          f"an invalid registry release version must fail closed: {bad_version!r}")
rc, rebases, _out, _err = run_automatic(
    booted_ref=signed("moos", OLD), booted_version="unknown")
check(rc == 5 and not rebases,
      "an incomparable booted version must not be replaced by guesswork")
rc, rebases, _out, _err = run_automatic(
    booted_ref=signed("moos", OLD), status_payload="{not-json")
check(rc == 3 and not rebases, "malformed rpm-ostree state must fail the unit")
rc, rebases, _out, _err = run_automatic(
    booted_ref=signed("moos", OLD), status_failure=True)
check(rc == 3 and not rebases, "a broken rpm-ostree status call must fail the unit")
rc, rebases, _out, _err = run_automatic(
    booted_ref=signed("moos", OLD), registry_failure=True)
check(rc == 0 and not rebases, "temporary registry/network failure must defer cleanly")
for missing in (UPDATE.RPM_OSTREE, UPDATE.SKOPEO):
    rc, rebases, _out, _err = run_automatic(
        booted_ref=signed("moos", OLD), missing_tool=missing)
    check(rc == 3 and not rebases, f"missing required tool must fail: {missing}")

# Root enforcement lives inside stage(), not only in argparse's front door.
old_geteuid = UPDATE.os.geteuid
UPDATE.os.geteuid = lambda: 1000
try:
    try:
        UPDATE.stage(NEW)
        check(False, "non-root stage unexpectedly succeeded")
    except UPDATE.UpdateError as error:
        check(error.code == 77, f"non-root stage must return 77, got {error.code}")
finally:
    UPDATE.os.geteuid = old_geteuid

# Automatic work preserves the hardware-pressure policy that used to live in
# uupd's system module; manual user-requested staging is not blocked by it.
old_deferral = UPDATE.auto_deferral_reason
old_resolve = UPDATE.resolve
try:
    for reason in ("battery-low:12%", "cpu-busy:88%", "memory-busy:94%",
                   "network-busy:900000B/s"):
        UPDATE.auto_deferral_reason = lambda _reason=reason: _reason
        UPDATE.resolve = lambda: (_ for _ in ()).throw(
            AssertionError("a deferred run must not contact the registry"))
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            rc = UPDATE.automatic()
        check(rc == 0 and reason in stdout.getvalue(),
              f"automatic update must defer cleanly for {reason}")
finally:
    UPDATE.auto_deferral_reason = old_deferral
    UPDATE.resolve = old_resolve

# Wiring and ownership: one OS backend, application-only uupd, no rival timers.
service = (UNIT_DIR / "moos-auto-update.service").read_text(encoding="utf-8")
timer = (UNIT_DIR / "moos-auto-update.timer").read_text(encoding="utf-8")
build_sh = BUILD_SH.read_text(encoding="utf-8")
uupd = json.loads((ROOT / "system_files/etc/uupd/config.json").read_text(encoding="utf-8"))
check("ExecStart=/usr/libexec/moos-image-update auto" in service,
      "the compatibility service name must execute the one backend directly")
check("After=network-online.target\n" in service and "uupd.service" not in service,
      "the OS writer must not be ordered behind a rival application updater")
check("Persistent=true" in timer, "missed overnight checks must run later")
check("systemctl enable moos-auto-update.timer" in build_sh,
      "the image must enable its OS update schedule")
check(os.access(BACKEND, os.X_OK), "the update backend must be executable")
check(not (BACKEND.parent / "moos-auto-update").exists(),
      "the retired duplicate updater executable must not remain")
check(uupd["modules"]["system"]["disable"] is True,
      "uupd must not be a second OS-image writer")


# Discover is an engine here, never a third updater. The base image ships
# /etc/xdg/PlasmaDiscoverUpdates with UseUnattendedUpdates=true and autostarts Discover's
# notifier in every session (measured on the station 2026-09-24: the notifier unit active and
# an unattended run recorded that day). The overlay replaces both. They are parsed, comments
# stripped — the explanation above each value names the value — and the notifier override must
# carry the EXACT name plasma-discover-notifier installs: an override under any other name
# overrides nothing and still looks like a fix.
def kconfig_groups(text: str) -> dict[str, dict[str, str]]:
    groups: dict[str, dict[str, str]] = {}
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            current = groups.setdefault(line[1:-1], {})
        elif current is not None and "=" in line:
            key, value = line.split("=", 1)
            current[key.strip()] = value.strip()
    return groups


XDG = ROOT / "system_files/etc/xdg"
discover_policy = XDG / "PlasmaDiscoverUpdates"
check(discover_policy.is_file()
      and kconfig_groups(discover_policy.read_text(encoding="utf-8"))
      .get("Global", {}).get("UseUnattendedUpdates") == "false",
      "Discover must not install updates on its own schedule beside moos-image-update and uupd "
      "(/etc/xdg/PlasmaDiscoverUpdates [Global] UseUnattendedUpdates=false)")
discover_notifier = XDG / "autostart/org.kde.discover.notifier.desktop"
notifier_entry = (kconfig_groups(discover_notifier.read_text(encoding="utf-8"))
                  .get("Desktop Entry", {}) if discover_notifier.is_file() else {})
check(notifier_entry.get("Hidden") == "true",
      "Discover's update notifier must not autostart: its autostart entry must be Hidden=true "
      "under the exact name the package installs")
check("DiscoverNotifier" not in notifier_entry.get("Exec", ""),
      "the notifier override must not itself start the notifier")
for autostart in sorted((XDG / "autostart").glob("*.desktop")):
    entry = kconfig_groups(autostart.read_text(encoding="utf-8")).get("Desktop Entry", {})
    if entry.get("Hidden") == "true":
        continue
    check(not re.search(r"DiscoverNotifier|plasma-discover\b.*--(headless-update|mode update)",
                        entry.get("Exec", "")),
          f"{autostart.name} starts a Discover updater at login")
curation = (ROOT / "build_files/curate_app_menu.sh").read_text(encoding="utf-8")
check('for directory in ("etc/xdg/autostart", "usr/share/autostart"):' in curation
      and 'get("UseUnattendedUpdates")' in curation
      and 'if (root / "usr/libexec/DiscoverNotifier").exists():' not in curation,
      "the finished image must be gated on both Discover switches, not only the source tree: a "
      "package transaction after the overlay would silently restore them. The gate sweeps every "
      "autostart entry and requires the policy unconditionally — a check keyed to one file name "
      "or one binary path goes quiet the day upstream renames it "
      "(tests/test_foreign_app_menus.py proves each rule bites)")
hardware = uupd["checks"]["hardware"]
check(UPDATE.BATTERY_MIN_PERCENT == hardware["bat-min-percent"]
      and UPDATE.CPU_MAX_PERCENT == hardware["cpu-max-percent"]
      and UPDATE.MEMORY_MAX_PERCENT == hardware["mem-max-percent"]
      and UPDATE.NETWORK_MAX_BYTES_PER_SECOND == hardware["net-max-bytes"],
      "the one OS backend must preserve MoOS's measured background-pressure limits")
check('run(RPM_OSTREE, "rebase", target' in BACKEND.read_text(encoding="utf-8"),
      "the authority must own the exact rebase")
for client in (
    ROOT / "system_files/usr/bin/moai-do",
    ROOT / "system_files/usr/bin/moos-update",
):
    source = client.read_text(encoding="utf-8")
    check('"rpm-ostree", "rebase"' not in source and "run_priv rpm-ostree rebase" not in source,
          f"{client.name} must delegate instead of writing deployments")

moai_do = (ROOT / "system_files/usr/bin/moai-do").read_text(encoding="utf-8")
check(
    "/usr/bin/flock /run/lock/moos-image-update.lock bootc switch" in moai_do,
    "the NVIDIA edition switch must share the deployment-writer lock with "
    "moos-image-update; otherwise first-run update can overwrite it",
)


def run_notifier(*, staged_version: str, already_told: str = "",
                 resolved_state: str = "staged", remote: bool = False,
                 lang: str = "en_US.UTF-8") -> tuple[str, str]:
    """Run the staged-update notifier against command doubles."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        bindir = home / "bin"
        bindir.mkdir()
        sent = home / "sent.log"
        state_dir = home / "state" / "moos"
        state_dir.mkdir(parents=True)
        if already_told:
            (state_dir / "update-ready").write_text(already_told, encoding="utf-8")
        backend = bindir / "moos-image-update"
        backend.write_text(
            "#!/bin/sh\n"
            f"printf '%s\\n' '{{\"schema\":1,\"state\":\"{resolved_state}\"," \
            f"\"staged_version\":\"{staged_version}\"}}'\n",
            encoding="utf-8")
        (bindir / "notify-send").write_text(
            f'#!/bin/sh\nprintf "%s\\n" "$@" > "{sent}"\n', encoding="utf-8")
        (bindir / "systemctl").write_text(
            "#!/bin/sh\nexit " + ("0" if remote else "1") + "\n", encoding="utf-8")
        for tool in ("moos-image-update", "notify-send", "systemctl"):
            (bindir / tool).chmod(0o755)
        subprocess.run(
            [BASH, str(NOTIFIER)],
            env={
                "PATH": f"{bindir}:/usr/bin:/bin",
                "HOME": str(home),
                "XDG_STATE_HOME": str(home / "state"),
                "LANG": lang,
                "MOOS_IMAGE_UPDATE_BACKEND": str(backend),
            },
            capture_output=True,
            text=True,
            check=False,
        )
        state_file = state_dir / "update-ready"
        return (
            sent.read_text(encoding="utf-8") if sent.exists() else "",
            state_file.read_text(encoding="utf-8").strip() if state_file.exists() else "",
        )


check(os.access(NOTIFIER, os.X_OK), "the staged-update notifier must be executable")
check("systemctl --global enable moos-update-ready.timer" in build_sh,
      "the staged update announcement must be enabled")
notify_timer = (USER_UNITS / "moos-update-ready.timer").read_text(encoding="utf-8")
check("OnStartupSec=5min" in notify_timer and "OnUnitActiveSec=6h" in notify_timer,
      "the notifier must run after login and again in long sessions")
if Path("/ostree/deploy").is_dir():
    told, recorded = run_notifier(staged_version="44.20260804.9")
    check("44.20260804.9" in told and recorded == "44.20260804.9",
          "a staged update must be announced and recorded")
    check("Mawj" not in told, "a local-only desktop should not receive a remote warning")
    for language, name in (("en_US.UTF-8", "Mawj"), ("ar_SA.UTF-8", "موج")):
        told, recorded = run_notifier(staged_version="44.20260804.9", remote=True, lang=language)
        check(name in told and recorded == "44.20260804.9",
              "an active remote desktop needs a localized warning even if the helper is unavailable")
    told, _ = run_notifier(
        staged_version="44.20260804.9", already_told="44.20260804.9")
    check(told == "", "the same staged version must not be announced twice")
    told, _ = run_notifier(staged_version="")
    check(told == "", "no staged deployment means no notification")
    told, _ = run_notifier(
        staged_version="44.20260804.9", resolved_state="replace-staged")
    check(told == "", "a superseded staged deployment must never invite a restart")

if errors:
    print("MoOS image-update test failed:", file=sys.stderr)
    for error in errors:
        print(f" - {error}", file=sys.stderr)
    raise SystemExit(1)

print("OK: one update authority stages exact signed digests for all four editions, "
      "fails closed on malformed/security state, and defers only transient conditions")
