#!/usr/bin/env python3
"""Walk every page, sheet and shelf of the real Mo Store window offscreen and fail on any warning.

The window's pages after Discover load the first time they are shown, its sheets draw an app only
when one is handed to them, and an app's page draws a different card for every kind of app. A
binding that throws on one of those surfaces stays silent until a person opens it, so this walk
opens them all, in Arabic and in English, on the fixture data in tests/fixtures/mo-store (every
kind of app, installed and not, every compatibility reason, updates, permission documents, jobs and
three kinds of machine): Discover and its hero, Apps by kind, category and collection, Games, every
app's page, the screenshot viewer, the remove, permissions and review sheets, the job shelf in each
state, My apps, Updates (known, none, failed, unknown), Settings, Search, both deep links, keyboard
focus and the drop overlay. A fourth window has no index at all, only the signed catalogue, which
is what every Store paints first; it opens every catalogue entry's page. Any QML warning,
TypeError, ReferenceError, "Unable to assign" or binding loop fails.

The second test is the proof that the first one can fail: it walks a copy of the window in which
every view file carries a binding that throws only while that view is on screen, plus an "Unable to
assign" and a binding loop, and requires each of them in the log. A view the walk never shows, or a
log reader that stops seeing a class of warning, turns it red.

The review app id keeps the privileged bridge absent, so nothing is installed, removed, updated or
opened: the actions the walk presses answer with the window's own "needs the next MoOS update"
words. Nothing leaves the private HOME, and nothing is shown on a screen (offscreen platform).
"""
import datetime
import json
import importlib.util
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "system_files/usr/share/moos/apps/store"
FIXTURES = ROOT / "tests/fixtures/mo-store"
RUNTIME = shutil.which("moos-qml-shell")

# The walker. It drives the window only through the members its own views use, one step at a
# time: `do` runs once, then the step waits (bounded) until `until` holds and `settle` ms have
# passed, so every page has drawn and every delegate has been made before the next step.
PROBE = r'''import QtQuick
import QtQuick.Controls

Item {
    id: harness
    property var app
    property var steps: []
    property int at: 0
    property bool acted: false
    property double since: 0

    function arg(name) {
        var hit = Qt.application.arguments.filter(a => a.indexOf("--" + name + "=") === 0)
        return hit.length ? hit[hit.length - 1].substring(name.length + 3) : ""
    }
    function readJson(path) {
        var request = new XMLHttpRequest()
        request.open("GET", "file://" + path, false)
        request.send()
        return JSON.parse(request.responseText)
    }
    function fixture(name) { return readJson(arg("fixtures") + "/" + name) }
    // Everything the window draws, the overlay with its sheets and the toast included.
    function root() {
        var item = app.contentItem
        while (item.parent) item = item.parent
        return item
    }
    function byName(name) {
        var found = search(root(), name)
        if (!found) throw new Error("no object named " + name)
        return found
    }
    // Whether a named part (a sheet, a shelf, the toast, the overlay) is on screen now.
    function shown(name) {
        var found = search(root(), name)
        return !!found && found.visible
    }
    // The toast's words, cleared before an action so the step reads only what that action said.
    // (A sheet or the toast enters the overlay the first time it opens.)
    function toastText() {
        var found = search(root(), "storeToast")
        return found && found.visible ? found.text : ""
    }
    function clearToast() {
        var found = search(root(), "storeToast")
        if (found) found.text = ""
    }
    function search(item, name) {
        if (!item) return null
        if (item.objectName === name) return item
        var kids = item.children || []
        for (var i = 0; i < kids.length; ++i) {
            var hit = search(kids[i], name)
            if (hit) return hit
        }
        return null
    }
    function scrollToEnd(name) {
        var flick = byName(name)
        flick.contentY = Math.max(0, flick.contentHeight - flick.height)
    }

    // A real RemoveSheet with a private recorder in place of its executor. No MoosStore
    // bridge is enabled: only the UI's default/explicit delete-data routing is exercised.
    property var recordedRemoveSheet
    property var recordedRemoveCalls: []
    function matchingItems(item, predicate) {
        var found = []
        for (var child of Array.from(item.children || [])) {
            if (predicate(child)) found.push(child)
            found = found.concat(matchingItems(child, predicate))
        }
        return found
    }
    function openRecordedWindowsRemoval() {
        var recorder = {}
        for (var key of Object.keys(app)) recorder[key] = app[key]
        recorder.bridgeHas = function(name) { return name === "removeAppData" }
        recorder.jobIsActive = function() { return false }
        recorder.removeSelected = function(item) { recordedRemoveCalls.push({ id: item.id, delete_data: false }) }
        recorder.removeSelectedWithData = function(item) { recordedRemoveCalls.push({ id: item.id, delete_data: true }) }
        var component = Qt.createComponent(arg("src").replace(/main\.qml$/, "RemoveSheet.qml"))
        if (component.status !== Component.Ready) throw new Error(component.errorString())
        recordedRemoveCalls = []
        recordedRemoveSheet = component.createObject(app.contentItem, {
            win: recorder, app: { id: "windows-removal-probe", name: "Removal probe", kind: "windows", installed: true }
        })
        if (!recordedRemoveSheet) throw new Error("the recorded RemoveSheet was not created")
        recordedRemoveSheet.open()
    }
    function removeChoiceCount() {
        return matchingItems(recordedRemoveSheet.contentItem,
                             item => item.modelData === true || item.modelData === false).length
    }
    function pressRecordedRemoval(withData) {
        var buttons = matchingItems(recordedRemoveSheet.contentItem,
            item => String(item).indexOf("ActionButton_") >= 0 && item.destructive === true)
        if (buttons.length !== 1) throw new Error("the RemoveSheet must have exactly one Remove button")
        recordedRemoveSheet.withData = withData
        buttons[0].triggered()
    }
    function closeRecordedRemoval() {
        recordedRemoveSheet.close()
        recordedRemoveSheet.destroy()
    }

    Component.onCompleted: {
        var component = Qt.createComponent(arg("src"))
        if (component.status !== Component.Ready) {
            console.error("STORE WALK FAILED: " + component.errorString()); Qt.exit(2); return
        }
        app = component.createObject(null, { width: Number(arg("w")), height: Number(arg("h")) })
        if (!app) { console.error("STORE WALK FAILED: the window was not created"); Qt.exit(2); return }
        steps = readJson(arg("walk"))
        tick.start()
    }
    Timer {
        id: tick
        interval: 30
        repeat: true
        onTriggered: {
            if (harness.at >= harness.steps.length) {
                stop()
                console.warn("STORE WALK DONE " + harness.steps.length)
                Qt.exit(0)
                return
            }
            var step = harness.steps[harness.at]
            var now = Date.now()
            try {
                if (!harness.acted) {
                    harness.acted = true
                    harness.since = now
                    if (step["do"]) (new Function("app", "harness", step["do"]))(harness.app, harness)
                    return
                }
                var reached = !step.until
                    || (new Function("app", "harness", "return (" + step.until + ")"))(harness.app, harness)
                if (reached && now - harness.since >= step.settle) {
                    console.warn("STORE WALK STEP " + harness.at + " " + step.label)
                    harness.at += 1
                    harness.acted = false
                } else if (!reached && now - harness.since > step.timeout) {
                    console.error("STORE WALK FAILED: " + step.label + " never reached: " + step.until)
                    Qt.exit(3)
                }
            } catch (error) {
                console.error("STORE WALK FAILED: " + step.label + ": " + error)
                Qt.exit(3)
            }
        }
    }
}
'''

