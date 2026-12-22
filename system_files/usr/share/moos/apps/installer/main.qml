// MoOS Setup — the live-USB installer, in the language of the Welcome wizard.
// Pure-QML (launched by /usr/bin/moos-installer via moos-qml-shell). This is the
// FRONT of one unified MoOS journey: Setup writes MoOS to a disk here on the USB;
// the existing Welcome wizard (apps/welcome) then personalises look/direction/apps
// on the installed system's FIRST boot. Setup deliberately does NOT re-ask those.
//
// EIGHT STEPS
//   0 welcome   language pick (applies to the live session + the install default).
//   1 sell      one honest screen: what MoOS actually is. No hype.
//   2 disk      a card per eligible internal disk (name/model/size/data). The USB
//               you booted from is shown as a PROTECTED, non-selectable row.
//   3 method    "Erase & install" — the single, honest MoOS install path.
//   4 account   username + required password; auto sign-in is an explicit choice.
//   5 confirm   the point of no return — a press-and-HOLD control, never a click.
//   6 progress  one long job, human PHASES, honest stepped progress. No logs.
//   7 success   remove USB → restart → first boot continues into Welcome.
//
// BACKEND CONTRACT (pure QML can't touch disks — the launcher/helper do):
//   --disks=<path>       JSON the launcher wrote: { liveNode, disks:[…] } (see loadDisks)
//   --cache=<dir>        where the privileged helper streams the install status file
//   moos://installer/probe       re-run disk detection (rewrites the --disks file)
//   moos://installer/begin      pkexec → /usr/bin/moos-install-to-disk (the target
//                               disk + account come from recipe.json, NOT the URL)
//                               which appends PHASE/PROGRESS/DONE/FAIL to
//                               <cache>/moos-installer/install.status (the store idiom)
//   moos://installer/reboot | poweroff
//
// Bilingual, Arabic-first, RTL-safe. Structural colour comes from the KDE palette
// so the live session's Graphite/Tidal recolours the installer too.
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.moos.ui as MoUI

