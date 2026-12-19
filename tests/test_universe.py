"""The universe (apothecary/universe.py), a prototype: the inside of a sphere, every
other registered site one piece of it, the capital of a continent, drawn in miniature
from its top-level pieces' extents; every registered part a leaf on the continent of
each site that holds it, or on its kind's shelf, evened in size, a step farther from
the middle for each rank of its composition depth, and turned to face the middle.
"""

import itertools
import math
import subprocess

import pytest
from fastapi.testclient import TestClient

from apothecary import api, sites
from apothecary.facets import kind_of
from apothecary.hierarchy import Assembly, LayoutReport, Site, Structure
from apothecary.models.bounds import BoundingBox3D
from apothecary.models.vectors import Vector3D
from apothecary.orbitals import turned
from apothecary.projects.parts.skeleton import ROOT
from apothecary.projects.registry import load_parts, scan_projects
from apothecary.site_names import UNIVERSE
from apothecary.site_store import SiteStore
from apothecary.sphere import PITCH, STEP, hex_cells
from apothecary.universe import (
    EVEN,
    PIECE_SPAN,
    boxes_of,
    continents_of,
    create_universe_site,
    joins_of,
    parts_held,
    piece_name,
    real_size,
    represent,
    validate_universe,
)

client = TestClient(api.app)


def _registered_part_names():
    return {p.name for p in scan_projects(ROOT) if p.kind == "part" and p.has_part}


def _others():
    """The other registered sites, as the universe is given them."""
    return sites.store.others()


def _leaves(universe: Assembly):
    return [child for child in universe.children if child.part_ref]


def _pieces(universe: Assembly):
    return [child for child in universe.children if child.site_ref]


def _unrepresented(universe: Assembly, sites) -> set:
    """The parts that load and are neither a leaf of ``universe`` nor inside a site
    one of its pieces stands for."""
    leaves = {leaf.part_ref for leaf in _leaves(universe)}
    stood_for = {piece.site_ref for piece in _pieces(universe)}
    inside = set().union(*(parts_held(sites[name]) for name in stood_for)) if stood_for else set()
    return {item.name for item, _part in load_parts(ROOT).parts} - leaves - inside


# --- the parts ---------------------------------------------------------------------------


def test_every_registered_part_is_a_leaf_but_a_building_a_site_holds():
    """A building is tens of metres across: the theatre's site stands for the theatre,
    which is no cell of the bench's catalog."""
    universe = create_universe_site(_others())
    assert {leaf.name for leaf in _leaves(universe)} == _registered_part_names() - {"theatre"}


def test_a_building_no_site_holds_is_a_leaf():
    """Off the grid for its size only while a site's piece stands for it."""
    alone = create_universe_site({})
    assert "theatre" in {leaf.name for leaf in _leaves(alone)}
    without_the_theatre = {n: s for n, s in _others().items() if n != "theatre"}
    assert "theatre" in {leaf.name for leaf in _leaves(create_universe_site(without_the_theatre))}


@pytest.mark.parametrize("held", ["every site", "the garage alone", "no site"])
def test_every_part_that_loads_is_a_leaf_or_inside_a_represented_site(held):
    sites = _others()
    if held == "the garage alone":
        sites = {"garage": sites["garage"]}
    elif held == "no site":
        sites = {}
    assert _unrepresented(create_universe_site(sites), sites) == set()


def test_the_served_universe_leaves_no_part_out():
    universe = sites.store.get(UNIVERSE)
    assert _unrepresented(universe, _others()) == set()


def test_every_leaf_is_a_part_role_with_part_ref_and_footprint():
    for leaf in _leaves(create_universe_site(_others())):
        assert leaf.role == "part"
        assert leaf.part_ref == leaf.name
        assert leaf.footprint is not None
        # a leaf has no geometry/children of its own -- it's addressed by
        # part_ref, not composed like a Structure/Substructure/Feature
        assert leaf.children == []
        assert leaf.additions == []
        assert leaf.subtractions == []
        assert leaf.base is None


def _middle(node):
    box = node.world_bounds().center
    return (box.x, box.y, box.z)


