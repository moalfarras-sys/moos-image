// SPDX-License-Identifier: GPL-2.0-or-later
// One layout drawn as its sections. Interactive in the picker and the drag strip,
// and with program icons in a remembered group's card.
import QtQuick
import org.kde.kirigami as Kirigami
import "Layouts.js" as L

Item {
    id: glyph

    property var layout: null
    property int highlighted: -1
    property var icons: []
    property bool interactive: false
    property bool selected: false
    readonly property var zones: layout ? L.cells(layout.tree) : []
    readonly property bool motion: Kirigami.Units.longDuration > 1

    signal zoneHovered(int zone)
    signal zoneChosen(int zone)

    Repeater {
        model: glyph.zones.length

        delegate: Rectangle {
            id: zone

            required property int index
            readonly property var cell: glyph.zones[index]
            readonly property real gap: Math.max(2, Math.round(Math.min(glyph.width, glyph.height) * 0.045))
            readonly property bool hot: glyph.highlighted === index
            readonly property string icon: glyph.icons && glyph.icons[index] ? glyph.icons[index] : ""

            x: cell[0] * glyph.width + gap / 2
            y: cell[1] * glyph.height + gap / 2
            width: Math.max(1, cell[2] * glyph.width - gap)
            height: Math.max(1, cell[3] * glyph.height - gap)
            radius: Math.max(2, Math.min(7, width / 5, height / 5))
            antialiasing: true
            color: hot ? Kirigami.Theme.highlightColor
                       : Qt.alpha(Kirigami.Theme.textColor, glyph.selected ? 0.22 : 0.14)
            border.width: 1
            border.color: hot ? Qt.lighter(Kirigami.Theme.highlightColor, 1.25)
                              : Qt.alpha(Kirigami.Theme.textColor, 0.2)
            scale: hot && glyph.interactive ? 1.04 : 1

            Behavior on color {
                enabled: glyph.motion
                ColorAnimation { duration: Kirigami.Units.shortDuration; easing.type: Easing.OutCubic }
            }
            Behavior on scale {
                enabled: glyph.motion
                NumberAnimation { duration: Kirigami.Units.shortDuration; easing.type: Easing.OutBack }
            }

            Kirigami.Icon {
                anchors.centerIn: parent
                width: Math.round(Math.min(parent.width, parent.height) * 0.58)
                height: width
                visible: zone.icon.length > 0 && width >= 12
                source: zone.icon
                fallback: "application-x-executable"
            }

            MouseArea {
                anchors.fill: parent
                enabled: glyph.interactive
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onEntered: glyph.zoneHovered(zone.index)
                onExited: if (glyph.highlighted === zone.index) glyph.zoneHovered(-1)
                onClicked: glyph.zoneChosen(zone.index)
            }
        }
    }
}