# The windows the walk runs in: the owner's (Arabic, dark, 2.5x, a station with every engine
# ready), a fresh English install on a light scheme with nothing set up yet, a bare one with no
# updates, facts or settings files, an older machine document and a live job at launch, and the
# first frame of any Store: the signed catalogue alone, before (or without) an index.
VARIANTS = (
    {"name": "ar-station", "language": "ar", "scheme": "MoOSUI2Arena", "scale": "2.5", "size": (1280, 800),
     "machine": "machine-station.json", "updates": "updates-known.json", "facts": True,
     "settings": "settings.json", "job": None, "index": True},
    {"name": "en-fresh", "language": "en", "scheme": "MoOSUI2AuroraLight", "scale": "1", "size": (1536, 864),
     "machine": "machine-fresh.json", "updates": "updates-none.json", "facts": True,
     "settings": "settings-off.json", "job": None, "index": True},
    {"name": "en-bare", "language": "en", "scheme": "MoOSUI2Arena", "scale": "1", "size": (1280, 800),
     "machine": "machine-old.json", "updates": None, "facts": False, "settings": None,
     "job": "job-running.json", "index": True, "building": True},
    {"name": "ar-catalogue", "language": "ar", "scheme": "MoOSUI2AuroraLight", "scale": "1", "size": (1280, 800),
     "machine": "machine-station.json", "updates": None, "facts": False, "settings": None,
     "job": None, "index": False},
)
# The signed catalogue the window paints before the index (main.qml reads this exact path).
CATALOGUE = Path("/usr/share/moos/store/catalog.json")

# A log line that is a warning about QML: a file position, the qml console category (the walker's
# own markers aside) or one of the words Qt uses for a broken binding.
QML_POSITION = re.compile(r"\.qml:\d+")
BROKEN = re.compile(r"TypeError|ReferenceError|Unable to assign|Cannot assign|is not defined|"
                    r"Binding loop|is not a type|Cannot read property|Cannot call method|"
                    r"Unable to determine callable overload|Detected anchors on an item")


def problems(log: str) -> list[str]:
    found = []
    for line in log.splitlines():
        text = line.strip()
        if not text or "STORE WALK STEP" in text or "STORE WALK DONE" in text:
            continue
        if QML_POSITION.search(text) or BROKEN.search(text) or text.startswith("qml:") \
                or "STORE WALK FAILED" in text:
            found.append(text)
    return found


def family(app: dict) -> str:
    kind = app.get("kind") or ""
    return {"webapp": "web", "web": "web", "windows": "windows", "android": "android"}.get(kind, "linux")


