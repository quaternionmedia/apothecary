/* Pick scope: how deep a click in the world reaches, and which layers are shown and
 * which of those a click can select (docs/viewer.md, "Layers").
 *
 * A layer is a set of things the world draws, named by an id:
 *   shell:N          the parts of shell N of the universe's sphere (0 nearest its middle)
 *   system:NAME      a site's pieces in a System (apothecary/facets.py), the walls the
 *                    Building System's
 *   category:NAME    the pieces of a category: a part's, or a word no System holds
 *   grid             the alignment grid: the floor grid and the machines' build volumes
 *   machine-buttons  the badges standing on a machine in the world
 *   bed-mesh         a machine's bed reading laid over its bed: a printer's bed mesh, a
 *                    router's table map (machine_marks.js)
 *   built-from, stands-in
 *                    the lines the universe draws between its nodes (sphere.js): a part to
 *                    each part it is built from, and to each other site that holds it
 *   measure          the measurement layer: dimension lines on the selection, and a click
 *                    in the world drops a point to measure between rather than selecting
 * A finer row is one thing of a world layer, named after a colon (docs/viewer.md, "Finer
 * rows"):
 *   pictures:camera_1, picture-shapes:camera_1, picture-cones:camera_1, video:camera_1
 *                    one camera's of each picture layer
 *   bed-mesh:printer_1, machine-buttons:printer_1
 *                    one machine's, by its path
 *   pictures:place:workbench, pictures:place:@floor
 *                    one place's pictures, the floor's as @floor
 *   pictures:frames:printer_1
 *                    one printer's job frames, which the Workspace stands in the world
 * A thing is drawn while its layer is shown and every finer row it is under is shown
 * (shownUnder). A finer row is only shown or not, as its layer is. Hiding a layer leaves
 * its finer rows' ticks as they were. Only this and All act among the finer rows of one
 * layer (setOf, given the rows the site has now).
 * A piece is on its shell's layer, where it has one, and on its System's or its
 * category's, as the server sends it (node.layer). A Kind (kind:NAME) is no layer: a
 * heading over its categories', each shown or made selectable at once (setShownEach).
 * The grid, the machine buttons, the bed mesh and the measurement are only ever shown or
 * not: a click never picks the first three, and the last is a mode, so none has a
 * selectable tick.
 * Measure is off at first, and, like walls selectable, the session's: never kept.
 *
 * Depth is a separate number: how many levels below the level in view a click reaches
 * and the world draws. 1 is a level's own pieces.
 *
 * What differs from the defaults -- everything shown, everything selectable but
 * walls, depth 1 -- is what is kept, so a layer that appears later (a shell a
 * loaded site has) is on. A click selects only within the shown layers, so
 * selectable is always within shown: a layer hidden is not selectable, and ticking
 * selectable shows it. Walls selectable is the page's session's, never
 * kept, as the View menu's Select walls always was.
 *
 * A layer's ring (View › Layers) also shows one layer alone of its set, or every one of
 * its set (showOnly, showAll, setOf): the shells, the pieces' layers (Systems and
 * categories), or the world's own: the grid, the machine buttons and the bed mesh.
 *
 * Plain ES module, no dependencies and no listeners of its own: the page asks it
 * (pickable, drawn) and is told (onChange).
 */

export const PICK_SCOPE_KEY = "apothecary.pickScope";
export const DEPTH_MAX = 8;
export const WALL = "system:building";
export const GRID = "grid";
export const MACHINE_BUTTONS = "machine-buttons";
export const BED_MESH = "bed-mesh";
// Layers a click never picks: only their being shown is the person's to say.
export const MEASURE = "measure";
// What a camera's pictures draw (picture_marks.js): a picture laid on its place, the
// shapes and marks found in it, the cone from where it was taken, and live video.
export const PICTURES = "pictures";
export const PICTURE_SHAPES = "picture-shapes";
export const PICTURE_CONES = "picture-cones";
export const VIDEO = "video";
// The pictures' layers, one set of their own.
export const PICTURE_SET = [PICTURES, PICTURE_SHAPES, PICTURE_CONES, VIDEO];
// The lines between the universe's nodes, one set of their own.
export const BUILT_FROM = "built-from";
export const STANDS_IN = "stands-in";
export const LINE_SET = [BUILT_FROM, STANDS_IN];
export const SHOWN_ONLY = new Set([GRID, MACHINE_BUTTONS, BED_MESH, MEASURE, ...PICTURE_SET, ...LINE_SET]);
// The world's own layers, one set: what Only this and All act among (setOf).
const WORLD_SET = [GRID, MACHINE_BUTTONS, BED_MESH];
// The layers with finer rows, one thing of each named after a colon.
export const FINER_OF = [...PICTURE_SET, BED_MESH, MACHINE_BUTTONS];
// The longest id the scope keeps: the longest a finer row's is (layer_settings.py).
const LONGEST_ID = 120;

