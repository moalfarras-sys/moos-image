#!/usr/bin/env bash
# Install the exact final MoOS ISO OFFLINE, detach it, and prove the installed disk.
#
# This is deliberately separate from boot_live_iso.sh. A healthy live desktop does
# not prove that the destructive installer can consume the embedded image, seed an
# account, write a bootable EFI disk, or survive its first reboot. The target is a
# disposable qcow2 created here; the publishable ISO is opened read-only and its
# hash must remain unchanged.
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=tests/qemu_virgl_env.sh
. "$script_dir/qemu_virgl_env.sh"

iso="${1:-}"
expected_ref="${2:-}"
evidence="${3:-}"

[ -f "$iso" ] || { echo "ISO INSTALL FATAL: final ISO is missing: $iso" >&2; exit 2; }
[[ "$expected_ref" =~ ^ghcr\.io/moalfarras-sys/(moos|moos-nvidia)@sha256:[0-9a-f]{64}$ ]] \
    || { echo "ISO INSTALL FATAL: expected image ref is not an exact official digest" >&2; exit 2; }
[ -n "$evidence" ] || { echo "ISO INSTALL FATAL: evidence directory is required" >&2; exit 2; }
for tool in sfdisk qemu-img qemu-system-x86_64 sha256sum socat python3 ssh ssh-keygen; do
    command -v "$tool" >/dev/null \
        || { echo "ISO INSTALL FATAL: missing host tool: $tool" >&2; exit 2; }
done

iso="$(realpath "$iso")"
install -d -m0755 "$evidence"
evidence="$(realpath "$evidence")"
work_base="${RUNNER_TEMP:-/tmp}"
work="$(mktemp -d -p "$work_base" moos-iso-install.XXXXXX)"
qemu_pid=""
xvfb_pid=""

cleanup() {
    local rc=$?
    trap - EXIT INT TERM
    if [ -n "$qemu_pid" ] && kill -0 "$qemu_pid" 2>/dev/null; then
        kill "$qemu_pid" 2>/dev/null || true
        wait "$qemu_pid" 2>/dev/null || true
    fi
    moos_stop_virgl_display
    if [ "$rc" -ne 0 ]; then
        echo "=== QEMU log (tail) ===" >&2
        tail -n 100 "$evidence/qemu-installed.log" "$evidence/qemu-live-install.log" \
            >&2 2>/dev/null || true
        echo "=== installed serial (tail) ===" >&2
        tail -n 120 "$evidence/serial-installed.log" >&2 2>/dev/null || true
        echo "=== live install status ===" >&2
        tail -n 80 "$evidence/install.status" >&2 2>/dev/null || true
        echo "=== installer log ===" >&2
        tail -n 120 "$evidence/installer.log" >&2 2>/dev/null || true
    fi
    rm -rf -- "$work"
    exit "$rc"
}
trap cleanup EXIT INT TERM

ovmf_code=""
ovmf_vars=""
while IFS= read -r candidate; do
    paired="${candidate/OVMF_CODE/OVMF_VARS}"
    if [ -f "$paired" ]; then
        ovmf_code="$candidate"
        ovmf_vars="$paired"
        break
    fi
done < <(find /usr/share -type f -name 'OVMF_CODE*.fd' -print 2>/dev/null | sort)
[ -n "$ovmf_code" ] && [ -n "$ovmf_vars" ] \
    || { echo "ISO INSTALL FATAL: no matching OVMF CODE/VARS firmware pair" >&2; exit 1; }
cp "$ovmf_vars" "$work/vars.fd"

before_sha="$(sha256sum "$iso" | awk '{print $1}')"
test_password="$(python3 - <<'PY'
import secrets
import string
alphabet = string.ascii_lowercase + string.digits
print("".join(secrets.choice(alphabet) for _ in range(20)))
PY
)"
ssh_key="$work/moos-iso-ci-key"
ssh-keygen -q -t ed25519 -N '' -C moos-ci-runtime-proof -f "$ssh_key"
chmod 0600 "$ssh_key"
ssh_public_key="$(cat "$ssh_key.pub")"
# One loopback forward PER BOOT of the installed system, reserved together so they cannot
# collide, as tests/boot_x86_qcow2.sh does (slirp can keep pre-reboot flow state on a forward).
# This was written as the fix for plan row P0.8 — three release candidates lost to "Connection
# timed out during banner exchange" after the installed reboot — and the first run with it
# (35265328509) MEASURED that it was not: the first-boot forward answered after the reboot too.
# The cause was in the image's proof-channel helper, which read the default route once and died
# when the second boot's first read was empty. The second forward stays (it costs nothing and
# matches the other proofs), and so does the probe of the first one: it is what told the two
# explanations apart, and it will again.
read -r ssh_port ssh_port_after_reboot < <(python3 - <<'PY'
import socket
with socket.socket() as first, socket.socket() as second:
    first.bind(("127.0.0.1", 0))
    second.bind(("127.0.0.1", 0))
    print(first.getsockname()[1], second.getsockname()[1])
PY
)
[ -n "$ssh_port" ] && [ -n "$ssh_port_after_reboot" ] && [ "$ssh_port" != "$ssh_port_after_reboot" ] \
    || { echo "ISO INSTALL FATAL: could not reserve two distinct SSH forwards" >&2; exit 2; }
printf 'iso=%s\nsha256=%s\nimage=%s\novmf=%s\ntarget-size=36G\nnetwork-during-install=disabled\n' \
    "$iso" "$before_sha" "$expected_ref" "$ovmf_code" > "$evidence/manifest.txt"

qemu-img create -q -f qcow2 "$work/installed.qcow2" 36G
# A second writable drive contains an existing partition. Hash the whole
# fixture before and after the install, including its partition table.
truncate -s 32M "$work/neighbour.raw"
printf 'label: gpt\nsize=8MiB, name="Keep my files"\n' | sfdisk "$work/neighbour.raw" >/dev/null
printf 'MoOS neighbouring disk preservation proof' | dd of="$work/neighbour.raw" bs=1 seek=1048576 conv=notrunc status=none
neighbour_sha="$(sha256sum "$work/neighbour.raw" | cut -d' ' -f1)"
moos_start_virgl_display "$work" "$evidence"

start_qemu() {
    local phase="$1"
    local graphics="$2"
    shift 2
    local -a gpu display
    case "$graphics" in
        install-2d)
            # The visual live boot is proven separately. Keeping VirGL alive
            # through the long offline copy crashed hosted QEMU in epoxy/EGL,
            # before QGA could return the install result. The installer phase
            # needs a stable console; the installed desktop is still VirGL.
            gpu=( -device virtio-vga )
            display=( -display gtk,gl=off,show-menubar=off,show-tabs=off,window-close=off )
            ;;
        proof-virgl)
            gpu=( -device virtio-vga-gl )
            display=( -display gtk,gl=on,show-menubar=off,show-tabs=off,window-close=off )
            ;;
        *)
            echo "ISO INSTALL FATAL: unknown QEMU graphics phase: $graphics" >&2
            return 2
            ;;
    esac
    qga="$work/qga.sock"
    monitor="$work/monitor.sock"
    rm -f "$qga" "$monitor"
    # VirGL keeps both the live and installed compositors on the same real 3D
    # guest path while Xvfb captures the mapped GTK pixels users would see.
    # The installed proof opens every first-party app twice and then performs a
    # real reboot. Two vCPUs made the second boot take longer than the 1000-second
    # channel deadline on the hosted four-core runner even though the serial
    # console eventually reached login (run 35091031129). Give the proof VM the
    # runner resources it is actually allowed to use; this does not change the
    # image under test.
    LIBGL_ALWAYS_SOFTWARE=1 qemu-system-x86_64 \
        -name "$MOOS_QEMU_WINDOW_TITLE" \
        -machine q35,accel=kvm -cpu host -m 6144 -smp 4 \
        -drive "if=pflash,format=raw,readonly=on,file=$ovmf_code" \
        -drive "if=pflash,format=raw,file=$work/vars.fd" \
        -drive "file=$work/installed.qcow2,format=qcow2,if=virtio,cache=unsafe" \
        "$@" \
        "${gpu[@]}" \
        -device virtio-keyboard-pci \
        -device virtio-tablet-pci \
        -netdev "user,id=n0,hostfwd=tcp:127.0.0.1:${ssh_port}-:22,hostfwd=tcp:127.0.0.1:${ssh_port_after_reboot}-:22" \
        -device virtio-net-pci,netdev=n0 \
        -device virtio-serial-pci \
        -chardev "socket,path=$qga,server=on,wait=off,id=qga0" \
        -device virtserialport,chardev=qga0,name=org.qemu.guest_agent.0 \
        -monitor "unix:$monitor,server=on,wait=off" \
        -serial "file:$evidence/serial-${phase}.log" \
        "${display[@]}" \
        >"$evidence/qemu-${phase}.log" 2>&1 &
    qemu_pid=$!
}

wait_for_poweroff() {
    local label="$1"
    local attempt
    for attempt in $(seq 1 180); do
        kill -0 "$qemu_pid" 2>/dev/null || break
        if [ "$attempt" -eq 30 ] && [ -S "$monitor" ]; then
            echo "${label}: QGA shutdown is still pending; sending one ACPI power event"
            python3 - "$monitor" <<'PY' || true
import socket
import sys

with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
    client.settimeout(5)
    client.connect(sys.argv[1])
    client.recv(4096)
    client.sendall(b"system_powerdown\n")
PY
        fi
        if [ "$attempt" -eq 90 ] && [ -S "$monitor" ]; then
            echo "${label}: still running; sending a second ACPI power event"
            python3 - "$monitor" <<'PY' || true
import socket
import sys

with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
    client.settimeout(5)
    client.connect(sys.argv[1])
    client.recv(4096)
    client.sendall(b"system_powerdown\n")
PY
        fi
        sleep 1
    done
    if kill -0 "$qemu_pid" 2>/dev/null; then
        echo "ISO INSTALL FATAL: ${label} did not power off within 180s" >&2
        return 1
    fi
    wait "$qemu_pid"
    qemu_pid=""
}

