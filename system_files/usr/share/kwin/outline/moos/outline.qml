// SPDX-License-Identifier: GPL-2.0-or-later
import QtQuick
import QtQuick.Window as QuickWindow
import org.kde.kwin
import org.kde.kirigami as Kirigami

QuickWindow.Window {
    id: preview
    flags: Qt.BypassWindowManagerHint | Qt.FramelessWindowHint | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus
    color: "transparent"
    x: outline.unifiedGeometry.x
    y: outline.unifiedGeometry.y
    width: outline.unifiedGeometry.width
    height: outline.unifiedGeometry.height
    visible: outline.active
    onVisibleChanged: {
        if (visible && Kirigami.Units.shortDuration > 0) arrive.restart()
        else { arrive.stop(); target.scale = 1 }
    }
    NumberAnimation {
        id: arrive
        target: target
        property: "scale"
        from: 0.97
        to: 1
        duration: Kirigami.Units.shortDuration
        easing.type: Easing.OutCubic
    }

    Rectangle {
        id: target
        property rect cell: outline.geometry
        property rect area: Workspace.clientArea(Workspace.MaximizeArea,
            Workspace.screenAt(Qt.point(cell.x + cell.width / 2, cell.y + cell.height / 2)), Workspace.currentDesktop)
        readonly property color accent: Kirigami.Theme.highlightColor
        x: cell.x - preview.x + 3
        y: cell.y - preview.y + 3
        width: Math.max(0, cell.width - 6)
        height: Math.max(0, cell.height - 6)
        radius: 12
        color: Qt.alpha(accent, 0.19)
        border.color: accent
        border.width: 2
        opacity: preview.visible ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Kirigami.Units.shortDuration } }

        Rectangle {
            id: map
            anchors.centerIn: parent
            visible: target.area.width > 0 && target.area.height > 0 && target.width >= width && target.height >= height
            width: 92
            height: Math.max(28, Math.min(110, width * target.area.height / Math.max(1, target.area.width)))
            radius: 7
            color: Kirigami.Theme.backgroundColor
            border.color: Kirigami.Theme.textColor
            Rectangle {
                x: 4 + (target.cell.x - target.area.x) / Math.max(1, target.area.width) * (map.width - 8)
                y: 4 + (target.cell.y - target.area.y) / Math.max(1, target.area.height) * (map.height - 8)
                width: Math.min(1, target.cell.width / Math.max(1, target.area.width)) * (map.width - 8)
                height: Math.min(1, target.cell.height / Math.max(1, target.area.height)) * (map.height - 8)
                radius: 3
                color: target.accent
            }
        }
    }
}
