"""A board's circuit, its readings and its diagnosis, on a small board made for the test.

The board has a 12 V input, a regulator making 5 V, a socket with both on it and a
serial cable. Three ways it fails are written: the regulator dead, the socket's signal
pin burnt, the cable's chip dead.
"""

from __future__ import annotations

import copy
import json
from datetime import datetime, timedelta, timezone

import pytest
from circuit_helpers import SILK, board

from apothecary.circuits import diagnosis, readings, record, seam
from apothecary.circuits.models import Circuit


@pytest.fixture
def toy() -> Circuit:
    return Circuit.model_validate(board())


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    return tmp_path / "state"


def refused(change) -> str:
    data = board()
    change(data)
    with pytest.raises(ValueError) as exc:
        Circuit.model_validate(data)
    return str(exc.value)


# --- the record holds together ------------------------------------------------


def test_a_place_is_a_test_point_or_a_connector_s_pin_by_number_or_name(toy):
    assert toy.place("IN+") == ("IN+", "12V")
    assert toy.place("J1.2") == ("J1.2", "GND")
    assert toy.place("J1.gnd") == ("J1.2", "GND")
    assert toy.place("J1.9") is None
    assert toy.place("J9.1") is None


def test_a_pin_on_a_net_the_record_has_not_is_refused():
    def change(data):
        data["connectors"][0]["pins"][0]["net"] = "24V"

    assert "J1.1 is on 24V, which is no net here" in refused(change)


def test_pins_are_numbered_from_one_without_a_gap():
    def change(data):
        data["connectors"][0]["pins"][2]["number"] = 5

    assert "J1's pins are not numbered 1 to 3" in refused(change)


def test_a_check_s_ranges_may_not_both_cover_a_number():
    def change(data):
        data["checks"][1]["outcomes"][1]["most"] = 5.0

    assert "rail-5v's low and good both cover 4.75" in refused(change)


def test_a_measured_check_is_taken_between_two_places():
    def change(data):
        data["checks"][1]["between"] = ["U1 tab"]

    assert "rail-5v is a voltage and is taken between two places" in refused(change)


def test_a_mode_may_not_allow_an_outcome_its_check_cannot_show():
    def change(data):
        data["modes"][0]["allows"]["rail-5v"] = ["absent"]

    assert "regulator allows rail-5v to show absent, which it cannot" in refused(change)


def test_a_mode_affects_only_what_is_on_the_board():
    def change(data):
        data["modes"][0]["affects"] = ["U9"]

    assert "regulator affects U9, which is nothing here" in refused(change)


def test_a_check_may_not_need_an_outcome_that_is_not_one():
    def change(data):
        data["checks"][3]["needs"] = {"rail-5v": ["fine"]}

    assert "cable needs rail-5v to show fine, which it cannot" in refused(change)


# --- a part's record, read from beside the part -------------------------------


def test_a_part_s_circuit_is_read_from_beside_the_part(tmp_path):
    folder = tmp_path / "parts" / "toy_board"
    folder.mkdir(parents=True)
    (folder / "circuit.json").write_text(json.dumps(board()), encoding="utf-8")
    assert record.parts(tmp_path) == ["toy_board"]
    assert record.of("toy_board", tmp_path).board.name == "TOY-1"


def test_a_part_with_no_circuit_says_which_parts_have_one(tmp_path):
    (tmp_path / "parts" / "toy_board").mkdir(parents=True)
    (tmp_path / "parts" / "toy_board" / "circuit.json").write_text(json.dumps(board()))
    with pytest.raises(record.Refused, match=r"bolt has no circuit kept \(toy_board\)"):
        record.of("bolt", tmp_path)


