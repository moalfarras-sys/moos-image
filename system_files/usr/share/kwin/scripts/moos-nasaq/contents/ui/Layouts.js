.pragma library
/*
    Nasaq (نَسَق) — the layout catalogue and the memory arithmetic.

    SPDX-License-Identifier: GPL-2.0-or-later

    Pure functions only: no KWin object is touched here, so the repository gate
    executes this file in node and the QML shares the same answers.

    A layout is a split tree in the shape KWin's own custom tiles take
    (Tile.split / relativeGeometry / manage), so neighbours keep resizing
    together after Nasaq places windows: the owner of the geometry stays KWin.

        node = { d: "h" | "v", s: [fractions summing to 1], c: [child node or null] }

    Zones are numbered depth-first, left to right and top to bottom. Zone numbers
    are spatial, never "first app" or "second app": the reading direction only
    decides which empty zone Snap Assist offers first.
*/

var LAYOUTS = [
    // Landscape: two sections
    { id: "halves", ar: "نصفان", en: "Halves", shape: "landscape",
      tree: { d: "h", s: [0.5, 0.5] } },
    { id: "wide-left", ar: "واسع وضيق", en: "Wide and narrow", shape: "landscape",
      tree: { d: "h", s: [2 / 3, 1 / 3] } },
    { id: "wide-right", ar: "ضيق وواسع", en: "Narrow and wide", shape: "landscape",
      tree: { d: "h", s: [1 / 3, 2 / 3] } },
    // Landscape: three sections
    { id: "thirds", ar: "ثلاثة أعمدة", en: "Three columns", shape: "landscape",
      tree: { d: "h", s: [1 / 3, 1 / 3, 1 / 3] } },
    { id: "main-left", ar: "رئيسي ونافذتان", en: "Main and two", shape: "landscape",
      tree: { d: "h", s: [0.6, 0.4], c: [null, { d: "v", s: [0.5, 0.5] }] } },
    { id: "main-right", ar: "نافذتان ورئيسي", en: "Two and main", shape: "landscape",
      tree: { d: "h", s: [0.4, 0.6], c: [{ d: "v", s: [0.5, 0.5] }, null] } },
    { id: "focus", ar: "تركيز في الوسط", en: "Centre focus", shape: "wide",
      tree: { d: "h", s: [0.25, 0.5, 0.25] } },
    // Every shape: four sections
    { id: "quarters", ar: "أربعة أرباع", en: "Quarters", shape: "any",
      tree: { d: "h", s: [0.5, 0.5], c: [{ d: "v", s: [0.5, 0.5] }, { d: "v", s: [0.5, 0.5] }] } },
    // Portrait (a tablet held upright): rows
    { id: "rows", ar: "صفّان", en: "Two rows", shape: "portrait",
      tree: { d: "v", s: [0.5, 0.5] } },
    { id: "top-wide", ar: "علوي واسع", en: "Tall top", shape: "portrait",
      tree: { d: "v", s: [0.6, 0.4] } },
    { id: "rows-3", ar: "ثلاثة صفوف", en: "Three rows", shape: "portrait",
      tree: { d: "v", s: [1 / 3, 1 / 3, 1 / 3] } },
    { id: "top-main", ar: "رئيسي وتحته اثنتان", en: "Main above two", shape: "portrait",
      tree: { d: "v", s: [0.6, 0.4], c: [null, { d: "h", s: [0.5, 0.5] }] } }
];

function byId(id) {
    for (var i = 0; i < LAYOUTS.length; ++i) {
        if (LAYOUTS[i].id === id) return LAYOUTS[i];
    }
    return null;
}

// The layouts that make sense for a work area of this size. A tablet held upright
// gets rows; a very wide monitor also gets the centre-focus layout.
function catalogue(width, height) {
    var portrait = height > width;
    var wide = !portrait && width / Math.max(1, height) >= 2.1;
    return LAYOUTS.filter(function (layout) {
        if (layout.shape === "any") return true;
        if (portrait) return layout.shape === "portrait";
        return layout.shape === "landscape" || (wide && layout.shape === "wide");
    });
}

// Fractional cells [x, y, w, h] in zone order.
function cells(tree) {
    var out = [];
    (function walk(node, x, y, w, h) {
        var offset = 0;
        for (var i = 0; i < node.s.length; ++i) {
            var size = node.s[i];
            var cx = node.d === "h" ? x + offset * w : x;
            var cy = node.d === "v" ? y + offset * h : y;
            var cw = node.d === "h" ? size * w : w;
            var ch = node.d === "v" ? size * h : h;
            var child = node.c ? node.c[i] : null;
            if (child) walk(child, cx, cy, cw, ch);
            else out.push([cx, cy, cw, ch]);
            offset += size;
        }
    })(tree, 0, 0, 1, 1);
    return out;
}

