/* Switch: a machine switched between what a person changes on it by hand.
 *
 * Between two jobs a person changes a machine: another bit, another nozzle, the rotary
 * axis bolted on or taken off, another filament, another plate. The server says, for the
 * machine in front, each such thing, what it is now and what it can be switched to, and
 * the setups that switch several at once (apothecary/switching.py, GET .../switches). This
 * window is that answer with a button for each: nothing here knows a router from a
 * printer.
 *
 * A press keeps what was done at the machine (POST .../switch, .../setup) and sends
 * nothing to a board. Where the controller is set for what was switched in by an act of
 * its own, the window says so and offers that act, which is the Machine's and is armed
 * and pressed apart. While a job runs on the machine nothing is switched, and it says why.
 *
 * Its buttons are cells of the ring on the machine: Switch › Setups › a setup, and
 * Switch › a thing › an option.
 *
 * mountSwitch(root, { base, say, world }) -> handle { load(), act(kind, ...), state() }
 * world: { machine() -> { site, path } | null, the machine in front;
 *   switched(answer), the server's answer to a switch, for the page to draw the site by;
 *   settle(action), the act that sets the machine's controller, handed to its Machine }
 */

const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// An id from a name: lower-case letters, digits and hyphens, as a setup's and a plate's is.
export function slug(name) {
    const made = String(name || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40);
    return made || "kept";
}

