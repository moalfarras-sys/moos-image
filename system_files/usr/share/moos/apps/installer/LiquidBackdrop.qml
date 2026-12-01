import QtQuick
import QtQuick.Shapes
import org.kde.kirigami as Kirigami

// The installer's canvas: the boot screen's deep glass world, carried on into setup.
//
// A dark vertical field with three soft light pools in the theme's own accent, link and
// visited-link colours. The pools drift once, out and back, when the canvas wakes (setup
// opens, a page changes) and then rest: a page left alone does no animation work. While
// the install runs (`sustain`) they keep drifting, because that page is showing work in
// progress. Nothing moves when animations are off, when the owner says nobody can see it
// (`alive`: the active, visible installer), or under the software renderer, where every
// frame repaints the whole window. Nothing here owns a Timer.
//
// `energy` (0..1) brightens the pools: the progress page raises it as the install advances.
Item {
    id: backdrop

    property color base
    property color accent
    property color second
    property color third
    property bool alive: false
    property bool sustain: false
    property real energy: 0

    readonly property bool motionEnabled: Kirigami.Units.longDuration > 1
    // One more drift for every pool: a person did something.
    function wake() {
        poolA.resting = false
        poolB.resting = false
        poolC.resting = false
    }

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.lighter(backdrop.base, 1.10) }
            GradientStop { position: 0.55; color: backdrop.base }
            GradientStop { position: 1.0; color: Qt.darker(backdrop.base, 1.35) }
        }
    }

    component Pool: Shape {
        id: pool
        property color tint
        property real strength: 0.30
        property real travelX: 0
        property real travelY: 0
        property int period: 40000
        property real homeX: 0
        property real homeY: 0
        property real drift: 0
        property bool resting: false
        x: homeX + travelX * drift
        y: homeY + travelY * drift
        ShapePath {
            strokeWidth: -1
            strokeColor: "transparent"
            fillGradient: RadialGradient {
                centerX: pool.width / 2; centerY: pool.height / 2
                focalX: pool.width / 2; focalY: pool.height / 2
                centerRadius: pool.width / 2; focalRadius: 0
                GradientStop { position: 0.0; color: Qt.alpha(pool.tint, pool.strength * (1 + backdrop.energy * 0.6)) }
                GradientStop { position: 0.45; color: Qt.alpha(pool.tint, pool.strength * 0.42) }
                GradientStop { position: 1.0; color: Qt.alpha(pool.tint, 0) }
            }
            startX: 0; startY: pool.height / 2
            PathArc { x: pool.width; y: pool.height / 2; radiusX: pool.width / 2; radiusY: pool.height / 2 }
            PathArc { x: 0; y: pool.height / 2; radiusX: pool.width / 2; radiusY: pool.height / 2 }
        }
        SequentialAnimation {
            objectName: "moosBackdropDrift"
            running: backdrop.alive && backdrop.motionEnabled && (backdrop.sustain || !pool.resting)
            loops: backdrop.sustain ? Animation.Infinite : 1
            NumberAnimation { target: pool; property: "drift"; from: 0; to: 1; duration: pool.period / 2; easing.type: Easing.InOutSine }
            NumberAnimation { target: pool; property: "drift"; from: 1; to: 0; duration: pool.period / 2; easing.type: Easing.InOutSine }
            onFinished: if (!backdrop.sustain) pool.resting = true
        }
    }

    readonly property real span: Math.max(width, height)

    Pool {
        id: poolA
        tint: backdrop.accent
        width: backdrop.span * 0.95; height: width
        homeX: -width * 0.30; homeY: -height * 0.35
        travelX: backdrop.width * 0.10; travelY: backdrop.height * 0.08
        period: 46000
        strength: 0.30
    }
    Pool {
        id: poolB
        tint: backdrop.second
        width: backdrop.span * 0.85; height: width
        homeX: backdrop.width - width * 0.62; homeY: backdrop.height - height * 0.58
        travelX: -backdrop.width * 0.09; travelY: -backdrop.height * 0.07
        period: 52000
        strength: 0.26
    }
    Pool {
        id: poolC
        tint: backdrop.third
        width: backdrop.span * 0.55; height: width
        homeX: backdrop.width * 0.55 - width / 2; homeY: -height * 0.30
        travelX: -backdrop.width * 0.12; travelY: backdrop.height * 0.10
        period: 38000
        strength: 0.14
    }

    // A quiet vignette keeps the edges deep, so content in the middle carries the light.
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Qt.alpha(Qt.darker(backdrop.base, 1.6), 0.35) }
            GradientStop { position: 0.18; color: Qt.alpha(backdrop.base, 0) }
            GradientStop { position: 0.82; color: Qt.alpha(backdrop.base, 0) }
            GradientStop { position: 1.0; color: Qt.alpha(Qt.darker(backdrop.base, 1.6), 0.35) }
        }
    }
}