def js(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def catalogue_walk() -> list[dict]:
    """The window with the signed catalogue only: every page, every entry's page, both sheets.
    The catalogue is the installed one, so the steps name no app: they take them by position."""
    try:
        entries = len(json.loads(CATALOGUE.read_text(encoding="utf-8")).get("apps", []))
    except (OSError, ValueError):
        entries = 0
    steps: list[dict] = []

    def step(label, do=None, until=None, settle=140, timeout=6000):
        steps.append({"label": label, "do": do, "until": until, "settle": settle, "timeout": timeout})

    step("the catalogue is read", until="app.allApps.length > 0 && !app.indexReady", timeout=15000)
    step("Discover from the catalogue", "app.navigate('discover')",
         "app.page === 'discover' && app.featured.length > 0 && app.collections.length > 0", settle=600)
    for card in range(1, 5):
        step(f"the hero's card {card + 1}",
             f"if (app.featured.length > {card}) harness.byName('heroCarousel').currentIndex = {card}",
             f"app.featured.length <= {card} || harness.byName('heroCarousel').currentIndex === {card}",
             settle=400)
    step("the foot of Discover", "harness.scrollToEnd('discoverFlick')", settle=400)
    step("Apps", "app.navigate('apps')", "app.page === 'apps' && app.visibleApps.length > 0", settle=400)
    for name in ("web", "windows", "android", "linux"):
        step(f"Apps: {name}", f"app.openKind('{name}')",
             f"app.activeKind === '{name}' && app.visibleApps.every(a => a.family === '{name}')", settle=250)
    step("Games", "app.navigate('games')", "app.page === 'games'", settle=300)
    for position in range(entries):
        step(f"the page of catalogue entry {position + 1}",
             f"if (app.allApps.length > {position}) app.openDetails(app.allApps[{position}])",
             f"app.allApps.length <= {position}"
             f" || (app.page === 'app' && app.selectedApp.id === app.allApps[{position}].id)", settle=160)
    step("the remove sheet", "app.openRemove(app.allApps[0])", "harness.shown('removeSheet')", settle=250)
    step("the remove sheet closes", "app.escapeAction()", "!harness.shown('removeSheet')")
    step("the permissions sheet", "app.openPermissions(app.allApps[0])", "harness.shown('permissionsSheet')",
         settle=250)
    step("the permissions sheet closes", "app.escapeAction()", "!harness.shown('permissionsSheet')")
    step("the review of one entry", "app.installOne(app.allApps[0])", "harness.shown('reviewSheet')", settle=250)
    step("the review closes", "app.escapeAction(); app.clearPicks()", "!harness.shown('reviewSheet')")
    step("a bundle", "if (app.bundles.length > 0) app.addMany(app.bundles[0].apps)",
         "app.bundles.length === 0 || app.pickCount > 0", settle=300)
    step("the review of the bundle", "if (app.pickCount > 0) app.openReview()",
         "app.pickCount === 0 || harness.shown('reviewSheet')", settle=300)
    step("the review closes", "app.escapeAction(); app.clearPicks()", "!harness.shown('reviewSheet')")
    step("My apps, empty", "app.navigate('library')", "app.page === 'library'", settle=300)
    step("Updates, never checked", "app.navigate('updates')",
         "app.page === 'updates' && app.updatesState === 'failed'", settle=300)
    step("Settings", "app.navigate('settings')", "app.page === 'settings'", settle=300)
    step("the foot of Settings", "harness.scrollToEnd('settingsFlick')", settle=250)
    step("search", "app.searchFor('a')", "app.page === 'search' && app.searchResults.length > 0", settle=300)
    step("a search with no result", "app.searchFor('zzqx')",
         "app.query === 'zzqx' && app.searchResults.length === 0", settle=300)
    step("Discover again", "app.navigate('discover')", "app.page === 'discover'", settle=300)
    return steps


def walk(variant: dict) -> list[dict]:
    """The steps for one window, with the counts it must show taken from the fixture itself."""
    if not variant["index"]:
        return catalogue_walk()
    index = json.loads((FIXTURES / "index.json").read_text(encoding="utf-8"))
    apps = index["apps"]
    by_id = {app["id"]: app for app in apps}
    listed = [app for app in apps if app.get("listed", True) is not False]
    installed = [app for app in apps if app.get("installed") is True]
    featured = [entry for entry in index["featured"]
                if entry["app"] in by_id and by_id[entry["app"]].get("listed", True) is not False
                and by_id[entry["app"]]["compat"]["verdict"] != "blocked"]
    collections = [row for row in index["collections"]
                   if sum(1 for member in row["apps"]
                          if member in by_id and by_id[member].get("listed", True) is not False) >= 3]
    games = [app for app in listed if app.get("cat") == "fun" and family(app) == "linux"]
    steps: list[dict] = []

    def step(label, do=None, until=None, settle=140, timeout=6000):
        steps.append({"label": label, "do": do, "until": until, "settle": settle, "timeout": timeout})

    def bridgeless(label, call, busy_words=None, words="app.needsUpdateText"):
        """An action the review window has no bridge for: it must say so in words and do nothing.
        While a job runs, an action that waits for it says that instead (`busy_words`), or holds
        silently with its control disabled (None: not pressed in that window)."""
        words = words if variant["job"] is None else busy_words
        if words is None:
            return
        step(label, f"harness.clearToast(); {call}",
             f"harness.toastText() === {words}")

    waiting = "app.local('انتظر اكتمال العملية الحالية', 'Wait for the current operation')"

    step("the index is read", until=f"app.indexReady && app.allApps.length === {len(apps)}", timeout=15000)
    step("Discover", "app.navigate('discover')",
         f"app.page === 'discover' && app.featured.length === {len(featured)}"
         f" && app.collections.length === {len(collections)}", settle=600)
    for card in range(1, len(featured)):
        step(f"the hero's card {card + 1}", f"harness.byName('heroCarousel').currentIndex = {card}",
             f"harness.byName('heroCarousel').currentIndex === {card}", settle=500)
    step("the foot of Discover", "harness.scrollToEnd('discoverFlick')", settle=400)
    # Keyboard focus on the rail, the way Tab out of the grid lands there: its ring must draw.
    step("keyboard focus", "app.requestActivate(); app.focusFirstNavItem(Qt.TabFocusReason)",
         "app.activeFocusItem !== null && app.activeFocusItem.activeFocus", settle=250)
    step("Apps", "app.navigate('apps')", f"app.page === 'apps' && app.visibleApps.length === {len(listed)}",
         settle=400)
    for name in ("web", "windows", "android", "linux"):
        count = sum(1 for app in listed if family(app) == name)
        step(f"Apps: {name}", f"app.openKind('{name}')",
             f"app.activeKind === '{name}' && app.visibleApps.length === {count}"
             f" && app.visibleApps.every(a => a.family === '{name}')", settle=300)
    step("Apps: a category", "app.openCategory('art')",
         "app.activeCategory === 'art' && app.visibleApps.every(a => a.cat === 'art')", settle=300)
    step("Apps by name", "app.sortMode = 'name'", "app.sortMode === 'name'", settle=250)
    step("Apps by recommendation", "app.sortMode = 'recommended'", "app.sortMode === 'recommended'")
    step("a collection", "app.openCollection('create')",
         "app.activeCollection === 'create' && app.visibleApps.length > 0", settle=300)
    step("the end of the grid", "harness.scrollToEnd('appGrid')", settle=250)
    step("Games", "app.navigate('games')",
         f"app.page === 'games' && app.visibleApps.length === {len(games)}", settle=400)
    step("back from Games", "app.goBack()", "app.page === 'discover'")

    for app in apps:
        ready = "'ready'" if app.get("details") else "'none'"
        step(f"the page of {app['id']}", f"app.openDetails(app.appById({js(app['id'])}))",
             f"app.page === 'app' && app.selectedApp.id === {js(app['id'])} && app.detailsState === {ready}",
             settle=220)
    step("the foot of an app's page", "harness.scrollToEnd('detailFlick')", settle=250)
    step("an app with screenshots", "app.openDetails(app.appById('org.example.Office'))",
         "app.selectedApp.id === 'org.example.Office' && app.detailsState === 'ready'"
         " && app.selectedDetails.screenshots.length === 3", settle=300)
    step("the screenshot viewer", "app.openScreenshots(app.selectedDetails.screenshots, 0)",
         "harness.shown('screenshotViewer')", settle=300)
    step("the last screenshot", "app.openScreenshots(app.selectedDetails.screenshots, 2)",
         "harness.shown('screenshotViewer')", settle=250)
    step("the viewer closes", "app.escapeAction()", "!harness.shown('screenshotViewer')")

    removable = ("org.example.Paint", "chat-web", "notes-win", "org.example.reader", "my-tool",
                 "cli-agent", "photo-tool", "org.example.Shared")
    for app_id in removable:
        step(f"the remove sheet for {app_id}", f"app.openRemove(app.appById({js(app_id)}))",
             "harness.shown('removeSheet')", settle=250)
        step("the remove sheet closes", "app.escapeAction()", "!harness.shown('removeSheet')")
    bridgeless("remove with data, without the bridge",
               "app.removeSelectedWithData(app.appById('org.example.Paint'))", waiting)

    for app_id in ("org.example.Paint", "chat-web", "notes-win", "org.example.reader", "org.example.Music"):
        step(f"the permissions of {app_id}",
             f"app.openPermissions(app.appById({js(app_id)})); app.permissionAppId = {js(app_id)};"
             " app.permissionRequestedAt = 0; app.readPermissions()",
             f"harness.shown('permissionsSheet') && app.permissionState === 'ready'"
             f" && app.permissionDoc.id === {js(app_id)}", settle=250)
        step("the permissions sheet closes", "app.escapeAction()", "!harness.shown('permissionsSheet')")
    step("permissions the shell cannot read yet", "app.openPermissions(app.appById('org.example.Browser'))",
         "harness.shown('permissionsSheet') && app.permissionState === 'unsupported'", settle=250)
    step("the permissions sheet closes", "app.escapeAction()", "!harness.shown('permissionsSheet')")
    step("permissions of an app not installed", "app.openPermissions(app.appById('org.example.Office'))",
         "harness.shown('permissionsSheet') && app.permissionState === 'facts'", settle=250)
    step("the permissions sheet closes", "app.escapeAction()", "!harness.shown('permissionsSheet')")
    bridgeless("a permission change, without the bridge",
               "app.setPermission(app.appById('org.example.Paint'), 'network', 'deny')")

    picks = ["org.example.Office", "chat-web", "tool-win", "photo-tool", "org.example.podcasts", "cli-two",
             "desktop-vendor"]
    # The selection shelf steps aside while a job runs: the job shelf has the foot of the window.
    shelf = "harness.shown('selectionShelf')" if variant["job"] is None else "!harness.shown('selectionShelf')"
    step("a selection", " ".join(f"app.setPicked({js(i)}, true);" for i in picks),
         f"app.pickCount === {len(picks)} && {shelf}", settle=400)
    step("the review of a selection", "app.openReview()", "harness.shown('reviewSheet')", settle=300)
    step("the review closes", "app.escapeAction(); app.clearPicks()",
         "!harness.shown('reviewSheet') && app.pickCount === 0")
    for app_id in ("vendor-site", "desktop-vendor", "org.example.Kart"):
        step(f"the review of {app_id}", f"app.installOne(app.appById({js(app_id)}))",
             "harness.shown('reviewSheet') && app.pickCount === 1", settle=250)
        step("the review closes", "app.escapeAction(); app.clearPicks()",
             "!harness.shown('reviewSheet') && app.pickCount === 0")

    if variant["job"] is None:
        for name in ("job-running.json", "job-indeterminate.json", "job-failed.json", "job-success.json"):
            step(f"the job shelf: {name}", f"app.job = harness.fixture({js(name)})",
                 "harness.shown('jobShelf')", settle=350)
        step("a job on the page of the app it installs",
             "app.job = harness.fixture('job-running.json'); app.openDetails(app.appById('org.example.Office'))",
             "app.selectedApp.id === 'org.example.Office' && app.appJobState(app.selectedApp) !== ''", settle=300)
        step("no job", "app.job = ({})", "!app.jobIsActive() && !app.jobIsTerminal()", settle=400)
    else:
        step("the job running at launch", "app.openDetails(app.appById('org.example.Office'))",
             "app.job.job_id === 'fixture-running' && app.jobIsActive() && harness.shown('jobShelf')"
             " && app.appJobState(app.selectedApp) !== ''", settle=300)
    step("a message", "app.flash('—')", "harness.shown('storeToast')")

    step("My apps", "app.navigate('library')",
         f"app.page === 'library' && app.installedApps.length === {len(installed)}", settle=400)
    for name in ("web", "windows", "android", "linux", "all"):
        count = len(installed) if name == "all" else sum(1 for app in installed if family(app) == name)
        step(f"My apps: {name}", f"app.libraryKind = '{name}'",
             f"app.libraryKind === '{name}' && app.libraryApps.length === {count}", settle=250)

    step("Updates", "app.navigate('updates')", "app.page === 'updates' && app.updatesState !== 'unknown'",
         settle=400)
    for name, state in (("updates-known.json", "known"), ("updates-none.json", "known"),
                        ("updates-failed.json", "failed")):
        step(f"Updates: {name}",
             f"app.updates = harness.fixture({js(name)}); app.updatesState = '{state}'",
             f"app.updatesState === '{state}'", settle=300)
    step("Updates: never checked", "app.updates = ({}); app.updatesState = 'unknown'",
         "app.updatesState === 'unknown'", settle=250)
    step("Updates: a check without the bridge", "app.checkUpdates()", "app.updatesState === 'failed'")
    step("Updates: back to known", "app.updates = harness.fixture('updates-known.json'); app.updatesState = 'known'",
         "app.updatesState === 'known' && app.updateItems().length === 2", settle=300)
    step("the foot of Updates", "harness.scrollToEnd('updatesFlick')", settle=250)
    bridgeless("an update, without the bridge", "app.updateOne(app.appById('org.example.Paint'))")
    bridgeless("update all, without the bridge", "app.updateAll()",
               words="app.local('تعذّر بدء التحديث', 'Could not start updates')")
    # The switch follows the settings file, never an older check's copy of it (updates.json
    # records what the backend read when that check started).
    stale = "updates-none.json" if variant["settings"] == "settings.json" else "updates-known.json"
    if variant["settings"]:
        step("the switch keeps the person's choice over a check's older copy",
             f"app.adoptAutoUpdates(harness.fixture({js(stale)}))",
             "app.autoUpdates === " + ("true" if variant["settings"] == "settings.json" else "false"),
             settle=200)
    step("the automatic switch, without the bridge",
         "harness.clearToast(); app.setAutoUpdates(!app.autoUpdates)",
         "harness.toastText() === app.needsUpdateText"
         " && !app.autoUpdatesPending")

    step("Settings", "app.navigate('settings')", "app.page === 'settings'", settle=400)
    step("the foot of Settings", "harness.scrollToEnd('settingsFlick')", settle=250)
    step("no pictures from the internet", "app.setRemotePictures(false)", "!app.remotePictures", settle=250)
    step("an app's page without internet pictures", "app.openDetails(app.appById('org.example.Paint'))",
         "app.page === 'app' && app.detailsState === 'ready'", settle=300)
    step("pictures from the internet again", "app.setRemotePictures(true)", "app.remotePictures")

    step("search in Arabic", "app.searchFor('الرسم')",
         "app.page === 'search' && app.searchResults.length > 0"
         " && app.searchResults[0].id === 'org.example.Paint'", settle=350)
    step("search with Arabic letter forms", "app.searchFor('أداة الصور')",
         "app.searchResults.length > 0 && app.searchResults[0].id === 'photo-tool'", settle=300)
    step("search in English", "app.searchFor('office')",
         "app.searchResults.length > 0 && app.searchResults[0].id === 'org.example.Office'", settle=300)
    step("a search with no result", "app.searchFor('zzqx')",
         "app.page === 'search' && app.query === 'zzqx' && app.searchResults.length === 0", settle=300)
    step("back from search", "app.goBack()", "app.page !== 'search'")

    step("a link to an app", "app.activateRequested(['moos-qml-shell', '--', '--open-app=chat-web'])",
         "app.page === 'app' && app.selectedApp.id === 'chat-web'", settle=250)
    step("a link to a page", "app.activateRequested(['moos-qml-shell', '--', '--open-page=library'])",
         "app.page === 'library'", settle=250)
    step("a file over the window", "harness.byName('dropOverlay').visible = true",
         "harness.shown('dropOverlay')", settle=250)
    step("the file leaves", "harness.byName('dropOverlay').visible = false", "!harness.shown('dropOverlay')")
    step("Discover again", "app.navigate('discover')", "app.page === 'discover'", settle=300)
    return steps


def palette(config: Path, scheme: str) -> None:
    """kdeglobals: the MoOS defaults with one scheme merged in, and the icon theme that matches it."""
    text = (ROOT / "system_files/etc/xdg/kdeglobals").read_text(encoding="utf-8") + "\n" + \
        (ROOT / f"system_files/usr/share/color-schemes/{scheme}.colors").read_text(encoding="utf-8")
    text = re.sub(r"(?m)^ColorScheme=.*$", f"ColorScheme={scheme}", text)
    text = re.sub(r"(?m)^Theme=MoOSUI2.*$", f"Theme={scheme}", text)
    (config / "kdeglobals").write_text(text, encoding="utf-8")


def copy_fixtures(target: Path) -> None:
    """The fixture data, with its own path and the present moment written in."""
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    shutil.copytree(FIXTURES, target)
    for path in target.rglob("*.json"):
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("@FIXTURES@", str(target)).replace("@NOW@", now), encoding="utf-8")


