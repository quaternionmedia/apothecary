/* A member's window: joe's or alfred's, of the Family system (apothecary/systems.py),
 * driven through this server (GET /family/plugins/{name}, apothecary/family/plugins.py),
 * which asks the member: the page never does. Asked again every LOOK_MS while it is in
 * front, and drawn again only when what it says changed, so a choice being made is not
 * drawn away.
 *
 * What it holds, for whichever member: whether the member answers and where, how the hub
 * started it, what its state says, each choice it keeps -- a drop-down of the options it
 * offers, kept by the member as soon as one is chosen (PUT .../settings) -- and its acts:
 * a token handed to it by the hub (POST .../token: made, given straight to the member,
 * never shown; the one it held stops working), its following of the hub started or
 * stopped (POST .../start, .../stop), and, for a member the hub started, the member
 * itself stopped or started again (POST /family/beside/{name}/stop, .../start); joe's
 * Test, a second from its microphone (POST .../test). Each act is also a cell of
 * Panels › Family › <member>, which the page hands to .press(). Under them, the services
 * the hub keeps running for it, and a preview of what it made: joe's last window heard,
 * alfred's latest job with the hub's pictures along it.
 *
 * mountMember(element, name, { base }) fills the element; .load() asks again.
 */

const LOOK_MS = 3000;

