#!/usr/bin/env python3
"""Regression tests for Mawj Tailscale diagnostics, failed-unit recovery, and bind order."""
from __future__ import annotations

import ast
import copy
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import runpy
import stat
import subprocess
import sys
import tempfile
import textwrap
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TAILSCALE_MOD = ROOT / "system_files/usr/lib/moos/moos_tailscale.py"
PANEL = ROOT / "system_files/usr/bin/mo-pc-remote"
CONTROL = ROOT / "system_files/usr/bin/moos-control"
OPEN = ROOT / "system_files/usr/bin/moos-open"
SELFCHECK = ROOT / "system_files/usr/bin/moos-selfcheck"
STATUS = ROOT / "system_files/usr/libexec/moos-settings-status"
KCM_QML = ROOT / "moos-settings-kcm/modules/remote/ui/main.qml"
PORTAL_BRIDGE = ROOT / "moremote/agent-linux/PortalBridge.cs"
PROGRAM_CS = ROOT / "moremote/agent-linux/Program.cs"

NOW = datetime(2026, 12, 21, 4, 30, 0, tzinfo=timezone.utc)


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TS = load_module(TAILSCALE_MOD, "moos_tailscale_test")


def healthy_node(**overrides):
    node = {
        "BackendState": "Running",
        "Health": [],
        "Self": {
            "UserID": 7, "HostName": "moos",
            "DNSName": "moos-1.tailtest.ts.net.",
            "Online": True,
            "Expired": None,
            "KeyExpiry": "2027-04-17T00:31:33Z",
        },
        "Peer": {
            "peer-iphone": {
                "UserID": 7, "HostName": "localhost",
                "DNSName": "testphone.tailtest.ts.net.",
                "OS": "iOS",
                "Online": True,
                "Expired": None,
                "KeyExpiry": "2027-05-01T00:00:00Z",
                "LastSeen": "2026-12-21T04:20:00.1Z",
            }
        },
    }
    node.update(overrides)
    return node


def healthy_serve(port=8765):
    return {
        "TCP": {"443": {"HTTPS": True}},
        "Web": {
            "moos-1.tailtest.ts.net:443": {
                "Handlers": {"/": {"Proxy": f"http://127.0.0.1:{port}"}}
            }
        },
    }


