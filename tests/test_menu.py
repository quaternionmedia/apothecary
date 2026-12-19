"""The ring's options, and the two limits that are easy to break by accident.

These are the checks that only exist because the option builder lives in Python.
In the browser they would be screenshots; here they are arithmetic.

The second half holds the nine-cells rules: where an option is seated, what an
arrow reaches, and the address that reaches an option again. The browser runs
the same rules, and ``tests/conformance/nine_cells.json`` is generated from the
functions here so the two cannot drift apart unnoticed; run this file as a
script to regenerate it.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from ring_helpers import address_of, every_action, every_address, walk

from apothecary.hierarchy import Assembly, Site
from apothecary.menu import (
    BACK,
    CELLS,
    COMPASS,
    DIRECTIONS,
    LONGEST_LABEL,
    MOST_OPTIONS,
    PLACEMENT,
    Context,
    Device,
    Intent,
    NoSuchCell,
    Option,
    PictureContext,
    Pointing,
    Ring,
    RingTooFull,
    carried_by,
    check_ring,
    control_options,
    nearest,
    resolve,
    router_control_options,
    shorten,
)
from apothecary.primitives import Cube
from apothecary.systems import by_id

CONFORMANCE = Path(__file__).parent / "conformance" / "nine_cells.json"
VIEWER = Path(__file__).parents[1] / "templates" / "fractal_viewer.html.j2"


def _photo_site() -> Assembly:
    return Site(
        "bench",
        structures=[
            Assembly(name="plate_1", role="word", base=Cube(size=1.0)),
            Assembly(name="disc_2", role="word", base=Cube(size=1.0)),
            Assembly(name="printer_1", role="structure", base=Cube(size=1.0)),
        ],
    )


# ---------------------------------------------------------------- the ceiling


def test_a_ring_holds_eight():
    check_ring([Option(id=str(i), label=str(i), action=f"do{i}") for i in range(MOST_OPTIONS)])


def test_a_ninth_option_is_refused_rather_than_hidden():
    with pytest.raises(RingTooFull, match="Group some of them"):
        check_ring(
            [Option(id=str(i), label=str(i), action=f"do{i}") for i in range(MOST_OPTIONS + 1)]
        )


def test_an_empty_ring_is_refused():
    with pytest.raises(ValueError, match="not a ring"):
        check_ring([])


def test_the_refusal_names_the_options_so_it_can_be_acted_on():
    with pytest.raises(RingTooFull) as raised:
        check_ring([Option(id=f"opt{i}", label=str(i), action=f"do{i}") for i in range(9)])
    assert "opt8" in str(raised.value)


def test_a_ring_checks_itself_when_it_is_built():
    """Built through the model, the refusal arrives wrapped but intact.

    A ring built directly reports the refusal as a validation failure rather
    than as `RingTooFull`, because that is what building a model does with a
    refusal. The message is the same and it is the message that has to be
    actionable.
    """
    with pytest.raises(ValueError, match="Group some of them"):
        Ring(options=[Option(id=str(i), label=str(i), action=f"do{i}") for i in range(9)])


# ---------------------------------------------------------------- the labels


def test_a_label_that_is_too_long_is_refused_at_the_source():
    with pytest.raises(ValueError, match="Shorten it"):
        Option(id="x", label="a" * (LONGEST_LABEL + 1), action="x")


@pytest.mark.parametrize(
    "long_name",
    [
        "printer_1.gantry_system",
        "enclosure.mounting_system.m3_boss_fl",
        "a_very_long_compound_name_indeed",
        "site-datum_core",
        "supercalifragilistic",
        "the quick brown fox jumps",
    ],
)
def test_every_shortened_label_fits(long_name):
    assert len(shorten(long_name)) <= LONGEST_LABEL


def test_shortening_never_trails_off():
    """An ellipsis says something was removed without saying what."""
    for name in ("printer_1.gantry_system", "a_very_long_compound_name", "x" * 40):
        short = shorten(name)
        assert "…" not in short and not short.endswith("...")


def test_the_last_part_of_a_path_is_what_is_kept():
    """The ring is already standing on the thing the earlier parts name."""
    assert shorten("printer_1.gantry") == "gantry"


def test_a_short_label_is_left_alone():
    """Nothing is taken away from a label that already fits: its length is checked
    before any dot is read as a path separator, so `nozzle_0.4mm` never comes back
    as `4mm`.
    """
    assert shorten("Fit") == "Fit"
    assert shorten("disc_2") == "disc_2"


@pytest.mark.parametrize(
    "measurement", ["M3.5_bolt", "nozzle_0.4mm", "bench_v1.2", "0.5", "1.6mm", "R0.8"]
)
def test_a_measurement_short_enough_to_fit_is_never_cut(measurement):
    """A 0.4mm nozzle labelled '4mm' is the worst thing this function could do."""
    assert shorten(measurement) == measurement


def test_a_label_is_never_blank():
    """A wedge nobody can read is a wedge nobody can choose on purpose."""
    for nothing_much in ("", "   ", "....", "____", "-" * 30, "gantry_system."):
        assert shorten(nothing_much).strip()


def test_two_things_never_come_out_reading_the_same():
    from apothecary.menu import distinct

    names = ["gantry_system_leftmost", "gantry_system_leftish", "bench.plate_1", "other.plate_1"]
    labels = distinct(names)
    assert len(set(labels)) == len(names)
    assert all(len(label) <= LONGEST_LABEL for label in labels)


def test_a_ring_refuses_two_wedges_that_read_the_same():
    with pytest.raises(ValueError, match="read the same"):
        check_ring(
            [
                Option(id="a", label="Move", action="move-a"),
                Option(id="b", label="Move", action="move-b"),
            ]
        )


def test_a_ring_refuses_two_wedges_that_do_the_same_thing():
    with pytest.raises(ValueError, match="do the same thing"):
        check_ring(
            [Option(id="a", label="A", action="same"), Option(id="b", label="B", action="same")]
        )


def test_a_submenu_is_a_ring_too():
    """A submenu holds eight at most, as the outer ring does."""
    with pytest.raises(ValueError, match="a ring holds"):
        Option(
            id="many",
            label="Many",
            children=[Option(id=str(i), label=str(i), action=f"do{i}") for i in range(9)],
        )


def test_the_rules_still_hold_after_something_is_assigned():
    option = Option(id="a", label="Fine", action="x")
    with pytest.raises(ValueError, match="Shorten it"):
        option.label = "z" * 40


def test_shortening_the_same_name_twice_gives_the_same_answer():
    for name in ("printer_1.gantry_system", "mounting_system", "plate_1"):
        assert shorten(name) == shorten(shorten(name))


def test_a_long_single_word_is_cut_rather_than_left_over_length():
    assert len(shorten("supercalifragilisticexpialidocious")) == LONGEST_LABEL


# ---------------------------------------------------------------- what is offered


def test_the_canvas_ring_offers_the_sites_and_the_sites_systems():
    """Systems, cell 7: each System beneath the level in view, in its colour, opening its
    pieces in place as Site's chips do; greyed, saying why, where its pieces are in
    none."""
    from apothecary.layer_colours import colour_of

    garage = resolve(Context(pointing=Pointing.CANVAS), _garage(), site_names=["garage"])
    systems = garage.options[-1]
    assert (systems.label, systems.cell) == ("Systems", 7)
    assert [(c.label, c.action) for c in systems.children] == [
        (name, f"facet:system:{name}")
        for name in ("Building", "Furniture", "Machines", "Mechanical", "Electrical", "Plumbing")
    ]
    assert systems.children[0].colour == colour_of("system:building")
    assert carried_by("facet:system:Building").name == "VIEWER"
    inside = resolve(
        Context(pointing=Pointing.CANVAS, targets=["printer_1"]), _garage(), site_names=["garage"]
    )
    assert [c.label for c in inside.options[-1].children] == ["Machines"]
    coupon = resolve(
        Context(pointing=Pointing.CANVAS, targets=["router_coupon"]),
        _garage(),
        site_names=["garage"],
    ).options[-1]
    assert (coupon.label, coupon.enabled) == ("Systems", False)
    assert coupon.why == "nothing beneath router_coupon is in one of the Systems"

    photos = resolve(
        Context(pointing=Pointing.CANVAS), _photo_site(), site_names=["bench", "garage"]
    )
    assert every_action([photos]).keys() >= {"site:bench", "fit", "reset"}
    none = photos.options[-1]
    assert (none.label, none.cell, none.enabled) == ("Systems", 7, False)
    assert none.why == "nothing in bench is in one of the Systems"


def test_the_universe_lists_its_parts_by_kind_and_has_nothing_above_it():
    """In the universe Pieces is its parts cut by kind, every part kept and no site among
    them (Site opens those); its cell 7 is Kinds; and Step out, at the top of everything, is
    greyed and says why."""
    from apothecary import sites
    from apothecary.facets import KINDS

    universe = sites.store.get("apothecary")
    ring = resolve(Context(pointing=Pointing.CANVAS), universe, site_names=["garage"])
    pieces, out, kinds = ring.options[0], ring.options[-2], ring.options[-1]
    assert [c.label for c in pieces.children] == list(KINDS)

    def leaves(option):
        return [option] if option.action else [x for c in option.children for x in leaves(c)]

    parts = sorted(c.name for c in universe.children if c.part_ref)
    assert sorted(x.action for x in leaves(pieces)) == [f"select:{p}" for p in parts]
    assert (out.label, out.cell, out.enabled) == ("Step out", 1, False)
    assert "nothing to step out to" in out.why
    assert (kinds.label, kinds.cell) == ("Kinds", 7)
    assert [c.label for c in kinds.children] == list(KINDS)


def test_a_long_plain_list_is_cut_into_as_few_lettered_runs_as_fit():
    """Nine names are two runs, five and four, each named for its letters; a list kept in
    its own order is cut in that order, each run named for its first; nothing is dropped."""
    from apothecary.menu import _fit

    names = ["arch", "bolt", "cog", "disc", "eye", "fin", "gear", "hub", "pin"]
    leaves = [Option(id=n, label=n, action=n) for n in reversed(names)]
    runs = _fit("x", leaves)
    assert [(r.label, [c.label for c in r.children]) for r in runs] == [
        ("a–e", names[:5]),
        ("f–p", names[5:]),
    ]
    same = [Option(id=f"p{i}", label=f"plate {i}", action=f"p{i}") for i in range(10)]
    told = _fit("y", same)
    assert [r.label for r in told] == ["plate 0", "plate 5"]
    kept = _fit("z", leaves, by_name=False)
    assert [r.label for r in kept] == ["pin", "disc"]
    assert [c.label for r in kept for c in r.children] == list(reversed(names))
    assert _fit("w", leaves[:8]) == leaves[:8]


def test_a_canvas_cell_with_nothing_to_group_is_greyed_in_its_cell():
    """The canvas ring's cells are always there, each at its address (``_canvas_ring``):
    Site with no site registered is greyed in its cell rather than gone."""
    ring = resolve(Context(pointing=Pointing.CANVAS), _photo_site())
    site = next(option for option in ring.options if option.id == "Site")
    assert (site.cell, site.enabled, site.children) == (6, False, None)
    view = next(option for option in ring.options if option.id == "view")
    assert "fit" in [option.id for option in view.children]


@pytest.mark.parametrize("how_many", [1, 8, 9, 20, 64])
def test_a_long_list_is_grouped_and_nothing_is_lost(how_many):
    """A long list gets groups of at most eight, and every name is still reachable."""
    names = [f"site_{i}" for i in range(how_many)]
    ring = resolve(Context(pointing=Pointing.CANVAS), _photo_site(), site_names=names)
    reachable = {a for a in every_action([ring]) if a.startswith("site:")}
    assert reachable == {f"site:{n}" for n in names}


def test_more_things_than_grouping_can_show_is_refused_rather_than_cut():
    with pytest.raises(ValueError, match="needs searching"):
        resolve(
            Context(pointing=Pointing.CANVAS),
            _photo_site(),
            site_names=[f"site_{i}" for i in range(100)],
        )


def test_an_option_that_does_not_apply_is_absent_rather_than_greyed_out():
    ring = resolve(Context(pointing=Pointing.NODE, targets=["printer_1"]), _photo_site())
    assert all(option.enabled for option in ring.options)


def test_a_node_ring_can_explain_its_piece():
    ring = resolve(Context(pointing=Pointing.NODE, targets=["plate_1"]), _photo_site())
    assert "explain" in every_action([ring])


@pytest.mark.parametrize("pointing", list(Pointing))
def test_every_kind_of_ring_obeys_both_limits(pointing):
    ring = resolve(
        Context(pointing=pointing, targets=["plate_1"]),
        _photo_site(),
        site_names=["bench", "garage"],
    )
    assert 1 <= len(ring.options) <= MOST_OPTIONS
    for option in ring.options:
        assert len(option.label) <= LONGEST_LABEL
        for child in option.children or []:
            assert len(child.label) <= LONGEST_LABEL


def test_asking_about_a_node_that_is_not_there_still_gives_a_ring():
    ring = resolve(Context(pointing=Pointing.NODE, targets=["nope.nothing"]), _photo_site())
    assert ring.options


# ---------------------------------------------------------------- it changes nothing


def test_working_out_the_options_leaves_the_arrangement_untouched():
    site = _photo_site()
    before = site.model_dump_json()
    for pointing in Pointing:
        resolve(Context(pointing=pointing, targets=["plate_1"]), site)
    assert site.model_dump_json() == before


def test_a_choice_is_carried_as_an_intent_and_nothing_else():
    context = Context(pointing=Pointing.NODE, targets=["plate_1"])
    intent = Intent(action="zoom-in", context=context, option_id="zoom")
    assert intent.action == "zoom-in"
    assert intent.context.targets == ["plate_1"]


def test_a_context_ignores_what_a_page_sends_beyond_it():
    """The pages still send where on screen the ring opened; nothing reads it."""
    context = Context.model_validate(
        {"pointing": "canvas", "targets": [], "where": {"x": 3, "y": 4}}
    )
    assert context.model_dump() == {"pointing": Pointing.CANVAS, "targets": []}


def test_the_things_a_ring_names_are_the_paths_everything_else_uses():
    site = _photo_site()
    ring = resolve(Context(pointing=Pointing.NODE, targets=["plate_1"]), site)
    assert ring.title == "plate_1"
    assert any(child.name == "plate_1" for child in site.children)


# ---------------------------------------------------------------- shape of an option


def test_an_option_either_does_something_or_opens_another_ring():
    with pytest.raises(ValueError, match="do something or open"):
        Option(id="x", label="X")
    with pytest.raises(ValueError, match="do something or open"):
        Option(id="x", label="X", action="a", children=[Option(id="y", label="Y", action="b")])


# ---------------------------------------------------------------- the nine cells


def _leaves(how_many: int) -> list:
    return [Option(id=f"o{i}", label=f"L{i}", action=f"do{i}") for i in range(how_many)]


PRINTER = Device(port="/dev/ttyUSB0", printer=True, armed=False, bound=True)


def _node_with_printer(device: Device = PRINTER) -> Ring:
    context = Context(pointing=Pointing.NODE, targets=["printer_1"])
    return resolve(context, _photo_site(), device=device)


def _device_ring(device: Device = PRINTER) -> Ring:
    return resolve(Context(pointing=Pointing.DEVICE, targets=[device.port]), device=device)


def _control_ring(device: Device = PRINTER) -> Ring:
    return Ring(title="Control", options=control_options(device))


@pytest.mark.parametrize("how_many", range(1, MOST_OPTIONS + 1))
def test_options_are_seated_cardinals_first(how_many):
    """The i-th option sits in cell PLACEMENT[i]: up, right, down, left, then corners."""
    ring = Ring(options=_leaves(how_many))
    assert [o.cell for o in ring.options] == list(PLACEMENT[:how_many])


def test_a_four_option_ring_sits_at_up_right_down_left():
    assert set(Ring(options=_leaves(4)).cells()) == {8, 6, 2, 4}


def test_the_centre_is_never_seated():
    """Cell 5 backs out. A centre that sometimes chooses cannot be used blind."""
    assert BACK not in PLACEMENT
    assert BACK not in COMPASS
    for how_many in range(1, MOST_OPTIONS + 1):
        assert BACK not in Ring(options=_leaves(how_many)).cells()
    with pytest.raises(NoSuchCell, match="backs out"):
        Ring(options=_leaves(8)).at(BACK)


def test_a_ninth_option_still_has_no_cell_to_sit_in():
    assert len(PLACEMENT) == MOST_OPTIONS
    with pytest.raises(RingTooFull):
        check_ring(_leaves(MOST_OPTIONS + 1))
    with pytest.raises(ValueError, match="a ring holds"):
        Ring(options=_leaves(MOST_OPTIONS + 1))


def test_a_cell_is_given_by_the_ring_and_never_by_hand():
    with pytest.raises(ValueError, match="given by hand"):
        Option(id="x", label="X", action="x", cell=8)
    option = Option(id="x", label="X", action="x")
    assert option.cell is None
    with pytest.raises(ValueError, match="given by hand"):
        option.cell = 8
    Ring(options=[option])
    assert option.cell == 8


def test_reseating_a_ring_moves_its_options():
    """The seat follows the position, so swapping the options re-seats them."""
    first, second = _leaves(2)
    ring = Ring(options=[first, second])
    assert (first.cell, second.cell) == (8, 6)
    ring.options = [second, first]
    assert (second.cell, first.cell) == (8, 6)


def test_a_submenu_seats_its_children_too():
    parent = Option(id="p", label="P", children=_leaves(3))
    assert [c.cell for c in parent.children] == [8, 6, 2]


def test_every_cell_has_one_number_and_one_direction():
    """The keypad and the compass name the same eight cells."""
    assert set(PLACEMENT) == set(COMPASS) == set(CELLS) - {BACK}
    assert len(set(PLACEMENT)) == len(set(COMPASS)) == 8
    assert COMPASS[0] == 8, "up is the first wedge"
    assert CELLS[BACK] == (1, 1), "the centre is the centre"


def test_at_and_cells_agree():
    ring = Ring(options=_leaves(5))
    for cell, option in ring.cells().items():
        assert ring.at(cell) is option
    with pytest.raises(NoSuchCell, match="empty"):
        ring.at(7)
    with pytest.raises(NoSuchCell, match="not a cell"):
        ring.at(0)


# ---------------------------------------------------------------- addresses


def test_walk_and_address_round_trip_through_device_control_jog():
    """Device > Control > Jog > Y+ on a node with a printer pinned to it.

    The address is computed, not assumed: Device is seated after every cell the
    piece always has (Step in, Move, Why this), the fourth on this leaf's ring,
    Control the eighth on the device ring (Flash is the third), Jog the third on
    the control ring, and Y+ the first on the jog pad: ⌗4728. Inside the device
    ring the digits are the same everywhere: 728.
    """
    ring = _node_with_printer()
    expected = "".join(str(PLACEMENT[i]) for i in (3, 7, 2, 0))
    address = address_of(ring, "control:jog:Y+")
    assert address == expected == "4728"
    assert walk(ring, address).action == "control:jog:Y+"
    assert BACK not in {int(digit) for digit in address}


def test_every_address_walks_back_to_its_own_action():
    for ring in (_node_with_printer(), _device_ring(), _control_ring()):
        for address, action in every_address(ring).items():
            assert walk(ring, address).action == action
            option = walk(ring, address)
            assert address_of(ring, option.id) == address


def test_the_jog_pad_is_the_keypad():
    """Y+ up, X+ right, Y- down, X- left, Z+ and Z- in the right-hand corners."""
    jog = walk(_control_ring(), str(PLACEMENT[2]))
    assert {c.label: c.cell for c in jog.children} == {
        "Y+": 8,
        "X+": 6,
        "Y-": 2,
        "X-": 4,
        "Z+": 9,
        "Z-": 3,
    }


def test_an_address_through_an_option_that_does_something_goes_nowhere():
    ring = _device_ring()
    with pytest.raises(NoSuchCell, match="does something rather than opening"):
        walk(ring, "88")


def test_an_address_into_an_empty_cell_is_refused():
    with pytest.raises(NoSuchCell, match="empty"):
        walk(Ring(options=_leaves(4)), "7")


@pytest.mark.parametrize("bad", ["", "5", "85", "0", "a", "8 6"])
def test_an_address_is_digits_and_never_five(bad):
    with pytest.raises(NoSuchCell):
        walk(_device_ring(), bad)


def test_an_option_that_is_not_there_has_no_address():
    with pytest.raises(NoSuchCell, match="no option called"):
        address_of(_device_ring(), "nope")


def test_every_address_covers_every_leaf():
    """Every action a ring can produce has exactly one address that reaches it."""
    for ring in (
        _node_with_printer(),
        _device_ring(),
        _control_ring(),
        resolve(
            Context(pointing=Pointing.CANVAS),
            _photo_site(),
            site_names=[f"site_{i}" for i in range(20)],
        ),
    ):
        by_address = every_address(ring)
        assert sorted(by_address.values()) == sorted(every_action([ring]))


def test_an_intent_carries_its_address():
    context = Context(pointing=Pointing.NODE, targets=["printer_1"])
    intent = Intent(
        action="control:jog:Y+", context=context, option_id="control:jog:Y+", address="2728"
    )
    assert intent.address == "2728"
    assert Intent(action="fit", context=context, option_id="fit").address is None
    for bad in ("5", "85", "", "x"):
        with pytest.raises(ValueError, match="run of cells"):
            Intent(action="fit", context=context, option_id="fit", address=bad)


# ---------------------------------------------------------------- nearest in a direction

FOUR = [8, 6, 2, 4]
EIGHT = list(PLACEMENT)

# (occupied, from, direction, expected). The first block is the contract's own
# examples; the rest are the corners of the rule.
NEAREST_VECTORS = [
    (FOUR, 8, "left", 4),
    (FOUR, 8, "right", 6),
    (FOUR, 8, "down", 2),
    (FOUR, 4, "up", 8),
    (EIGHT, None, "up", 8),
    (EIGHT, 8, "up", 8),
    (EIGHT, 9, "left", 8),
    (EIGHT, 7, "down", 4),
    (EIGHT, 1, "right", 2),
    # nothing highlighted: the first arrow starts from the centre
    (FOUR, None, "left", 4),
    (FOUR, None, "down", 2),
    (EIGHT, None, "right", 6),
    ([9, 3], None, "up", 9),
    ([7, 1], None, "down", 1),
    # the corner is reached by walking: Up then Left
    (EIGHT, 8, "left", 7),
    (EIGHT, 4, "up", 7),
    # straight ahead beats nearer-but-aside
    (FOUR, 6, "left", 4),
    ([8, 6, 2, 4, 9], 4, "right", 6),
    ([9, 4, 2], 9, "down", 2),
    # nothing ahead: the highlight stays put
    (FOUR, 2, "down", 2),
    (FOUR, 4, "left", 4),
    ([8], 8, "down", 8),
    # only something aside: it is still ahead, so it is reached
    ([8, 3], 8, "down", 3),
    ([7, 2], 7, "right", 2),
    # a tie in every respect but the number: the lower cell wins
    ([8, 9, 3, 1, 7], 8, "down", 1),
    # the current cell is never a candidate, even from the centre
    ([8, 6, 2, 4], 5, "up", 8),
    ([8, 6, 2, 4, 9, 3, 1, 7], 3, "up", 6),
    ([8, 6, 2, 4, 9, 3, 1, 7], 3, "left", 2),
]


@pytest.mark.parametrize("occupied, from_cell, direction, expected", NEAREST_VECTORS)
def test_an_arrow_reaches_the_nearest_occupied_cell(occupied, from_cell, direction, expected):
    assert nearest(occupied, from_cell, direction) == expected


def test_every_cardinal_of_a_four_option_ring_is_reachable_by_arrows_alone():
    """The defect the record names: walking a row leaves left unreachable from up."""
    reached = {None}
    frontier = [None]
    while frontier:
        here = frontier.pop()
        for direction in DIRECTIONS:
            there = nearest(FOUR, here, direction)
            if there not in reached:
                reached.add(there)
                frontier.append(there)
    assert reached - {None} == set(FOUR)


def test_nearest_refuses_what_is_not_a_cell_or_a_direction():
    with pytest.raises(ValueError, match="not a direction"):
        nearest(FOUR, 8, "north")
    with pytest.raises(ValueError, match="cannot be occupied"):
        nearest([8, 5], 8, "down")
    with pytest.raises(ValueError, match="not cells"):
        nearest([8, 10], 8, "down")


# ---------------------------------------------------------------- the device rings


def test_a_node_with_no_device_has_no_device_option():
    ring = resolve(Context(pointing=Pointing.NODE, targets=["printer_1"]), _photo_site())
    assert "device" not in [o.id for o in ring.options]
    assert not any(a.startswith("device:") for a in every_action([ring]))


def test_a_node_whose_device_is_not_bound_has_no_device_option():
    loose = Device(port="/dev/ttyUSB0", printer=True, bound=False)
    ring = _node_with_printer(loose)
    assert "device" not in [o.id for o in ring.options]


def test_a_part_whose_sketch_no_board_runs_offers_to_flash_it_where_device_would_be():
    """Told the sketch of a part of its own that no board connected runs, a piece's
    ring offers Flash its sketch, last, where a board running it would have Device;
    with a board pinned it has Device instead, and told nothing it has neither."""
    at = Context(pointing=Pointing.NODE, targets=["printer_1"])
    ring = resolve(at, _photo_site(), sketch="footpedal")
    ids = [o.id for o in ring.options]
    assert ids[-1] == "device:flash-sketch" and "device" not in ids
    assert "device:flash-sketch" in every_action([ring])
    pinned = resolve(at, _photo_site(), device=PRINTER, sketch="footpedal")
    assert [o.id for o in pinned.options][-1] == "device"
    assert "device:flash-sketch" not in [o.id for o in resolve(at, _photo_site()).options]


def test_a_bound_device_is_seated_after_every_cell_a_piece_always_has():
    """Device comes and goes with a board pinned, so it is seated after Step in, Move
    and Why this and whatever the piece is -- last on a piece at the top of its site,
    before Parent on one inside another -- and those keep one address everywhere."""
    ring = _node_with_printer()
    ids = [o.id for o in ring.options]
    assert ids[:3] == ["zoom", "move", "why"] and ids[-1] == "device"
    device = walk(ring, address_of(ring, "device"))
    assert [(c.label, c.cell) for c in device.children] == [
        ("Open", 8),
        ("Poll", 6),
        ("Flash", 2),
        ("Query", 4),
        ("Unpin", 9),
        ("Rescan", 3),
        ("Link", 1),
        ("Control", 7),
    ]
    # Open is the board's Machine. A printer's Flash holds its cell though it is
    # never chosen, so every cell after it is the same on a printer and a devkit:
    # Control at 7, jog Y+ from this printer's node ⌗4728.
    assert device.children[0].action == "device:open"
    assert device.children[2].action == "device:flash"
    assert "device:watch" not in set(every_action([ring]))
    assert "device:monitor" not in set(every_action([ring]))
    assert address_of(ring, "device:query") == "44"
    assert address_of(ring, "device:unpin") == "49"
    assert address_of(ring, "device:rescan") == "43"
    assert address_of(ring, "device:reconnect") == "418"
    assert address_of(ring, "control:arm") == "477"
    assert address_of(ring, "control:estop") == "471"
    # A printer keeps its own firmware: its Flash holds the cell and cannot be chosen.
    assert device.children[2].enabled is False
    # Link sits before Control on purpose: cell 1 on a devkit and on a printer alike.
    devkit = walk(_node_with_printer(Device(port="/dev/ttyACM0", bound=True)), "4")
    assert devkit.children[-1].label == "Link" and devkit.children[-1].cell == 1
    assert devkit.children[2].label == "Flash" and devkit.children[2].enabled is True


def test_a_devkit_listens_and_probes_from_link_and_a_printer_does_neither():
    """A devkit's port is opened only when asked: Link › Listen streams it (⌗414 from
    its leaf's ring), Link › Probe asks esptool (⌗419). Appended after Release, so
    Reconnect, Reboot and Release keep their cells; a printer is polled over its held
    link and has neither. Reboot, which cannot be undone, is chosen twice."""
    devkit = Device(port="/dev/ttyACM0", bound=True)
    node = _node_with_printer(devkit)
    link = walk(node, "41")
    assert [(c.label, c.action, c.cell) for c in link.children] == [
        ("Reconnect", "device:reconnect", 8),
        ("Reboot", "device:reset", 6),
        ("Release", "device:release", 2),
        ("Listen", "device:listen", 4),
        ("Probe", "device:probe", 9),
    ]
    assert [c.twice for c in link.children] == [False, True, False, False, False]
    assert address_of(node, "device:listen") == "414"
    assert address_of(_device_ring(devkit), "device:listen") == "14"
    printer = walk(_node_with_printer(), "41")
    assert [c.action for c in printer.children] == [
        "device:reconnect",
        "device:reset",
        "device:release",
    ]
    for verb in ("device:listen", "device:probe", "device:flash"):
        assert carried_by(verb).name == "VIEWER"


def test_control_is_absent_when_the_board_is_not_a_printer():
    board = Device(port="/dev/ttyACM0", printer=False, bound=True)
    for ring in (_node_with_printer(board), _device_ring(board)):
        assert "control" not in every_address(ring).values()
        assert not any(a.startswith("control:") for a in every_action([ring]))


def test_pin_or_unpin_depends_on_whether_the_port_is_bound():
    assert "device:pin" in every_action([_device_ring(Device(port="/dev/ttyUSB0"))])
    assert "device:unpin" in every_action([_device_ring(PRINTER)])


def test_arm_or_disarm_depends_on_the_latch():
    disarmed = every_action([_control_ring(PRINTER)])
    assert "control:arm" in disarmed and "control:disarm" not in disarmed
    armed = every_action([_control_ring(Device(port="/dev/ttyUSB0", printer=True, armed=True))])
    assert "control:disarm" in armed and "control:arm" not in armed


def test_the_control_ring_offers_every_allowlisted_verb():
    assert set(every_action([_control_ring()])) == {
        "control:hotend-on",
        "control:hotend-off",
        "control:bed-on",
        "control:bed-off",
        "control:home",
        "control:home-xy",
        "control:home-z",
        "control:home-x",
        "control:home-y",
        "control:jog:Y+",
        "control:jog:X+",
        "control:jog:Y-",
        "control:jog:X-",
        "control:jog:Z+",
        "control:jog:Z-",
        "control:fan-on",
        "control:fan-off",
        "control:sd-resume",
        "control:sd-pause",
        "control:sd-abort",
        "print:start",
        "print:preview",
        "print:plan",
        "print:level",
        "print:adhesion",
        "print:offset",
        "print:parking",
        "print:park-hold",
        "print:park-here",
        "print:ladder",
        "print:extrude",
        "print:retract",
        "print:extrusion-keep",
        "print:extrusion-steady",
        "print:extrusion-hesitates",
        "control:motors-off",
        "control:quickstop",
        "control:break-wait",
        "control:mesh-on",
        "control:mesh-off",
        "control:corner:FL",
        "control:corner:FR",
        "control:corner:BL",
        "control:corner:BR",
        "level:probe",
        "level:read",
        "control:estop",
        "control:arm",
    }


ROUTER = Device(port="/dev/ttyUSB1", printer=True, machine="router", armed=False, bound=True)
STATIC = Path(__file__).parents[1] / "apothecary" / "static"


def _labels_by_action(options) -> dict:
    out = {}
    for o in options:
        if o.action:
            out[o.action] = o.label
        out.update(_labels_by_action(o.children or []))
    return out


def test_the_control_ring_says_what_the_machine_s_windows_say():
    """A job's acts are worded once: the Print window's Abort, and a printer's Pause where a
    router's is Hold (static/machine_words.js pauseWord), are what the control ring's cells
    say too; the Feedback window's Take turn and Undo turn, what a part's piece's Feedback
    cells say."""
    machine = (STATIC / "widgets" / "machine.js").read_text(encoding="utf-8")
    feedback = (STATIC / "widgets" / "feedback.js").read_text(encoding="utf-8")
    words = (STATIC / "machine_words.js").read_text(encoding="utf-8")

    def button(name: str, text: str = machine) -> str:
        said = re.search(rf'id="{name}"[^>]*>([^<]+)</button>', text)[1]
        return re.sub(r"^\W+", "", said)

    pause = dict(re.findall(r'verb: "(\w+)".*?pauseWord: "(\w+)"', words))
    printer = _labels_by_action(control_options(PRINTER))
    router = _labels_by_action(router_control_options(ROUTER))
    on = Context(pointing=Pointing.NODE, targets=["footpedal"])
    piece = _labels_by_action(
        resolve(on, _garage(), picture=PictureContext(printers=["printer_1"])).options
    )
    assert piece["feedback:tune-apply"] == button("feedback-tune-apply", feedback) == "Take turn"
    assert piece["feedback:tune-undo"] == button("feedback-tune-undo", feedback) == "Undo turn"
    for action, name, label in (
        ("feedback:try-probe", "feedback-try-probe", "Probe first"),
        ("feedback:try-brim", "feedback-try-brim", "Brim"),
        ("feedback:try-raft", "feedback-try-raft", "Raft"),
    ):
        assert piece[action] == button(name, feedback) == label
    assert printer["control:sd-abort"] == router["control:job-abort"] == button("print-cancel")
    assert button("print-cancel") == "Abort"
    assert printer["control:sd-pause"] == pause["Print"] == "Pause"
    assert router["control:job-hold"] == pause["Cut"] == "Hold"
    # The pad's SD print buttons are the same three acts, worded as the ring's cells.
    for line, action in (
        ("M24", "control:sd-resume"),
        ("M25", "control:sd-pause"),
        ("M524", "control:sd-abort"),
    ):
        said = re.search(rf'data-cmd="{line}"[^>]*>([^<]+)</button>', machine)[1]
        assert re.sub(r"^\W+", "", said) == printer[action], (line, said)


def test_the_bed_windows_buttons_say_what_their_ring_cells_say():
    """Fixes' Keep mount, Make these and Here, and Runs' Probe hot, are worded as their
    cells of Panels › Machine › Bed are (widgets/bed_shims.js)."""
    from apothecary import menu

    bed = (STATIC / "widgets" / "bed_shims.js").read_text(encoding="utf-8")
    cells = _labels_by_action(menu._bed([]).children)
    for action, name in (
        ("bed:keep", "bed-keep"),
        ("bed:make", "bed-make"),
        ("bed:probe-hot", "bed-probe-hot"),
        ("bed:where", "bed-where-here"),
    ):
        said = re.search(rf'id="{name}"[^>]*>([^<]+)</button>', bed)[1]
        assert re.sub(r"^\W+", "", said) == cells[action], (name, said)


def test_a_machine_drawn_as_a_part_has_no_slice_and_its_ring_holds():
    """The router is a part (anolex_4060_evo_ultra_2) standing in the garage; with a
    printer pinned there it is no more sliced than printer_1 is, and its ring, with its
    controller's Device last, holds eight."""
    garage = _garage()
    seen = PictureContext(printers=["printer_1"])
    ring = resolve(
        Context(pointing=Pointing.NODE, targets=["cnc_router"]), garage, device=ROUTER, picture=seen
    )
    labels = [o.label for o in ring.options]
    assert "Slice" not in labels and labels[-2:] == ["Part", "Device"]
    assert len(ring.options) <= 8
    device = next(o for o in ring.options if o.label == "Device")
    control = next(o for o in device.children if o.label == "Control")
    assert [o.label for o in control.children][:3] == ["Home", "Unlock", "Jog"]


