// SPDX-License-Identifier: GPL-2.0-or-later
// A view onto Plasma history, never a cache of private message bodies.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as Controls
import org.kde.plasma.components as PC3
import org.kde.kirigami as Kirigami
import org.kde.notificationmanager as Manager
import org.moos.ui as MoUI

Item {
    id: history
    readonly property bool rtl: MoUI.Locale.rtl
    LayoutMirroring.enabled: rtl
    LayoutMirroring.childrenInherit: true
    Manager.Settings { id: settings }
    Manager.Notifications {
        id: notices
        groupMode: Manager.Notifications.GroupDisabled
        sortMode: Manager.Notifications.SortByDate
        showExpired: true
        showDismissed: true
        showJobs: settings.jobsInNotifications
        blacklistedDesktopEntries: settings.historyBlacklistedApplications
        blacklistedNotifyRcNames: settings.historyBlacklistedServices
        urgencies: Manager.Notifications.CriticalUrgency | Manager.Notifications.NormalUrgency
            | (settings.lowPriorityHistory ? Manager.Notifications.LowUrgency : 0)
    }
    Column {
        visible: !list.count
        anchors.centerIn: parent
        spacing: 10
        Kirigami.Icon {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 36; height: 36
            source: "moos-notification-symbolic"
            color: Kirigami.Theme.highlightColor
        }
        PC3.Label {
            text: Manager.Server.valid ? MoUI.Locale.local("لا توجد إشعارات", "No notifications")
                : MoUI.Locale.local("الإشعارات غير متاحة", "Notifications unavailable")
        }
    }
    ListView {
        id: list
        anchors.fill: parent
        model: notices
        spacing: 10
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        keyNavigationEnabled: true
        activeFocusOnTab: true
        Controls.ScrollBar.vertical: Controls.ScrollBar {}
        delegate: Rectangle {
            id: card
            required property var model
            required property int index
            width: list.width - 16
            x: history.rtl ? 16 : 0
            height: content.implicitHeight + 24
            radius: 18
            color: Qt.alpha(Kirigami.Theme.textColor, 0.052)
            border.width: 1
            border.color: card.ListView.isCurrentItem && list.activeFocus
                ? Kirigami.Theme.highlightColor : Qt.alpha(Kirigami.Theme.textColor, 0.085)
            ColumnLayout {
                id: content
                anchors.left: parent.left; anchors.right: parent.right
                anchors.margins: 16
                y: 12
                spacing: 4
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 9
                    Kirigami.Icon {
                        Layout.preferredWidth: 24; Layout.preferredHeight: 24
                        source: /^[A-Za-z0-9._-]{1,128}$/.test(card.model.applicationIconName || "")
                            ? card.model.applicationIconName : "moos-notification-symbolic"
                        fallback: "moos-notification-symbolic"
                    }
                    PC3.Label {
                        Layout.fillWidth: true
                        text: card.model.applicationName || ""
                        textFormat: Text.PlainText
                        font.weight: Font.DemiBold
                        elide: Text.ElideRight
                    }
                    PC3.Label {
                        text: Qt.formatTime(card.model.created, "HH:mm")
                        font.pixelSize: 13
                        opacity: MoUI.Tokens.mutedOpacity
                    }
                    PC3.ToolButton {
                        visible: card.model.closable === true
                        implicitWidth: 44; implicitHeight: 44
                        icon.name: "moos-close-symbolic"
                        Accessible.name: MoUI.Locale.local("إغلاق الإشعار", "Dismiss notification")
                        property string captured: ""
                        onPressed: captured = card.model.notificationId
                        onClicked: {
                            if (captured && captured === card.model.notificationId)
                                notices.close(notices.index(card.index, 0));
                        }
                    }
                }
                PC3.Label {
                    Layout.fillWidth: true
                    text: card.model.summary || ""
                    textFormat: Text.PlainText
                    font.pixelSize: 17; font.weight: Font.DemiBold
                    wrapMode: Text.Wrap
                }
                PC3.Label {
                    Layout.fillWidth: true
                    visible: text.length > 0
                    text: card.model.body || ""
                    textFormat: Text.StyledText
                    wrapMode: Text.Wrap
                    onLinkActivated: link => Qt.openUrlExternally(link)
                }
                PC3.ProgressBar {
                    Layout.fillWidth: true
                    visible: card.model.type === Manager.Notifications.JobType
                    from: 0; to: 100; value: card.model.percentage || 0
                }
                PC3.Button {
                    visible: card.model.hasDefaultAction === true
                    Layout.minimumHeight: 48
                    Layout.maximumWidth: content.width
                    text: card.model.defaultActionLabel || MoUI.Locale.local("فتح", "Open")
                    onClicked: notices.invokeDefaultAction(notices.index(card.index, 0),
                        card.model.resident ? Manager.Notifications.None : Manager.Notifications.Close)
                }
            }
        }
    }
}
