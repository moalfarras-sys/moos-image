import QtQuick
import QtQuick.Shapes
import org.kde.kirigami as Kirigami

// The MoOS mark inside its glass, the way the boot screen shows it: a dark glass disc, a rim
// lit in the theme's accent and violet, a sheen across its upper half, and a glint that
// travels the rim. The mark itself is the original vector (InstallerMark), revealed once.
//
// When the glass is shown (`alive`: its page is up, the window active) the glint travels the
// rim three times and the disc breathes twice, then it rests: a page left alone does no
// animation work. While the install runs (`sustain`) it keeps moving, because that page is
// showing work in progress. Nothing moves with animations off. `progress` (0..1) draws a
// progress ring on the rim; a negative value hides it. `done` lights the whole rim.
Item {
    id: glass

    required property bool motionAllowed
    property bool alive: false
    property color accent
    property color accent2
    property color ink: "white"
    property color disc: "#0b1424"
    property real progress: -1
    property bool done: false
    property bool sustain: false

    readonly property bool motionEnabled: glass.motionAllowed && Kirigami.Units.longDuration > 1
    // Woken whenever the glass is shown again; cleared when its last glint ends.
    property bool awake: true
    onAliveChanged: { if (alive) awake = true; else breath = 0 }

    property real breath: 0
    readonly property real ring: Math.max(2, width * 0.018)

    implicitWidth: 160
    implicitHeight: 160

    // The soft light the glass throws on the canvas behind it.
    Shape {
        anchors.centerIn: parent
        width: glass.width * 1.6; height: width
        opacity: 0.55 + glass.breath * 0.25 + (glass.done ? 0.25 : 0)
        ShapePath {
            strokeWidth: -1
            strokeColor: "transparent"
            fillGradient: RadialGradient {
                centerX: glass.width * 0.8; centerY: glass.width * 0.8
                focalX: centerX; focalY: centerY
                centerRadius: glass.width * 0.8; focalRadius: 0
                GradientStop { position: 0.30; color: Qt.alpha(glass.accent, 0.30) }
                GradientStop { position: 0.62; color: Qt.alpha(glass.accent2, 0.10) }
                GradientStop { position: 1.0; color: Qt.alpha(glass.accent2, 0) }
            }
            startX: 0; startY: glass.width * 0.8
            PathArc { x: glass.width * 1.6; y: glass.width * 0.8; radiusX: glass.width * 0.8; radiusY: glass.width * 0.8 }
            PathArc { x: 0; y: glass.width * 0.8; radiusX: glass.width * 0.8; radiusY: glass.width * 0.8 }
        }
    }

    // The disc: deep glass, lighter where the light falls on its upper edge.
    Rectangle {
        id: body
        anchors.fill: parent
        radius: width / 2
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.lighter(glass.disc, 1.55) }
            GradientStop { position: 0.5; color: glass.disc }
            GradientStop { position: 1.0; color: Qt.darker(glass.disc, 1.4) }
        }
    }

    // The lit rim: a conical sweep from accent to violet, fading on the far side.
    Shape {
        anchors.fill: parent
        rotation: glass.breath * 18
        ShapePath {
            strokeWidth: -1
            strokeColor: "transparent"
            fillRule: ShapePath.OddEvenFill
            fillGradient: ConicalGradient {
                centerX: glass.width / 2; centerY: glass.height / 2
                angle: 90
                GradientStop { position: 0.00; color: Qt.alpha(glass.accent, 0.95) }
                GradientStop { position: 0.30; color: Qt.alpha(glass.accent2, 0.75) }
                GradientStop { position: 0.55; color: Qt.alpha(glass.accent2, 0.12) }
                GradientStop { position: 0.80; color: Qt.alpha(glass.accent, 0.20) }
                GradientStop { position: 1.00; color: Qt.alpha(glass.accent, 0.95) }
            }
            startX: 0; startY: glass.height / 2
            PathArc { x: glass.width; y: glass.height / 2; radiusX: glass.width / 2; radiusY: glass.height / 2 }
            PathArc { x: 0; y: glass.height / 2; radiusX: glass.width / 2; radiusY: glass.height / 2 }
            PathMove { x: glass.ring; y: glass.height / 2 }
            PathArc { x: glass.width - glass.ring; y: glass.height / 2; radiusX: glass.width / 2 - glass.ring; radiusY: glass.height / 2 - glass.ring }
            PathArc { x: glass.ring; y: glass.height / 2; radiusX: glass.width / 2 - glass.ring; radiusY: glass.height / 2 - glass.ring }
        }
    }

    // The progress ring, on top of the rim; the whole rim when done.
    Shape {
        anchors.fill: parent
        visible: glass.progress >= 0 || glass.done
        ShapePath {
            strokeWidth: glass.ring * 2.2
            strokeColor: glass.accent
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            PathAngleArc {
                centerX: glass.width / 2; centerY: glass.height / 2
                radiusX: glass.width / 2 - glass.ring * 1.1; radiusY: radiusX
                startAngle: -90
                sweepAngle: glass.done ? 359.9 : 360 * Math.max(0, Math.min(1, glass.progress))
                Behavior on sweepAngle { NumberAnimation { duration: glass.motionAllowed ? 600 : 0; easing.type: Easing.OutCubic } }
            }
        }
    }

    InstallerMark {
        anchors.centerIn: parent
        width: glass.width * 0.68; height: width
        motionAllowed: glass.motionAllowed
    }

    // The sheen: light caught by the upper half of the glass, inside its circle.
    Rectangle {
        anchors.fill: parent
        anchors.margins: glass.ring
        radius: width / 2
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.17 + glass.breath * 0.05) }
            GradientStop { position: 0.42; color: Qt.rgba(1, 1, 1, 0.03) }
            GradientStop { position: 0.55; color: Qt.rgba(1, 1, 1, 0) }
        }
    }

    // The glint: a soft point of light that travels the rim (no solid edge of its own).
    Item {
        id: orbit
        anchors.fill: parent
        visible: glint.running
        Shape {
            x: glass.width / 2 - width / 2
            y: glass.ring * 1.1 - height / 2
            width: glass.ring * 9; height: width
            ShapePath {
                strokeWidth: -1
                strokeColor: "transparent"
                fillGradient: RadialGradient {
                    centerX: glass.ring * 4.5; centerY: glass.ring * 4.5
                    focalX: centerX; focalY: centerY
                    centerRadius: glass.ring * 4.5; focalRadius: 0
                    GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.95) }
                    GradientStop { position: 0.22; color: Qt.rgba(1, 1, 1, 0.55) }
                    GradientStop { position: 0.55; color: Qt.alpha(glass.accent, 0.22) }
                    GradientStop { position: 1.0; color: Qt.alpha(glass.accent, 0) }
                }
                startX: 0; startY: glass.ring * 4.5
                PathArc { x: glass.ring * 9; y: glass.ring * 4.5; radiusX: glass.ring * 4.5; radiusY: glass.ring * 4.5 }
                PathArc { x: 0; y: glass.ring * 4.5; radiusX: glass.ring * 4.5; radiusY: glass.ring * 4.5 }
            }
        }
    }

    // Standalone animations with explicit targets end (and report finishing) when their
    // cycles are done; a value source bound to `running` kept going after its last loop.
    SequentialAnimation {
        id: glint
        objectName: "moosGlassGlint"
        running: glass.alive && glass.motionEnabled && (glass.sustain || glass.awake)
        loops: glass.sustain ? Animation.Infinite : 3
        NumberAnimation { target: orbit; property: "rotation"; from: -40; to: 320; duration: 3200; easing.type: Easing.InOutQuad }
        PauseAnimation { duration: 1400 }
        onFinished: if (!glass.sustain) glass.awake = false
    }
    SequentialAnimation {
        objectName: "moosGlassBreath"
        running: glass.alive && glass.motionEnabled && (glass.sustain || glass.awake)
        loops: glass.sustain ? Animation.Infinite : 2
        NumberAnimation { target: glass; property: "breath"; from: 0; to: 1; duration: 2600; easing.type: Easing.InOutSine }
        NumberAnimation { target: glass; property: "breath"; from: 1; to: 0; duration: 2600; easing.type: Easing.InOutSine }
    }
    onAwakeChanged: if (!awake) breath = 0
}