def run_walk(variant: dict, store: Path, work: Path, steps: list[dict] | None = None,
             *, runner: list[str] | None = None) -> subprocess.CompletedProcess:
    work.mkdir(parents=True)
    config = work / "config"
    config.mkdir()
    palette(config, variant["scheme"])
    if variant.get("reduced_motion"):
        globals_path = config / "kdeglobals"
        globals_path.write_text(re.sub(r"(?m)^AnimationDurationFactor=.*$", "AnimationDurationFactor=0",
                                       globals_path.read_text(encoding="utf-8")), encoding="utf-8")
    runtime = work / "run"
    runtime.mkdir(mode=0o700)
    data = work / "store-cache"
    copy_fixtures(data)
    if "engines" in variant:
        machine = data / variant["machine"]
        report = json.loads(machine.read_text(encoding="utf-8"))
        report["engines"] = variant["engines"]
        machine.write_text(json.dumps(report), encoding="utf-8")
    walk_file = work / "walk.json"
    walk_file.write_text(json.dumps(walk(variant) if steps is None else steps,
                                    ensure_ascii=False), encoding="utf-8")
    probe = work / "walk.qml"
    probe.write_text(PROBE, encoding="utf-8")
    width, height = variant["size"]
    # Without an index, the launcher's build has finished and left none: the catalogue stays. The
    # bare window's build never says it is done, so its rail keeps saying the catalogue is building.
    index = data / "index.json" if variant["index"] else work / "no-index.json"
    ready = work / "index.ready" if variant.get("building") else ""
    arguments = [f"--src={(store / 'main.qml').as_uri()}", f"--walk={walk_file}", f"--fixtures={data}",
                 f"--w={width}", f"--h={height}", f"--cache={data}", f"--index={index}",
                 f"--machine={data / variant['machine']}", f"--ready={ready}"]
    arguments.append(f"--font={variant.get('font', 10)}")
    arguments.append("--reduced-motion=" + ("1" if variant.get("reduced_motion") else "0"))
    arguments.append(f"--updates={data / variant['updates']}" if variant["updates"] else "--updates=")
    arguments.append(f"--facts={data / 'facts.json'}" if variant["facts"] else "--facts=")
    arguments.append(f"--settings={data / variant['settings']}" if variant["settings"] else "--settings=")
    arguments.append(f"--job={data / variant['job']}" if variant["job"] else f"--job={work / 'no-job.json'}")
    locale = "ar_SA.UTF-8" if variant["language"] == "ar" else "en_US.UTF-8"
    env = {
        "PATH": "/usr/bin:/bin", "HOME": str(work), "XDG_CONFIG_HOME": str(config),
        "XDG_CONFIG_DIRS": str(config), "XDG_CACHE_HOME": str(work / "cache"),
        "XDG_DATA_HOME": str(work / "data"), "XDG_RUNTIME_DIR": str(runtime),
        "XDG_DATA_DIRS": f"{ROOT / 'system_files/usr/share'}:/usr/share",
        "DBUS_SESSION_BUS_ADDRESS": "unix:path=" + str(work / "no-bus"),
        "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software", "QT_QPA_PLATFORMTHEME": "kde",
        "XDG_CURRENT_DESKTOP": "KDE", "KDE_SESSION_VERSION": "6", "QT_QUICK_CONTROLS_STYLE": "Basic",
        "QML_DISABLE_DISK_CACHE": "1", "QML_XHR_ALLOW_FILE_READ": "1", "QT_FORCE_STDERR_LOGGING": "1",
        "QT_SCALE_FACTOR": variant["scale"], "QML_IMPORT_PATH": str(ROOT / "system_files/usr/lib64/qt6/qml"),
        "LANG": locale, "LC_ALL": locale, "LANGUAGE": variant["language"],
    }
    try:
        command = runner or [RUNTIME, "--app-id", "org.moos.store.review", "--icon", "moos-store",
                             "--qml", str(probe)]
        return subprocess.run([*command, "--", *arguments],
                              env=env, capture_output=True, text=True, timeout=240)
    except subprocess.TimeoutExpired as expired:
        return subprocess.CompletedProcess(expired.cmd, -9, "", f"STORE WALK FAILED: timed out\n{expired.stderr or ''}")


