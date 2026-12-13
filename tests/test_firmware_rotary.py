"""The router's rotary turned by hand, zeroed, and its controller set for it.

A line that turns A is a line that moves the machine: it goes only with the latch armed,
within a turn and the kit's rate, and only to a machine a site says has its rotary fitted.
The controller's settings for it are written as one act whose lines are the code's, never
a caller's. ``apothecary/firmware/grbl.py`` (``turns``, ``rotary_settings``) and
``apothecary/firmware/devices.py`` (``check_rotary``); ``docs/cnc.md``, The rotary axis.
"""

from __future__ import annotations

import pytest

from apothecary.firmware import devices, gcode, grbl
from apothecary.firmware.gcode import OutOfBounds
from apothecary.firmware.toolchains import ToolchainError
from apothecary.projects.parts import anolex_rotary_module as rotary

PORT = "/dev/ttyFAKE1"  # the scripted arduino-cli's unmatched board


@pytest.fixture
def router_links(monkeypatch, fake_arduino_cli):
    """The seam's link registry over the simulated router, its moves instant, armed."""
    monkeypatch.setenv("APOTHECARY_SIMULATED_SPEED", "0")
    links = gcode.PrinterLinks(factory=grbl.SimulatedRouter)
    monkeypatch.setattr(gcode, "_LINKS", links)
    links.control.arm(PORT)
    devices.printer_status(PORT)
    yield links
    links.stop_all()


def _fitted(monkeypatch, fitted):
    """The site's word on the machine on PORT: a rotary fitted, not, or nothing said."""

    def said(port, slot):
        return {"fitted": fitted} if slot == "rotary" else None

    monkeypatch.setattr(devices, "FITTED_ON_PORT", [] if fitted is None else [said])


def _sent(links):
    return [e["text"] for e in links.get(PORT).log.since(0)["entries"] if e["kind"] == "tx"]


def _a(links):
    return grbl.poll_router(links.get(PORT)).position["a"]


def test_a_turns_by_hand_only_where_a_rotary_is_fitted(router_links, monkeypatch):
    _fitted(monkeypatch, None)
    with pytest.raises(ValueError, match="no machine this board drives says it has a rotary"):
        devices.printer_jog(PORT, "A", 90, 1000)
    _fitted(monkeypatch, False)
    with pytest.raises(ValueError, match="no rotary axis fitted"):
        devices.printer_jog(PORT, "a", 90, 1000)
    with pytest.raises(ValueError, match="no rotary axis fitted"):
        devices.printer_control(PORT, "G10 L20 P1 A0")
    assert not any(" A" in line for line in _sent(router_links))
    # The three axes go as they did: the guard is the rotary's alone.
    assert devices.printer_control(PORT, "G10 L20 P1 X0 Y0 Z0").lines == ["ok"]
    _fitted(monkeypatch, True)
    went = devices.printer_jog(PORT, "A", 90, 1000)
    assert went.command == "$J=G91 G21 A90 F1000"
    assert _a(router_links) == 90.0
    devices.printer_jog(PORT, "A", -360, 3000)
    assert _a(router_links) == -270.0
    assert devices.printer_control(PORT, "G10 L20 P1 A0").lines == ["ok"]
    assert grbl.poll_router(router_links.get(PORT)).work_position["a"] == 0.0


def test_the_first_line_to_a_port_is_held_to_the_rotary_as_any_is(monkeypatch, fake_arduino_cli):
    """A port nothing has identified yet: its first line is asked in either dialect, and
    one that turns A is refused before the board is opened to learn which it speaks."""
    monkeypatch.setenv("APOTHECARY_SIMULATED_SPEED", "0")
    links = gcode.PrinterLinks(factory=grbl.SimulatedRouter)
    monkeypatch.setattr(gcode, "_LINKS", links)
    links.control.arm(PORT)
    _fitted(monkeypatch, False)
    try:
        for line in ("$J=G91 G21 A90 F1000", "G10 L20 P1 A0", "ROTARY-SETTINGS"):
            with pytest.raises(ValueError, match="no rotary axis fitted"):
                devices.printer_control(PORT, line)
        assert links.get(PORT) is None  # nothing was opened, nothing sent
    finally:
        links.stop_all()


def test_a_turn_is_held_to_a_turn_the_kit_s_rate_and_the_latch(router_links, monkeypatch):
    _fitted(monkeypatch, True)
    with pytest.raises(OutOfBounds, match="more than 360 degrees"):
        devices.printer_jog(PORT, "A", 361, 1000)
    with pytest.raises(OutOfBounds, match=f"faster than {rotary.RATE_MOST:.0f} degrees"):
        devices.printer_jog(PORT, "A", 10, 3500)
    router_links.control.disarm(PORT)
    with pytest.raises(Exception, match="(?i)arm"):
        devices.printer_jog(PORT, "A", 10, 1000)
    assert _a(router_links) == 0.0


@pytest.mark.parametrize(
    "line",
    [
        "G1 A90 F100",  # a move of A typed: only a jog turns it by hand
        "G0 A90",
        "$J=G91 G21 X1 A5 F100",  # a turn riding a move of the three
        "$J=G90 G21 A5 F100",  # a turn to a place, not by a distance
        "$J=G91 G21 A90 F1000\n$103=1",  # a second line folded into one
        "$103=444.444",  # a setting, typed
        "$113=9000",
        "ROTARY-SETTINGS $100=1",  # the act with a setting of the caller's after it
        "ROTARY-SETTINGS;$100=1",
        "G10 L20 P1 A5",  # a zero that is not here
        "G10 L2 P1 A0",  # the offset set by a number, not where the rotary stands
    ],
)
def test_no_line_turns_a_or_sets_the_controller_but_the_allowed_ones(
    router_links, monkeypatch, line
):
    _fitted(monkeypatch, True)
    before = list(router_links.get(PORT)._t.settings.items())
    with pytest.raises(ValueError):
        devices.printer_control(PORT, line)
    assert list(router_links.get(PORT)._t.settings.items()) == before
    assert _a(router_links) == 0.0