def test_a_router_s_control_ring_is_its_own():
    """A router's Control ring has no heaters or bed: homing, unlock and jog first, the
    spindle, work zero and the probe, the cut's verbs, and Stop, destructive."""
    ring = _control_ring(ROUTER)
    assert [o.label for o in ring.options] == [
        "Home",
        "Unlock",
        "Jog",
        "Spindle",
        "Zero",
        "Cut",
        "Stop",
        "Arm",
    ]
    assert set(every_action([ring])) == {
        "control:home",
        "control:home-x",
        "control:home-y",
        "control:home-z",
        "control:unlock",
        "control:jog:Y+",
        "control:jog:X+",
        "control:jog:Y-",
        "control:jog:X-",
        "control:jog:Z+",
        "control:jog:Z-",
        "control:jog-cancel",
        "control:jog:A",
        "control:spindle-on",
        "control:spindle-off",
        "control:zero-xyz",
        "control:zero-z",
        "control:zero-a",
        "control:go-zero",
        "control:top-z",
        "control:probe-z",
        "control:probe-plate",
        "control:rotary-settings",
        "control:job-resume",
        "control:job-hold",
        "control:job-abort",
        "print:start",
        "print:preview",
        "print:plan",
        "print:rotary",
        "print:tile-columns",
        "print:tile-rows",
        "control:estop",
        "control:arm",
    }
    stop = next(o for o in ring.options if o.label == "Stop")
    assert stop.destructive and not any(o.destructive for o in ring.options if o is not stop)
    # The jog pad is seated as a printer's is: the keypad's arrows, then Stop jog.
    jog = next(o for o in ring.options if o.label == "Jog")
    printers = next(o for o in _control_ring().options if o.label == "Jog").children
    assert [(c.label, c.cell) for c in jog.children[:6]] == [(c.label, c.cell) for c in printers]
    armed = every_action([_control_ring(ROUTER.model_copy(update={"armed": True}))])
    assert "control:disarm" in armed and "control:arm" not in armed
    # A printer's ring is unchanged by the router's.
    assert "control:hotend-on" in every_action([_control_ring()])


def test_stop_is_marked_destructive_and_nothing_else_on_the_ring_is():
    ring = _control_ring()
    assert {o.id for o in ring.options if o.destructive} == {"control:estop"}


# ------------------------------------------------- greyed from the server's answer

LATCH_DOWN = "/dev/ttyUSB0: control is not armed -- arm it first"


def _refused(why: str, kind: str = "armed") -> dict:
    return {"ok": False, "why": why, "kind": kind}


def _judged(base: Device, can: dict) -> Device:
    """``base`` told what the server would refuse of its port now."""
    return Device(**{**base.model_dump(), "can": can})


def _leaves_of(option) -> list:
    return [o for o in (option.children or []) if o.action]


def test_a_machine_cell_the_server_would_refuse_is_greyed_with_its_reason():
    """Told the port's answer (``can`` on its status, firmware/can.py), the ring greys
    each act the server would refuse, with the server's words, as the Machine greys
    its button; what the answer allows stays, and no cell moves."""
    device = _judged(PRINTER, {"jog": _refused(LATCH_DOWN), "home": {"ok": True}})
    ring = _device_ring(device)
    jog = walk(ring, "72")  # Control › Jog
    assert [(c.label, c.enabled, c.why) for c in jog.children] == [
        (axis, False, LATCH_DOWN) for axis in ("Y+", "X+", "Y-", "X-", "Z+", "Z-")
    ]
    assert all(c.enabled and c.why is None for c in walk(ring, "76").children)  # Home
    assert walk(ring, "72").enabled  # a ring of acts opens whatever its acts say
    assert every_address(ring) == every_address(_device_ring(PRINTER))
    # The same from a piece's ring: the Device it carries is greyed alike.
    node = _node_with_printer(device)
    assert walk(node, "4728").why == LATCH_DOWN
    # Told nothing, nothing is greyed.
    assert all(walk(_device_ring(PRINTER), a).enabled for a in every_address(ring) if a != "2")


