"""Desktop MCP must refuse by default. Never talk to the owner's session from CI."""
import json
import os
from types import SimpleNamespace
from pathlib import Path
import runpy
import subprocess
import tempfile
import sys
import unittest
from unittest.mock import Mock, patch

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


class DisplaySelection(unittest.TestCase):
    def test_ignore_only_explicitly_disabled_outputs(self):
        active = dict(enabled=True, connected=True, rotation=1, pos={"x": 0, "y": 0})
        for other, reason in (({"enabled": False}, "No foreground application"),
                              (active, "One active display"), ({"enabled": 0}, "Unknown display"),
                              ({}, "Unknown display")):
            with patch.dict(scope, outputs=lambda: [other, active],
                            run=Mock(return_value=answer('{"data":""}'))):
                with self.assertRaisesRegex(ValueError, reason):
                    api["foreground"]()


class DesktopTools(unittest.TestCase):
    def setUp(self):
        mocked = patch.dict(scope, permissions=lambda: api["ASK"], desktop_environment=lambda: {"PATH": "/usr/bin:/bin"})
        mocked.start()
        self.addCleanup(mocked.stop)

    def test_audit_uses_only_fixed_categories(self):
        def request(name):
            return api["handle"]({"jsonrpc": "2.0", "id": "secret", "method": "tools/call",
                                  "params": {"name": name, "arguments": {"key": "private"}}})
        with patch.object(scope["syslog"], "syslog") as record, patch.dict(
                scope, call=Mock(side_effect=["title", ValueError("private"), "ignored", "ignored"])):
            request("desktop_input")
            request("desktop_view")
            request("private")
            request("desktop_state")
            self.assertEqual([item.args[1] for item in record.call_args_list],
                             ["desktop_input completed", "desktop_view failed"])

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
        for reply, active, reason in ((answer('deny'), True, 'not granted'),
                                      (answer('', 1), True, 'cancelled'),
                                      (answer('allow'), False, 'locked after approval')):
            states = iter([True, active])
            with patch.dict(scope, unlocked=lambda: next(states)), patch('subprocess.run', return_value=reply) as run:
                with self.assertRaisesRegex(ValueError, reason):
                    call('desktop_action', {'action': 'phone'})
                self.assertEqual(run.call_count, 1)
                argv = run.call_args.args[0]
                self.assertEqual(argv[0], '/usr/bin/kdialog')
                self.assertEqual(argv[-6::3], ['deny', 'allow'])
                self.assertEqual(argv[-4::3], ['on', 'off'])

    @patch('os.getuid', return_value=1000)
    def test_portrait_is_one_fixed_live_action(self, _):
        with patch.dict(scope, unlocked=lambda: True, approve=Mock(), run=Mock(return_value=answer("ok"))):
            self.assertEqual(call("desktop_action", {"action": "portrait"}), "ok")
            scope["approve"].assert_called_once()
            self.assertEqual(scope["run"].call_args.args[0],
                             ["/usr/bin/moos-control", "desktop-size", "live-portrait"])

    def test_expired_dialog_does_not_execute(self):
        with patch.dict(scope, run=Mock(side_effect=subprocess.TimeoutExpired("kdialog", 45))):
            with self.assertRaisesRegex(ValueError, "Approval expired"):
                api["approve"]("test")
            self.assertEqual(scope["run"].call_count, 1)

    @patch('os.getuid', return_value=1000)
    def test_each_call_needs_its_own_local_decision(self, _):
        with patch.dict(scope, unlocked=lambda: True), patch('subprocess.run', side_effect=[
                answer('allow\n'), answer('ok'), answer('deny')]) as run:
            self.assertEqual(call('desktop_action', {'action': 'phone'}), 'ok')
            self.assertEqual(run.call_args.args[0], ['/usr/bin/moos-control', 'desktop-size', 'live-phone'])
            with self.assertRaises(ValueError):
                call('desktop_action', {'action': 'phone'})



