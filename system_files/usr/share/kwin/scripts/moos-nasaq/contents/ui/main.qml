/*
    Nasaq (نَسَق) — MoOS snap layouts with memory.

    SPDX-License-Identifier: GPL-2.0-or-later

    The person chooses: a layout of two, three or four sections, and which program
    goes into which section. Nasaq remembers those choices (programs, layout and
    section; never window titles) and offers them again: when the programs of a
    remembered group are open together, when a pinned group's shortcut is pressed,
    or as the first suggestions in Snap Assist.

    KWin stays the owner of every window. Sections are KWin's own custom tiles
    (Workspace.rootTile / Tile.split / Tile.manage), so neighbouring windows keep
    resizing together, Meta+T shows the same layout, and a window dragged out of
    its section returns to its own size. Nothing runs while nothing is shown: the
    only work outside a visible surface is reacting to KWin's window signals.

    Entry points: Meta+Z (layout picker for the active window), dragging a window
    towards the top of the screen (a layout strip), the window menu (MoOS Arrange's
    "Choose a layout…", which invokes the same shortcut), Meta+Ctrl+1…9 (pinned
    groups) and Meta+Ctrl+Z (arrange the active program's group as before).
*/
import QtQuick
import QtQml
import QtCore
import org.kde.kwin
import org.kde.kirigami as Kirigami
import "Layouts.js" as L

