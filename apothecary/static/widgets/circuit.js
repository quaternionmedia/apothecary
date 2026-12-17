/* Part › Circuit: what to check next on a part's board, the board drawn from its
 * circuit's places, and what the readings taken on it say (apothecary/circuits,
 * /circuits; docs/circuits.md).
 *
 * The part is the one a piece's ring's Part › View › Circuit opened it on, or ⊞ Windows ›
 * Circuit with a piece selected whose part has a circuit.
 *
 * First, what to do: how many failures remain, the power the next check is taken in on
 * a line of its own (a badge, outlined for off and filled for on), the check, and a
 * button for each of its two places, which chooses that place on the drawing.
 *
 * Then the drawing, Map or Schematic. The map is the board from above, its lower-left
 * corner at the lower left, with the words for its edges, its landmarks dark and a 10 mm
 * bar.
 * Each connector, component and test point that has a place is a numbered mark, coloured
 * by the side of the board its nets are on; a test point is round. The next check's two
 * places wear a ring, and their letters A and B stand outside the board's nearest edge
 * with a line to the mark, so no letter covers a number. Once a reading has ruled
 * something out, a halo is on the marks the most of the failures that remain reach, by
 * the thing itself or a net it is on.
 *
 * The schematic is the circuit laid out as one sheet by rule
 * (apothecary/circuits/schematic.py, GET /circuits/{part}/sheet): a box for each
 * connector, component and test point, its reference and the map's number over it, its
 * pins down its right side, and at each pin a short wire and its net's name. Pins with
 * one name are one net. A pin on no net carries a cross. A box wears the same halo and
 * the same A and B as its mark, and is chosen by a click as its mark is. Its columns
 * stand side by side where the window is wide enough to read them and one under another
 * where it is not. It is the sheet the KiCad file holds, which the link beside the two
 * buttons saves.
 *
 * Over the drawing are the nets, a button each: one pressed (or its name on the
 * schematic) is lit on the drawing shown, its pins on the schematic and the marks on it
 * on the map, and said there. Under the drawing every mark is listed by its number and
 * name, a button each: pressed, or its mark clicked, it is chosen, and pressed again it
 * is let go. One thing chosen says, right under those, what it is, its pins or nets, where each fact came from, and
 * the checks taken there with what each read. Where the places came from and the key
 * for the drawing shown follow.
 *
 * Then what the next check may show, with the failures each outcome would rule out by
 * their titles, and the command that files it at the bench. Last, under a heading each:
 * the failures still possible with their fixes, those ruled out with the reading that
 * did it, and the readings that count.
 *
 * Readings are filed at the bench, `apothecary circuit read`, under a board's name. The
 * board drop-down holds the boards filed for this part; Read again asks for them anew.
 * Copy the command, under the check's places, puts the command that files its reading
 * on the clipboard, VALUE left to type over. Nothing here files a reading or touches a machine.
 *
 * The circuit drop-down, over all of it, holds every part a circuit is kept beside: one
 * chosen is shown, so a cable, which stands nowhere in the world, has its circuit here.
 * A circuit with no place kept for anything, as a cable's has none, is its schematic
 * alone, and Map is not offered.
 *
 * A row of pips under the count is the failures the record names, one each: filled
 * while it remains, hollow and struck once a reading has ruled it out.
 *
 * A net lit is joined: on the map by lines through the marks on it,
 * the shortest that reach them all and no trace of the board; on the schematic by a trunk beside its names down a
 * column and a dashed line from one column to the next. On the schematic the next
 * check's A and B stand at the pin each is, its line ringed.
 *
 * A name or a place under the pointer, or holding the keys, rings its mark or box. In
 * the lists of nets, names and places the arrow keys go from one button to the next and
 * Home and End to the ends. Escape lets go of the net lit, then of the thing chosen.
 *
 * mountCircuit(root, { base, say }) -> handle
 *   show(part, { board })   this part's circuit, the board named (or its first) chosen:
 *                           the part shown, or null where it has no circuit
 *   verb(action)            circuit:again (Read again), circuit:map, circuit:schematic
 *                           (the drawing shown): { said } or { refused }
 *   choose(name)            the thing of that name chosen, or let go where it is chosen
 *                           already: { said } or { refused }
 *   light(net)              that net lit on the drawing, or let go where it is lit
 *   part()                  the part shown, or null
 *   has(part)               whether the part has a circuit kept, asked of the server once
 *   redraw()                its readings again, as the window comes to the front
 *   pairs()                 each control by the ring verb it is, for the addresses
 * `say(text, kind)` is the page's status line, "error" for a refusal. `onShown(part)`
 * is told when the circuit drop-down has shown another part's.
 */

import { esc } from "/static/board_text.js";

export const VERBS = ["circuit:again", "circuit:map", "circuit:schematic"];
const POWER = { off: "power off", on: "power on", cabled: "a cable plugged in" };
// The power a check is taken in, said so that it cannot be missed: the words on the
// badge, then what that power is (apothecary/circuits/models.py, the order checks go in).
const POWER_SAID = {
    off: ["POWER OFF", "nothing powered: the supply unplugged, no cable to another machine"],
    on: ["POWER ON", "the supply on, no cable to another machine"],
    cabled: ["POWER ON, CABLED", "the supply on and a cable to another machine plugged in"],
};
// A sheet narrower than this many pixels to its millimetre stands its columns one under
// another, and none is drawn larger than the second.
const SHEET_LEAST = 4, SHEET_MOST = 6.5;
const SIDES = { motor: "motor side", logic: "logic side", mains: "mains", both: "across both sides", unknown: "side not known" };
const KINDS = { connector: "connector", component: "component", point: "test point" };
const NS = "http://www.w3.org/2000/svg";

// A source in words: how the fact is known, then what that source says.
const from = (s) => (s ? `${s.how}: ${s.said}` : "");

