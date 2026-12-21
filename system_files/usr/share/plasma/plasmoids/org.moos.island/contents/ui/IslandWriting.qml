// SPDX-License-Identifier: GPL-2.0-or-later
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as PC3
import org.kde.kirigami as Kirigami
import org.moos.ui as MoUI

ColumnLayout {
    id: writing
    required property var context
    required property var controller
    signal copySymbol(string value)
    spacing: 8
    readonly property var symbols: {
        const choices = context.actions.filter(a => a.text && !a.key).slice(0, 5);
        if (choices.length) return choices;
        const values = context.kind === "browser" ? ["https://", "www.", ".com", ".org", "/"]
            : ["✓", "♡", "…", "↗", "★"];
        return values.map(value => ({text: value, label: value}));
    }
    IslandSignal {
        motion: writing.controller.motionEnabled
        rtl: writing.controller.rtl
        symbol: writing.context.icon || "input-keyboard"
        category: writing.controller.local("مساعد الكتابة", "Writing assistant")
        title: writing.context.label || writing.controller.local("الكتابة", "Writing")
        subtitle: feedback.running ? writing.controller.local("نُسخ الرمز إلى الحافظة", "Copied to clipboard")
            : writing.controller.local("اختر رمزًا لنسخه", "Choose a symbol to copy")
        accent: Kirigami.Theme.highlightColor
    }
    RowLayout {
        Layout.fillWidth: true
        spacing: 5
        layoutDirection: writing.controller.rtl ? Qt.RightToLeft : Qt.LeftToRight
        Repeater {
            model: writing.symbols
            PC3.Button {
                required property var modelData
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.minimumWidth: 44
                Layout.minimumHeight: 48
                text: modelData.label
                Accessible.name: writing.controller.local("نسخ ", "Copy ") + text
                onClicked: {
                    writing.copySymbol(modelData.text);
                    feedback.restart();
                }
            }
        }
    }
    Timer { id: feedback; interval: 1400 }
}