def test_a_printers_one_axis_home_is_its_home_and_a_routers_is_its_own():
    """A verb with a dot falls back to the one before it, as static/can.js reads it: a
    printer's Home X is answered by its ``home``; a router's by its own ``home.X``."""
    printer = _device_ring(_judged(PRINTER, {"home": _refused("not homed", "homed")}))
    assert all(not c.enabled for c in walk(printer, "76").children)
    router = _device_ring(
        _judged(ROUTER, {"home": {"ok": True}, "home.X": _refused("X has not shown its switch")})
    )
    home = {c.label: c for c in walk(router, "78").children}
    assert not home["X"].enabled and home["X"].why == "X has not shown its switch"
    assert home["All"].enabled and home["Y"].enabled and home["Z"].enabled


def test_a_print_cell_is_the_jobs_while_one_runs_from_here_and_the_lines_otherwise():
    """Print's Pause, Resume and Abort do whichever is running, as the Machine carries
    them: the job's verb while a job from the host runs (its ``print.cancel`` is ok), the
    card's line otherwise."""
    idle = {"print.cancel": _refused("no print is running", "idle"), "card.pause": {"ok": True}}
    pause = {c.label: c for c in walk(_device_ring(_judged(PRINTER, idle)), "79").children}
    assert pause["Pause"].enabled  # M25, to the card
    paused = {
        "print.cancel": {"ok": True},
        "print.pause": _refused("the print is paused, not running", "idle"),
        "card.pause": _refused("a print holds the port", "held"),
    }
    pause = {c.label: c for c in walk(_device_ring(_judged(PRINTER, paused)), "79").children}
    assert not pause["Pause"].enabled and pause["Pause"].why == "the print is paused, not running"
    assert pause["Abort"].enabled


def _answered(monkeypatch, kind: str, armed: bool) -> dict:
    """What the server answers for an idle port of ``kind``, its latch as ``armed``."""
    from apothecary.firmware import can

    facts = can.Facts("/dev/x", None, armed, None, None, None, None, None, kind, None)
    monkeypatch.setattr(can, "facts_of", lambda *a, **k: facts)
    return can.can_now("/dev/x")


@pytest.mark.parametrize("base", [PRINTER, ROUTER], ids=["printer", "router"])
def test_the_stops_are_never_greyed_on_the_ring(base, monkeypatch):
    """E-STOP is never greyed, whatever an answer says of it, as the Machine's E-STOP and
    the pad's are not; and with the latch down what interrupts or turns off -- Break
    wait, Quickstop, Stop jog, Hold, the heaters and the spindle off -- stays, as the
    server takes it, while what needs the latch is greyed for it."""
    everything = {
        verb: _refused("refused")
        for verb in _answered(monkeypatch, base.machine or "printer", True)
    }
    ring = _device_ring(_judged(base, everything))
    stop = walk(ring, address_of(ring, "control:estop"))
    assert stop.enabled and stop.why is None
    down = _answered(monkeypatch, base.machine or "printer", False)
    ring = _device_ring(_judged(base, down))
    acts = {a: walk(ring, address) for address, a in every_address(ring).items()}
    live = {
        "printer": ("control:break-wait", "control:quickstop", "control:hotend-off",
                    "control:bed-off", "control:fan-off", "control:sd-pause", "control:estop"),
        "router": ("control:jog-cancel", "control:job-hold", "control:spindle-off",
                   "control:job-abort", "control:estop"),
    }[base.machine or "printer"]  # fmt: skip
    for action in live:
        assert acts[action].enabled, (action, acts[action].why)
    assert not acts["control:jog:Y+"].enabled and "not armed" in acts["control:jog:Y+"].why
    assert not acts["control:home"].enabled


def test_a_printers_flash_says_why_it_cannot_be_chosen():
    flash = walk(_device_ring(), "2")
    assert flash.enabled is False and "keeps its own firmware" in flash.why
    devkit = walk(_device_ring(Device(port="/dev/ttyACM0", bound=True)), "2")
    assert devkit.enabled and devkit.why is None


def test_the_device_ring_stands_on_the_port_s_last_segment():
    assert _device_ring().title == "ttyUSB0"
    long_leaf = _device_ring(Device(port="/dev/serial/by-id/usb-Marlin_Ender-if00")).title
    assert len(long_leaf) <= LONGEST_LABEL and "/" not in long_leaf


def test_the_device_ring_is_titled_by_the_machine_its_board_is_pinned_to():
    """Told the machine's name (the server's firmware/can.py ``who``), the ring on the port
    says it, as the windows and a reason do; told none, it says the port."""
    named = Device(port="/dev/ttyUSB0", printer=True, name="printer_1")
    assert _device_ring(named).title == "printer_1"
    assert _device_ring(Device(port="/dev/ttyUSB0", printer=True)).title == "ttyUSB0"


def test_a_device_ring_with_nothing_to_stand_on_is_refused():
    with pytest.raises(ValueError, match="stands on a port"):
        resolve(Context(pointing=Pointing.DEVICE))


def test_a_device_ring_is_built_from_the_port_alone_when_nothing_more_is_known():
    ring = resolve(Context(pointing=Pointing.DEVICE, targets=["/dev/ttyACM1"]))
    assert ring.title == "ttyACM1"
    assert "device:pin" in every_action([ring])
    assert "control" not in [o.id for o in ring.options]


def _every_label(options):
    for option in options:
        yield option.label
        if option.children:
            yield from _every_label(option.children)


def test_every_device_and_control_label_fits():
    armed = Device(port="/dev/ttyUSB0", printer=True, armed=True, bound=True)
    for ring in (_node_with_printer(), _device_ring(), _control_ring(), _control_ring(armed)):
        for label in _every_label(ring.options):
            assert len(label) <= LONGEST_LABEL, label


def test_every_ring_the_device_opens_obeys_the_ceiling():
    for ring in (_node_with_printer(), _device_ring(), _control_ring()):
        for address in every_address(ring):
            for depth in range(1, len(address)):
                assert len(walk(ring, address[:depth]).children) <= MOST_OPTIONS


# ---------------------------------------------------------------- conformance

ADDRESS_PATHS = [
    ("control", ["Jog", "Y+"]),
    ("control", ["Jog", "Z-"]),
    ("control", ["Heat", "Bed on"]),
    ("control", ["Home", "All"]),
    ("control", ["Stop"]),
    ("control", ["Arm"]),
    ("device", ["Control", "Jog", "Y+"]),
    ("device", ["Unpin"]),
    ("node", ["Device", "Control", "Jog", "Y+"]),
    ("node", ["Why this"]),
]


def _by_labels(ring: Ring, path: list) -> str:
    """The address of a leaf named by its labels, computed by walking the ring."""
    options = ring.options
    address = ""
    for label in path:
        option = next(o for o in options if o.label == label)
        address += str(option.cell)
        options = option.children or []
    assert walk(ring, address).label == path[-1]
    return address


def nine_cells() -> dict:
    """The conformance vectors, generated from the functions under test.

    Generated rather than written down so the file cannot drift from the
    Python; the browser's implementation is held to this file.
    """
    rings = {"control": _control_ring(), "device": _device_ring(), "node": _node_with_printer()}
    return {
        "version": "0.1.0",
        "notes": (
            "Nine cells numbered as a numeric keypad: 7 8 9 / 4 5 6 / 1 2 3. "
            "Cell 5 (back) holds nothing. placement[i] is the cell of the i-th "
            "option; compass[s] is the cell of compass wedge s, up first and "
            "clockwise, s = angleToIndex(theta, 8) with startDeg -90. nearest: "
            "from the cell (5 when nothing is highlighted), a candidate is any "
            "occupied cell other than the current one whose displacement has a "
            "positive component along the direction; the best has the smallest "
            "offset aside, then the smallest distance along, then the lowest "
            "number; with no candidate the highlight stays where it was (null "
            "when nothing was highlighted). An address is the digits pressed "
            "through nested rings; the rings below are the ones its addresses "
            "are computed on."
        ),
        "placement": list(PLACEMENT),
        "back": BACK,
        "compass": list(COMPASS),
        "cells": {str(cell): list(at) for cell, at in CELLS.items()},
        "directions": {name: list(step) for name, step in DIRECTIONS.items()},
        "nearest": [
            {
                "occupied": list(occupied),
                "from": from_cell,
                "direction": direction,
                "expect": nearest(occupied, from_cell, direction),
            }
            for occupied, from_cell, direction, _ in NEAREST_VECTORS
        ],
        "addresses": [
            {"ring": name, "path": path, "address": _by_labels(rings[name], path)}
            for name, path in ADDRESS_PATHS
        ],
        "every_address": {name: every_address(ring) for name, ring in rings.items()},
        "rings": {name: ring.model_dump(mode="json") for name, ring in rings.items()},
    }


def test_the_conformance_file_is_what_the_functions_say():
    """Regenerate and compare, so an edit to either side is caught.

    To bring the file up to date after a deliberate change:
    ``uv run python tests/test_menu.py --write-conformance``.
    """
    assert CONFORMANCE.exists(), f"{CONFORMANCE} is missing; run this file with --write-conformance"
    on_disk = json.loads(CONFORMANCE.read_text(encoding="utf-8"))
    assert on_disk == nine_cells(), (
        "tests/conformance/nine_cells.json no longer matches the functions in "
        "apothecary/menu.py; regenerate it with "
        "`uv run python tests/test_menu.py --write-conformance` if the change "
        "was meant, and tell whoever holds the browser side."
    )


def test_the_conformance_file_holds_enough_vectors():
    vectors = nine_cells()
    assert len(vectors["nearest"]) >= 20
    assert {v["expect"] for v in vectors["nearest"]} <= set(CELLS) - {BACK}
    assert all(BACK not in [int(d) for d in a["address"]] for a in vectors["addresses"])


if __name__ == "__main__":
    if "--write-conformance" in sys.argv:
        CONFORMANCE.parent.mkdir(parents=True, exist_ok=True)
        CONFORMANCE.write_text(json.dumps(nine_cells(), indent=2) + "\n", encoding="utf-8")
        print(f"wrote {CONFORMANCE}")
    else:
        print(json.dumps(nine_cells(), indent=2))


# --- navigating and choosing pieces from the ring ------------------------------------


def _garage():
    from apothecary.example_hierarchy import create_example_site

    return create_example_site()


def test_the_canvas_ring_lists_the_pieces_at_this_level_and_the_way_out():
    """Every cell is there wherever the ring opens, at one address: Step out 1 and the
    level's Systems 7 too, Step out at a site's own level going to the universe. Pieces cuts
    the garage's pieces by System, its loose parts under Parts by kind, nothing lost;
    stepped in, Pieces of the focus; at a leaf, the leaf itself, the one piece drawn."""
    from apothecary.menu import carried_by

    asked = {"site_names": ["apothecary", "garage"]}
    top = resolve(Context(pointing=Pointing.CANVAS), _garage(), **asked)
    nested = resolve(Context(pointing=Pointing.CANVAS, targets=["printer_1"]), _garage(), **asked)
    for ring in (top, nested):
        assert [(o.label, o.cell) for o in ring.options] == [
            ("Pieces", 8),
            ("Site", 6),
            ("View", 2),
            ("Panels", 4),
            ("Pictures", 9),
            ("Rebuild", 3),
            ("Step out", 1),
            ("Systems", 7),
        ]
        out = ring.options[6]
        assert out.action == "zoom-out" and out.enabled
    pieces = top.options[0]
    assert [c.label for c in pieces.children] == [
        "Building",
        "Furniture",
        "Machines",
        "Mechanical",
        "Electrical",
        "Plumbing",
        "Parts",
    ]
    assert [c.label for c in pieces.children[-1].children] == [
        "Electronics",
        "Test pieces",
        "Things",
    ]

    def leaves(option):
        return [option] if option.action else [x for c in option.children for x in leaves(c)]

    names = sorted(c.name for c in _garage().children)
    assert sorted(x.action for x in leaves(pieces)) == [f"select:{n}" for n in names]
    assert all(len(x.label) <= LONGEST_LABEL for x in leaves(pieces))
    assert carried_by("select:printer_1").name == "VIEWER"

    zoomed = resolve(Context(pointing=Pointing.CANVAS, targets=["printer_1"]), _garage())
    assert zoomed.options[0].label == "Pieces"
    inside = zoomed.options[0].children
    assert [o.action for o in inside] == [
        "select:printer_1.frame_system",
        "select:printer_1.gantry_system",
    ]
    assert zoomed.title == shorten("printer_1")

    leaf = resolve(
        Context(pointing=Pointing.CANVAS, targets=["printer_1.frame_system.mainboard"]), _garage()
    )
    assert leaf.options[0].label == "Pieces" and leaf.options[0].cell == 8
    assert [c.action for c in leaf.options[0].children] == [
        "select:printer_1.frame_system.mainboard"
    ]


def test_the_canvas_ring_keeps_every_address_where_there_is_nothing_to_list():
    """An empty site, a target no longer in the site, no site at all, no site registered:
    each cell keeps the address it has on the garage, Pieces and Site greyed, saying why,
    where they have nothing to list."""
    from apothecary.hierarchy import Assembly

    def seats(ring):
        return [(o.label, o.cell) for o in ring.options]

    canvas = Context(pointing=Pointing.CANVAS)
    asked = {"site_names": ["garage"]}
    populated = seats(resolve(canvas, _garage(), **asked))
    empty = Assembly(name="empty", role="site", children=[])
    stale = Context(pointing=Pointing.CANVAS, targets=["printer_9"])
    rings = {
        "an empty site": resolve(canvas, empty, **asked),
        "a stale target": resolve(stale, _garage(), **asked),
        "no site": resolve(canvas, None, **asked),
        "no site registered": resolve(canvas, _garage(), site_names=[]),
    }
    for case, ring in rings.items():
        assert seats(ring) == populated, case
    for case in ("an empty site", "a stale target", "no site"):
        pieces = rings[case].options[0]
        assert not pieces.enabled and pieces.why and pieces.children is None, case
    assert "printer_9" in rings["a stale target"].options[0].why
    site = rings["no site registered"].options[1]
    assert not site.enabled and site.why


def test_a_system_and_a_kind_named_alike_are_never_two_cells_of_one_ring():
    """Machines is a System and a Kind. A level of more than fit, a machine in the Machines
    System and a part standing loose whose kind is Machines, is cut into cells told apart:
    the loose parts' kinds under Parts, each cell's id saying its facet, every piece
    reached, on the canvas ring's Pieces and the node ring's Inside alike."""
    from apothecary.hierarchy import Assembly

    def level(name: str) -> Assembly:
        return Assembly(
            name=name,
            role="structure",
            children=[
                Assembly(name="printer", role="structure", category="machine"),
                Assembly(name="spare_printer", role="structure", part_ref="a_machine"),
                *(Assembly(name=f"wall_{i}", role="structure", category="wall") for i in range(7)),
            ],
        )

    site = level("bench").model_copy(update={"role": "site"})
    holder = Assembly(name="hall", role="site", children=[level("shelf")])
    asked = {
        "site_names": ["bench"],
        "part_category": lambda name: "machine" if name == "a_machine" else None,
    }

    def ids(option):
        return [option.id, *(i for c in option.children or () for i in ids(c))]

    def leaves(option):
        return [option] if option.action else [x for c in option.children for x in leaves(c)]

    canvas = resolve(Context(pointing=Pointing.CANVAS), site, **asked).options[0]
    inside = next(
        o
        for o in resolve(
            Context(pointing=Pointing.NODE, targets=["shelf"]), holder, **asked
        ).options
        if o.label == "Inside"
    )
    names = ["printer", "spare_printer", *(f"wall_{i}" for i in range(7))]
    for cut, under in ((canvas, ""), (inside, "shelf.")):
        assert [c.label for c in cut.children] == ["Building", "Machines", "Parts"]
        assert [c.label for c in cut.children[-1].children] == ["Machines"]
        assert cut.children[1].id == f"{cut.id}:system:machines"
        assert cut.children[-1].children[0].id == f"{cut.id}:parts:kind:machines"
        assert len(set(ids(cut))) == len(ids(cut))
        assert sorted(x.action for x in leaves(cut)) == [f"select:{under}{n}" for n in names]


def test_the_node_ring_lists_the_pieces_inside_and_selects_the_parent():
    """Inside selects one of the pieces this one holds; Parent, last, the piece it is
    inside. Neither steps in or out: Step in and Step out do."""
    top = resolve(Context(pointing=Pointing.NODE, targets=["printer_1"]), _garage())
    labels = [o.label for o in top.options]
    assert "Inside" in labels and "Parent" not in labels  # a top-level piece has no parent
    into = next(o for o in top.options if o.label == "Inside")
    assert [c.action for c in into.children] == [
        "select:printer_1.frame_system",
        "select:printer_1.gantry_system",
    ]

    board = resolve(
        Context(pointing=Pointing.NODE, targets=["printer_1.frame_system.mainboard"]), _garage()
    )
    labels = [o.label for o in board.options]
    assert "Inside" not in labels  # a leaf holds nothing
    assert labels[-1] == "Parent"
    up = board.options[-1]
    assert up.action == "select:printer_1.frame_system"

    # Every piece is reachable by an address from the root ring, and walks back to itself.
    root = resolve(Context(pointing=Pointing.CANVAS), _garage())
    for address, action in every_address(root).items():
        if action.startswith("select:"):
            assert walk(root, address).action == action


def test_more_than_sixty_four_pieces_is_a_refusal_not_a_bigger_menu():
    from apothecary.hierarchy import Assembly

    crowd = Assembly(
        name="crowd",
        role="site",
        children=[Assembly(name=f"piece_{i:03d}", role="structure") for i in range(65)],
    )
    with pytest.raises(RingTooFull, match="65 to choose between"):
        resolve(Context(pointing=Pointing.CANVAS), crowd)
    fits = Assembly(
        name="fits",
        role="site",
        children=[Assembly(name=f"piece_{i:03d}", role="structure") for i in range(64)],
    )
    pieces = resolve(Context(pointing=Pointing.CANVAS), fits).options[0]
    assert len(pieces.children) == 8 and all(len(g.children) == 8 for g in pieces.children)


def test_the_level_ring_seats_the_corners_as_they_lie_on_the_bed():
    """Front left at 1, front right at 3, back left at 7, back right at 9: the keypad is the bed."""
    ring = _control_ring()
    level = walk(ring, address_of(ring, "control:level"))
    cells = {c.action: c.cell for c in level.children}
    assert cells["control:corner:FL"] == 1 and cells["control:corner:FR"] == 3
    assert cells["control:corner:BL"] == 7 and cells["control:corner:BR"] == 9
    assert cells["level:probe"] == 8 and cells["level:read"] == 6
    assert address_of(ring, "level:probe") == "48"


