import QtQuick
import QtQuick.Templates as T
import org.kde.kirigami as Kirigami

// Page tabs for first-party MoOS windows: a quiet capsule track whose chosen
// tab is an accent capsule, the same shape as the Store's filter chips and the
// welcome screen's language choice.
//
// The behaviour is Qt's own TabBar and TabButton templates: one checked tab,
// currentIndex, pointer, touch, Tab focus and the page-tab accessible roles.
// Only the drawing is MoOS's, so no platform style paints a second, foreign
// tab shape underneath. The arrow keys move between tabs in reading order
// (mirrored in Arabic), Home and End reach the ends, and a disabled tab is
// skipped.
//
//     MoUI.TabStrip {
//         labels: [qsTr("Mine"), qsTr("Public")]
//         currentIndex: page.section
//         onCurrentIndexChanged: page.section = currentIndex
//     }
//
// Given more width than its names need, the strip shares the extra width out
// evenly; given less, it scrolls instead of eliding a name.
T.TabBar {
    id: strip

    property var labels: []
    property bool motionEnabled: Kirigami.Units.longDuration > 1

    property color inkColor: Kirigami.Theme.textColor
    property color accentColor: Kirigami.Theme.highlightColor
    property color accentInkColor: Kirigami.Theme.highlightedTextColor
    property int fontPixelSize: Tokens.typeBody

    // The names' own width, before any extra is shared out.
    readonly property real naturalWidth: {
        let total = 0
        for (let i = 0; i < contentChildren.length; ++i)
            total += contentChildren[i].implicitWidth
        return total + Math.max(0, contentChildren.length - 1) * spacing
    }

    padding: Tokens.space1
    spacing: Tokens.space1
    implicitWidth: naturalWidth + leftPadding + rightPadding
    implicitHeight: Tokens.targetCompact + topPadding + bottomPadding
    Accessible.role: Accessible.PageTabList

    // Move to the next enabled tab in `step` direction, from `from`.
    function step(from, delta) {
        for (let i = from + delta; i >= 0 && i < count; i += delta) {
            if (itemAt(i).enabled)
                return i
        }
        return from
    }
    function choose(index) {
        if (index < 0 || index >= count || index === currentIndex)
            return
        currentIndex = index
        itemAt(index).forceActiveFocus(Qt.TabFocusReason)
    }

    contentItem: ListView {
        model: strip.contentModel
        currentIndex: strip.currentIndex
        orientation: ListView.Horizontal
        spacing: strip.spacing
        // Scroll only when the names do not fit; then keep the chosen one in view.
        interactive: contentWidth > width + 1
        clip: interactive
        boundsBehavior: Flickable.StopAtBounds
        highlightRangeMode: interactive ? ListView.ApplyRange : ListView.NoHighlightRange
        preferredHighlightBegin: Tokens.space7
        preferredHighlightEnd: width - Tokens.space7
        highlightMoveDuration: Tokens.duration(strip.motionEnabled, Tokens.motionGeometry)
    }

    background: Rectangle {
        radius: height / 2
        color: Qt.alpha(strip.inkColor, 0.06)
        border.width: Tokens.borderHairline
        border.color: Qt.alpha(strip.inkColor, Tokens.glassBorderOpacity)
    }

    Repeater {
        model: strip.labels

        delegate: T.TabButton {
            id: tab
            required property int index
            required property string modelData

            text: modelData
            hoverEnabled: true
            focusPolicy: Qt.StrongFocus
            implicitWidth: Math.max(Tokens.targetControl * 2,
                                    label.implicitWidth + 2 * Tokens.space5)
            implicitHeight: Tokens.targetCompact
            width: implicitWidth
                   + Math.max(0, strip.availableWidth - strip.naturalWidth) / Math.max(1, strip.count)
            height: strip.availableHeight
            opacity: enabled ? 1 : Tokens.disabledOpacity
            Accessible.name: modelData

            readonly property color ink: checked ? strip.accentInkColor : strip.inkColor

            // Reading order, not screen order: in Arabic the next tab is to the left.
            readonly property int forward: tab.LayoutMirroring.enabled ? -1 : 1
            Keys.onRightPressed: strip.choose(strip.step(index, forward))
            Keys.onLeftPressed: strip.choose(strip.step(index, -forward))
            Keys.onPressed: (event) => {
                if (event.key === Qt.Key_Home) {
                    strip.choose(strip.step(-1, 1))
                    event.accepted = true
                } else if (event.key === Qt.Key_End) {
                    strip.choose(strip.step(strip.count, -1))
                    event.accepted = true
                }
            }

            SpringFeedback {
                id: feedback
                active: tab.visible
                targetScale: tab.enabled && tab.down ? Tokens.pressScale : 1
                motionEnabled: strip.motionEnabled
            }

            background: Rectangle {
                id: plate
                scale: feedback.value
                radius: height / 2
                color: tab.checked ? strip.accentColor
                     : Qt.alpha(strip.inkColor, tab.down ? 0.12 : tab.hovered ? 0.08 : 0)
                Behavior on color {
                    ColorAnimation { duration: Tokens.duration(strip.motionEnabled, Tokens.motionFast) }
                }
                FocusRing { controlRadius: plate.radius }
            }

            contentItem: Text {
                id: label
                scale: feedback.value
                text: tab.text
                textFormat: Text.PlainText
                color: tab.ink
                font.family: tab.font.family
                font.pixelSize: strip.fontPixelSize
                font.weight: tab.checked ? Font.DemiBold : Font.Medium
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
                Behavior on color {
                    ColorAnimation { duration: Tokens.duration(strip.motionEnabled, Tokens.motionFast) }
                }
            }
        }
    }
}