# First boot: the network device exists so the installed OS can be tested later,
# but NetworkManager is stopped before the installer starts. Success therefore
# proves the exact embedded containers-storage image, not a registry fallback.
start_qemu live-install install-2d \
    -drive "file=$work/neighbour.raw,format=raw,if=virtio" \
    -drive "file=$iso,media=cdrom,format=raw,readonly=on" -boot order=d

python3 - "$qga" "$qemu_pid" "$expected_ref" "$test_password" "$evidence" \
    "$ssh_public_key" <<'PY'
import base64
import json
import os
from pathlib import Path
import socket
import sys
import time

qga, qemu_pid, expected, password, evidence_arg, proof_key = sys.argv[1:]
qemu_pid = int(qemu_pid)
evidence = Path(evidence_arg)


def alive():
    try:
        os.kill(qemu_pid, 0)
        return True
    except OSError:
        return False


def request(payload, timeout=10.0):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(timeout)
        client.connect(qga)
        # Resynchronise each connection, including after a guest reboot. A
        # timed-out prior command can leave bytes on QGA's persistent channel.
        serial = time.monotonic_ns()
        sync = {"execute": "guest-sync-delimited", "arguments": {"id": serial}}
        client.sendall(b"\xff" + json.dumps(sync).encode() + b"\n")
        pending = b""
        while True:
            chunk = client.recv(65536)
            if not chunk:
                raise RuntimeError("QGA closed during sync")
            pending += chunk
            if b"\xff" not in pending:
                continue
            framed = pending.rsplit(b"\xff", 1)[1]
            if b"\n" not in framed:
                continue
            if json.loads(framed.split(b"\n", 1)[0]).get("return") != serial:
                raise RuntimeError("QGA sync id mismatch")
            break
        client.sendall(json.dumps(payload, separators=(",", ":")).encode() + b"\n")
        data = b""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            data += client.recv(65536)
            while b"\n" in data:
                raw, data = data.split(b"\n", 1)
                if not raw.strip():
                    continue
                reply = json.loads(raw.lstrip(b"\xff"))
                if "error" in reply:
                    raise RuntimeError(str(reply["error"]))
                if "return" in reply:
                    return reply["return"]
    raise RuntimeError("QGA returned no response")


def wait_qga(seconds=900):
    deadline = time.monotonic() + seconds
    last = "not ready"
    while time.monotonic() < deadline:
        if not alive():
            raise SystemExit("ISO INSTALL FATAL: live QEMU exited before QGA")
        try:
            request({"execute": "guest-ping"})
            return
        except (OSError, ValueError, RuntimeError) as error:
            last = str(error)
            time.sleep(5)
    raise SystemExit(f"ISO INSTALL FATAL: live QGA timeout: {last}")


def exec_wait(script, args, timeout):
    started = request({
        "execute": "guest-exec",
        "arguments": {
            "path": "/usr/bin/bash",
            "arg": ["-lc", script, "--", *args],
            "capture-output": True,
        },
    })
    pid = started["pid"]
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = request({"execute": "guest-exec-status", "arguments": {"pid": pid}})
        if status.get("exited"):
            stdout = base64.b64decode(status.get("out-data", "")).decode(errors="replace")
            stderr = base64.b64decode(status.get("err-data", "")).decode(errors="replace")
            return status.get("exitcode", 1), stdout, stderr
        time.sleep(5)
    raise TimeoutError(f"guest command {pid} did not finish within {timeout} seconds")


def collect_installer_diagnostics():
    # QGA returns one JSON response: collecting an unbounded trace can itself
    # time out after the installation succeeded. Retain both ends, including
    # the source/mount check, and keep this independent of the install deadline.
    for guest_path, host_name in (
        ("/run/moos-installer/install.log", "installer.log"),
        ("/var/home/liveuser/.cache/moos-installer/install.status", "installer-status.raw"),
    ):
        try:
            code, out, err = exec_wait(
                'set -eu; head -c 65536 -- "$1"; '
                'printf "\\n=== final diagnostics ===\\n"; '
                'tail -c 65536 -- "$1"',
                [guest_path], 30)
            (evidence / host_name).write_text(
                out + ("\n=== stderr ===\n" + err if err else ""))
            if code != 0:
                return False
        except (OSError, ValueError, RuntimeError, TimeoutError) as error:
            (evidence / (host_name + ".error")).write_text(str(error))
            return False
    return True


