// SPDX-License-Identifier: GPL-2.0-or-later
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import org.kde.kirigami as Kirigami
import org.moos.ui as MoUI

Rectangle {
    id: rail
    required property var controller
    readonly property bool rtl: controller.rtl
    readonly property bool activity: controller.selectedDetailContext !== ""
    readonly property string page: controller.contextPage ? (activity ? "context" : "search") : controller.popupPage
    readonly property int duration: controller.motionGeometry
    readonly property int count: activity ? 5 : 4
    readonly property real cell: (width - 8) / count
    readonly property var pages: [
        ["search", "moos-search-symbolic", controller.local("البحث","Search")],
        ["history", "moos-notification-symbolic", controller.local("التنبيهات","Alerts")],
        ["voice", "moos-microphone-symbolic", controller.local("ميرا","Mira")],
        ["tools", "moos-system-symbolic", controller.local("الأدوات","Tools")],
        ["context", controller.contextIcon, controller.local("النشاط","Activity")]
    ]
    function start(index) { return 4 + cell * (rtl ? count - 1 - index : index); }
    implicitHeight: 60
    radius: 19
    color: Qt.alpha(Kirigami.Theme.textColor, 0.045)
    border.width: 1
    border.color: Qt.alpha(Kirigami.Theme.textColor, 0.08)
    LayoutMirroring.enabled: false
    LayoutMirroring.childrenInherit: true
    Rectangle {
        id: selection
        y: 4; height: rail.height - 8
        width: rail.cell
        x: rail.start(Math.max(0, rail.pages.findIndex(p => p[0] === rail.page)))
        radius: 15
        color: Kirigami.Theme.highlightColor
        Behavior on x {
            enabled: rail.visible && rail.controller.expanded && rail.controller.motionEnabled
            NumberAnimation { duration: rail.duration; easing.type: Easing.OutCubic }
        }
        Rectangle {
            anchors.fill: parent
            radius: parent.radius
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.alpha(Kirigami.Theme.highlightedTextColor, 0.065) }
                GradientStop { position: 1; color: "transparent" }
            }
        }
    }
    Repeater {
        model: rail.count
        Controls.AbstractButton {
            id: tab
            required property int index
            readonly property var info: rail.pages[index]
            readonly property bool selected: rail.page === info[0]
            readonly property color ink: selected ? Kirigami.Theme.highlightedTextColor : Kirigami.Theme.textColor
            x: rail.start(index)
            y: 4
            height: rail.height - 8
            width: rail.cell
            hoverEnabled: true
            focusPolicy: Qt.StrongFocus
            objectName: "islandPage_" + info[0]
            text: info[2]
            Accessible.name: text
            Accessible.role: Accessible.PageTab
            Accessible.selected: selected
            onClicked: {
                if (info[0] === "voice") rail.controller.openVoicePane();
                else if (info[0] === "tools") rail.controller.openDeviceTools(tab);
                else rail.controller.openPopupPage(info[0]);
            }
            Keys.onReturnPressed: event => { if (!event.isAutoRepeat) clicked(); event.accepted = true; }
            Keys.onEnterPressed: event => { if (!event.isAutoRepeat) clicked(); event.accepted = true; }
            background: Rectangle {
                radius: 15
                color: Qt.alpha(tab.ink, tab.down ? 0.12 : tab.hovered ? 0.065 : 0)
                border.color: tab.visualFocus ? tab.ink : "transparent"
                border.width: 2
            }
            contentItem: Item {
                scale: tab.down ? 0.93 : 1
                Behavior on scale { NumberAnimation { duration: rail.controller.motionFast } }
                Kirigami.Icon {
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: 5
                    width: 19; height: 19
                    color: tab.ink
                    source: tab.info[1]
                    fallback: "moos-spark-symbolic"
                }
                Text {
                    anchors.left: parent.left; anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    height: 27
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    text: tab.text
                    font.pixelSize: 13
                    font.weight: tab.selected ? Font.DemiBold : Font.Medium
                    fontSizeMode: Text.Fit
                    minimumPixelSize: 11
                    color: tab.ink
                }
            }
        }
    }
}