def test_a_record_that_does_not_hold_together_is_refused_with_its_file(tmp_path):
    data = board()
    data["points"][0]["net"] = "9V"
    folder = tmp_path / "parts" / "toy_board"
    folder.mkdir(parents=True)
    (folder / "circuit.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(record.Refused, match="toy_board/circuit.json: IN\\+ is on 9V"):
        record.of("toy_board", tmp_path)


def test_a_record_kept_under_another_part_s_name_is_refused(tmp_path):
    folder = tmp_path / "parts" / "other"
    folder.mkdir(parents=True)
    (folder / "circuit.json").write_text(json.dumps(board()), encoding="utf-8")
    with pytest.raises(record.Refused, match="says it is toy_board's"):
        record.of("other", tmp_path)


# --- readings -----------------------------------------------------------------


def test_a_number_is_read_as_the_outcome_whose_range_holds_it(toy, state):
    assert readings.take(toy, "bench", "rail-5v", "4.9").outcome == "good"
    assert readings.take(toy, "bench", "rail-5v", 0).outcome == "missing"
    assert readings.take(toy, "bench", "rail-5v", "5.25").outcome == "high"
    assert readings.take(toy, "bench", "rail-5v", 4.75).outcome == "good"


def test_an_outcome_may_be_said_by_its_name(toy, state):
    reading = readings.take(toy, "bench", "pin-order", "Joined", note="beeped")
    assert (reading.outcome, reading.value, reading.note) == ("joined", None, "beeped")
    assert reading.said(toy.check("pin-order")) == "pin-order: joined (beeped)"


def test_a_word_that_is_no_outcome_is_refused_with_the_outcomes(toy, state):
    with pytest.raises(readings.Refused, match="signal-pin shows one of: clean, burnt"):
        readings.take(toy, "bench", "signal-pin", "scorched")
    with pytest.raises(readings.Refused, match="rail-5v is read in V, or as one of: missing"):
        readings.take(toy, "bench", "rail-5v", "plenty")
    assert readings.taken("bench") == []


def test_a_check_the_circuit_has_not_is_refused(toy, state):
    with pytest.raises(readings.Refused, match="toy_board's circuit has no check rail-3v"):
        readings.take(toy, "bench", "rail-3v", 3.3)


def test_readings_are_kept_under_their_board_and_the_newest_counts(toy, state):
    first = readings.take(toy, "bench", "rail-5v", 2.0)
    second = readings.take(toy, "bench", "rail-5v", 5.0)
    readings.take(toy, "spare", "rail-5v", 0)
    assert [r.id for r in readings.taken("bench")] == [first.id, second.id]
    assert readings.current(readings.taken("bench"))["rail-5v"].outcome == "good"
    assert readings.subjects() == ["bench", "spare"]
    assert (state / "circuits" / "bench.json").is_file()


def test_a_reading_undone_is_kept_and_counts_for_nothing(toy, state):
    readings.take(toy, "bench", "rail-5v", 2.0)
    wrong = readings.take(toy, "bench", "rail-5v", 50)
    readings.undo("bench", wrong.id)
    assert [r.undone for r in readings.taken("bench")] == [False, True]
    assert readings.current(readings.taken("bench"))["rail-5v"].outcome == "low"
    with pytest.raises(readings.Refused, match="bench has no reading r9"):
        readings.undo("bench", "r9")


def test_a_board_s_readings_are_of_one_part_s_circuit(toy, state):
    readings.take(toy, "bench", "rail-5v", 5.0)
    other = Circuit.model_validate({**board(), "part": "other_board"})
    with pytest.raises(readings.Refused, match="taken against toy_board's circuit"):
        readings.take(other, "bench", "rail-5v", 5.0)


def test_a_board_s_name_is_held_to_what_a_file_may_be_called(toy, state):
    with pytest.raises(readings.Refused, match="is no name for a board"):
        readings.take(toy, "../elsewhere", "rail-5v", 5.0)


# --- the diagnosis ------------------------------------------------------------


def at(minutes: int) -> datetime:
    return datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc) + timedelta(minutes=minutes)