def test_the_canvas_ring_opens_and_closes_the_panels_the_page_registers():
    """Panels on the canvas ring: one cell per panel the world's page registers,
    cardinals first, and the two lists -- the resolver's and the template's
    data-panel marks -- are the same, so a panel cannot appear on one side only."""
    import re

    from apothecary.menu import PANELS, carried_by

    root = resolve(
        Context(pointing=Pointing.CANVAS),
        _garage(),
        site_names=["apothecary", "garage"],
    )
    panels = next(o for o in root.options if o.label == "Panels")
    assert panels.cell == 4 and panels.children is not None  # after Pieces, Site, View
    # Pictures: the floor's verbs and every picture's, after Pieces, Site, View and Panels.
    pictures = next(o for o in root.options if o.label == "Pictures")
    assert pictures.cell == 9 and [(c.label, c.action, c.cell) for c in pictures.children] == [
        ("Add", "picture:add:@floor", 8),
        ("Floor", None, 6),  # the floor's Fit, Camera and Picture
        ("Purge", "picture:purge", 2),
        ("Gather", "camera:gather", 4),
    ]
    assert [c.destructive for c in pictures.children] == [False, False, True, False]
    assert carried_by("picture:add:@floor").name == "VIEWER"
    assert carried_by("picture:purge").name == "VIEWER"
    # One cell per group of windows, each a ring of its windows and their verbs, then
    # the layout's own Windows: Site, Part, Pictures and Machine; Windows; Tools,
    # Family and, last, the Airgap.
    assert [(c.label, c.action, c.cell, c.group) for c in panels.children] == [
        ("Site", None, 8, "Site"),
        ("Part", None, 6, "Part"),
        ("Pictures", None, 2, "Pictures"),
        ("Machine", None, 4, "Machine"),
        ("Windows", None, 9, None),
        ("Tools", None, 3, "Tools"),
        ("Family", None, 1, "Family"),
        ("Airgap", None, 7, "Airgap"),
    ]
    part = next(c for c in panels.children if c.label == "Part")
    assert [(c.label, c.action, c.cell) for c in part.children] == [
        ("Selected", "panel:toggle:selected", 8),
        ("Motion", "panel:toggle:motion", 6),
        ("Badge", "panel:toggle:badge", 2),
        ("Characters", None, 4),
        ("Set", "panel:toggle:set", 9),
    ]
    assert address_of(root, "panel:selected") == "468"
    assert address_of(root, "panel:badge") == "462"
    assert address_of(root, "panel:characters") == "464"
    characters = next(c for c in part.children if c.label == "Characters")
    assert [(c.label, c.action) for c in characters.children] == [
        ("Open", "panel:toggle:characters"),
        ("‹ Page", "part:characters:before"),
        ("Page ›", "part:characters:after"),
        ("★ Mark", "part:characters:mark"),
    ]
    tools = next(c for c in panels.children if c.label == "Tools")
    assert [(c.label, c.action, c.cell) for c in tools.children] == [
        ("Bench", None, 8),
        ("Settings", "panel:toggle:settings", 6),
        ("Deck", None, 2),
        ("Docs", "panel:docs", 4),
        ("Instructions", "panel:toggle:instructions", 9),
    ]
    assert address_of(root, "panel:docs") == "434"
    assert address_of(root, "panel:instructions") == "439"
    family = next(c for c in panels.children if c.label == "Family")
    assert [(c.label, c.action, c.cell) for c in family.children] == [
        ("Procedure", None, 8),
        ("Members", "panel:toggle:family-members", 6),
        ("Deliveries", "panel:toggle:family-deliveries", 2),
        ("joe", None, 4),
        ("alfred", None, 9),
    ]
    # A member's window, then its verbs, handed to the window (widgets/member.js).
    joe = family.children[3]
    assert [(c.label, c.action) for c in joe.children] == [
        ("joe", "panel:toggle:family-joe"),
        ("Token", "member:token:joe"),
        ("Start", "member:start:joe"),
        ("Stop", "member:stop:joe"),
        ("Shut down", "member:process-stop:joe"),
        ("Start up", "member:process-start:joe"),
        ("Test", "member:test:joe"),
    ]
    alfred = family.children[4]
    assert [c.action for c in alfred.children][-2:] == [
        "member:earlier:alfred",
        "member:later:alfred",
    ]
    assert "member:test:alfred" not in [c.action for c in alfred.children]
    assert carried_by("member:token:joe").name == "VIEWER"
    procedure = family.children[0]
    assert [(c.label, c.action) for c in procedure.children] == [
        ("Procedure", "panel:toggle:procedure"),
        ("GO", "procedure:go"),
        ("Start over", "procedure:again"),
    ]
    assert address_of(root, "procedure:go") == "4186"
    assert carried_by("procedure:go").name == "VIEWER"
    airgap = next(c for c in panels.children if c.label == "Airgap")
    assert [(c.label, c.action, c.cell) for c in airgap.children] == [
        ("Airgap", "panel:toggle:airgap", 8),
        ("Play", "airgap:play", 6),
        ("Sweep", "airgap:sweep", 2),
        ("To editor", "airgap:to-editor", 4),
        ("From editor", "airgap:from-editor", 9),
        ("Copy SCAD", "airgap:copy-scad", 3),
        ("Copy metrics", "airgap:copy-metrics", 1),
        ("Reset", "airgap:reset", 7),
    ]
    assert address_of(root, "panel:airgap") == "478"
    assert address_of(root, "airgap:to-editor") == "474"
    assert not any(c.destructive for c in airgap.children)
    for verb in ("play", "sweep", "to-editor", "from-editor", "copy-scad", "copy-metrics", "reset"):
        assert carried_by(f"airgap:{verb}").name == "VIEWER"
    assert carried_by("panel:toggle:airgap").name == "VIEWER"
    assert carried_by("panel:docs").name == "VIEWER"
    machine = next(c for c in panels.children if c.label == "Machine")
    assert [(c.label, c.action, c.cell) for c in machine.children] == [
        ("Machine", "panel:toggle:machine", 8),
        ("Control pad", "panel:pad", 6),
        # The heater loops of the printer whose Machine is open.
        ("Loops", None, 2),
        # Its bed's readings and the shims that level it.
        ("Bed", None, 4),
        # Its name, typed in Selected.
        ("Rename", "machine:rename", 9),
        # Its tool: the bit or nozzle, its sections, its view and its verbs.
        ("Tool", None, 3),
        # The machine in front switched between what is changed on it by hand.
        ("Switch", None, 1),
    ]
    tool = next(c for c in machine.children if c.id == "panels:tool")
    assert [(c.label, c.action, c.cell) for c in tool.children] == [
        ("Tool", "panel:toggle:tool", 8),
        ("What follows", "panel:toggle:tool-follows", 6),
        ("Rack", None, 2),
        ("Record", "panel:toggle:tool-record", 4),
        # Its view, here since Panels › Windows has no ninth cell.
        ("Tool view", "panel:view:tool", 9),
        ("Stage", "tool:stage", 3),
        ("Revert", "tool:revert", 1),
    ]
    assert [(c.label, c.action) for c in tool.children[2].children] == [
        ("Rack", "panel:toggle:tool-rack"),
        ("To rack", "tool:rack"),
        ("Use", "tool:use"),
        ("Photo", "tool:photo"),
        ("Remove", "tool:remove"),
    ]
    assert address_of(root, "tool:stage") == "4433"
    for verb in ("stage", "revert", "rack", "use", "photo", "remove"):
        assert carried_by(f"tool:{verb}").name == "VIEWER"
    assert address_of(root, "panel:pad") == "446"
    assert carried_by("panel:pad").name == "VIEWER"
    assert address_of(root, "machine:rename") == "449"
    assert carried_by("machine:rename").name == "VIEWER"
    # The Deck, a tool: its window, then the Stream Deck +'s knobs and the strip's screen.
    deck = next(c for c in tools.children if c.label == "Deck")
    assert [(c.label, c.action, c.cell) for c in deck.children] == [
        ("Deck", "panel:toggle:deck", 8),
        ("On / off", "deck:knobs", 6),
        ("Machine", None, 2),
        ("Step", None, 4),
        ("Here", "deck:here", 9),
        # The deck's screen, as a tap on its name along the strip changes it.
        ("Screen", None, 3),
    ]
    assert address_of(root, "deck:knobs") == "4326"
    assert address_of(root, "panel:deck") == "4328"
    assert address_of(root, "deck:machine:cnc_router") == "43226"
    assert address_of(root, "deck:step:10") == "43242"
    screen = next(c for c in deck.children if c.label == "Screen")
    assert [(c.label, c.action, c.cell) for c in screen.children] == [
        ("Jog", "deck:screen:knobs", 8),
        ("Progress", "deck:screen:progress", 6),
        ("Status", "deck:screen:status", 2),
        ("Back", "deck:screen:previous", 4),
        ("Next", "deck:screen:next", 9),
        # The three screens that came after them, in the cells left.
        ("Bench", "deck:screen:bench", 3),
        ("Home", "deck:screen:home", 1),
        ("Bed", "deck:screen:bed", 7),
    ]
    assert address_of(root, "deck:screen:status") == "43232"
    for action in ("deck:knobs", "deck:machine:printer_1", "deck:step:0.1", "deck:here"):
        assert carried_by(action).name == "VIEWER"
    assert carried_by("deck:screen:next").name == "VIEWER"
    # Loops: the window, then a loop's acts on the open Machine's printer, then the
    # choices the window makes. Nothing saves to the board's memory.
    loops = next(c for c in machine.children if c.label == "Loops")
    assert [(c.label, c.action, c.cell) for c in loops.children] == [
        ("Loops", "panel:toggle:loops", 8),
        ("Read", "loops:read", 6),
        ("Start", "loops:start", 2),
        ("Cancel", "loops:cancel", 4),
        ("Set gains", "loops:set", 9),
        ("Loop", None, 3),
        ("Experiment", None, 1),
        ("Rule", None, 7),
    ]
    assert address_of(root, "panel:loops") == "4428"
    # Bed: the four windows of the printer's bed, then Fixes' Keep and Make these, then
    # Runs' Probe hot, then Fixes' Here, each seated after the last so none moves.
    bed = next(c for c in machine.children if c.label == "Bed")
    assert [(c.label, c.action) for c in bed.children] == [
        ("Runs", "panel:toggle:bed-runs"),
        ("Differences", "panel:toggle:bed-differences"),
        ("Fixes", "panel:toggle:bed-fixes"),
        ("History", "panel:toggle:bed-history"),
        ("Keep mount", "bed:keep"),
        ("Make these", "bed:make"),
        ("Probe hot", "bed:probe-hot"),
        ("Here", "bed:where"),
    ]
    assert [c.cell for c in bed.children[:6]] == [8, 6, 2, 4, 9, 3]
    assert address_of(root, "panel:bed-runs") == "4448"
    assert address_of(root, "bed:make") == "4443"
    assert carried_by("bed:keep").name == carried_by("bed:make").name == "VIEWER"
    assert carried_by("bed:probe-hot").name == "VIEWER"
    assert address_of(root, "bed:probe-hot") == "4441"
    assert carried_by("bed:where").name == "VIEWER"
    assert address_of(root, "bed:where") == "4447"
    assert address_of(root, "loops:start") == "4422"
    assert address_of(root, "loops:loop:bed") == "44236"
    assert address_of(root, "loops:kind:perturbation") == "44212"
    assert address_of(root, "loops:rule:simc:pi") == "442798"
    by_label = {c.label: c for c in loops.children}
    assert [(c.label, c.action) for c in by_label["Loop"].children] == [
        ("Hotend 0", "loops:loop:hotend"),
        ("Bed", "loops:loop:bed"),
    ]
    assert [c.action for c in by_label["Experiment"].children] == [
        "loops:kind:step",
        "loops:kind:autotune",
        "loops:kind:perturbation",
    ]
    from apothecary.control_loops import RULES

    rules = by_label["Rule"].children
    assert [c.id for c in rules] == [f"loops:rule:{name}" for name in RULES]
    assert [[k.action for k in c.children] for c in rules] == [
        [f"loops:rule:{r.name}:{kind}" for kind in r.kinds] for r in RULES.values()
    ]
    every = set(every_action([SimpleNamespace(options=loops.children)]))
    assert not any("save" in a or "memory" in a for a in every), every
    for action in every:
        assert carried_by(action).name == "VIEWER", action
    site = next(c for c in panels.children if c.label == "Site")
    assert [(c.label, c.action, c.cell) for c in site.children] == [
        ("Site", "panel:toggle:site", 8),
        ("Problems", "panel:toggle:problems", 6),
        ("Pinned", "panel:toggle:pinned", 2),
        ("Jobs", "panel:toggle:jobs", 4),
        ("SCAD", "panel:toggle:scad", 9),
        ("Workspace", "panel:toggle:working", 3),
        # A rig's Lighting, in the Procedure's old seat so Layers keeps its address; greyed
        # on a site without a rig.
        ("Lighting", "panel:toggle:lighting", 1),
        ("Layers", "panel:toggle:layers", 7),
    ]
    lighting = site.children[6]
    assert (lighting.enabled, lighting.why) == (False, "this site has no lighting rig")
    rigged = resolve(Context(pointing=Pointing.CANVAS), _garage(), rig=True)
    assert walk(rigged, address_of(rigged, "panel:lighting")).enabled
    assert address_of(root, "panel:site") == "488"  # by the option's id
    assert address_of(root, "panel:problems") == "486"
    pictures = next(c for c in panels.children if c.label == "Pictures")
    assert [(c.label, c.action, c.cell) for c in pictures.children] == [
        ("Pictures", "panel:toggle:pictures", 8),
        # Models before Gather, so Models keeps its address when Gather goes
        # (governance/qm/project/plans/ui-coordination-2026-10-31.md): the window, then its verbs,
        # which the page carries to it -- Ask, and a person's word on a colour or a
        # material, each a word of the family's lists.
        ("Models", None, 6),
        ("Gather", "panel:toggle:gather", 2),
        # Marks, last, so Models and Gather keep their addresses: the window, then a
        # person's word on the mark chosen in it.
        ("Marks", None, 4),
    ]
    assert address_of(root, "panel:pictures") == "428"
    marks = next(c for c in pictures.children if c.label == "Marks")
    assert [(c.label, c.action) for c in marks.children] == [
        ("Marks", "panel:toggle:marks"),
        ("Diagram", "marks:say:diagram"),
        ("Writing", "marks:say:writing"),
        ("Unsure", "marks:say:unsure"),
        ("Nothing", "marks:say:nothing"),
        # A whiteboard's history: its slider stepped, and the moment placed.
        ("Earlier", "marks:earlier"),
        ("Later", "marks:later"),
        ("Place", "marks:place"),
    ]
    assert carried_by("marks:say:writing").name == "VIEWER"
    assert address_of(root, "panel:marks") == "4248"
    models = next(c for c in pictures.children if c.label == "Models")
    assert [(c.label, c.action) for c in models.children] == [
        ("Models", "panel:toggle:models"),
        ("Ask", "models:ask"),
        ("Colour", None),
        ("Material", None),
    ]
    assert carried_by("models:ask").name == "VIEWER"
    assert carried_by("models:say:colour:red").name == "VIEWER"
    colour = next(c for c in models.children if c.label == "Colour")
    # The common colours a cell each, the rest under More: no word under another's name.
    assert [c.label for c in colour.children] == [
        "black",
        "white",
        "grey",
        "red",
        "yellow",
        "green",
        "blue",
        "More",
    ]
    assert [c.label for c in colour.children[-1].children] == ["orange", "purple", "pink", "brown"]
    material = next(c for c in models.children if c.label == "Material")
    assert [c.action for c in material.children][:2] == [
        "models:say:material:plastic",
        "models:say:material:metal",
    ]
    assert address_of(root, "panel:machine") == "448"
    assert address_of(root, "panel:windows") == "49"
    windows = next(c for c in panels.children if c.label == "Windows")
    assert [(c.label, c.action, c.cell) for c in windows.children] == [
        ("World alone", "panel:world:toggle", 8),
        ("Reset layout", "panel:layout:reset", 6),
        ("Part view", "panel:view:part", 2),
        ("Machine view", "panel:view:machine", 4),
        ("Airgap view", "panel:view:airgap", 9),
        ("Family view", "panel:view:family", 3),
        # The Tour, after the views: its box over the page, then its buttons. A
        # journey's view has no cell: the tour lays it out. Then the Tour docked as a
        # window under the world, or floating again.
        ("Tour", None, 1),
        ("Dock tour", "tour:dock", 7),
    ]
    assert address_of(root, "panel:view:airgap") == "499"
    assert address_of(root, "panel:view:family") == "493"
    assert "panel:view:make" not in [c.action for c in windows.children]
    tour = next(c for c in windows.children if c.label == "Tour")
    assert [(c.label, c.action, c.cell) for c in tour.children] == [
        ("Tour", "tour:toggle", 8),
        ("Back", "tour:back", 6),
        ("Works", "tour:works", 2),
        ("Off", "tour:off", 4),
        ("Next", "tour:next", 9),
        ("Its page", "tour:page", 3),
        ("Take me here", "tour:put", 1),
        ("Who", "tour:by", 7),
    ]
    assert address_of(root, "tour:toggle") == "4918"
    assert address_of(root, "tour:works") == "4912"
    assert carried_by("tour:off").name == "VIEWER"
    assert carried_by("tour:dock").name == "VIEWER"
    assert carried_by("panel:view:airgap").name == "VIEWER"
    assert carried_by("panel:world:toggle").name == "VIEWER"
    assert carried_by("panel:layout:reset").name == "VIEWER"
    bench = tools.children[0]
    assert [(c.label, c.action, c.cell) for c in bench.children] == [
        ("Bench", "panel:toggle:bench", 8),
        ("Install", None, 6),
        ("Compile", "bench:compile", 2),
        ("Upload", "bench:upload", 4),
        ("Raw flash", "bench:esptool", 9),
        ("Cancel", "bench:cancel", 3),
        ("Cores", None, 1),
        ("Libraries", "bench:libraries", 7),
    ]
    assert address_of(root, "panel:bench") == "4388"
    assert address_of(root, "bench:compile") == "4382"
    # Install is a ring of the toolchain modules, from their registry: each module's
    # install, arduino-cli's among them, has an address of its own.
    install = bench.children[1]
    assert [(c.label, c.action, c.cell) for c in install.children] == [
        ("Arduino", "bench:install:arduino", 8),
        ("Rust ESP32", "bench:install:rust-esp32", 6),
        ("Stream Deck", "bench:install:stream-deck", 2),
        # The slicer's modules after the toolchain's, from their own registry.
        ("OrcaSlicer", "bench:install:slicer:orcaslicer", 4),
    ]
    assert address_of(root, "bench:install:arduino") == "43868"
    assert address_of(root, "bench:install:rust-esp32") == "43866"
    assert address_of(root, "bench:install:stream-deck") == "43862"
    assert address_of(root, "bench:install:slicer:orcaslicer") == "43864"
    # A core by its architecture, one leaf per suggested core.
    cores = bench.children[6]
    assert [c.label for c in cores.children] == ["AVR", "ESP32", "ESP8266", "RP2040", "SAMD"]
    assert address_of(root, "bench:core:arduino:avr") == "43818"
    assert {o.id for o in bench.children if o.destructive} == {"bench:upload", "bench:esptool"}
    for pid in ("site", "pictures", "machine", "bench"):
        assert carried_by(f"panel:toggle:{pid}").name == "VIEWER"
    for verb in (
        "install:arduino",
        "install:rust-esp32",
        "compile",
        "upload",
        "esptool",
        "cancel",
        "libraries",
        "core:esp32:esp32",
    ):
        assert carried_by(f"bench:{verb}").name == "VIEWER"
    # No ring offers a panel the page does not have: the Comms log is in the Machine.
    for gone in ("contents", "validation", "kept", "camera", "log"):
        assert f"panel:toggle:{gone}" not in set(every_action([root])), gone
    # The page's sections are marked in its markup; Pictures is registered at
    # start and a board's Machine when one is opened. Both lists are the
    # resolver's, in order.
    page = VIEWER.read_text(encoding="utf-8")
    marked = re.findall(r'class="panel-section"[^>]*data-panel="([\w-]+)"', page)
    registered = re.findall(r"panels\.register\('([\w-]+)'", page)
    # A focused system whose main window the page hands to the systems module
    # (static/systems.js, a hook with `main`) is registered there, from its entry.
    by_systems = re.findall(r"^ {20}([\w-]+): \{\n {24}main:", page, re.M)
    assert by_systems == ["airgap", "tool"]
    registered += [by_id(sid).main for sid in by_systems]
    # An armed printer's control pad is Panels › Machine › Control pad's, not a toggle;
    # the Tour docked is Panels › Windows › Tour's and Dock tour's.
    made = ("control", "tour")
    assert all(pid in registered for pid in made)
    registered = [pid for pid in registered if pid not in made]
    assert marked == [pid for pid, _ in PANELS[: len(marked)]]
    assert sorted(registered) == sorted(pid for pid, _ in PANELS[len(marked) :])
    for gone in ("contents", "validation", "kept", "camera", "log"):
        assert f'data-panel="{gone}"' not in page and f"register('{gone}'" not in page


