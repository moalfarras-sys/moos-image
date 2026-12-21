#!/usr/bin/env bash
# Install the signed x86-64 MoOS Cloud release from a separate Linux rescue
# system. Use a new disk and the owner's OpenSSH public key.
set -euo pipefail

readonly image='ghcr.io/moalfarras-sys/moos-cloud@sha256:36b30a311b5bbe22c0e36cb55b1772288ce807d4868ae8305c1c7af01a04cad7'
readonly release='44.20261201.1216'
readonly minimum_disk_bytes=$((32 * 1024 * 1024 * 1024))

usage() {
    cat <<'HELP'
Usage: sudo bash install-moos-cloud.sh /dev/NEW_DISK path/to/id_ed25519.pub

Installs MoOS Cloud on a blank x86-64 disk from a separate UEFI Linux system
with SELinux enforcing, Podman, cosign, and OpenSSH. The target disk becomes
the MoOS boot disk. The supplied public key is the key for SSH as root.
HELP
}

die() {
    printf 'MoOS Cloud: %s\n' "$*" >&2
    exit 1
}

if [[ $# -eq 1 && ( $1 == --help || $1 == -h ) ]]; then
    usage
    exit 0
fi
[[ $# -eq 2 ]] || { usage >&2; exit 2; }
[[ $(id -u) == 0 ]] || die 'Run with sudo in the rescue system.'
[[ $(uname -m) == x86_64 ]] || die 'This installer requires x86-64.'
[[ -d /sys/firmware/efi ]] || die 'Boot the rescue system in UEFI mode.'
for tool in blockdev cosign flock getenforce lsblk podman ssh-keygen wipefs; do
    command -v "$tool" >/dev/null || die "Missing required tool: $tool."
done
[[ $(getenforce) == Enforcing ]] || die 'Boot a rescue system with SELinux enforcing.'

disk=$(realpath -e -- "$1") || die 'Target disk does not exist.'
[[ $disk == /dev/* && -b $disk ]] || die 'Target must be a whole block device in /dev.'
key=$2
[[ -f $key && -r $key && ! -L $key ]] || die 'Choose a readable OpenSSH public key file.'
[[ $(stat -c '%s' -- "$key") -le 4096 ]] || die 'Supply only one public key.'
mapfile -t key_lines < "$key"
[[ ${#key_lines[@]} -eq 1 && ${key_lines[0]} =~ ^ssh-ed25519[[:blank:]]+[A-Za-z0-9+/]+={0,2}([[:blank:]].*)?$ ]] \
    || die 'Supply one Ed25519 public key, normally id_ed25519.pub.'
read -r key_type key_bytes _ <<< "${key_lines[0]}"

work=$(mktemp -d)
trap 'rm -f -- "$work/owner.pub" "$work/moos.pub"; rmdir -- "$work"' EXIT
printf '%s %s\n' "$key_type" "$key_bytes" > "$work/owner.pub"
fingerprint=$(ssh-keygen -lf "$work/owner.pub") || die 'Invalid OpenSSH public key.'
cat > "$work/moos.pub" <<'KEY'
-----BEGIN PUBLIC KEY-----
MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEaMlpw08rdzbwwxhBSj8G5B6H2+JF
CAJjRHVlDwzZK2nHs8DSglqhHfZsGGnYZ7WDJO56wGf1li9jtTmlBWNTog==
-----END PUBLIC KEY-----
KEY

validate_target() {
    local topology used signatures device_id holder
    [[ $(lsblk -dnro TYPE -- "$disk") == disk ]] || die 'Choose a whole disk.'
    topology=$(lsblk -nrpo NAME -- "$disk") || die 'Could not inspect disk layout.'
    [[ $topology == "$disk" ]] || die 'Target already has partitions or dependent devices.'
    used=$(lsblk -dnro MOUNTPOINTS -- "$disk") || die 'Could not inspect mounts.'
    [[ -z $used ]] || die 'Target disk is mounted.'
    device_id=$(lsblk -dnro MAJ:MIN -- "$disk") || die 'Could not identify the disk.'
    [[ $device_id =~ ^[0-9]+:[0-9]+$ && -d /sys/dev/block/$device_id/holders ]] \
        || die 'Could not inspect disk holders.'
    for holder in "/sys/dev/block/$device_id/holders/"*; do
        [[ ! -e $holder ]] || die 'Another device is using the target disk.'
    done
    signatures=$(wipefs --no-act --noheadings -- "$disk") || die 'Could not inspect disk signatures.'
    [[ -z $signatures ]] || die 'Target is not blank. Choose a new disk.'
    [[ $(blockdev --getro "$disk") == 0 ]] || die 'Target disk is read-only.'
    [[ $(blockdev --getsize64 "$disk") -ge $minimum_disk_bytes ]] || die 'Use a disk of at least 32 GiB.'
}

exec 9>/run/lock/moos-cloud-install.lock
flock -n 9 || die 'Another MoOS Cloud installation is active.'
validate_target
original_device=$(stat -Lc '%t:%T' -- "$disk")
printf '\nMoOS Cloud %s\n' "$release"
lsblk -d -o NAME,SIZE,MODEL,SERIAL -- "$disk"
printf 'SSH key: %s\n' "$fingerprint"
printf 'Type INSTALL %s to install on that disk: ' "$disk"
IFS= read -r answer || die 'Installation cancelled.'
[[ $answer == "INSTALL $disk" ]] || die 'Installation cancelled.'

cosign verify --key "$work/moos.pub" "$image" >/dev/null
podman pull "$image"

# Pulling the image can take a while. Recheck the target before bootc opens it.
[[ $(stat -Lc '%t:%T' -- "$disk") == "$original_device" ]] || die 'Target device changed after confirmation.'
validate_target
podman run --rm --pull=never --privileged --pid=host --ipc=host --network=host \
    --security-opt label=type:unconfined_t \
    --volume /dev:/dev --volume /var/lib/containers:/var/lib/containers \
    --volume "$work/owner.pub:/run/moos-owner.pub:ro" \
    "$image" bootc install to-disk --filesystem btrfs --generic-image \
    --enforce-container-sigpolicy --target-imgref "$image" \
    --root-ssh-authorized-keys /run/moos-owner.pub "$disk"

printf '\nMoOS Cloud %s installed on %s.\n' "$release" "$disk"
printf 'Select this disk in your host control panel, then boot it and connect over SSH as root.\n'