def test_with_nothing_read_every_mode_remains_and_a_power_off_check_is_first(toy):
    found = diagnosis.diagnose(toy, [])
    assert found.remain == ["regulator", "burnt-pin", "serial-chip"]
    assert found.ruled == []
    # rail-5v separates more, and is taken with the power on: the look comes first.
    assert (found.next.check, found.next.power) == ("signal-pin", "off")
    assert found.next.would == {"clean": ["burnt-pin"], "burnt": ["serial-chip"]}
    assert found.words[0] == "3 of 3 remain."
    assert found.words[1].startswith("Next, power off: signal-pin. Look at J1's third pin.")


def test_a_reading_rules_out_each_mode_that_does_not_allow_it(toy, state):
    readings.take(toy, "bench", "signal-pin", "clean", at=at(0))
    found = diagnosis.diagnose(toy, readings.taken("bench"))
    assert found.remain == ["regulator", "serial-chip"]
    assert [(r.mode, r.check, r.outcome) for r in found.ruled] == [
        ("burnt-pin", "signal-pin", "clean")
    ]
    assert "allows burnt" in found.ruled[0].words
    assert found.next.check == "rail-5v"


def test_a_mode_silent_about_a_check_is_left_by_any_reading_of_it(toy, state):
    readings.take(toy, "bench", "signal-pin", "burnt", at=at(0))
    found = diagnosis.diagnose(toy, readings.taken("bench"))
    # The regulator's mode says nothing of the pin.
    assert found.remain == ["regulator", "burnt-pin"]


def test_one_mode_left_says_its_fix_and_offers_nothing_more(toy, state):
    readings.take(toy, "bench", "signal-pin", "clean", at=at(0))
    readings.take(toy, "bench", "rail-5v", 5.0, at=at(1))
    found = diagnosis.diagnose(toy, readings.taken("bench"))
    assert found.remain == ["serial-chip"]
    assert found.next is None
    assert found.words == [
        "One remains: The serial chip is dead. Replace U2, or use another serial adapter."
    ]


def test_every_mode_ruled_out_is_said_as_none_of_them(toy, state):
    readings.take(toy, "bench", "signal-pin", "clean", at=at(0))
    readings.take(toy, "bench", "rail-5v", 9.0, at=at(1))
    found = diagnosis.diagnose(toy, readings.taken("bench"))
    assert found.remain == []
    assert "what is wrong is none of them" in found.words[0]


def test_a_check_that_needs_another_is_held_back_until_it_has_read_so(toy, state):
    data = board()
    # Without the look, only the cable separates the two modes that allow a good rail.
    data["checks"] = [c for c in data["checks"] if c["name"] != "signal-pin"]
    for mode in data["modes"]:
        mode["allows"].pop("signal-pin", None)
    data["modes"][1]["allows"]["cable"] = ["listed"]
    less = Circuit.model_validate(data)
    assert [h.check for h in diagnosis.diagnose(less, []).held] == ["cable"]
    assert diagnosis.diagnose(less, []).next.check == "rail-5v"

    readings.take(less, "bench", "rail-5v", 2.0, at=at(0))
    low = diagnosis.diagnose(less, readings.taken("bench"))
    assert low.remain == ["regulator", "burnt-pin"]
    assert low.next is None
    assert low.held[0].words == ("cable is not taken while rail-5v reads low: it waits for good")
    assert low.words[-1] == "Nothing more is offered until a check that is waited for is taken."

    readings.take(less, "bench", "rail-5v", 5.0, at=at(1))
    good = diagnosis.diagnose(less, readings.taken("bench"))
    assert good.remain == ["burnt-pin", "serial-chip"]
    assert (good.next.check, good.next.power, good.held) == ("cable", "cabled", [])


