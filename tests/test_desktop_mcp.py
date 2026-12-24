"""Desktop MCP must refuse by default. Never talk to the owner's session from CI."""
import json
import os
from types import SimpleNamespace
from pathlib import Path
import runpy
import subprocess
import sys
import unittest
from unittest.mock import patch

SERVER = Path(__file__).resolve().parents[1] / 'system_files/usr/bin/moos-desktop-mcp'
api = runpy.run_path(str(SERVER))
call = api['call']
scope = call.__globals__


def answer(text, code=0):
    return subprocess.CompletedProcess([], code, stdout=text, stderr='')


class SessionEnvironment(unittest.TestCase):
    def test_minimal_client_environment_recovers_only_display_fields(self):
        manager = answer("WAYLAND_DISPLAY=wayland-7\nDISPLAY=:2\nOTHER_SECRET=private\nXDG_SESSION_TYPE=wayland")
        with patch.dict(os.environ, {}, clear=True), patch("os.getuid", return_value=1234), \
                patch("os.path.isdir", return_value=True), patch("os.stat", return_value=SimpleNamespace(st_uid=1234)), \
                patch("subprocess.run", return_value=manager):
            env = api["desktop_environment"]()
        self.assertEqual(env["DBUS_SESSION_BUS_ADDRESS"], "unix:path=/run/user/1234/bus")
        self.assertEqual(env["WAYLAND_DISPLAY"], "wayland-7")
        self.assertEqual(env["DISPLAY"], ":2")
        self.assertNotIn("OTHER_SECRET", env)


class DesktopTools(unittest.TestCase):
    def setUp(self):
        mocked = patch.dict(scope, desktop_environment=lambda: {"PATH": "/usr/bin:/bin"})
        mocked.start()
        self.addCleanup(mocked.stop)

    def test_stdio(self):
        requests = [{'jsonrpc': '2.0', 'id': n, 'method': method} for n, method in
                    enumerate(('initialize', 'tools/list', 'ping'))]
        result = subprocess.run([sys.executable, '-I', str(SERVER)], timeout=5, capture_output=True,
                                text=True, check=True, input=''.join(json.dumps(r)+'\n' for r in requests))
        hello, tools, pong = [json.loads(line)['result'] for line in result.stdout.splitlines()]
        self.assertEqual(hello['serverInfo']['name'], 'moos-desktop')
        self.assertEqual([t['name'] for t in tools['tools']], ['desktop_state', 'desktop_action'])
        self.assertEqual(pong, {})

    def test_no_root_or_locked_access(self):
        for uid, active in ((0, True), (1000, False)):
            with patch('os.getuid', return_value=uid), patch.dict(scope, unlocked=lambda: active), \
                    patch('subprocess.run') as run, self.assertRaises(ValueError):
                call('desktop_action', {'action': 'overview'})
            run.assert_not_called()

    @patch('os.getuid', return_value=1000)
    def test_no_external_command_or_extra_arguments(self, _):
        with patch.dict(scope, unlocked=lambda: True), patch('subprocess.run') as run:
            for args in ({'action': 'shell'}, {'action': 'open_app', 'target': '--help'},
                         {'action': 'focus', 'target': 'secret'}, {'action': 'desk', 'confirmed': True},
                         {'action': 'open_app', 'target': 'test.desktop;id'}):
                with self.assertRaises(ValueError):
                    call('desktop_action', args)
            run.assert_not_called()

    @patch('os.getuid', return_value=1000)
    def test_default_deny_cancel_and_lock_during_prompt(self, _):
        for reply, active in ((answer('deny'), True), (answer('', 1), True), (answer('allow'), False)):
            states = iter([True, active])
            with patch.dict(scope, unlocked=lambda: next(states)), patch('subprocess.run', return_value=reply) as run:
                with self.assertRaises(ValueError):
                    call('desktop_action', {'action': 'phone'})
                self.assertEqual(run.call_count, 1)
                self.assertEqual(run.call_args.args[0][0], '/usr/bin/kdialog')

    @patch('os.getuid', return_value=1000)
    def test_each_call_needs_its_own_local_decision(self, _):
        with patch.dict(scope, unlocked=lambda: True), patch('subprocess.run', side_effect=[
                answer('allow\n'), answer('ok'), answer('deny')]) as run:
            self.assertEqual(call('desktop_action', {'action': 'phone'}), 'ok')
            self.assertEqual(run.call_args.args[0], ['/usr/bin/moos-control', 'desktop-size', 'live-phone'])
            with self.assertRaises(ValueError):
                call('desktop_action', {'action': 'phone'})


if __name__ == '__main__':
    unittest.main()
