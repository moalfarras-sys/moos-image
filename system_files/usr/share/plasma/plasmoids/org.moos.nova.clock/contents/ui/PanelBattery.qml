// SPDX-License-Identifier: GPL-2.0-or-later
// Native aggregate only. A headset or a mouse must not create a laptop gauge.
import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.plasma.private.battery as Power
import org.moos.ui as MoUI

MouseArea {
    id: gauge
    Power.BatteryControlModel { id: battery }
    readonly property int level: battery.percent
    readonly property bool charging: battery.state === Power.BatteryControlModel.Charging
    readonly property bool available: battery.hasInternalBatteries && battery.hasCumulative
        && level >= 0 && level <= 100
    readonly property color ink: charging ? Kirigami.Theme.positiveTextColor
        : level <= 10 ? Kirigami.Theme.negativeTextColor
        : level <= 20 ? Kirigami.Theme.neutralTextColor : Kirigami.Theme.highlightColor
    readonly property string description: !available ? "" :
        MoUI.Locale.local("البطارية ", "Battery ") + level + "%"
        + (charging ? MoUI.Locale.local(" · قيد الشحن", " · Charging") : "")
        + MoUI.Locale.local(" · إدارة الطاقة", " · Power Management")
    visible: available
    enabled: visible
    activeFocusOnTab: true
    hoverEnabled: true
    cursorShape: Qt.PointingHandCursor
    Accessible.role: Accessible.Button
    Accessible.name: description
    Accessible.pressed: pressed
    Accessible.onPressAction: openPower()
    onClicked: openPower()
    Keys.onPressed: event => {
        if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space) {
            event.accepted = true;
            if (!event.isAutoRepeat) gauge.openPower();
        }
    }

    function openPower() {
        if (enabled && available)
            Qt.openUrlExternally("moos://settings/energy");
    }

    Rectangle {
        anchors.fill: parent
        anchors.leftMargin: -3
        anchors.rightMargin: -3
        radius: 8
        color: Qt.alpha(Kirigami.Theme.highlightColor, gauge.pressed ? 0.18 : gauge.containsMouse ? 0.10 : 0)
        border.width: gauge.activeFocus ? 2 : 0
        border.color: Kirigami.Theme.highlightColor
    }
    implicitHeight: 28
    implicitWidth: 31 + Math.ceil(digits.advanceWidth)
    TextMetrics { id: digits; font: number.font; text: "100%" }

    // Always read the number in the same direction as the digital clock.
    Text {
        id: number
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        width: Math.ceil(digits.advanceWidth)
        horizontalAlignment: Text.AlignRight
        text: gauge.level + "%"
        textFormat: Text.PlainText
        color: Kirigami.Theme.textColor
        font.family: "Meyar Sans"
        font.pixelSize: 14
        font.weight: Font.DemiBold
        font.features: ({ "tnum": 1 })
    }
    Rectangle {
        id: caseOutline
        anchors.right: parent.right
        anchors.rightMargin: 3
        anchors.verticalCenter: parent.verticalCenter
        width: 23; height: 14; radius: 4
        border.width: 1
        border.color: Qt.alpha(Kirigami.Theme.textColor, 0.72)
        color: Qt.alpha(Kirigami.Theme.textColor, 0.06)
        Rectangle {
            anchors.left: parent.right
            anchors.leftMargin: 1
            anchors.verticalCenter: parent.verticalCenter
            width: 2; height: 6; radius: 1
            color: caseOutline.border.color
        }
        Rectangle {
            x: 2; y: 2
            height: 10; radius: 2
            width: gauge.available ? 19 * gauge.level / 100 : 0
            color: gauge.ink
            Behavior on width {
                enabled: gauge.visible && Kirigami.Units.longDuration > 1
                NumberAnimation { duration: MoUI.Tokens.motionGeometry; easing.type: Easing.OutCubic }
            }
        }
        Canvas {
            anchors.centerIn: parent
            width: 12; height: 16
            visible: gauge.charging
            readonly property color edge: Kirigami.Theme.backgroundColor
            readonly property color fill: Kirigami.Theme.textColor
            onEdgeChanged: requestPaint()
            onFillChanged: requestPaint()
            onPaint: {
                const c = getContext("2d");
                c.clearRect(0, 0, width, height);
                c.beginPath();
                c.moveTo(7.5, 1); c.lineTo(1.5, 9); c.lineTo(5.5, 9);
                c.lineTo(4.5, 15); c.lineTo(10.5, 7); c.lineTo(6.5, 7);
                c.closePath();
                c.lineJoin = "round";
                c.strokeStyle = edge; c.lineWidth = 2.5; c.stroke();
                c.fillStyle = fill; c.fill();
            }
        }
    }
}
