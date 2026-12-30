#!/usr/bin/python3
"""Opt-in live Kate and Baloo timings. Run from an indexed MoOS checkout.

Measures command to application readback, including CLI startup for Baloo.
Leaves the current power policy, index, caches and existing editors alone.
"""
import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

import dbus

DOCS = Path(__file__).resolve().parents[1] / 'docs'
COUNT = 20


def pressure():
    return {key: int(Path('/proc/pressure', key).read_text().splitlines()[0].split('total=')[1])
            for key in ('cpu', 'memory', 'io')}


def search():
    result = subprocess.run(['baloosearch6', '-d', str(DOCS), 'RESUME_AR'],
                            capture_output=True, timeout=5, check=True, text=True)
    if str(DOCS / 'RESUME_AR.md') not in result.stdout.splitlines():
        raise RuntimeError('Index does not include docs/RESUME_AR.md')


def measure(app, props, paths, worker):
    samples = {'open': [], 'search': [], 'switch': []}

    def activate(path):
        start = time.monotonic_ns()
        if not app.openUrl(path.as_uri(), 'UTF-8', False, timeout=4):
            raise RuntimeError('Kate refused document')
        while True:
            title = props.Get('org.qtproject.Qt.QWidget', 'windowTitle', timeout=2)
            elapsed = (time.monotonic_ns() - start) / 1e6
            if elapsed > 4000:
                raise RuntimeError('No matching active document')
            if path.name in title:
                return elapsed
            time.sleep(.005)

    activate(paths[0])
    before = pressure()
    start = time.monotonic()
    for path in paths[1:]:
        samples['open'].append(activate(path))
        tick = time.monotonic_ns()
        search()
        samples['search'].append((time.monotonic_ns() - tick) / 1e6)
        samples['switch'].append(activate(paths[0]))
        time.sleep(.15)
    duration = time.monotonic() - start
    after = pressure()
    if worker and worker.poll() is not None:
        raise RuntimeError('Background work ended early')
    return {'seconds': round(duration, 3),
            'psi_some_pct': {k: round((after[k]-before[k]) / (duration*10000), 2) for k in after},
            'ms': {key: {'median': round(statistics.median(seq), 3),
                         'p95': round(sorted(seq)[(95 * len(seq) - 1) // 100], 3),
                         'samples': [round(t, 3) for t in seq]} for key, seq in samples.items()}}


def run(root, loaded):
    paths = [root / f'قياس-{n:02}.txt' for n in range(COUNT+1)]
    for path in paths:
        path.write_text('اختبار استجابة سطح المكتب MoOS\n' * 1024)
    env = os.environ.copy()
    for key in ('CONFIG', 'DATA', 'STATE', 'CACHE'):
        env[f'XDG_{key}_HOME'] = str(root / key)
    bus = dbus.SessionBus()
    daemon = dbus.Interface(bus.get_object('org.freedesktop.DBus', '/org/freedesktop/DBus'),
                            'org.freedesktop.DBus')
    kate = subprocess.Popen(['kate', '--startanon', str(paths[0])], env=env)
    worker = None
    try:
        name = f'org.kde.kate-{kate.pid}'
        for _ in range(100):
            if kate.poll() is not None:
                raise RuntimeError('Kate exited')
            if bus.name_has_owner(name):
                owner = bus.get_name_owner(name)
                if daemon.GetConnectionUnixProcessID(owner) != kate.pid:
                    raise RuntimeError('Unexpected Kate owner')
                break
            time.sleep(.1)
        else:
            raise RuntimeError('No dedicated Kate owner')
        app = dbus.Interface(bus.get_object(owner, '/MainApplication'), 'org.kde.Kate.Application')
        props = dbus.Interface(bus.get_object(owner, '/kate/MainWindow_1'), 'org.freedesktop.DBus.Properties')
        time.sleep(1)
        if loaded:
            # One bounded CPU worker under the installed updater scheduling policy.
            worker = subprocess.Popen(['nice', '-n', '19', 'ionice', '-c', '3', 'chrt', '-i', '0',
                                       sys.executable, '-c', 'import time, hashlib\n'
                                       'end=time.monotonic()+45\nb=bytes(262144)\n'
                                       'while time.monotonic()<end: hashlib.sha256(b).digest()'])
            time.sleep(.5)
            if os.sched_getscheduler(worker.pid) != os.SCHED_IDLE or os.getpriority(os.PRIO_PROCESS, worker.pid) != 19:
                raise RuntimeError('Unexpected scheduler')
        return measure(app, props, paths, worker)
    finally:
        if worker and worker.poll() is None:
            worker.terminate()
            worker.wait(timeout=3)
        if kate.poll() is None:
            subprocess.run(['qdbus-qt6', f'org.kde.kate-{kate.pid}', '/MainApplication',
                            'org.qtproject.Qt.QCoreApplication.quit'], timeout=4, check=True)
            kate.wait(timeout=5)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', required=True, action='store_true',
                        help='Open two successive temporary Kate sessions. Leave both untouched.')
    parser.add_argument('--reverse', action='store_true', help='Run with background work first')
    args = parser.parse_args()
    search()
    report = {}
    labels = ['baseline', 'idle_priority_worker']
    if args.reverse:
        labels.reverse()
    for label in labels:
        with tempfile.TemporaryDirectory(prefix='moos-response-') as folder:
            report[label] = run(Path(folder), label != 'baseline')
    print(json.dumps(report, indent=2))