export function mountSwitch(root, { base = "", say = () => {}, world }) {
    root.classList.add("tool-ui", "switch-ui");
    let at = null;       // { site, path }: the machine in front
    let said = null;     // GET .../switches
    let offer = [];      // the acts that set the controller for what was just switched in
    let none = "Select a printer or a router in Site: what it is switched between is shown here.";
    let seq = 0, heard = null;

    const node = () => `${base}/sites/${encodeURIComponent(at.site)}/nodes/${encodeURIComponent(at.path)}`;
    const json = async (response) => {
        const body = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(body.detail || `refused (${response.status})`);
        return body;
    };
    const send = (method, where, body) => fetch(where, { method, headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) }).then(json);

    async function load() {
        const mine = ++seq, machine = world.machine();
        if (!machine) { at = null; said = null; heard = null; draw(); return; }
        if (!at || at.site !== machine.site || at.path !== machine.path) offer = [];
        at = machine;
        try {
            const answer = await fetch(`${node()}/switches`).then(json);
            if (mine !== seq) return;
            // Asked again with nothing changed, the window stands as it is: a name being
            // typed keeps its box.
            const now = JSON.stringify(answer);
            if (now === heard && said) return;
            heard = now; said = answer;
        } catch (error) {
            if (mine !== seq) return;
            said = null; heard = null; none = error.message;
        }
        draw();
    }

    const off = () => (said.busy ? ` disabled title="${esc(said.busy)}"` : "");

    function drawThing(thing) {
        const gap = thing.controller && thing.controller.gap;
        const settle = thing.settle && (gap || offer.includes(thing.settle));
        return `<section class="switch-thing" data-thing="${esc(thing.id)}">
            <div class="switch-name" title="${esc(thing.feeds)}"><b>${esc(thing.name)}</b> <span class="switch-now">${esc(thing.now)}</span></div>
            <div class="switch-options">${thing.options.map((o) => `<button type="button" class="switch-option" data-thing="${esc(thing.id)}" data-option="${esc(o.id)}" aria-pressed="${o.now ? "true" : "false"}" title="${esc(o.words || o.label)}"${off()}>${esc(o.label)}</button>`).join("")}</div>
            ${gap ? `<div class="switch-gap" role="alert">${esc(gap)}</div>` : ""}
            ${settle ? `<div class="switch-settle">Switching sent nothing to the board. <button type="button" class="switch-settle-act" data-settle="${esc(thing.settle)}" title="Hand this to the machine's own Machine window: its control must be armed there, and the act writes the controller's settings">Set the controller for it…</button></div>` : ""}
            ${thing.names && !thing.options.some((o) => o.now && o.id !== "kept" && o.id !== "shipped" && o.id !== "on") ? `<div class="switch-name-now"><input type="text" class="switch-option-name" data-thing="${esc(thing.id)}" maxlength="40" placeholder="a name for what it is now" title="Keep what this is now as an option of it, under a name: a tool on the site's rack, a plate by its corners"> <button type="button" class="switch-name-keep" data-thing="${esc(thing.id)}">Keep by name</button></div>` : ""}
        </section>`;
    }

    function draw() {
        if (!said) { root.innerHTML = `<p class="switch-none">${esc(none)}</p>`; return; }
        const setups = said.setups || [];
        root.dataset.busy = said.busy ? "yes" : "no";
        root.innerHTML = `
            <div class="switch-head"><b class="switch-machine">${esc(said.name)}</b> <span>as it is switched by hand. A press records what was done at the machine and moves nothing.</span></div>
            ${said.busy ? `<div class="switch-busy" role="alert">Not switched now: ${esc(said.busy)}</div>` : ""}
            <div class="switch-said" role="status"></div>
            <section class="switch-setups">
                <div class="switch-name"><b>Setups</b> <span class="switch-now">several things at once</span></div>
                <div class="switch-options">${setups.map((s) => `<span class="switch-setup-cell"><button type="button" class="switch-setup" data-setup="${esc(s.id)}" aria-pressed="${s.now ? "true" : "false"}" title="${esc([s.description, s.words, s.why].filter(Boolean).join(" · "))}"${s.why ? " disabled" : off()}>${esc(s.name)}</button>${s.from === "kept" ? `<button type="button" class="switch-setup-forget" data-setup="${esc(s.id)}" title="Let go of this setup. The machine stays as it is.">×</button>` : ""}</span>`).join("") || `<span class="switch-none">none yet</span>`}</div>
                <div class="switch-keep-setup"><input type="text" class="switch-setup-name" maxlength="40" placeholder="a name, such as Rotary, 3 mm bit" title="A name for the machine as it is now, kept as a setup of this site's"> <button type="button" class="switch-setup-keep" title="Keep the machine as it is now as a setup: every thing below that has something to be switched back to">Keep as setup</button></div>
            </section>
            ${said.things.map(drawThing).join("")}`;
    }

    function done(answer) {
        if (answer.refused) say(answer.refused, "error"); else if (answer.said) say(answer.said, "success");
        const line = root.querySelector(".switch-said");
        if (line) line.textContent = answer.refused || answer.said || "";
        return answer;
    }

    // The server's answer to a switch taken: drawn here, and handed to the page, which
    // draws the site by it.
    function took(answer, words) {
        const lines = Array.isArray(answer.switched) ? answer.switched : (answer.switched && answer.switched.was !== answer.switched.now ? [answer.switched] : []);
        offer = [].concat(answer.settle || []);
        heard = null; said = answer; draw();
        world.switched(answer);
        const what = lines.map((l) => `${l.name} is ${l.now}`).join("; ");
        return done({ said: what ? `${said.name}: ${what}${offer.length ? ". Nothing was sent to its board" : ""}` : `${said.name} was ${words} already` });
    }

    async function act(kind, a = null, b = null) {
        if (!said) return done({ refused: none });
        try {
            if (kind === "switch") return took(await send("POST", `${node()}/switch`, { thing: a, option: b }), "so");
            if (kind === "setup") return took(await send("POST", `${node()}/setup`, { setup: a }), "set up so");
            if (kind === "keep-setup") {
                const name = (root.querySelector(".switch-setup-name")?.value || "").trim();
                if (!name) return done({ refused: "give the setup a name first" });
                let id = slug(name);
                for (let n = 2; (said.setups || []).some((s) => s.id === id); n++) id = `${slug(name).slice(0, 36)}-${n}`;
                heard = null; said = await send("PUT", `${node()}/setups/${encodeURIComponent(id)}`, { name }); draw();
                return done({ said: `${name} is kept as a setup of ${said.name}` });
            }
            if (kind === "forget-setup") {
                heard = null; said = await send("DELETE", `${node()}/setups/${encodeURIComponent(a)}`); draw();
                return done({ said: `The setup ${a} is let go; ${said.name} stays as it is` });
            }
            if (kind === "name") {
                const name = (root.querySelector(`.switch-option-name[data-thing="${a}"]`)?.value || "").trim();
                if (!name) return done({ refused: "give it a name first" });
                heard = null; said = await send("PUT", `${node()}/switches/${encodeURIComponent(a)}/options/${encodeURIComponent(slug(name))}`, { name }); draw();
                return done({ said: `${name} is kept, and is switched back to by name` });
            }
            if (kind === "settle") { world.settle(a); return { said: null }; }
            return done({ refused: `Switch has no verb ${kind}` });
        } catch (error) { await load(); return done({ refused: error.message }); }
    }

    function switchClicked(event) {
        const button = event.target.closest("button");
        if (!button || button.disabled) return;
        const has = (name) => button.classList.contains(name);
        if (has("switch-option")) act("switch", button.dataset.thing, button.dataset.option);
        else if (has("switch-setup")) act("setup", button.dataset.setup);
        else if (has("switch-setup-keep")) act("keep-setup");
        else if (has("switch-setup-forget")) act("forget-setup", button.dataset.setup);
        else if (has("switch-name-keep")) act("name", button.dataset.thing);
        else if (has("switch-settle-act")) act("settle", button.dataset.settle);
    }
    const switchEl = root;
    switchEl.addEventListener("click", (event) => switchClicked(event));

    return { load, act, state: () => ({ at, said, offer }) };
}