def _reach(node):
    box = node.footprint
    return 0.5 * math.sqrt(box.width**2 + box.height**2 + box.depth**2)


def test_a_leafs_shell_is_the_rank_of_its_composition_depth():
    universe = sites.store.get(UNIVERSE)
    leaves = _leaves(universe)
    by_depth = {}
    for leaf in leaves:
        by_depth.setdefault(leaf.depth, set()).add(leaf.shell)
    # one shell for each depth, outward as the depth is, and no shell empty
    assert all(len(shells) == 1 for shells in by_depth.values())
    ranked = [next(iter(by_depth[d])) for d in sorted(by_depth)]
    assert ranked == list(range(len(ranked)))
    depth = {leaf.name: leaf.depth for leaf in leaves}
    # built from nothing is nearest; what is built from another registered part is not
    assert depth["webcam"] == 0 and depth["webcam_desk_stand"] == 1
    assert depth["creality_v422"] == 0 and depth["ender3"] == 1


def test_a_leaf_carries_its_parts_category_and_the_leaves_it_is_built_from():
    universe = create_universe_site(_others())
    parts = {item.name: part for item, part in load_parts(ROOT).parts}
    leaves = {leaf.name: leaf for leaf in _leaves(universe)}
    for name, leaf in leaves.items():
        assert leaf.category == parts[name].category, name
        assert set(leaf.built_from or ()) <= set(leaves), name
    assert leaves["ender3"].built_from == ["creality_v422"]
    assert leaves["webcam"].built_from is None
    assert all(piece.built_from is None for piece in _pieces(universe))


def _angle(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True)) / (math.hypot(*a) * math.hypot(*b))
    return math.acos(max(-1.0, min(1.0, dot)))


# --- continents ---------------------------------------------------------------------------


def test_a_part_a_site_holds_is_on_that_sites_continent_and_any_other_on_its_kinds_shelf():
    others = _others()
    universe = create_universe_site(others)
    held = {name: parts_held(site) for name, site in others.items()}
    for leaf in _leaves(universe):
        places = sorted(name for name in held if leaf.part_ref in held[name])
        if places:
            assert leaf.continent in {f"site:{name}" for name in places}, leaf.name
        else:
            assert leaf.continent == f"kind:{kind_of(leaf.category) or 'Other'}", leaf.name
    on = {leaf.name: leaf.continent for leaf in _leaves(universe)}
    assert on["raspberry_pi_4"] == "site:garage" and on["ender3"] == "site:garage"
    assert on["dryerknob"] == "kind:Things" and on["webcam_desk_stand"] == "kind:Cameras"
    # A site's piece is the capital of its own.
    assert {p.name: p.continent for p in _pieces(universe)} == {
        piece_name(name): f"site:{name}" for name in others
    }


def test_a_part_in_several_sites_is_shown_once_in_each():
    """The first site by name has the leaf named for the part, each other one named for
    both; a part no site holds any longer goes back to its shelf."""
    store = _store()
    alone = {leaf.name: leaf.continent for leaf in _leaves(store.get("all"))}
    assert alone["dryerknob"] == "kind:Things" and alone["badge"] == "kind:Things"
    store.add("shed", lambda: _knobbed("shed"), lambda _s: LayoutReport())
    store.add("attic", lambda: _knobbed("attic"), lambda _s: LayoutReport())
    shown = {leaf.name: leaf for leaf in _leaves(store.get("all"))}
    assert shown["dryerknob"].continent == "site:attic"
    assert shown["dryerknob-in-shed"].continent == "site:shed"
    assert shown["dryerknob-in-shed"].part_ref == "dryerknob"
    assert shown["dryerknob-in-shed"].footprint == shown["dryerknob"].footprint
    assert shown["dryerknob-in-shed"].scale == shown["dryerknob"].scale
    assert shown["badge"].continent == "kind:Things"
    assert len(shown) == len(alone) + 1
    # Each showing stands at a place of its own.
    assert _middle(shown["dryerknob"]) != _middle(shown["dryerknob-in-shed"])
    store.remove("attic")
    again = {leaf.name: leaf.continent for leaf in _leaves(store.get("all"))}
    assert again["dryerknob"] == "site:shed" and "dryerknob-in-shed" not in again
    store.remove("shed")
    assert {leaf.name: leaf.continent for leaf in _leaves(store.get("all"))} == alone


