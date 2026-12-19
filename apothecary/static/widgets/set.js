/* Set: a part that is a set of items, composed in a window of the Part group
 * (docs/viewer.md, The windows; docs/parts-authoring.md, set_of).
 *
 * The window knows no badge. A part says that it is a set (GET /parts/{part}/set): the
 * field its list is, what one item is called, where each stands, the item a new one is,
 * the most it holds, and which of the part's own fields lay the set out. The window
 * draws from that answer: the layout's fields as the controls Parameters builds, a
 * button for each item, + and − to add and remove one, and the chosen item's move and
 * turn. A set that is a grid (`set.grid`) has as many items as its cells, which its
 * layout's fields say, and no + or − (widgets/set_items.js). Its cells are drawn as the
 * grid, its columns across, a page of whole rows at a time (widgets/pages.js): no list
 * holds a button for each of many. parts/badge_set is the one part that says so yet.
 *
 * An item is chosen by its button, or by clicking it on the piece in the world. The
 * chosen item is outlined on the piece, and is the one the Badge window composes. A
 * move is the item's `at`, mm from where the layout puts it, and a turn its `turn`,
 * degrees about its own middle: typed, or stepped by the arrow keys in their boxes.
 * Every change stages the part's list again in its editor (Part › Edit) and is drawn
 * once the controls rest.
 *
 * What is wrong with the set as drawn is listed, for the machine it is made on, in the
 * part's own words, which name the item a problem is of.
 *
 * mountSet(root, world) -> { follow(), refresh(), act(verb), state() }
 *   world: { selected() -> { key, ref } | null,
 *            editor(key) -> Promise<{ fields, staged } | null>,
 *            staged(key) -> {...} | null, stage(key, name, value) -> Promise,
 *            apply(key) -> Promise<{ said } | { refused }>,
 *            setOf(key) -> { field, item, items, new, most, layout, fields, composing } | null,
 *            chosen(key) -> place, choose(key, place),
 *            problems(key) -> [...], making() -> "either" | "printer" | "router",
 *            controlFor(field, value, onStage) -> element, say(text, kind),
 *            pageSize() -> how many items to a page }
 *   act: "choose:<n>" | "add" | "remove" | "move:<x>,<y>" | "turn:<degrees>"
 *        | "page:<n>", n from 1
 *        -> Promise<{ said } | { refused }>
 */

import { shownFor } from "/static/widgets/badge.js";
import { itemsOf, withItem } from "/static/widgets/set_items.js";
import { pageOf, pageHolding, pagerHtml } from "/static/widgets/pages.js";

const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// How long the controls rest before what is staged is drawn.
const REST_MS = 700;

const STYLE = `
.set-window { padding: 8px 10px; font-size: 13px; line-height: 1.4; }
.set-window .set-row { display: flex; flex-wrap: wrap; gap: 6px; margin: 6px 0; align-items: baseline; }
.set-window .set-item { font-size: 16px; min-width: 2.2em; }
.set-window .set-item sub { font-size: 9px; opacity: 0.7; }
.set-window .set-items.as-grid { display: grid; grid-template-columns: repeat(var(--set-columns, 3), minmax(2.4em, 3.2em)); }
.set-window .set-item[data-held="true"] { border-style: dashed; }
.set-window .set-paging { margin: 2px 0 6px; }
.set-window button[aria-pressed="true"] { outline: 2px solid var(--group-part, #a9c868); }
.set-window .set-fields .param, .set-window .set-placing .param { margin: 4px 0; }
.set-window .set-fields .param[data-kind="text"] { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 6px; }
.set-window .set-fields .param[data-kind="text"] > :is(.head, .caption) { flex: 1 0 100%; }
.set-window .set-fields .param[data-kind="text"] > .param-text { flex: 1 1 8em; min-width: 0; }
.set-window .set-problems { list-style: none; margin: 6px 0; padding: 0; }
.set-window .set-problem { margin: 2px 0; padding: 2px 4px; border-left: 2px solid var(--warn, #e0a33e); }
.set-window .set-problem .whose { opacity: 0.7; }
.set-window .set-said { margin: 4px 0; opacity: 0.85; font-size: 12px; }`;

