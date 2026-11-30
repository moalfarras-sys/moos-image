// SPDX-License-Identifier: GPL-2.0-or-later
// While a window is dragged, moving it towards the top of the screen reveals the
// layouts; releasing over a section puts the window there and starts Snap Assist.
// KWin owns the drag, so the strip hit-tests the cursor itself. The very top edge
// keeps KWin's own maximize, because the strip sits below it.
import QtQuick
import QtQuick.Layouts
import org.kde.kwin
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.moos.ui as MoUI
import "Layouts.js" as L

PlasmaCore.Dialog {
    id: strip

    required property Item brain
    property var window: null
    property var output: null
    property rect area: Qt.rect(0, 0, 1, 1)
    property var layouts: []
    property int hotLayout: -1
    property int hotZone: -1
    property bool armed: false
    readonly property int glyphWidth: 96
    readonly property real glyphRatio: Math.min(0.72, Math.max(0.45, area.height / Math.max(1, area.width)))

    location: PlasmaCore.Types.Floating
    backgroundHints: PlasmaCore.Types.NoBackground
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
    visible: false

    function prepare(target, screen) {
        window = target
        retarget(screen)
    }
    // The strip belongs to the screen under the cursor: a window carried to another monitor
    // finds that monitor's layouts at its top, and is arranged there.
    function retarget(screen) {
        if (armed) {
            visible = false
            Workspace.hideOutline()
        }
        output = screen
        area = brain.areaOn(screen)
        layouts = L.catalogue(area.width, area.height)
        hotLayout = -1
        hotZone = -1
        armed = false
    }
    // Shown only while the cursor is in the top part of the work area, near its centre.
    function track(point) {
        if (!window)
            return
        const under = typeof Workspace.screenAt === "function" ? Workspace.screenAt(point) : null
        if (under && under !== output)
            retarget(under)
        const reveal = point.y < area.y + Math.max(140, area.height * 0.16)
            && point.x > area.x + area.width * 0.12 && point.x < area.x + area.width * 0.88
            && point.y > area.y + 2
        if (reveal && !armed) {
            armed = true
            visible = true
            Qt.callLater(() => {
                strip.x = Math.round(strip.area.x + (strip.area.width - strip.width) / 2)
                strip.y = Math.round(strip.area.y + MoUI.Tokens.space4)
                if (strip.brain.setting("ReviewMarkers", false))
                    Qt.callLater(strip.markers)
            })
        } else if (!reveal && armed && point.y > area.y + Math.max(220, area.height * 0.26)) {
            armed = false
            visible = false
            hotLayout = -1
            hotZone = -1
            Workspace.hideOutline()
            return
        }
        if (!armed)
            return
        let found = -1, zone = -1
        for (let i = 0; i < row.children.length && found < 0; ++i) {
            const item = row.children[i]
            if (!item || item.layoutIndex === undefined)
                continue
            const local = item.mapFromGlobal(point.x, point.y)
            if (local.x >= 0 && local.y >= 0 && local.x < item.width && local.y < item.height) {
                const layout = layouts[item.layoutIndex]
                zone = L.zoneAt(layout.tree, Qt.rect(0, 0, item.width, item.height), local.x, local.y)
                if (zone >= 0)
                    found = item.layoutIndex
            }
        }
        if (found !== hotLayout || zone !== hotZone) {
            hotLayout = found
            hotZone = zone
            if (found >= 0) {
                const rect = L.cellRect(L.cells(layouts[found].tree)[zone], area, brain.padding)
                Workspace.showOutline(rect.x, rect.y, rect.width, rect.height)
            } else {
                Workspace.hideOutline()
            }
        }
    }
    // Review-only geometry for the native gate (scripts/review/nasaq-native.py); off by default.
    function markers() {
        const glyphs = []
        for (let i = 0; i < row.children.length; ++i) {
            const item = row.children[i]
            if (item.layoutIndex === undefined)
                continue
            const p = item.mapToGlobal(0, 0)
            glyphs.push({ layout: layouts[item.layoutIndex].id, x: p.x, y: p.y, w: item.width, h: item.height })
        }
        console.info("NASAQ_MARKERS_STRIP " + JSON.stringify({ glyphs: glyphs }))
    }
    function release() {
        const hit = armed && hotLayout >= 0 && hotZone >= 0
            ? { layout: layouts[hotLayout].id, zone: hotZone, output: output } : null
        visible = false
        armed = false
        window = null
        output = null
        hotLayout = -1
        hotZone = -1
        Workspace.hideOutline()
        return hit
    }

    mainItem: MoUI.GlassSurface {
        id: plate
        floating: true
        // No blur reaches a script's window: carry the dense fallback fill.
        fillOpacity: 0.94
        width: row.implicitWidth + 2 * MoUI.Tokens.space3
        height: row.implicitHeight + 2 * MoUI.Tokens.space3
        radius: MoUI.Tokens.radiusPanel

        Row {
            id: row
            anchors.centerIn: parent
            spacing: MoUI.Tokens.space2
            Repeater {
                model: strip.layouts
                delegate: LayoutGlyph {
                    required property var modelData
                    required property int index
                    readonly property int layoutIndex: index
                    width: strip.glyphWidth
                    height: Math.round(strip.glyphWidth * strip.glyphRatio)
                    layout: modelData
                    highlighted: strip.hotLayout === index ? strip.hotZone : -1
                }
            }
        }
    }
}