def test_a_leaf_is_evened_whatever_its_parts_size():
    universe = sites.store.get(UNIVERSE)
    parts = {item.name: part for item, part in load_parts(ROOT).parts}
    for leaf in _leaves(universe):
        assert 2 * _reach(leaf) == pytest.approx(EVEN), leaf.name
        own = parts[leaf.part_ref].get_bounds()
        if own is not None:
            assert leaf.footprint.width == pytest.approx(own.width * leaf.scale), leaf.name
    scale = {leaf.name: leaf.scale for leaf in _leaves(universe)}
    assert scale["whiteboard"] < 1 < scale["calibration_cube"]
    # A site's piece is its miniature, and is not scaled again.
    assert all(piece.scale is None for piece in _pieces(universe))


def test_evening_a_leaf_again_changes_nothing():
    store = _store()
    first = {c.name: (c.scale, c.footprint) for c in _leaves(store.get("all"))}
    assert {c.name: (c.scale, c.footprint) for c in _leaves(store.get("all"))} == first


def test_depth_is_distance_each_shell_a_step_farther_from_the_middle():
    universe = sites.store.get(UNIVERSE)
    nodes = [*_leaves(universe), *_pieces(universe)]
    far = {}
    for node in nodes:
        far.setdefault(node.shell, []).append(math.dist((0, 0, 0), _middle(node)))
    for shell, found in far.items():
        assert max(found) - min(found) < 1e-6, shell
    ordered = [far[shell][0] for shell in sorted(far)]
    for nearer, farther in itertools.pairwise(ordered):
        assert farther - nearer == pytest.approx(STEP)
    # A site's piece stands farthest: on the shell outside every part's.
    assert {p.shell for p in _pieces(universe)} == {max(far)}


def test_a_leaf_stands_beside_each_leaf_on_its_continent_it_is_built_from():
    """On neighbouring cells of the continent's lattice: a pitch apart round the sphere,
    whichever shell each is on. The universe as it stands has several such pairs."""
    universe = sites.store.get(UNIVERSE)
    at = {node.name: _middle(node) for node in universe.children}
    joins = joins_of(universe)
    assert ("ender3", "creality_v422") in joins and len(joins) >= 4
    radius = min(math.dist((0, 0, 0), point) for point in at.values())
    for a, b in joins:
        # A pitch in the plane the continent's cells are laid in, and nearly on the sphere.
        assert _angle(at[a], at[b]) * radius == pytest.approx(PITCH, rel=0.02), (a, b)
    # One built from a leaf on another continent is joined to it by no cell.
    on = {leaf.name: leaf.continent for leaf in _leaves(universe)}
    assert all(on[a] == on[b] for a, b in joins)


def test_a_leaf_built_from_one_on_another_continent_is_seated_by_no_join():
    store = _store()
    assert ("webcam_desk_stand", "webcam") in joins_of(store.get("all"))
    store.add("shed", lambda: _knobbed("shed", "webcam"), lambda _s: LayoutReport())
    universe = store.get("all")
    on = {leaf.name: leaf for leaf in _leaves(universe)}
    assert on["webcam_desk_stand"].built_from == ["webcam"]
    assert on["webcam"].continent == "site:shed" != on["webcam_desk_stand"].continent
    assert ("webcam_desk_stand", "webcam") not in joins_of(universe)


