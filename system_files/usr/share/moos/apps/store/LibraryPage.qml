pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.moos.ui as MoUI

// Mo Store — My apps: every app installed on this computer, of every kind (including the ones
// added from a file), with the four kinds as chips. Each row opens its page, and offers Open,
// Update when one is waiting, Permissions… where the Store can change them, and Remove….
//
// Drawn from main.qml's state: `win` is the Store window, which owns the data, the actions
// and the palette. This file only presents them.
Item {
    id: library
    required property var win
    readonly property var design: win.design
    readonly property real padding: library.width > win.fs(1000) ? design.space6 : design.space5
    readonly property bool keptShown: win.retainedData.length > 0 && win.libraryKind === "all"
    readonly property bool nothingShown: win.libraryApps.length === 0

    anchors.fill: parent
    visible: win.page === "library"
    transform: pageEnter.shift
    PageEnter { id: pageEnter; win: library.win; target: library }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: library.padding
        anchors.rightMargin: library.padding
        anchors.topMargin: library.design.space2
        spacing: library.design.space4

        RowLayout {
            Layout.fillWidth: true
            spacing: library.design.space3
            Text {
                horizontalAlignment: Text.AlignLeft
                Layout.fillWidth: true
                text: {
                    var parts = [library.win.rtl ? library.win.appsCountText(library.win.installedApps.length) + " على هذا الجهاز"
                                                 : library.win.appsCountText(library.win.installedApps.length) + " on this computer"]
                    var pending = library.win.updatesState === "known" ? library.win.updateItems().length : 0
                    if (pending > 0) parts.push(library.win.rtl ? library.win.updatesCountText(pending) + " بالانتظار"
                                                                : library.win.updatesCountText(pending) + " waiting")
                    return parts.join("  ·  ")
                }
                color: library.win.txt2
                font.family: library.win.uiFont
                font.pixelSize: library.win.typePx(14)
                elide: Text.ElideRight
            }
            ActionButton {
                objectName: "openTaskManager"
                win: library.win
                pill: true
                label: library.win.local("مدير المهام", "Task manager")
                glyphName: "pulse"
                triggered: function() { library.win.openSystemRoute("task-manager") }
            }
            ActionButton {
                win: library.win
                visible: library.win.updatesState === "known" && library.win.updateItems().length > 0
                pill: true
                primary: true
                label: library.win.local("حدّث الكل", "Update all")
                glyphName: "download"
                enabled: !library.win.jobIsActive()
                triggered: function() { library.win.updateAll() }
            }
        }

        Flickable {
            id: kindFlick
            objectName: "libraryKindFlick"
            Layout.fillWidth: true
            Layout.preferredHeight: libraryKinds.implicitHeight
            contentWidth: libraryKinds.implicitWidth
            contentHeight: height
            clip: true
            interactive: contentWidth > width
            flickableDirection: Flickable.HorizontalFlick
            boundsBehavior: Flickable.StopAtBounds
            function snapToReadingStart() {
                if (library.win.rtl && !moving && !dragging)
                    contentX = Math.max(0, contentWidth - width)
            }
            onContentWidthChanged: snapToReadingStart()
            onWidthChanged: snapToReadingStart()
            Component.onCompleted: snapToReadingStart()
            EdgeFades { anchors.fill: parent; win: library.win; flick: kindFlick }
            RowLayout {
                id: libraryKinds
                height: parent.height
                x: library.win.rtl ? Math.max(0, kindFlick.width - implicitWidth) : 0
                spacing: library.design.space2
                Repeater {
                    model: [{ id: "all", ar: "الكل", en: "All", glyph: "" }].concat(library.win.kindDefs)
                    delegate: KindChip {
                        id: libraryChip
                        objectName: "libraryKind-" + libraryChip.modelData.id
                        required property var modelData
                        win: library.win
                        label: libraryChip.modelData.id === "all" ? library.win.local("الكل", "All")
                                                                  : library.win.localName(libraryChip.modelData)
                        glyph: libraryChip.modelData.glyph
                        count: library.win.libraryCount(libraryChip.modelData.id)
                        checked: library.win.libraryKind === libraryChip.modelData.id
                        visible: libraryChip.modelData.id === "all" || library.win.libraryCount(libraryChip.modelData.id) > 0
                        onActivated: library.win.libraryKind = libraryChip.modelData.id
                    }
                }
            }
        }

        ListView {
            id: libraryList
            objectName: "libraryList"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: library.design.space2
            model: library.visible ? library.win.libraryApps : []
            bottomMargin: library.win.footClearance
            boundsBehavior: Flickable.StopAtBounds
            keyNavigationEnabled: true
            reuseItems: true
            activeFocusOnTab: count > 0
            Accessible.role: Accessible.List
            Accessible.name: library.win.local("تطبيقاتي", "My apps")
            Keys.onReturnPressed: if (currentIndex >= 0) library.win.openDetails(library.win.libraryApps[currentIndex])
            Keys.onPressed: (event) => MoUI.KeyboardViewport.pageScrollKeys(libraryList, event)
            onActiveFocusChanged: if (activeFocus && count > 0 && currentIndex < 0) currentIndex = 0
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
            // Nothing installed, but files kept: the "nothing installed" message leads the list,
            // above the kept files and scrolling with them, never drawn over them.
            header: Item {
                width: libraryList.width
                height: emptyAbove.active ? emptyAbove.implicitHeight + library.design.space5 : 0
                Loader {
                    id: emptyAbove
                    active: library.nothingShown && library.keptShown
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: library.design.space5
                    sourceComponent: emptyState
                }
            }
            // Files an ordinary remove kept (a Windows program keeps its own data by default):
            // what they are, how much room they take, and a deliberate two-tap delete. Nothing
            // here deletes by itself, and a kept program that the catalogue still offers can
            // simply be installed again over its files.
            footer: Item {
                id: kept
                width: libraryList.width
                visible: library.keptShown
                height: visible ? keptColumn.implicitHeight + library.design.space5 : 0
                ColumnLayout {
                    id: keptColumn
                    objectName: "libraryKeptData"
                    x: 0
                    y: library.design.space5
                    width: parent.width
                    spacing: library.design.space2
                    Text {
                        horizontalAlignment: Text.AlignLeft
                        Layout.fillWidth: true
                        text: library.win.local("ملفات محفوظة من برامج أزلتها", "Files kept from programs you removed")
                        color: library.win.txt
                        font.family: library.win.uiFont
                        font.pixelSize: library.win.typePx(15)
                        font.weight: Font.DemiBold
                    }
                    Text {
                        horizontalAlignment: Text.AlignLeft
                        Layout.fillWidth: true
                        text: library.win.local("أبقت الإزالة إعدادات هذه البرامج وملفاتها. احذفها إن لم تعد تحتاجها.",
                                                "Removing these programs kept their settings and files. Delete them if you no longer need them.")
                        color: library.win.txt2
                        wrapMode: Text.Wrap
                        font.family: library.win.uiFont
                        font.pixelSize: library.win.typePx(12)
                    }
                    Repeater {
                        model: kept.visible ? library.win.retainedData : []
                        delegate: Rectangle {
                            id: keptRow
                            required property var modelData
                            readonly property bool armed: library.win.retainedConfirm === keptRow.modelData.id
                            Layout.fillWidth: true
                            Layout.preferredHeight: Math.max(library.win.fs(64), keptWords.implicitHeight + library.design.space3 * 2)
                            radius: library.design.radiusCard
                            // The MoOS corner: the top-trailing corner is square.
                            topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, library.design.radiusSquare) : radius
                            topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, library.design.radiusSquare)
                            color: library.win.cardColor
                            border.width: 1
                            border.color: keptRow.armed ? library.win.warningInk : library.win.cardBorder
                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: library.design.space4
                                anchors.rightMargin: library.design.space4
                                spacing: library.design.space4
                                Glyph {
                                    win: library.win
                                    Layout.preferredWidth: library.win.fs(32)
                                    Layout.preferredHeight: library.win.fs(32)
                                    name: "folder"
                                    tint: library.win.txt2
                                }
                                ColumnLayout {
                                    id: keptWords
                                    Layout.fillWidth: true
                                    spacing: 2
                                    Text {
                                        horizontalAlignment: Text.AlignLeft
                                        Layout.fillWidth: true
                                        text: library.win.rtl ? keptRow.modelData.name_ar : keptRow.modelData.name_en
                                        color: library.win.txt
                                        font.family: library.win.uiFont
                                        font.pixelSize: library.win.typePx(14)
                                        font.weight: Font.DemiBold
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        horizontalAlignment: Text.AlignLeft
                                        Layout.fillWidth: true
                                        text: keptRow.armed
                                              ? library.win.local("انقر «احذف» مرة أخرى لحذف هذه الملفات نهائياً",
                                                                  "Tap Delete again to delete these files for good")
                                              : (keptRow.modelData.bytes > 0
                                                 ? library.win.sizeText(keptRow.modelData.bytes)
                                                 : library.win.local("الحجم غير معروف", "Size unknown"))
                                        color: keptRow.armed ? library.win.warningInk : library.win.txt2
                                        font.family: library.win.uiFont
                                        font.pixelSize: library.win.typePx(12)
                                        elide: Text.ElideRight
                                    }
                                }
                                ActionButton {
                                    objectName: "deleteKept-" + keptRow.modelData.id
                                    win: library.win
                                    pill: true
                                    label: keptRow.armed ? library.win.local("احذف نهائياً", "Delete for good")
                                                         : library.win.local("احذف", "Delete")
                                    glyphName: "trash"
                                    enabled: !library.win.jobIsActive()
                                    triggered: function() { library.win.deleteRetained(keptRow.modelData) }
                                }
                            }
                        }
                    }
                }
            }
            delegate: Rectangle {
                id: entry
                required property var modelData
                required property int index
                readonly property var app: entry.modelData
                readonly property bool runnable: library.win.hasRunnableLifecycle(entry.app)
                readonly property var pending: library.win.updateFor(entry.app)
                // The version an update brings: a catalogue pin names it; a Linux app's newest is
                // the catalogue's own version of it.
                readonly property string updateTarget: !entry.pending ? ""
                    : entry.pending.kind === "pin" ? "" + (entry.pending.version || "")
                    : entry.app.version && entry.app.version !== entry.pending.version ? "" + entry.app.version : ""
                width: libraryList.width
                height: Math.max(library.win.fs(76), entryWords.implicitHeight + library.design.space3 * 2)
                radius: library.design.radiusCard
                // The MoOS corner: the top-trailing corner is square.
                topLeftRadius: LayoutMirroring.enabled ? Math.min(radius, library.design.radiusSquare) : radius
                topRightRadius: LayoutMirroring.enabled ? radius : Math.min(radius, library.design.radiusSquare)
                color: library.win.cardColor
                border.width: 1
                border.color: libraryList.activeFocus && libraryList.currentIndex === entry.index ? library.win.accent
                             : entryHover.hovered ? library.win.tint(library.win.accent, 0.45) : library.win.cardBorder
                HoverHandler { id: entryHover; cursorShape: Qt.PointingHandCursor }
                TapHandler {
                    onTapped: (eventPoint) => {
                        var actionHit = [entryPrimary, entryPermissions, entryRemove].some(
                            action => action.visible && action.contains(action.mapFromItem(entry, eventPoint.position)))
                        if (!actionHit) library.win.openDetails(entry.app)
                    }
                }
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: library.design.space4
                    anchors.rightMargin: library.design.space4
                    spacing: library.design.space4
                    AppIcon { win: library.win; app: entry.app; size: library.win.fs(48); showKind: true }
                    ColumnLayout {
                        id: entryWords
                        Layout.fillWidth: true
                        spacing: 2
                        Text {
                            horizontalAlignment: Text.AlignLeft
                            Layout.fillWidth: true
                            text: library.win.localName(entry.app)
                            color: library.win.txt
                            font.family: library.win.uiFont
                            font.pixelSize: library.win.typePx(15)
                            font.weight: Font.DemiBold
                            elide: Text.ElideRight
                        }
                        Text {
                            horizontalAlignment: Text.AlignLeft
                            Layout.fillWidth: true
                            text: {
                                var parts = [entry.app.kind === "native"
                                    ? entry.app.management === "os"
                                      ? library.win.local("جزء من MoOS · يتحدّث مع النظام", "Part of MoOS · updated with the system")
                                      : library.win.local("مثبّت خارج المتجر · تُدار ملفاته من مصدره", "Installed outside the Store · managed at its source")
                                    : library.win.kindLabel(library.win.appKind(entry.app))]
                                var version = entry.app.installed_version || entry.app.version || ""
                                if (version !== "" && entry.updateTarget !== "" && entry.updateTarget !== version)
                                    parts.push(library.win.ltr(version + "  →  " + entry.updateTarget))
                                else if (version !== "")
                                    parts.push(library.win.ltr(version))
                                else if (entry.pending !== null)
                                    parts.push(library.win.local("تحديث متاح", "Update available"))
                                var fact = library.win.factOf(entry.app)
                                if (fact && fact.installed > 0) parts.push(library.win.sizeText(fact.installed))
                                if (library.win.systemManagedOnly(entry.app)) parts.push(library.win.local("لكل المستخدمين", "For everyone"))
                                return parts.join("  ·  ")
                            }
                            color: library.win.txt2
                            font.family: library.win.uiFont
                            font.pixelSize: library.win.typePx(12)
                            elide: Text.ElideRight
                        }
                        // An installed app its developer has stopped updating: said where the owner
                        // looks after what they have.
                        Text {
                            horizontalAlignment: Text.AlignLeft
                            Layout.fillWidth: true
                            visible: !!entry.app.eol
                            text: library.win.compatReasonText("eol")
                            color: library.win.warningInk
                            font.family: library.win.uiFont
                            font.pixelSize: library.win.typePx(12)
                            elide: Text.ElideRight
                        }
                    }
                    ProgressButton {
                        id: entryPrimary
                        win: library.win
                        app: entry.app
                        tabStop: false
                    }
                    CircleButton {
                        id: entryPermissions
                        win: library.win
                        visible: library.win.canChangePermissions(entry.app)
                        glyph: "lock"
                        accessibleName: library.win.local("أذونات ", "Permissions of ") + library.win.localName(entry.app)
                        onActivated: library.win.openPermissions(entry.app)
                    }
                    CircleButton {
                        id: entryRemove
                        win: library.win
                        visible: library.win.canRemove(entry.app)
                        enabled: !library.win.jobIsActive()
                        glyph: "trash"
                        accessibleName: library.win.local("إزالة ", "Remove ") + library.win.localName(entry.app)
                        onActivated: library.win.openRemove(entry.app)
                    }
                }
            }
        }
    }

    // Nothing installed yet: said, with the way to Discover. Alone it sits in the middle of
    // the page; with kept files it is the list's header instead (above).
    Loader {
        anchors.centerIn: parent
        active: library.nothingShown && !library.keptShown
        sourceComponent: emptyState
    }
    Component {
        id: emptyState
        ColumnLayout {
            objectName: "libraryEmpty"
            spacing: library.design.space2
            Glyph {
                win: library.win
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: library.win.fs(44)
                Layout.preferredHeight: library.win.fs(44)
                name: "boxes"
                tint: library.win.txt2
            }
            Text {
                Layout.alignment: Qt.AlignHCenter
                text: library.win.installedApps.length === 0
                    ? library.win.local("لا تطبيقات مثبّتة بعد", "No apps installed yet")
                    : library.win.local("لا تطبيقات من هذا النوع", "No apps of this kind")
                color: library.win.txt
                font.family: library.win.uiFont
                font.pixelSize: library.win.typePx(20)
                font.weight: Font.Bold
            }
            Text {
                Layout.alignment: Qt.AlignHCenter
                text: library.win.local("ما تثبّته من المتجر أو تضيفه من ملف يظهر هنا.",
                                        "What you install from the Store, or add from a file, appears here.")
                color: library.win.txt2
                font.family: library.win.uiFont
                font.pixelSize: library.win.typePx(13)
            }
            ActionButton {
                win: library.win
                Layout.alignment: Qt.AlignHCenter
                Layout.topMargin: library.design.space2
                pill: true
                primary: true
                label: library.win.local("اكتشف التطبيقات", "Discover apps")
                glyphName: "compass"
                triggered: function() { library.win.navigate("discover") }
            }
        }
    }
}
