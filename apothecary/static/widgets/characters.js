/* Characters: the characters a font draws, to choose one from. A window of the Part
 * group (apothecary/characters.py, GET /characters; docs/viewer.md, The windows).
 *
 * The fonts are the server's: Noto Emoji, which an emoji is drawn from, and the fonts a
 * word is drawn in. The window lists every character of the font chosen, each with its
 * Unicode name as its tip. Typing in Find lists those whose name has every word typed,
 * the best first, as the server finds them: fuzzy search replaces the server's one
 * function and nothing here. An emoji pasted into Find finds itself.
 *
 * It is a palette: the characters are listed a page at a time (widgets/pages.js), and
 * the emoji font a category at a time, by the server's categories: All, Recent, the
 * emoji taken last, ★ the favourites, then faces, people and the rest. Recent and the
 * favourites are kept by the server, so a reload and another browser see them. With
 * ★ Mark on, a character pressed is marked as a favourite, or its mark taken off,
 * and is handed to nobody.
 *
 * A character pressed is handed to the control that asked for one: a field that picks a
 * character wears a ☺ beside it (part_controls.js), in Parameters and in the Badge
 * window, and pressing it opens this window asking. With no control asking, the
 * character goes to the badge selected: its emoji, or the end of its word.
 *
 * mountCharacters(root, world) -> { ask(asker), act(verb), state() }
 *   ask: { font, what, take(character) -> { said } | { refused } }, or null to let go.
 *   world: { fonts() -> Promise<[{ name, draws, count }]>,
 *            found(font, query, { category, start, limit })
 *              -> Promise<{ count, characters: [{ character, name }], categories } | null>,
 *            kept() -> Promise<{ recent, favourites }>, took(character) -> Promise,
 *            favour(character, on) -> Promise<{ recent, favourites } | null>,
 *            pageSize() -> how many to a page,
 *            unasked(character) -> Promise<{ said } | { refused }>, say(text, kind) }
 *   act: "font:<name>" | "find:<words>" | "press:<character>" | "category:<name>"
 *        | "page:<n>" | "mark:on" | "mark:off" | "favour:<character>"
 *        -> Promise<{ said } | { refused }>, n from 1; category "" is All
 */

import { pageOf, pagerHtml } from "/static/widgets/pages.js";

const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// How long Find rests before the server is asked.
const REST_MS = 250;

const STYLE = `
.characters-window { padding: 8px 10px; font-size: 13px; line-height: 1.4; }
.characters-window .characters-bar { display: flex; flex-wrap: wrap; gap: 6px; margin: 6px 0; align-items: baseline; }
.characters-window .characters-find { flex: 1 1 8em; min-width: 6em; }
.characters-window .characters-grid { display: flex; flex-wrap: wrap; gap: 2px; margin: 6px 0; }
.characters-window .characters-one { font-size: 18px; min-width: 1.9em; height: 1.9em; padding: 0; }
.characters-window .characters-said { margin: 4px 0; opacity: 0.85; font-size: 12px; }
.characters-window .characters-kinds { display: flex; flex-wrap: wrap; gap: 3px; margin: 4px 0; }
.characters-window .characters-kind { font-size: 11px; padding: 1px 6px; }
.characters-window .characters-kind[aria-pressed="true"], .characters-window .characters-mark[aria-pressed="true"] { outline: 2px solid var(--group-part, #a9c868); }
.characters-window .characters-one[data-favourite="true"] { box-shadow: inset 0 -2px 0 #e0c040; }`;