def test_a_continents_nodes_stand_together_and_apart_from_every_other_continents():
    universe = sites.store.get(UNIVERSE)
    continents = continents_of(universe)
    at = {node.name: _middle(node) for node in universe.children}
    radius = min(math.dist((0, 0, 0), point) for point in at.values())
    names = [name for name, _, _ in continents]
    assert names == sorted(names, key=lambda n: (not n.startswith("site:"), n))
    reach = {}
    for name, members, capital in continents:
        cells = hex_cells(len(members))
        reach[name] = max(math.hypot(*cell) for cell in cells) * PITCH / radius
        centre = at[capital] if capital else None
        if centre:
            assert all(_angle(at[m], centre) <= reach[name] + 1e-9 for m in members), name
    for (a, members_a, _), (b, members_b, _) in itertools.combinations(continents, 2):
        nearest = min(_angle(at[m], at[n]) for m in members_a for n in members_b)
        assert nearest * radius > PITCH, (a, b)


def test_no_two_nodes_of_the_universe_overlap():
    universe = sites.store.get(UNIVERSE)
    nodes = [*_leaves(universe), *_pieces(universe)]
    for a, b in itertools.combinations(nodes, 2):
        gap = math.dist(_middle(a), _middle(b)) - _reach(a) - _reach(b)
        assert gap > 0, (a.name, b.name)


def test_every_node_faces_the_middle():
    universe = sites.store.get(UNIVERSE)
    for node in [*_leaves(universe), *_pieces(universe)]:
        x, y, z = _middle(node)
        length = math.dist((0, 0, 0), (x, y, z))
        up = turned((node.turn.x, node.turn.y, node.turn.z), (0, 0, 1))
        assert up == pytest.approx((-x / length, -y / length, -z / length), abs=1e-9), node.name


def test_a_turned_leaf_holds_nothing_and_a_pieces_insides_are_no_level():
    # api._assembly_tree carries a turn for the node and not into what it holds: a leaf
    # holds nothing, and a piece's boxes are given in its own frame (its miniature).
    universe = sites.store.get(UNIVERSE)
    for leaf in _leaves(universe):
        assert leaf.turn is not None
        assert not (leaf.children or leaf.additions or leaf.subtractions)
    tree = client.get(f"/sites/{UNIVERSE}").json()["tree"]
    assert all(child["children"] == [] for child in tree["children"] if child["site_ref"])


def test_a_leaf_is_compiled_at_its_scale():
    universe = create_universe_site(_others())
    leaf = next(leaf for leaf in _leaves(universe) if leaf.name == "whiteboard")
    assert f"scale([{leaf.scale}" in leaf.to_scad_object().render()


def test_the_universe_is_the_same_each_time_it_is_drawn():
    first = create_universe_site(_others())
    second = create_universe_site(_others())
    assert [
        (c.name, c.position, c.turn, c.shell, c.continent, c.scale) for c in first.children
    ] == [(c.name, c.position, c.turn, c.shell, c.continent, c.scale) for c in second.children]


def test_validate_universe_is_always_valid():
    report = validate_universe(create_universe_site(_others()))
    assert report.is_valid
    assert report.violations == []


# --- the other sites, one piece each -------------------------------------------------------


def test_every_other_site_is_one_piece_on_the_farthest_shell_named_for_it():
    sites = _others()
    universe = create_universe_site(sites)
    pieces = _pieces(universe)
    assert [piece.site_ref for piece in pieces] == sorted(sites)
    assert [piece.name for piece in pieces] == [piece_name(name) for name in sorted(sites)]
    assert all(piece.role == "site" for piece in pieces)
    # The pieces come first, and no part has a piece's name: datum_core is a site and a part.
    assert universe.children[: len(pieces)] == pieces
    names = [child.name for child in universe.children]
    assert len(set(names)) == len(names)
    # Outside every part's shell, all on one, and no two at one place.
    outside = max(leaf.shell for leaf in _leaves(universe)) + 1
    assert {piece.shell for piece in pieces} == {outside}
    assert len({_middle(piece) for piece in pieces}) == len(pieces)
    for piece in pieces:
        assert piece.footprint.width <= PIECE_SPAN + 1e-6
        assert piece.footprint.height <= PIECE_SPAN + 1e-6


def test_a_universe_of_sites_alone_has_them_on_the_first_shell():
    universe = Site("all")
    represent(universe, {"a": _bench(), "b": _bench()})
    assert {piece.shell for piece in _pieces(universe)} == {0}


