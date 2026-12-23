// SPDX-License-Identifier: GPL-2.0-or-later
// kcm_moos_about — MoOS and this device: what is installed, whether it is the image MoOS
// signed, and the machine it runs on. Every fact is a field of the status document
// moos-settings-status publishes; identity values (kernel, edition, architecture,
// session) arrive already normalised and are bound as labels, never raw.
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM
import org.kde.kirigamiaddons.formcard as FormCard
import org.moos.ui as MoUI

KCM.SimpleKCM {
    id: root

    readonly property var design: MoUI.Tokens
    readonly property bool rtl: MoUI.Locale.rtl
    // Every group is read straight from the backend, which holds either a whole
    // accepted document or nothing: a binding never meets half of one.
    readonly property bool ready: kcm.statusValid
    readonly property var deployment: kcm.status.deployment || ({})
    readonly property var memory: kcm.status.memory || ({})
    readonly property var storage: kcm.status.storage || ({})
    readonly property real cardWidth: Kirigami.Units.gridUnit * 56
    readonly property string unknownLabel: t("غير معروف", "Unknown")
    // The MoOS modules themselves: always there, whatever the status feed says.
    readonly property var ownPages: ["overview", "about", "update", "whats-new", "remote",
                                     "recovery", "assistant", "appearance", "themes", "wallpaper"]
    property string routeError: ""

    function t(ar, en) { return rtl ? ar : en }
    function label(pair) { return pair ? t(pair.ar || "", pair.en || "") : "" }
    // A field of the status document as text: "" for anything that is not a string.
    function text(value) { return typeof value === "string" ? value : "" }
    function isolated(value) { return "\u2068" + text(value) + "\u2069" }

    function routeAvailable(route) {
        var text = String(route)
        if (text.indexOf("moos://settings/") !== 0)
            return false
        var token = text.substring(16)
        return ownPages.indexOf(token) >= 0 || (ready && (kcm.status.destinations || {})[token] === true)
    }
    function open(route) {
        routeError = kcm.openRoute(route) ? "" : t("تعذّر فتح هذه الصفحة. حاول مرة أخرى.",
                                                    "Could not open that page. Try again.")
    }

    // Day and year in digits, the month in words, in the page's language.
    function builtLabel(epoch) {
        if (!(epoch > 0))
            return ""
        var date = new Date(epoch * 1000)
        return date.getDate() + " " + Qt.locale().monthName(date.getMonth(), Locale.LongFormat)
               + " " + date.getFullYear()
    }

    readonly property string versionText: ready && deployment.known ? "MoOS " + text(deployment.version) : ""
    readonly property string editionText: ready ? label(kcm.status.editionLabel) : ""
    readonly property string signatureText: !ready || !deployment.known
        ? t("حالة التوقيع غير معروفة", "Signature status unknown")
        : deployment.signed ? t("صورة نظام موقّعة", "Signed system image")
        : t("صورة نظام غير موثّقة", "Unverified system image")
    readonly property string signatureTone: !ready || !deployment.known ? "neutral"
        : deployment.signed ? "positive" : "warning"

    // What "Copy details" puts on the clipboard: the facts the page shows, in the page's
    // language, one per line, for a support conversation.
    function aboutReport() {
        var lines = [versionText || "MoOS"]
        function add(name, value) { if (value) lines.push(name + ": " + value) }
        add(t("نسخة النظام", "Edition"), editionText)
        add(t("تاريخ البناء", "Built"), builtLabel(deployment.builtAt))
        add(t("صورة النظام", "System image"), ready ? text(deployment.digest) : "")
        add(t("التوقيع", "Signature"), signatureText)
        add(t("النواة", "Kernel"), ready ? text(kcm.status.kernelLabel) : "")
        add(t("الجلسة", "Session"), ready ? label(kcm.status.sessionLabel) : "")
        add(t("اسم الجهاز", "Device name"), ready ? text(kcm.status.hostname) : "")
        add(t("المعالج", "Processor"), ready ? text(kcm.status.cpu) : "")
        add(t("الرسوميات", "Graphics"), ready ? text(kcm.status.gpu) : "")
        add(t("الذاكرة", "Memory"), ready ? text(memory.total) : "")
        add(t("التخزين", "Storage"), ready ? text(storage.total) : "")
        add(t("المعمارية", "Architecture"), ready ? label(kcm.status.archLabel) : "")
        return lines.join("\n")
    }

    LayoutMirroring.enabled: rtl
    LayoutMirroring.childrenInherit: true
    Component.onCompleted: kcm.ensureFresh()
    onVisibleChanged: if (visible) kcm.ensureFresh()

    actions: [
        Kirigami.Action {
            text: root.t("تحديث الحالة", "Refresh")
            icon.name: "view-refresh"
            enabled: !kcm.loading
            onTriggered: kcm.refresh()
        }
    ]

    // A TextEdit is the clipboard a QML page has.
    TextEdit { id: clipboard; visible: false; Accessible.ignored: true }

    ColumnLayout {
        spacing: root.design.space3

        MoosStatusNotice {
            Layout.maximumWidth: root.cardWidth
            Layout.alignment: Qt.AlignHCenter
            backend: kcm
        }
        MoosRouteNotice {
            Layout.maximumWidth: root.cardWidth
            Layout.alignment: Qt.AlignHCenter
            message: root.routeError
        }

        MoosHero {
            Layout.maximumWidth: root.cardWidth
            Layout.alignment: Qt.AlignHCenter
            compact: true
            logoSource: kcm.logoSource
            title: root.t("حول النظام", "About this system")
            subtitle: root.versionText || root.unknownLabel
            chips: [
                MoosChip {
                    glyph: root.signatureTone === "warning" ? "warning" : "shield"
                    label: root.signatureText
                    tone: root.signatureTone
                },
                MoosChip {
                    glyph: "about"
                    label: root.editionText || root.unknownLabel
                }
            ]
            actions: [
                Controls.Button {
                    id: copyButton
                    property bool copied: false
                    Layout.fillWidth: true
                    text: copied ? root.t("تم النسخ", "Copied") : root.t("نسخ التفاصيل", "Copy details")
                    icon.name: MoUI.SymbolCatalog.resolve(copied ? "check" : "copy")
                    enabled: root.ready
                    Accessible.description: root.t("ينسخ إصدار MoOS ومواصفات الجهاز كنص لمحادثة دعم",
                                                   "Copies the MoOS version and device facts as text for a support conversation")
                    onClicked: {
                        clipboard.text = root.aboutReport()
                        clipboard.selectAll()
                        clipboard.copy()
                        clipboard.deselect()
                        copied = true
                        copiedReset.restart()
                    }
                    Timer { id: copiedReset; interval: 2200; onTriggered: copyButton.copied = false }
                },
                Controls.Button {
                    Layout.fillWidth: true
                    text: root.t("ما الجديد", "What's new")
                    icon.name: MoUI.SymbolCatalog.resolve("spark")
                    enabled: root.routeAvailable("moos://settings/whats-new")
                    onClicked: root.open("moos://settings/whats-new")
                }
            ]
        }

        FormCard.FormHeader {
            maximumWidth: root.cardWidth
            title: root.t("هذا الجهاز", "This device")
        }
        FormCard.FormCard {
            id: deviceFacts
            maximumWidth: root.cardWidth

            MoosFactRow {
                label: root.t("اسم الجهاز", "Device name")
                value: root.ready ? root.text(kcm.status.hostname) : ""
                technical: true
            }
            MoosFactRow {
                label: root.t("المعالج", "Processor")
                value: root.ready ? root.text(kcm.status.cpu) : ""
                technical: true
            }
            MoosFactRow {
                label: root.t("الرسوميات", "Graphics")
                value: root.ready ? root.text(kcm.status.gpu) : ""
                technical: true
            }
            MoosFactRow {
                label: root.t("الذاكرة", "Memory")
                value: root.ready ? root.text(root.memory.total) : ""
                technical: true
            }
            MoosFactRow {
                label: root.t("التخزين", "Storage")
                value: root.ready && root.text(root.storage.total) && root.storage.total !== "—"
                    ? root.isolated(root.text(root.storage.free)) + root.t(" متاحة من ", " free of ")
                      + root.isolated(root.text(root.storage.total))
                    : ""
            }
            MoosFactRow {
                label: root.t("المعمارية", "Architecture")
                value: root.ready ? root.label(kcm.status.archLabel) : ""
            }
        }

        FormCard.FormHeader {
            maximumWidth: root.cardWidth
            title: root.t("النظام", "System")
        }
        FormCard.FormCard {
            id: systemFacts
            maximumWidth: root.cardWidth

            MoosFactRow {
                label: root.t("الإصدار", "Version")
                value: root.ready && root.deployment.known ? "MoOS " + root.text(root.deployment.version) : ""
                technical: true
            }
            MoosFactRow {
                label: root.t("نسخة النظام", "Edition")
                value: root.ready ? root.label(kcm.status.editionLabel) : ""
            }
            MoosFactRow {
                label: root.t("صورة النظام", "System image")
                value: root.ready ? root.text(root.deployment.digest) : ""
                technical: true
            }
            MoosFactRow {
                label: root.t("التوقيع", "Signature")
                value: root.ready && root.deployment.known ? root.signatureText : ""
                valueColor: root.deployment.signed ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.neutralTextColor
            }
            MoosFactRow {
                label: root.t("تاريخ البناء", "Built")
                value: root.ready ? root.builtLabel(root.deployment.builtAt) : ""
            }
            MoosFactRow {
                label: root.t("النواة", "Kernel")
                value: root.ready ? root.text(kcm.status.kernelLabel) : ""
                technical: true
            }
            MoosFactRow {
                label: root.t("الجلسة", "Session")
                value: root.ready ? root.label(kcm.status.sessionLabel) : ""
            }
        }
    }
}
