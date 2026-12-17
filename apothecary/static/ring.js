/* The ring, drawn in the browser.
 *
 * The options come from the server (`POST /menu/resolve`, built by
 * apothecary/menu.py); this file only draws them and turns a press into a
 * choice. What it holds to is rad's "the menu addresses nine cells":
 *
 *     7 8 9        up-left     up    up-right
 *     4 5 6   =    left       BACK   right
 *     1 2 3        down-left  down   down-right
 *
 * Eight cells hold options, cell 5 holds none and backs out. The i-th option
 * of a ring sits in cell PLACEMENT[i], cardinals first, so a four-item ring is
 * at up, right, down and left. The ring on screen is a *rendering* of the
 * cells: eight fixed 45-degree compass wedges, up = cell 8, clockwise
 * 8 9 6 3 2 1 4 7. A wedge with nothing in it is drawn faint and cannot be
 * chosen.
 *
 * A wedge that cannot be chosen (`enabled` false) is drawn greyed, and says why
 * (`why`: for a machine's act, the server's own refusal, firmware/can.py): in its
 * title, and in words under the ring while it is lit -- by the pointer, an arrow,
 * or a digit, click or tap that chose it anyway, which does nothing, keeps the ring
 * where it is and hands the reason to the page (`onRefused`) for its status line.
 *
 * A digit chooses its cell from anywhere. The digits pressed to reach an
 * option through nested rings are its ADDRESS ("86" = cell 8, then cell 6),
 * and given the same context the same address always reaches the same option.
 * Every intent that leaves here carries its address, and the page writes the
 * same digits onto the buttons it already has, so the numbering is visible
 * where the control is.
 *
 * Letters typed while the ring is open search its whole tree (rad's "typing in an open
 * ring finds an item"): the results are written under the ring with the keys that reach
 * each, Tab completes, and Enter presses the result's digits as a hand would. Ctrl+Enter
 * (or Meta+Enter) hands the query's text to the page instead (`onAsk`): apothecary's key,
 * not rad's, which sends it to qmcp as an instruction (apothecary/instructions.py).
 *
 * Plain ES module, no build step; it imports keys.js, how a key is named and when a
 * shortcut may act, and can.js, how an address is told from a button's own tip. The
 * pure parts (angle to
 * slot, nearest cell in a direction, addresses) are exported so a test can
 * compare them with the Python resolver's; the same four are on
 * window.apothecaryRing.
 */

import { comboOf, matches, mayAct, pressCombo, typing } from "./keys.js";
import { ADDRESS_AT_END } from "./can.js";
import { viaRing } from "./format.js";

export const PLACEMENT = [8, 6, 2, 4, 9, 3, 1, 7];
export const COMPASS = [8, 9, 6, 3, 2, 1, 4, 7]; // compass slot (up, clockwise) -> cell
export const GEOMETRY = {
    startDeg: -90,
    clockwise: true,
    r0: 36,           // the hub: inside it a press backs out
    r1: 108,          // the outer edge of the wedges
    cancelScale: 1.35, // beyond r1 * this there is nothing to choose: cancel
    chordMs: 150,     // two arrows this close together are one corner
};
export const BACK = 5;

// Cell -> grid column and row, the only thing the arrow rule needs.
const CELL_XY = {
    7: [0, 0], 8: [1, 0], 9: [2, 0],
    4: [0, 1], 5: [1, 1], 6: [2, 1],
    1: [0, 2], 2: [1, 2], 3: [2, 2],
};
const DIRECTION = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };
const CORNER = { "up,left": 7, "left,up": 7, "up,right": 9, "right,up": 9,
                 "down,left": 1, "left,down": 1, "down,right": 3, "right,down": 3 };
