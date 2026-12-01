import QtQuick

// Reveal the original mark in place. Both layers share one SVG decode;
// the stationary mark needs only the fully revealed layer.
Item {
    id: mark
    required property bool motionAllowed
    property real assembled: 1
    function present() {
        entrance.stop()
        if (visible && motionAllowed) entrance.restart()
        else assembled = 1
    }
    onVisibleChanged: present()
    onMotionAllowedChanged: present()
    Component.onCompleted: present()

    NumberAnimation {
        id: entrance
        target: mark
        property: "assembled"
        from: 0; to: 1
        duration: 760
        easing.type: Easing.OutCubic
    }
    Item {
        anchors.fill: parent
        scale: 0.90 + mark.assembled * 0.10
        rotation: (1 - mark.assembled) * -12
        component MarkFace: Image {
            width: mark.width; height: mark.height
            source: "file:///usr/share/moos/moos-logo.svg"
            sourceSize: Qt.size(Math.round(width * Screen.devicePixelRatio),
                                Math.round(height * Screen.devicePixelRatio))
            fillMode: Image.PreserveAspectFit
            mipmap: true
        }
        MarkFace {
            visible: mark.assembled < 1
            opacity: 0.19
        }
        Item {
            anchors.bottom: parent.bottom
            width: parent.width
            height: parent.height * mark.assembled
            clip: true
            MarkFace { anchors.bottom: parent.bottom }
        }
    }
}
