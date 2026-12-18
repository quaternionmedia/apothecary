/* The universe seen from its middle (docs/viewer.md, "Apothecary is the universe"): the
 * continents its nodes stand on, the land under a site's, the lines that join nodes, and
 * the arithmetic of a view that turns and never travels. Pure arithmetic in the site's
 * frame (x, y, z; z up), no three.js and no DOM, so node can hold it
 * (tests/test_sphere_drawn.py); the page turns each point into three.js's (sceneAt).
 *
 *   middleOf(node)                 the middle of a node's world box
 *   continentsOf(nodes)            [{ id, name, site, centre, angle, far, members }]: each
 *                                  continent (node.continent) as the patch of the sphere
 *                                  that holds its nodes, a site's first, then by name
 *   continentName(id)              what a continent is called: its site's or its kind's name
 *   outlineOf(continent, segments) the patch's edge, a closed loop at its `far`
 *   landOf(continent, rings, segments)   the patch as triangles: { points, triangles }
 *   linksOf(nodes)                 [{ kind, from, to }], by key: "built-from", a node to
 *                                  each node it is built from (the one on its continent,
 *                                  else every one); "stands-in", a part's node to the
 *                                  piece of each other site that holds the part
 *   opensOn(continents)            the continent the universe opens facing: the site that
 *                                  holds the most, the first by name of equals; where
 *                                  there is no site, the continent that holds the most
 *   aheadOf(continents, forward, slack)   the continent the view faces: the one whose
 *                                  patch the view's direction is in, or nearest to within
 *                                  `slack` radians
 *   fitZoom(angle, half)           how many times nearer a patch of `angle` is brought to
 *                                  fill a view whose narrower half-angle is `half`
 *   shellLabel(shell, nodes)       what a shell is, in a few words: built from nothing, built
 *                                  from those inside it, or the sites
 *   pieceNear(points, x, y, px)    of pieces on screen ({ key, sx, sy, off, depth }), the one
 *                                  nearest (x, y) within `px`; of those about as near, the
 *                                  one nearer the eye
 */

import { nearestWithin } from "./measure.js";

// The two kinds of line, as their layers are named (pick_scope.js).
export const BUILT_FROM = "built-from";
export const STANDS_IN = "stands-in";
// How much wider than its nodes a continent's patch is drawn (radians), and how far
// behind the farthest of them its land lies, as a share of that distance.
export const PATCH_MARGIN = 0.03;
export const LAND_BEHIND = 0.04;
// How far outside a patch the view's direction still counts as facing it (radians).
export const AHEAD_SLACK = 0.12;
// The nearest a choice brings its continent, and the least: never farther than it was.
export const NEAREST = 6;

const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const length = (a) => Math.hypot(a[0], a[1], a[2]);
const unit = (a) => { const l = length(a); return l > 0 ? [a[0] / l, a[1] / l, a[2] / l] : null; };
const angleBetween = (a, b) => Math.acos(Math.max(-1, Math.min(1, dot(a, b))));

export function middleOf(node) {
    const b = node.world_bounds;
    return b ? [0, 1, 2].map((i) => (b.min[i] + b.max[i]) / 2) : null;
}

/* Half the diagonal of a node's own footprint: the sphere about its middle that holds it. */
function reachOf(node) {
    const b = node.footprint || node.world_bounds;
    return b ? length(sub(b.max, b.min)) / 2 : 0;
}

export function continentName(id) {
    const at = String(id).indexOf(":");
    return at < 0 ? String(id) : String(id).slice(at + 1);
}

