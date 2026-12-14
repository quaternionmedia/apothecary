"""What a look at a printed piece changes (apothecary/print_faults.py): one setting for
the worst fault seen, kept stepping while the fault shrinks, put back and the next
lever tried when it does not, and nothing while the piece read was sliced before the
last change."""

from __future__ import annotations

import pytest

from apothecary import print_faults as pf

# What a slice of Creality Generic PLA on the Ender-3 0.4 nozzle used, as its record says.
USED = {
    "filament_retraction_length": None,  # nil: the machine's retraction_length stands
    "retraction_length": 4.0,
    "nozzle_temperature": 220.0,
    "nozzle_temperature_initial_layer": 220.0,
    "nozzle_temperature_range_low": 190.0,
    "nozzle_temperature_range_high": 230.0,
    "cool_plate_temp": 60.0,
    "cool_plate_temp_initial_layer": 60.0,
    "travel_speed": 150.0,
    "brim_width": 0.0,
    "close_fan_the_first_x_layers": 1.0,
    "filament_flow_ratio": 0.98,
    "filament_max_volumetric_speed": 12.0,
    "slow_down_layer_time": 8.0,
    "fan_max_speed": 100.0,
    "outer_wall_speed": 40.0,
    "initial_layer_speed": 30.0,
    "first_layer_flow_ratio": 1.0,
}


def _stepped(look, fault, key, before, after, severity, back=False):
    return pf.Stepped(look, fault, key, before, after, severity, back)


def test_every_fault_says_what_it_looks_like_and_what_else_to_look_at():
    assert [f.id for f in pf.FAULTS][:3] == ["stringing", "first_layer", "warping"]
    for f in pf.FAULTS:
        assert f.name and f.looks_like and f.otherwise
        for lv in f.levers:
            assert lv.least < lv.most and lv.step and lv.why
            assert lv.kind in ("filament", "process", "machine")
    # Every setting a lever moves or reads is one a slice records.
    assert "retraction_length" in pf.READ_KEYS and "nozzle_temperature_range_high" in pf.READ_KEYS


def test_a_fault_never_stepped_takes_its_first_lever_one_step():
    d = pf.next_step({"stringing": 2}, USED, [])
    (move,) = d.moves
    # The filament's retraction says nil: it stands at the machine's 4 mm.
    assert (move.key, move.used, move.new, move.back) == (
        "filament_retraction_length",
        4.0,
        4.5,
        False,
    )
    assert move.why.startswith("Stringing (clear): more filament drawn back")


def test_the_worst_fault_is_changed_and_only_one():
    d = pf.next_step({"stringing": 1, "warping": 3, "ringing": 3}, USED, [])
    assert [m.key for m in d.moves] == ["cool_plate_temp"]  # warping: worst, and listed first


def test_nothing_seen_changes_nothing():
    d = pf.next_step({"stringing": 0}, USED, [])
    assert d.moves == [] and d.said == ["nothing seen: no change"]


def test_a_fault_that_shrank_after_a_step_takes_the_same_lever_again():
    past = [
        pf.Past(
            "look-1",
            {"stringing": 2},
            [_stepped("look-1", "stringing", "filament_retraction_length", 4.0, 4.5, 2)],
        )
    ]
    d = pf.next_step({"stringing": 1}, {**USED, "filament_retraction_length": 4.5}, past)
    (move,) = d.moves
    assert (move.key, move.used, move.new) == ("filament_retraction_length", 4.5, 5.0)
    assert "it governs it" in d.said[0]


def test_a_fault_that_did_not_move_puts_its_lever_back_and_tries_the_next():
    past = [
        pf.Past(
            "look-1",
            {"stringing": 2},
            [_stepped("look-1", "stringing", "filament_retraction_length", 4.0, 4.5, 2)],
        )
    ]
    d = pf.next_step({"stringing": 2}, {**USED, "filament_retraction_length": 4.5}, past)
    back, nxt = d.moves
    assert (back.key, back.new, back.back) == ("filament_retraction_length", 4.0, True)
    assert "does not govern it here" in back.why
    assert (nxt.key, nxt.used, nxt.new, nxt.back) == ("nozzle_temperature", 220.0, 215.0, False)