Item {
    id: nasaq

    readonly property bool rtl: Qt.locale().textDirection === Qt.RightToLeft
    function t(ar, en) { return rtl ? ar : en }

    function setting(key, fallback) {
        const value = KWin.readConfig(key, fallback)
        return value === undefined || value === null ? fallback : value
    }
    readonly property int padding: Math.max(0, Math.min(32, Number(setting("Gap", 8))))

    // ── Memory ────────────────────────────────────────────────────────────────
    Settings {
        id: memoryFile
        location: StandardPaths.writableLocation(StandardPaths.GenericDataLocation) + "/moos/nasaq/memory.conf"
        category: "Memory"
        property string groups: "[]"
    }
    property var groups: L.parse(memoryFile.groups)

    function saveGroups(next) {
        groups = next
        memoryFile.groups = JSON.stringify(next)
        if (typeof memoryFile.sync === "function")
            memoryFile.sync()
    }
    function remember(layoutId, assignments) {
        if (!setting("RememberGroups", true))
            return
        saveGroups(L.remember(groups, layoutId, assignments, Date.now()))
    }
    function togglePin(key) {
        const group = groups.find(g => g.key === key)
        if (!group)
            return
        const next = L.setPinned(groups, key, !group.pinned, Date.now())
        const after = next.find(g => g.key === key)
        if (!group.pinned && after && !after.pinned)
            notify("view-pin", t("ثُبّتت تسع مجموعات؛ ألغِ تثبيت واحدة أولاً",
                                 "Nine groups are pinned; unpin one first"))
        saveGroups(next)
    }
    function forgetGroup(key) { saveGroups(L.forget(groups, key)) }
    function forgetAll() { saveGroups([]) }
    function pinnedIndex(key) { return L.pinnedGroups(groups).findIndex(g => g.key === key) }

    // ── Windows ───────────────────────────────────────────────────────────────
    function onDesktop(window, desktop) {
        const desktops = window.desktops
        return !desktops || desktops.length === 0 || desktops.indexOf(desktop) !== -1
    }
    function eligible(window) {
        return !!window && window.normalWindow && !window.transient && !window.skipTaskbar
            && !window.skipSwitcher && !window.fullScreen && window.moveable && window.resizeable
            && (!window.activities || !window.activities.length
                || window.activities.indexOf(Workspace.currentActivity) !== -1)
            && onDesktop(window, Workspace.currentDesktop)
    }
    function appOf(window) { return L.appKey(window.desktopFileName, window.resourceClass) }
    function areaOn(output) {
        return Workspace.clientArea(Workspace.MaximizeArea, output, Workspace.currentDesktop)
    }
    function areaOf(window) { return areaOn(window.output) }
    // Top-most first, as "the windows in front of you".
    function windowsOn(output, includeMinimized) {
        const out = []
        const stack = Workspace.stackingOrder
        for (let i = stack.length - 1; i >= 0; --i) {
            const w = stack[i]
            if (eligible(w) && w.output === output && (includeMinimized || !w.minimized))
                out.push(w)
        }
        return out
    }
    function openApps(output) {
        return windowsOn(output, true).map(appOf).filter(a => !!a)
    }

    // ── KWin's own tiles ──────────────────────────────────────────────────────
    function leaves(tile) {
        const children = tile.tiles
        if (!children || children.length === 0)
            return [tile]
        let out = []
        for (let i = 0; i < children.length; ++i)
            out = out.concat(leaves(children[i]))
        return out
    }
    function sizeChildren(tile, node) {
        const horizontal = node.d === "h"
        const parent = tile.relativeGeometry
        let offset = horizontal ? parent.x : parent.y
        const span = horizontal ? parent.width : parent.height
        const children = tile.tiles
        for (let i = 0; i < children.length && i < node.s.length; ++i) {
            const size = node.s[i] * span
            const end = i === children.length - 1 ? (horizontal ? parent.x + parent.width : parent.y + parent.height)
                                                  : offset + size
            children[i].relativeGeometry = horizontal
                ? Qt.rect(offset, parent.y, end - offset, parent.height)
                : Qt.rect(parent.x, offset, parent.width, end - offset)
            offset = end
        }
    }
    function applyNode(tile, node) {
        const direction = node.d === "h" ? 1 : 2      // Tile.LayoutDirection Horizontal / Vertical
        tile.split(direction)
        let guard = 0
        while (tile.tiles.length < node.s.length && guard++ < 8)
            tile.tiles[tile.tiles.length - 1].split(direction)
        sizeChildren(tile, node)
        const children = tile.tiles
        for (let i = 0; i < children.length; ++i) {
            const child = node.c ? node.c[i] : null
            if (child)
                applyNode(children[i], child)
        }
    }
    // Windows the previous layout held are released first: KWin hands a removed tile's
    // windows to a neighbour (measured: quarters -> main-and-two left an unchosen window
    // stacked in a chosen window's section), and only the person's new choices may fill
    // the new sections.
    function releaseTiled(tile) {
        const held = tile.windows || []
        for (let i = held.length - 1; i >= 0; --i) {
            try {
                tile.unmanage(held[i])
            } catch (error) {
            }
        }
        const children = tile.tiles || []
        for (let i = 0; i < children.length; ++i)
            releaseTiled(children[i])
    }
    // Replaces this screen's and desktop's custom tile layout with `layout` and returns
    // its sections in zone order.
    function buildTiles(output, layout) {
        const root = Workspace.rootTile(output, Workspace.currentDesktop)
        if (!root || !layout)
            return null
        try {
            releaseTiled(root)
            let guard = 0
            while (root.tiles.length > 0 && guard++ < 64)
                root.tiles[root.tiles.length - 1].remove()
            root.padding = padding
            applyNode(root, layout.tree)
            const zones = leaves(root)
            if (zones.length !== L.zoneCount(layout.tree)) {
                console.warn("moos-nasaq: KWin built " + zones.length + " sections for " + layout.id)
                return null
            }
            return zones
        } catch (error) {
            console.warn("moos-nasaq: could not build " + layout.id + ": " + error)
            return null
        }
    }
    function place(window, tile) {
        if (!window || !tile)
            return false
        try {
            if (window.minimized)
                window.minimized = false
            if (window.maximizeMode !== undefined && window.maximizeMode !== 0)
                window.setMaximize(false, false)
            return tile.manage(window)
        } catch (error) {
            console.warn("moos-nasaq: could not place a window: " + error)
            return false
        }
    }

    // ── One arrangement, chosen by the person ─────────────────────────────────
    property var session: null

    // `output` is the screen the person chose (the drag strip's); otherwise the window's own.
    function startSession(window, layoutId, zone, output) {
        const layout = L.byId(layoutId)
        if (!eligible(window) || !layout) {
            console.info("moos-nasaq: not arranging " + (window ? appOf(window) : "nothing") + " into " + layoutId)
            return
        }
        const screen = output || window.output
        const zones = buildTiles(screen, layout)
        if (!zones || zone < 0 || zone >= zones.length) {
            console.info("moos-nasaq: no section " + zone + " in " + layoutId)
            return
        }
        if (!place(window, zones[zone])) {
            notify("dialog-warning", t("لا يتّسع هذا البرنامج لهذا القسم", "This program cannot fit that section"))
            return
        }
        Workspace.activeWindow = window
        session = { output: screen, layout: layout, zones: zones,
                    placed: [{ zone: zone, window: window }], skipped: [] }
        continueAssist()
    }
    function takenZones() {
        return session.placed.map(p => p.zone).concat(session.skipped)
    }
    function candidates() {
        if (!session)
            return []
        const placed = session.placed.map(p => p.window)
        const list = windowsOn(session.output, true).filter(w => placed.indexOf(w) === -1)
        const ranked = L.rankCandidates(list.map(appOf), session.placed.map(p => appOf(p.window)),
                                        groups, Date.now())
        return ranked.map(r => ({ window: list[r.index], suggested: r.suggested }))
    }
    function continueAssist() {
        if (!session)
            return
        const order = L.assistOrder(session.layout.tree, takenZones(), rtl)
        const offer = candidates()
        if (order.length === 0 || offer.length === 0 || !setting("SnapAssist", true)) {
            finishSession()
            return
        }
        session.target = order[0]
        assist.present(session, offer)
    }
    function choose(window) {
        if (!session || session.target === undefined)
            return
        if (place(window, session.zones[session.target])) {
            session.placed.push({ zone: session.target, window: window })
        } else {
            notify("dialog-warning", t("لا يتّسع هذا البرنامج لهذا القسم", "This program cannot fit that section"))
            session.skipped.push(session.target)
        }
        continueAssist()
    }
    function skipZone() {
        if (!session || session.target === undefined)
            return
        session.skipped.push(session.target)
        continueAssist()
    }
    // "Open a program here": the next program window that appears takes this section.
    property var reservation: null
    function reserveZone() {
        if (!session || session.target === undefined)
            return
        reservation = { tile: session.zones[session.target], zone: session.target,
                        layout: session.layout.id, output: session.output,
                        placed: session.placed.map(p => ({ app: appOf(p.window), zone: p.zone })) }
        reservationTimer.restart()
        finishSession()
        krunner.call()
    }
    function finishSession() {
        if (session) {
            const assignments = session.placed.map(p => ({ app: appOf(p.window), zone: p.zone }))
            if (assignments.length >= 2)
                remember(session.layout.id, assignments)
            const first = session.placed[0]
            session = null
            if (first && first.window)
                Workspace.activeWindow = first.window
        }
        assist.dismiss()
    }
    // A placed window closed while the person was still choosing: the arrangement was never
    // finished, so nothing of it is remembered (finishSession() would save the closed one too).
    function dismissSession() {
        session = null
        assist.dismiss()
    }
    Timer { id: reservationTimer; interval: 45000; onTriggered: nasaq.reservation = null }

    // ── Groups: remembered and pinned ─────────────────────────────────────────
    property var pending: ({})         // app -> {tile, deadline}, for programs being opened
    // Calm by design: a group restored a moment ago is not rebuilt for each of its windows
    // (a session restore opens them one after another), and an offer is made at most once
    // every quarter of an hour per group, only for groups used at least twice.
    property var restoredAt: ({})      // group key -> ms
    property var offeredAt: ({})       // group key -> ms
    readonly property int settleMs: 5000
    readonly property int offerQuietMs: 15 * 60 * 1000

    // `automatic`: the memory applying itself as a program opens. Only a restore the person
    // asked for (shortcut, picker, suggestion) is a use of the group; an automatic one must
    // not make its own group stronger every time it runs.
    function restoreGroup(group, output, automatic) {
        const layout = group ? L.byId(group.layout) : null
        const screen = output || Workspace.activeScreen
        if (!layout || !screen)
            return
        restoredAt[group.key] = Date.now()
        const open = windowsOn(screen, true)
        const zones = buildTiles(screen, layout)
        if (!zones)
            return
        const used = []
        let missing = 0
        for (const member of group.apps) {
            const window = open.find(w => appOf(w) === member.app && used.indexOf(w) === -1)
            if (window) {
                used.push(window)
                place(window, zones[member.zone])
            } else if (L.launchable(member.app)) {
                pending[member.app] = { tile: zones[member.zone], deadline: Date.now() + 30000 }
                launch(member.app)
                missing++
            }
        }
        if (missing)
            pendingTimer.restart()
        if (!automatic)
            remember(group.layout, group.apps)
        if (used.length)
            Workspace.activeWindow = used[0]
    }
    function restorePinned(index) {
        const group = L.pinnedGroups(groups)[index]
        if (group)
            restoreGroup(group, Workspace.activeScreen)
        else
            notify("view-grid-symbolic", t("لا مجموعة مثبّتة في هذا الموضع بعد — ثبّتها من Meta+Z",
                                           "No group is pinned here yet — pin one from Meta+Z"))
    }
    function restoreForActive() {
        const window = Workspace.activeWindow
        if (!eligible(window))
            return
        const now = Date.now()
        const app = appOf(window)
        const group = L.groupFor(groups, app, openApps(window.output), now, false)
                   || L.groupFor(groups, app, openApps(window.output), now, true)
        if (group)
            restoreGroup(group, window.output)
        else
            picker.openFor(window)
    }
    Timer {
        id: pendingTimer
        interval: 31000
        onTriggered: nasaq.pending = ({})
    }
    function launch(app) {
        const unit = L.escapeUnit(app)
        if (!unit)
            return
        startUnit.arguments = ["moos-nasaq-open@" + unit + ".service", "replace"]
        startUnit.call()
    }
    DBusCall {
        id: startUnit
        service: "org.freedesktop.systemd1"
        path: "/org/freedesktop/systemd1"
        dbusInterface: "org.freedesktop.systemd1.Manager"
        method: "StartUnit"
        onFailed: nasaq.notify("dialog-warning", nasaq.t("تعذّر فتح أحد برامج المجموعة", "A program of this group could not be opened"))
    }
    DBusCall {
        id: krunner
        service: "org.kde.krunner"
        path: "/App"
        dbusInterface: "org.kde.krunner.App"
        method: "display"
    }
    DBusCall {
        id: osd
        service: "org.kde.plasmashell"
        path: "/org/kde/osdService"
        dbusInterface: "org.kde.osdService"
        method: "showText"
    }
    function notify(icon, text) {
        osd.arguments = [icon, text]
        osd.call()
    }

    // ── Reacting to programs as they open ─────────────────────────────────────
    function windowArrived(window) {
        watch(window)
        if (!eligible(window))
            return
        const app = appOf(window)
        const waiting = pending[app]
        if (waiting && waiting.deadline > Date.now()) {
            delete pending[app]
            place(window, waiting.tile)
            return
        }
        if (reservation && reservation.output === window.output) {
            const held = reservation
            reservation = null
            if (place(window, held.tile))
                remember(held.layout, held.placed.concat([{ app: app, zone: held.zone }]))
            return
        }
        if (session || !app || !setting("SmartSuggestions", true))
            return
        // Only the window that brings a program to this screen can complete a group. Another
        // window of a program already open here (a new browser or terminal window, minutes
        // later) changes nothing the memory knows, so it never rearranges the screen.
        if (windowsOn(window.output, true).some(w => w !== window && appOf(w) === app))
            return
        const now = Date.now()
        const open = openApps(window.output)
        const complete = L.groupFor(groups, app, open, now, false)
        if (complete) {
            if (now - (restoredAt[complete.key] || 0) < settleMs)
                return
            if (setting("RestoreAutomatically", true))
                restoreGroup(complete, window.output, true)
            else
                offerOnce(complete, window, now)
            return
        }
        const partial = L.groupFor(groups, app, open, now, true)
        if (partial && (partial.uses || 0) >= 2)
            offerOnce(partial, window, now)
    }
    function offerOnce(group, window, now) {
        if (now - (offeredAt[group.key] || 0) < offerQuietMs)
            return
        offeredAt[group.key] = now
        suggestion.offer(group, window)
    }
    Connections {
        target: Workspace
        function onWindowAdded(window) { nasaq.windowArrived(window) }
        function onWindowRemoved(window) {
            if (nasaq.session && nasaq.session.placed.some(p => p.window === window))
                nasaq.dismissSession()
        }
    }

    // ── Dragging towards the top: the layout strip ────────────────────────────
    property var dragging: null
    property var watched: ({})
    function watch(window) {
        if (!window || !window.normalWindow || !alive)
            return
        const id = String(window.internalId)
        if (watched[id])
            return
        const owner = nasaq
        const entry = {
            window: window,
            started: () => { if (owner && owner.alive) owner.dragStarted(window) },
            finished: () => { if (owner && owner.alive) owner.dragFinished(window) },
            closed: () => { if (owner && owner.alive) delete owner.watched[id] },
        }
        watched[id] = entry
        window.interactiveMoveResizeStarted.connect(entry.started)
        window.interactiveMoveResizeFinished.connect(entry.finished)
        window.closed.connect(entry.closed)
    }
    function dragStarted(window) {
        if (!window.move || !eligible(window) || !setting("ShowOnDrag", true) || session)
            return
        dragging = window
        strip.prepare(window, window.output)
    }
    function dragFinished(window) {
        if (dragging !== window)
            return
        dragging = null
        const hit = strip.release()
        if (hit)
            Qt.callLater(() => nasaq.startSession(window, hit.layout, hit.zone, hit.output))
    }
    Connections {
        target: Workspace
        enabled: nasaq.dragging !== null
        function onCursorPosChanged() { strip.track(Workspace.cursorPos) }
    }

    // ── Surfaces ──────────────────────────────────────────────────────────────
    Picker { id: picker; brain: nasaq }
    Assist { id: assist; brain: nasaq }
    DragStrip { id: strip; brain: nasaq }
    Suggestion { id: suggestion; brain: nasaq }

    ShortcutHandler {
        name: "Nasaq: Choose layout"
        text: nasaq.t("نسق: اختر تنسيقاً للنافذة", "Nasaq: Choose a layout for the window")
        sequence: "Meta+Z"
        onActivated: {
            if (nasaq.session)
                nasaq.finishSession()
            else
                picker.toggleFor(Workspace.activeWindow)
        }
    }
    ShortcutHandler {
        name: "Nasaq: Arrange as before"
        text: nasaq.t("نسق: رتّب البرنامج كما رتّبته سابقاً", "Nasaq: Arrange this program as before")
        sequence: "Meta+Ctrl+Z"
        onActivated: nasaq.restoreForActive()
    }
    Instantiator {
        model: 9
        delegate: ShortcutHandler {
            required property int index
            name: "Nasaq: Group " + (index + 1)
            text: nasaq.t("نسق: المجموعة المثبّتة ", "Nasaq: Pinned group ") + (index + 1)
            sequence: "Meta+Ctrl+" + (index + 1)
            onActivated: nasaq.restorePinned(index)
        }
    }

    // KWin keeps the window signals connected after this component is gone (a script
    // reload, a disabled plugin): every connection is recorded and taken back here.
    property bool alive: true
    Component.onCompleted: {
        const all = Workspace.windows
        for (let i = 0; i < all.length; ++i)
            watch(all[i])
        console.info("moos-nasaq: ready, " + groups.length + " remembered group(s)")
    }
    Component.onDestruction: {
        alive = false
        for (const id in watched) {
            const entry = watched[id]
            try {
                entry.window.interactiveMoveResizeStarted.disconnect(entry.started)
                entry.window.interactiveMoveResizeFinished.disconnect(entry.finished)
                entry.window.closed.disconnect(entry.closed)
            } catch (error) {
            }
        }
        watched = ({})
    }
}
