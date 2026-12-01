// SPDX-FileCopyrightText: 2026 Moalfarras — MoOS
// SPDX-License-Identifier: GPL-2.0-or-later

// The MoOS Touch Bar: one capsule of Liquid Glass that changes with what the person is
// doing and where.
//
//   ( 😊  ⌁ Terminal │ Tab  Esc  ↑  ↓  |  ~  …            ⎘  📋  ⚙  ⌄ )
//
// Where it lives
// • Over the on-screen keys (tablet): a floating capsule above the key rows.
// • On the desktop, typing on a real keyboard: the capsule alone, centred just above the
//   dock (KWin centres the input panel's interactive region inside the work area, so the
//   style only sizes it; moos-keyboard-policy lets it float over windows instead of
//   shrinking them). The keys never appear there unless asked for (⌨).
//
// What it shows, first match wins
// 1. A word being written: completions from the words this person has written (Plasma
//    switches Qt Virtual Keyboard's own prediction off; an input method with candidates,
//    such as Pinyin, shows its own list here instead) and emoji whose Arabic, English or
//    German keywords fit. A suggestion replaces the word and adds a space; holding one
//    forgets it.
// 2. Helpers for the field and the program (TouchBarLogic.contextFor): an e-mail or web
//    address, a phone or number field, a terminal, code, a document. A helper commits
//    text — paired marks put the cursor between them — or sends one plain key.
// 3. Otherwise an emoji scrubber: emoji for the word just written, else recent ones.
//    Under a pointer the emoji magnify.
// The program is named on a small badge when it changes (chat and browsers get the
// scrubber with their badge). ⎘ copies a selection and 📋 pastes through Plasma's own
// clipboard service; ◀ ▶ (held, they repeat) move the cursor on a tablet; ⚙ opens the
// bar's own settings in the keys' place; ⌄ or a swipe down hides the desktop bar for
// this field. After a few idle seconds the desktop bar shrinks to a small pill, which a
// tap — or typing — opens again.
//
// Never: in a password or other sensitive field it suggests, offers, copies and records
// nothing; on the login screen (the plasmalogin account) it offers only the cursor keys.
// It only drives the input method's public API: InputContext.commit() — text, or a word
// with a replacement range — the candidate list's selectItem(), and the engine's
// virtualKeyClick() for plain keys. plasma-keyboard 6.8.3 sends keys without modifiers,
// so no shortcut is offered at all. The keyboard style places it (style.qml, "MoOS:").
import QtQuick
import QtQuick.Layouts
import QtCore
import org.kde.kirigami as Kirigami

import "TouchBarLogic.js" as Logic