def lifecycle_contract_walk() -> list[dict]:
    """Exercise the missing installed kinds and the real removal choice, not just their pages.

    The catalogue fixture's vendor app is deliberately uninstalled. Installed, legacy-kind and
    no-longer-listed copies must still Open/Remove through the existing backend authority.
    """
    steps = [{"label": "the lifecycle index is read", "until": "app.indexReady", "settle": 200, "timeout": 15000}]
    for label, extra in (("catalogue vendor", {"installed": True, "update_available": False}),
                         ("legacy vendor kind", {"installed": True, "kind": "", "update_available": False}),
                         ("retired vendor", {"installed": True, "kind": "vendor", "listed": False,
                                             "installable": False, "install": None, "update_available": False})):
        probe = "Object.assign({}, app.appById('desktop-vendor'), " + js(extra) + ")"
        steps.append({"label": label + " can open and remove", "until":
                      "(function(item) { return app.appKind(item) === 'vendor'"
                      " && app.hasRunnableLifecycle(item) && app.canRemove(item)"
                      " && app.primaryAction(item) === 'open' })((" + probe + "))",
                      "settle": 100, "timeout": 1500})
    steps.extend([
        {"label": "the Windows removal sheet opens", "do": "harness.openRecordedWindowsRemoval()",
         "until": "harness.recordedRemoveSheet.visible", "settle": 250, "timeout": 3000},
        {"label": "Windows has both choices and defaults to keep",
         "until": "harness.removeChoiceCount() === 2 && harness.recordedRemoveSheet.keepPossible"
                  " && harness.recordedRemoveSheet.withData === false", "settle": 100, "timeout": 1500},
        {"label": "default removal sends keep-data", "do": "harness.pressRecordedRemoval(false)",
         "until": "harness.recordedRemoveCalls.length === 1"
                  " && harness.recordedRemoveCalls[0].delete_data === false", "settle": 100, "timeout": 1500},
        {"label": "explicit data removal sends delete-data", "do": "harness.pressRecordedRemoval(true)",
         "until": "harness.recordedRemoveCalls.length === 2"
                  " && harness.recordedRemoveCalls[1].delete_data === true", "settle": 100, "timeout": 1500},
        {"label": "the recorded sheet closes", "do": "harness.closeRecordedRemoval()",
         "settle": 100, "timeout": 1500},
    ])
    return steps


