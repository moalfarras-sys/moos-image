#!/usr/bin/env python3
"""Explain a specific checksum discrepancy in a saved bare-repo fsck log.

Run unprivileged on the same host with the log path as the only argument.
Exit 0 means the reported pairs were reproduced, never that fsck passed.
Nothing here repairs objects, changes attributes or admits a deployment.
"""
import argparse
import os
import re
from pathlib import Path

import gi

gi.require_version("OSTree", "1.0")
from gi.repository import Gio, GLib, OSTree

OBJECTS = Path("/sysroot/ostree/repo/objects")
ORIGIN = "user.overlay.origin"
PAIR = re.compile(
    r"fsck content object ([0-9a-f]{64}): Corrupted file object; "
    r"checksum expected='([0-9a-f]{64})' actual='([0-9a-f]{64})'$"
)


def checksum(file, info, attributes):
    # OSTree expects sorted NUL-terminated names and exact binary values.
    pairs = [(os.fsencode(key) + b"\0", value) for key, value in sorted(attributes.items())]
    stream = file.read(None)
    try:
        ok, digest = OSTree.checksum_file_from_input(
            info, GLib.Variant("a(ayay)", pairs), stream, OSTree.ObjectType.FILE, None
        )
        if not ok:
            raise RuntimeError("no checksum returned")
        return OSTree.checksum_from_bytes(digest)
    finally:
        stream.close(None)


def reproduce(path, expected, actual):
    file = Gio.File.new_for_path(str(path))
    info = file.query_info("standard::*,unix::*", Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, None)
    if info.get_file_type() != Gio.FileType.REGULAR:
        return False
    attrs = {key: os.getxattr(path, key, follow_symlinks=False)
             for key in os.listxattr(path, follow_symlinks=False)}
    if attrs.get(ORIGIN) != b"" or checksum(file, info, attrs) != expected:
        return False
    # Change only the in-memory dictionary for the second calculation.
    return checksum(file, info, {k: v for k, v in attrs.items() if k != ORIGIN}) == actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    seen = set()
    unmatched = 0
    complete = False
    refused = False
    with args.log.open(encoding="utf-8") as log:
        for line in log:
            if re.fullmatch(r"fsck objects \(([1-9][0-9]*)/\1\) 100%", line.strip()):
                complete = True
            if line.startswith("error: Repository corruption encountered"):
                refused = complete
            if "Corrupted file object" not in line:
                continue
            match = PAIR.search(line)
            if not match:
                parser.error("unrecognized checksum diagnostic")
            obj, expected, actual = match.groups()
            if obj != expected or actual == expected or obj in seen:
                parser.error("inconsistent or duplicate object receipt")
            seen.add(obj)
            path = OBJECTS / obj[:2] / (obj[2:] + ".file")
            if not reproduce(path, expected, actual):
                print("unexplained", obj)
                unmatched += 1
    if not refused:
        parser.error("missing complete scan and final corruption refusal")
    if not seen:
        parser.error("no failed file checksums found")
    print(f"Reproduced {len(seen) - unmatched}/{len(seen)} pairs. Original fsck failure stands.")
    return int(unmatched != 0)


if __name__ == "__main__":
    raise SystemExit(main())
