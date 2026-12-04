/* Instructions: what qmcp holds for apothecary, each with how far it got and what it said.
 *
 * Two parts, top to bottom. qmcp: whether it is configured and answering, in one sentence,
 * and what an instruction sent from here becomes -- recorded only, or acted on once with
 * the runtime named after consent on qmcp's queue (GET /instructions, asked again each time
 * the window is shown, after each one sent, and every POLL_MS while one is going). Sent: qmcp's
 * instructions for apothecary, newest first, each with its status in words and the act's
 * answer when there is one.
 *
 * Ctrl+Enter in the ring sends one (POST /instructions, the page's onAsk); nothing here
 * sends, and nothing here answers a consent: that is a person's, on qmcp's queue.
 *
 * mountInstructions(root, { base, shown }) renders into root; shown() says whether the
 * window is in front of a person, so a poll stops when it is not. load() asks again.
 */

import { stamp } from '/static/format.js';

const MARKUP = `
<div class="instructions-ui">
    <div class="k">qmcp</div>
    <div class="instructions-state"><span class="empty">asking…</span></div>
    <div class="instructions-note note"></div>
    <div class="k">Instructions for apothecary</div>
    <ul class="instructions-list"><li class="empty">–</li></ul>
</div>`;

// How often the list is asked again while an instruction is still going.
export const POLL_MS = 2000;
const GOING = new Set(["asking", "consented", "acting"]);

// What each state of qmcp means for a person here: what still works, and the way on.
const NOTES = {
    "not configured": "Nothing is sent. APOTHECARY_QMCP names a qmcp on this machine; apothecary serve --simulated has a simulated one.",
    "refused": "Nothing is sent there. A qmcp is asked only on this machine.",
    "not answering": "Nothing is sent while it does not answer. It is asked again each time this window is shown.",
};

/* An instruction's status as a person reads it: [kind, words]. */
export function standing(row) {
    const run = row.run || null;
    switch (row.status) {
        case "recorded":
            if (run && run.running) return ["warn", "starting the act"];
            // An act that ended and left the row as it was ended before it asked: no clone,
            // most often. Its own lines say why.
            if (run) return ["bad", "the act ended before it asked; qmcp said:"];
            return ["", "recorded; nothing acts on it"];
        case "unresolved": return ["", "recorded with no project"];
        case "asking": return ["warn", `waiting for consent on qmcp's queue (${row.consent_request_id})`];
        case "consented": return ["warn", "approved on qmcp's queue; starting"];
        case "acting": return ["warn", `acting with ${row.runtime} in ${row.cwd}`];
        case "refused": return ["", "held on qmcp's queue; nothing ran"];
        case "unanswered": return ["", "nobody answered the consent before it expired; nothing ran"];
        case "done": return ["ok", `done with ${row.runtime}`];
        case "failed": return ["bad", `failed with ${row.runtime}${row.exit_code == null ? "" : ` (exit ${row.exit_code})`}`];
        default: return ["", row.status];
    }
}

/* Whether an instruction is still going: asking, approved, acting, or an act starting. */
export const going = (row) => GOING.has(row.status) || !!(row.run && row.run.running && row.status === "recorded");

export function mountInstructions(root, { base = "", shown = () => true } = {}) {
    root.innerHTML = MARKUP;
    const $ = (sel) => root.querySelector(sel);
    const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    let timer = null, asking = null;

    function what(status) {
        if (status.state !== "answering") return NOTES[status.state] || "";
        const where = status.clone ? `in ${status.clone}` : "in the clone apothecary's last act ran in";
        if (status.runtime && /simulated/.test(status.says || ""))
            return `Ctrl+Enter in the ring sends what is typed there. The simulated qmcp records it to act on once with ${status.runtime}, ${where}, after consent. Its queue is inside this server and no page answers it, so an instruction waits here.`;
        return status.runtime
            ? `Ctrl+Enter in the ring sends what is typed there. qmcp acts on it once with ${status.runtime}, ${where}, only after a person approves it on qmcp's queue; nothing is approved here.`
            : "Ctrl+Enter in the ring sends what is typed there. APOTHECARY_QMCP_RUNTIME names no runtime, so an instruction is recorded and nothing acts on it.";
    }

    function render(status) {
        const good = status.state === "answering";
        $(".instructions-state").innerHTML = `<span class="dot ${good ? "ok" : status.state === "not configured" ? "off" : "warn"}"></span>${esc(status.says)}`;
        $(".instructions-note").textContent = what(status);
        const rows = status.instructions || [];
        $(".instructions-list").innerHTML = rows.length ? rows.map((row) => {
            const [kind, words] = standing(row);
            const ended = row.status === "recorded" && row.run && !row.run.running;
            const answer = row.outcome_text ? `<pre class="instructions-answer">${esc(row.outcome_text)}</pre>`
                : ended ? `<pre class="instructions-answer">${esc((row.run.lines || []).map((l) => l.trim()).join("\n"))}</pre>` : "";
            return `<li data-instruction="${esc(row.id)}" data-status="${esc(row.status)}">
                <div class="instructions-text">${esc(row.text)}</div>
                <div class="meta">${esc(String(row.id).slice(0, 8))} · ${esc(row.source)} · ${esc(stamp(row.created_at))}</div>
                <div class="instructions-standing ${kind}">${esc(words)}</div>${answer}
            </li>`;
        }).join("") : '<li class="empty">None yet. Type in the ring, then Ctrl+Enter.</li>';
        return rows.some(going);
    }

    async function load() {
        if (asking) return asking;
        clearTimeout(timer);
        timer = null;
        asking = (async () => {
            let status;
            try {
                const r = await fetch(`${base}/instructions`);
                status = await r.json();
                if (!r.ok) throw new Error(typeof status.detail === "string" ? status.detail : r.statusText);
            } catch (e) {
                $(".instructions-state").innerHTML = `<span class="bad">${esc(e.message)}</span>`;
                return;
            }
            if (render(status) && shown()) timer = setTimeout(load, POLL_MS);
        })();
        try { await asking; } finally { asking = null; }
    }

    load();
    return { load, element: root };
}