def test_a_lever_put_back_is_not_tried_again():
    past = [
        pf.Past(
            "look-1",
            {"stringing": 2},
            [_stepped("look-1", "stringing", "filament_retraction_length", 4.0, 4.5, 2)],
        ),
        pf.Past(
            "look-2",
            {"stringing": 2},
            [
                _stepped(
                    "look-2", "stringing", "filament_retraction_length", 4.5, 4.0, 2, back=True
                ),
                _stepped("look-2", "stringing", "nozzle_temperature", 220.0, 215.0, 2),
            ],
        ),
    ]
    used = {**USED, "filament_retraction_length": 4.0, "nozzle_temperature": 215.0}
    d = pf.next_step({"stringing": 2}, used, past)
    back, nxt = d.moves
    assert (back.key, back.new) == ("nozzle_temperature", 220.0)
    assert nxt.key == "travel_speed" and nxt.new == 170.0


def test_a_piece_sliced_before_the_last_change_changes_nothing():
    past = [
        pf.Past(
            "look-1",
            {"stringing": 2},
            [_stepped("look-1", "stringing", "filament_retraction_length", 4.0, 4.5, 2)],
        )
    ]
    d = pf.next_step({"stringing": 2, "warping": 3}, USED, past)
    assert d.moves == []
    assert d.said == [
        "this piece was sliced with filament_retraction_length 4 mm, not 4.5 mm as look-1 "
        "set it: print one sliced since, to see what that change did"
    ]


def test_a_temperature_stays_inside_the_filaments_own_range():
    hot = {**USED, "nozzle_temperature": 230.0}
    past = [
        pf.Past(
            "look-1",
            {"under_extrusion": 2},
            [_stepped("look-1", "under_extrusion", "filament_flow_ratio", 0.98, 1.0, 2)],
        )
    ]
    d = pf.next_step({"under_extrusion": 2}, {**hot, "filament_flow_ratio": 1.0}, past)
    # The flow did not govern it: put back; the temperature is at the range's top, so the
    # third lever is stepped.
    assert [(m.key, m.new) for m in d.moves] == [
        ("filament_flow_ratio", 0.98),
        ("filament_max_volumetric_speed", 10.0),
    ]
    assert "nozzle_temperature is at its limit, 230 °C" in " ".join(d.said)


def test_a_step_never_moves_against_its_lever():
    # PLA's range tops out at 230 °C: a nozzle at 235 has no hotter step, and clamping
    # into the range would cool it under a lever that says hotter.
    past = [
        pf.Past(
            "look-1",
            {"under_extrusion": 2},
            [_stepped("look-1", "under_extrusion", "filament_flow_ratio", 0.98, 1.0, 2)],
        )
    ]
    over = {**USED, "nozzle_temperature": 235.0, "filament_flow_ratio": 1.0}
    d = pf.next_step({"under_extrusion": 2}, over, past)
    assert [(m.key, m.new) for m in d.moves] == [
        ("filament_flow_ratio", 0.98),
        ("filament_max_volumetric_speed", 10.0),
    ]
    assert "nozzle_temperature is past its limit, 235 °C" in " ".join(d.said)
    # A cooling lever below the range's bottom is past its limit too, not warmed into it.
    cooler = pf.lever("stringing", "nozzle_temperature")
    assert cooler.step < 0
    assert cooler.step_from(185.0, USED) is None
    assert cooler.step_from(230.0, USED) == 225.0
    # A part step up to the limit is still a step its way.
    hotter = pf.lever("under_extrusion", "nozzle_temperature")
    assert hotter.step_from(228.0, USED) == 230.0
    assert hotter.step_from(230.0, USED) is None


def test_a_fault_with_every_lever_spent_says_what_to_look_at():
    past = [
        pf.Past(
            "look-1",
            {"ringing": 2},
            [_stepped("look-1", "ringing", "outer_wall_speed", 40.0, 30.0, 2)],
        )
    ]
    d = pf.next_step({"ringing": 3}, {**USED, "outer_wall_speed": 30.0}, past)
    (back,) = d.moves
    assert back.back and back.new == 40.0
    assert "no lever left" in d.said[-1] and "a loose belt or wheel" in d.said[-1]


