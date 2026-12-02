"""The pick scope (apothecary/static/pick_scope.js): how deep a click reaches and which
layers are shown and selectable. The module has no DOM, so node runs it here: its
defaults, the rule that selectable lies within shown, and what is kept.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from page_modules import HAVE_NODE, NODE

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "apothecary" / "static" / "pick_scope.js"

pytestmark = pytest.mark.skipif(not HAVE_NODE, reason="node is not installed")

SCRIPT = """
import { makePickScope, WALL, GRID, MACHINE_BUTTONS, BED_MESH, MEASURE, PICTURE_SET, layersOf, setOf, baseOf, cameraRow, machineRow, placeRow, framesRow, movedRow } from "%(module)s";
const store = () => { const m = new Map(); return {
    getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, v), removeItem: (k) => m.delete(k), m }; };
const out = {};
const piece = (shell, layer) => ({ name: "p", shell, layer });
const s = makePickScope({ storage: store() });
out.defaults = {
    depth: s.depth(),
    part: s.pickable(piece(0, "category:part")), outer: s.pickable(piece(3, "category:part")), wall: s.pickable(piece(null, WALL)),
    drawnWall: s.drawn(piece(null, WALL)), wallLayer: WALL, grid: s.isShown(GRID), buttons: s.isShown(MACHINE_BUTTONS),
    bedMesh: s.isShown(BED_MESH), bedMeshLayer: BED_MESH,
    bare: s.pickable({ name: "x" }) && s.drawn({ name: "x" }) && s.pickable(null),
    json: s.toJSON(),
};
// Selectable within shown.
s.setShown("shell:3", false);
out.hidden = { selectable: s.isSelectable("shell:3"), pickable: s.pickable(piece(3, "category:part")), drawn: s.drawn(piece(3, "category:part")) };
s.setShown("shell:3", true);
out.reshown = s.pickable(piece(3, "category:part"));
s.setSelectable("shell:3", false);
out.passed = { drawn: s.drawn(piece(3, "category:part")), pickable: s.pickable(piece(3, "category:part")), inner: s.pickable(piece(0, "category:part")) };
s.setShown("shell:3", false);
s.setSelectable("shell:3", true);
out.tickedShows = { shown: s.isShown("shell:3"), selectable: s.isSelectable("shell:3") };
out.shownOnly = { refused: s.setSelectable(GRID, true), selectable: s.isSelectable(GRID),
    bedMesh: [s.setSelectable(BED_MESH, true), s.isSelectable(BED_MESH)] };
// Measure is a shown-only layer, off at first, and never kept.
const mm = makePickScope({ storage: store() });
out.measure = { first: mm.isShown(MEASURE), refused: mm.setSelectable(MEASURE, true), json: mm.toJSON() };
mm.setShown(MEASURE, true);
out.measure.on = mm.isShown(MEASURE); out.measure.keptOn = mm.toJSON();
mm.reset(); out.measure.reset = mm.isShown(MEASURE);
const kept2 = store(); const m2 = makePickScope({ storage: kept2 }); m2.setShown(MEASURE, true); m2.setDepth(2);
out.measure.after = makePickScope({ storage: kept2 }).isShown(MEASURE);
// Depth is clamped to a whole number of at least one.
out.depths = [s.setDepth(0), s.depth(), s.setDepth(2.9), s.depth(), s.setDepth(999), s.depth(), s.setDepth("x"), s.depth()];
// Told once of a change, and not of a no-change.
let told = 0; s.onChange(() => { told += 1; });
s.setDepth(s.depth()); s.setShown("shell:9", true);
s.setShown("shell:9", false); s.setShown("shell:9", false); s.setShown("shell:9", true);
out.told = told;
// Kept, and read back by another scope on the same storage; walls selectable is not kept.
const kept = store();
const a = makePickScope({ storage: kept });
a.setDepth(3); a.setShown("shell:1", false); a.setSelectable("category:part", false); a.setSelectable(WALL, true); a.setShown(GRID, false);
a.setShown(BED_MESH, false);
const b = makePickScope({ storage: kept });
out.kept = { json: b.toJSON(), wall: b.isSelectable(WALL), raw: kept.m.get("apothecary.pickScope"), bedMesh: b.isShown(BED_MESH) };
b.reset();
out.reset = { json: b.toJSON(), stored: kept.m.has("apothecary.pickScope") };
// A damaged store, and a store that throws, leave the defaults.
const bad = store(); bad.setItem("apothecary.pickScope", "{nope");
const c = makePickScope({ storage: bad });
const throwing = { getItem() { throw new Error("no"); }, setItem() { throw new Error("no"); }, removeItem() { throw new Error("no"); } };
const d = makePickScope({ storage: throwing }); d.setDepth(2);
out.damaged = { c: c.toJSON(), d: d.depth() };
out.layers = [layersOf({ shell: 2, layer: "category:part", category: "wall" }), layersOf({ layer: "system:machines" }), layersOf({ category: "wall" })];
// Only this and All: among a layer's set, told once, selectable as it was chosen.
const site = { shells: [0, 1, 2], layers: ["system:machines", "category:bolt", "category:board", "kind:shop"] };
out.sets = [setOf("shell:1", site), setOf("category:board", site), setOf("system:machines", site), setOf(GRID, site),
    setOf(MACHINE_BUTTONS, site), setOf(MEASURE, site), setOf("shell:7", site), setOf("category:nut", site), setOf(BED_MESH, site)];