export function mountSet(root, world) {
    if (!document.getElementById("set-window-style")) {
        const style = document.createElement("style");
        style.id = "set-window-style";
        style.textContent = STYLE;
        document.head.append(style);
    }
    const setEl = root;
    setEl.classList.add("set-window");
    let subject = null;  // { key, ref }
    let staged = {};     // the editor's staged numbers, as last read
    let fields = [];     // the part's fields, as its editor describes them
    let set = null;      // the part as a set, as the server last answered
    let note = "";
    let resting = null;
    let reading = null;
    let painted = null;  // what the controls were drawn for
    let page = 0;        // the page of items shown
    let pageFor = null;  // the item the page was last moved to hold

    const items = () => itemsOf(set, staged);
    const place = () => Math.min(Math.max(world.chosen(subject.key) ?? 0, 0), Math.max(items().length - 1, 0));
    // What an item is called on its button: its emoji, its word, the emoji its face is
    // drawn after (by the server's answer of what an item can be), a path's ✎, or a
    // plate's middle word.
    const labelOf = (item) => (item.kind === "word" ? item.text ?? "word" : item.kind === "emoji" ? item.emoji ?? "?"
        : item.kind === "plate" ? item.centre || [...(item.ring || "")].slice(0, 2).join("") || "·"
        : item.kind === "path" ? "✎"
        : set.composing?.faces?.find((f) => f.name === item.face)?.emoji ?? item.face ?? "?");
    const said = (text) => { note = text || ""; const el = setEl.querySelector(".set-said"); if (el) el.textContent = note; };
    const signature = () => (set ? `${set.field}|${items().length}|${place()}|${set.layout.join(",")}` : "");

    function problems() {
        if (!subject || !set) return [];
        return (world.problems(subject.key) || []).filter((p) => shownFor(p, world.making()));
    }

    function head() {
        const made = staged.made ? `, made as ${esc(staged.made === "plate" ? "one plate" : staged.made === "batch" ? "a batch" : staged.made)}` : "";
        return `${items().length} ${esc(set.item)}${items().length === 1 ? "" : "s"}${made}.`;
    }

    // How many items go to a page: for a grid, whole rows of its columns.
    function perPage() {
        const size = Math.max(1, Number(world.pageSize?.()) || 12);
        if (!set?.grid) return size;
        const columns = Math.max(1, Number(staged.columns) || 1);
        return columns * Math.max(1, Math.floor(size / columns));
    }

    function shownPage() {
        const at = place();
        if (pageFor !== at) { page = pageHolding(at, perPage()); pageFor = at; }
        return pageOf(items().length, page, perPage());
    }

    function showList() {
        const row = setEl.querySelector(".set-items");
        if (!row) return;
        const at = place();
        const shown = shownPage();
        const grid = set.grid && staged.lay !== "placed";
        row.classList.toggle("as-grid", grid);
        if (grid) row.style.setProperty("--set-columns", String(Math.max(1, Number(staged.columns) || 1)));
        const held = (i) => set.grid && set.items?.[i]?.held;
        row.innerHTML = items().slice(shown.start, shown.end).map((item, j) => { const i = shown.start + j; return `<button type="button" class="set-item" data-held="${held(i) ? "true" : "false"}" data-item="${i}" aria-pressed="${i === at}" title="${esc(`${set.item} ${i + 1}${held(i) ? ", changed here" : ""}: chosen, outlined on the piece, and composed in the Badge window`)}">${esc(labelOf(item))}<sub>${i + 1}</sub></button>`; }).join("")
            + (set.grid ? "" : `<button type="button" class="set-add" title="${esc(`Adds a ${set.item} at the end of the ${items().length} there are; at most ${set.most}`)}">+</button>`
            + `<button type="button" class="set-remove" title="${esc(`Removes the ${set.item} chosen`)}">−</button>`);
        const paging = setEl.querySelector(".set-paging");
        if (paging) paging.innerHTML = pagerHtml(shown, { label: `the ${set.item}s` });
        const what = setEl.querySelector(".set-what");
        if (what) what.innerHTML = head();
        const list = setEl.querySelector(".set-problems");
        if (list) list.innerHTML = problems().map((p) => `<li class="set-problem" data-kind="${esc(p.kind)}">⚠ ${esc(p.says)}${p.machine ? ` <span class="whose">· the ${esc(p.machine)}'s</span>` : ""}</li>`).join("");
    }

    function paint() {
        if (!subject || !set) {
            setEl.innerHTML = `<p class="section-empty set-none">${esc(note || "Click a part that is a set, as badge_set is, to compose its list here.")}</p>`;
            painted = null;
            return;
        }
        painted = signature();
        // A field being typed in keeps its text, its caret and the focus over the repaint:
        // a draw that changes the list's length repaints while the keys still come.
        const typing = setEl.querySelector(".set-fields .param:focus-within");
        const was = typing && {
            name: typing.dataset.field,
            value: document.activeElement.value,
            at: [document.activeElement.selectionStart, document.activeElement.selectionEnd],
        };
        setEl.innerHTML = `
            <div class="set-head"><strong>${esc(subject.key)}</strong>: <span class="set-what"></span></div>
            <div class="set-fields"></div>
            <div class="set-row set-items" role="group" aria-label="The ${esc(set.item)}s"></div>
            <div class="set-paging"></div>
            <div class="set-placing"></div>
            <ul class="set-problems" aria-label="What is wrong with the set as drawn"></ul>
            <p class="set-said">${esc(note)}</p>`;
        const host = setEl.querySelector(".set-fields");
        for (const name of set.layout) {
            const field = fields.find((f) => f.name === name);
            if (field) host.append(world.controlFor(field, staged[name], (n, value) => staging(n, value)));
        }
        const again = was && host.querySelector(`.param[data-field="${CSS.escape(was.name)}"] :is(input, textarea)`);
        if (again && typeof was.value === "string") {
            again.value = was.value;
            again.focus();
            if (was.at[0] !== null) again.setSelectionRange(...was.at);
        }
        const placing = setEl.querySelector(".set-placing");
        const chosen = items()[place()] || {};
        for (const name of ["at", "turn"]) {
            const field = (set.fields || []).find((f) => f.name === name);
            if (field) placing.append(world.controlFor(field, chosen[name] ?? field.default, (n, value) => placed(n, value)));
        }
        showList();
    }

    async function follow() {
        const now = world.selected();
        if (!now) {
            const was = subject;
            subject = null;
            rest(null);
            const stale = was || note !== "" || !setEl.querySelector(".set-none");
            note = "";
            if (stale) paint();
            return;
        }
        if (subject && subject.key === now.key) return reading;
        rest(null);
        subject = now;
        reading = read();
        await reading;
    }

    function rest(work) {
        clearTimeout(resting);
        resting = work ? setTimeout(() => { resting = null; work(); }, REST_MS) : null;
    }

    // The set as the server answers it, the editor's fields and what it has staged.
    async function read() {
        const was = subject;
        set = world.setOf(was.key);
        // A piece that is no set has no editor opened for it here.
        if (!set) { note = ""; paint(); return; }
        const editor = await world.editor(was.key);
        if (subject !== was) return;
        if (!editor) { note = `${was.key}: its numbers did not open`; set = null; paint(); return; }
        staged = { ...editor.staged };
        fields = editor.fields || [];
        note = "";
        paint();
    }

    // What is staged drawn once the controls rest.
    function soon(key) {
        rest(async () => {
            const done = await world.apply(key);
            if (subject?.key === key && !done.superseded) said(done.refused || done.said);
        });
    }

    // One of the part's own fields staged, as Parameters stages it.
    async function staging(name, value) {
        if (!subject) return;
        const key = subject.key;
        staged[name] = value;
        rest(null);
        await world.stage(key, name, value);
        if (subject?.key === key) soon(key);
    }

    // The list staged again, whole: a list is one value of the part's.
    async function listed(list, { now = false } = {}) {
        const key = subject.key;
        staged[set.field] = list;
        rest(null);
        await world.stage(key, set.field, list);
        if (subject?.key !== key) return;
        showList();
        if (!now) soon(key);
    }

    // The chosen item's move or turn staged.
    function placed(name, value) {
        if (!subject || !set) return;
        return listed(withItem(set, staged, place(), { ...items()[place()], [name]: value }));
    }

    // What the editor has staged and the set's answer, read again without opening
    // anything: drawn again only for another list, item or layout.
    function refresh() {
        if (!subject) return;
        const answered = world.setOf(subject.key);
        if (!answered) { if (set) { set = null; paint(); } return; }
        if (!set) { reading = read(); return; }
        set = answered;
        const now = world.staged(subject.key);
        if (now) staged = now;
        if (painted !== signature()) { paint(); return; }
        showList();
    }

    async function act(verb) {
        if (!subject || !set) return { refused: "the Set window composes a part that is a set: select badge_set, in the universe" };
        const at = verb.indexOf(":"), what = at < 0 ? verb : verb.slice(0, at), name = at < 0 ? "" : verb.slice(at + 1);
        const key = subject.key, one = set.item;
        if (what === "choose") {
            const n = Number(name);
            if (!Number.isInteger(n) || n < 1 || n > items().length) return { refused: `${key} has ${items().length} ${one}s: no ${one} ${name}` };
            world.choose(key, n - 1);
            paint();
            return { said: `${key}: ${one} ${n} chosen, ${labelOf(items()[n - 1])}` };
        }
        if ((what === "add" || what === "remove") && set.grid) return { refused: `${key}'s ${one}s are its grid's cells: change its columns or its rows` };
        if (what === "add") {
            if (items().length >= set.most) return { refused: `${key} holds ${set.most} ${one}s at most` };
            const list = [...items().map((item) => ({ ...item })), { ...set.new }];
            world.choose(key, list.length - 1);
            await listed(list);
            paint();
            return { said: `${key}: ${one} ${list.length} added, ${labelOf(list[list.length - 1])}` };
        }
        if (what === "remove") {
            if (items().length <= 1) return { refused: `${key} keeps its last ${one}: a set of none is no part` };
            const gone = place();
            const list = items().filter((_, i) => i !== gone).map((item) => ({ ...item }));
            world.choose(key, Math.min(gone, list.length - 1));
            await listed(list);
            paint();
            return { said: `${key}: ${one} ${gone + 1} removed, ${list.length} left` };
        }
        if (what === "page") {
            const n = Number(name), pages = pageOf(items().length, 0, perPage()).pages;
            if (!Number.isInteger(n) || n < 1 || n > pages) return { refused: `${key}'s ${one}s are ${pages} page${pages === 1 ? "" : "s"}: no page ${name}` };
            page = n - 1;
            pageFor = place();
            showList();
            const shown = shownPage();
            return { said: `${key}: ${one}s ${shown.start + 1}–${shown.end} of ${items().length}` };
        }
        if (what === "move" || what === "turn") {
            const numbers = name.split(",").map(Number);
            if (numbers.some((n) => !Number.isFinite(n)) || numbers.length !== (what === "move" ? 2 : 1)) return { refused: what === "move" ? "a move is two lengths in mm, as 0,4" : "a turn is degrees, as 15" };
            await placed(what === "move" ? "at" : "turn", what === "move" ? numbers : numbers[0]);
            paint();
            return { said: `${key}: ${one} ${place() + 1} ${what === "move" ? `moved to ${numbers.join(", ")} mm from where the layout puts it` : `turned to ${numbers[0]}°`}` };
        }
        return { refused: `the Set window has no ${verb}` };
    }

    async function clicked(ev) {
        const step = ev.target.closest("button.pager-step");
        if (step) {
            if (step.disabled) return;
            const done = await act(`page:${Number(step.dataset.page) + 1}`);
            world.say(done.refused || done.said || "", done.refused ? "error" : "success");
            return;
        }
        const button = ev.target.closest("button.set-item, button.set-add, button.set-remove");
        if (!button) return;
        const verb = button.classList.contains("set-add") ? "add" : button.classList.contains("set-remove") ? "remove" : `choose:${Number(button.dataset.item) + 1}`;
        const done = await act(verb);
        world.say(done.refused || done.said || "", done.refused ? "error" : "success");
    }
    setEl.addEventListener("click", (ev) => clicked(ev));

    paint();
    return {
        follow, refresh, act,
        state: () => ({
            key: subject?.key ?? null,
            field: set?.field ?? null,
            item: set?.item ?? null,
            count: set ? items().length : 0,
            page: set ? shownPage().page : null,
            shown: set ? [...setEl.querySelectorAll(".set-item")].map((b) => Number(b.dataset.item)) : [],
            place: subject && set ? place() : null,
            labels: set ? items().map(labelOf) : [],
            chosen: subject && set ? items()[place()] ?? null : null,
            problems: problems().map((p) => ({ kind: p.kind, machine: p.machine ?? null })),
        }),
    };
}