/* The layer a finer row is one thing of, or null for a layer of its own. */
export function baseOf(id) {
    const at = typeof id === "string" ? id.indexOf(":") : -1;
    return at > 0 && FINER_OF.includes(id.slice(0, at)) ? id.slice(0, at) : null;
}
const shownOnly = (id) => SHOWN_ONLY.has(id) || baseOf(id) !== null;
// One camera's row of a picture layer, one machine's of the bed mesh or the buttons, one
// place's or one printer's job frames' of the pictures.
export const cameraRow = (layer, camera) => `${layer}:${camera}`;
export const machineRow = (layer, path) => `${layer}:${path}`;
export const placeRow = (host) => `${PICTURES}:place:${host || "@floor"}`;
export const framesRow = (path) => `${PICTURES}:frames:${path}`;

/* `id` with the machine at `old` renamed `now`, where it is a finer row of that machine or
 * of what is inside it: its bed mesh's, its buttons', its job frames', or the place its
 * top is. Any other id, a camera's row among them, as it is (layer_settings.moved_row). */
export function movedRow(id, old, now) {
    const base = baseOf(id);
    if (!base) return id;
    const thing = id.slice(base.length + 1);
    const kind = base === PICTURES ? ["place:", "frames:"].find((k) => thing.startsWith(k)) || "" : "";
    if (PICTURE_SET.includes(base) && !kind) return id;
    const path = thing.slice(kind.length);
    if (path !== old && !path.startsWith(`${old}.`)) return id;
    return `${base}:${kind}${now}${path.slice(old.length)}`;
}

export const shellLayer = (n) => `shell:${n}`;
export const categoryLayer = (name) => `category:${name}`;
const isPieceLayer = (id) => id.startsWith("system:") || id.startsWith("category:");

/* The layers a node is on: its shell's, when it is in one, and its System's or its
 * category's (node.layer). */
export function layersOf(node) {
    const out = [];
    if (!node) return out;
    if (Number.isInteger(node.shell)) out.push(shellLayer(node.shell));
    if (node.layer) out.push(node.layer);
    return out;
}

/* The one layer a row in a list names a node by: its shell's, else its own. */
export function layerOf(node) {
    return layersOf(node)[0] ?? null;
}

/* The layers of `id`'s set, `id` among them, which Only this and All act among: the
 * shells the site has, its pieces' layers (`layers`: its Systems and categories), or the
 * world's own -- the grid, the machines' buttons and their bed readings. The measurement
 * is a mode, a set of its own. A finer row's set is the finer rows of its layer among
 * those the site has now (`rows`). */
export function setOf(id, { shells = [], layers = [], rows = [] } = {}) {
    const base = baseOf(id);
    if (base) return [...new Set([...rows.filter((row) => baseOf(row) === base), id])];
    if (id.startsWith("shell:")) return [...new Set([...shells.map(shellLayer), id])];
    if (isPieceLayer(id)) return [...new Set([...layers.filter(isPieceLayer), id])];
    if (WORLD_SET.includes(id)) return [...WORLD_SET];
    if (PICTURE_SET.includes(id)) return [...PICTURE_SET];
    if (LINE_SET.includes(id)) return [...LINE_SET];
    return [id];
}

const clampDepth = (n) => {
    const v = Math.floor(Number(n));
    return Number.isFinite(v) ? Math.min(DEPTH_MAX, Math.max(1, v)) : 1;
};