export function continentsOf(nodes) {
    const groups = new Map();
    for (const node of nodes) {
        const at = middleOf(node);
        if (!node.continent || !at || !length(at)) continue;
        if (!groups.has(node.continent)) groups.set(node.continent, []);
        groups.get(node.continent).push({ key: node.key, at, reach: reachOf(node), site: Boolean(node.site_ref) });
    }
    const out = [];
    for (const [id, members] of groups) {
        const sum = members.reduce((s, m) => s.map((v, i) => v + m.at[i] / length(m.at)), [0, 0, 0]);
        const centre = unit(sum) || unit(members[0].at);
        let angle = 0, far = 0;
        for (const m of members) {
            const away = length(m.at);
            angle = Math.max(angle, angleBetween(centre, unit(m.at)) + Math.asin(Math.min(1, m.reach / Math.max(away, m.reach))));
            far = Math.max(far, away + m.reach);
        }
        out.push({
            id, name: continentName(id), site: id.startsWith("site:"), centre,
            angle: Math.min(Math.PI - PATCH_MARGIN, angle + PATCH_MARGIN),
            far: far * (1 + LAND_BEHIND),
            members: members.map((m) => m.key).sort(),
        });
    }
    return out.sort((a, b) => Number(b.site) - Number(a.site) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
}

/* Two directions across a unit vector `n`, at right angles to it and to each other. */
function across(n) {
    const ref = Math.abs(n[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0];
    const u = unit(cross(n, ref));
    return [u, cross(n, u)];
}

/* The point of a continent's patch `angle` from its centre, at bearing `t` round it. */
function onPatch(continent, [u, v], angle, t) {
    const { centre, far } = continent;
    return [0, 1, 2].map((k) => far * (Math.cos(angle) * centre[k] + Math.sin(angle) * (Math.cos(t) * u[k] + Math.sin(t) * v[k])));
}

export function outlineOf(continent, segments = 96) {
    const axes = across(continent.centre);
    const points = [];
    for (let i = 0; i < segments; i++) points.push(onPatch(continent, axes, continent.angle, (2 * Math.PI * i) / segments));
    return points;
}

export function landOf(continent, rings = 6, segments = 48) {
    const axes = across(continent.centre);
    const points = [continent.centre.map((c) => c * continent.far)];
    const triangles = [];
    for (let r = 1; r <= rings; r++) {
        for (let i = 0; i < segments; i++) points.push(onPatch(continent, axes, (continent.angle * r) / rings, (2 * Math.PI * i) / segments));
    }
    const at = (r, i) => 1 + (r - 1) * segments + (i % segments);
    for (let i = 0; i < segments; i++) triangles.push([0, at(1, i), at(1, i + 1)]);
    for (let r = 1; r < rings; r++) {
        for (let i = 0; i < segments; i++) {
            triangles.push([at(r, i), at(r + 1, i), at(r + 1, i + 1)]);
            triangles.push([at(r, i), at(r + 1, i + 1), at(r, i + 1)]);
        }
    }
    return { points, triangles };
}

export function linksOf(nodes) {
    const showings = new Map(), pieces = new Map();
    for (const node of nodes) {
        if (node.site_ref) pieces.set(`site:${node.site_ref}`, node);
        else if (node.part_ref) {
            if (!showings.has(node.part_ref)) showings.set(node.part_ref, []);
            showings.get(node.part_ref).push(node);
        }
    }
    const out = [];
    for (const node of nodes) {
        if (!node.part_ref) continue;
        for (const name of node.built_from || []) {
            const all = (showings.get(name) || []).filter((other) => other.key !== node.key);
            const here = all.filter((other) => other.continent === node.continent);
            for (const other of here.length ? here : all) out.push({ kind: BUILT_FROM, from: node.key, to: other.key });
        }
        for (const other of showings.get(node.part_ref) || []) {
            const piece = pieces.get(other.continent);
            if (piece && other.continent !== node.continent) out.push({ kind: STANDS_IN, from: node.key, to: piece.key });
        }
    }
    return out;
}

/* The continent the universe opens facing. A site is where the work stands, and a shelf
 * of loose parts grows with every part added, so a shelf is faced only where there is
 * no site. */
export function opensOn(continents) {
    const most = (some) => [...some]
        .sort((a, b) => b.members.length - a.members.length || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0))[0] || null;
    return most(continents.filter((c) => c.site)) || most(continents);
}

export function aheadOf(continents, forward, slack = AHEAD_SLACK) {
    const f = unit(forward);
    if (!f) return null;
    let best = null, bestOff = slack;
    for (const continent of continents) {
        const off = angleBetween(f, continent.centre) - continent.angle;
        if (off <= bestOff && (best === null || off < bestOff)) { best = continent; bestOff = off; }
    }
    return best;
}

export function fitZoom(angle, half, nearest = NEAREST) {
    const wanted = Math.tan(half) / Math.tan(Math.min(angle, Math.PI / 2 - 0.01));
    return Math.max(1, Math.min(nearest, wanted));
}

/* What a shell is, as the docs say it: the nearest holds parts built from no other, each
 * shell out holds those built from the shells inside it, and the farthest, where the
 * sites stand, is the sites. */
export function shellLabel(shell, nodes) {
    const here = nodes.filter((n) => n.shell === shell);
    const sites = here.length > 0 && here.every((n) => n.site_ref);
    const what = sites ? "sites" : shell === 0 ? "built from nothing" : "built from those inside";
    return `Shell ${shell} \u00b7 ${what}`;
}

/* The piece a pointer is on, at any distance: of `points` ({ key, sx, sy, off, depth }),
 * those not `off` within `px` of (x, y), the nearest, a nearer-the-eye one taking it
 * from one that is only a pixel or two nearer the pointer. null when none. */
export function pieceNear(points, x, y, px, slack = 3) {
    const seen = points.filter((p) => !p.off);
    const first = nearestWithin(seen, x, y, px);
    if (!first) return null;
    const reach = Math.hypot(first.sx - x, first.sy - y) + slack;
    let best = first;
    for (const p of seen) {
        if (Math.hypot(p.sx - x, p.sy - y) <= Math.min(px, reach) && p.depth < best.depth) best = p;
    }
    return best.key;
}
