// SPDX-FileCopyrightText: 2026 Moalfarras — MoOS
// SPDX-License-Identifier: GPL-2.0-or-later

// MoOS Liquid Glass, drawn: the Touch Bar's surface. The keyboard's window cannot blur
// what lies behind it (plasma-keyboard sets no blur region), so the glass is built from
// light instead — a tinted body at the person's own glass opacity, a sheen across its
// upper half, a specular rim along the top edge, an accent glow pooled along the bottom
// and a soft shadow stacked in plain rounded rectangles (no shader: it renders the same
// under the software renderer, the GPU and the private review compositor).
//
// `energy` (0..1) is the surface's response to a finger: the rim brightens and the glow
// spreads; it is driven by the owner, never by a timer of its own.
import QtQuick
import org.kde.kirigami as Kirigami

Item {
    id: glass

    property color tint: Kirigami.Theme.backgroundColor
    property color ink: Kirigami.Theme.textColor
    property color accent: Kirigami.Theme.highlightColor
    property bool dark: true
    property real radius: height / 2
    property real energy: 0
    property real shadowSize: Math.round(height * 0.22)
    property bool shadow: true

    // The soft shadow: four rounded layers, each a little larger and fainter.
    Repeater {
        model: glass.shadow ? 4 : 0
        Rectangle {
            required property int index
            readonly property real spread: glass.shadowSize * (index + 1) / 4
            x: -spread
            // A light drop below the glass, inside the room the style leaves under it.
            y: -spread + glass.shadowSize * 0.15
            width: glass.width + spread * 2
            height: glass.height + spread * 2
            radius: glass.radius + spread
            color: "black"
            opacity: (glass.dark ? 0.16 : 0.08) * (1 - index / 4)
        }
    }

    Rectangle {
        id: body
        anchors.fill: parent
        radius: glass.radius
        color: glass.tint
        border.width: 1
        border.color: Qt.rgba(glass.ink.r, glass.ink.g, glass.ink.b, glass.dark ? 0.10 + glass.energy * 0.08 : 0.14)

        // The sheen: light caught by the upper half of the glass.
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            height: parent.height * 0.55
            radius: glass.radius
            gradient: Gradient {
                GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, glass.dark ? 0.10 + glass.energy * 0.05 : 0.45) }
                GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0) }
            }
        }

        // Accent light pooled inside the bottom edge: a faint glow, no shape of its own.
        Rectangle {
            anchors.fill: parent
            radius: glass.radius
            opacity: 0.6 + glass.energy * 0.4
            gradient: Gradient {
                GradientStop { position: 0.0; color: Qt.alpha(glass.accent, 0) }
                GradientStop { position: 0.5; color: Qt.alpha(glass.accent, 0) }
                GradientStop { position: 1.0; color: Qt.alpha(glass.accent, glass.dark ? 0.10 : 0.07) }
            }
        }
    }

    // The liquid rim: accent light caught along the bottom edge, fading at both ends and
    // spreading under a finger.
    Rectangle {
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 1
        anchors.horizontalCenter: parent.horizontalCenter
        width: Math.max(0, (parent.width - glass.radius * 1.4) * (0.55 + glass.energy * 0.45))
        height: Math.max(1, Math.round(glass.height * 0.035))
        radius: height / 2
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Qt.alpha(glass.accent, 0) }
            GradientStop { position: 0.5; color: Qt.alpha(glass.accent, 0.55 + glass.energy * 0.4) }
            GradientStop { position: 1.0; color: Qt.alpha(glass.accent, 0) }
        }
        Behavior on width { NumberAnimation { duration: Kirigami.Units.longDuration; easing.type: Easing.OutCubic } }
    }

    // The specular rim: a bright line along the top edge, fading at both ends.
    Rectangle {
        anchors.top: parent.top
        anchors.topMargin: 1
        anchors.horizontalCenter: parent.horizontalCenter
        width: Math.max(0, parent.width - glass.radius * 1.6)
        height: 1
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0) }
            GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, (glass.dark ? 0.30 : 0.9) * (0.75 + glass.energy * 0.25)) }
            GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0) }
        }
    }
}
