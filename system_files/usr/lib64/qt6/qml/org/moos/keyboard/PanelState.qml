// SPDX-FileCopyrightText: 2026 Moalfarras
// SPDX-License-Identifier: GPL-2.0-or-later

pragma Singleton
import QtQuick
import QtCore
import org.kde.plasma.workspace.dbus as DBus
import "TouchBarLogic.js" as Logic

QtObject {
    id: state

    readonly property bool greeter: Logic.isGreeterHome(StandardPaths.writableLocation(StandardPaths.HomeLocation))

    // KWin owns the detachable cover, external pointers and the user's tablet
    // policy. Keep the keys usable until it publishes a typed desktop posture.
    readonly property bool postureKnown: service.registered && typeof tablet.properties.tabletMode === "boolean"
    // A connected keyboard is a desktop too: KWin's posture comes from the cover's switch,
    // which cannot see a USB or Bluetooth keyboard (moos-keyboard-policy). With the
    // desktop Touch Bar on, the panel then shows the bar alone, never the keys.
    readonly property bool desktopPosture: postureKnown
        && (tablet.properties.tabletMode === false || (physicalKeyboard && desktopBar))
    readonly property DBus.DBusServiceWatcher service: DBus.DBusServiceWatcher {
        busType: DBus.BusType.Session
        watchedService: "org.kde.KWin"
    }
    readonly property DBus.Properties tablet: DBus.Properties {
        busType: DBus.BusType.Session
        service: state.service.registered ? "org.kde.KWin" : ""
        path: "/org/kde/KWin"
        iface: "org.kde.KWin.TabletModeManager"
    }
    readonly property DBus.SignalWatcher postureEvents: DBus.SignalWatcher {
        busType: DBus.BusType.Session
        service: "org.kde.KWin"
        path: "/org/kde/KWin"
        iface: "org.kde.KWin.TabletModeManager"
        enabled: state.service.registered
        function dbustabletModeChanged() { state.tablet.updateAll() }
    }

    // Only the focused surface's capability is exposed here. Surrounding text
    // and candidate insertion belong to the focused input method.
    readonly property DBus.Properties inputPanel: DBus.Properties {
        busType: DBus.BusType.Session
        service: state.service.registered ? "org.kde.KWin" : ""
        path: "/VirtualKeyboard"
        iface: "org.kde.kwin.VirtualKeyboard"
    }
    readonly property DBus.SignalWatcher inputEvents: DBus.SignalWatcher {
        busType: DBus.BusType.Session
        service: "org.kde.KWin"
        path: "/VirtualKeyboard"
        iface: "org.kde.kwin.VirtualKeyboard"
        enabled: state.service.registered
        function dbusactiveClientSupportsTextInputChanged() { state.inputPanel.updateAll() }
        function dbusvisibleChanged() { state.inputPanel.updateAll() }
    }
    readonly property DBus.DBusServiceWatcher keyboardPolicy: DBus.DBusServiceWatcher {
        busType: DBus.BusType.Session
        watchedService: "org.moos.KeyboardPolicy"
    }
    readonly property DBus.Properties presence: DBus.Properties {
        busType: DBus.BusType.Session
        service: state.keyboardPolicy.registered ? "org.moos.KeyboardPolicy" : ""
        path: "/KeyboardPolicy"
        iface: "org.moos.KeyboardPolicy"
    }
    readonly property bool physicalKeyboard: keyboardPolicy.registered && presence.properties.PhysicalKeyboard === true
    // The focused program's desktop-file name or app id (moos-touchbar-context through
    // the policy service): it only chooses which typing helpers the bar offers.
    // Plasma may wrap the D-Bus string in one typed value. Reject missing,
    // nested or non-string values instead of coercing a reply or window title.
    function appId(raw) {
        const id = typeof raw === "string" ? raw : raw?.value;
        return typeof id === "string" && Logic.isAppId(id) ? id : "";
    }
    readonly property string activeApp: keyboardPolicy.registered && !greeter && !locked
        ? appId(presence.properties.ActiveApp) : ""
    // The screen locker is up. A locked screen is treated like the login screen: the bar
    // offers nobody's words, emoji, clipboard or helpers there, and learns nothing.
    property bool locked: false
    readonly property DBus.DBusServiceWatcher screenSaver: DBus.DBusServiceWatcher {
        busType: DBus.BusType.Session
        watchedService: "org.freedesktop.ScreenSaver"
        onRegisteredChanged: state.readLock()
    }
    readonly property DBus.SignalWatcher lockEvents: DBus.SignalWatcher {
        busType: DBus.BusType.Session
        service: "org.freedesktop.ScreenSaver"
        path: "/ScreenSaver"
        iface: "org.freedesktop.ScreenSaver"
        enabled: state.screenSaver.registered
        function dbusActiveChanged(active) { state.locked = active === true }
    }
    function readLock() {
        if (!screenSaver.registered) {
            locked = false
            return
        }
        DBus.SessionBus.asyncCall({
            service: "org.freedesktop.ScreenSaver", path: "/ScreenSaver",
            iface: "org.freedesktop.ScreenSaver", member: "GetActive"
        }, reply => {
            const raw = reply && reply.value !== undefined ? reply.value : reply
            state.locked = (raw && raw.value !== undefined ? raw.value : raw) === true
        }, _error => {})
    }
    Component.onCompleted: readLock()
    // The session panel sets this while it draws its own floating surface (the desktop
    // Touch Bar): BreezeConstants then leaves the native window's sheet transparent.
    property bool ownsSurface: false
    readonly property bool desktopTextFocus: service.registered && keyboardPolicy.registered
        && presence.properties.PhysicalKeyboard === true && !greeter
        && inputPanel.properties.activeClientSupportsTextInput === true
        && inputPanel.properties.visible === false

    readonly property Settings appearance: Settings {
        location: StandardPaths.writableLocation(StandardPaths.GenericConfigLocation) + "/moos-keyboardrc"
        category: "Appearance"
        property int heightPercent: 30
        property int surfaceOpacity: 94
    }
    // The person's Touch Bar choices, read by moos-keyboard-policy from the same file.
    readonly property Settings touchBarChoices: Settings {
        location: StandardPaths.writableLocation(StandardPaths.GenericConfigLocation) + "/moos-keyboardrc"
        category: "TouchBar"
        property bool desktopBar: false
        property bool shrinkWhenIdle: true
    }
    readonly property bool desktopBar: touchBarChoices.desktopBar
    readonly property bool shrinkWhenIdle: touchBarChoices.shrinkWhenIdle
    readonly property int heightPercent: Math.max(25, Math.min(42, appearance.heightPercent))
    readonly property int surfaceOpacity: Math.max(72, Math.min(100, appearance.surfaceOpacity))
}