wait_qga()
install = r'''
set -euo pipefail
expected="$1"
password="$2"
proof_key="$3"
grep -qw rd.live.image /proc/cmdline
node=/dev/vda
[ -b "$node" ]
cache=/var/home/liveuser/.cache/moos-installer
install -d -m0700 -o liveuser -g liveuser "$cache"
/usr/bin/moos-list-disks > "$cache/disks.json"
python3 - "$cache/disks.json" <<'INNER'
import json, sys
drives = {d["node"]: d for d in json.load(open(sys.argv[1]))["disks"]}
assert drives["/dev/vda"]["unusedCandidate"] and not drives["/dev/vda"]["isLive"]
assert not drives["/dev/vdb"]["unusedCandidate"]
INNER
python3 - "$cache/recipe.json" "$password" <<'INNER'
import json, os, sys
path, password = sys.argv[1:]
with open(path, "w", encoding="utf-8") as stream:
    json.dump({
        "node": "/dev/vda", "username": "moosci", "fullname": "MoOS ISO Gate",
        "storageMode": "separate", "diskSequence": open("/sys/class/block/vda/diskseq").read().strip(),
        "password": password, "keymap": "us", "xkblayout": "us",
        "locale": "en_US.UTF-8", "timezone": "UTC",
    }, stream)
os.chmod(path, 0o600)
INNER
chown liveuser:liveuser "$cache/recipe.json"
chown liveuser:liveuser "$cache/disks.json"
offline_ref="$(tr -d '\r\n' < /usr/lib/moos/install-imageref)"
podman image exists "$offline_ref"
source_digest="$(tr -d '\r\n' < /usr/lib/moos/install-source-digest)"
[ "$source_digest" = "${expected##*@}" ]
nmcli networking off
# A live environment may see unit drop-ins change while booting (e.g. the
# image's own generators); without a reload, `stop` refuses and the whole
# offline-install gate dies on that warning instead of the real install.
systemctl daemon-reload
systemctl stop NetworkManager.service
! ip route show default | grep -q .
# Keep bootc mount validation in the failure artifact; an empty ESP can
# otherwise conceal whether a prepared mount disappeared before import.
RUST_LOG=bootc::install=trace PKEXEC_UID="$(id -u liveuser)" /usr/bin/moos-install-to-disk "$cache/install.status"
grep -qx DONE "$cache/install.status"
! grep -q '^FAIL ' "$cache/install.status"
grep -Fq 'source: local containers-storage (offline)' /run/moos-installer/install.log
! grep -Fq 'source: registry (online)' /run/moos-installer/install.log
[ ! -e "$cache/recipe.json" ]

# Add a one-boot CI access fixture to this disposable target only. The shipped
# image keeps this unit disabled and requires all three markers: VM, kernel
# argument, and an ephemeral key carrying the explicit proof comment.
root_part="$(lsblk -nrpo NAME,FSTYPE "$node" | awk '$2=="btrfs" {print $1; exit}')"
[ -n "$root_part" ]
proof_root=/run/moos-iso-ci-target
install -d -m0755 "$proof_root"
mount -o subvol=root "$root_part" "$proof_root"
# Resolve the deployment EXACTLY like moos-install-to-disk's seed_target does:
# ostree/deploy/<stateroot>/deploy/<checksum>.<index>. The new ostree also
# keeps a BACKING checkout (ostree/deploy/<stateroot>/backing/...) that is
# assembled at boot and is NOT what /etc binds from — run 33911557946 proved
# an injection into backing/ simply vanishes (unit never enabled, key in the
# shared var still landed because var is not per-deployment).
deployment="$(find "$proof_root"/ostree/deploy/*/deploy -maxdepth 1 \
    -type d -name '*.0' -print -quit 2>/dev/null || true)"
[ -n "$deployment" ]
case "$deployment" in
    */ostree/deploy/*/deploy/*.0) ;;
    *) echo "FATAL: deployment discovery left the deploy tree: $deployment" >&2; exit 1 ;;
esac
# The booted system binds the DEPLOYED var (ostree/deploy/<stateroot>/var),
# not the root subvolume's top-level var/. Run 33892146231 proved the
# difference: a key written under <root-subvol>/var/home was invisible to the
# installed first boot, the fixture unit's ConditionPathExists failed, sshd
# never started, and the SSH gate timed out waiting for a banner.
stateroot="$(basename "$(dirname "$(dirname "$deployment")")")"
[ -n "$stateroot" ] && [ "$stateroot" != deploy ]
proof_home="$proof_root/ostree/deploy/$stateroot/var/home/moosci"
install -d -m0700 "$proof_home/.ssh"
printf '%s\n' "$proof_key" > "$proof_home/.ssh/authorized_keys"
chmod 0600 "$proof_home/.ssh/authorized_keys"
chown -R 1000:1000 "$proof_home"
# Offline-created files carry the LIVE system's labels for this path; the
# installed sshd needs the standard home labels or publickey auth is denied
# (run 33916265118: banner OK, sshd up, key rejected). Types are what the
# target's TE policy checks; verified against matchpathcon on a live MoOS.
chcon -h system_u:object_r:user_home_dir_t:s0 "$proof_home" 2>/dev/null || true
chcon -R -h system_u:object_r:ssh_home_t:s0 "$proof_home/.ssh" 2>/dev/null || true
# The SSH gate runs as ROOT: plain users cannot traverse /sysroot on the
# bootc-installed target (run 33929055023 — moosci's origin read died with
# EACCES while every other check passed), and root's key login is the
# documented allowed path (PermitRootLogin prohibit-password). root's home is
# the shared var/roothome; label it exactly as an on-system key would be.
root_home="$proof_root/ostree/deploy/$stateroot/var/roothome"
install -d -m0700 "$root_home/.ssh"
printf '%s\n' "$proof_key" > "$root_home/.ssh/authorized_keys"
chmod 0600 "$root_home/.ssh/authorized_keys"
chown -R 0:0 "$root_home"
chcon -h system_u:object_r:admin_home_t:s0 "$root_home" 2>/dev/null || true
chcon -R -h system_u:object_r:ssh_home_t:s0 "$root_home/.ssh" 2>/dev/null || true
printf 'injection: rootkey=%s\n' \
    "$([ -s "$root_home/.ssh/authorized_keys" ] && echo present || echo MISSING)"
# The offline install deployed by the embedded image's :latest tag ref, but
# the installed gate and promote-x86 require the deployed origin to name the
# exact verified digest — the state the qcow2 path always carries. Re-arm it
# like moos-install-to-disk's own signed-origin re-arm, pinned to the digest.
origin_file="$deployment.origin"
[ -f "$origin_file" ]
sed -i "s|^container-image-reference=.*|container-image-reference=ostree-image-signed:docker://${expected}|" "$origin_file"
grep -Fx "container-image-reference=ostree-image-signed:docker://${expected}" "$origin_file" >/dev/null
printf 'injection: origin-pinned=yes\n'
wants="$deployment/etc/systemd/system/multi-user.target.wants"
install -d -m0755 "$wants"
ln -s /usr/lib/systemd/system/moos-ci-runtime-proof.service \
    "$wants/moos-ci-runtime-proof.service"
# Deploy/finalize-staged re-runs a systemd preset pass over the deployment's
# /etc AFTER this injection, and a unit no preset file names loses its wants
# symlink (run 33906188231: the fixture link vanished while plain /etc files
# like moos-setup.conf survived). An /etc-local preset naming the unit makes
# that very pass recreate the enablement; with no pass, the direct symlink
# above is already in place.
preset_dir="$deployment/etc/systemd/system-preset"
install -d -m0755 "$preset_dir"
printf 'enable moos-ci-runtime-proof.service\n' \
    > "$preset_dir/90-moos-ci-runtime-proof.preset"
chmod 0644 "$preset_dir/90-moos-ci-runtime-proof.preset"
printf 'injection: deployment=%s\n' "$deployment"
printf 'injection: symlink=%s\n' \
    "$(readlink "$wants/moos-ci-runtime-proof.service" 2>/dev/null || echo MISSING)"
printf 'injection: preset=%s\n' \
    "$(cat "$preset_dir/90-moos-ci-runtime-proof.preset" 2>/dev/null || echo MISSING)"
printf 'injection: key=%s\n' \
    "$([ -s "$proof_home/.ssh/authorized_keys" ] && echo present || echo MISSING)"
printf 'injection: labels=%s\n' \
    "$(ls -Zd "$proof_home" "$proof_home/.ssh" "$proof_home/.ssh/authorized_keys" 2>&1 | tr '\n' ';')"
python3 - "$proof_root" <<'INNER'
from pathlib import Path
import sys

root = Path(sys.argv[1])
entries = sorted(root.glob("boot/loader*/entries/*.conf"))
if not entries:
    raise SystemExit("no installed BLS entry for the ISO CI proof marker")
for entry in entries:
    lines = entry.read_text(encoding="utf-8").splitlines()
    indexes = [i for i, line in enumerate(lines) if line.startswith("options ")]
    if len(indexes) != 1:
        raise SystemExit(f"invalid BLS options in {entry}")
    index = indexes[0]
    options = lines[index].split()[1:]
    if "moos.ci-runtime-proof=1" not in options:
        options.append("moos.ci-runtime-proof=1")
    # Disposable CI target only: make the boot verbose on the captured serial
    # console so a silent fixture-unit failure names itself (SELinux denies the
    # QGA diagnostic context from reading unit state).
    for extra in ("console=ttyS0,115200n8", "loglevel=6", "systemd.show_status=true"):
        if extra not in options:
            options.append(extra)
    lines[index] = "options " + " ".join(options)
    entry.write_text("\n".join(lines) + "\n", encoding="utf-8")
INNER
sync -f "$proof_home/.ssh/authorized_keys"
umount "$proof_root"
# The host may stop this LiveOS immediately after the proof completes. Require
# every target filesystem to be detached and flush all guest writes first; the
# next phase must see only an independently bootable disk.
! findmnt -rn -o SOURCE | grep -qE '^/dev/vda([0-9]+)?(\[|$)'
sync
lsblk -nrpo NAME,FSTYPE,PARTLABEL "$node"
printf 'install=done\nsource=embedded-offline\nnetwork=disabled\ntarget=%s\nci-proof=ephemeral-ssh\n' "$node"
'''
try:
    code, out, err = exec_wait(install, [expected, password, proof_key], 2700)
except (OSError, ValueError, RuntimeError, TimeoutError) as error:
    collect_installer_diagnostics()
    raise SystemExit(f"ISO INSTALL FATAL: install command failed: {error}")
(evidence / "install.status").write_text(out + ("\n=== stderr ===\n" + err if err else ""))
if code != 0:
    # The installer's own log and status are the ONLY record of WHY it failed,
    # but the guest may be dying (QGA torn down mid-install). Collect them on a
    # best-effort basis so a red run is diagnosable; run 34880117263 exited 1
    # with empty stdout/stderr and no installer.log at all.
    collect_installer_diagnostics()
    raise SystemExit(f"ISO INSTALL FATAL: installer gate exited {code}: {err or out}")

if not collect_installer_diagnostics():
    raise SystemExit("ISO INSTALL FATAL: installed but diagnostic collection failed")

# Live media can carry a desktop-session inhibitor that ignores QGA's generic
# shutdown request and the emulated ACPI button. Run 33820398690 proved that
# even `systemctl poweroff --force` is delivered yet ignored on live media:
# systemd queues the job behind an unkillable session scope instead of acting.
# `systemctl --force --force poweroff` (twice) makes systemd contact init
# immediately and skip every inhibitor — the documented "immediate poweroff"
# path. guest-exec returns the PID before systemd tears down QGA, so the host
# can distinguish a delivered request from a lost socket.
try:
    poweroff = request({
        "execute": "guest-exec",
        "arguments": {
            "path": "/usr/bin/systemctl",
            "arg": ["poweroff", "--no-wall", "--force", "--force"],
            "capture-output": False,
        },
    }, timeout=5)
    (evidence / "live-poweroff-request.txt").write_text(
        f"method=systemctl\npid={poweroff.get('pid', '')}\n", encoding="utf-8"
    )
except (OSError, RuntimeError, socket.timeout) as error:
    (evidence / "live-poweroff-request.txt").write_text(
        f"method=qga-fallback\nerror={error}\n", encoding="utf-8"
    )
    try:
        request({"execute": "guest-shutdown", "arguments": {"mode": "powerdown"}}, timeout=3)
    except (OSError, RuntimeError, socket.timeout):
        pass
PY

wait_for_poweroff "live installer"

# Second phase has NO CD-ROM argument. If the target depends on the ISO, QEMU
# cannot hide that by choosing the live medium again.
start_qemu installed proof-virgl -boot order=c

python3 - "$qga" "$monitor" "$qemu_pid" "$expected_ref" "$test_password" "$evidence" \
    "$ssh_key" "$ssh_port" "$ssh_port_after_reboot" <<'PY'
import base64
import contextlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import threading
import time

(qga, monitor, qemu_pid, expected, password, evidence_arg, ssh_key, ssh_port,
 ssh_port_after_reboot) = sys.argv[1:]
qemu_pid = int(qemu_pid)
evidence = Path(evidence_arg)


def alive():
    try:
        os.kill(qemu_pid, 0)
        return True
    except OSError:
        return False


def request(payload, timeout=10.0):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(timeout)
        client.connect(qga)
        # Resynchronise each connection, including after a guest reboot. A
        # timed-out prior command can leave bytes on QGA's persistent channel.
        serial = time.monotonic_ns()
        sync = {"execute": "guest-sync-delimited", "arguments": {"id": serial}}
        client.sendall(b"\xff" + json.dumps(sync).encode() + b"\n")
        pending = b""
        while True:
            chunk = client.recv(65536)
            if not chunk:
                raise RuntimeError("QGA closed during sync")
            pending += chunk
            if b"\xff" not in pending:
                continue
            framed = pending.rsplit(b"\xff", 1)[1]
            if b"\n" not in framed:
                continue
            if json.loads(framed.split(b"\n", 1)[0]).get("return") != serial:
                raise RuntimeError("QGA sync id mismatch")
            break
        client.sendall(json.dumps(payload, separators=(",", ":")).encode() + b"\n")
        data = b""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            data += client.recv(65536)
            while b"\n" in data:
                raw, data = data.split(b"\n", 1)
                if not raw.strip():
                    continue
                reply = json.loads(raw.lstrip(b"\xff"))
                if "error" in reply:
                    raise RuntimeError(str(reply["error"]))
                if "return" in reply:
                    return reply["return"]
    raise RuntimeError("QGA returned no response")