const ARROW_KEYS = { ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right" };

// rad's polar rule, unchanged: item i is centred at startDeg + i * (360 / n).
export function angleToIndex(thetaDeg, n = 8) {
    const norm = ((((thetaDeg - GEOMETRY.startDeg) % 360) + 360) % 360);
    return Math.round(norm / (360 / n)) % n;
}

// Screen angle (0 = right, 90 = down, -90 = up) to the compass cell under it.
export function cellAtAngle(thetaDeg) {
    return COMPASS[angleToIndex(thetaDeg, 8)];
}

/* The nearest occupied cell in a direction. The exact rule, shared with
 * menu.py's nearest(): from cell c pressing direction d, a candidate is an
 * occupied cell k != c whose displacement from c has a positive dot product
 * with d; the best sits most squarely in the arrow's line -- least offset
 * across d, then least far along it, then the lowest number. Nothing in that
 * direction: stay. Nothing highlighted yet: the first arrow starts from the
 * centre.
 *
 * "Nearest in the direction" and not "walk the row": in a four-item ring the
 * corners are empty, and walking left from cell 8 reaches nothing. From 8,
 * Left reaches 4.
 */
export function nearest(from, direction, occupied) {
    const d = DIRECTION[direction];
    if (!d) return from ?? null;
    const c = from == null ? BACK : Number(from);
    const [cx, cy] = CELL_XY[c] || CELL_XY[BACK];
    let best = null;
    let bestScore = null;
    for (const raw of occupied || []) {
        const k = Number(raw);
        if (k === c || !CELL_XY[k] || k === BACK) continue;
        const [kx, ky] = CELL_XY[k];
        const dx = kx - cx, dy = ky - cy;
        const along = dx * d[0] + dy * d[1];
        if (along <= 0) continue;
        const across = Math.abs(dx * d[1]) + Math.abs(dy * d[0]);
        const score = [across, along, k];
        if (bestScore === null || score[0] < bestScore[0]
            || (score[0] === bestScore[0] && (score[1] < bestScore[1]
            || (score[1] === bestScore[1] && score[2] < bestScore[2])))) {
            best = k;
            bestScore = score;
        }
    }
    return best ?? (from ?? null);
}

// Give every option its cell (the server sends one; a stub might not) and
// carry the same down through its children.
export function withCells(options) {
    return (options || []).map((option, i) => ({
        ...option,
        cell: Number.isInteger(option.cell) ? option.cell : PLACEMENT[i],
        children: option.children ? withCells(option.children) : undefined,
    }));
}

// Every action a ring can produce, and the digits that reach it. The first
// time an action turns up wins, as every_action() in tests/ring_helpers.py does.
export function addresses(ring) {
    const found = {};
    const walk = (options, prefix) => {
        for (const option of withCells(options)) {
            const digits = prefix + option.cell;
            if (option.action && !(option.action in found)) found[option.action] = digits;
            if (option.children) walk(option.children, digits);
        }
    };
    walk(ring && ring.options, "");
    return found;
}

/* The address of one option: by the action it carries, or by a path of ids
 * (or labels) down through nested rings. Null when the ring has no such thing.
 */
export function addressOf(ring, target) {
    if (!ring) return null;
    if (!Array.isArray(target)) return addresses(ring)[target] ?? null;
    let options = withCells(ring.options);
    let digits = "";
    for (const step of target) {
        const option = options.find((o) => o.id === step || o.label === step);
        if (!option) return null;
        digits += option.cell;
        options = option.children || [];
    }
    return digits;
}

// ---------------------------------------------------------------------------
// Typing in an open ring (rad's DRAFT-typing-in-an-open-ring-finds-an-item)
// ---------------------------------------------------------------------------
//
// Letters typed while the ring is open search its whole tree. A result shows the keys
// that reach it -- the key that opened this ring, then its address -- and the page's own
// keys are found after the ring's options, each its own key. Tab completes the query to
// each result in turn; Enter presses the address from the root, as a hand would. The
// rules are menu.py's search and type_query, and rad's vectors hold both
// (tests/conformance/rad/vectors.json, its `search` suite).

export const SEARCH_SEP = " › ";
// Keys pressed on their own to change another: no key of the query's nor the ring's.
const SEARCH_MODIFIERS = new Set(["Shift", "Control", "Alt", "AltGraph", "Meta", "OS", "CapsLock", "Dead", "Unidentified", "Process"]);

/* A query's or a path's tokens, lower-cased: each run of letters and digits, and each
 * other character that is not a space on its own. "Jog › Y-" is jog › y -. */
export function tokens(text) {
    return String(text ?? "").toLowerCase().match(/[\p{L}\p{N}]+|[^\p{L}\p{N}\s]/gu) ?? [];
}
const holds = (want, have) => want.every((w) => have.some((t) => t.startsWith(w)));

/* Every option of the ring's tree the query matches, in rad's order: own label before
 * path, fewer keys, then the tree's order (an option before its children). Each result:
 * { id, label, path, address, action, enabled, why, hasChildren, own }. */
export function search(ring, query) {
    const want = tokens(query);
    if (!want.length || !ring) return [];
    const found = [];
    let order = 0;
    const walk = (options, labels, address) => {
        for (const option of withCells(options)) {
            const path = [...labels, option.label];
            const digits = address + option.cell;
            const at = order++;
            if (holds(want, tokens(path.join(SEARCH_SEP)))) {
                found.push({
                    id: option.id, label: option.label, path: path.join(SEARCH_SEP), address: digits,
                    action: option.action ?? null, enabled: option.enabled !== false, why: option.why ?? null,
                    hasChildren: !!option.children, own: holds(want, tokens(option.label)), at,
                });
            }
            if (option.children) walk(option.children, path, digits);
        }
    };
    walk(ring.options, [], "");
    found.sort((a, b) => (b.own - a.own) || (a.address.length - b.address.length) || (a.at - b.at));
    return found.map(({ at, ...result }) => result);
}

/* The page's own keys a query matches, after the ring's options: each { key, does, label }
 * (keys.js's name, what it does, and the key as a person reads it) found by what it does. */
export function searchShortcuts(shortcuts, query) {
    const want = tokens(query);
    if (!want.length) return [];
    return (shortcuts || []).filter((s) => holds(want, tokens(s.does))).map((s) => ({
        id: `key:${s.key}`, label: s.does, path: s.does, address: null, action: null,
        enabled: true, why: null, hasChildren: false, own: true, shortcut: s.key, keyLabel: s.label || s.key,
    }));
}

/* What a query finds: the ring's options, then the page's keys. */
export function found(ring, query, shortcuts = []) {
    return [...search(ring, query), ...searchShortcuts(shortcuts, query)];
}

/* The keys a result is reached by from a closed ring: the key that opens this ring
 * (`opener`, as a person reads it), then the address; a page key, itself. */
export function keysOf(result, opener = null) {
    if (result.shortcut) return result.keyLabel || result.shortcut;
    return [...(opener ? [opener] : []), ...String(result.address)].join(" ");
}

/* The query as shown: the text typed, or the path of the result Tab is on. */
export function queryText(ring, state, shortcuts = []) {
    if (state.pick == null) return state.typed;
    const results = found(ring, state.typed, shortcuts);
    return results.length ? results[state.pick % results.length].path : state.typed;
}

/* One key pressed in the open ring, read by the query: { state, text, passed, chosen }.
 * `state` is { typed, pick }; `passed`, that the key is the ring's and the query let it
 * go by; `chosen`, the result Enter chose. A key held with Ctrl, Alt or Meta arrives
 * named with it ("Ctrl+b") and is the ring's; a modifier alone changes nothing. */
export function typeQuery(ring, state, key, shortcuts = []) {
    const st = { typed: state?.typed ?? "", pick: state?.pick ?? null };
    const shown = queryText(ring, st, shortcuts);
    const out = (next, chosen = null, passed = false) => ({ state: next, text: queryText(ring, next, shortcuts), passed, chosen });
    const none = { typed: "", pick: null };
    if (SEARCH_MODIFIERS.has(key)) return out(st, null, true);
    if ([...key].length === 1 && key !== " " && !/^[0-9]$/.test(key)) return out({ typed: shown + key, pick: null });
    if (!shown) return out(none, null, true);
    if (key === " ") return out({ typed: `${shown} `, pick: null });
    if (key === "Backspace") return out({ typed: [...shown].slice(0, -1).join(""), pick: null });
    if (key === "Escape") return out(none);
    if (key === "Tab" || key === "Enter") {
        const results = found(ring, st.typed, shortcuts);
        if (!results.length) return out(st);
        if (key === "Tab") return out({ typed: st.typed, pick: st.pick == null ? 0 : (st.pick + 1) % results.length });
        return out(none, results[(st.pick ?? 0) % results.length]);
    }
    return out(none, null, true);
}

/* Write the address onto the page's own controls, where they already are.
 * `pairs` is [[element, action], ...]: an action, or a path of ids down to a cell
 * that opens a ring (a menu the control opens is that ring). One not on the ring takes
 * away an address written before, and leaves the element's own title. Ids and classes
 * are never touched. The address goes after the title (` · ⌗932`), or is the title
 * where there is none (`⌗77`); either is the page's, and can.js never keeps it as the
 * button's own tip (ADDRESS_AT_END).
 */
export function annotate(ring, pairs) {
    const map = addresses(ring);
    let count = 0;
    for (const [el, action] of pairs) {
        if (!el || !action) continue;
        const digits = Array.isArray(action) ? addressOf(ring, action) : map[action];
        const title = (el.title || "").replace(ADDRESS_AT_END, "");
        if (!digits) {
            delete el.dataset.address;
            if (el.title !== title) {
                if (title) el.title = title; else el.removeAttribute("title");
            }
            continue;
        }
        el.dataset.address = digits;
        el.title = title ? `${title} · ⌗${digits}` : `⌗${digits}`;
        count += 1;
    }
    return count;
}

/* `picture` is what the page knows about pictures and cameras where the ring
 * stands (apothecary/menu.py's PictureContext), or a promise of it; `can`, on the
 * canvas ring, what it knows would be refused now of Panels › Machine's acts, or a
 * promise of it; `selected`, on the canvas ring, the piece selected, by its path:
 * Panels › Part greys the cell of a window that does not apply to it. */
export async function resolveRing({ base = "", context, site, device, picture, sketch, can, machine, selected }) {
    const body = { context };
    if (machine) body.machine = machine;
    if (selected) body.selected = selected;
    if (site) body.site = site;
    if (device) body.device = device;
    if (sketch) body.sketch = sketch;
    const [told, answer] = await Promise.all([picture, can]);
    if (told) body.picture = told;
    if (answer) body.can = answer;
    const r = await fetch(`${base}/menu/resolve`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : r.statusText);
    return { title: data.title ?? null, options: withCells(data.options) };
}

// ---------------------------------------------------------------------------
// Drawing
// ---------------------------------------------------------------------------

// A greyed cell looks as a greyed button does (tokens.css: `button:disabled`): the whole
// of it -- wedge, rim, label, digit -- at this opacity, with the not-allowed cursor. It is
// seen over the ring's own ground, the page's background, never over what the ring is
// opened on, so neither a window's text nor a badge's card shows through a wedge.
export const GREYED_OPACITY = 0.45;

export const STYLE = `
.apothecary-ring { position: fixed; inset: 0; z-index: 1000; outline: none; touch-action: none; }
.apothecary-ring svg { position: absolute; overflow: visible; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }
.apothecary-ring .ground { fill: var(--bg, #141614); pointer-events: none; }
.apothecary-ring .wedge { fill: #2a2f2a; stroke: #0f120f; stroke-width: 1.5; cursor: pointer; }
.apothecary-ring .wedge.empty { fill: #1b1e1b; opacity: 0.35; cursor: default; }
.apothecary-ring .off { opacity: ${GREYED_OPACITY}; }
.apothecary-ring .wedge.disabled { cursor: not-allowed; }
.apothecary-ring .wedge[data-group] { fill: color-mix(in srgb, var(--group) 26%, #2a2f2a); }
.apothecary-ring .wedge.destructive { fill: #3a2020; }
.apothecary-ring .wedge.hot { fill: #4c6a4c; }
.apothecary-ring .wedge[data-group].hot { fill: color-mix(in srgb, var(--group) 50%, #2a2f2a); }
.apothecary-ring .wedge[data-colour] { fill: color-mix(in srgb, var(--group) 26%, #2a2f2a); }
.apothecary-ring .wedge[data-colour].hot { fill: color-mix(in srgb, var(--group) 50%, #2a2f2a); }
.apothecary-ring .wedge.destructive.hot { fill: #7a2a2a; }
.apothecary-ring .wedge.marked { fill: #23384a; stroke: #6fb3e8; }
.apothecary-ring .wedge.marked.hot { fill: #33557a; }
.apothecary-ring .wedge.armed, .apothecary-ring .wedge.armed.hot { fill: #8a3a1a; stroke: #ffb27a; }
.apothecary-ring .label.armed { fill: #ffe0c8; font-weight: 600; }
.apothecary-ring .rim { fill: var(--group); pointer-events: none; }
.apothecary-ring .hub { fill: #141614; stroke: #3a443a; stroke-width: 1.5; cursor: pointer; }
.apothecary-ring text { fill: #d8e0d8; pointer-events: none; user-select: none; }
.apothecary-ring .label { font-size: 12px; text-anchor: middle; }
.apothecary-ring .digit { font-size: 10px; fill: #b8a273; text-anchor: middle; }
.apothecary-ring .digit-key { fill: #222722; stroke: #4c4532; stroke-width: 1; pointer-events: none; }
.apothecary-ring .empty-digit { opacity: 0.35; }
.apothecary-ring .hub-digit { font-size: 11px; fill: #66746a; text-anchor: middle; }
.apothecary-ring .title { font-size: 10px; fill: #9aa89a; text-anchor: middle; }
.apothecary-ring .address { font-size: 10px; fill: #ffcc66; text-anchor: middle; }
.apothecary-ring .why { font-size: 11px; fill: #ffd9a0; text-anchor: middle; paint-order: stroke; stroke: #0f120f; stroke-width: 3px; stroke-linejoin: round; }
.apothecary-ring .query, .apothecary-ring .found { text-anchor: middle; paint-order: stroke; stroke: #0f120f; stroke-width: 3px; stroke-linejoin: round; }
.apothecary-ring .query { font-size: 12px; fill: #ffcc66; }
.apothecary-ring .ask { text-anchor: middle; paint-order: stroke; stroke: #0f120f; stroke-width: 3px; stroke-linejoin: round; font-size: 11px; font-style: italic; fill: #9aa89a; }
.apothecary-ring .found { font-size: 11px; fill: #b8c4b8; }
.apothecary-ring .found.hot { fill: #e8f0e8; font-weight: 600; }
.apothecary-ring .found .keys { fill: #ffcc66; }
`;

function ensureStyle() {
    if (document.getElementById("apothecary-ring-style")) return;
    const style = document.createElement("style");
    style.id = "apothecary-ring-style";
    style.textContent = STYLE;
    document.head.appendChild(style);
}

const rad = (deg) => (deg * Math.PI) / 180;
const polar = (r, deg) => [r * Math.cos(rad(deg)), r * Math.sin(rad(deg))];

// One annulus sector: the wedge for compass slot `slot`, 45 degrees wide.
function wedgePath(slot, r0, r1) {
    const centre = GEOMETRY.startDeg + slot * 45;
    const a0 = centre - 22.5, a1 = centre + 22.5;
    const [x0, y0] = polar(r0 + 3, a0), [x1, y1] = polar(r1, a0);
    const [x2, y2] = polar(r1, a1), [x3, y3] = polar(r0 + 3, a1);
    return `M${x0.toFixed(2)},${y0.toFixed(2)} L${x1.toFixed(2)},${y1.toFixed(2)} `
        + `A${r1},${r1} 0 0 1 ${x2.toFixed(2)},${y2.toFixed(2)} L${x3.toFixed(2)},${y3.toFixed(2)} `
        + `A${r0 + 3},${r0 + 3} 0 0 0 ${x0.toFixed(2)},${y0.toFixed(2)} Z`;
}

const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// What a wedge that cannot be chosen says of itself, in the Machine's buttons' words
// (can.js): "Disabled: <why>"; null for one that can be chosen.
export function refusalOf(option) {
    if (!option || option.enabled !== false) return null;
    return option.why ? `Disabled: ${option.why}` : "Disabled";
}

// The status line's words for a greyed wedge chosen anyway, as every refusal there is
// said (format.js viaRing): its label, its address, why.
export function refusedWords(option, address) {
    return `${viaRing(option.label, address)}: ${option.why || "it cannot be chosen here"}`;
}

// A reason in lines of at most `most` characters, broken at spaces, to be written under
// the ring. A word longer than a line is a line of its own.
const WHY_CHARS = 46, WHY_LINE_PX = 13, WHY_GAP_PX = 22;
// How far in from the screen's edge a label of the ring is kept.
const EDGE_PX = 4;
export function whyLines(text, most = WHY_CHARS) {
    const lines = [];
    for (const word of String(text).split(/\s+/).filter(Boolean)) {
        const last = lines.length ? lines[lines.length - 1] : null;
        if (last !== null && last.length + 1 + word.length <= most) lines[lines.length - 1] = `${last} ${word}`;
        else lines.push(word);
    }
    return lines;
}

// Where the hub's lines stand, by what it holds: its digit, the ring's title, the address
// so far. All inside the hub, clear of the digits on its rim (cell 2's under it).
function hubLines(title, address) {
    if (title && address) return { digit: -12, title: 2, address: 16 };
    if (title) return { digit: -6, title: 8, address: null };
    if (address) return { digit: -4, title: null, address: 10 };
    return { digit: 4, title: null, address: null };
}

/* The ring's picture, as SVG markup: its ground, its eight wedges, each with its digit and
 * label, the hub with the title and the address so far inside it. `highlight` is the cell
 * lit, `armed` one asked to be chosen again; a lit wedge that cannot be chosen has its
 * reason written under the ring, or over it when `below` is false (no room under it on
 * the screen). */
export function ringMarkup({ ring, highlight = null, armed: armedCell = null, address = "", below = true, query = null }) {
    const { r0, r1 } = GEOMETRY;
    const byCell = {};
    for (const option of ring.options) byCell[option.cell] = option;
    // The ring's own ground: what a faint or greyed wedge is seen over.
    const parts = [`<circle class="ground" r="${r1 + 1}"></circle>`];
    for (let slot = 0; slot < 8; slot++) {
        const cell = COMPASS[slot];
        const option = byCell[cell];
        const centre = GEOMETRY.startDeg + slot * 45;
        // The cell's digit at the inner end of its spoke, by the hub, on a key of
        // its own; its label further out, clear of it -- on the two level spokes
        // begun just past the key and running outward, where a centred label would
        // reach back over it.
        const [dx, dy] = polar(r0 + 14, centre);
        const level = Math.abs(Math.cos(rad(centre))) > 0.9;
        const [lx, ly] = polar(level ? r0 + 29 : r0 + (r1 - r0) * 0.61, centre);
        const anchor = level ? ` style="text-anchor: ${Math.cos(rad(centre)) > 0 ? "start" : "end"}"` : "";
        const cls = ["wedge"];
        if (!option) cls.push("empty");
        else {
            if (option.enabled === false) cls.push("disabled");
            if (option.destructive) cls.push("destructive");
            if (option.marked) cls.push("marked");  // the one chosen elsewhere (a picture chosen in Pictures)
            if (highlight === cell) cls.push("hot");
            if (armedCell === cell) cls.push("armed");
        }
        const armed = option && armedCell === cell;
        const label = option ? (option.marked ? "• " : "") + esc(option.label) + (option.children ? " ›" : "") : "";
        const refusal = refusalOf(option);
        // A cell that cannot be undone, chosen once, says what choosing it again does.
        const words = armed
            ? `<text class="label armed"${anchor} x="${lx.toFixed(1)}" y="${(ly - 2).toFixed(1)}">again to<tspan x="${lx.toFixed(1)}" dy="13">${esc(option.label.toLowerCase())}</tspan></text>`
            : `<text class="label"${anchor} x="${lx.toFixed(1)}" y="${(ly + 4).toFixed(1)}">${label}</text>`;
        parts.push(
            // A cell that cannot be chosen is greyed whole (GREYED_OPACITY).
            (refusal ? `<g class="off">` : "")
            + `<path id="ring-cell-${cell}" class="${cls.join(" ")}" data-cell="${cell}" role="menuitem"`
            + (option && option.group ? ` data-group="${esc(option.group)}"` : "")
            + (option && option.colour ? ` data-colour="${esc(option.colour)}" style="--group: ${esc(option.colour)}"` : "")
            + ` aria-label="${option ? esc(armed ? `again to ${option.label.toLowerCase()}` : option.label) : "empty"}"`
            + (option && option.marked ? ' aria-current="true"' : "")
            + `${option && !refusal ? "" : ' aria-disabled="true"'} d="${wedgePath(slot, r0, r1)}">`
            // Why it cannot be chosen, where a pointer resting on it is told.
            + (refusal ? `<title>${esc(refusal)}</title>` : "")
            + `</path>`
            // Whose it is: tinted with its group's colour, the colour itself along its outer edge (tokens.css).
            + (option && option.group ? `<path class="rim" data-group="${esc(option.group)}" d="${wedgePath(slot, r1 - 4, r1)}"></path>` : "")
            // A layer's cell: the colour the world draws that layer in (apothecary/layer_colours.py).
            + (option && option.colour ? `<path class="rim" style="--group: ${esc(option.colour)}" d="${wedgePath(slot, r1 - 4, r1)}"></path>` : "")
            + (option ? words : "")
            + `<circle class="digit-key${option ? "" : " empty-digit"}" cx="${dx.toFixed(1)}" cy="${dy.toFixed(1)}" r="8.5"></circle>`
            + `<text class="digit${option ? "" : " empty-digit"}" x="${dx.toFixed(1)}" y="${(dy + 4).toFixed(1)}">${cell}</text>`
            + (refusal ? `</g>` : "")
        );
    }
    const title = ring.title || "";
    const at = hubLines(title, address);
    parts.push(
        `<circle class="hub" data-cell="5" r="${r0}"></circle>`
        + `<text class="hub-digit" x="0" y="${at.digit}">5</text>`
        + (title ? `<text class="title" x="0" y="${at.title}">${esc(title)}</text>` : "")
        + (address ? `<text class="address" x="0" y="${at.address}">⌗${address}</text>` : "")
    );
    // The lit wedge's reason, in words under the ring (over it near the screen's foot):
    // what a title cannot show a finger.
    const lit = highlight != null ? refusalOf(byCell[highlight]) : null;
    const whyCount = lit ? whyLines(lit).length : 0;
    if (lit) {
        const lines = whyLines(lit);
        const y = below ? r1 + WHY_GAP_PX : -(r1 + WHY_GAP_PX) - (lines.length - 1) * WHY_LINE_PX;
        parts.push(
            `<text class="why" x="0" y="${y.toFixed(1)}">`
            + lines.map((line, i) => `<tspan x="0"${i ? ` dy="${WHY_LINE_PX}"` : ""}>${esc(line)}</tspan>`).join("")
            + `</text>`
        );
    }
    if (query && query.text) parts.push(queryMarkup(query, below, whyCount));
    return parts.join("");
}

// How many of a query's results are written under the ring.
export const RESULTS_SHOWN = 5;
const FOUND_LINE_PX = 15;

/* Which of `count` results are written, as [first, end): the first RESULTS_SHOWN, and
 * once Tab is past them the ones that end at the result it is on, so that one is shown. */
export function shownResults(count, pick = null) {
    const on = count && pick != null ? pick % count : 0;
    const first = Math.min(Math.max(0, on - RESULTS_SHOWN + 1), Math.max(0, count - RESULTS_SHOWN));
    return [first, Math.min(count, first + RESULTS_SHOWN)];
}

/* The query typed in the ring and its first results, each with the keys that reach it,
 * under the ring (over it near the screen's foot), past a lit wedge's reason. Listed,
 * never seated: the wedges are what they are without a query. The result Tab is on, or
 * the first, is the one Enter presses; a greyed one is drawn off, its reason said when
 * it is pressed, as its wedge's is. */
function queryMarkup({ text, results, pick, ask = null }, below, whyCount) {
    const { r1 } = GEOMETRY;
    const found = Math.max(1, Math.min(results.length, RESULTS_SHOWN));
    const lines = 1 + found + (ask ? 1 : 0);
    const gap = WHY_GAP_PX + (whyCount ? whyCount * WHY_LINE_PX + 6 : 0);
    const top = below ? r1 + gap : -(r1 + gap) - (lines - 1) * FOUND_LINE_PX;
    const on = results.length ? (pick ?? 0) % results.length : -1;
    const out = [`<text class="query" x="0" y="${top.toFixed(1)}">⌕ ${esc(text)}</text>`];
    if (!results.length) out.push(`<text class="found off" x="0" y="${(top + FOUND_LINE_PX).toFixed(1)}">nothing found</text>`);
    const [first, end] = shownResults(results.length, pick);
    results.slice(first, end).forEach((r, at) => {
        const i = first + at;
        const cls = ["found"];
        if (i === on) cls.push("hot");
        if (!r.enabled) cls.push("off");
        out.push(
            `<text class="${cls.join(" ")}" data-found="${esc(r.id)}" x="0" y="${(top + FOUND_LINE_PX * (at + 1)).toFixed(1)}">`
            + `${esc(r.path)}  <tspan class="keys">${esc(r.keys)}</tspan>`
            + `</text>`
        );
    });
    // The page's own key for the text, after the results: what Ctrl+Enter does with it.
    if (ask) out.push(`<text class="ask" x="0" y="${(top + FOUND_LINE_PX * (found + 1)).toFixed(1)}">${esc(ask)}</text>`);
    return out.join("");
}

// ---------------------------------------------------------------------------
// The ring itself: one open at a time
// ---------------------------------------------------------------------------

let current = null;

export function isOpen() {
    return current !== null;
}

export function close() {
    if (current) current.close(false);
}

/* Open the ring. Resolves the options from the server, draws them at `at`
 * (or the viewport's centre), and calls onIntent once when something is
 * chosen; onRefused each time a greyed wedge is chosen anyway (with what to
 * say: RingInstance.refuse); onClose when it goes away for any reason. With `into`, the id or
 * label of an option with children, the ring opens entered down to it, as if
 * its digits had been pressed. `again()`, the page's, says what it knows now of what
 * the ring was told about refusals ({ device } or { can }, or a promise of it): asked
 * whenever the page applies a new answer while the ring is open (regreyAll).
 */
export async function openRing({ base = "", context, site, device, picture, sketch, can, machine = null, selected = null, again = null, at = null, into = null, opener = null, shortcuts = [], onIntent, onRefused, onSearched, onAsk = null, ask = null, onClose }) {
    close();
    const [toldPicture, toldCan] = await Promise.all([picture, can]);
    const ring = await resolveRing({ base, context, site, device, picture: toldPicture, sketch, can: toldCan, machine, selected });
    if (current) current.close(false); // somebody opened another while we fetched
    const told = { base, context, site, device, picture: toldPicture, sketch, can: toldCan, machine, selected };
    const instance = new RingInstance({ ring, told, again, at, opener, shortcuts, onIntent, onRefused, onSearched, onAsk, ask, onClose });
    current = instance;
    instance.mount();
    if (into) instance.enter(into);
    return instance;
}

// The open ring's cells greyed again from what the page knows now: called by the page, or
// heard from can.js each time it applies an answer (`apothecary:can`), and from a board's
// news (`apothecary:board`). Asked at most once a frame; nothing is resolved again unless
// what the page knows has changed.
let regreyAsked = false;
export function regreyAll() {
    if (!current || regreyAsked) return;
    regreyAsked = true;
    const later = typeof requestAnimationFrame === "function" ? requestAnimationFrame : (f) => setTimeout(f, 0);
    later(() => {
        regreyAsked = false;
        if (current) current.regrey();
    });
}

class RingInstance {
    constructor({ ring, told, again, at, opener = null, shortcuts = [], onIntent, onRefused, onSearched = null, onAsk = null, ask = null, onClose }) {
        this.root = ring;
        this.told = told;
        this.again = again;
        this.regreys = 0;
        this.asking = null; // what a regrey is resolving the ring for, until its answer lands
        this.context = told.context;
        this.site = told.site;
        this.device = told.device;
        this.at = at;
        this.onIntent = onIntent;
        this.onRefused = onRefused;
        this.onClose = onClose;
        this.onSearched = onSearched;
        // The query's text handed to the page on Ctrl+Enter, and the line saying so under
        // the results (null: no such line, and Ctrl+Enter does nothing).
        this.onAsk = onAsk;
        this.ask = onAsk ? ask : null;
        // Typing in the ring: the query, the key that opened this ring (as a person reads
        // it) and the page's own keys, found after the ring's options; `searched` is the
        // keys of the result Enter pressed, until the ring closes, at its address.
        this.query = { typed: "", pick: null };
        this.opener = opener;
        this.shortcuts = shortcuts || [];
        this.searched = null;
        this.stack = [{ ring, digit: "" }]; // the rings entered so far, top last
        this.address = "";
        this.highlight = null;
        this.lastArrow = null;
        this.armed = null; // a cell chosen once that asks to be chosen again
        this.previousFocus = document.activeElement;
        this.done = false;
    }

    get ring() { return this.stack[this.stack.length - 1].ring; }
    get byCell() {
        const map = {};
        for (const option of this.ring.options) map[option.cell] = option;
        return map;
    }
    get occupied() { return this.ring.options.map((o) => o.cell); }

    mount() {
        ensureStyle();
        const rc = GEOMETRY.r1 * GEOMETRY.cancelScale;
        const size = Math.ceil(rc * 2 + 8);
        const pad = GEOMETRY.r1 + 8;
        // Where the ring is asked to open, shifted inward so the whole ring is
        // on screen; never shrunk.
        const want = this.at || { x: window.innerWidth / 2, y: window.innerHeight / 2 };
        this.cx = Math.min(Math.max(want.x, pad), Math.max(pad, window.innerWidth - pad));
        this.cy = Math.min(Math.max(want.y, pad), Math.max(pad, window.innerHeight - pad));

        const el = document.createElement("div");
        el.className = "apothecary-ring";
        el.id = "ring-overlay";
        el.tabIndex = -1;
        el.setAttribute("role", "menu");
        this.size = size;
        el.innerHTML = `<svg id="ring-svg" width="${size}" height="${size}" viewBox="${-size / 2} ${-size / 2} ${size} ${size}" style="left:${this.cx - size / 2}px;top:${this.cy - size / 2}px"></svg>`;
        this.el = el;
        this.svg = el.firstElementChild;
        document.body.appendChild(el);
        this.draw();

        this.onMove = (e) => this.pointerMove(e);
        this.onDown = (e) => this.pointerDown(e);
        this.onKey = (e) => this.keyDown(e);
        this.onMenu = (e) => e.preventDefault();
        el.addEventListener("pointermove", this.onMove);
        el.addEventListener("pointerdown", this.onDown);
        el.addEventListener("contextmenu", this.onMenu);
        window.addEventListener("keydown", this.onKey, true);
        el.focus({ preventScroll: true });
    }

    draw() {
        // A lit wedge's reason goes under the ring, or over it where the screen ends first.
        const below = this.cy + GEOMETRY.r1 + WHY_GAP_PX + 3 * WHY_LINE_PX <= window.innerHeight;
        this.svg.innerHTML = ringMarkup({ ring: this.ring, highlight: this.highlight, armed: this.armed, address: this.address, below, query: this.queryView() });
        this.keepOnScreen();
        if (this.highlight != null) this.el.setAttribute("aria-activedescendant", `ring-cell-${this.highlight}`);
        else this.el.removeAttribute("aria-activedescendant");
    }

    /* Every label on the screen, whole: a ring whose labels an edge would cut is moved in
     * from that edge, never shrunk (a label on a level spoke runs out past the wedges, and
     * a ring of longer labels can be entered from one that fitted); a reason written under
     * it is moved along its line. Measured as drawn, since a label's width is the font's. */
    keepOnScreen() {
        const w = window.innerWidth, h = window.innerHeight, m = EDGE_PX;
        const inside = (lo, hi, size) => (lo < m ? m - lo : hi > size - m ? Math.max(m - lo, size - m - hi) : 0);
        let box = null;
        for (const el of this.svg.querySelectorAll(".ground, .label")) {
            const r = el.getBoundingClientRect();
            if (!r.width && !r.height) continue;
            box = box
                ? { left: Math.min(box.left, r.left), right: Math.max(box.right, r.right), top: Math.min(box.top, r.top), bottom: Math.max(box.bottom, r.bottom) }
                : { left: r.left, right: r.right, top: r.top, bottom: r.bottom };
        }
        const dx = box ? inside(box.left, box.right, w) : 0, dy = box ? inside(box.top, box.bottom, h) : 0;
        if (dx || dy) {
            this.cx += dx;
            this.cy += dy;
            this.svg.style.left = `${this.cx - this.size / 2}px`;
            this.svg.style.top = `${this.cy - this.size / 2}px`;
        }
        const why = this.svg.querySelector(".why");
        if (why) {
            const r = why.getBoundingClientRect();
            const along = inside(r.left, r.right, w);
            if (along) for (const line of why.querySelectorAll("tspan")) line.setAttribute("x", along.toFixed(1));
        }
    }

    /* The query as drawn: its text, and what it finds with the keys that reach each. */
    queryView() {
        if (!this.query.typed) return null;
        const results = found(this.root, this.query.typed, this.shortcuts).map((r) => ({ ...r, keys: keysOf(r, this.opener) }));
        return { text: queryText(this.root, this.query, this.shortcuts), results, pick: this.query.pick, ask: this.ask };
    }

    /* A key read by the query first: true when it took the key. One it lets go by is the
     * ring's, as it was, and a query let go is taken off the ring. */
    readQuery(key, e) {
        const had = this.query.typed;
        const read = typeQuery(this.root, this.query, key, this.shortcuts);
        this.query = read.state;
        if (read.passed) {
            if (had) this.draw();
            return false;
        }
        e.preventDefault();
        if (read.chosen) this.choose(read.chosen);
        else this.draw();
        return true;
    }

    /* Enter on a result: its address pressed from the root, one cell at a time, as a hand
     * would -- a submenu entered and the ring left open there, a leaf chosen, a greyed one
     * refused, one asked twice asking; a page key pressed as that key, the ring closed
     * first. The keys that would have done it are said after (onSearched, and the intent's
     * `searched`). */
    choose(result) {
        const keys = keysOf(result, this.opener);
        if (result.shortcut) {
            this.close(false);
            // The page presses it, so it can tell what the key said from what was said before.
            const press = () => pressCombo(result.shortcut);
            if (this.onSearched) this.onSearched({ label: result.label, keys, shortcut: result.shortcut, press });
            else press();
            return;
        }
        this.searched = { keys, address: result.address };
        while (this.stack.length > 1) this.back();
        this.highlight = null;
        const digits = String(result.address);
        for (let i = 0; i < digits.length; i++) {
            if (this.done) return;
            const depth = this.stack.length;
            this.commit(Number(digits[i]));
            // A ring on the way that would not open (greyed, its reason now under the ring):
            // the walk stops there, as a hand would, rather than press the rest elsewhere.
            if (!this.done && i < digits.length - 1 && this.stack.length === depth) break;
        }
        if (this.done) return;
        this.draw();
        // Still open: a ring entered, a cell asking to be chosen again, a greyed one refused.
        if (result.hasChildren && this.onSearched) this.onSearched({ label: result.label, keys, entered: true });
    }

    setHighlight(cell) {
        if (cell === this.highlight) return;
        this.highlight = cell;
        this.draw();
    }

    // Pointer position relative to the hub, as rad measures it.
    polarOf(e) {
        const dx = e.clientX - this.cx, dy = e.clientY - this.cy;
        return { r: Math.hypot(dx, dy), theta: (Math.atan2(dy, dx) * 180) / Math.PI };
    }

    pointerMove(e) {
        const { r, theta } = this.polarOf(e);
        if (r <= GEOMETRY.r0 || r > GEOMETRY.r1 * GEOMETRY.cancelScale) { this.setHighlight(null); return; }
        const cell = cellAtAngle(theta);
        this.setHighlight(this.byCell[cell] ? cell : null);
    }

    pointerDown(e) {
        if (e.button !== 0) { e.preventDefault(); return; }
        e.preventDefault();
        const { r, theta } = this.polarOf(e);
        if (r <= GEOMETRY.r0) { this.back(); return; }
        if (r > GEOMETRY.r1 * GEOMETRY.cancelScale) { this.close(false); return; }
        const cell = cellAtAngle(theta);
        if (this.byCell[cell]) this.commit(cell);
    }

    keyDown(e) {
        if (this.done) return;
        // Nothing else on the page sees a key while the ring is up: the viewer
        // steps out on Backspace, and here Backspace is the hub.
        e.stopImmediatePropagation();
        // Ctrl+Enter (Meta+Enter): the query's text, as shown, handed to the page and the ring
        // closed. The page's key, read before the query, so rad's typeQuery is as it was; with
        // no query, or no page to take it, it does nothing -- never Enter on the lit wedge.
        if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && !e.altKey && !e.isComposing) {
            e.preventDefault();
            const text = this.query.typed ? queryText(this.root, this.query, this.shortcuts).trim() : "";
            if (!text || !this.onAsk) return;
            const ask = this.onAsk;
            this.close(false);
            ask({ text });
            return;
        }
        // The query reads the key first; a key held with Ctrl, Alt or Meta reaches it named
        // with them, and is never the query's.
        const held = e.ctrlKey || e.altKey || e.metaKey;
        if (!e.isComposing && this.readQuery(held ? comboOf(e) || e.key : e.key, e)) return;
        const key = e.key;
        if (/^[1-9]$/.test(key)) {
            e.preventDefault();
            const cell = Number(key);
            if (cell === BACK) this.back();
            else if (this.byCell[cell]) this.commit(cell);
            return;
        }
        if (key in ARROW_KEYS) {
            e.preventDefault();
            this.arrow(ARROW_KEYS[key]);
            return;
        }
        if (key === "Backspace") { e.preventDefault(); this.back(); return; }
        if (key === "Escape") { e.preventDefault(); this.close(false); return; }
        if (key === "Enter" || key === " ") {
            e.preventDefault();
            if (this.highlight != null && this.byCell[this.highlight]) this.commit(this.highlight);
        }
    }

    // An arrow moves to the nearest occupied cell that way. Two arrows at
    // right angles inside the chord window are the corner between them --
    // a shortcut over walking there, never the only route.
    arrow(direction) {
        const now = performance.now();
        const last = this.lastArrow;
        if (last && now - last.t <= GEOMETRY.chordMs) {
            const corner = CORNER[`${last.direction},${direction}`];
            if (corner && this.byCell[corner]) {
                this.lastArrow = null;
                this.setHighlight(corner);
                return;
            }
        }
        this.lastArrow = { direction, t: now };
        this.setHighlight(nearest(this.highlight, direction, this.occupied));
    }

    commit(cell) {
        const option = this.byCell[cell];
        if (!option) return;
        if (option.enabled === false) { this.refuse(cell, option); return; }
        // Not undoable: chosen once it asks, its wedge saying "again to ..."; chosen
        // again, it is done. Choosing any other cell lets the question go.
        if (option.twice && this.armed !== cell) {
            this.armed = cell;
            this.highlight = cell;
            this.draw();
            return;
        }
        this.armed = null;
        this.address += String(cell);
        if (option.children) {
            this.stack.push({ ring: { title: option.label, options: option.children }, digit: String(cell) });
            this.highlight = null;
            this.lastArrow = null;
            this.draw();
            return;
        }
        const intent = {
            action: option.action,
            option_id: option.id,
            address: this.address,
            // Chosen by a search, at the address it pressed: the keys that would have done it.
            searched: this.searched && this.searched.address === this.address ? this.searched.keys : null,
            context: this.context,
            label: option.label,
            confirmed: !!option.twice, // asked twice, in the ring itself
            site: this.site,
            device: this.device,
            at: { x: this.cx, y: this.cy }, // where the ring stood, for one that follows from it
        };
        this.close(true);
        window.dispatchEvent(new CustomEvent("apothecary:intent", { detail: intent }));
        if (this.onIntent) this.onIntent(intent);
    }

    /* A greyed wedge chosen anyway -- its digit, a click, a tap: nothing is done and the
     * ring stays where it is, the wedge lit so its reason is written under the ring, and
     * the reason is handed to the page (`onRefused`, and an `apothecary:refused` event)
     * to say as a refused verb is said. */
    refuse(cell, option) {
        this.armed = null;
        this.highlight = cell;
        this.draw();
        const address = this.address + String(cell);
        const refusal = {
            action: option.action, option_id: option.id, address, label: option.label,
            why: option.why || null, said: refusedWords(option, address),
            context: this.context, site: this.site, device: this.device,
        };
        window.dispatchEvent(new CustomEvent("apothecary:refused", { detail: refusal }));
        if (this.onRefused) this.onRefused(refusal);
    }

    /* Down to the option `target` names -- an id or a label, wherever it is in
     * this ring's tree -- as if its digits had been pressed from the top: the
     * ring then shows that option's children, and the address so far is theirs.
     * False, and nothing pressed, when there is no such option or it is a leaf.
     */
    enter(target) {
        const find = (options, trail) => {
            for (const option of options) {
                const here = [...trail, option];
                if (option.id === target || option.label === target) return option.children ? here : null;
                const deeper = option.children ? find(option.children, here) : null;
                if (deeper) return deeper;
            }
            return null;
        };
        const path = find(this.root.options, []);
        if (!path) return false;
        while (this.stack.length > 1) this.back();
        for (const option of path) this.commit(option.cell);
        return true;
    }

    /* Greyed again from what the page knows now (`again`): resolved anew when that has
     * changed since the ring was told, and the rings entered walked down again by the
     * same digits, so the ring stays where it is -- a greyed cell keeps its seat, and an
     * Arm that is a Disarm now is in the same cell. A ring whose cell entered is gone is
     * left at the deepest one still there; a lit or armed cell that cannot be chosen now
     * is let go. An answer still on its way when the page knows something newer -- the
     * latch let go and taken again before it comes -- is dropped when it lands. */
    async regrey() {
        if (!this.again || this.done) return;
        let fresh;
        try { fresh = await this.again(); } catch (e) { return; }
        if (!fresh || this.done) return;
        const keys = Object.keys(fresh);
        const said = (from) => JSON.stringify(keys.map((k) => from[k] ?? null));
        if (this.asking && said(fresh) === said(this.asking)) return;
        const asked = ++this.regreys;
        this.asking = null;
        if (said(fresh) === said(this.told)) return;
        this.asking = fresh;
        let root;
        try { root = await resolveRing({ ...this.told, ...fresh }); } catch (e) {
            if (asked === this.regreys) this.asking = null;
            return;
        }
        if (this.done || asked !== this.regreys) return;
        this.asking = null;
        Object.assign(this.told, fresh);
        this.device = this.told.device;
        this.root = root;
        const stack = [{ ring: root, digit: "" }];
        for (const level of this.stack.slice(1)) {
            const holder = stack[stack.length - 1].ring.options.find((o) => String(o.cell) === level.digit);
            if (!holder || !holder.children) break;
            stack.push({ ring: { title: holder.label, options: holder.children }, digit: level.digit });
        }
        this.stack = stack;
        this.address = stack.map((level) => level.digit).join("");
        const here = this.byCell;
        if (this.highlight != null && !here[this.highlight]) this.highlight = null;
        if (this.armed != null && (!here[this.armed] || here[this.armed].enabled === false)) this.armed = null;
        this.draw();
    }

    // One level out; at the top, away.
    back() {
        if (this.stack.length <= 1) { this.close(false); return; }
        this.armed = null;
        this.stack.pop();
        this.address = this.address.slice(0, -1);
        this.highlight = null;
        this.lastArrow = null;
        this.draw();
    }

    close(committed) {
        if (this.done) return;
        this.done = true;
        window.removeEventListener("keydown", this.onKey, true);
        this.el.remove();
        if (current === this) current = null;
        const previous = this.previousFocus;
        if (previous && previous.isConnected && typeof previous.focus === "function") {
            try { previous.focus({ preventScroll: true }); } catch (e) { /* gone */ }
        }
        if (this.onClose) this.onClose(committed);
    }
}

