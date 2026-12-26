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



class InputReview(unittest.TestCase):
    def setUp(self):
        self.target = ("browser", "uuid", (1, "Virtual-0"), "1", 1.5, 900, 600, 20, 10, 500, 300)
        self.image = SimpleNamespace(crop=lambda bounds: SimpleNamespace(tobytes=lambda: b"original"))
        self.actions = []
        self.focus = self.target

        def submit(key, point, size, verify, pointer):
            verify()
            self.actions.append((key, point, size, pointer))

        mocked = patch.dict(scope, INPUT_ENABLED=True, frame=None, unlocked=lambda: True,
                            foreground=lambda: self.focus, approve=lambda label: None,
                            capture=lambda target: self.image, portal_input=submit)
        mocked.start()
        self.addCleanup(mocked.stop)
        self.enterContext(patch("os.getuid", return_value=1000))

    def arm(self):
        scope["frame"] = ("token", scope["time"].monotonic(), self.target,
                          api["fingerprint"](self.image, self.target))

    def test_explicit_opt_in(self):
        self.assertFalse(api["INPUT_ENABLED"])
        result = subprocess.run([sys.executable, "-I", str(SERVER), "--input"],
                                input='{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n',
                                capture_output=True, text=True, timeout=5, check=True)
        self.assertEqual([t["name"] for t in json.loads(result.stdout)["result"]["tools"]][-2:],
                         ["desktop_view", "desktop_input"])

    def test_one_click_or_key_and_replay_refusal(self):
        for args in ({"x": 150, "y": 75}, {"key": "Tab"}):
            self.arm()
            call("desktop_input", dict(frame="token", **args))
            with self.assertRaises(ValueError):
                call("desktop_input", dict(frame="token", **args))
        self.assertEqual(self.actions, [(None, (100, 50), (600, 400), "left"), ("Tab", None, (600, 400), None)])

    def test_review_names_one_pointer_action_and_rejects_mixed_arguments(self):
        for pointer in ("left", "right", "move", "scroll_up", "scroll_down", "scroll_left", "scroll_right"):
            self.arm()
            labels = []
            with patch.dict(scope, approve=labels.append):
                call("desktop_input", {"frame": "token", "x": 150, "y": 75, "pointer": pointer})
                self.assertIsNone(scope["frame"])
            self.assertEqual(len(labels), 1)
            self.assertIn(api["POINTER"][pointer], labels[0])
            self.assertEqual(self.actions[-1], (None, (100, 50), (600, 400), pointer))
        for args in ({"pointer": "right", "key": "Tab"}, {"x": 90, "y": 90, "pointer": "drag"},
                     {"x": 90, "y": 90, "pointer": None}, {"pointer": "scroll_up"}):
            self.arm()
            with self.assertRaises(ValueError):
                call("desktop_input", dict(frame="token", **args))
        self.assertEqual(len(self.actions), 7)

    @patch("time.sleep")
    def test_frame_metadata_uses_original_pixels(self, _):
        self.image.width, self.image.height = 900, 600
        self.image.save = lambda data, format: data.write(b"fixture")
        metadata = json.loads(call("desktop_view", {})[0]["text"])
        self.assertEqual((metadata["width"], metadata["height"]), (900, 600))
        self.assertEqual(metadata["expiresInSeconds"], 120)
        call("desktop_input", {"frame": metadata["frame"], "x": 150, "y": 75, "pointer": "move"})
        self.assertEqual(self.actions, [(None, (100, 50), (600, 400), "move")])

    @patch("time.sleep")
    def test_motion_only_wheel_axes_and_focus_guard(self, _):
        events = []
        def send(method, signature, args):
            events.append((method, args[-2:]))

        def pointer(action):
            events.clear()
            api["send_pointer"](send, "session", 1, (100., 50.), action, self.target)

        motion = ("NotifyPointerMotionAbsolute", (100., 50.))
        pointer("move")
        self.assertEqual(events, [motion])
        for action, expected in (("scroll_up", (0, -1)), ("scroll_down", (0, 1)),
                                 ("scroll_left", (1, -1)), ("scroll_right", (1, 1))):
            pointer(action)
            self.assertEqual(events, [motion, ("NotifyPointerAxisDiscrete", expected)])
        for action in api["POINTER"]:
            self.focus = ("other",)
            with self.assertRaises(ValueError):
                pointer(action)
            self.assertEqual(events, [motion])
            self.focus = self.target
            with patch.dict(scope, unlocked=lambda: False), self.assertRaises(ValueError):
                pointer(action)
            self.assertEqual(events, [motion])

    def test_shortcut_review_and_release_order(self):
        labels, events = [], []
        def send(method, signature, args):
            self.assertEqual(method, "NotifyKeyboardKeycode")
            events.append(args[-2:])
        for key, (modifier, code) in api["SHORTCUTS"].items():
            self.arm()
            with patch.dict(scope, approve=labels.append):
                call("desktop_input", {"frame": "token", "key": key})
                self.assertIsNone(scope["frame"])
            self.assertIn(key, labels[-1])
            api["send_key"](send, "session", self.actions[-1][0], self.target)
            self.assertEqual(events[-4:], [(modifier, 1), (code, 1), (code, 0), (modifier, 0)])

    def test_release_modifier_on_focus_change_lock_or_delivery_error(self):
        for reason in ("focus", "lock", "modifier", "key", "release"):
            events = []
            def send(method, signature, args):
                events.append(args[-2:])
                if len(events) == {"modifier": 1, "key": 2, "release": 3}.get(reason):
                    raise OSError("portal error")
            self.focus = ("other",) if reason == "focus" else self.target
            with patch.dict(scope, unlocked=lambda: reason != "lock"):
                with self.assertRaises((ValueError, OSError)):
                    api["send_key"](send, "session", "Ctrl+F", self.target)
            expected = [(33, 1), (33, 0)] if reason in ("key", "release") else []
            self.assertEqual(events, [(29, 1), *expected, (29, 0)])

    def test_invalid_requests_consume_frame(self):
        for args in ({"key": "Ctrl+V"}, {"key": "Enter", "text": "cmd"}, {"x": True, "y": 30},
                     {"x": 20, "y": 50}, {"x": 780, "y": 50}, {"x": 99, "y": 99, "key": "Tab"}):
            self.arm()
            with self.assertRaises(ValueError):
                call("desktop_input", dict(frame="token", **args))
            self.assertIsNone(scope["frame"])
        self.assertEqual(self.actions, [])

    def test_stale_review_and_changed_pixels(self):
        for reason in ("expiry", "focus", "lock", "pixels"):
            self.focus = self.target
            self.arm()

            def change(label):
                if reason == "focus":
                    self.focus = ("other",)
                elif reason == "lock":
                    scope["unlocked"] = lambda: False
                elif reason == "pixels":
                    self.image.crop = lambda bounds: SimpleNamespace(tobytes=lambda: b"changed")

            if reason == "expiry":
                scope["frame"] = ("token", -500, self.target, b"")
            with patch.dict(scope, approve=change), self.assertRaises(ValueError):
                call("desktop_input", {"frame": "token", "key": "Tab"})
        self.assertEqual(self.actions, [])


if __name__ == '__main__':
    unittest.main()