export function mountMember(memberWindow, name, { base = "" } = {}) {
    const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    memberWindow.innerHTML = `<div class="family-ui member-ui" data-member="${esc(name)}">`
        + '<p class="member-said"><span class="empty">asking…</span></p><ul class="member-lines"></ul>'
        + '<div class="member-choices"></div><div class="member-acts"></div>'
        + '<p class="member-status" role="status"></p>'
        + '<section class="member-preview" hidden><h4 class="member-preview-title"></h4>'
        + '<ul class="member-preview-lines"></ul><div class="member-preview-pictures"></div></section></div>';
    const status = memberWindow.querySelector(".member-status");
    let said = null, drawn = "", busy = false;

    async function api(path, method = "GET", body = undefined) {
        const r = await fetch(base + path, {
            method,
            headers: body === undefined ? {} : { "Content-Type": "application/json" },
            body: body === undefined ? undefined : JSON.stringify(body),
        });
        const answer = await r.json().catch(() => ({}));
        if (!r.ok) throw new Error(typeof answer.detail === "string" ? answer.detail : r.statusText);
        return answer;
    }

    function processWords(p) {
        if (!p) return "";
        if (p.held) return "; stopped here, by a person";
        return `; started by the hub: ${p.state}, restarted ${p.restarts} times`;
    }

    // Its acts, as the member now stands: each a press.
    function acts(s) {
        const out = [];
        if (s.reachable) {
            out.push(["token", s.token.set ? `Hand ${s.name} a new token` : `Hand ${s.name} a token`,
                "the hub makes it one and gives it to it, shown nowhere; the one it held stops working"]);
            out.push(s.following ? ["stop", s.actions.stop, "it stops following the hub"] : ["start", s.actions.start, "it follows the hub"]);
            if (s.actions.test) out.push(["test", s.actions.test, "a second from the microphone it keeps, and how loud it was; nothing is kept"]);
        }
        if (s.process) {
            out.push(s.process.held ? ["process-start", `Start ${s.name}`, "the hub starts it again, as the server started it"]
                : ["process-stop", `Stop ${s.name}`, "the hub stops it and keeps it stopped until started here, or the server starts again"]);
        }
        return out;
    }

    function render() {
        const s = said;
        const dot = s.reachable ? "ok" : s.in_table ? "warn" : "";
        // It answers at its address, or the reason it does not, which names the address.
        const answers = s.reachable ? ` at ${esc(s.url)} answers` : `: <span class="bad">${esc(s.error)}</span>`;
        memberWindow.querySelector(".member-said").innerHTML = `<span class="dot ${dot}"></span>${esc(s.name)}${answers}${esc(processWords(s.process))}`;
        const token = s.reachable ? [s.token.set ? `holds a token${s.token.from ? ` (${s.token.from})` : ""}` : "holds no token: the hub refuses what it says"] : [];
        // What the hub keeps running for it -- its database, its page -- and how each stands.
        const services = (s.services || []).map((v) => `its ${v.name}: ${v.held ? "stopped here, by a person" : v.state}`);
        memberWindow.querySelector(".member-lines").innerHTML = [...s.lines, ...token, ...services, ...s.problems.map((p) => `its problem: ${p}`)]
            .map((line) => `<li>${esc(line)}</li>`).join("");
        // A preview of what it made: words, and the hub's pictures along it, small.
        const preview = memberWindow.querySelector(".member-preview");
        preview.hidden = !s.preview;
        if (s.preview) {
            preview.querySelector(".member-preview-title").textContent = s.preview.title;
            preview.querySelector(".member-preview-lines").innerHTML = s.preview.lines.map((line) => `<li>${esc(line)}</li>`).join("");
            preview.querySelector(".member-preview-pictures").innerHTML = (s.preview.pictures || []).map((p) =>
                `<figure class="member-preview-picture"><img src="${esc(base + p.src)}" alt="${esc(p.said)}" loading="lazy"><figcaption>${esc(p.said)}</figcaption></figure>`).join("");
        }
        memberWindow.querySelector(".member-choices").innerHTML = s.choices.map((c) => {
            const options = c.options.map((o) => `<option value="${esc(o.key)}"${o.key === (c.value ?? "") ? " selected" : ""}>${esc(o.label)}</option>`).join("");
            const kept = c.from ? ` <span class="from">${esc(c.from)}</span>` : "";
            return `<label class="member-choice-row">${esc(c.label)} <select class="member-choice" data-choice="${esc(c.name)}">${options}</select>${kept}</label>`;
        }).join("");
        // Each act is a cell of Panels › Family › <member> (menu.py's _member): data-ring
        // names it, for the address the page writes beside it.
        memberWindow.querySelector(".member-acts").innerHTML = acts(s).map(([act, label, title]) =>
            `<button type="button" class="member-act" data-act="${act}" data-ring="member:${act}:${esc(name)}" title="${esc(title)}">${esc(label)}</button>`).join(" ");
    }

    async function load() {
        if (busy) return;
        try {
            said = await api(`/family/plugins/${encodeURIComponent(name)}`);
        } catch (err) {
            memberWindow.querySelector(".member-said").textContent = `${name}: ${err.message}`;
            return;
        }
        const words = JSON.stringify(said);
        if (words === drawn) return;
        drawn = words;
        render();
    }

    async function act(how, path, method, body, done) {
        busy = true;
        status.textContent = `${how}…`;
        try {
            const answer = await api(path, method, body);
            if (answer && answer.name === name) said = answer;
            status.textContent = typeof done === "function" ? done(answer) : done;
        } catch (err) {
            status.innerHTML = `<span class="bad">${esc(err.message)}</span>`;
        }
        busy = false;
        drawn = "";
        await load();
    }

    const own = `/family/plugins/${encodeURIComponent(name)}`;
    const PRESSED = {
        token: () => act("handing it a token", `${own}/token`, "POST", undefined, `${name} keeps its new token; the hub keeps only its hash`),
        start: () => act("starting it", `${own}/start`, "POST", undefined, `${name} follows the hub`),
        stop: () => act("stopping it", `${own}/stop`, "POST", undefined, `${name} stopped following the hub`),
        test: () => act("listening for a second", `${own}/test`, "POST", undefined, (answer) => answer.said),
        "process-stop": () => act(`stopping ${name}`, `/family/beside/${encodeURIComponent(name)}/stop`, "POST", undefined, `${name} is stopped until started here`),
        "process-start": () => act(`starting ${name}`, `/family/beside/${encodeURIComponent(name)}/start`, "POST", undefined, `${name} is starting`),
    };

    memberWindow.addEventListener("click", (event) => {
        const pressed = event.target.closest("button.member-act");
        if (pressed && !busy) PRESSED[pressed.dataset.act]?.();
    });
    memberWindow.addEventListener("change", (event) => {
        const chosen = event.target.closest("select.member-choice");
        if (!chosen) return;
        const label = chosen.closest("label")?.firstChild?.textContent?.trim() || chosen.dataset.choice;
        act(`keeping ${label}`, `${own}/settings`, "PUT", { [chosen.dataset.choice]: chosen.value }, `${name} keeps it: ${label}`);
    });

    // An act from the ring (member:<act>:<name>), as its button in the window does it.
    async function press(how) {
        const pressed = PRESSED[how];
        if (!pressed) throw new Error(`${name}'s window has no act ${how}`);
        await pressed();
        return status.textContent;
    }

    const timer = setInterval(() => { if (memberWindow.offsetParent !== null) load(); }, LOOK_MS);
    return { load, redraw: load, press, close: () => clearInterval(timer), state: () => said };
}
