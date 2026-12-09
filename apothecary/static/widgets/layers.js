/* Layers: how deep a click in the world reaches, and which layers the world draws and
 * a click can select (docs/viewer.md, "Layers"). A window in the Site group, beside
 * the world, so Site's rows stay in view while it is open.
 *
 * Depth is a stepper: how many levels below the level in view are drawn and reached.
 * Each layer is a row with a Shown tick and a Selectable tick -- selectable only
 * within shown: ticking Selectable shows the layer, and hiding it clears the tick. The
 * rows are those of what lies beneath the level in view (layers_world.js layersInView),
 * in the facets' order (apothecary/facets.py): the parts a row for each shell they are
 * on; a site's pieces a row for each System (the walls the Building System's: Select
 * walls in View is its row's Selectable); the parts a heading for each Kind, its ticks
 * set when every one of its categories is so, half set when some are, and acting on
 * them all, and a row for each of its categories beneath it; a row for each word neither
 * holds (a picture's); and the world's own, the alignment grid, the machines' buttons, the
 * measurement and the machines' bed readings, only Shown.
 * With Measure shown, what it reads (the selection's size, the distance between two points,
 * the gap between two pieces, the diameter or wall under a click, each with its source) is
 * written below the rows as text.
 *
 * Each row wears its layer's colour (colourOf: the one table, static/layer_colours.js),
 * the colour the world draws the layer in and its cells of the ring wear: the legend. A
 * tick, the stepper and Reset each say in their title the address of the ring's cell that
 * does what they do (addressOf, given the action), as the page's buttons do.
 *
 * A layer's row also holds its look, which the server keeps for the site
 * (apothecary/layer_settings.py), so every browser on the site draws it alike. Its colour
 * box stands where a heading's swatch stands, and chooses the layer's colour. A line
 * beneath the row holds its opacity slider and Own (↺). The slider says how much of what
 * the layer draws is seen, from OPACITY_FLOOR to 100 % in fives, and the percent beside
 * it follows the slider while it is dragged. Own puts both back to the table's own, and is
 * greyed while nothing is set. Each is handed to the page (setLook), which keeps it and
 * draws the rows again from the server's answer. A Kind's heading has none of these: it is
 * no layer.
 *
 * A world layer lists its finer rows beneath it, set in (rowsOf, finerRows): one camera's
 * under each picture layer, one machine's under Machine buttons and Bed mesh, and under
 * Pictures one place's and one printer's job frames. Each has a Shown tick, a colour box,
 * an opacity slider and Own, as a layer's row has, and no Selectable. Its tick is the
 * pick scope's, and hiding its layer leaves it as it was.
 *
 * A set is the ticks and the depth saved under a name, kept for the site by the server
 * (apothecary/layer_settings.py). The window's first line lists the sets as a choice, has
 * a box for a name with Save, and Forget for the set chosen. Choosing a set applies it.
 * The set the scope already wears is shown as chosen, and a tick changed afterwards shows
 * none chosen (wornSet). Saving under a kept name saves over that set. Each is handed to
 * the page (applySet, saveSet, forgetSet), which answers { ok, said } and says it.
 *
 * mountLayers(root, { scope, groups, rowsOf, colourOf, opacityOf, isSet, setLook, sets,
 * wornSet, applySet, saveSet, forgetSet, addressOf }) draws the rows into root from the pick scope
 * (pick_scope.js) and keeps them as it changes; refresh() reads the groups, colours,
 * opacities, sets and addresses again, as the page calls it when a level is drawn, a
 * layer's look or a set changes or its ring is resolved. The rows are this window's own,
 * drawn afresh each time, so one listener of each kind on the root serves them all.
 */

import { setReason } from "/static/can.js";
import { OPACITY_FLOOR } from "/static/layer_colours.js";
import { BUILT_FROM, STANDS_IN, GRID, MACHINE_BUTTONS, BED_MESH, MEASURE, PICTURES, PICTURE_SHAPES, PICTURE_CONES, VIDEO, WALL, DEPTH_MAX, shellLayer, baseOf, cameraRow, machineRow, placeRow, framesRow } from "/static/pick_scope.js";

const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

/* The words a finer row's thing is named by, on its row: a camera's name, a machine's
 * path, a place's host or the floor, a printer's job frames. */