def test_the_universe_does_not_hold_itself():
    assert UNIVERSE in sites.store.names()
    assert UNIVERSE not in sites.store.others()
    universe = sites.store.get(UNIVERSE)
    assert UNIVERSE not in {piece.site_ref for piece in _pieces(universe)}
    assert {piece.site_ref for piece in _pieces(universe)} == set(sites.store.names()) - {UNIVERSE}


def _bench() -> Assembly:
    return Site(
        "bench",
        structures=[
            Structure(
                "table",
                footprint=BoundingBox3D(max_point=Vector3D(x=2000, y=1000, z=800)),
                category="furniture",
            ),
            Structure(
                "lamp",
                position=Vector3D(x=500, y=200, z=800),
                footprint=BoundingBox3D(max_point=Vector3D(x=100, y=100, z=400)),
            ),
        ],
    )


def _knobbed(name: str, part: str = "dryerknob") -> Assembly:
    """A site that holds one registered part, the dryer knob unless another is named."""
    return Site(
        name,
        structures=[
            Structure(
                "knob",
                part_ref=part,
                footprint=BoundingBox3D(max_point=Vector3D(x=40, y=40, z=30)),
            )
        ],
    )


def _store(registry=None) -> SiteStore:
    def valid(_site):
        return LayoutReport()

    held = {} if registry is None else registry
    store = SiteStore(held, universe="all")
    held["all"] = (lambda: create_universe_site(store.others()), valid)
    held.setdefault("bench", (_bench, valid))
    return store


def test_a_site_added_to_the_register_gets_its_piece_and_one_taken_off_loses_it():
    """With no hand work: the register is what the universe is drawn from."""
    store = _store()
    assert [p.site_ref for p in _pieces(store.get("all"))] == ["bench"]
    leaves = {c.name: (c.continent, c.shell) for c in _leaves(store.get("all"))}
    stood = {c.name: (c.position, c.turn) for c in _leaves(store.get("all"))}

    store.add("attic", _bench, lambda _site: LayoutReport())
    pieces = _pieces(store.get("all"))
    assert [p.site_ref for p in pieces] == ["attic", "bench"]
    assert len({_middle(p) for p in pieces}) == 2
    # No part changed its continent or its shell: the new site holds none.
    assert {c.name: (c.continent, c.shell) for c in _leaves(store.get("all"))} == leaves

    store.remove("attic")
    assert [p.site_ref for p in _pieces(store.get("all"))] == ["bench"]
    # Taken off, every part stands where it did.
    assert {c.name: (c.position, c.turn) for c in _leaves(store.get("all"))} == stood


def _nester(outer: str, inner: str) -> Assembly:
    """A site with a node of ``outer`` that holds a node of ``inner``."""
    return Site(
        "nester",
        structures=[
            Assembly(
                name="holder",
                part_ref=outer,
                footprint=BoundingBox3D.for_cube(40.0),
                children=[Assembly(name="held", part_ref=inner)],
            )
        ],
    )


def _shells(universe: Assembly):
    return {c.name: c.shell for c in _leaves(universe)}


def test_depths_follow_the_sites_as_they_stand_with_no_restart():
    store = _store()
    before = _shells(store.get("all"))
    assert before["dryerknob"] == before["solderfan"] == 0
    leaves = {c.name: (c.position, c.turn) for c in _leaves(store.get("all"))}

    store.add("nester", lambda: _nester("dryerknob", "solderfan"), lambda _s: LayoutReport())
    nested = store.get("all")
    shells = _shells(nested)
    assert shells["dryerknob"] == 1 and shells["solderfan"] == 0
    knob = next(c for c in _leaves(nested) if c.name == "dryerknob")
    assert knob.depth == 1 and knob.built_from == ["solderfan"]
    # Only what the nesting touches changed shell.
    assert {n for n in shells if shells[n] != before[n]} == {"dryerknob"}

    store.remove("nester")
    again = store.get("all")
    assert _shells(again) == before
    assert next(c for c in _leaves(again) if c.name == "dryerknob").built_from is None
    assert {c.name: (c.position, c.turn) for c in _leaves(again)} == leaves


