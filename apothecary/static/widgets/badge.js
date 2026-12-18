/* Badge: a face or a word engraved in a plate, composed in a window of the Part group
 * (parts/badge; docs/viewer.md, Two windows of the Part group).
 *
 * For the badge selected -- a piece built from parts/badge: in the universe, where every
 * part stands, or in any site that holds one -- its numbers are its editor's (Part ›
 * Edit), and the window stages them there and applies them, so the world draws what is
 * composed. A face is chosen of six, each drawn after its emoji, or the word, staged as
 * its kind and face and drawn at once. A face is made at one of four sizes, tiny to
 * large, each the numbers the part gives for that diameter (parts/badge's sized): the end
 * mill that cuts it, its strokes, its plate, a hole to hang it by and a skin that keeps a
 * small one in its stock. The word is typed and its font chosen, or a
 * face's diameter, tool and hanging hole set, with the controls the Parameters window builds
 * (part_controls.js), staged there too and drawn once they rest. ⚒ Print and ⚒ Cut make
 * the badge drawn on the first printer or router of any site that makes it, as ⚒ Make
 * does, that machine's site opened with the variant drawn: ⚒ Cut is greyed for a word,
 * which the router does not cut, saying why.
 *
 * Each face's button, and the word's, is a cell of the badge's ring, Part › View › Badge,
 * and wears its address in its title; ⚒ Print and ⚒ Cut do what a part's Slice and
 * Toolpath cells do, on the first machine of each kind that makes it, as ⚒ Make does.
 *
 * mountBadge(root, world) -> { follow(), refresh(), act(verb), state() }
 *   follow: the badge selected, its editor opened and read; refresh: what that editor has
 *   staged read again, nothing opened (the window brought forward).
 *   world: { selected() -> { key, ref } | null,
 *            editor(key) -> Promise<{ fields, staged } | null>, the part's editor opened on it,
 *            staged(key) -> {...} | null, what its editor has staged, where it is open,
 *            stage(key, name, value) -> Promise, a value staged as its control in Parameters
 *            stages it, once the editor is there to take it,
 *            apply(key) -> Promise<{ said } | { refused }>,
 *            make(key, kind) -> Promise<{ said } | { refused }>,
 *            controlFor(field, value, onStage) -> element, the Parameters window's control,
 *            addressOf(action) -> string | null, say(text, kind) }
 *   act: "face:<name>" | "word" | "size:<name>" | "make:printer" | "make:router" -> Promise<{ said } | { refused }>
 */

const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// The part this window composes; its faces in their order, each with its emoji, then the
// word; what of a face and of a word it shows of the part's numbers (the rest are in
// Parameters).
export const PART = "badge";
export const CHOICES = [
    ["open", "😮", "Open"], ["smile", "🙂", "Smile"], ["neutral", "😐", "Neutral"],
    ["wink", "😉", "Wink"], ["frown", "🙁", "Frown"], ["grin", "😀", "Grin"], ["word", "✎", "Word"],
];
const SHOWN = { face: ["diameter", "tool", "hang_hole"], word: ["text", "font", "text_size", "width", "height", "hang_hole"] };
// A face's sizes by name, each the numbers parts/badge's sized() gives for its diameter
// (tests/test_badge_part.py holds the two equal).
export const SIZES = {
    tiny: { diameter: 12, tool: 1, stroke: 1, thickness: 2, depth: 0.6, hang_hole: 1.5, skin: 0.3, stock_margin: 5 },
    small: { diameter: 20, tool: 2, stroke: 2, thickness: 2, depth: 0.6, hang_hole: 2, skin: 0.3, stock_margin: 5 },
    medium: { diameter: 40, tool: 3, stroke: 3, thickness: 3, depth: 1, hang_hole: 3, skin: 0.3, stock_margin: 6 },
    large: { diameter: 80, tool: 6, stroke: 6, thickness: 6, depth: 2, hang_hole: 0, skin: 0, stock_margin: 10 },
};
// The router does not cut a word, in the part's own words (parts/badge's Refused).
export const NOT_CUT = "a word is printed, not cut: its letters are a font's outlines, which the router's one end mill cannot follow -- choose a face to cut, or make the word on a printer";
// How long the controls rest before what is staged is drawn.
const REST_MS = 700;

const STYLE = `
.badge-window { padding: 8px 10px; font-size: 13px; line-height: 1.4; }
.badge-window .badge-faces { display: flex; flex-wrap: wrap; gap: 6px; margin: 6px 0; }
.badge-window .badge-face { font-size: 18px; min-width: 2.2em; }
.badge-window .badge-face[aria-pressed="true"], .badge-window .badge-size[aria-pressed="true"] { outline: 2px solid var(--group-part, #a9c868); }
.badge-window .badge-sizes { display: flex; flex-wrap: wrap; gap: 6px; margin: 6px 0; align-items: baseline; }
.badge-window .badge-fields .param { margin: 4px 0; }
.badge-window .badge-makes { display: flex; gap: 8px; margin: 8px 0 4px; }
.badge-window .badge-said { margin: 4px 0; opacity: 0.85; font-size: 12px; }`;

