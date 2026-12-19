/* Badge: a face, a word or an emoji engraved in a plate, composed in a window of the Part
 * group (parts/badge; docs/viewer.md, Windows of the Part group).
 *
 * The window holds no table of its own. What a badge can be is the server's answer
 * (GET /parts/{part}/composing): its kinds, each with the fields that apply to it and
 * those the window leads with, its faces, a face's sizes, and whether the router cuts
 * the kind. The window draws its buttons and its controls from that answer.
 *
 * It composes the badge selected: a piece built from a part that says what it can be.
 * For parts/badge its numbers are its editor's (Part › Edit), and the window stages them
 * there and applies them, so the world draws what is composed. For a part that is a set
 * (parts/badge_set) it composes the one badge or mark chosen in the Set window: its
 * numbers are that item's in the set's list, and a change stages the list again with
 * the item changed.
 *
 * A kind is chosen, then a face of six or a size of four where the kind has them. The
 * kind's fields are the controls the Parameters window builds (part_controls.js), staged
 * and drawn once they rest. What is wrong with the badge as drawn is listed under them,
 * for the machine it is made on: a printer, the router, or either. A control a problem
 * names is outlined. Nothing is refused for a problem: ⚒ Print and ⚒ Cut make the badge
 * drawn on the first printer or router of any site that makes it, as ⚒ Make does. ⚒ Cut
 * is greyed for a kind the router does not cut, in the part's own words.
 *
 * Each face's button, the word's, the emoji's, ⚒ Print and ⚒ Cut are cells of the badge's
 * ring, Part › View › Badge, and each wears its address in its title. The emoji's cell
 * asks Characters for one. A size is the window's own button.
 *
 * mountBadge(root, world) -> { follow(), refresh(), act(verb), take(character), state() }
 *   follow: the badge selected, its editor opened and read; refresh: what that editor has
 *   staged, the set's answer and the problems read again, nothing opened.
 *   world: { selected() -> { key, ref } | null,
 *            editor(key) -> Promise<{ fields, staged } | null>, the part's editor opened on it,
 *            staged(key) -> {...} | null, what its editor has staged, where it is open,
 *            stage(key, name, value) -> Promise, a value staged as its control in Parameters
 *            stages it, once the editor is there to take it,
 *            apply(key) -> Promise<{ said } | { refused }>,
 *            make(key, kind) -> Promise<{ said } | { refused }>,
 *            composing(ref) -> Promise<{ kinds, faces, sizes, ... } | null>,
 *            setOf(key) -> the part as a set at what is staged, or null: { field, item, items, fields, composing },
 *            chosen(key) -> the place in the set's list of the item chosen,
 *            problems(key) -> [{ kind, says, fields, machine, ... }], as drawn at what is staged,
 *            making() -> "either" | "printer" | "router", setMaking(name),
 *            pick({ font, what, take }), a character asked of the Characters window,
 *            controlFor(field, value, onStage, onPick) -> element, the Parameters window's control,
 *            addressOf(action) -> string | null, say(text, kind) }
 *   act: "kind:<name>" | "face:<name>" | "word" | "size:<name>" | "emoji" | "making:<name>"
 *        | "make:printer" | "make:router" -> Promise<{ said } | { refused }>
 */

import { itemsOf, withItem } from "/static/widgets/set_items.js";

const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// What a badge is made on, as the window's choice names each.
export const MAKING = [["either", "Either"], ["printer", "A printer"], ["router", "The router"]];
// How long the controls rest before what is staged is drawn.
const REST_MS = 700;

const STYLE = `
.badge-window { padding: 8px 10px; font-size: 13px; line-height: 1.4; }
.badge-window .badge-row { display: flex; flex-wrap: wrap; gap: 6px; margin: 6px 0; align-items: baseline; }
.badge-window .badge-face { font-size: 18px; min-width: 2.2em; }
.badge-window button[aria-pressed="true"] { outline: 2px solid var(--group-part, #a9c868); }
.badge-window .badge-fields .param { margin: 4px 0; }
.badge-window .badge-fields .param.has-problem { outline: 1px solid var(--warn, #e0a33e); outline-offset: 2px; border-radius: 3px; }
.badge-window .badge-problems { list-style: none; margin: 6px 0; padding: 0; }
.badge-window .badge-problem { margin: 2px 0; padding: 2px 4px; border-left: 2px solid var(--warn, #e0a33e); }
.badge-window .badge-problem .whose { opacity: 0.7; }
.badge-window .badge-makes { display: flex; gap: 8px; margin: 8px 0 4px; }
.badge-window .badge-said { margin: 4px 0; opacity: 0.85; font-size: 12px; }`;