def test_a_site_that_holds_no_part_moves_no_continent_whose_slot_it_does_not_take():
    """A continent's place is its name's: the leaves' shells, depths and continents stay,
    and so does where each stands, but for a continent the new site's took the slot of
    and for the sphere growing to hold the new one."""
    store = _store()
    before = {c.name: (c.shell, c.depth, c.continent) for c in _leaves(store.get("all"))}
    at = {c.name: _middle(c) for c in _leaves(store.get("all"))}
    store.add("flat", _bench, lambda _s: LayoutReport())
    after = store.get("all")
    assert {c.name: (c.shell, c.depth, c.continent) for c in _leaves(after)} == before
    turned_away = [c.name for c in _leaves(after) if _angle(_middle(c), at[c.name]) > 1e-6]
    moved = {before[name][2] for name in turned_away}
    assert len(moved) <= 2, sorted(moved)


def test_depths_are_read_again_only_when_what_the_sites_nest_changes(monkeypatch):
    from apothecary import universe as module

    store = _store()
    store.get("all")
    reads = []
    real = module.with_nesting
    monkeypatch.setattr(module, "with_nesting", lambda *a: reads.append(1) or real(*a))
    store.get("all")
    store.add("flat", _bench, lambda _s: LayoutReport())
    store.get("all")
    assert reads == []
    store.add("nester", lambda: _nester("dryerknob", "solderfan"), lambda _s: LayoutReport())
    store.get("all")
    store.get("all")
    assert reads == [1]


def test_a_part_that_says_its_own_list_ignores_a_sites_nesting():
    store = _store()
    store.add(
        "nester", lambda: _nester("matboard_cutter_mount", "solderfan"), lambda _s: LayoutReport()
    )
    mount = next(c for c in _leaves(store.get("all")) if c.name == "matboard_cutter_mount")
    assert mount.built_from == ["v_slot"]


def test_a_site_that_cannot_be_built_now_has_no_piece():
    """A photo arrangement whose picture left the shelf since the names were read."""

    def gone():
        raise KeyError("attic")

    store = _store()
    store.add("attic", gone, lambda _site: LayoutReport())
    assert [p.site_ref for p in _pieces(store.get("all"))] == ["bench"]


def test_a_piece_is_its_sites_top_level_pieces_scaled_into_its_cell():
    store = _store()
    piece = _pieces(store.get("all"))[0]
    assert real_size(store.get("bench")) == Vector3D(x=2000, y=1000, z=1200)
    scale = PIECE_SPAN / 2000
    assert [box.name for box in piece.children] == ["table", "lamp"]
    table, lamp = piece.children
    assert table.footprint.size == Vector3D(x=2000, y=1000, z=800) * scale
    assert table.category == "furniture"
    # About the middle of its cell, on the floor: the lamp stands on the table.
    assert piece.footprint.min_point == Vector3D(x=-1000, y=-500, z=0) * scale
    assert piece.footprint.max_point == Vector3D(x=1000, y=500, z=1200) * scale
    assert lamp.position == Vector3D(x=500 - 1000, y=200 - 500, z=800) * scale


def test_a_piece_follows_its_site():
    """Drawn from the site as it stands, each time the universe is fetched."""
    store = _store()
    lamp = store.get("bench").children[1]
    lamp.position = Vector3D(x=3900, y=200, z=800)
    piece = _pieces(store.get("all"))[0]
    assert real_size(store.get("bench")).x == 4000
    assert piece.footprint.width == pytest.approx(PIECE_SPAN)


def test_the_layout_wins_over_a_piece_or_a_leaf_moved_by_hand():
    store = _store()
    laid = store.get("all")
    piece, leaf = _pieces(laid)[0], _leaves(laid)[0]
    piece_at, leaf_at = piece.position, leaf.position
    piece.position = Vector3D(x=900, y=-600, z=0)
    leaf.position = Vector3D(x=1, y=2, z=3)
    again = store.get("all")
    assert _pieces(again)[0].position == piece_at
    assert _leaves(again)[0].position == leaf_at