export function mountCircuit(root, { base = "", say = null, onShown = null } = {}) {
    // part: shown; circuit: its record with its map; boards: those filed for the part;
    // board: the one chosen, or null; read: that board's readings and diagnosis;
    // chosen: the name of the thing chosen on the map.
    // view: "map" or "schematic"; sheet: the circuit as a sheet; net: the net lit on it.
    const st = { part: null, circuit: null, boards: [], board: null, read: null, chosen: null, known: null, asking: 0, view: "map", sheet: null, net: null, command: "" };

    root.innerHTML = `<div class="cards circuit"><div class="card wide" id="circuit-card">
        <div class="k"><span id="circuit-title">Circuit</span></div>
        <p class="s" id="circuit-empty"></p>
        <div class="row" id="circuit-part-row" hidden><label for="circuit-part">circuit</label>
            <select id="circuit-part" title="Every part a circuit is kept beside, a cable among them. The one chosen is shown here"></select>
        </div>
        <div class="row" id="circuit-board-row" hidden><label for="circuit-board">board</label>
            <select id="circuit-board" title="The boards readings are filed under for this part, by the name given each at the bench. Its readings and what they say are shown"></select>
            <button type="button" id="circuit-again" title="Ask for the board's readings again: one filed at the bench since is read">Read again</button>
            <span class="s" id="circuit-board-said"></span>
        </div>
        <div class="circuit-said" id="circuit-said" aria-live="polite" hidden></div>
        <div class="circuit-tally" id="circuit-tally" role="img" hidden></div>
        <div class="circuit-probes" id="circuit-probes" hidden></div>
        <div class="row" id="circuit-copy-row" hidden>
            <button type="button" id="circuit-copy" title="Copy the command that files the next check's reading, VALUE left to type over">Copy the command</button>
            <span class="s" id="circuit-copy-said" aria-live="polite"></span>
        </div>
        <div class="row" id="circuit-view-row" hidden>
            <button type="button" id="circuit-view-map" aria-pressed="true" title="The board from above, each thing where it stands">Map</button>
            <button type="button" id="circuit-view-schematic" aria-pressed="false" title="The circuit as one schematic sheet: each thing a box, each pin with its net's name">Schematic</button>
            <a id="circuit-kicad" class="s" download title="The schematic as a KiCad file, its symbols its own: open it in KiCad 10">KiCad file</a>
        </div>
        <div id="circuit-map-row" hidden>
            <div class="circuit-names circuit-nets" id="circuit-nets" role="group" aria-label="The nets: one pressed is lit on the drawing"></div>
            <p class="s" id="circuit-net-said" aria-live="polite" hidden></p>
            <div id="circuit-map-scroll"><svg id="circuit-map" xmlns="${NS}" role="img" aria-label="The board from above: each numbered mark is listed under it"></svg></div>
            <div id="circuit-sheet-row" hidden>
                <p class="s" id="circuit-sheet-said"></p>
                <svg id="circuit-sheet" xmlns="${NS}" role="img" aria-label="The circuit as a schematic sheet: each box is listed under it by its number"></svg>
            </div>
            <div class="circuit-names" id="circuit-names" role="group" aria-label="The things drawn, by number"></div>
            <div class="circuit-chosen" id="circuit-chosen" hidden></div>
            <p class="s" id="circuit-placed"></p>
            <ul class="circuit-key" id="circuit-key"></ul>
        </div>
        <div class="circuit-next" id="circuit-next" hidden></div>
        <p class="circuit-head" id="circuit-modes-head" hidden></p>
        <ul class="circuit-modes" id="circuit-modes" hidden></ul>
        <p class="circuit-head" id="circuit-ruled-head" hidden></p>
        <ul class="circuit-modes" id="circuit-ruled" hidden></ul>
        <p class="circuit-head" id="circuit-readings-head" hidden></p>
        <ol class="circuit-readings" id="circuit-readings" hidden></ol>
    </div></div>`;
    const $ = (id) => root.querySelector(`#${id}`);

    async function api(path) {
        const r = await fetch(base + path);
        const body = await r.json().catch(() => ({}));
        if (!r.ok) throw new Error(typeof body.detail === "string" ? body.detail : r.statusText);
        return body;
    }

    // The parts with a circuit and the boards filed, asked once and again by Read again.
    async function known(again = false) {
        if (!st.known || again) { st.known = await api("/circuits").catch(() => ({ parts: [], boards: [] })); drawParts(); }
        return st.known;
    }

    const diagnosis = () => (st.read ? st.read.diagnosis : st.circuit ? st.circuit.unread : null);
    const drawn = (name) => (st.circuit ? st.circuit.map.find((t) => t.name === name) : null);
    const thing = (name) => {
        const c = st.circuit;
        if (!c) return null;
        const socket = c.connectors.find((x) => x.name === name);
        if (socket) return { kind: "connector", ...socket };
        const part = c.components.find((x) => x.name === name);
        if (part) return { kind: "component", ...part };
        const point = c.points.find((x) => x.name === name);
        return point ? { kind: "point", ...point } : null;
    };
    // The thing a place is at: a test point's or a component's own, a pin's its
    // connector's. It is a mark on the map where it has a place, and a box on the sheet.
    const markOf = (place) => {
        if (thing(place)) return place;
        const socket = st.circuit.connectors.find((s) => place.startsWith(`${s.name}.`));
        return socket ? socket.name : null;
    };
    // Whether a failure reaches a mark: it names the thing, a pin of it, or a net it is on.
    const reaches = (mode, t) => mode.affects.some((n) => n === t.name || markOf(n) === t.name || t.nets.includes(n));
    // How much of what remains reaches each mark, 0 to 1; nothing until a reading has
    // ruled something out, since with every failure remaining it says nothing.
    function weights() {
        const d = diagnosis(), c = st.circuit;
        const out = {};
        if (!d || !d.ruled.length || !d.remain.length) return out;
        const remain = c.modes.filter((m) => d.remain.includes(m.name));
        for (const t of c.map) {
            const n = remain.filter((m) => reaches(m, t)).length;
            if (n) out[t.name] = n / remain.length;
        }
        // A halo on most marks points at nothing: it is worn where the most failures
        // reach, and nowhere when they reach every mark alike.
        const most = Math.max(0, ...Object.values(out));
        const top = Object.keys(out).filter((name) => out[name] === most);
        if (top.length === c.map.length) return {};
        for (const name of Object.keys(out)) if (out[name] < most) delete out[name];
        return out;
    }
    // The marks the next check is taken at, in the order it names them.
    function probes() {
        const d = diagnosis();
        if (!d || !d.next) return [];
        const check = st.circuit.checks.find((k) => k.name === d.next.check);
        return check.between.map(markOf).filter(Boolean);
    }

    // The next check's places with the pin each is, where it is a connector's: the mark's
    // name, the pin's number or null, and the letter.
    function probePins() {
        const d = diagnosis();
        if (!d || !d.next) return [];
        const check = st.circuit.checks.find((k) => k.name === d.next.check);
        return check.between.filter(markOf).map((place, i) => {
            const mark = markOf(place);
            const socket = st.circuit.connectors.find((k) => k.name === mark);
            const which = socket && place.startsWith(`${mark}.`) ? place.slice(mark.length + 1) : null;
            const pin = which === null ? null : socket.pins.find((p) => String(p.number) === which || p.name.toLowerCase() === which.toLowerCase());
            return { mark, pin: pin ? String(pin.number) : null, letter: "AB"[i] };
        });
    }
    // Whether the circuit has a board to draw from above: a thing with a place on it.
    const placed = () => !!(st.circuit && st.circuit.map.length);

    function drawMap() {
        const c = st.circuit;
        const svg = $("circuit-map");
        const wide = c.board.wide || 100, deep = c.board.deep || 60;
        const y = (v) => deep - v;
        // A mark, a letter and a word are sized for a board the router's size and drawn
        // smaller on a smaller one, down to half, so a small board is not all marks.
        const k = Math.max(0.5, Math.min(1, (wide + 28) / 195));
        svg.style.setProperty("--k", k);
        // Room about the board: enough for an edge's word, and more on an edge a letter
        // of the next check stands outside, the letter between the board and the word.
        const nearest = (t) => [[t.at.x, "left"], [wide - t.at.x, "right"], [y(t.at.y), "top"], [deep - y(t.at.y), "bottom"]].sort((a, b) => a[0] - b[0])[0][1];
        const lettered = new Set(probes().map(drawn).filter(Boolean).map(nearest));
        const room = (edge) => (lettered.has(edge) ? 18 : 7) * k;
        const pad = { left: room("left"), right: room("right"), top: room("top"), bottom: room("bottom") };
        svg.setAttribute("viewBox", `${-pad.left} ${-pad.top} ${wide + pad.left + pad.right} ${deep + pad.top + pad.bottom}`);
        const approx = !c.board.placed || c.board.placed.how === "inferred";
        const parts = [`<rect class="outline${approx ? " approx" : ""}" x="0" y="0" width="${wide}" height="${deep}" rx="2"/>`];
        for (const l of c.board.landmarks || []) {
            parts.push(`<g class="landmark"><rect x="${l.at.x - l.wide / 2}" y="${y(l.at.y) - l.deep / 2}" width="${l.wide}" height="${l.deep}" rx="1"/><title>${esc(l.name)}: a landmark, not part of the circuit kept here</title></g>`);
        }
        const edges = c.board.edges || {};
        if (edges.left) parts.push(`<text class="edge" transform="translate(${-pad.left + 4 * k} ${deep / 2}) rotate(-90)">${esc(edges.left)}</text>`);
        if (edges.right) parts.push(`<text class="edge" transform="translate(${wide + pad.right - 4 * k} ${deep / 2}) rotate(90)">${esc(edges.right)}</text>`);
        if (edges.top) parts.push(`<text class="edge" x="${wide / 2}" y="${-pad.top + 5 * k}">${esc(edges.top)}</text>`);
        if (edges.bottom) parts.push(`<text class="edge" x="${wide / 2}" y="${deep + pad.bottom - 2 * k}">${esc(edges.bottom)}</text>`);
        if (!lettered.has("bottom")) parts.push(`<g class="scale"><line x1="${wide - 10}" y1="${deep + 3 * k}" x2="${wide}" y2="${deep + 3 * k}"/><text x="${wide - 5}" y="${deep + 6.5 * k}">10 mm</text></g>`);
        const weigh = weights();
        const at = probes();
        // The lit net's marks joined by the shortest lines that reach them all, under
        // the marks: where one net runs, as near as places say. It is no trace of the board.
        const on = st.net ? c.map.filter((t) => t.nets.includes(st.net)) : [];
        if (on.length > 1) {
            const far = (a, b) => Math.hypot(a.at.x - b.at.x, a.at.y - b.at.y);
            const reached = [on[0]], rest = on.slice(1), lines = [];
            while (rest.length) {
                let best = null;
                for (const a of reached) for (const b of rest) if (!best || far(a, b) < best[2]) best = [a, b, far(a, b)];
                lines.push(`M${best[0].at.x} ${y(best[0].at.y)}L${best[1].at.x} ${y(best[1].at.y)}`);
                reached.push(best[1]); rest.splice(rest.indexOf(best[1]), 1);
            }
            parts.push(`<path class="net-line" d="${lines.join("")}"><title>${esc(st.net)}: the marks on it joined, not a trace of the board</title></path>`);
        }
        // A connector is as long as its pins at their pitch, a row of them; anything else
        // is a square.
        const size = (t) => (t.kind === "connector" ? Math.max(7 * k, Math.min(wide * 0.8, (t.pins / (t.rows || 1)) * 2.54)) : 7 * k);
        for (const t of c.map) {
            const x = t.at.x, yy = y(t.at.y), w = size(t), h = 7 * k;
            const cls = `thing ${t.kind} side-${t.side}${st.chosen === t.name ? " chosen" : ""}${at.includes(t.name) ? " probed" : ""}${on.length > 1 && on.includes(t) ? " joined" : ""}${st.net && t.nets.includes(st.net) ? " on-net" : ""}`;
            const halo = weigh[t.name]
                ? (t.kind === "point"
                    ? `<circle class="halo" cx="${x}" cy="${yy}" r="${5.2 * k}"/>`
                    : `<rect class="halo" x="${x - w / 2 - 1.6 * k}" y="${yy - h / 2 - 1.6 * k}" width="${w + 3.2 * k}" height="${h + 3.2 * k}" rx="${2.4 * k}"/>`)
                : "";
            const shape = t.kind === "point"
                ? `<circle class="mark" cx="${x}" cy="${yy}" r="${3.4 * k}"/>`
                : `<rect class="mark" x="${x - w / 2}" y="${yy - h / 2}" width="${w}" height="${h}" rx="${(t.kind === "component" ? 0.6 : 1.8) * k}"/>`;
            parts.push(`<g class="${cls}" data-thing="${esc(t.name)}">${halo}${shape}<text x="${x}" y="${yy + 1.6 * k}">${t.number}</text><title>${t.number} ${esc(t.name)}: a ${KINDS[t.kind]}, ${esc(SIDES[t.side])}</title></g>`);
        }
        // The next check's two places: a letter each, outside the board's nearest edge
        // with a line to its mark, so that no letter covers a mark or its number. Two
        // pins of one connector are one letter-pair at its mark.
        const spots = at.map(drawn);
        const badges = [];
        const seen = new Set();
        spots.forEach((t, i) => {
            if (!t || seen.has(t.name)) return;
            seen.add(t.name);
            const letter = spots.length === 2 && spots[0] === spots[1] ? "A B" : "AB"[i];
            const x = t.at.x, yy = y(t.at.y);
            const near = nearest(t);
            const b = { letter, x, y: yy, near, bx: x, by: yy };
            if (near === "left") b.bx = -6 * k;
            if (near === "right") b.bx = wide + 6 * k;
            if (near === "top") b.by = -6 * k;
            if (near === "bottom") b.by = deep + 6 * k;
            badges.push(b);
        });
        // Two at one edge stand apart along it.
        if (badges.length === 2 && badges[0].near === badges[1].near) {
            const along = badges[0].near === "left" || badges[0].near === "right" ? "by" : "bx";
            const gap = badges[1][along] - badges[0][along];
            if (Math.abs(gap) < 9 * k) {
                const push = (9 * k - Math.abs(gap)) / 2 * (gap < 0 ? -1 : 1);
                badges[0][along] -= push; badges[1][along] += push;
            }
        }
        for (const b of badges) {
            parts.push(`<g class="probe"><line x1="${b.bx}" y1="${b.by}" x2="${b.x}" y2="${b.y}"/><circle cx="${b.bx}" cy="${b.by}" r="${(b.letter.length > 1 ? 4.8 : 3.6) * k}"/><text x="${b.bx}" y="${b.by + 1.5 * k}">${b.letter}</text></g>`);
        }
        svg.innerHTML = parts.join("");
    }

    // The schematic: the sheet's boxes, pins, wires and labels, in its own millimetres.
    // Its columns stand side by side where the window has the room to read them, and
    // one under another where it has not: nothing is off to one side.
    function drawSheet() {
        const s = st.sheet, svg = $("circuit-sheet");
        if (!s) { svg.innerHTML = ""; return; }
        const c = st.circuit;
        const TITLE = 20 * 1.27;
        const col = (x) => { let k = 0; s.columns.forEach(([cx], i) => { if (x >= cx - 0.01) k = i; }); return k; };
        const cols = s.columns.map(([x, title]) => ({ x, title, right: x, bottom: TITLE, parts: [], any: false }));
        for (const y of s.symbols) {
            const k = cols[col(y.x)];
            k.any = true;
            k.right = Math.max(k.right, y.x + y.wide);
            k.bottom = Math.max(k.bottom, y.y + y.deep);
        }
        for (const l of s.labels) { const k = cols[col(l.x - 6)]; k.right = Math.max(k.right, l.x + 3 + 1.6 * l.net.length); }
        // Left of the boxes is room for two letters side by side, at pins too near for one above the other.
        const LEFT = 12.5;
        const left = Math.min(...cols.map((k) => k.x)) - LEFT, top = TITLE - 5;
        const across = Math.max(...cols.map((k) => k.right)) - left + 4;
        const room = $("circuit-sheet-row").clientWidth || 0;
        const stacked = room > 0 && room < across * SHEET_LEAST;
        st.stacked = stacked;
        // Where each column is moved to: nowhere side by side; under the one before it,
        // at the first's left edge, when stacked.
        let down = 0, wide = across, deep = Math.max(...cols.map((k) => k.bottom)) - top + 6;
        cols.forEach((k) => {
            k.dx = stacked ? cols[0].x - k.x : 0;
            k.dy = stacked ? down : 0;
            if (stacked && k.any) down += k.bottom - top + 8;
        });
        if (stacked) { wide = Math.max(...cols.map((k) => k.right - k.x)) + LEFT + 4; deep = down; }
        svg.setAttribute("viewBox", `${left} ${top} ${wide} ${deep}`);
        svg.style.width = `min(100%, ${Math.round(wide * SHEET_MOST)}px)`;
        const weigh = weights(), at = probes(), pinned = probePins();
        const side = (net) => (c.nets.find((n) => n.name === net) || {}).side || "unknown";
        // A column with nothing in it has no title, and takes no room when stacked.
        cols.forEach((k) => { if (k.any) k.parts.push(`<text class="column" x="${k.x}" y="${TITLE}">${esc(k.title)}</text>`); });
        for (const w of s.wires) cols[col(w.x1 - 6)].parts.push(`<line class="wire" x1="${w.x1}" y1="${w.y1}" x2="${w.x2}" y2="${w.y2}"/>`);
        for (const [x, y] of s.unjoined) cols[col(x - 6)].parts.push(`<path class="unjoined" d="M${x - 0.8} ${y - 0.8}l1.6 1.6m0 -1.6l-1.6 1.6"><title>on no net</title></path>`);
        for (const l of s.labels) {
            // The name, and a larger place under it to press.
            cols[col(l.x - 6)].parts.push(`<g class="net side-${side(l.net)}${st.net === l.net ? " lit" : ""}" data-net="${esc(l.net)}"><rect x="${l.x}" y="${l.y - 1.25}" width="${2 + 1.6 * l.net.length}" height="2.5"/><text x="${l.x + 0.8}" y="${l.y + 0.9}">${esc(l.net)}</text><title>${esc(l.net)}: press to light every pin on it</title></g>`);
        }
        for (const y of s.symbols) {
            const n = drawn(y.name);
            const cls = `box ${y.kind} side-${y.side}${st.chosen === y.name ? " chosen" : ""}${at.includes(y.name) ? " probed" : ""}`;
            const halo = weigh[y.name] ? `<rect class="halo" x="${y.x - 1}" y="${y.y - 1}" width="${y.wide + 2}" height="${y.deep + 2}" rx="1.4"/>` : "";
            // A letter stands left of the box at its pin's height, the pin's own line
            // ringed; a place that is no pin has its letter at the box's first.
            const mine = pinned.filter((q) => q.mark === y.name);
            const height = (q) => { const p = q.pin === null ? y.pins[0] : y.pins.find((x) => x.number === q.pin); return p ? p.y : y.y + 2.6; };
            // Two at pins too near for both letters stand side by side.
            const aside = (i) => (mine.length > 1 && Math.abs(height(mine[0]) - height(mine[1])) < 5 ? (mine.length - 1 - i) * 5.2 : 0);
            const letters = mine.map((q, i) => `<g class="probe"><circle cx="${y.x - 3.6 - aside(i)}" cy="${height(q)}" r="2.4"/><text x="${y.x - 3.6 - aside(i)}" y="${height(q) + 1}">${q.letter}</text></g>`).join("");
            const probedPin = (p) => mine.some((q) => q.pin === p.number);
            const pins = y.pins.map((p) => `<line class="pin${st.net && p.net === st.net ? " lit" : ""}${probedPin(p) ? " probed-pin" : ""}" x1="${y.x + y.wide}" y1="${p.y}" x2="${p.x}" y2="${p.y}"/><text class="pin-name" x="${y.x + y.wide - 0.8}" y="${p.y + 0.9}">${esc(p.name)}</text><text class="pin-number" x="${y.x + y.wide + 0.5}" y="${p.y - 0.5}">${esc(p.number)}</text>`).join("");
            const none = y.pins.length ? "" : `<text class="no-pins" x="${y.x + y.wide / 2}" y="${y.y + y.deep / 2 + 0.8}">no nets kept</text>`;
            cols[col(y.x)].parts.push(`<g class="${cls}" data-thing="${esc(y.name)}">${halo}<rect class="mark" x="${y.x}" y="${y.y}" width="${y.wide}" height="${y.deep}" rx="0.6"/><text class="ref" x="${y.x}" y="${y.y - 5}">${esc(y.ref)}${n ? ` · map ${n.number}` : ""}</text><text class="name" x="${y.x}" y="${y.y - 2}">${esc(y.name)}</text>${pins}${none}${letters}<title>${esc(y.ref)} ${esc(y.name)}: a ${KINDS[y.kind]}, ${esc(SIDES[y.side])}</title></g>`);
        }
        // The lit net's labels joined: down a column by a trunk to the right of its
        // names, and from one column to the next by a dashed line. Its pins are one net
        // by their name; the line is there to find them by.
        let trunk = "";
        if (st.net) {
            const ends = s.labels.filter((l) => l.net === st.net).map((l) => { const k = col(l.x - 6); return { k, x: l.x + cols[k].dx + 3 + 1.6 * l.net.length, y: l.y + cols[k].dy }; }).sort((a, b) => a.k - b.k || a.y - b.y);
            ends.forEach((e, i) => {
                const b = ends[i + 1];
                if (!b) return;
                // Stacked, the next column is under this one, and the line is a trunk too.
                if (b.k === e.k || stacked) { const out = Math.max(e.x, b.x) + 2; trunk += `<path class="net-line${b.k === e.k ? "" : " across"}" d="M${e.x} ${e.y}H${out}V${b.y}H${b.x}"/>`; }
                else trunk +=`<line class="net-line across" x1="${e.x}" y1="${e.y}" x2="${b.x}" y2="${b.y}"/>`;
            });
        }
        svg.innerHTML = cols.map((k) => `<g class="col" transform="translate(${k.dx} ${k.dy})">${k.parts.join("")}</g>`).join("") + trunk;
        $("circuit-sheet-said").textContent = `Laid out by rule from the record, not the maker's schematic${stacked ? "; its columns stand one under another in a window this narrow" : ""}. A component's pins are its nets: which leg is which is not kept.`;
    }

    // The nets, a button each: one pressed is lit on the drawing shown, its pins on the
    // schematic and the marks on it on the map, and said under them. Pressed again, or
    // Let go, and none is lit.
    function drawNets() {
        const c = st.circuit;
        $("circuit-nets").innerHTML = `<span class="s">nets</span>` + c.nets.map((n) => `<button type="button" class="circuit-name circuit-net side-${n.side}${st.net === n.name ? " chosen" : ""}" data-net="${esc(n.name)}" aria-pressed="${st.net === n.name}" title="${esc(`${n.volts != null ? `${n.volts} V, ` : ""}${SIDES[n.side]}. ${n.words || ""}`.trim())}">${esc(n.name)}</button>`).join("");
        const said = $("circuit-net-said");
        const net = st.net ? c.nets.find((n) => n.name === st.net) : null;
        said.hidden = !net;
        if (!net) return;
        const on = [];
        for (const k of c.connectors) for (const p of k.pins) if (p.net === net.name) on.push(`${k.name} ${p.name}`);
        for (const k of c.components) if (k.nets.includes(net.name)) on.push(k.name);
        for (const k of c.points) if (k.net === net.name) on.push(k.name);
        said.textContent = `${net.name}${net.volts != null ? `, ${net.volts} V` : ""}, ${SIDES[net.side]}: ${on.join("; ") || "nothing kept is on it"}.${net.words ? ` ${net.words}` : ""} Press ${net.name} again to let it go.`;
    }

    function light(name) {
        if (!st.circuit) return { refused: "no circuit is shown" };
        if (!st.circuit.nets.some((n) => n.name === name)) return { refused: `${name} is no net of this board` };
        st.net = st.net === name ? null : name;
        drawMap(); drawNets(); drawView();
        return { said: st.net ? `${name} lit` : `${name} let go` };
    }

    function drawView() {
        const c = st.circuit;
        const sheet = st.view === "schematic" || !placed();
        $("circuit-view-row").hidden = !c;
        $("circuit-view-map").disabled = !!c && !placed();
        $("circuit-view-map").title = c && !placed() ? "Nothing of this circuit has a place kept: it is drawn as its schematic" : "The board from above, each thing where it stands";
        $("circuit-names").hidden = !!c && !placed();
        $("circuit-sheet-row").hidden = !c || !sheet;
        $("circuit-map-scroll").hidden = sheet;
        $("circuit-placed").hidden = sheet;
        $("circuit-view-map").setAttribute("aria-pressed", String(!sheet));
        $("circuit-view-schematic").setAttribute("aria-pressed", String(sheet));
        if (c) $("circuit-kicad").href = `${base}/circuits/${encodeURIComponent(st.part)}/schematic.kicad_sch`;
        if (c && sheet) drawSheet();
    }

    function drawKey() {
        const c = st.circuit;
        const placed = c.board.placed || c.board.source;
        $("circuit-placed").textContent = c.board.wide ? `${c.board.name}, ${c.board.wide} by ${c.board.deep} mm. Places are ${from(placed)}.` : `${c.board.name}. No places are kept.`;
        const sheet = st.view === "schematic" || !c.map.length;
        const sides = [...new Set(c.map.map((t) => t.side))];
        const rows = sides.map((s) => `<li><span class="swatch side-${s}"></span>${esc(SIDES[s])}</li>`);
        if (!sheet) rows.push('<li><span class="swatch round"></span>round: a test point</li>');
        if (!sheet && (c.board.landmarks || []).length) rows.push('<li><span class="swatch landmark"></span>dark: a landmark, not in the circuit kept</li>');
        if (sheet) rows.push('<li><span class="swatch cross">×</span>a pin on no net</li>');
        if (st.net && !sheet) rows.push(`<li><span class="swatch joined"></span>line: the marks on ${esc(st.net)} joined, no trace of the board</li>`);
        if (probes().length) rows.push('<li><span class="swatch probe">A</span>A and B: the next check\'s two places</li>');
        if (Object.keys(weights()).length) rows.push('<li><span class="swatch halo"></span>halo: where the most of the failures that remain reach</li>');
        if (st.net) rows.push(`<li><span class="swatch lit"></span>lit: on ${esc(st.net)}</li>`);
        $("circuit-key").innerHTML = rows.join("");
        const at = probes();
        $("circuit-names").innerHTML = c.map.map((t) => {
            const letters = at.map((name, i) => (name === t.name ? "AB"[i] : "")).join("");
            return `<button type="button" class="circuit-name side-${t.side}${st.chosen === t.name ? " chosen" : ""}" data-thing="${esc(t.name)}" aria-pressed="${st.chosen === t.name}" title="A ${KINDS[t.kind]}, ${esc(SIDES[t.side])}${letters ? `: the next check's ${letters.split("").join(" and ")}` : ""}"><b>${t.number}</b> ${esc(t.name)}${letters ? ` <span class="at">${letters}</span>` : ""}</button>`;
        }).join("");
    }

    const confirmed = (place) => !!(diagnosis() && diagnosis().confirmed.includes(place));
    const netSaid = (name) => {
        const net = st.circuit.nets.find((n) => n.name === name);
        if (!net) return esc(name);
        const volts = net.volts != null ? `${net.volts} V` : "no voltage named";
        return `<span title="${esc(`${net.words || ""} ${from(net.source)}`.trim())}">${esc(name)} (${esc(volts)})</span>`;
    };

    function drawChosen() {
        const box = $("circuit-chosen");
        const t = st.chosen ? thing(st.chosen) : null;
        box.hidden = !t;
        if (!t) return;
        const c = st.circuit;
        const n = drawn(t.name);
        const head = `<p class="head"><b>${n ? `${n.number} ` : ""}${esc(t.name)}</b> <span class="kind">${KINDS[t.kind]}${n ? `, ${esc(SIDES[n.side])}` : ""}</span></p>`;
        const lines = [head];
        if (t.kind === "connector") {
            lines.push(`<p>${esc(t.words || "")}${t.first ? ` Pin 1 is ${esc(t.first)}.` : ""}</p>`);
            lines.push(`<ol class="pins">${t.pins.map((p) => `<li value="${p.number}"><b>${esc(p.name)}</b> ${p.net ? `on ${netSaid(p.net)}` : "no net named"}${confirmed(`${t.name}.${p.number}`) ? ' <span class="measured">confirmed by a reading</span>' : ` <span class="src" title="${esc(p.source.said)}">${esc(p.source.how)}</span>`}</li>`).join("")}</ol>`);
        } else if (t.kind === "component") {
            lines.push(`<p>${esc(t.what)}${t.marking ? `, marked ${esc(t.marking)}` : ""}. ${esc(t.words || "")}</p>`);
            if (t.nets.length) lines.push(`<p>Across ${t.nets.map(netSaid).join(", ")}.</p>`);
        } else {
            lines.push(`<p>${esc(t.words || "")}</p>`);
            lines.push(`<p>${t.net ? `On ${netSaid(t.net)}.` : "No net named."}</p>`);
        }
        lines.push(`<p class="src">Known by ${esc(from(t.source))}</p>`);
        const here = (ref) => ref === t.name || (t.kind === "connector" && ref.startsWith(`${t.name}.`));
        const read = st.read ? st.read.readings : [];
        const checks = c.checks.filter((k) => k.between.some(here));
        if (checks.length) {
            lines.push(`<p class="sub">Checks taken here</p><ul class="checks">${checks.map((k) => {
                const got = read.find((r) => r.check === k.name);
                return `<li><b>${esc(k.name)}</b>, ${POWER[k.power]}: ${got ? `<span class="measured">read ${esc(got.said.slice(k.name.length + 2))}</span>` : "not read"}. ${esc(k.words)}</li>`;
            }).join("")}</ul>`);
        }
        const d = diagnosis();
        const nets = t.kind === "connector" ? t.pins.map((p) => p.net).filter(Boolean) : t.kind === "component" ? t.nets : t.net ? [t.net] : [];
        const modes = c.modes.filter((m) => reaches(m, n || { name: t.name, nets }));
        if (modes.length && d) {
            lines.push(`<p class="sub">Failures that reach it</p><ul class="reach">${modes.map((m) => `<li class="${d.remain.includes(m.name) ? "remains" : "ruled"}">${esc(m.title)}: ${d.remain.includes(m.name) ? "remains" : "ruled out"}</li>`).join("")}</ul>`);
        }
        box.innerHTML = lines.join("");
    }

    // A place that is a connector's pin, said after the connector's name: its number,
    // and its name where that is not the number again.
    const pinSaid = (place, mark) => {
        const socket = st.circuit.connectors.find((k) => k.name === mark);
        if (!socket || !place.startsWith(`${mark}.`)) return "";
        const which = place.slice(mark.length + 1);
        const pin = socket.pins.find((p) => String(p.number) === which || p.name.toLowerCase() === which.toLowerCase());
        return pin ? `, pin ${pin.number} ${pin.name}` : "";
    };
    const title = (mode) => (st.circuit.modes.find((m) => m.name === mode) || { title: mode }).title;

    function drawSaid() {
        const c = st.circuit, d = diagnosis();
        const said = $("circuit-said"), where = $("circuit-probes"), next = $("circuit-next");
        const heads = { modes: $("circuit-modes-head"), ruled: $("circuit-ruled-head"), readings: $("circuit-readings-head") };
        const modes = $("circuit-modes"), ruledList = $("circuit-ruled"), list = $("circuit-readings");
        const tally = $("circuit-tally"), copy = $("circuit-copy-row");
        for (const el of [said, where, next, modes, ruledList, list, tally, copy, ...Object.values(heads)]) el.hidden = !d;
        if (!d) return;
        // A pip for each failure the record names, in its order: filled while it
        // remains, struck through once a reading has ruled it out.
        const gone = new Set(d.ruled.map((r) => r.mode));
        tally.innerHTML = c.modes.map((m) => `<span class="pip ${gone.has(m.name) ? "ruled" : "remains"}" title="${esc(m.title)}: ${gone.has(m.name) ? "ruled out" : "remains"}"></span>`).join("");
        tally.setAttribute("aria-label", `${c.modes.length - gone.size} of ${c.modes.length} failures remain`);
        // With no board filed for the part, the command names one: bench, or the part's
        // own where bench holds another part's readings and would be refused.
        const others = st.known ? st.known.boards.filter((b) => b.part !== st.part).map((b) => b.board) : [];
        const board = st.board || (others.includes("bench") ? `${st.part}-bench` : "bench");
        const check = d.next ? c.checks.find((k) => k.name === d.next.check) : null;
        // The count, then the power the next check is taken in on a line of its own, then
        // the check. With no next check, what the diagnosis says of that.
        const lines = [`<p>${esc(d.words[0] || "")}</p>`];
        if (check) {
            const [badge, what] = POWER_SAID[check.power];
            const why = d.next.waited_by.length ? ` ${esc(d.next.waited_by.join(" and "))} waits for it.` : "";
            lines.push(`<p class="power power-${check.power}"><b>${badge}</b> ${esc(what)}</p>`);
            lines.push(`<p class="circuit-check">Next: ${esc(check.words)}${why} <span class="circuit-slug">(${esc(check.name)})</span></p>`);
        } else {
            for (const w of d.words.slice(1)) lines.push(`<p>${esc(w)}</p>`);
        }
        said.innerHTML = lines.join("");
        // Where its two places are: a button each, which chooses the place on the drawing.
        const at = check ? probes() : [];
        where.hidden = !at.length;
        where.innerHTML = at.length
            ? `<span class="s">Probe at</span> ${at.map((name, i) => `<button type="button" class="circuit-probe" data-thing="${esc(name)}" title="Choose ${esc(name)} on the drawing"><span class="at">${"AB"[i]}</span> ${drawn(name) ? `<b>${drawn(name).number}</b> ` : ""}${esc(name)}${esc(pinSaid(check.between.filter((ref) => markOf(ref))[i], name))}</button>`).join(" ")}`
            : "";
        const held = d.held.map((h) => `<p class="s held">Later: ${esc(h.words)}</p>`).join("");
        if (check) {
            const unit = check.kind === "voltage" ? "volts" : check.kind === "resistance" ? "ohms" : "one of the words above";
            const number = check.kind === "voltage" || check.kind === "resistance";
            st.command = `apothecary circuit read ${board} ${check.name} VALUE${st.board ? "" : ` --part ${st.part}`}`;
            next.innerHTML = `<p class="circuit-head">What it may show</p><ul>${check.outcomes.map((o) => {
                const out = d.next.would[o.name];
                return `<li><b>${esc(o.name)}</b> ${esc(o.words)}${out && out.length ? `. Rules out: ${out.map((m) => esc(title(m))).join("; ")}` : ""}</li>`;
            }).join("")}</ul><p class="s">Filed at the bench, VALUE ${number ? `the meter's ${esc(unit)}` : esc(unit)}:</p><p><code>${esc(st.command)}</code></p>${held}`;
        } else {
            st.command = "";
            next.innerHTML = held;
        }
        next.hidden = !next.innerHTML;
        copy.hidden = !st.command;
        $("circuit-copy-said").textContent = "";
        // What remains, each with its fix; then what is ruled out, each with the reading
        // that did it; then the readings.
        const ruled = Object.fromEntries(d.ruled.map((r) => [r.mode, r]));
        const remain = c.modes.filter((m) => !ruled[m.name]), out = c.modes.filter((m) => ruled[m.name]);
        heads.modes.textContent = `Still possible (${remain.length})`;
        heads.modes.hidden = modes.hidden = !remain.length;
        modes.innerHTML = remain.map((m) => `<li class="remains"><b>${esc(m.title)}</b> remains. <span class="why">${esc(m.words)}</span> <span class="fix">Fix: ${esc(m.fix)}</span></li>`).join("");
        heads.ruled.textContent = `Ruled out (${out.length})`;
        heads.ruled.hidden = ruledList.hidden = !out.length;
        ruledList.innerHTML = out.map((m) => `<li class="ruled"><b>${esc(m.title)}</b> ruled out: ${esc(ruled[m.name].check)} read ${esc(ruled[m.name].outcome)}</li>`).join("");
        const read = st.read ? st.read.readings : [];
        heads.readings.textContent = `Readings filed (${read.length})`;
        heads.readings.hidden = list.hidden = !read.length;
        list.innerHTML = read.map((r) => `<li>${esc(r.said)}</li>`).join("");
    }

    // Every circuit kept, a drop-down: the part shown chosen, or none while nothing is.
    function drawParts() {
        const parts = st.known ? st.known.parts.filter((p) => !p.refused) : [];
        $("circuit-part-row").hidden = parts.length < 2;
        const none = st.circuit ? "" : '<option value="" selected>choose one</option>';
        $("circuit-part").innerHTML = none + parts.map((p) => `<option value="${esc(p.part)}"${st.circuit && p.part === st.part ? " selected" : ""}>${esc(p.part)}: ${esc(p.board)}</option>`).join("");
    }

    function draw() {
        const c = st.circuit;
        $("circuit-title").textContent = c ? `Circuit: ${st.part}, ${c.board.name}` : "Circuit";
        $("circuit-empty").hidden = !!c;
        drawParts();
        $("circuit-board-row").hidden = $("circuit-map-row").hidden = !c;
        if (!c) {
            // A part with no circuit kept is said by the window's greying (panels.js
            // setApplies), in the page's one answer: here, only how one is shown.
            $("circuit-empty").textContent = "A piece's ring, Part › View › Circuit, shows its part's board here.";
            for (const id of ["circuit-chosen", "circuit-said", "circuit-probes", "circuit-next", "circuit-modes-head", "circuit-modes", "circuit-ruled-head", "circuit-ruled", "circuit-readings-head", "circuit-readings", "circuit-view-row", "circuit-sheet-row", "circuit-tally", "circuit-copy-row"]) $(id).hidden = true;
            return;
        }
        const select = $("circuit-board");
        select.innerHTML = st.boards.length
            ? st.boards.map((b) => `<option value="${esc(b.board)}"${b.board === st.board ? " selected" : ""}>${esc(b.board)}</option>`).join("")
            : '<option value="">none read yet</option>';
        select.disabled = !st.boards.length;
        const n = st.read ? st.read.readings.length : 0;
        $("circuit-board-said").textContent = st.board ? `${n} reading${n === 1 ? "" : "s"} filed` : "nothing is read on a board of this part yet";
        drawSaid(); drawMap(); drawNets(); drawChosen(); drawView(); drawKey();
    }

    // The part's boards and the one chosen's readings, asked for; drawn when this is
    // still the newest asking.
    async function load({ again = false, board = undefined } = {}) {
        const asking = ++st.asking;
        const all = await known(again);
        if (asking !== st.asking) return;
        st.boards = all.boards.filter((b) => b.part === st.part);
        const want = board !== undefined ? board : st.board;
        st.board = st.boards.some((b) => b.board === want) ? want : (st.boards[0] ? st.boards[0].board : null);
        let read = null;
        if (st.board) {
            read = await api(`/circuits/${encodeURIComponent(st.part)}/boards/${encodeURIComponent(st.board)}`).catch((e) => ({ refused: e.message }));
            if (asking !== st.asking) return;
        }
        st.read = read && !read.refused ? read : null;
        draw();
        if (read && read.refused && say) say(`Circuit: ${read.refused}`, "error");
    }

    async function show(part, { board = undefined } = {}) {
        const all = await known();
        if (!all.parts.some((p) => p.part === part && !p.refused)) {
            st.part = part; st.circuit = null; st.read = null; st.chosen = null;
            draw();
            return null;
        }
        if (st.part !== part || !st.circuit) {
            st.circuit = await api(`/circuits/${encodeURIComponent(part)}`);
            st.sheet = await api(`/circuits/${encodeURIComponent(part)}/sheet`).catch(() => null);
            st.chosen = null; st.net = null;
        }
        st.part = part;
        await load({ again: true, board });
        return part;
    }

    function choose(name) {
        if (!st.circuit) return { refused: "no circuit is shown" };
        const t = thing(name);
        if (!t) return { refused: `${name} is nothing on this board's map` };
        const let_go = st.chosen === name;
        st.chosen = let_go ? null : name;
        drawMap(); drawKey(); drawChosen(); drawView();
        if (!let_go) $("circuit-chosen").scrollIntoView({ block: "nearest" });
        return { said: let_go ? `${name} let go` : `${name}: a ${KINDS[t.kind]}, chosen on the map` };
    }

    $("circuit-board").addEventListener("change", (e) => { load({ board: e.target.value || null }); });
    $("circuit-part").addEventListener("change", (e) => {
        if (!e.target.value) return;
        show(e.target.value).then((shown) => { if (say) say(shown ? `Circuit: ${shown}'s circuit, ${st.circuit.board.name}` : `Circuit: ${e.target.value} has no circuit kept`, shown ? undefined : "error"); if (onShown) onShown(shown); });
    });
    $("circuit-copy").addEventListener("click", () => { copyCommand(); });
    // Escape lets go of the net lit, then of the thing chosen. In the lists of nets and
    // of names the arrow keys move from one button to the next, Home and End to the ends.
    root.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && st.circuit && (st.net || st.chosen)) {
            if (st.net) light(st.net); else choose(st.chosen);
            e.stopPropagation();
            return;
        }
        const group = e.target.closest ? e.target.closest("#circuit-nets, #circuit-names, #circuit-probes") : null;
        const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
        if (!group || (!step && e.key !== "Home" && e.key !== "End")) return;
        const all = [...group.querySelectorAll("button")];
        const i = all.indexOf(e.target.closest("button"));
        if (i < 0) return;
        const to = e.key === "Home" ? 0 : e.key === "End" ? all.length - 1 : (i + step + all.length) % all.length;
        e.preventDefault();
        all[to].focus();
    });
    // A name or a place under the pointer, or holding the keys, rings its mark or box on
    // the drawing shown, with nothing chosen: a look at where it is.
    const ring = (name) => {
        for (const g of root.querySelectorAll("#circuit-map .pointed, #circuit-sheet .pointed")) g.classList.remove("pointed");
        if (!name) return;
        for (const g of root.querySelectorAll(`#circuit-map [data-thing="${CSS.escape(name)}"], #circuit-sheet [data-thing="${CSS.escape(name)}"]`)) g.classList.add("pointed");
    };
    const point = (e) => { ring(e.target.closest("[data-thing]")?.dataset.thing); };
    const unpoint = () => { ring(null); };
    $("circuit-names").addEventListener("pointerover", point);
    $("circuit-names").addEventListener("pointerleave", unpoint);
    $("circuit-names").addEventListener("focusin", point);
    $("circuit-names").addEventListener("focusout", unpoint);
    $("circuit-probes").addEventListener("pointerover", point);
    $("circuit-probes").addEventListener("pointerleave", unpoint);
    $("circuit-probes").addEventListener("focusin", point);
    $("circuit-probes").addEventListener("focusout", unpoint);
    $("circuit-again").addEventListener("click", () => { verb("circuit:again"); });
    $("circuit-map").addEventListener("click", (e) => {
        const g = e.target.closest("[data-thing]");
        if (g) choose(g.dataset.thing);
    });
    $("circuit-view-map").addEventListener("click", () => { verb("circuit:map"); });
    $("circuit-view-schematic").addEventListener("click", () => { verb("circuit:schematic"); });
    $("circuit-sheet").addEventListener("click", (e) => {
        const net = e.target.closest("[data-net]");
        if (net) { light(net.dataset.net); return; }
        const g = e.target.closest("[data-thing]");
        if (g) choose(g.dataset.thing);
    });
    $("circuit-nets").addEventListener("click", (e) => {
        const b = e.target.closest("[data-net]");
        if (!b) return;
        light(b.dataset.net);
        root.querySelector(`.circuit-net[data-net="${CSS.escape(b.dataset.net)}"]`)?.focus();
    });
    // A place of the next check pressed is chosen, never let go, and its mark or box
    // brought into view.
    $("circuit-probes").addEventListener("click", (e) => {
        const b = e.target.closest("[data-thing]");
        if (!b) return;
        if (st.chosen !== b.dataset.thing) choose(b.dataset.thing);
        const svg = st.view === "schematic" ? $("circuit-sheet") : $("circuit-map");
        svg.querySelector(`[data-thing="${CSS.escape(b.dataset.thing)}"]`)?.scrollIntoView({ block: "nearest", inline: "nearest" });
    });
    // The sheet is laid out for the room it has, so it is drawn again as that changes.
    if (typeof ResizeObserver === "function") {
        new ResizeObserver(() => {
            if (!st.circuit || st.view !== "schematic" || !st.sheet) return;
            const room = $("circuit-sheet-row").clientWidth;
            if (room && room !== st.room) { st.room = room; drawSheet(); }
        }).observe(root);
    }
    $("circuit-names").addEventListener("click", (e) => {
        const b = e.target.closest("[data-thing]");
        if (!b) return;
        choose(b.dataset.thing);
        root.querySelector(`.circuit-name[data-thing="${CSS.escape(b.dataset.thing)}"]`)?.focus();
    });

    // The command that files the next check's reading, to the clipboard.
    async function copyCommand() {
        const said = $("circuit-copy-said");
        if (!st.command) return { refused: "no check is next" };
        try {
            await navigator.clipboard.writeText(st.command);
            said.textContent = "Copied. Type the reading over VALUE.";
            return { said: "copied" };
        } catch {
            said.textContent = "This browser kept the clipboard to itself: select the command above.";
            return { refused: "the clipboard was not written" };
        }
    }

    async function verb(action) {
        if (!VERBS.includes(action)) return { refused: `${action} is no act of the Circuit window` };
        const what = { "circuit:again": "Read again", "circuit:map": "Map", "circuit:schematic": "Schematic" }[action];
        if (!st.circuit) {
            const refused = "no circuit is shown";
            if (say) say(`${what}: ${refused}`, "error");
            return { refused };
        }
        if (action === "circuit:map" && !placed()) {
            const refused = `nothing of ${st.part}'s circuit has a place kept: it is drawn as its schematic`;
            if (say) say(`${what}: ${refused}`, "error");
            return { refused };
        }
        if (action !== "circuit:again") {
            st.view = action === "circuit:schematic" ? "schematic" : "map";
            drawView(); drawKey();
            const said = st.view === "schematic"
                ? `${st.part}'s circuit as one schematic sheet, ${st.sheet ? st.sheet.symbols.length : 0} boxes`
                : `${st.part}'s board from above`;
            if (say) say(`${what}: ${said}`);
            return { said };
        }
        await load({ again: true });
        const d = diagnosis();
        const said = `${st.board ? `${st.board}'s readings read again` : `no board of ${st.part} has a reading filed`}: ${d.words[0]}`;
        if (say) say(`Read again: ${said}`);
        return { said };
    }

    draw();
    known().catch(() => {});
    return {
        show,
        verb,
        choose,
        light,
        part: () => (st.circuit ? st.part : null),
        has: async (part) => (await known()).parts.some((p) => p.part === part && !p.refused),
        redraw: () => { if (st.circuit) load({ again: true }); },
        net: () => st.net,
        pairs: () => [[$("circuit-again"), "circuit:again"], [$("circuit-view-map"), "circuit:map"], [$("circuit-view-schematic"), "circuit:schematic"]],
    };
}