const o = makePickScope({ storage: store() });
let heard = []; o.onChange((what) => heard.push(what));
o.setSelectable("shell:1", false);
out.only = { did: o.showOnly("shell:1", setOf("shell:1", site)), again: o.showOnly("shell:1", setOf("shell:1", site)),
    shown: [0, 1, 2].map((n) => o.isShown(`shell:${n}`)), selectable1: o.isSelectable("shell:1"),
    categories: o.isShown("category:bolt"), json: o.toJSON() };
out.all = { did: o.showAll(setOf("shell:0", site)), again: o.showAll(setOf("shell:0", site)),
    shown: [0, 1, 2].map((n) => o.isShown(`shell:${n}`)), selectable1: o.isSelectable("shell:1"),
    selectable0: o.isSelectable("shell:0") };
o.showOnly(GRID, setOf(GRID, site));
out.world = { grid: o.isShown(GRID), buttons: o.isShown(MACHINE_BUTTONS), bedMesh: o.isShown(BED_MESH), measure: o.isShown(MEASURE) };
out.heard = heard;
// A Kind's heading: each of its categories at once, told once, said as the heading.
const k = makePickScope({ storage: store() });
let saidK = []; k.onChange((what) => saidK.push(what));
const cats = ["category:bolt", "category:board"];
k.setShown("category:bolt", false);
out.each = {
    shown: k.setShownEach(cats, false, "kind:shop"), again: k.setShownEach(cats, false, "kind:shop"),
    hidden: cats.map((c) => k.isShown(c)),
    selectable: k.setSelectableEach([...cats, GRID], true, "kind:shop"),
    after: cats.map((c) => [k.isShown(c), k.isSelectable(c)]), grid: k.isSelectable(GRID),
    off: k.setSelectableEach(cats, false, "kind:shop"), offAfter: cats.map((c) => [k.isShown(c), k.isSelectable(c)]),
    said: saidK,
};
// What a camera's pictures draw: four shown-only layers, a set of their own.
const pp = makePickScope({ storage: store() });
out.pictures = { set: PICTURE_SET, sets: PICTURE_SET.map((id) => setOf(id, site)), grid: setOf(GRID, site),
    first: PICTURE_SET.map((id) => pp.isShown(id)), refused: PICTURE_SET.map((id) => pp.setSelectable(id, true)) };
pp.showOnly("picture-cones", setOf("picture-cones", site));
out.pictures.only = PICTURE_SET.map((id) => pp.isShown(id));
out.pictures.others = [pp.isShown(GRID), pp.isShown(BED_MESH)];
out.pictures.kept = pp.toJSON().hidden;
// Finer rows: one thing of a world layer each, only shown or not, drawn under their layer.
const rows = [cameraRow("picture-cones", "camera_1"), cameraRow("picture-cones", "camera_2"),
    placeRow("workbench"), placeRow(""), framesRow("printer_1"), cameraRow("pictures", "camera_1"),
    machineRow(BED_MESH, "printer_1"), machineRow(BED_MESH, "garage_bench.router_1")];
