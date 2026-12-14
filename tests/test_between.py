"""What changed between two pieces (apothecary/between.py), read from two kept files:
the files against each other with their comments left out, and what a start holds hot
while it waits. The comparison of two drawers whole is in tests/test_cabinet.py."""

from __future__ import annotations

from apothecary import between

START = """M140 S{bed} ; set final bed temp
M104 S150 ; standby
G28 ; home
G1 X2 Y10 F3000
{early}M190 S{bed} ; wait for the bed
G29 V3 ; probe
{late}M109 S220 ; wait for the nozzle
G1 Y140 E10 F1500 ; prime
"""
LAYERS = """;LAYER_CHANGE
;Z:0.2
G1 F1800
G1 X10 Y10 E.5
G1 X20 Y10 E.5 ; a comment
G1 F2100
G1 X20 Y20 E{more}
;LAYER_CHANGE
;Z:0.3
M106 S255
G1 X10 Y20 E.5
M104 S0
"""


def _file(bed: int = 60, early: bool = True, more: str = ".25") -> str:
    hot = "M104 S220 ; set final nozzle temp\n"
    start = START.format(bed=bed, early=hot if early else "", late="" if early else hot)
    return start + LAYERS.format(more=more)


def test_a_file_is_read_for_its_layers_its_start_and_what_its_first_layer_asks():
    read = between.read_file(_file())
    assert read.layers == 2
    assert read.start[0] == "M140 S60" and "G29 V3" in read.start
    assert read.temps == ["M140 S60", "M104 S150", "M104 S220", "M190 S60", "M109 S220", "M104 S0"]
    assert read.fan == ["M106 S255"]
    # Feed rates are modal: each first-layer move that pushes plastic at the rate in force.
    assert read.feeds_first == {"1800": 2, "2100": 1}
    # The prime pushes plastic before the first layer, and is not the first layer's.
    assert (read.plastic_first, read.plastic) == (1.25, 11.75)


def test_two_files_that_differ_in_their_comments_alone_are_the_same():
    a = between.read_file(_file())
    b = between.read_file(_file().replace("; a comment", "; another") + "; generated later\n")
    files = between.files_between(b, a)
    assert files.same and files.differ == 0 and files.kinds == []


def test_what_differs_between_two_files_is_said_by_kind():
    was = between.read_file(_file())
    now = between.read_file(_file(bed=65, more=".5"))
    files = between.files_between(now, was)
    assert not files.same
    kinds = {k.kind: (k.before, k.after) for k in files.kinds}
    assert kinds["temperatures"] == ("M140 S60; M190 S60", "M140 S65; M190 S65")
    assert kinds["the first layer's plastic"] == ("1.25 mm of filament", "1.5 mm of filament")
    assert kinds["plastic"] == ("11.75 mm of filament", "12 mm of filament")
    # The start's other lines, the layers, the fan and the feed rates are the same.
    assert set(kinds) == {"temperatures", "the first layer's plastic", "plastic"}
    assert files.differ == 6


def test_a_start_that_heats_the_nozzle_before_it_waits_is_said_and_one_that_does_not_is_not():
    hot = between.hot_wait(between.read_file(_file(early=True)).start)
    assert (hot.nozzle, hot.through) == (220.0, ["the bed's wait", "the probe"])
    # The nozzle standing by through the wait and the probe, heated after: nothing held.
    assert between.hot_wait(between.read_file(_file(early=False)).start) is None
    # With no probe, the bed's wait alone.
    alone = [c for c in between.read_file(_file()).start if not c.startswith("G29")]
    assert between.hot_wait(alone).through == ["the bed's wait"]


def test_a_start_whose_lines_are_in_another_order_is_said_by_where_they_part():
    """The nozzle's heat moved from before the bed's wait to after the probe: the same
    temperature lines, in another order. That is said as an order, with the lines where
    the two files first part, and never as each having nothing of its own."""
    was = between.read_file(_file(early=True))
    now = between.read_file(_file(early=False))
    files = between.files_between(now, was)
    assert not files.same and files.differ == 0
    (kind,) = files.kinds
    assert kind.kind == "the order of the start"
    assert kind.before == "M104 S220; M190 S60; G29 V3"
    assert kind.after == "M190 S60; G29 V3; M104 S220"