@unittest.skipUnless(RUNTIME, "requires the native MoOS Qt runtime (moos-qml-shell)")
class StoreLifecycleContract(unittest.TestCase):
    def test_cold_catalogue_survives_invalid_engine_reports(self):
        for engines in ({"windows": False}, [None], [], ["linux"]):
            unknown = engines in ({"windows": False}, [None])
            expected = 3 if unknown else len(engines)
            steps = [{"label": "cold catalogue and registry", "settle": 160, "timeout": 10000,
                      "until": "app.allApps.length > 0 && !app.indexReady && !app.loadError"
                               f" && app.engineCapabilities.length === {expected}"
                               f" && app.curatedRunsHere({{engine:'windows'}}) === {json.dumps(unknown)}"}]
            with self.subTest(engines=engines), tempfile.TemporaryDirectory() as directory:
                result = run_walk(dict(VARIANTS[3], engines=engines), STORE, Path(directory) / "store", steps)
                self.assertEqual(result.returncode, 0, result.stderr[-4000:])
                self.assertIn("STORE WALK DONE 1", result.stderr)
                self.assertEqual(problems(result.stderr), [], result.stderr[-4000:])

    def test_platform_zero_distinguishes_unavailable_runtime_from_empty_catalogue(self):
        steps = [{"label": "catalogue", "until": "app.indexReady", "timeout": 15000},
                 {"label": "only Linux here",
                  "do": "app.adoptCatalogue([{id:'demo',name:'Demo',kind:'flatpak'}], {}); "
                        "app.indexEngines=['linux']; app.navigate('discover')",
                  "until": "!app.missingRuntime('web') && !app.missingRuntime('linux')"}]
        for family in ("windows", "android"):
            caption = f"harness.byName('platform-caption-{family}')"
            title = "harness.byName('storeEmptyTitle')"
            steps.extend([
                {"label": "discover " + family, "do": "app.navigate('discover'); app.indexEngines=['linux']",
                 "until": f"{caption}.visible && !{caption}.truncated && {caption}.text === "
                          "app.local('التشغيل غير متاح على هذا الجهاز','Unavailable on this device')"},
                {"label": "device explanation", "do": f"app.openKind('{family}')",
                 "until": f"{title}.visible && {title}.text === app.local('التشغيل غير متاح','Runtime unavailable')"},
                {"label": "unknown report", "do": "app.indexEngines=null",
                 "until": f"{title}.text === app.local('لا تطبيقات هنا','No apps here')"},
                {"label": "invalid report", "do": "app.indexEngines=[null]",
                 "until": f"!app.missingRuntime('{family}')"},
                {"label": "runtime without listings", "do": f"app.indexEngines=['linux','{family}']",
                 "until": f"{title}.text === app.local('لا تطبيقات هنا','No apps here')"},
                {"label": "back to available apps", "do": "harness.byName('storeShowEverything').triggered()",
                 "until": "app.activeKind === 'all' && app.visibleApps.length === 1 && app.canGoBack"},
                {"label": "return to discovery", "do": "app.goBack()",
                 "until": "app.page === 'discover' && !app.canGoBack"},
            ])
        for step in steps:
            step.setdefault("settle", 160)
            step.setdefault("timeout", 5000)
        for locale in ("ar", "en"):
            with self.subTest(locale=locale), tempfile.TemporaryDirectory() as directory:
                result = run_walk(dict(VARIANTS[0], language=locale), STORE, Path(directory) / "store", steps=steps)
                self.assertEqual(result.returncode, 0, result.stderr[-4000:])
                self.assertIn(f"STORE WALK DONE {len(steps)}", result.stderr)
                self.assertEqual(problems(result.stderr), [], result.stderr[-4000:])

    def test_update_history_is_scoped_to_the_pending_app(self):
        hint = "harness.byName('updateHint-photo-tool')"
        button = "harness.byName('updateButton-photo-tool')"
        steps = [
            ("open updates", "app.navigate('updates')", "app.page === 'updates'"),
            ("history without a live job", None,
             f"{hint}.visible && {hint}.text.includes(app.local('المحاولة السابقة','last attempt'))"
             f" && !{hint}.text.includes('private') && !app.job.job_id"
             " && !harness.shown('jobShelf') && !harness.shown('updateHint-org.example.Paint')"),
            ("only this app offers retry", None,
             f"{button}.enabled && {button}.label === app.local('إعادة المحاولة','Retry')"
             " && harness.byName('updateButton-org.example.Paint').label === app.local('تحديث','Update')"),
            ("wrapped text fits", None,
             f"!{hint}.truncated && {hint}.paintedHeight <= {hint}.height + 1"
             f" && {hint}.mapToItem(harness.byName('updateRow-photo-tool'), 0, {hint}.height).y"
             " <= harness.byName('updateRow-photo-tool').height - 7"),
            ("retry cannot accept cached receipt",
             "app.expectJob('update', []); app.loadJob()",
             f"app.waitingForJob && !app.job.job_id && !{hint}.visible && !{button}.enabled"
             " && app.previousJobId === 'fixture-update-in-use'"),
            ("a successful retry clears the previous reason",
             "app.waitingForJob = false; app.rememberUpdateResult({action:'update',state:'success'})",
             f"!{hint}.visible && {button}.enabled && {button}.label === app.local('تحديث','Update')"),
        ]
        for change in ("state:'cancelled'", "action:'install'", "updated_at:'invalid'",
                       "updated_at:'2000-01-01T00:00:00Z'", "updated_at:'2999-01-01T00:00:00Z'",
                       "items:[null]", "items:[{id:'photo-tool',state:'failed',message_key:'unknown'}]"):
            steps.append(("ignore " + change, "app.rememberUpdateResult(Object.assign("
                          "harness.fixture('job-update-in-use.json'), {" + change + "}))", f"!{hint}.visible"))
        walk_steps = [dict(label=label, do=action, until=check, settle=100, timeout=3000)
                      for label, action, check in steps]
        for locale in ("ar", "en"):
            with self.subTest(locale=locale), tempfile.TemporaryDirectory() as directory:
                variant = dict(VARIANTS[0], language=locale, size=(1000, 800), font=15,
                               scale="1", job="job-update-in-use.json")
                result = run_walk(variant, STORE, Path(directory) / "store", steps=walk_steps)
                self.assertEqual(result.returncode, 0, result.stderr[-3500:])
                self.assertIn(f"STORE WALK DONE {len(steps)}", result.stderr)
                self.assertEqual(problems(result.stderr), [], result.stderr[-3500:])

    def test_search_by_task_and_platform(self):
        # The production window, query field, platform controls and details/back navigation.
        rows = [
            {"id": "io.gpt4all.gpt4all", "name": "GPT4All", "kind": "flatpak",
             "cat": "ai", "keywords_ar": ["ذكاء اصطناعي"], "keywords_en": ["AI"],
             "desc_ar": "حاور مستنداتك", "desc_en": "Chat with documents"},
            {"id": "example-airshipper", "name": "Airshipper", "kind": "flatpak"},
            {"id": "com.github.ahrm.sioyek", "name": "Sioyek", "kind": "flatpak"},
            {"id": "sioyek-windows", "name": "Sioyek", "kind": "windows"},
        ]
        # A platform edition beyond the first 1,000 matches must still be reachable, and a
        # bounded list says how many matched (code review, 2026-11-30: a one-letter query on
        # the V3's 3,530 programs folded every match on each keystroke and chip).
        fillers = [{"id": f"reader-{i}", "name": f"Books {i}", "kind": "flatpak"}
                   for i in range(1010)]
        late = {"id": "android-books", "name": "Books on Android", "kind": "android"}
        cases = [
            ("catalogue", "app.adoptCatalogue(" + json.dumps(rows + fillers + [late]) + ", {})", None),
            ("definite article", "app.searchFor('الذكاء الاصطناعي')",
             "app.searchResults.length === 1 && app.searchResults[0].id === 'io.gpt4all.gpt4all'"),
            ("Latin acronym", "app.searchFor('AI')", "app.searchResults.length === 1 && app.searchResults[0].name === 'GPT4All'"),
            ("name plus description", "app.searchFor(app.local('GPT4All مستنداتك','GPT4All documents'))",
             "app.searchResults.length === 1 && app.searchResults[0].name === 'GPT4All'"),
            ("other language summary", "app.searchFor(app.local('GPT4All documents','GPT4All مستنداتك'))",
             "app.searchResults.length === 1 && app.searchResults[0].name === 'GPT4All'"),
            ("missing word", "app.searchFor('GPT4All zzqx')", "app.searchResults.length === 0"),
            ("all editions", "app.searchFor('Sioyek')",
             "app.searchResults.length === 1 && app.searchResults[0].kind === 'flatpak'"),
            ("choose Windows", "harness.byName('searchKind-windows').activated()",
             "app.searchResults.length === 1 && app.searchResults[0].id === 'sioyek-windows'"),
            ("open Windows", "app.openDetails(app.searchResults[0])", "app.selectedApp.id === 'sioyek-windows'"),
            ("back to same search", "app.goBack()", "app.page === 'search' && app.searchKind === 'windows' && app.query === 'Sioyek'"),
            ("empty platform", "app.searchFor('Books')", "harness.shown('searchAllPlatforms')"),
            ("show all", "harness.byName('searchAllPlatforms').clicked()",
             "app.searchResults.length === 1000 && app.searchMatches.length === 1011"
             " && harness.byName('searchCount').text.indexOf('1,011') >= 0"),
            ("Android edition", "harness.byName('searchKind-android').activated()",
             "app.searchResults.length === 1 && app.searchResults[0].id === 'android-books'"),
            ("clear field", "app.searchFor('')", "app.searchKind === 'all' && app.searchResults.length === 0"),
        ]
        steps = [{"label": "initial index", "until": "app.indexReady", "settle": 160, "timeout": 10000}]
        for label, action, predicate in cases:
            steps.append({"label": label, "do": action, "until": predicate, "settle": 300, "timeout": 3500})
        for variant in VARIANTS[:2]:
            with self.subTest(language=variant["language"]), tempfile.TemporaryDirectory() as directory:
                r = run_walk(variant, STORE, Path(directory) / "store", steps=steps)
                self.assertEqual(r.returncode, 0, r.stderr[-4500:])
                self.assertEqual(problems(r.stderr), [], r.stderr[-4500:])

    def test_observed_workload_follows_archive_in_both_languages(self):
        fixture = json.loads((ROOT / "system_files/usr/share/moos/store/catalog.json").read_text())
        item = next(app for app in fixture["apps"] if app["id"] == "peazip-windows")
        archive = item["install"]["downloads"]["x86_64"]
        def present(entry):
            return "app.curatedMap = { 'peazip-windows': " + json.dumps(entry) + " }; "
        review = item["v3_test"]
        current = present(item)
        archive["sha256"] = "0" * 64
        changed = present(item)
        label = "harness.byName('storeTestedJourney')"
        steps = [
            {"label": "Observed Windows journey", "do": current + "app.openDetails(app.curatedMap['peazip-windows'])",
             "until": f"{label}.visible && {label}.text.includes(app.local("
                      + json.dumps(review["ar"]) + "," + json.dumps(review["en"]) + "))"},
            {"label": "New archive has no previous acceptance", "do": changed,
             "until": f"{label}.visible && {label}.text.includes(app.local('لم يُسجّل','no recorded'))"},
            {"label": "No workload notice on Linux page", "do": "app.openDetails(app.appById('org.example.Paint'))",
             "until": f"!{label}.visible"},
        ]
        for step in steps:
            step.update(settle=150, timeout=5000)
        for locale in ("ar", "en"):
            with self.subTest(locale=locale), tempfile.TemporaryDirectory() as directory:
                variant = dict(VARIANTS[0], language=locale)
                result = run_walk(variant, STORE, Path(directory) / "store", steps=steps)
                self.assertEqual(result.returncode, 0, result.stderr[-6000:])
                self.assertIn(f"STORE WALK DONE {len(steps)}", result.stderr)
                self.assertEqual(problems(result.stderr), [], result.stderr[-6000:])

    def test_kept_files_from_removed_programs_show_and_need_two_taps(self):
        # V3, 2026-11-29: 2 GB kept by two removed Windows programs had no Store surface.
        kept = [{"id": "giada-windows", "kind": "windows", "name_en": "Giada · Windows",
                 "name_ar": "Giada · ويندوز", "listed": False, "icon": None, "bytes": 1000464384}]
        steps = [
            {"label": "My apps with kept files", "do": "app.navigate('library'); app.libraryKind = 'all'; "
                                                       "app.retainedData = " + json.dumps(kept, ensure_ascii=False),
             "until": "app.page === 'library' && harness.shown('libraryKeptData')", "settle": 300,
             "timeout": 5000},
            # Code review, 2026-11-30: with nothing installed the centred "nothing installed"
            # message was drawn over the kept files. It now leads them, ending above them.
            {"label": "nothing installed leads the kept files", "do": "app.libraryApps = []",
             "until": "harness.shown('libraryEmpty') && harness.shown('libraryKeptData')"
                      " && harness.byName('libraryEmpty').mapToItem(null, 0, harness.byName('libraryEmpty').height).y"
                      " <= harness.byName('libraryKeptData').mapToItem(null, 0, 0).y",
             "settle": 300, "timeout": 4000},
            {"label": "the installed list returns", "do": "app.libraryApps = app.installedApps",
             "until": "!harness.shown('libraryEmpty')", "settle": 200, "timeout": 3000},
            {"label": "first tap only arms", "do": "app.deleteRetained(app.retainedData[0])",
             "until": "app.retainedConfirm === 'giada-windows' && !app.jobIsActive()", "settle": 150,
             "timeout": 3000},
            {"label": "a refused delete keeps the row",
             "do": "app.forgetDeletedKept({'action': 'remove', 'items': [{'id': 'giada-windows', 'state': 'failed', "
                   "'message_key': 'not_installed'}]})",
             "until": "app.retainedData.length === 1 && harness.shown('libraryKeptData')", "settle": 100,
             "timeout": 2000},
            {"label": "a finished delete takes the row away",
             "do": "app.forgetDeletedKept({'action': 'remove', 'items': [{'id': 'giada-windows', 'state': 'done', "
                   "'message_key': 'removed_with_data'}]})",
             "until": "app.retainedData.length === 0 && !harness.shown('libraryKeptData')", "settle": 150,
             "timeout": 3000},
            {"label": "another kind hides the section", "do": "app.libraryKind = 'linux'",
             "until": "app.libraryKind === 'linux' && !harness.shown('libraryKeptData')", "settle": 150,
             "timeout": 3000},
        ]
        for locale in ("ar", "en"):
            with self.subTest(locale=locale), tempfile.TemporaryDirectory() as directory:
                result = run_walk(dict(VARIANTS[0], language=locale), STORE, Path(directory) / "store", steps=steps)
                self.assertEqual(result.returncode, 0, result.stdout[-3000:] + result.stderr[-3000:])

    def test_library_explains_how_each_installation_is_managed(self):
        steps = []
        for item, ar, en in [
            ({"kind": "native", "management": "external"}, "خارج المتجر", "outside the Store"),
            ({"kind": "windows", "listed": False}, "أو إزالته", "or remove"),
            ({"kind": "android", "adopted": True}, "ملف الإصدار", "newer file"),
        ]:
            entry = dict(item, id="review-example", name="Sample", installed=True)
            steps.append({"label": en, "do": "app.openDetails(" + json.dumps(entry) + ")",
                          "until": "harness.byName('storeUpdateSource').visible && "
                                   "harness.byName('storeUpdateSource').text.includes(app.local("
                                   + json.dumps(ar) + "," + json.dumps(en) + "))",
                          "settle": 100, "timeout": 3000})
        for locale in ("ar", "en"):
            with self.subTest(locale=locale), tempfile.TemporaryDirectory() as directory:
                result = run_walk(dict(VARIANTS[0], language=locale), STORE, Path(directory) / "store", steps=steps)
                self.assertEqual(result.returncode, 0, result.stderr[-5000:])
                self.assertEqual(problems(result.stderr), [], result.stderr[-5000:])

    def test_windows_games_action_tracks_machine_and_installation(self):
        steps = [
            {"label": "Games", "do": "app.navigate('games'); app.machineArch = 'x86_64'; app.indexEngines = ['linux','windows']; app.appMap = Object.assign({}, app.appMap, {'com.valvesoftware.Steam': {id:'com.valvesoftware.Steam',installed:false}})",
             "settle": 150, "until": "harness.shown('gamesLibraryAction') && harness.byName('gamesLibraryAction').label === app.local('تجهيز ألعاب ويندوز','Set up Windows games') && app.systemRoutes[harness.byName('gamesLibraryAction').destination] === 'moos://do/setup-gaming'"},
            {"label": "Installed Steam", "do": "app.installedOverrides = {'com.valvesoftware.Steam':true}",
             "settle": 150, "until": "harness.shown('gamesLibraryAction') && harness.byName('gamesLibraryAction').label === app.local('مكتبتي في Steam','My Steam library') && app.systemRoutes[harness.byName('gamesLibraryAction').destination] === 'steam://open/games'"},
            {"label": "Cloud edition", "do": "app.indexEngines = ['linux']",
             "settle": 150, "until": "!harness.shown('gamesLibraryAction')"},
            {"label": "ARM", "do": "app.machineArch = 'aarch64'; app.indexEngines = ['linux','windows']",
             "settle": 150, "until": "!harness.shown('gamesLibraryAction')"},
        ]
        with tempfile.TemporaryDirectory(prefix="mo-store-windows-games-") as directory:
            result = run_walk(VARIANTS[0], STORE, Path(directory) / "store", steps=steps)
            self.assertEqual(result.returncode, 0, result.stderr[-6000:])
            self.assertIn(f"STORE WALK DONE {len(steps)}", result.stderr)
            self.assertEqual(problems(result.stderr), [], result.stderr[-6000:])

    def test_installed_vendor_actions_and_actual_windows_removal_choices(self):
        steps = lifecycle_contract_walk()
        with tempfile.TemporaryDirectory(prefix="mo-store-lifecycle-") as directory:
            for variant in VARIANTS[:2]:
                with self.subTest(window=variant["name"]):
                    result = run_walk(variant, STORE, Path(directory) / variant["name"], steps=steps)
                    self.assertEqual(result.returncode, 0, result.stderr[-6000:])
                    self.assertIn(f"STORE WALK DONE {len(steps)}", result.stderr)
                    self.assertEqual(problems(result.stderr), [], result.stderr[-6000:])


