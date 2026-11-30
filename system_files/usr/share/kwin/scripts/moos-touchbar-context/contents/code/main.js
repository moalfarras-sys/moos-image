// SPDX-FileCopyrightText: 2026 Moalfarras — MoOS
// SPDX-License-Identifier: GPL-2.0-or-later
//
// Which program has the keyboard, for the MoOS Touch Bar. KWin has no D-Bus answer to
// "which window is active", and the on-screen keyboard is a separate process, so this
// script hands the focused window's desktop-file name (or Wayland app id) to the keyboard
// policy service, which publishes it as org.moos.KeyboardPolicy.ActiveApp. The Touch Bar
// uses it only to choose helpers (a terminal's Tab and Esc, code's paired marks).
//
// An id, never a title: titles carry documents, mail subjects and chats. Docks, desktops
// and other special windows are not programs and publish nothing. Without the service
// (an edition with no on-screen keyboard) nothing is sent at all, and a change is sent
// once: nothing runs between window activations.
"use strict";

const SERVICE = "org.moos.KeyboardPolicy";
let published = null;

function appOf(window) {
    if (!window || window.desktopWindow || window.dock || window.specialWindow)
        return "";
    const id = String(window.desktopFileName || window.resourceClass || "");
    return /^[A-Za-z0-9._-]{1,128}$/.test(id) ? id : "";
}

function publish(window) {
    const app = appOf(window);
    if (app === published)
        return;
    callDBus("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "NameHasOwner", SERVICE,
             function (present) {
                 if (!present) {
                     published = null;  // publish again once the service is there
                     return;
                 }
                 published = app;
                 callDBus(SERVICE, "/KeyboardPolicy", SERVICE, "SetActiveApp", app);
             });
}

workspace.windowActivated.connect(publish);
publish(workspace.activeWindow);
