/* A member's window: joe's or alfred's, of the Family system (apothecary/systems.py),
 * driven through this server (GET /family/plugins/{name}, apothecary/family/plugins.py),
 * which asks the member: the page never does. Asked again every LOOK_MS while it is in
 * front, and drawn again only when what it says changed, so a choice being made is not
 * drawn away.
 *
 * What it holds, for whichever member: whether the member answers and where, how the hub
 * started it, its own page as a link where the table names one, what its state says,
 * each choice it keeps -- a drop-down of the options it offers, kept by the member as
 * soon as one is chosen (PUT .../settings) -- and its acts:
 * a token handed to it by the hub (POST .../token: made, given straight to the member,
 * never shown; the one it held stops working), its following of the hub started or
 * stopped (POST .../start, .../stop), and, for a member the hub started, the member
 * itself stopped or started again (POST /family/beside/{name}/stop, .../start); joe's
 * Test, a second from its microphone (POST .../test). Each act is also a cell of
 * Panels › Family › <member>, which the page hands to .press(). Under them, the services
 * the hub keeps running for it, and a preview of what it made: joe's last window heard;
 * alfred's latest job as a timeline to scrub, each of the hub's pictures along it kept
 * apart on the hub and opened whole by a click. Earlier and Later, alfred's ring cells,
 * step it a picture at a time. Above them, what the member told the hub of its newest job
 * and that job's stage, drawn again the moment the hub's stream says a word was kept or
 * the job moved.
 *
 * mountMember(element, name, { base }) fills the element; .load() asks again.
 */

import { clock } from "/static/format.js";

const LOOK_MS = 3000;