ApplicationWindow {
    id: win

    // Motion gate: the hero halo and the indeterminate install spinner below
    // AND their `running:` with this so "disable animations" stops them.
    // Kirigami floors longDuration at 1 when motion is off, so `> 1` is the
    // honest off-switch. The installer can sit on its progress page for
    // minutes, so an ungated spinner there is minutes of wasted rasterising.
    readonly property bool motionEnabled: Kirigami.Units.longDuration > 1
    visible: true
    width: Math.min(1080, Screen.desktopAvailableWidth * 0.92)
    height: Math.min(760, Screen.desktopAvailableHeight * 0.92)
    minimumWidth: Math.min(860, Screen.desktopAvailableWidth * 0.92)
    minimumHeight: Math.min(600, Screen.desktopAvailableHeight * 0.92)
    // The title bar and task switcher follow the chosen language like every other
    // string here — qsTr resolved to English in an Arabic session (no catalog ships).
    title: win.tr("تثبيت MoOS", "Install MoOS")
    color: win.canvas

    // ── semantic palette (KDE colour scheme owns every structural colour) ──────
    // The same focus ring as Mo Store and Welcome. One focus treatment across MoOS, not three.
    component FocusRing: MoUI.FocusRing { }

    // A page column that is centred while it fits and scrolls inside its own page when it does
    // not. `anchors.centerIn: parent` pushed a taller column under the header and the Back/Next
    // row at 640x480; build_files/verify_installer_fit.py measures every page at small sizes.
    // The keyboard viewport (onActiveFocusItemChanged above) reveals focus inside it.
    // A page's emblem: one large symbol in a small glass disc above the question, the way a
    // new device's setup marks each step. Decorative only (the title carries the meaning),
    // and left out on a short screen, where the question itself needs the room.
    component PageEmblem: Item {
        id: emblem
        property string icon: "spark"
        property color tint: win.accent
        visible: win.height >= 600
        Layout.alignment: Qt.AlignHCenter
        Layout.preferredWidth: win.fs(72)
        Layout.preferredHeight: win.fs(72)
        // The halo reaches a fifth of the disc beyond its edge; the margin keeps it on the page.
        Layout.topMargin: win.fs(16)
        Layout.bottomMargin: win.fs(18)
        Accessible.ignored: true
        Rectangle {
            anchors.centerIn: parent
            width: parent.width * 1.4; height: width; radius: width / 2
            color: Qt.alpha(emblem.tint, 0.08)
        }
        Rectangle {
            anchors.fill: parent
            radius: width / 2
            gradient: Gradient {
                GradientStop { position: 0.0; color: Qt.alpha(Qt.lighter(win.surface, 1.55), 0.95) }
                GradientStop { position: 1.0; color: Qt.alpha(win.surface, 0.85) }
            }
            border.width: Math.max(1, Math.round(width * 0.025))
            border.color: Qt.alpha(emblem.tint, 0.55)
        }
        Glyph {
            anchors.centerIn: parent
            width: parent.width * 0.46; height: width
            name: emblem.icon
            tint: emblem.tint
        }
    }

    component FitPage: Flickable {
        id: fitPage
        default property alias content: fitColumn.data
        property alias column: fitColumn
        property real columnWidth: 640
        property real padding: 36
        clip: true
        contentWidth: width
        contentHeight: Math.max(height, fitColumn.implicitHeight + 2 * win.fs(12))
        boundsBehavior: Flickable.StopAtBounds
        flickableDirection: Flickable.VerticalFlick
        interactive: contentHeight > height + 1
        // Shown whenever the page scrolls: a hidden-until-hovered bar hid that there was more.
        ScrollBar.vertical: ScrollBar { policy: fitPage.interactive ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }
        Keys.onPressed: (event) => MoUI.KeyboardViewport.pageScrollKeys(fitPage, event)
        // The cut edge fades into the canvas while more of the page is below it.
        Rectangle {
            parent: fitPage
            z: 1
            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
            height: win.fs(28)
            visible: fitPage.interactive && !fitPage.atYEnd
            gradient: Gradient {
                GradientStop { position: 0.0; color: Qt.rgba(win.canvas.r, win.canvas.g, win.canvas.b, 0) }
                GradientStop { position: 1.0; color: win.canvas }
            }
        }
        ColumnLayout {
            id: fitColumn
            width: Math.min(fitPage.columnWidth, fitPage.width - 2 * fitPage.padding)
            x: Math.round((fitPage.width - width) / 2)
            y: Math.round(Math.max(win.fs(12), (fitPage.height - implicitHeight) / 2))
            spacing: 0
        }
    }

    // Keep the keyboard cursor and the viewport together. The disk, account and timezone
    // pages all clip overflowing content; previously Tab could focus an off-screen control and
    // Page Up/Down did nothing. Resolve every Flickable/ListView ancestor so this also covers
    // delegates instantiated below the fold and remains correct when the layout is nested.
    onActiveFocusItemChanged: MoUI.KeyboardViewport.revealFocus(win.activeFocusItem)

    // TYPE SCALES WITH THE USER'S FONT SIZE, and until now it did not.
    //
    // 294 text items across the MoOS apps carried a hardcoded `font.pixelSize`, so the size
    // slider in System Settings > Fonts moved every application on the machine except this
    // operating system's own. That is an accessibility defect, not a style one: it is the
    // control someone with low vision reaches for first.
    //
    // The reference is POINT size, not pixels. MoOS ships `Meyar Sans,10` in
    // /etc/xdg/kdeglobals, and Qt reports pointSize 10 / pixelSize 13 on this 4K display —
    // pixels move with DPI and points do not, so dividing by the shipped 10pt gives exactly
    // 1.0 on every screen at the default and scales only when the USER changes the setting.
    //
    // fs() remains for geometry that grows with the user's font setting. Text goes
    // through typePx(), which snaps the old ad-hoc values to the reviewed
    // 11/13/14/15/20/24/32 role ramp and keeps 11 px as the functional minimum.
    readonly property real fontScale: (Qt.application.font.pointSize > 0
                                       ? Qt.application.font.pointSize / 10 : 1) * win.viewScale
    // Full-screen setup on a large display is a stage, not a window: the whole composition
    // grows with the screen (1.0 at ~1200x780, up to 1.5x), on top of the person's own font
    // size, so a 1080p or 4K first start is not a small card adrift in an empty field.
    // A live USB on an old 4:3 screen (640x480, 800x600): the full-bleed scenes tighten so
    // their primary action shows without scrolling.
    readonly property bool shortScreen: win.height < 600
    readonly property real viewScale: Math.max(1, Math.min(1.5, Math.min(win.width / 1200, win.height / 780)))
    function fs(px) { return Math.round(px * win.fontScale) }
    function typePx(px) { return design.typeSize(px, win.fontScale) }
    readonly property var design: MoUI.Tokens

    // The UI face is the SYSTEM face, not a string repeated in this file.
    //
    // This was `font.family: "Meyar Sans"` written out at every text item — 194 times across
    // Welcome, Mo Store and the Installer. Measured, the system font on MoOS already IS
    // Meyar Sans 13px (kdeglobals General font), and fontconfig maps sans-serif to it as well
    // (61-moos-brand.conf). So the literal added nothing to how MoOS looks and did exactly one
    // thing: it OVERRODE the user's own font choice, in the four apps MoOS ships, and nowhere
    // else. Someone who sets a larger or more legible face in System Settings watched every
    // application obey except this operating system's own.
    //
    // The proof that the literal is unnecessary is already in the tree: the theme picker sets no
    // font.family at all and renders in the brand face regardless, because the brand face is the
    // system face.
    readonly property string uiFont: Qt.application.font.family

    // ── semantic palette ───────────────────────────────────────────────────────
    //
    // READ FROM Kirigami.Theme, NOT FROM `palette`. Measured on one session, one scheme
    // (MoOSUI2Light, whose selection is #006D67):
    //
    //   an app using Kirigami.Theme  ->  surface #DFEFEA, accent #006D67   (MoOS teal)
    //   an app using palette.*       ->  surface #FFFFFF, accent #45A7D7   (stock Breeze blue)
    //
    // A bare `palette` in a QQuickWindow does not resolve the KDE colour scheme; it falls back
    // to Qt's built-in defaults, and QT_QPA_PLATFORMTHEME=kde does not change that (tested).
    // That is why MoOS's own windows wore a blue that appears nowhere in any MoOS palette,
    // inside a mint MoOS frame. Kirigami.Theme resolves it, so every surface now follows the
    // theme the user actually picked.
    //
    // The window paints on the VIEW set: rendered side by side the family gives four value
    // steps (Button #B8D8D2, Window #C9E2DD, View #D8EBE7, alternate #E1F0EC), and content
    // needs the airier end or the page collapses into one flat wash.
    Kirigami.Theme.inherit: false
    Kirigami.Theme.colorSet: Kirigami.Theme.View

    readonly property color canvas:   Kirigami.Theme.backgroundColor
    readonly property color surface:  Kirigami.Theme.alternateBackgroundColor
    readonly property color raised:   Kirigami.Theme.backgroundColor
    readonly property color chrome:   Kirigami.Theme.backgroundColor

    // Outline is the FOREGROUND at low alpha, NOT Kirigami.Theme.separatorColor — that
    // renders #FFFFFF in all five colour sets of this scheme, so binding to it deletes every
    // hairline on a light page. A tint of the text colour is dark on light and light on dark,
    // in every palette member, with no per-theme special case.
    readonly property color outline:  Qt.rgba(Kirigami.Theme.textColor.r,
                                              Kirigami.Theme.textColor.g,
                                              Kirigami.Theme.textColor.b, 0.14)
    readonly property color blue:     Kirigami.Theme.highlightColor
    readonly property color cyan:     Kirigami.Theme.linkColor
    readonly property color violet:   Kirigami.Theme.visitedLinkColor
    readonly property color txt:      Kirigami.Theme.textColor
    // Readable guidance and control labels share a high-contrast ink across palettes.
    readonly property color txt2:     Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g,
                                              Kirigami.Theme.textColor.b, 0.89)
    readonly property color accentText: Kirigami.Theme.highlightedTextColor
    readonly property color accent: Kirigami.Theme.highlightColor  // ONE accent for the OS: the theme's highlight,
                                      // the same teal the selection ring and the window
                                      // decoration already draw. `link` means links again.

    // Destructive intent is NOT the same as an install failure (violet). Erasing a
    // disk deserves its own unmistakable warm-red, distinct from cyan "safe".
    // These must come from the active scheme: the old fixed coral/amber passed on
    // dark themes and fell to 2.25:1 / 1.32:1 on the light family.
    // Five percent is the measured ceiling for a same-colour tint behind this ink:
    // it keeps both semantic colours above 4.5:1 on every View/Alternate surface
    // in all 16 schemes (the tight case is Arena Light negative at 4.54:1).
    readonly property color danger:     Kirigami.Theme.negativeTextColor
    readonly property color dangerSoft: Qt.rgba(win.danger.r, win.danger.g,
                                                 win.danger.b, 0.05)
    readonly property color amber:      Kirigami.Theme.neutralTextColor

    // ── language (chosen on the hero, applied to the whole live session) ───────
    // Still mutable: this surface lets the user choose a language. Only the
    // DEFAULT moves to the shared authority, because the old expression made
    // the very first screen of an Arabic install open in English.
    property string lang: MoUI.Locale.language
    readonly property bool rtl: win.lang === "ar"
    readonly property string publicSiteUrl: win.rtl ? "https://moalfarras.de/ar/moos" : "https://moalfarras.de/en/moos"
    function tr(ar, en) { return win.rtl ? ar : en }

    // True once a person picks a language: the welcome then stops alternating its greeting.
    property bool langChosen: false
    function chooseLang(which) {
        win.langChosen = true
        if (win.lang === which) return
        win.lang = which
        Qt.openUrlExternally("moos://lang/" + which)
    }

    // ── wizard state ───────────────────────────────────────────────────────────
    property int step: 0
    // NAMED, not numbered. These indices are the StackLayout's child order, the progress
    // dots' model, and every jump in this file — a page inserted in the middle used to mean
    // hunting bare 5/6/7s through 1900 lines and hoping. That is the trap this project keeps
    // paying for: a constant goes stale and nothing says so. Insert a page HERE and in the
    // StackLayout, and the rest follows. stepCount is gated against the real child count.
    readonly property int stepWelcome:  0
    readonly property int stepSell:     1
    readonly property int stepDisk:     2
    readonly property int stepMethod:   3
    readonly property int stepAccount:  4
    readonly property int stepZone:     5
    readonly property int stepConfirm:  6
    readonly property int stepProgress: 7
    readonly property int stepSuccess:  8
    readonly property int stepCount: 9
    readonly property var stageNames: [
        tr("لغة التثبيت", "Language"), tr("اكتشف MoOS", "Discover MoOS"),
        tr("اختيار القرص", "Choose a drive"), tr("خطة التخزين", "Storage plan"),
        tr("حساب المستخدم", "Account"), tr("المنطقة الزمنية", "Time zone"),
        tr("مراجعة الاختيارات", "Review"), tr("تثبيت النظام", "Installation"),
        tr("جاهز للإقلاع", "Ready to start")
    ]
    // Setup takes the whole screen on the live USB, like a new device's first start; the
    // launcher passes --fullscreen. "Try MoOS first" closes it back to the live desktop
    // (its Install MoOS icon reopens it) until the point of no return.
    readonly property bool fullScreenSetup: Qt.application.arguments.indexOf("--fullscreen") >= 0
    readonly property bool canLeave: win.step < win.stepConfirm || win.instState === "fail"
                                     || win.step === win.stepSuccess
    onClosing: (close) => {
        // The install helper keeps writing the disk without this window; closing it would
        // leave a person with no progress and no way to know when power is safe to cut.
        if (win.step === win.stepProgress && win.instState !== "fail")
            close.accepted = false
    }
    // The glass sheet carries the questions (steps 1-6) on a wide screen; welcome,
    // progress and success are full-bleed scenes over the canvas.
    readonly property bool sheetShown: win.width >= 900 && win.height >= 600
                                       && win.step >= win.stepSell && win.step <= win.stepConfirm
    property int previousStep: stepWelcome
    property real pageReveal: 1
    property int travelDirection: 1
    onStepChanged: {
        travelDirection = (step >= previousStep ? 1 : -1) * (rtl ? -1 : 1)
        previousStep = step
        if (pageEntrance && motionEnabled) pageEntrance.restart()
        backdrop.wake()
    }
    onMotionEnabledChanged: if (!motionEnabled && pageEntrance) {
        pageEntrance.stop()
        pageReveal = 1
    }
    NumberAnimation {
        id: pageEntrance
        target: win; property: "pageReveal"
        from: 0; to: 1
        duration: win.motionEnabled ? design.motionPage : 0
        easing.type: Easing.OutCubic
    }

    // Footer Back/Next lives on the reversible choice pages (disk, method, account, zone).
    // Confirm has its own inline back + hold-commit; progress/success are committed.
    readonly property bool navPages: win.step === win.stepDisk || win.step === win.stepMethod
                                     || win.step === win.stepAccount || win.step === win.stepZone

    // ── account (step 4). Applied on the target's FIRST boot by moos-firstboot
    // from the recipe the secure bridge writes — bootc install itself makes no
    // user. A password is always required at the greeter and for administration;
    // installed systems never enable automatic sign-in. Keyboard/locale/timezone
    // are derived from the chosen language and applied too. ─────────────────────
    property string acctUser: "moos"
    property string acctFull: ""
    property string acctPass: ""
    property string acctPass2: ""
    // The CONSOLE keymap (/etc/vconsole.conf). It describes the same physical keyboard the
    // graphical layout describes, so DERIVE it from xkbForLang's primary entry — naming the
    // layout twice is what broke it. When the default became de,ara (the owner's hardware is
    // German) this line was left behind returning a literal "us", so every install since has
    // typed German on the desktop and US in the text console: 'y' and 'z' swapped exactly
    // where you land when the desktop does not start, and exactly where a wrong character in
    // a password is least affordable. vconsole takes ONE keymap and moos-firstboot rejects a
    // comma, so the primary layout is all there is to send. xkb layout codes and console
    // keymap names coincide for what MoOS ships (de, us, both in `localectl list-keymaps`);
    // a layout whose console keymap has a different name would need a mapping here.
    // Linux VT has no matching Arabic XKB map. Use the German physical layout
    // for recovery/password entry; the graphical session starts in Arabic.
    function keymapForLang() { return win.xkbForLang().split(",").filter(layout => layout !== "ara")[0] }
    // THE LAYOUT THE IMAGE ITSELF SHIPS — do not invent a different one here.
    //
    // /etc/xdg/kxkbrc and /etc/X11/xorg.conf.d/00-keyboard.conf both say `de,us,ara`, and
    // moos-selfcheck compares the live session against exactly that. This function used to
    // answer `de,ara` (and `de` for English), and moos-firstboot then OVERWRITES
    // 00-keyboard.conf with whatever it is given — so every install was born disagreeing
    // with the image's own two config files and failed MoOS's own keyboard check on first
    // boot, for a machine nobody had touched.
    //
    // One list for every install: `de` because the physical keyboard is German, `us` for the
    // Fast Remote route the 2026-07-22 image added, `ara` for Arabic. Which one is ACTIVE is
    // a per-session choice the user makes with the layout switcher; which ones are AVAILABLE
    // is a property of the image, and the installer's job is to match it, not to fork it.
    // The console keymap is still derived from the primary entry above, so it stays `de`.
    function xkbForLang()    { return "ara,de" }
    function localeForLang() { return win.lang === "ar" ? "ar_SA.UTF-8" : "en_US.UTF-8" }
    // A GUESS, and only the zone step's starting selection — never the answer on its own.
    // Language is not location: this project's own owner is an Arabic speaker in Germany, so
    // BOTH branches were wrong for him — Arabic handed him Asia/Riyadh (+2h off) and English
    // handed him UTC (a placeholder nobody lives in). The clock was two hours wrong on the
    // panel and nothing in the install ever asked. Hence stepZone: derive a guess, then let
    // the human correct it, because only the human knows where they are.
    function tzForLang()     { return win.lang === "ar" ? "Asia/Riyadh" : "Europe/Berlin" }

    // ── timezone (step 5) ──────────────────────────────────────────────────────
    // Read straight from tzdata's own zone1970.tab — the list the system already ships, so
    // the picker cannot drift from what /usr/share/zoneinfo actually has (a hand-kept list
    // would). The launcher exports QML_XHR_ALLOW_FILE_READ=1 for exactly this kind of local
    // read, which is how the disk JSON arrives too. Best-effort: if the file cannot be read
    // the step falls back to the guess and still installs — a missing list must never be a
    // dead end.
    property var    zones: []
    property string tz: ""
    property string zoneFilter: ""
    readonly property string zoneTabPath: "/usr/share/zoneinfo/zone1970.tab"
    property string zoneLabelsPath: "/usr/share/moos/installer-timezones.json"
    property var zoneLabels: ({})
    property bool zoneLabelsReady: false

    function loadZoneLabels() {
        try {
            var req = new XMLHttpRequest()
            req.open("GET", "file://" + win.zoneLabelsPath, false)
            req.send()
            var data = JSON.parse(req.responseText)
            if (data.schema !== 1 || !data.zones) return
            win.zoneLabels = data.zones
            win.zoneLabelsReady = true
        } catch (e) { win.zoneLabelsReady = false }
    }

    function loadZones() {
        var out = []
        try {
            var req = new XMLHttpRequest()
            req.open("GET", "file://" + win.zoneTabPath, false)
            req.send()
            var lines = req.responseText.split("\n")
            for (var i = 0; i < lines.length; i++) {
                var l = lines[i]
                if (l === "" || l.charAt(0) === "#") continue
                // codes \t coordinates \t TZ \t comments
                var f = l.split("\t")
                if (f.length < 3) continue
                var name = f[2].trim()
                if (name !== "") out.push(name)
            }
        } catch (e) { out = [] }
        out.sort()
        win.zones = out
        if (win.tz === "") win.tz = win.tzForLang()
    }

    // Search both localized names and the unchanged IANA identifier. Language
    // changes the label, never the value handed to the privileged installer.
    function zoneFold(value) {
        return value.toLowerCase().replace(/[\u064b-\u065f\u0670\u0640]/g, "")
                    .replace(/[أإآ]/g, "ا").replace(/ى/g, "ي").replace(/_/g, " ").trim()
    }
    function zoneMatches(zone, query) {
        var label = win.zoneLabels[zone]
        var text = zone + " " + (label ? label.ar + " " + label.en : "")
        var tokens = win.zoneFold(query).split(/\s+/)
        text = win.zoneFold(text)
        for (var i = 0; i < tokens.length; i++)
            if (text.indexOf(tokens[i]) === -1) return false
        return true
    }
    function zonesFiltered() {
        var q = win.zoneFilter.trim()
        if (win.zones.length === 0) return win.tz === "" ? [] : [win.tz]
        if (q === "") return win.zones
        var out = []
        for (var i = 0; i < win.zones.length; i++)
            if (win.zoneMatches(win.zones[i], q)) out.push(win.zones[i])
        return out
    }
    function zoneLabel(z) {
        var label = win.zoneLabels[z]
        return label ? (win.lang === "ar" ? label.ar : label.en)
                     : z.replace(/_/g, " ").replace("/", " › ")
    }
    readonly property bool zoneChoiceReady: win.tz !== "" && win.zoneMatches(win.tz, win.zoneFilter)
    readonly property bool acctUserValid: /^[a-z_][a-z0-9_-]{0,31}$/.test(win.acctUser)
    // The owner chooses the password length. Empty is never a password, while a
    // short password is accepted with an honest recommendation instead of an
    // arbitrary hard stop. The privileged backend repeats the non-empty check.
    readonly property bool acctValid: win.acctUserValid
        && win.acctPass.length >= 1 && win.acctPass === win.acctPass2

    function goNext() { if (win.step < win.stepCount - 1) win.step++ }
    function goBack() { if (win.step > 0) win.step-- }

    // ── disks (filled by the launcher's JSON; re-read on rescan) ───────────────
    // disk = { node, name, model, sizeBytes, sizeH, removable, isLive, tooSmall,
    //          hasOS, osName, hasData }
    property var disks: []
    property string liveNode: ""
    property bool probing: true
    property string probeError: ""
    property string targetNode: ""
    property string selectedSequence: ""
    function selectDisk(d) {
        win.targetNode = d.node
        win.selectedSequence = d.diskSequence || ""
    }
    property bool separateDisk: false
    onSeparateDiskChanged: targetNode = ""

    readonly property string disksPath: win.argValue("--disks=")
    readonly property string cacheDir:  win.argValue("--cache=")

    function argValue(prefix) {
        var a = Qt.application.arguments
        for (var i = 0; i < a.length; i++)
            if (a[i].indexOf(prefix) === 0) return a[i].substring(prefix.length)
        return ""
    }

    function targetDisk() {
        for (var i = 0; i < win.disks.length; i++)
            if (win.disks[i].node === win.targetNode) return win.disks[i]
        return null
    }
    function diskAccessibleName(d) {
        var kind = win.tr(
            d.kind === "internal" ? "قرص داخلي"
            : d.kind === "removable" ? "قرص قابل للإزالة"
            : d.kind === "live" ? "قرص الإقلاع (USB)"
            : d.name,
            d.name)
        var contents = d.hasOS === true
            ? win.tr("يحتوي نظام " + (d.osName || "غير معروف"),
                     "has " + (d.osName || "an operating system"))
            : d.hasData === true ? win.tr("يحتوي بيانات", "contains data")
            : win.tr("لم تُرصد بيانات", "no data detected")
        var unavailable = d.tooSmall === true
            ? ", " + win.tr("صغير جداً للتثبيت", "too small to install") : ""
        return kind + (d.model ? " · " + d.model : "")
            + ", " + d.sizeH + ", " + contents + unavailable
    }
    function eligibleDisks() {
        var out = []
        for (var i = 0; i < win.disks.length; i++)
            if (!win.disks[i].isLive && (!win.separateDisk || win.disks[i].unusedCandidate === true))
                out.push(win.disks[i])
        return out
    }
    function liveDisk() {
        for (var i = 0; i < win.disks.length; i++)
            if (win.disks[i].isLive) return win.disks[i]
        return null
    }

    function loadDisks() {
        win.probeError = ""
        try {
            if (win.disksPath === "") { win.probing = false; win.probeError = "no-path"; return }
            var req = new XMLHttpRequest()
            req.open("GET", "file://" + win.disksPath, false)
            req.send()
            var doc = JSON.parse(req.responseText)
            win.liveNode = doc.liveNode || ""
            win.disks = doc.disks || []
            win.probing = false
            // A disk that vanished between probes must not stay selected.
            if (win.targetNode !== "" && (!win.targetDisk() || win.targetDisk().tooSmall
                    || win.targetDisk().isLive || (win.targetDisk().diskSequence || "") !== win.selectedSequence
                    || (win.separateDisk && !win.targetDisk().unusedCandidate)))
                win.targetNode = ""
        } catch (e) {
            win.probing = false
            win.probeError = "" + e
            win.disks = []
            win.targetNode = ""
        }
    }

    // Rescan: ask the helper to rewrite the JSON, then re-read after a beat.
    function rescanDisks() {
        rescanTimer.prevCount = win.eligibleDisks().length
        win.probing = true
        Qt.openUrlExternally("moos://installer/probe")
        rescanTimer.tries = 0
        rescanTimer.restart()
    }
    Timer {
        id: rescanTimer
        interval: 600; repeat: true
        property int tries: 0
        property int prevCount: -1
        onTriggered: {
            rescanTimer.tries++
            win.loadDisks()   // refreshes win.disks and (always) clears win.probing
            // loadDisks always clears `probing`, so the retry must be driven off the
            // disk COUNT changing — keep polling (spinner up) until the helper's
            // rewrite lands or the ~3.6s budget runs out.
            if (win.eligibleDisks().length !== rescanTimer.prevCount || rescanTimer.tries >= 6) {
                rescanTimer.stop()
            } else {
                win.probing = true
            }
        }
    }

    // ── install engine (step 5) — the store status-file idiom, one long job ────
    property int instPct: 0
    property string instState: "idle"   // idle | running | done | fail
    property string instPhase: ""        // partition|format|copy|bootloader|finalize
    property string failReason: ""

    function phaseLabel(code) {
        switch (code) {
        case "partition": return win.tr("نجهّز القرص", "Preparing the disk")
        case "format":    return win.tr("نهيّئ النظام", "Formatting")
        case "copy":      return win.tr("ننسخ MoOS", "Copying MoOS")
        case "bootloader":return win.tr("نجعله قابلاً للإقلاع", "Making it bootable")
        case "finalize":  return win.tr("نُنهي اللمسات الأخيرة", "Final touches")
        default:          return win.tr("نُجهّز…", "Working…")
        }
    }
    function failText(code) {
        switch (code) {
        case "disk-io":  return win.tr("تعذّر الكتابة على القرص — قد يكون تالفاً أو غير متصل جيداً.",
                                       "Couldn't write to the disk — it may be faulty or loosely connected.")
        case "target-in-use": return win.tr("تغيّر القرص أو وُجدت عليه بيانات. أعد الفحص واختر قرصاً آخر.", "The disk changed or contains data. Rescan and choose another drive.")
        case "no-space": return win.tr("مساحة القرص غير كافية.", "The disk doesn't have enough space.")
        case "verify":   return win.tr("تحقّقنا من النسخ فوجدنا اختلافاً — أوقفنا حفاظاً على سلامتك.",
                                       "We verified the copy and found a mismatch — we stopped to keep you safe.")
        case "live-node":return win.tr("رفضنا الكتابة على قرص الإقلاع نفسه — اختر قرصاً آخر.",
                                       "We refused to write to the boot drive itself — pick another disk.")
        case "no-network":return win.tr("تعذّر الوصول للإنترنت لجلب MoOS. اتصل بشبكة (أيقونة الشبكة في الشريط) ثم أعد المحاولة.",
                                       "Couldn't reach the internet to fetch MoOS. Connect to a network (the network icon in the panel), then retry.")
        case "no-image": return win.tr("صورة MoOS غير متوفّرة محلّياً ولا شبكة لجلبها.",
                                       "The MoOS image isn't available locally and there's no network to fetch it.")
        case "password-required":
            return win.tr("أنشئ كلمة سر قبل بدء التثبيت.",
                          "Create a password before installing.")
        case "hash-failed":
            return win.tr("تعذّر تأمين كلمة السر. لم نبدأ التثبيت حفاظاً على حسابك.",
                          "Couldn't secure the password. Installation did not start, to protect your account.")
        case "seed-failed":
            return win.tr("نُسخ النظام، لكن تعذّر حفظ الحساب بأمان. أوقفنا العملية كي لا نترك نظاماً غير قابل للدخول.",
                          "The system was copied, but the account could not be saved safely. We stopped instead of leaving an unusable install.")
        case "stalled":  return win.tr("توقّف التثبيت عن الاستجابة.", "The installation stopped responding.")
        default:         return win.tr("حدث خطأ غير متوقّع أثناء التثبيت.", "Something unexpected happened during installation.")
        }
    }

    function startInstall() {
        if (!win.targetDisk() || win.targetNode === win.liveNode || win.probing) return
        // Hand the answers to the privileged helper via the SECURE bridge (writes a
        // 0600 file), synchronously — the password must NEVER hit a moos:// URL.
        var recipe = {
            node:      win.targetNode,       // the helper takes the target from HERE, not the URL
            storageMode: win.separateDisk ? "separate" : "erase",
            diskSequence: win.selectedSequence,
            username:  win.acctUser,
            fullname:  win.acctFull,
            password:  win.acctPass,
            keymap:    win.keymapForLang(),
            xkblayout: win.xkbForLang(),
            locale:    win.localeForLang(),
            timezone:  win.tz !== "" ? win.tz : win.tzForLang()
        }
        // The bridge write is synchronous, so the recipe is on disk before we fire
        // the begin route. If the bridge is unavailable we do NOT start — the helper
        // would have no target (no node in the URL, by design).
        if (typeof MoosInstaller === "undefined" || !MoosInstaller.writeRecipe(JSON.stringify(recipe))) {
            win.step = win.stepProgress
            win.instState = "fail"
            win.failReason = "generic"
            return
        }
        win.step = win.stepProgress
        win.instState = "running"
        win.instPct = 0
        win.instPhase = "partition"
        win.failReason = ""
        Qt.openUrlExternally("moos://installer/begin")
        instPoll.miss = 0
        instPoll.polls = 0
        instPoll.restart()
    }

    function readInstall() {
        try {
            var req = new XMLHttpRequest()
            // cacheDir IS ~/.cache/moos-installer (the launcher passes its private dir).
            // Appending another "/moos-installer" here polled a path that never exists,
            // so a SUCCEEDING install reported "FAIL stalled" — found the first time the
            // wizard was driven end-to-end in QEMU (2026-07-16). The status file must be
            // the exact path moos-open hands the pkexec'd helper.
            req.open("GET", "file://" + win.cacheDir + "/install.status", false)
            req.send()
            var t = req.responseText
            if (!t) return { pct: -1, phase: "", state: "running", reason: "" }
            var lines = t.split("\n")
            var pct = -1, phase = "", state = "running", reason = ""
            for (var i = 0; i < lines.length; i++) {
                var ln = lines[i].trim()
                if (ln === "") continue
                if (ln.indexOf("PHASE ") === 0) phase = ln.substring(6).trim()
                else if (ln.indexOf("PROGRESS ") === 0) pct = parseInt(ln.substring(9)) || 0
                else if (ln === "DONE") { state = "done"; pct = 100 }
                else if (ln.indexOf("FAIL") === 0) { state = "fail"; reason = ln.substring(4).trim() }
            }
            return { pct: pct, phase: phase, state: state, reason: reason }
        } catch (e) {
            return { pct: -1, phase: "", state: "running", reason: "" }
        }
    }

    Timer {
        id: instPoll
        interval: 450; repeat: true
        property int miss: 0
        property int polls: 0
        onTriggered: {
            instPoll.polls++
            var s = win.readInstall()
            var terminal = (s.state === "done" || s.state === "fail")
            // Stale-file grace: ignore a terminal verdict in the first beats (it can
            // be a previous run's line before the helper truncates).
            if (terminal && instPoll.polls <= 3) return
            if (s.phase !== "") win.instPhase = s.phase
            if (s.pct >= 0) {
                instPoll.miss = 0
                win.instPct = Math.max(win.instPct, s.pct)   // never go backwards
            } else {
                instPoll.miss++
                // ~90s of total silence with no terminal line → the dispatch failed.
                // Must comfortably exceed the helper's online ensure_network worst
                // case (45x1s + two systemctl restarts) so a legitimately slow
                // network-up is never mistaken for a stall. The helper also emits a
                // heartbeat during that wait, so this threshold is the backstop.
                if (instPoll.miss > 200 && !terminal) {
                    win.instState = "fail"
                    win.failReason = "stalled"
                    instPoll.stop()
                    return
                }
            }
            if (terminal) {
                instPoll.stop()
                if (s.state === "done") {
                    win.instPct = 100
                    win.instState = "done"
                    doneBeat.restart()
                } else {
                    win.instState = "fail"
                    win.failReason = s.reason || "generic"
                }
            }
        }
    }
    Timer { id: doneBeat; interval: 500; onTriggered: win.step = win.stepSuccess }

    // Shared palette-aware symbolic vocabulary; no per-window data-URL SVGs.
    readonly property var glyphAliases: ({
        "android": "android-apps", "brain": "ai", "doc": "document",
        "gamepad": "gaming", "gear": "settings", "mic": "microphone",
        "monitor": "system", "note": "music", "warn": "warning",
        "download": "install", "disk": "storage"
    })
    function glyphIcon(name) {
        return MoUI.SymbolCatalog.resolve(win.glyphAliases[name] || name || "spark")
    }
    component Glyph: MoUI.SymbolIcon {
        property string name: "spark"
        property color tint: win.txt
        symbol: win.glyphIcon(name)
        foreground: tint
    }

    Component.onCompleted: {
        loadDisks(); loadZoneLabels(); loadZones()
        if (win.fullScreenSetup) win.showFullScreen()
    }

    // ═══════════════════════════════ BACKGROUND ═══════════════════════════════
    // The boot screen's deep glass world, carried into setup (LiquidBackdrop.qml).
    LiquidBackdrop {
        id: backdrop
        anchors.fill: parent
        base: win.canvas
        accent: win.accent
        second: win.violet
        third: win.cyan
        alive: win.ambientAlive
        sustain: win.step === win.stepProgress && win.instState === "running"
        energy: win.step === win.stepProgress ? win.instPct / 100
              : win.step === win.stepSuccess ? 1 : 0
        Behavior on energy { NumberAnimation { duration: win.motionEnabled ? design.motionPortal : 0 } }
    }
    // Ambient motion runs only while someone can see it and the GPU draws it: the active,
    // visible installer with animations on. The software renderer (a VM, llvmpipe) repaints
    // the whole window per frame, so there the light holds still.
    readonly property bool ambientAlive: win.motionEnabled && win.active && win.visible
                                         && backdrop.GraphicsInfo.api !== GraphicsInfo.Software
    readonly property bool showRail: width >= 1024 && height >= 640
                                      && step !== stepWelcome && step !== stepSuccess
    readonly property real railWidth: showRail ? Math.min(width * 0.19, win.fs(208)) : 0
    // The steps, as a lit timeline down a pane of glass beside the questions.
    Item {
        id: rail
        visible: win.showRail
        width: win.railWidth
        anchors.top: parent.top; anchors.bottom: parent.bottom
        anchors.left: win.rtl ? undefined : parent.left
        anchors.right: win.rtl ? parent.right : undefined
        Rectangle {
            anchors.fill: parent
            color: Qt.alpha(win.surface, 0.42)
        }
        // The edge that faces the questions catches the light.
        Rectangle {
            width: 1
            anchors.top: parent.top; anchors.bottom: parent.bottom
            anchors.right: win.rtl ? undefined : parent.right
            anchors.left: win.rtl ? parent.left : undefined
            color: Qt.alpha(win.txt, 0.10)
        }
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: win.fs(18)
            spacing: 0
            LayoutMirroring.enabled: win.rtl
            LayoutMirroring.childrenInherit: true
            RowLayout {
                Layout.fillWidth: true
                spacing: win.fs(10)
                Image {
                    Layout.preferredHeight: win.fs(40); Layout.preferredWidth: win.fs(40)
                    source: "file:///usr/share/moos/moos-logo.svg"
                    sourceSize: Qt.size(Math.round(width * Screen.devicePixelRatio), Math.round(height * Screen.devicePixelRatio))
                    fillMode: Image.PreserveAspectFit
                    mipmap: true
                }
                Text {
                    text: "MoOS"
                    color: win.txt
                    font.family: win.uiFont; font.pixelSize: win.typePx(22); font.weight: Font.Bold
                }
                Item { Layout.fillWidth: true }
            }
            Item { Layout.preferredHeight: win.fs(28) }
            Repeater {
                model: win.stageNames
                delegate: Item {
                    id: railStep
                    objectName: "installerRailStep"
                    required property int index
                    required property string modelData
                    readonly property bool done: railStep.index < win.step
                    readonly property bool now: railStep.index === win.step
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.max(win.fs(44), railLabel.implicitHeight + win.fs(16))
                    // The connector to the next step: lit once this step is behind you.
                    Rectangle {
                        visible: railStep.index < win.stepCount - 1
                        x: node.x + node.width / 2 - 1
                        y: node.y + node.height
                        width: 2
                        height: railStep.height - node.height
                        color: railStep.done ? Qt.alpha(win.accent, 0.65) : Qt.alpha(win.txt, 0.14)
                        Behavior on color { ColorAnimation { duration: win.motionEnabled ? design.motionGeometry : 0 } }
                    }
                    // The current step sits in a lit capsule.
                    Rectangle {
                        anchors.fill: parent
                        anchors.topMargin: win.fs(2); anchors.bottomMargin: win.fs(2)
                        radius: height / 2
                        color: Qt.alpha(win.accent, 0.13)
                        border.width: 1; border.color: Qt.alpha(win.accent, 0.35)
                        opacity: railStep.now ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: win.motionEnabled ? design.motionPress : 0 } }
                    }
                    Rectangle {
                        id: node
                        anchors.left: parent.left; anchors.leftMargin: win.fs(10)
                        anchors.verticalCenter: parent.verticalCenter
                        width: win.fs(24); height: width; radius: width / 2
                        color: railStep.now ? win.accent : railStep.done ? Qt.alpha(win.accent, 0.22) : "transparent"
                        border.width: railStep.now || railStep.done ? 0 : 1
                        border.color: Qt.alpha(win.txt, 0.30)
                        Behavior on color { ColorAnimation { duration: win.motionEnabled ? design.motionPress : 0 } }
                        Glyph {
                            anchors.centerIn: parent
                            visible: railStep.done
                            width: win.fs(14); height: width
                            name: "check"; tint: win.accent
                        }
                        Text {
                            anchors.centerIn: parent
                            visible: !railStep.done
                            text: String(railStep.index + 1)
                            color: railStep.now ? win.accentText : win.txt2
                            font.family: win.uiFont; font.pixelSize: win.typePx(11); font.weight: Font.Bold
                        }
                    }
                    Text {
                        id: railLabel
                        objectName: "installerRailLabel"
                        anchors.left: node.right; anchors.leftMargin: win.fs(12)
                        anchors.right: parent.right; anchors.rightMargin: win.fs(8)
                        anchors.verticalCenter: parent.verticalCenter
                        horizontalAlignment: Text.AlignLeft
                        text: railStep.modelData
                        wrapMode: Text.WordWrap
                        font.family: win.uiFont; font.pixelSize: win.typePx(14)
                        font.weight: railStep.now ? Font.Bold : Font.Normal
                        color: railStep.now ? win.txt : railStep.done ? win.txt : win.txt2
                    }
                }
            }
            Item { Layout.fillHeight: true }
        }
    }

    // ═══════════════════════════════ ROOT ═════════════════════════════════════
    ColumnLayout {
        anchors.fill: parent
        // Logical leading space follows the mirrored layout.
        anchors.leftMargin: win.railWidth
        spacing: 0
        LayoutMirroring.enabled: win.rtl
        LayoutMirroring.childrenInherit: true

        // ───────────────────────────── HEADER ─────────────────────────────────
        Item {
            Layout.fillWidth: true
            // A short live-USB screen (640x480 leaves ~446 px) gives the page the header's slack.
            Layout.preferredHeight: win.fs(win.height < 560 ? 56 : 74)

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 28; anchors.rightMargin: 28
                spacing: 14

                Image {
                    source: "file:///usr/share/moos/moos-logo.png"
                    sourceSize.width: 34; sourceSize.height: 34
                    Layout.preferredWidth: win.fs(34); Layout.preferredHeight: win.fs(34)
                    opacity: win.showRail || win.step === win.stepWelcome ? 0 : 1
                    Behavior on opacity { NumberAnimation { duration: win.motionEnabled ? design.motionGeometry : 0 } }
                }

                Text {
                    text: win.stageNames[win.step]
                    color: win.txt
                    font.family: win.uiFont
                    font.pixelSize: win.typePx(15)
                    font.weight: Font.DemiBold
                    Accessible.role: Accessible.Heading
                }
                Item { Layout.fillWidth: true }

                Row {
                    visible: !win.showRail && win.step !== win.stepWelcome && win.step !== win.stepSuccess
                    spacing: 9
                    Repeater {
                        model: win.stepCount
                        delegate: Rectangle {
                            id: dot
                            required property int index
                            width: dot.index === win.step ? 26 : 8
                            height: 8
                            radius: height / 2
                            color: dot.index === win.step ? win.accent
                                 : dot.index < win.step
                                   ? Qt.rgba(win.accent.r, win.accent.g, win.accent.b, 0.45)
                                   : Qt.rgba(win.outline.r, win.outline.g, win.outline.b, 0.8)
                            Behavior on width { NumberAnimation { duration: win.motionEnabled ? design.motionPress : 0; easing.type: Easing.OutCubic } }
                            Behavior on color { ColorAnimation { duration: win.motionEnabled ? design.motionPress : 0 } }
                        }
                    }
                }

                Item { Layout.fillWidth: true }
                Text {
                    visible: win.step !== win.stepWelcome && win.step !== win.stepSuccess
                    text: win.tr("خطوة %1 من %2", "Step %1 of %2").arg(win.step + 1).arg(win.stepCount)
                    color: win.txt2
                    font.family: win.uiFont; font.pixelSize: win.typePx(13)
                }
                // Full-screen setup still lets a person look around before installing.
                Rectangle {
                    id: tryFirst
                    objectName: "installerTryFirst"
                    visible: win.fullScreenSetup && win.canLeave && win.step !== win.stepSuccess
                    Layout.preferredHeight: win.fs(36)
                    implicitWidth: tryRow.implicitWidth + win.fs(30)
                    radius: height / 2
                    // The MoOS corner: a command's top-trailing corner is square.
                    topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                    topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                    color: tryHover.hovered ? Qt.alpha(win.txt, 0.14) : Qt.alpha(win.txt, 0.07)
                    border.width: 1; border.color: Qt.alpha(win.txt, 0.16)
                    HoverHandler { id: tryHover }
                    TapHandler { onTapped: win.close() }
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: win.tr("جرّب MoOS أولاً", "Try MoOS first")
                    Accessible.onPressAction: win.close()
                    Keys.onReturnPressed: win.close()
                    Keys.onSpacePressed: win.close()
                    FocusRing { }
                    RowLayout {
                        id: tryRow
                        anchors.centerIn: parent
                        spacing: design.space2
                        Text {
                            text: win.tr("جرّب MoOS أولاً", "Try MoOS first")
                            color: win.txt
                            font.family: win.uiFont; font.pixelSize: win.typePx(13); font.weight: Font.DemiBold
                        }
                    }
                }
            }
        }

        // ───────────────────────────── STAGE ──────────────────────────────────
        // The pages and their Back/Next row, on the glass sheet when it is shown.
        Item {
            id: stage
            Layout.fillWidth: true
            Layout.fillHeight: true
            property real inset: win.sheetShown ? win.fs(18) : 0
            Behavior on inset { NumberAnimation { duration: win.motionEnabled ? design.motionGeometry : 0; easing.type: Easing.OutCubic } }
            MoUI.GlassSurface {
                id: sheet
                anchors.fill: parent
                anchors.margins: win.fs(18)
                anchors.bottomMargin: win.fs(22)
                depth: MoUI.Tokens.glassLevelDialog
                floating: false
                sheen: 0.06
                radius: MoUI.Tokens.radiusDialog
                surfaceColor: win.surface
                opacity: win.sheetShown ? 1 : 0
                visible: opacity > 0
                Behavior on opacity { NumberAnimation { duration: win.motionEnabled ? design.motionPage : 0; easing.type: Easing.OutCubic } }
            }
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: stage.inset
                anchors.bottomMargin: stage.inset > 0 ? win.fs(22) : 0
                spacing: 0
            // ─────────────────────────────── PAGES ────────────────────────────────
            StackLayout {
                id: pages
                Layout.fillWidth: true
                Layout.fillHeight: true
                currentIndex: win.step
                // A page arrives from the direction of travel, settling and brightening as it lands.
                opacity: 0.2 + 0.8 * win.pageReveal
                transform: [Translate { x: win.travelDirection * win.fs(34) * (1 - win.pageReveal) }, Scale { origin.x: pages.width / 2; origin.y: pages.height / 2; xScale: 0.982 + 0.018 * win.pageReveal; yScale: xScale }]

                // ════════ 0 · WELCOME / LANGUAGE ════════
                Item {
                    id: hero
                    readonly property bool wide: width >= win.fs(860)
                    readonly property real markSize: wide ? Math.min(hero.height * 0.58, hero.width * 0.34)
                                                          : win.shortScreen ? win.fs(64) : win.fs(hero.height < win.fs(440) ? 84 : 128)
                    // The welcome greets in both languages until a person picks one (the moment a new
                    // Mac says hello); after that it speaks the chosen language only.
                    property int greeting: 0
                    readonly property bool greeting_live: win.ambientAlive && !win.langChosen && win.step === win.stepWelcome
                    SequentialAnimation {
                        running: hero.greeting_live
                        // Two rounds of both languages, then the welcome rests on the person's own.
                        loops: 4
                        PauseAnimation { duration: win.motionEnabled ? 3200 : 0 }
                        NumberAnimation { target: greetingText; property: "opacity"; to: 0; duration: win.motionEnabled ? 420 : 0; easing.type: Easing.InOutQuad }
                        ScriptAction { script: hero.greeting = 1 - hero.greeting }
                        NumberAnimation { target: greetingText; property: "opacity"; to: 1; duration: win.motionEnabled ? 520 : 0; easing.type: Easing.InOutQuad }
                    }
                    onGreeting_liveChanged: if (!greeting_live) { greeting = 0; greetingText.opacity = 1 }

                    // The living mark: the boot screen's glass, on the leading side of a wide screen.
                    GlassMark {
                        id: heroMark
                        visible: hero.wide
                        width: hero.markSize; height: width
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.horizontalCenterOffset: (win.rtl ? 1 : -1) * hero.width * 0.22
                        motionAllowed: win.motionEnabled
                        alive: win.ambientAlive && win.step === win.stepWelcome
                        accent: win.accent; accent2: win.violet; disc: Qt.darker(win.canvas, 1.15)
                    }

                    FitPage {
                        anchors.top: parent.top; anchors.bottom: parent.bottom
                        anchors.left: parent.left
                        width: hero.wide ? hero.width * 0.52 : hero.width
                        // The column sits on the trailing half of a wide screen (the right in English,
                        // the left in Arabic), opposite the mark.
                        anchors.leftMargin: hero.wide && !win.rtl ? hero.width * 0.46 : 0
                        columnWidth: hero.wide ? win.fs(560) : win.fs(540)
                        padding: hero.wide ? win.fs(36) : 24
                        GlassMark {
                            visible: !hero.wide
                            Layout.alignment: Qt.AlignHCenter
                            Layout.preferredWidth: hero.markSize; Layout.preferredHeight: hero.markSize
                            motionAllowed: win.motionEnabled
                            alive: win.ambientAlive && win.step === win.stepWelcome
                            accent: win.accent; accent2: win.violet; disc: Qt.darker(win.canvas, 1.15)
                        }
                        Item { visible: !hero.wide; Layout.preferredHeight: win.fs(win.shortScreen ? 10 : 18) }
                        Text {
                            Layout.fillWidth: true
                            horizontalAlignment: hero.wide ? Text.AlignLeft : Text.AlignHCenter
                            text: win.tr("نظام تشغيل عربي أولاً", "An Arabic-first operating system")
                            color: win.accent
                            font.family: win.uiFont; font.pixelSize: win.typePx(14); font.weight: Font.DemiBold
                            font.letterSpacing: win.rtl ? 0 : 1.2
                        }
                        Item { Layout.preferredHeight: win.fs(8) }
                        Text {
                            id: greetingText
                            Layout.fillWidth: true
                            horizontalAlignment: hero.wide ? Text.AlignLeft : Text.AlignHCenter
                            // 0 is the setup language's own greeting, 1 the other one.
                            readonly property bool arabic: hero.greeting === 0 ? win.rtl : !win.rtl
                            text: arabic ? "مرحباً بك في MoOS" : "Welcome to MoOS"
                            wrapMode: Text.WordWrap
                            color: win.txt
                            font.family: win.uiFont; font.pixelSize: win.typePx(win.shortScreen ? 32 : 48); font.weight: Font.Bold
                            Accessible.role: Accessible.Heading
                            Accessible.name: win.tr("مرحباً بك في MoOS", "Welcome to MoOS")
                        }
                        Item { Layout.preferredHeight: win.fs(12) }
                        Text {
                            Layout.fillWidth: true
                            horizontalAlignment: hero.wide ? Text.AlignLeft : Text.AlignHCenter
                            text: win.tr("اختر لغة التثبيت وسطح المكتب. يمكنك تغييرها لاحقاً من الإعدادات.",
                                         "Choose the language for setup and your desktop. You can change it later in Settings.")
                            wrapMode: Text.WordWrap
                            color: win.txt2; font.family: win.uiFont; font.pixelSize: win.typePx(16)
                            lineHeight: 1.25
                        }
                        Item { Layout.preferredHeight: win.fs(win.shortScreen ? 16 : 26) }
                        RowLayout {
                            Layout.fillWidth: !hero.wide
                            Layout.alignment: hero.wide ? Qt.AlignLeading : Qt.AlignHCenter
                            spacing: win.fs(12)
                            Repeater {
                                model: [ { id: "ar", label: "العربية", sample: "من اليمين إلى اليسار", rtl: true },
                                         { id: "en", label: "English", sample: "Left to right", rtl: false } ]
                                delegate: MoUI.GlassSurface {
                                    id: langCard
                                    required property var modelData
                                    readonly property bool on: win.lang === langCard.modelData.id
                                    Layout.preferredWidth: win.fs(win.shortScreen ? 168 : 184)
                                    Layout.preferredHeight: Math.max(win.fs(win.shortScreen ? 70 : 86), langCol.implicitHeight + win.fs(24))
                                    depth: MoUI.Tokens.glassLevelPopover
                                    floating: true
                                    sheen: 0.06
                                    surfaceColor: win.surface
                                    selected: langCard.on
                                    hovered: langHover.hovered
                                    radius: MoUI.Tokens.radiusCard
                                    border.width: langCard.on ? 2 : 1
                                    HoverHandler { id: langHover }
                                    TapHandler { onTapped: win.chooseLang(langCard.modelData.id) }
                                    activeFocusOnTab: true
                                    Accessible.role: Accessible.Button
                                    Accessible.name: langCard.modelData.label
                                    Accessible.onPressAction: win.chooseLang(langCard.modelData.id)
                                    Keys.onReturnPressed: win.chooseLang(langCard.modelData.id)
                                    Keys.onSpacePressed: win.chooseLang(langCard.modelData.id)
                                    FocusRing { }
                                    ColumnLayout {
                                        id: langCol
                                        anchors.fill: parent
                                        anchors.margins: win.fs(12)
                                        spacing: win.fs(4)
                                        LayoutMirroring.enabled: langCard.modelData.rtl
                                        LayoutMirroring.childrenInherit: true
                                        RowLayout {
                                            Layout.fillWidth: true
                                            Text {
                                                Layout.fillWidth: true
                                                horizontalAlignment: Text.AlignLeft
                                                text: langCard.modelData.label
                                                color: win.txt
                                                font.family: win.uiFont; font.pixelSize: win.typePx(20)
                                                font.weight: langCard.on ? Font.Bold : Font.DemiBold
                                            }
                                            Glyph {
                                                visible: langCard.on
                                                Layout.preferredWidth: win.fs(20); Layout.preferredHeight: win.fs(20)
                                                name: "check"; tint: win.accent
                                            }
                                        }
                                        Text {
                                            Layout.fillWidth: true
                                            horizontalAlignment: Text.AlignLeft
                                            text: langCard.modelData.sample
                                            elide: Text.ElideRight
                                            color: win.txt2
                                            font.family: win.uiFont; font.pixelSize: win.typePx(13)
                                        }
                                    }
                                }
                            }
                        }

                        Item { Layout.preferredHeight: win.fs(win.shortScreen ? 18 : 30) }
                        Item {
                            Layout.alignment: hero.wide ? Qt.AlignLeading : Qt.AlignHCenter
                            Layout.preferredHeight: win.fs(56)
                            Layout.preferredWidth: Math.max(win.fs(220), beginRow.implicitWidth + win.fs(72))
                            // A soft glow under the primary action, the one bright thing on the screen.
                            Rectangle {
                                anchors.fill: beginButton
                                anchors.margins: -win.fs(6)
                                radius: height / 2
                                color: Qt.alpha(win.accent, beginHover.hovered ? 0.30 : 0.18)
                                Behavior on color { ColorAnimation { duration: win.motionEnabled ? design.motionFast : 0 } }
                            }
                            Rectangle {
                                id: beginButton
                                objectName: "installerWelcomeBegin"
                                anchors.fill: parent
                                radius: height / 2
                                // The MoOS corner: a command's top-trailing corner is square.
                                topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                                topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                                // Keep the theme's measured selection foreground/background pair.
                                color: win.accent
                                border.width: beginHover.hovered ? design.focusWidth : 0
                                border.color: Qt.alpha(win.accentText, 0.4)
                                HoverHandler { id: beginHover }
                                TapHandler { onTapped: win.goNext() }
                                activeFocusOnTab: true
                                Accessible.role: Accessible.Button
                                Accessible.name: win.tr("ابدأ التثبيت", "Start setup")
                                Accessible.onPressAction: win.goNext()
                                Keys.onReturnPressed: win.goNext()
                                Keys.onSpacePressed: win.goNext()
                                FocusRing { }
                                RowLayout {
                                    id: beginRow
                                    anchors.centerIn: parent
                                    spacing: win.fs(10)
                                    Text {
                                        text: win.tr("ابدأ التثبيت", "Start setup")
                                        color: win.accentText
                                        font.family: win.uiFont; font.pixelSize: win.typePx(17); font.weight: Font.Bold
                                    }
                                    Glyph {
                                        Layout.preferredWidth: win.fs(18); Layout.preferredHeight: win.fs(18)
                                        name: win.rtl ? "arrow-back" : "arrow"
                                        tint: win.accentText
                                    }
                                }
                            }
                        }
                    }
                }

                // ════════ 1 · WHAT MoOS IS (the honest sell) ════════
                FitPage {
                    id: sellPage
                    columnWidth: win.fs(880)
                    padding: 36
                    column.spacing: 0

                    PageEmblem { icon: "star" }

                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: win.tr("نظام واحد، متكامل", "One system, complete")
                        color: win.txt
                        font.family: win.uiFont; font.pixelSize: win.typePx(30); font.weight: Font.Bold
                    }
                    Item { Layout.preferredHeight: win.fs(8) }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: win.tr("بعد التثبيت، اختر مظهر سطح المكتب وافتح تطبيقاتك من مكان واحد.", "After installation, choose your desktop look and find your apps in one place.")
                        color: win.txt2
                        font.family: win.uiFont; font.pixelSize: win.typePx(14)
                    }
                    Item { Layout.preferredHeight: win.fs(30) }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 18
                        Repeater {
                            model: [
                                { glyph: "spark",  ar: "جاهز من أول إقلاع", ar2: "افتح متجر التطبيقات أو تعرّف على ميرا، مساعدتك الاختيارية، بعد تسجيل الدخول.",
                                  en: "Ready on first boot", en2: "Open Mo Store or meet Mira, your optional assistant, after signing in." },
                                { glyph: "shield", ar: "يحدّث نفسه بأمان", ar2: "تحديثات ذرّية كاملة، وإن ساء تحديث تعود للسابق بنقرة.",
                                  en: "Updates safely", en2: "Full atomic updates; if one goes wrong you roll back in a click." },
                                { glyph: "gear",   ar: "لك أنت", ar2: "عربي أو إنجليزي، فاتح أو داكن، ووجهة الجهاز تختارها بعد الإقلاع.",
                                  en: "Made yours", en2: "Arabic or English, light or dark, and you choose the machine's purpose after boot." }
                            ]
                            delegate: Rectangle {
                                id: sellCard
                                required property var modelData
                                Layout.fillWidth: true
                                // As tall as its own words (a narrow screen wraps them onto more
                                // lines); the row's tallest card sets the height of all three.
                                Layout.preferredHeight: Math.max(win.fs(214), sellCardCol.implicitHeight + 40)
                                Layout.fillHeight: true
                                radius: design.radiusCard
                                // The MoOS corner: the top-trailing corner is square.
                                topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                                topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                                color: Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.7)
                                border.width: 1
                                border.color: win.outline
                                ColumnLayout {
                                    id: sellCardCol
                                    anchors.fill: parent
                                    anchors.margins: 20
                                    spacing: design.space3
                                    Rectangle {
                                        Layout.preferredWidth: win.fs(56); Layout.preferredHeight: win.fs(56)
                                        radius: design.radiusCard
                                        // The MoOS corner: the top-trailing corner is square.
                                        topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                                        topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                                        color: Qt.rgba(win.accent.r, win.accent.g, win.accent.b, 0.16)
                                        Glyph {
                                            anchors.centerIn: parent
                                            name: sellCard.modelData.glyph; tint: win.accent
                                            width: 30; height: 30
                                        }
                                    }
                                    Text {
                                        text: win.tr(sellCard.modelData.ar, sellCard.modelData.en)
                                        color: win.txt
                                        font.family: win.uiFont; font.pixelSize: win.typePx(17); font.weight: Font.DemiBold
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: win.tr(sellCard.modelData.ar2, sellCard.modelData.en2)
                                        color: win.txt2
                                        font.family: win.uiFont; font.pixelSize: win.typePx(13); lineHeight: 1.3
                                        wrapMode: Text.WordWrap
                                    }
                                    Item { Layout.fillHeight: true }
                                }
                            }
                        }
                    }

                    Item { Layout.preferredHeight: win.fs(30) }
                    Rectangle {
                        objectName: "installerSellNext"
                        Layout.alignment: Qt.AlignHCenter
                        Layout.preferredHeight: win.fs(50)
                        implicitWidth: sellNextRow.implicitWidth + 60
                        radius: height / 2
                        // The MoOS corner: a command's top-trailing corner is square.
                        topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                        topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                        color: win.accent
                        border.width: sellNextHover.hovered ? design.focusWidth : 0
                        border.color: Qt.alpha(win.accentText, 0.4)
                        HoverHandler { id: sellNextHover }
                        TapHandler { onTapped: win.goNext() }
                        activeFocusOnTab: true
                        Accessible.role: Accessible.Button
                        Accessible.name: win.tr("التالي", "Next")
                        Keys.onReturnPressed: win.goNext()
                        Keys.onSpacePressed: win.goNext()
                        FocusRing { }
                        RowLayout {
                            id: sellNextRow
                            anchors.centerIn: parent
                            spacing: design.space2
                            Text {
                                text: win.tr("التالي", "Next")
                                color: win.accentText
                                font.family: win.uiFont; font.pixelSize: win.typePx(16); font.weight: Font.DemiBold
                            }
                        }
                    }
                    Item { Layout.preferredHeight: win.fs(8) }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: win.tr("رجوع", "Back")
                        color: win.txt2
                        font.family: win.uiFont; font.pixelSize: win.typePx(13)
                        TapHandler { onTapped: win.goBack() }
                        activeFocusOnTab: true
                        Accessible.role: Accessible.Button
                        Accessible.name: win.tr("أين نثبّت MoOS؟", "Where should MoOS go?")
                        Keys.onReturnPressed: win.goBack()
                        Keys.onSpacePressed: win.goBack()
                        FocusRing { }
                    }
                }

                // ════════ 2 · DISK SELECTION ════════
                FitPage {
                    id: diskPage
                    columnWidth: win.fs(820)
                    padding: 40
                    column.spacing: 0


                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: win.tr("أين نثبّت MoOS؟", "Where should MoOS go?")
                        color: win.txt
                        font.family: win.uiFont; font.pixelSize: win.typePx(30); font.weight: Font.Bold
                    }
                    Item { Layout.preferredHeight: win.fs(8) }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: win.separateDisk ? win.tr("اختر قرصاً مستقلاً لتهيئته. تبقى أقسام النظام الآخر على قرصها.",
                                                         "Choose a dedicated drive to format. The other system keeps its own partitions.")
                              : win.eligibleDisks().length === 1
                              ? win.tr("قرص واحد فقط — إليك تفاصيله. لن يُمحى شيء الآن.",
                                       "Only one disk — here are its details. Nothing is erased yet.")
                              : win.tr("اختر القرص. لن يُمحى شيء الآن — ستؤكّد لاحقاً.",
                                       "Pick a disk. Nothing is erased yet — you'll confirm later.")
                        color: win.txt2
                        font.family: win.uiFont; font.pixelSize: win.typePx(14)
                    }
                    Item { Layout.preferredHeight: win.fs(20) }

                    GridLayout {
                        Layout.fillWidth: true
                        Layout.bottomMargin: design.space3
                        columns: width >= win.fs(520) ? 2 : 1
                        columnSpacing: design.space3
                        rowSpacing: design.space2

                        Repeater {
                            model: [
                                { separate: false, icon: "disk",
                                  title: win.tr("قرص كامل", "Entire drive"),
                                  detail: win.tr("يمحو جميع أقسام القرص الذي ستختاره.",
                                                 "Erases every partition on the drive you select.") },
                                { separate: true, icon: "shield",
                                  title: win.tr("بجانب نظامي", "Keep my current system"),
                                  detail: win.tr("يثبّت MoOS على قرص فارغ منفصل.",
                                                 "Installs MoOS on a separate blank drive.") }
                            ]
                            delegate: RadioButton {
                                id: storageChoice
                                required property var modelData
                                objectName: modelData.separate ? "installerSeparateDisk" : "installerEntireDisk"
                                text: modelData.title
                                Accessible.description: modelData.detail
                                checked: win.separateDisk === modelData.separate
                                onClicked: win.separateDisk = modelData.separate
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                Layout.preferredWidth: win.fs(280)
                                padding: win.fs(14)
                                spacing: design.space2
                                indicator: null

                                background: Rectangle {
                                    radius: design.radiusCard
                                    topLeftRadius: LayoutMirroring.enabled ? design.radiusSquare : radius
                                    topRightRadius: LayoutMirroring.enabled ? radius : design.radiusSquare
                                    color: storageChoice.checked ? Qt.alpha(win.accent, 0.12)
                                         : storageChoice.hovered ? Qt.alpha(win.txt, 0.08) : Qt.alpha(win.txt, 0.035)
                                    border.width: storageChoice.checked ? 2 : 1
                                    border.color: storageChoice.checked ? win.accent : win.outline
                                    Behavior on color { ColorAnimation { duration: win.motionEnabled ? design.motionFast : 0 } }
                                }

                                contentItem: RowLayout {
                                    spacing: design.space2
                                    Glyph {
                                        Layout.preferredWidth: win.fs(23); Layout.preferredHeight: win.fs(23)
                                        name: storageChoice.modelData.icon
                                        tint: storageChoice.checked ? win.accent : win.txt
                                    }
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        spacing: design.space1
                                        Text {
                                            Layout.fillWidth: true
                                            text: storageChoice.text
                                            color: win.txt
                                            wrapMode: Text.WordWrap
                                            font.family: win.uiFont; font.pixelSize: win.typePx(16); font.weight: Font.DemiBold
                                        }
                                        Text {
                                            Layout.fillWidth: true
                                            text: storageChoice.modelData.detail
                                            color: win.txt2
                                            wrapMode: Text.WordWrap
                                            font.family: win.uiFont; font.pixelSize: win.typePx(13)
                                        }
                                    }
                                    Glyph {
                                        Layout.preferredWidth: win.fs(18); Layout.preferredHeight: win.fs(18)
                                        opacity: storageChoice.checked ? 1 : 0
                                        name: "check"
                                        tint: win.accent
                                    }
                                }
                                FocusRing { }
                            }
                        }
                    }

                    // probing spinner
                    ColumnLayout {
                        Layout.alignment: Qt.AlignHCenter
                        Layout.topMargin: 40
                        visible: win.probing
                        spacing: 14
                        BusyIndicator { Layout.alignment: Qt.AlignHCenter; running: win.probing }
                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            text: win.tr("نبحث عن الأقراص…", "Finding your disks…")
                            color: win.txt2; font.family: win.uiFont; font.pixelSize: win.typePx(14)
                        }
                    }

                    // empty state
                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.topMargin: 24
                        visible: !win.probing && win.eligibleDisks().length === 0
                        spacing: design.space4
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: win.fs(120)
                            radius: design.radiusCard
                            // The MoOS corner: the top-trailing corner is square.
                            topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                            topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                            color: win.dangerSoft
                            border.width: 1; border.color: win.danger
                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 20
                                spacing: design.space4
                                Glyph { name: "danger"; tint: win.danger; width: 30; height: 30 }
                                Text {
                                    Layout.fillWidth: true
                                    text: win.separateDisk ? win.tr("وصّل قرصاً فارغاً ثم أعد الفحص. لا يمكن تقسيم قرص نظامك من هنا.",
                                                 "Connect a blank drive and rescan. This installer cannot split your current system disk.")
                                         : win.tr("لم نعثر على قرص داخلي قابل للكتابة. تأكّد من توصيل القرص ثم أعد الفحص.",
                                                 "No writable internal disk found. Check that a drive is connected, then rescan.")
                                    color: win.txt
                                    font.family: win.uiFont; font.pixelSize: win.typePx(14); wrapMode: Text.WordWrap
                                }
                            }
                        }
                        Rectangle {
                            Layout.alignment: Qt.AlignHCenter
                            Layout.preferredHeight: win.fs(44)
                            implicitWidth: rescanRow.implicitWidth + 44
                            radius: height / 2
                            // The MoOS corner: a command's top-trailing corner is square.
                            topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                            topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                            color: rescanHover.hovered ? Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.95)
                                                       : Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.6)
                            border.width: 1; border.color: win.outline
                            HoverHandler { id: rescanHover }
                            TapHandler { onTapped: win.rescanDisks() }
                            activeFocusOnTab: true
                            Accessible.role: Accessible.Button
                            Accessible.name: win.tr("أعد الفحص", "Rescan")
                            Keys.onReturnPressed: win.rescanDisks()
                            Keys.onSpacePressed: win.rescanDisks()
                            FocusRing { }
                            RowLayout {
                                id: rescanRow
                                anchors.centerIn: parent
                                spacing: design.space2
                                Glyph { name: "refresh"; tint: win.txt; width: 17; height: 17 }
                                Text {
                                    text: win.tr("أعد الفحص", "Rescan")
                                    color: win.txt; font.family: win.uiFont; font.pixelSize: win.typePx(14)
                                }
                            }
                        }
                    }

                    // disk list
                    ColumnLayout {
                        id: diskCol
                        Layout.fillWidth: true
                        visible: !win.probing && win.eligibleDisks().length > 0
                        spacing: design.space3

                        Repeater {
                            model: win.eligibleDisks()
                            delegate: Rectangle {
                                id: diskCard
                                required property var modelData
                                readonly property bool selected: win.targetNode === diskCard.modelData.node
                                readonly property bool disabled: diskCard.modelData.tooSmall === true
                                Layout.fillWidth: true
                                Layout.preferredHeight: win.fs(96)
                                radius: design.radiusCard
                                // The MoOS corner: the top-trailing corner is square.
                                topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                                topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                                opacity: diskCard.disabled ? 0.5 : 1
                                color: Qt.rgba(win.surface.r, win.surface.g, win.surface.b,
                                               diskHover.hovered || diskCard.selected ? 0.95 : 0.6)
                                border.width: diskCard.selected ? 2 : 1
                                border.color: diskCard.selected ? win.accent : win.outline
                                Behavior on color { ColorAnimation { duration: win.motionEnabled ? design.motionPress : 0 } }
                                Behavior on border.color { ColorAnimation { duration: win.motionEnabled ? design.motionPress : 0 } }
                                enabled: !diskCard.disabled
                                activeFocusOnTab: !diskCard.disabled
                                Accessible.role: Accessible.RadioButton
                                Accessible.name: win.diskAccessibleName(diskCard.modelData)
                                Accessible.checkable: true
                                Accessible.checked: diskCard.selected
                                Accessible.onPressAction: if (!diskCard.disabled)
                                    win.selectDisk(diskCard.modelData)
                                HoverHandler { id: diskHover; enabled: !diskCard.disabled }
                                TapHandler {
                                    enabled: !diskCard.disabled
                                    onTapped: win.selectDisk(diskCard.modelData)
                                }
                                Keys.onReturnPressed: if (!diskCard.disabled)
                                    win.selectDisk(diskCard.modelData)
                                Keys.onSpacePressed: if (!diskCard.disabled)
                                    win.selectDisk(diskCard.modelData)
                                FocusRing { }

                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 18; anchors.rightMargin: 18
                                    spacing: design.space4

                                    Rectangle {
                                        Layout.preferredWidth: win.fs(56); Layout.preferredHeight: win.fs(56)
                                        radius: design.radiusCard
                                        // The MoOS corner: the top-trailing corner is square.
                                        topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                                        topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                                        color: diskCard.selected
                                               ? Qt.rgba(win.accent.r, win.accent.g, win.accent.b, 0.18)
                                               : Qt.rgba(win.raised.r, win.raised.g, win.raised.b, 0.9)
                                        Glyph {
                                            anchors.centerIn: parent
                                            name: "database"
                                            tint: diskCard.selected ? win.accent : win.txt
                                            width: 28; height: 28
                                        }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: design.space1
                                        Text {
                                            Layout.fillWidth: true
                                            // Localize the disk KIND (the drive about to be wiped
                                            // must read in the UI language); the model name is a
                                            // proper noun and stays as-is.
                                            text: win.tr(
                                                      diskCard.modelData.kind === "internal" ? "قرص داخلي"
                                                      : diskCard.modelData.kind === "removable" ? "قرص قابل للإزالة"
                                                      : diskCard.modelData.kind === "live" ? "قرص الإقلاع (USB)"
                                                      : diskCard.modelData.name,
                                                      diskCard.modelData.name)
                                                  + (diskCard.modelData.model ? " · " + diskCard.modelData.model : "")
                                            color: win.txt
                                            font.family: win.uiFont; font.pixelSize: win.typePx(16); font.weight: Font.DemiBold
                                            elide: Text.ElideRight
                                        }
                                        RowLayout {
                                            spacing: design.space2
                                            Text {
                                                text: diskCard.modelData.node + " · " + diskCard.modelData.sizeH
                                                color: win.txt2
                                                font.family: win.uiFont; font.pixelSize: win.typePx(13)
                                            }
                                            // data badge
                                            Rectangle {
                                                readonly property bool hasOS: diskCard.modelData.hasOS === true
                                                readonly property bool hasData: diskCard.modelData.hasData === true
                                                // Arabic lines are taller than Latin ones: the pill grows with its label.
                                                Layout.preferredHeight: Math.max(win.fs(20), badgeText.implicitHeight + win.fs(4))
                                                implicitWidth: badgeText.implicitWidth + win.fs(18)
                                                radius: height / 2
                                                color: hasOS ? Qt.rgba(win.violet.r, win.violet.g, win.violet.b, 0.16)
                                                     : hasData ? Qt.rgba(win.amber.r, win.amber.g, win.amber.b, 0.05)
                                                     : Qt.rgba(win.accent.r, win.accent.g, win.accent.b, 0.16)
                                                Text {
                                                    id: badgeText
                                                    anchors.centerIn: parent
                                                    text: parent.hasOS
                                                          ? win.tr("يحتوي نظام: " + (diskCard.modelData.osName || "غير معروف"),
                                                                   "Has " + (diskCard.modelData.osName || "an OS"))
                                                          : parent.hasData ? win.tr("يحتوي بيانات", "Has data")
                                                          : win.tr("لم تُرصد بيانات", "No data detected")
                                                    color: parent.hasOS ? win.violet : parent.hasData ? win.amber : win.accent
                                                    font.family: win.uiFont; font.pixelSize: win.typePx(11); font.weight: Font.DemiBold
                                                }
                                            }
                                            Text {
                                                visible: diskCard.disabled
                                                text: win.tr("صغير جداً للتثبيت", "Too small to install")
                                                color: win.danger
                                                font.family: win.uiFont; font.pixelSize: win.typePx(12)
                                            }
                                        }
                                    }

                                    // radio-style select
                                    Rectangle {
                                        Layout.preferredWidth: win.fs(26); Layout.preferredHeight: win.fs(26)
                                        radius: height / 2
                                        color: "transparent"
                                        border.width: 2
                                        border.color: diskCard.selected ? win.accent : win.outline
                                        Rectangle {
                                            anchors.centerIn: parent
                                            width: 13; height: 13; radius: 7
                                            color: win.accent
                                            visible: diskCard.selected
                                        }
                                    }
                                }
                            }
                        }

                        // warning strip for a selected disk with data/OS
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: warnStripCol.implicitHeight + 24
                            visible: {
                                var d = win.targetDisk()
                                return d && (d.hasOS === true || d.hasData === true)
                            }
                            radius: design.radiusCard
                            // The MoOS corner: the top-trailing corner is square.
                            topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                            topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                            color: win.dangerSoft
                            border.width: 1; border.color: win.danger
                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 12
                                spacing: design.space3
                                Glyph { name: "danger"; tint: win.danger; width: 22; height: 22; Layout.alignment: Qt.AlignTop }
                                ColumnLayout {
                                    id: warnStripCol
                                    Layout.fillWidth: true
                                    spacing: 2
                                    Text {
                                        Layout.fillWidth: true
                                        text: win.tr("هذا القرص يحتوي على بيانات. متابعة التثبيت ستمحوها كلها.",
                                                     "This disk has data on it. Continuing will erase all of it.")
                                        color: win.txt
                                        font.family: win.uiFont; font.pixelSize: win.typePx(13); wrapMode: Text.WordWrap
                                    }
                                }
                            }
                        }

                        // protected boot-USB row
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: win.fs(64)
                            visible: win.liveDisk() !== null
                            radius: design.radiusCard
                            // The MoOS corner: the top-trailing corner is square.
                            topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                            topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                            color: Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.35)
                            border.width: 1
                            border.color: Qt.rgba(win.outline.r, win.outline.g, win.outline.b, 0.6)
                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 18; anchors.rightMargin: 18
                                spacing: 14
                                Rectangle {
                                    Layout.preferredWidth: win.fs(40); Layout.preferredHeight: win.fs(40)
                                    radius: design.radiusControl
                                    color: Qt.rgba(win.raised.r, win.raised.g, win.raised.b, 0.7)
                                    Glyph { anchors.centerIn: parent; name: "lock"; tint: win.txt2; width: 20; height: 20 }
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: win.tr("قرص الإقلاع (USB) — محميّ، لن يُمَسّ",
                                                 "Boot drive (USB) — protected, never touched")
                                    color: win.txt2
                                    font.family: win.uiFont; font.pixelSize: win.typePx(13)
                                    elide: Text.ElideRight
                                }
                            }
                        }
                    }
                }

                // ════════ 3 · METHOD ════════
                FitPage {
                    id: methodPage
                    readonly property var drive: win.targetDisk()
                    columnWidth: win.fs(640)
                    padding: 36
                    column.spacing: design.space4

                    PageEmblem { icon: "database" }

                    Text {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.WordWrap
                        text: win.tr("خطة التخزين", "Your storage plan")
                        color: win.txt
                        font.family: win.uiFont; font.pixelSize: win.typePx(30); font.weight: Font.Bold
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: storagePlan.implicitHeight + win.fs(40)
                        radius: design.radiusCard
                        topLeftRadius: LayoutMirroring.enabled ? design.radiusSquare : radius
                        topRightRadius: LayoutMirroring.enabled ? radius : design.radiusSquare
                        border.width: 1
                        border.color: win.outline
                        color: win.surface

                        ColumnLayout {
                            id: storagePlan
                            anchors.fill: parent
                            anchors.margins: win.fs(20)
                            spacing: design.space3

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: design.space3
                                Glyph {
                                    Layout.preferredWidth: win.fs(36); Layout.preferredHeight: win.fs(36)
                                    name: "disk"
                                    tint: win.accent
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Text {
                                        Layout.fillWidth: true
                                        wrapMode: Text.Wrap
                                        horizontalAlignment: win.rtl ? Text.AlignRight : Text.AlignLeft
                                        textFormat: Text.PlainText
                                        text: methodPage.drive ? methodPage.drive.model || methodPage.drive.node : ""
                                        color: win.txt
                                        font.family: win.uiFont; font.pixelSize: win.typePx(20); font.weight: Font.Bold
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        wrapMode: Text.Wrap
                                        horizontalAlignment: win.rtl ? Text.AlignRight : Text.AlignLeft
                                        textFormat: Text.PlainText
                                        text: methodPage.drive ? methodPage.drive.node + "  ·  " + methodPage.drive.sizeH : ""
                                        color: win.txt2
                                        font.family: win.uiFont; font.pixelSize: win.typePx(14)
                                    }
                                }
                            }
                            MoUI.Separator {
                                Layout.fillWidth: true
                                Layout.preferredHeight: design.borderHairline
                                separatorColor: win.outline
                            }
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: design.space3
                                Glyph {
                                    Layout.preferredWidth: win.fs(20); Layout.preferredHeight: win.fs(20)
                                    name: win.separateDisk ? "shield" : "danger"
                                    tint: win.separateDisk ? win.accent : win.danger
                                }
                                Text {
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    text: win.separateDisk
                                          ? win.tr("يُهيّأ القرص الفارغ وحده. يمكنك اختيار النظام من قائمة إقلاع الجهاز.",
                                                   "Setup formats the blank drive. Choose a system from the firmware boot menu.")
                                          : win.tr("ستُمحى جميع الأقسام والملفات على هذا القرص عند تأكيد التثبيت.",
                                                   "All partitions and files on this drive are erased when you confirm installation.")
                                    color: win.txt
                                    font.family: win.uiFont; font.pixelSize: win.typePx(15)
                                }
                            }
                        }
                    }
                }

                // ════════ 4 · ACCOUNT ════════
                Item {
                    id: acctPage
                    Flickable {
                        id: accountFlick
                        anchors.fill: parent
                        contentWidth: width
                        contentHeight: acctCol.implicitHeight + 28
                        clip: true
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                        Keys.onPressed: (event) => MoUI.KeyboardViewport.pageScrollKeys(accountFlick, event)

                        ColumnLayout {
                            id: acctCol
                            width: Math.min(win.fs(560), acctPage.width - 80)
                            x: Math.max(40, (acctPage.width - width) / 2)
                            spacing: 0

                            PageEmblem { icon: "user" }

                            Item { Layout.preferredHeight: win.fs(6) }
                            Text {
                                Layout.alignment: Qt.AlignHCenter
                                text: win.tr("أنشئ حسابك", "Create your account")
                                color: win.txt
                                font.family: win.uiFont; font.pixelSize: win.typePx(30); font.weight: Font.Bold
                            }
                            Item { Layout.preferredHeight: win.fs(8) }
                            Text {
                                Layout.alignment: Qt.AlignHCenter
                                Layout.fillWidth: true
                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.WordWrap
                                text: win.tr("أنشئ حسابك الآمن. سيطلب MoOS كلمة السر دائماً عند تسجيل الدخول والقفل وإجراءات الإدارة.",
                                             "Create your secure account. MoOS always asks for your password at sign-in, lock, and admin actions.")
                                color: win.txt2
                                font.family: win.uiFont; font.pixelSize: win.typePx(14); lineHeight: 1.3
                            }
                            Item { Layout.preferredHeight: win.fs(22) }

                            // username
                            Text {
                                text: win.tr("اسم المستخدم", "Username")
                                color: win.txt2
                                font.family: win.uiFont; font.pixelSize: win.typePx(13)
                            }
                            Item { Layout.preferredHeight: win.fs(6) }
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.preferredHeight: win.fs(48)
                                radius: design.radiusControl
                                color: Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.7)
                                border.width: 1
                                border.color: !win.acctUserValid && win.acctUser !== "" ? win.danger
                                            : userInput.activeFocus ? win.accent : win.outline
                                TextInput {
                                    id: userInput
                                    activeFocusOnTab: true
                                    anchors.fill: parent
                                    anchors.leftMargin: 14; anchors.rightMargin: 14
                                    verticalAlignment: TextInput.AlignVCenter
                                    horizontalAlignment: win.rtl ? TextInput.AlignRight : TextInput.AlignLeft
                                    color: win.txt
                                    font.family: win.uiFont; font.pixelSize: win.typePx(15)
                                    clip: true; selectByMouse: true
                                    text: "moos"
                                    maximumLength: 32
                                    Accessible.name: win.tr("اسم المستخدم", "Username")
                                    onTextChanged: win.acctUser = text.toLowerCase()
                                }
                                FocusRing { visible: userInput.activeFocus }
                                Text {
                                    visible: userInput.text === ""
                                    anchors.verticalCenter: parent.verticalCenter
                                    anchors.left: win.rtl ? undefined : parent.left
                                    anchors.right: win.rtl ? parent.right : undefined
                                    anchors.leftMargin: 14; anchors.rightMargin: 14
                                    text: "moos"
                                    color: win.txt2; font.family: win.uiFont; font.pixelSize: win.typePx(15)
                                }
                            }
                            Text {
                                visible: !win.acctUserValid && win.acctUser !== ""
                                text: win.tr("أحرف إنجليزية صغيرة وأرقام و - _ فقط، تبدأ بحرف.",
                                             "Lowercase letters, digits, - and _; must start with a letter.")
                                color: win.danger
                                font.family: win.uiFont; font.pixelSize: win.typePx(11)
                                Layout.topMargin: 4
                            }
                            Item { Layout.preferredHeight: win.fs(16) }

                            // full name (optional)
                            Text {
                                text: win.tr("الاسم الكامل (اختياري)", "Full name (optional)")
                                color: win.txt2
                                font.family: win.uiFont; font.pixelSize: win.typePx(13)
                            }
                            Item { Layout.preferredHeight: win.fs(6) }
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.preferredHeight: win.fs(48)
                                radius: design.radiusControl
                                color: Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.7)
                                border.width: 1
                                border.color: fullInput.activeFocus ? win.accent : win.outline
                                TextInput {
                                    id: fullInput
                                    activeFocusOnTab: true
                                    anchors.fill: parent
                                    anchors.leftMargin: 14; anchors.rightMargin: 14
                                    verticalAlignment: TextInput.AlignVCenter
                                    horizontalAlignment: win.rtl ? TextInput.AlignRight : TextInput.AlignLeft
                                    color: win.txt
                                    font.family: win.uiFont; font.pixelSize: win.typePx(15)
                                    clip: true; selectByMouse: true
                                    maximumLength: 64
                                    Accessible.name: win.tr("الاسم الكامل (اختياري)", "Full name (optional)")
                                    onTextChanged: win.acctFull = text
                                }
                                FocusRing { visible: fullInput.activeFocus }
                            }
                            Item { Layout.preferredHeight: win.fs(22) }

                            // Password fields are mandatory. The installed login manager
                            // always shows its greeter; there is no automatic-sign-in path.
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 0
                                Item { Layout.preferredHeight: win.fs(16) }
                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: win.fs(48)
                                    radius: design.radiusControl
                                    color: Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.7)
                                    border.width: 1
                                    border.color: passInput.activeFocus ? win.accent : win.outline
                                    TextInput {
                                        id: passInput
                                        activeFocusOnTab: true
                                        anchors.fill: parent
                                        anchors.leftMargin: 14; anchors.rightMargin: 14
                                        verticalAlignment: TextInput.AlignVCenter
                                        color: win.txt; font.family: win.uiFont; font.pixelSize: win.typePx(15)
                                        echoMode: TextInput.Password; clip: true; selectByMouse: true
                                        Accessible.name: win.tr("كلمة السر", "Password")
                                        onTextChanged: win.acctPass = text
                                    }
                                    FocusRing { visible: passInput.activeFocus }
                                    Text {
                                        visible: passInput.text === ""
                                        anchors.verticalCenter: parent.verticalCenter
                                        anchors.left: win.rtl ? undefined : parent.left
                                        anchors.right: win.rtl ? parent.right : undefined
                                        anchors.leftMargin: 14; anchors.rightMargin: 14
                                        text: win.tr("كلمة السر", "Password")
                                        color: win.txt2; font.family: win.uiFont; font.pixelSize: win.typePx(15)
                                    }
                                }
                                Item { Layout.preferredHeight: win.fs(10) }
                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: win.fs(48)
                                    radius: design.radiusControl
                                    color: Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.7)
                                    border.width: 1
                                    border.color: win.acctPass2 !== "" && win.acctPass !== win.acctPass2 ? win.danger
                                                : pass2Input.activeFocus ? win.accent : win.outline
                                    TextInput {
                                        id: pass2Input
                                        activeFocusOnTab: true
                                        anchors.fill: parent
                                        anchors.leftMargin: 14; anchors.rightMargin: 14
                                        verticalAlignment: TextInput.AlignVCenter
                                        color: win.txt; font.family: win.uiFont; font.pixelSize: win.typePx(15)
                                        echoMode: TextInput.Password; clip: true; selectByMouse: true
                                        Accessible.name: win.tr("أعد كلمة السر", "Repeat password")
                                        onTextChanged: win.acctPass2 = text
                                    }
                                    FocusRing { visible: pass2Input.activeFocus }
                                    Text {
                                        visible: pass2Input.text === ""
                                        anchors.verticalCenter: parent.verticalCenter
                                        anchors.left: win.rtl ? undefined : parent.left
                                        anchors.right: win.rtl ? parent.right : undefined
                                        anchors.leftMargin: 14; anchors.rightMargin: 14
                                        text: win.tr("أعد كلمة السر", "Repeat password")
                                        color: win.txt2; font.family: win.uiFont; font.pixelSize: win.typePx(15)
                                    }
                                }
                                Text {
                                    visible: win.acctPass !== "" && win.acctPass.length < 8
                                    text: win.tr("مسموح، لكن كلمة أطول تكون أكثر أماناً.",
                                                 "Allowed, but a longer password is safer.")
                                    color: win.txt2
                                    font.family: win.uiFont; font.pixelSize: win.typePx(11)
                                    Layout.topMargin: 4
                                }
                                Text {
                                    visible: win.acctPass2 !== "" && win.acctPass !== win.acctPass2
                                    text: win.tr("كلمتا السر غير متطابقتين", "The passwords don't match")
                                    color: win.danger
                                    font.family: win.uiFont; font.pixelSize: win.typePx(11)
                                    Layout.topMargin: 4
                                }
                            }

                            Item { Layout.preferredHeight: win.fs(14) }
                            Text {
                                Layout.fillWidth: true
                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.WordWrap
                                text: win.tr("سيُنشأ حسابك عند أول إقلاع. يمكنك تعديل بياناتك لاحقاً من إعدادات النظام.",
                                             "Your account is created on first boot. You can change everything later in Settings.")
                                color: win.txt2
                                font.family: win.uiFont; font.pixelSize: win.typePx(13)
                            }
                            Item { Layout.preferredHeight: win.fs(8) }
                        }
                    }
                }

                // ════════ 5 · TIME ZONE ════════
                // The clock is the most-looked-at thing on the desktop, and it was the one thing
                // the install never asked about — it guessed from the LANGUAGE. Language is not
                // location (an Arabic speaker in Germany got Riyadh; an English one got UTC), so
                // the guess is only where this list starts. The zones come from tzdata's own
                // zone1970.tab, so the picker cannot drift from what /usr/share/zoneinfo has.
                Item {
                    id: zonePage
                    ColumnLayout {
                        id: zoneCol
                        width: Math.min(win.fs(560), zonePage.width - 80)
                        x: Math.max(40, (zonePage.width - width) / 2)
                        height: zonePage.height
                        spacing: 0

                        PageEmblem { icon: "globe" }

                        Item { Layout.preferredHeight: win.fs(6) }
                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            text: win.tr("منطقتك الزمنية", "Your time zone")
                            color: win.txt
                            font.family: win.uiFont; font.pixelSize: win.typePx(30); font.weight: Font.Bold
                        }
                        Item { Layout.preferredHeight: win.fs(8) }
                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.WordWrap
                            text: win.tr("ابحث عن مدينتك لضبط ساعة النظام. يمكنك تغيير المنطقة الزمنية لاحقاً.",
                                         "So the clock is right from the first minute. We picked a starting point — change it if you are somewhere else.")
                            color: win.txt2
                            font.family: win.uiFont; font.pixelSize: win.typePx(14); lineHeight: 1.3
                        }
                        Item { Layout.preferredHeight: win.fs(18) }

                        // search
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: win.fs(48)
                            radius: design.radiusControl
                            color: Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.7)
                            border.width: 1
                            border.color: zoneSearch.activeFocus ? win.accent : win.outline
                            TextInput {
                                id: zoneSearch
                                objectName: "installerZoneSearch"
                                activeFocusOnTab: true
                                Accessible.name: win.tr("ابحث عن منطقتك الزمنية", "Search for your time zone")
                                anchors.fill: parent
                                anchors.leftMargin: 14; anchors.rightMargin: 14
                                verticalAlignment: TextInput.AlignVCenter
                                horizontalAlignment: win.rtl ? TextInput.AlignRight : TextInput.AlignLeft
                                color: win.txt
                                font.family: win.uiFont; font.pixelSize: win.typePx(15)
                                clip: true; selectByMouse: true
                                onTextChanged: win.zoneFilter = text
                            }
                            Text {
                                visible: zoneSearch.text === ""
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.left: win.rtl ? undefined : parent.left
                                anchors.right: win.rtl ? parent.right : undefined
                                anchors.leftMargin: 14; anchors.rightMargin: 14
                                text: win.tr("ابحث… مثلاً برلين أو Berlin", "Search… e.g. Berlin")
                                color: win.txt2; font.family: win.uiFont; font.pixelSize: win.typePx(15)
                            }
                        }
                        Item { Layout.preferredHeight: win.fs(12) }
                        Text {
                            Layout.fillWidth: true
                            text: win.tr("المنطقة المختارة: ", "Selected zone: ") + win.zoneLabel(win.tz)
                            color: win.txt2
                            font.family: win.uiFont; font.pixelSize: win.typePx(13)
                            wrapMode: Text.WordWrap
                        }
                        Text {
                            Layout.fillWidth: true
                            visible: !win.zoneLabelsReady
                            text: win.tr("تعذّرت قراءة الأسماء المعرّبة. ابحث بالاسم الإنجليزي مثل Berlin.",
                                         "Localized names are unavailable. Search by the English name, such as Berlin.")
                            color: win.txt2
                            font.family: win.uiFont; font.pixelSize: win.typePx(13)
                            wrapMode: Text.WordWrap
                        }
                        Item { Layout.preferredHeight: win.fs(8) }

                        // the list
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.bottomMargin: 18
                            radius: design.radiusControl
                            color: Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.45)
                            border.width: 1; border.color: win.outline
                            clip: true

                            ListView {
                                id: zoneList
                                objectName: "installerZoneList"
                                anchors.fill: parent
                                anchors.margins: 6
                                clip: true
                                model: win.zonesFiltered()
                                currentIndex: -1
                                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                                Keys.onPressed: (event) => MoUI.KeyboardViewport.pageScrollKeys(zoneList, event)

                                // Scroll the pick into view, or the promise above is a lie: sorted
                                // alphabetically this list parks on "Africa › Abidjan", so the page
                                // said "we picked a starting point" while the screen showed nothing
                                // picked — the pre-selection existed only in the recipe.
                                //
                                // The height guard is the whole trick. Component.onCompleted runs
                                // BEFORE the layout has given this view a size: measured, height was
                                // -12 (anchors.fill of a parent still at 0, minus the 6px margins),
                                // and positionViewAtIndex on a negative height silently lands
                                // somewhere near the end of the list. The index was right all along
                                // (Europe/Berlin = 245 of 312) — the viewport was not. So reveal only
                                // once there is a real viewport, and only ONCE, or a later relayout
                                // would yank the list back while the user is reading it.
                                property bool revealed: false
                                function revealPick() {
                                    if (revealed || height <= 0 || !model || win.tz === "") return
                                    var i = model.indexOf(win.tz)
                                    if (i < 0) return
                                    positionViewAtIndex(i, ListView.Center)
                                    revealed = true
                                }
                                onHeightChanged: revealPick()
                                onModelChanged: revealPick()
                                Component.onCompleted: revealPick()
                                delegate: Rectangle {
                                    required property string modelData
                                    objectName: "installerZoneChoice_" + modelData
                                    width: zoneList.width - 12
                                    height: 40
                                    radius: design.radiusSmall
                                    readonly property bool picked: modelData === win.tz
                                    color: picked ? Qt.rgba(win.accent.r, win.accent.g, win.accent.b, 0.18)
                                         : zoneHover.hovered ? Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.9)
                                         : "transparent"
                                    border.width: picked ? 1 : 0
                                    border.color: win.accent
                                    HoverHandler { id: zoneHover }
                                    TapHandler { onTapped: win.tz = modelData }
                                    activeFocusOnTab: true
                                    Accessible.role: Accessible.Button
                                    // modelData directly: this IS the delegate root, so
                                    // `parent` here is the ListView contentItem, which has
                                    // no modelData — that produced a TypeError on every
                                    // created row and an unnamed control for readers.
                                    Accessible.name: win.zoneLabel(modelData)
                                    Keys.onReturnPressed: win.tz = modelData
                                    Keys.onSpacePressed: win.tz = modelData
                                    FocusRing { }
                                    Text {
                                        anchors.verticalCenter: parent.verticalCenter
                                        anchors.left: win.rtl ? undefined : parent.left
                                        anchors.right: win.rtl ? parent.right : undefined
                                        anchors.leftMargin: 12; anchors.rightMargin: 12
                                        width: parent.width - 24
                                        elide: Text.ElideRight
                                        text: win.zoneLabel(parent.modelData)
                                        color: parent.picked ? win.txt : win.txt2
                                        font.family: win.uiFont; font.pixelSize: win.typePx(14)
                                        font.weight: parent.picked ? Font.DemiBold : Font.Normal
                                    }
                                }
                            }
                            // The list never reads empty-and-silent: a failed read or a filter that
                            // matches nothing says so, instead of looking like a broken app.
                            Text {
                                anchors.centerIn: parent
                                width: parent.width - 40
                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.WordWrap
                                visible: zoneList.count === 0
                                text: win.zones.length === 0
                                      ? win.tr("تعذّرت قراءة قائمة المناطق — سنكمل بـ " + win.tz,
                                               "Could not read the zone list — we will use " + win.tz)
                                      : win.tr("ما في منطقة بهذا الاسم", "No zone matches that")
                                color: win.txt2
                                font.family: win.uiFont; font.pixelSize: win.typePx(14)
                            }
                        }
                    }
                }

                // ════════ 6 · CONFIRM (point of no return) ════════
                FitPage {
                    id: confirmPage
                    readonly property var d: win.targetDisk()

                    columnWidth: win.fs(560)
                    padding: 40
                    column.spacing: 0

                    Rectangle {
                        Layout.alignment: Qt.AlignHCenter
                        Layout.preferredWidth: win.fs(72); Layout.preferredHeight: win.fs(72)
                        radius: height / 2
                        color: win.dangerSoft
                        border.width: 2; border.color: win.danger
                        Glyph { anchors.centerIn: parent; name: "danger"; tint: win.danger; width: 34; height: 34 }
                    }
                    Item { Layout.preferredHeight: win.fs(20) }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: win.tr("تأكيد تهيئة القرص", "Confirm drive formatting")
                        color: win.txt
                        font.family: win.uiFont; font.pixelSize: win.typePx(28); font.weight: Font.Bold
                    }
                    Item { Layout.preferredHeight: win.fs(10) }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.WordWrap
                        text: win.tr("تأكّد من التفاصيل. بعد هذه الخطوة يبدأ المسح ولا يمكن التراجع.",
                                     "Check the details. After this, erasing begins and can't be undone.")
                        color: win.txt2
                        font.family: win.uiFont; font.pixelSize: win.typePx(14); lineHeight: 1.3
                    }
                    Item { Layout.preferredHeight: win.fs(22) }

                    // summary card
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: summaryCol.implicitHeight + 32
                        radius: design.radiusCard
                        // The MoOS corner: the top-trailing corner is square.
                        topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                        topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                        color: Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.7)
                        border.width: 1; border.color: win.outline
                        ColumnLayout {
                            id: summaryCol
                            anchors.fill: parent
                            anchors.margins: 16
                            spacing: 10
                            Repeater {
                                model: [
                                    { ar: "القرص", en: "Disk",   v: confirmPage.d ? confirmPage.d.node : "—", danger: false },
                                    { ar: "الموديل", en: "Model", v: confirmPage.d ? (confirmPage.d.model || "—") : "—", danger: false },
                                    { ar: "الحجم", en: "Size",   v: confirmPage.d ? confirmPage.d.sizeH : "—", danger: false },
                                    { ar: "الإجراء", en: "Action", v: win.tr("سيُمحى بالكامل", "Will be fully erased"), danger: true },
                                    { ar: "النتيجة", en: "Result", v: win.separateDisk ? win.tr("MoOS على قرص منفصل", "MoOS on a separate drive") : win.tr("MoOS على القرص المختار", "MoOS on the selected drive"), danger: false }
                                ]
                                delegate: RowLayout {
                                    id: sumRow
                                    required property var modelData
                                    Layout.fillWidth: true
                                    spacing: design.space3
                                    Text {
                                        Layout.preferredWidth: win.fs(88)
                                        text: win.tr(sumRow.modelData.ar, sumRow.modelData.en)
                                        color: win.txt2
                                        font.family: win.uiFont; font.pixelSize: win.typePx(13)
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: sumRow.modelData.v
                                        color: win.txt
                                        font.family: win.uiFont; font.pixelSize: win.typePx(14)
                                        font.weight: sumRow.modelData.danger ? Font.DemiBold : Font.Normal
                                        horizontalAlignment: win.rtl ? Text.AlignLeft : Text.AlignRight
                                        elide: Text.ElideRight
                                    }
                                }
                            }
                        }
                    }

                    // re-validation banner (target changed / vanished)
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.topMargin: 14
                        Layout.preferredHeight: win.fs(52)
                        visible: confirmPage.d === null || win.targetNode === win.liveNode
                        radius: design.radiusControl
                        color: win.dangerSoft
                        border.width: 1; border.color: win.danger
                        RowLayout {
                            anchors.fill: parent
                            anchors.margins: 12
                            spacing: 10
                            Glyph { name: "danger"; tint: win.danger; width: 20; height: 20 }
                            Text {
                                Layout.fillWidth: true
                                text: win.tr("تغيّر القرص المختار. عد واختر من جديد.",
                                             "The selected disk changed. Go back and choose again.")
                                color: win.txt; font.family: win.uiFont; font.pixelSize: win.typePx(13); wrapMode: Text.WordWrap
                            }
                        }
                    }

                    Item { Layout.preferredHeight: win.fs(22) }

                    // hold-to-erase control
                    Rectangle {
                        id: holdBtn
                        objectName: "installerConfirmHold"
                        readonly property bool armed: confirmPage.d !== null && win.targetNode !== win.liveNode
                        onActiveFocusChanged: if (!activeFocus) endHold()
                        onVisibleChanged: if (!visible && holdTimer) endHold()
                        property real hold: 0
                        function beginHold() {
                            if (!holdBtn.armed || holdTimer.running) return
                            holdBtn.hold = 0
                            holdTimer.start()
                        }
                        function endHold() {
                            holdTimer.stop()
                            if (holdBtn.hold < 1) holdBtn.hold = 0
                        }
                        Layout.fillWidth: true
                        Layout.preferredHeight: win.fs(56)
                        radius: height / 2
                        // The MoOS corner: a command's top-trailing corner is square.
                        topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                        topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                        opacity: holdBtn.armed ? 1 : 0.5
                        color: win.dangerSoft
                        border.width: 1.5; border.color: win.danger
                        enabled: holdBtn.armed
                        activeFocusOnTab: holdBtn.armed
                        Accessible.role: Accessible.Button
                        Accessible.name: win.tr("اضغط مطوّلاً للمسح والتثبيت",
                                                "Press and hold to erase and install")
                        Accessible.description: win.tr(
                            "استمر بالضغط لمدة 1.6 ثانية. سيُمسح القرص المحدد.",
                            "Hold for 1.6 seconds. The selected disk will be erased.")
                        Accessible.pressed: holdTimer.running
                        FocusRing { }

                        // Keep progress out of the label's paint.  The old solid
                        // fill crossed behind one text item, so no single ink
                        // colour could contrast with both the unfilled light card
                        // and the filled danger colour.
                        Rectangle {
                            id: holdTrack
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            anchors.leftMargin: win.fs(14)
                            anchors.rightMargin: win.fs(14)
                            anchors.bottomMargin: win.fs(8)
                            height: win.fs(4)
                            radius: height / 2
                            color: Qt.rgba(win.danger.r, win.danger.g, win.danger.b, 0.20)
                            Rectangle {
                                width: parent.width * holdBtn.hold
                                height: parent.height
                                radius: parent.radius
                                color: win.danger
                            }
                        }
                        Text {
                            anchors.centerIn: parent
                            text: holdBtn.hold > 0.02
                                  ? win.tr("استمر بالضغط…", "Keep holding…")
                                  : win.tr("اضغط مطوّلاً للمسح والتثبيت", "Press and hold to erase & install")
                            color: win.txt
                            font.family: win.uiFont; font.pixelSize: win.typePx(15); font.weight: Font.DemiBold
                        }
                        Timer {
                            id: holdTimer
                            interval: 16; repeat: true
                            onTriggered: {
                                holdBtn.hold += 16 / 1600
                                if (holdBtn.hold >= 1) {
                                    holdBtn.hold = 1
                                    holdTimer.stop()
                                    win.startInstall()
                                }
                            }
                        }
                        MouseArea {
                            anchors.fill: parent
                            enabled: holdBtn.armed
                            // Always start from zero: a completed hold leaves hold==1
                            // (startInstall never resets it), and revisiting Confirm
                            // must not let one tap re-fire the irreversible wipe.
                            onPressed: {
                                holdBtn.forceActiveFocus(Qt.MouseFocusReason)
                                holdBtn.beginHold()
                            }
                            onReleased: holdBtn.endHold()
                            onCanceled: holdBtn.endHold()
                        }
                        Keys.onPressed: (event) => {
                            if (event.key !== Qt.Key_Space
                                    && event.key !== Qt.Key_Return
                                    && event.key !== Qt.Key_Enter) return
                            event.accepted = true
                            if (!event.isAutoRepeat) holdBtn.beginHold()
                        }
                        Keys.onReleased: (event) => {
                            if (event.key !== Qt.Key_Space
                                    && event.key !== Qt.Key_Return
                                    && event.key !== Qt.Key_Enter) return
                            event.accepted = true
                            if (!event.isAutoRepeat) holdBtn.endHold()
                        }
                    }
                    Item { Layout.preferredHeight: win.fs(14) }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: win.tr("تراجع، لم أتأكد بعد", "Go back, I'm not sure yet")
                        color: win.txt2
                        font.family: win.uiFont; font.pixelSize: win.typePx(14)
                        TapHandler { onTapped: win.goBack() }
                        activeFocusOnTab: true
                        Accessible.role: Accessible.Button
                        Accessible.name: win.tr("تراجع، لم أتأكد بعد", "Go back, I'm not sure yet")
                        Keys.onReturnPressed: win.goBack()
                        Keys.onSpacePressed: win.goBack()
                        FocusRing { }
                    }
                }

                // ════════ 6 · PROGRESS ════════
                FitPage {
                    id: progressPage
                    columnWidth: win.fs(620)
                    padding: 40
                    column.spacing: 0

                    // The boot screen's glass mark, its rim filling as the install advances.
                    GlassMark {
                        Layout.alignment: Qt.AlignHCenter
                        visible: win.instState !== "fail"
                        readonly property real side: win.shortScreen ? win.fs(104) : Math.min(win.fs(210), progressPage.height * 0.34)
                        Layout.preferredWidth: side; Layout.preferredHeight: side
                        motionAllowed: win.motionEnabled
                        alive: win.ambientAlive && win.step === win.stepProgress && win.instState === "running"
    sustain: win.instState === "running"
                        progress: win.instPct / 100
                        done: win.instState === "done"
                        accent: win.accent; accent2: win.violet; disc: Qt.darker(win.canvas, 1.15)
                    }
                    // fail icon
                    Rectangle {
                        Layout.alignment: Qt.AlignHCenter
                        Layout.preferredWidth: win.fs(96); Layout.preferredHeight: win.fs(96)
                        visible: win.instState === "fail"
                        radius: win.fs(48)
                        color: win.dangerSoft
                        border.width: 2; border.color: win.danger
                        Glyph { anchors.centerIn: parent; name: "danger"; tint: win.danger; width: 44; height: 44 }
                    }

                    Item { Layout.preferredHeight: win.fs(24) }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: win.instState === "fail"
                              ? win.tr("تعثّر التثبيت", "Installation stopped")
                              : win.tr("نثبّت MoOS…", "Installing MoOS…")
                        color: win.txt
                        font.family: win.uiFont; font.pixelSize: win.typePx(30); font.weight: Font.Bold
                    }
                    Item { Layout.preferredHeight: win.fs(10) }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.WordWrap
                        visible: win.instState !== "fail"
                        text: win.tr("قد يستغرق بضع دقائق. لا تفصل الطاقة ولا تنزع USB بعد.",
                                     "This can take a few minutes. Don't cut power or remove the USB yet.")
                        color: win.txt2
                        font.family: win.uiFont; font.pixelSize: win.typePx(14); lineHeight: 1.3
                    }
                    Item { Layout.preferredHeight: win.fs(24) }

                    // Where the install is: five phases, the finished ones checked, the current one lit.
                    RowLayout {
                        Layout.fillWidth: true
                        visible: win.instState !== "fail"
                        spacing: win.fs(6)
                        readonly property int current: ["partition", "format", "copy", "bootloader", "finalize"].indexOf(win.instPhase)
                        id: phaseRow
                        Repeater {
                            model: ["partition", "format", "copy", "bootloader", "finalize"]
                            delegate: ColumnLayout {
                                id: phaseStep
                                required property int index
                                required property string modelData
                                readonly property bool doneStep: phaseRow.current > phaseStep.index || win.instState === "done"
                                readonly property bool now: win.instPhase === modelData && win.instState === "running"
                                Layout.fillWidth: true
                                spacing: win.fs(6)
                                Rectangle {
                                    Layout.alignment: Qt.AlignHCenter
                                    Layout.preferredWidth: win.fs(40); Layout.preferredHeight: win.fs(40)
                                    radius: width / 2
                                    color: phaseStep.now ? win.accent
                                         : phaseStep.doneStep ? Qt.alpha(win.accent, 0.20) : Qt.alpha(win.txt, 0.06)
                                    border.width: 1
                                    border.color: phaseStep.now || phaseStep.doneStep ? win.accent : Qt.alpha(win.txt, 0.18)
                                    Behavior on color { ColorAnimation { duration: win.motionEnabled ? design.motionPress : 0 } }
                                    Glyph {
                                        anchors.centerIn: parent
                                        width: win.fs(19); height: win.fs(19)
                                        name: phaseStep.doneStep ? "check"
                                      : ({ partition: "disk", format: "settings", copy: "download", bootloader: "system", finalize: "star" })[phaseStep.modelData]
                                        tint: phaseStep.now ? win.accentText : phaseStep.doneStep ? win.accent : win.txt2
                                    }
                                }
                                Text {
                                    Layout.fillWidth: true
                                    horizontalAlignment: Text.AlignHCenter
                                    text: win.phaseLabel(phaseStep.modelData)
                                    elide: Text.ElideRight
                                    color: phaseStep.now ? win.txt : win.txt2
                                    font.family: win.uiFont; font.pixelSize: win.typePx(12)
                                    font.weight: phaseStep.now ? Font.DemiBold : Font.Normal
                                }
                            }
                        }
                    }
                    Item { Layout.preferredHeight: win.fs(12) }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        visible: win.instState !== "fail"
                        // Western "45%" on both paths: instPct is a Number (always
                        // Western digits), so the old Arabic "٪" produced mixed script
                        // ("45٪"). One sign that matches the digits, no bidi surprises.
                        text: win.instPct + "%  ·  " + win.phaseLabel(win.instPhase)
                        color: win.txt
                        font.family: win.uiFont; font.pixelSize: win.typePx(20); font.weight: Font.Bold
                    }

                    // reassurance (running)
                    Item { Layout.preferredHeight: win.fs(18); visible: win.instState !== "fail" }
                    // While the disk is written: what is waiting on the other side, one tip at a time.
                    MoUI.GlassSurface {
                        id: tipCard
                        Layout.fillWidth: true
                        visible: win.instState !== "fail"
                        Layout.preferredHeight: tipBody.implicitHeight + win.fs(28)
                        depth: MoUI.Tokens.glassLevelPopover
                        floating: true
                        sheen: 0.05
                        surfaceColor: win.surface
                        radius: MoUI.Tokens.radiusCard
                        property int tip: 0
                        readonly property var tips: [
                            { icon: "boxes", ar: "متجر Mo: تطبيقات لينكس وأندرويد وويندوز في مكان واحد.",
                              en: "Mo Store: Linux, Android and Windows apps in one place." },
                            { icon: "ai", ar: "ميرا مساعدتك الذكية — اختيارية، وتوقفها متى شئت.",
                              en: "Mira is your assistant — optional, and off whenever you like." },
                            { icon: "safe-update", ar: "تحديثات موقّعة وذرّية: إن تعثّر تحديث تعود إلى السابق بنقرة.",
                              en: "Signed, atomic updates: if one goes wrong, roll back in one click." },
                            { icon: "ui", ar: "الزجاج السائل: اختر لونك وخطك ومظهرك من الإعدادات.",
                              en: "Liquid Glass: pick your colours, font and look in Settings." }
                        ]
                        Timer {
                            interval: 6500; repeat: true
                            running: win.step === win.stepProgress && win.instState === "running" && win.visible
                            onTriggered: tipCard.tip = (tipCard.tip + 1) % tipCard.tips.length
                        }
                        RowLayout {
                            id: tipBody
                            anchors.left: parent.left; anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.margins: win.fs(16)
                            spacing: win.fs(12)
                            Glyph {
                                Layout.preferredWidth: win.fs(22); Layout.preferredHeight: win.fs(22)
                                name: tipCard.tips[tipCard.tip].icon
                                tint: win.accent
                            }
                            Text {
                                Layout.fillWidth: true
                                text: win.tr(tipCard.tips[tipCard.tip].ar, tipCard.tips[tipCard.tip].en)
                                wrapMode: Text.WordWrap
                                color: win.txt
                                font.family: win.uiFont; font.pixelSize: win.typePx(14)
                            }
                        }
                    }
                    Item { Layout.preferredHeight: win.fs(10); visible: win.instState !== "fail" }
                    Text {
                        Layout.fillWidth: true
                        visible: win.instState !== "fail"
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.WordWrap
                        text: win.tr("اترك وسيط التثبيت متصلاً إلى أن تظهر رسالة اكتمال التثبيت.",
                                     "Keep the installation media connected until setup confirms completion.")
                        color: win.txt2
                        font.family: win.uiFont; font.pixelSize: win.typePx(13)
                    }

                    // failure block
                    ColumnLayout {
                        Layout.fillWidth: true
                        visible: win.instState === "fail"
                        spacing: 14
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: failCol.implicitHeight + 28
                            radius: design.radiusCard
                            // The MoOS corner: the top-trailing corner is square.
                            topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                            topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                            color: win.dangerSoft
                            border.width: 1; border.color: win.danger
                            ColumnLayout {
                                id: failCol
                                anchors.fill: parent
                                anchors.margins: 14
                                spacing: design.space2
                                Text {
                                    Layout.fillWidth: true
                                    text: win.failText(win.failReason)
                                    color: win.txt
                                    font.family: win.uiFont; font.pixelSize: win.typePx(14); wrapMode: Text.WordWrap
                                }
                                Text {
                                    text: win.tr("عرض التفاصيل: ", "Details: ") + "FAIL " + win.failReason
                                    color: win.txt2
                                    font.family: win.uiFont; font.pixelSize: win.typePx(11); opacity: 0.7
                                }
                            }
                        }
                        RowLayout {
                            Layout.alignment: Qt.AlignHCenter
                            spacing: design.space3
                            Rectangle {
                                Layout.preferredHeight: win.fs(46)
                                implicitWidth: retryRow.implicitWidth + 48
                                radius: height / 2
                                // The MoOS corner: a command's top-trailing corner is square.
                                topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                                topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                                color: win.accent
                                border.width: retryHover.hovered ? design.focusWidth : 0
                                border.color: Qt.alpha(win.accentText, 0.4)
                                HoverHandler { id: retryHover }
                                TapHandler { onTapped: win.startInstall() }
                                activeFocusOnTab: true
                                Accessible.role: Accessible.Button
                                Accessible.name: win.tr("أعد المحاولة", "Retry")
                                Keys.onReturnPressed: win.startInstall()
                                Keys.onSpacePressed: win.startInstall()
                                FocusRing { }
                                RowLayout {
                                    id: retryRow
                                    anchors.centerIn: parent
                                    spacing: design.space2
                                    Glyph { name: "refresh"; tint: win.accentText; width: 16; height: 16 }
                                    Text {
                                        text: win.tr("أعد المحاولة", "Retry")
                                        color: win.accentText
                                        font.family: win.uiFont; font.pixelSize: win.typePx(15); font.weight: Font.DemiBold
                                    }
                                }
                            }
                            Rectangle {
                                Layout.preferredHeight: win.fs(46)
                                implicitWidth: otherRow.implicitWidth + 44
                                radius: height / 2
                                // The MoOS corner: a command's top-trailing corner is square.
                                topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                                topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                                color: otherHover.hovered ? Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.95)
                                                          : Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.6)
                                border.width: 1; border.color: win.outline
                                HoverHandler { id: otherHover }
                                TapHandler { onTapped: { win.instState = "idle"; win.step = win.stepDisk } }
                                activeFocusOnTab: true
                                Accessible.role: Accessible.Button
                                Accessible.name: win.tr("اختر قرصاً آخر", "Choose another disk")
                                Keys.onReturnPressed: { win.instState = "idle"; win.step = win.stepDisk }
                                Keys.onSpacePressed: { win.instState = "idle"; win.step = win.stepDisk }
                                FocusRing { }
                                RowLayout {
                                    id: otherRow
                                    anchors.centerIn: parent
                                    Text {
                                        text: win.tr("اختر قرصاً آخر", "Choose another disk")
                                        color: win.txt
                                        font.family: win.uiFont; font.pixelSize: win.typePx(15)
                                    }
                                }
                            }
                        }
                    }
                }

                // ════════ 7 · SUCCESS ════════
                FitPage {
                    id: successPage
                    columnWidth: win.fs(620)
                    padding: 40
                    column.spacing: 0

                    // The same glass, its rim complete: MoOS is on the disk.
                    GlassMark {
                        Layout.alignment: Qt.AlignHCenter
                        readonly property real side: win.shortScreen ? win.fs(92) : Math.min(win.fs(190), successPage.height * 0.32)
                        Layout.preferredWidth: side; Layout.preferredHeight: side
                        motionAllowed: win.motionEnabled
                        alive: win.ambientAlive && win.step === win.stepSuccess
                        done: true
                        accent: win.accent; accent2: win.violet; disc: Qt.darker(win.canvas, 1.15)
                    }

                    Item { Layout.preferredHeight: win.fs(24) }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: win.tr("MoOS جاهز", "MoOS is ready")
                        color: win.txt
                        font.family: win.uiFont; font.pixelSize: win.typePx(win.shortScreen ? 32 : 48); font.weight: Font.Bold
                    }
                    Item { Layout.preferredHeight: win.fs(10) }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.WordWrap
                        text: win.tr("انزع وسيط التثبيت وأعد التشغيل. بعد تسجيل الدخول يمكنك اختيار الثيم والتطبيقات وفتح ميرا من شاشة الترحيب، أو إعدادها لاحقاً.",
                                     "Remove the installer and restart. After sign-in, choose a theme and apps in Welcome. Open Mira there or set it up later.")
                        color: win.txt2
                        font.family: win.uiFont; font.pixelSize: win.typePx(15); lineHeight: 1.35
                    }
                    Item { Layout.preferredHeight: win.fs(28) }

                    RowLayout {
                        Layout.alignment: Qt.AlignHCenter
                        spacing: 14
                        Rectangle {
                            objectName: "installerSuccessReboot"
                            Layout.preferredHeight: win.fs(50)
                            implicitWidth: rebootRow.implicitWidth + 52
                            radius: height / 2
                            // The MoOS corner: a command's top-trailing corner is square.
                            topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                            topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                            color: win.accent
                            border.width: rebootHover.hovered ? design.focusWidth : 0
                            border.color: Qt.alpha(win.accentText, 0.4)
                            HoverHandler { id: rebootHover }
                            TapHandler { onTapped: Qt.openUrlExternally("moos://installer/reboot") }
                            activeFocusOnTab: true
                            Accessible.role: Accessible.Button
                            Accessible.name: win.tr("أعد التشغيل الآن", "Restart now")
                            Keys.onReturnPressed: Qt.openUrlExternally("moos://installer/reboot")
                            Keys.onSpacePressed: Qt.openUrlExternally("moos://installer/reboot")
                            FocusRing { }
                            RowLayout {
                                id: rebootRow
                                anchors.centerIn: parent
                                spacing: design.space2
                                Glyph { name: "power"; tint: win.accentText; width: 17; height: 17 }
                                Text {
                                    text: win.tr("أعد التشغيل الآن", "Restart now")
                                    color: win.accentText
                                    font.family: win.uiFont; font.pixelSize: win.typePx(15); font.weight: Font.DemiBold
                                }
                            }
                        }
                        Rectangle {
                            Layout.preferredHeight: win.fs(50)
                            implicitWidth: poweroffRow.implicitWidth + 48
                            radius: height / 2
                            // The MoOS corner: a command's top-trailing corner is square.
                            topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, design.radiusSquare) : radius
                            topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, design.radiusSquare)
                            color: poweroffHover.hovered ? Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.95)
                                                         : Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.6)
                            border.width: 1; border.color: win.outline
                            HoverHandler { id: poweroffHover }
                            TapHandler { onTapped: Qt.openUrlExternally("moos://installer/poweroff") }
                            activeFocusOnTab: true
                            Accessible.role: Accessible.Button
                            Accessible.name: win.tr("إيقاف التشغيل", "Power off")
                            Keys.onReturnPressed: Qt.openUrlExternally("moos://installer/poweroff")
                            Keys.onSpacePressed: Qt.openUrlExternally("moos://installer/poweroff")
                            FocusRing { }
                            RowLayout {
                                id: poweroffRow
                                anchors.centerIn: parent
                                Text {
                                    text: win.tr("إيقاف التشغيل", "Power off")
                                    color: win.txt
                                    font.family: win.uiFont; font.pixelSize: win.typePx(15); font.weight: Font.DemiBold
                                }
                            }
                        }
                    }

                    Item { Layout.preferredHeight: win.fs(18) }
                    Rectangle {
                        Layout.alignment: Qt.AlignHCenter
                        Layout.preferredHeight: win.fs(34)
                        implicitWidth: usbRow.implicitWidth + 30
                        radius: height / 2
                        color: Qt.rgba(win.amber.r, win.amber.g, win.amber.b, 0.05)
                        border.width: 1; border.color: Qt.rgba(win.amber.r, win.amber.g, win.amber.b, 0.5)
                        RowLayout {
                            id: usbRow
                            anchors.centerIn: parent
                            spacing: 7
                            Glyph { name: "warn"; tint: win.amber; width: 14; height: 14 }
                            Text {
                                text: win.tr("تذكّر: انزع USB أولاً", "Remember: remove the USB first")
                                color: win.amber
                                font.family: win.uiFont; font.pixelSize: win.typePx(13); font.weight: Font.DemiBold
                            }
                        }
                    }

                    Item { Layout.preferredHeight: win.fs(24) }

                    // MoOS's own signature — designed by Moalfarras, with a QR to
                    // the site. No Fedora, no upstream mark: this is MoOS.
                    RowLayout {
                        Layout.alignment: Qt.AlignHCenter
                        spacing: design.space4
                        Rectangle {
                            Layout.preferredWidth: win.fs(96); Layout.preferredHeight: win.fs(96)
                            radius: design.radiusControl
                            color: "#FFFFFF"
                            Image {
                                anchors.centerIn: parent
                                width: 82; height: 82
                                source: "file:///usr/share/moos/apps/installer/qr-moalfarras.png"
                                sourceSize.width: 164; sourceSize.height: 164
                                smooth: true
                                fillMode: Image.PreserveAspectFit
                            }
                        }
                        ColumnLayout {
                            spacing: design.space1
                            Text {
                                text: win.tr("صُمّم بواسطة Moalfarras", "Designed by Moalfarras")
                                color: win.txt
                                font.family: win.uiFont; font.pixelSize: win.typePx(16); font.weight: Font.DemiBold
                            }
                            Rectangle {
                                Layout.preferredHeight: win.fs(30)
                                implicitWidth: siteRow.implicitWidth + 24
                                radius: height / 2
                                // MoOS corner: round. The makers' link is a link chip, not a command.
                                color: siteHover.hovered ? Qt.rgba(win.accent.r, win.accent.g, win.accent.b, 0.16)
                                                         : Qt.rgba(win.accent.r, win.accent.g, win.accent.b, 0.08)
                                HoverHandler { id: siteHover }
                                TapHandler { onTapped: Qt.openUrlExternally(win.publicSiteUrl) }
                                activeFocusOnTab: true
                                Accessible.role: Accessible.Button
                                Accessible.name: "moalfarras.de"
                                Keys.onReturnPressed: Qt.openUrlExternally(win.publicSiteUrl)
                                Keys.onSpacePressed: Qt.openUrlExternally(win.publicSiteUrl)
                                FocusRing { }
                                RowLayout {
                                    id: siteRow
                                    anchors.centerIn: parent
                                    spacing: 6
                                    Glyph { name: "arrow"; tint: win.accent; width: 14; height: 14 }
                                    Text {
                                        text: "moalfarras.de"
                                        color: win.accent
                                        font.family: win.uiFont; font.pixelSize: win.typePx(14); font.weight: Font.DemiBold
                                    }
                                }
                            }
                            Text {
                                text: win.tr("امسح الرمز لزيارة الموقع", "Scan the code to visit")
                                color: win.txt2
                                font.family: win.uiFont; font.pixelSize: win.typePx(12)
                            }
                        }
                    }
                }
            }

            // ─────────────────────────────── FOOTER NAV ───────────────────────────
            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: win.navPages ? 84 : 12
                Behavior on Layout.preferredHeight { NumberAnimation { duration: win.motionEnabled ? design.motionPress : 0 } }

                Rectangle {
                    visible: win.navPages
                    anchors.top: parent.top
                    anchors.left: parent.left; anchors.right: parent.right
                    anchors.leftMargin: win.fs(28); anchors.rightMargin: win.fs(28)
                    height: 1
                    color: win.outline
                }
                RowLayout {
                    visible: win.navPages
                    anchors.fill: parent
                    anchors.leftMargin: 34; anchors.rightMargin: 34
                    anchors.bottomMargin: 22
                    spacing: design.space3

                    Rectangle {   // back
                        Layout.preferredHeight: win.fs(46)
                        implicitWidth: backRow.implicitWidth + 44
                        radius: height / 2
                        color: backHover.hovered ? Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.95)
                                                 : Qt.rgba(win.surface.r, win.surface.g, win.surface.b, 0.5)
                        border.width: 1; border.color: win.outline
                        HoverHandler { id: backHover }
                        TapHandler { onTapped: win.goBack() }
                        activeFocusOnTab: true
                        Accessible.role: Accessible.Button
                        Accessible.name: win.tr("السابق", "Back")
                        Keys.onReturnPressed: win.goBack()
                        Keys.onSpacePressed: win.goBack()
                        FocusRing { }
                        RowLayout {
                            id: backRow
                            anchors.centerIn: parent
                            Text {
                                text: win.tr("السابق", "Back")
                                color: win.txt; font.family: win.uiFont; font.pixelSize: win.typePx(15)
                            }
                        }
                    }

                    Item { Layout.fillWidth: true }

                    Rectangle {   // next
                        id: installerNavNext
                        objectName: "installerNavNext"
                        readonly property bool ready: (win.step === win.stepDisk && !win.probing && win.targetNode !== "")
                                                      || win.step === win.stepMethod
                                                      || (win.step === win.stepAccount && win.acctValid)
                                                      || (win.step === win.stepZone && win.zoneChoiceReady)
                        Layout.preferredHeight: win.fs(46)
                        implicitWidth: nextRow.implicitWidth + 52
                        radius: height / 2
                        opacity: ready ? 1 : 0.45
                        color: win.accent
                        border.width: nextHover.hovered ? design.focusWidth : 0
                        border.color: Qt.alpha(win.accentText, 0.4)
                        enabled: installerNavNext.ready
                        HoverHandler { id: nextHover; enabled: parent.ready }
                        TapHandler {
                            enabled: parent.ready
                            onTapped: win.goNext()
                        }
                        activeFocusOnTab: installerNavNext.ready
                        Accessible.role: Accessible.Button
                        Accessible.name: win.tr("التالي", "Next")
                        Accessible.defaultButton: true
                        Accessible.onPressAction: if (installerNavNext.ready) win.goNext()
                        Keys.onReturnPressed: if (installerNavNext.ready) win.goNext()
                        Keys.onSpacePressed: if (installerNavNext.ready) win.goNext()
                        FocusRing { }
                        RowLayout {
                            id: nextRow
                            anchors.centerIn: parent
                            spacing: design.space2
                            Text {
                                text: win.tr("التالي", "Next")
                                color: win.accentText
                                font.family: win.uiFont; font.pixelSize: win.typePx(15); font.weight: Font.DemiBold
                            }
                        }
                    }
                }
            }
            }
        }
    }
}