def test_view_is_a_top_level_cell_of_the_canvas_ring_with_fit_inside_it():
    """The header's ⚙ View menu is ring-backed by View, a cell of the canvas ring's
    own: View › Fit first, then Snap to grid, Detail (Full, Black box, Dot), Outlines,
    Select walls, Depth (1 to 4 levels, then one less and one more), and Layers (a ring:
    the window first) last, at 1. Settings is a window, Panels › Tools › Settings, and
    View has no cell of it. At the root and inside a piece alike the canvas ring holds
    eight or fewer, View is at 2, seated before every cell that comes and goes, and
    Panels holds no View. The page carries them all."""
    from apothecary.menu import carried_by

    for targets, view_cell in (([], "2"), (["printer_1"], "2")):
        root = resolve(
            Context(pointing=Pointing.CANVAS, targets=targets),
            _garage(),
            site_names=["apothecary", "garage"],
        )
        assert len(root.options) <= 8
        assert "fit" not in [o.id for o in root.options]
        view = next(o for o in root.options if o.label == "View")
        assert str(view.cell) == view_cell and view.action is None
        assert [(c.label, c.action, c.cell) for c in view.children] == [
            ("Fit", "fit", 8),
            ("Snap to grid", "view:snap", 6),
            ("Detail", None, 2),
            ("Outlines", "view:outlines", 4),
            ("Select walls", "view:walls", 9),
            ("Depth", None, 3),
            ("Layers", None, 1),
        ]
        assert [(c.label, c.action) for c in view.children[2].children] == [
            ("Full", "view:detail:full"),
            ("Black box", "view:detail:box"),
            ("Dot", "view:detail:dot"),
        ]
        assert address_of(root, "fit") == f"{view_cell}8"
        assert address_of(root, "view:snap") == f"{view_cell}6"
        assert address_of(root, "view:detail:box") == f"{view_cell}26"
        assert address_of(root, "view:walls") == f"{view_cell}9"
        assert "view:settings" not in [c.action for c in view.children]
        assert address_of(root, "panel:settings") == "436"
        assert address_of(root, "view:layers") == f"{view_cell}1"
        assert address_of(root, "view:layers:window") == f"{view_cell}18"
        assert address_of(root, "view:depth:2") == f"{view_cell}36"
        assert [(c.label, c.action) for c in view.children[5].children] == [
            ("1 level", "view:depth:1"),
            ("2 levels", "view:depth:2"),
            ("3 levels", "view:depth:3"),
            ("4 levels", "view:depth:4"),
            ("One less", "view:depth:less"),
            ("One more", "view:depth:more"),
        ]
        panels = next(o for o in root.options if o.label == "Panels")
        assert "View" not in [c.label for c in panels.children]
    for action in (
        "fit",
        "view:snap",
        "view:detail:dot",
        "view:outlines",
        "view:walls",
        "view:layers",
        "view:depth:3",
        "view:depth:more",
    ):
        assert carried_by(action).name == "VIEWER"


def _layer_ring_of(ring, layer):
    """The ring of one layer's acts, wherever it is under View › Layers."""
    found = []

    def walk(options):
        for option in options or []:
            if option.id == f"layer:{layer}":
                found.append(option)
            walk(option.children)

    walk(ring.options)
    assert len(found) == 1, (layer, len(found))
    return found[0]


def test_view_layers_holds_the_window_the_worlds_layers_reset_and_the_sites_own():
    """View › Layers: Window 8, World 6, Reset 2 always; then the layers of what lies
    beneath the level in view, as the Layers window lists them -- the garage's Systems
    at 4 and its loose parts' Kinds at 9, and in the universe its shells at 4 and its
    Kinds at 9 -- each a ring of its own acts, every cell wearing its layer's colour.
    Sets, the sets of layers kept for the site, comes after them all, so none moves."""
    from apothecary import sites
    from apothecary.layer_colours import colour_of
    from apothecary.menu import carried_by

    garage = resolve(Context(pointing=Pointing.CANVAS), _garage())
    layers = _group(garage, "View", "Layers")
    assert [(c.label, c.cell) for c in layers.children] == [
        ("Window", 8),
        ("World", 6),
        ("Reset", 2),
        ("Systems", 4),
        ("Kinds", 9),
        ("Sets", 3),
    ]
    assert layers.children[0].action == "view:layers"
    assert layers.children[2].action == "layer:reset"
    # The bed mesh last, so the cells before it keep theirs.
    assert [(c.label, c.cell) for c in layers.children[1].children] == [
        ("Grid", 8),
        ("Buttons", 6),
        ("Measure", 2),
        ("Bed mesh", 4),
        ("Pictures", 9),
    ]
    # What a camera's pictures draw, a set of their own: each a ring of its acts.
    pictures = layers.children[1].children[4]
    assert [(c.label, c.id, c.cell) for c in pictures.children] == [
        ("Laid", "layer:pictures", 8),
        ("Shapes", "layer:picture-shapes", 6),
        ("Cones", "layer:picture-cones", 2),
        ("Video", "layer:video", 4),
    ]
    for ring in pictures.children:
        layer = ring.id[len("layer:") :]
        assert [(c.label, c.action) for c in ring.children] == [
            ("Shown", f"layer:shown:{layer}"),
            ("Only this", f"layer:only:{layer}"),
            ("All", f"layer:all:{layer}"),
            ("Opacity", None),
            ("Colour", f"layer:colour:{layer}"),
            ("Own", f"layer:own:{layer}"),
        ]
    assert [c.id for c in layers.children[3].children] == [
        "layer:system:building",
        "layer:system:furniture",
        "layer:system:machines",
        "layer:system:mechanical",
        "layer:system:electrical",
        "layer:system:plumbing",
    ]
    assert [c.label for c in layers.children[4].children] == [
        "Electronics",
        "Test pieces",
        "Things",
    ]

    # Stepped into the printer: the one System beneath it, and no Kinds.
    inside = resolve(Context(pointing=Pointing.CANVAS, targets=["printer_1"]), _garage())
    layers = _group(inside, "View", "Layers")
    assert [c.label for c in layers.children] == ["Window", "World", "Reset", "Systems", "Sets"]
    assert [c.label for c in layers.children[3].children] == ["Machines"]

    universe = resolve(
        Context(pointing=Pointing.CANVAS),
        sites.store.get("apothecary"),
        site_names=sorted(sites.store.names()),
    )
    layers = _group(universe, "View", "Layers")
    assert [(c.label, c.cell) for c in layers.children] == [
        ("Window", 8),
        ("World", 6),
        ("Reset", 2),
        ("Shells", 4),
        ("Kinds", 9),
        ("Sets", 3),
    ]
    assert [c.label for c in layers.children[3].children] == ["Shell 0", "Shell 1", "Shell 2"]
    assert address_of(universe, "layer:shown:shell:1") == "21468"
    # Every category under its kind, nothing lost.
    kinds = layers.children[4].children
    assert [k.id for k in kinds] == [
        "layer:kind:electronics",
        "layer:kind:cameras",
        "layer:kind:machines",
        "layer:kind:motors",
        "layer:kind:test-pieces",
        "layer:kind:shop",
        "layer:kind:housings",
        "layer:kind:things",
    ]
    machines = _layer_ring_of(universe, "kind:machines")
    assert [c.id for c in machines.children] == [
        "layer:shown:kind:machines",
        "layer:selectable:kind:machines",
        "layer:category:machine",
    ]
    for layer in ("shell:2", "category:machine", "kind:machines", "grid", "measure", "bed-mesh"):
        ring = _layer_ring_of(universe, layer)
        assert ring.colour == colour_of(layer)
        for cell in ring.children:
            if cell.action:
                assert cell.colour == colour_of(layer)
                assert carried_by(cell.action).name == "VIEWER"


def test_a_layers_ring_holds_the_acts_its_set_has():
    """A shell's, a System's and a category's: Shown, Selectable, Only this, All. The
    grid's and the buttons': Shown, Only this, All, a click never picking what they draw.
    The measurement's, a mode: Shown alone. A Kind's: Shown and Selectable over all its
    categories, then each category's ring."""
    from apothecary import sites

    universe = resolve(Context(pointing=Pointing.CANVAS), sites.store.get("apothecary"))
    acts = {
        layer: [(c.label, c.action, c.cell) for c in _layer_ring_of(universe, layer).children]
        for layer in (
            "shell:0",
            "category:electrical",
            "grid",
            "machine-buttons",
            "measure",
            "bed-mesh",
        )
    }
    # Opacity, Colour and Own come after the cells a layer's ring always had, so none of
    # those moves.
    assert acts["shell:0"] == [
        ("Shown", "layer:shown:shell:0", 8),
        ("Selectable", "layer:selectable:shell:0", 6),
        ("Only this", "layer:only:shell:0", 2),
        ("All", "layer:all:shell:0", 4),
        ("Opacity", None, 9),
        ("Colour", "layer:colour:shell:0", 3),
        ("Own", "layer:own:shell:0", 1),
    ]
    assert [a[0] for a in acts["category:electrical"]] == [
        "Shown",
        "Selectable",
        "Only this",
        "All",
        "Opacity",
        "Colour",
        "Own",
    ]
    assert acts["grid"] == [
        ("Shown", "layer:shown:grid", 8),
        ("Only this", "layer:only:grid", 6),
        ("All", "layer:all:grid", 2),
        ("Opacity", None, 4),
        ("Colour", "layer:colour:grid", 9),
        ("Own", "layer:own:grid", 3),
    ]
    assert [a[0] for a in acts["machine-buttons"]] == [
        "Shown",
        "Only this",
        "All",
        "Opacity",
        "Colour",
        "Own",
    ]
    assert acts["bed-mesh"] == [
        ("Shown", "layer:shown:bed-mesh", 8),
        ("Only this", "layer:only:bed-mesh", 6),
        ("All", "layer:all:bed-mesh", 2),
        ("Opacity", None, 4),
        ("Colour", "layer:colour:bed-mesh", 9),
        ("Own", "layer:own:bed-mesh", 3),
    ]
    assert acts["measure"] == [
        ("Shown", "layer:shown:measure", 8),
        ("Opacity", None, 6),
        ("Colour", "layer:colour:measure", 2),
        ("Own", "layer:own:measure", 4),
    ]
    electronics = _layer_ring_of(universe, "kind:electronics")
    assert [(c.label, c.action) for c in electronics.children] == [
        ("Shown", "layer:shown:kind:electronics"),
        ("Selectable", "layer:selectable:kind:electronics"),
        ("electrical", None),
        ("electronics", None),
    ]
    garage = resolve(Context(pointing=Pointing.CANVAS), _garage())
    assert [c.label for c in _layer_ring_of(garage, "system:building").children] == [
        "Shown",
        "Selectable",
        "Only this",
        "All",
        "Opacity",
        "Colour",
        "Own",
    ]
    # A category's name too long for a cell is shortened, its ring's id whole.
    motors = _layer_ring_of(universe, "kind:motors")
    assert [(c.id, c.label) for c in motors.children[2:]] == [
        ("layer:category:electromechanical", "electromecha")
    ]


def test_an_option_wears_a_colour_only_as_the_table_writes_one():
    from pydantic import ValidationError

    from apothecary.menu import Option

    assert Option(id="x", label="X", action="x", colour="#3d7eff").colour == "#3d7eff"
    for bad in ("red", "#3D7EFF", "#3d7eff; background: url(x)", "3d7eff"):
        with pytest.raises(ValidationError):
            Option(id="x", label="X", action="x", colour=bad)


# --- pictures and cameras on the ring --------------------------------------------------
#
# A host -- a root structure with a footprint that is not a made piece -- appends
# Camera and Picture to its node ring; the floor's are under the canvas ring's
# Pictures › Floor, since the floor is a selection and not a node, and the ring
# takes no new shape for it. A shape is made from its host's
# Picture › Make; Word and Drop are under Picture on a made piece.


def _ring_labels(option) -> list:
    return [(c.label, c.cell) for c in option.children]


def _group(ring_or_option, *labels):
    """The option reached by following labels down from a ring or an option."""
    options = (
        ring_or_option.options if isinstance(ring_or_option, Ring) else ring_or_option.children
    )
    here = None
    for label in labels:
        here = next((o for o in options if o.label == label), None)
        assert here is not None, f"no {label!r} among {[o.label for o in options]}"
        options = here.children or []
    return here


def _view(view_id="view_1", *, sized=True, kept=True, shapes=3, picture="bench_top.png"):
    from apothecary.menu import ShapeSeen, ViewSeen

    return ViewSeen(
        id=view_id,
        picture=picture,
        sized=sized,
        kept=kept,
        shapes=[ShapeSeen(index=i, word="disc") for i in range(shapes)],
    )


def _context(**here):
    from apothecary.menu import CameraSeen, PictureContext, Place

    mine = CameraSeen(id="bench_cam", label="bench cam")
    return PictureContext(
        cameras=[mine],
        asked=True,
        pictures=["bench_top.png"],
        here=Place(**{"camera": mine, **here}),
    )


def _depth(options, below=0) -> int:
    return max(
        (_depth(o.children, below + 1) if o.children else below + 1 for o in options),
        default=below,
    )


def test_a_host_appends_camera_and_picture_and_no_existing_cell_moves():
    garage = _garage()
    bare = resolve(Context(pointing=Pointing.NODE, targets=["workbench"]), garage)
    assert [(o.label, o.cell) for o in bare.options] == [
        ("Step in", 8),
        ("Move", 6),
        ("Why this", 2),
        ("Inside", 4),
        ("Camera", 9),
        ("Picture", 3),
    ]
    # A camera is added above a host, and a picture added at it.
    assert _ring_labels(_group(bare, "Camera")) == [("Add here", 8)]
    assert _group(bare, "Camera", "Add here").action == "camera:add-here"
    assert [c.action for c in _group(bare, "Picture").children] == ["picture:add"]
    # A printer with a board pinned: every cell above as on a bare host, and Device last.
    printer = resolve(
        Context(pointing=Pointing.NODE, targets=["printer_1"]), garage, device=PRINTER
    )
    assert [(o.label, o.cell) for o in printer.options][:4] == [
        ("Step in", 8),
        ("Move", 6),
        ("Why this", 2),
        ("Inside", 4),
    ]
    # A printer drawn as a part (ender3) has Part, then Device: the fullest node ring, eight.
    assert [o.label for o in printer.options][-4:] == ["Camera", "Picture", "Part", "Device"]
    assert len(printer.options) == MOST_OPTIONS


def test_camera_and_picture_are_absent_below_the_root_and_where_nothing_can_be_pinned():
    garage = _garage()
    for path in ("printer_1.frame_system", "garage_building"):
        ring = resolve(Context(pointing=Pointing.NODE, targets=[path]), garage)
        labels = [o.label for o in ring.options]
        assert "Camera" not in labels and "Picture" not in labels, (path, labels)


# --- the part editor on the ring --------------------------------------------------------
#
# One editor, in Selected, for a part and for a piece made from a picture: Part ›
# Edit opens it there. Appended after every cell the ring had, so none moves; the
# page carries it, and Apply goes through the part and made routes. A part from
# the parts folder also has Part › Defaults after Edit: its own numbers staged in
# the editor, as the editor's Defaults does. A made
# piece's numbers are what was found, with no part's own to go back to. Then Apply
# and Revert, on every Part, acting on what the editor has staged, as its buttons
# do: the part's ring holds the whole loop.


def test_a_part_and_a_made_piece_end_with_part_edit_and_nothing_else_does():
    from apothecary.menu import PictureContext, carried_by

    garage = _garage()
    # A part below the root (the board inside a printer) and a part at the root.
    for path in ("printer_1.frame_system.mainboard", "footpedal", "printer_1"):
        ring = resolve(Context(pointing=Pointing.NODE, targets=[path]), garage)
        labels = [o.label for o in ring.options]
        # Part ends what the piece is; only Parent, where there is one, comes after it.
        part = ring.options[labels.index("Part")]
        assert part.id == "part" and labels[labels.index("Part") + 1 :] in ([], ["Parent"]), (
            path,
            labels,
        )
        assert [(c.label, c.action or c.id) for c in part.children] == [
            ("Edit", "part:edit"),
            ("Defaults", "part:defaults"),
            ("Apply", "part:apply"),
            ("Revert", "part:revert"),
            ("View", "part:view"),
            ("History", "part:history"),
        ]
        assert len(ring.options) <= MOST_OPTIONS
    # A made piece has Part too, after its Picture: Edit, Apply and Revert, no Defaults;
    # its View frames it, and has no ghost, which is a part's of the parts folder.
    site = _garage()
    site.children.append(Assembly(name="disc_1", role="word", base=Cube(size=10.0)))
    told = PictureContext(made=["disc_1"], words=["disc", "plate"])
    made = resolve(Context(pointing=Pointing.NODE, targets=["disc_1"]), site, picture=told)
    assert [o.label for o in made.options][-2:] == ["Picture", "Part"]
    assert [c.action or c.id for c in made.options[-1].children] == [
        "part:edit",
        "part:apply",
        "part:revert",
        "part:view",
        "part:history",
    ]
    view, history = made.options[-1].children[-2:]
    assert [c.action for c in view.children] == ["part:fit"]
    assert [c.action for c in history.children] == ["part:undo", "part:redo"]
    # A structure that is neither is left alone: the bench's ring ends with its Camera
    # and Picture.
    bench = resolve(Context(pointing=Pointing.NODE, targets=["workbench"]), garage)
    assert [o.label for o in bench.options][-2:] == ["Camera", "Picture"]
    for action in (
        "part:edit",
        "part:defaults",
        "part:apply",
        "part:revert",
        "part:fit",
        "part:ghost",
        "part:undo",
        "part:redo",
    ):
        assert carried_by(action).name == "VIEWER"


def test_part_holds_the_loop_edit_keeping_its_address():
    """Edit keeps its address; Defaults, Apply and Revert take the seats after it."""
    ring = resolve(Context(pointing=Pointing.NODE, targets=["footpedal"]), _garage())
    edit = address_of(ring, "part:edit")
    for action in ("part:defaults", "part:apply", "part:revert"):
        address = address_of(ring, action)
        assert address[:-1] == edit[:-1]
        assert walk(ring, address).action == action


# --- the SCAD editor on the ring --------------------------------------------------------
#
# A part from the parts folder, told by the server what its SCAD is (``picture.part``):
# Save, SCAD and Fullscreen after Revert, so the loop's cells keep their seats, and
# Variants last, the saved ones, which the first save brings and so moves nothing. A
# part built by Python reads its generated SCAD: SCAD and Fullscreen, no Save and no
# Variants. A made piece and a camera have none of them.


