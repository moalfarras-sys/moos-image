// SPDX-License-Identifier: GPL-2.0-or-later
// A quiet offer, never an action: "arrange these as before?" when a remembered
// group becomes possible. It leaves by itself after a few seconds.
import QtQuick
import QtQuick.Layouts
import org.kde.kwin
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.moos.ui as MoUI
import "Layouts.js" as L

PlasmaCore.Dialog {
    id: suggestion

    required property Item brain
    property var group: null
    property var output: null
    property rect area: Qt.rect(0, 0, 1, 1)
    readonly property bool motion: Kirigami.Units.longDuration > 1

    location: PlasmaCore.Types.Floating
    backgroundHints: PlasmaCore.Types.NoBackground
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
    visible: false

    function offer(nextGroup, window) {
        if (!nextGroup)
            return
        group = nextGroup
        output = window.output
        area = brain.areaOf(window)
        visible = true
        expiry.restart()
        Qt.callLater(() => {
            suggestion.x = Math.round(suggestion.area.x + (suggestion.area.width - suggestion.width) / 2)
            suggestion.y = Math.round(suggestion.area.y + MoUI.Tokens.space4)
        })
    }
    function close() {
        expiry.stop()
        visible = false
        group = null
    }
    // A Dialog's default property takes Items only, so the timer is a property.
    property Timer expiry: Timer { interval: 9000; onTriggered: suggestion.close() }

    mainItem: MoUI.GlassSurface {
        floating: true
        // No blur reaches a script's window: carry the dense fallback fill.
        fillOpacity: 0.94
        width: line.implicitWidth + 2 * MoUI.Tokens.space3
        height: Math.max(MoUI.Tokens.targetControl + 2 * MoUI.Tokens.space2, line.implicitHeight + 2 * MoUI.Tokens.space2)
        radius: MoUI.Tokens.radiusPanel
        LayoutMirroring.enabled: suggestion.brain.rtl
        LayoutMirroring.childrenInherit: true

        RowLayout {
            id: line
            anchors.centerIn: parent
            spacing: MoUI.Tokens.space2

            LayoutGlyph {
                Layout.preferredWidth: 64
                Layout.preferredHeight: 40
                layout: suggestion.group ? L.byId(suggestion.group.layout) : null
                icons: {
                    const out = []
                    if (suggestion.group)
                        for (const member of suggestion.group.apps)
                            out[member.zone] = member.app
                    return out
                }
            }
            Text {
                text: suggestion.brain.t("رتّبها كما رتّبتها من قبل؟", "Arrange these as before?")
                color: Kirigami.Theme.textColor
                font.family: MoUI.Tokens.interfaceFamily
                font.pixelSize: MoUI.Tokens.typeBody
            }
            MoUI.Button {
                label: suggestion.brain.t("رتّب", "Arrange")
                primary: true
                onClicked: {
                    const chosen = suggestion.group
                    const screen = suggestion.output
                    suggestion.close()
                    suggestion.brain.restoreGroup(chosen, screen)
                }
            }
            MoUI.IconButton {
                symbol: "window-close"
                accessibleLabel: suggestion.brain.t("ليس الآن", "Not now")
                onClicked: suggestion.close()
            }
        }
    }
}