def test_a_site_smaller_than_a_cell_is_drawn_the_size_it_is():
    sites = _others()
    piece = next(p for p in _pieces(create_universe_site(sites)) if p.site_ref == "datum_core")
    assert piece.footprint.size == real_size(sites["datum_core"])


def test_a_piece_with_no_footprint_of_its_own_gives_what_it_holds():
    """The garage's building is a shell round its walls: each wall is a box."""
    garage = _others()["garage"]
    building = next(c for c in garage.children if c.name == "garage_building")
    assert building.footprint is None
    names = [box.name for box in boxes_of(garage)]
    assert "garage_building" not in names
    assert {wall.name for wall in building.children} <= set(names)


def test_a_site_that_holds_nothing_with_a_size_is_still_a_piece():
    universe = Site("all")
    represent(universe, {"empty": Site("empty")})
    (piece,) = universe.children
    assert piece.footprint is not None and piece.children == []
    assert "Site: site-empty" in universe.render()
    assert real_size(Site("empty")) is None


# --- as the page is sent it ---------------------------------------------------------------


def test_the_tree_carries_a_pieces_miniature_and_no_level_beneath_it():
    tree = client.get(f"/sites/{UNIVERSE}").json()["tree"]
    pieces = {child["site_ref"]: child for child in tree["children"] if child["site_ref"]}
    assert set(pieces) == {"badges", "chess", "datum_core", "garage", "theatre"}
    garage = pieces["garage"]
    assert garage["name"] == "site-garage" and garage["role"] == "site"
    assert garage["children"] == [] and garage["part_ref"] is None
    real = real_size(sites.store.get("garage"))
    assert garage["site_size"] == [real.x, real.y, real.z]
    # Each box inside the piece's own bounds where it stands, as if it were not turned:
    # the viewer turns the boxes with the piece.
    at = [garage["position"][axis] for axis in "xyz"]
    low = [v + at[i] for i, v in enumerate(garage["footprint"]["min"])]
    high = [v + at[i] for i, v in enumerate(garage["footprint"]["max"])]
    assert garage["miniature"]
    for box in garage["miniature"]:
        for axis in range(3):
            assert low[axis] - 1e-6 <= box["bounds"]["min"][axis]
            assert box["bounds"]["max"][axis] <= high[axis] + 1e-6
    assert {"workbench", "printer_1", "cnc_router"} <= {b["name"] for b in garage["miniature"]}
    # A part's leaf says nothing of a site.
    leaf = next(child for child in tree["children"] if child["part_ref"])
    assert "miniature" not in leaf and leaf.get("site_ref") is None
    # ... but where it stands: its continent, its shell, its depth, the scale it is evened
    # at and the turn that faces it to the middle.
    assert isinstance(leaf["shell"], int) and isinstance(leaf["depth"], int)
    assert leaf["continent"].split(":")[0] in ("site", "kind") and leaf["scale"] > 0
    assert len(leaf["turn"]) == 3
    assert garage["continent"] == "site:garage" and garage["scale"] is None
    assert len(garage["turn"]) == 3 and garage["shell"] > leaf["shell"]


def test_reading_the_universe_starts_no_process(monkeypatch):
    """A piece is drawn from boxes the tree carries: no OpenSCAD render on the load."""

    def refused(*args, **kwargs):
        raise AssertionError(f"a process was started to read the universe: {args}")

    monkeypatch.setattr(subprocess, "run", refused)
    monkeypatch.setattr(subprocess, "Popen", refused)
    body = client.get(f"/sites/{UNIVERSE}").json()
    assert body["is_valid"] and "Site: site-garage" in body["scad"]


def test_the_ring_lists_the_universe_among_the_sites_by_the_name_the_page_gives_it():
    ring = client.post(
        "/menu/resolve", json={"context": {"pointing": "canvas"}, "site": "garage"}
    ).json()
    sites = next(o for o in ring["options"] if o["label"] == "Site")
    listed = {cell["action"]: cell["label"] for cell in sites["children"]}
    assert listed["site:apothecary"] == "Apothecary"
    assert {"site:garage", "site:datum_core", "site:theatre"} <= set(listed)
