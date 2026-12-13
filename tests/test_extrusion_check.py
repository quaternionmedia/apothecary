"""A printer's extrusion check (apothecary/slicer/extrusion_check.py): what it fed of
what was asked and what its return after retractions showed, kept for the printer, and
the lines the check's two buttons send, which the control's allowlist lets through."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from apothecary.api import app
from apothecary.firmware import gcode
from apothecary.slicer import extrusion_check as ec

client = TestClient(app)
WHERE = {"site": "garage", "printer": "printer_1"}


@pytest.fixture(autouse=True)
def state(tmp_path, monkeypatch):
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))


def test_what_is_left_to_the_mark_says_what_was_fed():
    assert ec.kept("garage", "printer_1") is None
    assert ec.answer("garage", "printer_1")["checked"] is False
    assert ec.said(None).startswith("not checked: mark the filament 120 mm above")
    found = ec.keep("garage", "printer_1", left=21.0).kept
    assert (found.fed, round(found.share, 2), found.feeds) == (99.0, 0.99, True)
    assert ec.said(found) == ("fed 99 mm of 100 asked: what is asked; retraction not checked")
    short = ec.keep("garage", "printer_1", left=32.0).kept
    assert (short.fed, short.feeds) == (88.0, False)
    assert ec.said(short).startswith(
        "fed 88 mm of 100 asked, 12% short: every slice lays that much too little plastic."
    )
    assert "the board's steps for E (M92)" in ec.said(short)
    over = ec.keep("garage", "printer_1", left=12.0).kept
    assert "8% over" in ec.said(over) and "too much plastic" in ec.said(over)
    # Each check kept before is kept, the newest first.
    assert [k.left for k in ec.kept("garage", "printer_1").before] == [32.0, 21.0]


def test_what_the_return_showed_is_kept_with_the_feed_it_followed():
    with pytest.raises(ec.Refused, match="kept with a feed"):
        ec.keep("garage", "printer_1", retraction="steady")
    ec.keep("garage", "printer_1", left=20.0)
    seen = ec.keep("garage", "printer_1", retraction="hesitates").kept
    assert (seen.left, seen.retraction) == (20.0, "hesitates")
    assert "after retractions plastic waited or came thin" in ec.said(seen)
    answer = ec.answer("garage", "printer_1")
    assert (answer["feeds"], answer["sound"]) == (True, False)
    ec.keep("garage", "printer_1", retraction="steady")
    answer = ec.answer("garage", "printer_1")
    assert answer["sound"] is True
    assert (
        answer["said"]
        == "fed 100 mm of 100 asked: what is asked; after retractions plastic came at once"
    )
    # A feed measured again keeps what the return last showed.
    assert ec.keep("garage", "printer_1", left=19.0).kept.retraction == "steady"


@pytest.mark.parametrize(
    "given, match",
    [
        ({}, "nothing to keep"),
        ({"left": 130.0}, "between 0 and 120 mm"),
        ({"left": -20.0}, "between 0 and 120 mm"),
        ({"left": 20.0, "retraction": "fine"}, "steady or hesitates"),
    ],
)
def test_what_cannot_be_a_check_is_refused_and_nothing_kept(given, match):
    with pytest.raises(ec.Refused, match=match):
        ec.keep("garage", "printer_1", **given)
    assert ec.kept("garage", "printer_1") is None
    with pytest.raises(ec.Refused, match="no extrusion check can be kept"):
        ec.keep("../etc", "printer_1", left=20.0)


def test_the_lines_each_button_sends_pass_the_control_s_allowlist_and_no_more_does():
    """Extrude 100 mm is ten slow moves of 10 mm, each a line the control lets through.
    Retract and return is five retractions and returns of 4 mm at a slice's speeds, then
    10 mm fed slowly: its fast lines are no hand's to send, at any length, and are the
    firmware's own (tests/test_firmware_retract_check.py)."""
    assert ec.moves() == ["M83", *["G1 E10 F100"] * 10]
    assert ec.cycles() == ["M83", *["G1 E-4 F3600", "G1 E4 F2400"] * 5, "G1 E10 F100"]
    for line in ec.moves():
        assert gcode.normalise_control(line) == line
    for line in ("G1 E-4 F3600", "G1 E4 F2400", "G1 E10 F3600", "G1 E0.1 F301"):
        with pytest.raises((gcode.OutOfBounds, ValueError)):
            gcode.normalise_control(line)
    with pytest.raises(gcode.OutOfBounds, match="extrusion beyond 10 mm"):
        gcode.normalise_control("G1 E11 F100")


def test_the_routes_keep_and_answer_the_check():
    said = client.get("/slicer/extrusion", params=WHERE).json()
    assert said["checked"] is False and said["moves"][1] == "G1 E10 F100"
    kept = client.post("/slicer/extrusion", json={**WHERE, "left": 27.0})
    assert kept.status_code == 200, kept.text
    assert kept.json()["kept"]["fed"] == 93.0 and kept.json()["feeds"] is False
    assert "7% short" in kept.json()["said"]
    seen = client.post("/slicer/extrusion", json={**WHERE, "retraction": "steady"}).json()
    assert seen["kept"]["retraction"] == "steady" and seen["kept"]["left"] == 27.0
    bad = client.post("/slicer/extrusion", json={**WHERE, "left": 500})
    assert bad.status_code == 422 and "between 0 and 120 mm" in bad.json()["detail"]