function zoneCount(tree) {
    return cells(tree).length;
}

// Absolute pixel rectangle a window takes in a fractional cell, matching KWin's tile
// padding: the full padding at the work-area edge, half of it on each side of an edge
// shared with a neighbour, so two neighbours are one padding apart.
function cellRect(cell, area, padding) {
    var p = Math.max(0, padding);
    var edge = 0.000001;
    var left = cell[0] > edge ? p / 2 : p;
    var top = cell[1] > edge ? p / 2 : p;
    var right = cell[0] + cell[2] < 1 - edge ? p / 2 : p;
    var bottom = cell[1] + cell[3] < 1 - edge ? p / 2 : p;
    var x = area.x + cell[0] * area.width + left;
    var y = area.y + cell[1] * area.height + top;
    return { x: Math.round(x), y: Math.round(y),
             width: Math.round(cell[2] * area.width - left - right),
             height: Math.round(cell[3] * area.height - top - bottom) };
}

// Which zone holds a point (absolute coordinates); -1 outside every zone.
function zoneAt(tree, area, px, py) {
    var all = cells(tree);
    for (var i = 0; i < all.length; ++i) {
        var c = all[i];
        var x = area.x + c[0] * area.width, y = area.y + c[1] * area.height;
        if (px >= x && px < x + c[2] * area.width && py >= y && py < y + c[3] * area.height) return i;
    }
    return -1;
}

// The order Snap Assist offers the remaining zones: the reading direction decides
// which side comes first, then top before bottom.
function assistOrder(tree, taken, rightToLeft) {
    var all = cells(tree), order = [];
    for (var i = 0; i < all.length; ++i) {
        if (taken.indexOf(i) === -1) order.push(i);
    }
    order.sort(function (a, b) {
        var ca = all[a], cb = all[b];
        var ax = ca[0] + ca[2] / 2, bx = cb[0] + cb[2] / 2;
        if (Math.abs(ax - bx) > 0.001) return rightToLeft ? bx - ax : ax - bx;
        return ca[1] - cb[1];
    });
    return order;
}

// ── Memory ────────────────────────────────────────────────────────────────────
//
// What Nasaq remembers is only what the person chose: which programs they put
// side by side, in which layout and in which zone. Never window titles (they
// hold document names), never contents. A group is keyed by its set of
// programs, so arranging the same programs again with another layout updates
// the group instead of adding a second one.

var DAY = 86400000;
var HALF_LIFE_DAYS = 14;
var MEMORY_LIMIT = 12;
var PINNED_LIMIT = 9;

function appKey(desktopFileName, resourceClass) {
    var id = String(desktopFileName || "").trim();
    if (/\.desktop$/.test(id)) id = id.slice(0, -8);
    if (id) return id;
    return String(resourceClass || "").trim().toLowerCase();
}

// A program name that can name a launcher entry: reverse-DNS or a plain word.
function launchable(app) {
    return /^[A-Za-z0-9][A-Za-z0-9._+-]{0,200}$/.test(String(app || "")) && String(app).indexOf("..") === -1;
}

function groupKey(apps) {
    var unique = [];
    for (var i = 0; i < apps.length; ++i) {
        if (apps[i] && unique.indexOf(apps[i]) === -1) unique.push(apps[i]);
    }
    unique.sort();
    return unique.join("|");
}

function frecency(group, now) {
    var age = Math.max(0, (now - (group.last || 0)) / DAY);
    return (group.uses || 1) * Math.pow(0.5, age / HALF_LIFE_DAYS);
}

function parse(text) {
    try {
        var value = JSON.parse(text || "[]");
        if (!Array.isArray(value)) return [];
        return value.filter(function (g) {
            return g && typeof g.key === "string" && byId(g.layout) && Array.isArray(g.apps)
                && g.apps.length >= 2 && g.apps.every(function (a) {
                    return a && typeof a.app === "string" && a.app.length > 0 && a.app.length <= 255
                        && typeof a.zone === "number" && a.zone >= 0 && a.zone < zoneCount(byId(g.layout).tree);
                });
        }).slice(0, MEMORY_LIMIT + PINNED_LIMIT);
    } catch (e) {
        return [];
    }
}

function prune(groups, now) {
    var pinned = groups.filter(function (g) { return g.pinned; }).slice(0, PINNED_LIMIT);
    var others = groups.filter(function (g) { return !g.pinned; });
    others.sort(function (a, b) { return frecency(b, now) - frecency(a, now); });
    return pinned.concat(others.slice(0, MEMORY_LIMIT));
}