def test_the_controller_is_set_for_the_rotary_as_its_manual_has_it_and_no_other_way(
    router_links, monkeypatch
):
    sim = router_links.get(PORT)._t
    _fitted(monkeypatch, False)
    with pytest.raises(ValueError, match="no rotary axis fitted"):
        devices.printer_control(PORT, "rotary-settings")
    assert grbl.rotary_set(grbl.parse_settings(sim._reply("$$")))["set"] is False
    _fitted(monkeypatch, True)
    done = devices.printer_control(PORT, "rotary-settings")
    assert done.command == "ROTARY-SETTINGS"
    written = [line for line in _sent(router_links) if line.startswith("$") and "=" in line]
    assert written == ["$103=444.444", "$113=3000.000", "$123=200.000"]
    assert {n: sim.settings[n] for n in rotary.SETTINGS} == rotary.SETTINGS
    assert grbl.rotary_set(sim.settings)["set"] is True
    # Read back and held to what was written: a controller that keeps another figure
    # is said to, and the act is not taken for done.
    real = sim._reply

    def keeps_its_own(cmd):
        return ["ok"] if cmd.upper().startswith("$103=") else real(cmd)

    sim.settings[103] = 100.0
    monkeypatch.setattr(sim, "_reply", keeps_its_own)
    with pytest.raises(ToolchainError, match=r"\$103 reads 100.0, not 444.444"):
        devices.printer_control(PORT, "ROTARY-SETTINGS")


def test_the_controller_is_set_only_while_it_is_idle(router_links, monkeypatch):
    _fitted(monkeypatch, True)
    sim = router_links.get(PORT)._t
    sim.state, sim.alarm = "Alarm", 1
    with pytest.raises(ToolchainError, match="Alarm: settings are written to an idle controller"):
        devices.printer_control(PORT, "ROTARY-SETTINGS")
    assert sim.settings[103] != rotary.SETTINGS[103]


def test_a_printer_has_no_a_to_turn(monkeypatch):
    """A printer's jog is X, Y or Z: its E is the extruder's, and an A is no axis of it."""
    monkeypatch.setattr(devices, "dialect_of", lambda port, state=None: "marlin")
    with pytest.raises(ValueError, match="a router's rotary A"):
        devices.printer_jog("/dev/ttyPRINTER", "A", 10, 1000)


def test_the_server_says_what_the_machine_on_a_port_is_fitted_with(tmp_path, monkeypatch):
    """The firmware asks the site, through what api.py registers: the router the board is
    pinned under, as it is kept. Pinned nowhere, nothing is said."""
    from apothecary import api, sites

    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    sites.store._sites.pop("garage", None)
    try:
        assert api._fitted_on_port in devices.FITTED_ON_PORT
        garage = sites.store.get("garage")
        controller = "cnc_router.frame_system.controller"
        monkeypatch.setattr(api, "_pinned_at", lambda port: ("garage", garage, controller))
        assert devices.fitted_on_port(PORT, "rotary")["fitted"] is False
        with pytest.raises(ValueError, match="no rotary axis fitted"):
            devices.check_rotary(PORT)
        from apothecary import as_built

        as_built.fit(
            "garage",
            garage,
            sites.store.programmed("garage"),
            "cnc_router",
            "rotary",
            {"fitted": True},
        )
        garage = sites.store.get("garage")
        monkeypatch.setattr(api, "_pinned_at", lambda port: ("garage", garage, controller))
        assert devices.fitted_on_port(PORT, "rotary")["fitted"] is True
        devices.check_rotary(PORT)
        monkeypatch.setattr(api, "_pinned_at", lambda port: None)
        assert devices.fitted_on_port(PORT, "rotary") is None
    finally:
        sites.store._sites.pop("garage", None)


TURNING = "G21 G90\nG0 X-50 Y-50 Z-10\nG1 Z-13 F200\nG1 A360 F1000 (once round)\nG0 Z-10\nM30\n"


def test_a_file_that_turns_a_is_cut_only_where_a_rotary_is_fitted(router_links, monkeypatch):
    """A file's A words turn the rotary as a jog does: kept for a router as any file is,
    and started, and offered, only where the site says one is fitted. A comment that
    names A turns nothing."""
    assert grbl.file_turns(TURNING.splitlines())
    assert not grbl.file_turns(["G1 X5 F100 (A is not turned here)", "; A90", "M3 S1000"])
    assert grbl.file_turns(["G1X1A.5F100"])
    kept = devices.save_print_file("turning.nc", TURNING.encode(), machine="router")
    assert kept.problems == []
    _fitted(monkeypatch, False)
    with pytest.raises(
        ValueError, match="turning.nc turns the rotary \\(A\\).*no rotary axis fitted"
    ):
        devices.start_print(PORT, kept.id)
    from apothecary.firmware import can

    said = can.can_start(PORT, kept.id)
    assert not said["ok"] and "turns the rotary" in said["why"]
    _fitted(monkeypatch, True)
    job = devices.start_print(PORT, kept.id)
    job.thread.join(5)
    assert job.stage == "done" and job.error is None
    assert _a(router_links) == 360.0
