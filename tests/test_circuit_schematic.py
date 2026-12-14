"""A circuit laid out as one schematic sheet, written as a KiCad schematic, and read
back by KiCad where KiCad is installed.

The tests that ask KiCad skip where its command line is not here, and say so: a skip is
not a pass. ``uv run apothecary circuit schematic PART --check`` is the same asking, by
hand.
"""

from __future__ import annotations

import pytest
from circuit_helpers import board
from click.testing import CliRunner
from fastapi.testclient import TestClient

from apothecary.api import app
from apothecary.circuits import kicad, record, schematic
from apothecary.circuits.models import Circuit
from apothecary.cli.main import cli

ROUTER = "anolex_4060_evo_ultra_2"

needs_kicad = pytest.mark.skipif(
    kicad.kicad_cli() is None,
    reason="KiCad's command line is not installed: the file is not read back by KiCad",
)


@pytest.fixture
def toy() -> Circuit:
    return Circuit.model_validate(board())


def on_grid(value: float) -> bool:
    return abs(value / schematic.GRID - round(value / schematic.GRID)) < 1e-6


# --- the sheet ------------------------------------------------------------------


def test_every_thing_is_a_symbol_lettered_by_its_kind_in_the_record_s_order(toy):
    sheet = schematic.sheet_of(toy)
    assert [(s.ref, s.name, s.kind) for s in sheet.symbols] == [
        ("J1", "J1", "connector"),
        ("U1", "U1", "component"),
        ("U2", "U2", "component"),
        ("TP1", "IN+", "point"),
        ("TP2", "IN-", "point"),
        ("TP3", "U1 tab", "point"),
    ]


def test_a_connector_s_pins_are_its_own_and_a_component_s_are_its_nets(toy):
    by = {s.name: s for s in schematic.sheet_of(toy).symbols}
    assert [(p.number, p.name, p.net) for p in by["J1"].pins] == [
        ("1", "DC", "12V"),
        ("2", "GND", "GND"),
        ("3", "SIG", "SIG"),
    ]
    assert [(p.number, p.name, p.net) for p in by["U1"].pins] == [
        ("1", "12V", "12V"),
        ("2", "5V", "5V"),
        ("3", "GND", "GND"),
    ]
    assert [(p.number, p.net) for p in by["U1 tab"].pins] == [("1", "5V")]


def test_symbols_stand_in_a_column_by_the_side_of_the_board_they_are_on(toy):
    by = {s.name: s for s in schematic.sheet_of(toy).symbols}
    motor, between, logic = schematic.COLUMNS
    # J1 has the input's 12 V and the logic side's ground on it: across both.
    assert (by["J1"].side, by["J1"].x) == ("both", between)
    assert (by["IN+"].side, by["IN+"].x) == ("motor", motor)
    assert (by["U2"].side, by["U2"].x) == ("logic", logic)
    # In a column, one under another, never touching.
    for x in schematic.COLUMNS:
        column = [s for s in by.values() if s.x == x]
        for upper, lower in zip(column, column[1:], strict=False):
            assert lower.y >= upper.y + upper.deep + schematic.GAP


def test_everything_on_the_sheet_is_on_the_grid_a_schematic_is_drawn_on(toy):
    sheet = schematic.sheet_of(toy)
    for symbol in sheet.symbols:
        assert all(map(on_grid, (symbol.x, symbol.y, symbol.wide, symbol.deep))), symbol.name
        for pin in symbol.pins:
            assert on_grid(pin.x) and on_grid(pin.y), (symbol.name, pin.number)
    for wire in sheet.wires:
        assert all(map(on_grid, (wire.x1, wire.y1, wire.x2, wire.y2)))


def test_a_pin_on_a_net_has_a_wire_and_its_net_s_name_and_one_on_none_is_marked():
    data = board()
    data["connectors"][0]["pins"][2]["net"] = None
    for mode in data["modes"]:
        mode["affects"] = [a for a in mode["affects"] if a != "J1.3"]
    data["checks"] = [c for c in data["checks"] if c["name"] != "signal-pin"]
    for mode in data["modes"]:
        mode["allows"].pop("signal-pin", None)
    sheet = schematic.sheet_of(Circuit.model_validate(data))
    j1 = sheet.symbols[0]
    loose = j1.pins[2]
    assert sheet.unjoined == [(loose.x, loose.y)]
    joined = [p for s in sheet.symbols for p in s.pins if p.net is not None]
    assert len(sheet.wires) == len(sheet.labels) == len(joined)
    for pin in joined:
        wire = next(w for w in sheet.wires if (w.x1, w.y1) == (pin.x, pin.y))
        label = next(lb for lb in sheet.labels if (lb.x, lb.y) == (wire.x2, wire.y2))
        assert label.net == pin.net


def test_the_sheet_s_nets_are_the_circuit_s(toy):
    assert schematic.sheet_of(toy).nets() == {
        "12V": ["J1.1", "U1.1", "TP1.1"],
        "GND": ["J1.2", "U1.3", "U2.2", "TP2.1"],
        "SIG": ["J1.3"],
        "5V": ["U1.2", "U2.1", "TP3.1"],
    }


# --- the KiCad file -------------------------------------------------------------