export function thingLabel(id) {
    const base = baseOf(id);
    const thing = base ? id.slice(base.length + 1) : id;
    if (thing === "place:@floor") return "floor";
    if (thing.startsWith("place:")) return thing.slice("place:".length);
    if (thing.startsWith("frames:")) return `${thing.slice("frames:".length)}'s job frames`;
    return thing;
}

/* The finer rows of the world's layers, by layer, for what a site has now (`things`):
 * `cameras` by name, `places` by host ("" the floor), `machines` and `printers` by path.
 * Each row is { id, label, hint }. */
export function finerRows({ cameras = [], places = [], machines = [], printers = [] } = {}) {
    const camerasRows = (layer, what) => [...cameras].sort().map((name) => ({ id: cameraRow(layer, name), label: name, hint: `${name}'s ${what}` }));
    const machineRows = (layer, what) => machines.map((path) => ({ id: machineRow(layer, path), label: path, hint: `${path}'s ${what}` }));
    const placesRows = [...new Set(places)].sort().map((host) => ({ id: placeRow(host), label: host || "floor", hint: `The pictures laid on ${host || "the floor"}` }));
    const framesRows = printers.map((path) => ({ id: framesRow(path), label: `${path}'s job frames`, hint: `The frames the Workspace stands in the world while it shows ${path}, their cones with them` }));
    return {
        [MACHINE_BUTTONS]: machineRows(MACHINE_BUTTONS, "badges in the world"),
        [BED_MESH]: machineRows(BED_MESH, "bed reading"),
        [PICTURES]: [...camerasRows(PICTURES, "pictures, laid on their places"), ...placesRows, ...framesRows],
        [PICTURE_SHAPES]: camerasRows(PICTURE_SHAPES, "pictures' shapes"),
        [PICTURE_CONES]: camerasRows(PICTURE_CONES, "pictures' cones"),
        [VIDEO]: camerasRows(VIDEO, "live video"),
    };
}

/* The words a layer is named by: on its row and on the status line. A finer row is
 * named by its layer, then its thing. */
export function layerLabel(id) {
    const base = baseOf(id);
    if (base) return `${layerLabel(base)} › ${thingLabel(id)}`;
    if (id === GRID) return "Alignment grid";
    if (id === MACHINE_BUTTONS) return "Machine buttons";
    if (id === BED_MESH) return "Bed mesh";
    if (id === MEASURE) return "Measure";
    if (id === BUILT_FROM) return "Built from";
    if (id === STANDS_IN) return "Stands in";
    if (id === PICTURES) return "Pictures";
    if (id === PICTURE_SHAPES) return "Picture shapes";
    if (id === PICTURE_CONES) return "Picture cones";
    if (id === VIDEO) return "Live video";
    if (id.startsWith("shell:")) return `Shell ${id.slice("shell:".length)}`;
    if (id.startsWith("category:")) return id.slice("category:".length);
    // A System's or a Kind's, its name: system:building, kind:test-pieces.
    if (id.startsWith("system:") || id.startsWith("kind:")) {
        const name = id.slice(id.indexOf(":") + 1).replace(/-/g, " ");
        return name.charAt(0).toUpperCase() + name.slice(1);
    }
    return id;
}

const NONE = { shells: [], systems: [], kinds: [], words: [] };