def test_a_check_only_waited_for_is_offered_in_place_of_the_one_that_waits(toy, state):
    data = board()
    data["checks"] = [c for c in data["checks"] if c["name"] != "signal-pin"]
    for mode in data["modes"]:
        mode["allows"].pop("signal-pin", None)
    data["modes"][1]["allows"]["cable"] = ["listed"]
    # The cable also waits for the socket's own pin to read safe, which no mode speaks of.
    data["checks"].append(
        {
            "name": "socket-volts",
            "kind": "voltage",
            "power": "on",
            "between": ["J1.1", "IN-"],
            "words": "Volts on the socket before a cable meets it.",
            "outcomes": [
                {"name": "safe", "words": "nothing a cable would mind", "most": 13},
                {"name": "over", "words": "more than the input", "least": 13},
            ],
        }
    )
    data["checks"][2]["needs"]["socket-volts"] = ["safe"]
    guarded = Circuit.model_validate(data)
    readings.take(guarded, "bench", "rail-5v", 5.0, at=at(0))
    found = diagnosis.diagnose(guarded, readings.taken("bench"))
    assert (found.next.check, found.next.would, found.next.waited_by) == (
        "socket-volts",
        {},
        ["cable"],
    )
    assert found.words[-1].startswith("Next, power on: socket-volts (cable waits for it).")
    readings.take(guarded, "bench", "socket-volts", 20, at=at(1))
    over = diagnosis.diagnose(guarded, readings.taken("bench"))
    assert over.next is None
    assert over.held[0].words == (
        "cable is not taken while socket-volts reads over: it waits for safe"
    )
    readings.take(guarded, "bench", "socket-volts", 12, at=at(2))
    assert diagnosis.diagnose(guarded, readings.taken("bench")).next.check == "cable"


def test_the_newest_reading_of_a_check_is_the_one_the_diagnosis_reads(toy, state):
    readings.take(toy, "bench", "rail-5v", 0, at=at(0))
    assert diagnosis.diagnose(toy, readings.taken("bench")).remain == ["regulator"]
    readings.take(toy, "bench", "rail-5v", 5.0, at=at(1))
    assert diagnosis.diagnose(toy, readings.taken("bench")).remain == [
        "burnt-pin",
        "serial-chip",
    ]


def test_a_reading_confirms_the_places_its_check_names(toy, state):
    assert diagnosis.diagnose(toy, []).confirmed == []
    readings.take(toy, "bench", "pin-order", "open", at=at(0))
    assert diagnosis.diagnose(toy, readings.taken("bench")).confirmed == []
    readings.take(toy, "bench", "pin-order", "joined", at=at(1))
    assert diagnosis.diagnose(toy, readings.taken("bench")).confirmed == ["J1.2"]


def test_a_check_that_separates_nothing_that_remains_is_not_offered(toy):
    # pin-order is allowed by no mode: it is never the next check.
    data = board()
    assert all("pin-order" not in m["allows"] for m in data["modes"])
    seen = set()
    taken: list = []
    found = diagnosis.diagnose(toy, taken)
    while found.next is not None and found.next.check not in seen:
        seen.add(found.next.check)
        found = diagnosis.diagnose(toy, taken)
    assert "pin-order" not in seen


# --- the seam -----------------------------------------------------------------


def test_the_seam_names_its_schema_and_every_relation_joins_two_of_its_nodes(toy, state):
    readings.take(toy, "bench", "pin-order", "joined", at=at(0))
    readings.take(toy, "bench", "signal-pin", "clean", at=at(1))
    document = seam.export(toy, readings.taken("bench"), subject="bench", at=at(2))
    assert (document["schema"], document["kind"]) == (1, "apothecary.circuit")
    assert (document["part"], document["board"], document["subject"]) == (
        "toy_board",
        "TOY-1",
        "bench",
    )
    assert document["generated_at"] == "2026-12-14T12:02:00+00:00"
    ids = [n["id"] for n in document["nodes"]]
    assert len(ids) == len(set(ids))
    for relation in document["relations"]:
        assert relation["source"] in ids and relation["target"] in ids, relation
    # It is JSON as it stands.
    assert json.loads(json.dumps(document)) == document