def test_the_file_is_one_s_expression_with_what_the_sheet_has(toy):
    sheet = schematic.sheet_of(toy)
    text = kicad.schematic_text(sheet)
    assert text.count("(") == text.count(")")
    read = kicad.read_sexpr(text)
    assert read[0] == "kicad_sch"
    heads = [node[0] for node in read[1:] if isinstance(node, list)]
    assert heads.count("symbol") == len(sheet.symbols)
    assert heads.count("wire") == len(sheet.wires)
    assert heads.count("label") == len(sheet.labels)
    assert heads.count("no_connect") == len(sheet.unjoined)
    # Its symbols are its own: one in the file's library for each on the sheet.
    library = next(node for node in read if isinstance(node, list) and node[0] == "lib_symbols")
    assert [node[1] for node in library[1:]] == [
        f"apothecary:{s.ref}_{''.join(c if c.isalnum() else '_' for c in s.name)}"
        for s in sheet.symbols
    ]
    labels = [node[1] for node in read if isinstance(node, list) and node[0] == "label"]
    assert sorted(set(labels)) == ["12V", "5V", "GND", "SIG"]


def test_one_circuit_is_one_file_byte_for_byte(toy):
    one = kicad.schematic_text(schematic.sheet_of(toy))
    two = kicad.schematic_text(schematic.sheet_of(Circuit.model_validate(board())))
    assert one == two
    other = board()
    other["part"] = "toy_two"
    assert kicad.schematic_text(schematic.sheet_of(Circuit.model_validate(other))) != one


def test_a_name_with_a_quote_or_a_backslash_is_written_so_it_reads_back():
    assert kicad.read_sexpr(kicad._write(["x", 'a "b" \\ c'])) == ["x", 'a "b" \\ c']


def test_with_no_kicad_here_asking_says_so(toy, monkeypatch):
    monkeypatch.setenv("APOTHECARY_KICAD_CLI", "none")
    assert kicad.kicad_cli() is None and kicad.version() is None
    with pytest.raises(kicad.Missing, match="KiCad's command line is not here"):
        kicad.netlist_of(kicad.schematic_text(schematic.sheet_of(toy)))


# --- KiCad asked ----------------------------------------------------------------


@needs_kicad
@pytest.mark.parametrize("which", ["toy", "router"])
def test_kicad_reads_the_sheet_s_nets_in_the_file_pin_for_pin(toy, which):
    circuit = toy if which == "toy" else record.of(ROUTER)
    sheet = schematic.sheet_of(circuit)
    read = kicad.netlist_of(kicad.schematic_text(sheet))
    assert read == {name: sorted(pins) for name, pins in sheet.nets().items()}


@needs_kicad
def test_kicad_reads_a_pin_moved_to_another_net_as_moved(toy):
    """The comparison is of what KiCad reads, not of what was written: a label changed
    in the file alone is a difference found."""
    sheet = schematic.sheet_of(toy)
    text = kicad.schematic_text(sheet).replace('(label "SIG"', '(label "GND"')
    read = kicad.netlist_of(text)
    assert "SIG" not in read
    assert "J1.3" in read["GND"]
    assert read != {name: sorted(pins) for name, pins in sheet.nets().items()}


@needs_kicad
def test_kicad_s_rules_check_finds_no_error_in_the_router_s_file():
    report = kicad.erc(kicad.schematic_text(schematic.sheet_of(record.of(ROUTER))))
    found = kicad.violations(report)
    assert [words for severity, words in found if severity == "error"] == []
    # What it does warn of: the symbols are the file's own, in no library of KiCad's,
    # and a net with one pin on it.
    assert {words for _, words in found} <= {
        "The current configuration does not include the symbol library 'apothecary'",
        "Label connected to only one pin",
    }


@needs_kicad
def test_kicad_draws_the_file(toy):
    drawn = kicad.svg(kicad.schematic_text(schematic.sheet_of(toy)))
    assert drawn.lstrip().startswith("<?xml") and "<svg" in drawn


# --- the command and the routes ---------------------------------------------------


def test_circuit_schematic_writes_the_file(tmp_path):
    out = tmp_path / "router.kicad_sch"
    ran = CliRunner().invoke(cli, ["circuit", "schematic", ROUTER, "--out", str(out)])
    assert ran.exit_code == 0, ran.output
    assert "15 symbols, 9 nets, 6 pins left unjoined" in ran.output
    assert out.read_text(encoding="utf-8") == kicad.schematic_text(
        schematic.sheet_of(record.of(ROUTER))
    )
    printed = CliRunner().invoke(cli, ["circuit", "schematic", ROUTER])
    assert printed.output == out.read_text(encoding="utf-8")


def test_circuit_schematic_check_with_no_kicad_says_what_is_missing(monkeypatch):
    monkeypatch.setenv("APOTHECARY_KICAD_CLI", "none")
    ran = CliRunner().invoke(cli, ["circuit", "schematic", ROUTER, "--check"])
    assert ran.exit_code == 1
    assert "KiCad's command line is not here" in ran.output


@needs_kicad
def test_circuit_schematic_check_has_kicad_read_it_back(tmp_path):
    out = tmp_path / "router.kicad_sch"
    ran = CliRunner().invoke(cli, ["circuit", "schematic", ROUTER, "--out", str(out), "--check"])
    assert ran.exit_code == 0, ran.output
    assert "reads 9 nets in it" in ran.output
    assert "each is the record's, pin for pin" in ran.output
    assert "KiCad's rules check: 0 errors" in ran.output


def test_the_sheet_and_the_file_are_served():
    client = TestClient(app)
    sheet = client.get(f"/circuits/{ROUTER}/sheet").json()
    assert sheet == schematic.sheet_of(record.of(ROUTER)).model_dump(mode="json")
    file = client.get(f"/circuits/{ROUTER}/schematic.kicad_sch")
    assert file.text == kicad.schematic_text(schematic.sheet_of(record.of(ROUTER)))
    assert file.headers["content-disposition"] == f'attachment; filename="{ROUTER}.kicad_sch"'
    assert client.get("/circuits/bolt/sheet").status_code == 404
