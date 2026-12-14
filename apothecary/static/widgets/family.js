/* Family: who the family is, and what the hub delivered. The Members and Deliveries
 * windows of the Family system (apothecary/systems.py), read from GET /family/ and GET
 * /family/beside, asked again every LOOK_MS while a window is in front.
 *
 * Members: each member, how it is reached, its state where the hub started it, and its
 * door -- a member whose own page the table names (GET /family/roster's `page`) to that
 * page in a new tab, always; else one beside the hub to its address in a new tab, always;
 * else a member hosted here to the window of the node its next step names, and a pull
 * member, read by a page, nowhere. Which node a hosted member leads to is the Procedure
 * window's to say (its doorOf), so with that window not yet open a hosted member is no
 * door. Under them, each member the
 * table names and whether it holds a token (GET /family/roster): a member with a window
 * of its own (`windows`, widgets/member.js) is handed one there, straight from the hub,
 * and any other by `apothecary family token NAME`, shown once at the command line.
 * Deliveries: the hub's audit, newest first, each delivery's step, member, status,
 * milliseconds and the instance that took it; the member's name is the door it is in
 * Members.
 *
 * mountFamily({ members, deliveries }, { base, doorOf, open, windows }) fills the two
 * elements.
 */

const LOOK_MS = 2000;

const REACHED = { local: "hosted here", push: "beside the hub", pull: "read by a page" };

export function mountFamily({ members, deliveries }, { base = "", doorOf = () => null, open = null, windows = [] } = {}) {
    members.innerHTML = '<div class="family-ui"><div class="family-members"><span class="empty">asking…</span></div>'
        + '<ul class="family-tokens" data-testid="family-tokens"></ul></div>';
    deliveries.innerHTML = '<div class="family-ui"><ol class="family-deliveries"><li class="empty">asking…</li></ol></div>';
    const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    let family = {}, started = {}, last = [], roster = [], drawn = "", timer = null;

    async function api(path) {
        const r = await fetch(base + path);
        const body = await r.json().catch(() => ({}));
        if (!r.ok) throw new Error(typeof body.detail === "string" ? body.detail : r.statusText);
        return body;
    }

    // A member's own page, where the table names one, is its door whatever the Procedure
    // window says; else its door is that window's.
    const pageOf = (who) => roster.find((m) => m.name === who)?.page || null;
    function doorFor(who, how) {
        const page = pageOf(who);
        if (page) return { url: page, title: `opens its page, ${page}, in a new tab` };
        // A member beside the hub is a door to its address, whether the Procedure window
        // is open or not.
        if (how.via === "push" && how.url) return { url: how.url, title: `opens ${how.url} in a new tab` };
        return doorOf(who, how);
    }

    function renderMembers() {
        const rows = Object.entries(family).sort(([a], [b]) => a.localeCompare(b));
        members.querySelector(".family-members").innerHTML = rows.map(([who, how]) => {
            const state = started[who]?.state;
            const dot = how.via === "pull" ? "off" : state && state !== "up" ? "warn" : "ok";
            const words = state && state !== "up" ? ` (${state})` : "";
            const reached = state ? `${REACHED[how.via]}, started by the hub: ${state}, restarted ${started[who].restarts} times` : REACHED[how.via] || how.via;
            const door = doorFor(who, how);
            const title = door ? `${reached}; ${door.title}` : reached;
            const inner = `<span class="dot ${dot}"></span>${esc(who)}${esc(words)}`;
            if (!door) return `<span class="family-member" title="${esc(title)}">${inner}</span>`;
            return `<button type="button" class="family-member" data-member="${esc(who)}" title="${esc(title)}">${inner}</button>`;
        }).join("");
    }

    // The members a token is for: those the table names, beside the hub or read by a page,
    // and where each gets one: its window, where it has one, else the command line.
    function renderTokens() {
        const rows = roster.filter((m) => ["push", "pull", "start"].includes(m.via));
        members.querySelector(".family-tokens").innerHTML = rows.map((m) => {
            const held = m.token ? "holds a token" : "holds no token: the hub refuses what it says";
            const from = windows.includes(m.name) ? `its window, Family › ${m.name}, hands it one`
                : `\`apothecary family token ${m.name}\` makes it one`;
            return `<li class="family-token-row" data-testid="family-token-${esc(m.name)}"><span class="who">${esc(m.name)}</span> ${esc(held)}; ${esc(from)}</li>`;
        }).join("");
    }

    function renderDeliveries() {
        const rows = [...last].reverse();
        deliveries.querySelector(".family-deliveries").innerHTML = rows.length ? rows.map((d) => {
            const answered = d.status === null || d.status === undefined ? (d.done ? "no answer" : "not read yet") : `answered ${d.status}`;
            const ms = d.ms === null || d.ms === undefined ? "" : ` in ${d.ms} ms`;
            const error = d.error ? ` · <span class="bad">${esc(d.error)}</span>` : "";
            const instance = d.instance ? ` · ${esc(d.instance)}` : "";
            const cue = d.cue && typeof d.cue === "object" ? `step ${d.cue.number ?? ""} ${d.cue.name ?? ""}`.trim() : String(d.cue ?? "");
            // The member a delivery went to is the door its name is in Members.
            const door = doorFor(d.member, family[d.member] || {});
            const who = door
                ? `<button type="button" class="family-member who" data-member="${esc(d.member)}" title="${esc(door.title)}">${esc(d.member)}</button>`
                : `<span class="who">${esc(d.member)}</span>`;
            return `<li class="family-delivery"><span class="cue">${esc(cue)}</span> ${who} ${esc(answered)}${esc(ms)}${instance}${error}</li>`;
        }).join("") : '<li class="empty">nothing delivered yet</li>';
    }

    // Drawn again only when what it says changed, so a door pressed is not drawn away.
    async function load() {
        try {
            [{ members: family, last }, started, { members: roster }] = await Promise.all([api("/family/"), api("/family/beside"), api("/family/roster")]);
        } catch (err) {
            members.querySelector(".family-members").textContent = `Family: ${err.message}`;
            return;
        }
        const doors = Object.entries(family).map(([who, how]) => doorFor(who, how)?.node || doorFor(who, how)?.url || null);
        const words = JSON.stringify([family, started, last, doors, roster]);
        if (words === drawn) return;
        drawn = words;
        renderMembers();
        renderTokens();
        renderDeliveries();
    }

    function through(who) {
        const door = doorFor(who, family[who] || {});
        if (!door) return;
        if (door.url) window.open(door.url, "_blank", "noopener");
        else if (open) open(door.node);
    }

    for (const held of [members, deliveries]) {
        held.addEventListener("click", (event) => {
            const pressed = event.target.closest("button.family-member");
            if (pressed) through(pressed.dataset.member);
        });
    }

    // A window of the system is in front: asked again until none is.
    const inFront = () => members.offsetParent !== null || deliveries.offsetParent !== null;
    timer = setInterval(() => { if (inFront()) load(); }, LOOK_MS);

    return { load, redraw: load, through, close: () => clearInterval(timer) };
}