def test_the_seam_carries_the_board_each_kind_a_node(toy):
    document = seam.export(toy, at=at(0))
    kinds: dict = {}
    for node in document["nodes"]:
        kinds.setdefault(node["kind"], []).append(node["id"])
    assert {k: len(v) for k, v in kinds.items()} == {
        "board": 1,
        "net": 4,
        "connector": 1,
        "pin": 3,
        "component": 2,
        "point": 3,
        "check": 4,
        "mode": 3,
    }
    said = {(r["source"], r["kind"], r["target"]) for r in document["relations"]}
    assert ("board:TOY-1", "has", "connector:J1") in said
    assert ("connector:J1", "has", "pin:J1.3") in said
    assert ("pin:J1.3", "on", "net:SIG") in said
    assert ("component:U1", "joins", "net:5V") in said
    assert ("point:U1 tab", "on", "net:5V") in said
    assert ("check:rail-5v", "probes", "point:U1 tab") in said
    assert ("check:signal-pin", "probes", "pin:J1.3") in said
    assert ("check:cable", "needs", "check:rail-5v") in said
    assert ("mode:burnt-pin", "affects", "pin:J1.3") in said
    assert ("mode:regulator", "affects", "net:5V") in said
    assert ("mode:regulator", "allows", "check:rail-5v") in said


def test_the_seam_carries_each_fact_s_source_and_where_it_is(toy):
    nodes = {n["id"]: n for n in seam.export(toy, at=at(0))["nodes"]}
    assert nodes["pin:J1.2"]["source"]["how"] == "inferred"
    assert nodes["net:12V"]["source"] == SILK
    assert nodes["connector:J1"]["at"] == {"x": 50.0, "y": 5.0}
    assert "at" not in nodes["component:U2"]
    assert nodes["net:12V"]["volts"] == 12 and nodes["net:12V"]["side"] == "motor"


def test_the_seam_carries_the_readings_and_what_they_ruled_out(toy, state):
    readings.take(toy, "bench", "pin-order", "joined", at=at(0))
    readings.take(toy, "bench", "signal-pin", "burnt", at=at(1))
    readings.take(toy, "bench", "signal-pin", "clean", at=at(2))
    document = seam.export(toy, readings.taken("bench"), subject="bench", at=at(3))
    nodes = {n["id"]: n for n in document["nodes"]}
    said = {(r["source"], r["kind"], r["target"]) for r in document["relations"]}
    # The reading that counts is a node; the one it replaced is not.
    assert "reading:r3" in nodes and "reading:r2" not in nodes
    assert ("reading:r3", "of", "check:signal-pin") in said
    assert ("reading:r3", "rules_out", "mode:burnt-pin") in said
    assert nodes["mode:burnt-pin"]["state"] == "ruled_out"
    assert nodes["mode:regulator"]["state"] == "remains"
    assert nodes["check:signal-pin"]["read"] == "clean"
    assert nodes["check:rail-5v"]["read"] is None
    # A confirmed place says a reading is its source, and what it was before.
    assert ("reading:r1", "confirms", "pin:J1.2") in said
    assert nodes["pin:J1.2"]["source"]["how"] == "measured"
    assert nodes["pin:J1.2"]["source"]["was"]["how"] == "inferred"
    assert document["diagnosis"]["remain"] == ["regulator", "serial-chip"]
    assert document["diagnosis"]["next"]["check"] == "rail-5v"


def test_the_seam_of_one_circuit_and_readings_is_the_same_each_time(toy, state):
    readings.take(toy, "bench", "signal-pin", "clean", at=at(1))
    taken = readings.taken("bench")
    one = seam.export(toy, taken, subject="bench", at=at(2))
    two = seam.export(copy.deepcopy(toy), list(taken), subject="bench", at=at(2))
    assert one == two
