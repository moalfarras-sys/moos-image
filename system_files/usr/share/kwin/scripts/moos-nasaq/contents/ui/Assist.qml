// SPDX-License-Identifier: GPL-2.0-or-later
// Snap Assist: after the first window takes its section, the remaining sections
// are outlined on the screen and the current one offers the other open windows,
// live, for the person to choose. Programs placed beside this one before come
// first and say so. Nothing is chosen for the person. Pointer and touch only: KWin
// never gives a script's window keyboard focus (see Picker.qml); Meta+Z ends it.
import QtQuick
import QtQuick.Layouts
import org.kde.kwin
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.moos.ui as MoUI
import "Layouts.js" as L

PlasmaCore.Dialog {
    id: assist

    required property Item brain
    property var session: null
    property var offer: []
    property rect screen: Qt.rect(0, 0, 1, 1)
    property rect area: Qt.rect(0, 0, 1, 1)
    property int current: 0
    property int step: 0
    readonly property bool motion: Kirigami.Units.longDuration > 1

    location: PlasmaCore.Types.Floating
    backgroundHints: PlasmaCore.Types.NoBackground
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    visible: false

    function present(nextSession, candidates) {
        session = nextSession
        offer = candidates
        current = 0
        screen = session.output.geometry
        area = Workspace.clientArea(Workspace.MaximizeArea, session.output, Workspace.currentDesktop)
        step = session.placed.length + session.skipped.length
        x = screen.x
        y = screen.y
        visible = true
        if (motion)
            arrival.restart()
        if (brain.setting("ReviewMarkers", false))
            Qt.callLater(assist.markers)
    }
    // Review-only geometry for the native gate (scripts/review/nasaq-native.py); off by default.
    function markers() {
        const offers = []
        for (let i = 0; i < grid.contentItem.children.length; ++i) {
            const item = grid.contentItem.children[i]
            if (item.modelData) {
                const p = item.mapToGlobal(0, 0)
                offers.push({ index: item.index, app: brain.appOf(item.modelData.window), suggested: item.modelData.suggested,
                              x: p.x, y: p.y, w: item.width, h: item.height })
            }
        }
        const done = doneButton.mapToGlobal(0, 0)
        console.info("NASAQ_MARKERS_ASSIST " + JSON.stringify({ target: session ? session.target : -1, offers: offers,
                     done: { x: done.x, y: done.y, w: doneButton.width, h: doneButton.height } }))
    }
    function dismiss() {
        visible = false
        session = null
        offer = []
    }
    function zoneRect(zone) {
        if (!session)
            return Qt.rect(0, 0, 0, 0)
        const r = L.cellRect(L.cells(session.layout.tree)[zone], area, brain.padding)
        return Qt.rect(r.x - screen.x, r.y - screen.y, r.width, r.height)
    }
    function pick(index) {
        const entry = offer[index]
        if (entry)
            brain.choose(entry.window)
    }

    mainItem: Item {
        id: overlay
        width: assist.screen.width
        height: assist.screen.height
        LayoutMirroring.enabled: assist.brain.rtl
        LayoutMirroring.childrenInherit: true

        // A quiet scrim: the arrangement underneath stays readable.
        Rectangle {
            anchors.fill: parent
            color: Qt.rgba(0, 0, 0, 0.32)
            MouseArea {
                anchors.fill: parent
                onClicked: assist.brain.finishSession()
            }
        }

        // Every section of the layout; the one being filled glows.
        Repeater {
            model: assist.session ? L.zoneCount(assist.session.layout.tree) : 0
            delegate: Rectangle {
                required property int index
                readonly property rect cell: assist.zoneRect(index)
                readonly property bool target: assist.session && assist.session.target === index
                readonly property bool filled: assist.session && assist.session.placed.some(p => p.zone === index)
                x: cell.x
                y: cell.y
                width: cell.width
                height: cell.height
                radius: MoUI.Tokens.radiusPanel
                color: target ? Qt.alpha(Kirigami.Theme.highlightColor, 0.12) : "transparent"
                border.width: target ? 2 : 1
                border.color: target ? Kirigami.Theme.highlightColor
                                     : Qt.alpha("white", filled ? 0.0 : 0.35)
                visible: !filled
            }
        }

        // The chooser, inside the section being filled.
        MoUI.GlassSurface {
            id: chooser
            readonly property rect zone: assist.session ? assist.zoneRect(assist.session.target) : Qt.rect(0, 0, 0, 0)
            readonly property real inset: MoUI.Tokens.space4
            floating: true
            // KWin draws no blur behind a script's window, so this glass carries the
            // dense palette fill Design Core asks for when blur is absent.
            fillOpacity: 0.94
            x: zone.x + inset
            y: zone.y + Math.max(inset, (zone.height - height) / 2)
            width: Math.max(260, zone.width - 2 * inset)
            height: Math.min(zone.height - 2 * inset, chooserColumn.implicitHeight + 2 * MoUI.Tokens.space4)
            radius: MoUI.Tokens.radiusDialog
            clip: true

            // Taps on the chooser never reach the scrim behind it.
            MouseArea { anchors.fill: parent }

            transform: Scale {
                id: arrivalScale
                origin.x: chooser.width / 2
                origin.y: chooser.height / 2
            }
            ParallelAnimation {
                id: arrival
                NumberAnimation { target: arrivalScale; property: "xScale"; from: 0.94; to: 1; duration: MoUI.Tokens.motionEmphasis; easing.type: Easing.OutBack }
                NumberAnimation { target: arrivalScale; property: "yScale"; from: 0.94; to: 1; duration: MoUI.Tokens.motionEmphasis; easing.type: Easing.OutBack }
                NumberAnimation { target: chooser; property: "opacity"; from: 0; to: 1; duration: MoUI.Tokens.motionGeometry; easing.type: Easing.OutCubic }
            }

            ColumnLayout {
                id: chooserColumn
                x: MoUI.Tokens.space4
                y: MoUI.Tokens.space4
                width: chooser.width - 2 * MoUI.Tokens.space4
                spacing: MoUI.Tokens.space3

                RowLayout {
                    Layout.fillWidth: true
                    spacing: MoUI.Tokens.space2
                    Text {
                        Layout.fillWidth: true
                        text: assist.brain.t("ماذا تضع هنا؟", "What goes here?")
                        color: Kirigami.Theme.textColor
                        font.family: MoUI.Tokens.interfaceFamily
                        font.pixelSize: MoUI.Tokens.typeTitle
                        font.weight: Font.DemiBold
                    }
                    Text {
                        text: assist.session ? (assist.step + 1) + " / " + L.zoneCount(assist.session.layout.tree) : ""
                        color: Qt.alpha(Kirigami.Theme.textColor, 0.6)
                        font.family: MoUI.Tokens.interfaceFamily
                        font.pixelSize: MoUI.Tokens.typeSecondary
                    }
                }

                GridView {
                    id: grid
                    readonly property int columns: Math.max(1, Math.floor(width / cellWidth))
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.min(Math.ceil(assist.offer.length / columns) * cellHeight,
                                                     Math.max(cellHeight, chooser.zone.height - 190))
                    clip: true
                    cellWidth: Math.max(172, Math.min(232, Math.floor(width / Math.max(1, Math.min(4, assist.offer.length)))))
                    cellHeight: Math.round(cellWidth * 0.78) + 44
                    model: assist.offer
                    currentIndex: assist.current
                    keyNavigationEnabled: false
                    boundsBehavior: Flickable.StopAtBounds

                    delegate: Item {
                        id: candidate
                        required property var modelData
                        required property int index
                        readonly property bool current: assist.current === index
                        width: grid.cellWidth
                        height: grid.cellHeight
                        Accessible.role: Accessible.Button
                        Accessible.name: (modelData.window.caption || assist.brain.appOf(modelData.window))
                                         + (modelData.suggested ? assist.brain.t(" — مقترح", " — suggested") : "")

                        MoUI.Surface {
                            anchors.fill: parent
                            anchors.margins: MoUI.Tokens.space1
                            radius: MoUI.Tokens.radiusCard
                            interactive: true
                            hovered: pointer.containsMouse
                            selected: candidate.current
                            scale: pointer.pressed ? MoUI.Tokens.pressScale : (pointer.containsMouse ? MoUI.Tokens.hoverScale : 1)
                            Behavior on scale {
                                enabled: assist.motion
                                NumberAnimation { duration: MoUI.Tokens.motionFast; easing.type: Easing.OutCubic }
                            }

                            WindowThumbnail {
                                id: thumbnail
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: parent.top
                                anchors.margins: MoUI.Tokens.space2
                                height: parent.height - 52
                                client: candidate.modelData.window
                            }
                            RowLayout {
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.bottom: parent.bottom
                                anchors.margins: MoUI.Tokens.space2
                                spacing: MoUI.Tokens.space2
                                Kirigami.Icon {
                                    Layout.preferredWidth: MoUI.Tokens.iconLarge
                                    Layout.preferredHeight: MoUI.Tokens.iconLarge
                                    source: candidate.modelData.window.icon
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 0
                                    Text {
                                        Layout.fillWidth: true
                                        text: candidate.modelData.window.caption
                                        color: Kirigami.Theme.textColor
                                        elide: Text.ElideRight
                                        font.family: MoUI.Tokens.interfaceFamily
                                        font.pixelSize: MoUI.Tokens.typeSecondary
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        visible: candidate.modelData.suggested || candidate.modelData.window.minimized
                                        text: candidate.modelData.suggested
                                              ? assist.brain.t("✦ رتّبتهما معاً من قبل", "✦ You paired these before")
                                              : assist.brain.t("مصغّرة", "Minimized")
                                        color: candidate.modelData.suggested ? Kirigami.Theme.highlightColor
                                                                             : Qt.alpha(Kirigami.Theme.textColor, 0.6)
                                        elide: Text.ElideRight
                                        font.family: MoUI.Tokens.interfaceFamily
                                        font.pixelSize: MoUI.Tokens.typeCaption
                                        font.weight: Font.DemiBold
                                    }
                                }
                            }
                            MouseArea {
                                id: pointer
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onEntered: assist.current = candidate.index
                                onClicked: assist.pick(candidate.index)
                            }
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: MoUI.Tokens.space2
                    MoUI.Button {
                        label: assist.brain.t("افتح برنامجاً هنا", "Open a program here")
                        iconName: "list-add"
                        onClicked: assist.brain.reserveZone()
                    }
                    Item { Layout.fillWidth: true }
                    MoUI.Button {
                        label: assist.brain.t("اترك القسم فارغاً", "Leave it empty")
                        onClicked: assist.brain.skipZone()
                    }
                    MoUI.Button {
                        id: doneButton
                        label: assist.brain.t("تمّ", "Done")
                        primary: true
                        onClicked: assist.brain.finishSession()
                    }
                }
            }
        }
    }
}