const f = makePickScope({ storage: store() });
let saidF = []; f.onChange((what) => saidF.push(what));
out.finer = {
    ids: rows,
    bases: [...rows, "shell:1", "system:machines", "category:a:b", "grid", "grid:x", "measure:x", "kind:shop"].map(baseOf),
    first: rows.map((id) => f.isShown(id)),
    refused: [f.setSelectable(rows[0], true), f.isSelectable(rows[0]), f.setSelectableEach([rows[0]], false)],
    hid: f.setShown(rows[0], false),
    under: [f.shownUnder("picture-cones", [rows[0]]), f.shownUnder("picture-cones", [rows[1]]), f.shownUnder("picture-cones", [])],
};
// Hiding the layer hides what is under every row, and leaves the rows' ticks as they were.
f.setShown("picture-cones", false);
out.finer.layerHidden = [f.shownUnder("picture-cones", [rows[1]]), f.isShown(rows[0]), f.isShown(rows[1])];
f.setShown("picture-cones", true);
out.finer.layerShown = [f.shownUnder("picture-cones", [rows[0]]), f.shownUnder("picture-cones", [rows[1]])];
// Only this and All among one layer's rows the site has now, and no other layer's.
out.finer.sets = [setOf(rows[1], { ...site, rows }), setOf(rows[2], { ...site, rows }), setOf(rows[6], { ...site, rows }),
    setOf(rows[0], site)];
f.setShown(rows[0], true);
f.showOnly(rows[1], setOf(rows[1], { ...site, rows }));
out.finer.only = rows.map((id) => f.isShown(id));
f.setShown(rows[3], false);
out.finer.floorHidden = f.isShown(rows[3]);
f.showAll(setOf(rows[2], { ...site, rows }));
out.finer.all = rows.map((id) => f.isShown(id));
// Kept as a layer's tick is, and read back whole, the longest a row's id is among them.
const longest = cameraRow("picture-shapes", "c".repeat(80));
f.setShown(longest, false);
out.finer.kept = f.toJSON();
const back = makePickScope({ storage: store() });
back.fromJSON({ hidden: [longest, rows[3]], unselectable: [rows[3], "shell:1"] });
out.finer.back = back.toJSON();
out.finer.said = saidF.length;
// A machine renamed: its rows' ticks follow it. A camera's and another machine's stay.
const r = makePickScope({ storage: store() });
for (const id of ["bed-mesh:printer_1", "machine-buttons:printer_1.frame", "pictures:frames:printer_1", "pictures:place:printer_1",
    "pictures:printer_1", "bed-mesh:printer_10", "shell:1"]) r.setShown(id, false);