def test_a_part_whose_pieces_move_has_its_motion_under_view_after_fit():
    """Told by the server that the part declares a motion (``PartSeen.motion``), its
    ring's Part › View has Motion after Fit: the window, then its controls
    (widgets/motion.js). A part told nothing has the cell in the same seat, greyed, with
    why, and none of the controls: no cell of View moves with what a part has."""
    from apothecary.menu import PartSeen, PictureContext, carried_by

    garage = _garage()
    on = Context(pointing=Pointing.NODE, targets=["footpedal"])
    moving = resolve(on, garage, picture=PictureContext(part=PartSeen(editable=True, motion=True)))
    still = resolve(on, garage, picture=PictureContext(part=PartSeen(editable=True)))
    view = next(c for c in moving.options[-1].children if c.label == "View")
    assert [c.label for c in view.children] == [
        "SCAD editor",
        "Fullscreen",
        "Ghost",
        "Fit",
        "Motion",
        "Feedback",
        "Badge",
        "Circuit",
    ]
    assert [(c.label, c.action) for c in view.children[4].children] == [
        ("Motion", "part:motion:open"),
        ("Play", "part:motion:play"),
        ("Back", "part:motion:back"),
        ("Step", "part:motion:step"),
        ("Reset", "part:motion:reset"),
        ("Bought", "part:motion:bought"),
    ]
    assert address_of(moving, "part:fit") == address_of(still, "part:fit")
    assert address_of(moving, "part:motion:play") == address_of(moving, "part:fit")[:-1] + "96"
    assert "part:motion:play" not in set(every_action([still]))
    greyed = next(c for c in still.options[-1].children if c.label == "View").children[4]
    assert (greyed.label, greyed.id, greyed.enabled, greyed.children) == (
        "Motion",
        "part:motion",
        False,
        None,
    )
    assert greyed.why == (
        "footpedal declares no motion: its pieces do not move against one another"
    )
    assert greyed.cell == view.children[4].cell
    for verb in ("open", "play", "back", "step", "reset", "bought"):
        assert carried_by(f"part:motion:{verb}").name == "VIEWER"


def test_a_part_that_is_made_has_its_cabinet_under_view_after_motion():
    """Part › View › Feedback, on a part that is made: the part's cabinet in Part › Feedback,
    then what is done to the piece chosen there. After Motion, in the same seat on every
    part of the parts folder: a board, a machine drawn as a part and anything inside a
    printer have it greyed, with why. A camera and a piece made from a picture, no part's,
    have none."""
    from apothecary.menu import PartSeen, PictureContext, carried_by

    garage = _garage()
    garage.children.append(Assembly(name="disc_1", role="word", base=Cube(size=10.0)))

    def on(path, part=None, **told):
        picture = PictureContext(part=part or PartSeen(editable=True), **told)
        return resolve(Context(pointing=Pointing.NODE, targets=[path]), garage, picture=picture)

    ring = on("footpedal", printers=["printer_1"])
    view = next(c for c in _group(ring, "Part").children if c.label == "View")
    feedback = view.children[5]
    assert (feedback.label, feedback.id) == ("Feedback", "feedback")
    assert [(c.label, c.action) for c in feedback.children] == [
        ("Feedback", "feedback:open"),
        ("Measure", "feedback:measure"),
        ("Note", "feedback:note"),
        ("Take turn", "feedback:tune-apply"),
        ("Undo turn", "feedback:tune-undo"),
        ("New variant", "feedback:another"),
        ("Try again", None),
    ]
    tries = feedback.children[-1].children
    assert [(c.label, c.action) for c in tries] == [
        ("Probe first", "feedback:try-probe"),
        ("Brim", "feedback:try-brim"),
        ("Raft", "feedback:try-raft"),
    ]
    acts = [c for c in [*feedback.children[:-1], *tries]]
    assert all(carried_by(c.action).name == "VIEWER" for c in acts)
    still = on("footpedal", part=PartSeen(editable=True, motion=True))
    assert address_of(still, "part:fit") == address_of(ring, "part:fit")
    assert address_of(still, "feedback:open") == address_of(ring, "feedback:open")
    # With no printer pinned it is there all the same: the cabinet holds what was made
    # wherever, and Feedback is the door to it.
    assert "feedback:open" in set(every_action([on("footpedal")]))

    def cabinet(ring):
        view = next(c for c in _group(ring, "Part").children if c.label == "View")
        return next((c for c in view.children if c.label == "Feedback"), None)

    # No piece of these is made: the cell is in its seat, greyed, and says why.
    for path, told, why in (
        (
            "printer_1",
            {"printers": ["printer_1"]},
            "printer_1 is a machine: no piece is made of it",
        ),
        (
            "printer_1.frame_system.mainboard",
            {"printers": ["printer_1"]},
            "mainboard is part of a printer: no piece is made of it",
        ),
        ("cnc_router", {}, "cnc_router is a machine: no piece is made of it"),
        (
            "footpedal",
            {"part": PartSeen(editable=True, board=True)},
            "footpedal is a board: it is bought, not made",
        ),
    ):
        greyed = cabinet(on(path, **told))
        assert (greyed.enabled, greyed.why, greyed.children) == (False, why, None), path
        assert greyed.cell == feedback.cell, path
    # A camera and a piece made from a picture are no part of the parts folder.
    for path, told in (
        ("footpedal", {"camera_parts": ["footpedal"]}),
        ("disc_1", {"made": ["disc_1"], "words": ["disc"], "printers": ["printer_1"]}),
    ):
        assert "feedback:open" not in set(every_action([on(path, **told)])), path


def test_a_part_s_ring_holds_its_scad_editor_too():
    from apothecary.menu import PartSeen, PictureContext, carried_by

    garage = _garage()
    on = Context(pointing=Pointing.NODE, targets=["footpedal"])
    told = PictureContext(part=PartSeen(editable=True, variants=["taller", "wider"]))
    part = resolve(on, garage, picture=told).options[-1]
    assert [(c.label, c.action or c.id) for c in part.children][:7] == [
        ("Edit", "part:edit"),
        ("Defaults", "part:defaults"),
        ("Apply", "part:apply"),
        ("Revert", "part:revert"),
        ("Save", "part:save"),
        ("View", "part:view"),
        ("History", "part:history"),
    ]
    # A ring holds eight: the SCAD editor and Fullscreen are under View, beside the ghost and Fit,
    # and History holds Undo and Redo.
    view, history = part.children[5:7]
    assert [(c.label, c.action or c.id) for c in view.children] == [
        ("SCAD editor", "part:scad"),
        ("Fullscreen", "part:fullscreen"),
        ("Ghost", "part:ghost"),
        ("Fit", "part:fit"),
        # The windows that are for some pieces only, always in these seats: the pedal's
        # cabinet, and the three it has nothing for, each greyed with the act that opens it.
        ("Motion", "part:motion:open"),
        ("Feedback", "feedback"),
        ("Badge", "part:badge:open"),
        ("Circuit", "circuit:open"),
    ]
    assert [c.enabled for c in view.children[4:]] == [False, True, False, False]
    assert [(c.label, c.action or c.id) for c in history.children] == [
        ("Undo", "part:undo"),
        ("Redo", "part:redo"),
        # The piece's numbers kept as it is built, in this site, and let go.
        ("Keep here", "part:built:keep"),
        ("Part's own", "part:built:own"),
    ]
    ring = resolve(on, garage, picture=told)
    assert address_of(ring, "part:scad")[:-1] == address_of(ring, "part:save")[:-1] + "3"
    assert address_of(ring, "part:undo")[:-1] == address_of(ring, "part:save")[:-1] + "1"
    variants = part.children[-1]
    assert (variants.label, variants.id) == ("Variants", "part:variants")
    # Each saved variant is a ring of what can be done to it; choosing one is its Draw.
    assert [(c.label, c.id) for c in variants.children] == [
        ("taller", "part:variant:taller"),
        ("wider", "part:variant:wider"),
    ]
    assert [(c.label, c.action) for c in variants.children[1].children] == [
        ("Draw", "part:variant:draw:wider"),
        ("Rename", "part:variant:rename:wider"),
        ("Duplicate", "part:variant:duplicate:wider"),
        ("Saves", "part:variant:history:wider"),
        ("Compare", "part:variant:compare:wider"),
        ("Delete", "part:variant:delete:wider"),
    ]
    variants_at = address_of(ring, "part:variants")
    assert address_of(ring, "part:variant:draw:wider") == variants_at + "68"
    assert len(part.children) <= MOST_OPTIONS
    for action in ("part:save", "part:scad", "part:fullscreen", "part:variant:draw:wider"):
        assert carried_by(action).name == "VIEWER"
    # Something deleted: Deleted, last under Variants, holds the trash -- each deleted
    # variant Restore and Forget -- and Empty.
    trashed = PictureContext(part=PartSeen(editable=True, variants=["wider"], deleted=["old"]))
    with_trash = resolve(on, garage, picture=trashed)
    deleted = with_trash.options[-1].children[-1].children[-1]
    assert (deleted.label, deleted.id) == ("Deleted", "part:trash")
    assert [(c.label, c.id) for c in deleted.children] == [
        ("old", "part:trash:old"),
        ("Empty", "part:trash:empty"),
    ]
    assert [(c.label, c.action) for c in deleted.children[0].children] == [
        ("Restore", "part:trash:restore:old"),
        ("Forget", "part:trash:forget:old"),
    ]
    assert deleted.children[-1].destructive
    for action in ("part:trash:restore:old", "part:trash:empty"):
        assert carried_by(action).name == "VIEWER"
    # Everything deleted: Variants holds Deleted alone.
    only_trash = resolve(
        on, garage, picture=PictureContext(part=PartSeen(editable=True, deleted=["old"]))
    )
    assert [c.id for c in only_trash.options[-1].children[-1].children] == ["part:trash"]
    # More than a ring holds: grouped, Deleted still a cell of its own.
    many = [f"v{i}" for i in range(12)]
    crowded = resolve(
        on,
        garage,
        picture=PictureContext(part=PartSeen(editable=True, variants=many, deleted=["x"])),
    )
    top = crowded.options[-1].children[-1].children
    assert len(top) <= MOST_OPTIONS and top[-1].id == "part:trash"
    assert (
        walk(crowded, address_of(crowded, "part:variant:draw:v11")).action
        == "part:variant:draw:v11"
    )
    # None saved yet: no Variants, and nothing before it moved.
    bare = resolve(on, garage, picture=PictureContext(part=PartSeen(editable=True)))
    first = resolve(on, garage, picture=told)
    for action in ("part:edit", "part:save", "part:scad", "part:fullscreen", "part:undo"):
        assert address_of(bare, action) == address_of(first, action)
    assert "part:variants" not in [c.id for c in bare.options[-1].children]
    # Built by Python: its SCAD is read, so SCAD and Fullscreen; its numbers saved last.
    python = resolve(on, garage, picture=PictureContext(part=PartSeen(editable=False)))
    assert [c.action or c.id for c in python.options[-1].children][4:] == [
        "part:view",
        "part:history",
        "part:save",
    ]
    assert [c.action for c in python.options[-1].children[4].children][:2] == [
        "part:scad",
        "part:fullscreen",
    ]
    # Untold, the ring is the part loop's, its View the ghost and Fit.
    untold = resolve(on, garage).options[-1]
    assert [c.action or c.id for c in untold.children] == [
        "part:edit",
        "part:defaults",
        "part:apply",
        "part:revert",
        "part:view",
        "part:history",
    ]
    assert [c.action or c.id for c in untold.children[4].children] == [
        "part:ghost",
        "part:fit",
        "feedback",
    ]


def test_a_part_s_presets_and_an_end_s_adapter_come_after_the_rest_of_its_ring():
    """A part with presets has Part › Presets, a cell each staging one; a part with one
    round end has Part › Adapter, as ⇄ Adapter in Selected. Both after the rest, where
    the ring has room, so no cell above moves."""
    from apothecary.menu import PartSeen, PictureContext

    garage = _garage()
    on = Context(pointing=Pointing.NODE, targets=["footpedal"])
    told = PictureContext(part=PartSeen(editable=False, presets=["hose_40", "port_32"], end=True))
    ring = resolve(on, garage, picture=told)
    part = ring.options[-1]
    assert [c.action or c.id for c in part.children] == [
        "part:edit",
        "part:defaults",
        "part:apply",
        "part:revert",
        "part:view",
        "part:history",
        "part:presets",
        "part:adapter",
    ]
    assert [(c.label, c.action) for c in part.children[6].children] == [
        ("hose_40", "part:preset:hose_40"),
        ("port_32", "part:preset:port_32"),
    ]
    plain = resolve(on, garage, picture=PictureContext(part=PartSeen(editable=False)))
    for action in ("part:edit", "part:apply", "part:undo", "part:fit"):
        assert address_of(plain, action) == address_of(ring, action)
    assert walk(ring, address_of(ring, "part:preset:port_32")).action == "part:preset:port_32"
    # A ring already full -- Save and Variants -- has no room for them.
    full = resolve(
        on,
        garage,
        picture=PictureContext(
            part=PartSeen(editable=True, variants=["x"], presets=["hose_40"], end=True)
        ),
    )
    ids = [c.id for c in full.options[-1].children]
    assert len(ids) == MOST_OPTIONS and "part:presets" not in ids and "part:adapter" not in ids


def test_a_part_built_by_python_saves_its_numbers_where_its_ring_has_room():
    """Its Save and Variants come after its Presets and Adapter, so none of those moves."""
    from apothecary.menu import PartSeen, PictureContext

    on = Context(pointing=Pointing.NODE, targets=["footpedal"])

    def cells(**seen):
        ring = resolve(on, _garage(), picture=PictureContext(part=PartSeen(editable=False, **seen)))
        return [c.action or c.id for c in ring.options[-1].children]

    loop = ["part:edit", "part:defaults", "part:apply", "part:revert", "part:view", "part:history"]
    assert cells() == [*loop, "part:save"]
    assert cells(variants=["wide"]) == [*loop, "part:save", "part:variants"]
    assert cells(variants=["wide"], presets=["batch"]) == [*loop, "part:presets", "part:save"]
    assert cells(presets=["hose_40"], end=True) == [*loop, "part:presets", "part:adapter"]


def test_the_server_tells_the_ring_a_part_s_presets_and_whether_it_is_an_end():
    from apothecary.routes.menu import _part_seen

    port = _part_seen("apothecary", "dust_port")
    assert (port.editable, port.presets, port.end) == (
        False,
        ["hose_40", "port_32", "port_25", "outlet_35"],
        True,
    )
    adapter = _part_seen("apothecary", "hose_adapter")
    assert (adapter.presets, adapter.end) == (["stepped_40_32_25", "plain_40_32"], False)


def test_the_server_tells_the_ring_what_a_part_s_scad_is(monkeypatch):
    from fastapi.testclient import TestClient

    from apothecary.api import app
    from apothecary.projects.parts import saved

    monkeypatch.setattr(saved, "saved_names", lambda part: ["wider"])
    client = TestClient(app)

    def part_cells(target):
        ring = client.post(
            "/menu/resolve",
            json={"context": {"pointing": "node", "targets": [target]}, "site": "apothecary"},
        ).json()
        part = next(o for o in ring["options"] if o["label"] == "Part")
        return [c.get("action") or c["id"] for c in part["children"]]

    assert part_cells("calibration_cube")[4:] == [
        "part:save",
        "part:view",
        "part:history",
        "part:variants",
    ]
    assert part_cells("snowplow")[4:] == [
        "part:view",
        "part:history",
        "part:save",
        "part:variants",
    ]


def test_a_made_piece_with_a_printer_pinned_in_its_site_ends_with_print():
    """A made piece's ring has Print when a printer is pinned in its site: it opens
    the pinned printer's Machine with the piece chosen under makes. One printer is the
    cell itself; several are a cell each under it; with none there is no Print.
    Appended after Part, so no cell above it moves, and only on a made piece."""
    from apothecary.menu import PictureContext, carried_by

    site = _garage()
    site.children.append(Assembly(name="disc_1", role="word", base=Cube(size=10.0)))

    def on(path, printers):
        told = PictureContext(made=["disc_1"], words=["disc"], printers=printers)
        return resolve(Context(pointing=Pointing.NODE, targets=[path]), site, picture=told)

    without, one = on("disc_1", []), on("disc_1", ["printer_1"])
    assert [o.label for o in without.options][-2:] == ["Picture", "Part"]
    seated = [(o.label, o.cell) for o in one.options]
    # Print, then Slice beside it: neither moves a cell above them.
    assert seated[:-2] == [(o.label, o.cell) for o in without.options]
    printing = one.options[-2]
    assert (printing.label, printing.action, printing.children) == (
        "Print",
        "print:piece:printer_1",
        None,
    )
    two = _group(on("disc_1", ["printer_1", "printer_2"]), "Print")
    assert [(c.label, c.action) for c in two.children] == [
        ("printer_1", "print:piece:printer_1"),
        ("printer_2", "print:piece:printer_2"),
    ]
    # A part that is no made piece, and a host, get no Print, printers or not.
    for path in ("footpedal", "workbench"):
        assert "Print" not in [o.label for o in on(path, ["printer_1"]).options], path
    assert carried_by("print:piece:printer_1").name == "VIEWER"


def test_a_made_piece_and_a_part_slice_for_a_printer_pinned_in_their_site():
    """Slice is a step of the page (docs/slicer.md): a made piece's ring has it beside
    Print, and a part from the parts folder standing in the site has it after Part; it
    opens the printer's Machine with the piece chosen under makes and slices it there.
    One printer is the cell itself, several a cell each; with none pinned in the site
    there is no Slice; a host, a camera and a printer, or anything inside one, have
    none. Appended last, so no cell above it moves."""
    from apothecary.menu import PictureContext, carried_by

    site = _garage()
    site.children.append(Assembly(name="disc_1", role="word", base=Cube(size=10.0)))

    def on(path, printers, cameras=()):
        told = PictureContext(
            made=["disc_1"], words=["disc"], printers=printers, camera_parts=list(cameras)
        )
        return resolve(Context(pointing=Pointing.NODE, targets=[path]), site, picture=told)

    piece = on("disc_1", ["printer_1"])
    assert [(o.label, o.action) for o in piece.options][-2:] == [
        ("Print", "print:piece:printer_1"),
        ("Slice", "slice:piece:printer_1"),
    ]
    part, bare = on("footpedal", ["printer_1"]), on("footpedal", [])
    assert [o.label for o in bare.options][-1] == "Part" and "Slice" not in [
        o.label for o in bare.options
    ]
    assert [(o.label, o.cell) for o in part.options][:-1] == [
        (o.label, o.cell) for o in bare.options
    ]
    assert (part.options[-1].label, part.options[-1].action) == ("Slice", "slice:piece:printer_1")
    two = _group(on("footpedal", ["printer_1", "printer_2"]), "Slice")
    assert [(c.label, c.action) for c in two.children] == [
        ("printer_1", "slice:piece:printer_1"),
        ("printer_2", "slice:piece:printer_2"),
    ]
    # A host, the printer, a board inside it, a camera, and the router -- a machine
    # drawn as a part, which is no more sliced than the printer is -- have no Slice.
    for path, cameras in (
        ("workbench", ()),
        ("printer_1", ()),
        ("printer_1.frame_system.mainboard", ()),
        ("footpedal", ("footpedal",)),
        ("cnc_router", ()),
    ):
        labels = [o.label for o in on(path, ["printer_1"], cameras).options]
        assert "Slice" not in labels and "Feedback" not in labels, path
    # Nor a board on the bench: a devkit running a sketch, or a board the boards
    # library draws (the server says which, as PartSeen.board), is bought, not printed.
    from apothecary.menu import PartSeen

    devkit = PictureContext(printers=["printer_1"], part=PartSeen(board=True))
    for path in ("esp32_blink", "arduino_uno"):
        ring = resolve(Context(pointing=Pointing.NODE, targets=[path]), site, picture=devkit)
        assert "Slice" not in [o.label for o in ring.options], path
    plain = PictureContext(printers=["printer_1"], part=PartSeen(board=False))
    ring = resolve(Context(pointing=Pointing.NODE, targets=["esp32_blink"]), site, picture=plain)
    assert "Slice" not in [o.label for o in ring.options]  # its sketch says it is a board
    assert carried_by("slice:piece:printer_1").name == "VIEWER"


