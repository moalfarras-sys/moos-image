pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3
import org.kde.plasma.workspace.dbus as DBus
import org.kde.plasma.workspace.keyboardlayout as Keyboards
import org.moos.ui as MoUI
import org.moos.keyboard as MoKeyboard

ColumnLayout {
    id: tools
    required property bool rtl
    readonly property bool sessionToolsEnabled: !MoKeyboard.PanelState.locked && !MoKeyboard.PanelState.greeter
    signal back()
    spacing: MoUI.Tokens.space3
    LayoutMirroring.enabled: false
    LayoutMirroring.childrenInherit: true

    function focusBack() { backButton.forceActiveFocus(Qt.TabFocusReason); }
    Keys.onEscapePressed: event => { tools.back(); event.accepted = true; }

    RowLayout {
        Layout.fillWidth: true
        layoutDirection: tools.rtl ? Qt.RightToLeft : Qt.LeftToRight
        spacing: MoUI.Tokens.space3

        PC3.ToolButton {
            id: backButton
            objectName: "islandDeviceToolsBack"
            Layout.minimumWidth: MoUI.Tokens.targetComfortable
            Layout.minimumHeight: MoUI.Tokens.targetComfortable
            icon.name: tools.rtl ? "go-next-symbolic" : "go-previous-symbolic"
            text: tools.rtl ? "رجوع" : "Back"
            display: PC3.AbstractButton.IconOnly
            PC3.ToolTip.text: text
            PC3.ToolTip.visible: hovered
            PC3.ToolTip.delay: Kirigami.Units.toolTipDelay
            onClicked: tools.back()
            Keys.onReturnPressed: event => { if (!event.isAutoRepeat) clicked(); event.accepted = true; }
            Keys.onEnterPressed: event => { if (!event.isAutoRepeat) clicked(); event.accepted = true; }
        }

        PC3.Label {
            Layout.fillWidth: true
            text: tools.rtl ? "شريط اللمس" : "Touch Bar"
            font.pixelSize: MoUI.Tokens.typeTitle
            font.weight: Font.DemiBold
            horizontalAlignment: tools.rtl ? Text.AlignRight : Text.AlignLeft
            wrapMode: Text.Wrap
        }
    }

    MoKeyboard.SystemStrip {
        enabled: tools.sessionToolsEnabled
        Layout.fillWidth: true
        Layout.preferredHeight: implicitHeight
        rtl: tools.rtl
        language: tools.rtl ? "ar" : "en"
    }

    Keyboards.KeyboardLayout { id: layouts }
    GridLayout {
        Layout.fillWidth: true
        columns: tools.width >= 320 ? 2 : 1
        layoutDirection: tools.rtl ? Qt.RightToLeft : Qt.LeftToRight
        columnSpacing: MoUI.Tokens.space2
        rowSpacing: MoUI.Tokens.space2

        PC3.Button {
            id: emoji
            objectName: "islandTouchBarEmoji"
            Layout.fillWidth: true
            Layout.minimumHeight: MoUI.Tokens.targetComfortable
            icon.name: "preferences-desktop-emoticons"
            text: pending ? (tools.rtl ? "جارٍ الفتح…" : "Opening…")
                         : failed ? (tools.rtl ? "إعادة المحاولة" : "Try again")
                         : (tools.rtl ? "الرموز التعبيرية" : "Emoji")
            property bool pending: false
            property bool failed: false
            property int requestId: 0
            Timer {
                id: launchDeadline
                interval: 4000
                onTriggered: emoji.finish(emoji.requestId, false)
            }
            function finish(request, ok) {
                if (!pending || request !== requestId) return
                launchDeadline.stop()
                failed = !ok
                pending = false
            }
            enabled: tools.sessionToolsEnabled && !pending
            onClicked: {
                if (!enabled || !visible || pending) return
                const request = ++requestId
                // Keep Escape within the tools page while the launcher button is disabled.
                tools.focusBack()
                pending = true
                failed = false
                launchDeadline.restart()
                DBus.SessionBus.asyncCall({
                    service: "org.kde.kglobalaccel", path: "/component/org_kde_plasma_emojier_desktop",
                    iface: "org.kde.kglobalaccel.Component", member: "invokeShortcut",
                    signature: "(s)", arguments: ["_launch"]
                }, reply => { if (emoji) emoji.finish(request, !reply.isError) },
                   _error => { if (emoji) emoji.finish(request, false) })
            }
            Keys.onReturnPressed: event => { if (!event.isAutoRepeat) clicked(); event.accepted = true; }
            Keys.onEnterPressed: event => { if (!event.isAutoRepeat) clicked(); event.accepted = true; }
        }

        PC3.Button {
            objectName: "islandTouchBarLayout"
            Layout.fillWidth: true
            Layout.minimumHeight: MoUI.Tokens.targetComfortable
            visible: layouts.layoutsList.length > 1
            enabled: visible && tools.sessionToolsEnabled
            readonly property var current: layouts.layoutsList[layouts.layout]
            text: (tools.rtl ? "لغة الإدخال · " : "Layout · ")
                  + (current?.displayName || current?.shortName || "")
            Accessible.name: (tools.rtl ? "تبديل لغة الإدخال، " : "Switch input layout, ")
                             + (current?.longName || text)
            icon.name: "input-keyboard"
            onClicked: if (enabled && visible) layouts.switchToNextLayout()
            Keys.onReturnPressed: event => { if (!event.isAutoRepeat) clicked(); event.accepted = true; }
            Keys.onEnterPressed: event => { if (!event.isAutoRepeat) clicked(); event.accepted = true; }
        }
    }
}