// ---------------------------------------------------------------------------
// The invokers: the right button with a modifier, a long press, two keys, a button
// ---------------------------------------------------------------------------

// The modifiers a right-click can be held with to open the ring, by the name a
// person chooses them by, and the event's flag for each.
export const MODIFIERS = { ctrl: "ctrlKey", alt: "altKey", shift: "shiftKey", meta: "metaKey" };
export { comboOf };

const STILL_PX = 4;       // a press let go within this of where it was pressed is still
const LONG_PRESS_MS = 500; // a still touch held this long is the ring
const MAC = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || "");

/* Bind the ways in. `whatFor(event, { opening, canvas })` is the page's: given a
 * pointer event (or null for a key and the button) it says what the ring opens on
 * -- {context, site, device, at} -- or null where the spot is the browser's.
 * Asked with `opening` false it only says whose the spot is: "world" (the canvas,
 * a badge: the browser's menu never shows there, and a plain right-click is the
 * camera's), "page" (a Contents row, a Machine: a plain right-click is the
 * browser's), or null. With `canvas` it answers the canvas ring, whatever is
 * selected.
 *
 * The ring opens at the pointer on a still press and release of the right button
 * held with `modifier` (ctrl, alt, shift or meta; on macOS Ctrl+click is a
 * right-click), heard before anything under it -- the view's controls never see
 * the press, so it never turns the view -- and by touch on a still long press, in
 * the world and on a row. Pressed elsewhere, or moved, it opens nothing. `key`
 * opens the ring on the selection and `canvasKey` the canvas ring, each a shortcut
 * as keys.js names one, matched by the key or its position, and never while the
 * focus takes the key (keys.js's mayAct). `onRefused(refusal)` is told of a greyed
 * wedge chosen anyway, to say why. `onAsk({ text })` is handed the query's text on
 * Ctrl+Enter (Meta+Enter), the ring closed first, and `ask()` is the line written under
 * the results saying so, or null for none. `onResolved(ring, spec)` fires after
 * every resolve, for annotating the page. The keys and the modifier change at once
 * with `configure({ key, canvasKey, modifier })`. A spec's `again()` says what the page
 * knows now of what the ring was told; while the ring is open, each answer the page
 * applies (can.js's `apothecary:can`) and each board's news (`apothecary:board`) greys
 * it again from that (RingInstance.regrey).
 */
