// SPDX-License-Identifier: GPL-2.0-or-later
// The layout picker (Meta+Z, the window menu): every layout this screen suits, each
// section a target, plus the groups the person arranged before. Hovering a section
// draws KWin's own outline where the window will go.
//
// Pointer and touch only, by KWin's design: KWin 6.8's InternalWindow::acceptsFocus()
// and wantsInput() return false, so a script's window never receives key events.
// The keyboard path is the global shortcuts (Meta+Z again closes, Meta+Alt+1…4 the
// direct layouts, Meta+Ctrl+1…9 pinned groups, Meta+Ctrl+Z as before).
import QtQuick
import QtQuick.Layouts
import org.kde.kwin
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.moos.ui as MoUI
import "Layouts.js" as L

PlasmaCore.Dialog {
    id: picker

    required property Item brain
    property var target: null
    property var area: Qt.rect(0, 0, 1, 1)
    property var layouts: []
    property int focusLayout: -1
    property int focusZone: -1
    readonly property int columns: layouts.length > 6 ? 4 : 3
    readonly property int tileWidth: 152
    readonly property int tileHeight: Math.round(tileWidth * Math.min(0.75, Math.max(0.45,
                                      area.height / Math.max(1, area.width))))
    readonly property var groups: brain.groups.length ? L.recentGroups(brain.groups, Date.now(), 6) : []

    property rect screen: Qt.rect(0, 0, 1, 1)

    location: PlasmaCore.Types.Floating
    backgroundHints: PlasmaCore.Types.NoBackground
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    visible: false
    onVisibleChanged: if (!visible) Workspace.hideOutline()

    function toggleFor(window) {
        if (visible) {
            close()
            return
        }
        openFor(window)
    }
    function openFor(window) {
        if (!brain.eligible(window)) {
            brain.notify("view-grid-symbolic", brain.t("اختر نافذة برنامج عادية أولاً",
                                                        "Select an ordinary program window first"))
            return
        }
        brain.finishSession()
        target = window
        screen = window.output.geometry
        area = brain.areaOf(window)
        layouts = L.catalogue(area.width, area.height)
        focusLayout = -1
        focusZone = -1
        card.width = Math.min(area.width - 48, Math.max(columns * tileWidth + (columns - 1) * MoUI.Tokens.space3,
                                                        2 * 212 + MoUI.Tokens.space3) + 2 * MoUI.Tokens.space5)
        x = screen.x
        y = screen.y
        visible = true
        if (brain.setting("ReviewMarkers", false))
            Qt.callLater(picker.markers)
    }
    // Review-only geometry for the native gate (scripts/review/nasaq-native.py); off by default.
    function markers() {
        const tiles = []
        for (let i = 0; i < grid.children.length; ++i) {
            const item = grid.children[i]
            if (item.glyphArea) {
                const p = item.glyphArea.mapToGlobal(0, 0)
                tiles.push({ layout: item.modelData.id, x: p.x, y: p.y, w: item.glyphArea.width, h: item.glyphArea.height })
            }
        }
        const groupsOut = []
        for (let i = 0; i < groupFlow.children.length; ++i) {
            const item = groupFlow.children[i]
            if (item.modelData) {
                const p = item.mapToGlobal(0, 0)
                groupsOut.push({ key: item.modelData.key, x: p.x, y: p.y, w: item.width, h: item.height })
            }
        }
        console.info("NASAQ_MARKERS_PICKER " + JSON.stringify({ tiles: tiles, groups: groupsOut }))
    }
    function close() {
        visible = false
        Workspace.hideOutline()
    }
    function preview(layoutIndex, zone) {
        const layout = layouts[layoutIndex]
        if (!layout || zone < 0) {
            Workspace.hideOutline()
            return
        }
        const rect = L.cellRect(L.cells(layout.tree)[zone], area, brain.padding)
        Workspace.showOutline(rect.x, rect.y, rect.width, rect.height)
    }
    function choose(layoutIndex, zone) {
        const window = target
        const layout = layouts[layoutIndex]
        close()
        if (window && layout)
            brain.startSession(window, layout.id, zone)
    }

    mainItem: Item {
        id: content
        width: picker.screen.width
        height: picker.screen.height
        LayoutMirroring.enabled: picker.brain.rtl
        LayoutMirroring.childrenInherit: true

        // A light scrim: a tap outside the card closes the picker.
        Rectangle {
            anchors.fill: parent
            color: Qt.rgba(0, 0, 0, 0.18)
            MouseArea {
                anchors.fill: parent
                onClicked: picker.close()
            }
        }

        MoUI.GlassSurface {
            id: card
            floating: true
            // KWin draws no blur behind a script's window, so this glass carries the
            // dense palette fill Design Core asks for when blur is absent.
            fillOpacity: 0.94
            x: Math.round(picker.area.x - picker.screen.x + (picker.area.width - width) / 2)
            y: Math.round(picker.area.y - picker.screen.y + Math.max(MoUI.Tokens.space5, picker.area.height * 0.1))
            height: column.implicitHeight + 2 * MoUI.Tokens.space5
            radius: MoUI.Tokens.radiusDialog

            // Swallow taps on the card itself so they never reach the scrim.
            MouseArea { anchors.fill: parent }

            // Explicit geometry, not anchors.fill: the card's height follows this column.
            ColumnLayout {
                id: column
                x: MoUI.Tokens.space5
                y: MoUI.Tokens.space5
                width: card.width - 2 * MoUI.Tokens.space5
                spacing: MoUI.Tokens.space4

                RowLayout {
                    Layout.fillWidth: true
                    spacing: MoUI.Tokens.space3
                    Kirigami.Icon {
                        Layout.preferredWidth: MoUI.Tokens.iconHero
                        Layout.preferredHeight: MoUI.Tokens.iconHero
                        source: "moos-nasaq"
                        fallback: "view-grid-symbolic"
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0
                        Text {
                            text: picker.brain.t("نَسَق", "Nasaq")
                            color: Kirigami.Theme.textColor
                            font.family: MoUI.Tokens.interfaceFamily
                            font.pixelSize: MoUI.Tokens.typeTitle
                            font.weight: Font.DemiBold
                        }
                        Text {
                            Layout.fillWidth: true
                            text: picker.target
                                  ? picker.brain.t("اختر القسم الذي تأخذه «%1»", "Choose where “%1” goes")
                                        // First-strong isolate: a Latin title keeps its own order inside Arabic.
                                        .arg("\u2068" + picker.target.caption + "\u2069")
                                  : ""
                            color: Qt.alpha(Kirigami.Theme.textColor, 0.72)
                            elide: Text.ElideMiddle
                            font.family: MoUI.Tokens.interfaceFamily
                            font.pixelSize: MoUI.Tokens.typeSecondary
                        }
                    }
                    MoUI.IconButton {
                        symbol: "window-close"
                        accessibleLabel: picker.brain.t("أغلق", "Close")
                        onClicked: picker.close()
                    }
                }

                GridLayout {
                    id: grid
                    Layout.alignment: Qt.AlignHCenter
                    columns: picker.columns
                    rowSpacing: MoUI.Tokens.space3
                    columnSpacing: MoUI.Tokens.space3

                    Repeater {
                        model: picker.layouts

                        delegate: ColumnLayout {
                            id: option
                            required property var modelData
                            required property int index
                            readonly property bool current: picker.focusLayout === index
                            readonly property Item glyphArea: glyphFrame
                            Layout.preferredWidth: picker.tileWidth
                            Layout.maximumWidth: picker.tileWidth
                            spacing: MoUI.Tokens.space1

                            Rectangle {
                                id: glyphFrame
                                Layout.preferredWidth: picker.tileWidth
                                Layout.preferredHeight: picker.tileHeight
                                radius: MoUI.Tokens.radiusControl
                                color: Qt.alpha(Kirigami.Theme.textColor, option.current ? 0.1 : 0.05)
                                border.width: 1
                                border.color: Qt.alpha(option.current ? Kirigami.Theme.highlightColor : Kirigami.Theme.textColor,
                                                       option.current ? 0.7 : 0.12)
                                LayoutGlyph {
                                    anchors.fill: parent
                                    anchors.margins: MoUI.Tokens.space2
                                    layout: option.modelData
                                    interactive: true
                                    highlighted: option.current ? picker.focusZone : -1
                                    onZoneHovered: zone => {
                                        picker.focusLayout = zone < 0 ? -1 : option.index
                                        picker.focusZone = zone
                                        picker.preview(option.index, zone)
                                    }
                                    onZoneChosen: zone => picker.choose(option.index, zone)
                                }
                            }
                            Text {
                                Layout.fillWidth: true
                                horizontalAlignment: Text.AlignHCenter
                                text: picker.brain.rtl ? option.modelData.ar : option.modelData.en
                                color: Qt.alpha(Kirigami.Theme.textColor, option.current ? 0.95 : 0.7)
                                elide: Text.ElideRight
                                font.family: MoUI.Tokens.interfaceFamily
                                font.pixelSize: MoUI.Tokens.typeCaption
                                font.weight: option.current ? Font.DemiBold : Font.Normal
                            }
                        }
                    }
                }

                // Remembered groups — the person's own arrangements, newest and most used first.
                ColumnLayout {
                    Layout.fillWidth: true
                    visible: picker.groups.length > 0
                    spacing: MoUI.Tokens.space2

                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            Layout.fillWidth: true
                            text: picker.brain.t("مجموعاتك", "Your groups")
                            color: Kirigami.Theme.textColor
                            font.family: MoUI.Tokens.interfaceFamily
                            font.pixelSize: MoUI.Tokens.typeLabel
                            font.weight: Font.DemiBold
                        }
                        Text {
                            text: picker.brain.t("تتذكّر نَسَق ما ترتّبه، لا عناوين نوافذك", "Nasaq remembers programs, never window titles")
                            color: Qt.alpha(Kirigami.Theme.textColor, 0.6)
                            font.family: MoUI.Tokens.interfaceFamily
                            font.pixelSize: MoUI.Tokens.typeCaption
                        }
                    }

                    Flow {
                        id: groupFlow
                        Layout.fillWidth: true
                        spacing: MoUI.Tokens.space3

                        Repeater {
                            model: picker.groups

                            delegate: MoUI.Surface {
                                id: groupCard
                                required property var modelData
                                readonly property int slot: picker.brain.pinnedIndex(modelData.key)
                                readonly property var layout: L.byId(modelData.layout)
                                width: 212
                                height: groupColumn.implicitHeight + 2 * MoUI.Tokens.space2
                                radius: MoUI.Tokens.radiusCard
                                interactive: true
                                hovered: groupMouse.containsMouse
                                selected: modelData.pinned
                                Accessible.role: Accessible.Button
                                Accessible.name: picker.brain.t("رتّب: ", "Arrange: ") + groupLabel.text

                                MouseArea {
                                    id: groupMouse
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        picker.close()
                                        picker.brain.restoreGroup(groupCard.modelData, picker.target ? picker.target.output : null)
                                    }
                                }
                                ColumnLayout {
                                    id: groupColumn
                                    anchors.fill: parent
                                    anchors.margins: MoUI.Tokens.space2
                                    spacing: MoUI.Tokens.space1
                                    LayoutGlyph {
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 72
                                        layout: groupCard.layout
                                        selected: groupCard.modelData.pinned
                                        icons: {
                                            const out = []
                                            for (const member of groupCard.modelData.apps)
                                                out[member.zone] = member.app
                                            return out
                                        }
                                    }
                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: MoUI.Tokens.space1
                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            spacing: 0
                                            Text {
                                                id: groupLabel
                                                Layout.fillWidth: true
                                                text: groupCard.modelData.apps.map(a => a.app.split(".").pop()).join(" · ")
                                                color: Kirigami.Theme.textColor
                                                elide: Text.ElideRight
                                                font.family: MoUI.Tokens.interfaceFamily
                                                font.pixelSize: MoUI.Tokens.typeCaption
                                            }
                                            Text {
                                                Layout.fillWidth: true
                                                text: groupCard.slot >= 0 ? "Meta+Ctrl+" + (groupCard.slot + 1)
                                                                          : picker.brain.t("انقر للترتيب", "Click to arrange")
                                                color: groupCard.slot >= 0 ? Kirigami.Theme.highlightColor
                                                                           : Qt.alpha(Kirigami.Theme.textColor, 0.6)
                                                font.family: MoUI.Tokens.interfaceFamily
                                                font.pixelSize: MoUI.Tokens.typeCaption
                                                font.weight: groupCard.slot >= 0 ? Font.DemiBold : Font.Normal
                                            }
                                        }
                                        MoUI.IconButton {
                                            symbol: groupCard.modelData.pinned ? "window-unpin" : "window-pin"
                                            accessibleLabel: groupCard.modelData.pinned
                                                             ? picker.brain.t("ألغِ التثبيت", "Unpin")
                                                             : picker.brain.t("ثبّت مع اختصار", "Pin with a shortcut")
                                            implicitWidth: MoUI.Tokens.targetCompact
                                            implicitHeight: MoUI.Tokens.targetCompact
                                            onClicked: picker.brain.togglePin(groupCard.modelData.key)
                                        }
                                        MoUI.IconButton {
                                            symbol: "edit-delete-remove"
                                            accessibleLabel: picker.brain.t("انسَ هذه المجموعة", "Forget this group")
                                            implicitWidth: MoUI.Tokens.targetCompact
                                            implicitHeight: MoUI.Tokens.targetCompact
                                            onClicked: picker.brain.forgetGroup(groupCard.modelData.key)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true
                    horizontalAlignment: Text.AlignHCenter
                    text: picker.brain.t("انقر القسم الذي تريده · Meta+Z يغلق · Meta+Ctrl+رقم يفتح مجموعة مثبّتة",
                                         "Tap the section you want · Meta+Z closes · Meta+Ctrl+number opens a pinned group")
                    color: Qt.alpha(Kirigami.Theme.textColor, 0.55)
                    wrapMode: Text.Wrap
                    font.family: MoUI.Tokens.interfaceFamily
                    font.pixelSize: MoUI.Tokens.typeCaption
                }
            }
        }
    }
}
