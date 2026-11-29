#!/usr/bin/env python3
"""Gate: the moos-station MCP server speaks MCP, stays read-only and reports what it claims.

docs/MCP.md: "Prove it runs here before you commit it. Drive it over stdio and confirm
initialize and tools/list return." This drives the real script over stdio with a private
HOME (no host command is needed for the two tools exercised here) and checks:

  * initialize answers with the requested protocol and a tools capability;
  * tools/list offers exactly the four read-only tools, each with an empty input schema;
  * live_copies finds a user-local KWin package with no image counterpart, and a documented
    live-copy record, without touching anything;
  * store_state summarises the cached index, kept files, the last job and pending updates;
  * an unknown tool, an unknown method and a broken line are errors, not crashes;
  * the source contains no command that can change the machine (a planted one is found).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "scripts/mcp-moos-station.py"
MUTATING = re.compile(r'"(?:rpm-ostree|bootc|systemctl|flatpak|kwriteconfig6|qdbus[^"]*)",\s*"'
                      r'(?:upgrade|rebase|rollback|deploy|install|uninstall|switch|start|stop|restart|'
                      r'enable|disable|reset-failed|kill|--delete|unloadScript|loadScript|reconfigure)')


def converse(home: Path, lines: list[str]) -> list[dict]:
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(home), "LANG": "C.UTF-8",
           "XDG_RUNTIME_DIR": str(home / "run")}
    done = subprocess.run([sys.executable, str(SERVER)], input="\n".join(lines) + "\n", text=True,
                          capture_output=True, env=env, timeout=60)
    if done.returncode:
        raise AssertionError(done.stderr)
    return [json.loads(line) for line in done.stdout.splitlines() if line.strip()]


def call(name: str, message_id: int) -> str:
    return json.dumps({"jsonrpc": "2.0", "id": message_id, "method": "tools/call",
                       "params": {"name": name, "arguments": {}}})


class MoosStationServer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        (self.home / "run").mkdir()

    def test_protocol_and_tool_list(self):
        answers = converse(self.home, [
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                        "params": {"protocolVersion": "2025-06-18", "capabilities": {}}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
            json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "nope"}}),
            json.dumps({"jsonrpc": "2.0", "id": 4, "method": "resources/write"}),
            "{not json",
        ])
        by_id = {a.get("id"): a for a in answers}
        self.assertEqual(by_id[1]["result"]["protocolVersion"], "2025-06-18")
        self.assertIn("tools", by_id[1]["result"]["capabilities"])
        tools = by_id[2]["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["station_overview", "live_copies", "kwin_state", "store_state"])
        self.assertTrue(all("Read-only" in t["description"] and t["inputSchema"]["properties"] == {} for t in tools))
        self.assertEqual(by_id[3]["error"]["code"], -32602)
        self.assertEqual(by_id[4]["error"]["code"], -32601)
        self.assertEqual(by_id[None]["error"]["code"], -32700)
        self.assertEqual(len(answers), 5, "a notification must not be answered")

    def test_live_copies_and_store_state_read_a_private_home(self):
        package = self.home / ".local/share/kwin/scripts/moos-private-review"
        package.mkdir(parents=True)
        (package / "metadata.json").write_text("{}")
        record = self.home / ".local/state/moos/live-review-20261129"
        record.mkdir(parents=True)
        (record / "README").write_text("Live development copy (NOT signed delivery)\nRetire: remove it.\n")
        cache = self.home / ".cache/moos-store"
        cache.mkdir(parents=True)
        (cache / "index.json").write_text(json.dumps({
            "generation": {"generated_at": "2026-11-29T10:00:00Z"},
            "apps": [{"id": "a", "kind": "flatpak", "installed": True}, {"id": "b", "kind": "android"},
                     {"id": "c", "kind": "windows", "installed": True}],
            "retained": [{"id": "giada-windows", "bytes": 42}]}))
        (cache / "job.json").write_text(json.dumps({"action": "update", "state": "failed",
                                                    "items": [{"id": "x", "state": "failed", "message": "404"}]}))
        before = sorted(str(p) for p in self.home.rglob("*"))
        answers = converse(self.home, [call("live_copies", 1), call("store_state", 2)])
        live = json.loads(answers[0]["result"]["content"][0]["text"])
        store = json.loads(answers[1]["result"]["content"][0]["text"])
        self.assertIn(str(package), live["user_only_packages"])
        self.assertEqual(live["documented_live_copies"][0]["record"], str(record))
        self.assertEqual(store["index"]["installed_by_kind"], {"flatpak": 1, "windows": 1})
        self.assertEqual(store["index"]["kept_files"], [{"id": "giada-windows", "bytes": 42}])
        self.assertEqual(store["job.json"]["state"], "failed")
        self.assertEqual(store["updates.json"], "absent")
        self.assertEqual(sorted(str(p) for p in self.home.rglob("*")), before, "a read-only tool changed the home")

    def test_the_source_runs_nothing_that_changes_the_machine(self):
        source = SERVER.read_text(encoding="utf-8")
        self.assertIsNone(MUTATING.search(source))
        planted = source.replace('["rpm-ostree", "status", "--json"]', '["rpm-ostree", "upgrade", "--json"]')
        self.assertIsNotNone(MUTATING.search(planted), "the scanner must find a planted mutation")


if __name__ == "__main__":
    unittest.main(verbosity=1)
