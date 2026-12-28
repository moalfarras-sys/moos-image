// SPDX-License-Identifier: GPL-2.0-or-later
// kcm_moos_update — one place for every update this machine takes, each row read
// from its owner's record, never inferred here:
//   System            the booted/staged deployment and /run/moos/update-state.json
//   Applications      ~/.local/state/moos/app-updates.json from moos-flatpak-update
//   Device firmware   ~/.local/state/moos/firmware-updates.json from moai-do
// Every action is an existing fixed route; the router and moai-do confirm and escalate.
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM
import org.kde.kirigamiaddons.formcard as FormCard
import org.moos.ui as MoUI

KCM.SimpleKCM {
    id: root

    readonly property bool rtl: MoUI.Locale.rtl
    readonly property var design: MoUI.Tokens
    // Every group is read straight from the backend, which holds either a whole
    // accepted document or nothing: a binding never meets half of one.
    readonly property bool ready: kcm.statusValid
    readonly property var deployment: kcm.status.deployment || ({})
    readonly property var updateRecord: kcm.status.update || ({})
    readonly property var apps: kcm.status.apps || ({})
    readonly property var firmware: kcm.status.firmware || ({})
    readonly property var failures: ready && apps.failures ? apps.failures : []
    readonly property real cardWidth: Kirigami.Units.gridUnit * 40
    readonly property color secondaryInk: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g,
                                                  Kirigami.Theme.textColor.b, 0.72)
    readonly property string unknownLabel: t("غير معروف", "Unknown")
    property string routeError: ""

    function t(ar, en) { return rtl ? ar : en }
    function isolated(value) { return "\u2068" + (typeof value === "string" ? value : "") + "\u2069" }
    function open(route) {
        routeError = kcm.openRoute(route) ? "" : t("تعذّر بدء هذا الإجراء. حاول مرة أخرى.",
                                                    "Could not start that action. Try again.")
    }
    function whenLabel(epoch) {
        if (!(epoch > 0))
            return ""
        var date = new Date(epoch * 1000)
        return date.toLocaleString(Qt.locale(), Locale.ShortFormat)
    }

    // ── System ──────────────────────────────────────────────────────────────
    function systemSummary() {
        if (!ready)
            return { tone: "neutral", glyph: "safe-update", title: t("حالة التحديث غير معروفة", "Update status unknown"),
                     detail: "" }
        var installed = t("المثبت الآن: ", "Installed now: ") + isolated(deployment.version)
        if (updateRecord.known && updateRecord.state === "busy")
            return { tone: "neutral", glyph: "refresh", title: t("يتم تجهيز تحديث", "An update is being prepared"),
                     detail: installed }
        if (updateRecord.known && updateRecord.state === "replace-staged")
            return { tone: "warning", glyph: "safe-update",
                     title: t("إصدار تصحيحي يحلّ محل التحديث المجهّز", "A corrective release replaces the staged update"),
                     detail: t("المجهّز: ", "Staged: ") + isolated(deployment.stagedVersion)
                             + t("  ·  التصحيحي: ", "  ·  Corrective: ") + isolated(updateRecord.latestVersion) }
        if (updateRecord.known && updateRecord.state === "blocked-downgrade")
            return { tone: "warning", glyph: "shield", title: t("تم منع إصدار أقدم", "An older release was blocked"),
                     detail: t("لا يرجع MoOS إلى إصدار أقدم من الذي يعمل. ", "MoOS never moves back to an older release by itself. ")
                             + installed }
        if (deployment.staged) {
            // Desktop service state cannot certify access to the next login screen.
            var remote = kcm.status.remote || {}
            var checkAccess = remote.active === true || remote.enabled === true
            return { tone: checkAccess ? "warning" : "positive", glyph: "safe-update", title: t("تحديث موقّع جاهز", "A signed update is ready"),
                     detail: t("يبدأ الإصدار ", "Version ") + isolated(deployment.stagedVersion)
                             + t(" عند إعادة التشغيل القادمة. احفظ عملك أولاً.", " starts at the next restart. Save your work first.")
                             + (checkAccess ? t(" تأكّد من إمكانية دخول الجهاز إذا انقطع موج.",
                                                " Verify another way to sign in if Mawj disconnects.") : "") }
        }
        if (!updateRecord.known)
            return { tone: "neutral", glyph: "safe-update", title: t("لم يتم الفحص مؤخراً", "No recent check"),
                     detail: installed }
        if (updateRecord.state === "current")
            return { tone: "positive", glyph: "check", title: t("MoOS محدّث", "MoOS is up to date"), detail: installed }
        if (updateRecord.state === "available")
            return { tone: "warning", glyph: "download", title: t("يتوفر تحديث موقّع", "A signed update is available"),
                     detail: t("الإصدار الجديد: ", "New version: ") + isolated(updateRecord.latestVersion) + "  ·  " + installed }
        return { tone: "neutral", glyph: "safe-update", title: t("راجع التحديث", "Review the update"), detail: installed }
    }
    readonly property var system: systemSummary()

    // ── Applications ────────────────────────────────────────────────────────
    function appsSummary() {
        if (!ready)
            return { tone: "neutral", title: unknownLabel, detail: "" }
        if (!apps.known)
            return { tone: "neutral", title: t("لا يوجد تحديث تلقائي مسجّل بعد", "No automatic update recorded yet"),
                     detail: t("يحدّث MoOS تطبيقاتك تلقائياً في الخلفية ويسجّل النتيجة هنا.",
                               "MoOS updates your applications in the background and records the result here.") }
        var when = whenLabel(apps.updated)
        if (apps.state === "running")
            return { tone: "neutral", title: t("يتم تحديث التطبيقات الآن", "Applications are updating now"),
                     detail: t("بدأ في ", "Started ") + when }
        if (apps.state === "interrupted")
            return { tone: "warning", title: t("توقف آخر تحديث قبل أن يكتمل", "The last update stopped before it finished"),
                     detail: t("بدأ في ", "Started ") + when + t(". سيُعاد في الموعد القادم، أو حدّث الآن.",
                                                                   ". It runs again at its next time, or update now.") }
        if (apps.state === "failed")
            return { tone: "warning",
                     title: failures.length > 0
                         ? t("تعذّر تحديث بعض التطبيقات", "Some applications could not be updated")
                         : t("تعذّر تحديث التطبيقات", "Applications could not be updated"),
                     detail: t("آخر محاولة: ", "Last attempt: ") + when }
        return { tone: "positive", title: t("التطبيقات محدّثة", "Applications are up to date"),
                 detail: t("آخر تحديث: ", "Last update: ") + when }
    }
    readonly property var appState: appsSummary()
    function firmwareSummary() {
        if (!ready || firmware.known !== true)
            return { title: t("لم يُفحص بعد", "Not checked yet"),
                     detail: t("افحص لمعرفة ما يقدّمه مصنّع هذا الجهاز.",
                               "Check to see what this device's maker offers.") }
        var when = t("آخر محاولة: ", "Last attempt: ") + whenLabel(firmware.updated)
        if (firmware.state === "checking")
            return { title: t("جارٍ فحص برامج الجهاز", "Checking device firmware"), detail: when }
        if (firmware.state === "installing")
            return { title: t("جارٍ تحديث برامج الجهاز", "Updating device firmware"),
                     detail: t("اترك الجهاز متصلاً بالكهرباء حتى تنتهي العملية.",
                               "Keep the device connected to power until the operation finishes.") }
        if (firmware.state === "available")
            return { title: t("تحديثات برامج جهاز متاحة", "Device firmware updates are available"),
                     detail: when + (firmware.busy
                         ? t(". راجع نافذة التأكيد المفتوحة.", ". Review the open confirmation window.") : "") }
        if (firmware.state === "none")
            return { title: t("لم يُعرض تحديث في آخر فحص", "No update was offered at the last check"), detail: when }
        if (firmware.state === "updated")
            return { title: t("اكتمل آخر تحديث لبرامج الجهاز", "The last firmware update completed"), detail: when }
        if (firmware.state === "cancelled")
            return { title: t("أُلغي تحديث برامج الجهاز", "Firmware update was cancelled"), detail: when }
        if (firmware.state === "interrupted")
            return { title: t("توقفت العملية قبل تسجيل نتيجة", "The operation stopped without a result"),
                     detail: t("افحص إصدارات الجهاز قبل إعادة المحاولة.",
                               "Check device versions before trying again.") }
        var why = firmware.reason === "metadata"
            ? t("تعذّر تحديث معلومات المصنّع.", "Could not refresh the maker's update information.")
            : firmware.reason === "query"
                ? t("تعذّر فحص التحديثات المتاحة.", "Could not check available updates.")
                : firmware.reason === "unavailable"
                    ? t("فحص برامج الجهاز غير متوفر على هذا النظام.", "Firmware checking is unavailable on this system.")
                    : t("لم يكتمل التحديث. افحص إصدارات الجهاز قبل إعادة المحاولة.",
                        "The update did not complete. Check device versions before trying again.")
        return { title: t("تعذّر إكمال العملية", "The operation could not complete"), detail: why + " " + when }
    }
    readonly property var firmwareStatus: firmwareSummary()
    readonly property bool firmwareBusy: ready && firmware.busy === true
    // Why one application did not update, from the helper's closed set of kinds. The
    // updater's own sentence is English and may name the machinery; it goes to the
    // clipboard through "Copy details", never onto the page.
    function failureText(kind) {
        if (kind === "network")
            return t("تعذّر الوصول إلى مصدر هذا التطبيق. ستُعاد المحاولة في التحديث القادم.",
                     "Could not reach where this application comes from. It is tried again at the next update.")
        if (kind === "missing")
            return t("لم يعد مصدره يقدّم هذا الإصدار، وربما توقف تطويره. افحصه في Mo Store.",
                     "Its source no longer offers this version, and it may have been retired. Check it in Mo Store.")
        if (kind === "space")
            return t("لا توجد مساحة كافية على هذا الحاسوب. أفرغ بعض المساحة وستُعاد المحاولة في التحديث القادم.",
                     "There is not enough free space on this computer. Free some space; it is tried again at the next update.")
        if (kind === "signature")
            return t("تعذّر التحقق من التنزيل فلم يُثبَّت، وبقي الإصدار المثبت كما هو.",
                     "The download could not be verified, so it was not installed. The installed version is unchanged.")
        if (kind === "damaged")
            return t("وصل التنزيل تالفاً. ستُعاد المحاولة في التحديث القادم.",
                     "The download arrived damaged. It is tried again at the next update.")
        if (kind === "permission")
            return t("لم يُسمح لـ MoOS بتغيير هذا التطبيق.", "MoOS was not allowed to change this application.")
        return t("تعذّر تحديثه. انسخ التفاصيل لمعرفة السبب.", "It could not be updated. Copy the details to see why.")
    }
    // A background update holds Mo Store's job lock, and while it runs every Store job
    // answers "busy". So the button waits for it instead of promising to start now.
    readonly property bool appsBusy: ready && apps.known === true && apps.state === "running"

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
        spacing: Kirigami.Units.largeSpacing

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

        FormCard.FormHeader {
            maximumWidth: root.cardWidth
            title: root.t("النظام", "System")
        }
        FormCard.FormCard {
            maximumWidth: root.cardWidth

            MoosInfoRow {
                glyph: root.system.glyph
                text: root.system.title
                description: root.system.detail
                trailing: [
                    MoosChip {
                        visible: root.ready && root.deployment.known === true
                        glyph: root.deployment.signed ? "shield" : "warning"
                        label: root.deployment.signed ? root.t("موقّع", "Signed") : root.t("غير موثّق", "Unverified")
                        tone: root.deployment.signed ? "positive" : "warning"
                    }
                ]
            }
            FormCard.FormDelegateSeparator {}
            MoosActionRow {
                glyph: "safe-update"
                text: root.ready && root.deployment.staged ? root.t("عرض التحديث الجاهز", "View the ready update")
                                                           : root.t("فحص التحديثات", "Check for updates")
                description: root.t("يتحقق MoOS من التوقيع والإصدار قبل تجهيز أي تحديث، وتبقى النسخة السابقة للرجوع إليها.",
                                    "MoOS checks the signature and the version before it stages anything, and keeps the previous version to return to.")
                onClicked: root.open("moos://app/updater")
            }
        }

        FormCard.FormHeader {
            maximumWidth: root.cardWidth
            title: root.t("التطبيقات", "Applications")
        }
        FormCard.FormCard {
            maximumWidth: root.cardWidth

            MoosInfoRow {
                glyph: "boxes"
                text: root.appState.title
                description: root.appState.detail
                trailing: [
                    MoosChip {
                        visible: root.ready && root.apps.known === true
                        glyph: root.appState.tone === "positive" ? "check"
                             : root.appState.tone === "warning" ? "warning" : "refresh"
                        label: root.apps.state === "ok" ? root.t("تم", "Done")
                             : root.apps.state === "running" ? root.t("قيد العمل", "Running")
                             : root.apps.state === "interrupted" ? root.t("لم يكتمل", "Unfinished")
                             : root.t("تعذّر", "Failed")
                        tone: root.appState.tone
                    }
                ]
            }
            Repeater {
                model: root.failures
                delegate: MoosInfoRow {
                    id: failureRow
                    required property var modelData
                    property bool copied: false
                    glyph: "warning"
                    glyphColor: Kirigami.Theme.neutralTextColor
                    // The app's own name; its id stays in Copy details.
                    text: root.isolated(modelData.name || modelData.app)
                    description: root.failureText(modelData.kind)
                    trailing: [
                        Controls.ToolButton {
                            display: Controls.AbstractButton.IconOnly
                            text: failureRow.copied ? root.t("تم النسخ", "Copied") : root.t("نسخ التفاصيل", "Copy details")
                            icon.name: MoUI.SymbolCatalog.resolve(failureRow.copied ? "check" : "copy")
                            Accessible.name: text
                            Accessible.description: root.t("ينسخ اسم التطبيق وسبب الخطأ كما كتبه المحدِّث",
                                                           "Copies the application's id and the updater's own words")
                            Controls.ToolTip.visible: hovered
                            Controls.ToolTip.text: text
                            onClicked: {
                                clipboard.text = failureRow.modelData.app + ": " + failureRow.modelData.reason
                                clipboard.selectAll()
                                clipboard.copy()
                                clipboard.deselect()
                                failureRow.copied = true
                                copiedReset.restart()
                            }
                            Timer { id: copiedReset; interval: 2200; onTriggered: failureRow.copied = false }
                        }
                    ]
                }
            }
            FormCard.FormDelegateSeparator {}
            MoosActionRow {
                glyph: "download"
                text: root.t("تحديث التطبيقات الآن", "Update applications now")
                description: root.appsBusy
                    ? root.t("التطبيقات تُحدَّث في الخلفية الآن. يتاح هذا الزر من جديد عندما ينتهي ذلك التحديث.",
                             "Applications are updating in the background now. This is available again when that update finishes.")
                    : root.t("يحدّث كل التطبيقات المثبتة في الخلفية بعد أن تؤكد؛ تعرضه الجزيرة وهو يعمل ويخبرك إشعار كيف انتهى.",
                             "Updates every installed application in the background after you confirm; the Island shows it running and a notification says how it ended.")
                enabled: !root.appsBusy
                onClicked: root.open("moos://do/update-apps")
            }
        }

        FormCard.FormHeader {
            maximumWidth: root.cardWidth
            title: root.t("برامج الجهاز الثابتة", "Device firmware")
        }
        FormCard.FormCard {
            maximumWidth: root.cardWidth

            MoosInfoRow {
                glyph: "cpu"
                text: root.firmwareStatus.title
                description: root.firmwareStatus.detail
            }
            FormCard.FormDelegateSeparator {}
            MoosActionRow {
                glyph: "cpu"
                text: root.t("فحص برامج الجهاز", "Check device firmware")
                description: root.t("تفتح نافذة تعرض تحديثات الشركة المصنّعة المتاحة لكل قطعة وإصدارها، ولا يُثبَّت شيء قبل أن توافق هناك.",
                                    "Opens a window listing each update this device's maker offers, with its device and version. Nothing is installed until you agree there.")
                onClicked: root.open("moos://do/update-firmware")
                enabled: !root.firmwareBusy
            }
        }
    }
}
