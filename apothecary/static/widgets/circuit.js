/* Part › Circuit: what to check next on a part's board, the board drawn from its
 * circuit's places, and what the readings taken on it say (apothecary/circuits,
 * /circuits; docs/circuits.md).
 *
 * The part is the one a piece's ring's Part › View › Circuit opened it on, or ⊞ Windows ›
 * Circuit with a piece selected whose part has a circuit.
 *
 * First, what to do: how many failures remain, the check to take next with the power it
 * is taken in, what each thing it may show would rule out, and the command that files it
 * at the bench. Then the map: the board from above, its lower-left corner at the lower
 * left, with the words for its edges, its landmarks in grey and a 10 mm bar. Each
 * connector, component and test point that has a place is a numbered mark, coloured by
 * the side of the board its nets are on; a test point is round. The two places the next
 * check is taken between are marked A and B and joined. A mark has a halo once a reading
 * has ruled something out, stronger the more of the failures that remain reach it, by
 * the thing itself or a net it is on. Where the places came from is said under the map:
 * they are one source for the whole board, and its outline is dashed where that is an
 * inference.
 *
 * Map and Schematic choose which drawing is shown. The schematic is the circuit laid out
 * as one sheet by rule (apothecary/circuits/schematic.py, GET /circuits/{part}/sheet):
 * a box for each connector, component and test point, its reference and the map's number
 * over it, its pins down its right side, and at each pin a short wire and its net's name.
 * Pins with one name are one net; a name pressed lights every pin of that net, and
 * pressed again lets it go. A pin on no net carries a cross. A box wears the same halo
 * and the same A and B as its mark, and is chosen by a click as its mark is. It is the
 * sheet the KiCad file holds, which the link beside the two buttons saves.
 *
 * Under the map every mark is listed by its number and name, a button each: pressed, or
 * its mark clicked, it is chosen, and pressed again it is let go. One chosen says what
 * it is, its pins or nets, where each fact came from, and the checks taken there with
 * what each read. Then every failure, remaining with its fix or ruled out with the
 * reading that did it, and the readings that count.
 *
 * Readings are filed at the bench, `apothecary circuit read`, under a board's name. The
 * board drop-down holds the boards filed for this part; Read again asks for them anew.
 * Nothing here files a reading or touches a machine.
 *
 * mountCircuit(root, { base, say }) -> handle
 *   show(part, { board })   this part's circuit, the board named (or its first) chosen:
 *                           the part shown, or null where it has no circuit
 *   verb(action)            circuit:again (Read again), circuit:map, circuit:schematic
 *                           (the drawing shown): { said } or { refused }
 *   choose(name)            the thing of that name chosen, or let go where it is chosen
 *                           already: { said } or { refused }
 *   part()                  the part shown, or null
 *   has(part)               whether the part has a circuit kept, asked of the server once
 *   redraw()                its readings again, as the window comes to the front
 *   pairs()                 each control by the ring verb it is, for the addresses
 * `say(text, kind)` is the page's status line, "error" for a refusal.
 */

import { esc } from "/static/board_text.js";

export const VERBS = ["circuit:again", "circuit:map", "circuit:schematic"];
const POWER = { off: "power off", on: "power on", cabled: "a cable plugged in" };
const SIDES = { motor: "motor side", logic: "logic side", mains: "mains", both: "across both sides", unknown: "side not known" };
const KINDS = { connector: "connector", component: "component", point: "test point" };
const NS = "http://www.w3.org/2000/svg";

// A source in words: how the fact is known, then what that source says.
const from = (s) => (s ? `${s.how}: ${s.said}` : "");

