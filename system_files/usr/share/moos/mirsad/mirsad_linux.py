"""Mirsad. Local kernel observations and identity-bound actions, without elevation."""
from __future__ import annotations

import os
from pathlib import Path
import re
import signal
import stat
import time

PROC = Path("/proc")
PAGE = os.sysconf("SC_PAGE_SIZE")
UID = os.getuid()
# The desktop session and background services remain read-only. File transfer
# workers are not hung simply because a disk is slow.
PROTECTED = {
    "kwin_wayland", "kwin_x11", "plasmashell", "systemd", "dbus-broker",
    "ksmserver", "kded6", "kscreenlocker_greet", "Xwayland", "kglobalacceld",
    "kioexec", "kioclient", "kioworker", "dolphin", "cp", "mv", "rsync",
    "rpm-ostree", "bootc", "ostree", "flatpak", "polkit-kde-authentication-agent-1",
}


def process(pid):
    directory = PROC / str(pid)
    raw = (directory / "stat").read_bytes()
    name, tail = raw[raw.index(b"(") + 1:].rsplit(b") ", 1)
    name = name.decode(errors="replace").replace("\n", " ")
    fields = tail.split()
    start = int(fields[19])
    own = directory.stat().st_uid == UID
    scope = ""
    app = False
    exe = ""
    if own:
        group = (directory / "cgroup").read_text(errors="replace")
        app = "/app.slice/app-" in group and "@autostart.service" not in group
        if app:
            scope = group.split("/app.slice/", 1)[1].split("/")[0].strip()
            try:
                exe = os.readlink(directory / "exe")
            except OSError:
                pass
    state = fields[0].decode()
    allowed = (UID != 0 and pid not in (0, 1, os.getpid()) and own and app and bool(exe)
               and Path(exe).name not in PROTECTED and name not in PROTECTED
               and state not in ("Z", "X", "D"))
    # Neither a new executable in the same PID nor a scope change may
    # inherit an open confirmation or the previous force-quit permission.
    group_id = hash((scope, exe, name))
    return dict(pid=pid, name=name, key=f"{pid}:{start}:{group_id}", state=state,
                group=str(group_id),
                ticks=int(fields[11]) + int(fields[12]), memory=max(0, int(fields[21])) * PAGE,
                parent=int(fields[1]), app=app, own=own, allowed=allowed, exe=exe)


def signal_process(row, force=False):
    """Pin first, then compare the running object with the confirmed snapshot."""
    if not row.get("allowed"):
        raise PermissionError("protected")
    fd = os.pidfd_open(row["pid"])
    try:
        current = process(row["pid"])
        if not current["allowed"] or any(current[k] != row[k] for k in ("key", "exe", "name")):
            raise PermissionError("changed")
        signal.pidfd_send_signal(fd, signal.SIGKILL if force else signal.SIGTERM)
    finally:
        os.close(fd)


def counters():
    cpu = list(map(int, (PROC / "stat").read_text().splitlines()[0].split()[1:9]))
    mem = {p[0][:-1]: int(p[1]) for line in (PROC / "meminfo").read_text().splitlines()
           if len(p := line.split()) > 1}
    net = 0
    for line in (PROC / "net/dev").read_text().splitlines()[2:]:
        device, counts = line.split(":")
        if device.strip() != "lo":
            net += int(counts.split()[0]) + int(counts.split()[8])
    disk = 0
    for line in (PROC / "diskstats").read_text().splitlines():
        p = line.split()
        if re.fullmatch(r"(?:sd[a-z]+|nvme\d+n\d+|vd[a-z]+|mmcblk\d+|xvd[a-z]+)", p[2]):
            disk += (int(p[5]) + int(p[9])) * 512
    return (time.monotonic(), sum(cpu), cpu[3] + cpu[4], disk, net,
            mem["MemTotal"] * 1024, mem["MemAvailable"] * 1024)


class Sampler:
    def __init__(self):
        self.previous = None
        self.ticks = {}

    def sample(self):
        now = counters()
        before = self.previous
        elapsed = max(0.001, now[0] - before[0]) if before else 1
        total = max(1, now[1] - before[1]) if before else 1
        cpu = max(0, min(100, 100 * (1 - (now[2] - before[2]) / total))) if before else -1
        rows, ticks = [], {}
        for folder in PROC.iterdir():
            if not folder.name.isdecimal():
                continue
            try:
                row = process(int(folder.name))
            except (OSError, ValueError, IndexError):
                continue  # Gone between list and read, or invisible to this account.
            key = row["key"]
            ticks[key] = row.pop("ticks")
            change = ticks[key] - self.ticks.get(key, ticks[key])
            row["cpu"] = round(min(100, max(0, 100 * change / total)), 2) if before else -1
            rows.append(row)
        self.previous, self.ticks = now, ticks
        rates = [max(0, (now[i] - before[i]) / elapsed) if before else -1 for i in (3, 4)]
        return dict(cpu=cpu, memory=100 * (1 - now[6] / now[5]), free=now[6],
                    total=now[5], disk=rates[0], network=rates[1], rows=rows)


def file_identity(path):
    if not path.is_absolute():
        raise ValueError("not local")
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("select a regular file")
    return info.st_dev, info.st_ino, info.st_ctime_ns, info.st_size


def holders(path, identity):
    """Match actual open descriptors, including hard links. No command lines or file contents."""
    if file_identity(path) != identity:
        raise ValueError("changed")
    matches, skipped = [], 0
    for directory in PROC.iterdir():
        if not directory.name.isdecimal():
            continue
        try:
            if directory.stat().st_uid != UID:
                continue
            row = process(int(directory.name))
            for fd in (directory / "fd").iterdir():
                try:
                    info = fd.stat()
                except FileNotFoundError:
                    continue
                if (info.st_dev, info.st_ino) == identity[:2]:
                    if row["key"] == process(row["pid"])["key"]:
                        matches.append(row["key"])
                    break
        except (FileNotFoundError, ProcessLookupError):
            continue
        except (OSError, IndexError, ValueError):
            skipped += 1
    if file_identity(path) != identity:
        raise ValueError("changed")
    return matches, skipped


def file_target(path, identity, folder):
    if file_identity(path) != identity or path.lstat().st_uid != UID:
        raise PermissionError("changed or not owned")
    if folder is None:
        return "trash:/"
    if not folder.is_absolute() or not folder.is_dir():
        raise ValueError("bad destination")
    target = folder.resolve(strict=True) / path.name
    if os.path.lexists(target):
        raise FileExistsError("destination exists")
    return target.as_uri()