let saidR = []; r.onChange((what) => saidR.push(what));
out.renamed = { did: r.renamed("printer_1", "big_ender"), json: r.toJSON(), again: r.renamed("printer_1", "big_ender"), said: saidR,
    moved: ["picture-cones:printer_1", "grid", "bed-mesh:a.printer_1"].map((id) => movedRow(id, "printer_1", "big_ender")) };
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    folder = tmp_path_factory.mktemp("pick_scope")
    module = folder / "pick_scope.mjs"
    module.write_text(MODULE.read_text(encoding="utf-8"), encoding="utf-8")
    script = folder / "run.mjs"
    script.write_text(SCRIPT % {"module": module.as_uri()}, encoding="utf-8")
    done = subprocess.run(
        [NODE, str(script)], capture_output=True, text=True, timeout=60, check=False
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_defaults_are_what_the_page_did_before(result):
    d = result["defaults"]
    assert d["depth"] == 1
    assert d["part"] and d["outer"]
    assert not d["wall"]
    assert d["drawnWall"] and d["grid"] and d["buttons"] and d["bedMesh"] and d["bare"]
    assert d["bedMeshLayer"] == "bed-mesh"
    # The walls are the Building System's (apothecary/facets.py).
    assert d["wallLayer"] == "system:building"
    assert d["json"] == {"depth": 1, "hidden": [], "unselectable": []}


def test_selectable_lies_within_shown(result):
    assert result["hidden"] == {"selectable": False, "pickable": False, "drawn": False}
    assert result["reshown"] is True
    assert result["passed"] == {"drawn": True, "pickable": False, "inner": True}
    assert result["tickedShows"] == {"shown": True, "selectable": True}
    assert result["shownOnly"] == {"refused": False, "selectable": False, "bedMesh": [False, False]}


def test_depth_is_a_whole_number_from_one(result):
    assert result["depths"] == [False, 1, True, 2, True, 8, False, 8]


def test_a_change_is_told_once_and_a_no_change_not_at_all(result):
    assert result["told"] == 2


def test_what_differs_is_kept_and_walls_selectable_is_not(result):
    kept = result["kept"]
    assert kept["json"] == {
        "depth": 3,
        "hidden": ["bed-mesh", "grid", "shell:1"],
        "unselectable": ["category:part"],
    }
    assert kept["wall"] is False
    assert kept["bedMesh"] is False
    assert json.loads(kept["raw"]) == kept["json"]
    assert result["reset"] == {
        "json": {"depth": 1, "hidden": [], "unselectable": []},
        "stored": False,
    }


def test_storage_that_is_damaged_or_refused_leaves_the_defaults(result):
    assert result["damaged"] == {
        "c": {"depth": 1, "hidden": [], "unselectable": []},
        "d": 2,
    }
    # A piece is on its shell's layer and the one it is sent with, never its word's.
    assert result["layers"] == [["shell:2", "category:part"], ["system:machines"], []]


def test_measure_is_off_at_first_shown_only_and_never_kept(result):
    assert result["measure"] == {
        "first": False,
        "refused": False,
        "json": {"depth": 1, "hidden": [], "unselectable": []},
        "on": True,
        "keptOn": {"depth": 1, "hidden": [], "unselectable": []},
        "reset": False,
        "after": False,
    }


def test_the_pictures_layers_are_shown_only_and_a_set_of_their_own(result):
    """A laid picture, the shapes found in it, its cone and live video are four layers,
    shown at first and never selectable. Only this acts among the four and leaves the
    world's other layers as they were."""
    four = ["pictures", "picture-shapes", "picture-cones", "video"]
    got = result["pictures"]
    assert got["set"] == four and got["sets"] == [four] * 4
    assert got["grid"] == ["grid", "machine-buttons", "bed-mesh"]
    assert got["first"] == [True] * 4 and got["refused"] == [False] * 4
    assert got["only"] == [False, False, True, False] and got["others"] == [True, True]
    assert got["kept"] == ["picture-shapes", "pictures", "video"]


def test_only_this_and_all_act_among_a_layers_set(result):
    """Only this shows one layer of its set and hides the others; All shows every one;
    each told once, nothing done twice, and what was chosen selectable kept. A System's
    and a category's are one set, the pieces'; a Kind's heading is in none."""
    pieces = ["system:machines", "category:bolt", "category:board"]
    assert result["sets"] == [
        ["shell:0", "shell:1", "shell:2"],
        pieces,
        pieces,
        ["grid", "machine-buttons", "bed-mesh"],
        ["grid", "machine-buttons", "bed-mesh"],
        ["measure"],
        ["shell:0", "shell:1", "shell:2", "shell:7"],
        [*pieces, "category:nut"],
        ["grid", "machine-buttons", "bed-mesh"],
    ]
    assert result["only"] == {
        "did": True,
        "again": False,
        "shown": [False, True, False],
        "selectable1": False,
        "categories": True,
        "json": {"depth": 1, "hidden": ["shell:0", "shell:2"], "unselectable": ["shell:1"]},
    }
    assert result["all"] == {
        "did": True,
        "again": False,
        "shown": [True, True, True],
        "selectable1": False,
        "selectable0": True,
    }
    assert result["world"] == {"grid": True, "buttons": False, "bedMesh": False, "measure": False}
    assert result["heard"] == [
        {"layer": "shell:1", "selectable": False},
        {"layer": "shell:1", "only": True},
        {"layers": ["shell:0", "shell:1", "shell:2"], "all": True},
        {"layer": "grid", "only": True},
    ]


def test_a_kinds_heading_sets_each_of_its_categories_at_once(result):
    """Shown or Selectable over a Kind's categories: each set, told once and said as the
    Kind, nothing done where all were so, and a layer only ever shown left alone."""
    each = result["each"]
    assert each["shown"] is True and each["again"] is False
    assert each["hidden"] == [False, False]
    assert each["selectable"] is True
    assert each["after"] == [[True, True], [True, True]]
    assert each["grid"] is False
    assert each["off"] is True
    assert each["offAfter"] == [[True, False], [True, False]]
    assert each["said"] == [
        {"layer": "category:bolt", "shown": False},
        {"layer": "kind:shop", "layers": ["category:bolt", "category:board"], "shown": False},
        {
            "layer": "kind:shop",
            "layers": ["category:bolt", "category:board", "grid"],
            "selectable": True,
        },
        {"layer": "kind:shop", "layers": ["category:bolt", "category:board"], "selectable": False},
    ]


def test_a_finer_row_is_one_thing_of_a_world_layer_shown_under_it(result):
    """A finer row names one thing of a world layer after a colon: a camera's, a place's,
    a printer's job frames' or a machine's. It is shown at first and only ever shown or
    not. A thing under it is drawn while its layer and the row are shown, and hiding the
    layer leaves the row's tick as it was."""
    finer = result["finer"]
    assert finer["ids"] == [
        "picture-cones:camera_1",
        "picture-cones:camera_2",
        "pictures:place:workbench",
        "pictures:place:@floor",
        "pictures:frames:printer_1",
        "pictures:camera_1",
        "bed-mesh:printer_1",
        "bed-mesh:garage_bench.router_1",
    ]
    assert finer["bases"] == [
        "picture-cones",
        "picture-cones",
        "pictures",
        "pictures",
        "pictures",
        "pictures",
        "bed-mesh",
        "bed-mesh",
        None,
        None,
        None,
        None,
        None,
        None,
        None,
    ]
    assert finer["first"] == [True] * 8
    assert finer["refused"] == [False, False, False]
    assert finer["hid"] is True
    assert finer["under"] == [False, True, True]
    assert finer["layerHidden"] == [False, False, True]
    assert finer["layerShown"] == [False, True]


def test_only_this_and_all_act_among_one_layers_rows(result):
    finer = result["finer"]
    assert finer["sets"] == [
        ["picture-cones:camera_1", "picture-cones:camera_2"],
        [
            "pictures:place:workbench",
            "pictures:place:@floor",
            "pictures:frames:printer_1",
            "pictures:camera_1",
        ],
        ["bed-mesh:printer_1", "bed-mesh:garage_bench.router_1"],
        ["picture-cones:camera_1"],
    ]
    # camera_2's cone alone of the cones' rows. The other layers' rows are as they were.
    assert finer["only"] == [False, True, True, True, True, True, True, True]
    # All of the pictures' rows shows the floor's again, and leaves the cones' rows.
    assert finer["floorHidden"] is False
    assert finer["all"] == finer["only"]


def test_a_finer_rows_tick_is_kept_and_read_back_as_a_layers_is(result):
    finer = result["finer"]
    longest = "picture-shapes:" + "c" * 80
    assert finer["kept"] == {
        "depth": 1,
        "hidden": ["picture-cones:camera_1", longest],
        "unselectable": [],
    }
    # A row a click never picks is dropped from what a click passes through.
    assert finer["back"] == {
        "depth": 1,
        "hidden": [longest, "pictures:place:@floor"],
        "unselectable": ["shell:1"],
    }
    assert finer["said"] == 8


def test_a_machine_renamed_takes_its_rows_ticks_with_it(result):
    """A machine renamed: each tick of one of its finer rows, or of what is inside it, is
    kept under its new path, told once as a scope read back. A camera's row named alike,
    another machine's whose name begins alike and a layer's stay as they were."""
    renamed = result["renamed"]
    assert renamed["did"] is True and renamed["again"] is False
    assert renamed["json"]["hidden"] == [
        "bed-mesh:big_ender",
        "bed-mesh:printer_10",
        "machine-buttons:big_ender.frame",
        "pictures:frames:big_ender",
        "pictures:place:big_ender",
        "pictures:printer_1",
        "shell:1",
    ]
    assert renamed["said"] == [{"loaded": True}]
    assert renamed["moved"] == ["picture-cones:printer_1", "grid", "bed-mesh:a.printer_1"]
