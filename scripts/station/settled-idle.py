#!/usr/bin/python3
"""Measure a quiet seat for ten minutes. Keep the desktop workload documented separately.

Build idle-seat.c with the local Wayland development tools in an empty build folder:
  xml=$(pkg-config --variable=pkgdatadir wayland-protocols)/staging/ext-idle-notify/ext-idle-notify-v1.xml
  wayland-scanner client-header "$xml" idle.h
  wayland-scanner private-code "$xml" idle.c
  cc -Wall -I. /path/to/idle-seat.c idle.c -lwayland-client -o idle-seat
Run this script on the actual Wayland session with the built idle-seat path.
"""
import argparse
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import select
import subprocess
import time


def pressure():
    totals = {}
    for key in ('cpu', 'memory', 'io'):
        row = Path('/proc/pressure', key).read_text().splitlines()[0]
        if not row.startswith('some '):
            raise ValueError('Missing PSI some')
        totals[key] = int(row.split('total=')[1])
    return totals


def watch(observer, duration):
    source = Path(__file__).resolve().parents[2] / 'system_files/usr/bin/moos-measure-speed'
    loader = importlib.machinery.SourceFileLoader('speed', str(source))
    speed = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(speed)
    speed.IDLE_SECONDS = duration
    with subprocess.Popen([observer], stdout=subprocess.PIPE, bufsize=0) as child:
        try:
            if not select.select([child.stdout], [], [], 30)[0] or child.stdout.readline() != b'idle\n':
                return {'measured': False, 'why': 'no confirmed idle seat'}
            before = pressure()
            start = time.monotonic()
            result = speed.idle()
            elapsed = time.monotonic() - start
            after = pressure()
            if select.select([child.stdout], [], [], .25)[0] or child.poll() is not None:
                return {'measured': False, 'why': 'seat resumed or observer lost'}
            if elapsed < duration or any(after[k] < before[k] for k in before):
                return {'measured': False, 'why': 'inconsistent sample'}
            result['psi_some_pct'] = {k: round((after[k]-before[k]) / (elapsed*10000), 3)
                                      for k in before}
            result['elapsed_s'] = round(elapsed, 3)
            return result
        finally:
            if child.poll() is None:
                child.terminate()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('observer', type=Path)
    parser.add_argument('--smoke', action='store_true', help='Five-second wiring check only')
    args = parser.parse_args()
    report = watch(args.observer.resolve(strict=True), 5 if args.smoke else 600)
    report['smoke'] = args.smoke
    print(json.dumps(report))
    raise SystemExit(0 if report['measured'] else 1)
