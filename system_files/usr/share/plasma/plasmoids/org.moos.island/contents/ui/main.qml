// MoOS Context Island — one stable place for search and live activity.
//
// This is a direct panel zone immediately after the MoOS launcher, not a second
// media service and not a tray icon. Plasma's Mpris2Model remains the single
// source of truth and chooses the active player, including browsers that expose
// MPRIS through Media Session. The Island always occupies one medium, fixed
// slot: Search owns it at rest; Remote, privacy, Store, Mira's jobs and media
// replace the contents without moving a single neighbouring task icon.
//
// Motion is contextual only: content cross-fades and settles inside fixed
// geometry, while the progress timer runs only when media is playing and
// somebody can see the position. No decorative timer or permanent compositor
// repaint loop is allowed here.
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import QtQuick.Window
import QtCore
import Qt.labs.folderlistmodel
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PC3
import org.kde.plasma.extras as PlasmaExtras
import org.kde.milou as Milou
import org.kde.plasma.private.kicker as Kicker
import org.kde.kirigami as Kirigami
import org.kde.plasma.private.mpris as Mpris
import org.moos.ui as MoUI
import org.moos.keyboard as MoKeyboard
import "IslandTokens.js" as IslandTokens
// SearchView.qml and SearchAnswers.js live in THIS package. They used to be
// imported from the retired org.moos.search applet by a relative path across
// packages, which broke whenever one package was shadowed or updated without
// the other (THEME_REV 86).

