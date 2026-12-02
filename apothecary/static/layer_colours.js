/* The colours of the layers the site in view has, as the server sends them with it
 * (apothecary/layer_colours.py, the one table): a shell's rings, a System's or a
 * category's pieces, a Kind's cluster's outline, the build volumes, the badges, the
 * measurement, and each one's cells of the ring and row of the Layers window. A colour set
 * for the site (apothecary/layer_settings.py) is in its layer's place in that table. And
 * the opacity set for each layer, sent beside it: how much of what the layer draws is seen.
 * Read here, never written here.
 *
 *   takeLayerColours(payload)   the colours and opacities a payload carries, and what was
 *                               set for its site, in place of the last
 *   layerSettings()             what was set for the site, as the server keeps it
 *                               (site/layers/1), or null
 *   keptLook(id)                what was set for one layer, { colour?, opacity? }, or null
 *   layerHex(id)                a layer's colour as "#rrggbb", or null. A finer row (one
 *                               thing of a world layer, pick_scope.js baseOf) wears its
 *                               layer's until one is set for it
 *   layerColour(id, fallback)   the same as a number, for three.js, or `fallback`
 *   OPACITY_FLOOR               the least opacity a layer is drawn at
 *   layerOpacity(id)            a layer's opacity, 1 where none is set: a finer row's is
 *                               its own, which multiplies with its layer's (opacityOf)
 *   opacityOf(ids)              the opacity of a thing on every layer of `ids`: theirs
 *                               multiplied
 *   fadeTo(object, opacity)     every material of a drawn thing at `opacity` of what it
 *                               was made with, 1 putting each back as it was made
 *
 * Plain ES module, no dependencies, so node can hold it (tests/test_layer_colours.py).
 */

// The least opacity the server keeps for a layer (apothecary/layer_settings.py).
export const OPACITY_FLOOR = 0.1;

const colours = new Map();
const opacities = new Map();
let settings = null;

export function takeLayerColours(payload) {
    if (!payload || !payload.layer_colours) return false;
    colours.clear();
    for (const [id, hex] of Object.entries(payload.layer_colours)) {
        if (/^#[0-9a-f]{6}$/.test(hex)) colours.set(id, hex);
    }
    opacities.clear();
    for (const [id, opacity] of Object.entries(payload.layer_opacities || {})) {
        if (Number.isFinite(opacity) && opacity > 0 && opacity < 1) opacities.set(id, opacity);
    }
    settings = payload.layer_settings && typeof payload.layer_settings === "object" ? payload.layer_settings : null;
    return true;
}

export function layerSettings() {
    return settings;
}

export function keptLook(id) {
    const look = settings && settings.layers ? settings.layers[id] : null;
    return look ? { ...look } : null;
}

// The world's layer a finer row is one thing of (pick_scope.js baseOf, without the import,
// so node holds this module alone).
const FINER_OF = ["pictures", "picture-shapes", "picture-cones", "video", "bed-mesh", "machine-buttons"];
function baseOf(id) {
    const at = typeof id === "string" ? id.indexOf(":") : -1;
    return at > 0 && FINER_OF.includes(id.slice(0, at)) ? id.slice(0, at) : null;
}

export function layerHex(id) {
    const base = baseOf(id);
    return colours.get(id) ?? (base ? colours.get(base) ?? null : null);
}

export function layerColour(id, fallback) {
    const hex = layerHex(id);
    return hex ? parseInt(hex.slice(1), 16) : fallback;
}

export function layerOpacity(id) {
    return opacities.get(id) ?? 1;
}

export function opacityOf(ids) {
    return (ids || []).reduce((product, id) => product * layerOpacity(id), 1);
}

/* Each material keeps what it was made with (userData.made) the first time it is faded, so
 * a fade never compounds on itself. Below 1 a material is drawn see-through and writes no
 * depth, so what stands behind it is drawn too. */
export function fadeTo(object, opacity) {
    if (!object) return;
    const fade = (o) => {
        const list = Array.isArray(o.material) ? o.material : o.material ? [o.material] : [];
        for (const m of list) {
            if (!m.userData) m.userData = {};
            if (!m.userData.made) m.userData.made = { opacity: m.opacity ?? 1, transparent: !!m.transparent, depthWrite: m.depthWrite !== false };
            const made = m.userData.made, was = m.transparent;
            m.opacity = made.opacity * opacity;
            m.transparent = made.transparent || opacity < 1;
            m.depthWrite = made.depthWrite && opacity >= 1;
            if (m.transparent !== was) m.needsUpdate = true;
        }
    };
    if (typeof object.traverse === "function") object.traverse(fade);
    else fade(object);
}