def test_a_printer_a_board_drives_opens_its_working_space_under_its_camera():
    """Workspace is under a printer's Camera, beside Add here: the page opens the
    Workspace on it (widgets/working_space.js), where the frames its cameras keep
    with its polls are. Only a printer a board drives has it, so no cell of the
    ring moves, whether the printer's own Device is there or its board's pin is
    below it; another host's Camera holds Add here alone."""
    from apothecary.menu import PictureContext, carried_by

    site = _garage()

    def on(path, printers, device=None):
        told = PictureContext(printers=printers)
        context = Context(pointing=Pointing.NODE, targets=[path])
        return resolve(context, site, picture=told, device=device)

    for device in (None, PRINTER):
        ring = on("printer_1", ["printer_1"], device)
        camera = _group(ring, "Camera")
        assert [(c.label, c.action) for c in camera.children] == [
            ("Add here", "camera:add-here"),
            ("Workspace", "working:open"),
            ("Projector", "projector:open"),
            ("Frame before", "working:earlier"),
            ("Frame after", "working:later"),
        ]
        assert [o.label for o in ring.options] == [
            o.label for o in on("printer_1", [], device).options
        ]
    assert carried_by("working:open").name == "VIEWER"
    assert carried_by("working:earlier").name == carried_by("working:later").name == "VIEWER"
    for path in ("workbench", "printer_1"):
        bare = _group(on(path, []), "Camera")
        assert [c.label for c in bare.children] == ["Add here"], path


def test_a_machine_opens_its_projector_s_page_under_its_camera():
    """Projector is a machine's, last under its Camera: a printer a board drives, a
    router planned or driven; the page opens the projector's page for it, and nothing is
    changed. No other host has it, and no cell of the ring moves for it."""
    from apothecary.menu import PictureContext, carried_by

    site = _garage()

    def camera_on(path, **told):
        context = Context(pointing=Pointing.NODE, targets=[path])
        return _group(resolve(context, site, picture=PictureContext(**told)), "Camera")

    router = camera_on("cnc_router", routers=["cnc_router"])
    assert [(c.label, c.action) for c in router.children] == [
        ("Add here", "camera:add-here"),
        ("Projector", "projector:open"),
    ]
    assert [c.label for c in camera_on("cnc_router").children] == ["Add here"]
    assert [c.label for c in camera_on("workbench", routers=["cnc_router"]).children] == [
        "Add here"
    ]
    assert carried_by("projector:open").name == "VIEWER"


def test_a_made_piece_has_picture_with_word_and_drop_and_no_camera():
    from apothecary.menu import PictureContext

    site = _garage()
    site.children.append(Assembly(name="disc_1", role="word", base=Cube(size=10.0)))
    told = PictureContext(made=["disc_1"], words=["disc", "plate", "post"])
    ring = resolve(Context(pointing=Pointing.NODE, targets=["disc_1"]), site, picture=told)
    labels = [o.label for o in ring.options]
    assert "Camera" not in labels and labels[-2:] == ["Picture", "Part"]
    picture = _group(ring, "Picture")
    assert _ring_labels(picture) == [("Word", 8), ("Drop", 6)]
    assert [c.action for c in _group(picture, "Word").children] == [
        "picture:word:disc",
        "picture:word:plate",
        "picture:word:post",
    ]
    assert _group(picture, "Drop").destructive
    # A made piece is not a host: it holds no camera and no view of its own.
    assert "picture:add" not in every_action([ring])


def test_the_floor_is_reached_from_the_canvas_ring_with_nothing_pinned():
    from apothecary.menu import PictureContext

    empty = Assembly(name="empty", role="site")
    bare = resolve(Context(pointing=Pointing.CANVAS), empty)
    assert _ring_labels(_group(bare, "Pictures", "Floor")) == [("Fit", 8), ("Camera", 6)]
    told = PictureContext(pictures=["bench_top.png"])
    ring = resolve(Context(pointing=Pointing.CANVAS), empty, picture=told)
    floor = _group(ring, "Pictures", "Floor")
    assert _ring_labels(floor) == [("Fit", 8), ("Camera", 6), ("Picture", 2)]
    assert _group(floor, "Fit").action == "fit:@floor"
    assert _group(floor, "Camera", "Add here").action == "camera:add-here:@floor"
    assert [c.action for c in _group(floor, "Picture").children] == [None]  # Folder
    assert (
        _group(floor, "Picture", "Folder", "bench_top").action == "picture:pin:bench_top.png:@floor"
    )
    # The floor's Add is one ring up, so an action keeps one address.
    assert _group(ring, "Pictures", "Add").action == "picture:add:@floor"
    # Every floor verb says it is the floor's, whoever carries it.
    from apothecary.menu import carried_by

    for action in every_action([ring]):
        carried_by(action)


def _with_camera():
    """The garage with a camera part standing above its bench, as Add here stands one."""
    from apothecary.models.vectors import Vector3D
    from apothecary.vision import cameras

    garage = _garage()
    pose = cameras.Pose(position=Vector3D(x=900.0, y=300.0, z=1380.0))
    record = cameras.Camera(
        site="garage", name="camera_1", pose=pose, added=pose, added_at="2026-10-04T00:00:00"
    )
    garage.children.append(cameras.node(record))
    return garage


def test_a_camera_part_has_its_own_ring_and_its_device_decides_live_and_take_picture():
    """A camera's ring: the cells every node has, then Device › this browser's cameras
    (Allow until the browser has been asked), Live or Still and Take picture when its
    device is this browser's, Remove, and Part last. Never Camera › Add here or
    Picture: a camera is no host."""
    from apothecary.menu import CameraSeen, PictureContext, Place

    on_camera = Context(pointing=Pointing.NODE, targets=["camera_1"])
    unasked = resolve(on_camera, _with_camera(), picture=PictureContext(camera_parts=["camera_1"]))
    assert [(o.label, o.cell) for o in unasked.options] == [
        ("Step in", 8),
        ("Move", 6),
        ("Why this", 2),
        ("Device", 4),
        ("Remove", 9),
        ("Part", 3),
    ]
    assert _group(unasked, "Device", "Allow").action == "camera:allow"
    assert _group(unasked, "Remove").action == "camera:remove"
    assert _group(unasked, "Remove").destructive
    # Another browser's device: this browser's cameras to choose, and no Live.
    theirs = CameraSeen(id="another_browsers_camera", label="their cam")
    told = PictureContext(
        cameras=[CameraSeen(id="bench_cam", label="bench cam")],
        asked=True,
        camera_parts=["camera_1"],
        here=Place(camera=theirs),
    )
    ring = resolve(on_camera, _with_camera(), picture=told)
    assert [o.label for o in ring.options] == [
        "Step in",
        "Move",
        "Why this",
        "Device",
        "Remove",
        "Part",
    ]
    assert [c.action for c in _group(ring, "Device").children] == ["camera:device:bench_cam"]
    # This browser's own, marked in Device: Live (or Still while live), Take picture.
    mine = _context()
    mine.camera_parts = ["camera_1"]
    ring = resolve(on_camera, _with_camera(), picture=mine)
    assert [(o.label, o.action, o.cell) for o in ring.options][3:] == [
        ("Device", None, 4),
        ("Live", "camera:live", 9),
        ("Take picture", "camera:take-picture", 3),
        ("Remove", "camera:remove", 1),
        ("Part", None, 7),
    ]
    assert len(ring.options) == MOST_OPTIONS
    assert [c.marked for c in _group(ring, "Device").children] == [True]
    mine.here.live = True
    assert _group(resolve(on_camera, _with_camera(), picture=mine), "Still").action == (
        "camera:still"
    )
    # A camera is no host, even with a board's port told about it.
    labels = [
        o.label for o in resolve(on_camera, _with_camera(), device=PRINTER, picture=mine).options
    ]
    assert "Camera" not in labels and "Picture" not in labels and labels.count("Device") == 1


def test_the_picture_group_offers_make_only_on_a_sized_view_and_forget_only_on_a_kept_one():
    ring = resolve(
        Context(pointing=Pointing.NODE, targets=["workbench"]),
        _garage(),
        picture=_context(views=[_view(sized=False, kept=False)], drawn="view_1"),
    )
    picture = _group(ring, "Picture")
    assert [c.label for c in picture.children] == ["Add", "Folder", "Size", "Unpin"]
    sized = resolve(
        Context(pointing=Pointing.NODE, targets=["workbench"]),
        _garage(),
        picture=_context(views=[_view()], drawn="view_1"),
    )
    picture = _group(sized, "Picture")
    assert [(c.label, c.cell) for c in picture.children] == [
        ("Add", 8),
        ("Folder", 6),
        ("Size", 2),
        ("Unpin", 4),
        ("Forget", 9),
        ("Make", 3),
    ]
    # Make › Make all beside each found shape, by index.
    assert [(c.label, c.action) for c in _group(picture, "Make").children] == [
        ("Make all", "picture:make-all:view_1"),
        ("disc 0", "picture:make:view_1:0"),
        ("disc 1", "picture:make:view_1:1"),
        ("disc 2", "picture:make:view_1:2"),
    ]
    assert _group(picture, "Forget").destructive


def test_find_shapes_on_a_searched_view_is_offered_only_where_another_finder_can_read_it():
    one = _context(views=[_view()], drawn="view_1")
    one.finders = ["plain"]
    two = _context(views=[_view()], drawn="view_1")
    two.finders = ["plain", "stated"]
    for told, offered in ((one, False), (two, True)):
        ring = resolve(
            Context(pointing=Pointing.NODE, targets=["workbench"]), _garage(), picture=told
        )
        labels = [c.label for c in _group(ring, "Picture").children]
        assert ("Find shapes" in labels) is offered
    ring = resolve(Context(pointing=Pointing.NODE, targets=["workbench"]), _garage(), picture=two)
    assert [c.action for c in _group(ring, "Picture", "Find shapes").children] == [
        "picture:find:stated"
    ]


def test_find_shapes_is_the_step_after_a_view_is_pinned_and_appended_after_unpin():
    """A view pinned and not yet searched offers Find shapes, the one finder that can
    read it as a leaf or several behind it; once searched, Find shapes offers only the
    other finders, and is absent when there are none. Appended last, so Unpin and
    Forget keep their cells whether it is there or not; and no Make before shapes."""
    unsearched = _context(views=[_view(shapes=0, sized=False)], drawn="view_1")
    unsearched.here.views[0].finder = None
    unsearched.finders = ["plain"]
    ring = resolve(
        Context(pointing=Pointing.NODE, targets=["workbench"]), _garage(), picture=unsearched
    )
    picture = _group(ring, "Picture")
    assert [(c.label, c.cell) for c in picture.children] == [
        ("Add", 8),
        ("Folder", 6),
        ("Size", 2),
        ("Unpin", 4),
        ("Forget", 9),
        ("Find shapes", 3),
    ]
    assert _group(picture, "Find shapes").action == "picture:find:plain"
    # Two finders can read it: Find shapes › each, by name.
    unsearched.finders = ["plain", "stated"]
    ring = resolve(
        Context(pointing=Pointing.NODE, targets=["workbench"]), _garage(), picture=unsearched
    )
    assert [c.action for c in _group(ring, "Picture", "Find shapes").children] == [
        "picture:find:plain",
        "picture:find:stated",
    ]
    # Searched by the only finder there is: nothing more to find.
    searched = _context(views=[_view()], drawn="view_1")
    searched.finders = ["plain"]
    ring = resolve(
        Context(pointing=Pointing.NODE, targets=["workbench"]), _garage(), picture=searched
    )
    labels = [c.label for c in _group(ring, "Picture").children]
    assert labels == ["Add", "Folder", "Size", "Unpin", "Forget", "Make"]
    # At the floor, the same step under Pictures › Floor › Picture.
    floor = resolve(Context(pointing=Pointing.CANVAS), _garage(), picture=unsearched)
    assert [
        c.action for c in _group(floor, "Pictures", "Floor", "Picture", "Find shapes").children
    ] == [
        "picture:find:plain:@floor",
        "picture:find:stated:@floor",
    ]


def _picture_cells(views, *, floor=False) -> dict:
    """The Picture ring's cells by label, the views given pinned here and the first
    drawn, the plain finder the only one."""
    told = _context(views=views, drawn=views[0].id)
    told.finders = ["plain"]
    if floor:
        ring = resolve(Context(pointing=Pointing.CANVAS), _garage(), picture=told)
        picture = _group(ring, "Pictures", "Floor", "Picture")
    else:
        where = Context(pointing=Pointing.NODE, targets=["workbench"])
        picture = _group(resolve(where, _garage(), picture=told), "Picture")
    return {c.label: c.cell for c in picture.children}


@pytest.mark.parametrize("floor", [False, True], ids=["at-a-host", "at-the-floor"])
@pytest.mark.parametrize("several", [False, True], ids=["one-view", "several-views"])
@pytest.mark.parametrize("kept", [True, False], ids=["kept", "the-folders-own"])
def test_the_picture_rings_cells_hold_still_through_a_pictures_steps(floor, several, kept):
    """A picture pinned, its shapes found, then its width given: Add, Folder, Size,
    Unpin and Forget keep their cells through every step, and so does Views; Make, the
    step after Find shapes, takes the cell Find shapes had. A second picture pinned
    here moves none of the first five."""
    others = [_view("view_2", kept=kept)] if several else []
    unsearched = _view(shapes=0, sized=False, kept=kept)
    unsearched.finder = None
    pinned = _picture_cells([unsearched, *others], floor=floor)
    alone = _picture_cells([unsearched], floor=floor)
    assert {k: v for k, v in pinned.items() if k in alone and k != "Find shapes"} == {
        k: v for k, v in alone.items() if k != "Find shapes"
    }
    found = _picture_cells([_view(sized=False, kept=kept), *others], floor=floor)
    sized = _picture_cells([_view(kept=kept), *others], floor=floor)
    steady = [c for c in ("Add", "Folder", "Size", "Unpin", "Forget", "Views") if c in pinned]
    assert ("Forget" in steady) is kept and ("Views" in steady) is several
    for label in steady:
        assert pinned[label] == found[label] == sized[label], (label, pinned, found, sized)
    assert "Make" not in pinned and "Make" not in found and "Find shapes" not in sized
    assert sized["Make"] == pinned["Find shapes"], (pinned, sized)


def test_a_host_and_the_floor_add_a_camera_here_and_no_ring_there_pins_one():
    """A camera is a part, not a pin: a host's and the floor's Camera holds Add here
    alone, Take picture is a camera part's own, and no ring at a host or the floor
    offers Keep, Pin, Unpin or Take picture."""
    told = _context(views=[_view()], drawn="view_1")
    told.finders = ["plain", "stated"]
    told.camera_parts = ["camera_1"]
    rings = [
        resolve(Context(pointing=Pointing.CANVAS), _with_camera(), picture=told),
        resolve(
            Context(pointing=Pointing.NODE, targets=["workbench"]), _with_camera(), picture=told
        ),
        resolve(
            Context(pointing=Pointing.NODE, targets=["printer_1"]),
            _with_camera(),
            device=PRINTER,
            picture=told,
        ),
    ]
    actions = set(every_action(rings))
    for gone in ("camera:keep", "camera:pin", "camera:unpin", "camera:take-picture"):
        assert not [a for a in actions if a.startswith(gone)], (gone, sorted(actions))
    assert {"camera:add-here", "camera:add-here:@floor"} <= actions
    for ring in rings:
        for address in every_address(ring):
            assert walk(ring, address).label not in ("Keep", "Pin here"), address
    assert [(c.label, c.cell) for c in _group(rings[1], "Camera").children] == [("Add here", 8)]
    floor = _group(rings[0], "Pictures", "Floor", "Camera")
    assert [(c.label, c.cell) for c in floor.children] == [("Add here", 8)]
    on_camera = resolve(
        Context(pointing=Pointing.NODE, targets=["camera_1"]), _with_camera(), picture=told
    )
    assert "camera:take-picture" in set(every_action([on_camera]))


@pytest.mark.parametrize("how_many", [65, 500])
def test_a_root_with_many_pictures_still_resolves_and_a_chosen_one_fills_the_eighth(how_many):
    told = _context()
    told.pictures = [f"shot_{i:03d}.png" for i in range(how_many)]
    ring = resolve(Context(pointing=Pointing.NODE, targets=["workbench"]), _garage(), picture=told)
    folder = _group(ring, "Picture", "Folder")
    assert len(folder.children) == MOST_OPTIONS
    assert [c.action for c in folder.children][:7] == [
        f"picture:pin:shot_{i:03d}.png" for i in range(7)
    ]
    # More opens the Pictures panel, where every picture is listed to be chosen.
    assert (folder.children[-1].label, folder.children[-1].action) == ("More", "picture:more")
    told.chosen_picture = "shot_042.png"
    ring = resolve(Context(pointing=Pointing.NODE, targets=["workbench"]), _garage(), picture=told)
    last = _group(ring, "Picture", "Folder").children[-1]
    assert last.action == "picture:pin:shot_042.png" and last.cell == 7
    assert last.label == "Pin shot_042" and not last.marked


def _folder(told, floor: bool = False):
    """Picture › Folder's cells, at the bench or (floor) under the canvas ring's Pictures › Floor."""
    if floor:
        ring = resolve(Context(pointing=Pointing.CANVAS, targets=[]), _garage(), picture=told)
        return _group(ring, "Pictures", "Floor", "Picture", "Folder").children
    ring = resolve(Context(pointing=Pointing.NODE, targets=["workbench"]), _garage(), picture=told)
    return _group(ring, "Picture", "Folder").children


@pytest.mark.parametrize("floor", [False, True], ids=["bench", "floor"])
def test_a_picture_chosen_in_pictures_older_than_the_seven_is_folders_eighth_cell(floor):
    """Chosen in Pictures and older than the seven newest, a picture is Folder's eighth
    cell -- "Pin" and as much of its name as fits -- which pins it where the ring stands.
    Unchosen, or chosen and gone from the folder, the eighth is More."""
    told = _context()
    told.pictures = [f"uploads/bench_shot_{i:02d}.png" for i in range(12)]
    tail = ":@floor" if floor else ""
    assert [(o.label, o.action) for o in _folder(told, floor)][-1] == (
        "More",
        f"picture:more{tail}",
    )
    told.chosen_picture = "uploads/bench_shot_09.png"
    cells = _folder(told, floor)
    assert len(cells) == MOST_OPTIONS
    last = cells[-1]
    assert (last.cell, last.action) == (7, f"picture:pin:uploads/bench_shot_09.png{tail}")
    assert last.label.startswith("Pin ") and len(last.label) <= LONGEST_LABEL
    assert last.label == "Pin bench 09"
    assert not any(o.marked for o in cells)
    told.chosen_picture = "uploads/no_longer_there.png"
    assert _folder(told, floor)[-1].label == "More"


def test_a_picture_chosen_among_the_seven_is_marked_in_its_own_cell():
    """Chosen and among the seven newest, a picture's own cell is marked and nothing else
    changes: the eighth is still More, or absent when there are no more."""
    told = _context()
    told.pictures = [f"shot_{i:02d}.png" for i in range(10)]
    unchosen = _folder(told)
    told.chosen_picture = "shot_03.png"
    cells = _folder(told)
    assert [o.marked for o in cells] == [o.action == "picture:pin:shot_03.png" for o in cells]
    assert [(o.label, o.cell, o.action) for o in cells] == [
        (o.label, o.cell, o.action) for o in unchosen
    ]
    assert cells[-1].label == "More"
    told.pictures = told.pictures[:5]
    cells = _folder(told)
    assert len(cells) == 5 and [o.label for o in cells if o.marked] == ["shot_03"]


