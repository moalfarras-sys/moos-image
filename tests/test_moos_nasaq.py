#!/usr/bin/env python3
"""Gate: Nasaq (نَسَق) keeps the properties measured on KWin 6.8.3, not assumed.

Owner steering, 2026-11-29: two, three or four sections; the person chooses which
program goes into which section; smart, with memory; shortcuts for programs that
work together; KDE settings; modern motion.

What this pins, each with an executed negative where a copy could silently pass:

1.  the package is a declarative KWin script KWin can find (metadata, main script,
    config schema, config form with a widget for every key) and kwinrc enables it,
    with its glide effect;
2.  the layout catalogue (node executes Layouts.js): two, three and four sections in
    landscape, rows in portrait, the centre-focus layout only on very wide screens,
    every layout's sections tile the unit square exactly;
3.  preview rectangles equal KWin's tile geometry (Tile::windowGeometry: the full
    padding at a work-area edge, half of it each side of a shared edge);
4.  memory keeps programs, layouts and sections only, deduplicates a program set,
    keeps the newest layout choice, caps pinned groups at nine, and a mangled file
    reads as empty; a remembered group is complete only when every member is open;
5.  Snap Assist ranks programs placed beside the current one first, then the
    stacking order;
6.  the QML never uses what KWin 6.8's declarative wrapper lacks or refuses:
    `Workspace.windowList()` (absent), key handlers (InternalWindow::acceptsFocus is
    false), a non-Item child of a Dialog, or `window.tile =` (deprecated);
7.  the window menu's "Choose a layout…" names an action Nasaq registers, and every
    registered action name is stable;
8.  the group opener refuses an invalid id, a missing launcher and a hidden one, and
    its unit is collected instead of lingering as a failed unit;
9.  MoOS Glide animates only finished, non-interactive changes with the Design Core
    geometry duration, and never stretches a client to its old size.

The native journey (picker, Snap Assist, KWin tiles, memory, restore, three columns
and the memory-off negative) is scripts/review/nasaq-native.py.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "system_files/usr/share/kwin/scripts/moos-nasaq"
UI = PACKAGE / "contents/ui"
LAYOUTS = UI / "Layouts.js"
ARRANGE = ROOT / "system_files/usr/share/kwin/scripts/moos-arrange/contents/code/main.js"
GLIDE = ROOT / "system_files/usr/share/kwin/effects/moos-glide"
KWINRC = ROOT / "system_files/etc/xdg/kwinrc"
UNIT = ROOT / "system_files/usr/lib/systemd/user/moos-nasaq-open@.service"
OPENER = ROOT / "system_files/usr/libexec/moos-nasaq-open"
TOKENS = ROOT / "artwork/moos-design/tokens.json"
ICON = ROOT / "system_files/usr/share/icons/hicolor/scalable/apps/moos-nasaq.svg"

ERRORS: list[str] = []


def fail(message: str) -> None:
    ERRORS.append(message)


def config_value(text: str, group: str, key: str) -> str | None:
    current = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            current = stripped[1:-1]
        elif current == group and stripped.startswith(f"{key}="):
            return stripped.split("=", 1)[1].strip()
    return None


def node(source: str, harness: str) -> subprocess.CompletedProcess[str]:
    program = ("const vm = require('node:vm'); const assert = require('node:assert');\n"
               "const L = {}; vm.runInNewContext(" + json.dumps(source.replace(".pragma library", "", 1))
               + " + '\\n;Object.assign(L, {LAYOUTS, byId, catalogue, cells, zoneCount, cellRect, zoneAt,"
               " assistOrder, appKey, launchable, groupKey, frecency, parse, remember, setPinned, forget,"
               " pinnedGroups, recentGroups, groupFor, rankCandidates, escapeUnit, PINNED_LIMIT, MEMORY_LIMIT});',"
               " {L});\n" + harness)
    return subprocess.run([shutil.which("node") or "node", "-e", program],
                          text=True, capture_output=True, timeout=20)


CONTRACT = r"""
const near = (a, b) => Math.abs(a - b) < 1e-9;
const ids = (w, h) => L.catalogue(w, h).map(l => l.id);
assert.deepEqual(ids(1920, 1080), ["halves", "wide-left", "wide-right", "thirds", "main-left", "main-right", "quarters"]);
assert.ok(ids(3440, 1440).includes("focus"), "an ultrawide screen also gets centre focus");
assert.deepEqual(ids(800, 1280), ["quarters", "rows", "top-wide", "rows-3", "top-main"]);
const counts = {};
for (const layout of L.LAYOUTS) {
    const cells = L.cells(layout.tree);
    counts[layout.id] = cells.length;
    const area = cells.reduce((sum, c) => sum + c[2] * c[3], 0);
    assert.ok(near(area, 1), layout.id + " sections must tile the screen: " + area);
    for (const c of cells) assert.ok(c[0] >= 0 && c[1] >= 0 && c[0] + c[2] <= 1 + 1e-9 && c[1] + c[3] <= 1 + 1e-9, layout.id);
}
assert.equal(counts.halves, 2); assert.equal(counts.thirds, 3); assert.equal(counts["main-left"], 3);
assert.equal(counts.quarters, 4); assert.equal(counts["top-main"], 3);
// KWin Tile::windowGeometry: padding at the work-area edge, half each side of a shared edge.
const area = {x: 0, y: 0, width: 1280, height: 800};
assert.deepEqual(L.cellRect(L.cells(L.byId("halves").tree)[0], area, 8), {x: 8, y: 8, width: 628, height: 784});
assert.deepEqual(L.cellRect(L.cells(L.byId("halves").tree)[1], area, 8), {x: 644, y: 8, width: 628, height: 784});
const thirds = L.cells(L.byId("thirds").tree).map(c => L.cellRect(c, area, 8));
// Equal tiles, unequal clients: the edge columns lose a full padding at the screen edge.
assert.deepEqual(thirds.map(r => r.width), [415, 419, 415], JSON.stringify(thirds));
assert.equal(L.zoneAt(L.byId("quarters").tree, area, 1000, 700), 3);
assert.equal(L.zoneAt(L.byId("quarters").tree, area, -1, 10), -1);
// Reading direction decides only which empty section is offered first.
assert.deepEqual(L.assistOrder(L.byId("thirds").tree, [1], false), [0, 2]);
assert.deepEqual(L.assistOrder(L.byId("thirds").tree, [1], true), [2, 0]);
// Memory: programs, layout and section only; one entry per program set.
let groups = L.remember([], "halves", [{app: "org.kde.kate", zone: 0}, {app: "org.mozilla.firefox", zone: 1}], 1000);
groups = L.remember(groups, "main-left", [{app: "org.mozilla.firefox", zone: 0}, {app: "org.kde.kate", zone: 2}], 2000);
assert.equal(groups.length, 1, "the same programs are one group");
assert.equal(groups[0].layout, "main-left"); assert.equal(groups[0].uses, 2);
assert.deepEqual(Object.keys(groups[0]).sort(), ["apps", "key", "last", "layout", "pinned", "uses"]);
assert.ok(groups[0].apps.every(a => JSON.stringify(Object.keys(a).sort()) === '["app","zone"]'), "a program entry holds its id and section only");
assert.deepEqual(L.remember([], "halves", [{app: "a", zone: 0}, {app: "a", zone: 1}], 1), [], "one program is not a group");
assert.deepEqual(L.remember([], "halves", [{app: "a", zone: 0}, {app: "b", zone: 7}], 1), [], "a section the layout lacks");
assert.deepEqual(L.parse("{not json"), []); assert.deepEqual(L.parse('[{"key":"x","layout":"nope","apps":[]}]'), []);
assert.equal(L.parse(JSON.stringify(groups)).length, 1, "a written memory reads back");
let many = [];
for (let i = 0; i < 12; ++i) {
    many = L.remember(many, "halves", [{app: "p" + i, zone: 0}, {app: "q" + i, zone: 1}], 1000 + i);
    many = L.setPinned(many, many.find(g => g.key === "p" + i + "|q" + i).key, true, 1000 + i);
}
assert.equal(L.pinnedGroups(many).length, L.PINNED_LIMIT, "nine pinned groups at most");
// A remembered group is complete only when all of its programs are open.
const trio = L.remember([], "thirds", [{app: "a", zone: 0}, {app: "b", zone: 1}, {app: "c", zone: 2}], 5);
assert.equal(L.groupFor(trio, "a", ["a", "b"], 6, false), null);
assert.ok(L.groupFor(trio, "a", ["a", "b"], 6, true), "a partial group can still be offered");
assert.ok(L.groupFor(trio, "a", ["a", "b", "c"], 6, false));
// Snap Assist: the remembered partner first, then the stacking order.
const ranked = L.rankCandidates(["x", "b", "y"], ["a"], L.remember([], "halves", [{app: "a", zone: 0}, {app: "b", zone: 1}], 9), 10);
assert.deepEqual(ranked.map(r => r.index), [1, 0, 2]); assert.ok(ranked[0].suggested && !ranked[1].suggested);
// systemd instance names (systemd-escape).
assert.equal(L.escapeUnit("org.kde.dolphin"), "org.kde.dolphin");
assert.equal(L.escapeUnit("com.visualstudio.code-oss"), "com.visualstudio.code\\x2doss");
assert.equal(L.escapeUnit(".hidden"), "\\x2ehidden");
assert.equal(L.escapeUnit("كاتب"), "", "a non-ASCII id is refused, not mangled");
assert.ok(L.launchable("org.kde.kate") && !L.launchable("../etc") && !L.launchable("a b"));
"""


def check_package() -> None:
    meta = json.loads((PACKAGE / "metadata.json").read_text(encoding="utf-8"))
    plugin = meta.get("KPlugin", {})
    if plugin.get("Id") != "moos-nasaq" or meta.get("X-Plasma-API") != "declarativescript":
        fail("metadata.json must declare the declarative script moos-nasaq")
    if meta.get("X-Plasma-MainScript") != "ui/main.qml" or not (UI / "main.qml").is_file():
        fail("KWin loads contents/ui/main.qml by name; it is missing or misnamed")
    if not plugin.get("Name[ar]") or not plugin.get("Description[ar]"):
        fail("Nasaq must carry its Arabic name and description")
    if plugin.get("Icon") != "moos-nasaq" or not ICON.is_file():
        fail("the moos-nasaq icon the metadata names must ship in hicolor")
    rc = KWINRC.read_text(encoding="utf-8")
    for key in ("moos-nasaqEnabled", "moos-glideEnabled"):
        if config_value(rc, "Plugins", key) != "true":
            fail(f"etc/xdg/kwinrc [Plugins] {key} must be true")
    schema = ET.parse(PACKAGE / "contents/config/main.xml").getroot()
    ns = {"k": "http://www.kde.org/standards/kcfg/1.0"}
    keys = {e.get("name") for e in schema.iterfind(".//k:entry", ns)}
    form = (UI / "config.ui").read_text(encoding="utf-8")
    for key in keys:
        if f'name="kcfg_{key}"' not in form:
            fail(f"the settings form has no widget for {key}")
        if f'setting("{key}"' not in "".join(p.read_text(encoding="utf-8") for p in UI.glob("*.qml")):
            fail(f"{key} is declared but nothing reads it")


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("//"))


def qml_findings(files: dict[str, str]) -> list[str]:
    findings = []
    for name, text in files.items():
        body = strip_comments(text)
        if re.search(r"\bWorkspace\.windowList\s*\(", body):
            findings.append(f"{name}: Workspace.windowList() does not exist in KWin 6.8's declarative wrapper")
        if re.search(r"\bKeys\.on\w+", body):
            findings.append(f"{name}: key handlers never fire — KWin never focuses a script's window")
        if re.search(r"\.tile\s*=[^=]", body):
            findings.append(f"{name}: writing window.tile is deprecated in KWin 6.8; use Tile.manage()")
        if "PlasmaCore.Dialog" in body:
            # A Dialog's default property takes Items: a Timer or other QtObject child fails to load.
            depth, dialog = 0, False
            for line in body.splitlines():
                stripped = line.strip()
                if stripped.startswith("PlasmaCore.Dialog {"):
                    dialog, depth = True, 0
                if dialog and depth == 1 and re.match(r"(Timer|QtObject|Connections|DBusCall)\s*\{", stripped):
                    findings.append(f"{name}: a {stripped.split()[0]} cannot be a direct child of a Dialog")
                depth += line.count("{") - line.count("}")
    return findings


def check_qml() -> None:
    files = {p.name: p.read_text(encoding="utf-8") for p in sorted(UI.glob("*.qml"))}
    for finding in qml_findings(files):
        fail(finding)
    # The gate bites: each refused construct, planted, is found.
    planted = {
        "a.qml": "Item { Component.onCompleted: Workspace.windowList() }",
        "b.qml": "Item { Keys.onEscapePressed: close() }",
        "c.qml": "Item { function f(w) { w.tile = null } }",
        "d.qml": "PlasmaCore.Dialog {\n    Timer { interval: 5 }\n}",
    }
    if len(qml_findings(planted)) != len(planted):
        fail("the QML scanner missed a planted defect")
    picker = files.get("Picker.qml", "")
    for rule in ("height: Math.min(picker.area.height", "Flickable {", "contentHeight: body.implicitHeight",
                 "viewport.cancelFlick()", "viewport.contentY = 0", "width: groupFlow.cardWidth"):
        if rule not in picker:
            fail("layout picker must fit the work area and reset on open: " + rule)
    main = files.get("main.qml", "")
    registered = set(re.findall(r'name:\s*"(Nasaq: [^"]+)"', main))
    if not {"Nasaq: Choose layout", "Nasaq: Arrange as before"} <= registered:
        fail("Nasaq's stable action names changed: " + ", ".join(sorted(registered)))
    if 'name: "Nasaq: Group " + (index + 1)' not in main or "model: 9" not in main:
        fail("the nine pinned-group actions must keep their names")
    invoked = set(re.findall(r'"invokeShortcut",\s*"([^"]+)"', ARRANGE.read_text(encoding="utf-8")))
    if not invoked or not invoked <= registered:
        fail(f"the window menu invokes {sorted(invoked)}, which Nasaq does not register")
    # Memory honours its switch on every write path.
    restore = main[main.find("function restoreGroup("):main.find("function restorePinned(")]
    if "remember(group.layout, group.apps)" not in restore or "saveGroups(" in restore:
        fail("restoring a group must record through remember(), which honours RememberGroups")
    gate = main[main.find("function remember("):main.find("function togglePin(")]
    if 'if (!setting("RememberGroups", true))' not in gate:
        fail("remember() must honour the RememberGroups switch")
    # Calm: no rebuild per window of a group just restored, at most one offer per group per
    # quarter hour, and partial groups only once they were used twice.
    arrive = main[main.find("function windowArrived("):main.find("function offerOnce(")]
    if "suggestion.offer(" in arrive or "settleMs" not in arrive or "(partial.uses || 0) >= 2" not in arrive:
        fail("a newly opened window must offer through offerOnce() and respect the restore settle time")
    if "readonly property int offerQuietMs: 15 * 60 * 1000" not in main:
        fail("offers must stay quiet for a quarter hour per group")
    # Code review, 2026-11-30 (scripts/review/nasaq-native.py proves each natively):
    # another window of a program already open never re-applies a group, an automatic
    # restore is not a use, a window closed mid-Snap-Assist is not remembered, and the
    # drag strip follows the screen under the cursor.
    if "windowsOn(window.output, true).some(w => w !== window && appOf(w) === app)" not in arrive:
        fail("only the window that brings a program to the screen may complete a group")
    if "if (!automatic)\n            remember(group.layout, group.apps)" not in restore:
        fail("an automatic restore must not count as a use of its group")
    removed = main[main.find("function onWindowRemoved("):main.find("// ── Dragging")]
    if "nasaq.dismissSession()" not in removed or "finishSession" in removed:
        fail("a placed window closed during Snap Assist must end it without remembering")
    strip = files.get("DragStrip.qml", "")
    if "Workspace.screenAt(point)" not in strip or "retarget(under)" not in strip or "output: output" not in strip:
        fail("the drag strip must follow the screen under the cursor and arrange there")
    build = main[main.find("function buildTiles("):main.find("function place(")]
    if build.find("releaseTiled(root)") < 0 or build.find("releaseTiled(root)") > build.find(".remove()"):
        fail("a new layout must release the old layout's windows before removing its tiles")
    for needed in ('"org.freedesktop.systemd1.Manager"', '"StartUnit"', '"moos-nasaq-open@"', "Workspace.rootTile(",
                   ".manage(window)", "Workspace.MaximizeArea"):
        if needed not in main:
            fail(f"main.qml no longer uses {needed}")


def check_opener() -> None:
    unit = UNIT.read_text(encoding="utf-8")
    if "ExecStart=/usr/libexec/moos-nasaq-open %I" not in unit or not OPENER.is_file():
        fail("moos-nasaq-open@.service must run the shipped opener with the instance id")
    if "CollectMode=inactive-or-failed" not in unit:
        fail("a failed opener instance must be collected, never left as a failed unit")
    if "[Install]" in unit:
        fail("the opener starts only on request; it must not be enabled at login")
    if not os.access(OPENER, os.X_OK):
        fail("the opener must be executable")
    with tempfile.TemporaryDirectory(prefix="moos-nasaq-opener-") as folder:
        home = pathlib.Path(folder)
        apps = home / "share/applications"
        apps.mkdir(parents=True)
        (apps / "org.example.hidden.desktop").write_text("[Desktop Entry]\nType=Application\nName=H\nNoDisplay=true\n")
        # Code review, 2026-11-30: only [Desktop Entry] decides, and TryExec is honoured.
        (apps / "org.example.actions.desktop").write_text(
            "[Desktop Entry]\nType=Application\nName=A\nExec=a\nActions=private;\n\n"
            "[Desktop Action private]\nName=Private\nExec=a --private\nNoDisplay=true\n")
        (apps / "org.example.gone.desktop").write_text(
            "[Desktop Entry]\nType=Application\nName=G\nTryExec=/nonexistent/moos-test-binary\nExec=g\n")
        (apps / "org.example.present.desktop").write_text(
            "[Desktop Entry]\nType=Application\nName=P\nTryExec=sh\nExec=p\n")
        env = {"PATH": "/usr/bin:/bin", "HOME": str(home), "XDG_DATA_HOME": str(home / "share"),
               "XDG_DATA_DIRS": str(home / "none")}
        # --check validates without starting anything: no test ever launches a real program.
        for arguments, expected in ((["../../etc/passwd"], 2), (["a b"], 2), ([""], 2),
                                    (["org.example.absent"], 3), (["org.example.hidden"], 4),
                                    (["--check", "org.example.hidden"], 4),
                                    (["--check", "org.example.gone"], 5),
                                    (["--check", "org.example.actions"], 0),
                                    (["--check", "org.example.present"], 0)):
            result = subprocess.run([str(OPENER), *arguments], env=env, capture_output=True, text=True, timeout=10)
            if result.returncode != expected:
                fail(f"moos-nasaq-open {arguments!r} returned {result.returncode}, expected {expected}")
            if expected == 0 and result.stdout.strip() != str(apps / (arguments[-1] + ".desktop")):
                fail(f"moos-nasaq-open --check named {result.stdout.strip()!r}")


def check_glide() -> None:
    meta = json.loads((GLIDE / "metadata.json").read_text(encoding="utf-8"))
    if meta.get("KPlugin", {}).get("Id") != "moos-glide" or meta.get("X-Plasma-API") != "javascript":
        fail("moos-glide must be a scripted KWin effect named moos-glide")
    code = (GLIDE / "contents/code/main.js").read_text(encoding="utf-8")
    body = strip_comments(code)
    tokens = json.loads(TOKENS.read_text(encoding="utf-8"))
    duration = tokens["motion"]["motionGeometry"]
    if f"const motionGeometry = {duration};" not in body or "animationTime(motionGeometry)" not in body:
        fail(f"Glide must use Design Core's motionGeometry ({duration} ms) through animationTime()")
    for needed in ("!window.move", "!window.resize", "!window.fullScreen", "windowMaximizedStateAboutToChange"):
        if needed not in body:
            fail(f"Glide must leave {needed} changes alone")
    # Code review, 2026-11-30 (scripts/review/glide-native.py proves each natively): only an
    # arrangement travels, never a screen change, an in-place or anchored resize.
    for rule in ('"screens-changing"', '"resize-in-place"', '"anchored-resize"', '"virtualScreenGeometryChanged"'):
        if rule not in body:
            fail(f"Glide lost its {rule} rule")
    schema = (GLIDE / "contents/config/main.xml").read_text(encoding="utf-8") \
        if (GLIDE / "contents/config/main.xml").is_file() else ""
    if not re.search(r'<entry name="ReviewMarkers" type="Bool">\s*<default>false</default>', schema):
        fail("Glide's review markers must be declared in its config schema and stay off by default")
    if "Effect.Size" in body:
        fail("Glide must never scale a client back to its old size (Effect.Size stretches the new buffer)")
    if shutil.which("node"):
        syntax = subprocess.run([shutil.which("node"), "--check", str(GLIDE / "contents/code/main.js")],
                                capture_output=True, text=True, timeout=10)
        if syntax.returncode:
            fail("Glide is not valid JavaScript: " + syntax.stderr[-400:])


def main() -> int:
    check_package()
    check_qml()
    check_opener()
    check_glide()
    if not shutil.which("node"):
        fail("Node.js is required to execute the Nasaq layout and memory contract")
    else:
        source = LAYOUTS.read_text(encoding="utf-8")
        result = node(source, CONTRACT)
        if result.returncode:
            fail("layout/memory contract failed: " + result.stderr[-2500:])
        # Negatives: a dropped centre-focus guard and a title-keeping memory must both fail.
        broken = source.replace('(wide && layout.shape === "wide")', 'layout.shape === "wide"')
        if broken == source or node(broken, CONTRACT).returncode == 0:
            fail("a catalogue that offers centre focus on every screen passed the contract")
        leaky = source.replace("entries.push({ app: apps[i].app, zone: apps[i].zone });",
                               "entries.push({ app: apps[i].app, zone: apps[i].zone, title: apps[i].title || '' });")
        if leaky == source or node(leaky, CONTRACT).returncode == 0:
            fail("a memory that keeps an extra field per program passed the contract")
    if ERRORS:
        print("GATE FAIL: tests/test_moos_nasaq.py")
        for error in ERRORS:
            print(f" - {error}")
        return 1
    print("Nasaq gate passed (declarative package, layouts, KWin tile geometry, memory, Snap Assist "
          "ranking, KWin 6.8 QML limits, menu bridge, group opener, Glide)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