def wait_qga(seconds=1000):
    deadline = time.monotonic() + seconds
    last = "not ready"
    while time.monotonic() < deadline:
        if not alive():
            raise SystemExit("ISO INSTALL FATAL: installed QEMU exited before QGA")
        try:
            request({"execute": "guest-ping"})
            return
        except (OSError, ValueError, RuntimeError) as error:
            last = str(error)
            time.sleep(5)
    raise SystemExit(f"ISO INSTALL FATAL: installed QGA timeout: {last}")


def qga_exec(script, timeout=60):
    """Run one bounded diagnostic through the reboot-independent QGA channel."""
    started = request({
        "execute": "guest-exec",
        "arguments": {
            "path": "/usr/bin/bash",
            "arg": ["-lc", script],
            "capture-output": True,
        },
    })
    pid = started["pid"]
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = request({"execute": "guest-exec-status", "arguments": {"pid": pid}})
        if status.get("exited"):
            stdout = base64.b64decode(status.get("out-data", "")).decode(errors="replace")
            stderr = base64.b64decode(status.get("err-data", "")).decode(errors="replace")
            return status.get("exitcode", 1), stdout, stderr
        time.sleep(2)
    raise RuntimeError("QGA guest command exceeded its bounded window")


def ssh_exec(script, args=(), timeout=180, *, desktop_user=False):
    # Root is required to inspect /sysroot, but cannot impersonate the desktop
    # merely by setting XDG_RUNTIME_DIR. systemd checks the caller's UID (run
    # 34201023152: KWin and plasmashell active, user bus Operation not permitted).
    # Drop credentials for session/app checks; keep system/origin checks root.
    remote = ["/usr/bin/bash", "-s", "--", *args]
    if desktop_user:
        remote = ["/usr/sbin/runuser", "-u", "moosci", "--", *remote]
    command = [
        "ssh", "-i", ssh_key, "-p", ssh_port,
        "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
        "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
        "-o", "LogLevel=ERROR", "-o", "ConnectTimeout=10",
        "root@127.0.0.1", *remote,
    ]
    completed = subprocess.run(
        command, input=script, text=True, capture_output=True,
        timeout=timeout, check=False,
    )
    return completed.returncode, completed.stdout, completed.stderr


def gate_until(script, args, seconds, label, diagnose=None, *, desktop_user=False):
    deadline = time.monotonic() + seconds
    last = "not run"
    while time.monotonic() < deadline:
        try:
            code, out, err = ssh_exec(script, args, 60, desktop_user=desktop_user)
        except subprocess.TimeoutExpired:
            last = "ssh call exceeded its 60s window"
            time.sleep(5)
            continue
        if code == 0:
            return out
        last = err or out or f"exit {code}"
        time.sleep(5)
    if diagnose is not None:
        # A picture of the screen at the moment of failure. The gate already
        # captures installed-login.ppm BEFORE the password is typed; what was
        # missing is the screen AFTER, which is what distinguishes "the password
        # field never appeared" from "it appeared and the login was rejected".
        #
        # Run 34167769770 is why this exists: the before-shot showed the MoOS
        # idle clock still painted, with no password field, even with the
        # shift+space wake in place -- so the password went into the clock page
        # and never reached PAM. Nothing recorded what happened next.
        try:
            capture(evidence / "installed-desktop-failed.ppm")
        except Exception as error:                      # never mask the real failure
            print(f"(failure screenshot unavailable: {error})", file=sys.stderr)

        # The SSH channel is demonstrably working here -- the gate script itself
        # ran and reported which assert failed -- so ask the guest directly.
        #
        # The block below this one only runs for labels starting "installed",
        # and it exists for the case where SSH is dead. The desktop gate's label
        # is "PLM login did not reach the desktop", so nothing was collected for
        # the one failure that has blocked the x86 release train since
        # 2026-08-23: every run said "kwin_wayland not running under moosci" and
        # nothing whatsoever about why.
        try:
            _code, dout, derr = ssh_exec(diagnose, (), 180)
            text = (dout or "") + (("\n=== stderr ===\n" + derr) if derr else "")
        except (subprocess.TimeoutExpired, OSError) as error:
            text = f"diagnosis could not run: {error}\n"
        (evidence / "session-failure-diagnosis.txt").write_text(
            text, encoding="utf-8")
        # Print it, do not merely archive it. An artifact nobody downloads is
        # the same blind failure with extra steps.
        print(f"=== session failure diagnosis ===\n{text}", file=sys.stderr)

    if label.startswith("installed") or label.startswith("PLM login"):
        # Keep the gate's own last output: its stderr stage markers name the
        # exact assert that failed, which the one-line FATAL cannot carry.
        (evidence / "installed-gate-last-output.txt").write_text(
            f"=== last stdout ===\n{out}\n=== last stderr ===\n{err}\n",
            encoding="utf-8")
        # The SSH gate died. Record WHY through QGA (which works even when
        # sshd does not): unit state, listen state and the fixture's own log.
        diag = ("echo '=== whoami ==='; id;"
                "echo '=== sshd binary ==='; ls -la /usr/sbin/sshd 2>&1;"
                "echo '=== sshd unit file ==='; ls -la /usr/lib/systemd/system/sshd.service 2>&1;"
                "echo '=== fixture unit file ===';"
                "ls -la /usr/lib/systemd/system/moos-ci-runtime-proof.service 2>&1;"
                "echo '=== wants symlinks ===';"
                "ls -la /etc/systemd/system/multi-user.target.wants/ 2>&1;"
                "echo '=== fixture wants link ===';"
                "readlink /etc/systemd/system/multi-user.target.wants/moos-ci-runtime-proof.service 2>&1;"
                "echo '=== fixture started (invocation marker) ===';"
                "ls /run/systemd/units/ 2>&1 | grep -aE 'moos-ci|sshd|firewalld' || echo none-of-moos-ci/sshd/firewalld-ever-started;"
                "echo '=== physical deployments ==='; ls -la /ostree/deploy/default/deploy/ 2>&1;"
                "echo '=== physical fixture symlink ===';"
                "ls -la /ostree/deploy/default/deploy/*/etc/systemd/system/multi-user.target.wants/moos-ci-runtime-proof.service 2>&1;"
                "echo '=== physical fixture preset ===';"
                "cat /ostree/deploy/default/deploy/*/etc/systemd/system-preset/90-moos-ci-runtime-proof.preset 2>&1;"
                "echo '=== fixture systemctl view ===';"
                "/usr/bin/systemctl is-enabled moos-ci-runtime-proof.service 2>&1;"
                "/usr/bin/systemctl status moos-ci-runtime-proof.service --no-pager 2>&1 | head -12;"
                "echo '=== sshd keys dir ==='; ls -la /etc/ssh/ 2>&1 | head -8;"
                "echo '=== auth keys ==='; ls -la /var/home/moosci/.ssh/ /home/moosci/.ssh/ 2>&1;"
                "echo '=== auth key labels ==='; ls -Z /var/home/moosci/.ssh/ 2>&1;"
                "echo '=== ci user ==='; id moosci 2>&1;"
                "echo '=== expected label ==='; matchpathcon /var/home/moosci/.ssh/authorized_keys 2>&1;"
                "echo '=== firewall zones ===';"
                "/usr/bin/firewall-cmd --get-active-zones 2>&1 | head -5;"
                "echo '=== selinux ==='; getenforce 2>&1;"
                "ausearch -m avc -ts recent 2>&1 | tail -n 20 || dmesg 2>/dev/null | grep -iE 'avc|denied' | tail -n 15;"
                "echo '=== sshd try ==='; /usr/sbin/sshd -t 2>&1;"
                "echo '=== kernel marker ==='; cat /proc/cmdline")
        try:
            probe = request({
                "execute": "guest-exec",
                "arguments": {
                    "path": "/usr/bin/bash", "arg": ["-c", diag],
                    "capture-output": True,
                },
            }, timeout=15)
            pid = probe.get("pid")
            if pid:
                for _ in range(20):
                    time.sleep(1)
                    poll = request({"execute": "guest-exec-status",
                                    "arguments": {"pid": pid}}, timeout=10)
                    if poll.get("exited"):
                        import base64 as _b64
                        raw = poll.get("out-data", "")
                        (evidence / "ssh-failure-diagnosis.txt").write_text(
                            _b64.b64decode(raw).decode("utf-8", "replace"),
                            encoding="utf-8")
                        break
        except (OSError, RuntimeError, ValueError) as error:
            (evidence / "ssh-failure-diagnosis.txt").write_text(
                f"diagnostic failed: {error}\nlast ssh error: {last}\n",
                encoding="utf-8")
    raise SystemExit(f"ISO INSTALL FATAL: {label}: {last}")


def hmp(commands, label=""):
    """Send HMP commands AND read what QEMU says back.

    This used to send every command in one write and close the socket without
    reading a single byte of the reply. Nothing anywhere checked that QEMU had
    accepted the command, so an unknown command, a rejected argument, or a
    monitor that was not in a state to execute anything all looked exactly like
    success -- and the only visible consequence was a login that silently never
    happened, reported fifteen minutes later as "kwin_wayland not running".

    Runs 34167769770, 34170891110 and 34187614662 sent `sendkey shift`,
    `sendkey spc` and (in the last) `mouse_move`, and in all three the greeter's
    clock never moved and no session for uid 1000 was ever created. Whether
    those events were injected at all was never established, because the answer
    was thrown away. It is now returned, recorded, and checked.
    """
    replies = []
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(5)
        client.connect(monitor)
        try:
            client.recv(4096)          # banner
        except socket.timeout:
            pass
        for command in commands:
            client.sendall((command + "\n").encode())
            # Read the reply before moving on. This also guarantees QEMU has
            # processed the command before the socket is torn down.
            time.sleep(0.2)
            try:
                replies.append(command + " -> "
                               + client.recv(8192).decode("utf-8", "replace"))
            except socket.timeout:
                replies.append(command + " -> (no reply within 5s)")
    text = "\n".join(replies)
    # QEMU answers an unusable command in prose on the same channel; surface it
    # rather than letting it scroll past inside a password-typing loop.
    lowered = text.lower()
    for marker in ("invalid", "unknown command", "error", "not found"):
        if marker in lowered:
            print(f"hmp{(' ' + label) if label else ''}: QEMU rejected something:"
                  f"\n{text}", file=sys.stderr)
            break
    return text