export function mountCharacters(root, world) {
    if (!document.getElementById("characters-window-style")) {
        const style = document.createElement("style");
        style.id = "characters-window-style";
        style.textContent = STYLE;
        document.head.append(style);
    }
    const charactersEl = root;
    charactersEl.classList.add("characters-window");
    let fonts = [];        // the server's fonts
    let font = null;       // the font listed
    let query = "";
    let asker = null;      // { font, what, take }
    let listed = { count: 0, characters: [] };
    let resting = null;
    let seq = 0;
    let category = "";     // "" for all, a category's name, "recent" or "favourites"
    let kinds = [];        // the font's categories, as the server last answered
    let page = 0;          // the page listed
    let marking = false;   // ★ Mark: a press marks a favourite instead of taking
    let held = { recent: [], favourites: [] };
    const perPage = () => Math.max(1, Number(world.pageSize?.()) || 96);

    const said = (text) => { const el = charactersEl.querySelector(".characters-said"); if (el) el.textContent = text || ""; };
    const kindWords = () => (category === "recent" ? "recent" : category === "favourites" ? "favourites" : kinds.find((k) => k.name === category)?.shown?.toLowerCase() ?? "");
    const counted = () => {
        const all = fonts.find((f) => f.name === font)?.count ?? listed.count;
        const at = pageOf(listed.count, page, perPage());
        const shown = at.pages > 1 ? `, ${at.start + 1}–${at.end} shown` : "";
        if (query) return `${listed.count} of ${all} found for ${query}${category ? ` in ${kindWords()}` : ""}${shown}`;
        return category ? `${listed.count} ${kindWords()} of ${all}${shown}` : `${all} characters${shown}`;
    };

    function paintKinds() {
        const bar = charactersEl.querySelector(".characters-kinds");
        if (!bar) return;
        if (!kinds.length) { bar.innerHTML = ""; return; }
        const one = (name, words, count) => `<button type="button" class="characters-kind" data-kind="${esc(name)}" aria-pressed="${category === name}" title="${esc(`${words}: ${count}`)}">${esc(words)}</button>`;
        bar.innerHTML = one("", "All", fonts.find((f) => f.name === font)?.count ?? "")
            + one("recent", "Recent", held.recent.length)
            + one("favourites", "★", held.favourites.length)
            + kinds.map((k) => one(k.name, k.shown, k.count)).join("");
    }

    function paintGrid() {
        const grid = charactersEl.querySelector(".characters-grid");
        if (!grid) return;
        const favourite = new Set(held.favourites);
        grid.innerHTML = listed.characters.map((c) => `<button type="button" class="characters-one" data-favourite="${favourite.has(c.character) ? "true" : "false"}" data-character="${esc(c.character)}" title="${esc(`${c.name || "no name"}${favourite.has(c.character) ? " · a favourite" : ""}`)}">${esc(c.character)}</button>`).join("");
        const forEl = charactersEl.querySelector(".characters-for");
        if (forEl) forEl.textContent = marking ? "★ Mark: a character pressed is marked as a favourite, or its mark taken off." : asker ? `For ${asker.what}.` : "For the badge selected.";
        const paging = charactersEl.querySelector(".characters-paging");
        if (paging) paging.innerHTML = pagerHtml(pageOf(listed.count, page, perPage()), { label: "the characters" });
        const mark = charactersEl.querySelector(".characters-mark");
        if (mark) mark.setAttribute("aria-pressed", String(marking));
        paintKinds();
        said(counted());
    }

    function paint() {
        charactersEl.innerHTML = `
            <div class="characters-head"><span class="characters-for"></span></div>
            <div class="characters-bar">
                <select class="characters-font" aria-label="Font">${fonts.map((f) => `<option value="${esc(f.name)}"${f.name === font ? " selected" : ""}>${esc(f.name)} · ${f.draws}</option>`).join("")}</select>
                <input type="search" class="characters-find" aria-label="Find a character by its name" placeholder="rocket" value="${esc(query)}">
                <button type="button" class="characters-mark" aria-pressed="${marking}" title="While on, a character pressed is marked as a favourite, or its mark taken off">★ Mark</button>
            </div>
            <div class="characters-kinds" role="group" aria-label="Categories"></div>
            <div class="characters-grid" role="group" aria-label="Characters"></div>
            <div class="characters-paging"></div>
            <p class="characters-said"></p>`;
        charactersEl.querySelector(".characters-font").onchange = (ev) => act(`font:${ev.target.value}`);
        charactersEl.querySelector(".characters-find").oninput = (ev) => {
            query = ev.target.value;
            clearTimeout(resting);
            resting = setTimeout(() => { page = 0; list(); }, REST_MS);
        };
        paintGrid();
    }

    // A page of the font's characters, or of those the query finds, in the category
    // chosen, read and drawn: the newest asking wins. A page past the last is the last.
    async function list() {
        clearTimeout(resting);
        const mine = ++seq;
        const size = perPage();
        let got = font ? await world.found(font, query.trim(), { category, start: page * size, limit: size }) : null;
        if (mine !== seq) return;
        if (got && got.count && page * size >= got.count) {
            page = Math.max(0, Math.ceil(got.count / size) - 1);
            got = await world.found(font, query.trim(), { category, start: page * size, limit: size });
            if (mine !== seq) return;
        }
        listed = got || { count: 0, characters: [] };
        kinds = got?.categories ?? [];
        paintGrid();
        if (font && !got) said(`${font}: its characters could not be read`);
    }

    async function start() {
        held = (await world.kept?.()) || held;
        fonts = (await world.fonts()) || [];
        font = fonts.find((f) => f.name === (asker?.font ?? font))?.name ?? fonts[0]?.name ?? null;
        paint();
        await list();
    }
    const started = start();

    // A control asks for a character: its font listed, the find cleared.
    async function ask(next) {
        await started;
        asker = next || null;
        if (asker?.font && fonts.some((f) => f.name === asker.font) && asker.font !== font) {
            font = asker.font;
            query = "";
            category = "";
            page = 0;
            paint();
            await list();
        } else paintGrid();
    }

    async function act(verb) {
        await started;
        const at = verb.indexOf(":"), what = verb.slice(0, at), name = verb.slice(at + 1);
        if (what === "font") {
            if (!fonts.some((f) => f.name === name)) return { refused: `${name} is no font here` };
            font = name;
            category = "";
            page = 0;
            paint();
            await list();
            return { said: `Characters: ${font}, ${counted()}` };
        }
        if (what === "find") {
            query = name;
            const box = charactersEl.querySelector(".characters-find");
            if (box && box.value !== query) box.value = query;
            page = 0;
            await list();
            return { said: `Characters: ${counted()}` };
        }
        if (what === "category") {
            const known = ["", "recent", "favourites", ...kinds.map((k) => k.name)];
            if (!known.includes(name)) return { refused: `${font} has no category ${name}: ${known.filter(Boolean).join(", ") || "it has none"}` };
            category = name;
            page = 0;
            await list();
            return { said: `Characters: ${counted()}` };
        }
        if (what === "page") {
            const n = Number(name), pages = pageOf(listed.count, 0, perPage()).pages;
            if (!Number.isInteger(n) || n < 1 || n > pages) return { refused: `the characters listed are ${pages} page${pages === 1 ? "" : "s"}: no page ${name}` };
            page = n - 1;
            await list();
            return { said: `Characters: ${counted()}` };
        }
        if (what === "mark") {
            marking = name === "on";
            paintGrid();
            return { said: marking ? "★ Mark is on: a character pressed is marked as a favourite, or its mark taken off" : "★ Mark is off: a character pressed is taken" };
        }
        if (what === "favour") {
            const on = !held.favourites.includes(name);
            const got = await world.favour?.(name, on);
            if (!got) return { refused: `${name}: the favourites could not be kept` };
            held = got;
            if (category === "favourites") await list(); else paintGrid();
            const done = { said: on ? `${name} is a favourite` : `${name} is no longer a favourite` };
            said(done.said);
            return done;
        }
        if (what === "press") {
            if (marking) return act(`favour:${name}`);
            const done = await (asker ? asker.take(name) : world.unasked(name));
            said(done?.refused || done?.said || "");
            if (done && !done.refused) {
                const got = await world.took?.(name);
                if (got) { held = got; paintKinds(); if (category === "recent") await list(); }
            }
            return done || { said: name };
        }
        return { refused: `Characters has no ${verb}` };
    }

    async function clicked(ev) {
        const other = ev.target.closest("button.characters-kind, button.pager-step, button.characters-mark");
        if (other) {
            if (other.disabled) return;
            const verb = other.classList.contains("characters-kind") ? `category:${other.dataset.kind}`
                : other.classList.contains("characters-mark") ? `mark:${marking ? "off" : "on"}`
                : `page:${Number(other.dataset.page) + 1}`;
            const done = await act(verb);
            if (done.refused) world.say(done.refused, "error");
            return;
        }
        const button = ev.target.closest("button[data-character]");
        if (!button) return;
        const done = await act(`press:${button.dataset.character}`);
        if (done.refused) world.say(done.refused, "error");
    }
    charactersEl.addEventListener("click", (ev) => clicked(ev));

    return {
        ask, act,
        state: () => ({
            font, query, count: listed.count, shown: listed.characters.length, asking: asker ? asker.what : null, fonts: fonts.map((f) => f.name),
            category, page, pages: pageOf(listed.count, 0, perPage()).pages, marking,
            categories: kinds.map((k) => k.name), recent: [...held.recent], favourites: [...held.favourites],
        }),
    };
}
