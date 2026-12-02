# Install MoOS Cloud on a new x86-64 server

The installer deploys signed MoOS Cloud 44.20261201.1216 to a blank disk and
sets up SSH for the public key you supply. The host must let you boot that
disk with UEFI. The server needs DHCP for the first SSH connection.

## What you need

- An x86-64 Linux rescue system booted with UEFI and SELinux enforcing.
  Run it separately from the blank target disk.
- A new writable disk of at least 32 GiB. Keep the rescue console available
  and check that your hosting control panel can select the new boot disk.
- Internet access and `podman`, `cosign`, OpenSSH and the standard block
  device tools in the rescue system. Allow about 20 GiB of free space in
  the rescue system for the standard Podman store and the unpacked image.
  [Install Cosign](https://docs.sigstore.dev/cosign/system_config/installation/).

## Install

1. On your computer, use `ssh-keygen -t ed25519` to create a key, or use an
   existing Ed25519 key. Copy the public `.pub` file to the rescue system as
   `moos.pub`. Keep the private key on your computer.
2. Obtain [the installer from this revision](../scripts/install-moos-cloud.sh)
   and save it next to `moos.pub` in the rescue system. Run `lsblk` to see the
   drives. Identify the blank target by name and size.
3. Run `sudo bash install-moos-cloud.sh /dev/vdb moos.pub`, with your target
   substituted for `/dev/vdb`. Check the drive name, size and SSH key
   fingerprint. Type the confirmation shown by the installer. It verifies
   the signature and pins the same signed image for the installed origin.
4. After the installer reports success, select the new disk for UEFI boot.
   Exit rescue mode. From your computer, use
   `ssh -i KEY_FILE root@SERVER_IP`, with the private key path and address
   of the server. Allow TCP port 22 from your IP in the provider firewall.
   Use the console to confirm the new SSH host key fingerprint if prompted.
   On MoOS, run `rpm-ostree status` to confirm the installed deployment.

The first SSH connection is an administrator session. For a graphical
session, use a regular MoOS account. Keep SSH password authentication disabled.
Use `moai-do check-update` from the installed system to see signed updates.

## Qualification

On December 2, the installer ran in a separate Linux rescue guest on
x86-64 KVM/QEMU with UEFI, SELinux enforcing and a blank 40 GiB virtio disk.
It refused the disk that held the rescue system, and cancellation left the
blank disk without signatures. The accepted run verified the signature,
installed the image and rebooted the new disk alone with fresh firmware
variables. Both boots identified MoOS and the exact signed Cloud origin.
The installed public key worked after restart, a different key was refused,
and password authentication stayed disabled.

- Image: `ghcr.io/moalfarras-sys/moos-cloud@sha256:36b30a311b5bbe22c0e36cb55b1772288ce807d4868ae8305c1c7af01a04cad7`
- Tested installer SHA-256: `251f7d5c1815fdd6fb774fbac75dc682121dc565f2b96acdd5261363cde382cf`
- [Signed image promotion](https://github.com/moalfarras-sys/moos-image/actions/runs/46809265398) and [upstream bootc installation](https://bootc.dev/bootc/bootc-installation.7.html)

The test covers the blank-disk route on that KVM configuration. Each hosting
provider has its own rescue, disk attachment and UEFI controls. The older
in-place conversion helper and the CI QCOW2 remain separate paths.