export function mountBadge(root, world) {
    if (!document.getElementById("badge-window-style")) {
        const style = document.createElement("style");
        style.id = "badge-window-style";
        style.textContent = STYLE;
        document.head.append(style);
    }
    const badgeEl = root;
    badgeEl.classList.add("badge-window");
    let subject = null;  // { key, ref }
    let staged = {};     // the editor's staged numbers, as last read
    let fields = [];     // the part's fields, as its editor describes them
    let note = "";
    let resting = null;
    let reading = null;  // the badge's editor being read, as follow() reads it
    let painted = null;  // the kind the controls were drawn for

    const taught = (action) => { const at = world.addressOf ? world.addressOf(action) : null; return at ? ` · ⌗${at}` : ""; };
    const kind = () => (staged.kind === "word" ? "word" : "face");
    const chosen = () => (kind() === "word" ? "word" : staged.face || "smile");
    // The size the face stands at: its name where every number is that size's, else null.
    const sizeNow = () => Object.keys(SIZES).find((name) => Object.entries(SIZES[name]).every(([k, v]) => Number(staged[k]) === v)) || null;
    const said = (text) => { note = text || ""; const el = badgeEl.querySelector(".badge-said"); if (el) el.textContent = note; };

    function head() {
        return kind() === "word"
            ? `the word ${esc(staged.text ?? "")} in ${esc(staged.font ?? "")}. It can be printed.`
            : `the face ${esc((CHOICES.find(([n]) => n === chosen()) || [])[1] || "")} ${esc(chosen())}. It can be printed, or cut on the router.`;
    }

    function paint() {
        if (!subject) {
            badgeEl.innerHTML = `<p class="section-empty badge-none">${esc(note || "Click the badge in the universe to compose it here as a face or a word.")}</p>`;
            return;
        }
        const word = kind() === "word";
        painted = kind();
        badgeEl.innerHTML = `
            <div class="badge-head"><strong>${esc(subject.key)}</strong>: <span class="badge-what">${head()}</span></div>
            <div class="badge-faces" role="group" aria-label="A face, or the word">${CHOICES.map(([name, emoji, label]) => `<button type="button" class="badge-face" data-face="${name}" aria-pressed="${chosen() === name}" aria-label="${esc(label)}" title="${esc(`${label}: staged and drawn${taught(name === "word" ? "part:badge:word" : `part:badge:face:${name}`)}`)}">${emoji}</button>`).join("")}</div>
            ${word ? "" : `<div class="badge-sizes" role="group" aria-label="A face's size">${Object.entries(SIZES).map(([name, n]) => `<button type="button" class="badge-size" data-size="${name}" aria-pressed="${sizeNow() === name}" title="${esc(name)}: ${n.diameter} mm across, cut with a ${n.tool} mm end mill${n.hang_hole ? `, a ${n.hang_hole} mm hole to hang it by` : ""}${n.skin ? ", left in its stock on a skin" : ""}${taught(`part:badge:size:${name}`)}">${esc(name)} ${n.diameter}</button>`).join("")}</div>`}
            <div class="badge-fields"></div>
            <div class="badge-makes">${[["printer", "⚒ Print", "sliced"], ["router", "⚒ Cut", "its toolpath is written"]].map(([machine, label, how]) => `<button type="button" class="badge-make" data-make="${machine}"${machine === "router" && word ? ` disabled title="${esc(`Disabled: ${NOT_CUT}`)}"` : ` title="${esc(`Takes the badge as drawn to the first ${machine} that makes it, as ⚒ Make does. That site opens, and the variant is chosen under makes and ${how}. Pressing ▶ is left to you.`)}"`}>${label}</button>`).join("")}</div>
            <p class="badge-said">${esc(note)}</p>`;
        const host = badgeEl.querySelector(".badge-fields");
        for (const name of SHOWN[kind()]) {
            const field = fields.find((f) => f.name === name);
            if (field) host.append(world.controlFor(field, staged[name], (n, value) => staging(n, value)));
        }
    }

    // The badge selected followed, its editor opened and read when it is another.
    // What waits to be drawn is the badge's it was staged on: another selected, it is let go.
    async function follow() {
        const now = world.selected();
        if (!now || now.ref !== PART) {
            const was = subject;
            subject = null;
            rest(null);
            // A piece that is no badge: the window is greyed and says why, by the page's
            // one answer for every window (panels.js setApplies). Nothing is written here.
            const stale = was || note !== "" || !badgeEl.querySelector(".badge-none");
            note = "";
            if (stale) paint();
            return;
        }
        // The badge followed already, or being read: done once its numbers are read.
        if (subject && subject.key === now.key) return reading;
        rest(null);
        subject = now;
        reading = read();
        await reading;
    }

    // The draw waiting for the controls to rest: set, or let go (``null``).
    function rest(work) {
        clearTimeout(resting);
        resting = work ? setTimeout(() => { resting = null; work(); }, REST_MS) : null;
    }

    // The editor's fields and what it has staged, read again, and drawn.
    async function read() {
        const editor = subject ? await world.editor(subject.key) : null;
        if (!subject) return;
        if (!editor) { note = `${subject.key}: its numbers did not open`; paint(); return; }
        staged = { ...editor.staged };
        fields = editor.fields || [];
        paint();
    }

    // A value staged from the window's controls, as Parameters stages it; drawn once they
    // rest, or by the caller (``now``).
    async function staging(name, value, { now = false } = {}) {
        if (!subject) return;
        staged[name] = value;
        const key = subject.key;
        const done = world.stage(key, name, value);
        const what = badgeEl.querySelector(".badge-what");
        if (what) what.innerHTML = head();
        rest(null);
        await done;
        if (now || subject?.key !== key) return;
        rest(async () => {
            const done = await world.apply(key);
            if (subject?.key === key && !done.superseded) said(done.refused || done.said);
        });
    }

    // What the editor has staged, read again without opening anything: the controls drawn
    // again only for another kind, so one being typed in keeps its place.
    function refresh() {
        if (!subject) return;
        const now = world.staged(subject.key);
        if (!now) return;
        staged = now;
        if (painted !== kind()) { paint(); return; }
        const what = badgeEl.querySelector(".badge-what");
        if (what) what.innerHTML = head();
        for (const button of badgeEl.querySelectorAll(".badge-face")) button.setAttribute("aria-pressed", String(button.dataset.face === chosen()));
        for (const button of badgeEl.querySelectorAll(".badge-size")) button.setAttribute("aria-pressed", String(button.dataset.size === sizeNow()));
    }

    async function act(verb) {
        if (!subject) return { refused: "the Badge window composes the badge selected: select parts/badge, in the universe" };
        const [what, name] = verb.split(":");
        if (what === "face" || what === "word") {
            // The kind, then the face where it is one, staged as Parameters stages them,
            // then drawn now rather than once the controls rest.
            if (what === "face" && !CHOICES.some(([n]) => n === name && n !== "word")) return { refused: `the badge has no face ${name}` };
            const key = subject.key;
            rest(null);
            await staging("kind", what === "word" ? "word" : "face", { now: true });
            if (what === "face") await staging("face", name, { now: true });
            const done = await world.apply(key);
            // A newer choice stopped this one's render: that one says what is drawn.
            if (done.superseded || subject?.key !== key) return done;
            await read();
            const named = what === "word" ? "the word" : `${(CHOICES.find(([n]) => n === name) || [])[1]} ${name}`;
            const answer = done.refused ? done : { said: `${key}: ${named} drawn` };
            said(answer.refused || answer.said);
            return answer;
        }
        if (what === "size") {
            // Every number of the size staged as Parameters stages them, then drawn now.
            const size = SIZES[name];
            if (!size) return { refused: `the badge has no size ${name}` };
            if (kind() === "word") return { refused: "a size is a face's: a word's plate is set by its width and height" };
            const key = subject.key;
            rest(null);
            for (const [field, value] of Object.entries(size)) await staging(field, value, { now: true });
            const done = await world.apply(key);
            if (done.superseded || subject?.key !== key) return done;
            await read();
            const answer = done.refused ? done : { said: `${key}: ${name}, ${size.diameter} mm across, drawn. The router cuts it with a ${size.tool} mm end mill.` };
            said(answer.refused || answer.said);
            return answer;
        }
        if (what === "make") {
            if (name === "router" && kind() === "word") return { refused: NOT_CUT };
            // What is typed and not yet drawn is drawn first, so what is made is what the
            // window says.
            const key = subject.key;
            if (resting) {
                rest(null);
                const drawn = await world.apply(key);
                if (drawn.refused) return drawn;
                if (subject?.key !== key) return { refused: `${key} is no longer selected: nothing made` };
            }
            return world.make(key, name);
        }
        return { refused: `the Badge window has no ${verb}` };
    }

    async function clicked(ev) {
        const button = ev.target.closest("button[data-face], button[data-size], button[data-make]");
        if (!button || button.disabled) return;
        const face = button.dataset.face || (button.dataset.size ? `size:${button.dataset.size}` : null);
        const done = await act(button.dataset.size ? face : face ? (face === "word" ? "word" : `face:${face}`) : `make:${button.dataset.make}`);
        // ⚒ Make says what it did, and the slice or toolpath after it says what it made:
        // said again here, its first words would stand over the newer. A choice a newer
        // one stopped leaves the newer to speak.
        if (done.superseded || (!face && !done.refused)) return;
        world.say(done.refused || done.said || "", done.refused ? "error" : "success");
    }
    badgeEl.addEventListener("click", (ev) => clicked(ev));

    paint();
    return { follow, refresh, act, state: () => ({ key: subject?.key ?? null, chosen: subject ? chosen() : null, staged: { ...staged } }) };
}
