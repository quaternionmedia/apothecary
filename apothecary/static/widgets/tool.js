/* The Tool: the bit in a router or the nozzle on a printer, in windows of its own.
 *
 * A machine's tool is what touches the work, and it is changed more often than anything
 * else on the machine (apothecary/tooling.py). The Tool window shows the one fitted to the
 * machine in front, drawn to its numbers, and lets a person describe another: each of the
 * slot's numbers is the control the Parameters window builds for it (part_controls.js), and
 * What follows says what a toolpath or a slice would take
 * from the tool described before anything is kept. The Rack holds the tools not fitted
 * (apothecary/rack.py), each with a photograph where one was taken, and the Record is the
 * machine's dated list of what was fitted when.
 *
 * Nothing here keeps a machine's numbers. Stage puts the tool described on the machine as
 * its Parameters stage any number, and Keep here keeps what is staged, as it does from
 * Selected: one way of keeping, one record. A photograph of the tool coming off or going on
 * may be chosen before Stage: each is kept on the rack with its tool.
 *
 * Its verbs are cells of the ring (Panels › Machine › Tool): Stage, Revert, and under Rack:
 * To rack, Use, Photo and Remove, the last three on the rack's tool chosen here.
 *
 * mountTool(slot, { base, say, world, sections }) -> handle { act(verb), load(), redraw(),
 *   follow(), state() }
 * world: { machine() -> { site, path } | null, the machine in front;
 *   stage(path, numbers) -> Promise<{ ok, said }>, numbers staged as Parameters stages them;
 *   staged(path) -> {...} | null, what is staged for it where its numbers are open;
 *   keep(path) -> Promise<{ ok, said }>, Keep here;
 *   controlFor(field, value, onStage) -> element, the Parameters window's control;
 *   showSection(id) }
 * sections: an element per section of the Tool's entry in apothecary/systems.py.
 */

const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const FLUTES = { 1: "single-flute", 2: "two-flute", 3: "three-flute", 4: "four-flute" };
const METAL = { brass: "#c9a24a", "hardened steel": "#59616b", "stainless steel": "#aab4c0", ruby: "#c9a24a" };
// How long the controls rest before what would follow is asked.
const REST_MS = 350;

// A tool in words, as its rack row and its staging say it.
export function label(slot, filling) {
    if (!filling) return "";
    if (slot === "nozzle") return `${filling.material} ${filling.diameter} mm nozzle`;
    const flutes = FLUTES[filling.flutes] || `${filling.flutes}-flute`;
    return `${filling.diameter} mm ${flutes} end mill, cuts ${filling.length} mm deep`;
}

// A rack id from a name: lower-case letters, digits and hyphens (apothecary/rack.py's ID).
export function slug(name) {
    const made = String(name || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60);
    return made || "tool";
}

export const same = (a, b) => Boolean(a && b) && Object.keys({ ...a, ...b }).every((k) => String(a[k]) === String(b[k]));

