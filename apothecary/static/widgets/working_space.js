/* Workspace: a site as every kind of evidence has it (apothecary/evidence/,
 * GET /sites/{s}/evidence), and a printer's timeline in it.
 *
 * Its first line, under the title, always names the next step, with the button
 * that takes it: whichever door opened the window, it says what to do.
 *
 * Opened on the site (Panels › Site › Workspace, or ⊞ Windows › Workspace) it
 * is a row per printer a board pinned here drives, each with what it is doing and
 * the button that opens its hour, then every subject the log has said of: each
 * property's value, how it is known and when. Opened on a printer (Camera ›
 * Workspace on its ring, or its row's button) it is that printer's hour: its
 * state as a strip and its heaters as lines, and a row for each camera that looks
 * at it, the frames kept with its polls. A camera row whose device is not this
 * browser's chooses one in place; a printer no camera looks at adds one above it.
 * Every mark, frame and row opens its evidence under the timeline: a frame, a
 * poll's lines.
 *
 * While it is open on a printer it watches the printer's board (boards.js, its
 * one poller) and keeps a frame set with its polls: a frame from each of the
 * printer's cameras whose device is this browser's, when the printer's state
 * changes, at every 5 % of its progress and when a camera is newly this
 * browser's, never closer together than ten seconds -- and once at each park for the
 * camera, the job's stage ``parked``, however close -- each posted with the poll's
 * id (POST /photos/pictures?site=&camera=&poll=). Keep a set now keeps one with
 * the last poll.
 *
 * While a job streamed from here runs on the printer, each of the same cameras is
 * recorded too, video alone, a segment a minute (pictures.js's recordOf; the
 * server's watch document says the length, recording.segment_s), each segment
 * posted with the job's id (POST /photos/recordings?site=&camera=&job=&seconds=).
 * The job's end, a camera no longer this browser's, or the window closed or opened
 * on another printer ends the segment under way and keeps it. The job's end is
 * heard from the board's polls, and also asked of GET /jobs/{id} while it records,
 * because a hidden page polls no board; a segment the server refuses as begun after
 * the end (409 with job_ended) ends the recording too.
 *
 * mountWorkingSpace(root, { base, boards, pictures, siteName, applySite, log }):
 *   boards: the page's board model (boards.js);
 *   pictures: the page's camera verbs (pictures.js): frameOf, recordOf, isMine,
 *     permit, chooseDevice and the cameras this browser has (state.cameras);
 *   siteName(): the site shown; applySite(site): the world drawn again, a camera
 *     added; log(text, kind): the status bar, "bad" a refusal.
 * Answers { open(path), close(), shown(), refresh(), subject(), next() }. Closed,
 * it holds no printer and keeps nothing, and shown() opens it on the site again;
 * an open() overtaken by a later one, or by close(), stops where it is.
 */

import { clock } from "/static/format.js";

const KEEP_EVERY = 0.05;        // a frame set at every 5 % of progress
// What a machine's hour draws over its state: a printer's heaters, a router's spindle,
// each on its own scale. Those the machine's polls said are drawn and named; the rest
// are not there.
const SERIES = [
    { subject: "#heater:hotend0", property: "temperature", name: "hotend", cls: "ws-hotend", most: 300, unit: "°C" },
    { subject: "#heater:bed", property: "temperature", name: "bed", cls: "ws-bed", most: 300, unit: "°C" },
    { subject: "#spindle:main", property: "rpm", name: "spindle", cls: "ws-spindle", most: 24000, unit: "rpm" },
];
// How far a job is: a card's print says it, as does a job streamed from here.
const progressOf = (st) => st.sd_progress ?? (st.job ? st.job.progress : null);
const stepOf = (st) => { const at = progressOf(st); return at == null ? null : Math.floor(at / KEEP_EVERY); };
const KEEP_APART_MS = 10000;    // and never two closer together than this
const SEGMENT_S = 60;           // a job's recording, a segment of this many seconds at a time, unless the server says another
const JOB_CHECK_MS = 15000;     // while recording, the job asked after this often (or each segment, if shorter)
const JOB_MISSING = 3;          // and taken as gone after this many answers in a row that it is not kept
const REOPEN_MS = 30000;        // a camera that would not record is asked again after this long
const POLL_MS = 2000;           // the printer's poll while the window is open on it
const REFRESH_MS = 5000;        // the document asked for again
const WHO = "working-space";
const W = 600, STRIP = 14, LINES = 70;

const MARKUP = `
<div class="panel-ui working-space">
    <div class="ws-head">
        <button type="button" class="ws-back" data-do="site" hidden></button>
        <strong class="ws-title"></strong> <span class="ws-said muted"></span>
    </div>
    <div class="ws-next" role="status"></div>
    <div class="ws-printers"></div>
    <div class="ws-timeline"></div>
    <div class="ws-evidence"></div>
    <table class="ws-subjects"><thead></thead><tbody></tbody></table>
</div>`;

// The first line's buttons, one template each, so the census counts each
// (apothecary/census.py reads controls from markup).
const LEAD_BUTTONS = {
    "add-camera": (label) => `<button type="button" class="ws-add-camera" data-do="add-camera">${label}</button>`,
    keep: () => `<button type="button" class="ws-keep" data-do="keep">Keep a set now</button>`,
};

