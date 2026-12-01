#!/usr/bin/env python3
"""The KWin script that tells the Touch Bar which program has the keyboard.

Runs the shipped moos-touchbar-context/contents/code/main.js under Node with a recorded
`workspace` and `callDBus`: a focused program's desktop-file name (or app id) reaches
org.moos.KeyboardPolicy.SetActiveApp once per change, a window title never does, docks
and desktops publish nothing, an id outside [A-Za-z0-9._-]{1,128} is dropped, and with no
policy service nothing is sent until the service exists. A copy that publishes the title
must fail. The image enables the script in /etc/xdg/kwinrc and the policy accepts it.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "system_files/usr/share/kwin/scripts/moos-touchbar-context"
SCRIPT = PACKAGE / "contents/code/main.js"

HARNESS = r'''
const fs = require("fs");
const vm = require("vm");
const calls = [];
let serviceUp = process.argv[3] === "up";
const handlers = [];
const sandbox = {
    callDBus: (service, path, iface, method, ...args) => {
        const callback = typeof args[args.length - 1] === "function" ? args.pop() : null;
        if (method === "NameHasOwner") { callback(serviceUp); return; }
        calls.push([service, path, iface, method, ...args]);
    },
    workspace: { activeWindow: null, windowActivated: { connect: f => handlers.push(f) } },
};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), sandbox);
const activate = w => handlers.forEach(f => f(w));
const win = (o) => Object.assign({ desktopWindow: false, dock: false, specialWindow: false,
                                   desktopFileName: "", resourceClass: "", caption: "" }, o);
activate(win({ desktopFileName: "org.kde.konsole", caption: "~ : bash — Konsole" }));
activate(win({ desktopFileName: "org.kde.konsole", caption: "another tab" }));
activate(win({ resourceClass: "thunderbird", caption: "Inbox — 3 unread" }));
activate(win({ desktopFileName: "bad id!", caption: "x" }));
activate(win({ dock: true, desktopFileName: "org.kde.plasmashell" }));
activate(win({ desktopFileName: "code" }));
serviceUp = !serviceUp;
activate(win({ desktopFileName: "org.kde.kate" }));
console.log(JSON.stringify(calls));
'''


def node() -> str | None:
    return shutil.which("node")


class TouchBarContextScript(unittest.TestCase):
    def run_script(self, script: Path, service: str) -> list:
        with tempfile.TemporaryDirectory(prefix="moos-touchbar-context-") as tmp:
            harness = Path(tmp) / "harness.js"
            harness.write_text(HARNESS)
            out = subprocess.run([node(), str(harness), str(script), service], capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0, out.stderr)
            return json.loads(out.stdout)

    def setUp(self):
        if node() is None:
            self.skipTest("node is not installed")

    def test_ids_only_once_per_change_and_never_a_title(self):
        calls = self.run_script(SCRIPT, "up")
        sent = [c[4] for c in calls]
        self.assertTrue(all(c[:4] == ["org.moos.KeyboardPolicy", "/KeyboardPolicy", "org.moos.KeyboardPolicy",
                                      "SetActiveApp"] for c in calls))
        self.assertEqual(sent, ["", "org.kde.konsole", "thunderbird", "", "code"],
                         "start-up clears, then each change is sent once; an invalid id and a dock clear once")

    def test_without_the_policy_service_nothing_is_sent_until_it_exists(self):
        calls = self.run_script(SCRIPT, "down")
        self.assertEqual([c[4] for c in calls], ["org.kde.kate"])

    def test_a_script_that_publishes_titles_is_refused(self):
        with tempfile.TemporaryDirectory(prefix="moos-touchbar-context-mutant-") as tmp:
            mutant = Path(tmp) / "main.js"
            text = SCRIPT.read_text()
            old = 'const id = String(window.desktopFileName || window.resourceClass || "");'
            self.assertEqual(text.count(old), 1)
            mutant.write_text(text.replace(old, 'const id = String(window.caption || "").replace(/[^A-Za-z0-9._-]/g, "_");'))
            sent = [c[4] for c in self.run_script(mutant, "up")]
            self.assertNotEqual(sent, ["", "org.kde.konsole", "thunderbird", "", "code"], "control: the title mutant differs")
            self.assertIn("Inbox___3_unread", sent, "control: the mutant really sends a title")


class Wiring(unittest.TestCase):
    def test_package_and_image_enable_it(self):
        meta = json.loads((PACKAGE / "metadata.json").read_text())
        self.assertEqual(meta["KPlugin"]["Id"], "moos-touchbar-context")
        self.assertIs(meta["KPlugin"]["EnabledByDefault"], True)
        self.assertEqual(meta["X-Plasma-MainScript"], "code/main.js")
        self.assertIn("moos-touchbar-contextEnabled=true", (ROOT / "system_files/etc/xdg/kwinrc").read_text())
        script = SCRIPT.read_text()
        self.assertNotIn("caption", script.replace("// ", ""), "the script never reads a window title")
        policy = (ROOT / "system_files/usr/libexec/moos-keyboard-policy").read_text()
        self.assertIn('<method name="SetActiveApp">', policy)
        self.assertIn('<property name="ActiveApp" type="s" access="read"/>', policy)


if __name__ == "__main__":
    unittest.main(verbosity=2)
