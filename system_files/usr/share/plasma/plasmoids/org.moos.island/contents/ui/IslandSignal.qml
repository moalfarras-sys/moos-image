// SPDX-License-Identifier: GPL-2.0-or-later
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3
import org.moos.ui as MoUI

// The rings settle once per event. No sampling, shader or idle frame clock.
Rectangle {
    id: tile
    required property string title
    required property string subtitle
    required property string symbol
    required property string category
    required property color accent
    required property bool rtl
    required property bool motion
    property string source: ""
    property bool playing: false
    signal artworkFailed()
    readonly property int diameter: width < 360 ? 64 : 84
    implicitHeight: Math.max(diameter + 26, labels.implicitHeight + 24)
    Layout.fillWidth: true
    LayoutMirroring.enabled: false
    LayoutMirroring.childrenInherit: true
    radius: 24
    border.width: 1
    border.color: Qt.alpha(accent, 0.32)
    gradient: Gradient {
        orientation: Gradient.Horizontal
        GradientStop { position: 0; color: Qt.alpha(tile.accent, tile.rtl ? 0.045 : 0.24) }
        GradientStop { position: 1; color: Qt.alpha(tile.accent, tile.rtl ? 0.24 : 0.045) }
    }
    function settle() {
        bloom.stop();
        orb.scale = 1;
        if (visible && motion) bloom.start();
    }
    onTitleChanged: settle()
    onVisibleChanged: settle()
    onMotionChanged: if (!motion) settle()
    onPlayingChanged: settle()
    NumberAnimation {
        id: bloom
        target: orb; property: "scale"; from: 0.66; to: 1
        duration: MoUI.Tokens.motionEmphasis
        easing.type: Easing.OutBack
    }
    Item {
        id: orb
        width: tile.diameter; height: width
        x: tile.rtl ? tile.width - width - 16 : 16
        anchors.verticalCenter: parent.verticalCenter
        Repeater {
            model: 3
            Rectangle {
                required property int index
                anchors.centerIn: parent
                width: orb.width - index * 10
                height: width
                radius: width / 2
                color: Qt.alpha(tile.accent, 0.045 + 0.042 * index)
                border.width: 1
                border.color: Qt.alpha(tile.accent, 0.24 + 0.09 * index)
            }
        }
        Kirigami.ShadowedImage {
            id: cover
            anchors.centerIn: parent
            width: parent.width - 10; height: width
            radius: width * 0.33
            source: tile.source
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            sourceSize.width: Math.ceil(width * Screen.devicePixelRatio)
            visible: tile.source.length > 0 && status === Image.Ready
            onStatusChanged: if (status === Image.Error) tile.artworkFailed()
        }
        Kirigami.Icon {
            anchors.centerIn: parent
            width: parent.width * 0.48; height: width
            visible: !cover.visible
            source: tile.symbol
            color: Kirigami.Theme.textColor
            fallback: "applications-multimedia-symbolic"
        }
    }
    Column {
        id: labels
        x: tile.rtl ? 16 : tile.diameter + 48
        width: Math.max(1, tile.width - tile.diameter - 64)
        anchors.verticalCenter: parent.verticalCenter
        spacing: 2
        Row {
            layoutDirection: tile.rtl ? Qt.RightToLeft : Qt.LeftToRight
            width: parent.width
            spacing: 8
            Row {
                height: categoryLabel.height
                spacing: 2
                Repeater {
                    model: 5
                    Rectangle {
                        required property int index
                        anchors.verticalCenter: parent.verticalCenter
                        width: 3
                        radius: 1.5
                        height: tile.playing ? [6, 14, 9, 17, 7][index] : [4, 7, 11, 7, 4][index]
                        color: tile.accent
                        Behavior on height {
                            enabled: tile.motion
                            NumberAnimation { duration: MoUI.Tokens.motionGeometry; easing.type: Easing.OutCubic }
                        }
                    }
                }
            }
            PC3.Label {
                id: categoryLabel
                width: Math.max(0, labels.width - 32)
                text: tile.category
                textFormat: Text.PlainText
                elide: Text.ElideRight
                horizontalAlignment: tile.rtl ? Text.AlignRight : Text.AlignLeft
                font.pixelSize: 13; font.weight: Font.DemiBold
            }
        }
        PC3.Label {
            width: parent.width
            text: tile.title
            textFormat: Text.PlainText
            font.pixelSize: 19; font.weight: Font.Bold
            wrapMode: Text.Wrap
            maximumLineCount: 2
            elide: Text.ElideRight
            horizontalAlignment: tile.rtl ? Text.AlignRight : Text.AlignLeft
        }
        PC3.Label {
            visible: text.length > 0
            width: parent.width
            text: tile.subtitle
            textFormat: Text.PlainText
            opacity: MoUI.Tokens.mutedOpacity
            font.pixelSize: 14
            wrapMode: Text.Wrap
            maximumLineCount: 2
            elide: Text.ElideRight
            horizontalAlignment: tile.rtl ? Text.AlignRight : Text.AlignLeft
        }
    }
}
