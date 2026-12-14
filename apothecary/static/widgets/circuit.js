/* Part › Circuit: a part's board drawn from its circuit's places, and what the readings
 * taken on it say is wrong (apothecary/circuits, /circuits; docs/circuits.md).
 *
 * The part is the one a piece's ring's Part › View › Circuit opened it on, or ⊞ Windows ›
 * Circuit with a piece selected whose part has a circuit. The map is the board from
 * above, its lower-left corner at the lower left: each connector, component and test
 * point that has a place, coloured by the side of the board its nets are on, dashed
 * where its place or what it is was inferred and not read. A thing a failure mode that
 * remains affects is ringed. One chosen, by a click or Enter on it, says what it is, its
 * pins or nets, where each fact came from and what was read there. A pin says how it is
 * known in a word, and what that source says as its tip.
 *
 * Readings are filed at the bench, `apothecary circuit read`, under a board's name. The
 * board drop-down holds the boards filed for this part; Read again asks for them anew.
 * Under the map: what remains and what is ruled out, the check to take next with what
 * each of its outcomes would rule out and the command that files it, and what is held
 * back. Nothing here files a reading or touches a machine.
 *
 * mountCircuit(root, { base, say }) -> handle
 *   show(part, { board })   this part's circuit, the board named (or its first) chosen:
 *                           the part shown, or null where it has no circuit
 *   verb(action)            circuit:again (Read again): { said } or { refused }
 *   choose(name)            the thing of that name chosen on the map: { said } or { refused }
 *   part()                  the part shown, or null
 *   has(part)               whether the part has a circuit kept, asked of the server once
 *   redraw()                its readings again, as the window comes to the front
 *   pairs()                 each control by the ring verb it is, for the addresses
 * `say(text, kind)` is the page's status line, "error" for a refusal.
 */

import { esc } from "/static/board_text.js";

export const VERBS = ["circuit:again"];
const POWER = { off: "power off", on: "power on", cabled: "a cable plugged in" };
const SIDES = { motor: "motor side", logic: "logic side", mains: "mains", both: "across both sides", unknown: "side not known" };
const NS = "http://www.w3.org/2000/svg";

// A source in words: how the fact is known, then what that source says.
const from = (s) => (s ? `${s.how}: ${s.said}` : "");

