"""What the world draws of the universe from its middle (apothecary/static/sphere.js):
the patch of the sphere each continent's nodes stand on, a site's land, the lines
between nodes, which continent a view faces and how near a choice brings one. The
module has no DOM, so node runs it here on the universe as the server sends it, and on
a small one where a part stands in two sites."""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from page_modules import HAVE_NODE, NODE

from apothecary import api

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "apothecary" / "static" / "sphere.js"

pytestmark = pytest.mark.skipif(not HAVE_NODE, reason="node is not installed")

SCRIPT = """
import { continentsOf, continentName, outlineOf, landOf, linksOf, aheadOf, opensOn, fitZoom, middleOf, shellLabel, pieceNear } from "%(module)s";
import { readFileSync } from "node:fs";
const tree = JSON.parse(readFileSync(process.argv[2], "utf8"));
const nodes = tree.children.map((n) => ({ key: n.name, ...n }));
const out = {};
out.continents = continentsOf(nodes);
out.names = out.continents.map((c) => continentName(c.id));
const off = (c, p) => Math.acos(Math.max(-1, Math.min(1, (p[0] * c.centre[0] + p[1] * c.centre[1] + p[2] * c.centre[2]) / Math.hypot(...p))));
out.outlines = out.continents.map((c) => outlineOf(c).map((p) => [Math.hypot(...p), off(c, p)]));
out.lands = out.continents.map((c) => {
    const land = landOf(c);
    return { points: land.points.map((p) => [Math.hypot(...p), off(c, p)]), triangles: land.triangles };
});
out.middles = Object.fromEntries(nodes.map((n) => [n.key, middleOf(n)]));
out.links = linksOf(nodes);
out.ahead = out.continents.map((c) => (aheadOf(out.continents, c.centre) || {}).id || null);
out.nowhere = aheadOf([{ id: "a", centre: [0, 0, 1], angle: 0.2 }], [0, 0, -1]);
out.justOutside = (aheadOf([{ id: "a", centre: [0, 0, 1], angle: 0.2 }], [Math.sin(0.25), 0, Math.cos(0.25)]) || {}).id || null;
out.farOutside = aheadOf([{ id: "a", centre: [0, 0, 1], angle: 0.2 }], [Math.sin(0.5), 0, Math.cos(0.5)]);
out.opens = (opensOn(out.continents) || {}).id || null;
const held = (id, site, n) => ({ id, site, members: Array.from({ length: n }, (_, i) => id + i) });
out.opening = [
    opensOn([held("kind:Things", false, 16), held("site:garage", true, 14), held("site:theatre", true, 1)]),
    opensOn([held("site:b", true, 3), held("site:a", true, 3), held("kind:Shop", false, 9)]),
    opensOn([held("kind:Shop", false, 2), held("kind:Things", false, 5)]),
    opensOn([]),
].map((c) => (c ? c.id : null));
out.zooms = [fitZoom(0.4, 0.4), fitZoom(0.1, 0.4), fitZoom(0.6, 0.4), fitZoom(0.001, 0.4), fitZoom(0.001, 0.4, 3)];
out.labels = [...new Set(nodes.map((n) => n.shell))].sort().map((s) => shellLabel(s, nodes));
// A part that stands in two sites, shown once in each, and a part built from it on a shelf.
const box = (x, y, z) => ({ min: [x - 10, y - 10, z - 10], max: [x + 10, y + 10, z + 10] });
const two = [
    { key: "site-a", site_ref: "a", continent: "site:a", world_bounds: box(0, 0, 1000) },
    { key: "site-b", site_ref: "b", continent: "site:b", world_bounds: box(1000, 0, 0) },
    { key: "pi", part_ref: "pi", continent: "site:a", world_bounds: box(50, 0, 1000) },
    { key: "pi-in-b", part_ref: "pi", continent: "site:b", world_bounds: box(1000, 50, 0) },
    { key: "hat", part_ref: "hat", built_from: ["pi"], continent: "site:b", world_bounds: box(1000, 0, 50) },
    { key: "case", part_ref: "case", built_from: ["pi"], continent: "kind:Housings", world_bounds: box(0, 1000, 0) },
    { key: "lone", part_ref: "lone", built_from: ["gone"], continent: "kind:Housings", world_bounds: box(50, 1000, 0) },
];
out.two = linksOf(two);
const seen = [{ key: "a", sx: 100, sy: 100, depth: 5 }, { key: "b", sx: 102, sy: 100, depth: 9 },
    { key: "c", sx: 300, sy: 300, depth: 1, off: true }, { key: "d", sx: 98, sy: 101, depth: 2 }];
out.pieces = [pieceNear(seen, 101, 100, 10), pieceNear(seen, 300, 300, 10), pieceNear(seen, 200, 200, 10),
    pieceNear([{ key: "p", sx: 0, sy: 0, depth: 9 }, { key: "q", sx: 3, sy: 0, depth: 1 }], 1, 0, 10)];
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def drawn(tmp_path_factory):
    folder = tmp_path_factory.mktemp("sphere")
    tree = TestClient(api.app).get("/sites/apothecary").json()["tree"]
    (folder / "tree.json").write_text(json.dumps(tree), encoding="utf-8")
    script = folder / "run.mjs"
    script.write_text(SCRIPT % {"module": MODULE.as_uri()}, encoding="utf-8")
    done = subprocess.run(
        [NODE, str(script), str(folder / "tree.json")],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return {"tree": tree, **json.loads(done.stdout)}


def _angle(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True)) / (math.hypot(*a) * math.hypot(*b))
    return math.acos(max(-1.0, min(1.0, dot)))


def test_there_is_a_continent_for_each_site_and_a_shelf_for_each_kind_with_a_part(drawn):
    nodes = drawn["tree"]["children"]
    wanted = {n["continent"] for n in nodes}
    continents = drawn["continents"]
    assert {c["id"] for c in continents} == wanted
    # The sites' first, by name, then the shelves.
    ids = [c["id"] for c in continents]
    sites = [i for i in ids if i.startswith("site:")]
    assert ids == [*sorted(sites), *sorted(i for i in ids if not i.startswith("site:"))]
    assert [c["site"] for c in continents] == [i.startswith("site:") for i in ids]
    assert {"site:datum_core", "site:garage", "site:theatre"} <= set(ids)
    assert drawn["names"] == [i.split(":", 1)[1] for i in ids]
    for continent in continents:
        assert continent["members"] == sorted(
            n["name"] for n in nodes if n["continent"] == continent["id"]
        )


def test_a_continents_patch_holds_every_one_of_its_nodes_and_lies_behind_them(drawn):
    nodes = {n["name"]: n for n in drawn["tree"]["children"]}
    for continent in drawn["continents"]:
        for key in continent["members"]:
            middle = drawn["middles"][key]
            assert _angle(middle, continent["centre"]) < continent["angle"], key
            b = nodes[key]["footprint"]
            reach = math.dist(b["min"], b["max"]) / 2
            assert math.hypot(*middle) + reach < continent["far"], key


def test_no_two_continents_patches_overlap(drawn):
    continents = drawn["continents"]
    for i, a in enumerate(continents):
        for b in continents[i + 1 :]:
            assert _angle(a["centre"], b["centre"]) > a["angle"] + b["angle"], (a["id"], b["id"])


def test_an_outline_is_the_edge_of_its_patch_and_the_land_fills_it(drawn):
    for continent, outline, land in zip(
        drawn["continents"], drawn["outlines"], drawn["lands"], strict=True
    ):
        for far, off in outline:
            assert far == pytest.approx(continent["far"])
            assert off == pytest.approx(continent["angle"])
        for far, off in land["points"]:
            assert far == pytest.approx(continent["far"])
            assert off <= continent["angle"] + 1e-9
        assert max(off for _, off in land["points"]) == pytest.approx(continent["angle"])
        used = {index for triangle in land["triangles"] for index in triangle}
        assert used == set(range(len(land["points"])))


def test_a_part_is_joined_to_each_part_it_is_built_from(drawn):
    nodes = {n["name"]: n for n in drawn["tree"]["children"]}
    built = {(link["from"], link["to"]) for link in drawn["links"] if link["kind"] == "built-from"}
    wanted = {
        (name, child)
        for name, node in nodes.items()
        for child in node.get("built_from") or []
        if child in nodes
    }
    assert built == wanted
    assert ("ender3", "creality_v422") in built


def test_no_part_of_the_universe_as_it_stands_is_in_two_sites(drawn):
    """So the universe as served draws no stands-in line; the small one below does."""
    assert [link for link in drawn["links"] if link["kind"] == "stands-in"] == []


def test_a_part_in_two_sites_is_joined_from_each_showing_to_the_other_site(drawn):
    stands = {(link["from"], link["to"]) for link in drawn["two"] if link["kind"] == "stands-in"}
    assert stands == {("pi", "site-b"), ("pi-in-b", "site-a")}


def test_built_from_goes_to_the_showing_on_its_own_continent_else_to_every_one(drawn):
    built = {(link["from"], link["to"]) for link in drawn["two"] if link["kind"] == "built-from"}
    assert built == {("hat", "pi-in-b"), ("case", "pi"), ("case", "pi-in-b")}


def test_the_universe_opens_on_the_site_that_holds_the_most_whatever_a_shelf_holds(drawn):
    """A shelf of loose parts larger than every site is not what the universe opens on:
    the first of the cases below, Things holding more than the garage. The universe as it
    stands opens on the site that holds the most."""
    sizes = {c["id"]: len(c["members"]) for c in drawn["continents"]}
    sites = {name: n for name, n in sizes.items() if name.startswith("site:")}
    assert drawn["opens"] == max(sites, key=lambda name: (sites[name], name)) == "site:garage"
    # Of equals the first by name; a shelf only where there is no site; nothing of nothing.
    assert drawn["opening"] == ["site:garage", "site:a", "kind:Things", None]


def test_the_continent_ahead_is_the_one_the_view_faces_or_nearly(drawn):
    assert drawn["ahead"] == [c["id"] for c in drawn["continents"]]
    assert drawn["nowhere"] is None
    assert drawn["justOutside"] == "a"
    assert drawn["farOutside"] is None


def test_a_choice_brings_a_continent_near_enough_to_fill_the_view_and_never_farther(drawn):
    same, small, wide, tiny, capped = drawn["zooms"]
    assert same == pytest.approx(1.0)
    assert small == pytest.approx(math.tan(0.4) / math.tan(0.1))
    assert wide == 1  # wider than the view: left as far as it is
    assert tiny == 6 and capped == 3  # no nearer than the nearest


def test_a_shell_says_what_it_is(drawn):
    assert drawn["labels"][0] == "Shell 0 \u00b7 built from nothing"
    assert drawn["labels"][-1].endswith("sites")
    assert all("built from those inside" in label for label in drawn["labels"][1:-1])


def test_the_piece_under_the_pointer_is_named_at_any_distance(drawn):
    assert drawn["pieces"] == ["d", None, None, "q"]
