"""``/circuits``: a part's circuit and its map, a board's readings and what they say,
and the seam, as the page's Circuit window asks for them."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from apothecary.api import app
from apothecary.circuits import readings, record

ROUTER = "anolex_4060_evo_ultra_2"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    return TestClient(app)


def test_the_parts_with_a_circuit_and_the_boards_read_are_listed(client):
    listed = client.get("/circuits").json()
    assert {"part": ROUTER, "board": "A-X5.8.6"}.items() <= listed["parts"][0].items()
    assert listed["boards"] == []
    readings.take(record.of(ROUTER), "bench", "supply-short", 480)
    assert client.get("/circuits").json()["boards"] == [
        {"board": "bench", "part": ROUTER, "readings": 1}
    ]


def test_a_part_s_circuit_comes_with_its_map_and_the_diagnosis_of_nothing_read(client):
    found = client.get(f"/circuits/{ROUTER}").json()
    assert found["board"]["name"] == "A-X5.8.6"
    drawn = {t["name"]: t for t in found["map"]}
    assert drawn["A-CLM"] == {
        "kind": "connector",
        "name": "A-CLM",
        "at": {"x": 138.3, "y": 4.5},
        "side": "motor",
        "nets": ["24V", "A-DIR", "A-EN", "A-STP", "GND"],
        "pins": 5,
        "rows": 1,
        "how": "silkscreen",
        "number": 1,
    }
    # A thing's side is its nets': the processor's are the logic side's, a converter
    # between the two is across both, and a row of parts with no net named is unknown.
    assert drawn["ESP32"]["side"] == "logic"
    assert drawn["5V converter"]["side"] == "both"
    assert drawn["optocouplers"]["side"] == "unknown"
    assert drawn["USB shell"] == {
        "kind": "point",
        "name": "USB shell",
        "at": {"x": 5.6, "y": 73.0},
        "side": "logic",
        "nets": ["LGND"],
        "how": "inferred",
        "number": drawn["USB shell"]["number"],
    }
    # Numbered from 1 in the record's order, as the map and its list number them.
    assert [t["number"] for t in found["map"]] == list(range(1, len(found["map"]) + 1))
    # What a person turns the board by: a word for an edge, landmarks within the
    # outline, and where every place came from.
    assert found["board"]["edges"]["left"] == "USB end"
    assert found["board"]["placed"]["how"] == "inferred"
    for mark in found["board"]["landmarks"]:
        assert 0 <= mark["at"]["x"] <= found["board"]["wide"], mark
        assert 0 <= mark["at"]["y"] <= found["board"]["deep"], mark
    # Every thing drawn is within the board's outline.
    for thing in found["map"]:
        assert 0 <= thing["at"]["x"] <= found["board"]["wide"], thing
        assert 0 <= thing["at"]["y"] <= found["board"]["deep"], thing
    assert found["unread"]["remain"] == [m["name"] for m in found["modes"]]
    assert found["unread"]["next"]["power"] == "off"


def test_a_part_with_no_circuit_is_not_found(client):
    out = client.get("/circuits/bolt")
    assert (out.status_code, out.json()["detail"]) == (404, "bolt has no circuit kept")
    assert client.get("/circuits/bolt/boards/bench").status_code == 404


def test_a_board_s_readings_that_count_and_what_they_say(client):
    board = record.of(ROUTER)
    readings.take(board, "bench", "supply-short", 0.2)
    readings.take(board, "bench", "supply-short", 480)
    readings.take(board, "bench", "logic-load", 1200, note="the supply unplugged")
    out = client.get(f"/circuits/{ROUTER}/boards/bench").json()
    assert [(r["id"], r["said"]) for r in out["readings"]] == [
        ("r2", "supply-short: 480 Ω, clear"),
        ("r3", "logic-load: 1200 Ω, clear (the supply unplugged)"),
    ]
    assert out["diagnosis"]["remain"] == [
        "supply-spike",
        "logic-rail",
        "through-isolators",
        "usb-ground",
        "board-sound",
    ]
    assert [r["reading"] for r in out["diagnosis"]["ruled"]] == ["r2", "r3"]


def test_a_board_nothing_is_filed_under_answers_the_diagnosis_of_no_readings(client):
    out = client.get(f"/circuits/{ROUTER}/boards/spare").json()
    assert out["readings"] == []
    assert len(out["diagnosis"]["remain"]) == 7


def test_a_board_s_name_that_is_none_and_readings_of_another_part_are_refused(
    client, tmp_path, monkeypatch
):
    assert client.get(f"/circuits/{ROUTER}/boards/Not A Name").status_code == 422
    other = record.of(ROUTER).model_copy(update={"part": "other_board"})
    readings.take(other, "theirs", "supply-short", 480)
    out = client.get(f"/circuits/{ROUTER}/boards/theirs")
    assert out.status_code == 409
    assert "taken against other_board's circuit" in out.json()["detail"]


def test_the_seam_is_served_as_the_command_writes_it(client):
    readings.take(record.of(ROUTER), "bench", "supply-short", 480)
    document = client.get(f"/circuits/{ROUTER}/boards/bench/seam").json()
    assert (document["schema"], document["kind"], document["subject"]) == (
        1,
        "apothecary.circuit",
        "bench",
    )
    said = {(r["source"], r["kind"], r["target"]) for r in document["relations"]}
    assert ("reading:r1", "rules_out", "mode:supply-shorted") in said