export function mountCircuit(root, { base = "", say = null } = {}) {
    // part: shown; circuit: its record with its map; boards: those filed for the part;
    // board: the one chosen, or null; read: that board's readings and diagnosis;
    // chosen: the name of the thing chosen on the map.
    const st = { part: null, circuit: null, boards: [], board: null, read: null, chosen: null, known: null, asking: 0 };

    root.innerHTML = `<div class="cards circuit"><div class="card wide" id="circuit-card">
        <div class="k"><span id="circuit-title">Circuit</span></div>
        <p class="s" id="circuit-empty"></p>
        <div class="row" id="circuit-board-row" hidden><label for="circuit-board">board</label>
            <select id="circuit-board" title="The boards readings are filed under for this part, by the name given each at the bench. Its readings and what they say are shown"></select>
            <button type="button" id="circuit-again" title="Ask for the board's readings again: one filed at the bench since is read">Read again</button>
            <span class="s" id="circuit-board-said"></span>
        </div>
        <div id="circuit-map-row" hidden>
            <svg id="circuit-map" xmlns="${NS}" role="group" aria-label="The board from above"></svg>
            <p class="s" id="circuit-key"><span class="key side-motor">motor side</span> <span class="key side-logic">logic side</span> <span class="key side-both">across both</span> <span class="key how-inferred">dashed: inferred</span> <span class="key suspect">ringed: a failure that remains affects it</span></p>
        </div>
        <div class="circuit-chosen" id="circuit-chosen" hidden></div>
        <div class="circuit-said" id="circuit-said" hidden></div>
        <div class="circuit-next" id="circuit-next" hidden></div>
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
    // The names a mode's `affects` reaches on the map: a pin is its connector's.
    const reached = (names) => new Set(names.map((n) => (st.circuit.connectors.some((s) => n.startsWith(`${s.name}.`)) ? n.slice(0, n.lastIndexOf(".")) : n)));
    function suspects() {
        const d = diagnosis();
        const out = new Set();
        if (!d) return out;
        for (const mode of st.circuit.modes) {
            if (d.remain.includes(mode.name)) for (const n of reached(mode.affects)) out.add(n);
        }
        return out;
    }

    function drawMap() {
        const c = st.circuit;
        const svg = $("circuit-map");
        const wide = c.board.wide || 100, deep = c.board.deep || 60;
        svg.setAttribute("viewBox", `-4 -4 ${wide + 8} ${deep + 8}`);
        const marked = suspects();
        const parts = [`<rect class="outline" x="0" y="0" width="${wide}" height="${deep}" rx="2"><title>${esc(c.board.name)}: ${wide} by ${deep} mm (${esc(from(c.board.source))})</title></rect>`];
        for (const t of c.map) {
            const x = t.at.x, y = deep - t.at.y;
            const cls = `thing ${t.kind} side-${t.side} how-${t.how}${marked.has(t.name) ? " suspect" : ""}${st.chosen === t.name ? " chosen" : ""}`;
            const w = t.kind === "connector" ? Math.max(6, t.pins * 2.5 + 2) : 7;
            const shape = t.kind === "point"
                ? `<circle cx="${x}" cy="${y}" r="2.2"/>`
                : `<rect x="${x - w / 2}" y="${y - 3}" width="${w}" height="6" rx="${t.kind === "component" ? 0.6 : 1.4}"/>`;
            parts.push(`<g class="${cls}" data-thing="${esc(t.name)}" tabindex="0" role="button" aria-label="${esc(t.name)}, ${esc(SIDES[t.side])}">${shape}<text x="${x}" y="${y + (y < 10 ? 7.5 : -4.2)}">${esc(t.name)}</text><title>${esc(t.name)}: a ${t.kind === "point" ? "test point" : t.kind}, ${esc(SIDES[t.side])}${t.how === "inferred" ? ", inferred" : ""}</title></g>`);
        }
        svg.innerHTML = parts.join("");
    }

    function drawChosen() {
        const box = $("circuit-chosen");
        const t = st.chosen ? thing(st.chosen) : null;
        box.hidden = !t;
        if (!t) return;
        const c = st.circuit;
        const lines = [];
        if (t.kind === "connector") {
            lines.push(`<p><b>${esc(t.name)}</b> ${esc(t.words || "")}${t.first ? ` Pin 1 is ${esc(t.first)}.` : ""} <span class="src">${esc(from(t.source))}</span></p>`);
            lines.push(`<ol class="pins">${t.pins.map((p) => `<li value="${p.number}"><b>${esc(p.name)}</b> ${p.net ? `on ${esc(p.net)}` : "no net named"}${confirmed(`${t.name}.${p.number}`) ? ' <span class="measured">confirmed by a reading</span>' : ` <span class="src" title="${esc(p.source.said)}">${esc(p.source.how)}</span>`}</li>`).join("")}</ol>`);
        } else if (t.kind === "component") {
            lines.push(`<p><b>${esc(t.name)}</b> ${esc(t.what)}${t.marking ? `, marked ${esc(t.marking)}` : ""}${t.nets.length ? `, across ${esc(t.nets.join(", "))}` : ""}. ${esc(t.words || "")} <span class="src">${esc(from(t.source))}</span></p>`);
        } else {
            lines.push(`<p><b>${esc(t.name)}</b> ${t.net ? `on ${esc(t.net)}` : "no net named"}. ${esc(t.words || "")} <span class="src">${esc(from(t.source))}</span></p>`);
        }
        const here = (ref) => ref === t.name || (t.kind === "connector" && ref.startsWith(`${t.name}.`));
        const read = st.read ? st.read.readings : [];
        const checks = c.checks.filter((k) => k.between.some(here));
        if (checks.length) {
            lines.push(`<ul class="checks">${checks.map((k) => {
                const got = read.find((r) => r.check === k.name);
                return `<li><b>${esc(k.name)}</b>, ${POWER[k.power]}: ${got ? `<span class="measured">read ${esc(got.said.slice(k.name.length + 2))}</span>` : "not read"}. ${esc(k.words)}</li>`;
            }).join("")}</ul>`);
        }
        const d = diagnosis();
        const modes = c.modes.filter((m) => reached(m.affects).has(t.name));
        if (modes.length && d) lines.push(`<p class="s">${modes.map((m) => `${esc(m.title)}: ${d.remain.includes(m.name) ? "remains" : "ruled out"}`).join("; ")}.</p>`);
        box.innerHTML = lines.join("");
    }
    const confirmed = (place) => !!(diagnosis() && diagnosis().confirmed.includes(place));

    function drawSaid() {
        const c = st.circuit, d = diagnosis();
        const said = $("circuit-said"), next = $("circuit-next"), modes = $("circuit-modes"), list = $("circuit-readings");
        said.hidden = next.hidden = modes.hidden = !d;
        if (!d) return;
        said.innerHTML = d.words.map((w) => `<p>${esc(w)}</p>`).join("");
        const board = st.board || "bench";
        if (d.next) {
            const check = c.checks.find((k) => k.name === d.next.check);
            const unit = check.kind === "voltage" ? "volts" : check.kind === "resistance" ? "ohms" : "one of these";
            next.innerHTML = `<p class="s">It may show:</p><ul>${check.outcomes.map((o) => {
                const out = d.next.would[o.name];
                return `<li><b>${esc(o.name)}</b> ${esc(o.words)}${out ? `: rules out ${esc(out.join(", "))}` : ""}</li>`;
            }).join("")}</ul><p class="s">Filed at the bench, as ${esc(unit)}: <code>apothecary circuit read ${esc(board)} ${esc(check.name)} VALUE${st.board ? "" : ` --part ${esc(st.part)}`}</code></p>${d.held.map((h) => `<p class="s held">Held back: ${esc(h.words)}</p>`).join("")}`;
        } else {
            next.innerHTML = d.held.map((h) => `<p class="s held">Held back: ${esc(h.words)}</p>`).join("");
        }
        next.hidden = !next.innerHTML;
        const ruled = Object.fromEntries(d.ruled.map((r) => [r.mode, r]));
        modes.innerHTML = c.modes.map((m) => {
            const out = ruled[m.name];
            return `<li class="${out ? "ruled" : "remains"}" title="${esc(m.words)} Fix: ${esc(m.fix)}"><b>${esc(m.title)}</b> ${out ? `ruled out: ${esc(out.check)} read ${esc(out.outcome)}` : "remains"}</li>`;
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
            for (const id of ["circuit-chosen", "circuit-said", "circuit-next", "circuit-modes", "circuit-readings"]) $(id).hidden = true;
            return;
        }
        const select = $("circuit-board");
        select.innerHTML = st.boards.length
            ? st.boards.map((b) => `<option value="${esc(b.board)}"${b.board === st.board ? " selected" : ""}>${esc(b.board)}</option>`).join("")
            : '<option value="">none read yet</option>';
        select.disabled = !st.boards.length;
        const n = st.read ? st.read.readings.length : 0;
        $("circuit-board-said").textContent = st.board ? `${n} reading${n === 1 ? "" : "s"} that count${n === 1 ? "s" : ""}` : "no board of this part has a reading filed";
        drawMap(); drawChosen(); drawSaid();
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
            st.chosen = null;
        }
        st.part = part;
        await load({ again: true, board });
        return part;
    }

    function choose(name) {
        if (!st.circuit) return { refused: "no circuit is shown" };
        if (!thing(name)) return { refused: `${name} is nothing on this board's map` };
        st.chosen = name;
        drawMap(); drawChosen();
        const t = thing(name);
        return { said: `${name}: ${t.kind === "point" ? "a test point" : `a ${t.kind}`}, chosen on the map` };
    }

    $("circuit-board").addEventListener("change", (e) => { load({ board: e.target.value || null }); });
    $("circuit-again").addEventListener("click", () => { verb("circuit:again"); });
    $("circuit-map").addEventListener("click", (e) => {
        const g = e.target.closest("[data-thing]");
        if (g) choose(g.dataset.thing);
    });
    $("circuit-map").addEventListener("keydown", (e) => {
        const g = e.target.closest("[data-thing]");
        if (!g || (e.key !== "Enter" && e.key !== " ")) return;
        e.preventDefault();
        choose(g.dataset.thing);
        root.querySelector(`[data-thing="${CSS.escape(g.dataset.thing)}"]`)?.focus();
    });

    async function verb(action) {
        if (action !== "circuit:again") return { refused: `${action} is no act of the Circuit window` };
        if (!st.circuit) {
            const refused = "no circuit is shown";
            if (say) say(`Read again: ${refused}`, "error");
            return { refused };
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
        pairs: () => [[$("circuit-again"), "circuit:again"]],
    };
}
