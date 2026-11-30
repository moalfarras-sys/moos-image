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
 * Only an arrangement travels. Left alone:
 *  - interactive moves and resizes, maximize changes (KWin's own effect owns those),
 *    fullscreen, popups, docks, the lock screen and tiny adjustments;
 *  - a screen being added, removed, rotated or rescaled: KWin then moves every window
 *    at once, and a tablet turned in the hand must not make the whole desktop bounce;
 *  - a resize that keeps the window's centre or its top-left corner: a program growing
 *    its own window (KWin re-centres it), or the on-screen keyboard making room under
 *    the active one;
 *  - leaving fullscreen: the window shrinks from covering its whole screen.
 * Reduced Motion (animation speed "instant") makes animationTime() zero and the
 * effect does nothing.
 */
"use strict";

// Bridge to artwork/moos-design/tokens.json motionGeometry; KWin's JavaScript
// effect engine cannot import the QML singleton.
const motionGeometry = 220;
const minimumTravel = 24;
// KWin settles windows over several geometry passes after a screen change.
const screenSettleMs = 1500;

function same(a, b) {
  return Math.abs(a - b) < 2;
}

function covers(rect, screen) {
  return (
    !!screen &&
    same(rect.x, screen.x) &&
    same(rect.y, screen.y) &&
    same(rect.width, screen.width) &&
    same(rect.height, screen.height)
  );
}

class Glide {
  constructor() {
    this.maximizing = new Set();
    this.screensSettleUntil = 0;
    this.review = false;
    this.loadSettings();
    effect.configChanged.connect(this.loadSettings.bind(this));
    const settle = () => {
      this.screensSettleUntil = Date.now() + screenSettleMs;
    };
    // Each is checked: a KWin without one of them still loads the effect.
    for (const signal of [
      "screenAdded",
      "screenRemoved",
      "virtualScreenGeometryChanged",
    ]) {
      if (effects[signal]) {
        effects[signal].connect(settle);
      }
    }
    effects.windowAdded.connect(this.manage.bind(this));
    effects.windowDeleted.connect((window) => this.maximizing.delete(window));
    for (const window of effects.stackingOrder) {
      this.manage(window);
    }
  }

  loadSettings() {
    // Review-only decisions for scripts/review/glide-native.py; off unless a private
    // configuration switches them on.
    this.review =
      typeof effect.readConfig === "function" &&
      effect.readConfig("ReviewMarkers", false) === true;
  }

  note(window, decision, oldGeometry) {
    if (this.review) {
      const rect = (g) => [g.x, g.y, g.width, g.height].map(Math.round);
      console.info(
        "MOOS_GLIDE " +
          JSON.stringify({
            caption: window.caption,
            decision: decision,
            from: rect(oldGeometry),
            to: rect(window.geometry),
          }),
      );
    }
  }

  manage(window) {
    window.windowFrameGeometryChanged.connect(this.changed.bind(this));
    window.windowMaximizedStateAboutToChange.connect((w) =>
      this.maximizing.add(w),
    );
    window.windowMaximizedStateChanged.connect((w) =>
      this.maximizing.delete(w),
    );
  }

  eligible(window) {
    return (
      window.visible &&
      window.managed &&
      window.normalWindow &&
      !window.move &&
      !window.resize &&
      !window.fullScreen &&
      !window.minimized &&
      !window.popupWindow &&
      !window.lockScreen &&
      !window.outline &&
      !effects.hasActiveFullScreenEffect &&
      animationTime(motionGeometry) > 1
    );
  }

  // Why a geometry change is not an arrangement, or "" when it is one.
  reason(window, oldGeometry) {
    if (this.maximizing.has(window)) {
      return "maximize";
    }
    if (!this.eligible(window)) {
      return "not-eligible";
    }
    if (Date.now() < this.screensSettleUntil) {
      return "screens-changing";
    }
    const now = window.geometry;
    const screen = window.screen ? window.screen.geometry : null;
    if (covers(oldGeometry, screen)) {
      return "leaving-fullscreen";
    }
    const dx = oldGeometry.x + oldGeometry.width / 2 - (now.x + now.width / 2);
    const dy =
      oldGeometry.y + oldGeometry.height / 2 - (now.y + now.height / 2);
    const resized =
      Math.abs(oldGeometry.width - now.width) +
      Math.abs(oldGeometry.height - now.height);
    // An arrangement moves the window's centre. A resize that keeps it (KWin re-centres a
    // program growing its own window) is the program's own, and so is one that keeps the
    // top-left corner (the on-screen keyboard making room under the active window).
    if (Math.abs(dx) + Math.abs(dy) < minimumTravel) {
      return resized < minimumTravel ? "small" : "resize-in-place";
    }
    if (
      resized > 0 &&
      same(oldGeometry.x, now.x) &&
      same(oldGeometry.y, now.y)
    ) {
      return "anchored-resize";
    }
    return "";
  }

  changed(window, oldGeometry) {
    const skip = this.reason(window, oldGeometry);
    if (skip) {
      this.note(window, skip, oldGeometry);
      return;
    }
    const now = window.geometry;
    const dx = oldGeometry.x + oldGeometry.width / 2 - (now.x + now.width / 2);
    const dy =
      oldGeometry.y + oldGeometry.height / 2 - (now.y + now.height / 2);
    // A window can be re-arranged while it is still travelling: retarget from
    // where it is drawn rather than queueing a second journey.
    if (window.moosGlide) {
      cancel(window.moosGlide);
      delete window.moosGlide;
    }
    const duration = animationTime(motionGeometry);
    this.note(window, "glide", oldGeometry);
    window.moosGlide = animate({
      window: window,
      duration: duration,
      animations: [
        {
          type: Effect.Translation,
          from: { value1: dx, value2: dy },
          to: { value1: 0, value2: 0 },
          curve: QEasingCurve.OutCubic,
        },
        {
          type: Effect.Scale,
          from: { value1: 0.97, value2: 0.97 },
          to: { value1: 1.0, value2: 1.0 },
          curve: QEasingCurve.OutBack,
        },
      ],
    });
  }
}

new Glide();