class LocalPermissions(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(directory) / "desktop-agent.json"
        self.enterContext(patch.object(scope["syslog"], "syslog"))
        self.enterContext(patch.dict(scope, POLICY=self.path, unlocked=lambda: True, PORTALS={}))
        self.enterContext(patch("os.getuid", return_value=self.path.parent.stat().st_uid or 1000))

    def test_absence_asks_malformed_link_and_insecure_files_refuse(self):
        self.assertEqual(api["permissions"](), {"enabled"})
        self.path.write_text("invalid")
        self.path.chmod(0o600)
        self.assertFalse(api["permissions"]())
        self.path.write_text('["enabled", "unknown"]')
        self.assertFalse(api["permissions"]())
        self.path.write_text('["enabled", "input"]')
        self.path.chmod(0o644)
        self.assertFalse(api["permissions"]())
        self.path.unlink()
        self.path.symlink_to(self.path.parent / "missing")
        self.assertFalse(api["permissions"]())

    def test_binary_choice_never_promotes_partial_grants_or_unknown_answers(self):
        self.path.write_text('["enabled", "input"]')
        self.path.chmod(0o600)
        previous = self.path.read_bytes()
        for result in (answer("all", 1), answer(""), answer("all\noff"), answer("enabled")):
            with patch.dict(scope, run=Mock(return_value=result)):
                self.assertEqual(api["configure"](), 1)
                args = scope["run"].call_args.args[0]
                self.assertIn("--radiolist", args)
                self.assertEqual(args[-6::3], ["off", "all"])
                self.assertEqual(args[-4::3], ["on", "off"])
                self.assertEqual(self.path.read_bytes(), previous)
        with patch.dict(scope, run=Mock(return_value=answer("all")), unlocked=Mock(side_effect=[True, False])):
            self.assertEqual(api["configure"](), 1)
        self.assertEqual(self.path.read_bytes(), previous)

    def test_older_dialog_cannot_replace_newer_off_decision(self):
        def save_elsewhere(*args):
            with patch.dict(scope, run=Mock(return_value=answer("off"))):
                self.assertEqual(api["configure"](), 0)
            return answer("all")

        with patch.object(scope["syslog"], "syslog") as record:
            with patch.dict(scope, run=Mock(return_value=answer("off"))):
                self.assertEqual(api["configure"](), 0)
            with patch.dict(scope, run=save_elsewhere):
                self.assertEqual(api["configure"](), 1)
            self.assertFalse(api["permissions"]())
            api["audit"]("desktop_permissions", "failed")
            self.assertEqual([item.args[1] for item in record.call_args_list],
                             ["desktop_permissions disabled"] * 2)

    def test_local_settings_cancel_disable_and_revoke(self):
        with patch.dict(scope, run=Mock(return_value=answer("all\n"))):
            self.assertEqual(api["configure"](), 0)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(api["permissions"](), api["FULL"])
        with patch.dict(scope, run=Mock(return_value=answer("", 1))):
            self.assertNotEqual(api["configure"](), 0)
        self.assertEqual(api["permissions"](), api["FULL"])
        with patch.dict(scope, run=Mock(return_value=answer("off"))):
            self.assertEqual(api["configure"](), 0)
        with patch.dict(scope, run=Mock(), approve=Mock()):
            for name in ("desktop_action", "desktop_state", "desktop_view", "desktop_input"):
                with self.assertRaisesRegex(ValueError, "off"):
                    call(name, {})
            scope["run"].assert_not_called()
            scope["approve"].assert_not_called()

    def test_no_remote_permission_editor_and_actions_stay_bounded(self):
        with patch.dict(scope, permissions=lambda: {"enabled", "actions"}, approve=Mock(),
                        run=Mock(return_value=answer("opened"))):
            self.assertEqual(call("desktop_action", {"action": "mawj_settings"}), "opened")
            for action in ("--permissions", "allow", "shell"):
                with self.assertRaises(ValueError):
                    call("desktop_action", {"action": action})
            scope["approve"].assert_not_called()
            self.assertEqual(scope["run"].call_count, 1)

    def test_combined_grant_requires_full_and_is_deleted_on_disable(self):
        with patch.dict(scope, run=Mock(return_value=answer("all"))):
            self.assertEqual(api["configure"](), 0)
        token = "12345678-9abc-4def-8123-456789abcdef"
        for invalid in ("x" * 4097, "a\0b", 123):
            with self.assertRaises(ValueError):
                api["store_restore"](invalid)
        api["store_restore"](token)
        path = api["token_path"]()
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(api["read_restore"](), token)
        path.chmod(0o644)
        with self.assertRaises(ValueError):
            api["read_restore"]()
        path.chmod(0o600)
        self.assertTrue(api["may_reuse"](3, api["FULL"]))
        for scope_name in api["FULL"]:
            self.assertFalse(api["may_reuse"](3, api["FULL"] - {scope_name}))
        with patch.dict(scope, run=Mock(return_value=answer("off"))):
            self.assertEqual(api["configure"](), 0)
        self.assertFalse(path.exists())
        with self.assertRaises(ValueError):
            api["store_restore"](token)
        self.assertFalse(path.exists())

    def test_connection_receipt_belongs_to_settings_only_after_grant(self):
        screen = dict(enabled=True, connected=True, rotation=1, scale=1,
                      pos={"x": 0, "y": 0}, size={"width": 1280, "height": 720})
        for token, status in ((None, 1), ("remembered", 0)):
            runner = Mock(return_value=answer(""))
            with patch.dict(scope, run=runner, outputs=lambda: [screen], permissions=lambda: api["FULL"],
                            portal_input=Mock(), read_restore=lambda: token):
                self.assertEqual(api["connect_desktop"](), status)
                scope["portal_input"].assert_called_once_with(None, None, (1280, 720), None)
            runner.assert_called_once()
            argv = runner.call_args.args[0]
            if token:
                self.assertEqual(argv[0], "notify-send")
                self.assertIn("--hint=string:desktop-entry:systemsettings", argv)
            else:
                self.assertIn("--error", argv)

    def test_setup_and_grant_rotation_without_sending_events(self):
        with patch.dict(scope, run=Mock(return_value=answer("all"))):
            self.assertEqual(api["configure"](), 0)
        bus, gio, glib = Mock(), Mock(), Mock()
        gio.DBusConnectionFlags.AUTHENTICATION_CLIENT = 1
        gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION = 2
        gio.DBusConnection.new_for_address_sync.return_value = bus
        glib.Variant.side_effect = lambda sig, value: value
        bus.get_unique_name.return_value = ":1.19"
        bus.is_closed.return_value = False
        methods, selected = [], []
        token = "12345678-9abc-4def-8123-456789abcdef"
        grant = dict(devices=3, restore_token=token, streams=[(7, dict(
            source_type=1, size=(800, 600), position=(0, 0)))])
        outcome = 0

        def invoke(dest, path, iface, method, args, *unused):
            methods.append(method)
            if method in ("Register", "Close") or method.startswith("Notify"):
                return Mock()
            if method == "SelectDevices":
                selected.append(args[-1])
            sub = bus.signal_subscribe.call_args.args
            response = Mock()
            result = {"CreateSession": {"session_handle": "/session"}, "Start": grant}.get(method, {})
            if method != "Start" or outcome is not None:
                response.unpack.return_value = (outcome if method == "Start" else 0, result)
                sub[-1](None, None, None, None, None, response)
            return Mock(unpack=lambda: (sub[3],))

        bus.call_sync.side_effect = invoke

        def start(key=None, point=None, verify=None):
            with patch.dict(scope, desktop_environment=lambda: {"DBUS_SESSION_BUS_ADDRESS": "private"}):
                api["submit_portal"](gio, glib, key, point, (800, 600), verify, "left")

        with patch("time.sleep"):
            start()
            self.assertEqual(methods, ["Register", "CreateSession", "SelectDevices", "SelectSources", "Start"])
            self.assertEqual(selected[0]["types"], 3)
            self.assertEqual(selected[0]["persist_mode"], 2)
            self.assertNotIn("restore_token", selected[0])
            self.assertEqual(api["read_restore"](), token)
            self.assertFalse(scope["PORTALS"])
            # KDE returned a 22-character opaque token on the ARM workstation.
            replacement = "owner-grant_1234567890"
            grant["restore_token"] = replacement
            stale = Mock(side_effect=api["StalePixels"]("changed"))
            with self.assertRaises(api["StalePixels"]):
                start("Tab", verify=stale)
            self.assertFalse(any(name.startswith("Notify") for name in methods))
            self.assertIn(3, scope["PORTALS"])
            start("Tab", verify=lambda: "test")
            self.assertEqual(selected[1]["restore_token"], token)
            self.assertEqual(api["read_restore"](), replacement)
            with patch.dict(scope, foreground=lambda: "test"):
                start(point=(20, 40), verify=lambda: "test")
            self.assertEqual(methods.count("Start"), 2)
            self.assertEqual(methods[-5:], ["NotifyKeyboardKeycode"] * 2 +
                             ["NotifyPointerMotionAbsolute"] + ["NotifyPointerButton"] * 2)
            api["close_portals"]()
            methods.clear()
            for outcome, reason in [(1, "cancelled"), (2, "failed"), (None, "timed out")]:
                with self.assertRaisesRegex(ValueError, reason):
                    start("Tab", verify=lambda: "test")
            self.assertEqual(methods.count("Close"), 1)
            outcome = 0
            grant["devices"] = 1
            with self.assertRaisesRegex(ValueError, "device grant"):
                start("Tab", verify=lambda: "test")
            self.assertFalse(any(name.startswith("Notify") for name in methods))

    def test_keyboard_permission_does_not_keep_monitor_channel(self):
        keyboard, pointer = Mock(), Mock()
        keyboard.is_closed.return_value = pointer.is_closed.return_value = False
        for device, bus in ((1, keyboard), (2, pointer)):
            scope["PORTALS"][device] = (bus, "session", None, (600, 400), api["policy_revision"]())
        api["close_portals"]({"enabled", "input"})
        pointer.close_sync.assert_called_once_with(None)
        keyboard.close_sync.assert_not_called()
        api["close_portals"]({"enabled", "screen"})
        keyboard.close_sync.assert_called_once_with(None)

    def test_replacing_same_policy_closes_old_channels(self):
        bus = Mock()
        bus.is_closed.return_value = False
        self.path.write_text("[]")
        revision = api["policy_revision"]()
        scope["PORTALS"][3] = (bus, "session", None, (600, 400), revision)
        replacement = self.path.with_suffix(".new")
        replacement.write_text("[]")
        replacement.replace(self.path)
        api["close_portals"](api["FULL"])
        bus.close_sync.assert_called_once_with(None)
        self.assertFalse(scope["PORTALS"])

    def test_same_grant_replaced_during_hover_or_chord(self):
        with patch.dict(scope, run=Mock(return_value=answer("all"))):
            self.assertEqual(api["configure"](), 0)
        gio, glib = Mock(), Mock()
        glib.Variant.side_effect = lambda signature, value: value
        for key, pointer, expected in (
                (None, "left", ["NotifyPointerMotionAbsolute"]),
                (None, "scroll_down", ["NotifyPointerMotionAbsolute"]),
                ("Ctrl+L", None, ["NotifyKeyboardKeycode", "NotifyKeyboardKeycode"])):
            with self.subTest(key=key, pointer=pointer):
                events = []
                bus = Mock()
                bus.is_closed.return_value = False
                scope["PORTALS"][3] = (bus, "/session", 7, (800, 600), api["policy_revision"]())

                def deliver(dest, path, iface, method, args, *unused):
                    events.append((method, args[-1]))
                    if len(events) == 1:
                        replacement = self.path.with_suffix(".new")
                        replacement.write_bytes(self.path.read_bytes())
                        replacement.chmod(0o600)
                        replacement.replace(self.path)
                    return Mock()

                bus.call_sync.side_effect = deliver
                with patch.dict(scope, foreground=lambda: "test"), patch("time.sleep"):
                    with self.assertRaisesRegex(ValueError, "Permissions changed"):
                        api["submit_portal"](gio, glib, key, None if key else (10, 12),
                                            (800, 600), lambda: "test", pointer)
                self.assertEqual([name for name, value in events], expected)
                if len(events) == 2:
                    self.assertEqual(events[-1][1], 0)
                bus.close_sync.assert_called_once_with(None)
                self.assertFalse(scope["PORTALS"])

    def test_idle_frame_without_portal_is_discarded_before_next_request(self):
        for reason in ("lock", "timeout", "replacement", "unavailable"):
            with self.subTest(reason=reason):
                frame = ("token", scope["time"].monotonic() - (121 if reason == "timeout" else 0),
                         (), b"", api["ASK"], None)
                if reason == "replacement":
                    frame = (*frame[:-1], ("old",))
                unlocked = Mock(return_value=reason != "lock")
                if reason == "unavailable":
                    unlocked.side_effect = subprocess.TimeoutExpired("lock", 3)
                with patch.dict(scope, frame=frame, unlocked=unlocked), patch("os.read", return_value=b"ping\n"), \
                        patch("select.select", return_value=([0], [], [])), patch("sys.stdin") as stdin:
                    stdin.fileno.return_value = 0
                    lines = api["requests"]()
                    self.assertEqual(next(lines), b"ping")
                    self.assertIsNone(scope["frame"])
                    lines.close()

    def test_revoke_while_reading_state(self):
        def revoke():
            self.path.write_text("[]")
            self.path.chmod(0o600)
            return [{"enabled": True, "name": "private"}]

        with patch.dict(scope, outputs=revoke), self.assertRaisesRegex(ValueError, "disabled"):
            call("desktop_state", {})

    def test_valid_idle_frame_survives_until_end_of_stream(self):
        frame = ("token", scope["time"].monotonic(), (), b"", api["ASK"], None)
        with patch.dict(scope, frame=frame), patch("os.read", side_effect=[b"ping\n", b""]), \
                patch("select.select", return_value=([0], [], [])), patch("sys.stdin") as stdin:
            stdin.fileno.return_value = 0
            lines = api["requests"]()
            self.assertEqual(next(lines), b"ping")
            self.assertEqual(scope["frame"], frame)
            self.assertEqual(list(lines), [])
            self.assertIsNone(scope["frame"])

    def test_idle_revocation_closes_device_channels(self):
        bus = Mock()
        bus.is_closed.return_value = False
        scope["PORTALS"][1] = (bus, "session", None, (600, 400), api["policy_revision"]())
        with patch.dict(scope, permissions=lambda: api["ASK"]), patch("os.read", return_value=b""), patch("sys.stdin") as stdin:
            stdin.fileno.return_value = 0
            self.assertEqual(list(api["requests"]()), [])
        bus.close_sync.assert_called_once_with(None)
        self.assertFalse(scope["PORTALS"])


class InputReview(unittest.TestCase):
    def setUp(self):
        self.target = ("browser", "uuid", (1, "Virtual-0"), "1", 1.5, 900, 600, 20, 10, 500, 300)
        self.image = SimpleNamespace(crop=lambda bounds: SimpleNamespace(tobytes=lambda: b"original"))
        self.actions = []
        self.focus = self.target

        def submit(key, point, size, verify, pointer):
            verify()
            self.actions.append((key, point, size, pointer))

        directory = self.enterContext(tempfile.TemporaryDirectory())
        mocked = patch.dict(scope, POLICY=Path(directory) / "policy",
                            permissions=lambda: api["ASK"], INPUT_ENABLED=True, frame=None, unlocked=lambda: True,
                            foreground=lambda: self.focus, approve=lambda label: None,
                            capture=lambda target: self.image, portal_input=submit)
        mocked.start()
        self.addCleanup(mocked.stop)
        self.enterContext(patch("os.getuid", return_value=1000))

    def arm(self):
        scope["frame"] = ("token", scope["time"].monotonic(), self.target,
                          api["fingerprint"](self.image, self.target), scope["permissions"](), scope["policy_revision"]())

    @patch("time.sleep")
    def test_separate_persistent_grants_revoke_and_preserve_frame_guard(self, _):
        self.image.width, self.image.height = 900, 600
        self.image.save = lambda data, format: data.write(b"fixture")
        for flags, prompts in (({"enabled", "screen"}, 1), ({"enabled", "input"}, 1),
                               ({"enabled", "input", "screen"}, 0)):
            with patch.dict(scope, permissions=lambda: flags, approve=Mock()):
                token = json.loads(call("desktop_view", {})[0]["text"])["frame"]
                call("desktop_input", {"frame": token, "key": "Tab"})
                self.assertEqual(scope["approve"].call_count, prompts)
                with self.assertRaises(ValueError):
                    call("desktop_input", {"frame": token, "key": "Tab"})
        with patch.dict(scope, permissions=lambda: {"enabled", "input", "screen"}):
            self.arm()
            scope["permissions"] = lambda: {"enabled"}
            with self.assertRaisesRegex(ValueError, "Permissions changed"):
                call("desktop_input", {"frame": "token", "key": "Tab"})

    def test_same_flags_after_revocation_need_new_pixels(self):
        with tempfile.TemporaryDirectory() as tmp:
            policy = Path(tmp) / 'desktop-agent.json'
            policy.write_text('["enabled", "input", "screen"]')
            with patch.dict(scope, POLICY=policy, permissions=lambda: api["FULL"]):
                self.arm()
                policy.write_text("[]")
                new = policy.with_suffix(".new")
                new.write_text('["enabled", "input", "screen"]')
                new.replace(policy)
                with self.assertRaisesRegex(ValueError, "Permissions changed"):
                    call("desktop_input", {"frame": "token", "key": "Tab"})
                self.assertEqual(self.actions, [])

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

    @patch("time.sleep")
    def test_shortcut_review_and_release_order(self, _sleep):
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

    def test_physical_keys_and_owner_only_portal(self):
        for key, code in (("q", 16), ("a", 30), ("z", 44), ("0", 11), ("/", 53)):
            self.assertEqual(api["KEYS"][key], code)
            self.arm()
            call("desktop_input", {"frame": "token", "key": key})
        self.actions.clear()
        self.target = self.focus = ("org.freedesktop.impl.portal.desktop.kde", *self.target[1:])
        self.arm()
        with self.assertRaisesRegex(ValueError, "owner"):
            call("desktop_input", {"frame": "token", "key": "Enter"})
        self.assertFalse(self.actions)

    def test_invalid_requests_consume_frame(self):
        for args in ({"key": "Ctrl+V"}, {"key": "Enter", "text": "cmd"}, {"x": True, "y": 30},
                     {"x": 20, "y": 50}, {"x": 780, "y": 50}, {"x": 99, "y": 99, "key": "Tab"}):
            self.arm()
            with self.assertRaises(ValueError):
                call("desktop_input", dict(frame="token", **args))
            self.assertIsNone(scope["frame"])
        self.assertEqual(self.actions, [])

    @patch("time.sleep")
    def test_blink_requires_exact_return_and_unchanged_target(self, _sleep):
        changed = SimpleNamespace(crop=lambda bounds: SimpleNamespace(tobytes=lambda: b"caret"))
        for case in ("match", "changed", "focus"):
            self.focus = self.target
            self.actions.clear()
            self.arm()
            def capture(target):
                if case == "focus":
                    self.focus = ("other",)
                return self.image if case != "changed" else changed
            images = iter([changed])
            with patch.dict(scope, capture=lambda t: next(images, None) or capture(t)):
                if case == "match":
                    call("desktop_input", {"frame": "token", "key": "a"})
                    self.assertEqual(len(self.actions), 1)
                else:
                    with self.assertRaises(ValueError):
                        call("desktop_input", {"frame": "token", "key": "a"})
                    self.assertFalse(self.actions)
                self.assertIsNone(scope["frame"])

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
                scope["frame"] = ("token", -500, self.target, b"", api["ASK"], scope["policy_revision"]())
            with patch.dict(scope, approve=change), self.assertRaises(ValueError):
                call("desktop_input", {"frame": "token", "key": "Tab"})
        self.assertEqual(self.actions, [])

    def test_no_portal_prompt_after_stale_approval(self):
        for reason in ("locked", "expired", "display changed"):
            self.focus = self.target
            self.arm()
            def change(label):
                if reason == "locked":
                    scope["unlocked"] = lambda: False
                elif reason == "expired":
                    scope["time"] = SimpleNamespace(monotonic=lambda: 10**12, sleep=Mock())
                else:
                    self.focus = (*self.target[:4], 2, *self.target[5:])
            with patch.dict(scope, approve=change, portal_input=Mock()):
                with self.assertRaisesRegex(ValueError, reason):
                    call("desktop_input", {"frame": "token", "key": "Tab"})
                scope["portal_input"].assert_not_called()
                self.assertIsNone(scope["frame"])


if __name__ == '__main__':
    unittest.main()
