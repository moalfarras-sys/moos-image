// SPDX-License-Identifier: GPL-2.0-or-later
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PC3
import org.moos.ui as MoUI

// An anchored extension of the compact representation. No keyboard activation,
// independent timer, queue, sound, content storage or read-state mutation.
PlasmaCore.Dialog {
    id: preview
    required property var lane
    visualParent: lane
    type: PlasmaCore.Dialog.Notification
    location: lane.location
    hideOnWindowDeactivate: false
    flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
    backgroundHints: PlasmaCore.Dialog.NoBackground
    visible: lane.showing && lane.visible && lane.allowed && lane.samePanel
    readonly property var notice: lane.notice
    readonly property color accent: Kirigami.Theme.highlightColor
    function arrive() {
        unfold.stop();
        body.scale = 1;
        body.opacity = 1;
        if (visible && lane.motion && notice) unfold.restart();
    }
    onVisibleChanged: arrive()
    onNoticeChanged: if (visible) arrive()
    readonly property Connections motionWatch: Connections {
        target: preview.lane
        function onMotionChanged() { if (!preview.lane.motion) preview.arrive(); }
    }
    readonly property ParallelAnimation opening: ParallelAnimation {
        id: unfold
        NumberAnimation {
            target: body; property: "scale"; from: 0.88; to: 1
            duration: MoUI.Tokens.motionEmphasis; easing.type: Easing.OutCubic
        }
        NumberAnimation {
            target: body; property: "opacity"; from: 0.25; to: 1
            duration: MoUI.Tokens.motionPress
        }
    }
    mainItem: Item {
        width: Math.min(364, Math.max(220, preview.lane.Screen.width - 40))
        height: content.implicitHeight + 36
        Rectangle {
            id: body
            anchors.fill: parent
            anchors.topMargin: 3
            anchors.bottomMargin: 5
            transformOrigin: preview.location === PlasmaCore.Types.TopEdge ? Item.Top : Item.Bottom
            radius: 24
            color: Qt.alpha(Kirigami.Theme.backgroundColor, 0.98)
            border.color: Qt.alpha(preview.accent, 0.65)
            border.width: 1
            Rectangle {
                anchors.fill: parent
                anchors.margins: 1
                radius: body.radius - 1
                gradient: Gradient {
                    GradientStop { position: 0; color: Qt.alpha(preview.accent, 0.14) }
                    GradientStop { position: 1; color: Qt.alpha(preview.accent, 0.02) }
                }
            }
            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                property var captured: null
                onPressed: captured = preview.notice
                onClicked: if (captured && captured === preview.notice) preview.lane.reveal()
            }
            ColumnLayout {
                id: content
                anchors.left: parent.left; anchors.right: parent.right
                anchors.leftMargin: 18; anchors.rightMargin: 18
                y: 10
                spacing: 2
                LayoutMirroring.enabled: preview.lane.rtl
                LayoutMirroring.childrenInherit: true
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Rectangle {
                        Layout.preferredWidth: 34; Layout.preferredHeight: 34
                        radius: 12
                        color: Qt.alpha(preview.accent, 0.18)
                        Kirigami.Icon {
                            anchors.centerIn: parent
                            width: 21; height: 21
                            source: preview.lane.useAppIcon ? preview.lane.iconName : "moos-notification-symbolic"
                            fallback: "moos-notification-symbolic"
                            color: preview.accent
                        }
                    }
                    PC3.Label {
                        Layout.fillWidth: true
                        text: preview.notice?.applicationName || MoUI.Locale.local("إشعار", "Notification")
                        textFormat: Text.PlainText
                        font.weight: Font.DemiBold
                        elide: Text.ElideRight
                    }
                    PC3.ToolButton {
                        visible: preview.lane.canRead
                        implicitHeight: 44
                        text: MoUI.Locale.local("السجلّ", "History")
                        icon.name: "moos-notification-symbolic"
                        property var captured: null
                        onPressed: captured = preview.notice
                        onClicked: if (captured && captured === preview.notice) preview.lane.reveal()
                    }
                    PC3.ToolButton {
                        implicitWidth: 44; implicitHeight: 44
                        Accessible.name: MoUI.Locale.local("إخفاء المعاينة", "Hide preview")
                        icon.name: "moos-close-symbolic"
                        property var captured: null
                        onPressed: captured = preview.notice
                        onClicked: if (captured && captured === preview.notice) captured.expired()
                    }
                }
                PC3.Label {
                    Layout.fillWidth: true
                    text: preview.lane.title
                    font.pixelSize: 18; font.weight: Font.DemiBold
                    textFormat: Text.PlainText
                    maximumLineCount: 2
                    wrapMode: Text.Wrap
                    elide: Text.ElideRight
                }
                PC3.Label {
                    Layout.fillWidth: true
                    text: preview.notice?.body || ""
                    visible: text.length > 0
                    textFormat: Text.StyledText
                    font.pixelSize: 15
                    wrapMode: Text.Wrap
                    maximumLineCount: 3
                    elide: Text.ElideRight
                    onLinkActivated: preview.lane.reveal()
                }
            }
            Rectangle {
                visible: preview.lane.remaining > 0
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 6
                height: 3; radius: 1.5
                width: (body.width - 50) * preview.lane.remaining
                color: preview.accent
            }
        }
    }
}
