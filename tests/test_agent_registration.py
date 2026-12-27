"""Private profiles only. Never invoke clients or access their real account files."""
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

api = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/register-desktop-agent.py"))


class Registration(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, {}, clear=True))

    def apply(self, client, write=True):
        return api["register"](self.home, client, "/usr/bin/moos-desktop-mcp",
                               "/path with spaces/browser", write)

    def test_profile_schemas_and_idempotence(self):
        for client, relative in api["CLIENTS"].items():
            with self.subTest(client=client):
                path = self.home / relative
                self.assertEqual(self.apply(client, False), "would register")
                self.assertFalse(path.exists())
                self.assertEqual(self.apply(client), "registered")
                data = path.read_bytes()
                entries = json.loads(data)["servers" if client == "vscode" else "mcpServers"]
                self.assertEqual(entries["moos-desktop"]["args"], ["--input"])
                self.assertEqual(entries["moos-browser"]["command"], "/path with spaces/browser")
                self.assertNotIn("autoApprove", entries["moos-desktop"])
                self.assertEqual(self.apply(client), "unchanged")
                self.assertEqual(path.read_bytes(), data)
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_keep_existing_entries_and_reject_conflicts(self):
        path = self.home / api["CLIENTS"]["cursor"]
        path.parent.mkdir()
        original = {"mcpServers": {"other": {"command": "custom"}}, "extra": ["موج"]}
        path.write_text(json.dumps(original))
        self.apply("cursor")
        updated = json.loads(path.read_bytes())
        self.assertEqual(updated["extra"], original["extra"])
        self.assertEqual(updated["mcpServers"]["other"], original["mcpServers"]["other"])
        for bad in ('{"mcpServers":{"moos-desktop":{"command":"personal"}}}',
                    '{"mcpServers":[]}', '{"a":1,"a":2}', '{// comment\n}'):
            path.write_text(bad)
            with self.assertRaises(ValueError):
                self.apply("cursor")
            self.assertEqual(path.read_text(), bad)
        path.unlink()
        path.symlink_to(self.home / "missing")
        with self.assertRaises(ValueError):
            self.apply("cursor")
        self.assertTrue(path.is_symlink())


if __name__ == "__main__":
    unittest.main()