class SessionReadback(unittest.TestCase):
    def setUp(self):
        self.scope = "account-" + "c" * 24
        self.snapshot = dict(credentialScope=self.scope, firstRun=False, preLogin=False, locked=False,
                             lockoutSeconds=0, input={"ready": True})
        self.node = healthy_node()
        self.node["Self"].pop("KeyExpiry")
        self.node["Peer"] = {}
        self.diag = TS.inspect(self.node, healthy_serve(8877), port=8877, now=NOW)
        self.endpoint = (42, 8877, 37, 10)
        self.units = ("a" * 32, "b" * 32)

    def test_endpoint_needs_the_current_service_and_a_private_regular_file(self):
        uid = os.getuid()
        group = f"0::/user.slice/user-{uid}.slice/user@{uid}.service/app.slice/mo-remote-personal.service"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "endpoint.json"
            path.write_text(json.dumps({"schema": 1, "pid": 42, "port": 8877}))
            path.chmod(0o600)
            real_open = os.open
            def redirect(name, flags):
                self.assertEqual(name, f"/run/user/{uid}/mo-remote/endpoint.json")
                self.assertTrue(flags & os.O_NOFOLLOW)
                return real_open(path, flags)
            with patch.object(TS.os, "open", side_effect=redirect), \
                    patch.object(TS.Path, "read_text", return_value=group) as cgroup:
                self.assertEqual(TS._session_endpoint()[:2], (42, 8877))
                cgroup.return_value = group + "-old"
                self.assertIsNone(TS._session_endpoint())
                cgroup.return_value = group
                path.chmod(0o644)
                self.assertIsNone(TS._session_endpoint())
                path.chmod(0o600)
                path.write_text(json.dumps({"schema": True, "pid": 42, "port": 8877}))
                self.assertIsNone(TS._session_endpoint())

    def test_unit_check_only_reads_enabled_active_units(self):
        def read(argv, **kwargs):
            self.assertEqual(argv[:3], ["/usr/bin/systemctl", "--user", "show"])
            timer = argv[3] == "mo-remote-watchdog.timer"
            identity = self.units[int(timer)]
            state = timer_state if timer else "active"
            return types.SimpleNamespace(stdout=f"ActiveState={state}\nUnitFileState=enabled\nInvocationID={identity}")
        with patch.object(TS.subprocess, "run", side_effect=read):
            timer_state = "active"
            self.assertEqual(TS._session_units(), self.units)
            timer_state = "inactive"
            self.assertIsNone(TS._session_units())

    def test_two_independent_requests_same_account_no_secrets(self):
        def command(argv, **kwargs):
            self.assertEqual(argv[0], "/usr/bin/curl")
            self.assertEqual(argv[1], "-qfsS")
            self.assertEqual(argv[2:4], ["--noproxy", "*"])
            self.assertLessEqual(kwargs["timeout"], 5)
            self.assertNotIn("-k", argv)
            self.assertNotIn("-L", argv)
            return types.SimpleNamespace(stdout=json.dumps(self.snapshot) + "\n200")

        with patch.object(TS, "_session_units", return_value=self.units), \
                patch.object(TS, "_session_endpoint", return_value=self.endpoint), \
                patch.object(TS, "collect", return_value=self.diag) as collect, \
                patch.object(TS.subprocess, "run", side_effect=command) as run:
            report = TS.session_report()
        self.assertTrue(report["stable"])
        self.assertFalse(report["viewerVerified"])
        self.assertEqual(report["privateRequests"], 2)
        self.assertEqual([x.args[0][-1] for x in run.call_args_list],
                         ["http://127.0.0.1:8877/api/status"] + [self.diag["url"] + "api/status"] * 2)
        self.assertEqual(collect.call_count, 2)
        self.assertNotIn(self.scope, json.dumps(report))
        self.assertNotIn(self.diag["dnsName"], json.dumps(report))

    def test_invalid_or_locked_response_cannot_count_as_ready(self):
        for change in (dict(locked=True), dict(locked=0), dict(lockoutSeconds=True),
                       dict(lockoutSeconds=2), dict(preLogin=True), dict(firstRun=True),
                       dict(input={"ready": 1}), dict(credentialScope="greeter")):
            reply = json.dumps({**self.snapshot, **change}) + "\n200"
            with patch.object(TS.subprocess, "run", return_value=types.SimpleNamespace(stdout=reply)):
                self.assertIsNone(TS._ready_scope("https://test.ts.net/"))
        with patch.object(TS.subprocess, "run", return_value=types.SimpleNamespace(
                stdout=json.dumps(self.snapshot) + "\n302")):
            self.assertIsNone(TS._ready_scope("https://test.ts.net/"))

    def test_stale_route_changed_account_restart_and_timeout_refuse(self):
        for case in ("disabled", "offline", "other_account", "timeout", "new_unit", "new_pid", "reroute"):
            units = [self.units, self.units]
            endpoints = [self.endpoint, self.endpoint]
            routes = [self.diag, self.diag]
            replies = [self.scope] * 3
            if case == "disabled":
                units[0] = None
            if case == "offline":
                routes[0] = dict(self.diag, url="", state="self_offline")
            if case == "other_account":
                replies[-1] = "account-" + "d" * 24
            if case == "timeout":
                replies[-1] = subprocess.TimeoutExpired("curl", 5)
            if case == "new_unit":
                units[-1] = ("f" * 32, self.units[1])
            if case == "new_pid":
                endpoints[-1] = (43, 8877, 38, 11)
            if case == "reroute":
                routes[-1] = dict(self.diag, url="https://else.ts.net/")
            with patch.object(TS, "_session_units", side_effect=units), \
                    patch.object(TS, "_session_endpoint", side_effect=endpoints), \
                    patch.object(TS, "collect", side_effect=routes), \
                    patch.object(TS, "_ready_scope", side_effect=replies) as probe:
                report = TS.session_report()
                self.assertFalse(report["stable"], case)
                if case in ("disabled", "offline"):
                    self.assertEqual(probe.call_count, int(case == "offline"))