// assignments: [{app, zone}] chosen by the person, at least two different programs.
function remember(groups, layoutId, assignments, now) {
    var layout = byId(layoutId);
    var apps = assignments.filter(function (a) { return a && a.app; });
    var key = groupKey(apps.map(function (a) { return a.app; }));
    if (!layout || key.split("|").length < 2) return groups;
    var seen = {};
    var entries = [];
    for (var i = 0; i < apps.length; ++i) {
        if (seen[apps[i].app] || apps[i].zone < 0 || apps[i].zone >= zoneCount(layout.tree)) continue;
        seen[apps[i].app] = true;
        entries.push({ app: apps[i].app, zone: apps[i].zone });
    }
    if (entries.length < 2) return groups;
    var next = groups.slice();
    var found = -1;
    for (var j = 0; j < next.length; ++j) {
        if (next[j].key === key) { found = j; break; }
    }
    if (found >= 0) {
        var old = next[found];
        next[found] = { key: key, layout: layoutId, apps: entries, uses: (old.uses || 1) + 1,
                        last: now, pinned: !!old.pinned };
    } else {
        next.push({ key: key, layout: layoutId, apps: entries, uses: 1, last: now, pinned: false });
    }
    return prune(next, now);
}

function setPinned(groups, key, pinned, now) {
    var count = groups.filter(function (g) { return g.pinned; }).length;
    return prune(groups.map(function (g) {
        if (g.key !== key) return g;
        if (pinned && !g.pinned && count >= PINNED_LIMIT) return g;
        var copy = JSON.parse(JSON.stringify(g));
        copy.pinned = !!pinned;
        return copy;
    }), now);
}

function forget(groups, key) {
    return groups.filter(function (g) { return g.key !== key; });
}

function pinnedGroups(groups) {
    return groups.filter(function (g) { return g.pinned; }).slice(0, PINNED_LIMIT);
}

function recentGroups(groups, now, count) {
    var copy = groups.slice();
    copy.sort(function (a, b) {
        if (!!b.pinned !== !!a.pinned) return b.pinned ? 1 : -1;
        return frecency(b, now) - frecency(a, now);
    });
    return copy.slice(0, count || 6);
}

// The best remembered group a newly arrived program completes: every member is
// open. `partial` instead returns the best group with at least one other member
// open, for a suggestion that can open the missing programs.
function groupFor(groups, app, openApps, now, partial) {
    var best = null, bestScore = -1;
    for (var i = 0; i < groups.length; ++i) {
        var g = groups[i];
        var members = g.apps.map(function (a) { return a.app; });
        if (members.indexOf(app) === -1) continue;
        var others = members.filter(function (m) { return m !== app; });
        var open = others.filter(function (m) { return openApps.indexOf(m) !== -1; });
        if (partial ? open.length === 0 : open.length !== others.length) continue;
        var score = frecency(g, now) + (g.pinned ? 1000 : 0);
        if (score > bestScore) { best = g; bestScore = score; }
    }
    return best;
}

// Snap Assist candidates: programs the person has placed beside the already
// placed ones come first (strongest memory first), then the stacking order.
function rankCandidates(candidateApps, placedApps, groups, now) {
    var score = {};
    for (var i = 0; i < groups.length; ++i) {
        var members = groups[i].apps.map(function (a) { return a.app; });
        var linked = placedApps.some(function (p) { return members.indexOf(p) !== -1; });
        if (!linked) continue;
        var weight = frecency(groups[i], now);
        for (var j = 0; j < members.length; ++j) {
            if (placedApps.indexOf(members[j]) === -1) score[members[j]] = (score[members[j]] || 0) + weight;
        }
    }
    var order = candidateApps.map(function (app, index) {
        return { app: app, index: index, score: score[app] || 0 };
    });
    order.sort(function (a, b) { return (b.score - a.score) || (a.index - b.index); });
    return order.map(function (o) { return { index: o.index, suggested: o.score > 0 }; });
}

// systemd unit instance escaping (systemd-escape), for moos-nasaq-open@<app>.service.
function escapeUnit(id) {
    var out = "";
    var text = String(id);
    for (var i = 0; i < text.length; ++i) {
        var ch = text.charAt(i);
        if (/[A-Za-z0-9:_]/.test(ch) || (ch === "." && i > 0)) out += ch;
        else if (ch === "/") out += "-";
        else {
            var code = text.charCodeAt(i);
            if (code > 0x7f) return "";
            out += "\\x" + (code < 16 ? "0" : "") + code.toString(16);
        }
    }
    return out;
}