// Whether a problem is shown for what the badge is made on: one of either machine
// always, a machine's own for that machine, and every one for either.
export const shownFor = (problem, making) => !problem.machine || making === "either" || problem.machine === making;

export function mountBadge(root, world) {
    if (!document.getElementById("badge-window-style")) {
        const style = document.createElement("style");
        style.id = "badge-window-style";
        style.textContent = STYLE;
        document.head.append(style);
    }
    const badgeEl = root;
    badgeEl.classList.add("badge-window");
    let subject = null;    // { key, ref }
    let staged = {};       // the editor's staged numbers, as last read
    let fields = [];       // the part's fields, as its editor describes them
    let composing = null;  // what the badge can be, as the server answers
    let set = null;        // the part as a set, where it is one
    let note = "";
    let resting = null;
    let reading = null;    // the badge's editor being read, as follow() reads it
    let painted = null;    // what the controls were drawn for: the item and its kind

    const taught = (action) => { const at = world.addressOf ? world.addressOf(action) : null; return at ? ` · ⌗${at}` : ""; };
    // The item of a set the window composes, by its place in the list; null for a badge
    // that is the part itself.
    const place = () => (set ? Math.min(Math.max(world.chosen(subject.key) ?? 0, 0), Math.max(itemsOf(set, staged).length - 1, 0)) : null);
    const values = () => (set ? itemsOf(set, staged)[place()] || {} : staged);
    const can = () => (set ? set.composing : composing) || { kinds: [], faces: [], sizes: [] };
    const kindOf = (name) => can().kinds.find((k) => k.name === name) || null;
    // No kind while a set's list is still being read: its items are not the part's own numbers.
    const kind = () => (composing?.of_a_set && !set ? null : kindOf(values().kind) ? values().kind : can().kinds[0]?.name ?? null);
    const faceOf = (name) => can().faces.find((f) => f.name === name) || null;
    const described = () => (set ? set.fields : fields) || [];
    const sized = () => can().sized_for === kind() && can().sizes.length > 0;
    // A size's numbers of the fields the kind has here: a badge of a set has none of
    // the cut's, which are the set's.
    const numbersOf = (size) => Object.entries(size).filter(([name]) => name !== "name" && (kindOf(kind())?.fields || []).includes(name));
    // The size the badge stands at: its name where every number is that size's, else null.
    const sizeNow = () => (sized() ? can().sizes.find((size) => numbersOf(size).every(([k, v]) => Number(values()[k]) === v))?.name ?? null : null);
    const said = (text) => { note = text || ""; const el = badgeEl.querySelector(".badge-said"); if (el) el.textContent = note; };

    // The problems of what the window composes, for what it is made on: a set's are
    // those of the item chosen, alone or with another.
    function problems() {
        if (!subject) return [];
        const at = place(), own = set?.item === "mark" ? ["mark", "other"] : ["badge", "other_badge"];
        return (world.problems(subject.key) || [])
            .filter((p) => shownFor(p, world.making()))
            .filter((p) => at === null || p[own[0]] === at || p[own[1]] === at);
    }

    function head() {
        const v = values(), k = kindOf(kind());
        if (!k) return "";
        const what = k.name === "word" ? `the word ${esc(v.text ?? "")} in ${esc(v.font ?? "")}`
            : k.name === "emoji" ? `the emoji ${esc(v.emoji ?? "")}`
            : k.name === "plate" ? `${esc(v.centre || "no word")} in the middle, ${v.ring ? `${esc(v.ring)} round it` : "no ring"}`
            : `the face ${esc(faceOf(v.face)?.emoji ?? "")} ${esc(v.face ?? "")}`;
        const of = set ? `${esc(set.item)} ${place() + 1} of ${itemsOf(set, staged).length}, ` : "";
        return `${of}${what}. It can be printed${k.cut ? ", or cut on the router" : ""}.`;
    }

    function problemsHtml() {
        const found = problems();
        if (!found.length) return "";
        return found.map((p, n) => `<li class="badge-problem" data-problem="${n}" data-kind="${esc(p.kind)}" title="${esc((p.fields || []).length ? `Changed by ${p.fields.join(", ")}` : "")}">⚠ ${esc(p.says)}${p.machine ? ` <span class="whose">· the ${esc(p.machine)}'s</span>` : ""}</li>`).join("");
    }

    // The controls a problem names, outlined; and the list written again.
    function showProblems() {
        const list = badgeEl.querySelector(".badge-problems");
        if (!list) return;
        list.innerHTML = problemsHtml();
        const named = new Set(problems().flatMap((p) => [...(p.fields || []), ...(p.of_item || [])]));
        for (const wrap of badgeEl.querySelectorAll(".badge-fields .param[data-field]")) wrap.classList.toggle("has-problem", named.has(wrap.dataset.field));
        for (const button of badgeEl.querySelectorAll(".badge-making")) button.setAttribute("aria-pressed", String(button.dataset.making === world.making()));
    }

    function paint() {
        if (!subject || !kind()) {
            badgeEl.innerHTML = `<p class="section-empty badge-none">${esc(note || "Click the badge in the universe to compose it here as a face, a word or an emoji.")}</p>`;
            painted = null;
            return;
        }
        const k = kindOf(kind());
        painted = `${place()}:${k.name}`;
        const kinds = can().kinds.map((each) => `<button type="button" class="badge-kind" data-kind="${esc(each.name)}" aria-pressed="${each.name === k.name}" title="${esc(`${each.label}: staged and drawn${taught(each.name === "word" ? "part:badge:word" : each.name === "emoji" ? "part:badge:emoji" : "")}`)}">${esc(each.label)}</button>`).join("");
        const faces = k.name === "face" ? `<div class="badge-row badge-faces" role="group" aria-label="A face">${can().faces.map((f) => `<button type="button" class="badge-face" data-face="${esc(f.name)}" aria-pressed="${values().face === f.name}" aria-label="${esc(f.name)}" title="${esc(`${f.words}: staged and drawn${taught(`part:badge:face:${f.name}`)}`)}">${esc(f.emoji)}</button>`).join("")}</div>` : "";
        const sizes = sized() ? `<div class="badge-row badge-sizes" role="group" aria-label="A size">${can().sizes.map((n) => `<button type="button" class="badge-size" data-size="${esc(n.name)}" aria-pressed="${sizeNow() === n.name}" title="${esc(`${n.name}: ${n.diameter} mm across, cut with a ${n.tool} mm end mill${n.hang_hole ? `, a ${n.hang_hole} mm hole to hang it by` : ""}${n.skin ? ", left in its stock on a skin" : ""}`)}">${esc(n.name)} ${n.diameter}</button>`).join("")}</div>` : "";
        const making = MAKING.map(([name, label]) => `<button type="button" class="badge-making" data-making="${name}" aria-pressed="${world.making() === name}" title="${esc(name === "either" ? "Lists what is wrong for a printer and for the router" : `Lists what is wrong for ${label.toLowerCase()}, and for either machine`)}">${esc(label)}</button>`).join("");
        const makes = [["printer", "⚒ Print", "sliced"], ["router", "⚒ Cut", "its toolpath is written"]].map(([machine, label, how]) => {
            const refused = machine === "router" && !k.cut ? k.not_cut : null;
            return `<button type="button" class="badge-make" data-make="${machine}"${refused ? ` disabled title="${esc(`Disabled: ${refused}`)}"` : ` title="${esc(`Takes the badge as drawn to the first ${machine} that makes it, as ⚒ Make does. That site opens, and the variant is chosen under makes and ${how}. What is wrong with it is said there again. Pressing ▶ is left to you.${taught(`part:badge:make:${machine}`)}`)}"`}>${label}</button>`;
        }).join("");
        badgeEl.innerHTML = `
            <div class="badge-head"><strong>${esc(subject.key)}</strong>: <span class="badge-what">${head()}</span></div>
            <div class="badge-row badge-kinds" role="group" aria-label="A face, a word or an emoji">${kinds}</div>
            ${faces}${sizes}
            <div class="badge-fields"></div>
            <div class="badge-row badge-makings" role="group" aria-label="Made on">Made on ${making}</div>
            <ul class="badge-problems" aria-label="What is wrong with it as drawn"></ul>
            <div class="badge-makes">${makes}</div>
            <p class="badge-said">${esc(note)}</p>`;
        const host = badgeEl.querySelector(".badge-fields");
        for (const name of k.shown || k.fields) {
            const field = described().find((f) => f.name === name);
            if (field) host.append(world.controlFor(field, values()[name], (n, value) => staging(n, value), (f, give) => picking(f, give)));
        }
        showProblems();
    }

    // A character asked of the Characters window for a field that picks one: a font by
    // name gives the field its one character; `@field` the font another field names, and
    // `+font` that font, each the character added at the end (a word's letters, a
    // plate's ring).
    function picking(field, give) {
        const picks = String(field.picks || "");
        const adds = picks.startsWith("@") || picks.startsWith("+");
        const font = picks.startsWith("@") ? values()[picks.slice(1)] : picks.startsWith("+") ? picks.slice(1) : picks;
        if (!world.pick || !font) return;
        const key = subject.key;
        world.pick({
            font,
            what: `${key}'s ${field.name}`,
            take: (character) => {
                if (subject?.key !== key) return { refused: `${key} is no longer selected` };
                const next = adds ? `${values()[field.name] ?? ""}${character}` : character;
                give(next);
                staging(field.name, next);
                return { said: `${key}: ${field.name} ${next}` };
            },
        });
    }

    // The badge selected followed, its editor opened and read when it is another.
    // What waits to be drawn is the badge's it was staged on: another selected, it is let go.
    async function follow() {
        const now = world.selected();
        if (!now) {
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

    // What the badge can be, the editor's fields and what it has staged, read again, and drawn.
    async function read() {
        const was = subject;
        // A piece that is no badge has no editor opened for it here.
        const can_be = was.ref ? await world.composing(was.ref) : null;
        if (subject !== was) return;
        if (!can_be) { composing = null; set = null; note = ""; paint(); return; }
        const editor = await world.editor(was.key);
        if (subject !== was) return;
        composing = can_be;
        if (!editor) { note = `${subject.key}: its numbers did not open`; composing = null; paint(); return; }
        staged = { ...editor.staged };
        fields = editor.fields || [];
        set = world.setOf(subject.key);
        note = "";
        paint();
    }

    // A value staged from the window's controls, as Parameters stages it; drawn once they
    // rest, or by the caller (``now``). A set's item is staged as its list, with the item
    // changed.
    async function staging(name, value, { now = false } = {}) {
        if (!subject) return;
        const key = subject.key;
        let done;
        if (set) {
            const at = place();
            const was = itemsOf(set, staged)[at] || {};
            // Another kind keeps the item's place, its turn and its size, and takes the
            // rest of its numbers from the kind's own.
            const list = withItem(set, staged, at, name === "kind" && set.item === "mark"
                ? { kind: value, at: was.at, turn: was.turn, ...(was.size ? { size: was.size } : {}) }
                : { ...was, [name]: value });
            staged[set.field] = list;
            done = world.stage(key, set.field, list);
        } else {
            staged[name] = value;
            done = world.stage(key, name, value);
        }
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

    // What the editor has staged, the set and the problems, read again without opening
    // anything: the controls drawn again only for another item or kind, so one being
    // typed in keeps its place.
    function refresh() {
        if (!subject || !composing) return;
        const now = world.staged(subject.key);
        if (now) staged = now;
        set = world.setOf(subject.key);
        if (painted !== `${place()}:${kind()}`) { paint(); return; }
        const what = badgeEl.querySelector(".badge-what");
        if (what) what.innerHTML = head();
        for (const button of badgeEl.querySelectorAll(".badge-kind")) button.setAttribute("aria-pressed", String(button.dataset.kind === kind()));
        for (const button of badgeEl.querySelectorAll(".badge-face")) button.setAttribute("aria-pressed", String(button.dataset.face === values().face));
        for (const button of badgeEl.querySelectorAll(".badge-size")) button.setAttribute("aria-pressed", String(button.dataset.size === sizeNow()));
        showProblems();
    }

    // What is staged drawn now rather than once the controls rest, and said.
    async function drawn(key, words) {
        const done = await world.apply(key);
        // A newer choice stopped this one's render: that one says what is drawn.
        if (done.superseded || subject?.key !== key) return done;
        await read();
        const answer = done.refused ? done : { said: words };
        said(answer.refused || answer.said);
        return answer;
    }

    async function act(verb) {
        if (!subject || !kind()) return { refused: "the Badge window composes the badge selected: select parts/badge, in the universe" };
        const [what, name] = verb.split(":");
        const key = subject.key;
        if (what === "kind" || what === "face" || what === "word") {
            // The kind, then the face where it is one, staged as Parameters stages them,
            // then drawn now rather than once the controls rest.
            const to = what === "kind" ? name : what === "word" ? "word" : "face";
            if (!kindOf(to)) return { refused: `the badge is no ${to}` };
            if (what === "face" && !faceOf(name)) return { refused: `the badge has no face ${name}` };
            rest(null);
            await staging("kind", to, { now: true });
            if (what === "face") await staging("face", name, { now: true });
            const named = what === "face" ? `${faceOf(name).emoji} ${name}` : to === "word" ? "the word" : to === "emoji" ? `the emoji ${values().emoji ?? ""}` : `the face ${values().face ?? ""}`;
            return drawn(key, `${key}: ${named} drawn`);
        }
        if (what === "size") {
            // Every number of the size staged as Parameters stages them, then drawn now.
            const size = can().sizes.find((n) => n.name === name);
            if (!size) return { refused: `the badge has no size ${name}` };
            if (!sized()) return { refused: `a size is a ${can().sized_for}'s: this is a ${kind()}` };
            rest(null);
            for (const [field, value] of numbersOf(size)) await staging(field, value, { now: true });
            return drawn(key, `${key}: ${name}, ${size.diameter} mm across, drawn. The router cuts it with a ${size.tool} mm end mill.`);
        }
        if (what === "emoji") {
            // The emoji's kind staged and drawn, then an emoji asked of Characters.
            if (!kindOf("emoji")) return { refused: "the badge is no emoji" };
            const done = kind() === "emoji" ? { said: `${key}: an emoji` } : await act("kind:emoji");
            const field = described().find((f) => f.name === "emoji");
            if (!done.refused && field?.picks) picking(field, (next) => badgeEl.querySelector('.param[data-field="emoji"]')?.setValue?.(next));
            return done.refused ? done : { said: `${key}: choose its emoji in Characters` };
        }
        if (what === "making") {
            if (!MAKING.some(([each]) => each === name)) return { refused: `a badge is made on a printer, the router or either: not ${name}` };
            world.setMaking(name);
            showProblems();
            return { said: `${key}: what is wrong is listed for ${name === "either" ? "either machine" : name === "router" ? "the router" : "a printer"}` };
        }
        if (what === "make") {
            if (name === "router" && !kindOf(kind()).cut) return { refused: kindOf(kind()).not_cut };
            // What is typed and not yet drawn is drawn first, so what is made is what the
            // window says.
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

    // A character pressed in Characters with no control asking for it: the badge's
    // emoji, or the next letter of its word.
    async function take(character) {
        if (!subject || !kind()) return { refused: "no badge is selected to take it" };
        if (kind() === "plate") {
            // A plate's ring takes it at the end, in order.
            const next = `${values().ring ?? ""}${character}`;
            badgeEl.querySelector('.param[data-field="ring"]')?.setValue?.(next);
            await staging("ring", next);
            return { said: `${subject.key}: round the plate ${next}` };
        }
        if (kind() === "word") {
            const next = `${values().text ?? ""}${character}`;
            badgeEl.querySelector('.param[data-field="text"]')?.setValue?.(next);
            await staging("text", next);
            return { said: `${subject.key}: ${next}` };
        }
        if (kind() !== "emoji") await staging("kind", "emoji", { now: true });
        await staging("emoji", character, { now: true });
        return drawn(subject.key, `${subject.key}: the emoji ${character} drawn`);
    }

    async function clicked(ev) {
        const button = ev.target.closest("button[data-kind], button[data-face], button[data-size], button[data-make], button[data-making]");
        if (!button || button.disabled) return;
        const d = button.dataset;
        const verb = d.kind ? `kind:${d.kind}` : d.face ? `face:${d.face}` : d.size ? `size:${d.size}` : d.making ? `making:${d.making}` : `make:${d.make}`;
        const done = await act(verb);
        // ⚒ Make says what it did, and the slice or toolpath after it says what it made:
        // said again here, its first words would stand over the newer. A choice a newer
        // one stopped leaves the newer to speak.
        if (done.superseded || (d.make && !done.refused)) return;
        world.say(done.refused || done.said || "", done.refused ? "error" : "success");
    }
    badgeEl.addEventListener("click", (ev) => clicked(ev));

    paint();
    return {
        follow, refresh, act, take,
        state: () => ({
            key: subject?.key ?? null,
            kind: subject ? kind() : null,
            chosen: subject && kind() ? (kind() === "face" ? values().face ?? null : kind()) : null,
            place: subject ? place() : null,
            problems: problems().map((p) => ({ kind: p.kind, machine: p.machine ?? null })),
            making: world.making(),
            staged: { ...staged },
        }),
    };
}
