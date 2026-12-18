"""A file is started only on a machine fitted with what it was written for.

A toolpath's passes and feeds are worked out for one end mill and a slice's lines for one
nozzle. Its record says which (``devices.written_for``), the machine's site says what is
fitted now (``devices.fitted_on_port``), and a job whose two disagree is refused before a
line is sent, saying which. ``apothecary/firmware/can.py`` (``written_for_another``).
"""

from __future__ import annotations

import pytest

from apothecary.firmware import can, devices, gcode, grbl

PORT = "/dev/ttyFAKE1"  # the scripted arduino-cli's unmatched board
FLAT = "G21 G90\nG0 X-50 Y-50 Z-10\nG1 Z-13 F200\nG1 X-40 F600\nG0 Z-10\nM30\n"


@pytest.fixture
def router_links(monkeypatch, fake_arduino_cli):
    monkeypatch.setenv("APOTHECARY_SIMULATED_SPEED", "0")
    links = gcode.PrinterLinks(factory=grbl.SimulatedRouter)
    monkeypatch.setattr(gcode, "_LINKS", links)
    links.control.arm(PORT)
    devices.printer_status(PORT)
    yield links
    links.stop_all()


def _world(monkeypatch, fitted, written):
    monkeypatch.setattr(
        devices,
        "FITTED_ON_PORT",
        [lambda port, slot: fitted.get(slot)] if fitted is not None else [],
    )
    monkeypatch.setattr(devices, "WRITTEN_FOR", [lambda file_id: written])


def test_a_file_written_for_another_tool_is_not_started(router_links, monkeypatch):
    kept = devices.save_print_file("flat.nc", FLAT.encode(), machine="router")
    six = {"tool": {"diameter": 6.0, "flutes": 2}}
    _world(
        monkeypatch, {"tool": {"fitted": True, "diameter": 3.0, "flutes": 1, "length": 20.0}}, six
    )
    with pytest.raises(ValueError) as refused:
        devices.start_print(PORT, kept.id)
    said = str(refused.value)
    assert "flat.nc was written for a tool of diameter 6, flutes 2" in said
    assert "the machine has diameter 3, flutes 1 fitted now" in said
    offered = can.can_start(PORT, kept.id)
    assert not offered["ok"] and "written for a tool" in offered["why"]
    assert devices.print_job(PORT) is None  # and no line of it was sent

    # Only what differs is said, and what the record does not name is not compared.
    _world(
        monkeypatch, {"tool": {"fitted": True, "diameter": 6.0, "flutes": 1, "length": 9.0}}, six
    )
    with pytest.raises(ValueError, match="a tool of flutes 2, and the machine has flutes 1"):
        devices.start_print(PORT, kept.id)

    _world(
        monkeypatch, {"tool": {"fitted": True, "diameter": 6.0, "flutes": 2, "length": 9.0}}, six
    )
    job = devices.start_print(PORT, kept.id)
    job.thread.join(5)
    assert job.stage == "done" and job.error is None


def test_a_file_nothing_recorded_and_a_board_pinned_nowhere_are_let_through(
    router_links, monkeypatch
):
    kept = devices.save_print_file("flat.nc", FLAT.encode(), machine="router")
    # A file a person uploaded has no record: nothing says what it was written for.
    _world(monkeypatch, {"tool": {"fitted": True, "diameter": 3.0, "flutes": 1}}, None)
    assert can.written_for_another(kept, PORT) is None
    # A board pinned to no machine has nothing said of what is fitted.
    _world(monkeypatch, None, {"tool": {"diameter": 6.0, "flutes": 2}})
    assert can.written_for_another(kept, PORT) is None
    # A slot the file was written with and the machine has not fitted at all.
    _world(monkeypatch, {"nozzle": {"fitted": False}}, {"nozzle": {"diameter": 0.4}})
    assert "has not fitted now" in can.written_for_another(kept, PORT)