// `shellLabel(n)`, where given, is what the universe's sphere calls shell n (sphere.js
// shellLabel): a row says it in the same words.
export function mountLayers(root, { scope, groups = () => NONE, rowsOf = () => [], readings = () => [], colourOf = () => null, opacityOf = () => 1, isSet = () => false, setLook = async () => {}, sets = () => [], wornSet = () => null, applySet = async () => ({ ok: false }), saveSet = async () => ({ ok: false }), forgetSet = async () => ({ ok: false }), addressOf = () => null, shellLabel = null }) {
    root.classList.add("layers-window");
    // The name being typed for a set, kept over a redraw.
    let typed = "";

    // " · ⌗NN" for the cell that does what `action` does, or nothing.
    const taught = (action) => { const at = addressOf(action); return at ? ` · ⌗${at}` : ""; };
    // The same for the ring that holds the cell: a layer's Opacity, whose steps are its cells.
    const taughtRing = (action) => { const at = addressOf(action); return at ? ` · ⌗${at.slice(0, -1)}` : ""; };
    const percentOf = (opacity) => Math.round(opacity * 100);

    // A layer's Shown or Selectable tick, or a Kind heading's over its categories
    // (`heading`): `on` true, false or "some", half set (data-mixed, made indeterminate
    // once drawn).
    function tick(id, label, kind, on, heading = false) {
        const said = heading ? `${label}: ${kind}, every one of its categories` : `${label}: ${kind}`;
        return `<input type="checkbox" class="layers-tick" data-layer="${esc(id)}" data-kind="${kind}"${heading ? ' data-heading="1"' : ""}${on === true ? " checked" : ""}${on === "some" ? ' data-mixed="1"' : ""} aria-label="${esc(said)}" title="${esc(`${said}${taught(`layer:${kind}:${id}`)}`)}">`;
    }

    // A layer's colour box, where its row's swatch stands: the colour the world draws the
    // layer in, chosen here.
    function colourBox(id, label) {
        const colour = colourOf(id) || "#ffffff";
        return `<input type="color" class="layers-colour" data-layer="${esc(id)}" data-kind="colour" value="${esc(colour)}" aria-label="${esc(`${label}: colour`)}" title="${esc(`${label}: its colour, ${colour}${taught(`layer:colour:${id}`)}`)}">`;
    }

    // A layer's opacity slider, with the percent it stands at beside it.
    function opacitySlider(id, label) {
        const percent = percentOf(opacityOf(id));
        return `<input type="range" class="layers-opacity" data-layer="${esc(id)}" data-kind="opacity" min="${percentOf(OPACITY_FLOOR)}" max="100" step="5" value="${percent}" aria-label="${esc(`${label}: opacity`)}" aria-valuetext="${percent} %" title="${esc(`${label}: drawn at ${percent} %${taughtRing(`layer:opacity:100:${id}`)}`)}">`
            + `<output class="layers-opacity-said">${percent} %</output>`;
    }

    // Own, ↺: a layer's colour and opacity back to the table's own.
    function ownButton(id, label) {
        return `<button type="button" class="layers-own" data-act="own" data-layer="${esc(id)}" data-kind="own" aria-label="${esc(`${label}: its own colour, drawn whole`)}">↺</button>`;
    }

    // A row: a layer's, or (`heading`, a Kind) a heading over its categories' rows, which
    // are set in beneath it (`under`). A layer's row has its colour box where a heading
    // has its swatch, and a line beneath it with its opacity and Own (`look`).
    function line(id, label, hint, ticks, { under = false, heading = false, look = false, finer = false } = {}) {
        const colour = colourOf(id);
        const said = finer ? layerLabel(id) : label;
        const swatch = look ? colourBox(id, said) : colour ? `<span class="layers-swatch" style="background: ${esc(colour)}"></span>` : "";
        const cls = heading ? "layers-heading" : finer ? "layers-under layers-finer" : under ? "layers-under" : "";
        const row = `<tr data-row="${esc(id)}"${cls ? ` class="${cls}"` : ""}${colour ? ` data-colour="${esc(colour)}"` : ""}><th scope="row" title="${esc(hint)}">${swatch}${esc(label)}</th>`
            + `<td>${ticks[0]}</td><td>${ticks[1] ?? ""}</td></tr>`;
        if (!look) return row;
        return `${row}<tr class="layers-look-row${under || finer ? " layers-under" : ""}${finer ? " layers-finer" : ""}" data-look="${esc(id)}"><td colspan="3"><div class="layers-look">${opacitySlider(id, said)}${ownButton(id, said)}</div></td></tr>`;
    }

    // A world layer's finer rows, set in beneath it: a Shown tick each, and a look.
    function finerOf(layer) {
        return rowsOf(layer).map((one) => line(one.id, one.label, one.hint, [tick(one.id, layerLabel(one.id), "shown", scope.isShown(one.id))], { look: true, finer: true })).join("");
    }

    function row(id, label, hint, selectable, under = false) {
        const ticks = [tick(id, label, "shown", scope.isShown(id))];
        if (selectable) ticks.push(tick(id, label, "selectable", scope.isSelectable(id)));
        return line(id, label, hint, ticks, { under, look: true });
    }

    // A Kind's heading: its ticks set when every one of its categories is so, half set
    // when some are.
    function heading(kind) {
        const ids = kind.words.map((word) => word.layer);
        const over = (has) => {
            const count = ids.filter(has).length;
            return count === ids.length ? true : count ? "some" : false;
        };
        return line(kind.layer, kind.name, `The parts of the ${kind.name} kind: its categories, beneath`, [
            tick(kind.layer, kind.name, "shown", over((id) => scope.isShown(id)), true),
            tick(kind.layer, kind.name, "selectable", over((id) => scope.isSelectable(id)), true),
        ], { heading: true });
    }

    // The sets kept for the site, as a choice: the one the scope wears chosen, and None
    // chosen while it wears none of them.
    function setChoice(kept, worn) {
        const options = kept.length
            ? [`<option value=""${worn ? "" : " selected"}>None chosen</option>`, ...kept.map((set) => `<option value="${esc(set.name)}"${set.name === worn ? " selected" : ""}>${esc(set.name)}</option>`)]
            : ['<option value="" selected>None saved</option>'];
        return `<select class="layers-set-choice" data-act="set-choice" aria-label="Sets of layers kept for the site">${options.join("")}</select>`;
    }

    // The name a set is saved under.
    function setNameBox() {
        return `<input type="text" class="layers-set-name" data-act="set-name" maxlength="60" placeholder="Name" spellcheck="false" autocomplete="off" value="${esc(typed)}" aria-label="The name to save the ticks and depth under" title="The name to save the ticks and depth under. A name kept already is saved over">`;
    }

    // Save: the ticks and depth kept under the name typed.
    function setSaveButton() {
        return '<button type="button" class="layers-set-save" data-act="set-save">Save</button>';
    }

    // Forget: the set chosen forgotten.
    function setForgetButton() {
        return '<button type="button" class="layers-set-forget" data-act="set-forget">Forget</button>';
    }

    function setsLine(kept, worn) {
        return `<div class="layers-sets"><span class="layers-sets-label" title="The ticks and depth saved under a name, kept for the site">Sets</span>${setChoice(kept, worn)}${setNameBox()}${setSaveButton()}${setForgetButton()}</div>`;
    }

    function section(title, rows) {
        if (!rows.length) return "";
        return `<tbody><tr class="layers-section"><th scope="colgroup" colspan="3">${esc(title)}</th></tr>${rows.join("")}</tbody>`;
    }

    // Drawn afresh, so the focus is put back on the control a keyboard was on.
    function draw() {
        const was = root.contains(document.activeElement) ? document.activeElement : null;
        const at = was && (was.dataset.layer ? `[data-layer="${CSS.escape(was.dataset.layer)}"][data-kind="${was.dataset.kind}"]` : was.dataset.act ? `[data-act="${was.dataset.act}"]` : null);
        // A name being typed keeps where its caret was.
        const caret = was && was.classList.contains("layers-set-name") ? [was.selectionStart, was.selectionEnd] : null;
        paint();
        const again = at && root.querySelector(at);
        if (again && !again.disabled) again.focus();
        if (again && caret) again.setSelectionRange(...caret);
    }

    // What the measurement layer reads, as text to read and copy, each with its source.
    function reading() {
        const lines = scope.isShown(MEASURE) ? readings() : [];
        if (!lines.length) return "";
        const colour = colourOf(MEASURE);
        return `<pre class="layers-reading" tabindex="0" aria-label="Measurements"${colour ? ` style="color: ${esc(colour)}"` : ""}>${esc(lines.join("\n"))}</pre>`;
    }

    function paint() {
        const box = root.querySelector(".layers-set-name");
        if (box) typed = box.value;
        const kept = sets(), worn = wornSet();
        const depth = scope.depth();
        const { shells: rows, systems, kinds, words, lines } = { ...NONE, ...groups() };
        // The lines between the universe's nodes, where the level in view draws them.
        const lineRows = lines ? [
            row(BUILT_FROM, layerLabel(BUILT_FROM), "A line from a part to each part it is built from: faint, and the chosen node's bright", false),
            row(STANDS_IN, layerLabel(STANDS_IN), "A line from a part to each other site that holds it, drawn where it crosses from one continent to another: faint, and the chosen node's bright", false),
        ] : [];
        const last = rows.length - 1;
        const shellRows = rows.map((n, i) => {
            const note = rows.length > 1 ? (i === 0 ? " (nearest)" : i === last ? " (farthest)" : "") : "";
            return row(shellLayer(n), shellLabel ? shellLabel(n) : `${layerLabel(shellLayer(n))}${note}`, "The parts laid on this shell of the sphere", true);
        });
        const systemRows = systems.map((value) => row(value.layer, value.name, value.layer === WALL
            ? "Walls: drawn faded; Selectable here is View > Select walls" : `The pieces in the ${value.name} System`, true));
        const kindRows = kinds.flatMap((kind) => [heading(kind), ...kind.words.map((word) => row(word.layer, word.word, `The parts of the ${word.word} category, of the ${kind.name} kind`, true, true))]);
        const wordRows = words.map((word) => row(word.layer, word.word, `The pieces called ${word.word}, a word no System or Kind holds`, true));
        root.innerHTML = `${setsLine(kept, worn)}
<div class="layers-depth">
    <span class="layers-depth-label" title="How many levels below the level in view a click reaches and the world draws: 1 is the level's own pieces">Depth</span>
    <button type="button" class="layers-depth-less" data-act="depth-less" aria-label="One level less">-</button>
    <output class="layers-depth-value" aria-live="polite">${depth}</output>
    <button type="button" class="layers-depth-more" data-act="depth-more" aria-label="One level more">+</button>
</div>
<table class="layers-table"><thead><tr><th scope="col">Layer</th><th scope="col">Shown</th><th scope="col">Selectable</th></tr></thead>
${section("Parts, by shell", shellRows)}${section("Systems", systemRows)}${section("Kinds", kindRows)}${section("Words", wordRows)}${section("Lines", lineRows)}${section("The world", [
            row(GRID, layerLabel(GRID), "The machines' build volumes, drawn in this colour, and the floor grid, drawn in the faint greys a floor wears: this layer shows or hides both", false),
            row(MACHINE_BUTTONS, layerLabel(MACHINE_BUTTONS), "The badges a machine wears in the world", false) + finerOf(MACHINE_BUTTONS),
            row(MEASURE, layerLabel(MEASURE), "While shown, a click in the world drops a point to measure between and selects nothing, and reads the diameter or the wall under it; the selection reads its size", false),
            row(BED_MESH, layerLabel(BED_MESH), "A machine's bed reading, drawn as a relief over its bed: a printer's bed mesh, a router's table map, its corner posts in this colour", false) + finerOf(BED_MESH),
            row(PICTURES, layerLabel(PICTURES), "A camera's picture laid on the place it was taken of, with its border and its hatch", false) + finerOf(PICTURES),
            row(PICTURE_SHAPES, layerLabel(PICTURE_SHAPES), "The shapes found in a picture, their outlines laid as the picture is, and the marks read in it. Hidden, a click passes through them", false) + finerOf(PICTURE_SHAPES),
            row(PICTURE_CONES, layerLabel(PICTURE_CONES), "A picture's cone, from the spot it was taken at to its corners, the picture across it. Live video's too", false) + finerOf(PICTURE_CONES),
            row(VIDEO, layerLabel(VIDEO), "A camera's live video, laid where the camera looks", false) + finerOf(VIDEO),
        ])}</table>
<div class="layers-reset"><button type="button" class="layers-reset-all" data-act="reset" title="Depth 1, every layer shown, every layer selectable but walls${taught("layer:reset")}">Reset</button></div>
${reading()}`;
        for (const box of root.querySelectorAll("input[data-mixed]")) box.indeterminate = true;
        // Own is greyed while the layer wears the table's own colour and is drawn whole.
        for (const own of root.querySelectorAll(".layers-own")) {
            const id = own.dataset.layer, label = layerLabel(id);
            setReason(own, isSet(id) ? null : `${label} wears its own colour and is drawn whole`, `${label}: its own colour, drawn whole${taught(`layer:own:${id}`)}`);
        }
        // The sets: the choice greyed with none kept, Forget greyed with none chosen.
        setReason(root.querySelector(".layers-set-choice"), kept.length ? null : "no set is kept for this site",
            `The sets kept for the site. Choosing one applies it${taughtRing("layer:set:save")}`);
        setReason(root.querySelector(".layers-set-save"), null, `Keep the ticks and depth under the name typed${taught("layer:set:save")}`);
        setReason(root.querySelector(".layers-set-forget"), worn ? null : kept.length ? "no set is chosen: the ticks and depth are none of them" : "no set is kept for this site",
            `Forget ${worn || "the set chosen"}${taught("layer:set:forget")}`);
        // The stepper at either end is greyed, saying why, as every control is (can.js).
        setReason(root.querySelector(".layers-depth-less"), depth <= 1 ? "the depth is 1, a click reaching the level's own pieces alone" : null, `One level less${taught("view:depth:less")}`);
        setReason(root.querySelector(".layers-depth-more"), depth >= DEPTH_MAX ? `the depth is ${DEPTH_MAX}, the deepest a click reaches` : null, `One level more${taught("view:depth:more")}`);
    }

    function onChange(event) {
        const box = event.target.closest && event.target.closest("input.layers-tick");
        if (!box) return;
        if (box.dataset.heading) {
            const kind = ({ ...NONE, ...groups() }).kinds.find((k) => k.layer === box.dataset.layer);
            const ids = kind ? kind.words.map((word) => word.layer) : [];
            if (box.dataset.kind === "shown") scope.setShownEach(ids, box.checked, box.dataset.layer);
            else scope.setSelectableEach(ids, box.checked, box.dataset.layer);
            return;
        }
        if (box.dataset.kind === "shown") scope.setShown(box.dataset.layer, box.checked);
        else scope.setSelectable(box.dataset.layer, box.checked);
    }
    function onClick(event) {
        const button = event.target.closest && event.target.closest("button[data-act]");
        if (!button) return;
        const act = button.dataset.act;
        if (act === "depth-less") scope.setDepth(scope.depth() - 1);
        else if (act === "depth-more") scope.setDepth(scope.depth() + 1);
        else if (act === "reset") scope.reset();
        else if (act === "own" && !button.disabled) setLook(button.dataset.layer, { colour: null, opacity: null });
        else if (act === "set-save") save();
        else if (act === "set-forget" && !button.disabled && wornSet()) forgetSet(wornSet());
    }
    // The ticks and depth saved under the name typed. Saved, the box is emptied.
    async function save() {
        const box = root.querySelector(".layers-set-name");
        const name = (box ? box.value : typed).trim();
        const done = await saveSet(name);
        if (!done || !done.ok) return;
        typed = "";
        const again = root.querySelector(".layers-set-name");
        if (again) again.value = "";
    }
    // A set chosen: applied. None chosen leaves the ticks as they are.
    function onSet(event) {
        const choice = event.target.closest && event.target.closest("select.layers-set-choice");
        if (!choice) return;
        if (choice.value) applySet(choice.value);
        else draw();
    }
    // Enter in the name box saves.
    function onSetKey(event) {
        if (event.key !== "Enter" || !(event.target.closest && event.target.closest("input.layers-set-name"))) return;
        event.preventDefault();
        save();
    }
    // A colour chosen, or the slider let go: handed to the page to keep for the site.
    function onLook(event) {
        const box = event.target.closest && event.target.closest("input.layers-colour, input.layers-opacity");
        if (!box) return;
        const id = box.dataset.layer;
        if (box.dataset.kind === "colour") {
            if (box.value.toLowerCase() !== (colourOf(id) || "").toLowerCase()) setLook(id, { colour: box.value.toLowerCase() });
        } else {
            const opacity = Number(box.value) / 100;
            if (percentOf(opacity) !== percentOf(opacityOf(id))) setLook(id, { opacity });
        }
    }
    // The slider dragged: the percent beside it says where it stands.
    function onSlide(event) {
        const slider = event.target.closest && event.target.closest("input.layers-opacity");
        if (!slider) return;
        const said = slider.nextElementSibling;
        if (said) said.textContent = `${slider.value} %`;
        slider.setAttribute("aria-valuetext", `${slider.value} %`);
    }
    root.addEventListener("change", onChange);
    root.addEventListener("change", onLook);
    root.addEventListener("input", onSlide);
    root.addEventListener("click", onClick);
    root.addEventListener("change", onSet);
    root.addEventListener("keydown", onSetKey);
    scope.onChange(draw);
    draw();
    return { refresh: draw };
}