export function installRing({ base = "", whatFor, onIntent, onRefused, onSearched, onAsk = null, ask = () => null, onResolved, onError, button = "#ring-open", key = "m", canvasKey = "Shift+m", modifier = "ctrl", shortcuts = () => [], keyLabel = (combo) => combo }) {
    const bound = { key, canvasKey, modifier: MODIFIERS[modifier] ? modifier : "ctrl" };
    /* The key that opens the ring a spec opens, as a person reads it: the one it was opened
     * by, else Shift+M's for the canvas ring and m's for a piece's (opening one on a piece
     * selects it); none for a ring no key opens alone (a Machine's, by the pointer). */
    const openerOf = (spec) => {
        const how = spec.opener ?? (spec.context.pointing === "canvas" ? "canvas" : spec.context.pointing === "node" ? "key" : null);
        return how === "canvas" ? keyLabel(bound.canvasKey) : how === "key" ? keyLabel(bound.key) : null;
    };
    const open = async (spec, at) => {
        if (!spec) return null;
        try {
            const instance = await openRing({
                base,
                context: spec.context,
                site: spec.site,
                device: spec.device,
                picture: spec.picture,
                sketch: spec.sketch,
                can: spec.can,
                machine: spec.machine,
                selected: spec.selected,
                again: spec.again ?? null,
                at: at ?? spec.at ?? null,
                into: spec.into ?? null,
                opener: openerOf(spec),
                shortcuts: typeof shortcuts === "function" ? shortcuts() : shortcuts,
                onIntent,
                onRefused,
                onSearched,
                onAsk,
                ask: typeof ask === "function" ? ask() : ask,
                onClose: spec.onClose,
            });
            if (onResolved) onResolved(instance.root, spec);
            return instance;
        } catch (err) {
            if (onError) onError(err); else console.error(err);
            return null;
        }
    };
    const middle = () => ({ x: window.innerWidth / 2, y: window.innerHeight / 2 });
    // A spec opened by a key says which, so its results' keys start from that key.
    const byKey = (spec, how) => (spec ? { ...spec, opener: how } : null);
    const fromKeyboard = () => open(byKey(whatFor(null), "key"), middle());

    window.addEventListener("apothecary:can", regreyAll);
    window.addEventListener("apothecary:board", regreyAll);

    window.addEventListener("keydown", (e) => {
        if (isOpen() || !mayAct(e)) return;
        const canvas = matches(e, bound.canvasKey);
        if (!canvas && !matches(e, bound.key)) return;
        e.preventDefault();
        open(byKey(whatFor(null, { canvas }), canvas ? "canvas" : "key"), middle());
    });

    // The ring's press: the right button held with the modifier (or, on macOS, Ctrl
    // and the left button), on a spot of the page's; a touch, in the world or on a row.
    const held = (e) => !!e[MODIFIERS[bound.modifier]];
    function ringPress(e) {
        if (e.pointerType === "touch") return e.isPrimary ? "touch" : null;
        if (!held(e)) return null;
        if (e.button === 2) return "click";
        if (e.button === 0 && MAC && bound.modifier === "ctrl") return "click";
        return null;
    }
    let pressed = null;
    // How far a press has gone: one that wandered and came back is a drag, not a click.
    const moved = (e, p) => Math.max(p.far || 0, Math.hypot(e.clientX - p.x, e.clientY - p.y)) > STILL_PX;
    const letGo = () => { if (pressed && pressed.timer) clearTimeout(pressed.timer); pressed = null; };
    document.addEventListener("pointerdown", (e) => {
        letGo();
        if (isOpen()) return;
        const kind = ringPress(e);
        if (!kind) return;
        const spot = whatFor(e, { opening: false });
        if (!spot) return;
        if (kind === "touch") {
            // A touch is the view's until it has stood still long enough; a Machine's
            // text is the browser's to select.
            if (spot !== "world" && !e.target.closest(".contents-item")) return;
            pressed = { kind, id: e.pointerId, x: e.clientX, y: e.clientY, event: e, fired: false };
            const p = pressed;
            p.timer = setTimeout(() => {
                if (pressed !== p) return;
                p.fired = true;
                open(whatFor(p.event), { x: p.x, y: p.y });
            }, LONG_PRESS_MS);
            return;
        }
        // Heard first, so the view's controls never take it for a turn.
        e.preventDefault();
        e.stopImmediatePropagation();
        pressed = { kind, id: e.pointerId, x: e.clientX, y: e.clientY, event: e };
    }, true);
    document.addEventListener("pointermove", (e) => {
        if (!pressed || e.pointerId !== pressed.id) return;
        pressed.far = Math.max(pressed.far || 0, Math.hypot(e.clientX - pressed.x, e.clientY - pressed.y));
        if (pressed.kind === "touch" && !pressed.fired && moved(e, pressed)) letGo();
    }, true);
    document.addEventListener("pointerup", (e) => {
        if (!pressed || e.pointerId !== pressed.id) return;
        const p = pressed;
        pressed = null;
        if (p.timer) clearTimeout(p.timer);
        if (p.kind === "touch") {
            // The ring opened under the finger: lifting it is no tap.
            if (p.fired) { e.preventDefault(); e.stopImmediatePropagation(); }
            return;
        }
        e.stopImmediatePropagation();
        if (moved(e, p)) return;
        open(whatFor(p.event), { x: p.x, y: p.y });
    }, true);
    document.addEventListener("pointercancel", () => letGo(), true);
    // The browser's own menu: never over the world, nor where the ring was asked for
    // (the modifier held, or a long press under way); anywhere else it is the browser's.
    document.addEventListener("contextmenu", (e) => {
        if (isOpen()) { e.preventDefault(); return; }
        if (typing(e.target)) return;
        const spot = whatFor(e, { opening: false });
        if (!spot) return;
        if (spot === "world" || held(e) || (MAC && bound.modifier === "ctrl" && e.ctrlKey) || (pressed && pressed.kind === "touch")) e.preventDefault();
    });
    const btn = typeof button === "string" ? document.querySelector(button) : button;
    if (btn) btn.addEventListener("click", () => { if (isOpen()) close(); else fromKeyboard(); });

    const api = {
        open: (spec, at) => open(spec, at),
        /* The keys and the modifier, changed: at once, for the next press. */
        configure({ key: nextKey, canvasKey: nextCanvasKey, modifier: nextModifier } = {}) {
            if (typeof nextKey === "string" && nextKey) bound.key = nextKey;
            if (typeof nextCanvasKey === "string" && nextCanvasKey) bound.canvasKey = nextCanvasKey;
            if (MODIFIERS[nextModifier]) bound.modifier = nextModifier;
            return { ...bound };
        },
        bound: () => ({ ...bound }),
        comboOf,
        close,
        isOpen,
        nearest,
        addressOf,
        addresses,
        angleToIndex,
        cellAtAngle,
        annotate,
        search,
        found,
        keysOf,
        typeQuery,
        shownResults,
        regrey: regreyAll,
        resolve: (spec) => resolveRing({ base, ...spec }),
        current: () => current,
        /* Whether an arrow pressed now would make a corner with the last one. */
        chordOpen: () => !!(current && current.lastArrow && performance.now() - current.lastArrow.t <= GEOMETRY.chordMs),
        PLACEMENT,
        COMPASS,
        GEOMETRY,
    };
    window.apothecaryRing = api;
    return api;
}