export function mountWorkingSpace(root, { base = "", boards, pictures, siteName, applySite = null, log = null, world = null, onScrub = null } = {}) {
    root.innerHTML = MARKUP;
    const q = (sel) => root.querySelector(sel);
    const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    const say = (text, kind = "") => { if (log) log(text, kind); };
    const state = {
        // printers: null until the site's machines are read, so none is not said of a site
        // not read yet.
        path: null, watch: null, refused: null, printers: null, doc: null, last: null, next: "",
        kept: { at: 0, state: null, step: null, cameras: "" }, timer: null, unwatch: null, keeping: false,
        // The job being recorded: its id, the site and printer it runs in, each camera's
        // recorder, and how many segments were kept; null while none is.
        recording: null, following: Promise.resolve(),
        turn: 0, closed: false,
        // The frame set shown in the world, by its poll; null follows the newest. `read`
        // is the turn the document was last read in: a document read for another
        // machine, or before this opening, puts nothing in the world.
        scrub: null, read: -1, inWorld: "",
        // The slider's place as last let go: what a move of it is told from (onScrub).
        scrubKept: null,
    };

    async function api(path, opts = {}) {
        const r = await fetch(base + path, { headers: { "Content-Type": "application/json" }, ...opts });
        const body = await r.json().catch(() => ({}));
        if (!r.ok) throw Object.assign(new Error(typeof body.detail === "string" ? body.detail : r.statusText), { status: r.status, body });
        return body;
    }
    const site = () => siteName();
    const siteUrl = () => `/sites/${encodeURIComponent(site())}`;
    const printerUrl = (path) => `${siteUrl()}/evidence/printers/${encodeURIComponent(path)}`;
    const subject = () => (state.path ? `${site()}:${state.path}` : null);

    // --- this browser's cameras, as a camera row has them -------------------------------
    const mine = (cam) => !!(cam.device_id && pictures.isMine(cam.device_id));
    const ready = () => (state.watch ? state.watch.cameras.filter(mine) : []);
    const waiting = () => (state.watch ? state.watch.cameras.filter((c) => !mine(c)) : []);
    const labelOf = (id) => ((pictures.state.cameras || []).find((c) => c.id === id) || {}).label || "this browser's camera";

    // --- keeping a frame set with a poll ------------------------------------------------
    // Due when the state changed, at a new 5 % of progress, or when a camera is newly
    // this browser's, so it has a frame from the next poll on; and once at each park for
    // the camera (slicer/parking.py), the head held clear of the part, however close to
    // the last frame: the frame the park is for.
    const cameras = () => ready().map((c) => c.name).join(",");
    const parked = (st) => !!(st && st.job && st.job.stage === "parked");
    function due(st, now) {
        if (!st || !st.poll || !ready().length) return false;
        if (parked(st) && !state.parkKept) return true;
        if (now - state.kept.at < KEEP_APART_MS) return false;
        const step = stepOf(st);
        return !state.kept.at || st.state !== state.kept.state || step !== state.kept.step || cameras() !== state.kept.cameras;
    }
    async function keepSet(st, { now: asked = false } = {}) {
        const now = Date.now();
        if (state.keeping || !state.watch || !st || !st.poll || (!asked && !due(st, now))) return null;
        state.keeping = true;
        state.kept = { at: now, state: st.state, step: stepOf(st), cameras: cameras() };
        if (parked(st)) state.parkKept = true;
        const kept = [], refused = [], turn = state.turn;
        try {
            for (const cam of ready()) {
                if (turn !== state.turn) break;  // closed, or opened on another, mid-set
                try {
                    const blob = await pictures.frameOf(cam.name);
                    const params = new URLSearchParams({ name: cam.name, site: site(), camera: cam.name, poll: st.poll });
                    await api(`/photos/pictures?${params}`, { method: "POST", body: blob, headers: { "Content-Type": blob.type } });
                    kept.push(cam.name);
                } catch (e) { refused.push(`${cam.name}: ${e.message}`); }
            }
        } finally { state.keeping = false; }
        if (turn !== state.turn) return { kept, refused };  // the window has moved on: not its line
        if (kept.length || refused.length) {
            const did = kept.length ? `a frame from ${kept.join(", ")} kept with the poll at ${hhmm(st.polled_at)}: click one to see it beside the poll's lines` : "no frame kept";
            say(`${state.path} ${st.state}: ${did}${refused.length ? ` -- ${refused.join("; ")}` : ""}`, refused.length && !kept.length ? "bad" : "");
            await refresh();
        }
        return { kept, refused };
    }
    function onBoard(ev) {
        const d = ev.detail || {};
        if (!state.watch || d.port !== state.watch.port || d.what !== "status" || !d.status) return;
        const first = !state.last;
        state.last = d.status;
        if (!parked(d.status)) state.parkKept = false;  // the next park is owed its frame
        if (first) render();
        keepSet(d.status).catch((e) => say(`frames not kept: ${e.message}`, "bad"));
        const st = d.status, turn = state.turn;
        state.following = state.following.then(() => follow(st, turn)).catch((e) => say(`not recorded: ${e.message}`, "bad"));
    }
    window.addEventListener("apothecary:board", onBoard);

    // --- recording a job --------------------------------------------------------------------
    // The job a poll says is streaming from here and running, by its id; null for none.
    const runningJob = (st) => (st && st.job && st.job.running && st.job.job_id ? st.job.job_id : null);
    const recordingNames = () => (state.recording ? [...state.recording.cams.keys()] : []);
    const segmentSeconds = () => (state.watch && state.watch.recording && state.watch.recording.segment_s) || SEGMENT_S;
    // `turn` is the window's when the poll was heard: a poll of a printer the window has
    // since left records nothing, and never another printer's cameras under its job.
    async function follow(st, turn) {
        if (!state.watch || state.closed || turn !== state.turn) return;
        const job = runningJob(st);
        if (state.recording && state.recording.job !== job) await endRecording();
        if (!job) return;
        if (!state.recording) {
            const segment = segmentSeconds();
            state.recording = { job, site: site(), path: state.path, segment, cams: new Map(), refused: new Map(), kept: 0, check: null };
            state.recording.check = setInterval(() => checkJob(state.recording), Math.min(JOB_CHECK_MS, segment * 1000));
            say(`${state.path}'s job ${job} is running: its cameras are recorded while this window is open`);
        }
        const rec = state.recording;
        const here = ready().map((c) => c.name);
        for (const [name, handle] of [...rec.cams]) {
            if (!here.includes(name) && handle) { rec.cams.delete(name); await handle.stop(); }
        }
        for (const name of here) {
            if (turn !== state.turn || state.recording !== rec) break;
            if (rec.cams.has(name) || Date.now() - (rec.refused.get(name) || 0) < REOPEN_MS) continue;
            rec.cams.set(name, null);  // claimed while its camera opens
            try {
                const handle = await pictures.recordOf(name, {
                    seconds: rec.segment,
                    onSegment: (blob, seconds) => keepSegment(rec, name, blob, seconds),
                    onEnded: (why) => { rec.cams.delete(name); rec.refused.set(name, Date.now()); say(why, "bad"); drawLead(); },
                });
                if (state.recording !== rec) { await handle.stop(); continue; }  // ended while it opened
                rec.cams.set(name, handle);
            } catch (e) {
                rec.cams.delete(name);
                rec.refused.set(name, Date.now());
                say(`${name} is not recorded: ${e.message}`, "bad");
            }
        }
        drawLead();
    }
    async function keepSegment(rec, camera, blob, seconds) {
        const params = new URLSearchParams({ site: rec.site, camera, job: rec.job, seconds: Math.max(0.001, seconds).toFixed(3) });
        try {
            const kept = await api(`/photos/recordings?${params}`, { method: "POST", body: blob, headers: { "Content-Type": blob.type } });
            rec.kept += 1;
            if (kept.forgotten && kept.forgotten.length) say(`${kept.forgotten.length} of ${rec.path}'s oldest recordings forgotten, past their budget`);
        } catch (e) {
            say(`${camera}'s segment of job ${rec.job} not kept: ${e.message}`, "bad");
            if (e.status === 409 && e.body && e.body.job_ended) ended(rec);  // begun after the job's end: the job is over
        }
        if (state.recording === rec) drawLead();
    }
    // The job asked after, while it records: a hidden page polls no board, so its end
    // would not be heard from one. A job that says it is no longer running ends it, as do
    // JOB_MISSING answers in a row that it is not kept (one can be a file read at a bad
    // moment); anything else -- an answer that is no job, the hub busy, the network --
    // is asked again next time.
    async function checkJob(rec) {
        if (!rec || state.recording !== rec) return;
        try {
            const job = await api(`/jobs/${encodeURIComponent(rec.job)}`);
            rec.missing = 0;
            if (typeof job.outcome === "string" && job.outcome !== "running") ended(rec);
        } catch (e) {
            if (e.status !== 404) return;
            rec.missing = (rec.missing || 0) + 1;
            if (rec.missing >= JOB_MISSING) ended(rec);
        }
    }
    function ended(rec) {
        state.following = state.following.then(() => (state.recording === rec ? endRecording() : null)).catch(() => {});
    }
    // The segment under way ended and kept, each camera closed again.
    async function endRecording() {
        const rec = state.recording;
        if (!rec) return;
        state.recording = null;
        clearInterval(rec.check);
        await Promise.all([...rec.cams.values()].filter(Boolean).map((h) => h.stop()));
        say(`${rec.path}'s job ${rec.job}: ${rec.kept} segment${rec.kept === 1 ? "" : "s"} of its recording kept`);
        if (!state.closed) drawLead();
    }

    // --- words ---------------------------------------------------------------------------
    const time = (iso) => new Date(iso).getTime();
    const hhmm = (iso) => clock(iso);
    const degrees = (v) => (typeof v === "number" ? Math.round(v * 10) / 10 : esc(v));
    const size = (bytes) => (bytes < 1e6 ? `${Math.ceil(bytes / 1e3)} kB` : bytes < 1e9 ? `${(bytes / 1e6).toFixed(1)} MB` : `${(bytes / 1e9).toFixed(2)} GB`);
    // A subject as a person names it: garage:printer_1#heater:bed is printer_1's bed
    // heater; its id stays in the row's title.
    function named(id) {
        if (id.startsWith("usb:")) return `a board pinned nowhere (${id})`;
        const rest = id.slice(id.indexOf(":") + 1);
        const [where, part] = rest.split("#");
        const thing = where.includes(".") ? `${where.split(".")[0]} › ${where.split(".").pop().replace(/_/g, " ")}` : where;
        if (!part) return thing;
        const [kind, which = ""] = part.split(":");
        const what = kind === "heater" ? `${which.replace(/^hotend0$/, "hotend").replace(/^hotend(\d+)$/, "hotend $1")} heater`
            : kind === "endstop" ? `${which.replace(/_/g, " ")} endstop` : `${kind} ${which}`.trim();
        return `${thing} › ${what}`;
    }
    function value(p) {
        if (p.value === null || p.value === undefined) return `unread: ${esc(p.why)}`;
        if (p.value === true) return "yes";
        if (p.value === false) return "no";
        // A list, a router's pins: its items, as the Machine's Status card shows them.
        if (Array.isArray(p.value)) return p.value.length ? p.value.map(esc).join(" · ") : "none";
        if (typeof p.value === "object") return Object.entries(p.value).map(([k, v]) => `${esc(k)} ${esc(v)}`).join(" · ");
        if (p.unit === "fraction") return `${Math.round(p.value * 100)} %`;
        if (p.unit === "°C") return `${degrees(p.value)} °C`;
        return `${esc(p.value)}${p.unit ? ` ${esc(p.unit)}` : ""}`;
    }
    function known(p) {
        const by = p.origin.kind === "measured" ? "measured by its poll" : esc(p.origin.kind);
        return p.standing === "disagreed" ? `${by}; <span class="ws-bad">its sources disagree</span>`
            : p.standing === "agreed" ? `${by}; its sources agree` : by;
    }
    const props = (doc, s) => (doc.subjects.find((e) => e.subject === s) || { properties: [] }).properties;
    const prop = (doc, s, name) => props(doc, s).find((p) => p.property === name);

    // --- the next step, said and offered ---------------------------------------------------
    function lead() {
        const path = state.path;
        if (!path) {
            if (!state.printers) return { text: `Reading the machines pinned in ${site()}…` };
            if (!state.printers.length) return { text: `No machine is pinned in ${site()} yet: a printer's or a router's Device, on its ring, pins its board, and its polls are kept from then.` };
            return { text: "Choose a machine to see its hour: its state, its readings, the frames its cameras keep, and what each value rests on." };
        }
        if (!state.watch) return { text: `${path} is not watched: ${state.refused || "its board is not known here"}.` };
        if (!state.watch.port) return { text: `${path}'s board is not answering: Device, on ${path}'s ring, pins it, and its polls are kept from then. What the log already holds is below.` };
        if (!state.watch.cameras.length) return { text: `No camera looks at ${path} yet: add one above it, and choose which of this browser's cameras it is.`, buttons: [["add-camera", `Add a camera above ${path}`]] };
        const need = waiting();
        if (need.length) {
            const one = need.length === 1;
            return { text: `${need.map((c) => c.name).join(", ")} ${one ? "has" : "have"} no device in this browser: choose one in ${one ? "its row" : "their rows"} below, and ${one ? "its" : "their"} frames are kept from here.`, buttons: [["add-camera", "Add another camera"]] };
        }
        if (!state.last) return { text: `Waiting for ${path}'s first poll: a frame set is kept with it.` };
        const recording = recordingNames();
        const rec = state.recording;
        const now = recording.length && rec.path === path
            ? `Recording ${recording.join(", ")} while job ${rec.job} runs, a segment ${rec.segment === 60 ? "a minute" : `every ${rec.segment} s`}, ${rec.kept} kept so far. `
            : "";
        return {
            text: `${now}Frames from ${ready().map((c) => c.name).join(", ")} are kept when ${path}'s state changes and at every 5 % of a job, while this window is open. Click a frame or a dot to see what it rests on.`,
            buttons: [["keep", "Keep a set now"], ["add-camera", "Add another camera"]],
        };
    }
    function drawLead() {
        const { text, buttons = [] } = lead();
        state.next = text;
        q(".ws-next").innerHTML = `<span>${esc(text)}</span>${buttons.map(([act, label]) => ` ${LEAD_BUTTONS[act](esc(label))}`).join("")}`;
    }

    // --- the site: a row per printer ----------------------------------------------------------
    function printers(doc) {
        if (state.path) return "";
        return (state.printers || []).map((pr) => {
            const s = pr.subject;
            const st = doc ? prop(doc, s, "state") : null;
            const heat = doc ? SERIES.map((line) => {
                const t = prop(doc, `${s}${line.subject}`, line.property);
                if (!t || t.value == null) return "";
                return line.unit === "°C" ? `${line.name} ${degrees(t.value)} °C` : `${line.name} ${esc(t.value)} ${line.unit}`;
            }).filter(Boolean).join(" · ") : "";
            const heard = st ? (st.current ? "answering now" : `last heard ${hhmm(st.heard_at || st.at)}`) : pr.port ? "not polled yet" : "its board is not answering";
            const cams = pr.cameras.length ? `${pr.cameras.length} camera${pr.cameras.length === 1 ? "" : "s"}` : "no camera";
            return `<div class="ws-printer" data-printer="${esc(pr.path)}"><strong>${esc(pr.path)}</strong> <span>${st ? esc(st.value) : ""}${heat ? ` · ${heat}` : ""}</span> <span class="muted">${heard} · ${cams}</span> <button type="button" class="ws-hour" data-do="hour" data-path="${esc(pr.path)}">${esc(pr.path)}'s hour ›</button></div>`;
        }).join("");
    }

    // --- a printer's hour ------------------------------------------------------------------------
    function timeline(doc) {
        const s = subject();
        if (!s) return "";
        const t0 = time(doc.since), t1 = time(doc.at), span = Math.max(1, t1 - t0);
        const x = (iso) => Math.max(0, Math.min(W, ((time(iso) - t0) / span) * W));
        // The state, as a strip: each span between two changes in its own shade.
        const now = prop(doc, s, "state");
        const moves = doc.transitions.filter((t) => t.subject === s && t.property === "state");
        const bands = [];
        let from = doc.since, was = moves.length ? moves[0].from : now ? now.value : null;
        for (const m of moves) { bands.push([from, m.at, was, m.before]); from = m.at; was = m.to; }
        if (was !== null) bands.push([from, doc.at, was, now ? now.evidence : []]);
        const strip = bands.map(([a, b, v, ev]) => {
            const poll = (ev || []).find((r) => r.kind === "poll");
            return `<rect class="ws-state ws-${esc(v)}" x="${x(a)}" y="0" width="${Math.max(1, x(b) - x(a))}" height="${STRIP}"${poll ? ` data-poll="${esc(poll.id)}"` : ""}><title>${esc(v)} from ${hhmm(a)}</title></rect>`;
        }).join("");
        // Its readings, as lines over the same hour.
        const pointsOf = (line) => doc.series[`${s}${line.subject}|${line.property}`] || [];
        const lines = SERIES.map((line) => {
            const pts = pointsOf(line), { name, cls, most, unit } = line;
            if (!pts.length) return "";
            const y = (v) => STRIP + 4 + LINES - (Math.max(0, Math.min(most, v)) / most) * LINES;
            const d = pts.map(([at, v], i) => `${i ? "L" : "M"}${x(at).toFixed(1)},${y(v).toFixed(1)}`).join(" ") + ` L${W},${y(pts[pts.length - 1][1]).toFixed(1)}`;
            const marks = pts.map(([at, v, poll]) => `<circle cx="${x(at).toFixed(1)}" cy="${y(v).toFixed(1)}" r="2.5" class="${cls}"${poll ? ` data-poll="${esc(poll)}"` : ""}><title>${esc(name)} ${esc(v)} ${unit} at ${hhmm(at)}</title></circle>`).join("");
            return `<path d="${d}" class="${cls}" fill="none"/>${marks}`;
        }).join("");
        const svg = `<svg class="ws-chart" viewBox="0 0 ${W} ${STRIP + LINES + 8}" preserveAspectRatio="none" role="img" aria-label="${esc(state.path)}'s state and readings">${strip}${lines}</svg>`;
        // Named from the hour itself: the states it was in, the readings it has.
        const states = [...new Set(bands.map(([, , word]) => word))].map((word) => `<span><i class="ws-key ws-${esc(word)}"></i>${esc(word)}</span>`);
        const readings = SERIES.filter((line) => pointsOf(line).length).map((line) => `<span><i class="ws-key ws-line ${line.cls}"></i>${line.name}</span>`);
        const legend = `<div class="ws-legend muted">${states.join("")}${readings.join("")}<span>a dot is a poll: click it for its lines</span></div>`;
        // A row per camera that looks at it: what it is in this browser, and the frames
        // kept with its polls.
        const watched = state.watch ? state.watch.cameras : [];
        const cams = watched.map((c) => c.name);
        for (const f of doc.frames) if (f.subjects.includes(s) && !cams.includes(f.camera)) cams.push(f.camera);
        const before = state.watch ? state.watch.frames.frames : 0;
        const rows = cams.map((cam) => {
            const frames = doc.frames.filter((f) => f.camera === cam && f.subjects.includes(s));
            const thumbs = frames.map((f) => `<img class="ws-frame" loading="lazy" alt="${esc(cam)} at ${hhmm(f.at)}" title="${esc(cam)} at ${hhmm(f.at)}: click to see it beside its poll" style="left:${Math.max(4, Math.min(96, (x(f.at) / W) * 100)).toFixed(2)}%" src="${base}/photos/pictures/file?px=256&path=${encodeURIComponent(f.id)}" data-frame="${esc(f.id)}" data-poll="${esc(f.poll)}">`).join("");
            const none = before ? "no frame kept this hour" : "no frame kept yet";
            return `<div class="ws-camera-row" data-camera="${esc(cam)}"><span class="ws-camera-name">${esc(cam)}${device(watched.find((c) => c.name === cam))}</span><div class="ws-frames">${thumbs || `<span class="muted">${none}</span>`}</div></div>`;
        }).join("");
        return `${svg}<div class="ws-axis muted"><span>${hhmm(doc.since)}</span><span>the last hour</span><span>${hhmm(doc.at)}</span></div>${legend}${rows}${scrubber(doc)}${budget()}`;
    }

    // --- the hour's frames in the world -------------------------------------------------
    // The frame sets of the machine in view, oldest first: the frames kept with one poll,
    // a frame from each camera that looked at it then.
    function sets(doc) {
        const s = subject();
        if (!doc || !s) return [];
        const by = new Map();
        for (const f of doc.frames) {
            if (!f.subjects.includes(s)) continue;
            if (!by.has(f.poll)) by.set(f.poll, { poll: f.poll, at: f.at, frames: [] });
            by.get(f.poll).frames.push(f);
        }
        return [...by.values()].sort((a, b) => (a.at < b.at ? -1 : a.at > b.at ? 1 : 0));
    }
    const hhmmss = (at) => clock(at);
    // Which set is shown: the one scrubbed to while the hour still holds it, else the newest.
    function chosen(all) {
        const at = state.scrub === null ? -1 : all.findIndex((set) => set.poll === state.scrub);
        if (at < 0) state.scrub = null;
        return at < 0 ? all.length - 1 : at;
    }
    const scrubSaid = (all, at) => `${hhmmss(all[at].at)} · ${at + 1} of ${all.length}${state.scrub === null ? " · the newest" : ""}`;
    function scrubber(doc) {
        const all = sets(doc);
        if (!all.length) return "";
        const at = chosen(all);
        return `<div class="ws-scrub-row"><label class="ws-scrub-label" for="ws-scrub">in the world</label><input type="range" id="ws-scrub" class="ws-scrub" min="0" max="${all.length - 1}" step="1" value="${at}" title="The frame set drawn in the world, each frame in its cone from where its camera stood: drag to another of the hour's; at the right end it follows the newest. Layers › Pictures and Picture cones show or hide it"><output class="ws-scrub-at" for="ws-scrub">${esc(scrubSaid(all, at))}</output></div>`;
    }
    // The chosen set put in the world, and its thumbnails marked.
    function showInWorld() {
        const all = sets(state.doc);
        const at = all.length ? chosen(all) : -1;
        const shown = at < 0 || state.read !== state.turn ? [] : all[at].frames;
        // Put again only when the set changed: a refresh draws nothing twice.
        const key = shown.map((f) => f.id).join("|");
        // The printer's path: its job frames' row in Layers shows or hides them.
        if (world && key !== state.inWorld) { state.inWorld = key; world.showFrames(shown, { machine: state.path }); }
        const ids = new Set(shown.map((f) => f.id));
        for (const img of root.querySelectorAll(".ws-frame")) img.classList.toggle("ws-in-world", ids.has(img.dataset.frame));
        const out = q(".ws-scrub-at");
        if (out && at >= 0) out.textContent = scrubSaid(all, at);
        return at < 0 ? null : { set: all[at], at, of: all.length };
    }
    // What a camera is in this browser: its device, or the control that chooses one.
    function device(cam) {
        if (!cam) return `<span class="ws-device muted">no longer looks at it</span>`;
        if (mine(cam)) return `<span class="ws-device ws-ok">${esc(labelOf(cam.device_id))}</span>`;
        const here = pictures.state.cameras || [];
        const why = cam.device_id ? "another browser's camera" : "no device yet";
        if (!here.length) return `<span class="ws-device muted">${why}</span><button type="button" class="ws-permit" data-do="permit" data-camera="${esc(cam.name)}">Allow this browser's camera</button>`;
        const options = here.map((c) => `<option value="${esc(c.id)}">${esc(c.label)}</option>`).join("");
        return `<span class="ws-device muted">${why}</span><select class="ws-choose" data-camera="${esc(cam.name)}" aria-label="${esc(cam.name)}'s device"><option value="">choose its device…</option>${options}</select>`;
    }
    function budget() {
        if (!state.watch) return "";
        const f = state.watch.frames;
        const gb = f.budget / 1e9;
        return `<div class="ws-budget muted"><span>${f.frames ? `${f.frames} frame${f.frames === 1 ? "" : "s"} kept, ${size(f.bytes)}` : "no frame kept yet"} of a ${gb.toFixed(gb < 10 ? 1 : 0)} GB budget; past it, the oldest go first.</span> <label>Budget <input class="ws-gb" type="number" min="0.1" step="0.1" value="${gb}"> GB</label> <button type="button" class="ws-budget-set" data-do="budget">Set</button></div>`;
    }

    // --- every subject, and its values ------------------------------------------------------------
    function table(doc) {
        const s = subject();
        const shown = doc.subjects.filter((e) => !s || e.subject === s || e.subject.startsWith(`${s}#`) || e.subject.startsWith(`${s}.`));
        q(".ws-subjects thead").innerHTML = shown.length ? "<tr><th>what</th><th>value</th><th>how it is known</th><th>when</th></tr>" : "";
        return shown.map((e) => `<tr class="ws-subject" title="${esc(e.subject)}"><th colspan="4">${esc(named(e.subject))}</th></tr>` + e.properties.map((p) => {
            const poll = (p.evidence || []).find((r) => r.kind === "poll");
            const heard = p.current ? "now" : `last known ${hhmm(p.heard_at || p.at)}`;
            return `<tr class="ws-property${p.current ? "" : " ws-stale"}"${poll ? ` data-poll="${esc(poll.id)}"` : ""} title="${esc(p.origin.kind)} by ${esc(p.origin.by.name)}${poll ? ": click for the poll's lines" : ""}"><td>${esc(p.property)}</td><td>${value(p)}</td><td>${known(p)}</td><td>${heard}</td></tr>`;
        }).join("")).join("") || `<tr><td class="muted">nothing is said of ${esc(s ? state.path : site())} yet: a machine pinned here says it once it is polled</td></tr>`;
    }
    function render() {
        const doc = state.doc;
        q(".ws-title").textContent = state.path ? `${site()} › ${state.path}` : site();
        const back = q(".ws-back");
        back.hidden = !state.path;
        back.textContent = `‹ ${site()}`;
        drawLead();
        q(".ws-printers").innerHTML = printers(doc);
        if (!doc) return;
        q(".ws-said").textContent = `${doc.observations} observation${doc.observations === 1 ? "" : "s"} in the last hour${doc.unreadable ? `, ${doc.unreadable} line(s) unreadable` : ""}`;
        // Not redrawn under a hand choosing a device or typing a budget.
        const busy = root.contains(document.activeElement) && document.activeElement.matches("select, input");
        if (!busy) q(".ws-timeline").innerHTML = timeline(doc);
        q(".ws-subjects tbody").innerHTML = table(doc);
        showInWorld();
    }

    // --- evidence, opened from a mark, a frame or a row -----------------------------------------
    function opened(html) {
        const pane = q(".ws-evidence");
        pane.innerHTML = `<div class="ws-opened"><button type="button" class="ws-close" data-do="close" aria-label="Close the evidence">×</button>${html}</div>`;
        pane.scrollIntoView({ block: "nearest" });
    }
    async function openPoll(id) {
        const poll = await api(`/evidence/polls/${encodeURIComponent(id)}?space=${encodeURIComponent(site())}`);
        opened(`<strong>The poll at ${hhmm(poll.polled_at)}</strong> · ${esc(poll.port)} · ${esc(poll.state)} · every line the machine sent<pre>${esc((poll.raw || []).join("\n"))}</pre>`);
        say(`the poll at ${hhmm(poll.polled_at)}: every line ${poll.port} sent, under the timeline; × closes it`);
    }
    function openFrame(path, poll) {
        const cam = (path.match(/--([^/]+?)\.[a-z]+$/) || [])[1] || "a camera";
        opened(`<strong>${esc(cam)}'s frame</strong> · kept with <a href="#" data-poll="${esc(poll)}">the poll it rests on</a><img class="ws-frame-large" alt="${esc(path)}" src="${base}/photos/pictures/file?px=1024&path=${encodeURIComponent(path)}">`);
        say(`${cam}'s frame, under the timeline: the poll it rests on shows every line the machine sent then`);
    }

    // --- what a person does here ------------------------------------------------------------------
    async function act(what, el) {
        if (what === "site") { await open(null); say(`the Workspace of ${site()}: ${state.next}`); return; }
        if (what === "hour") { await open(el.dataset.path); say(`${state.path}'s hour in the Workspace: ${state.next}`); return; }
        if (what === "close") { q(".ws-evidence").innerHTML = ""; return; }
        if (what === "keep") {
            const done = await keepSet(state.last, { now: true });
            if (!done) say(`no set kept: ${state.last ? "one is being kept" : `${state.path} has not been polled yet`}`, "bad");
            return;
        }
        if (what === "add-camera") {
            const answer = await api(`${siteUrl()}/cameras`, { method: "POST", body: JSON.stringify({ host: state.path }) });
            if (applySite && answer.site) await applySite(answer.site);
            await rewatch();
            const cam = answer.camera;
            say(cam.lands && cam.lands.host === state.path
                ? `added ${cam.name} above ${state.path}, looking straight down: choose its device in its row`
                : `added ${cam.name} outside ${state.path}: no room is left above it, so it is not one of ${state.path}'s cameras`);
            return;
        }
        if (what === "permit") {
            await pictures.permit("Allow this browser's camera");
            render();
            say(`this browser's cameras are allowed: choose ${el.dataset.camera}'s device in its row`);
            return;
        }
        if (what === "budget") {
            const gb = Number(q(".ws-gb").value);
            if (!(gb > 0)) { say("a budget is a number of gigabytes above nothing", "bad"); return; }
            state.watch = await api(`${printerUrl(state.path)}/budget`, { method: "PUT", body: JSON.stringify({ gb }) });
            document.activeElement.blur();
            render();
            say(`${state.path}'s frames now live under ${gb} GB: past it, the oldest are forgotten as the next are kept`);
        }
    }
    root.addEventListener("click", (ev) => {
        const button = ev.target.closest("[data-do]");
        if (button) { ev.preventDefault(); act(button.dataset.do, button).catch((e) => say(`${button.textContent.trim() || button.dataset.do}: ${e.message}`, "bad")); return; }
        const frame = ev.target.closest("[data-frame]");
        if (frame) { openFrame(frame.dataset.frame, frame.dataset.poll); return; }
        const poll = ev.target.closest("[data-poll]");
        if (poll && poll.dataset.poll) { ev.preventDefault(); openPoll(poll.dataset.poll).catch((e) => say(`poll ${poll.dataset.poll}: ${e.message}`, "bad")); }
    });
    // The scrubber: dragged, the set under it is in the world at once; let go, the status
    // line says which.
    root.addEventListener("input", (ev) => {
        const scrub = ev.target.closest(".ws-scrub");
        if (!scrub) return;
        const all = sets(state.doc), at = Number(scrub.value);
        if (!all[at]) return;
        state.scrub = at === all.length - 1 ? null : all[at].poll;
        showInWorld();
    });
    root.addEventListener("change", (ev) => {
        const scrub = ev.target.closest(".ws-scrub");
        if (scrub) {
            const now = showInWorld();
            if (now) scrubbed(`${state.path}'s frames of ${hhmmss(now.set.at)} in the world`);
            if (now) say(`${state.path}'s frames of ${hhmmss(now.set.at)} in the world, ${now.at + 1} of ${now.of}: ${now.set.frames.map((f) => f.camera).join(", ")}, each in its cone from where it stood${state.scrub === null ? "; the newest, followed as more are kept" : ""}`);
            scrub.blur();
            return;
        }
        const choose = ev.target.closest(".ws-choose");
        if (!choose || !choose.value) return;
        const name = choose.dataset.camera, id = choose.value;
        (async () => {
            await pictures.chooseDevice(name, id);
            choose.blur();
            await rewatch();
            say(`${name} is ${labelOf(id)}: ${state.next}`);
        })().catch((e) => say(`${name}'s device: ${e.message}`, "bad"));
    });

    // --- opening and refreshing ----------------------------------------------------------
    async function refresh() {
        try {
            if (!state.path) state.printers = (await api(`${siteUrl()}/evidence/printers`)).printers;
            const turn = state.turn;
            state.doc = await api(`${siteUrl()}/evidence`);
            state.read = turn;
            // What the printer's kept frames take, as the document has it now.
            const taken = state.watch && state.doc.frame_sizes[subject()];
            if (taken) state.watch.frames = { frames: taken.frames, bytes: taken.bytes, budget: taken.budget };
            render();
        } catch (e) { q(".ws-said").textContent = `not read: ${e.message}`; }
    }
    // What the printer is watched with, asked again: a camera added, a device chosen.
    async function rewatch() {
        const turn = state.turn;
        const watch = await api(printerUrl(state.path));
        if (turn !== state.turn) return;
        state.watch = watch;
        await refresh();
    }
    // Stopped, it holds no printer: a poll another window asks for keeps nothing here, and
    // a job's recording ends with the segment under way kept.
    function stop() {
        state.turn += 1;
        state.following = state.following.then(endRecording).catch(() => {});
        clearInterval(state.timer); state.timer = null;
        if (state.unwatch) { state.unwatch(); state.unwatch = null; }
        state.watch = null;
        state.scrub = null; state.scrubKept = null;
        // No machine in view: none of its frames in the world.
        if (world && state.inWorld) { state.inWorld = ""; world.showFrames([]); }
    }
    async function open(path = null) {
        stop();
        const turn = state.turn;
        state.closed = false;
        state.path = path; state.last = null; state.refused = null;
        if (!path) state.printers = null;  // the site's, read again: another site's may be loaded
        state.kept = { at: 0, state: null, step: null, cameras: "" };
        q(".ws-evidence").innerHTML = "";
        q(".ws-timeline").innerHTML = "";
        render();
        if (path) {
            try {
                const watch = await api(printerUrl(path));
                if (turn !== state.turn) return null;
                state.watch = watch;
                if (watch.port) state.unwatch = boards.watch(watch.port, WHO, { kind: "printer", interval: POLL_MS });
            } catch (e) { if (turn === state.turn) state.refused = e.message; }
        }
        await refresh();
        if (turn !== state.turn) return null;
        state.timer = setInterval(refresh, REFRESH_MS);
        return state.watch;
    }
    function close() { stop(); state.closed = true; }
    // The slider moved a set earlier or later (a printer's Camera › Frame before, Later
    // frame): what the status line says of it.
    // The slider let go somewhere else than it was: told, for the world's history.
    function scrubbed(said) {
        if (state.scrub === state.scrubKept) return;
        const before = state.scrubKept;
        state.scrubKept = state.scrub;
        if (onScrub) onScrub(before, state.scrub, said);
    }
    // The slider put at a set by its poll (null: the newest, followed), as undo and redo
    // put it; a set the hour no longer holds is the newest.
    function scrubTo(poll) {
        const all = sets(state.doc);
        state.scrub = poll;
        const at = all.length ? chosen(all) : -1;
        state.scrubKept = state.scrub;
        const scrub = q(".ws-scrub");
        if (scrub && at >= 0) scrub.value = String(at);
        showInWorld();
    }
    function step(by) {
        const all = sets(state.doc);
        if (!state.path || !all.length) return `${state.path || site()} has no frame kept this hour to show in the world`;
        const at = Math.max(0, Math.min(all.length - 1, chosen(all) + by));
        state.scrub = at === all.length - 1 ? null : all[at].poll;
        const scrub = q(".ws-scrub");
        if (scrub) scrub.value = String(at);
        const now = showInWorld();
        scrubbed(`${state.path}'s frames of ${hhmmss(now.set.at)} in the world`);
        return `${state.path}'s frames of ${hhmmss(now.set.at)} in the world, ${now.at + 1} of ${now.of}${state.scrub === null ? ": the newest" : ""}`;
    }

    return {
        open, close, refresh, step, scrubTo,
        shown: () => (state.closed ? open(null) : refresh()),
        subject: () => state.path,
        next: () => state.next,
        destroy() { stop(); window.removeEventListener("apothecary:board", onBoard); },
    };
}
