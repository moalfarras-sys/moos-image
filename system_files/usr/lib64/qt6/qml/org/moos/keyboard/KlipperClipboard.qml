// SPDX-FileCopyrightText: 2026 Moalfarras — MoOS
// SPDX-License-Identifier: GPL-2.0-or-later

// The clipboard as the Touch Bar can reach it. An input panel never has keyboard focus,
// so it cannot read the Wayland clipboard itself, and plasma-keyboard sends keys without
// modifiers, so Ctrl+V is out of reach too: Plasma's own clipboard service, Klipper
// (org.kde.klipper, inside plasmashell), hands over its current text on request. Nothing
// here watches the clipboard or keeps what it read; the bar asks only when a person taps
// Paste or Copy, and never on the login screen (which has no Klipper).
import QtQuick
import org.kde.plasma.workspace.dbus as DBus

QtObject {
    id: clipboard

    readonly property bool available: watcher.registered
    readonly property DBus.DBusServiceWatcher watcher: DBus.DBusServiceWatcher {
        busType: DBus.BusType.Session
        watchedService: "org.kde.klipper"
    }

    function unwrap(value) {
        return value && value.value !== undefined ? String(value.value) : String(value === undefined ? "" : value)
    }

    // done(text): the clipboard's current text, or "" when there is none or no Klipper.
    function read(done) {
        if (!available) {
            done("")
            return
        }
        DBus.SessionBus.asyncCall({
            service: "org.kde.klipper", path: "/klipper", iface: "org.kde.klipper.klipper",
            member: "getClipboardContents"
        }, reply => done(reply && !reply.isError ? clipboard.unwrap(reply.value) : ""), _error => done(""))
    }

    function write(text) {
        if (!available || String(text).length === 0)
            return
        DBus.SessionBus.asyncCall({
            service: "org.kde.klipper", path: "/klipper", iface: "org.kde.klipper.klipper",
            member: "setClipboardContents", signature: "(s)", arguments: [String(text)]
        }, () => {}, error => console.warn("MoOS Touch Bar: Klipper refused the copy", error.message))
    }
}