def test_a_first_layer_that_does_not_hold_is_the_first_layer_s_own_before_the_bed_s():
    """The first layer's speed, then its flow, then the bed's temperature: each put back
    when the fault stays, and the next one stepped in the same look."""
    assert [lv.key for lv in pf.fault("first_layer").levers] == [
        "initial_layer_speed",
        "first_layer_flow_ratio",
        "cool_plate_temp_initial_layer",
        "nozzle_temperature_initial_layer",
    ]
    d = pf.next_step({"first_layer": 3}, USED, [])
    (slower,) = d.moves
    assert (slower.key, slower.used, slower.new) == ("initial_layer_speed", 30.0, 25.0)
    # No better at 25: the speed is put back, and the flow is stepped.
    stepped = _stepped("look-1", "first_layer", "initial_layer_speed", 30, 25, 3)
    past = [pf.Past("look-1", {"first_layer": 3}, [stepped])]
    d = pf.next_step({"first_layer": 3}, {**USED, "initial_layer_speed": 25.0}, past)
    back, fuller = d.moves
    assert (back.key, back.new, back.back) == ("initial_layer_speed", 30.0, True)
    assert (fuller.key, fuller.used, fuller.new) == ("first_layer_flow_ratio", 1.0, 1.05)


def test_with_no_first_layer_offset_kept_a_first_layer_fault_moves_no_setting():
    """The nozzle's height comes first: a look that sees the first layer not hold, on a
    slice that took no kept offset, changes nothing and says to find one. With one kept,
    or where it is not known, or where another fault is worse, the levers are stepped."""
    d = pf.next_step({"first_layer": 3, "under_extrusion": 3}, USED, [], offset_kept=False)
    assert d.moves == [] and d.said == [pf.OFFSET_FIRST]
    assert "first_layer_square" in pf.OFFSET_FIRST
    for kept in (True, None):
        (m,) = pf.next_step({"first_layer": 3}, USED, [], offset_kept=kept).moves
        assert m.key == "initial_layer_speed"
    (m,) = pf.next_step({"first_layer": 1, "stringing": 3}, USED, [], offset_kept=False).moves
    assert m.fault == "stringing"


def test_a_look_at_a_print_that_stopped_on_its_first_layer_steps_the_first_layer_s_own():
    """Too little plastic seen on layer 1 steps nothing: its levers act on every layer,
    and are left for a piece that got past it. A first layer that does not hold steps
    its own. On a whole piece every lever is open, as before."""
    d = pf.next_step({"under_extrusion": 3}, USED, [], first_layer_only=True)
    assert d.moves == []
    assert "filament_flow_ratio, nozzle_temperature, filament_max_volumetric_speed" in d.said[0]
    assert "are left for a piece that got past it" in d.said[0]
    d = pf.next_step({"first_layer": 3, "under_extrusion": 3}, USED, [], True, True)
    assert [m.key for m in d.moves] == ["initial_layer_speed"]
    (m,) = pf.next_step({"under_extrusion": 3}, USED, []).moves
    assert m.key == "filament_flow_ratio"
    assert [lv.key for f in pf.FAULTS for lv in f.levers if lv.first_layer] == [
        "initial_layer_speed",
        "first_layer_flow_ratio",
        "cool_plate_temp_initial_layer",
        "nozzle_temperature_initial_layer",
    ]


def test_a_piece_sliced_before_an_undo_is_still_read_for_what_it_shows():
    """A look undone put its lever back. A piece sliced while the lever was still
    stepped is read all the same: nothing is waiting to be judged by it, the lever is
    ruled out, and with no offset kept the nozzle's height is said first."""
    undone = pf.Past(
        "look-1",
        {"first_layer": 3},
        [_stepped("look-1", "first_layer", "cool_plate_temp_initial_layer", 65, 60, 3, back=True)],
    )
    sliced_at_65 = {**USED, "cool_plate_temp_initial_layer": 65.0}
    d = pf.next_step({"first_layer": 3, "under_extrusion": 3}, sliced_at_65, [undone], False)
    assert d.moves == [] and d.said == [pf.OFFSET_FIRST]
    (m,) = pf.next_step({"first_layer": 3}, sliced_at_65, [undone], offset_kept=True).moves
    assert m.key == "initial_layer_speed"
    # The offset comes first even where a step is waiting to be read.
    stepped = pf.Past("look-1", {"first_layer": 3}, [_stepped("look-1", "first_layer", "initial_layer_speed", 30, 25, 3)])
    d = pf.next_step({"first_layer": 3}, USED, [stepped], offset_kept=False)
    assert d.said == [pf.OFFSET_FIRST]


@pytest.mark.parametrize("fault_id", [f.id for f in pf.FAULTS])
def test_each_fault_seen_bad_on_a_fresh_slice_steps_its_first_lever(fault_id):
    d = pf.next_step({fault_id: 3}, USED, [])
    first = pf.fault(fault_id).levers[0]
    assert [m.key for m in d.moves] == [first.key]
    (m,) = d.moves
    assert m.new == pytest.approx(first.clamp(pf.value_of(first, USED) + first.step, USED))