def capture(path):
    log = evidence / f"{path.stem}-capture.log"
    windows = evidence / f"{path.stem}-windows.txt"
    # Capture only — do not inject keys here. Waking PLM's idle clock (or
    # focusing a desktop window) belongs to the caller; a blind `sendkey shift`
    # was measured leaving the MoOS idle clock painted, and a space here would
    # risk activating the focused app during post-login screenshots.
    tree = subprocess.run(
        ["xwininfo", "-display", os.environ["DISPLAY"], "-root", "-tree"],
        text=True, capture_output=True, check=False,
    )
    windows.write_text(tree.stdout + tree.stderr, encoding="utf-8")
    window = subprocess.run(
        ["xwininfo", "-display", os.environ["DISPLAY"], "-name",
         os.environ["MOOS_QEMU_GTK_WINDOW_TITLE"], "-int"],
        text=True, capture_output=True, check=False,
    )
    match = re.search(r"Window id:\s+(\d+)", window.stdout)
    if window.returncode != 0 or not match:
        log.write_text(
            f"xwininfo rc={window.returncode}\n{window.stdout}{window.stderr}",
            encoding="utf-8",
        )
        raise SystemExit(f"ISO INSTALL FATAL: QEMU window was not found: {path.name}")
    result = subprocess.run(
        ["import", "-silent", "-display", os.environ["DISPLAY"],
         "-window", match.group(1), str(path)],
        text=True, capture_output=True, timeout=30, check=False,
    )
    log.write_text(
        f"rc={result.returncode}\n{result.stdout}{result.stderr}", encoding="utf-8"
    )
    if result.returncode != 0 or not path.is_file() or not path.stat().st_size:
        raise SystemExit(f"ISO INSTALL FATAL: mapped GTK capture failed: {path.name}")


def frame_changed(before, after, threshold=2.5):
    """Mean absolute per-channel pixel difference between two P6 PPM frames,
    sampled every 32nd pixel for speed. True when the guest screen visibly
    changed (e.g. an app mapped a window); cursor blinks and clock ticks stay
    far below the threshold."""

    def load(path):
        data = path.read_bytes()
        tokens = []
        pos = 0
        while len(tokens) < 4:
            while pos < len(data) and data[pos:pos + 1] in b" \t\r\n":
                pos += 1
            if data[pos:pos + 1] == b"#":
                end = data.find(b"\n", pos)
                if end < 0:
                    raise ValueError("unterminated PPM comment")
                pos = end + 1
                continue
            end = pos
            while end < len(data) and data[end:end + 1] not in b" \t\r\n":
                end += 1
            tokens.append(data[pos:end])
            pos = end
        if tokens[0] != b"P6":
            raise ValueError("frame gate accepts binary P6 PPM only")
        if data[pos:pos + 1] in b" \t\r\n":
            pos += 1
        return data[pos:]

    a, b = load(before), load(after)
    if len(a) != len(b):
        return True
    step = 3 * 32
    total = 0
    count = 0
    for i in range(0, len(a), step):
        total += abs(a[i] - b[i])
        count += 1
    return (total / count) > threshold if count else False


runtime = r'''
set -euo pipefail
expected="$1"
stage() { printf 'gate: %s\n' "$*" >&2; }
! grep -qw rd.live.image /proc/cmdline
stage passed live-boot-check
. /etc/os-release
[ "${ID:-}" = moos ]
[ "$(uname -m)" = x86_64 ]
[ -e /etc/moos-firstboot-done ]
[ ! -e /etc/moos-setup.conf ]
id moosci >/dev/null
stage passed identity
for unit in graphical.target display-manager.service plasmalogin.service NetworkManager.service qemu-guest-agent.service; do
    state="$(systemctl is-active "$unit" 2>&1 || true)"
    stage "unit $unit=$state"
    [ "$state" = active ] || exit 1
done
stage passed system-services
deployed_origin() {
    local origins=()
    shopt -s nullglob
    origins=(/ostree/deploy/*/deploy/*.origin)
    shopt -u nullglob
    [ "${#origins[@]}" -eq 1 ] || return 1
    sed -n 's/^container-image-reference=//p' "${origins[0]}"
}
origin="$(deployed_origin || true)"
stage "origin=[$origin]"
[ "$origin" = "ostree-image-signed:docker://${expected}" ] || {
    stage "origins dir: $(ls -la /ostree/deploy/default/deploy/ 2>&1 | tr '\n' ';')"
    exit 1
}
stage passed signed-origin
[ "$(systemctl is-enabled moos-flatpak-init.service 2>/dev/null || true)" = enabled ]
[ "$(systemctl is-enabled flatpak-add-fedora-repos.service 2>/dev/null || true)" = masked ]
[ "$(systemctl show -p ActiveState --value moos-flatpak-init.service 2>/dev/null || true)" = active ]
[ "$(systemctl show -p Result --value moos-flatpak-init.service 2>/dev/null || true)" = success ]
[ -s /var/lib/flatpak/repo/config ]
[ -s /var/lib/flatpak/repo/flathub.trustedkeys.gpg ]
[ "$(flatpak config --system --get extra-languages)" = 'ar;en;de' ]
store_remotes="$(flatpak remotes --system --show-disabled --columns=name)"
[ "$store_remotes" = flathub ]
store_details="$(flatpak remotes --system --show-disabled --columns=name,url,options)"
grep -Fx $'flathub\thttps://dl.flathub.org/repo/' <<<"$store_details" >/dev/null
grep -q '^gpg-verify=true$' /var/lib/flatpak/repo/config
stage passed store-initialized
failed="$(systemctl --failed --no-legend --plain)"
[ -z "$failed" ]
for app in moai moos-store moos-update moos-rollback moos-settings moplayer mo-pc-remote; do
    command -v "$app" >/dev/null
done
printf 'boot=installed\nidentity=%s\nuser=moosci\ngraphical=active\ndisplay-manager=active\norigin=%s\nfailed-units=0\n' \
    "$PRETTY_NAME" "$expected"
efi_auto="$(systemctl show -p ActiveState -p SubState efi.automount 2>&1 | tr '\n' ' ' || true)"
stage "efi.automount=[$efi_auto]"
esp_mnt="$(findmnt -n -o TARGET,SOURCE,FSTYPE /boot/efi 2>&1 || true)"
stage "boot/efi=[$esp_mnt]"
fstab_lines="$(awk 'NF && $0 !~ /^[[:space:]]*#/ { print }' /etc/fstab 2>/dev/null || true)"
stage "fstab=[$fstab_lines]"
printf 'efi-automount=[%s]\nboot-efi=[%s]\nfstab=%s\n' \
    "$efi_auto" "$esp_mnt" "$fstab_lines"
'''

wait_qga()
first = gate_until(runtime, [expected], 1000, "installed first boot never became healthy")
(evidence / "installed-first-boot.txt").write_text(first)

# A fresh install can start plasmalogin before AccountsService publishes the
# first user, leaving the greeter on wallpaper-only — the exact state
# moos-firstboot's synchronous CacheUser defends against (its comment), which
# run 33935553129's login capture showed live, and a bare greeter restart did
# not clear (run 33940385748's capture). Inspect AccountsService, re-cache the
# user explicitly, then restart the greeter so it re-reads the model.
# THIS STEP ASSERTED NOTHING FOR AS LONG AS IT HAS EXISTED.
#
# It was a bare sequence of echo/busctl/systemctl ending in `sleep 10`, so it
# ALWAYS exited 0: `gate_until` passed it on the first attempt every time,
# whatever AccountsService actually said, and the return value was discarded so
# nothing it saw was ever written down. A step whose entire purpose is to prove
# the greeter has a user to offer could not fail and left no record.
#
# That is on the critical path. If AccountsService does not publish moosci, PLM
# comes up with no user, shows its clock page with no password field, and every
# keystroke after this goes nowhere -- which is exactly what runs 34160471709,
# 34164335024, 34167769770 and 34170891110 did, each ending 15 minutes later on
# the unrelated-sounding "kwin_wayland not running under moosci".
#
# It now asserts, and its output is kept.
probes = r"""
set -uo pipefail
echo "=== accounts-daemon ==="
systemctl is-active accounts-daemon.service 2>&1
echo "=== published users ==="
ls -la /var/lib/AccountsService/users/ 2>&1
echo "=== CacheUser ==="
busctl call org.freedesktop.Accounts /org/freedesktop/Accounts \
    org.freedesktop.Accounts CacheUser s moosci 2>&1
echo "=== FindUserByName ==="
found="$(busctl call org.freedesktop.Accounts /org/freedesktop/Accounts \
    org.freedesktop.Accounts FindUserByName s moosci 2>&1)"
echo "$found"
# A published user answers with an object path, e.g. o "/org/freedesktop/Accounts/User1000".
case "$found" in
    *"/org/freedesktop/Accounts/User"*) ;;
    *) echo "FATAL: AccountsService does not publish moosci; the greeter will" \
            "have no user to offer and no password field to type into" >&2
       exit 1 ;;
esac
echo "=== restarting the greeter so it re-reads the user model ==="
systemctl --no-block restart plasmalogin.service
# NOT `sleep 10`. Wait for the greeter to actually be back: its own Wayland
# session must exist again, or the keystrokes below land on nothing.
for _ in $(seq 1 60); do
    sleep 1
    systemctl is-active --quiet plasmalogin.service || continue
    pgrep -u plasmalogin -f startplasma-login-wayland >/dev/null 2>&1 || continue
    echo "=== greeter is back up ==="
    exit 0
done
echo "FATAL: the greeter did not come back within 60s of the restart" >&2
exit 1
"""
accounts_out = gate_until(probes, [], 180, "AccountsService probe/repair failed")
(evidence / "accounts-probe.txt").write_text(accounts_out, encoding="utf-8")
print(accounts_out, end="")