// The tool drawn to its numbers, in a 220 by 200 box: an end mill by its width, flutes and
// cutting length, a nozzle in section by its bore and what it is made of. `ghost` is the
// tool fitted, drawn dashed behind one described in its place.
export function drawing(slot, filling, ghost = null) {
    const W = 220, H = 200;
    const mill = (f, cls) => {
        const d = Number(f.diameter), len = Number(f.length ?? 20), shank = Math.max(len * 0.7, 12);
        const s = Math.min(150 / (len + shank), 110 / Math.max(d, 1));
        const w = d * s, x = (W - w) / 2, top = 14, cut = top + shank * s, end = cut + len * s;
        const n = Math.max(1, Math.min(4, Number(f.flutes) || 2));
        const helix = Array.from({ length: n * 3 }, (_, i) => {
            const y = cut + ((i + 0.5) * (len * s)) / (n * 3);
            return `<path d="M${x} ${y + w * 0.35}L${x + w} ${y - w * 0.35}" class="tool-flute"/>`;
        }).join("");
        return `<g class="${cls}"><rect x="${x}" y="${top}" width="${w}" height="${shank * s}" class="tool-shank"/>`
            + `<rect x="${x}" y="${cut}" width="${w}" height="${len * s}" class="tool-cut"/>${cls === "tool-now" ? helix : ""}`
            + (cls === "tool-now"
                ? `<path d="M${x} ${end + 10}H${x + w}" class="tool-dim"/><text x="${W / 2}" y="${end + 24}" class="tool-said">⌀ ${d} mm</text>`
                  + `<path d="M${x + w + 12} ${cut}V${end}" class="tool-dim"/><text x="${x + w + 18}" y="${(cut + end) / 2 + 4}" class="tool-said left">${len} mm</text>`
                : "")
            + `</g>`;
    };
    const nozzle = (f, cls) => {
        const d = Number(f.diameter), s = 46;  // px per mm of bore, so a 0.4 and a 0.8 read apart
        const bore = Math.max(d * s, 3), cx = W / 2, top = 20, hex = 62, tip = 150, flat = Math.max(bore * 2.2, 14);
        const metal = METAL[f.material] || "#888";
        return `<g class="${cls}"><path d="M${cx - 44} ${top}H${cx + 44}V${top + hex}L${cx + flat / 2} ${tip}H${cx - flat / 2}L${cx - 44} ${top + hex}Z" class="tool-body" style="--metal:${metal}"/>`
            + `<rect x="${cx - bore / 2}" y="${top}" width="${bore}" height="${tip - top}" class="tool-bore"/>`
            + (cls === "tool-now"
                ? (f.material === "ruby" ? `<circle cx="${cx}" cy="${tip - 5}" r="${Math.max(bore, 5)}" class="tool-ruby"/>` : "")
                  + `<path d="M${cx - bore / 2} ${tip + 10}H${cx + bore / 2}" class="tool-dim"/><text x="${cx}" y="${tip + 26}" class="tool-said">bore ${d} mm</text>`
                  + `<text x="${cx}" y="${top + hex / 2 + 4}" class="tool-said on">${esc(f.material)}</text>`
                : "")
            + `</g>`;
    };
    const draw = slot === "nozzle" ? nozzle : mill;
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label(slot, filling))}">`
        + (ghost && !same(ghost, filling) ? draw(ghost, "tool-ghost") : "") + draw(filling, "tool-now") + `</svg>`;
}