# One planted fault per view file: a binding that throws only while that view is on screen, so it
# reaches the log only if the walk shows the view. `visible` is every root's own property, except
# for the page-arrival helper, which is never drawn and acts while its page is `shown`.
PLANTED = "    readonly property int walkPlanted: {when} ? win.walkPlantedMissingMember.length : 0\n"
PLANTED_WHEN = {"PageEnter.qml": "shown"}
EXTRA = {
    # Two more classes of warning the reader must see, in views the walk shows.
    "SettingsPage.qml": "    property string walkPlantedText: visible ? undefined : \"\"\n",
    "SearchPage.qml": "    property int walkPlantedLoopA: walkPlantedLoopB + 1\n"
                      "    property int walkPlantedLoopB: walkPlantedLoopA + 1\n",
}


def planted_copy(target: Path) -> dict[str, int]:
    """A copy of the window with the faults planted; for each view, the line its fault is on."""
    shutil.copytree(STORE, target)
    lines = {}
    marker = "    required property var win\n"
    for path in sorted(target.glob("*.qml")):
        if path.name == "main.qml":
            continue
        text = path.read_text(encoding="utf-8")
        if text.count(marker) != 1:
            raise AssertionError(f"{path.name}: its root no longer declares `required property var win` once")
        lines[path.name] = text[:text.index(marker)].count("\n") + 2
        planted = PLANTED.format(when=PLANTED_WHEN.get(path.name, "visible"))
        path.write_text(text.replace(marker, marker + planted + EXTRA.get(path.name, "")), encoding="utf-8")
    return lines


