/*
 * MoOS Glide — arranged windows travel to their place instead of jumping.
 *
 * SPDX-FileCopyrightText: 2026 MoOS contributors
 * SPDX-License-Identifier: GPL-2.0-or-later
 *
 * When Nasaq, MoOS Arrange, KWin's quick tiling or its custom tiles move a window
 * without the person dragging it, KWin reports windowFrameGeometryChanged with the
 * old geometry. The window is already at its new place and size, so the effect
 * draws it travelling from where it was (a translation) and settling with a small
 * scale, both finite and handed to KWin's own animation owner. Nothing is
 * stretched: the client's new buffer is never scaled to the old size.
 *
 * Interactive moves and resizes, maximize changes (KWin's Stretch effect owns
 * those), fullscreen, popups, docks, the lock screen and tiny adjustments are left
 * alone. Reduced Motion (animation speed "instant") makes animationTime() zero and
 * the effect does nothing.
 */
"use strict";

// Bridge to artwork/moos-design/tokens.json motionGeometry; KWin's JavaScript
// effect engine cannot import the QML singleton.
const motionGeometry = 220;
const minimumTravel = 24;

class Glide {
    constructor() {
        this.maximizing = new Set();
        effects.windowAdded.connect(this.manage.bind(this));
        effects.windowDeleted.connect(window => this.maximizing.delete(window));
        for (const window of effects.stackingOrder) {
            this.manage(window);
        }
    }

    manage(window) {
        window.windowFrameGeometryChanged.connect(this.changed.bind(this));
        window.windowMaximizedStateAboutToChange.connect(w => this.maximizing.add(w));
        window.windowMaximizedStateChanged.connect(w => this.maximizing.delete(w));
    }

    eligible(window) {
        return window.visible && window.managed && window.normalWindow
            && !window.move && !window.resize && !window.fullScreen && !window.minimized
            && !window.popupWindow && !window.lockScreen && !window.outline
            && !effects.hasActiveFullScreenEffect && animationTime(motionGeometry) > 1;
    }

    changed(window, oldGeometry) {
        if (this.maximizing.has(window) || !this.eligible(window)) {
            return;
        }
        const now = window.geometry;
        const dx = (oldGeometry.x + oldGeometry.width / 2) - (now.x + now.width / 2);
        const dy = (oldGeometry.y + oldGeometry.height / 2) - (now.y + now.height / 2);
        const resized = Math.abs(oldGeometry.width - now.width) + Math.abs(oldGeometry.height - now.height);
        if (Math.abs(dx) + Math.abs(dy) < minimumTravel && resized < minimumTravel) {
            return;
        }
        // A window can be re-arranged while it is still travelling: retarget from
        // where it is drawn rather than queueing a second journey.
        if (window.moosGlide) {
            cancel(window.moosGlide);
            delete window.moosGlide;
        }
        const duration = animationTime(motionGeometry);
        window.moosGlide = animate({
            window: window,
            duration: duration,
            animations: [{
                type: Effect.Translation,
                from: {value1: dx, value2: dy},
                to: {value1: 0, value2: 0},
                curve: QEasingCurve.OutCubic
            }, {
                type: Effect.Scale,
                from: {value1: 0.97, value2: 0.97},
                to: {value1: 1.0, value2: 1.0},
                curve: QEasingCurve.OutBack
            }]
        });
    }
}

new Glide();