# Wake Plasma Login Manager's idle clock page and capture the actual password
# surface before interaction. Only a lowercase/digit disposable password is used,
# so HMP never needs layout-dependent punctuation.
#
# Measured 2026-09-07 on the exact installed ISO proof: `sendkey shift` alone
# left the MoOS idle clock painted (screendump still showed time+date, no
# password field), so the typed password never reached PAM and the desktop gate
# timed out on `kwin_wayland not running under moosci`. Plasma Login Manager's
# ShowClock idle dismisses on a real key or pointer movement — match the ARM
# qcow2 gate (shift then space) and keep virtio keyboard + tablet attached so
# those events have a guest input device.
def session_for_uid(uid="1000"):
    """Has logind actually opened a session for the CI user yet?

    This is the only honest success signal for "the password was accepted":
    kwin and plasmashell come later, and their absence is what every failed run
    has reported instead of the login itself.
    """
    code, out, _ = ssh_exec(
        "loginctl list-sessions --no-legend 2>/dev/null "
        "| awk '$2==\"" + uid + "\" {print $1}'; exit 0")
    return code == 0 and out.strip() != ""


# WAKE, TYPE, THEN CHECK -- and try again rather than assume.
#
# Keys alone provably do not dismiss the clock. Runs 34167769770 and
# 34170891110 both carried `sendkey shift` + `sendkey spc` with a virtio
# keyboard attached, and both login captures show the clock still painted; the
# second run's shot taken 15 minutes later shows the same page with the time
# advanced, so the greeter never left it.
#
# A virtio TABLET is attached for exactly this and was never used. PLM's idle
# page dismisses on a real key OR pointer movement, so this sends both: keys,
# then absolute pointer motion to two different points (one move to the same
# spot twice is not motion).
#
# Each attempt captures its own screenshot, so a future failure shows what the
# screen looked like on every try rather than only the first.
# What input devices does QEMU actually believe it has? `mouse_move` acts on
# the CURRENTLY SELECTED mouse, and with no usable pointer it does nothing at
# all -- silently, until now.
input_state = hmp(["info status", "info mice", "info chardev"], label="input-state")
(evidence / "qemu-input-state.txt").write_text(input_state, encoding="utf-8")
print("=== QEMU input state ===\n" + input_state)

logged_in = False
for attempt in range(1, 4):
    wake = hmp(["sendkey shift", "sendkey spc",
                 "mouse_move 320 240", "mouse_move 360 280"],
                label=f"wake-{attempt}")
    (evidence / f"hmp-wake-attempt{attempt}.txt").write_text(wake, encoding="utf-8")
    time.sleep(2)
    login_frame = evidence / f"installed-login-attempt{attempt}.ppm"
    capture(login_frame)
    if attempt == 1:
        # Keep the exact first pre-authentication picture under the historical
        # name too. After PAM accepts the password, logind can publish a session
        # while the desktop is still painting; that is a different surface.
        (evidence / "installed-login.ppm").write_bytes(login_frame.read_bytes())
        for suffix in ("-capture.log", "-windows.txt"):
            (evidence / f"installed-login{suffix}").write_bytes(
                (evidence / f"{login_frame.stem}{suffix}").read_bytes())
        (evidence / "installed-login-source.txt").write_text(
            f"alias-of={login_frame.name}\nphase=pre-authentication\n",
            encoding="utf-8")
    # Empty the field before typing. Run 34650456175 sent the correct
    # 20-character password on all three attempts and PAM rejected it every
    # time. When PLM is already on its password page there is no idle clock to
    # swallow the wake, so the wake's `sendkey spc` is typed INTO the focused
    # field, which is exactly that failure. Select-all + backspace is a no-op
    # on an empty field and on the clock page alike.
    typed = hmp(["sendkey ctrl-a", "sendkey backspace",
                 *(f"sendkey {char}" for char in password), "sendkey ret"],
                label=f"type-{attempt}")
    (evidence / f"hmp-type-attempt{attempt}.txt").write_text(typed, encoding="utf-8")
    for _ in range(12):
        time.sleep(5)
        if session_for_uid():
            logged_in = True
            break
    if logged_in:
        print(f"login: logind opened a session for uid 1000 on attempt {attempt}")
        break
    print(f"login: no session for uid 1000 after attempt {attempt}; retrying",
          file=sys.stderr)

if not logged_in:
    print("login: no session for uid 1000 after 3 attempts -- the desktop gate "
          "below will now say what the guest looks like", file=sys.stderr)

desktop = r'''
set -euo pipefail
id moosci >/dev/null
uid="$(id -u moosci)"
stage() { printf 'desk: %s\n' "$*" >&2; }
stage "uid=$uid"
# Single-shot checks: gate_until re-runs this whole script every few seconds,
# so no internal waits — a long loop would outlive the 60s ssh window.
pgrep -u "$uid" -x kwin_wayland || { stage "kwin_wayland not running under moosci"; exit 1; }
stage kwin-active
pgrep -u "$uid" -x plasmashell || { stage "plasmashell not running under moosci"; exit 1; }
stage plasmashell-active
env XDG_RUNTIME_DIR="/run/user/${uid}" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/${uid}/bus" \
    systemctl --user is-active plasma-workspace.target
user_failed="$(env XDG_RUNTIME_DIR="/run/user/${uid}" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/${uid}/bus" \
    systemctl --user --failed --no-legend --plain)"
[ -z "$user_failed" ]
printf 'login=plasma-login-manager\ndesktop=usable\nkwin=active\nplasmashell=active\nuser-failed-units=0\n'
'''
# What to ask the guest when the desktop never appears. Everything here is
# read-only and bounded; it runs once, after the 900s gate has already given up.
desktop_diagnosis = r'''
set +e
uid="$(id -u moosci 2>/dev/null)"
echo "=== who is logged in ==="
loginctl list-sessions --no-legend 2>&1
for s in $(loginctl list-sessions --no-legend 2>/dev/null | awk '{print $1}'); do
    echo "--- session $s ---"
    loginctl show-session "$s" -p Id -p User -p Name -p Type -p Class -p Active -p State -p Display 2>&1
done
echo "=== does AccountsService publish the CI user? ==="
systemctl is-active accounts-daemon.service 2>&1
ls -la /var/lib/AccountsService/users/ 2>&1
busctl call org.freedesktop.Accounts /org/freedesktop/Accounts \
    org.freedesktop.Accounts FindUserByName s moosci 2>&1
echo "=== the greeter ==="
systemctl status plasmalogin.service --no-pager --full 2>&1 | head -n 25
echo "=== greeter journal ==="
journalctl -b -u plasmalogin.service --no-pager -o short-monotonic 2>&1 | tail -n 60
echo "=== system units that failed ==="
systemctl list-units --state=failed --no-legend --no-pager 2>&1
echo "=== the user manager for moosci ==="
systemctl status "user@${uid}.service" --no-pager --full 2>&1 | head -n 20
echo "=== moosci session journal (this is where kwin says why it died) ==="
journalctl -b _UID="${uid}" --no-pager -o short-monotonic 2>&1 | tail -n 120
echo "=== moosci user units ==="
/usr/sbin/runuser -u moosci -- env XDG_RUNTIME_DIR="/run/user/${uid}" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/${uid}/bus" \
    systemctl --user list-units --state=failed --no-legend --no-pager 2>&1
/usr/sbin/runuser -u moosci -- env XDG_RUNTIME_DIR="/run/user/${uid}" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/${uid}/bus" \
    systemctl --user status plasma-kwin_wayland.service --no-pager --full 2>&1 | head -n 30
echo "=== runtime dir (is there a wayland socket at all?) ==="
ls -la "/run/user/${uid}" 2>&1 | head -n 25
echo "=== what the session had to render on ==="
ls -la /dev/dri 2>&1
# THE OTHER HALF OF "no input reached the greeter". QEMU can accept a sendkey
# and the guest can still ignore it: an input device that is not attached to
# seat0, or that the compositor never opened, produces exactly the same
# symptom -- a greeter that renders and never responds.
echo "=== does seat0 own the input devices? ==="
loginctl seat-status seat0 --no-pager 2>&1 | head -n 40
echo "=== input devices the kernel exposes ==="
ls -l /dev/input/ 2>&1
cat /proc/bus/input/devices 2>&1 | head -n 60
echo "=== udev seat tags for the virtio input devices ==="
for dev in /dev/input/event*; do
    printf -- '--- %s\n' "$dev"
    udevadm info --query=property --name="$dev" 2>&1 \
        | grep -E 'ID_SEAT|ID_INPUT|TAGS|DEVPATH|NAME' || true
done
echo "=== what the greeter compositor said about input ==="
journalctl -b _UID=967 --no-pager -o short-monotonic 2>&1 \
    | grep -iE 'libinput|input|seat|keyboard|pointer|tablet' | tail -n 40
echo "=== processes owned by moosci ==="
ps -u moosci -o pid=,comm=,args= --sort=pid 2>&1 | head -n 40
echo "=== kernel graphics/drm messages ==="
dmesg 2>/dev/null | grep -iE "drm|virtio|render|gpu" | tail -n 25
echo "=== selinux denials ==="
getenforce 2>&1
ausearch -m avc -ts recent 2>&1 | tail -n 25
exit 0
'''