export function mountMember(memberWindow, name, { base = "" } = {}) {
    const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    memberWindow.innerHTML = `<div class="family-ui member-ui" data-member="${esc(name)}">`
        + '<p class="member-said"><span class="empty">asking…</span></p><p class="member-page" hidden></p><ul class="member-lines"></ul>'
        + '<section class="member-told" hidden><h4 class="member-told-title"></h4><p class="member-told-job"></p>'
        + '<ol class="member-told-items"></ol></section>'
        + '<div class="member-choices"></div><div class="member-acts"></div>'
        + '<p class="member-status" role="status"></p>'
        + '<section class="member-preview" hidden><h4 class="member-preview-title"></h4>'
        + '<ul class="member-preview-lines"></ul><div class="member-timeline" hidden>'
        + '<img class="member-timeline-picture" alt="" title="Opens this picture whole, in a new tab">'
        + '<p class="member-timeline-said"></p>'
        + '<input type="range" class="member-timeline-at" min="0" max="0" step="1" value="0" aria-label="Where in the job">'
        + '<div class="member-timeline-marks"></div><div class="member-timeline-stages"></div></div></section></div>';
    const status = memberWindow.querySelector(".member-status");
    let said = null, drawn = "", busy = false;
    // The timeline drawn, and where it is scrubbed to, in seconds from the job's start:
    // kept across the window drawn again, so a scrub is never undone by a look.
    let timeline = null, timelineDrawn = "", scrubbed = null;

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
        // Its own page, where the table names one: a link, opened in a new tab.
        const ownPage = memberWindow.querySelector(".member-page");
        ownPage.hidden = !s.page;
        ownPage.innerHTML = s.page ? `its own page: <a href="${esc(s.page)}" target="_blank" rel="noopener" title="Opens ${esc(s.name)}'s own page in a new tab">${esc(s.page)}</a>` : "";
        const token = s.reachable ? [s.token.set ? `holds a token${s.token.from ? ` (${s.token.from})` : ""}` : "holds no token: the hub refuses what it says"] : [];
        // What the hub keeps running for it -- its database, its page -- and how each stands.
        const services = (s.services || []).map((v) => `its ${v.name}: ${v.held ? "stopped here, by a person" : v.state}`);
        memberWindow.querySelector(".member-lines").innerHTML = [...s.lines, ...token, ...services, ...s.problems.map((p) => `its problem: ${p}`)]
            .map((line) => `<li>${esc(line)}</li>`).join("");
        // What it told the hub of its newest job, newest first, and that job as it stands.
        const told = memberWindow.querySelector(".member-told");
        told.hidden = !s.told;
        if (s.told) {
            const j = s.told.job || {};
            told.querySelector(".member-told-title").textContent = `What ${s.name} told the hub`;
            const how = j.running ? `${j.stage || "running"}, ${Math.round((j.progress || 0) * 100)}%` : (j.outcome || "ended");
            told.querySelector(".member-told-job").textContent = `of ${j.part || "a job"}, ${j.id}: ${how}`;
            told.querySelector(".member-told-items").innerHTML = s.told.items.map((t) =>
                `<li><span class="when">${esc(clock(t.at))}</span>${t.stage ? ` <span class="stage">${esc(t.stage)}</span>` : ""} ${esc(t.said)}</li>`).join("");
        }
        // A preview of what it made: words, and a job as a timeline to scrub.
        const preview = memberWindow.querySelector(".member-preview");
        preview.hidden = !s.preview;
        if (s.preview) {
            preview.querySelector(".member-preview-title").textContent = s.preview.title;
            preview.querySelector(".member-preview-lines").innerHTML = s.preview.lines.map((line) => `<li>${esc(line)}</li>`).join("");
            renderTimeline(s.preview.timeline);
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

    // A job's timeline: a slider over its seconds, from its first picture to its last; a
    // tick at each picture, its stages under it, and the picture at or before where it is
    // scrubbed shown with its time, stage and place in the job. Drawn again only when the
    // job's pictures change, and never while a person scrubs it.
    const holder = memberWindow.querySelector(".member-timeline");
    const at = holder.querySelector(".member-timeline-at");
    const span = (t) => {
        const ends = t.pictures.map((p) => p.offset_s);
        return [Math.min(0, ...ends), Math.max(t.seconds || 0, ...ends)];
    };
    const mmss = (s) => `${s < 0 ? "-" : ""}${Math.floor(Math.abs(s) / 60)}:${String(Math.round(Math.abs(s) % 60)).padStart(2, "0")}`;
    function renderTimeline(t) {
        holder.hidden = !(t && t.pictures && t.pictures.length);
        if (holder.hidden) { timeline = null; timelineDrawn = ""; return; }
        const words = JSON.stringify(t);
        if (words === timelineDrawn || document.activeElement === at) return;
        timeline = t; timelineDrawn = words;
        const [lo, hi] = span(t), wide = Math.max(1, hi - lo), pct = (s) => `${(100 * (s - lo)) / wide}%`;
        at.min = String(Math.floor(lo)); at.max = String(Math.ceil(hi));
        holder.querySelector(".member-timeline-marks").innerHTML = t.pictures.map((p) => `<span style="left:${pct(p.offset_s)}"></span>`).join("");
        holder.querySelector(".member-timeline-stages").innerHTML = (t.stages || []).map((g) => {
            const until = g.until_s ?? t.seconds ?? g.from_s;
            return `<span class="stage-${esc(String(g.stage || "").replace(/\s+/g, "-"))}" style="left:${pct(g.from_s)};width:${pct(lo + until - g.from_s)}" title="${esc(g.stage)}">${esc(g.stage)}</span>`;
        }).join("");
        scrub(scrubbed ?? t.pictures[t.pictures.length - 1].offset_s);
    }
    // The picture at or before ``seconds``, else the first.
    function pictureAt(seconds) {
        let found = timeline.pictures[0];
        for (const p of timeline.pictures) if (p.offset_s <= seconds) found = p;
        return found;
    }
    function scrub(seconds) {
        if (!timeline) return null;
        scrubbed = seconds;
        at.value = String(Math.round(seconds));
        const p = pictureAt(seconds), img = holder.querySelector(".member-timeline-picture");
        if (img.dataset.src !== p.src) { img.src = base + p.src; img.dataset.src = p.src; img.dataset.full = base + p.full; img.alt = `${name}'s picture at ${mmss(p.offset_s)} into the job`; }
        const where = [p.stage, p.position].filter(Boolean).join(" · ");
        const words = `${clock(p.at)} · ${mmss(p.offset_s)} into the job${where ? ` · ${where}` : ""}`;
        holder.querySelector(".member-timeline-said").textContent = words;
        return words;
    }
    // Earlier and Later: the picture before or after the one shown.
    function step(by) {
        if (!timeline) return `${name}'s window has no timeline to scrub`;
        const shown = pictureAt(scrubbed ?? 0), n = timeline.pictures.indexOf(shown);
        const next = timeline.pictures[Math.max(0, Math.min(timeline.pictures.length - 1, n + by))];
        return scrub(next.offset_s);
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
        earlier: async () => { status.textContent = step(-1); },
        later: async () => { status.textContent = step(1); },
        "process-stop": () => act(`stopping ${name}`, `/family/beside/${encodeURIComponent(name)}/stop`, "POST", undefined, `${name} is stopped until started here`),
        "process-start": () => act(`starting ${name}`, `/family/beside/${encodeURIComponent(name)}/start`, "POST", undefined, `${name} is starting`),
    };

    memberWindow.addEventListener("click", (event) => {
        const pressed = event.target.closest("button.member-act");
        if (pressed && !busy) PRESSED[pressed.dataset.act]?.();
    });
    memberWindow.addEventListener("input", (event) => {
        if (event.target.closest("input.member-timeline-at")) scrub(Number(at.value));
    });
    const picture = holder.querySelector(".member-timeline-picture");
    picture.addEventListener("click", () => openWhole());
    // The picture shown, whole, in a new tab: kept on the hub apart, for a closer look.
    function openWhole() {
        if (picture.dataset.full) window.open(picture.dataset.full, "_blank", "noopener");
    }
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
    // Told as it happens: the hub's surfaces stream (GET /surfaces/events) says when a
    // member's word is kept (``contributed``) or a job moves (``jobs``), and the window
    // is asked again at once rather than at its next look.
    let soon = null, told = null;
    function follow() {
        if (told || typeof EventSource === "undefined") return;
        told = new EventSource(`${base}/surfaces/events?names=contributed,jobs`);
        told.addEventListener("change", () => {
            clearTimeout(soon);
            soon = setTimeout(() => {
                // Said on the window, so a reader (and a test) sees the stream drew it.
                memberWindow.querySelector(".member-ui").dataset.pushed = String(Date.now());
                drawn = "";
                load();
            }, 200);
        });
    }
    follow();
    return { load, redraw: load, press, close: () => { clearInterval(timer); if (told) told.close(); }, state: () => said };
}