export function makePickScope({ storage = null, storageKey = PICK_SCOPE_KEY } = {}) {
    const store = () => {
        if (storage) return storage;
        try { return globalThis.localStorage || null; } catch (e) { return null; }
    };
    let depth = 1;
    const hidden = new Set([MEASURE]);     // layers not shown
    const unselectable = new Set([WALL]);  // layers the person made a click pass through
    const listeners = new Set();

    function keep() {
        const kept = {};
        if (depth !== 1) kept.depth = depth;
        const away = [...hidden].filter((id) => id !== MEASURE).sort();
        if (away.length) kept.hidden = away;
        const passed = [...unselectable].filter((id) => id !== WALL).sort();
        if (passed.length) kept.unselectable = passed;
        try {
            const s = store();
            if (!s) return;
            if (Object.keys(kept).length) s.setItem(storageKey, JSON.stringify(kept));
            else s.removeItem(storageKey);
        } catch (e) { /* kept nowhere: the scope holds for this page's life */ }
    }
    function told(what) {
        keep();
        for (const fn of listeners) {
            try { fn(what, api); } catch (e) { console.error(e); }
        }
    }
    function fromJSON(value) {
        depth = 1;
        hidden.clear();
        hidden.add(MEASURE);
        unselectable.clear();
        unselectable.add(WALL);
        if (!value || typeof value !== "object") return;
        if (value.depth !== undefined) depth = clampDepth(value.depth);
        const ids = (list) => (Array.isArray(list) ? list.filter((x) => typeof x === "string" && x.length <= LONGEST_ID) : []);
        for (const id of ids(value.hidden)) hidden.add(id);  // measure is off whatever was kept
        for (const id of ids(value.unselectable)) if (!shownOnly(id)) unselectable.add(id);
    }

    try {
        const s = store();
        const text = s && s.getItem(storageKey);
        if (text) fromJSON(JSON.parse(text));
    } catch (e) { fromJSON(null); }

    const api = {
        depth: () => depth,
        isShown: (id) => !hidden.has(id),
        isSelectable: (id) => !shownOnly(id) && !hidden.has(id) && !unselectable.has(id),
        /* Whether a thing on `layer`, under each finer row of `rows`, is drawn: its layer
         * shown and every one of those rows shown. */
        shownUnder: (layer, rows = []) => !hidden.has(layer) && rows.every((id) => !hidden.has(id)),
        layerOf,
        layersOf,
        /* Whether a click may pick the node: every layer it is on is selectable. */
        pickable: (node) => layersOf(node).every((id) => api.isSelectable(id)),
        /* Whether the world draws the node: every layer it is on is shown. */
        drawn: (node) => layersOf(node).every((id) => !hidden.has(id)),
        /* Levels below the level in view, a whole number from 1 to DEPTH_MAX. */
        setDepth(n) {
            if (!Number.isFinite(Number(n))) return false;
            const v = clampDepth(n);
            if (v === depth) return false;
            depth = v;
            told({ depth: v });
            return true;
        },
        setShown(id, on) {
            if (!!on === !hidden.has(id)) return false;
            if (on) hidden.delete(id);
            else hidden.add(id);
            told({ layer: id, shown: !!on });
            return true;
        },
        /* Selectable implies shown: ticking it shows the layer, too. A layer only ever
         * shown or not has no such tick: refused. */
        setSelectable(id, on) {
            if (shownOnly(id)) return false;
            if (!!on === api.isSelectable(id)) return false;
            if (on) { unselectable.delete(id); hidden.delete(id); } else unselectable.add(id);
            told({ layer: id, selectable: !!on });
            return true;
        },
        /* Every layer of `ids` shown, or every one hidden, at once, told once and said
         * as `as` (a Kind's heading over its categories). False when all were so. */
        setShownEach(ids, on, as = null) {
            const changing = ids.filter((id) => !!on === hidden.has(id));
            if (!changing.length) return false;
            for (const id of changing) { if (on) hidden.delete(id); else hidden.add(id); }
            told({ layer: as, layers: [...ids], shown: !!on });
            return true;
        },
        /* Every layer of `ids` selectable, or none, as setSelectable does each: told once. */
        setSelectableEach(ids, on, as = null) {
            const changing = ids.filter((id) => !shownOnly(id) && !!on !== api.isSelectable(id));
            if (!changing.length) return false;
            for (const id of changing) { if (on) { unselectable.delete(id); hidden.delete(id); } else unselectable.add(id); }
            told({ layer: as, layers: [...ids], selectable: !!on });
            return true;
        },
        /* `id` shown and every other layer of `set` (setOf) hidden, at once: told once.
         * What was chosen selectable stays chosen. False when it was so already. */
        showOnly(id, set) {
            const others = set.filter((k) => k !== id);
            if (!hidden.has(id) && others.every((k) => hidden.has(k))) return false;
            hidden.delete(id);
            for (const k of others) hidden.add(k);
            told({ layer: id, only: true });
            return true;
        },
        /* Every layer of `set` shown, at once: told once. False when all were. */
        showAll(set) {
            if (set.every((k) => !hidden.has(k))) return false;
            for (const k of set) hidden.delete(k);
            told({ layers: [...set], all: true });
            return true;
        },
        /* A machine renamed: each tick of one of its finer rows under its new path, told as
         * a scope read back, since it is the same choice under another name. */
        renamed(old, now) {
            const moved = (ids) => [...ids].map((id) => movedRow(id, old, now));
            const was = JSON.stringify(api.toJSON());
            const hid = moved(hidden), passed = moved(unselectable);
            hidden.clear(); for (const id of hid) hidden.add(id);
            unselectable.clear(); for (const id of passed) unselectable.add(id);
            if (JSON.stringify(api.toJSON()) === was) return false;
            told({ loaded: true });
            return true;
        },
        /* Everything back to the defaults. */
        reset() {
            fromJSON(null);
            told({ reset: true });
        },
        onChange(fn) { listeners.add(fn); return () => listeners.delete(fn); },
        toJSON() {
            return {
                depth,
                hidden: [...hidden].filter((id) => id !== MEASURE).sort(),
                unselectable: [...unselectable].filter((id) => id !== WALL).sort(),
            };
        },
        fromJSON(value) { fromJSON(value); told({ loaded: true }); },
    };
    return api;
}