Item {
    id: root

    // Supplied by the keyboard style.
    property QtObject inputContext: null
    property QtObject theme: null
    property real barHeight: 48
    property real bandHeight: barHeight + 8
    property real sideInset: 0
    property bool rightToLeft: false
    property string emojiFamily: "Noto Color Emoji"
    property bool desktopBar: false
    property bool keysShown: false
    // The desktop capsule: the bar alone, floating above the dock, with room around it
    // for its shadow inside the panel's interactive region.
    property bool capsule: false
    property real capsuleLift: 0
    property real capsuleSide: 0
    readonly property bool toolsOpen: sheetOpen || settingsOpen
    signal toggleKeys()
    signal resetKeys()
    signal feedback()
    signal hideRequested()

    property bool systemTools: false
    readonly property bool showSystemTools: systemTools && !toolsOpen && !sensitive && !restricted
    property bool sheetOpen: false
    property bool settingsOpen: false
    property int activeCandidate: -1
    readonly property var recent: Logic.parseRecent(store.recentEmoji)
    // The person's own words (word → times written); revision re-runs the bindings.
    property var vocabulary: ({})
    property int vocabularyRevision: 0

    // Where the person is typing: the focused program and the clipboard service.
    property string activeApp: PanelState.activeApp
    property QtObject clipboard: KlipperClipboard {}
    property bool shrinkWhenIdle: PanelState.shrinkWhenIdle
    property int idleInterval: 6000
    property bool collapsed: false
    // The style shrinks the interactive region to the pill only once the glass has, and
    // grows it before the glass opens again.
    property bool regionCompact: false

    readonly property QtObject engine: inputContext ? inputContext.inputEngine : null
    readonly property QtObject candidates: engine ? engine.wordCandidateListModel : null
    readonly property int hints: inputContext ? inputContext.inputMethodHints : 0
    readonly property bool sensitive: (hints & (Qt.ImhHiddenText | Qt.ImhSensitiveData)) !== 0
    readonly property bool greeter: Logic.isGreeterHome(StandardPaths.writableLocation(StandardPaths.HomeLocation))
    // The login screen and a locked screen: nothing of the person's is offered or learned.
    property bool locked: PanelState.locked
    readonly property bool restricted: greeter || locked
    readonly property bool emojiAllowed: !restricted && !sensitive && (hints & (Qt.ImhDigitsOnly | Qt.ImhFormattedNumbersOnly
                                          | Qt.ImhDialableCharactersOnly | Qt.ImhEmailCharactersOnly
                                          | Qt.ImhUrlCharactersOnly)) === 0
    readonly property bool candidateMode: !sensitive && candidates !== null && candidates.count > 0
    readonly property string word: inputContext && !sensitive
        ? Logic.currentWord(inputContext.preeditText, inputContext.surroundingText, inputContext.cursorPosition) : ""
    readonly property string partial: inputContext && emojiAllowed && inputContext.preeditText.length === 0
        ? Logic.partialWord(inputContext.surroundingText, inputContext.cursorPosition) : ""
    readonly property var suggestions: vocabularyRevision >= 0 && !candidateMode && partial.length > 0
        ? Logic.suggestWords(vocabulary, partial, 3) : []
    readonly property bool composing: candidateMode || suggestions.length > 0
    readonly property var wordEmoji: emojiAllowed && word.length > 1 ? Logic.emojiFor(word, composing ? 4 : 10) : []
    readonly property string language: Qt.locale().name.indexOf("ar") === 0 ? "ar" : "en"
    readonly property var context: restricted || sensitive ? Logic.contextFor(0, "", language)
                                                       : Logic.contextFor(hints, activeApp, language)
    readonly property bool contextMode: !composing && context.actions.length > 0
    readonly property string selection: inputContext && !sensitive && !restricted && inputContext.selectedText
        ? String(inputContext.selectedText) : ""
    // A narrow bar keeps its controls where they are: the clipboard waits for room.
    readonly property bool clipboardTools: !sensitive && !restricted && clipboard !== null && clipboard.available === true
                                           && (capsule || width >= 13 * barHeight)
    readonly property bool motion: Kirigami.Units.longDuration > 0
    // A hidden panel neither idles nor folds: it opens again as the whole bar.
    readonly property bool shown: !root.Window.window || root.Window.window.visible

    function commitEmoji(emoji) {
        if (!inputContext || !emojiAllowed)
            return
        root.feedback()
        // The word before it is finished: learn it, as a typed space would.
        learnWord(Logic.partialWord(inputContext.surroundingText, inputContext.cursorPosition))
        // One commit of the whole sequence. A key event carrying this text would reach
        // plasma-keyboard 6.8.3's InputListenerItem, which commits a key's text once per
        // keysym: "❤️" (U+2764 U+FE0F) arrived twice, a family emoji five times.
        if (inputContext.preeditText.length > 0)
            inputContext.commit()
        inputContext.commit(emoji)
        store.recentEmoji = JSON.stringify(Logic.pushRecent(root.recent, emoji))
    }
    function sendKey(key, quiet) {
        if (!engine)
            return
        if (!quiet)
            root.feedback()
        engine.virtualKeyClick(key, "", Qt.NoModifier)
    }
    // A helper: text (a pair puts the cursor between its marks) or one plain key.
    function runAction(action) {
        if (!inputContext || sensitive || restricted || !action)
            return
        poke()
        if (action.key !== undefined) {
            sendKey(action.key)
            return
        }
        root.feedback()
        if (inputContext.preeditText.length > 0)
            inputContext.commit()
        // Back between a pair's marks: one key per closing mark, against the paragraph's
        // own direction (Qt moves logically: Left goes back in a left-to-right paragraph,
        // Right in a right-to-left one), whatever language the keyboard speaks; an empty
        // paragraph follows the pair (code is left to right, Arabic « » right to left).
        const back = Logic.paragraphIsRtl(inputContext.surroundingText, inputContext.cursorPosition, !!action.rtl)
            ? Qt.Key_Right : Qt.Key_Left
        inputContext.commit(action.text)
        for (let i = 0; i < (action.back || 0); ++i)
            sendKey(back, true)
    }
    function paste() {
        if (!clipboardTools || !inputContext)
            return
        root.feedback()
        const context = inputContext
        clipboard.read(text => {
            // The field may have changed while the clipboard answered.
            if (text.length > 0 && text.length <= 100000 && root.inputContext === context && root.clipboardTools)
                context.commit(text)
        })
    }
    function copySelection() {
        if (!clipboardTools || selection.length === 0)
            return
        root.feedback()
        clipboard.write(selection)
    }
    function hide() {
        root.feedback()
        root.sheetOpen = false
        root.settingsOpen = false
        root.hideRequested()
    }
    function expand() {
        // The idle timer's own binding decides whether it runs again (never under a pointer).
        collapsed = false
    }
    // Any sign of the person (typing, a touch, a pointer) keeps the desktop bar open.
    function poke() {
        if (collapsed && capsule)
            expand()
        else if (idle.running)
            idle.restart()
    }
    function chooseCandidate(index) {
        if (candidateMode) {
            if (index < 0 || index >= candidates.count)
                return
            root.feedback()
            candidates.selectItem(index)
            return
        }
        const chosen = suggestions[index]
        const typed = partial
        if (!chosen || typed.length === 0 || !inputContext)
            return
        root.feedback()
        // Replace the letters before the cursor with the whole word and a space.
        inputContext.commit(chosen + " ", -typed.length, typed.length)
        learnWord(chosen)
    }
    function learnWord(word) {
        if (!emojiAllowed || !store.learnWords || !Logic.learn(vocabulary, word))
            return
        vocabularyRevision += 1
        saveWords.restart()
    }
    function forgetCandidate(index) {
        if (candidateMode || !suggestions[index])
            return
        root.feedback()
        Logic.forget(vocabulary, suggestions[index])
        vocabularyRevision += 1
        saveWords.restart()
    }
    function setLearning(on) {
        root.feedback()
        store.learnWords = on
    }
    function forgetAllWords() {
        root.feedback()
        vocabulary = ({})
        vocabularyRevision += 1
        saveWords.stop()
        store.learnedWords = "{}"
    }
    function clearRecentEmoji() {
        root.feedback()
        store.recentEmoji = "[]"
    }
    function openSettings() {
        if (restricted || sensitive)
            return
        root.feedback()
        root.sheetOpen = false
        root.settingsOpen = false
        const panel = root.Window.window
        if (panel && typeof panel.showSettings === "function")
            panel.showSettings()
    }
    function appear() {
        collapsed = false
        if (!capsule)
            return
        entrance.stop()
        if (!motion) {
            bar.rise = 0
            bar.opacity = 1
            return
        }
        bar.rise = Math.round(barHeight * 0.7)
        bar.opacity = 0
        entrance.start()
    }

    onSheetOpenChanged: if (sheetOpen) { settingsOpen = false; sheet.recent = root.recent; sheet.reset() }
    onSettingsOpenChanged: if (settingsOpen) sheetOpen = false
    Component.onCompleted: { vocabulary = Logic.parseWords(store.learnedWords); appear() }
    onEmojiAllowedChanged: if (!emojiAllowed) sheetOpen = false
    onHintsChanged: { sheetOpen = false; settingsOpen = false; systemTools = false; poke() }
    onDesktopBarChanged: { sheetOpen = false; settingsOpen = false; resetKeys() }
    onCapsuleChanged: { collapsed = false; appear() }
    onCollapsedChanged: {
        if (collapsed) {
            compact.restart()
        } else {
            compact.stop()
            regionCompact = false
        }
    }
    readonly property string contextKind: context.kind
    onContextKindChanged: badge.announce()

    Connections {
        target: root.candidates
        function onActiveItemChanged(index) { root.activeCandidate = index }
        function onCountChanged() { if (root.candidates.count === 0) root.activeCandidate = -1 }
    }
    // A word is finished when the person types a space, Return, punctuation or an emoji —
    // on these keys (the engine says so), or on a real keyboard (the field's text grows by
    // that one character; nothing else teaches the bar).
    property bool keyEndedWord: false
    Connections {
        target: root.engine
        function onVirtualKeyClicked(key, text, modifiers, isAutoRepeat) {
            if (!isAutoRepeat && root.emojiAllowed && root.inputContext
                    && Logic.endsWord(key, text, Qt.Key_Space, Qt.Key_Return)) {
                root.keyEndedWord = true
                keyEnded.restart()
                root.learnWord(Logic.partialWord(root.inputContext.surroundingText, root.inputContext.cursorPosition))
            }
        }
    }
    // The text and the cursor arrive as separate signals in either order: compare once
    // both have settled.
    property string lastText: ""
    function textSettled() {
        if (!inputContext)
            return
        const before = lastText
        const after = inputContext.surroundingText
        if (after === before)
            return
        lastText = after
        if (keyEndedWord) {
            keyEndedWord = false
        } else if (emojiAllowed) {
            const finished = Logic.finishedWord(before, after, inputContext.cursorPosition)
            if (finished.length > 0)
                learnWord(finished)
        }
    }
    Connections {
        target: root.inputContext
        function onSurroundingTextChanged() { Qt.callLater(root.textSettled); root.poke() }
        function onPreeditTextChanged() { root.poke() }
    }
    Timer { id: keyEnded; interval: 800; onTriggered: root.keyEndedWord = false }
    Connections {
        target: root.Window.window
        function onVisibleChanged() {
            if (!root.Window.window.visible) {
                root.sheetOpen = false
                root.settingsOpen = false
                root.systemTools = false
                root.collapsed = false
                root.resetKeys()
            } else {
                root.appear()
            }
        }
    }

    // Recent emoji and the person's own words stay in their own config
    // (~/.config/moos-keyboardrc): never from a password, sensitive, e-mail or web field.
    Settings {
        id: store
        location: StandardPaths.writableLocation(StandardPaths.GenericConfigLocation) + "/moos-keyboardrc"
        category: "TouchBar"
        property string recentEmoji: "[]"
        property string learnedWords: "{}"
        property bool learnWords: true
    }
    Timer {
        id: saveWords
        interval: 1500
        onTriggered: store.learnedWords = JSON.stringify(root.vocabulary)
    }
    // The desktop bar rests as a pill after a few idle seconds (never while touched,
    // pointed at, or showing a sheet).
    Timer {
        id: idle
        interval: root.idleInterval
        running: root.capsule && root.shown && root.shrinkWhenIdle && !root.collapsed && !root.toolsOpen
                 && !barHover.hovered && !barPoint.active
        onTriggered: root.collapsed = true
    }
    Timer {
        id: compact
        interval: root.motion ? Kirigami.Units.longDuration * 2 : 0
        onTriggered: root.regionCompact = root.collapsed
    }

    Item {
        id: bar
        objectName: "moosTouchBarCapsule"
        // The entrance lift and the swipe that hides it move the glass, never the layout.
        property real rise: 0
        x: root.capsule ? root.capsuleSide : root.sideInset + Math.round(root.barHeight * 0.08)
        y: root.capsule ? root.capsuleLift : Math.round((root.bandHeight - root.barHeight) / 2)
        width: root.capsule ? Math.max(0, root.width - root.capsuleSide * 2)
                            : Math.max(0, root.width - (root.sideInset + Math.round(root.barHeight * 0.08)) * 2)
        height: root.barHeight
        LayoutMirroring.enabled: root.rightToLeft
        LayoutMirroring.childrenInherit: true
        transform: Translate { y: bar.rise + Math.max(0, swipe.active ? swipe.translation.y * 0.6 : 0) }

        ParallelAnimation {
            id: entrance
            SpringAnimation { target: bar; property: "rise"; to: 0; spring: 3.2; damping: 0.26; epsilon: 0.25 }
            NumberAnimation { target: bar; property: "opacity"; to: 1; duration: Kirigami.Units.longDuration; easing.type: Easing.OutCubic }
        }

        readonly property real pillWidth: Math.round(root.barHeight * 2.4)

        LiquidGlass {
            id: glass
            objectName: "moosTouchBarGlass"
            anchors.verticalCenter: parent.verticalCenter
            x: Math.round((bar.width - width) / 2)
            // Only folding into the pill and opening again move the glass; a new region or
            // window width applies at once (a spring on the width itself opened every new
            // bar from nothing).
            property real fold: root.collapsed ? 1 : 0
            Behavior on fold {
                enabled: root.motion
                SpringAnimation { spring: 3.4; damping: 0.3; epsilon: 0.005 }
            }
            width: Math.max(Math.min(bar.pillWidth, bar.width) * 0.85,
                            Math.min(bar.width, Math.round(bar.width + (Math.min(bar.pillWidth, bar.width) - bar.width) * fold)))
            height: parent.height
            radius: height / 2
            // Over the keys the capsule is a raised strip of the key glass; alone on the
            // desktop it is the person's own panel glass, never thinner than 86 %.
            tint: !root.theme ? Kirigami.Theme.backgroundColor
                : root.capsule ? Qt.alpha(root.theme.glassSheetColor !== undefined ? root.theme.glassSheetColor
                                                                                    : root.theme.keyboardBackgroundColor,
                                          Math.max(0.86, PanelState.surfaceOpacity / 100))
                : Qt.alpha(root.theme.highlightedKeyBackgroundColor, 0.9)
            ink: root.theme ? root.theme.glassInk : Kirigami.Theme.textColor
            dark: root.theme ? root.theme.darkGround : true
            shadow: root.capsule
            shadowSize: root.capsule ? Math.round(root.capsuleLift * 0.6) : 0
            energy: barPoint.active ? 1 : (barHover.hovered ? 0.45 : 0)
            Behavior on energy { NumberAnimation { duration: Kirigami.Units.longDuration; easing.type: Easing.OutCubic } }
        }

        HoverHandler { id: barHover; onHoveredChanged: if (hovered) root.poke() }
        PointHandler { id: barPoint; onActiveChanged: if (active) root.poke() }
        DragHandler {
            id: swipe
            target: null
            enabled: root.capsule && !root.collapsed
            xAxis.enabled: false
            yAxis.enabled: true
            onActiveChanged: if (!active && translation.y > root.barHeight * 0.45) root.hide()
        }

        // The liquid lens: a drop of accent light that follows the finger or pointer
        // across the glass, stretching behind it while it moves.
        Item {
            id: lens
            anchors.fill: glass
            visible: !root.collapsed && (barHover.hovered || barPoint.active) && root.motion
            readonly property real target: barPoint.active ? barPoint.point.position.x - glass.x
                                                            : barHover.point.position.x - glass.x
            property real head: target
            property real tail: target
            Behavior on head { SpringAnimation { spring: 6; damping: 0.38; epsilon: 0.5 } }
            Behavior on tail { SpringAnimation { spring: 2.4; damping: 0.3; epsilon: 0.5 } }
            readonly property real size: root.barHeight * 0.9
            Rectangle {
                y: Math.round((lens.height - height) / 2)
                x: Math.max(0, Math.min(lens.width - width, Math.min(lens.head, lens.tail) - lens.size / 2))
                width: Math.min(lens.width, Math.abs(lens.head - lens.tail) + lens.size)
                height: Math.round(lens.height * 0.82)
                radius: height / 2
                opacity: barPoint.active ? 0.55 : 0.3
                gradient: Gradient {
                    orientation: Gradient.Vertical
                    GradientStop { position: 0.0; color: Qt.alpha(Kirigami.Theme.highlightColor, 0.18) }
                    GradientStop { position: 1.0; color: Qt.alpha(Kirigami.Theme.highlightColor, 0.55) }
                }
                Behavior on opacity { NumberAnimation { duration: Kirigami.Units.shortDuration } }
            }
        }

        // The resting pill: the program's sign (or the keyboard's) and three quiet dots.
        Row {
            id: pill
            objectName: "moosTouchBarPill"
            anchors.centerIn: glass
            spacing: Math.round(root.barHeight * 0.12)
            opacity: root.collapsed ? 1 : 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: Kirigami.Units.longDuration } }
            Kirigami.Icon {
                anchors.verticalCenter: parent.verticalCenter
                width: Math.round(root.barHeight * 0.42)
                height: width
                source: root.context.icon.length > 0 ? root.context.icon : "input-keyboard-virtual"
                isMask: true
                color: root.theme ? root.theme.glassInk : Kirigami.Theme.textColor
            }
            Repeater {
                model: 3
                Rectangle {
                    required property int index
                    anchors.verticalCenter: parent.verticalCenter
                    width: Math.max(4, Math.round(root.barHeight * 0.09))
                    height: width
                    radius: width / 2
                    color: Kirigami.Theme.highlightColor
                    opacity: 0.45 + 0.2 * index
                }
            }
        }
        TapHandler {
            enabled: root.collapsed
            onTapped: { root.feedback(); root.expand() }
        }

        RowLayout {
            id: content
            anchors.fill: glass
            anchors.leftMargin: Math.round(root.barHeight * 0.14)
            anchors.rightMargin: Math.round(root.barHeight * 0.14)
            anchors.topMargin: Math.round(root.barHeight * 0.06)
            anchors.bottomMargin: Math.round(root.barHeight * 0.06)
            spacing: Math.round(root.barHeight * 0.08)
            opacity: root.collapsed ? 0 : 1
            enabled: !root.collapsed
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: Kirigami.Units.shortDuration } }

            TouchBarButton {
                id: emojiSwitch
                objectName: "moosTouchBarEmojiSwitch"
                Layout.preferredWidth: Math.round(root.barHeight * 1.2)
                Layout.fillHeight: true
                theme: root.theme
                rightToLeft: root.rightToLeft
                round: true
                filled: false
                enabled: root.emojiAllowed
                selected: root.sheetOpen
                glyph: "😊"
                glyphFamily: root.emojiFamily
                glyphSize: Math.round(height * 0.52)
                iconName: root.sheetOpen ? "input-keyboard-virtual-symbolic" : ""
                accessibleName: root.sheetOpen ? (root.language === "ar" ? "لوحة المفاتيح" : "Keyboard")
                                               : (root.language === "ar" ? "الرموز التعبيرية" : "Emoji")
                onActivated: { root.feedback(); root.sheetOpen = !root.sheetOpen }
            }

            // The program or field the bar recognised: an icon, and for a moment its name.
            Item {
                id: badge
                objectName: "moosTouchBarContext"
                visible: root.context.kind.length > 0 && !root.toolsOpen && !root.showSystemTools
                Layout.fillHeight: true
                Layout.preferredWidth: visible ? badgeRow.implicitWidth + Math.round(root.barHeight * 0.3) : 0
                property bool named: false
                function announce() {
                    if (root.context.kind.length === 0)
                        return
                    named = true
                    unname.restart()
                }
                Timer { id: unname; interval: 2600; onTriggered: badge.named = false }
                Behavior on Layout.preferredWidth {
                    enabled: root.motion
                    NumberAnimation { duration: Kirigami.Units.longDuration; easing.type: Easing.OutCubic }
                }
                Rectangle {
                    anchors.fill: parent
                    anchors.topMargin: Math.round(root.barHeight * 0.14)
                    anchors.bottomMargin: Math.round(root.barHeight * 0.14)
                    radius: height / 2
                    color: Qt.alpha(Kirigami.Theme.highlightColor, 0.16)
                    border.width: 1
                    border.color: Qt.alpha(Kirigami.Theme.highlightColor, 0.35)
                }
                Row {
                    id: badgeRow
                    anchors.centerIn: parent
                    spacing: Math.round(root.barHeight * 0.1)
                    Kirigami.Icon {
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.round(root.barHeight * 0.38)
                        height: width
                        source: root.context.icon
                        isMask: true
                        color: root.theme ? root.theme.glassInk : Kirigami.Theme.textColor
                    }
                    Text {
                        id: badgeName
                        objectName: "moosTouchBarContextName"
                        anchors.verticalCenter: parent.verticalCenter
                        width: badge.named ? implicitWidth : 0
                        clip: true
                        Behavior on width {
                            enabled: root.motion
                            NumberAnimation { duration: Kirigami.Units.longDuration; easing.type: Easing.OutCubic }
                        }
                        text: root.context.label
                        color: root.theme ? root.theme.glassInk : Kirigami.Theme.textColor
                        font.family: root.theme ? root.theme.fontFamily : ""
                        font.pixelSize: Math.round(root.barHeight * 0.3)
                        font.weight: Font.DemiBold
                    }
                }
            }

            Item {
                id: middle
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true

                // Writing a word: the input method's suggestions, then emoji for it.
                RowLayout {
                    anchors.fill: parent
                    spacing: 0
                    enabled: root.composing && !root.toolsOpen && !root.showSystemTools
                    opacity: enabled ? 1 : 0
                    visible: opacity > 0
                    Behavior on opacity { NumberAnimation { duration: Kirigami.Units.shortDuration } }

                    ListView {
                        id: words
                        objectName: "moosTouchBarWords"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        orientation: ListView.Horizontal
                        boundsBehavior: Flickable.StopAtBounds
                        interactive: contentWidth > width
                        spacing: Math.round(root.barHeight * 0.06)
                        model: root.candidateMode ? root.candidates : root.suggestions
                        add: Transition {
                            enabled: root.motion
                            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Kirigami.Units.longDuration }
                            NumberAnimation { property: "scale"; from: 0.86; to: 1; duration: Kirigami.Units.longDuration; easing.type: Easing.OutBack }
                        }
                        delegate: Item {
                            id: chip
                            required property int index
                            required property var model
                            readonly property string display: root.candidateMode ? String(model.display)
                                                                                  : String(model.modelData)
                            // Pinyin and the like mark the candidate Space commits; for the
                            // person's own words the first, most written one leads.
                            readonly property bool active: root.candidateMode ? index === root.activeCandidate
                                                                              : index === 0
                            readonly property bool quoted: root.candidateMode && index === 0 && root.activeCandidate > 0
                            height: ListView.view.height
                            width: Math.max(Math.round(root.barHeight * 1.8),
                                            Math.min(label.implicitWidth + Math.round(root.barHeight * 0.9),
                                                     Math.round(words.width * 0.6)))

                            TouchBarButton {
                                anchors.fill: parent
                                theme: root.theme
                                rightToLeft: root.rightToLeft
                                round: true
                                filled: false
                                selected: chip.active
                                accessibleName: chip.display
                                onActivated: root.chooseCandidate(chip.index)
                                onHeld: root.forgetCandidate(chip.index)
                            }
                            Text {
                                id: label
                                anchors.centerIn: parent
                                width: Math.min(implicitWidth, parent.width - Math.round(root.barHeight * 0.5))
                                elide: Text.ElideRight
                                text: chip.quoted ? "«" + chip.display + "»" : chip.display
                                color: chip.active ? Kirigami.Theme.highlightedTextColor
                                                   : (root.theme ? root.theme.glassInk : Kirigami.Theme.textColor)
                                font.family: root.theme ? root.theme.fontFamily : ""
                                font.weight: chip.active ? Font.DemiBold : Font.Normal
                                font.pixelSize: Math.round(root.barHeight * 0.38)
                            }
                        }
                    }
                    Rectangle {
                        visible: emojiForWord.count > 0
                        Layout.preferredWidth: 1
                        Layout.preferredHeight: Math.round(root.barHeight * 0.5)
                        Layout.leftMargin: Math.round(root.barHeight * 0.12)
                        Layout.rightMargin: Math.round(root.barHeight * 0.12)
                        color: root.theme ? root.theme.selectionListSeparatorColor : Kirigami.Theme.disabledTextColor
                    }
                    Row {
                        Layout.fillHeight: true
                        Repeater {
                            id: emojiForWord
                            model: root.composing ? root.wordEmoji : []
                            EmojiCell {
                                required property string modelData
                                width: Math.round(root.barHeight * 1.05)
                                height: root.barHeight - Math.round(root.barHeight * 0.12)
                                theme: root.theme
                                family: root.emojiFamily
                                emoji: modelData
                                accessibleName: Logic.nameOf(modelData, root.language)
                                onPicked: (emoji) => root.commitEmoji(emoji)
                            }
                        }
                    }
                }

                // Helpers for this field and program: marks, addresses and plain keys.
                ListView {
                    id: helpers
                    objectName: "moosTouchBarHelpers"
                    anchors.fill: parent
                    orientation: ListView.Horizontal
                    boundsBehavior: Flickable.StopAtBounds
                    interactive: contentWidth > width
                    spacing: Math.round(root.barHeight * 0.06)
                    enabled: root.contextMode && !root.toolsOpen && !root.showSystemTools
                    opacity: enabled ? 1 : 0
                    visible: opacity > 0
                    Behavior on opacity { NumberAnimation { duration: Kirigami.Units.shortDuration } }
                    model: root.context.actions
                    add: Transition {
                        enabled: root.motion
                        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Kirigami.Units.longDuration }
                    }
                    delegate: TouchBarButton {
                        required property var modelData
                        required property int index
                        objectName: "moosTouchBarAction-" + modelData.id
                        height: ListView.view.height
                        width: Math.max(Math.round(root.barHeight * 1.05),
                                        actionLabel.implicitWidth + Math.round(root.barHeight * 0.7))
                        theme: root.theme
                        rightToLeft: root.rightToLeft
                        round: true
                        filled: true
                        accessibleName: modelData.label
                        // A helper that runs keys repeats while held (↑ ↓ through history).
                        repeats: modelData.key !== undefined && modelData.id !== "tab" && modelData.id !== "esc"
                        onActivated: root.runAction(modelData)
                        Text {
                            id: actionLabel
                            anchors.centerIn: parent
                            text: parent.modelData.label
                            color: root.theme ? root.theme.glassInk : Kirigami.Theme.textColor
                            font.family: root.theme ? root.theme.fontFamily : ""
                            font.pixelSize: Math.round(root.barHeight * (parent.modelData.label.length > 4 ? 0.3 : 0.38))
                            font.weight: Font.Medium
                        }
                    }
                }

                Loader {
                    anchors.fill: parent
                    active: root.showSystemTools
                    enabled: active
                    sourceComponent: SystemStrip {
                        rtl: root.rightToLeft
                        language: root.language
                        compact: true
                        inInputPanel: true
                        opacity: 0
                        Component.onCompleted: appear.start()
                        NumberAnimation on opacity {
                            id: appear
                            running: false
                            from: 0; to: 1
                            duration: Kirigami.Units.shortDuration
                            easing.type: Easing.OutCubic
                        }
                    }
                }

                // Between words: an emoji scrubber that magnifies under a pointer.
                ListView {
                    id: scrubber
                    objectName: "moosTouchBarScrubber"
                    anchors.fill: parent
                    orientation: ListView.Horizontal
                    boundsBehavior: Flickable.StopAtBounds
                    enabled: !root.composing && !root.contextMode && !root.toolsOpen && !root.showSystemTools
                             && root.emojiAllowed
                    opacity: enabled ? 1 : 0
                    visible: opacity > 0
                    Behavior on opacity { NumberAnimation { duration: Kirigami.Units.shortDuration } }
                    model: root.wordEmoji.length > 0 ? root.wordEmoji : Logic.recentOrPopular(root.recent, 24)
                    HoverHandler { id: scrub }
                    delegate: EmojiCell {
                        required property string modelData
                        width: Math.round(root.barHeight * 1.05)
                        height: ListView.view.height
                        theme: root.theme
                        family: root.emojiFamily
                        emoji: modelData
                        accessibleName: Logic.nameOf(modelData, root.language)
                        magnify: scrub.hovered && root.motion
                            ? Math.max(0, 1 - Math.abs(x + width / 2 - scrubber.contentX - scrub.point.position.x) / (width * 1.8))
                            : 0
                        onPicked: (emoji) => root.commitEmoji(emoji)
                    }
                }

                // The emoji sheet is open: the bar names where it is.
                Text {
                    anchors.centerIn: parent
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    opacity: root.sheetOpen || root.settingsOpen ? 1 : 0
                    visible: opacity > 0
                    Behavior on opacity { NumberAnimation { duration: Kirigami.Units.shortDuration } }
                    text: root.settingsOpen ? (root.language === "ar" ? "إعدادات الشريط" : "Touch Bar settings")
                                            : sheet.sectionTitle
                    color: root.theme ? root.theme.keySmallTextColor : Kirigami.Theme.textColor
                    font.family: root.theme ? root.theme.fontFamily : ""
                    font.pixelSize: Math.round(root.barHeight * 0.36)
                }

                // A row longer than its room melts into the glass at both ends.
                readonly property bool overflowing: (scrubber.visible && scrubber.contentWidth > scrubber.width + 1)
                    || (helpers.visible && helpers.contentWidth > helpers.width + 1)
                    || (words.visible && words.contentWidth > words.width + 1)
                Repeater {
                    model: middle.overflowing ? 2 : 0
                    Rectangle {
                        required property int index
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom
                        x: index === 0 ? 0 : middle.width - width
                        width: Math.round(root.barHeight * 0.45)
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0.0; color: index === 0 ? glass.tint : Qt.alpha(glass.tint, 0) }
                            GradientStop { position: 1.0; color: index === 0 ? Qt.alpha(glass.tint, 0) : glass.tint }
                        }
                    }
                }

                // A password or other sensitive field.
                RowLayout {
                    anchors.centerIn: parent
                    visible: root.sensitive
                    spacing: Math.round(root.barHeight * 0.15)
                    Kirigami.Icon {
                        Layout.preferredWidth: Math.round(root.barHeight * 0.4)
                        Layout.preferredHeight: Layout.preferredWidth
                        source: "object-locked-symbolic"
                        isMask: true
                        color: root.theme ? root.theme.keySmallTextColor : Kirigami.Theme.textColor
                    }
                    Text {
                        text: root.language === "ar" ? "إدخال محمي — لا اقتراحات ولا سجل"
                                                     : "Protected input — no suggestions, nothing recorded"
                        color: root.theme ? root.theme.keySmallTextColor : Kirigami.Theme.textColor
                        font.family: root.theme ? root.theme.fontFamily : ""
                        font.pixelSize: Math.round(root.barHeight * 0.32)
                    }
                }
            }

            TouchBarButton {
                objectName: "moosTouchBarCopy"
                visible: root.clipboardTools && root.selection.length > 0 && !root.toolsOpen
                Layout.preferredWidth: root.barHeight
                Layout.fillHeight: true
                theme: root.theme
                rightToLeft: root.rightToLeft
                round: true
                filled: false
                iconName: "edit-copy-symbolic"
                accessibleName: root.language === "ar" ? "نسخ التحديد" : "Copy selection"
                onActivated: root.copySelection()
            }
            TouchBarButton {
                objectName: "moosTouchBarPaste"
                visible: root.clipboardTools && !root.toolsOpen
                Layout.preferredWidth: root.barHeight
                Layout.fillHeight: true
                theme: root.theme
                rightToLeft: root.rightToLeft
                round: true
                filled: false
                iconName: "edit-paste-symbolic"
                accessibleName: root.language === "ar" ? "لصق" : "Paste"
                onActivated: root.paste()
            }

            // The cursor keys keep their screen direction in either language.
            Row {
                visible: !root.capsule && (!root.showSystemTools || bar.width >= 420)
                Layout.fillHeight: true
                LayoutMirroring.enabled: false
                LayoutMirroring.childrenInherit: true
                spacing: Math.round(root.barHeight * 0.06)
                Repeater {
                    model: !root.desktopBar && !root.toolsOpen && !root.showSystemTools
                           && !root.sensitive && !root.restricted && bar.width >= 18 * root.barHeight
                           ? [Qt.Key_Home, Qt.Key_End] : []
                    TouchBarButton {
                        required property int modelData
                        width: Math.round(root.barHeight * 1.1)
                        height: parent.height
                        theme: root.theme
                        rightToLeft: root.rightToLeft
                        round: true
                        filled: false
                        readonly property bool start: modelData === Qt.Key_Home
                        objectName: start ? "moosTouchBarHome" : "moosTouchBarEnd"
                        iconName: start !== root.rightToLeft ? "go-first-symbolic" : "go-last-symbolic"
                        accessibleName: start ? (root.language === "ar" ? "أول السطر" : "Start of line")
                                              : (root.language === "ar" ? "آخر السطر" : "End of line")
                        onActivated: root.sendKey(modelData)
                    }
                }
                TouchBarButton {
                    objectName: "moosTouchBarLeft"
                    width: Math.round(root.barHeight * 1.1)
                    height: parent.height
                    theme: root.theme
                    rightToLeft: root.rightToLeft
                    round: true
                    filled: false
                    iconName: "arrow-left-symbolic"
                    repeats: true
                    accessibleName: root.language === "ar" ? "تحريك المؤشر يسارًا" : "Move cursor left"
                    onActivated: root.sendKey(Qt.Key_Left)
                }
                TouchBarButton {
                    objectName: "moosTouchBarRight"
                    width: Math.round(root.barHeight * 1.1)
                    height: parent.height
                    theme: root.theme
                    rightToLeft: root.rightToLeft
                    round: true
                    filled: false
                    iconName: "arrow-right-symbolic"
                    repeats: true
                    accessibleName: root.language === "ar" ? "تحريك المؤشر يمينًا" : "Move cursor right"
                    onActivated: root.sendKey(Qt.Key_Right)
                }
            }
            TouchBarButton {
                objectName: "moosTouchBarSystem"
                visible: !root.restricted && !root.sensitive && !root.capsule
                Layout.preferredWidth: root.barHeight
                Layout.fillHeight: true
                theme: root.theme
                rightToLeft: root.rightToLeft
                round: true
                filled: false
                iconName: "moos-system-symbolic"
                selected: root.showSystemTools
                accessibleName: root.language === "ar" ? "أدوات النظام" : "System tools"
                onActivated: {
                    root.feedback()
                    const open = !root.showSystemTools
                    root.sheetOpen = false
                    root.settingsOpen = false
                    root.systemTools = open
                }
            }
            TouchBarButton {
                objectName: "moosTouchBarKeys"
                visible: root.desktopBar
                Layout.preferredWidth: root.barHeight
                Layout.fillHeight: true
                theme: root.theme
                rightToLeft: root.rightToLeft
                round: true
                filled: false
                selected: root.keysShown
                iconName: root.keysShown ? "moos-session-hide-keyboard-symbolic" : "moos-session-show-keyboard-symbolic"
                accessibleName: root.keysShown
                    ? (root.language === "ar" ? "إخفاء صفوف المفاتيح" : "Hide key rows")
                    : (root.language === "ar" ? "إظهار صفوف المفاتيح" : "Show key rows")
                onActivated: {
                    root.feedback()
                    root.sheetOpen = false
                    root.settingsOpen = false
                    root.toggleKeys()
                }
            }
            TouchBarButton {
                objectName: "moosTouchBarSettings"
                // Nothing opens over a password field, a lock screen or the login screen.
                visible: !root.restricted && !root.sensitive
                Layout.preferredWidth: root.barHeight
                Layout.fillHeight: true
                theme: root.theme
                rightToLeft: root.rightToLeft
                round: true
                filled: false
                selected: root.settingsOpen
                iconName: "settings-configure"
                accessibleName: root.language === "ar" ? "إعدادات لوحة المفاتيح" : "Keyboard settings"
                onActivated: { root.feedback(); root.settingsOpen = !root.settingsOpen }
            }
            TouchBarButton {
                objectName: "moosTouchBarHide"
                visible: root.capsule
                Layout.preferredWidth: root.barHeight
                Layout.fillHeight: true
                theme: root.theme
                rightToLeft: root.rightToLeft
                round: true
                filled: false
                iconName: "go-down-symbolic"
                accessibleName: root.language === "ar" ? "إخفاء الشريط" : "Hide the Touch Bar"
                onActivated: root.hide()
            }
        }
    }

    EmojiSheet {
        id: sheet
        objectName: "moosEmojiSheet"
        anchors {
            left: parent.left
            right: parent.right
            bottom: parent.bottom
            leftMargin: root.sideInset
            rightMargin: root.sideInset
        }
        height: Math.max(0, parent.height - root.bandHeight)
        theme: root.theme
        rightToLeft: root.rightToLeft
        language: root.language
        emojiFamily: root.emojiFamily
        tabHeight: Math.max(44, Math.round(height * 0.2))
        opacity: root.sheetOpen ? 1 : 0
        visible: opacity > 0
        enabled: root.sheetOpen
        transform: Translate {
            y: root.sheetOpen ? 0 : Math.round(root.barHeight * 0.3)
            Behavior on y { NumberAnimation { duration: Kirigami.Units.longDuration; easing.type: Easing.OutCubic } }
        }
        Behavior on opacity { NumberAnimation { duration: Kirigami.Units.longDuration; easing.type: Easing.OutCubic } }
        onPicked: (emoji) => root.commitEmoji(emoji)
        onBackspace: root.sendKey(Qt.Key_Backspace)
    }

    SettingsSheet {
        objectName: "moosKeyboardSettingsSheet"
        anchors {
            left: parent.left
            right: parent.right
            bottom: parent.bottom
            leftMargin: root.sideInset
            rightMargin: root.sideInset
        }
        height: Math.max(0, parent.height - root.bandHeight)
        theme: root.theme
        rightToLeft: root.rightToLeft
        language: root.language
        rowHeight: Math.max(48, Math.round(root.barHeight * 1.1))
        learning: store.learnWords
        learnedCount: root.vocabularyRevision >= 0 ? Object.keys(root.vocabulary).length : 0
        recentCount: root.recent.length
        desktopBar: PanelState.desktopBar
        shrinkWhenIdle: PanelState.shrinkWhenIdle
        opacity: root.settingsOpen ? 1 : 0
        visible: opacity > 0
        enabled: root.settingsOpen
        Behavior on opacity { NumberAnimation { duration: Kirigami.Units.longDuration; easing.type: Easing.OutCubic } }
        onLearningToggled: (on) => root.setLearning(on)
        onForgetWords: root.forgetAllWords()
        onClearRecent: root.clearRecentEmoji()
        onAllSettings: root.openSettings()
        onDesktopBarToggled: (on) => { root.feedback(); PanelState.touchBarChoices.desktopBar = on }
        onShrinkToggled: (on) => { root.feedback(); PanelState.touchBarChoices.shrinkWhenIdle = on }
    }
}