@unittest.skipUnless(RUNTIME, "requires the native MoOS Qt runtime (moos-qml-shell)")
class StorePagesWalk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Run every isolated walk sequentially, including the planted faulty copy.

        These windows do not share state. Opening all of them concurrently exhausted
        a bounded native check on the owner's loaded workstation. Keep every variant,
        deadline and negative assertion while bounding the number of live windows.
        """
        cls.scratch = tempfile.TemporaryDirectory(prefix="mo-store-walk-")
        work = Path(cls.scratch.name)
        cls.planted = planted_copy(work / "planted-store")
        jobs = [(variant["name"], variant, STORE) for variant in VARIANTS]
        jobs.append(("planted", VARIANTS[0], work / "planted-store"))
        cls.results = {name: run_walk(variant, store, work / name)
                       for name, variant, store in jobs}

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def test_every_page_sheet_and_shelf_loads_without_a_warning(self):
        for variant in VARIANTS:
            result = self.results[variant["name"]]
            with self.subTest(window=variant["name"]):
                found = problems(result.stderr)
                self.assertEqual(found, [], f"{variant['name']}: the window logged warnings:\n"
                                 + "\n".join(found[:40]))
                self.assertIn(f"STORE WALK DONE {len(walk(variant))}", result.stderr,
                              f"{variant['name']}: the walk did not finish:\n{result.stderr[-3000:]}")
                self.assertEqual(result.returncode, 0, result.stderr[-3000:])

    def test_the_walk_reaches_every_view_and_sees_each_kind_of_warning(self):
        self.assertGreaterEqual(len(self.planted), 40, "the window's view files were not found")
        result = self.results["planted"]
        found = problems(result.stderr)
        # Each view's own fault, on its own line: nothing else in the copy can produce it.
        missed = [name for name, line in self.planted.items()
                  if not any(f"/planted-store/{name}:{line}:" in text and "TypeError" in text for text in found)]
        self.assertEqual(missed, [], "views the walk never showed (or whose fault the reader missed):\n"
                         + result.stderr[-4000:])
        self.assertTrue(any("Unable to assign" in text and "/planted-store/SettingsPage.qml:" in text
                            for text in found), "the reader no longer sees an \"Unable to assign\" warning")
        self.assertTrue(any("Binding loop" in text and "walkPlantedLoop" in text for text in found),
                        "the reader no longer sees a binding loop")
        self.assertIn("STORE WALK DONE", result.stderr, "the planted walk did not finish")



@unittest.skipUnless(RUNTIME and importlib.util.find_spec("PySide6"),
                     "requires native MoOS Qt runtime and PySide6 for isolated input injection")
class StoreTouchNavigation(unittest.TestCase):
    def test_popup_exit_finishes_before_the_next_native_keyboard_target(self):
        # Keep the actual popup and Qt's focus restoration. A finite longer
        # exit exposes the old focus-before-close ordering; waiting for closure
        # after focus makes the old race deterministic without injecting keys
        # into another window or changing the owner's motion policy.
        with tempfile.TemporaryDirectory(prefix="mo-store-modal-focus-") as temporary:
            work = Path(temporary)
            store = work / "source"
            shutil.copytree(STORE, store)
            sheet = store / "PermissionsSheet.qml"
            text = sheet.read_text(encoding="utf-8")
            exit_duration = "duration: permissionsSheet.win.motionEnabled ? permissionsSheet.design.motionFast : 0"
            self.assertEqual(text.count(exit_duration), 1)
            sheet.write_text(text.replace(exit_duration,
                "duration: permissionsSheet.win.motionEnabled ? 1200 : 0"), encoding="utf-8")
            probe = (ROOT / "tests/store_touch_probe.py").read_text(encoding="utf-8")
            before_focus_check = 'check("installed platform control owns native keyboard focus",'
            self.assertEqual(probe.count(before_focus_check), 1)
            settle_close = '''deadline = time.monotonic() + 5
while evaluate("removeSheet.visible || permissionsSheet.visible") and time.monotonic() < deadline:
    QTest.qWait(10)
assert not evaluate("removeSheet.visible || permissionsSheet.visible"), "private popup did not close"
'''
            driver = work / "probe.py"
            driver.write_text(probe.replace(before_focus_check, settle_close + before_focus_check), encoding="utf-8")
            variant = dict(VARIANTS[0], name="popup-exit", font=10, scale="2.5")
            result = run_walk(variant, store, work / "run", [], runner=["python3", str(driver)])
            log = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, log[-14000:])
            self.assertIn("STORE INPUT DONE", log)
            self.assertFalse(problems(log), "\n".join(problems(log)))

    def test_native_wheel_touch_and_real_platform_navigation(self):
        variants = []
        for language, font, scale in (("en", 10, "1"), ("ar", 10, "2.5"),
                                       ("en", 20, "1"), ("ar", 20, "2.5")):
            variant = dict(VARIANTS[0], name=f"touch-{language}-{font}", language=language,
                           font=font, scale=scale, reduced_motion=(language == "ar" and font == 20))
            variants.append(variant)
        with tempfile.TemporaryDirectory(prefix="mo-store-touch-") as temporary:
            for variant in variants:
                with self.subTest(language=variant["language"], font=variant["font"], scale=variant["scale"]):
                    result = run_walk(variant, STORE, Path(temporary) / variant["name"], [],
                                      runner=["python3", str(ROOT / "tests/store_touch_probe.py")])
                    log = result.stdout + result.stderr
                    self.assertEqual(result.returncode, 0, log[-14000:])
                    self.assertIn("STORE INPUT DONE", log)
                    self.assertFalse(problems(log), "\n".join(problems(log)))


    def test_touch_probe_rejects_old_wheel_pill_and_management_behaviour(self):
        faults = {
            "old-wheel": ("CollectionRow.qml", "vertical angle wheel crosses the horizontal shelf"),
            "passive-pill": ("ProgressButton.qml", "drag starting on an action pill scrolls without activating"),
            "management": ("LibraryPage.qml", "installed app trash tap opens only its management sheet"),
        }
        import json
        with tempfile.TemporaryDirectory(prefix="mo-store-input-negative-") as temporary:
            for name, (file_name, expected) in faults.items():
                with self.subTest(fault=name):
                    work = Path(temporary) / name
                    store = work / "source"
                    shutil.copytree(STORE, store)
                    path = store / file_name
                    text = path.read_text(encoding="utf-8")
                    if name == "old-wheel":
                        text = text.replace("acceptedModifiers: Qt.ShiftModifier", "acceptedModifiers: Qt.KeyboardModifierMask")
                        text = text.replace("onWheel: (event) => {", "onWheel: (event) => {\n"
                                            "                if (!event.angleDelta.x && !(event.modifiers & Qt.ShiftModifier)) { event.accepted = false; return } ")
                    elif name == "passive-pill":
                        text = text.replace("gesturePolicy: TapHandler.WithinBounds", "gesturePolicy: TapHandler.DragThreshold")
                    else:
                        start = text.index("                TapHandler {")
                        end = text.index("                RowLayout {", start)
                        text = text[:start] + "                TapHandler { onTapped: library.win.openDetails(entry.app) }\n" + text[end:]
                    self.assertNotEqual(text, path.read_text(encoding="utf-8"))
                    path.write_text(text, encoding="utf-8")
                    variant = dict(VARIANTS[0], language="en", font=10, scale="1")
                    result = run_walk(variant, store, work / "run", [],
                                      runner=["python3", str(ROOT / "tests/store_touch_probe.py")])
                    events = [json.loads(line[len("STORE INPUT "):]) for line in result.stdout.splitlines()
                              if line.startswith("STORE INPUT {")]
                    failed = [event["label"] for event in events if not event["passed"]]
                    self.assertNotEqual(result.returncode, 0, "fault was not detected: " + name)
                    self.assertEqual(failed, [expected], (result.stdout + result.stderr)[-7000:])


if __name__ == "__main__":
    unittest.main()
