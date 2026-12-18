// SPDX-License-Identifier: GPL-2.0-or-later
import QtQuick
import org.kde.kirigami as Kirigami

// Paint only. The native popup and history delegates own input and lifetime.
Rectangle {
    id: surface
    required property bool critical
    required property bool rtl
    readonly property color accent: critical ? Kirigami.Theme.negativeTextColor
                                             : Kirigami.Theme.highlightColor
    radius: Tokens.radiusCard
    border.width: 1
    border.color: Qt.alpha(accent, critical ? 0.46 : 0.22)
    gradient: Gradient {
        GradientStop { position: 0; color: Qt.alpha(surface.accent, surface.critical ? 0.14 : 0.085) }
        GradientStop { position: 1; color: Qt.alpha(Kirigami.Theme.textColor, 0.025) }
    }

    Rectangle {
        objectName: "notificationAccent"
        width: 3
        height: Math.max(0, Math.min(32, parent.height - 32))
        y: 16
        x: surface.rtl ? parent.width - width - 5 : 5
        radius: width / 2
        color: surface.accent
    }
}
