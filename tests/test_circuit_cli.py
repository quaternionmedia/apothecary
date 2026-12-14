"""``apothecary circuit`` on the router's board: show, read, undo, diagnose, export."""

from __future__ import annotations

import json

import pytest
from circuit_helpers import board
from click.testing import CliRunner

from apothecary.circuits import record
from apothecary.cli.main import cli

ROUTER = "anolex_4060_evo_ultra_2"


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    return tmp_path / "state"


def run(*args: str):
    return CliRunner().invoke(cli, ["circuit", *args])


def test_circuit_lists_the_parts_with_a_board_and_the_boards_read(state):
    out = run()
    assert out.exit_code == 0, out.output
    assert f"{ROUTER}: A-X5.8.6, " in out.output
    assert "board " not in out.output
    assert run("read", "bench", "supply-short", "480", "--part", ROUTER).exit_code == 0
    assert f"board bench: {ROUTER}, 1 reading" in run().output


def test_circuit_show_says_each_pin_and_where_it_came_from(state):
    out = run("show", ROUTER)
    assert out.exit_code == 0, out.output
    assert "A-CLM, pin 1 at the end beside A-Motor" in out.output
    assert "  4 GND: GND (silkscreen: " in out.output
    assert "  3V3: 3.3 V, logic side (inferred: " in out.output
    assert "  usb: act at USB.1, a cable plugged in." in out.output
    assert run("show", "bolt").exit_code == 1
    assert "bolt has no circuit kept" in run("show", "bolt").output


def test_circuit_read_files_a_reading_and_says_what_it_changed(state):
    out = run("read", "bench", "supply-short", "480", "--part", ROUTER)
    assert out.exit_code == 0, out.output
    lines = out.output.splitlines()
    assert lines[0] == "r1 supply-short: 480 Ω, clear"
    assert lines[1].startswith("A part across the 24 V supply failed shorted: ruled out")
    assert lines[2] == "6 of 7 remain."
    assert lines[3].startswith("Next, power off: logic-load. Ohms from the header's 5V pin")
    assert "  loaded: " in out.output and "  clear: " in out.output
    assert "; rules out logic-shorted" in out.output
    assert "held: usb waits for rail-5v to read good" in out.output
    # The part is kept with the board's readings: it is not named again.
    again = run("read", "bench", "pin-order", "joined", "--note", "beeped")
    assert again.output.splitlines()[0] == "r2 pin-order: joined (beeped)"
    assert "confirmed: A-CLM.4 is as the record has it" in again.output


def test_circuit_read_refuses_what_is_no_reading(state):
    out = run("read", "bench", "rail-5v", "plenty", "--part", ROUTER)
    assert out.exit_code == 1
    assert "rail-5v is read in V, or as one of: missing, low, good, high" in out.output
    assert run("read", "bench", "rail-9v", "9", "--part", ROUTER).exit_code == 1
    assert "7 of 7 remain." in run("diagnose", "bench", "--part", ROUTER).output


def test_circuit_undo_takes_a_reading_out_of_the_diagnosis(state):
    run("read", "bench", "supply-short", "0.2", "--part", ROUTER)
    assert (
        "One remains: A part across the 24 V supply failed shorted."
        in run("diagnose", "bench").output
    )
    out = run("undo", "bench", "r1")
    assert out.output.strip() == "r1 undone: supply-short shorted"
    assert "7 of 7 remain." in run("diagnose", "bench").output
    assert run("undo", "bench", "r7").exit_code == 1


def test_circuit_diagnose_says_what_was_read_what_is_ruled_out_and_what_remains(state):
    for check, value in (("supply-short", "480"), ("browned-pin", "ground"), ("rail-5v", "5.02")):
        assert run("read", "bench", check, value, "--part", ROUTER).exit_code == 0
    out = run("diagnose", "bench").output
    assert "read r3 rail-5v: 5.02 V, good" in out
    assert "The spark's kick damaged the 5 V converter: ruled out, rail-5v read good" in out
    assert "remains: Fault current returned through the USB cable (usb-ground)" in out
    assert "3 of 7 remain." in out
    assert "held: usb waits for rail-3v3 to read good" in out


def test_circuit_export_writes_the_seam_codecarto_reads(state, tmp_path):
    run("read", "bench", "supply-short", "480", "--part", ROUTER)
    out = run("export", "bench")
    assert out.exit_code == 0, out.output
    document = json.loads(out.output)
    assert (document["schema"], document["kind"], document["subject"]) == (
        1,
        "apothecary.circuit",
        "bench",
    )
    kinds = {n["kind"] for n in document["nodes"]}
    assert kinds == {
        "board", "net", "connector", "pin", "component", "point", "check", "mode", "reading",
    }  # fmt: skip
    ids = {n["id"] for n in document["nodes"]}
    assert all(r["source"] in ids and r["target"] in ids for r in document["relations"])
    assert {"source": "reading:r1", "target": "mode:supply-shorted", "kind": "rules_out"} in (
        document["relations"]
    )
    to = tmp_path / "bench.circuit.json"
    filed = run("export", "bench", "--out", str(to))
    assert f"{len(document['nodes'])} nodes" in filed.output and "schema 1" in filed.output
    written = json.loads(to.read_text(encoding="utf-8"))
    assert written["nodes"] == document["nodes"]


def test_a_board_with_no_readings_names_its_part_once(state, tmp_path, monkeypatch):
    # One part has a circuit: a board's part need not be said.
    folder = tmp_path / "parts" / "toy_board"
    folder.mkdir(parents=True)
    (folder / "circuit.json").write_text(json.dumps({**board(), "part": "toy_board"}))
    monkeypatch.setattr(record, "repo_root", lambda: tmp_path)
    assert run("diagnose", "bench").exit_code == 0
    # Two have: it must.
    folder = tmp_path / "parts" / "toy_two"
    folder.mkdir(parents=True)
    (folder / "circuit.json").write_text(json.dumps({**board(), "part": "toy_two"}))
    out = run("diagnose", "bench")
    assert out.exit_code == 1
    assert "name its part with --part (toy_board, toy_two)" in out.output
    assert run("diagnose", "bench", "--part", "toy_two").exit_code == 0
