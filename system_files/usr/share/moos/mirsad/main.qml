import QtQuick
import QtQuick.Controls as C
import QtQuick.Layouts
import QtQuick.Dialogs
import org.kde.kirigami as Kirigami
import org.moos.ui as MoUI

C.ApplicationWindow {
    id: win
    readonly property real fontScale: Qt.application.font.pointSize > 0 ? Qt.application.font.pointSize / 10 : 1
    function fs(px) { return Math.round(px * fontScale) }
    visible: true
    width: Math.min(1080, Screen.width - 44)
    height: Math.min(782, Screen.height - 70)
    minimumWidth: 480
    minimumHeight: 520
    title: tr2("مِرصاد · مدير المهام", "Mirsad · Task Manager")
    LayoutMirroring.enabled: MoUI.Locale.rtl
    LayoutMirroring.childrenInherit: true
    readonly property color ink: Kirigami.Theme.textColor
    readonly property color muted: Qt.alpha(ink, 0.76)
    readonly property color accent: Kirigami.Theme.highlightColor
    readonly property color positive: Kirigami.Theme.positiveTextColor
    readonly property color warning: Kirigami.Theme.neutralTextColor
    readonly property color danger: Kirigami.Theme.negativeTextColor
    readonly property color base: Kirigami.Theme.backgroundColor
    readonly property color panel: Qt.tint(base, Qt.alpha(ink, 0.038))
    readonly property bool dense: width < fs(460)
    readonly property bool narrow: width < fs(750)
    readonly property bool files: tabs.currentIndex === 2
    readonly property bool compact: height < fs(650)
    property var dataNow: ({})
    property var history: [[], [], [], []]
    property string expandedGroup: ""
    property var selected: null
    property var openKeys: []
    property string path: ""
    property int skipped: 0
    property bool busy: false
    property bool paused: false
    property string sortBy: "cpu"
    property bool descending: true
    property string feedback: ""
    property string pendingKind: ""
    property string pendingPath: ""
    property url destination
    property var pendingRow: null
    color: base

    function tr2(ar, en) { return MoUI.Locale.local(ar, en) }
    function icon(name) { return MoUI.SymbolCatalog.resolve(name) }
    function sizeText(n) {
        if (!(n >= 0)) return "—"
        const units = ["B", "KiB", "MiB", "GiB", "TiB"]
        let i = 0
        while (n >= 1024 && i < 4) { n /= 1024; ++i }
        return n.toFixed(n >= 100 || i === 0 ? 0 : 1) + " " + units[i]
    }
    function percent(n) { return n >= 0 ? n.toFixed(1) + "%" : "—" }
    function rate(n) { return n >= 0 ? sizeText(n) + "/s" : "—" }
    function stateLabel(row) {
        if (row.members) return tr2("عرض العمليات", "Show processes") + " ›"
        if (row.force) return tr2("لم ينتهِ", "Still active")
        if (row.force === false) return tr2("إغلاق…", "Closing…")
        switch (row.state) {
        case "R": return tr2("يعمل", "Running")
        case "D": return tr2("انتظار إدخال وإخراج", "I/O wait")
        case "T": case "t": return tr2("متوقف", "Stopped")
        case "Z": return tr2("بانتظار الأصل", "Zombie")
        case "I": return tr2("خامل", "Idle")
        default: return tr2("ينتظر", "Sleeping")
        }
    }
    function topConsumer(field) {
        const top = dataNow.rows.reduce((best,row) => !best || row[field] > best[field] ? row : best, null)
        if (!top) return ""
        return tr2("أعلى عملية", "Top process") + " · " + top.name + " (" + top.pid + ") · "
             + (field === "cpu" ? percent(top.cpu) : sizeText(top.memory))
    }
    function hint() {
        if (busy) return tr2("جارٍ تنفيذ الطلب…", "Working…")
        if (feedback) return feedback
        if (!dataNow.rows) return tr2("جارٍ قراءة النظام…", "Reading the system…")
        if (files) {
            if (!path) return tr2("أفلت ملفاً محلياً هنا أو اختره لمعرفة من يستخدمه.", "Drop a local file here or choose one to find who is using it.")
            return tr2("مقابض مفتوحة في حسابك", "Open handles in your account") + " · " + openKeys.length
                + (skipped ? tr2("  ·  تعذّر فحص ", "  ·  Not inspected: ") + skipped : "")
                + tr2("  ·  لا يشمل كل الأقفال. حدّث بعد إغلاق الملف.", "  ·  Some locks may not appear. Refresh after closing the file.")
        }
        if (dataNow.memory >= 88)
            return tr2("تبقّى القليل من الذاكرة. ", "Low memory. ") + topConsumer("memory")
        const waiting = dataNow.rows.filter(o => o.state === "D" && o.app)
        if (waiting.length)
            return waiting[0].name + tr2(" ينتظر استجابة الجهاز. تجنّب مقاطعة النقل.", " is waiting on I/O. Avoid interrupting transfers.")
        if (history[0].length >= 3 && history[0].slice(-3).every(n => n >= 85))
            return tr2("ضغط مرتفع في آخر ثلاث قراءات. ", "High CPU for three readings. ") + topConsumer("cpu")
        return tr2("ذاكرة متاحة", "Available memory") + "  \u2066" + sizeText(dataNow.free)
             + "  /  " + sizeText(dataNow.total) + "\u2069"
    }
    function updateView(reset) {
        if (!dataNow.rows) return
        const needle = search.text.trim().toLowerCase()
        let rows = dataNow.rows.filter(o => (tabs.currentIndex === 2 ? openKeys.includes(o.key)
            : tabs.currentIndex === 1 || o.app)
            && (!needle || o.name.toLowerCase().includes(needle) || String(o.pid).includes(needle)))
        // Collapse only matching executable, comm and native app scope.
        // A group is navigation only. It never has a signal target.
        if (tabs.currentIndex === 0 && !needle) {
            const groups = new Map()
            for (const row of rows) {
                if (!groups.has(row.group)) groups.set(row.group, [])
                groups.get(row.group).push(row)
            }
            if (!groups.has(expandedGroup)) expandedGroup = ""
            if (expandedGroup) rows = groups.get(expandedGroup)
            else {
                rows = []
                for (const [id, items] of groups) {
                    if (items.length === 1) rows.push(items[0])
                    else rows.push({ key: "group:" + id, group: id, members: items.length,
                        name: items[0].name, pid: 0, app: true, allowed: false,
                        cpu: items[0].cpu < 0 ? -1 : items.reduce((v,r) => v + r.cpu, 0),
                        memory: items.reduce((v,r) => v + r.memory, 0) })
                }
            }
        }
        rows.sort((a,b) => {
            const d = sortBy === "name" ? a.name.localeCompare(b.name) : a[sortBy] - b[sortBy]
            return (descending ? -d : d) || b.memory - a.memory || a.pid - b.pid
        })
        const y = list.contentY
        const index = selected ? rows.findIndex(o => o.key === selected.key) : -1
        selected = index >= 0 ? rows[index] : null
        list.model = rows
        list.currentIndex = index
        list.contentY = reset ? 0 : Math.max(0, Math.min(y, rows.length * fs(52) - list.height))
    }
    function choose(row) {
        selected = row
        feedback = ""
    }
    function drill(group) {
        expandedGroup = group
        selected = null
        updateView(true)
        list.forceActiveFocus()
    }
    function order(key) {
        descending = sortBy === key ? !descending : key !== "name"
        sortBy = key
        updateView(true)
    }
    function ask(kind) {
        if (busy || confirm.visible) return
        if (kind === "end" && selected?.members) { drill(selected.group); return }
        if (kind === "end" && (!selected || !selected.allowed || selected.force === false)) return
        pendingKind = kind
        pendingRow = selected
        pendingPath = path
        confirm.open()
        cancelButton.forceActiveFocus()
    }
    function scan(url) {
        if (busy || confirm.visible) return
        tabs.currentIndex = 2
        search.clear()
        feedback = ""
        monitor.inspect(url)
    }
    function refresh() {
        if (confirm.visible || busy) return
        if (files && path) monitor.rescan()
        monitor.refresh()
    }
    Connections {
        target: monitor
        function onReady(snapshot) {
            dataNow = snapshot
            history = ["cpu", "memory", "disk", "network"].map((key,i) =>
                snapshot[key] < 0 ? history[i] : history[i].concat([snapshot[key]]).slice(-30))
            updateView(false)
        }
        function onBusy(value) { busy = value }
        function onInspected(name, keys, omitted) {
            path = name
            openKeys = keys
            skipped = omitted
            updateView(true)
        }
        function onNotice(code) {
            const messages = {
                "changed": tr2("تغيّر الهدف أو لم يعد متاحاً. حدّث القائمة.", "Target changed or unavailable. Refresh the list."),
                "unavailable": tr2("تعذّرت قراءة النظام. أعد المحاولة.", "System readings unavailable. Try again."),
                "failed": tr2("تعذّر تنفيذ الطلب. تحقّق من الملف والصلاحيات.", "Could not complete the request. Check the file and permissions."),
                "sent": tr2("أُرسل طلب الإنهاء. جارٍ التحقق…", "Termination requested. Checking…"),
                "ended": tr2("انتهت العملية.", "Process ended."),
                "wait": tr2("انتظر استجابة التطبيق.", "Waiting for the application."),
                "exists": tr2("الاسم موجود في الوجهة. اختر مجلداً آخر.", "Name already exists. Choose another folder."),
                "busy": tr2("الملف قيد الاستخدام. أغلقه ثم أعد الفحص.", "File in use. Close it and scan again."),
                "trashed": tr2("نُقل الملف إلى المهملات.", "Moved to Trash."),
                "moved": tr2("اكتمل نقل الملف.", "File moved.")
            }
            feedback = messages[code] || ""
            messageTimer.restart()
        }
    }
    Timer { id: messageTimer; interval: 6000; onTriggered: win.feedback = "" }
    Timer {
        interval: 2000; repeat: true
        running: win.visible && win.visibility !== Window.Minimized && !win.paused && !confirm.visible
        onTriggered: if (!list.moving && !list.pressActive) monitor.refresh()
    }
    Shortcut { sequence: "Ctrl+F"; onActivated: { search.forceActiveFocus(); search.selectAll() } }
    Shortcut { sequence: "Ctrl+O"; onActivated: fileDialog.open() }
    Shortcut { sequence: "F5"; onActivated: win.refresh() }
    Shortcut { sequence: "Ctrl+1"; onActivated: tabs.currentIndex = 0 }
    Shortcut { sequence: "Ctrl+2"; onActivated: tabs.currentIndex = 1 }
    Shortcut { sequence: "Ctrl+3"; onActivated: tabs.currentIndex = 2 }
    Shortcut { sequence: "Delete"; enabled: list.activeFocus; onActivated: win.ask("end") }
    FileDialog { id: fileDialog; onAccepted: win.scan(selectedFile) }
    FolderDialog {
        id: folderDialog
        onAccepted: { win.destination = selectedFolder; win.ask("move") }
    }
    component Ink: Text {
        color: win.ink
        font.pixelSize: win.fs(MoUI.Tokens.typeBody)
        elide: Text.ElideRight
        textFormat: Text.PlainText
        verticalAlignment: Text.AlignVCenter
    }
    component Action: MoUI.Button {
        compact: true
        surfaceColor: win.panel
    }
    component Heading: C.AbstractButton {
        required property string field
        property bool start: false
        implicitHeight: win.fs(36)
        hoverEnabled: true
        onClicked: win.order(field)
        contentItem: Ink {
            text: parent.text + (win.sortBy === parent.field ? (win.descending ? " ↓" : " ↑") : "")
            font.weight: Font.DemiBold
            font.pixelSize: win.fs(13)
            color: parent.hovered || parent.activeFocus ? win.accent : win.muted
            horizontalAlignment: parent.start ? Text.AlignLeft : Text.AlignHCenter
        }
    }
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: win.narrow ? 12 : 20
        spacing: win.compact ? 7 : 12
        RowLayout {
            spacing: 12
            Kirigami.Icon { source: "moos-mirsad"; implicitWidth: win.fs(44); implicitHeight: win.fs(44) }
            ColumnLayout {
                spacing: 0
                Ink { visible: !win.dense; text: win.tr2("مِرصاد", "Mirsad"); font.pixelSize: win.fs(24); font.weight: Font.Bold }
                Ink { visible: !win.compact && !win.dense; text: win.tr2("مدير المهام", "Task Manager"); font.pixelSize: win.fs(13); color: win.muted }
            }
            Item { Layout.fillWidth: true }
            C.TextField {
                id: search
                objectName: "search"
                Layout.fillWidth: win.narrow
                Layout.minimumWidth: 80
                Layout.preferredWidth: win.fs(win.narrow ? 172 : 300)
                Layout.preferredHeight: win.fs(42)
                color: win.ink
                font.pixelSize: win.fs(14)
                placeholderTextColor: win.muted
                placeholderText: win.tr2("اسم أو رقم العملية", "Process name or PID") + (win.narrow ? "" : "   ·   Ctrl+F")
                Accessible.name: placeholderText
                background: MoUI.Surface { surfaceColor: win.panel; selected: search.activeFocus }
                leftPadding: 14; rightPadding: 14
                onTextChanged: { win.expandedGroup = ""; win.updateView(true) }
                onAccepted: {
                    if (list.count) { list.currentIndex = 0; win.choose(list.model[0]); list.forceActiveFocus() }
                }
            }
            Action {
                iconName: win.icon(win.paused ? "play" : "pause")
                label: win.narrow ? "" : win.paused ? win.tr2("استئناف", "Resume") : win.tr2("تثبيت العرض", "Pause view")
                Accessible.name: win.paused ? win.tr2("استئناف", "Resume") : win.tr2("تثبيت العرض", "Pause view")
                onClicked: { win.paused = !win.paused; if (!win.paused) monitor.refresh() }
            }
            Action {
                iconName: win.icon("refresh")
                Accessible.name: win.tr2("تحديث", "Refresh")
                onClicked: win.refresh()
            }
        }
        RowLayout {
            visible: !win.files && !(win.compact && win.narrow)
            spacing: 10
            Repeater {
                model: 4
                Metric {
                    required property int index
                    Layout.fillWidth: true
                    Layout.preferredWidth: win.fs(1)
                    compact: win.narrow || win.compact
                    surfaceColor: win.panel
                    title: [win.tr2("المعالج", "CPU"), win.tr2("الذاكرة", "Memory"), win.tr2("القرص", "Disk"), win.tr2("الشبكة", "Network")][index]
                    symbol: ["cpu", "memory", "storage", "network"][index]
                    reading: [win.percent(win.dataNow.cpu), win.percent(win.dataNow.memory),
                              win.rate(win.dataNow.disk), win.rate(win.dataNow.network)][index]
                    samples: win.history[index]
                    percent: index < 2
                    tint: [win.accent, win.positive, win.warning, Kirigami.Theme.linkColor][index]
                }
            }
        }
        RowLayout {
            spacing: 8
            MoUI.TabStrip {
                id: tabs
                objectName: "tabs"
                Layout.fillWidth: true
                Layout.maximumWidth: win.fs(550)
                labels: [win.tr2("تطبيقاتي", "My apps"), win.tr2("العمليات", "Processes"), win.tr2("ملف مفتوح", "Open file")]
                onCurrentIndexChanged: {
                    win.expandedGroup = ""
                    win.selected = null
                    win.feedback = ""
                    if (search) search.clear()
                    win.updateView(true)
                }
            }
            Item { Layout.fillWidth: true; visible: !win.narrow }
            Action {
                visible: !win.narrow
                label: win.tr2("مراقب النظام", "System Monitor")
                iconName: win.icon("external")
                onClicked: monitor.details()
            }
        }
        MoUI.GlassSurface {
            visible: win.files
            Layout.fillWidth: true
            implicitHeight: filePane.implicitHeight + 24
            surfaceColor: win.panel
            ColumnLayout {
                id: filePane
                anchors.fill: parent
                anchors.margins: 12
                spacing: 8
                Ink {
                    Layout.fillWidth: true; elide: Text.ElideMiddle
                    text: win.path || win.tr2("اسحب ملفاً إلى مِرصاد", "Drop a file into Mirsad")
                    font.weight: Font.DemiBold
                    font.pixelSize: win.fs(16)
                }
                RowLayout {
                    spacing: 8
                    Action { label: win.tr2("اختر ملفاً", "Choose file"); primary: true; enabled: !win.busy
                        iconName: win.icon("folder"); onClicked: fileDialog.open() }
                    Action { label: win.tr2("نقل إلى…", "Move to…"); enabled: win.path !== "" && !win.busy && !win.openKeys.length
                        onClicked: folderDialog.open() }
                    Action { label: win.tr2("المهملات", "Trash"); destructive: true; enabled: win.path !== "" && !win.busy && !win.openKeys.length
                        iconName: win.icon("trash"); onClicked: win.ask("trash") }
                    Item { Layout.fillWidth: true }
                    Action { visible: !win.narrow; label: win.tr2("إعادة الفحص", "Scan again"); enabled: win.path !== "" && !win.busy
                        onClicked: win.refresh() }
                }
            }
        }
        RowLayout {
            spacing: 8
            Action {
                visible: !!win.expandedGroup
                label: win.tr2("كل التطبيقات", "All apps")
                onClicked: win.drill("")
            }
            Rectangle { width: 8; height: 8; radius: 4; color: win.paused ? win.warning : win.positive }
            Ink {
                Layout.fillWidth: true
                text: win.hint()
                color: win.muted
                font.pixelSize: win.fs(13)
                wrapMode: Text.Wrap
                maximumLineCount: 2
            }
            Ink { text: list.count + win.tr2(" نتيجة", " results"); color: win.muted; font.pixelSize: win.fs(13) }
        }
        MoUI.Surface {
            Layout.fillWidth: true; Layout.fillHeight: true
            surfaceColor: win.panel
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 6
                spacing: 0
                RowLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: 14; Layout.rightMargin: 14; spacing: 8
                    Heading { text: win.tr2("العملية", "Process"); field: "name"; start: true; Layout.fillWidth: true }
                    Heading { visible: !win.dense; text: "PID"; field: "pid"; Layout.preferredWidth: win.fs(68) }
                    Ink { visible: !win.narrow; text: win.tr2("الحالة", "State"); color: win.muted; Layout.preferredWidth: win.fs(152); horizontalAlignment: Text.AlignHCenter }
                    Heading { text: win.tr2("المعالج", "CPU"); field: "cpu"; Layout.preferredWidth: win.dense ? win.width * 0.26 : win.fs(win.narrow ? 80 : 132) }
                    Heading { text: win.tr2("الذاكرة", "Memory"); field: "memory"; Layout.preferredWidth: win.dense ? win.width * 0.30 : win.fs(win.narrow ? 92 : 142) }
                }
                ListView {
                    id: list
                    objectName: "processes"
                    Layout.fillWidth: true; Layout.fillHeight: true
                    clip: true
                    currentIndex: -1
                    property bool pressActive: false
                    boundsBehavior: Flickable.StopAtBounds
                    C.ScrollBar.vertical: C.ScrollBar {}
                    Keys.onDownPressed: if (count) { currentIndex = Math.min(count-1, currentIndex+1); win.choose(model[currentIndex]) }
                    Keys.onUpPressed: if (count) { currentIndex = Math.max(0, currentIndex-1); win.choose(model[currentIndex]) }
                    Keys.onEscapePressed: if (win.expandedGroup) win.drill("")
                    Keys.onReturnPressed: win.ask("end")
                    delegate: C.AbstractButton {
                        id: task
                        required property var modelData
                        required property int index
                        width: list.width; height: win.fs(52)
                        hoverEnabled: true
                        activeFocusOnTab: false
                        Accessible.name: modelData.name + " " + modelData.pid + " " + win.stateLabel(modelData)
                        onPressedChanged: list.pressActive = pressed
                        onClicked: {
                            if (modelData.members) win.drill(modelData.group)
                            else { list.currentIndex = index; win.choose(modelData); list.forceActiveFocus() }
                        }
                        background: Rectangle {
                            radius: 10
                            color: win.selected?.key === task.modelData.key ? Qt.alpha(win.accent, 0.18)
                                : task.hovered ? Qt.alpha(win.ink, 0.08) : "transparent"
                            border.color: win.selected?.key === task.modelData.key ? Qt.alpha(win.accent, 0.54) : "transparent"
                        }
                        contentItem: RowLayout {
                            spacing: 8
                            Item { implicitWidth: win.fs(6) }
                            Rectangle {
                                visible: !win.narrow
                                width: win.fs(34); height: win.fs(34); radius: 11
                                color: Qt.alpha(task.modelData.app ? win.accent : win.ink, 0.13)
                                Kirigami.Icon {
                                    id: appIcon
                                    anchors.fill: parent
                                    anchors.margins: 2
                                    source: typeof iconMap[task.modelData.name] === "string" ? iconMap[task.modelData.name] : ""
                                    readonly property var iconMap: ({"code":"vscode", "firefox":"firefox", "dolphin":"org.kde.dolphin",
                                              "moos-mirsad":"moos-mirsad", "konsole":"utilities-terminal",
                                              "kate":"kate", "chromium":"chromium"})
                                    visible: valid
                                }
                                Ink { visible: !appIcon.valid; anchors.centerIn: parent; text: task.modelData.name.slice(0,2).toUpperCase(); font.pixelSize: win.fs(12); font.weight: Font.Bold }
                            }
                            Ink { Layout.fillWidth: true; horizontalAlignment: Text.AlignLeft; text: task.modelData.name; font.weight: Font.Medium }
                            Ink { visible: !win.dense; Layout.preferredWidth: win.fs(68); color: win.muted; horizontalAlignment: Text.AlignHCenter; text: task.modelData.members ? "×" + task.modelData.members : task.modelData.pid }
                            Ink { visible: !win.narrow; Layout.preferredWidth: win.fs(152); horizontalAlignment: Text.AlignHCenter
                                color: ["D","T","Z"].includes(task.modelData.state) || task.modelData.force ? win.warning : win.muted
                                text: win.stateLabel(task.modelData) }
                            Repeater {
                                model: ["cpu", "memory"]
                                Item {
                                    id: cell
                                    required property string modelData
                                    readonly property bool cpu: modelData === "cpu"
                                    Layout.preferredWidth: win.dense ? win.width * (cpu ? 0.26 : 0.30) : win.fs(cpu ? (win.narrow ? 80 : 132) : (win.narrow ? 92 : 142))
                                    implicitHeight: win.fs(34)
                                    Rectangle {
                                        anchors.centerIn: parent
                                        width: parent.width - 8; height: win.fs(32); radius: 8
                                        color: Qt.alpha(cell.cpu ? win.accent : win.positive, 0.055)
                                        Rectangle {
                                            width: parent.width * Math.min(1, Math.max(0, cell.cpu ? task.modelData.cpu / 100 : task.modelData.memory / win.dataNow.total))
                                            height: parent.height; radius: Math.min(width/2, 8)
                                            color: Qt.alpha(cell.cpu ? win.accent : win.positive, 0.26)
                                        }
                                    }
                                    Ink { anchors.centerIn: parent; width: parent.width - 8; horizontalAlignment: Text.AlignHCenter; font.pixelSize: win.fs(13)
                                        text: cell.cpu ? win.percent(task.modelData.cpu) : win.sizeText(task.modelData.memory) }
                                }
                            }
                            Item { implicitWidth: win.fs(6) }
                        }
                    }
                    Ink {
                        visible: !list.count
                        anchors.centerIn: parent
                        width: parent.width - 32
                        horizontalAlignment: Text.AlignHCenter
                        color: win.muted
                        text: !win.dataNow.rows || win.busy ? win.tr2("جارٍ الفحص…", "Scanning…")
                            : win.files && !search.text ? win.path
                              ? win.tr2("لم نجد مقبضاً مفتوحاً ضمن العمليات المفحوصة", "No open handle in the inspected processes")
                              : win.tr2("ستظهر هنا البرامج التي تستخدم الملف", "Applications using the file will appear here")
                            : win.tr2("لا توجد نتائج مطابقة", "No matches")
                    }
                }
            }
        }
        RowLayout {
            spacing: 8
            Ink {
                Layout.fillWidth: true
                text: win.selected?.members ? win.selected.name + win.tr2(" · مجموع الذاكرة المقيمة، وقد تكون مشتركة", " · Total RSS may include shared memory")
                    : win.selected ? win.selected.name + "  ·  " + win.selected.pid
                    + (!win.selected.allowed ? win.tr2("  ·  للقراءة فقط", "  ·  Read only") : "  ·  " + win.stateLabel(win.selected))
                    : win.tr2("حدّد عملية لمراجعتها", "Select a process to review it")
                color: win.muted
            }
            Action {
                objectName: "endTask"
                enabled: !win.busy && (!!win.selected?.members || (!!win.selected?.allowed && win.selected.force !== false))
                label: win.selected?.members ? win.tr2("عرض العمليات", "Show processes") : win.selected?.force ? win.tr2("فرض الإنهاء", "Force quit") : win.tr2("إنهاء المهمة", "End task")
                iconName: win.icon(win.selected?.members ? "search" : "close")
                destructive: !win.selected?.members
                onClicked: win.ask("end")
            }
        }
    }
    DropArea {
        anchors.fill: parent
        enabled: !win.busy && !confirm.visible
        onDropped: drop => {
            if (drop.hasUrls && drop.urls.length === 1) {
                win.scan(drop.urls[0])
                drop.accept(Qt.CopyAction)
            }
        }
        MoUI.Surface {
            visible: parent.containsDrag
            anchors.fill: parent; anchors.margins: 16
            surfaceColor: Qt.tint(win.base, Qt.alpha(win.accent, 0.16))
            Ink { anchors.centerIn: parent; font.pixelSize: win.fs(20); text: win.tr2("أفلت الملف للفحص", "Drop file to inspect") }
        }
    }
    C.Popup {
        id: confirm
        objectName: "confirm"
        anchors.centerIn: parent
        modal: true; focus: true
        closePolicy: C.Popup.CloseOnEscape
        width: Math.min(win.fs(440), win.width-32); padding: 22
        background: MoUI.GlassSurface { surfaceColor: win.panel }
        contentItem: ColumnLayout {
            spacing: 14
            Ink {
                Layout.fillWidth: true; font.pixelSize: win.fs(20); font.weight: Font.DemiBold
                text: win.pendingKind === "trash" ? win.tr2("نقل إلى المهملات؟", "Move to Trash?")
                    : win.pendingKind === "move" ? win.tr2("نقل الملف؟", "Move file?")
                    : win.pendingRow?.force ? win.tr2("فرض الإنهاء؟", "Force quit?") : win.tr2("إنهاء المهمة؟", "End task?")
            }
            Ink {
                Layout.fillWidth: true
                wrapMode: Text.WrapAnywhere; maximumLineCount: 7
                text: win.pendingKind === "end" && win.pendingRow
                    ? win.pendingRow.name + "  ·  PID " + win.pendingRow.pid + "\n" + win.tr2("قد تفقد العمل غير المحفوظ.", "Unsaved work may be lost.")
                    : win.pendingPath + (win.pendingKind === "move" ? "\n→ " + win.destination : "")
            }
            RowLayout {
                Item { Layout.fillWidth: true }
                Action { id: cancelButton; objectName: "cancel"; label: win.tr2("إلغاء", "Cancel"); onClicked: confirm.close() }
                Action {
                    objectName: "confirmAction"
                    label: win.pendingKind === "move" ? win.tr2("نقل", "Move")
                        : win.pendingKind === "trash" ? win.tr2("نقل للمهملات", "Move to Trash")
                        : win.pendingRow?.force ? win.tr2("فرض الإنهاء", "Force quit") : win.tr2("إنهاء", "End")
                    destructive: win.pendingKind !== "move"
                    onClicked: {
                        confirm.close()
                        if (win.pendingKind === "end")
                            monitor.endTask(win.pendingRow.key, !!win.pendingRow.force)
                        else monitor.relocate(win.pendingPath, win.destination, win.pendingKind === "trash")
                    }
                }
            }
        }
    }
}