desktop_out = gate_until(desktop, [], 900, "PLM login did not reach the desktop",
                         diagnose=desktop_diagnosis, desktop_user=True)
(evidence / "desktop-session.txt").write_text(desktop_out)

open_app = r'''
set -euo pipefail
label="$1"
shift
uid="$(id -u moosci)"
runtime="/run/user/${uid}"
as_user() {
    env HOME=/var/home/moosci XDG_RUNTIME_DIR="$runtime" \
        DBUS_SESSION_BUS_ADDRESS="unix:path=${runtime}/bus" "$@"
}
opened="$(as_user moai-open "$@")"
unit="$(sed -n 's/.*unit \([^)]*\)).*/\1/p' <<<"$opened")"
[ -n "$unit" ]
for _ in $(seq 1 90); do
    if as_user systemctl --user is-active --quiet "$unit"; then
        printf '%s=%s\nunit=%s\n' "$label" opened "$unit"
        exit 0
    fi
    sleep 1
done
exit 1
'''

close_app = r'''
set -euo pipefail
unit="$1"
uid="$(id -u moosci)"
runtime="/run/user/${uid}"
for _ in $(seq 1 45); do
    if ! env HOME=/var/home/moosci XDG_RUNTIME_DIR="$runtime" \
        DBUS_SESSION_BUS_ADDRESS="unix:path=${runtime}/bus" \
        systemctl --user is-active --quiet "$unit"; then
        exit 0
    fi
    sleep 1
done
exit 1
'''

# A page that opens INSIDE System Settings is proven by its own module, not by a window:
# System Settings maps a window with an error page for a module that failed to load, and
# moos-settings opens the stock page instead when a MoOS module is missing, so "a window
# mapped" would pass both. The shared backend logs `MOOS_KCM_READY <module>` once the page
# was really constructed (the image build's load gate requires the same line). Root reads it
# by field: `journalctl --user-unit` also matches the CALLER's uid (0 here) and finds
# nothing, and `journalctl --user` as moosci needs per-user journal files, which journald
# keeps only on persistent storage — both measured in a systemd container, 2026-09-25.
# Captured first, matched second (AGENTS.md: `| grep -q` under pipefail lies), and matched
# as a whole line — Qt's journald form or its stderr form — so kcm_moos never passes on
# kcm_moos_update's line.
kcm_ready = r'''
set -euo pipefail
unit="$1"
module="$2"
case "$unit" in *.service) ;; *) unit="${unit}.service" ;; esac
uid="$(id -u moosci)"
log="$(journalctl -b --no-pager -o cat _SYSTEMD_USER_UNIT="$unit" _UID="$uid" 2>/dev/null || true)"
while IFS= read -r line; do
    case "$line" in
        "MOOS_KCM_READY ${module}"|*": MOOS_KCM_READY ${module}")
            printf '%s=ready\n' "$module"
            exit 0
            ;;
    esac
done <<<"$log"
printf '%s did not report ready in %s\n' "$module" "$unit" >&2
exit 1
'''

app_specs = (
    ("dolphin", "dolphin"),
    ("konsole", "konsole"),
    ("moos-settings", "moos-settings"),
    ("mo-ai", "moai"),
    ("mo-store", "moos-store"),
    ("updater", "moos-update"),
    ("recovery", "moos-rollback"),
    # The retired theme window's launcher: it now opens MoOS Themes, the
    # kcm_moos_appearance page of System Settings, and is held to that module below.
    ("themes", "moos-theme-picker"),
    ("moplayer", "moplayer"),
    ("mo-pc-remote", "mo-pc-remote"),
)
settings_modules = {"themes": "kcm_moos_appearance"}
app_proof = []
probe = evidence / "window-probe.ppm"


def wait_for_window(label, tag, seconds=90):
    """Poll captures until the guest screen visibly differs from the pre-open
    baseline, proving the app mapped a window. A running unit with no window
    is a real product failure, failed loudly here instead of sending Alt-F4
    into the void."""
    baseline = Path(f"/tmp/moos-iso-baseline-{label}-{tag}.ppm")
    capture(baseline)
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        capture(probe)
        if frame_changed(baseline, probe):
            print(f"{label} {tag}: window mapped", file=sys.stderr)
            return
        time.sleep(3)
    raise SystemExit(
        f"ISO INSTALL FATAL: {label} {tag} opened a unit but never mapped a window")


def start_close_resends(stop, label, tag):
    """Re-send Alt-F4 every 5s until stop is set. On this profile a slow
    first map can swallow a single blind keystroke, and one shot then fails
    a healthy app; the close_app gate below still requires the unit to
    genuinely exit, so no assertion is weakened."""
    def resend():
        hmp(["sendkey alt-f4"], label=f"{label} {tag} close")
        while not stop.wait(5):
            hmp(["sendkey alt-f4"], label=f"{label} {tag} close")
    thread = threading.Thread(target=resend, daemon=True)
    thread.start()
    return thread


def parse_unit(result, label, previous=""):
    unit = next((line.removeprefix("unit=") for line in result.splitlines()
                 if line.startswith("unit=")), "")
    if not unit:
        raise SystemExit(f"ISO INSTALL FATAL: {label} returned no runtime unit")
    if previous and unit == previous:
        raise SystemExit(f"ISO INSTALL FATAL: {label} reopen did not create a new unit")
    return unit


app_close_diagnosis = r'''
set -eu
unit="$1"
case "$unit" in moai-open-[0-9]*-[0-9]*) ;; *) exit 2 ;; esac
uid="$(id -u)"
export XDG_RUNTIME_DIR="/run/user/${uid}"
export DBUS_SESSION_BUS_ADDRESS="unix:path=${XDG_RUNTIME_DIR}/bus"
query_status=0
python3 - "$unit" <<'INNER_CLOSE' || query_status=$?
import json, os, pathlib, subprocess, sys
unit = sys.argv[1]
query = subprocess.run(
    ["systemctl", "--user", "show", unit, "-p", "LoadState", "-p", "ActiveState",
     "-p", "SubState", "-p", "MainPID", "-p", "ControlGroup", "-p", "Result",
     "-p", "ExecMainStatus", "-p", "ExitType", "-p", "TasksCurrent"],
    capture_output=True, text=True, timeout=10)
properties = dict(line.split("=", 1) for line in query.stdout.splitlines() if "=" in line)
record = {"unit": unit, "query_exit": query.returncode, "properties": properties,
          "stderr": query.stderr[:4096], "tasks": []}
group = properties.get("ControlGroup", "")
prefix = f"/user.slice/user-{os.getuid()}.slice/user@{os.getuid()}.service/"
if group.startswith(prefix) and ".." not in pathlib.PurePosixPath(group).parts:
    path = pathlib.Path("/sys/fs/cgroup") / group.lstrip("/") / "cgroup.procs"
    try:
        with path.open() as stream:
            pids = stream.read(16384).split()[:32]
        for pid in pids:
            try:
                proc = pathlib.Path("/proc") / str(int(pid))
                fields = dict(line.split(":", 1) for line in (proc / "status").read_text().splitlines()
                              if ":" in line)
                record["tasks"].append({"pid": int(pid), "name": fields.get("Name", "").strip(),
                                        "parent": fields.get("PPid", "").strip(),
                                        "state": fields.get("State", "").strip(),
                                        "executable": os.readlink(proc / "exe")})
            except (OSError, ValueError) as error:
                record["tasks"].append({"pid": pid, "read_error": str(error)})
    except OSError as error:
        record["cgroup_read_error"] = str(error)
elif group:
    record["cgroup_refused"] = "outside the authenticated fixture user's manager"
print(json.dumps(record, indent=2))
if query.returncode:
    raise SystemExit(query.returncode)
INNER_CLOSE
journal_status=0
journalctl --user -b --no-pager -n 40 -o cat -u "$unit" || journal_status=$?
[ "$query_status" -eq 0 ] || exit "$query_status"
exit "$journal_status"
'''


def collect_app_close_diagnostics(unit, label, tag):
    """Observe only after the close deadline and after input resends stop.

    A cgroup can retain a helper after its window leaves. Conversely, an active
    window may never have received the close. Preserve both facts without
    stopping a process, changing the timeout or turning either failure green.
    """
    name = f"installed-app-{label}-{tag}-close-failed"
    try:
        capture(evidence / (name + ".ppm"))
    except (Exception, SystemExit) as error:
        print(f"(app-close failure capture unavailable: {error})", file=sys.stderr)
    try:
        code, out, err = ssh_exec(app_close_diagnosis, [unit], 30, desktop_user=True)
        text = f"diagnosis-exit={code}\n{out}\n=== stderr ===\n{err}"
    except (subprocess.TimeoutExpired, OSError) as error:
        text = f"app-close diagnosis unavailable: {error}\n"
    (evidence / (name + ".txt")).write_text(text, encoding="utf-8")
    print(f"=== {label} {tag} close diagnosis ===\n{text}", file=sys.stderr)


@contextlib.contextmanager
def observe_app_close(unit, label, tag):
    stop = threading.Event()
    thread = start_close_resends(stop, label, tag)
    failure = None
    try:
        yield
    except SystemExit as error:
        failure = error
    finally:
        stop.set()
        thread.join()
    if failure is not None:
        try:
            collect_app_close_diagnostics(unit, label, tag)
        except (Exception, SystemExit) as error:
            print(f"(app-close diagnosis unavailable: {error})", file=sys.stderr)
        raise failure


