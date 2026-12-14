"""Every circuit kept beside a part: the router's board, the common boards (an Arduino
Uno, a Raspberry Pi 4) and the USB cables. Each holds together, its failures can be told
apart, and a diagnosis walked with what one failure would show ends at that failure."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from apothecary.circuits import diagnosis, readings, record
from apothecary.circuits.schematic import sheet_of

CABLES = ["usb_a_to_b", "usb_a_to_c", "usb_a_to_micro_b"]
BOARDS = ["arduino_uno", "raspberry_pi_4"]
ALL = sorted(record.parts())


def walk(part: str, shows: dict, otherwise: dict | None = None):
    """The diagnosis of ``part`` taken to its end, each check offered reading what
    ``shows`` says, or what the sound board's mode allows first where it says nothing.
    The checks in the order they were offered, and what is left."""
    circuit = record.of(part)
    sound = circuit.mode("sound")
    taken: list = []
    order: list = []
    found = diagnosis.diagnose(circuit, taken)
    while found.next is not None:
        check = circuit.check(found.next.check)
        order.append(check.name)
        said = (
            shows.get(check.name)
            or (otherwise or {}).get(check.name)
            or sound.allows[check.name][0]
        )
        taken.append(
            readings.read_as(check, said).model_copy(
                update={
                    "id": f"r{len(taken) + 1}",
                    "at": datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
                    + timedelta(minutes=len(taken)),
                }
            )
        )
        found = diagnosis.diagnose(circuit, taken)
    return order, found


def test_the_cables_and_the_common_boards_are_kept():
    assert set(CABLES + BOARDS + ["anolex_4060_evo_ultra_2"]) <= set(ALL)


@pytest.mark.parametrize("part", ALL)
def test_a_record_holds_together_and_its_failures_can_be_told_apart(part: str):
    circuit = record.of(part)
    assert circuit.part == part
    assert circuit.modes and circuit.checks
    for one in circuit.modes:
        for other in circuit.modes:
            if one is other:
                continue
            apart = [
                c
                for c in set(one.allows) & set(other.allows)
                if not set(one.allows[c]) & set(other.allows[c])
            ]
            assert apart, f"{part}: no check tells {one.name} from {other.name}"
    # With nothing read every failure remains, and the first check is one taken with
    # nothing powered.
    found = diagnosis.diagnose(circuit, [])
    assert found.remain == [m.name for m in circuit.modes]
    assert circuit.check(found.next.check).power == "off"
    # It is drawn as a sheet, a box for each connector, component and test point.
    sheet = sheet_of(circuit)
    assert len(sheet.symbols) == len(circuit.connectors) + len(circuit.components) + len(
        circuit.points
    )


@pytest.mark.parametrize("part", CABLES + BOARDS)
def test_a_sound_one_is_found_sound_and_is_never_plugged_in_before_it_reads_clear(part: str):
    circuit = record.of(part)
    order, found = walk(part, {})
    assert found.remain == ["sound"]
    powers = [circuit.check(name).power for name in order]
    assert powers == sorted(powers, key=["off", "on", "cabled"].index)
    short = "power-short" if part in CABLES else "supply-short"
    for name in order:
        if circuit.check(name).power != "off":
            assert order.index(short) < order.index(name)


@pytest.mark.parametrize("part", CABLES)
def test_a_charging_cable_is_told_from_a_broken_one(part: str):
    circuit = record.of(part)
    assert [p.net for p in circuit.connector("A plug").pins] == ["VBUS", "D-", "D+", "GND"]
    _, found = walk(part, {"dminus-through": "open", "dplus-through": "open"})
    assert found.remain == ["charge-only"]
    assert found.words[0].startswith("One remains: A charging cable")
    _, found = walk(part, {"dplus-through": "open"})
    assert found.remain == ["dplus-broken"]
    _, found = walk(part, {"flexed": "drops"})
    assert found.remain == ["intermittent"]
    # A shorted cable is never plugged in: the check that does so is not offered.
    order, found = walk(part, {"power-short": "5"})
    assert found.remain == ["shorted"]
    assert "carries" not in order


def test_a_usb_c_plug_s_resistor_is_read_in_ohms():
    circuit = record.of("usb_a_to_c")
    check = circuit.check("cc-resistor")
    assert readings.read_as(check, "56000").outcome == "legacy"
    assert readings.read_as(check, "10000").outcome == "strong"
    _, found = walk("usb_a_to_c", {"cc-resistor": "10000"})
    assert found.remain == ["cc-strong"]


def test_an_uno_the_computer_does_not_list_points_at_its_cable_first():
    uno = record.of("arduino_uno")
    assert [p.name for p in uno.connector("POWER").pins] == [
        "NC",
        "IOREF",
        "RESET",
        "3.3V",
        "5V",
        "GND",
        "GND",
        "VIN",
    ]
    assert uno.place("POWER.5") == ("POWER.5", "5V")
    order, found = walk("arduino_uno", {"lists": "not-listed"})
    assert found.remain == ["usb-data"]
    assert "Check the cable first" in uno.mode("usb-data").fix
    assert "upload" not in order
    _, found = walk("arduino_uno", {"rail-5v-jack": "1.2"})
    assert found.remain == ["jack-regulator"]
    _, found = walk("arduino_uno", {"upload": "fails"})
    assert found.remain == ["processor"]


def test_a_pi_s_header_is_its_forty_pins_and_a_sagging_supply_is_found():
    pi = record.of("raspberry_pi_4")
    header = pi.connector("J8")
    assert header.rows == 2 and len(header.pins) == 40
    on = {net: [p.number for p in header.pins if p.net == net] for net in ("5V", "3V3", "GND")}
    assert on == {"5V": [2, 4], "3V3": [1, 17], "GND": [6, 9, 14, 20, 25, 30, 34, 39]}
    assert header.pin("8").name == "GPIO14 TXD" and header.pin("40").name == "GPIO21"
    _, found = walk("raspberry_pi_4", {"rail-5v": "4.4", "power-light": "flickers"})
    assert found.remain == ["supply-wrong"]
    _, found = walk("raspberry_pi_4", {"rail-3v3": "0.1", "activity-light": "dark"})
    assert found.remain == ["power-chip"]
    _, found = walk("raspberry_pi_4", {"activity-light": "counts"})
    assert found.remain == ["cannot-start"]


def test_a_circuit_is_found_beside_a_part_in_a_category_s_folder(tmp_path):
    text = json.loads(record.path_of("usb_a_to_b").read_text(encoding="utf-8"))
    for where, part in (("parts/one", "one"), ("parts/cables/two", "two")):
        folder = tmp_path / where
        folder.mkdir(parents=True)
        (folder / "circuit.json").write_text(json.dumps({**text, "part": part}), encoding="utf-8")
    assert record.parts(tmp_path) == ["one", "two"]
    assert record.path_of("two", tmp_path) == tmp_path / "parts/cables/two/circuit.json"
    assert record.of("two", tmp_path).part == "two"
    with pytest.raises(record.Refused):
        record.of("three", tmp_path)
