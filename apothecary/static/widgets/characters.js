/* Characters: the characters a font draws, to choose one from. A window of the Part
 * group (apothecary/characters.py, GET /characters; docs/viewer.md, The windows).
 *
 * The fonts are the server's: Noto Emoji, which an emoji is drawn from, and the fonts a
 * word is drawn in. The window lists every character of the font chosen, each with its
 * Unicode name as its tip. Typing in Find lists those whose name has every word typed,
 * the best first, as the server finds them: fuzzy search replaces the server's one
 * function and nothing here. An emoji pasted into Find finds itself.
 *
 * A character pressed is handed to the control that asked for one: a field that picks a
 * character wears a ☺ beside it (part_controls.js), in Parameters and in the Badge
 * window, and pressing it opens this window asking. With no control asking, the
 * character goes to the badge selected: its emoji, or the end of its word.
 *
 * mountCharacters(root, world) -> { ask(asker), act(verb), state() }
 *   ask: { font, what, take(character) -> { said } | { refused } }, or null to let go.
 *   world: { fonts() -> Promise<[{ name, draws, count }]>,
 *            found(font, query) -> Promise<{ count, characters: [{ character, name }] } | null>,
 *            unasked(character) -> Promise<{ said } | { refused }>, say(text, kind) }
 *   act: "font:<name>" | "find:<words>" | "press:<character>" -> Promise<{ said } | { refused }>
 */

const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// How long Find rests before the server is asked.
const REST_MS = 250;

const STYLE = `
.characters-window { padding: 8px 10px; font-size: 13px; line-height: 1.4; }
.characters-window .characters-bar { display: flex; flex-wrap: wrap; gap: 6px; margin: 6px 0; align-items: baseline; }
.characters-window .characters-find { flex: 1 1 8em; min-width: 6em; }
.characters-window .characters-grid { display: flex; flex-wrap: wrap; gap: 2px; margin: 6px 0; }
.characters-window .characters-one { font-size: 18px; min-width: 1.9em; height: 1.9em; padding: 0; }
.characters-window .characters-said { margin: 4px 0; opacity: 0.85; font-size: 12px; }`;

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

    const said = (text) => { const el = charactersEl.querySelector(".characters-said"); if (el) el.textContent = text || ""; };
    const counted = () => {
        const all = fonts.find((f) => f.name === font)?.count ?? listed.count;
        return query ? `${listed.count} of ${all} found for ${query}` : `${all} characters`;
    };

    function paintGrid() {
        const grid = charactersEl.querySelector(".characters-grid");
        if (!grid) return;
        grid.innerHTML = listed.characters.map((c) => `<button type="button" class="characters-one" data-character="${esc(c.character)}" title="${esc(c.name || "no name")}">${esc(c.character)}</button>`).join("");
        const forEl = charactersEl.querySelector(".characters-for");
        if (forEl) forEl.textContent = asker ? `For ${asker.what}.` : "For the badge selected.";
        said(counted());
    }

    function paint() {
        charactersEl.innerHTML = `
            <div class="characters-head"><span class="characters-for"></span></div>
            <div class="characters-bar">
                <select class="characters-font" aria-label="Font">${fonts.map((f) => `<option value="${esc(f.name)}"${f.name === font ? " selected" : ""}>${esc(f.name)} · ${f.draws}</option>`).join("")}</select>
                <input type="search" class="characters-find" aria-label="Find a character by its name" placeholder="rocket" value="${esc(query)}">
            </div>
            <div class="characters-grid" role="group" aria-label="Characters"></div>
            <p class="characters-said"></p>`;
        charactersEl.querySelector(".characters-font").onchange = (ev) => act(`font:${ev.target.value}`);
        charactersEl.querySelector(".characters-find").oninput = (ev) => {
            query = ev.target.value;
            clearTimeout(resting);
            resting = setTimeout(() => list(), REST_MS);
        };
        paintGrid();
    }

    // The font's characters, or those the query finds, read and drawn: the newest asking wins.
    async function list() {
        clearTimeout(resting);
        const mine = ++seq;
        const got = font ? await world.found(font, query.trim()) : null;
        if (mine !== seq) return;
        listed = got || { count: 0, characters: [] };
        paintGrid();
        if (font && !got) said(`${font}: its characters could not be read`);
    }

    async function start() {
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
            paint();
            await list();
            return { said: `Characters: ${font}, ${counted()}` };
        }
        if (what === "find") {
            query = name;
            const box = charactersEl.querySelector(".characters-find");
            if (box && box.value !== query) box.value = query;
            await list();
            return { said: `Characters: ${counted()}` };
        }
        if (what === "press") {
            const done = await (asker ? asker.take(name) : world.unasked(name));
            said(done?.refused || done?.said || "");
            return done || { said: name };
        }
        return { refused: `Characters has no ${verb}` };
    }

    async function clicked(ev) {
        const button = ev.target.closest("button[data-character]");
        if (!button) return;
        const done = await act(`press:${button.dataset.character}`);
        if (done.refused) world.say(done.refused, "error");
    }
    charactersEl.addEventListener("click", (ev) => clicked(ev));

    return {
        ask, act,
        state: () => ({ font, query, count: listed.count, shown: listed.characters.length, asking: asker ? asker.what : null, fonts: fonts.map((f) => f.name) }),
    };
}