PlasmoidItem {
    id: root

    readonly property var design: MoUI.Tokens
    readonly property bool rtl: MoUI.Locale.rtl
    readonly property bool motionEnabled: Kirigami.Units.longDuration > 1
    readonly property string uiFontFamily: Qt.application.font.family
    readonly property int searchSurfaceUnits: 24
    readonly property int searchBottomInset: root.design.targetComfortable
    readonly property int motionFast: design.duration(
        root.motionEnabled, design.motionFast)
    readonly property int motionGeometry: design.duration(
        root.motionEnabled, design.motionGeometry)

    function local(arabic, english) { return root.rtl ? arabic : english; }
    function fast() { return root.design.duration(root.motionEnabled, root.design.motionFast); }
    function bounded(value, low, high) {
        return Math.max(low, Math.min(high, value));
    }
    function twoDigits(value) {
        return value < 10 ? "0" + value : String(value);
    }
    function resolvedPlayerIcon() {
        if (!root.hasPlayer) { return "applications-multimedia-symbolic"; }
        if (root.desktopEntry.length > 0) {
            // MoOS's own apps publish `org.moos.<app>` as their desktop entry and
            // ship their icon under the MoOS icon theme as `moos-<app>`, so the
            // entry name on its own resolves to nothing and the capsule drew the
            // "unknown file" sheet beside a working player.
            if (root.desktopEntry.indexOf("org.moos.") === 0) {
                return "moos-" + root.desktopEntry.substring(9);
            }
            return root.desktopEntry;
        }

        // Browsers commonly publish Identity but omit DesktopEntry, while a
        // Flatpak artUrl can point into its private /tmp namespace. Resolve
        // only known identities to existing theme icons; never invent another
        // player registry or use the title as an executable/application id.
        const source = root.identity.toLowerCase();
        if (source.indexOf("chromium") >= 0) { return "chromium"; }
        if (source.indexOf("chrome") >= 0) { return "chrome"; }
        if (source.indexOf("firefox") >= 0) { return "firefox"; }
        if (source.indexOf("spotify") >= 0) { return "spotify"; }
        if (source.indexOf("vlc") >= 0) { return "vlc"; }
        if (source.indexOf("mpv") >= 0) { return "mpv"; }
        if (source.indexOf("moplayer") >= 0
                || source.indexOf("mo player") >= 0) {
            return "org.moos.moplayer";
        }
        const advertised = String(root.player.iconName || "");
        if (advertised.length > 0) { return advertised; }
        return "applications-multimedia-symbolic";
    }
    function resolvedArtworkSource() {
        const raw = root.artUrl;
        if (raw.indexOf("file:///tmp/.") !== 0) { return raw; }

        // Flatpak gives each app a private /tmp, but MPRIS publishes the URL as
        // if it were the host's /tmp. The same-user file is actually visible to
        // plasmashell below RuntimeLocation/.flatpak/<app-id>/tmp. Chromium's
        // Media Session uses .<reverse-dns-app-id>.<random-token> basenames, so
        // derive the namespace from that safe basename instead of maintaining
        // a second player/browser registry. Never carry a slash from MPRIS into
        // the translated path.
        const basename = raw.substring(raw.lastIndexOf("/") + 1);
        const match = basename.match(
            /^\.([A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+){1,})\.[A-Za-z0-9_-]+$/);
        if (!match) { return raw; }
        const runtimeUrl = String(StandardPaths.writableLocation(
            StandardPaths.RuntimeLocation));
        if (runtimeUrl.length < 1) { return raw; }
        const runtime = runtimeUrl.indexOf("file:") === 0
            ? runtimeUrl : "file://" + runtimeUrl;
        return runtime + "/.flatpak/" + match[1] + "/tmp/"
            + basename;
    }
    function formatTime(microseconds) {
        const total = Math.max(0, Math.floor(Number(microseconds || 0) / 1000000));
        const hours = Math.floor(total / 3600);
        const minutes = Math.floor((total % 3600) / 60);
        const seconds = total % 60;
        if (hours > 0) {
            return hours + ":" + root.twoDigits(minutes)
                + ":" + root.twoDigits(seconds);
        }
        return minutes + ":" + root.twoDigits(seconds);
    }
    function togglePlaying() {
        if (!root.player) { return; }
        if (root.playing && root.canPause) { root.player.Pause(); }
        else if (root.canPlay) { root.player.Play(); }
        else if (root.canControl) { root.player.PlayPause(); }
    }
    function seekTo(value) {
        if (root.player && root.canSeek) {
            root.player.position = Math.round(root.bounded(value, 0, root.length));
        }
    }
    function setVolume(value) {
        if (root.player && root.hasVolume) {
            root.player.volume = root.bounded(value, 0, 1.5);
        }
    }
    function toggleMuted() {
        if (!root.hasVolume) { return; }
        if (root.volume > 0.01) {
            root.lastAudibleVolume = root.volume;
            root.setVolume(0);
        } else {
            root.setVolume(Math.max(0.35, root.lastAudibleVolume));
        }
    }

    function runtimeFileUrl(path) {
        const runtime = String(StandardPaths.writableLocation(
            StandardPaths.RuntimeLocation));
        const base = runtime.indexOf("file:") === 0
            ? runtime : "file://" + runtime;
        return base + "/" + path;
    }
    function syncRemotePresence() {
        let mode = "idle";
        let sessions = 0;
        for (let index = 0; index < remotePresence.count; ++index) {
            const name = String(remotePresence.get(index, "fileName") || "");
            const match = name.match(/^presence-(active|paused)-([1-9][0-9]*)$/);
            if (!match) { continue; }
            const count = Number(match[2]);
            if (count > sessions || (count === sessions && match[1] === "paused")) {
                mode = match[1];
                sessions = count;
            }
        }
        root.remoteMode = mode;
        root.remoteSessions = sessions;
    }

    property string remoteMode: "idle"
    property int remoteSessions: 0
    readonly property bool remotePresent: root.remoteSessions > 0
        && (root.remoteMode === "active" || root.remoteMode === "paused")
    readonly property string remoteTitle: root.remoteMode === "paused"
        ? root.local("التحكم عن بُعد متوقف مؤقتًا", "Remote control paused")
        : root.local("التحكم عن بُعد نشط", "Remote control active")
    readonly property string remoteSource: root.remoteSessions === 1
        ? root.local("جهاز واحد متصل", "1 device connected")
        : root.local(root.remoteSessions + " أجهزة متصلة",
                     root.remoteSessions + " devices connected")

    FolderListModel {
        id: remotePresence
        folder: root.runtimeFileUrl("mo-remote")
        nameFilters: ["presence-active-*", "presence-paused-*"]
        showDirs: false
        sortField: FolderListModel.Name
        onCountChanged: root.syncRemotePresence()
        onDataChanged: root.syncRemotePresence()
        onStatusChanged: if (status === FolderListModel.Ready) {
            root.syncRemotePresence();
        }
    }

    // ── Privacy Presence (Camera, Microphone, Screen Share) ─────────────────────────
    FolderListModel {
        id: privacyPresence
        folder: root.runtimeFileUrl("moos-privacy")
        nameFilters: ["active-screen-*", "active-camera-*", "active-mic-*"]
        showDirs: false
        sortField: FolderListModel.Name
        onCountChanged: root.syncPrivacyPresence()
        onDataChanged: root.syncPrivacyPresence()
        onStatusChanged: if (status === FolderListModel.Ready) {
            root.syncPrivacyPresence();
        }
    }

    property bool privacyPresent: false
    property string privacyType: "screen"
    property string privacyApp: ""
    property string privacyNodeId: ""
    property string privacyTitle: ""
    property string privacySource: ""
    property string privacyIcon: "moos-cast-symbolic"

    // State arrives in the token NAME (see IslandTokens.js). W5 read the token's JSON body through
    // XMLHttpRequest, which plasmashell's Qt refuses, so the chip always said "Application" — and
    // named Mo PC Remote as the owner of EVERY screen share, including a browser meeting.
    function syncPrivacyPresence() {
        const names = [];
        for (let i = 0; i < privacyPresence.count; ++i) {
            names.push(String(privacyPresence.get(i, "fileName") || ""));
        }
        const stream = IslandTokens.choosePrivacyToken(names);
        root.privacyPresent = stream !== null;
        if (!stream) { return; }

        root.privacyType = stream.type;
        root.privacyNodeId = stream.nodeId;
        // The privacy monitor also uses this legacy token for the existing Stop action.
        root.privacyApp = stream.app === "Mo PC Remote" ? root.local("موج", "Mawj")
                                                       : (stream.app || root.local("تطبيق", "An app"));
        const stopHint = root.local(root.privacyApp + " · انقر للإيقاف", root.privacyApp + " · Tap to stop");
        if (stream.type === "screen") {
            root.privacyIcon = "moos-cast-symbolic";
            root.privacyTitle = root.local("مشاركة الشاشة نشطة", "Screen sharing active");
        } else if (stream.type === "camera") {
            root.privacyIcon = "moos-camera-symbolic";
            root.privacyTitle = root.local("الكاميرا قيد الاستخدام", "Camera in use");
        } else {
            root.privacyIcon = "moos-microphone-symbolic";
            root.privacyTitle = root.local("الميكروفون قيد الاستخدام", "Microphone in use");
        }
        root.privacySource = stopHint;
    }

    // ── Store Job Presence (installs, removals, updates) ───────────────────────────
    // moos-storectl publishes `job-<action>-<state>-<progress>-<id>` in the runtime directory and
    // renames it as the job advances, so the model's own change signals ARE the progress feed: no
    // polling timer and no file read. `run`, `refresh-index` and `open-engine` are never published;
    // W5 showed each of them as "Installing …", and showed a removal as an install because it
    // compared the action with "uninstall" while the backend says "remove".
    FolderListModel {
        id: storeJobPresence
        folder: root.runtimeFileUrl("moos-store")
        nameFilters: ["job-*"]
        showDirs: false
        sortField: FolderListModel.Name
        onCountChanged: root.syncStoreJob()
        onDataChanged: root.syncStoreJob()
        onStatusChanged: if (status === FolderListModel.Ready) {
            root.syncStoreJob();
        }
    }

    property bool storeJobPresent: false
    property bool storeJobActive: false
    property string storeJobAction: "install"
    property real storeJobProgress: 0
    property string storeJobCurrentId: ""
    property string storeJobMessage: ""
    property string storeJobTitle: ""
    property string storeJobSource: ""
    property string storeJobIcon: "moos-install-symbolic"

    Timer {
        id: storeJobFinishTimer
        interval: 3500
        repeat: false
        onTriggered: {
            root.storeJobPresent = false;
        }
    }

    // THE MODEL'S SIGNALS ARE THE FEED, AND ONE OF THEM CAN BE LOST. FolderListModel re-reads its
    // folder on a worker thread that is woken by a condition variable. A directory event that
    // arrives while that thread is still reading wakes nobody, so the change is not seen until the
    // NEXT event — and a job's last rename has no next event. The chip then says "Installing…"
    // for ever. Measured on the Oracle A1 with one busy core: the end of a job was never shown in
    // 1 run of 14 (tests/test_moai_control.py, the Island's real-model probe).
    //
    // So while a job is shown as RUNNING, and only then, the folder is read again every second and
    // a half. Toggling showHidden is the re-read: it sets the worker's own "needs update" flag,
    // and nothing a `job-*` filter shows is a hidden file. Idle, this timer does not run.
    Timer {
        id: storeJobRecheck
        interval: 1500
        repeat: true
        running: root.storeJobActive
        onTriggered: storeJobPresence.showHidden = !storeJobPresence.showHidden
    }

    function storeJobVerb(action, name) {
        if (action === "update") {
            return name ? root.local("تحديث " + name, "Updating " + name)
                        : root.local("تحديث التطبيقات", "Updating apps");
        }
        if (action === "remove") {
            return name ? root.local("إزالة " + name, "Removing " + name)
                        : root.local("إزالة تطبيق", "Removing an app");
        }
        return name ? root.local("تثبيت " + name, "Installing " + name)
                    : root.local("تثبيت التطبيقات", "Installing apps");
    }

    function syncStoreJob() {
        const names = [];
        for (let i = 0; i < storeJobPresence.count; ++i) {
            names.push(String(storeJobPresence.get(i, "fileName") || ""));
        }
        const job = IslandTokens.chooseStoreToken(names);
        if (!job) {
            root.storeJobActive = false;
            if (!storeJobFinishTimer.running) { root.storeJobPresent = false; }
            return;
        }

        root.storeJobAction = job.action;
        root.storeJobCurrentId = job.id;
        root.storeJobIcon = job.action === "update" ? "moos-safe-update-symbolic" : "moos-install-symbolic";
        const verb = root.storeJobVerb(job.action, job.name);

        if (job.active) {
            root.storeJobActive = true;
            root.storeJobPresent = true;
            storeJobFinishTimer.stop();
            root.storeJobProgress = job.progress === null ? 0 : job.progress;
            root.storeJobTitle = verb;
            root.storeJobMessage = job.progress === null
                ? root.local("جارٍ العمل", "Working")
                : root.local("جارٍ التنزيل والتثبيت", "Downloading and installing");
            root.storeJobSource = job.progress === null
                ? root.storeJobMessage
                : (job.progress + "% · " + root.storeJobMessage);
            return;
        }
        // A finished token is shown only as the END of a job this session watched run: a token
        // left in the runtime directory must not announce "complete" again when the shell restarts.
        if (!root.storeJobActive) { return; }
        root.storeJobActive = false;
        if (job.state === "success") {
            root.storeJobProgress = 100;
            root.storeJobTitle = root.local("اكتمل: " + verb, verb + " — done");
            root.storeJobSource = root.local("تم بنجاح", "Completed");
        } else if (job.state === "cancelled") {
            root.storeJobTitle = root.local("أُلغي: " + verb, verb + " — cancelled");
            root.storeJobSource = root.local("لم يتغيّر شيء", "Nothing was changed");
        } else {
            root.storeJobTitle = root.local("تعذّر: " + verb, verb + " — failed");
            root.storeJobSource = root.local("افتح Mo Store لمعرفة السبب", "Open Mo Store to see why");
        }
        root.storeJobMessage = root.storeJobSource;
        storeJobFinishTimer.restart();
    }

    // ── Mira Job Presence (confirmed actions) ──────────────────────────────────────
    // moai-control publishes one token per confirmed job, `job-<id8hex>-<state>-<tool>`, in the
    // runtime directory and RENAMES it as the job runs, finishes or fails (done/failed tokens are
    // removed after 20 s, and one whose fileModified is older than that is ignored here: a producer
    // that stopped first leaves it behind). A rename changes no count, so this model — like the three above —
    // syncs on count, data and status (see IslandTokens.js). The name carries the tool id only — no arguments, no secrets — and the
    // chip opens Mira (Mo AI's app), where the person sees the steps. It ranks below Remote, privacy and the
    // Store: those are safety states or work the person started by hand.
    FolderListModel {
        id: moaiJobPresence
        folder: root.runtimeFileUrl("moai-jobs")
        nameFilters: ["job-*"]
        showDirs: false
        sortField: FolderListModel.Name
        onCountChanged: root.syncMoaiJob()
        onDataChanged: root.syncMoaiJob()
        onStatusChanged: if (status === FolderListModel.Ready) {
            root.syncMoaiJob();
        }
    }

    property bool moaiJobPresent: false
    property bool moaiJobActive: false
    // The ids this Island saw RUNNING at its last sync. Only one of them may be announced as done
    // or failed: the directory also holds tokens of jobs that ended earlier, and one of those must
    // never speak for the job that just ended (IslandTokens.chooseMoaiJobToken).
    property var moaiWatchedJobs: []
    property string moaiJobState: "running"
    property string moaiJobTitle: ""
    property string moaiJobCompact: ""
    property string moaiJobSource: ""
    readonly property string moaiJobIcon: "moos-ai-symbolic"

    Timer {
        id: moaiJobFinishTimer
        interval: 5000
        repeat: false
        onTriggered: {
            root.moaiJobPresent = false;
        }
    }

    // The same lost wake-up as the Store's feed above, and the same remedy: while one of Mira's
    // jobs is shown as running, read the folder again, so its end is announced even when the
    // rename's own event was lost.
    Timer {
        id: moaiJobRecheck
        interval: 1500
        repeat: true
        running: root.moaiJobActive
        onTriggered: moaiJobPresence.showHidden = !moaiJobPresence.showHidden
    }

    function syncMoaiJob() {
        // Each token with the moment it entered its state (the producer stamps it). An ended
        // token older than the producer's 20 s linger is old news, even to a late sync.
        const entries = [];
        for (let i = 0; i < moaiJobPresence.count; ++i) {
            entries.push({ name: String(moaiJobPresence.get(i, "fileName") || ""),
                           modified: moaiJobPresence.get(i, "fileModified") });
        }
        const names = IslandTokens.recentMoaiJobNames(entries, Date.now());
        const job = IslandTokens.chooseMoaiJobToken(names, root.moaiWatchedJobs);
        root.moaiWatchedJobs = job ? job.runningIds : [];
        if (!job) {
            root.moaiJobActive = false;
            if (!moaiJobFinishTimer.running) { root.moaiJobPresent = false; }
            return;
        }
        const words = IslandTokens.moaiJobLabel(job.tool);
        const label = root.local(words[0], words[1]);
        root.moaiJobState = job.state;

        if (job.active) {
            root.moaiJobActive = true;
            root.moaiJobPresent = true;
            moaiJobFinishTimer.stop();
            root.moaiJobCompact = label;
            // Arabic leads with its own words and isolates the Latin name, so the
            // line keeps an RTL paragraph direction.
            root.moaiJobTitle = root.local(label + " · ميرا", "Mira · " + label);
            root.moaiJobSource = job.running > 1
                ? root.local(job.running + " إجراءات قيد التنفيذ · افتح ميرا",
                             job.running + " actions running · open Mira")
                : root.local("قيد التنفيذ · التفاصيل عند ميرا",
                             "Working · details in Mira");
            return;
        }
        // Like a Store job: a finished token is shown only as the END of a job this session
        // watched run, so a shell restart inside the producer's 20 s window stays quiet. The
        // library returns a finished job only from moaiWatchedJobs; this guard is the second
        // lock, so a re-reported directory can never announce the same end twice.
        if (!root.moaiJobActive) { return; }
        root.moaiJobActive = false;
        if (job.state === "done") {
            root.moaiJobCompact = root.local("اكتمل: " + label, label + " — done");
            root.moaiJobTitle = root.moaiJobCompact;
            root.moaiJobSource = root.local("تم بنجاح", "Completed");
        } else {
            root.moaiJobCompact = root.local("تعذّر: " + label, label + " — failed");
            root.moaiJobTitle = root.moaiJobCompact;
            root.moaiJobSource = root.local("افتح ميرا لمعرفة السبب", "Open Mira to see why");
        }
        moaiJobFinishTimer.restart();
    }
    function openMoAI() {
        root.expanded = false;
        Qt.openUrlExternally("moos://app/moai");
    }

    MiraVoiceConnection { id: voice }
    // Bind only to our own panel. A tray may arrive after the Island, be
    // disabled by the user, or be replaced while editing a multi-screen layout.
    readonly property var panelApplets: Plasmoid.containment?.applets ?? []
    readonly property var notificationTray: panelApplets.find(item =>
        item && item.pluginName === "org.kde.plasma.systemtray") ?? null
    property var historyAction: null
    function bindHistory() {
        historyAction = notificationTray?.internalAction("moosNotificationHistory") ?? null;
    }
    onNotificationTrayChanged: bindHistory()
    Connections {
        target: root.notificationTray
        function onInternalActionsChanged() { root.bindHistory(); }
    }
    readonly property bool historyAvailable: historyAction?.enabled === true
    readonly property int unread: historyAvailable && Number.isInteger(historyAction.unread)
        ? Math.max(0, historyAction.unread) : 0
    readonly property string historyLabel: local("سجل الإشعارات", "Notification history")
        + (unread ? " · " + local("غير مقروءة", "Unread") + " (" + unread + ")" : "")
    function openHistory() {
        if (!historyAvailable) return;
        root.expanded = false;
        historyAction.trigger();
    }

    Plasmoid.contextualActions: [
        PlasmaCore.Action {
            text: root.historyLabel
            icon.name: "moos-notification-symbolic"
            onTriggered: root.openPopupPage("history")
        },
        PlasmaCore.Action {
            text: root.local("افتح صوت ميرا", "Open Mira voice")
            icon.name: "moos-microphone-symbolic"
            onTriggered: root.openVoicePane()
        },
        PlasmaCore.Action {
            text: root.local("شريط اللمس", "Touch Bar")
            icon.name: "moos-system-symbolic"
            onTriggered: root.openDeviceTools()
        }
    ]
    readonly property bool desktopTextFocus: MoKeyboard.PanelState.desktopTextFocus && !MoKeyboard.PanelState.locked
    // Only the input method sees text. Retain the application's *kind* while
    // this popup owns focus. Clear it on close or lock.
    readonly property var writingContext: desktopTextFocus
        ? MoKeyboard.TouchBarLogic.contextFor(0, MoKeyboard.PanelState.activeApp, rtl ? "ar" : "en") : null
    property var toolContext: null
    property bool stripRequested: false
    onWritingContextChanged: {
        if (!root.expanded) root.stripRequested = false;
    }
    Connections {
        target: MoKeyboard.PanelState
        function onLockedChanged() {
            if (MoKeyboard.PanelState.locked) {
                root.toolContext = null;
                root.expanded = false;
            }
        }
    }
    property bool stripDismissed: false
    onDesktopTextFocusChanged: stripDismissed = false
    readonly property bool showInlineTools: desktopTextFocus && !stripDismissed && !active && !expanded
    property string popupPage: "context"
    readonly property bool contextPage: popupPage === "context"
    readonly property bool searching: popupPage === "search" || (root.contextPage && (!root.active || !root.selectedDetailContext))
    readonly property bool historyPane: popupPage === "history"
    readonly property bool voicePane: popupPage === "voice"
    readonly property bool toolsPane: popupPage === "tools"
    readonly property bool voiceForeground: voice.active && !root.remotePresent && !root.privacyPresent
    readonly property bool voiceActionVisible: root.voiceForeground || !root.active
    readonly property string voicePhase: voice.phase
    readonly property string voicePhaseLabel: {
        switch (voice.phase) {
        case "activating": return root.local("جارٍ الاتصال", "Connecting");
        case "listening": return root.local("ميرا تستمع", "Mira is listening");
        case "thinking": return root.local("ميرا تفكّر", "Mira is thinking");
        case "executing": return root.local("ميرا تعمل", "Mira is working");
        case "speaking": return root.local("ميرا تردّ", "Mira is speaking");
        case "off": return root.local("الصوت متوقف في ميرا", "Voice is turned off");
        case "error": return root.local("تعذّر إكمال المحادثة", "Voice turn failed");
        default: return root.local("محادثة صوتية", "Voice conversation");
        }
    }
    readonly property string voiceCompactLabel: root.rtl ? root.voicePhaseLabel : ({
        activating: "Connecting", listening: "Listening", thinking: "Thinking",
        executing: "Working", speaking: "Speaking"
    })[voice.phase] || root.voicePhaseLabel
    function openVoicePane() {
        if (root.popupPage !== "voice" && !voice.pending) voice.result = "";
        openPopupPage("voice");
    }
    property Item toolsOpener: null
    function openDeviceTools(opener) {
        toolsOpener = opener || null;
        openPopupPage("tools");
    }
    function openPopupPage(page) {
        root.queuedRun = "";
        if (!root.expanded && root.writingContext) root.toolContext = root.writingContext;
        root.popupPage = page;
        root.expanded = true;
        Qt.callLater(() => {
            if (root.expanded && root.popupPage === page && root.fullRepresentationItem) {
                root.fullRepresentationItem.focusPageAction();
            }
        });
    }

    // Mpris2Model deliberately owns active-player selection. Building another
    // registry here would disagree with Plasma and break browser Media Session.
    Mpris.Mpris2Model { id: players }

    readonly property var player: players.currentPlayer
    readonly property bool hasPlayer: root.player !== null
                                      && root.player !== undefined
    readonly property string track: root.hasPlayer
        ? String(root.player.track || "") : ""
    readonly property string artist: root.hasPlayer
        ? String(root.player.artist || "") : ""
    readonly property string album: root.hasPlayer
        ? String(root.player.album || "") : ""
    readonly property string artUrl: root.hasPlayer
        ? String(root.player.artUrl || "") : ""
    // Host-installed Chromium-family browsers publish the SAME dot-prefixed
    // /tmp basenames as their Flatpak builds, but for them the raw URL is the
    // readable one and the translated .flatpak path does not exist. QML cannot
    // stat a path, so the bridge is probe-driven: try the translation first
    // (the live-proven Flatpak path); when that image errors, fall back to the
    // raw MPRIS URL for this artwork. New artwork re-arms the bridge, so a
    // Flatpak player after a native one still gets the translated path.
    property bool artworkBridgeFailed: false
    onArtUrlChanged: root.artworkBridgeFailed = false
    readonly property string artworkSource: root.artworkBridgeFailed
        ? root.artUrl : root.resolvedArtworkSource()
    readonly property string identity: root.hasPlayer
        ? String(root.player.identity || "") : ""
    readonly property string desktopEntry: root.hasPlayer
        ? String(root.player.desktopEntry || "") : ""
    readonly property string playerIcon: root.resolvedPlayerIcon()
    readonly property string displayTrack: root.track.length > 0
        ? root.track : root.local("وسائط قيد التشغيل", "Media playback")
    readonly property string displaySource: root.identity.length > 0
        ? root.identity : (root.artist.length > 0 ? root.artist
            : (root.desktopEntry.length > 0 ? root.desktopEntry
                : root.local("الوسائط", "Media")))

    readonly property int playbackStatus: root.hasPlayer
        ? root.player.playbackStatus : Mpris.PlaybackStatus.Stopped
    readonly property bool playing:
        root.playbackStatus === Mpris.PlaybackStatus.Playing
    readonly property bool paused:
        root.playbackStatus === Mpris.PlaybackStatus.Paused
    readonly property bool canControl: root.hasPlayer && root.player.canControl
    readonly property bool canPlay: root.hasPlayer && root.player.canPlay
    readonly property bool canPause: root.hasPlayer && root.player.canPause
    readonly property bool canGoPrevious:
        root.hasPlayer && root.player.canGoPrevious
    readonly property bool canGoNext: root.hasPlayer && root.player.canGoNext
    readonly property bool canSeek: root.hasPlayer && root.player.canSeek
    readonly property real length: root.hasPlayer
        ? Math.max(0, Number(root.player.length || 0)) : 0
    readonly property real position: root.hasPlayer
        ? root.bounded(Number(root.player.position || 0), 0, root.length) : 0
    readonly property bool hasTimeline: root.length > 0
    readonly property real progress: root.hasTimeline
        ? root.bounded(root.position / root.length, 0, 1) : 0
    readonly property real volume: root.hasPlayer
        ? Number(root.player.volume) : -1
    readonly property bool hasVolume: root.hasPlayer
        && isFinite(root.volume) && root.volume >= 0
    property real lastAudibleVolume: 0.65
    property bool compactHovered: false
    property bool compactFocused: false
    readonly property bool compactInteractive: root.compactHovered || root.compactFocused
    property string query: ""
    property string queuedRun: ""
    property int queryRevision: 0

    onQueryChanged: {
        ++root.queryRevision;
        root.queuedRun = "";
    }

    Milou.ResultsModel {
        id: searchResults
        queryString: root.query
        limit: 30
        onQueryStringChangeRequested: (queryString, cursorPosition) => {
            root.query = queryString;
        }
        onQueryingChanged: root.runQueued()
    }

    Kicker.RecentUsageModel {
        id: searchRecentApps
        shownItems: Kicker.RecentUsageModel.OnlyApps
        ordering: 0
    }

    // Remote always owns the bar while it is connected. The popup can inspect
    // media too, without hiding the live sharing indicator or picking another
    // player outside Plasma's MPRIS authority.
    property string detailContext: "remote"
    readonly property bool multipleContexts: (root.remotePresent ? 1 : 0)
        + (root.privacyPresent ? 1 : 0)
        + (root.storeJobPresent ? 1 : 0)
        + (root.moaiJobPresent || voice.active ? 1 : 0)
        + (root.mediaPresent ? 1 : 0) > 1
    readonly property string selectedDetailContext:
        ((root.detailContext === "remote" && root.remotePresent)
         || (root.detailContext === "privacy" && root.privacyPresent)
         || (root.detailContext === "store" && root.storeJobPresent)
         || (root.detailContext === "moai" && root.moaiJobPresent)
         || (root.detailContext === "media" && root.mediaPresent))
        ? root.detailContext
        : (root.remotePresent ? "remote" : (root.privacyPresent ? "privacy"
            : (root.storeJobPresent ? "store" : (root.moaiJobPresent ? "moai"
                : (root.mediaPresent ? "media" : "")))))
    readonly property bool showRemoteDetails: root.remotePresent
        && root.selectedDetailContext === "remote"
    readonly property bool showPrivacyDetails: root.privacyPresent
        && root.selectedDetailContext === "privacy"
    readonly property bool showStoreDetails: root.storeJobPresent
        && root.selectedDetailContext === "store"
    readonly property bool showMoaiDetails: root.moaiJobPresent
        && root.selectedDetailContext === "moai"
    readonly property bool showMediaDetails: root.mediaPresent
        && root.selectedDetailContext === "media"
    function openDetails() {
        if (root.remotePresent) { root.detailContext = "remote"; }
        else if (root.privacyPresent) { root.detailContext = "privacy"; }
        else if (root.voiceForeground) { root.openVoicePane(); return; }
        else if (root.storeJobPresent) { root.detailContext = "store"; }
        else if (root.moaiJobPresent) { root.detailContext = "moai"; }
        else { root.detailContext = "media"; }
        root.expanded = true;
    }
    function openPrimary() {
        if (root.noticeLane?.showing && !root.noticeLane.safety) {
            root.noticeLane.reveal();
            return;
        }
        if (root.showInlineTools && root.writingContext?.kind && !root.stripRequested) {
            root.openDeviceTools();
            return;
        }
        if (root.active) {
            root.openDetails();
        } else {
            // Search is the Island's idle face, so it opens HERE. Routing this
            // click through activateLauncherMenu made the applications page
            // appear even though the control says Search. The one MoOS Search
            // view lives in this package and runs Plasma's Milou models here.
            root.expanded = true;
        }
    }

    function openRecent(row) {
        if (row >= 0 && row < searchRecentApps.count
                && searchRecentApps.trigger(row, "", null)) {
            root.expanded = false;
        }
    }
    function runSearch(row) {
        if (!root.expanded || !root.searching || searchResults.querying || row < 0
                || row >= searchResults.rowCount()) return;
        if (searchResults.run(searchResults.index(row, 0))) root.expanded = false;
    }
    function runCurrent(row) {
        if (!root.expanded || !root.searching || root.query.trim().length === 0) return;
        if (searchResults.querying || searchResults.rowCount() < 1 || row < 0) {
            root.queuedRun = root.query;
            return;
        }
        root.queuedRun = "";
        root.runSearch(row);
    }
    function runQueued() {
        if (root.queuedRun.length < 1 || root.queuedRun !== root.query
                || searchResults.querying || searchResults.rowCount() < 1) return;
        const requestedQuery = root.queuedRun;
        const requestedRevision = root.queryRevision;
        Qt.callLater(() => {
            if (root.expanded && root.searching && root.query === requestedQuery
                    && root.queryRevision === requestedRevision
                    && root.queuedRun === requestedQuery && !searchResults.querying) {
                root.queuedRun = "";
                root.runSearch(0);
            }
        });
    }
    function askMoAI() {
        const question = root.query.trim();
        root.expanded = false;
        Qt.openUrlExternally(question.length > 0
            ? "moos://ai/ask/" + encodeURIComponent(question)
            : "moos://app/moai");
    }
    function openDestination(target) {
        root.expanded = false;
        Qt.openUrlExternally(target);
    }

    // Decode rasters for the DEVICE, not for logical pixels. A sourceSize is a
    // hard cap on the decoded image, so a fixed number silently under-samples
    // every HiDPI screen: on the reference 4K panel Qt reports
    // devicePixelRatio 3. Both artwork surfaces decode at their measured
    // device resolution, including when a screen is rotated.
    readonly property real pixelRatio: Math.max(1, Screen.devicePixelRatio)
    function decodePx(logical) {
        return Math.ceil(Math.max(1, logical) * root.pixelRatio);
    }

    // Paused media remains useful. Stopped media gets a short release grace so
    // player hand-offs do not make the bar snap or flash at track boundaries.
    readonly property bool mediaPresent: root.hasPlayer
        && root.playbackStatus > Mpris.PlaybackStatus.Stopped
        && (root.track.length > 0 || root.identity.length > 0)
    readonly property bool active: root.remotePresent
                                   || root.privacyPresent
                                   || root.voiceForeground
                                   || root.storeJobPresent
                                   || root.moaiJobPresent
                                   || root.mediaPresent
                                   || releaseGrace.running
    readonly property string contextTitle: root.voiceForeground ? root.voicePhaseLabel : !root.active
        ? root.local("ابحث في MoOS", "Search MoOS")
        : root.remotePresent
        ? root.remoteTitle
        : (root.privacyPresent
            ? root.privacyTitle
            : (root.storeJobPresent
                ? root.storeJobTitle
                : (root.moaiJobPresent
                    ? root.moaiJobTitle
                    : root.displayTrack)))
    // The bar is glanceable, not a transcript. Keep a concise label inside the
    // compact frame and reserve the complete sentence for the tooltip/popup.
    readonly property string compactTitle: root.showInlineTools && root.writingContext?.kind && !root.stripRequested
        ? root.writingContext.label
        : root.voiceForeground ? root.voiceCompactLabel : !root.active
        ? (root.unread ? root.local("بحث", "Search") : root.local("بحث MoOS", "Search MoOS"))
        : root.remotePresent
        ? root.remoteMode === "paused" ? root.local("موج متوقف", "Mawj paused")
            : (root.unread ? root.local("متصل", "Remote") : root.local("موج متصل", "Mawj online"))
        : (root.privacyPresent
            ? (root.privacyType === "screen"
                ? root.local("مشاركة الشاشة", "Screen sharing")
                : (root.privacyType === "camera"
                    ? root.local("الكاميرا نشطة", "Camera active")
                    : root.local("الميكروفون نشط", "Microphone active")))
            : (root.storeJobPresent ? root.storeJobTitle
                : (root.moaiJobPresent ? root.moaiJobCompact : root.displayTrack)))
    readonly property string contextSource: root.voiceForeground
        ? root.local("المحادثة الصوتية", "Voice conversation") : !root.active
        ? root.local("تطبيقات وملفات وإعدادات", "Apps, files and settings")
        : root.remotePresent
        ? root.remoteSource
        : (root.privacyPresent
            ? root.privacySource
            : (root.storeJobPresent
                ? root.storeJobSource
                : (root.moaiJobPresent
                    ? root.moaiJobSource
                    : root.displaySource)))
    readonly property string contextIcon: root.voiceForeground ? "moos-microphone-symbolic" : !root.active
        ? "moos-search-symbolic"
        : root.remotePresent
        ? "moos-pc-remote"
        : (root.privacyPresent
            ? root.privacyIcon
            : (root.storeJobPresent
                ? root.storeJobIcon
                : (root.moaiJobPresent
                    ? root.moaiJobIcon
                    : root.playerIcon)))

    onMediaPresentChanged: {
        if (root.mediaPresent) { releaseGrace.stop(); }
        else { releaseGrace.restart(); }
    }
    onActiveChanged: if (!root.active && root.contextPage) { root.expanded = false; }
    onVolumeChanged: {
        if (root.volume > 0.01) { root.lastAudibleVolume = root.volume; }
    }
    onExpandedChanged: {
        if (root.expanded && root.player) { root.player.updatePosition(); }
        if (root.expanded && root.writingContext) {
            root.toolContext = root.writingContext;
            // Plasma can open the applet directly from its global shortcut.
            if (root.contextPage && !root.active && !root.stripDismissed
                    && !root.stripRequested && root.toolContext.kind) root.popupPage = "tools";
        }
        if (!root.expanded) {
            root.toolContext = null;
            root.popupPage = "context";
            root.query = "";
            root.queuedRun = "";
        }
    }

    Timer {
        id: releaseGrace
        interval: 1600
        repeat: false
    }

    // Remote is a standing safety state. It used to announce as a 230 px
    // sentence and then collapse to a 72 px chip, shifting every task twice.
    // The fixed Context Island has room to keep the useful state and device
    // count visible for the full connection lifetime, so no timer or geometry
    // transition is needed.
    onRemotePresentChanged: if (root.remotePresent) {
        root.detailContext = "remote";
    }

    // Some players publish position only on request. Wake once per second only
    // while progress is both moving and visible (popup open or capsule hovered).
    Timer {
        id: positionSync
        interval: 1000
        repeat: true
        running: root.playing && root.hasTimeline
                 && root.visible && (root.expanded || root.compactHovered)
                 && (!root.remotePresent || (root.expanded && !root.showRemoteDetails))
        onTriggered: if (root.player) { root.player.updatePosition(); }
    }

    Plasmoid.status: PlasmaCore.Types.ActiveStatus
    Plasmoid.icon: root.contextIcon
    readonly property var noticeLane: compactRepresentationItem?.noticeItem ?? null
    toolTipTextFormat: Text.PlainText
    toolTipMainText: showInlineTools && writingContext?.kind && !stripRequested
        ? root.local("مساعد الكتابة", "Writing assistant") + " · " + writingContext.label
        : noticeLane?.showing && !noticeLane.safety ? noticeLane.title : root.contextTitle
    toolTipSubText: showInlineTools && writingContext?.kind && !stripRequested
        ? root.local("افتح رموزًا وأدوات تناسب التطبيق", "Open symbols and tools for this app")
        : noticeLane?.showing && !noticeLane.safety ? noticeLane.detail : root.contextSource + (root.unread ? "\n" + root.historyLabel : "")

    switchWidth: Kirigami.Units.gridUnit * 16
    switchHeight: Kirigami.Units.gridUnit * 11

    // Pointer and key gestures commit once on release. Wheel moves have no
    // pressed phase. A closed popup or a changed MPRIS target cancels a drag.
    component MediaSlider: PC3.Slider {
        id: slider
        required property real measured
        signal commitRequested(real amount)
        readonly property bool available: enabled && visible && root.expanded
            && root.contextPage && root.showMediaDetails && !!root.player
        property bool changedByUser: false
        property var sourcePlayer: null
        value: measured
        function cancelGesture() {
            sourcePlayer = null;
            changedByUser = false;
            value = Qt.binding(() => slider.measured);
        }
        onAvailableChanged: if (!available) cancelGesture()
        Connections {
            target: root
            function onPlayerChanged() { slider.cancelGesture(); }
            function onTrackChanged() { slider.cancelGesture(); }
            function onArtistChanged() { slider.cancelGesture(); }
            function onAlbumChanged() { slider.cancelGesture(); }
        }
        onMoved: {
            if (pressed) changedByUser = true;
            else if (available) commitRequested(value);
        }
        onPressedChanged: {
            if (pressed) {
                sourcePlayer = available ? root.player : null;
                changedByUser = false;
            } else if (changedByUser && available && sourcePlayer === root.player) {
                sourcePlayer = null;
                changedByUser = false;
                commitRequested(value);
            } else {
                cancelGesture();
            }
        }
    }

    compactRepresentation: FocusScope {
        id: compact
        readonly property var noticeItem: noticeLoader.item
        readonly property bool writing: root.showInlineTools && !!root.writingContext?.kind && !root.stripRequested
        readonly property bool announcing: noticeItem?.showing ?? false
        readonly property bool safety: root.remotePresent || root.privacyPresent
            || root.storeJobPresent || root.moaiJobPresent
        readonly property bool showBell: root.unread > 0 && !root.showInlineTools && !compact.announcing
        activeFocusOnTab: true
        onActiveFocusChanged: root.compactFocused = activeFocus
        Keys.onReturnPressed: event => { if (!event.isAutoRepeat) { root.openPrimary(); } }
        Keys.onEnterPressed: event => { if (!event.isAutoRepeat) { root.openPrimary(); } }
        Keys.onSpacePressed: event => {
            if (!event.isAutoRepeat) { root.openPrimary(); }
        }
        Keys.onEscapePressed: root.expanded = false
        Accessible.role: Accessible.Button
        Accessible.name: compact.announcing && !compact.safety ? noticeItem.title
            : compact.writing ? (root.writingContext?.label || root.contextTitle) : root.contextTitle
        Accessible.description: compact.announcing && !compact.safety ? noticeItem.detail : root.contextSource
        Accessible.onPressAction: root.openPrimary()

        // One invariant width is the central design decision: context changes
        // are allowed to move pixels INSIDE the Island, never its neighbours.
        // 9.5 grid units measure 171 px on the reference 4K/265% session. The
        // first fixed prototype used 14 and read as a second search bar instead
        // of an Island. Compact artwork and one 34 px action leave the title a
        // useful lane without giving activity permission to move the taskbar.
        readonly property real stableWidth: Math.round(Kirigami.Units.gridUnit * 9.5)
        implicitWidth: stableWidth
        implicitHeight: root.design.panelHeight
        Layout.preferredWidth: stableWidth
        Layout.minimumWidth: stableWidth
        Layout.maximumWidth: stableWidth
        Layout.fillHeight: true
        opacity: 1
        enabled: true
        visible: true
        clip: true

        HoverHandler {
            id: compactHover
            onHoveredChanged: root.compactHovered = hovered
        }

        Rectangle {
            id: compactShell
            anchors.fill: parent
            anchors.topMargin: 2
            anchors.bottomMargin: 2
            radius: height / 2
            readonly property color liveTint: root.remotePresent
                ? (root.remoteMode === "paused" ? Kirigami.Theme.neutralTextColor : Kirigami.Theme.positiveTextColor)
                : Kirigami.Theme.highlightColor
            Rectangle {
                anchors.fill: parent
                anchors.margins: 1
                radius: parent.radius
                opacity: root.active || compact.writing || compact.announcing || root.expanded ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: root.motionGeometry } }
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: Qt.alpha(compactShell.liveTint, root.rtl ? 0.025 : 0.16) }
                    GradientStop { position: 1; color: Qt.alpha(compactShell.liveTint, root.rtl ? 0.16 : 0.025) }
                }
            }
            // A single sweep traces the change without covering the text or
            // moving neighbouring tasks. Stop immediately for reduced motion.
            readonly property string signalKey: compact.writing ? "write-" + root.writingContext?.kind
                : compact.announcing ? "notice" : root.remotePresent ? root.remoteMode
                : root.privacyPresent ? root.privacyType : root.voiceForeground ? root.voicePhase
                : root.storeJobPresent ? "store" : root.moaiJobPresent ? "mira"
                : root.mediaPresent ? (root.playing ? "playing" : "paused") : "idle"
            onSignalKeyChanged: {
                if (visible && root.motionEnabled && signalKey !== "idle") ripple.restart();
            }
            Connections {
                target: root
                function onMotionEnabledChanged() { if (!root.motionEnabled) ripple.stop(); }
            }
            Rectangle {
                id: glint
                visible: ripple.running && root.motionEnabled
                height: 2
                y: 1
                radius: 1
                width: 34
                color: compactShell.liveTint
                ParallelAnimation {
                    id: ripple
                    NumberAnimation {
                        target: glint; property: "x"
                        from: root.rtl ? compactShell.width - 54 : 20
                        to: root.rtl ? 20 : compactShell.width - 54
                        duration: root.motionGeometry * 2; easing.type: Easing.InOutCubic
                    }
                    NumberAnimation {
                        target: glint; property: "opacity"; from: 0.88; to: 0
                        duration: root.motionGeometry * 2; easing.type: Easing.InQuad
                    }
                }
            }
            // Follow the live glass-clarity control, using the same fill rule
            // as the other MoOS surfaces. Palette and depth still set the
            // balanced density; clear and solid remain visibly different.
            readonly property real restingFill: root.design.glassFill(Kirigami.Theme.backgroundColor,
                root.design.glassLevelPanel, root.design.glassRestingOpacity)
            // Solid glass can already be at 0.97 before the pointer arrives.
            color: Qt.alpha(Kirigami.Theme.backgroundColor,
                Math.min(1, restingFill + (compactHover.hovered ? 0.05 : 0)))
            border.width: compact.activeFocus ? 2 : root.design.borderHairline
            border.color: compact.activeFocus ? Kirigami.Theme.highlightColor
                : (compactHover.hovered
                    ? Qt.alpha(Kirigami.Theme.textColor, 0.22)
                    : root.design.glassEdge(Kirigami.Theme.backgroundColor,
                                            root.design.glassLevelPanel))
            antialiasing: true

            Behavior on border.color {
                ColorAnimation { duration: root.motionFast }
            }
            Behavior on color {
                ColorAnimation { duration: root.motionFast }
            }

            MouseArea {
                anchors.fill: parent
                acceptedButtons: Qt.LeftButton | Qt.MiddleButton
                cursorShape: Qt.PointingHandCursor
                // Same press-time capture as the launcher's compact button: if
                // the expanded dialog dismissed itself on this press, release
                // must not read the post-dismiss state and re-open it.
                property bool wasExpanded: false
                onPressed: wasExpanded = root.expanded
                onClicked: mouse => {
                    if (!root.active) {
                        root.openPrimary();
                    } else if (root.remotePresent) {
                        if (mouse.button === Qt.MiddleButton) {
                            Qt.openUrlExternally("moos://app/remote");
                        } else {
                            root.expanded = !wasExpanded;
                        }
                    } else if (root.voiceForeground && mouse.button === Qt.LeftButton && !wasExpanded) {
                        root.openVoicePane();
                    } else if (mouse.button === Qt.MiddleButton) {
                        root.togglePlaying();
                    } else {
                        root.expanded = !wasExpanded;
                    }
                }
                onWheel: wheel => {
                    if (root.remotePresent || !root.player || !root.hasVolume) {
                        wheel.accepted = false;
                        return;
                    }
                    root.player.changeVolume(wheel.angleDelta.y > 0 ? 0.05 : -0.05,
                                             true);
                }
            }

            RowLayout {
                visible: !compact.announcing || compact.safety
                enabled: visible
                onVisibleChanged: {
                    if (visible && root.motionEnabled && compact.visible) returnToContext.restart();
                    else { returnToContext.stop(); opacity = 1; }
                }
                NumberAnimation on opacity {
                    id: returnToContext
                    running: false
                    from: 0.42; to: 1
                    duration: root.motionFast
                    easing.type: Easing.OutCubic
                }
                anchors.fill: parent
                anchors.leftMargin: compact.showBell && !root.rtl ? 3 : 8
                anchors.rightMargin: compact.showBell && root.rtl ? 3 : 8
                // The shell already reserves two pixels above and below.
                // Keep its full line room: Meyar Arabic needs28px at the
                // minimum readable size in a34px panel slot.
                anchors.topMargin: 0
                anchors.bottomMargin: 0
                spacing: compact.showBell ? 1 : root.design.space1
                layoutDirection: root.rtl ? Qt.RightToLeft : Qt.LeftToRight

                Loader {
                    objectName: "islandInlineStrip"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    active: root.showInlineTools && !compact.writing
                    visible: active
                    sourceComponent: MoKeyboard.SystemStrip {
                        compact: true
                        rtl: root.rtl
                        language: root.rtl ? "ar" : "en"
                        opacity: 0
                        Component.onCompleted: opacity = 1
                        Behavior on opacity { NumberAnimation { duration: root.motionFast } }
                    }
                }

                Rectangle {
                    id: contextPlate
                    visible: !root.showInlineTools || compact.writing
                    // Artwork is secondary to the title. Its size never
                    // consumes the text lane when the panel becomes shorter.
                    readonly property int artSize: compact.showBell && compactAction.targetSize > 28
                        ? 18 : Math.min(26, Math.max(18, compactShell.height - 8))
                    Layout.preferredWidth: artSize
                    Layout.preferredHeight: artSize
                    Layout.minimumWidth: artSize
                    Layout.maximumWidth: artSize
                    Layout.alignment: Qt.AlignVCenter
                    radius: 8
                    color: "transparent"
                    // The context change is SPRUNG, not timed.
                    //
                    // A NumberAnimation with an easing curve arrives at 1.0 on a
                    // schedule: the plate reaches its size because the clock ran
                    // out, and two changes in quick succession restart the curve
                    // from 0.90 with a visible jerk. MoOS already owns the
                    // physical answer — MoUI.SpringFeedback is what a MoOS Button,
                    // the brand plasmoid and Search all settle with — so the
                    // Island settles the same way instead of inventing a third
                    // motion language inside the bar.
                    //
                    // Retargetable is the property that matters here. Media can
                    // replace Remote which can replace Store within a second, and
                    // a spring that is already moving simply acquires the new
                    // target and keeps its velocity. It settles once, in one
                    // continuous move, rather than snapping back to restart.
                    //
                    // SCALE ONLY, which is SpringFeedback's own rule: the Island's
                    // width is fixed and its layout never moves, so nothing a
                    // neighbouring task icon can see is on a spring.
                    scale: contextSpring.value
                    opacity: 1

                    MoUI.SpringFeedback {
                        id: contextSpring
                        motionEnabled: root.motionEnabled
                        targetScale: 1
                    }

                    Connections {
                        target: root
                        function onContextIconChanged() {
                            if (root.motionEnabled && root.visible) {
                                // Compress, then let the spring carry it back.
                                // The dip is what reads as "this changed"; the
                                // physics is what makes it feel like an object
                                // rather than a fade.
                                contextSpring.value = 0.90;
                                contextSpring.retarget();
                                contextFade.restart();
                            }
                        }
                        function onMotionEnabledChanged() {
                            if (!root.motionEnabled) {
                                contextFade.stop();
                                contextSpring.value = 1;
                                contextPlate.opacity = 1;
                            }
                        }
                    }
                    // Opacity stays on a curve on purpose: a cross-fade is not a
                    // physical event, and springing it would overshoot past 1.
                    NumberAnimation {
                        id: contextFade
                        target: contextPlate; property: "opacity"
                        from: 0.48; to: 1
                        duration: root.motionFast
                        easing.type: Easing.OutCubic
                    }

                    // NOT Rectangle{radius}+clip: Qt clips a child to the
                    // item's BOUNDING BOX, never to its rounded corners, so an
                    // Image inside a rounded frame renders as a hard square
                    // that pokes out of every corner. It was invisible while
                    // the art was soft and became obvious the moment the
                    // decode was fixed. ShadowedImage rounds the texture
                    // itself with distance fields — the same primitive
                    // Kirigami's own cards use — so there is no mask layer and
                    // no MultiEffect in plasmashell's always-on budget.
                    // radiusControl, not a circle: the expanded cover is a
                    // rounded square, so the artwork no longer changes shape
                    // when the capsule opens.
                    Kirigami.ShadowedImage {
                        id: compactArt
                        anchors.fill: parent
                        radius: parent.radius
                        source: root.artworkSource
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                        sourceSize.width: root.decodePx(width)
                        visible: !root.remotePresent
                                 && !root.privacyPresent
                                 && !root.storeJobPresent
                                 && !root.moaiJobPresent
                                 && !root.voiceForeground
                                 && root.artworkSource.length > 0
                                 && status === Image.Ready
                        onStatusChanged: if (status === Image.Error
                                && root.artworkSource !== root.artUrl) {
                            root.artworkBridgeFailed = true;
                        }
                    }
                    Kirigami.Icon {
                        anchors.centerIn: parent
                        width: 18
                        height: 18
                        source: compact.writing ? "input-keyboard" : root.contextIcon
                        // A player publishes a desktop-entry NAME, which is not
                        // always an icon name: MoPlayer's entry is
                        // `org.moos.moplayer` and its icon is `moos-moplayer`,
                        // so the capsule drew the theme's "unknown file" sheet —
                        // a question mark on the bar next to a working player,
                        // measured on the station on 2026-09-18.
                        fallback: "applications-multimedia-symbolic"
                        color: root.privacyPresent
                            ? (root.privacyType === "camera"
                                ? Kirigami.Theme.positiveTextColor
                                : (root.privacyType === "screen" ? Kirigami.Theme.highlightColor : Kirigami.Theme.neutralTextColor))
                            : Kirigami.Theme.highlightColor
                        visible: !compactArt.visible && !root.voiceForeground
                    }
                    MiraVoiceBars {
                        anchors.centerIn: parent
                        width: 16
                        height: 15
                        visible: root.voiceForeground
                        phase: root.voicePhase
                        ink: root.voicePhase === "listening" ? Kirigami.Theme.positiveTextColor
                            : Kirigami.Theme.highlightColor
                        duration: root.motionFast
                    }

                    // Live state on the settled chip, never animated: a status dot (active or
                    // paused) and, for more than one device, the count. Both come from the same
                    // presence files as the sentence they replace.
                    Rectangle {
                        visible: root.remotePresent
                        width: 8
                        height: 8
                        radius: 4
                        anchors.top: parent.top
                        anchors.topMargin: -2
                        anchors.right: root.rtl ? undefined : parent.right
                        anchors.left: root.rtl ? parent.left : undefined
                        anchors.rightMargin: -2
                        anchors.leftMargin: -2
                        color: root.remoteMode === "paused"
                            ? Kirigami.Theme.neutralTextColor
                            : Kirigami.Theme.positiveTextColor
                        border.width: 2
                        border.color: Kirigami.Theme.backgroundColor
                    }

                    // Status dot for active privacy usage (Camera = green, Screen = cyan, Mic = amber)
                    Rectangle {
                        visible: !root.remotePresent && root.privacyPresent
                        width: 8
                        height: 8
                        radius: 4
                        anchors.top: parent.top
                        anchors.topMargin: -2
                        anchors.right: root.rtl ? undefined : parent.right
                        anchors.left: root.rtl ? parent.left : undefined
                        anchors.rightMargin: -2
                        anchors.leftMargin: -2
                        color: root.privacyType === "camera"
                            ? Kirigami.Theme.positiveTextColor
                            : (root.privacyType === "screen"
                                ? Kirigami.Theme.highlightColor
                                : Kirigami.Theme.neutralTextColor)
                        border.width: 2
                        border.color: Kirigami.Theme.backgroundColor
                    }
                    Rectangle {
                        visible: root.remotePresent && root.remoteSessions > 1
                        height: 16
                        width: Math.max(16, remoteCount.implicitWidth + 8)
                        radius: 8
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: -3
                        anchors.right: root.rtl ? undefined : parent.right
                        anchors.left: root.rtl ? parent.left : undefined
                        anchors.rightMargin: -4
                        anchors.leftMargin: -4
                        color: Kirigami.Theme.highlightColor
                        Text {
                            id: remoteCount
                            anchors.centerIn: parent
                            text: String(root.remoteSessions)
                            color: Kirigami.Theme.highlightedTextColor
                            font.pixelSize: 10
                            font.weight: Font.Bold
                        }
                    }
                }

                Item {
                    id: compactText
                    visible: !root.showInlineTools || compact.writing
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumWidth: 0
                    Layout.minimumHeight: 0
                    Layout.maximumHeight: Math.max(0, compactShell.height)
                    clip: true
                    // One natural line, centred in its actual available room.
                    // Arabic's painted line was28px while the old box claimed
                    //17px. A fixed lineHeight never shrinks that painted ink.
                    opacity: 1
                    function stopTrackTurn() {
                        trackTurn.stop();
                        compactText.opacity = 1;
                    }
                    onVisibleChanged: if (!visible) { stopTrackTurn(); }
                    Connections {
                        target: root
                        function onCompactTitleChanged() {
                            if (root.motionEnabled && compactText.visible && root.visible) {
                                trackTurn.restart();
                            } else {
                                compactText.stopTrackTurn();
                            }
                        }
                        function onMotionEnabledChanged() {
                            if (!root.motionEnabled) { compactText.stopTrackTurn(); }
                        }
                        function onVisibleChanged() {
                            if (!root.visible) { compactText.stopTrackTurn(); }
                        }
                    }
                    NumberAnimation {
                        id: trackTurn
                        target: compactText; property: "opacity"
                        from: 0.35; to: 1; duration: root.motionFast
                    }
                    PC3.Label {
                        id: compactCaption
                        objectName: "islandCompactCaption"
                        anchors.fill: parent
                        text: root.compactTitle
                        textFormat: Text.PlainText
                        color: Kirigami.Theme.textColor
                        font.pixelSize: root.design.typeSecondary
                        font.weight: Font.DemiBold
                        fontSizeMode: Text.VerticalFit
                        minimumPixelSize: 12
                        elide: Text.ElideRight
                        wrapMode: Text.NoWrap
                        maximumLineCount: 1
                        verticalAlignment: Text.AlignVCenter
                        horizontalAlignment: root.rtl ? Text.AlignRight : Text.AlignLeft
                    }
                }

                // Discrete unread signal. Keep the primary action, timeline,
                // privacy and Remote indicators independent of history.
                Item {
                    visible: compact.showBell
                    Layout.preferredWidth: root.design.targetControl
                    Layout.minimumWidth: Layout.preferredWidth
                    Layout.maximumWidth: Layout.preferredWidth
                    Layout.fillHeight: true
                    Layout.minimumHeight: 0
                    PC3.ToolButton {
                        id: historyButton
                        objectName: "islandNotificationHistory"
                        anchors.centerIn: parent
                        width: parent.width
                        height: root.design.targetControl
                        enabled: compact.showBell
                        focusPolicy: Qt.StrongFocus
                        text: root.historyLabel
                        Accessible.name: text
                        onClicked: if (enabled) root.openHistory()
                        Keys.onReturnPressed: event => { if (!event.isAutoRepeat) click(); }
                        Keys.onEnterPressed: event => { if (!event.isAutoRepeat) click(); }
                        background: Item {
                            Rectangle {
                                anchors.centerIn: parent
                                width: 28; height: 28; radius: 14
                                color: Qt.alpha(Kirigami.Theme.highlightColor,
                                    historyButton.down ? 0.26 : historyButton.hovered ? 0.18 : 0.09)
                                border.width: historyButton.visualFocus ? 2 : 0
                                border.color: Kirigami.Theme.highlightColor
                                Behavior on color { ColorAnimation { duration: root.motionFast } }
                            }
                        }
                        contentItem: Item {
                            Kirigami.Icon {
                                anchors.centerIn: parent
                                width: 18; height: 18
                                source: "moos-notification-symbolic"
                                color: Kirigami.Theme.textColor
                            }
                        }
                        Rectangle {
                            anchors.centerIn: parent
                            anchors.horizontalCenterOffset: root.rtl ? -7 : 7
                            anchors.verticalCenterOffset: -7
                            width: 9; height: 9; radius: 4.5
                            border.width: 1.5
                            border.color: Kirigami.Theme.backgroundColor
                            color: Kirigami.Theme.highlightColor
                        }
                    }
                }

                // One reserved action slot. Five fading siblings briefly
                // consumed the title lane together during context changes.
                Item {
                    Layout.preferredWidth: compactAction.targetSize
                    Layout.minimumWidth: Layout.preferredWidth
                    Layout.maximumWidth: Layout.preferredWidth
                    Layout.fillHeight: true
                    Layout.minimumHeight: 0
                    Layout.maximumHeight: Math.max(0, compactShell.height - 4)
                    MediaControl {
                        id: compactAction
                        anchors.centerIn: parent
                        slotSize: 28
                        toolTipEnabled: false // Plasma owns this panel applet's tooltip.
                        revealed: true
                        controlEnabled: root.voiceActionVisible || !root.mediaPresent || root.remotePresent
                            || root.privacyPresent || root.storeJobPresent || root.moaiJobPresent
                            || (root.playing ? root.canPause : (root.canPlay || root.canControl))
                        iconName: compact.writing ? "moos-grid-symbolic"
                            : root.showInlineTools ? "go-down-symbolic"
                            : root.voiceActionVisible ? "moos-microphone-symbolic"
                            : root.remotePresent ? "configure-symbolic"
                            : root.privacyPresent ? "moos-close-symbolic"
                            : root.storeJobPresent ? "moos-store"
                            : root.moaiJobPresent ? root.moaiJobIcon
                            : root.playing ? "media-playback-pause-symbolic" : "media-playback-start-symbolic"
                        label: compact.writing ? root.local("أدوات سريعة", "Quick tools")
                            : root.showInlineTools ? root.local("العودة إلى الجزيرة", "Return to Island")
                            : root.voiceActionVisible ? root.local("افتح صوت ميرا", "Open Mira voice")
                            : root.remotePresent ? root.local("فتح إعدادات التحكم", "Open Remote controls")
                            : root.privacyPresent ? root.local("إيقاف", "Stop")
                            : root.storeJobPresent ? root.local("المتجر", "Store")
                            : root.moaiJobPresent ? root.local("فتح ميرا", "Open Mira")
                            : root.playing ? root.local("إيقاف مؤقت", "Pause") : root.local("تشغيل", "Play")
                        onActivated: {
                            if (compact.writing) {
                                root.stripRequested = true;
                            } else if (root.showInlineTools) {
                                root.stripDismissed = true;
                            } else if (root.voiceActionVisible) {
                                root.openVoicePane();
                            } else if (root.remotePresent) {
                                Qt.openUrlExternally("moos://app/remote");
                            } else if (root.privacyPresent) {
                                Qt.openUrlExternally("moos://privacy/stop/" + root.privacyType + "/" + root.privacyNodeId);
                            } else if (root.storeJobPresent) {
                                Qt.openUrlExternally("moos://app/store");
                            } else if (root.moaiJobPresent) {
                                root.openMoAI();
                            } else {
                                root.togglePlaying();
                            }
                        }
                    }
                }
            }

            // Progress belongs to the lower rim. It does not steal a
            // second line from the caption or move the action controls.
            Item {
                id: timelineLane
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                anchors.leftMargin: 14
                anchors.rightMargin: 14
                anchors.bottomMargin: 2
                height: 2
                visible: (!compact.announcing || compact.safety) && !root.voiceForeground && ((!root.remotePresent && !root.privacyPresent && !root.storeJobPresent
                          && !root.moaiJobPresent && root.hasTimeline)
                         || (!root.remotePresent && !root.privacyPresent && root.storeJobPresent && root.storeJobProgress > 0))

                Rectangle {
                    anchors.fill: parent
                    radius: height / 2
                    color: Qt.alpha(Kirigami.Theme.textColor, 0.14)
                }
                Rectangle {
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    anchors.left: root.rtl ? undefined : parent.left
                    anchors.right: root.rtl ? parent.right : undefined
                    width: parent.width * (root.storeJobPresent ? root.bounded(root.storeJobProgress / 100, 0, 1) : root.progress)
                    radius: height / 2
                    color: Kirigami.Theme.highlightColor
                    // A settle, not a crawl: position only arrives while the
                    // capsule is hovered or open, so this never runs at rest.
                    Behavior on width {
                        NumberAnimation {
                            duration: root.motionFast
                            easing.type: Easing.OutCubic
                        }
                    }
                }
            }

            Loader {
                id: noticeLoader
                anchors.fill: parent
                // The native tray registers its embedded QML module during shell startup.
                active: false
                source: "IslandNotices.qml"
                Component.onCompleted: Qt.callLater(function() { noticeLoader.active = true; })
                onLoaded: {
                    item.location = Qt.binding(() => Plasmoid.location);
                    item.safety = Qt.binding(() => compact.safety);
                    item.expanded = Qt.binding(() => root.expanded);
                    item.historyOpen = Qt.binding(() => root.historyPane);
                    item.historyRequested.connect(() => root.openPopupPage("history"));
                    item.previewEnabled = true;
                    item.allowed = Qt.binding(() => !MoKeyboard.PanelState.locked
                        && !MoKeyboard.PanelState.greeter && !root.voiceForeground);
                    // Plasma can retain focus on the shell long after a tap.
                    // Protect actual interactions, not that stale focus ring.
                    item.occupied = Qt.binding(() => (root.compactHovered && !compact.safety) || compactAction.down
                        || (root.showInlineTools && root.compactFocused));
                    item.rtl = Qt.binding(() => root.rtl);
                }
            }
        }
    }

    fullRepresentation: FocusScope {
        id: expanded
        Keys.onEscapePressed: root.expanded = false
        readonly property int header: 72
        readonly property int ceiling: Math.max(240, Screen.height - Kirigami.Units.gridUnit * 7)
        readonly property int pageHeight: root.voicePane ? 300
            : root.toolsPane ? toolsHeight + header
            : root.historyPane ? 548
            : root.searching ? root.searchSurfaceUnits * Kirigami.Units.gridUnit + header
                + (searchRecentApps.count > 0 ? 54 : -56)
            : (root.showMediaDetails ? 510 : root.showRemoteDetails && (root.mediaPresent || root.toolContext?.kind) ? 426 : 386) + (root.multipleContexts ? 56 : 0)
        readonly property int writingHeight: writing.active
            ? (writing.item?.implicitHeight || 170) + root.design.space3 : 0
        readonly property int toolsHeight: (deviceTools.item?.implicitHeight
            || root.design.targetComfortable * 2 + root.design.space3) + root.design.space4 * 2 + writingHeight
        function focusPageAction() {
            if (root.searching) searchView.focusField();
            else if (root.voicePane) voicePanel.focusAction();
            else if (root.toolsPane && deviceTools.item) deviceTools.item.focusBack();
        }

        // A saved desktop popup size can be shorter than its implicit content.
        // Bound each page itself and put overflow in its own scroll viewport.
        Layout.minimumWidth: Math.min(484, Screen.width - 42)
        Layout.preferredWidth: Math.min(512, Screen.width - 42)
        Layout.maximumWidth: Math.min(620, Screen.width - 42)
        Layout.preferredHeight: Math.min(expanded.ceiling, expanded.pageHeight)
        Layout.minimumHeight: Layout.preferredHeight
        Layout.maximumHeight: root.voicePane ? 300 : root.active && !root.searching && !root.historyPane
            ? Math.min(expanded.ceiling, expanded.pageHeight) : Layout.preferredHeight
        opacity: root.motionEnabled ? 0 : 1
        scale: root.motionEnabled ? 0.96 : 1
        transformOrigin: Item.Bottom

        function revealPopup() {
            if (!root.motionEnabled || !root.expanded || !expanded.visible) {
                expandedEntrance.stop();
                expanded.opacity = 1;
                expanded.scale = 1;
            } else if (root.expanded) {
                expanded.opacity = 0;
                expanded.scale = 0.96;
                expandedEntrance.restart();
            }
        }
        Component.onCompleted: revealPopup()
        Connections {
            target: root
            function onExpandedChanged() {
                expanded.revealPopup();
            }
            function onMotionEnabledChanged() { expanded.revealPopup(); }
        }
        onVisibleChanged: revealPopup()
        ParallelAnimation {
            id: expandedEntrance
            NumberAnimation {
                target: expanded; property: "opacity"; from: 0; to: 1
                duration: root.motionGeometry; easing.type: Easing.OutCubic
            }
            NumberAnimation {
                target: expanded; property: "scale"; from: 0.96; to: 1
                duration: root.motionGeometry; easing.type: root.design.easeEmphasis
            }
        }

        Rectangle {
            anchors.fill: parent
            radius: 21
            color: Qt.alpha(Kirigami.Theme.backgroundColor, 0.76)
            border.width: 1
            border.color: Qt.alpha(Kirigami.Theme.textColor, 0.09)
            Rectangle {
                anchors.fill: parent
                anchors.margins: 1
                radius: parent.radius
                gradient: Gradient {
                    GradientStop { position: 0; color: Qt.alpha(Kirigami.Theme.highlightColor, 0.105) }
                    GradientStop { position: 0.58; color: "transparent" }
                }
            }
        }
        IslandNavigation {
            id: navigation
            anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
            anchors.margins: 8
            controller: root
        }

        Item {
            id: deck
            anchors.fill: parent
            anchors.topMargin: expanded.header
            clip: true
            readonly property string page: root.popupPage + (root.contextPage ? "/" + root.selectedDetailContext : "")
            onPageChanged: {
                turn.stop();
                opacity = 1;
                if (root.expanded && root.motionEnabled) turn.restart();
            }
            NumberAnimation {
                id: turn
                target: deck; property: "opacity"; from: 0.42; to: 1
                duration: root.motionFast
                easing.type: Easing.OutCubic
            }
        }
        Loader {
            id: alertHistory
            parent: deck
            anchors.fill: parent
            anchors.margins: 12
            active: root.historyPane && root.expanded && !MoKeyboard.PanelState.locked
                && !MoKeyboard.PanelState.greeter
            visible: active
            sourceComponent: IslandHistory {}
        }

        SearchView {
            id: searchView
            parent: deck
            anchors.fill: parent
            visible: !root.active && root.contextPage || root.searching
            enabled: visible
            z: 20
            controller: root
            resultModel: searchResults
            recentModel: searchRecentApps
        }

        Flickable {
            id: toolScroll
            parent: deck
            anchors.fill: parent
            visible: root.expanded && root.toolsPane
            enabled: visible
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            contentWidth: width
            contentHeight: expanded.toolsHeight
            flickableDirection: Flickable.VerticalFlick
            QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
            onVisibleChanged: contentY = 0
            Loader {
                id: writing
                x: root.design.space4
                width: Math.max(1, toolScroll.width - 2 * x)
                y: root.design.space4
                active: toolScroll.visible && !!root.toolContext
                sourceComponent: IslandWriting {
                    controller: root
                    context: root.toolContext || ({actions: [], label: "", icon: ""})
                    onCopySymbol: value => searchView.copyText(value)
                }
            }
            Loader {
                id: deviceTools
                objectName: "islandDeviceToolsLoader"
                x: root.design.space4
                width: Math.max(1, toolScroll.width - 2 * x)
                y: root.design.space4 + expanded.writingHeight
                active: root.expanded && root.toolsPane
                visible: active
                enabled: active
                sourceComponent: IslandDeviceTools {
                    rtl: root.rtl
                    onBack: {
                        if (root.voiceForeground && root.selectedDetailContext === "") root.openVoicePane();
                        else {
                            root.popupPage = "context";
                            Qt.callLater(() => {
                                if (root.expanded && root.contextPage && root.toolsOpener?.visible)
                                    root.toolsOpener.forceActiveFocus(Qt.BacktabFocusReason);
                            });
                        }
                    }
                }
                onLoaded: if (root.toolsPane && root.expanded) item.focusBack()
            }
        }

        MiraVoicePanel {
            id: voicePanel
            parent: deck
            enabled: visible
            anchors.fill: parent
            anchors.margins: root.design.space4
            visible: root.voicePane
            connection: voice
            rtl: root.rtl
            motionDuration: root.motionFast
            phaseLabel: root.voicePhaseLabel
            onBack: {
                if (root.voiceForeground && root.selectedDetailContext === "") root.expanded = false;
                else root.popupPage = "context";
            }
            onOpenMira: root.openMoAI()
            onOpenSettings: root.openDestination("moos://ai/voice")
        }

        Flickable {
            id: activityViewport
            LayoutMirroring.enabled: root.rtl
            LayoutMirroring.childrenInherit: true
            parent: deck
            anchors.fill: parent
            anchors.topMargin: root.multipleContexts ? 68 : 12
            anchors.bottomMargin: 16
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            visible: root.active && root.contextPage && !root.searching
            contentWidth: width
            contentHeight: {
                let h = height;
                for (const column of contentItem.children) {
                    if (column.visible) h = Math.max(h, column.implicitHeight);
                }
                return h;
            }
            flickableDirection: Flickable.VerticalFlick
            QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
            Connections {
                target: deck
                function onPageChanged() { activityViewport.contentY = 0; }
            }
        }

        PC3.TabBar {
            id: contextTabs
            parent: deck
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.margins: root.design.space4
            height: 44
            clip: true
            visible: root.active && root.multipleContexts && root.contextPage
            currentIndex: root.showRemoteDetails ? 0
                : (root.showPrivacyDetails ? 1
                    : (root.showStoreDetails ? 2 : (root.showMoaiDetails ? 3
                        : (root.showMediaDetails ? 4 : -1))))
            LayoutMirroring.enabled: root.rtl
            LayoutMirroring.childrenInherit: true
            // Qt's native arrow navigation counts hidden children and changes
            // currentIndex without clicking. Route from the focused visible
            // tab through its ordinary action, keeping the domain binding live.
            function focusAdjacent(fromIndex, direction) {
                for (let step = 1; step <= count; ++step) {
                    const index = (fromIndex + direction * step + count) % count;
                    const tab = itemAt(index);
                    if (tab && tab.visible && tab.enabled) {
                        tab.forceActiveFocus(Qt.TabFocusReason);
                        tab.clicked();
                        return;
                    }
                }
            }
            // Invisible TabBar children still count in its default equal-width formula.
            // Give each active tab its text width, and inactive tabs no width at all.
            PC3.TabButton {
                id: remoteTab
                Keys.onReturnPressed: event => {
                    if (!event.isAutoRepeat) clicked();
                    event.accepted = true;
                }
                Keys.onEnterPressed: event => {
                    if (!event.isAutoRepeat) clicked();
                    event.accepted = true;
                }
                Keys.onLeftPressed: event => {
                    contextTabs.focusAdjacent(0, root.rtl ? 1 : -1);
                    event.accepted = true;
                }
                Keys.onRightPressed: event => {
                    contextTabs.focusAdjacent(0, root.rtl ? -1 : 1);
                    event.accepted = true;
                }
                visible: root.remotePresent
                width: visible ? Math.max(96, implicitWidth) : 0
                height: contextTabs.height
                topPadding: 6
                bottomPadding: 6
                leftPadding: 12
                rightPadding: 12
                text: root.local("التحكم عن بُعد", "Remote")
                onClicked: root.detailContext = "remote"
                contentItem: PC3.Label {
                    text: remoteTab.text
                    wrapMode: Text.NoWrap
                    elide: Text.ElideRight
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
            PC3.TabButton {
                id: privacyTab
                Keys.onReturnPressed: event => {
                    if (!event.isAutoRepeat) clicked();
                    event.accepted = true;
                }
                Keys.onEnterPressed: event => {
                    if (!event.isAutoRepeat) clicked();
                    event.accepted = true;
                }
                Keys.onLeftPressed: event => {
                    contextTabs.focusAdjacent(1, root.rtl ? 1 : -1);
                    event.accepted = true;
                }
                Keys.onRightPressed: event => {
                    contextTabs.focusAdjacent(1, root.rtl ? -1 : 1);
                    event.accepted = true;
                }
                visible: root.privacyPresent
                width: visible ? Math.max(96, implicitWidth) : 0
                height: contextTabs.height
                topPadding: 6
                bottomPadding: 6
                leftPadding: 12
                rightPadding: 12
                text: root.local("الخصوصية", "Privacy")
                onClicked: root.detailContext = "privacy"
                contentItem: PC3.Label {
                    text: privacyTab.text
                    wrapMode: Text.NoWrap
                    elide: Text.ElideRight
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
            PC3.TabButton {
                id: storeTab
                Keys.onReturnPressed: event => {
                    if (!event.isAutoRepeat) clicked();
                    event.accepted = true;
                }
                Keys.onEnterPressed: event => {
                    if (!event.isAutoRepeat) clicked();
                    event.accepted = true;
                }
                Keys.onLeftPressed: event => {
                    contextTabs.focusAdjacent(2, root.rtl ? 1 : -1);
                    event.accepted = true;
                }
                Keys.onRightPressed: event => {
                    contextTabs.focusAdjacent(2, root.rtl ? -1 : 1);
                    event.accepted = true;
                }
                visible: root.storeJobPresent
                width: visible ? Math.max(96, implicitWidth) : 0
                height: contextTabs.height
                topPadding: 6
                bottomPadding: 6
                leftPadding: 12
                rightPadding: 12
                text: root.local("المتجر", "Store")
                onClicked: root.detailContext = "store"
                contentItem: PC3.Label {
                    text: storeTab.text
                    wrapMode: Text.NoWrap
                    elide: Text.ElideRight
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
            PC3.TabButton {
                id: moaiTab
                Keys.onReturnPressed: event => {
                    if (!event.isAutoRepeat) clicked();
                    event.accepted = true;
                }
                Keys.onEnterPressed: event => {
                    if (!event.isAutoRepeat) clicked();
                    event.accepted = true;
                }
                Keys.onLeftPressed: event => {
                    contextTabs.focusAdjacent(3, root.rtl ? 1 : -1);
                    event.accepted = true;
                }
                Keys.onRightPressed: event => {
                    contextTabs.focusAdjacent(3, root.rtl ? -1 : 1);
                    event.accepted = true;
                }
                visible: root.moaiJobPresent || voice.active
                width: visible ? Math.max(96, implicitWidth) : 0
                height: contextTabs.height
                topPadding: 6
                bottomPadding: 6
                leftPadding: 12
                rightPadding: 12
                text: root.local("ميرا", "Mira")
                onClicked: {
                    if (voice.active) root.openVoicePane();
                    else root.detailContext = "moai";
                }
                contentItem: PC3.Label {
                    text: moaiTab.text
                    wrapMode: Text.NoWrap
                    elide: Text.ElideRight
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
            PC3.TabButton {
                id: mediaTab
                Keys.onReturnPressed: event => {
                    if (!event.isAutoRepeat) clicked();
                    event.accepted = true;
                }
                Keys.onEnterPressed: event => {
                    if (!event.isAutoRepeat) clicked();
                    event.accepted = true;
                }
                Keys.onLeftPressed: event => {
                    contextTabs.focusAdjacent(4, root.rtl ? 1 : -1);
                    event.accepted = true;
                }
                Keys.onRightPressed: event => {
                    contextTabs.focusAdjacent(4, root.rtl ? -1 : 1);
                    event.accepted = true;
                }
                visible: root.mediaPresent
                width: visible ? Math.max(96, implicitWidth) : 0
                height: contextTabs.height
                topPadding: 6
                bottomPadding: 6
                leftPadding: 12
                rightPadding: 12
                text: root.local("الوسائط", "Media")
                onClicked: root.detailContext = "media"
                contentItem: PC3.Label {
                    text: mediaTab.text
                    wrapMode: Text.NoWrap
                    elide: Text.ElideRight
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
        }

        ColumnLayout {
            parent: activityViewport.contentItem
            x: root.design.space5
            width: Math.max(1, activityViewport.width - 2 * root.design.space5)
            height: Math.max(implicitHeight, activityViewport.height)
            enabled: visible
            spacing: root.design.space4
            visible: root.showRemoteDetails && root.contextPage
            layoutDirection: root.rtl ? Qt.RightToLeft : Qt.LeftToRight

            IslandSignal {
                title: root.remoteTitle
                subtitle: root.remoteSource
                symbol: "moos-pc-remote"
                category: root.local("موج", "Mawj")
                accent: root.remoteMode === "paused" ? Kirigami.Theme.neutralTextColor : Kirigami.Theme.positiveTextColor
                rtl: root.rtl
                motion: root.motionEnabled
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: root.design.space3

                Rectangle {
                    Layout.preferredWidth: 10
                    Layout.preferredHeight: 10
                    radius: 5
                    color: root.remoteMode === "paused"
                        ? Kirigami.Theme.neutralTextColor
                        : Kirigami.Theme.positiveTextColor
                }
                PC3.Label {
                    Layout.fillWidth: true
                    text: root.remoteMode === "paused"
                        ? root.local("المشاركة متوقفة مؤقتًا، والجلسة ما زالت متصلة.",
                                     "Sharing is paused; the session remains connected.")
                        : root.local("تتم مشاركة الشاشة والتحكم مع جهاز موثوق الآن.",
                                     "Screen and controls are shared with a trusted device now.")
                    wrapMode: Text.Wrap
                    color: Kirigami.Theme.textColor
                    horizontalAlignment: Text.AlignLeft
                }
            }

            PC3.Button {
                Layout.fillWidth: true
                Layout.minimumHeight: root.design.targetComfortable
                visible: root.mediaPresent || !!root.toolContext?.kind
                enabled: visible
                text: root.mediaPresent ? root.displayTrack
                    : root.local("أدوات الكتابة", "Writing tools") + " · " + (root.toolContext?.label || "")
                icon.name: root.mediaPresent ? root.playerIcon : "input-keyboard"
                onClicked: {
                    if (root.mediaPresent) root.detailContext = "media";
                    else root.openDeviceTools(this);
                }
            }
            Item { Layout.fillHeight: true }

            RowLayout {
                Layout.fillWidth: true
                layoutDirection: root.rtl ? Qt.RightToLeft : Qt.LeftToRight
                spacing: root.design.space3

                PC3.Button {
                    id: remoteTouchBar
                    objectName: "islandRemoteTouchBar"
                    Layout.fillWidth: true
                    Layout.minimumHeight: root.design.targetComfortable
                    text: root.local("شريط اللمس", "Touch Bar")
                    icon.name: "moos-system-symbolic"
                    onClicked: root.openDeviceTools(remoteTouchBar)
                    Keys.onReturnPressed: event => { if (!event.isAutoRepeat) clicked(); event.accepted = true; }
                    Keys.onEnterPressed: event => { if (!event.isAutoRepeat) clicked(); event.accepted = true; }
                }
                PC3.Button {
                    Layout.fillWidth: true
                    Layout.minimumHeight: root.design.targetComfortable
                    text: root.local("فتح مركز موج", "Open Mawj")
                    icon.name: "configure-symbolic"
                    onClicked: Qt.openUrlExternally("moos://app/remote")
                }
            }
        }

        ColumnLayout {
            parent: activityViewport.contentItem
            x: root.design.space5
            width: Math.max(1, activityViewport.width - 2 * root.design.space5)
            height: Math.max(implicitHeight, activityViewport.height)
            enabled: visible
            spacing: root.design.space4
            visible: root.showPrivacyDetails && root.contextPage
            layoutDirection: root.rtl ? Qt.RightToLeft : Qt.LeftToRight

            IslandSignal {
                title: root.privacyTitle
                subtitle: root.privacyApp
                symbol: root.privacyIcon
                category: root.local("الخصوصية", "Privacy")
                accent: root.privacyType === "camera" ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.neutralTextColor
                rtl: root.rtl
                motion: root.motionEnabled
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: root.design.space3

                Rectangle {
                    Layout.preferredWidth: 10
                    Layout.preferredHeight: 10
                    radius: 5
                    color: root.privacyType === "camera"
                        ? Kirigami.Theme.positiveTextColor
                        : (root.privacyType === "screen" ? Kirigami.Theme.highlightColor : Kirigami.Theme.neutralTextColor)
                }
                PC3.Label {
                    Layout.fillWidth: true
                    text: root.privacyType === "screen"
                        ? root.local("تتم مشاركة الشاشة حالياً مع هذا التطبيق.",
                                     "Screen sharing is currently active with this app.")
                        : (root.privacyType === "camera"
                            ? root.local("الكاميرا قيد الاستخدام حالياً بواسطة هذا التطبيق.",
                                         "Camera is currently in use by this app.")
                            : root.local("الميكروفون قيد التسجيل حالياً بواسطة هذا التطبيق.",
                                         "Microphone is currently in use by this app."))
                    wrapMode: Text.Wrap
                    color: Kirigami.Theme.textColor
                    horizontalAlignment: Text.AlignLeft
                }
            }

            Item { Layout.fillHeight: true }

            PC3.Button {
                Layout.minimumHeight: 52
                Layout.fillWidth: true
                text: root.local("إيقاف فوري بنقرة واحدة", "Stop with One Tap")
                icon.name: "media-playback-stop-symbolic"
                onClicked: {
                    Qt.openUrlExternally("moos://privacy/stop/" + root.privacyType + "/" + root.privacyNodeId);
                    root.expanded = false;
                }
            }
        }

        ColumnLayout {
            parent: activityViewport.contentItem
            x: root.design.space5
            width: Math.max(1, activityViewport.width - 2 * root.design.space5)
            height: Math.max(implicitHeight, activityViewport.height)
            enabled: visible
            spacing: root.design.space4
            visible: root.showStoreDetails && root.contextPage
            layoutDirection: root.rtl ? Qt.RightToLeft : Qt.LeftToRight

            IslandSignal {
                title: root.storeJobTitle
                subtitle: root.storeJobSource
                symbol: root.storeJobIcon
                category: root.local("المتجر", "Store")
                accent: Kirigami.Theme.highlightColor
                rtl: root.rtl
                motion: root.motionEnabled
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: root.design.space2
                visible: root.storeJobProgress > 0

                PC3.ProgressBar {
                    Layout.fillWidth: true
                    from: 0
                    to: 100
                    value: root.storeJobProgress
                }

                RowLayout {
                    Layout.fillWidth: true
                    PC3.Label {
                        Layout.fillWidth: true
                        textFormat: Text.PlainText
                        text: root.storeJobMessage
                        color: Qt.alpha(Kirigami.Theme.textColor, root.design.mutedOpacity)
                        font.pixelSize: root.design.typeCaption
                        elide: Text.ElideRight
                    }
                    Item { Layout.fillWidth: true }
                    PC3.Label {
                        text: Math.round(root.storeJobProgress) + "%"
                        color: Kirigami.Theme.highlightColor
                        font.pixelSize: root.design.typeCaption
                        font.weight: Font.Bold
                    }
                }
            }

            Item { Layout.fillHeight: true }

            PC3.Button {
                Layout.minimumHeight: 52
                Layout.fillWidth: true
                text: root.local("فتح متجر Mo Store", "Open Mo Store")
                icon.name: "moos-store"
                onClicked: Qt.openUrlExternally("moos://app/store")
            }
        }

        ColumnLayout {
            parent: activityViewport.contentItem
            x: root.design.space5
            width: Math.max(1, activityViewport.width - 2 * root.design.space5)
            height: Math.max(implicitHeight, activityViewport.height)
            enabled: visible
            spacing: root.design.space4
            visible: root.showMoaiDetails && root.contextPage
            layoutDirection: root.rtl ? Qt.RightToLeft : Qt.LeftToRight

            IslandSignal {
                title: root.moaiJobTitle
                subtitle: root.moaiJobSource
                symbol: root.moaiJobIcon
                category: root.local("ميرا", "Mira")
                accent: root.moaiJobState === "failed" ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.highlightColor
                rtl: root.rtl
                motion: root.motionEnabled
            }

            PC3.Label {
                Layout.fillWidth: true
                text: root.local("وافقتَ على هذا الإجراء عند ميرا، وتظهر خطواته ونتيجته هناك.",
                                 "You confirmed this action in Mira; its steps and result are shown there.")
                wrapMode: Text.Wrap
                color: Kirigami.Theme.textColor
                horizontalAlignment: Text.AlignLeft
            }

            Item { Layout.fillHeight: true }

            PC3.Button {
                Layout.minimumHeight: 52
                Layout.fillWidth: true
                text: root.local("فتح ميرا", "Open Mira")
                icon.name: root.moaiJobIcon
                onClicked: root.openMoAI()
            }
        }

        ColumnLayout {
            parent: activityViewport.contentItem
            x: root.design.space5
            width: Math.max(1, activityViewport.width - 2 * root.design.space5)
            height: Math.max(implicitHeight, activityViewport.height)
            enabled: visible
            spacing: root.design.space4
            visible: root.showMediaDetails && root.contextPage
            layoutDirection: root.rtl ? Qt.RightToLeft : Qt.LeftToRight

            IslandSignal {
                title: root.displayTrack
                subtitle: [root.artist, root.album].filter(value => value.length > 0).join(" · ")
                symbol: root.playerIcon
                category: root.displaySource + " · " + (root.playing
                    ? root.local("قيد التشغيل", "Playing") : root.local("متوقف مؤقتًا", "Paused"))
                accent: Kirigami.Theme.highlightColor
                rtl: root.rtl
                motion: root.motionEnabled
                playing: root.playing
                source: root.artworkSource
                onArtworkFailed: if (root.artworkSource !== root.artUrl) root.artworkBridgeFailed = true
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                PC3.Button {
                    visible: root.canSeek && root.hasTimeline
                    Layout.fillWidth: true
                    Layout.minimumHeight: 44
                    text: root.local("رجوع ١٠ ث", "−10 s")
                    onClicked: root.seekTo(root.position - 10000000)
                }
                PC3.Button {
                    visible: root.player?.canRaise === true
                    Layout.fillWidth: true
                    Layout.minimumHeight: 44
                    text: root.local("فتح المشغّل", "Open player")
                    onClicked: {
                        if (root.player?.canRaise === true) {
                            root.player.Raise();
                            root.expanded = false;
                        }
                    }
                }
                PC3.Button {
                    visible: root.canSeek && root.hasTimeline
                    Layout.fillWidth: true
                    Layout.minimumHeight: 44
                    text: root.local("تقديم ١٠ ث", "+10 s")
                    onClicked: root.seekTo(root.position + 10000000)
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                visible: root.hasTimeline
                spacing: root.design.space1

                MediaSlider {
                    id: seekSlider
                    Layout.fillWidth: true
                    from: 0
                    to: Math.max(1, root.length)
                    measured: root.position
                    enabled: root.canSeek
                    stepSize: 5000000
                    Accessible.name: root.local("موضع التشغيل", "Playback position")
                    Accessible.onIncreaseAction:
                        root.seekTo(root.position + seekSlider.stepSize)
                    Accessible.onDecreaseAction:
                        root.seekTo(root.position - seekSlider.stepSize)
                    onCommitRequested: amount => root.seekTo(amount)
                }
                RowLayout {
                    Layout.fillWidth: true
                    PC3.Label {
                        text: root.formatTime(seekSlider.value)
                        color: Qt.alpha(Kirigami.Theme.textColor, root.design.mutedOpacity)
                        font.pixelSize: root.design.typeCaption
                        font.features: ({ "tnum": 1 })
                    }
                    Item { Layout.fillWidth: true }
                    PC3.Label {
                        text: root.formatTime(root.length)
                        color: Qt.alpha(Kirigami.Theme.textColor, root.design.mutedOpacity)
                        font.pixelSize: root.design.typeCaption
                        font.features: ({ "tnum": 1 })
                    }
                }
            }

            // The same control language as the capsule, one step up in size,
            // with the primary action finally reading as primary.
            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                spacing: root.design.space4

                MediaControl {
                    slotSize: 40
                    controlEnabled: root.canGoPrevious
                    iconName: root.rtl ? "media-skip-forward-symbolic"
                                       : "media-skip-backward-symbolic"
                    label: root.local("السابق", "Previous")
                    onActivated: root.player.Previous()
                }
                MediaControl {
                    primary: true
                    controlEnabled: root.playing
                        ? root.canPause : (root.canPlay || root.canControl)
                    iconName: root.playing ? "media-playback-pause-symbolic"
                                           : "media-playback-start-symbolic"
                    label: root.playing ? root.local("إيقاف مؤقت", "Pause")
                                        : root.local("تشغيل", "Play")
                    onActivated: root.togglePlaying()
                }
                MediaControl {
                    slotSize: 40
                    controlEnabled: root.canGoNext
                    iconName: root.rtl ? "media-skip-backward-symbolic"
                                       : "media-skip-forward-symbolic"
                    label: root.local("التالي", "Next")
                    onActivated: root.player.Next()
                }
            }

            // Volume is SECONDARY. It used to run the popup's full width with
            // the same weight as the seek bar, so the surface read as two equal
            // timelines; inset and shortened, the seek bar keeps the hierarchy.
            RowLayout {
                Layout.fillWidth: true
                Layout.leftMargin: root.design.space5
                Layout.rightMargin: root.design.space5
                Layout.topMargin: root.design.space1
                visible: root.hasVolume
                spacing: root.design.space2

                MediaControl {
                    slotSize: 40
                    controlEnabled: root.hasVolume
                    iconName: root.volume <= 0.01
                        ? "audio-volume-muted-symbolic"
                        : "audio-volume-high-symbolic"
                    label: root.volume <= 0.01
                        ? root.local("إلغاء الكتم", "Unmute")
                        : root.local("كتم", "Mute")
                    onActivated: root.toggleMuted()
                }
                MediaSlider {
                    id: volumeSlider
                    Layout.fillWidth: true
                    from: 0
                    to: 1
                    measured: root.bounded(root.volume, 0, 1)
                    Accessible.name: root.local("مستوى الصوت", "Volume")
                    // Clamp to the slider's own 0..1 range: root.volume is the
                    // raw player value and setVolume's 1.5 headroom exists for
                    // mute-restore, so unclamped +0.05 steps could push a
                    // player to 150% while this slider reads 100%.
                    Accessible.onIncreaseAction:
                        root.setVolume(root.bounded(root.volume + 0.05, 0, 1))
                    Accessible.onDecreaseAction:
                        root.setVolume(root.bounded(root.volume - 0.05, 0, 1))
                    onCommitRequested: amount => root.setVolume(amount)
                }
                PC3.Label {
                    Layout.preferredWidth: 42
                    horizontalAlignment: Text.AlignRight
                    text: Math.round(root.bounded(volumeSlider.value, 0, 1) * 100)
                          + "%"
                    font.pixelSize: root.design.typeCaption
                    font.features: ({ "tnum": 1 })
                }
            }
        }
    }
}