export function mountTool(slot, { base = "", say = () => {}, world, sections }) {
    const roots = [slot, sections.follows, sections.rack, sections.record];
    for (const root of roots) root.classList.add("tool-ui");
    const $ = (sel) => { for (const r of roots) { const e = r.querySelector(sel); if (e) return e; } return null; };
    const url = (tail) => `${base}/sites/${encodeURIComponent(at.site)}${tail}`;
    const node = () => url(`/nodes/${encodeURIComponent(at.path)}`);

    let at = null;          // { site, path }: the machine in front
    let tool = null;        // GET .../tool: its slot, what fills it, what follows
    let asked = null;       // POST .../tool/follows: the same for the tool described
    let described = null;   // the slot's numbers as the controls say them
    let rack = [];          // the site's rack, as this machine takes it
    let chosen = null;      // the rack tool the ring's verbs act on
    let none = "Select a printer or a router in Site: its tool is shown here.";
    // The newest load and the newest ask each stand alone: a load while a tool is being
    // asked about does not drop the answer.
    let seq = 0, askSeq = 0, rest = null, heard = null;

    const json = async (response) => {
        const body = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(body.detail || `refused (${response.status})`);
        return body;
    };
    const send = (method, where, body) => fetch(where, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then(json);
    const slotId = () => tool.slot.id;
    const changed = () => Boolean(tool && described && !same(described, tool.filled));
    const numbers = (filling) => Object.fromEntries(tool.fields.map((f) => [f.param, filling[f.name]]));
    // What is staged for the machine's tool where its numbers are open and differ from what is fitted.
    const stagedTool = () => {
        const staged = tool && world.staged(at.path);
        if (!staged) return null;
        const now = Object.fromEntries(tool.fields.map((f) => [f.name, staged[f.param] ?? tool.filled[f.name]]));
        return same(now, tool.filled) ? null : now;
    };

    async function load() {
        const mine = ++seq, machine = world.machine();
        if (!machine) { at = null; tool = null; heard = null; draw(); return; }
        const moved = !at || at.site !== machine.site || at.path !== machine.path;
        at = machine;
        try {
            const [answer, held] = await Promise.all([fetch(`${node()}/tool`).then(json), fetch(url(`/rack?path=${encodeURIComponent(at.path)}`)).then(json)]);
            if (mine !== seq) return;
            const refit = !tool || moved || !same(answer.filled, tool.filled);
            // Asked again with nothing changed (Selected drawn again by a poll), the
            // windows stand as they are: a number being typed keeps its box.
            const said = JSON.stringify([answer, held.tools]);
            const still = !refit && said === heard;
            heard = said;
            tool = answer; rack = held.tools;
            if (refit || !described) { described = { ...tool.filled }; asked = null; }
            if (!rack.some((t) => t.id === chosen)) chosen = null;
            if (still) { drawBar(); if (changed() && !asked) ask(); return; }
        } catch (error) {
            if (mine !== seq) return;
            tool = null; heard = null; none = error.message;
        }
        draw();
        if (changed()) ask();
    }

    async function ask() {
        const mine = ++askSeq;
        if (!changed()) { asked = null; if ($(".tool-refused")) $(".tool-refused").textContent = ""; drawFollows(); drawBar(); return; }
        try {
            const answer = await send("POST", `${node()}/tool/follows`, { filling: described });
            if (mine !== askSeq) return;
            asked = answer; $(".tool-refused").textContent = "";
        } catch (error) {
            if (mine !== askSeq) return;
            asked = null; $(".tool-refused").textContent = error.message;
        }
        drawFollows(); drawBar();
    }

    // The slot's numbers, each the Parameters window's control for it, told here and not
    // staged: Stage stages them.
    function drawFields() {
        const host = $(".tool-fields");
        if (!host) return;
        host.textContent = "";
        for (const f of tool.fields) {
            const el = world.controlFor(f.field, described[f.name], (_name, value) => typed(f.name, value));
            el.dataset.field = f.name;
            host.append(el);
        }
    }

    function draw() {
        if (!tool) {
            slot.innerHTML = `<p class="tool-none">${esc(none)}</p>`;
            sections.follows.innerHTML = sections.rack.innerHTML = sections.record.innerHTML = `<p class="tool-none">No machine's tool is shown.</p>`;
            return;
        }
        const own = tool.slot.from === "kept" ? "kept here" : `as parts/${tool.part} ships it`;
        slot.innerHTML = `
            <div class="tool-head"><b class="tool-machine">${esc(tool.name)}</b> <span class="tool-slot">${esc(tool.slot.name)}</span></div>
            <div class="tool-fitted" title="${esc(tool.slot.feeds)}">Fitted: <span class="tool-fitted-said">${esc(label(slotId(), tool.filled))}</span> · ${esc(own)}</div>
            <div class="tool-bar">
                <button type="button" class="tool-stage" title="Stage the tool described on the machine, as its Parameters stage any number. Keep here keeps it.">Stage on ${esc(tool.name)}</button>
                <button type="button" class="tool-keep" title="Keep the numbers staged for this machine as it is built, in this site">⇩ Keep here</button>
                <button type="button" class="tool-revert" title="The controls back to the tool fitted">Revert</button>
            </div>
            <div class="tool-staged" role="status"></div>
            <div class="tool-refused" role="alert"></div>
            <div class="tool-drawing"></div>
            <div class="tool-fields"></div>
            <div class="tool-photos" title="Optional. Each is kept on the rack with its tool when the tool described is staged.">
                <label><span>Photo, coming off</span><input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" class="tool-photo-off"></label>
                <label><span>Photo, going on</span><input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" class="tool-photo-on"></label>
            </div>
`;
        drawFields(); drawTool(); drawBar(); drawFollows(); drawRack(); drawRecord();
    }

    function drawTool() {
        const holder = $(".tool-drawing");
        if (holder) holder.innerHTML = drawing(slotId(), described, tool.filled);
    }

    function drawBar() {
        if (!tool || !$(".tool-stage")) return;
        const staged = stagedTool(), refused = Boolean($(".tool-refused").textContent);
        $(".tool-stage").disabled = !changed() || refused;
        $(".tool-revert").disabled = !changed();
        $(".tool-keep").disabled = !staged;
        $(".tool-staged").textContent = staged
            ? `Staged on ${tool.name}, not kept: ${label(slotId(), staged)}. ⇩ Keep here keeps it; Revert in Selected lets it go.`
            : "";
        slot.dataset.changed = changed() ? "yes" : "no";
        slot.dataset.staged = staged ? "yes" : "no";
    }

    function drawFollows() {
        if (!tool) return;
        const shown = changed() && asked ? asked : tool;
        const would = shown !== tool;
        sections.follows.dataset.of = would ? "described" : "fitted";
        sections.follows.innerHTML = `<div class="tool-follows-head">${would
            ? `Were <b>${esc(label(slotId(), shown.proposed))}</b> fitted to ${esc(tool.name)} (not kept)`
            : `With <b>${esc(label(slotId(), tool.filled))}</b> fitted to ${esc(tool.name)}`}</div>
            <table class="tool-follows">${shown.follows.map((line) => `<tr class="tool-line" data-state="${esc(line.state)}" data-line="${esc(line.label)}">`
                + `<th>${esc(line.label)}</th><td><div class="tool-value">${esc(line.value)}</div><div class="tool-source">${esc(line.source)}</div></td></tr>`).join("")}</table>`;
    }

    function drawRack() {
        if (!tool) return;
        const mine = rack.filter((t) => t.takes && t.slot === slotId()), others = rack.filter((t) => !(t.takes && t.slot === slotId()));
        const row = (t, takes) => `<li class="tool-row${t.id === chosen ? " chosen" : ""}${t.fitted ? " fitted" : ""}" data-tool="${esc(t.id)}">
                ${t.photo_url ? `<img class="tool-thumb" src="${esc(base + t.photo_url)}?at=${encodeURIComponent(t.kept)}" alt="${esc(t.name)}">` : `<span class="tool-thumb none">no photo</span>`}
                <span class="tool-row-said"><b>${esc(t.name)}</b>${t.fitted ? ` <i class="tool-is-fitted">fitted</i>` : ""}<br>${esc(label(t.slot, t.filling))}${t.allowance ? `<br><span class="tool-allowance" title="${esc(t.allowance.source)}">allowance ${t.allowance.value >= 0 ? "+" : ""}${Number(t.allowance.value).toFixed(3)} mm, measured on ${esc(tool.name)}</span>` : (takes && t.slot === "tool" ? `<br><span class="tool-note">no allowance measured on ${esc(tool.name)}</span>` : "")}${t.note ? `<br><span class="tool-note">${esc(t.note)}</span>` : ""}${takes ? "" : `<br><span class="tool-note">for parts/${esc(t.part)}</span>`}</span>
                <span class="tool-row-acts">${takes ? `<button type="button" class="tool-use" data-tool="${esc(t.id)}" title="Put this tool in the controls and stage it on ${esc(tool.name)}"${t.fitted ? " disabled" : ""}>Use</button>` : ""}
                <button type="button" class="tool-photo" data-tool="${esc(t.id)}" title="Take or choose its photograph">Photo</button>
                <button type="button" class="tool-remove" data-tool="${esc(t.id)}" title="Take it off the rack, its photograph with it">Remove</button></span></li>`;
        sections.rack.innerHTML = `
            <div class="tool-rack-add"><input type="text" class="tool-rack-name" maxlength="80" placeholder="${esc(label(slotId(), described))}" title="A name for the tool described, as it is kept on the rack">
                <button type="button" class="tool-to-rack" title="Keep the tool described on the rack">To rack</button></div>
            <input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" class="tool-photo-file" hidden>
            ${mine.length ? `<ul class="tool-rack">${mine.map((t) => row(t, true)).join("")}</ul>` : `<p class="tool-none">No ${esc(tool.slot.name.toLowerCase())} is kept on ${esc(at.site)}'s rack. To rack keeps the one described.</p>`}
            ${others.length ? `<div class="tool-rack-others">Other machines'</div><ul class="tool-rack">${others.map((t) => row(t, false)).join("")}</ul>` : ""}`;
    }

    function drawRecord() {
        if (!tool) return;
        const lines = tool.record.filter((line) => line.what === tool.slot.name).reverse();
        const saidOf = (filling) => label(slotId(), Object.fromEntries(tool.fields.map((f) => [f.name, filling?.[f.name]])));
        sections.record.innerHTML = lines.length
            ? `<ol class="tool-record">${lines.map((line) => `<li><time>${esc(String(line.at).replace("T", " ").slice(0, 16))}</time> ${esc(saidOf(line.was))} → <b>${esc(saidOf(line.now))}</b></li>`).join("")}</ol>`
            : `<p class="tool-none">${esc(tool.name)}'s ${esc(tool.slot.name.toLowerCase())} has not been changed here: it is as parts/${esc(tool.part)} ships it.</p>`;
    }

    function describe(filling) {
        described = Object.fromEntries(tool.fields.map((f) => [f.name, filling[f.name]]));
        for (const f of tool.fields) { const el = $(`.tool-fields [data-field="${f.name}"]`); if (el && el.setValue) el.setValue(described[f.name]); }
        drawTool(); drawBar();
        const name = $(".tool-rack-name"); if (name) name.placeholder = label(slotId(), described);
        clearTimeout(rest);
        return ask();
    }

    // A tool on the rack with these numbers; kept there under a name of its own if none is.
    async function onRack(filling, name = null) {
        const found = rack.find((t) => t.part === tool.part && t.slot === slotId() && same(t.filling, filling));
        if (found && !name) return found.id;
        const said = name || label(slotId(), filling);
        let id = found ? found.id : slug(said);
        if (!found) for (let n = 2; rack.some((t) => t.id === id); n++) id = `${slug(said).slice(0, 56)}-${n}`;
        const held = await send("PUT", url(`/rack/${encodeURIComponent(id)}?path=${encodeURIComponent(at.path)}`), { name: said, part: tool.part, slot: slotId(), filling, note: found?.note || "" });
        rack = held.tools;
        return id;
    }

    async function photograph(id, file) {
        const r = await fetch(url(`/rack/${encodeURIComponent(id)}/photo`), { method: "PUT", headers: { "Content-Type": file.type || "application/octet-stream" }, body: file });
        await json(r);
    }

    async function stage() {
        if (!changed()) return { refused: "the tool described is the one fitted: change a number first" };
        const off = $(".tool-photo-off")?.files?.[0], on = $(".tool-photo-on")?.files?.[0];
        const kept = [];
        if (off) { await photograph(await onRack(tool.filled), off); kept.push("the one coming off"); }
        if (on) { await photograph(await onRack(described), on); kept.push("the one going on"); }
        const answer = await world.stage(at.path, numbers(described));
        if (!answer.ok) return { refused: answer.said };
        if (kept.length) { rack = (await fetch(url(`/rack?path=${encodeURIComponent(at.path)}`)).then(json)).tools; drawRack(); }
        drawBar();
        return { said: `${label(slotId(), described)} staged on ${tool.name}${kept.length ? `, and a photograph of ${kept.join(" and ")} kept on the rack` : ""}: ⇩ Keep here keeps it` };
    }

    async function act(verb, arg = null) {
        if (!tool) return done({ refused: none });
        const id = arg || chosen;
        const picked = () => rack.find((t) => t.id === id);
        try {
            if (verb === "stage") return done(await stage());
            if (verb === "revert") { await describe(tool.filled); return done({ said: `The controls are back on the ${tool.slot.name.toLowerCase()} fitted to ${tool.name}` }); }
            if (verb === "keep") { const answer = await world.keep(at.path); return done(answer.ok ? { said: answer.said } : { refused: answer.said }); }
            if (verb === "rack") {
                world.showSection("rack");
                const name = ($(".tool-rack-name")?.value || "").trim();
                chosen = await onRack(described, name || label(slotId(), described));
                drawRack();
                return done({ said: `${rack.find((t) => t.id === chosen)?.name} is kept on ${at.site}'s rack` });
            }
            if (!picked()) return done({ refused: "choose a tool on the rack first: click its row" });
            chosen = id;
            if (verb === "use") {
                if (!picked().takes || picked().slot !== slotId()) return done({ refused: `${picked().name} is for parts/${picked().part}, not ${tool.name}` });
                await describe(picked().filling);
                drawRack();
                return done(changed() ? await stage() : { said: `${picked().name} is the one fitted to ${tool.name}` });
            }
            if (verb === "photo") { world.showSection("rack"); drawRack(); $(".tool-photo-file").click(); return { said: null }; }
            if (verb === "remove") {
                const name = picked().name;
                rack = (await fetch(url(`/rack/${encodeURIComponent(id)}?path=${encodeURIComponent(at.path)}`), { method: "DELETE" }).then(json)).tools;
                chosen = null; drawRack();
                return done({ said: `${name} is off ${at.site}'s rack` });
            }
            return done({ refused: `the Tool has no verb ${verb}` });
        } catch (error) { return done({ refused: error.message }); }
    }
    function done(answer) {
        if (answer.refused) say(answer.refused, "error"); else if (answer.said) say(answer.said, "success");
        return answer;
    }

    function toolClicked(event) {
        const button = event.target.closest("button"), row = event.target.closest(".tool-row");
        if (button) {
            const verb = ["stage", "keep", "revert", "use", "photo", "remove"].find((v) => button.classList.contains(`tool-${v}`))
                || (button.classList.contains("tool-to-rack") ? "rack" : null);
            if (verb) { act(verb, button.dataset.tool || null); return; }
        }
        if (row) { chosen = row.dataset.tool; drawRack(); }
    }
    function typed(name, value) {
        if (!tool) return;
        described = { ...described, [name]: value };
        drawTool(); drawBar();
        const rackName = $(".tool-rack-name"); if (rackName) rackName.placeholder = label(slotId(), described);
        clearTimeout(rest);
        rest = setTimeout(ask, REST_MS);
    }
    async function toolChosen(event) {
        if (!event.target.classList.contains("tool-photo-file")) return;
        const file = event.target.files?.[0], id = chosen;
        if (!file || !id) return;
        try {
            await photograph(id, file);
            rack = (await fetch(url(`/rack?path=${encodeURIComponent(at.path)}`)).then(json)).tools;
            drawRack();
            done({ said: `${rack.find((t) => t.id === id)?.name}'s photograph is kept` });
        } catch (error) { done({ refused: error.message }); }
    }
    for (const toolEl of roots) {
        toolEl.addEventListener("click", (event) => toolClicked(event));
        toolEl.addEventListener("change", (event) => toolChosen(event));
    }

    return {
        act, load, redraw: () => { if (tool) { drawTool(); drawBar(); } else load(); },
        // The machine in front may have changed, or what is staged or kept for it.
        follow: () => load(),
        state: () => ({ at, tool, described, asked, rack, chosen, changed: changed(), staged: stagedTool() }),
    };
}