class TailscaleDiagnosticsTests(unittest.TestCase):
    def test_healthy_node_and_serve(self):
        diag = TS.inspect(healthy_node(), healthy_serve(), port=8765, now=NOW)
        self.assertEqual(diag["state"], "ok")
        self.assertTrue(diag["serveOk"])
        self.assertEqual(diag["url"], "https://moos-1.tailtest.ts.net/")
        self.assertFalse(diag["hasLegacyAudioMount"])
        self.assertEqual(diag["expiredPeers"], [])
        self.assertEqual(diag["expiringPeers"], [])
        self.assertEqual(diag["duplicateHost"], "")
        self.assertIsNone(TS.warning_messages(diag))

    def test_status_route_shadow_and_tcp_forward_are_not_a_private_link(self):
        for alias in ("/api", "/api/", "/api/status", None):
            serve = healthy_serve()
            if alias:
                handlers = next(iter(serve["Web"].values()))["Handlers"]
                handlers[alias] = {"Proxy": "http://localhost:9000"}
            else:
                serve["TCP"]["443"]["TCPForward"] = "127.0.0.1:9000"
            diag = TS.inspect(healthy_node(), serve, now=NOW)
            self.assertEqual(diag["state"], "serve_mismatch")
            self.assertFalse(diag["url"])

    def test_running_daemon_cannot_publish_offline_or_unknown_link(self):
        for flag in (False, None, 1, 0, "true", {}):
            node = healthy_node()
            if flag is None:
                del node["Self"]["Online"]
            else:
                node["Self"]["Online"] = flag
            diag = TS.inspect(node, healthy_serve(), now=NOW)
            self.assertTrue(diag["serveOk"])  # configuration is still present
            self.assertEqual(diag["url"], "")
            self.assertEqual(diag["state"], "self_offline" if flag is False else "online_unknown")
            self.assertNotEqual(TS.status_label(diag), TS.status_label({"state": "ok"}))
            ar, en = TS.warning_messages(diag)
            self.assertIn("Tailscale", ar)
            self.assertIn("Tailscale", en)
        node["Self"]["Online"] = False
        exposed = dict(healthy_serve(), AllowFunnel={"moos-1.tailtest.ts.net:443": True})
        self.assertEqual(TS.inspect(node, exposed, now=NOW)["state"], "serve_funnel")

    def test_expired_online_iphone_peer_is_detected_and_named(self):
        # Exact shape observed on the live V3 on 2026-12-21: plain `tailscale status`
        # hid expiry while Tailscale dropped the route and rejected every ping.
        node = healthy_node()
        node["Peer"]["peer-iphone"]["Expired"] = True
        node["Peer"]["peer-iphone"]["KeyExpiry"] = "2026-12-20T17:39:21Z"
        node["Peer"]["peer-win"] = {
            "UserID": 7, "HostName": "TestDesktop",
            "DNSName": "testdesktop.tailtest.ts.net.",
            "OS": "windows",
            "Online": False,
            "Expired": True,
            "KeyExpiry": "2026-12-20T16:43:29Z",
            "LastSeen": "2026-10-18T23:33:52.1Z",
        }
        diag = TS.inspect(node, healthy_serve(), port=8765, now=NOW)
        self.assertEqual(diag["state"], "peer_expired")
        self.assertTrue(diag["serveOk"])
        self.assertEqual([p["name"] for p in diag["expiredPeers"]], ["testphone", "testdesktop"])
        ar, en = TS.warning_messages(diag)
        self.assertIn("testphone", ar)
        self.assertIn("testphone", en)
        self.assertNotIn("localhost", en)
        self.assertIn("login.tailscale.com/admin/machines", en)

    def test_past_key_expiry_detected_even_without_expired_boolean(self):
        node = healthy_node()
        node["Peer"]["peer-iphone"]["Expired"] = None
        node["Peer"]["peer-iphone"]["KeyExpiry"] = "2026-12-20T17:39:21Z"
        diag = TS.inspect(node, healthy_serve(), port=8765, now=NOW)
        self.assertEqual(diag["state"], "peer_expired")
        self.assertEqual(diag["expiredPeers"][0]["name"], "testphone")

    def test_expiring_soon_warning_for_peer_and_self(self):
        node = healthy_node()
        node["Self"]["KeyExpiry"] = "2026-12-30T00:00:00Z"
        node["Peer"]["peer-iphone"]["KeyExpiry"] = "2026-12-25T00:00:00Z"
        diag = TS.inspect(node, healthy_serve(), port=8765, now=NOW)
        self.assertEqual(diag["state"], "expiring_soon")
        self.assertEqual(diag["selfExpiryDays"], 8)
        self.assertEqual(diag["expiringPeers"][0]["daysLeft"], 3)
        ar, en = TS.warning_messages(diag)
        self.assertIn("testphone", ar)
        self.assertIn("this PC", en)

    def test_self_expired_needs_login_and_stopped_states(self):
        node = healthy_node()
        node["Self"]["Expired"] = True
        diag = TS.inspect(node, healthy_serve(), now=NOW)
        self.assertEqual(diag["state"], "self_expired")
        self.assertTrue(diag["serveOk"])
        self.assertEqual(diag["url"], "")
        node["Self"].update(Expired=False, KeyExpiry=NOW.isoformat())
        self.assertEqual(TS.inspect(node, healthy_serve(), now=NOW)["url"], "")
        node["Self"]["KeyExpiry"] = "2027-01-30T00:00:00Z"
        self.assertTrue(TS.inspect(node, healthy_serve(), now=NOW)["url"])
        self.assertEqual(TS.inspect(healthy_node(BackendState="NeedsLogin"), None, now=NOW)["state"], "needs_login")
        self.assertEqual(TS.inspect(healthy_node(BackendState="Stopped"), None, now=NOW)["state"], "stopped")

    def test_serve_mismatch_prevents_port_prefix_false_positive(self):
        # Old substring check matched "127.0.0.1:876" inside "127.0.0.1:8765".
        diag = TS.inspect(healthy_node(), healthy_serve(port=8765), port=876, now=NOW)
        self.assertFalse(diag["serveOk"])
        self.assertEqual(diag["state"], "serve_mismatch")
        self.assertEqual(diag["url"], "")

    def test_serve_missing_and_funnel_refused_while_separate_funnel_allowed(self):
        self.assertEqual(TS.inspect(healthy_node(), {}, port=8765, now=NOW)["state"], "serve_missing")
        self.assertEqual(TS.inspect(healthy_node(), None, port=8765, now=NOW)["state"], "serve_missing")

        exposed = copy.deepcopy(healthy_serve(8765))
        exposed["AllowFunnel"] = {"moos-1.tailtest.ts.net:443": True}
        diag = TS.inspect(healthy_node(), exposed, port=8765, now=NOW)
        self.assertEqual(diag["state"], "serve_funnel")
        self.assertEqual(diag["url"], "")

        separate = copy.deepcopy(healthy_serve(8765))
        separate["TCP"]["10000"] = {"HTTPS": True}
        separate["Web"]["moos-1.tailtest.ts.net:10000"] = {
            "Handlers": {"/": {"Proxy": "http://127.0.0.1:8102"}}
        }
        separate["AllowFunnel"] = {"moos-1.tailtest.ts.net:10000": True}
        self.assertEqual(TS.inspect(healthy_node(), separate, port=8765, now=NOW)["state"], "ok")

    def test_legacy_audio_mount_detected_from_parsed_json_only(self):
        serve = healthy_serve(8765)
        serve["Web"]["moos-1.tailtest.ts.net:443"]["Handlers"]["/audio"] = {
            "Proxy": "http://127.0.0.1:8775"
        }
        diag = TS.inspect(healthy_node(), serve, port=8765, now=NOW)
        self.assertTrue(diag["hasLegacyAudioMount"])
        clean = healthy_serve(8765)
        clean["Web"]["moos-1.tailtest.ts.net:443"]["Handlers"]["/"] = {
            "Proxy": "http://127.0.0.1:8765"
        }
        self.assertFalse(TS.inspect(healthy_node(), clean, port=8765, now=NOW)["hasLegacyAudioMount"])

    def test_duplicate_offline_bare_hostname_is_reported(self):
        node = healthy_node()
        node["Peer"]["old-moos"] = {
            "UserID": 7, "HostName": "moos",
            "DNSName": "moos.tailtest.ts.net.",
            "OS": "linux",
            "Online": False,
            "KeyExpiry": "2027-03-12T12:47:09Z",
            "LastSeen": "2026-12-13T18:11:47.1Z",
        }
        diag = TS.inspect(node, healthy_serve(), port=8765, now=NOW)
        self.assertEqual(diag["state"], "ok")
        self.assertEqual(diag["duplicateHost"], "moos.tailtest.ts.net")
        ar, en = TS.warning_messages(diag)
        self.assertIn("moos.tailtest.ts.net", ar)
        self.assertIn("moos-1.tailtest.ts.net", en)

    def test_missing_or_malformed_cli_never_claims_ok(self):
        with patch.object(TS.subprocess, "run", side_effect=FileNotFoundError):
            diag = TS.collect(port=8765)
            self.assertEqual(diag["state"], "unavailable")
            self.assertFalse(diag["available"])
        bad = subprocess.CompletedProcess(["tailscale"], 0, stdout="{not-json", stderr="")
        with patch.object(TS.subprocess, "run", return_value=bad):
            diag = TS.collect(port=8765)
            self.assertEqual(diag["state"], "unknown")
            self.assertTrue(diag["available"])
        self.assertEqual(TS.inspect("bad", None, now=NOW)["state"], "unknown")
        self.assertEqual(TS.inspect({}, None, now=NOW)["state"], "unknown")

    def test_parse_iso_utc_handles_nanoseconds_and_zero_sentinel(self):
        self.assertIsNone(TS.parse_iso_utc("0001-01-01T00:00:00Z"))
        self.assertIsNone(TS.parse_iso_utc(""))
        self.assertIsNone(TS.parse_iso_utc(None))
        parsed = TS.parse_iso_utc("2026-12-20T17:39:21.123456789Z")
        self.assertEqual(parsed, datetime(2026, 12, 20, 17, 39, 21, 123456, tzinfo=timezone.utc))


