// SPDX-License-Identifier: GPL-2.0-or-later
// Loaded only in the panel, after Plasma has loaded its embedded notification
// module. Consume the popup delegates it has already admitted, never history.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Window
import org.kde.kirigami as Kirigami
import org.kde.notificationmanager as Manager
import plasma.applet.org.kde.plasma.notifications as Native
import org.moos.ui as MoUI

Item {
    id: lane
    property bool allowed: false
    property int location: 0
    property bool safety: false
    property bool previewEnabled: false
    Loader {
        id: previewHost
        active: lane.previewEnabled
        sourceComponent: IslandPreview { lane: previewHost.parent }
    }
    property bool expanded: false
    property bool historyOpen: false
    signal historyRequested()
    property bool occupied: false
    property bool rtl: false
    readonly property bool narrow: width < 130
    readonly property string iconName: notice?.applicationIconName || notice?.iconName || ""
    readonly property bool useAppIcon: !narrow && /^[a-zA-Z0-9._-]{1,128}$/.test(iconName)
    // Bound repaints on high-refresh screens. Plasma owns the deadline.
    readonly property real remaining: showing && notice.showPopupTimeout && motion
        && notice.effectiveTimeout > 0
        ? Math.max(0, Math.min(1, Math.ceil(60 * notice.modelInterface.remainingTime / notice.effectiveTimeout) / 60)) : 0
    readonly property var owner: Native.Globals
    readonly property bool samePanel: !!owner.visualParent && !!Window.window
        && Window.window.visible && owner.visualParent.Window.window === Window.window
    readonly property bool motion: Kirigami.Units.longDuration > 1
    property var cards: []
    readonly property var presented: cards.filter(card => card && card.admitted && !card.seenInHistory)
    // A quick open/close must not replay a card whose native timer still runs.
    onHistoryOpenChanged: {
        if (historyOpen) {
            for (const card of cards) {
                if (card.admitted && inHistory(card.notice)) card.seenInHistory = true;
            }
        }
    }
    readonly property var current: presented.length ? presented[presented.length - 1] : null
    readonly property var notice: current?.notice ?? null
    readonly property bool showing: !!notice && !expanded
    readonly property string title: notice ? notice.summary.trim().replace(/\s+/g, " ") : ""
    readonly property bool canRead: !!notice && inHistory(notice)
    readonly property string detail: notice ? notice.applicationName + " · "
        + MoUI.Locale.local("اضغط لعرض التفاصيل", "Press for details") : ""

    function inHistory(item) {
        const settings = owner.notificationSettings;
        return !!settings && !item.isTransient
            && (item.urgency !== Manager.Notifications.LowUrgency || settings.lowPriorityHistory)
            && !settings.historyBlacklistedApplications.includes(item.desktopEntry)
            && !settings.historyBlacklistedServices.includes(item.notifyRcName);
    }
    function reveal() {
        if (!current) return;
        // A popup-only message has no row to open. Give it back to Plasma.
        if (canRead) historyRequested();
        else current.released = true;
    }

    // One short-lived binding per native window. Leave persistent, interactive
    // and high-priority cards in Plasma. Specifically, never simulate an action,
    // start a second timeout, replay sound or change history/read state.
    Component {
        id: cardBinding
        QtObject {
            id: card
            required property var notice
            property bool released: false
            property bool seenInHistory: false
            readonly property bool admitted: eligible && !released
            readonly property bool eligible: !!notice && lane.allowed && lane.samePanel
                && lane.visible && lane.width >= 80 && lane.height >= 24
                && !lane.owner.inhibited && notice.moosNativeVisible === true
                && notice.type === Manager.Notifications.NotificationType
                && (notice.urgency === Manager.Notifications.NormalUrgency
                    || notice.urgency === Manager.Notifications.LowUrgency)
                && notice.effectiveTimeout > 0 && !notice.resident
                && !notice.hasReplyAction && !notice.configureActionLabel && !notice.actionLabels.length && !notice.urls.length
                && !!notice.summary.trim()
                && !lane.owner.isRepresentedByCenter(notice.notificationId)
            // Share the existing presentation-only suppression hook. Its original
            // binding is restored on release, including a concurrently open center.
            // A card returned to its original window must never be taken back
            // mid-interaction (for example after a replacement adds actions).
            onEligibleChanged: if (!eligible) released = true
            readonly property Binding presentation: Binding {
                target: card.notice
                property: "moosCenterHistoryVisible"
                when: card.admitted
                value: true
                restoreMode: Binding.RestoreBindingOrValue
            }
        }
    }

    Connections {
        target: lane.owner.popupInstantiator
        function onObjectAdded(index, object) {
            if (!lane.samePanel || !lane.allowed || lane.occupied || !object
                    || (lane.expanded && !(lane.historyOpen && lane.inHistory(object)))
                    || typeof object.moosCenterHistoryVisible !== "boolean") return;
            const card = cardBinding.createObject(lane, {notice: object, seenInHistory: lane.historyOpen});
            if (!card) return;
            if (card.admitted) lane.cards = lane.cards.concat([card]);
            else card.destroy();
        }
        function onObjectRemoved(index, object) {
            const removed = lane.cards.filter(card => !card.notice || card.notice === object);
            lane.cards = lane.cards.filter(card => card.notice && card.notice !== object);
            for (const card of removed) {
                card.released = true;
                card.destroy();
            }
        }
    }

    onCurrentChanged: {
        if (current && motion && !safety && !expanded) entrance.restart();
    }
    function settle() {
        entrance.stop();
        face.opacity = 1;
        slide.y = 0;
        emblem.scale = 1;
    }
    onMotionChanged: if (!motion) settle()
    onShowingChanged: if (!showing) settle()
    ParallelAnimation {
        id: entrance
        NumberAnimation {
            target: face; property: "opacity"; from: 0.25; to: 1
            duration: MoUI.Tokens.motionPress
        }
        NumberAnimation {
            target: slide; property: "y"; from: 6; to: 0
            duration: MoUI.Tokens.motionGeometry; easing.type: Easing.OutCubic
        }
        NumberAnimation {
            target: emblem; property: "scale"; from: 0.65; to: 1
            duration: MoUI.Tokens.motionEmphasis; easing.type: Easing.OutBack
        }
    }

    Rectangle {
        id: face
        visible: lane.showing && !lane.safety
        anchors.fill: parent
        radius: height / 2
        antialiasing: true
        border.width: 1
        border.color: Qt.alpha(Kirigami.Theme.highlightColor, 0.52)
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.alpha(Kirigami.Theme.highlightColor, 0.23) }
            GradientStop { position: 1; color: Qt.alpha(Kirigami.Theme.highlightColor, 0.065) }
        }
        transform: Translate { id: slide }

        Rectangle {
            id: emblem
            width: Math.min(lane.narrow ? 18 : 24, face.height - 4)
            height: width
            radius: width / 2
            x: lane.rtl ? face.width - width - 5 : 5
            anchors.verticalCenter: parent.verticalCenter
            color: lane.useAppIcon && lane.presented.length < 2
                ? Qt.alpha(Kirigami.Theme.highlightColor, 0.18) : Kirigami.Theme.highlightColor
            Kirigami.Icon {
                anchors.centerIn: parent
                width: lane.narrow ? 13 : 17; height: width
                visible: lane.presented.length < 2
                source: lane.useAppIcon ? lane.iconName : "moos-notification-symbolic"
                fallback: "moos-notification-symbolic"
                color: lane.useAppIcon ? Kirigami.Theme.textColor : Kirigami.Theme.highlightedTextColor
            }
            Text {
                anchors.centerIn: parent
                visible: lane.presented.length > 1
                text: lane.presented.length > 9 ? "9+" : String(lane.presented.length)
                font.pixelSize: 12; font.weight: Font.Bold
                color: Kirigami.Theme.highlightedTextColor
            }
        }
        Text {
            objectName: "islandNoticeCaption"
            anchors.fill: parent
            anchors.leftMargin: lane.rtl ? 9 : emblem.width + 9
            anchors.rightMargin: lane.rtl ? emblem.width + 9 : 9
            horizontalAlignment: lane.rtl ? Text.AlignRight : Text.AlignLeft
            verticalAlignment: Text.AlignVCenter
            text: lane.title
            textFormat: Text.PlainText
            elide: Text.ElideRight
            wrapMode: Text.NoWrap
            maximumLineCount: 1
            font.pixelSize: MoUI.Tokens.typeSecondary
            fontSizeMode: Text.VerticalFit
            minimumPixelSize: 12
            font.weight: Font.DemiBold
            color: Kirigami.Theme.textColor
        }
        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            property var pressedCard: null
            onPressed: pressedCard = lane.current
            onClicked: if (pressedCard === lane.current) lane.reveal()
        }
    }
}