for label, executable in app_specs:
    first = gate_until(open_app, [label, executable], 150, f"{label} did not open",
                       desktop_user=True)
    unit = parse_unit(first, label)
    wait_for_window(label, "open")
    module = settings_modules.get(label)
    if module:
        gate_until(kcm_ready, [unit, module], 60, f"{label} opened a window but not {module}")
    capture(evidence / ("installed-app-" + label + ".ppm"))
    with observe_app_close(unit, label, "open"):
        gate_until(close_app, [unit], 75, f"{label} did not close", desktop_user=True)

    second = gate_until(open_app, [label, executable], 150, f"{label} did not reopen",
                        desktop_user=True)
    second_unit = parse_unit(second, label, previous=unit)
    wait_for_window(label, "reopen")
    if module:
        gate_until(kcm_ready, [second_unit, module], 60,
                   f"reopened {label} opened a window but not {module}")
    if label == app_specs[-1][0]:
        capture(evidence / "installed-desktop-apps.ppm")
    with observe_app_close(second_unit, label, "reopen"):
        gate_until(close_app, [second_unit], 75, f"reopened {label} did not close",
                   desktop_user=True)
    app_proof.append(f"{label}=opened-closed-reopened")
    if module:
        app_proof.append(f"{label}-module={module}")

user_health = r'''
set -euo pipefail
uid="$(id -u)"
runtime="/run/user/${uid}"
failed="$(env XDG_RUNTIME_DIR="$runtime" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=${runtime}/bus" \
    systemctl --user --failed --no-legend --plain)"
if [ -n "$failed" ]; then
    printf 'Failed user units after app smoke:\n%s\n' "$failed"
    exit 1
fi
'''
gate_until(user_health, [], 60, "first-party app smoke left failed user units",
           desktop_user=True)
(evidence / "app-smoke.txt").write_text("\n".join(app_proof) + "\n")

code, boot_id, error = ssh_exec("cat /proc/sys/kernel/random/boot_id")
if code != 0:
    raise SystemExit(f"ISO INSTALL FATAL: cannot read first boot id: {error}")
boot_id = boot_id.strip()
try:
    request({"execute": "guest-shutdown", "arguments": {"mode": "reboot"}}, timeout=3)
except (OSError, RuntimeError, socket.timeout):
    pass
# Everything from here on is the SECOND boot, reached through the forward that no
# pre-reboot connection ever touched (see where the two forwards are reserved).
first_boot_ssh_port = ssh_port
ssh_port = ssh_port_after_reboot

# The monitor/QEMU process persists across this real guest reboot. Require BOTH
# independent channels to observe the new kernel: QGA proves its stream was
# resynchronised after the reboot, while SSH proves the actual runtime-proof
# path users and the QCOW2 gates rely on is alive. Never substitute one for the
# other: run 35091031129 reached a second login on serial but SSH stalled before
# its banner, and the old one-channel loop could not say which side was broken.
deadline = time.monotonic() + 1000
last_reboot_error = "SSH has not returned after reboot"
qga_boot_id = ""
ssh_boot_id = ""
while time.monotonic() < deadline:
    if not alive():
        raise SystemExit("ISO INSTALL FATAL: QEMU exited during installed reboot")
    try:
        code, current, error = qga_exec("cat /proc/sys/kernel/random/boot_id", timeout=20)
        if code == 0 and current.strip() and current.strip() != boot_id:
            qga_boot_id = current.strip()
    except (OSError, ValueError, RuntimeError, KeyError, socket.timeout) as error:
        last_reboot_error = f"QGA: {error}"
    try:
        # Do not gate SSH behind QGA. A stale QGA reply once hid a successful
        # second kernel boot (run 34811868497), so both probes run independently.
        code, current, error = ssh_exec("cat /proc/sys/kernel/random/boot_id", timeout=20)
        if code == 0 and current.strip() and current.strip() != boot_id:
            ssh_boot_id = current.strip()
        if not ssh_boot_id:
            last_reboot_error = error.strip() if code else "SSH kernel boot id unchanged"
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        last_reboot_error = f"SSH: {error}"
    if qga_boot_id and ssh_boot_id:
        if qga_boot_id != ssh_boot_id:
            raise SystemExit(
                "ISO INSTALL FATAL: QGA and SSH observed different second boot ids: "
                f"qga={qga_boot_id} ssh={ssh_boot_id}")
        break
    time.sleep(5)
else:
    # Both forwards lead to the same sshd. If the first-boot forward answers where the fresh
    # one does not (or neither does), the next reader knows which side to look at.
    ssh_port = first_boot_ssh_port
    try:
        code, current, error = ssh_exec("cat /proc/sys/kernel/random/boot_id", timeout=20)
        old_forward = (f"answered with boot id {current.strip()}" if code == 0
                       else f"failed: {error.strip() or code}")
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        old_forward = f"failed: {error}"
    (evidence / "reboot-channel-error.txt").write_text(
        f"fresh forward (second boot): {last_reboot_error}\n"
        f"first-boot forward, probed once afterwards: {old_forward}\n")
    try:
        _code, diag_out, diag_err = qga_exec(
            "echo '=== boot id ==='; cat /proc/sys/kernel/random/boot_id; "
            "echo '=== proof unit ==='; systemctl status moos-ci-runtime-proof.service --no-pager --full; "
            "echo '=== sshd ==='; systemctl status sshd.service --no-pager --full; "
            "echo '=== listeners ==='; ss -lntp; "
            "echo '=== failed units ==='; systemctl --failed --no-legend --plain; "
            "echo '=== proof journal ==='; journalctl -b -u moos-ci-runtime-proof.service -u sshd.service --no-pager -n 120",
            timeout=90)
        (evidence / "reboot-qga-state.txt").write_text(
            diag_out + (("\n=== stderr ===\n" + diag_err) if diag_err else ""),
            encoding="utf-8")
    except (OSError, ValueError, RuntimeError, KeyError, socket.timeout) as error:
        (evidence / "reboot-qga-state.txt").write_text(
            f"QGA diagnostic failed: {error}\n", encoding="utf-8")
    raise SystemExit(
        "ISO INSTALL FATAL: installed reboot did not become healthy on both "
        f"QGA and SSH: qga={qga_boot_id or 'missing'} "
        f"ssh={ssh_boot_id or 'missing'} last={last_reboot_error}")

wait_qga(120)

# A MEASUREMENT, never a gate: is the first-boot forward alive after the reboot? Run
# 35265328509 answered "alive", which is how the slirp explanation was ruled out for P0.8.
ssh_port = first_boot_ssh_port
try:
    code, current, error = ssh_exec("cat /proc/sys/kernel/random/boot_id", timeout=20)
    old_forward = ("alive" if code == 0 and current.strip() == ssh_boot_id
                   else f"dead: {(error or current).strip() or code}")
except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
    old_forward = f"dead: {error}"
ssh_port = ssh_port_after_reboot
(evidence / "reboot-channel.txt").write_text(
    f"second-boot-forward=fresh\nfresh-forward=alive\nfirst-boot-forward={old_forward}\n")
print(f"reboot channel: fresh forward alive; first-boot forward {old_forward}")

second = gate_until(runtime, [expected], 900, "installed second boot never became healthy")
(evidence / "installed-second-boot.txt").write_text(second + "reboot=clean\n")
try:
    request({"execute": "guest-shutdown", "arguments": {"mode": "powerdown"}}, timeout=3)
except (OSError, RuntimeError, socket.timeout):
    pass
PY

wait_for_poweroff "installed system"

for ppm in "$evidence"/*.ppm; do
    [ -e "$ppm" ] || continue
    png="${ppm%.ppm}.png"
    python3 "$script_dir/assert_visual_frame.py" "$ppm" "ISO install $(basename "$ppm")"
    if command -v magick >/dev/null; then
        magick "$ppm" "$png"
    elif command -v convert >/dev/null; then
        convert "$ppm" "$png"
    else
        echo "ISO INSTALL FATAL: ImageMagick is unavailable" >&2
        exit 2
    fi
    rm -f "$ppm"
    stddev="$(magick "$png" -colorspace gray -format '%[fx:standard_deviation]' info: 2>/dev/null \
        || convert "$png" -colorspace gray -format '%[fx:standard_deviation]' info:)"
    python3 - "$stddev" "$png" <<'PY'
import sys
value = float(sys.argv[1])
if value < 0.01:
    raise SystemExit(f"ISO INSTALL FATAL: visual evidence is blank: {sys.argv[2]} (stddev={value})")
PY
done

qemu-img check "$work/installed.qcow2" | tee "$evidence/installed-qcow2-check.txt"
[ "$(sha256sum "$work/neighbour.raw" | cut -d' ' -f1)" = "$neighbour_sha" ] \
    || { echo "ISO INSTALL FATAL: neighbouring disk changed" >&2; exit 1; }
printf '%s\n' "$neighbour_sha" > "$evidence/preserved-neighbour.sha256"
after_sha="$(sha256sum "$iso" | awk '{print $1}')"
[ "$after_sha" = "$before_sha" ] \
    || { echo "ISO INSTALL FATAL: final ISO changed during install proof" >&2; exit 1; }
printf 'reboot=clean\nsecond-boot=healthy\npoweroff=clean\nfinal-iso-sha256=%s\n' \
    "$after_sha" >> "$evidence/installed-second-boot.txt"
echo "ISO INSTALL PASS: offline install, ISO detached, PLM login, desktop/apps, reboot, poweroff"