class RecoveryAndStartupContractTests(unittest.TestCase):
    def test_moos_control_recovers_failed_enabled_unit_but_refuses_disabled(self):
        source = CONTROL.read_text(encoding="utf-8")
        self.assertIn('"reset-failed", REMOTE_UNIT', source)
        self.assertIn('if state == "failed":', source)
        # Extract remote() and test with mocked systemctl calls.
        tree = ast.parse(source)
        remote_fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "remote")

        class Unavailable(Exception):
            pass

        def invoke(verb, state, enabled):
            calls = []

            def fake_run(argv, timeout=None):
                calls.append(list(argv))

            def fake_subproc(argv, **kwargs):
                calls.append(list(argv))
                rc = 0 if (argv[:3] == ["systemctl", "--user", "is-enabled"] and enabled) or argv[2] in ("reset-failed", "start", "try-restart") else 1
                return subprocess.CompletedProcess(argv, rc, stdout="", stderr="")

            ns = {
                "REMOTE_VALUES": ("on", "off", "restart"),
                "REMOTE_UNIT": "mo-remote-personal.service",
                "REMOTE_RUNNING": ("active", "activating", "reloading"),
                "REMOTE_STATE_TIMEOUT": 5,
                "REMOTE_RESTART_TIMEOUT": 20,
                "Unavailable": Unavailable,
                "one_of": lambda v, allowed, name: None,
                "run": fake_run,
                "subprocess": types.SimpleNamespace(run=fake_subproc, DEVNULL=-1, TimeoutExpired=subprocess.TimeoutExpired),
                "remote_state": lambda: state,
                "remote_came_up": lambda: (True, "active"),
                "disable_login_remote": lambda: None,
            }
            exec(compile(ast.Module(body=[remote_fn], type_ignores=[]), str(CONTROL), "exec"), ns)
            return ns["remote"](verb), calls

        msg, calls = invoke("on", "failed", True)
        self.assertIn("Mawj on", msg)
        self.assertEqual(calls[0], ["systemctl", "--user", "reset-failed", "mo-remote-personal.service"])
        self.assertEqual(calls[1], ["systemctl", "--user", "enable", "--now", "mo-remote-personal.service"])

        msg, calls = invoke("restart", "failed", True)
        self.assertIn("restarted", msg)
        self.assertEqual(calls[-2], ["systemctl", "--user", "reset-failed", "mo-remote-personal.service"])
        self.assertEqual(calls[-1], ["systemctl", "--user", "start", "mo-remote-personal.service"])

        with self.assertRaises(Unavailable):
            invoke("restart", "failed", False)
        with self.assertRaises(Unavailable):
            invoke("restart", "inactive", True)

    def test_moos_open_remote_ctl_recovers_failed_only_when_enabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root / "calls"
            bin_dir = root / "bin"
            bin_dir.mkdir()
            fake_systemctl = bin_dir / "systemctl"
            fake_systemctl.write_text(textwrap.dedent(f"""\
                #!/usr/bin/bash
                printf '%s\\n' "$*" >> '{log}'
                case "$*" in
                    "--user is-enabled --quiet mo-remote-personal.service") exit "${{FAKE_ENABLED:-1}}" ;;
                    "--user is-failed --quiet mo-remote-personal.service") exit "${{FAKE_FAILED:-1}}" ;;
                    *) exit 0 ;;
                esac
            """), encoding="utf-8")
            fake_systemctl.chmod(0o755)
            source = OPEN.read_text(encoding="utf-8")
            start = source.index('REMOTE_UNIT="mo-remote-personal.service"')
            end = source.index("\n# One confirmed moai-do action", start)
            snippet = source[start:end]

            def run_ctl(args, enabled, failed):
                log.write_text("", encoding="utf-8")
                env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}",
                       "FAKE_ENABLED": "0" if enabled else "1",
                       "FAKE_FAILED": "0" if failed else "1"}
                subprocess.run(
                    ["bash", "-c", f"notify() {{ :; }}\nlocalized_message() {{ printf '%s' \"$1\"; }}\n{snippet}\nremote_ctl {args}"],
                    env=env, check=True, timeout=10,
                )
                return log.read_text(encoding="utf-8").splitlines()

            # Enabled + failed + try-restart -> reset-failed then start.
            lines = run_ctl("try-restart", enabled=True, failed=True)
            self.assertIn("--user reset-failed mo-remote-personal.service", lines)
            self.assertIn("--user start mo-remote-personal.service", lines)
            # Disabled + failed + try-restart -> never starts.
            lines = run_ctl("try-restart", enabled=False, failed=True)
            self.assertNotIn("--user start mo-remote-personal.service", lines)
            self.assertIn("--user try-restart mo-remote-personal.service", lines)
            # Failed + enable --now -> clears failed before enabling.
            lines = run_ctl("enable --now", enabled=False, failed=True)
            self.assertLess(
                lines.index("--user reset-failed mo-remote-personal.service"),
                lines.index("--user enable --now mo-remote-personal.service"),
            )

    def test_panel_start_and_operator_escalation_guards(self):
        source = PANEL.read_text(encoding="utf-8")
        tree = ast.parse(source)
        app = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "App")
        start_src = ast.get_source_segment(source, next(n for n in app.body if isinstance(n, ast.FunctionDef) and n.name == "start"))
        setup_src = ast.get_source_segment(source, next(n for n in app.body if isinstance(n, ast.FunctionDef) and n.name == "_setup_anywhere"))
        self.assertIn("threading.Thread", start_src)
        self.assertIn('"reset-failed"', start_src)
        self.assertNotIn("_sync_service_buttons(True)", start_src)
        self.assertIn("ok,err=enable_anywhere()", setup_src)
        self.assertIn("if not ok:", setup_src)
        self.assertIn("moos_tailscale", source)
        self.assertIn("self.ts_warning", source)

    def test_settings_status_and_qml_wire_tailscale_without_changing_remote_keys(self):
        ns = runpy.run_path(str(STATUS))
        probe = ns["remote_tailscale_state"]
        fake_diag = TS.inspect(
            {**healthy_node(), "Peer": {"p": {"UserID": 7, "HostName": "localhost", "DNSName": "testphone.tailtest.ts.net.",
                                              "OS": "iOS", "Online": True, "Expired": True,
                                              "KeyExpiry": "2026-12-20T17:39:21Z"}}},
            healthy_serve(), port=8765, now=NOW)
        fake_ts = types.SimpleNamespace(
            collect=lambda timeout=1.5: fake_diag,
            warning_messages=TS.warning_messages,
            status_label=TS.status_label,
            _empty=TS._empty,
        )
        with patch.dict(probe.__globals__, {"moos_tailscale": fake_ts}), \
             patch.object(ns["shutil"], "which", return_value="/usr/bin/mo-pc-remote"):
            ts_state = probe()
        self.assertEqual(ts_state["state"], "peer_expired")
        self.assertIn("testphone", ts_state["warningAr"])
        self.assertIn("testphone", ts_state["warningEn"])
        qml = KCM_QML.read_text(encoding="utf-8")
        self.assertIn("kcm.status.remoteTailscale", qml)
        self.assertIn("visible: root.tsHasWarning", qml)

    def test_portal_helpers_defer_start_until_after_loopback_bind(self):
        bridge = PORTAL_BRIDGE.read_text(encoding="utf-8")
        self.assertIn("bool deferStart = false", bridge)
        self.assertIn("public void Start()", bridge)
        self.assertIn("if (!wasStarted)", bridge)
        program = PROGRAM_CS.read_text(encoding="utf-8")
        self.assertIn("new PortalBridge(deferStart: true)", program)
        self.assertIn("new PortalBridge(inputOnly: true, deferStart: true)", program)
        bind = program.index("if (!await ListenerStartup.TryStartAsync(app))")
        exit75 = program.index("return 75;", bind)
        p_start = program.index("portal.Start();", exit75)
        i_start = program.index("nativeInput.Start();", p_start)
        listening = program.index('Log.Info($"Linux server listening on loopback', i_start)
        self.assertLess(bind, exit75)
        self.assertLess(exit75, p_start)
        self.assertLess(p_start, i_start)
        self.assertLess(i_start, listening)

    def test_selfcheck_parses_and_uses_tailscale_diagnostics(self):
        result = subprocess.run(["bash", "-n", str(SELFCHECK)], capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        source = SELFCHECK.read_text(encoding="utf-8")
        self.assertIn("is-failed mo-remote-personal.service", source)
        self.assertIn("moos_tailscale.collect", source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