export function mountCircuit(root, { base = "", say = null } = {}) {
    // part: shown; circuit: its record with its map; boards: those filed for the part;
    // board: the one chosen, or null; read: that board's readings and diagnosis;
    // chosen: the name of the thing chosen on the map.
    // view: "map" or "schematic"; sheet: the circuit as a sheet; net: the net lit on it.
    const st = { part: null, circuit: null, boards: [], board: null, read: null, chosen: null, known: null, asking: 0, view: "map", sheet: null, net: null };

    root.innerHTML = `<div class="cards circuit"><div class="card wide" id="circuit-card">
        <div class="k"><span id="circuit-title">Circuit</span></div>
        <p class="s" id="circuit-empty"></p>
        <div class="row" id="circuit-board-row" hidden><label for="circuit-board">board</label>
            <select id="circuit-board" title="The boards readings are filed under for this part, by the name given each at the bench. Its readings and what they say are shown"></select>
            <button type="button" id="circuit-again" title="Ask for the board's readings again: one filed at the bench since is read">Read again</button>
            <span class="s" id="circuit-board-said"></span>
        </div>
        <div class="circuit-said" id="circuit-said" aria-live="polite" hidden></div>
        <div class="circuit-next" id="circuit-next" hidden></div>
        <div class="row" id="circuit-view-row" hidden>
            <button type="button" id="circuit-view-map" aria-pressed="true" title="The board from above, each thing where it stands">Map</button>
            <button type="button" id="circuit-view-schematic" aria-pressed="false" title="The circuit as one schematic sheet: each thing a box, each pin with its net's name">Schematic</button>
            <a id="circuit-kicad" class="s" download title="The schematic as a KiCad file, its symbols its own: open it in KiCad 10">KiCad file</a>
        </div>
        <div id="circuit-sheet-row" hidden>
            <svg id="circuit-sheet" xmlns="${NS}" role="img" aria-label="The circuit as a schematic sheet: each box is listed under it by its number"></svg>
            <p class="s" id="circuit-sheet-said"></p>
        </div>
        <div id="circuit-map-row" hidden>
            <svg id="circuit-map" xmlns="${NS}" role="img" aria-label="The board from above: each numbered mark is listed under it"></svg>
            <p class="s" id="circuit-placed"></p>
            <ul class="circuit-key" id="circuit-key"></ul>
            <div class="circuit-names" id="circuit-names" role="group" aria-label="The things on the map"></div>
        </div>
        <div class="circuit-chosen" id="circuit-chosen" hidden></div>
        <ul class="circuit-modes" id="circuit-modes" hidden></ul>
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
        if (!st.known || again) st.known = await api("/circuits").catch(() => ({ parts: [], boards: [] }));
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
    // The mark a place is drawn at: a test point's own, a pin's its connector's.
    const markOf = (place) => {
        if (drawn(place)) return place;
        const socket = st.circuit.connectors.find((s) => place.startsWith(`${s.name}.`));
        return socket && drawn(socket.name) ? socket.name : null;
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
        return out;
    }
    // The marks the next check is taken at, in the order it names them.
    function probes() {
        const d = diagnosis();
        if (!d || !d.next) return [];
        const check = st.circuit.checks.find((k) => k.name === d.next.check);
        return check.between.map(markOf).filter(Boolean);
    }

    function drawMap() {
        const c = st.circuit;
        const svg = $("circuit-map");
        const wide = c.board.wide || 100, deep = c.board.deep || 60;
        const pad = 9;
        svg.setAttribute("viewBox", `${-pad} ${-pad} ${wide + 2 * pad} ${deep + 2 * pad}`);
        const y = (v) => deep - v;
        const approx = !c.board.placed || c.board.placed.how === "inferred";
        const parts = [`<rect class="outline${approx ? " approx" : ""}" x="0" y="0" width="${wide}" height="${deep}" rx="2"/>`];
        for (const l of c.board.landmarks || []) {
            parts.push(`<g class="landmark"><rect x="${l.at.x - l.wide / 2}" y="${y(l.at.y) - l.deep / 2}" width="${l.wide}" height="${l.deep}" rx="1"/><title>${esc(l.name)}: a landmark, not part of the circuit kept here</title></g>`);
        }
        const edges = c.board.edges || {};
        if (edges.left) parts.push(`<text class="edge" transform="translate(${-pad / 2 + 1} ${deep / 2}) rotate(-90)">${esc(edges.left)}</text>`);
        if (edges.right) parts.push(`<text class="edge" transform="translate(${wide + pad / 2 - 1} ${deep / 2}) rotate(90)">${esc(edges.right)}</text>`);
        if (edges.top) parts.push(`<text class="edge" x="${wide / 2}" y="${-pad / 2 + 1}">${esc(edges.top)}</text>`);
        if (edges.bottom) parts.push(`<text class="edge" x="${wide / 2}" y="${deep + pad / 2 + 1}">${esc(edges.bottom)}</text>`);
        parts.push(`<g class="scale"><line x1="${wide - 10}" y1="${deep + 3}" x2="${wide}" y2="${deep + 3}"/><text x="${wide - 5}" y="${deep + 7}">10 mm</text></g>`);
        const weigh = weights();
        const at = probes();
        const size = (t) => (t.kind === "connector" ? Math.max(7, t.pins * 2.5 + 2) : 7);
        for (const t of c.map) {
            const x = t.at.x, yy = y(t.at.y), w = size(t);
            const cls = `thing ${t.kind} side-${t.side}${st.chosen === t.name ? " chosen" : ""}`;
            const halo = weigh[t.name]
                ? (t.kind === "point"
                    ? `<circle class="halo" cx="${x}" cy="${yy}" r="5.2" opacity="${(0.25 + 0.75 * weigh[t.name]).toFixed(2)}"/>`
                    : `<rect class="halo" x="${x - w / 2 - 1.6}" y="${yy - 5.1}" width="${w + 3.2}" height="10.2" rx="2.4" opacity="${(0.25 + 0.75 * weigh[t.name]).toFixed(2)}"/>`)
                : "";
            const shape = t.kind === "point"
                ? `<circle class="mark" cx="${x}" cy="${yy}" r="3.4"/>`
                : `<rect class="mark" x="${x - w / 2}" y="${yy - 3.5}" width="${w}" height="7" rx="${t.kind === "component" ? 0.6 : 1.8}"/>`;
            parts.push(`<g class="${cls}" data-thing="${esc(t.name)}">${halo}${shape}<text x="${x}" y="${yy + 1.6}">${t.number}</text><title>${t.number} ${esc(t.name)}: a ${KINDS[t.kind]}, ${esc(SIDES[t.side])}</title></g>`);
        }
        // The next check's two places, lettered and joined, over everything else.
        const spots = at.map(drawn);
        if (spots.length === 2 && spots[0] !== spots[1]) {
            parts.push(`<line class="probe-line" x1="${spots[0].at.x}" y1="${y(spots[0].at.y)}" x2="${spots[1].at.x}" y2="${y(spots[1].at.y)}"/>`);
        }
        const seen = new Set();
        spots.forEach((t, i) => {
            if (seen.has(t.name)) return;
            seen.add(t.name);
            const letter = spots.length === 2 && spots[0] === spots[1] ? "A B" : "AB"[i];
            const up = y(t.at.y) > 12 ? -7.4 : 9.6;
            parts.push(`<g class="probe"><circle cx="${t.at.x}" cy="${y(t.at.y) + up}" r="${letter.length > 1 ? 4.6 : 3.2}"/><text x="${t.at.x}" y="${y(t.at.y) + up + 1.5}">${letter}</text></g>`);
        });
        svg.innerHTML = parts.join("");
    }

    // The schematic: the sheet's boxes, pins, wires and labels, in its own millimetres.
    function drawSheet() {
        const s = st.sheet, svg = $("circuit-sheet");
        if (!s) { svg.innerHTML = ""; return; }
        const c = st.circuit;
        const right = Math.max(...s.symbols.map((y) => y.x + y.wide), ...s.labels.map((l) => l.x + 3 + 1.6 * l.net.length));
        const bottom = Math.max(...s.symbols.map((y) => y.y + y.deep));
        const left = Math.min(...s.symbols.map((y) => y.x)) - 4, top = Math.min(...s.columns.map(() => 20 * 1.27)) - 5;
        svg.setAttribute("viewBox", `${left} ${top} ${right - left + 4} ${bottom - top + 6}`);
        // Drawn at a size its names are read at, four pixels to the sheet's millimetre:
        // a window narrower than that scrolls it sideways.
        svg.style.width = `max(100%, ${Math.round((right - left + 4) * 4)}px)`;
        const weigh = weights(), at = probes();
        const side = (net) => (c.nets.find((n) => n.name === net) || {}).side || "unknown";
        const parts = s.columns.map(([x, title]) => `<text class="column" x="${x}" y="${20 * 1.27}">${esc(title)}</text>`);
        for (const w of s.wires) parts.push(`<line class="wire" x1="${w.x1}" y1="${w.y1}" x2="${w.x2}" y2="${w.y2}"/>`);
        for (const [x, y] of s.unjoined) parts.push(`<path class="unjoined" d="M${x - 0.8} ${y - 0.8}l1.6 1.6m0 -1.6l-1.6 1.6"><title>on no net</title></path>`);
        for (const l of s.labels) {
            parts.push(`<text class="net side-${side(l.net)}${st.net === l.net ? " lit" : ""}" data-net="${esc(l.net)}" x="${l.x + 0.8}" y="${l.y + 1}">${esc(l.net)}</text>`);
        }
        for (const y of s.symbols) {
            const n = drawn(y.name);
            const cls = `box ${y.kind} side-${y.side}${st.chosen === y.name ? " chosen" : ""}`;
            const halo = weigh[y.name] ? `<rect class="halo" x="${y.x - 1.2}" y="${y.y - 1.2}" width="${y.wide + 2.4}" height="${y.deep + 2.4}" rx="1.4" opacity="${(0.25 + 0.75 * weigh[y.name]).toFixed(2)}"/>` : "";
            const letters = at.map((name, i) => (name === y.name ? "AB"[i] : "")).join(" ").trim();
            const pins = y.pins.map((p) => `<line class="pin${st.net && p.net === st.net ? " lit" : ""}" x1="${y.x + y.wide}" y1="${p.y}" x2="${p.x}" y2="${p.y}"/><text class="pin-name" x="${y.x + y.wide - 0.8}" y="${p.y + 0.9}">${esc(p.name)}</text><text class="pin-number" x="${y.x + y.wide + 0.5}" y="${p.y - 0.5}">${esc(p.number)}</text>`).join("");
            parts.push(`<g class="${cls}" data-thing="${esc(y.name)}">${halo}<rect class="mark" x="${y.x}" y="${y.y}" width="${y.wide}" height="${y.deep}" rx="0.6"/><text class="ref" x="${y.x}" y="${y.y - 4.2}">${esc(y.ref)}${n ? ` · ${n.number}` : ""}</text><text class="name" x="${y.x}" y="${y.y - 1.3}">${esc(y.name)}</text>${pins}${letters ? `<g class="probe"><circle cx="${y.x - 3.4}" cy="${y.y + 2.4}" r="${letters.length > 1 ? 3.4 : 2.2}"/><text x="${y.x - 3.4}" y="${y.y + 3.4}">${letters}</text></g>` : ""}<title>${esc(y.ref)} ${esc(y.name)}: a ${KINDS[y.kind]}, ${esc(SIDES[y.side])}</title></g>`);
        }
        svg.innerHTML = parts.join("");
        const lit = st.net ? s.symbols.flatMap((y) => y.pins.filter((p) => p.net === st.net).map((p) => `${y.name} ${p.name}`)) : [];
        const net = st.net ? c.nets.find((n) => n.name === st.net) : null;
        $("circuit-sheet-said").textContent = st.net
            ? `${st.net}${net && net.volts != null ? `, ${net.volts} V` : ""}${net ? `, ${SIDES[net.side]}` : ""}: ${lit.join("; ")}.${net && net.words ? ` ${net.words}` : ""}`
            : "Laid out by rule from the record, not the maker's schematic. A component's pins are its nets: which leg is which is not kept. Press a net's name to light every pin on it.";
    }

    function drawView() {
        const c = st.circuit;
        const sheet = st.view === "schematic";
        $("circuit-view-row").hidden = !c;
        $("circuit-sheet-row").hidden = !c || !sheet;
        $("circuit-map").style.display = sheet ? "none" : "";
        $("circuit-placed").hidden = sheet;
        $("circuit-view-map").setAttribute("aria-pressed", String(!sheet));
        $("circuit-view-schematic").setAttribute("aria-pressed", String(sheet));
        if (c) $("circuit-kicad").href = `${base}/circuits/${encodeURIComponent(st.part)}/schematic.kicad_sch`;
        if (c && sheet) drawSheet();
    }

    function drawKey() {
        const c = st.circuit;
        const placed = c.board.placed || c.board.source;
        $("circuit-placed").textContent = `${c.board.name}, ${c.board.wide} by ${c.board.deep} mm. Places are ${from(placed)}.`;
        const sides = [...new Set(c.map.map((t) => t.side))];
        const rows = sides.map((s) => `<li><span class="swatch side-${s}"></span>${esc(SIDES[s])}</li>`);
        rows.push('<li><span class="swatch round"></span>round: a test point</li>');
        if ((c.board.landmarks || []).length) rows.push('<li><span class="swatch landmark"></span>grey: a landmark, not in the circuit kept</li>');
        if (probes().length) rows.push('<li><span class="swatch probe">A</span>A and B: where the next check is taken</li>');
        if (Object.keys(weights()).length) rows.push('<li><span class="swatch halo"></span>halo: a failure that remains reaches it, stronger the more that do</li>');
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
        const modes = n ? c.modes.filter((m) => reaches(m, n)) : [];
        if (modes.length && d) {
            lines.push(`<p class="sub">Failures that reach it</p><ul class="reach">${modes.map((m) => `<li class="${d.remain.includes(m.name) ? "remains" : "ruled"}">${esc(m.title)}: ${d.remain.includes(m.name) ? "remains" : "ruled out"}</li>`).join("")}</ul>`);
        }
        box.innerHTML = lines.join("");
    }

    function drawSaid() {
        const c = st.circuit, d = diagnosis();
        const said = $("circuit-said"), next = $("circuit-next"), modes = $("circuit-modes"), list = $("circuit-readings");
        said.hidden = next.hidden = modes.hidden = !d;
        if (!d) return;
        said.innerHTML = d.words.map((w) => `<p>${esc(w)}</p>`).join("");
        const board = st.board || "bench";
        const held = d.held.map((h) => `<p class="s held">Held back: ${esc(h.words)}</p>`).join("");
        if (d.next) {
            const check = c.checks.find((k) => k.name === d.next.check);
            const unit = check.kind === "voltage" ? "volts" : check.kind === "resistance" ? "ohms" : "one of these words";
            const at = probes().map((name, i) => `${"AB"[i]} ${drawn(name).number} ${esc(name)}`).join(", ");
            next.innerHTML = `${at ? `<p class="s">On the map: ${at}.</p>` : ""}<p class="s">It may show:</p><ul>${check.outcomes.map((o) => {
                const out = d.next.would[o.name];
                return `<li><b>${esc(o.name)}</b> ${esc(o.words)}${out ? `: rules out ${esc(out.join(", "))}` : ""}</li>`;
            }).join("")}</ul><p class="s">Filed at the bench, as ${esc(unit)}:</p><p><code>apothecary circuit read ${esc(board)} ${esc(check.name)} VALUE${st.board ? "" : ` --part ${esc(st.part)}`}</code></p>${held}`;
        } else {
            next.innerHTML = held;
        }
        next.hidden = !next.innerHTML;
        const ruled = Object.fromEntries(d.ruled.map((r) => [r.mode, r]));
        modes.innerHTML = c.modes.map((m) => {
            const out = ruled[m.name];
            return out
                ? `<li class="ruled"><b>${esc(m.title)}</b> ruled out: ${esc(out.check)} read ${esc(out.outcome)}</li>`
                : `<li class="remains"><b>${esc(m.title)}</b> remains. <span class="why">${esc(m.words)}</span> <span class="fix">Fix: ${esc(m.fix)}</span></li>`;
        }).join("");
        const read = st.read ? st.read.readings : [];
        list.hidden = !read.length;
        list.innerHTML = read.map((r) => `<li>${esc(r.said)}</li>`).join("");
    }

    function draw() {
        const c = st.circuit;
        $("circuit-title").textContent = c ? `Circuit: ${st.part}, ${c.board.name}` : "Circuit";
        $("circuit-empty").hidden = !!c;
        $("circuit-board-row").hidden = $("circuit-map-row").hidden = !c;
        if (!c) {
            $("circuit-empty").textContent = st.part ? `${st.part} has no circuit kept.` : "A piece's ring, Part › View › Circuit, shows its part's board here.";
            for (const id of ["circuit-chosen", "circuit-said", "circuit-next", "circuit-modes", "circuit-readings", "circuit-view-row", "circuit-sheet-row"]) $(id).hidden = true;
            return;
        }
        const select = $("circuit-board");
        select.innerHTML = st.boards.length
            ? st.boards.map((b) => `<option value="${esc(b.board)}"${b.board === st.board ? " selected" : ""}>${esc(b.board)}</option>`).join("")
            : '<option value="">none read yet</option>';
        select.disabled = !st.boards.length;
        const n = st.read ? st.read.readings.length : 0;
        $("circuit-board-said").textContent = st.board ? `${n} reading${n === 1 ? "" : "s"} filed` : "nothing is read on a board of this part yet";
        drawSaid(); drawMap(); drawKey(); drawChosen(); drawView();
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
        return { said: let_go ? `${name} let go` : `${name}: a ${KINDS[t.kind]}, chosen on the map` };
    }

    $("circuit-board").addEventListener("change", (e) => { load({ board: e.target.value || null }); });
    $("circuit-again").addEventListener("click", () => { verb("circuit:again"); });
    $("circuit-map").addEventListener("click", (e) => {
        const g = e.target.closest("[data-thing]");
        if (g) choose(g.dataset.thing);
    });
    $("circuit-view-map").addEventListener("click", () => { verb("circuit:map"); });
    $("circuit-view-schematic").addEventListener("click", () => { verb("circuit:schematic"); });
    $("circuit-sheet").addEventListener("click", (e) => {
        const net = e.target.closest("[data-net]");
        if (net) { st.net = st.net === net.dataset.net ? null : net.dataset.net; drawSheet(); return; }
        const g = e.target.closest("[data-thing]");
        if (g) choose(g.dataset.thing);
    });
    $("circuit-names").addEventListener("click", (e) => {
        const b = e.target.closest("[data-thing]");
        if (!b) return;
        choose(b.dataset.thing);
        root.querySelector(`.circuit-name[data-thing="${CSS.escape(b.dataset.thing)}"]`)?.focus();
    });

    async function verb(action) {
        if (!VERBS.includes(action)) return { refused: `${action} is no act of the Circuit window` };
        const what = { "circuit:again": "Read again", "circuit:map": "Map", "circuit:schematic": "Schematic" }[action];
        if (!st.circuit) {
            const refused = "no circuit is shown";
            if (say) say(`${what}: ${refused}`, "error");
            return { refused };
        }
        if (action !== "circuit:again") {
            st.view = action === "circuit:schematic" ? "schematic" : "map";
            drawView();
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
    return {
        show,
        verb,
        choose,
        part: () => (st.circuit ? st.part : null),
        has: async (part) => (await known()).parts.some((p) => p.part === part && !p.refused),
        redraw: () => { if (st.circuit) load({ again: true }); },
        net: () => st.net,
        pairs: () => [[$("circuit-again"), "circuit:again"], [$("circuit-view-map"), "circuit:map"], [$("circuit-view-schematic"), "circuit:schematic"]],
    };
}