def test_a_host_with_more_than_eight_views_still_resolves_and_a_chosen_view_fills_the_eighth():
    views = [_view(f"view_{i:02d}", picture=f"shot_{i:02d}.png") for i in range(12)]
    told = _context(views=views, drawn="view_00")
    ring = resolve(Context(pointing=Pointing.NODE, targets=["workbench"]), _garage(), picture=told)
    listed = _group(ring, "Picture", "Views")
    assert [c.action for c in listed.children] == [
        *(f"picture:draw:view_{i:02d}" for i in range(7)),
        "picture:views",
    ]
    told.here.chosen_view = "view_10"
    ring = resolve(Context(pointing=Pointing.NODE, targets=["workbench"]), _garage(), picture=told)
    assert _group(ring, "Picture", "Views").children[-1].action == "picture:draw:view_10"


def test_garage_with_sixty_four_made_pieces_still_resolves_the_canvas_ring():
    from apothecary.menu import PictureContext

    site = _garage()
    made = [f"disc_{i}" for i in range(1, 65)]
    for name in made:
        site.children.append(Assembly(name=name, role="word", base=Cube(size=10.0)))
    ring = resolve(Context(pointing=Pointing.CANVAS), site, picture=PictureContext(made=made))
    pieces = _group(ring, "Pieces")
    assert pieces.cell == 8 and len(pieces.children) <= MOST_OPTIONS
    assert pieces.children[-1].label == "Made"
    reachable = {a for a in every_action([ring]) if a.startswith("select:")}
    assert reachable == {f"select:{c.name}" for c in site.children}
    made_cell = _group(ring, "Pieces", "Made")
    assert {leaf.action for group in made_cell.children for leaf in group.children} == {
        f"select:{m}" for m in made
    }


def test_the_fullest_context_holds_every_ring_to_eight_and_says_how_deep_it_goes():
    """A board, a camera, several views, many shapes, many pictures, several finders:
    every ring and sub-ring holds eight or fewer. The deepest path on a node ring is
    four rings (Picture › Make › group › shape); on the canvas ring the floor is two
    further down (Pictures › Floor › Picture › Make › group › shape), since the floor
    has no ring of its own."""
    from apothecary.menu import CameraSeen

    views = [_view(f"view_{i:02d}", shapes=32) for i in range(10)]
    told = _context(views=views, drawn="view_00")
    told.pictures = [f"shot_{i:03d}.png" for i in range(500)]
    told.finders = ["plain", "stated"]
    told.words = ["disc", "plate", "post", "slot", "wedge"]
    told.cameras = [CameraSeen(id=f"cam_{i}", label=f"camera {i}") for i in range(10)]
    node = resolve(
        Context(pointing=Pointing.NODE, targets=["printer_1"]),
        _garage(),
        device=PRINTER,
        picture=told,
    )
    canvas = resolve(
        Context(pointing=Pointing.CANVAS),
        _garage(),
        site_names=["apothecary", "garage", "datum_core"],
        picture=told,
    )
    for ring in (node, canvas):
        assert len(ring.options) <= MOST_OPTIONS
        for address in every_address(ring):
            for depth in range(1, len(address)):
                assert len(walk(ring, address[:depth]).children) <= MOST_OPTIONS
    picture_paths = [a for a, act in every_address(node).items() if act.startswith("picture:")]
    assert max(len(a) for a in picture_paths) == 4
    floor_paths = [a for a, act in every_address(canvas).items() if act.startswith("picture:make:")]
    assert max(len(a) for a in floor_paths) == 6


def test_make_make_all_drop_and_a_made_pieces_word_are_the_servers_and_the_rest_the_viewers():
    from apothecary.menu import carried_by

    for action in (
        "picture:make:view_1:0",
        "picture:make-all:view_1",
        "picture:drop",
        "picture:word:plate",
    ):
        assert carried_by(action).name == "SERVER", action
    for action in (
        "picture:add",
        "picture:add:@floor",
        "picture:pin:bench_top.png",
        "picture:draw:view_1",
        "picture:size",
        "picture:find:plain",
        "picture:find:stated:@floor",
        "picture:unpin",
        "picture:forget",
        "picture:more",
        "picture:views",
        "picture:purge",
        "camera:device:bench_cam",
        "camera:allow",
        "camera:live",
        "camera:still",
        "camera:take-picture",
        "camera:gather",
        "fit:@floor",
    ):
        assert carried_by(action).name == "VIEWER", action
    # A camera added or removed is a root structure added or taken away: the server's.
    for action in ("camera:add-here", "camera:add-here:@floor", "camera:remove"):
        assert carried_by(action).name == "SERVER", action
    # A picture whose name reads like a server verb is still only pinned.
    assert carried_by("picture:pin:make:3.png").name == "VIEWER"


def test_the_canvas_and_a_hosts_ring_offer_no_camera_allow_capture_or_place():
    """The canvas ring and a host's ring offer no camera Allow, Capture, Place, Unplace,
    Open, Add or Purge: a camera is a part, added above a host by its Camera › Add
    here, and Device › Allow and Take picture are on the camera's own ring."""
    rings = [
        resolve(Context(pointing=Pointing.CANVAS), _garage(), picture=_context()),
        resolve(
            Context(pointing=Pointing.NODE, targets=["workbench"]), _garage(), picture=_context()
        ),
    ]
    actions = set(every_action(rings))
    for gone in (
        "camera:capture",
        "camera:place",
        "camera:open",
        "camera:unplace",
        "camera:add",
        "camera:purge",
        "camera:allow",
    ):
        assert gone not in actions, gone


# --- carried by the server: the intent route's picture arms --------------------------


@pytest.fixture
def carried(world):
    """The views world (tests/conftest.py), with the bench's view pinned and sized:
    a client, and the view as the page has it."""
    from fastapi.testclient import TestClient
    from views_helpers import pin as _pin

    from apothecary.api import app

    client = TestClient(app)
    view = _pin(client, mm_across=1800)
    return client, view


def _told_about(view: dict):
    from apothecary.menu import PictureContext, Place, ShapeSeen, ViewSeen

    return PictureContext(
        here=Place(
            views=[
                ViewSeen(
                    id=view["id"],
                    picture=view["picture"],
                    finder=view["finder"],
                    sized=bool(view["mat"] and view["mat"]["width"]),
                    shapes=[
                        ShapeSeen(index=s["index"], word=s["word"], status=s["status"])
                        for s in view["shapes"]
                    ],
                )
            ],
            drawn=view["id"],
        )
    )


def _choose(client, ring: dict, address: str, targets, pointing="node") -> dict:
    """Walk a ring's JSON by address, then send the leaf as the page does."""
    options = ring["options"]
    option = None
    for digit in address:
        option = next(o for o in options if o["cell"] == int(digit))
        options = option.get("children") or []
    intent = {
        "action": option["action"],
        "option_id": option["id"],
        "address": address,
        "context": {"pointing": pointing, "targets": list(targets)},
    }
    return client.post("/menu/intent", json={"intent": intent, "site": "garage"})


def _address(ring: dict, action: str) -> str:
    def search(options, so_far):
        for o in options:
            here = f"{so_far}{o['cell']}"
            if o.get("action") == action:
                return here
            found = search(o.get("children") or [], here)
            if found:
                return found
        return None

    found = search(ring["options"], "")
    assert found, f"{action} is on no cell"
    return found


def test_a_shape_is_made_worded_and_dropped_through_the_ring_and_the_intent_route(carried):
    client, view = carried
    told = _told_about(view).model_dump(mode="json")
    ring = client.post(
        "/menu/resolve",
        json={
            "context": {"pointing": "node", "targets": ["workbench"]},
            "site": "garage",
            "picture": told,
        },
    ).json()
    make = _address(ring, f"picture:make:{view['id']}:1")
    assert make.startswith(_address(ring, f"picture:make-all:{view['id']}")[:2])
    answer = _choose(client, ring, make, ["workbench"])
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert body["carried_by"] == "the server carries it out" and body["address"] == make
    # What it made, then the steps after it: adjust it, then print it.
    piece, after = body["did"].split("made ", 1)[1].split(": ", 1)
    assert after == "Part › Edit adjusts it, and a printer's Machine prints it"
    assert piece in {s["name"] for s in body["site"]["structures"]}
    attached = client.get("/sites/garage/attached").json()
    assert attached["made"][piece]["shape_index"] == 1

    # The made piece's own ring: the route says it is made, whatever the page told.
    ring = client.post(
        "/menu/resolve",
        json={"context": {"pointing": "node", "targets": [piece]}, "site": "garage"},
    ).json()
    labels = [o["label"] for o in ring["options"]]
    assert "Camera" not in labels and labels[-2:] == ["Picture", "Part"]
    answer = _choose(client, ring, _address(ring, "picture:word:plate"), [piece])
    assert answer.status_code == 200, answer.text
    assert client.get("/sites/garage/attached").json()["made"][piece]["word"] == "plate"
    answer = _choose(client, ring, _address(ring, "picture:drop"), [piece])
    assert answer.status_code == 200, answer.text
    assert piece not in {s["name"] for s in answer.json()["site"]["structures"]}
    shapes = client.get("/sites/garage/attached").json()["views"][0]["shapes"]
    assert shapes[1]["status"] == "found"

    # Make all, from the same ring once more.
    ring = client.post(
        "/menu/resolve",
        json={
            "context": {"pointing": "node", "targets": ["workbench"]},
            "site": "garage",
            "picture": told,
        },
    ).json()
    answer = _choose(client, ring, _address(ring, f"picture:make-all:{view['id']}"), ["workbench"])
    assert answer.status_code == 200, answer.text
    did = answer.json()["did"]
    assert did.startswith("made 3 piece(s)")
    assert did.endswith("; Part › Edit adjusts each, and a printer's Machine prints it")


def test_the_route_tells_a_made_pieces_ring_of_the_printers_pinned_in_its_site(
    carried, fake_arduino_cli
):
    """What printers a made piece's Print offers is the server's to say: the printer
    above a board pinned in the site, and nothing once the board is unpinned."""
    client, view = carried
    made = client.post(f"/sites/garage/views/{view['id']}/make", json={"shape": 1})
    assert made.status_code == 200, made.text
    piece = made.json()["made"][0]
    board = "printer_1.frame_system.mainboard"

    def ring():
        answer = client.post(
            "/menu/resolve",
            json={"context": {"pointing": "node", "targets": [piece]}, "site": "garage"},
        )
        assert answer.status_code == 200, answer.text
        return answer.json()["options"]

    assert "Print" not in [o["label"] for o in ring()]
    pinned = client.put(f"/sites/garage/nodes/{board}/device", json={"identity": "/dev/ttyFAKE1"})
    assert pinned.is_success, pinned.text
    try:
        options = ring()
    finally:
        client.delete(f"/sites/garage/nodes/{board}/device")
    assert [o["label"] for o in options][-4:] == ["Picture", "Part", "Print", "Slice"]
    assert options[-2]["action"] == "print:piece:printer_1"
    assert options[-1]["action"] == "slice:piece:printer_1"
    assert not {"Print", "Slice"} & {o["label"] for o in ring()}


def test_a_devkits_ring_has_no_slice_while_a_printer_is_pinned(carried, fake_arduino_cli):
    """The server knows a board from its part (the boards library tags it): the
    devkit on the bench and the boards beside it are never sliced, while a part
    that is printed -- the footpedal -- is, once a printer is pinned."""
    client, _view = carried
    board = "printer_1.frame_system.mainboard"

    def labels(path):
        answer = client.post(
            "/menu/resolve",
            json={"context": {"pointing": "node", "targets": [path]}, "site": "garage"},
        )
        assert answer.status_code == 200, answer.text
        return [o["label"] for o in answer.json()["options"]]

    pinned = client.put(f"/sites/garage/nodes/{board}/device", json={"identity": "/dev/ttyFAKE1"})
    assert pinned.is_success, pinned.text
    try:
        assert "Slice" in labels("footpedal")
        for path in ("esp32_blink", "arduino_uno", "raspberry_pi_4", "teensy_40"):
            assert "Slice" not in labels(path), path
    finally:
        client.delete(f"/sites/garage/nodes/{board}/device")


def test_a_carried_picture_intent_is_refused_with_its_reason_and_never_a_500(carried):
    client, view = carried

    def send(action, targets=("workbench",), site="garage"):
        intent = {
            "action": action,
            "option_id": action,
            "context": {"pointing": "node", "targets": list(targets)},
        }
        body = {"intent": intent}
        if site:
            body["site"] = site
        return client.post("/menu/intent", json=body)

    from views_helpers import pin as _pin

    unsized = _pin(client)
    cases = {
        "picture:make": 400,
        "picture:make:": 400,
        f"picture:make:{view['id']}:x": 400,
        f"picture:make:{view['id']}:9": 404,
        "picture:make:view_nowhere:0": 404,
        f"picture:make:{unsized['id']}:0": 409,
        "picture:make-all": 400,
        "picture:make-all:view_nowhere": 404,
        "picture:drop": 404,
        "picture:word": 400,
        "picture:word:no_such_word": 404,
    }
    for action, status in cases.items():
        answer = send(action)
        assert answer.status_code == status, (action, answer.status_code, answer.text)
    made = send(f"picture:make:{view['id']}:0").json()["did"].split("made ", 1)[1].split(":")[0]
    assert send(f"picture:make:{view['id']}:0").status_code == 409  # already made
    assert send("picture:word:no_such_word", targets=[made]).status_code == 422
    assert send("picture:drop", site=None).status_code == 400
    assert send("picture:drop", site="no_such_site").status_code == 404


def _panels_machine(can=None) -> dict:
    """Panels › Machine and Panels › Tools › Deck of the canvas ring on garage, told
    ``can``: each act under them by its action, the Loops' and the Deck's rings walked."""
    root = resolve(Context(pointing=Pointing.CANVAS), _garage(), can=can)
    found = {}

    def leaves(options):
        for option in options:
            if option.children:
                leaves(option.children)
            else:
                found[option.action] = option

    for cell in ("panels:machine", "panels:deck"):
        leaves(walk(root, address_of(root, cell)).children)
    return found


def test_panels_machine_greys_the_loops_and_the_knobs_by_the_answers_the_page_is_told():
    """Told beside the canvas ring's context what the page knows would be refused now --
    the open Machine's port's answer for the heater loops, the deck's for the knobs -- each
    act of Panels › Machine and Panels › Tools › Deck the answers refuse is greyed with its
    words, as the Loops and Deck windows grey its button; told nothing, nothing is, and no
    cell moves."""
    nothing = "no printer's Machine is open: Loops works on the printer whose Machine is open"
    idle = "the knobs are not started on SIMDECK0"
    can = {
        **{verb: _refused(nothing, "offline") for verb in ("tune.read", "tune.start", "tune.set")},
        "tune.cancel": {"ok": True},
        "knobs.start": {"ok": True},
        "knobs.stop": {"ok": True},
        "knobs.machine": _refused(idle, "idle"),
        "knobs.step": _refused(idle, "idle"),
        "knobs.screen": _refused(idle, "idle"),
        "here": _refused(idle, "idle"),
    }
    told = _panels_machine(can)
    for action in ("loops:read", "loops:start", "loops:set"):
        assert (told[action].enabled, told[action].why) == (False, nothing), action
    assert told["loops:cancel"].enabled
    greyed = sorted(a for a, o in told.items() if a.startswith("deck:") and not o.enabled)
    assert greyed and all(told[a].why == idle for a in greyed)
    assert {"deck:here", "deck:step:1", "deck:screen:status"} <= set(greyed)
    assert any(a.startswith("deck:machine:") for a in greyed)
    # Off, the knobs' On / off is their start, which the deck would take.
    assert told["deck:knobs"].enabled
    # The window, the pad, the Deck window and the loops' own choices: nothing stands in
    # their way.
    for action in ("panel:toggle:machine", "panel:pad", "panel:toggle:deck", "panel:toggle:loops"):
        assert told[action].enabled
    assert all(o.enabled for a, o in told.items() if a.startswith(("loops:loop:", "loops:rule:")))
    # Running, On / off is their stop: refused for its own reason, not the start's.
    running = {**can, "knobs.machine": {"ok": True}, "knobs.stop": _refused("deck lost", "offline")}
    assert _panels_machine(running)["deck:knobs"].why == "deck lost"
    # Told nothing, nothing is greyed, and every address is as it was.
    assert all(o.enabled for o in _panels_machine().values())
    root = resolve(Context(pointing=Pointing.CANVAS), _garage())
    assert every_address(resolve(Context(pointing=Pointing.CANVAS), _garage(), can=can)) == (
        every_address(root)
    )


def test_the_stream_decks_ring_opens_the_deck_window_where_a_device_would_stand():
    """A Stream Deck + is told to its ring by the server (tagged ``streamdeck``): its Deck
    opens the Deck window, as Open Deck in its Selected does, after every cell the piece
    has, so none of them moves, and only where the ring has room; no other part has one."""
    from apothecary.menu import PartSeen
    from apothecary.routes.menu import _part_seen

    assert _part_seen("garage", "stream_deck").deck is True
    assert _part_seen("garage", "whiteboard").deck is False
    context = Context(pointing=Pointing.NODE, targets=["stream_deck"])
    told = PictureContext(part=PartSeen(editable=False, deck=True))
    ring = resolve(context, _garage(), picture=told)
    plain = resolve(context, _garage(), picture=PictureContext(part=PartSeen(editable=False)))
    deck = ring.options[-1]
    assert (deck.label, deck.action, deck.group) == ("Deck", "panel:toggle:deck", "Tools")
    assert [(o.label, o.cell) for o in ring.options[:-1]] == [
        (o.label, o.cell) for o in plain.options
    ]
    assert carried_by("panel:toggle:deck").name == "VIEWER"
    # A ring already full -- the deck on the garage's floor is a host, with Camera, Picture
    # and Slice -- takes no ninth: with a board pinned to it, Device keeps its seat.
    full = PictureContext(part=PartSeen(editable=False, deck=True), printers=["printer_1"])
    pinned = resolve(context, _garage(), picture=full, device=PRINTER)
    assert len(pinned.options) <= 8 and "Device" in [o.label for o in pinned.options]


def test_every_part_with_presets_has_a_ring_that_builds():
    """Part › Presets on each registered part with presets, through the route the page
    asks: each cell's label fits, the part's own label where its name is longer. A
    preset named past a cell's label once made hose_adapter's ring a 500."""
    from fastapi.testclient import TestClient

    from apothecary.api import app
    from apothecary.menu import LONGEST_LABEL
    from apothecary.projects.parts.base import RING_LABEL
    from apothecary.projects.parts.skeleton import ROOT
    from apothecary.projects.registry import load_parts
    from apothecary.site_names import UNIVERSE

    assert RING_LABEL == LONGEST_LABEL
    client = TestClient(app)
    with_presets = [part for _item, part in load_parts(ROOT).parts if part.presets]
    assert {"dust_port", "hose_adapter"} <= {p.name for p in with_presets}
    for part in with_presets:
        r = client.post(
            "/menu/resolve",
            json={"context": {"pointing": "node", "targets": [part.name]}, "site": UNIVERSE},
        )
        assert r.status_code == 200, (part.name, r.text[:300])
    from apothecary.routes.menu import _part_seen

    adapter = _part_seen("apothecary", "hose_adapter")
    assert adapter.preset_labels == {"stepped_40_32_25": "40 → 32/25", "plain_40_32": "40 → 32"}


def test_a_preset_named_past_a_cell_s_label_is_refused_when_its_part_loads():
    import pytest as _pytest

    from apothecary.projects.parts.base import Preset
    from apothecary.projects.parts.hose_adapter import DEFAULT as ADAPTER

    with _pytest.raises(ValueError, match="give it a label that says it in 12 or fewer"):
        ADAPTER.model_copy().model_validate(
            {**ADAPTER.__dict__, "presets": {"stepped_40_32_25": Preset(params={})}}
        )
