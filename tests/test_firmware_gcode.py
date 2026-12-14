"""G-code seam: parsers, the held-open link, identify/poll, routes and CLI.

The scripted transport replays a recording of a Creality mainboard running
Marlin (TH3D UFW 2.94a), so the parsers are tested against real output, not an
idealised one.
"""

import errno
import json
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest
from click.testing import CliRunner
from fastapi.testclient import TestClient
from firmware_helpers import BOOT, PRINTING, REPLIES, ScriptedTransport

from apothecary import jobs, sites
from apothecary.api import app
from apothecary.cli import cli
from apothecary.firmware import can, devices, gcode
from apothecary.firmware.models import DeviceInfo, PrinterInfo, PrintRequest
from apothecary.firmware.toolchains import PortHeld, ToolchainError
from apothecary.state_folder import private_folder, state_dir


@pytest.fixture
def scripted_links(monkeypatch):
    """Route the seam's link registry through ScriptedTransport; yields the registry."""
    ScriptedTransport.instances.clear()
    links = gcode.PrinterLinks(factory=ScriptedTransport)
    monkeypatch.setattr(gcode, "_LINKS", links)
    yield links
    links.stop_all()


# --- parsers ---------------------------------------------------------------------


def test_parse_m115_fields_and_caps():
    fields = gcode.parse_m115(REPLIES["M115"] + ["Cap:AUTOREPORT_TEMP:1", "Cap:EEPROM:0"])
    assert fields["firmware_name"] == "Marlin TH3D UFW 2.94a (Jan 17 2025 11:35:34)"
    assert fields["machine_type"] == "TH3D EZABL"
    assert fields["source_code_url"] == "TH3DStudio.com"
    assert fields["uuid"] == "cede2a2f-41a2-4748-9b12-c55c62f367ff"
    assert fields["capabilities"] == {"AUTOREPORT_TEMP": True, "EEPROM": False}
    assert gcode.parse_m115(["ok"]) == {}


def test_parse_m105_single_and_multi_hotend():
    out = gcode.parse_m105("ok T:22.30 /0.00 B:23.59 /0.00 @:0 B@:0")
    assert len(out["hotends"]) == 1 and out["hotends"][0].actual == 22.3
    assert out["bed"].actual == 23.59 and out["bed"].power == 0
    multi = gcode.parse_m105(
        "ok T:210.0 /210.0 T0:210.0 /210.0 T1:25.0 /0.0 B:60.0 /60.0 @:64 @1:0 B@:127"
    )
    assert [h.target for h in multi["hotends"]] == [210.0, 0.0]
    assert multi["hotends"][1].power == 0 and multi["bed"].power == 127
    assert gcode.is_temperature_line(" T:22.46 /0.00 B:23.75 /0.00 @:0 B@:0")  # M155 autoreport
    assert not gcode.is_temperature_line("ok")


def test_parse_position_endstops_sd_and_time():
    assert gcode.parse_m114(PRINTING["M114"]) == {"x": 110.25, "y": 98.4, "z": 3.6, "e": 412.1}
    assert gcode.parse_m114(["ok"]) is None
    stops = gcode.parse_m119(REPLIES["M119"])
    assert stops == {
        "x_min": "open",
        "y_min": "TRIGGERED",
        "z_min": "open",
        "filament": "TRIGGERED",
    }
    assert gcode.parse_m27(REPLIES["M27"]) == {"sd_printing": False, "sd_progress": None}
    sd = gcode.parse_m27(PRINTING["M27"])
    assert sd["sd_printing"] and abs(sd["sd_progress"] - 152673 / 358856) < 1e-9
    assert gcode.parse_m31(PRINTING["M31"]) == 3723 and gcode.parse_m31(REPLIES["M31"]) == 0
    assert gcode.parse_duration("2d 1h") == 2 * 86400 + 3600


# --- link -------------------------------------------------------------------------


def test_link_settles_resets_on_request_and_answers_commands():
    t = ScriptedTransport("/dev/ttyFAKE9", 115200)
    link = gcode.GcodeLink("/dev/ttyFAKE9", 115200, t)
    assert link.settle(first=0.2) == [] and t.resets == 0  # a quiet board: no reboot, no wait
    assert link.reset() == BOOT and t.resets == 1
    assert link.command("M115")[-1] == "ok"
    assert t.sent == ["M115"]
    stray = ScriptedTransport("/dev/ttyFAKE9", 115200, boot_on_open=True)
    assert gcode.GcodeLink("/dev/ttyFAKE9", 115200, stray).settle(first=0.5) == BOOT
    with pytest.raises(ValueError):
        link.command("M105\nM112")  # one command per exchange, never a smuggled second one


def test_link_waits_through_busy_and_raises_on_error_or_silence():
    t = ScriptedTransport("/dev/ttyFAKE9", 115200)
    t.replies = {
        "G28": ["echo:busy: processing", "echo:busy: processing", "ok"],
        "M999": ["Error:Printer halted. kill() called!"],
    }
    link = gcode.GcodeLink("/dev/ttyFAKE9", 115200, t)
    assert link.command("G28") == ["echo:busy: processing", "echo:busy: processing", "ok"]
    with pytest.raises(ToolchainError, match="Printer halted"):
        link.command("M999")
    t.replies = {"M105": []}
    with pytest.raises(ToolchainError, match="no `ok`"):
        link.command("M105", timeout=0.3)


def test_links_registry_reuses_and_releases(scripted_links):
    a = scripted_links.open("/dev/ttyFAKE1", 115200)
    assert scripted_links.open("/dev/ttyFAKE1", 115200) is a  # no second reset
    b = scripted_links.open("/dev/ttyFAKE1", 250000)  # a different rate reopens
    assert b is not a and ScriptedTransport.instances[0].closed
    assert scripted_links.open_ports == ["/dev/ttyFAKE1"]
    assert scripted_links.close("/dev/ttyFAKE1") and not scripted_links.close("/dev/ttyFAKE1")
    scripted_links.open("/dev/ttyFAKE1", 115200)
    scripted_links.stop_all()
    assert scripted_links.open_ports == [] and all(t.closed for t in ScriptedTransport.instances)


# --- engines --------------------------------------------------------------------------


def test_engine_selection(monkeypatch):
    monkeypatch.delenv("APOTHECARY_SERIAL_ENGINE", raising=False)
    assert gcode.serial_engine() == "pyserial"
    monkeypatch.setenv("APOTHECARY_SERIAL_ENGINE", "PySerial")
    assert gcode.serial_engine() == "pyserial"
    monkeypatch.setenv("APOTHECARY_SERIAL_ENGINE", "usbmuxd")
    with pytest.raises(ToolchainError, match="known engines"):
        gcode.serial_engine()
    monkeypatch.setenv("APOTHECARY_SERIAL_ENGINE", "termios")
    with pytest.raises(ToolchainError, match="known engines: pyserial, simulated"):
        gcode.serial_engine()


def test_simulated_engine_is_a_plausible_marlin(monkeypatch):
    monkeypatch.setenv("APOTHECARY_SIMULATED_PRINTER", "printing")
    link = gcode.GcodeLink("/dev/ttySIM", 115200, gcode.SimulatedPrinter("/dev/ttySIM", 115200))
    info = gcode.identify_printer(link, reset=True)
    assert info.firmware_name.startswith("Marlin Apothecary Simulator")
    assert info.boot_lines[0] == "start" and info.capabilities == {"AUTOREPORT_TEMP": True}
    st = gcode.poll_printer(link)
    assert st.state == "printing" and st.hotends[0].target == 210.0 and st.sd_progress is not None
    assert st.print_time_s is not None and st.filament_present is True
    monkeypatch.setenv("APOTHECARY_SIMULATED_PRINTER", "idle")
    st = gcode.poll_printer(gcode.GcodeLink("/dev/ttySIM", 115200, gcode.SimulatedPrinter("x", 1)))
    assert st.state == "idle" and st.bed.target == 0.0


def test_pyserial_engine_round_trip_on_loopback():
    t = gcode.PySerialTransport("loop://", 115200)
    t.write(b"M105\n")
    assert t.read(0.5) == b"M105\n" and t.read(0.1) == b""
    t.pulse_reset()  # a no-op on a loopback, but the code path runs
    t.close()
    with pytest.raises(ToolchainError, match="cannot open"):
        gcode.PySerialTransport("/dev/ttyDOES_NOT_EXIST", 115200)


def test_pyserial_engine_leaves_dtr_up_on_close():
    """A real tty (a pty here) is opened with HUPCL cleared, so closing it keeps DTR.

    With HUPCL set the kernel drops DTR on close and the Creality board reboots on
    the next program's open -- the very reset the seam promises not to cause.
    """
    termios = pytest.importorskip("termios")
    master, slave = os.openpty()
    try:
        attr = termios.tcgetattr(slave)
        attr[2] |= termios.HUPCL  # what a real USB serial port comes up with
        termios.tcsetattr(slave, termios.TCSANOW, attr)
        assert termios.tcgetattr(slave)[2] & termios.HUPCL
        t = gcode.PySerialTransport(os.ttyname(slave), 115200)
        assert not termios.tcgetattr(t._s.fd)[2] & termios.HUPCL
        t.close()
    finally:
        os.close(master)
        os.close(slave)
    assert gcode.keep_dtr_on_close(None) is False


@pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="TIOCEXCL; root ignores it")
def test_pyserial_engine_holds_the_port_against_other_programs():
    """While the seam holds a port, no other program can open it: a plain open()
    meets TIOCEXCL, and a pyserial user meets the lock. Closing lets go of both."""
    master, slave = os.openpty()
    path = os.ttyname(slave)

    def plain_open():
        os.close(os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK))

    try:
        held = gcode.PySerialTransport(path, 115200)
        with pytest.raises(OSError) as refused:
            plain_open()
        assert refused.value.errno == errno.EBUSY
        with pytest.raises(PortHeld, match="held by another program"):
            gcode.PySerialTransport(path, 115200)  # EBUSY, from TIOCEXCL
        assert gcode.hold_exclusively(held._s.fd, hold=False)
        with pytest.raises(PortHeld, match="held by another program"):
            gcode.PySerialTransport(path, 115200)  # EAGAIN, from the lock
        held.close()
        plain_open()
        gcode.PySerialTransport(path, 115200).close()
    finally:
        os.close(master)
        os.close(slave)
    assert gcode.hold_exclusively(None) is False


def test_a_port_another_program_holds_is_a_conflict(fake_arduino_cli, scripted_links):
    def held_elsewhere(port, baud):
        raise PortHeld(f"{port} is held by another program")

    scripted_links.factory = held_elsewhere
    c = TestClient(app)
    for r in (
        c.post("/firmware/devices/identify", json={"port": "/dev/ttyFAKE1"}),
        c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"}),
    ):
        assert r.status_code == 409 and "another program" in r.json()["detail"]


# --- identify / poll ----------------------------------------------------------------


def test_identify_caches_printer_and_poll_reuses_link(fake_arduino_cli, scripted_links):
    d = devices.identify_printer("/dev/ttyFAKE1", 115200)
    assert d.printer.firmware_name.startswith("Marlin TH3D UFW 2.94a")
    assert d.printer.machine_type == "TH3D EZABL"
    assert d.printer.boot_lines == [] and ScriptedTransport.instances[0].resets == 0
    with_banner = devices.identify_printer("/dev/ttyFAKE1", 115200, reset=True)
    assert with_banner.printer.boot_lines[0] == "start"
    assert ScriptedTransport.instances[0].resets == 1 and len(ScriptedTransport.instances) == 1
    # Cached like an esptool probe: the next device listing carries it, no port touched.
    again = next(x for x in devices.detected_devices() if x.port == "/dev/ttyFAKE1")
    assert again.printer.uuid == "cede2a2f-41a2-4748-9b12-c55c62f367ff"

    st = devices.printer_status("/dev/ttyFAKE1")
    assert st.state == "idle" and not st.heating and st.filament_present is True
    assert st.endstops == {"x_min": "open", "y_min": "TRIGGERED", "z_min": "open"}
    assert st.position == {"x": 0.0, "y": 0.0, "z": 0.0, "e": 0.0}
    assert len(ScriptedTransport.instances) == 1  # one open for every call
    assert ScriptedTransport.instances[0].sent == ["M115", "M115", "M105", "M114", "M27", "M119"]

    # A printer mainboard is never handed to esptool.
    assert devices.probe_device("/dev/ttyFAKE1").printer is not None
    assert ScriptedTransport.instances[0].sent[-1] == "M119"


def test_poll_reports_a_running_sd_print(fake_arduino_cli, scripted_links):
    scripted_links.factory = lambda port, baud: ScriptedTransport(port, baud, PRINTING)
    st = devices.printer_status("/dev/ttyFAKE1")  # never identified: identifies first
    assert st.state == "printing" and st.sd_printing and st.print_time_s == 3723
    assert abs(st.sd_progress - 152673 / 358856) < 1e-9
    assert st.hotends[0].target == 210.0 and st.bed.power == 12 and not st.heating


def test_identify_refuses_non_gcode_board_and_releases(fake_arduino_cli, scripted_links):
    scripted_links.factory = lambda port, baud: ScriptedTransport(
        port, baud, {"M115": ["blink 1", "blink 2"]}, boot=["apothecary fake_blink: hello"]
    )  # an ESP32 sketch, not a printer
    with pytest.raises(ToolchainError, match="no `ok`"):
        devices.identify_printer("/dev/ttyFAKE0", 115200)
    assert scripted_links.open_ports == []
    with pytest.raises(ToolchainError, match="no board detected"):
        devices.identify_printer("/dev/ttyNOPE", 115200)


def test_a_board_that_answers_neither_dialect_is_refused_naming_both(
    fake_arduino_cli, scripted_links
):
    """Neither a printer's M115 nor a router's $I answered: the refusal names both
    questions and what each met, the port once, and says so when the board sent
    nothing at all -- a router's controller switched off behind its powered USB
    bridge is that."""
    scripted_links.factory = lambda port, baud: ScriptedTransport(
        port, baud, {"M115": ["blink 1"]}, boot=[]
    )  # a sketch that talks, and is neither
    with pytest.raises(ToolchainError) as talking:
        devices.identify_printer("/dev/ttyFAKE0", 115200)
    said = str(talking.value)
    assert said.startswith("/dev/ttyFAKE0 answered neither a printer's M115 nor a router's $I (")
    assert "no `ok` for M115" in said and "no [VER: line in the $I reply" in said
    assert "nothing at all" not in said and said.count("/dev/ttyFAKE0") == 1

    scripted_links.factory = lambda port, baud: ScriptedTransport(
        port, baud, {"M115": [], "$I": []}, boot=[]
    )  # a controller switched off: its bridge is on the port list, the board says nothing
    with pytest.raises(ToolchainError) as silent:
        devices.identify_printer("/dev/ttyFAKE0", 115200)
    said = str(silent.value)
    assert said.startswith(
        "/dev/ttyFAKE0 sent nothing at all to a printer's M115 or a router's $I ("
    )
    assert "no `ok` for M115" in said and "no `ok` for $I" in said and "switched off" in said
    assert scripted_links.open_ports == []


def test_a_stream_may_not_take_a_port_while_its_board_is_asked_what_it_is(
    fake_arduino_cli, scripted_links, monkeypatch
):
    """A devkit's Machine listening reconnects its stream by itself, and a stream's open
    closes the port's link: while the board is asked what it is, a stream is refused, 409,
    so the answer reaches the question; once it has answered, the port is free again."""
    import asyncio

    from apothecary.firmware import api as firmware_api
    from apothecary.firmware.toolchains import PortHeld

    asked = []
    real = devices._identify

    def identify_meanwhile(link, reset):
        asked.append(devices.identifying("/dev/ttyFAKE1"))
        # The route asked as a reconnecting stream asks it; a stream let through would
        # never end, so it is asked by its handler, which refuses before it opens anything
        # (PortHeld is every firmware route's 409).
        try:
            asyncio.run(firmware_api.firmware_stream(None, "/dev/ttyFAKE1", baud=115200))
            asked.append("let through")
        except PortHeld as held:
            asked.append(str(held))
        return real(link, reset)

    monkeypatch.setattr(devices, "_identify", identify_meanwhile)
    d = devices.identify_printer("/dev/ttyFAKE1", 115200)
    assert d.printer.machine_type == "TH3D EZABL"
    assert asked == [
        True,
        "/dev/ttyFAKE1 is being asked what it is: listened to once it has answered",
    ]
    assert scripted_links.open_ports == ["/dev/ttyFAKE1"]
    assert devices.identifying("/dev/ttyFAKE1") is False
    monkeypatch.undo()

    # A question that met nothing lets the port go all the same.
    scripted_links.factory = lambda port, baud: ScriptedTransport(
        port, baud, {"M115": [], "$I": []}, boot=[]
    )
    with pytest.raises(ToolchainError):
        devices.identify_printer("/dev/ttyFAKE0", 115200)
    assert devices.identifying("/dev/ttyFAKE0") is False


def test_poll_failure_goes_offline_and_drops_link(fake_arduino_cli, scripted_links):
    devices.identify_printer("/dev/ttyFAKE1", 115200)
    ScriptedTransport.instances[0].replies = {"M105": []}
    st = devices.printer_status("/dev/ttyFAKE1")
    assert st.state == "offline" and "no `ok`" in st.raw[0]
    assert scripted_links.open_ports == []


# --- routes ---------------------------------------------------------------------------


def test_identify_and_status_routes(fake_arduino_cli, fresh_task_runner, scripted_links):
    c = TestClient(app)
    assert c.post("/firmware/devices/identify", json={"port": "ttyUSB1"}).status_code == 422
    r = c.post("/firmware/devices/identify", json={"port": "/dev/ttyFAKE1", "baud": 115200})
    assert r.status_code == 200
    assert r.json()["device"]["printer"]["machine_type"] == "TH3D EZABL"
    assert r.json()["device"]["printer"]["boot_lines"] == []
    r = c.post("/firmware/devices/identify", json={"port": "/dev/ttyFAKE1", "reset": True})
    assert r.json()["device"]["printer"]["boot_lines"][0] == "start"
    assert c.get("/firmware/devices").json()["printers"] == ["/dev/ttyFAKE1"]

    r = c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"})
    assert r.status_code == 200
    body = r.json()
    assert body["state"] == "idle" and body["heating"] is False and body["bed"]["actual"] == 23.59
    assert c.get("/firmware/printers/status", params={"port": "nope"}).status_code == 422

    r = c.post("/firmware/printers/release", json={"port": "/dev/ttyFAKE1"})
    assert r.json() == {"port": "/dev/ttyFAKE1", "released": True}
    assert c.get("/firmware/devices").json()["printers"] == []
    assert c.post("/firmware/devices/identify", json={"port": "/dev/ttyNOPE"}).status_code == 503


def test_identify_if_idle_never_asks_a_board_known_to_be_printing(
    fake_arduino_cli, fresh_task_runner, scripted_links, monkeypatch
):
    """A printer's Pin asks its board once (M115) with ``if_idle``: a board whose last
    poll said it prints, or that a print from here is streaming to, is refused, 409,
    saying why, and nothing is sent -- its link is not even opened. Nothing known, it
    is asked, as Query asks."""
    from apothecary.firmware import devices

    c = TestClient(app)
    port = "/dev/ttyFAKE1"
    assert devices.known_printing(port) is None
    scripted_links.factory = lambda port, baud: ScriptedTransport(port, baud, PRINTING)
    assert c.get("/firmware/printers/status", params={"port": port}).json()["state"] == "printing"
    assert devices.known_printing(port) == "its last poll said it is printing"
    sent = list(ScriptedTransport.instances[0].sent)
    r = c.post("/firmware/devices/identify", json={"port": port, "if_idle": True})
    assert r.status_code == 409, r.text
    assert r.json()["detail"] == "not asked: its last poll said it is printing"
    assert ScriptedTransport.instances[0].sent == sent  # the poll's own M115 only

    # A print streamed from here is known too, before any poll says so.
    c.post("/firmware/printers/release", json={"port": port})
    monkeypatch.setattr(devices, "_LAST_STATUS", {})
    streaming = type(
        "Streaming", (), {"finished": None, "file": type("F", (), {"name": "a.gcode"})}
    )
    monkeypatch.setitem(devices._PRINTS, port, streaming())
    opened = len(ScriptedTransport.instances)
    r = c.post("/firmware/devices/identify", json={"port": port, "if_idle": True})
    assert r.json()["detail"] == "not asked: a print of a.gcode from here is running on it"
    assert len(ScriptedTransport.instances) == opened  # no link was opened to ask it

    # Nothing known: asked.
    monkeypatch.delitem(devices._PRINTS, port)
    scripted_links.factory = lambda port, baud: ScriptedTransport(port, baud)
    r = c.post("/firmware/devices/identify", json={"port": port, "if_idle": True})
    assert r.status_code == 200 and r.json()["device"]["printer"]["machine_type"] == "TH3D EZABL"


def test_upload_releases_only_its_own_printer_link(
    fake_arduino_cli, fresh_task_runner, scripted_links
):
    c = TestClient(app)
    for port in ("/dev/ttyFAKE0", "/dev/ttyFAKE1"):
        c.post("/firmware/devices/identify", json={"port": port})
    assert sorted(scripted_links.open_ports) == ["/dev/ttyFAKE0", "/dev/ttyFAKE1"]
    asked = {"fqbn": "arduino:avr:uno", "port": "/dev/ttyFAKE0"}
    # A printer's mainboard: flashed only when replacing its firmware is asked for.
    r = c.post("/firmware/sketches/footpedal/upload", json=asked)
    assert r.status_code == 422 and "holds a printer's controller" in r.json()["detail"]
    assert sorted(scripted_links.open_ports) == ["/dev/ttyFAKE0", "/dev/ttyFAKE1"]
    assert fresh_task_runner.active is None
    r = c.post(
        "/firmware/sketches/footpedal/upload", json={**asked, "replace_machine_firmware": True}
    )
    assert r.status_code == 202
    assert scripted_links.open_ports == ["/dev/ttyFAKE1"]  # the other printer keeps running
    deadline = time.time() + 5
    while (
        c.get(f"/firmware/tasks/{r.json()['id']}").json()["status"] == "running"
        and time.time() < deadline
    ):
        time.sleep(0.02)
    # A task writing to a port holds that port and no other: its polls and
    # identify are refused, the other printer's are not, and a compile (no port)
    # holds nothing. The emergency stop goes through whatever holds the port.
    fresh_task_runner.run("upload", "hold", [["/bin/sleep", "2"]], port="/dev/ttyFAKE1")
    assert c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"}).status_code == 409
    assert c.post("/firmware/devices/identify", json={"port": "/dev/ttyFAKE1"}).status_code == 409
    assert c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE0"}).status_code != 409
    stop = c.post("/firmware/printers/command", json={"port": "/dev/ttyFAKE1", "command": "M112"})
    assert stop.status_code != 409, stop.text
    fresh_task_runner.cancel(fresh_task_runner.active.id)
    fresh_task_runner.run("compile", "a compile", [["/bin/sleep", "2"]])
    assert c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"}).status_code == 200
    fresh_task_runner.cancel(fresh_task_runner.active.id)


# --- CLI ----------------------------------------------------------------------------


def test_cli_printer_command(fake_arduino_cli, scripted_links):
    r = CliRunner().invoke(cli, ["firmware", "printer", "/dev/ttyFAKE1"])
    assert r.exit_code == 0, r.output
    assert "Marlin TH3D UFW 2.94a" in r.output and "TH3D EZABL" in r.output
    assert "state: idle" in r.output and "y_min=TRIGGERED" in r.output
    assert "filament: present" in r.output
    assert scripted_links.open_ports == []  # one-shot: released on exit

    r = CliRunner().invoke(cli, ["firmware", "printer", "/dev/ttyFAKE1", "--reset"])
    assert "boot: start |  External Reset" in r.output

    r = CliRunner().invoke(cli, ["firmware", "printer", "/dev/ttyFAKE1", "--json-out"])
    data = json.loads(r.output)
    assert data["device"]["printer"]["extruder_count"] == 1 and data["status"]["heating"] is False

    r = CliRunner().invoke(cli, ["firmware", "devices"])
    assert "printer: Marlin TH3D UFW 2.94a" in r.output
    assert CliRunner().invoke(cli, ["firmware", "printer", "COM"]).exit_code != 0


# --- status sync: a poll drives the bound scene node ---------------------------------


@pytest.fixture
def garage(monkeypatch):
    """A fresh garage site in the API's store, so status edits do not leak between tests."""
    sites.store.reset("garage")
    yield sites.store.get("garage")
    sites.store.reset("garage")


def test_poll_syncs_bound_printer_node(fake_arduino_cli, fresh_task_runner, scripted_links, garage):
    c = TestClient(app)
    assert (
        c.put(
            "/sites/garage/nodes/printer_1/device", json={"identity": "/dev/ttyFAKE1"}
        ).status_code
        == 200
    )
    printer_1 = next(s for s in garage.children if s.name == "printer_1")
    assert printer_1.status == "idle"

    scripted_links.factory = lambda port, baud: ScriptedTransport(port, baud, PRINTING)
    body = c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"}).json()
    assert body["synced"] == [
        {"site": "garage", "path": "printer_1", "status": "printing", "changed": True}
    ]
    assert printer_1.status == "printing"
    body = c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"}).json()
    assert body["synced"][0]["changed"] is False  # steady state: nothing to redraw

    # The site's device view carries the last poll and refreshes held links itself.
    rows = c.get("/sites/garage/devices").json()["bindings"]
    row = next(r for r in rows if r["path"] == "printer_1")
    assert row["printer_status"]["state"] == "printing" and row["printer_status"]["sd_printing"]
    assert ScriptedTransport.instances[0].sent.count("M105") == 3

    # A hand-set maintenance status is not overridden by a poll.
    c.post("/sites/garage/structures/printer_1/status", json={"status": "maintenance"})
    body = c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"}).json()
    assert body["synced"][0] == {
        "site": "garage",
        "path": "printer_1",
        "status": "maintenance",
        "changed": False,
        "held": True,
    }
    assert printer_1.status == "maintenance"

    # A failed poll reads as offline.
    c.post("/sites/garage/structures/printer_1/status", json={"status": "idle"})
    ScriptedTransport.instances[0].replies = {"M105": []}
    body = c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"}).json()
    assert body["state"] == "offline" and printer_1.status == "offline"

    # Unpinned: polls no longer touch the node.
    c.delete("/sites/garage/nodes/printer_1/device")
    scripted_links.factory = lambda port, baud: ScriptedTransport(port, baud)
    body = c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"}).json()
    assert body["synced"] == [] and printer_1.status == "offline"


def test_a_poll_lays_out_no_site_it_is_pinned_nowhere_in(
    fake_arduino_cli, fresh_task_runner, scripted_links, garage, monkeypatch
):
    """A server that has run a while has the universe built in its store, and each fetch
    of the universe lays its pieces out again (``SiteStore.get``). A poll's listeners --
    the site sync and the evidence -- fetch only a site with a pin answering to the
    poll's port: printer_1's poll drives it in the garage, and the universe is not laid
    out once for it."""
    from apothecary import universe

    sites.store.get("apothecary")
    laid = []
    real = universe.represent
    monkeypatch.setattr(universe, "represent", lambda *a: laid.append(a) or real(*a))
    c = TestClient(app)
    c.put("/sites/garage/nodes/printer_1/device", json={"identity": "/dev/ttyFAKE1"})
    laid.clear()
    now = datetime.now(timezone.utc)
    polled = gcode.PrinterStatus(port="/dev/ttyFAKE1", polled_at=now, state="printing")
    assert [row["path"] for row in devices.notify_status(polled).synced] == ["printer_1"]
    assert laid == []
    c.delete("/sites/garage/nodes/printer_1/device")


def test_a_pinned_poll_is_kept_as_evidence(
    fake_arduino_cli, fresh_task_runner, scripted_links, garage
):
    """A poll of a pinned port is said of its board and of the printer it drives, each
    observation measured and resting on the poll by its id; the poll keeps every line."""
    c = TestClient(app)
    assert (
        c.put(
            "/sites/garage/nodes/printer_1/device", json={"identity": "/dev/ttyFAKE1"}
        ).status_code
        == 200
    )
    scripted_links.factory = lambda port, baud: ScriptedTransport(port, baud, PRINTING)
    body = c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"}).json()
    poll = body["poll"]
    assert poll and poll.endswith("-ttyFAKE1")

    seen = c.get("/sites/garage/evidence").json()
    assert seen["format"] == "apothecary.evidence" and seen["unreadable"] == 0
    said = {(s["subject"], p["property"]): p for s in seen["subjects"] for p in s["properties"]}
    state = said[("garage:printer_1", "state")]
    assert state["value"] == "printing" and state["origin"]["kind"] == "measured"
    assert {"kind": "poll", "id": poll} in state["evidence"]
    assert {"kind": "pin", "id": "garage:printer_1"} in state["evidence"]
    assert state["current"] and state["standing"] == "one kind"
    assert said[("garage:printer_1#heater:bed", "temperature")]["value"] == 60.02
    assert said[("garage:printer_1", "progress")]["unit"] == "fraction"
    assert said[("garage:printer_1#endstop:y_min", "endstop")]["value"] == "triggered"

    kept = c.get(f"/evidence/polls/{poll}", params={"space": "garage"}).json()
    assert "ok T:209.8 /210.00 B:60.02 /60.00 @:78 B@:12" in kept["raw"]
    assert (
        c.get("/evidence/polls/20261031T000000.000-nope", params={"space": "garage"}).status_code
        == 404
    )

    # A poll that changes nothing writes nothing, and its id is still one a frame can name.
    def written():
        folder = state_dir() / "evidence" / "garage" / "observations"
        return sum(len(f.read_text().splitlines()) for f in folder.glob("*.jsonl"))

    before = written()
    again = c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"}).json()["poll"]
    assert written() == before
    assert c.get(f"/evidence/polls/{again}", params={"space": "garage"}).status_code == 404
    from apothecary.evidence.printers import COLLECTOR

    assert COLLECTOR.keep(again) == ["garage"]
    assert c.get(f"/evidence/polls/{again}", params={"space": "garage"}).status_code == 200

    # A failed poll: the board is no longer present, and the change is what changed.
    ScriptedTransport.instances[0].replies = {"M105": []}
    c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"})
    seen = c.get("/sites/garage/evidence").json()
    moved = {(t["subject"], t["property"]): t for t in seen["transitions"]}
    assert moved[("garage:printer_1", "state")]["to"] == "offline"
    assert moved[("garage:printer_1", "present")]["to"] is False

    result = CliRunner().invoke(cli, ["evidence", "show", "--site", "garage"])
    assert result.exit_code == 0, result.output
    assert "garage:printer_1" in result.output and "offline" in result.output
    result = CliRunner().invoke(cli, ["evidence", "changed", "--site", "garage", "--since", "1h"])
    assert "printing -> offline" in result.output


def test_frames_kept_with_a_poll_are_its_evidence_under_the_printers_budget(
    fake_arduino_cli, fresh_task_runner, scripted_links, world
):
    """The Workspace keeps a frame set with a printer's poll: each frame is kept as
    its camera's, recorded beside the poll and never the camera's view; the printer's
    kept frames past its budget are forgotten oldest first, and a picture taken by
    hand is never counted."""
    from views_helpers import png

    from apothecary.evidence import frames

    c = TestClient(app)
    assert (
        c.put(
            "/sites/garage/nodes/printer_1/device", json={"identity": "/dev/ttyFAKE1"}
        ).status_code
        == 200
    )
    camera = c.post("/sites/garage/cameras", json={"host": "printer_1"}).json()["camera"]["name"]
    watched = c.get("/sites/garage/evidence/printers/printer_1").json()
    assert watched["port"] == "/dev/ttyFAKE1"
    assert watched["cameras"] == [{"name": camera, "device_id": None}]
    assert c.get("/sites/garage/evidence/printers/workbench").status_code == 404

    scripted_links.factory = lambda port, baud: ScriptedTransport(port, baud, PRINTING)

    def keep_one():
        poll = c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"}).json()["poll"]
        r = c.post(
            "/photos/pictures",
            params={"name": camera, "site": "garage", "camera": camera, "poll": poll},
            content=png(),
        )
        assert r.status_code == 201, r.text
        return poll, r.json()

    poll, first = keep_one()
    assert first["path"].startswith("captures/") and f"garage--{camera}" in first["path"]
    assert "view" not in first  # a kept frame is not the camera's view
    assert first["evidence"]["poll"] == poll and first["evidence"]["subjects"] == [
        "garage:printer_1"
    ]
    assert c.get(f"/evidence/polls/{poll}", params={"space": "garage"}).status_code == 200
    seen = c.get("/sites/garage/evidence").json()
    assert [f["id"] for f in seen["frames"]] == [first["path"]]
    assert seen["frame_sizes"]["garage:printer_1"]["frames"] == 1
    # It keeps where its camera stood, in the site's frame: what the page draws it from.
    stood = c.get(f"/sites/garage/cameras/{camera}").json()
    taken = seen["frames"][0]["taken"]
    assert taken == first["evidence"]["taken"]
    assert taken["at"] == stood["position"] and taken["lands"] == stood["lands"]["point"]
    assert (taken["turn"], taken["tilt"], taken["fov"]) == (
        stood["turn"],
        stood["tilt"],
        stood["fov"],
    )
    assert taken["tallness"] > 0

    # A frame names a poll it was kept with, its site and its camera, or nothing is kept.
    before = sorted(p.name for p in (world / "captures").iterdir())
    for params, code in (
        ({"site": "garage", "camera": camera, "poll": "20261031T000000.000-ttyFAKE1"}, 409),
        ({"site": "garage", "host": "printer_1", "poll": poll}, 422),
    ):
        assert c.post("/photos/pictures", params=params, content=png()).status_code == code
    assert sorted(p.name for p in (world / "captures").iterdir()) == before

    # A picture taken by hand is no kept frame; past the budget, the oldest kept one goes.
    by_hand = c.post(
        "/photos/pictures",
        params={"name": camera, "site": "garage", "camera": camera},
        content=png(),
    ).json()
    frames.set_budget("garage", "garage:printer_1", first["size"] + 1)
    _, second = keep_one()
    assert second["forgotten"] == [first["path"]]
    assert not (world / first["path"]).exists() and (world / by_hand["path"]).exists()
    seen = c.get("/sites/garage/evidence").json()
    assert [f["id"] for f in seen["frames"]] == [second["path"]]
    result = CliRunner().invoke(cli, ["evidence", "budget", "printer_1", "--site", "garage"])
    assert "1 frame(s) kept" in result.output


def test_a_poll_let_go_while_its_frame_is_written_keeps_nothing(
    fake_arduino_cli, fresh_task_runner, scripted_links, world, monkeypatch
):
    """A frame's poll is asked for before the frame is written and again as it is
    recorded: one the server let go of in between is refused as the first ask refuses
    it, and the frame written for it is taken away."""
    from views_helpers import png

    from apothecary.evidence import frames

    c = TestClient(app)
    camera = c.post("/sites/garage/cameras", json={"host": "printer_1"}).json()["camera"]["name"]
    monkeypatch.setattr(frames, "holds", lambda site, poll: True)  # held when first asked
    before = sorted((world / "captures").glob("*"))
    r = c.post(
        "/photos/pictures",
        params={
            "name": camera,
            "site": "garage",
            "camera": camera,
            "poll": "20261031T000000.000-ttyFAKE1",
        },
        content=png(),
    )
    assert r.status_code == 409, r.text
    assert "still holds" in r.json()["detail"]
    assert sorted((world / "captures").glob("*")) == before


def test_sync_skips_nodes_without_status(fake_arduino_cli, scripted_links, garage):
    c = TestClient(app)
    c.put("/sites/garage/nodes/footpedal/device", json={"identity": "/dev/ttyFAKE1"})
    body = c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"}).json()
    assert body["synced"] == []
    assert next(s for s in garage.children if s.name == "footpedal").status is None
    c.delete("/sites/garage/nodes/footpedal/device")


def test_every_pin_is_listed_and_a_stale_one_can_be_taken_back(fake_arduino_cli, garage):
    """The management view: every pin on this machine, whatever site it names,
    saying whether its site and node still exist; and a pin whose site or node is
    gone -- invisible to the site's own device list, refused by its unpin route --
    is taken back here."""
    from apothecary.firmware import devices as firmware_devices

    c = TestClient(app)
    c.put("/sites/garage/nodes/footpedal/device", json={"identity": "/dev/ttyFAKE1"})
    state = firmware_devices.get_state()
    state.set_binding("gathered_202609210000", "plate_1", "aa:bb:cc:dd:ee:01")
    state.set_binding("garage", "workbench.vanished", "aa:bb:cc:dd:ee:02")

    pins = c.get("/firmware/pins").json()["pins"]
    by = {(p["site"], p["path"]): p for p in pins}
    assert set(by) == {
        ("garage", "footpedal"),
        ("garage", "workbench.vanished"),
        ("gathered_202609210000", "plate_1"),
    }
    live = by[("garage", "footpedal")]
    assert live["site_known"] and live["node_found"]
    assert live["device"] is not None and live["device"]["port"] == "/dev/ttyFAKE1"
    assert by[("garage", "workbench.vanished")]["node_found"] is False
    assert by[("garage", "workbench.vanished")]["site_known"] is True
    stale = by[("gathered_202609210000", "plate_1")]
    assert stale["site_known"] is False and stale["node_found"] is False
    assert stale["device"] is None and stale["identity"] == "aa:bb:cc:dd:ee:01"
    # The site's own list never shows the vanished node, and its unpin route refuses it.
    rows = c.get("/sites/garage/devices").json()["bindings"]
    assert "workbench.vanished" not in {r["path"] for r in rows}
    assert c.delete("/sites/garage/nodes/workbench.vanished/device").status_code == 404
    assert c.delete("/sites/gathered_202609210000/nodes/plate_1/device").status_code == 404
    # Taken back by what they name, dotted paths included.
    assert c.delete("/firmware/pins/gathered_202609210000/plate_1").status_code == 200
    r = c.delete("/firmware/pins/garage/workbench.vanished")
    assert r.json() == {"unpinned": {"site": "garage", "path": "workbench.vanished"}}
    assert c.delete("/firmware/pins/garage/workbench.vanished").status_code == 404
    assert c.delete("/firmware/pins/garage/footpedal").status_code == 200
    assert c.get("/firmware/pins").json()["pins"] == []
    assert state.bindings() == []


# --- manual queries: allowlisted report codes only -------------------------------------


def test_query_allowlist_normalises_and_refuses():
    assert gcode.normalise_query(" m420   v ") == "M420 V"
    assert gcode.normalise_query("M503") == "M503"
    for bad in ("M104 S200", "G28", "M112", "M500", "M420 S1", "", "M503; G28", "M503\nG28"):
        with pytest.raises(ValueError):
            gcode.normalise_query(bad)
    assert "M503" in gcode.QUERY_CODES and "M104" not in gcode.QUERY_CODES


def test_query_route_and_cli(fake_arduino_cli, fresh_task_runner, scripted_links):
    c = TestClient(app)
    assert c.get("/firmware/printers/queries").json()[0]["command"] == "M105"
    r = c.post("/firmware/printers/query", json={"port": "/dev/ttyFAKE1", "command": "M119"})
    assert r.status_code == 200
    assert r.json()["command"] == "M119" and r.json()["lines"][-1] == "ok"
    assert "y_min: TRIGGERED" in r.json()["lines"]
    # Identified + opened on first use, then reused: one transport, the query last.
    assert len(ScriptedTransport.instances) == 1
    assert ScriptedTransport.instances[0].sent[-1] == "M119"
    r = c.post("/firmware/printers/query", json={"port": "/dev/ttyFAKE1", "command": "M104 S200"})
    assert r.status_code == 422 and "report-only" in r.json()["detail"]
    assert "M104" not in ScriptedTransport.instances[0].sent
    assert (
        c.post("/firmware/printers/query", json={"port": "nope", "command": "M503"}).status_code
        == 422
    )

    scripted_links.stop_all()
    r = CliRunner().invoke(
        cli, ["firmware", "printer", "/dev/ttyFAKE1", "--query", "M119", "--query", "m27"]
    )
    assert r.exit_code == 0, r.output
    assert "> M119" in r.output and "y_min: TRIGGERED" in r.output and "> M27" in r.output
    assert (
        CliRunner()
        .invoke(cli, ["firmware", "printer", "/dev/ttyFAKE1", "--query", "G28"])
        .exit_code
        != 0
    )


def test_site_devices_fresh_forces_a_scan(fake_arduino_cli, scripted_links, garage):
    from firmware_helpers import fake_cli_calls

    c = TestClient(app)
    c.get("/sites/garage/devices")
    c.get("/sites/garage/devices")
    c.get("/sites/garage/devices", params={"fresh": 1})
    scans = [a for a in fake_cli_calls(fake_arduino_cli) if a[:2] == ["board", "list"]]
    assert len(scans) == 2


def test_site_devices_say_which_printer_links_are_held(fake_arduino_cli, scripted_links, garage):
    """The page's board model polls a printer it pins only when its link is held, which
    opens no port; the site's devices say which links are, as /firmware/devices does."""
    c = TestClient(app)
    assert c.get("/sites/garage/devices").json()["printers"] == []
    c.post("/firmware/devices/identify", json={"port": "/dev/ttyFAKE1"}).raise_for_status()
    assert c.get("/sites/garage/devices").json()["printers"] == ["/dev/ttyFAKE1"]
    c.post("/firmware/printers/release", json={"port": "/dev/ttyFAKE1"}).raise_for_status()
    assert c.get("/sites/garage/devices").json()["printers"] == []


# --- the port scan cache -------------------------------------------------------------


def test_port_scan_is_cached_briefly(fake_arduino_cli, monkeypatch):
    from firmware_helpers import fake_cli_calls

    def scans():
        return sum(1 for argv in fake_cli_calls(fake_arduino_cli) if argv[:2] == ["board", "list"])

    devices.detected_devices()
    devices.detected_devices()
    assert scans() == 1  # coalesced
    devices.detected_devices(fresh=True)
    assert scans() == 2  # an explicit rescan
    monkeypatch.setattr(devices, "SCAN_TTL", 0.0)
    devices.detected_devices()
    assert scans() == 3  # expired
    c = TestClient(app)
    c.get("/firmware/devices")
    c.get("/firmware/devices", params={"fresh": 1})
    assert scans() == 5


def test_a_scan_longer_than_its_cache_still_serves_the_next_caller(fake_arduino_cli, monkeypatch):
    """A ring asks for the site's printers and then its routers, each through the scan:
    a scan that takes as long as the cache lasts is one scan for both, not two."""
    from apothecary.firmware.modules import arduino

    calls = []
    took = arduino.ArduinoModule.ports

    def slow(self):
        calls.append(1)
        time.sleep(0.2)
        return took(self)

    monkeypatch.setattr(arduino.ArduinoModule, "ports", slow)
    monkeypatch.setattr(devices, "SCAN_TTL", 0.15)
    devices.detected_devices(fresh=True)
    devices.detected_devices()
    assert len(calls) == 1


# --- comms log, reconnect, reset, monitor page ----------------------------------------


def test_comms_log_records_traffic_and_survives_reconnect(fake_arduino_cli, scripted_links):
    devices.identify_printer("/dev/ttyFAKE1", 115200)
    devices.printer_status("/dev/ttyFAKE1")
    log = scripted_links.log_for("/dev/ttyFAKE1")
    kinds = [(e["kind"], e["text"]) for e in log.since(0)["entries"]]
    assert kinds[0][0] == "sys" and "opened /dev/ttyFAKE1 @ 115200" in kinds[0][1]
    assert ("tx", "M115") in kinds and ("rx", "ok") in kinds and ("tx", "M105") in kinds
    n = log.next_index
    assert log.since(n) == {"entries": [], "next": n}

    # Reconnect: a new transport, same log, story continues.
    st = devices.printer_reconnect("/dev/ttyFAKE1")
    assert st.state == "idle" and len(ScriptedTransport.instances) == 2
    later = [e["text"] for e in log.since(n)["entries"] if e["kind"] == "sys"]
    assert any("closed" in t for t in later) and any("opened" in t for t in later)

    # Reset: logged, boot lines returned, transport pulsed.
    boot = devices.printer_reset("/dev/ttyFAKE1")
    assert boot[0] == "start" and ScriptedTransport.instances[-1].resets == 1
    entries = log.since(0)["entries"]
    assert any(e["kind"] == "boot" and e["text"] == "start" for e in entries)
    assert any(e["kind"] == "sys" and "reset" in e["text"] for e in entries)

    # The ring drops the oldest quarter once full.
    small = gcode.CommsLog("/dev/x", capacity=8)
    for i in range(10):
        small.add("rx", str(i))
    got = small.since(0)
    assert [e["text"] for e in got["entries"]] == [str(i) for i in range(2, 10)]
    assert got["entries"][0]["i"] == 2 and got["next"] == 10


def test_monitor_routes(fake_arduino_cli, fresh_task_runner, scripted_links):
    c = TestClient(app)
    # The monitor page is the board's Machine in the viewer: pinned nowhere, the default site.
    r = c.get("/firmware/monitor", params={"port": "/dev/ttyFAKE1"}, follow_redirects=False)
    assert r.status_code == 307
    assert r.headers["location"] == "/viewer/sites/garage?machine=%2Fdev%2FttyFAKE1"

    info = c.get("/firmware/printers/info", params={"port": "/dev/ttyFAKE1"}).json()
    assert info["detected"] and info["link"] is None and info["last_status"] is None
    assert info["engine"] in ("pyserial", "simulated")
    c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"})
    info = c.get("/firmware/printers/info", params={"port": "/dev/ttyFAKE1"}).json()
    assert info["link"]["baud"] == 115200 and info["link"]["engine"] == "ScriptedTransport"
    assert info["last_status"]["state"] == "idle" and info["device"]["device"]["printer"]

    log = c.get("/firmware/printers/log", params={"port": "/dev/ttyFAKE1"}).json()
    assert log["held"] and log["entries"][0]["kind"] == "sys" and log["next"] > 5
    tail = c.get(
        "/firmware/printers/log", params={"port": "/dev/ttyFAKE1", "since": log["next"]}
    ).json()
    assert tail["entries"] == []

    r = c.post("/firmware/printers/reconnect", json={"port": "/dev/ttyFAKE1"})
    assert r.status_code == 200 and r.json()["state"] == "idle" and "heating" in r.json()
    r = c.post("/firmware/printers/reset", json={"port": "/dev/ttyFAKE1"})
    assert r.status_code == 200 and r.json()["boot_lines"][0] == "start"
    assert c.get("/firmware/printers/log", params={"port": "nope"}).status_code == 422
    assert c.get("/firmware/printers/info", params={"port": "nope"}).status_code == 422
    assert c.post("/firmware/printers/reset", json={"port": "/dev/ttyNOPE"}).status_code == 503


# --- the board inside the printer drives the printer --------------------------------

BOARD = "printer_1.frame_system.mainboard"


def test_garage_printers_carry_a_mainboard(garage):
    from apothecary.api import status_bearer_for
    from apothecary.hierarchy import find_node_by_path

    board = find_node_by_path(garage, BOARD)
    assert board is not None and board.status is None and board.category is None
    assert board.footprint.max_point.x == 102.0
    assert status_bearer_for(garage, BOARD) == "printer_1"
    assert status_bearer_for(garage, "printer_1") == "printer_1"
    assert status_bearer_for(garage, "footpedal") is None
    assert status_bearer_for(garage, "printer_1.no_such_child") == "printer_1"


def test_poll_on_the_board_drives_the_printer(
    fake_arduino_cli, fresh_task_runner, scripted_links, garage
):
    c = TestClient(app)
    assert (
        c.put(f"/sites/garage/nodes/{BOARD}/device", json={"identity": "/dev/ttyFAKE1"}).status_code
        == 200
    )
    printer_1 = next(s for s in garage.children if s.name == "printer_1")
    scripted_links.factory = lambda port, baud: ScriptedTransport(port, baud, PRINTING)
    body = c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"}).json()
    assert body["synced"] == [
        {"site": "garage", "path": "printer_1", "via": BOARD, "status": "printing", "changed": True}
    ]
    assert printer_1.status == "printing"

    # The bindings view has a row for the board, none for the printer itself.
    rows = {r["path"]: r for r in c.get("/sites/garage/devices").json()["bindings"]}
    assert BOARD in rows and "printer_1" not in rows
    assert rows[BOARD]["printer_status"]["state"] == "printing"

    # maintenance on the printer still holds against the board's polls.
    c.post("/sites/garage/structures/printer_1/status", json={"status": "maintenance"})
    body = c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"}).json()
    assert body["synced"][0]["held"] is True and printer_1.status == "maintenance"
    c.delete(f"/sites/garage/nodes/{BOARD}/device")


# --- latched control: heaters, motion, SD control only while armed ----------------


def test_control_allowlist_and_bounds():
    ok = [
        "m104 s200",
        "M140 S60",
        "M106",
        "M106 S128",
        "M107",
        "G28",
        "G28 X Y",
        "G91",
        "G90",
        "G1 X10 F3000",
        "G0 Z-0.1",
        "G1 X-10 Y10 Z5",
        "M84",
        "M23 GRIDFI~1.GCO",
        "M24",
        "M25",
        "M524",
        "M420 S1",
        "M108",
        "M410",
        "G29",
        "G30 X110 Y110",
        "m112",
    ]
    for cmd in ok:
        gcode.normalise_control(cmd)
    assert gcode.normalise_control(" g1  x10   f3000 ") == "G1 X10 F3000"
    bad = [
        "M104 S301",
        "M140 S131",
        "M106 S256",
        "G1 X301",
        "G1 X10 F20000",
        "G1 E50",
        "G29 P1",
        "G30 X1000",
        "M500",
        "M502",
        "M503",
        "M105",
        "M23 ../etc",
        "G1 X10; M112",
        "",
        "M104",
    ]
    for cmd in bad:
        with pytest.raises(ValueError):
            gcode.normalise_control(cmd)


def test_an_extrude_is_one_bounded_relative_move_with_its_own_feed():
    """The first extrude control: a relative E move of at most EXTRUDE_MAX_MM at most
    EXTRUDE_FEED_MAX mm/min, its feed named so a print's is not inherited, and M83 to say
    E moves are distances (M82 left by a print would make G91 leave E absolute)."""
    assert (gcode.EXTRUDE_MAX_MM, gcode.EXTRUDE_FEED_MAX) == (10, 300)
    assert gcode.normalise_control("m83") == "M83"
    assert gcode.normalise_control(" g1  e5   f200 ") == "G1 E5 F200"
    assert gcode.normalise_control("G1 E-10 F300") == "G1 E-10 F300"
    assert gcode.normalise_control("G1 E0.5 F60") == "G1 E0.5 F60"
    for over in ("G1 E10.5 F200", "G1 E-11 F200", "G1 E99 F200", "G1 E5 F301", "G1 E5 F999"):
        with pytest.raises(gcode.OutOfBounds):
            gcode.normalise_control(over)
    for refused in (
        "G1 E5",  # no feed: the print's would be inherited
        "G1 E100 F200",
        "G1 X10 E5 F200",  # E with an axis
        "G0 E5 F200",
        "G1 E5 F5",
        "G1 E5 F2000",
        "G1 E5.123 F200",
        "M82",
        "G1 E5 F200; M104 S300",
        "G92 E0",
    ):
        with pytest.raises(ValueError):
            gcode.normalise_control(refused)


def test_the_caution_is_kept_as_read_with_the_board_and_holds_no_latch(
    fake_arduino_cli, fresh_task_runner, scripted_links, monkeypatch
):
    """A board not yet acknowledged says so, with the caution's words. Read, it is kept
    with the board and said on the control state; forgotten, it asks again. The latch
    arms either way, and ``APOTHECARY_CAUTION=read`` takes it as read for every board."""
    from apothecary import caution

    monkeypatch.delenv(caution.ENV, raising=False)
    c = TestClient(app)
    port, other = "/dev/ttyFAKE1", "/dev/ttyFAKE2"
    asked = c.get("/firmware/printers/cautioned", params={"port": port}).json()
    assert asked["cautioned"] is False
    assert asked["head"] == caution.WORDS and asked["lines"] == list(caution.LINES)

    armed = c.post("/firmware/printers/control", json={"port": port, "armed": True}).json()
    assert armed["armed"] is True and armed["cautioned"] is False  # a notice, not a gate
    c.post("/firmware/printers/control", json={"port": port, "armed": False})

    assert c.post("/firmware/printers/cautioned", json={"port": port}).json()["cautioned"] is True
    assert c.get("/firmware/printers/control", params={"port": port}).json()["cautioned"] is True
    assert (
        c.get("/firmware/printers/cautioned", params={"port": other}).json()["cautioned"] is False
    )

    assert (
        c.delete("/firmware/printers/cautioned", params={"port": port}).json()["cautioned"] is False
    )
    assert c.get("/firmware/printers/cautioned", params={"port": port}).json()["cautioned"] is False

    monkeypatch.setenv(caution.ENV, "read")
    assert c.get("/firmware/printers/cautioned", params={"port": other}).json()["cautioned"] is True


def test_an_extrude_goes_to_the_board_only_while_control_is_armed(
    fake_arduino_cli, fresh_task_runner, scripted_links
):
    c = TestClient(app)
    port = "/dev/ttyFAKE1"

    def send(command):
        return c.post("/firmware/printers/command", json={"port": port, "command": command})

    unarmed = send("G1 E5 F200")
    assert unarmed.status_code == 409 and "not armed" in unarmed.json()["detail"]
    assert not ScriptedTransport.instances  # nothing reached a port
    c.post("/firmware/printers/control", json={"port": port, "armed": True, "ttl_s": 60})
    for over in ("G1 E50 F200", "G1 E5 F600", "G1 E5"):
        assert send(over).status_code == 422, over
    assert not ScriptedTransport.instances  # armed, and still nothing out of bounds went out
    assert send("m83").status_code == 200
    ok = send("g1 e-5 f200")
    assert ok.status_code == 200 and ok.json()["command"] == "G1 E-5 F200"
    assert ScriptedTransport.instances[0].sent[-2:] == ["M83", "G1 E-5 F200"]


def test_control_latch_arms_renews_and_lapses(monkeypatch):
    latch = gcode.ControlLatch()
    assert not latch.armed("/dev/x") and latch.seconds_left("/dev/x") == 0
    latch.arm("/dev/x", ttl=0.2)
    assert latch.armed("/dev/x") and 0 < latch.seconds_left("/dev/x") <= 0.2
    time.sleep(0.25)
    assert not latch.armed("/dev/x")
    latch.renew("/dev/x")  # renewing a lapsed latch does not arm it
    assert not latch.armed("/dev/x")
    latch.arm("/dev/x")
    latch.disarm("/dev/x")
    assert not latch.armed("/dev/x")


def test_the_armed_route_lists_every_port_armed_and_its_time_left(fake_arduino_cli, scripted_links):
    """However a port was armed, the route lists it with its seconds left, and a lapsed
    one no more."""
    c = TestClient(app)
    port = "/dev/ttyFAKE1"
    assert c.get("/firmware/printers/armed").json() == {"armed": {}}
    scripted_links.control.arm(port, ttl=60)
    armed = c.get("/firmware/printers/armed").json()["armed"]
    assert list(armed) == [port] and 55 <= armed[port] <= 60
    scripted_links.control.arm(port, ttl=0.01)
    time.sleep(0.05)
    assert c.get("/firmware/printers/armed").json() == {"armed": {}}


def test_control_route_requires_the_latch(fake_arduino_cli, fresh_task_runner, scripted_links):
    c = TestClient(app)
    port = "/dev/ttyFAKE1"
    assert c.get("/firmware/printers/control", params={"port": port}).json()["armed"] is False

    r = c.post("/firmware/printers/command", json={"port": port, "command": "M104 S200"})
    assert r.status_code == 409 and "not armed" in r.json()["detail"]
    assert (
        c.post("/firmware/printers/command", json={"port": port, "command": "M500"}).status_code
        == 422
    )
    assert not ScriptedTransport.instances  # nothing reached a port

    r = c.post("/firmware/printers/control", json={"port": port, "armed": True, "ttl_s": 60})
    assert r.json()["armed"] is True and 55 <= r.json()["seconds_left"] <= 60
    r = c.post("/firmware/printers/command", json={"port": port, "command": "m104 s200"})
    assert r.status_code == 200 and r.json()["command"] == "M104 S200"
    assert r.json()["control"]["armed"] is True and r.json()["lines"][-1] == "ok"
    assert ScriptedTransport.instances[0].sent[-1] == "M104 S200"
    log = scripted_links.log_for(port).since(0)["entries"]
    assert any(e["origin"] == "control" and e["text"] == "M104 S200" for e in log)
    assert any(e["kind"] == "sys" and "control armed" in e["text"] for e in log)

    # Disarm: commands stop; the emergency stop still goes through.
    c.post("/firmware/printers/control", json={"port": port, "armed": False})
    assert (
        c.post("/firmware/printers/command", json={"port": port, "command": "G28"}).status_code
        == 409
    )
    ScriptedTransport.instances[0].replies = {
        **REPLIES,
        "M112": ["Error:Printer halted. kill() called!"],
    }
    r = c.post("/firmware/printers/command", json={"port": port, "command": "M112"})
    assert r.status_code == 200, r.text  # the board's halt line is the stop's answer
    assert any("halted" in line for line in r.json()["lines"])
    assert ScriptedTransport.instances[0].sent[-1] == "M112"

    # Release drops the latch with the link.
    c.post("/firmware/printers/control", json={"port": port, "armed": True})
    c.post("/firmware/printers/release", json={"port": port})
    assert (
        c.get("/firmware/printers/info", params={"port": port}).json()["control"]["armed"] is False
    )


def test_the_stop_disarms_the_latch(fake_arduino_cli, fresh_task_runner, scripted_links):
    """A stop goes whatever the latch says, and an armed latch goes down with it, said in
    the log: what moves the machine next is armed again by a person."""
    c = TestClient(app)
    port = "/dev/ttyFAKE1"
    c.post("/firmware/printers/control", json={"port": port, "armed": True}).raise_for_status()
    r = c.post("/firmware/printers/command", json={"port": port, "command": "M104 S200"})
    assert r.status_code == 200 and r.json()["control"]["armed"] is True
    ScriptedTransport.instances[0].replies = {
        **REPLIES,
        "M112": ["Error:Printer halted. kill() called!"],
    }
    r = c.post("/firmware/printers/command", json={"port": port, "command": "M112"})
    assert r.status_code == 200, r.text
    assert r.json()["control"]["armed"] is False
    log = scripted_links.log_for(port).since(0)["entries"]
    assert any(e["kind"] == "sys" and e["text"] == "control disarmed by the stop" for e in log)
    r = c.post("/firmware/printers/command", json={"port": port, "command": "M104 S200"})
    assert r.status_code == 409 and "not armed" in r.json()["detail"]


def test_the_emergency_stop_is_written_ahead_of_an_exchange_in_flight():
    """M112 waits for no exchange: sent while a homing holds the link, waiting for its
    `ok`, it is on the wire at once, and the homing ends with the board's halt line."""
    halt = "Error:Printer halted. kill() called!"
    transport = ScriptedTransport(
        "/dev/ttyFAKE1", 115200, replies={**REPLIES, "G28": [], "M112": [halt]}
    )
    link = gcode.GcodeLink("/dev/ttyFAKE1", 115200, transport)
    homing: dict = {}

    def home():
        try:
            gcode.control_printer(link, "G28", timeout=3)
        except ToolchainError as exc:
            homing["ended"] = str(exc)

    thread = threading.Thread(target=home)
    thread.start()
    deadline = time.monotonic() + 5
    while "G28" not in transport.sent and time.monotonic() < deadline:
        time.sleep(0.01)
    assert transport.sent[-1] == "G28"
    lines = gcode.control_printer(link, "M112")
    # Written while the homing still holds the link; the homing reads the reply.
    assert transport.sent[-2:] == ["G28", "M112"] and thread.is_alive() is True
    assert lines == []
    thread.join(10)
    assert "halted" in homing["ended"]
    sent = [e["text"] for e in link.log.since(0)["entries"] if e["kind"] == "tx"]
    assert sent[-2:] == ["G28", "M112"]


def test_the_control_latch_runs_on_its_own_clock_not_the_wall_clock(monkeypatch):
    """A step of the wall clock -- NTP, a suspend -- neither ends an armed window nor
    lengthens one."""
    latch = gcode.ControlLatch()
    latch.arm("/dev/x", ttl=60)
    wall = time.time
    monkeypatch.setattr(gcode.time, "time", lambda: wall() + 3600)  # an hour ahead
    assert latch.armed("/dev/x") is True
    assert 59 < latch.seconds_left("/dev/x") <= 60
    monkeypatch.setattr(gcode.time, "time", lambda: wall() - 3600)  # an hour behind
    assert latch.seconds_left("/dev/x") <= 60


def test_simulator_honours_controls(monkeypatch):
    monkeypatch.setenv("APOTHECARY_SIMULATED_PRINTER", "idle")
    link = gcode.GcodeLink("/dev/ttySIM", 115200, gcode.SimulatedPrinter("/dev/ttySIM", 115200))
    gcode.control_printer(link, "M104 S50")
    gcode.control_printer(link, "M140 S40")
    st = gcode.poll_printer(link)
    assert st.hotends[0].target == 50.0 and abs(st.hotends[0].actual - 50) < 1
    assert st.bed.target == 40.0
    gcode.control_printer(link, "G28")
    gcode.control_printer(link, "G91")
    gcode.control_printer(link, "G1 X10 Z-1 F3000")
    gcode.control_printer(link, "G90")
    st = gcode.poll_printer(link)
    assert st.position == {"x": 10.0, "y": 0.0, "z": -1.0, "e": 0.0}
    gcode.control_printer(link, "M24")
    assert gcode.poll_printer(link).state == "printing"
    gcode.control_printer(link, "M25")
    assert gcode.poll_printer(link).state == "idle"
    assert any("halted" in line for line in gcode.control_printer(link, "M112"))
    with pytest.raises(ToolchainError, match="halted"):
        gcode.poll_printer(link)


def test_simulated_dwells_scale_with_the_speed_setting(monkeypatch):
    monkeypatch.delenv("APOTHECARY_SIMULATED_SPEED", raising=False)
    assert gcode.SimulatedPrinter("/dev/ttySIM", 115200).dwell_scale == 1.0
    monkeypatch.setenv("APOTHECARY_SIMULATED_SPEED", "0.1")
    printer = gcode.SimulatedPrinter("/dev/ttySIM", 115200)
    slept = []
    monkeypatch.setattr(gcode.time, "sleep", slept.append)
    # 1.5 s, and 9 s capped at 2 s: at a tenth, 0.15 s and 0.2 s.
    printer.write(b"G4 P1500\nG4 S9\n")
    assert slept == pytest.approx([0.15, 0.2])


def test_a_simulated_bed_is_the_same_at_a_place_however_many_polls_came_before():
    """The bed's roughness is seeded by the port and the place, not drawn from the
    temperatures' wobble: a picture of a reading is the same on every run."""
    first = gcode.SimulatedPrinter("/dev/ttyFAKE1", 115200)
    probed = first._grid_lines()
    for _ in range(7):
        first._reply("M105")
    assert first._grid_lines() == probed
    assert gcode.SimulatedPrinter("/dev/ttyFAKE1", 115200)._grid_lines() == probed
    assert gcode.SimulatedPrinter("/dev/ttyFAKE2", 115200)._grid_lines() != probed


def test_a_simulated_print_held_at_a_fraction_stays_there(monkeypatch):
    monkeypatch.setenv("APOTHECARY_SIMULATED_PRINTER", "printing")
    monkeypatch.setenv("APOTHECARY_SIMULATED_PROGRESS", "0.41")
    printer = gcode.SimulatedPrinter("/dev/ttyFAKE1", 115200)
    printer._t0 -= 30  # half a minute of printing, which a held print does not see
    assert printer._reply("M27") == [f"SD printing byte {int(358856 * 0.41)}/358856", "ok"]
    assert printer._reply("M31")[0] == "echo:Print time: 0m 24s"
    monkeypatch.delenv("APOTHECARY_SIMULATED_PROGRESS")
    moving = gcode.SimulatedPrinter("/dev/ttyFAKE1", 115200)
    moving._t0 -= 30
    byte = int(moving._reply("M27")[0].split()[-1].split("/")[0])
    assert byte == pytest.approx(358856 * 0.5, rel=0.01)


# --- the monitor's address never reflects a raw port; polls carry the latch ---------------


def test_the_monitor_address_drops_a_bad_port_and_quotes_a_good_one(fake_arduino_cli):
    c = TestClient(app)
    for bad in ('";alert(1);//', "</script><script>alert(2)</script>"):
        r = c.get("/firmware/monitor", params={"port": bad}, follow_redirects=False)
        assert r.status_code == 307 and r.headers["location"] == "/viewer/sites/garage"
    r = c.get("/firmware/monitor", params={"port": "/dev/ttyFAKE1"}, follow_redirects=False)
    assert r.headers["location"].endswith("?machine=%2Fdev%2FttyFAKE1")
    assert c.get("/firmware/monitor", follow_redirects=False).headers["location"] == (
        "/viewer/sites/garage"
    )


def test_status_poll_reports_held_link_and_latch(
    fake_arduino_cli, fresh_task_runner, scripted_links
):
    c = TestClient(app)
    port = "/dev/ttyFAKE1"
    body = c.get("/firmware/printers/status", params={"port": port}).json()
    assert body["held"] is True and body["control"] == {
        "port": port,
        "armed": False,
        "seconds_left": 0,
        "cautioned": False,
    }
    c.post("/firmware/printers/control", json={"port": port, "armed": True})
    body = c.get("/firmware/printers/status", params={"port": port}).json()
    assert body["control"]["armed"] is True
    # A failed poll drops the link and, with it, the latch -- and says so.
    ScriptedTransport.instances[0].replies = {"M105": []}
    body = c.get("/firmware/printers/status", params={"port": port}).json()
    assert (
        body["state"] == "offline" and body["held"] is False and body["control"]["armed"] is False
    )


# --- where a port is pinned, for the board view -----------------------------------------


def test_where_a_port_is_pinned_carries_the_geometry_a_view_needs(fake_arduino_cli, garage):
    c = TestClient(app)
    assert (
        c.get("/firmware/printers/where", params={"port": "/dev/ttyFAKE1"}).json()["board"] is None
    )
    c.put(f"/sites/garage/nodes/{BOARD}/device", json={"identity": "/dev/ttyFAKE1"})
    where = c.get("/firmware/printers/where", params={"port": "/dev/ttyFAKE1"}).json()
    assert where["site"] == "garage" and where["board"]["path"] == BOARD
    assert where["board"]["footprint"]["max"] == [102.0, 74.0, 15.0]
    assert where["printer"]["path"] == "printer_1"
    assert where["printer"]["build_volume"] == [220.0, 220.0, 250.0]
    # The printer is an Ender 3 drawn as it is: its bed is 95 mm up and its
    # build volume starts where the model says, not centred on the footprint.
    assert where["printer"]["build_origin"] == [90.0, 100.0, 95.0]
    assert where["printer"]["base_height"] == 95.0
    # World positions: the board sits in the electronics box under the bed at
    # the printer's front left (the box at 66, 40, 21; the board 14, 50, 5 in it).
    p, b = where["printer"]["position"], where["board"]["position"]
    assert (b["x"] - p["x"], b["y"] - p["y"], b["z"] - p["z"]) == (80.0, 90.0, 26.0)
    c.delete(f"/sites/garage/nodes/{BOARD}/device")
    # A pin on the printer itself: the board is the printer, and there is no separate printer.
    c.put("/sites/garage/nodes/printer_1/device", json={"identity": "/dev/ttyFAKE1"})
    where = c.get("/firmware/printers/where", params={"port": "/dev/ttyFAKE1"}).json()
    assert where["board"]["path"] == "printer_1" and where["printer"] is None
    c.delete("/sites/garage/nodes/printer_1/device")


# --- bed leveling: Marlin's mesh read, a probe run as a job, and its records ------------

MESH_REPORT = [
    "Bilinear Leveling Grid:",
    "      0      1      2",
    " 0 -0.150 +0.000 +0.150",
    " 1 -0.100 +0.050 +0.200",
    " 2 -0.050 +0.100 +0.250",
    "",
    "Subdivided with CATMULL ROM LEVELING GRID:",
    "       0       1       2       3       4",
    " 0 -0.1500 -0.0750 +0.0000 +0.0750 +0.1500",
    " 1 -0.1250 -0.0500 +0.0250 +0.1000 +0.1750",
    " 2 -0.1000 -0.0250 +0.0500 +0.1250 +0.2000",
    " 3 -0.0750 +0.0000 +0.0750 +0.1500 +0.2250",
    " 4 -0.0500 +0.0250 +0.1000 +0.1750 +0.2500",
    "echo:Bed Leveling ON",
    "echo:Fade Height 10.00",
    "ok",
]

# What Marlin's G29 at verbosity 3 says of each point as it probes it (probe.cpp): where
# the probe stood, column by column, each column back and forth along Y.
GRID = [[-0.15, 0.0, 0.15], [-0.1, 0.05, 0.2], [-0.05, 0.1, 0.25]]  # MESH_REPORT's
PROBED_X, PROBED_Y = (10.0, 93.0, 176.0), (10.0, 110.0, 210.0)
PROBED = [
    f"Bed X: {PROBED_X[i]:.2f} Y: {PROBED_Y[j]:.2f} Z: {GRID[j][i]:.2f}"
    for i in range(3)
    for j in (range(3) if i % 2 == 0 else reversed(range(3)))
]

LEVELING = {
    **REPLIES,
    "G28": ["ok"],
    gcode.PROBE_BED: [
        "echo:busy: processing",
        *PROBED,
        "echo:busy: processing",
        *MESH_REPORT[:6],
        "ok",
    ],
    "M420 V": MESH_REPORT,
    "M851": ["echo:  M851 X-44.00 Y-10.00 Z-3.15 ; (mm)", "ok"],
}


def test_a_probe_that_says_its_points_places_the_grid_and_one_that_does_not_is_estimated():
    points = gcode.parse_probed_points(["echo:busy: processing", *PROBED, "ok"])
    assert len(points) == 9 and points[0] == [10.0, 10.0, -0.15]
    mesh = gcode.parse_meshes(MESH_REPORT)[0]
    assert gcode.probed_area(points, mesh) == {
        "min": {"x": 10.0, "y": 10.0},
        "max": {"x": 176.0, "y": 210.0},
    }
    # Points that are not the grid's place nothing: one missing, or another grid's.
    assert gcode.probed_area(points[:-1], mesh) is None
    assert gcode.probed_area(points, [row[:2] for row in mesh]) is None
    assert gcode.probed_area([], mesh) is None
    assert gcode.parse_probed_points(MESH_REPORT) == []


def test_parse_meshes_reads_the_grid_and_the_subdivided_one():
    grids = gcode.parse_meshes(MESH_REPORT)
    assert len(grids) == 2
    assert grids[0] == [[-0.15, 0.0, 0.15], [-0.1, 0.05, 0.2], [-0.05, 0.1, 0.25]]
    assert len(grids[1]) == 5 and all(len(row) == 5 for row in grids[1])
    assert grids[1][4][4] == 0.25
    # A board that stores its mesh answers M503 with one point per line; those gather too.
    points = [
        "echo:  G29 W I0 J0 Z-0.10000",
        "echo:  G29 W I1 J0 Z0.10000",
        "echo:  G29 W I0 J1 Z0.00000",
        "echo:  G29 W I1 J1 Z0.20000",
        "ok",
    ]
    assert gcode.parse_meshes(points) == [[[-0.1, 0.1], [0.0, 0.2]]]
    assert gcode.parse_meshes(["echo:Bed Leveling OFF", "ok"]) == []


def test_mesh_stats_reports_range_tilt_and_corners():
    stats = gcode.mesh_stats([[-0.15, 0.0, 0.15], [-0.1, 0.05, 0.2], [-0.05, 0.1, 0.25]])
    assert stats["rows"] == 3 and stats["cols"] == 3
    assert stats["min"] == -0.15 and stats["max"] == 0.25 and stats["range"] == 0.4
    assert stats["mean"] == 0.05
    # The plane is z = 0.15*x + 0.05*y - 0.15: 0.3 mm of rise across X, 0.1 across Y.
    assert stats["tilt_x"] == pytest.approx(0.3) and stats["tilt_y"] == pytest.approx(0.1)
    assert stats["corners"] == {
        "front_left": -0.2,
        "front_right": 0.1,
        "back_left": -0.1,
        "back_right": 0.2,
    }
    assert gcode.mesh_stats([]) == {"rows": 0, "cols": 0}
    assert gcode.mesh_stats([[0.3]])["tilt_x"] == 0.0


def test_parse_probe_offset_and_leveling_state():
    assert gcode.parse_probe_offset(LEVELING["M851"]) == {"x": -44.0, "y": -10.0, "z": -3.15}
    assert gcode.parse_probe_offset(["ok"]) is None
    assert gcode.parse_leveling_state(MESH_REPORT) is True
    assert gcode.parse_leveling_state(["echo:Bed Leveling OFF"]) is False
    assert gcode.parse_leveling_state(["ok"]) is None


def test_the_probe_codes_are_controls_within_bounds():
    assert gcode.normalise_control("g29") == "G29"
    assert gcode.normalise_control("G30 X110 Y110") == "G30 X110 Y110"
    assert gcode.normalise_control("M420 S1") == "M420 S1"
    with pytest.raises(ValueError):
        gcode.normalise_control("G30 X1000 Y10")  # off the bed
    with pytest.raises(ValueError):
        gcode.normalise_control("G29 P1")  # only the plain probe


def test_simulator_answers_the_leveling_codes(monkeypatch):
    monkeypatch.setenv("APOTHECARY_SIMULATED_PRINTER", "idle")
    link = gcode.GcodeLink("/dev/ttySIM", 115200, gcode.SimulatedPrinter("/dev/ttySIM", 115200))
    probed = gcode.control_printer(link, "G29")
    assert probed[0].startswith("echo:busy") and probed[-1] == "ok"
    assert gcode.parse_probed_points(probed) == []  # a plain G29 says no place
    said = gcode.parse_probed_points(link.command(gcode.PROBE_BED))
    assert len(said) == 25
    assert gcode.probed_area(said, gcode.parse_meshes(probed)[0]) == {
        "min": {"x": 10.0, "y": 10.0},
        "max": {"x": 176.0, "y": 210.0},
    }
    grids = gcode.parse_meshes(link.command("M420 V"))
    assert len(grids) == 1 and len(grids[0]) == 5 and len(grids[0][0]) == 5
    stats = gcode.mesh_stats(grids[0])
    assert 0.3 < stats["range"] < 1.2 and stats["tilt_x"] > 0 > stats["tilt_y"]
    assert gcode.parse_probe_offset(link.command("M851")) == {"x": -44.0, "y": -10.0, "z": -3.15}
    hit = gcode.control_printer(link, "G30 X110 Y110")
    assert hit[0].startswith("Bed X: 110.00 Y: 110.00 Z: ") and hit[-1] == "ok"
    assert abs(float(hit[0].rsplit(" ", 1)[1])) < 0.5


def test_leveling_job_homes_probes_reads_and_saves(fake_arduino_cli, scripted_links):
    port = "/dev/ttyFAKE1"
    gate = threading.Event()

    class SlowProbe(ScriptedTransport):
        def write(self, data):
            if data.decode().strip() == gcode.PROBE_BED:
                gate.wait(5)  # a probe takes minutes; the test says when it is done
            super().write(data)

    scripted_links.factory = SlowProbe
    for t in ScriptedTransport.instances:
        t.replies = LEVELING
    with pytest.raises(gcode.ControlNotArmed):
        devices.start_leveling(port, probe=True, links=scripted_links)
    scripted_links.control.arm(port)
    job = devices.start_leveling(port, probe=True, note="after new springs", links=scripted_links)
    ScriptedTransport.instances[0].replies = LEVELING
    for _ in range(200):
        if job.stage == "probing":
            break
        time.sleep(0.01)
    assert job.stage == "probing" and job.snapshot()["running"] is True
    # While the probe runs the port is spoken for: polls say so without touching
    # it, queries and controls are refused, the emergency stop is not.
    st = devices.printer_status(port, links=scripted_links)
    assert st.job["kind"] == "leveling" and st.job["stage"] == "probing"
    with pytest.raises(PortHeld, match="bed reading holds the port"):
        devices.printer_query(port, "M105", links=scripted_links)
    with pytest.raises(PortHeld, match="bed reading holds the port"):
        devices.printer_control(port, "G28", links=scripted_links)
    with pytest.raises(PortHeld, match="holds the port"):
        devices.start_leveling(port, probe=False, links=scripted_links)
    gate.set()
    job.thread.join(5)
    assert job.stage == "saved" and job.error is None and job.record is not None
    sent = ScriptedTransport.instances[0].sent
    assert sent.index("G28") < sent.index("G29 V3") < sent.index("M420 V") < sent.index("M851")
    rec = job.record
    assert rec.method == "probe" and rec.note == "after new springs"
    assert rec.mesh == [[-0.15, 0.0, 0.15], [-0.1, 0.05, 0.2], [-0.05, 0.1, 0.25]]
    assert rec.subdivided is not None and len(rec.subdivided) == 5
    assert rec.stats["range"] == 0.4 and rec.leveling_on is True
    assert rec.probe_offset == {"x": -44.0, "y": -10.0, "z": -3.15}
    assert rec.hotend_c == 22.3 and rec.bed_c == 23.59
    # Where the probe said each point lies, and so where the grid does.
    assert len(rec.points) == 9 and [10.0, 10.0, -0.15] in rec.points
    assert rec.area == {"min": {"x": 10.0, "y": 10.0}, "max": {"x": 176.0, "y": 210.0}}
    assert PROBED[0] in rec.lines and "echo:busy: processing" not in rec.lines
    assert rec.firmware == "Marlin TH3D UFW 2.94a (Jan 17 2025 11:35:34)"
    assert "echo:Bed Leveling ON" in rec.lines
    saved = devices.leveling_records(port)
    assert [r.id for r in saved] == [rec.id] and devices.leveling_record(rec.id) == rec
    assert devices.leveling_records("/dev/ttyOTHER") == []
    assert (devices.leveling_dir() / f"{rec.id}.json").is_file()
    # The port is free again, and the poll goes to the board.
    assert devices.printer_status(port, links=scripted_links).job is None
    # A read without a probe needs no latch and moves nothing.
    scripted_links.control.disarm(port)
    job = devices.start_leveling(port, probe=False, links=scripted_links)
    job.thread.join(5)
    assert job.stage == "saved" and job.record.method == "read"
    assert job.record.points is None and job.record.area is None  # the stored mesh says no place
    assert sent.count("G29 V3") == 1 and sent.count("G28") == 1
    assert len(devices.leveling_records(port)) == 2


class OneMillisecond(datetime):
    """A clock stopped at one moment: whatever a module stamps by it is made in the same
    millisecond, as two records made close together on a fast machine are."""

    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 10, 14, 12, 0, 0, 123456, tzinfo=timezone.utc)


def test_two_bed_readings_in_one_millisecond_are_both_kept(
    fake_arduino_cli, scripted_links, monkeypatch
):
    """A reading's id is the moment to the millisecond and the port. A second reading in
    the same millisecond takes that id with -2 after it, and the first is not written over."""
    port = "/dev/ttyFAKE1"

    class Reads(ScriptedTransport):
        def __init__(self, port, baud):
            super().__init__(port, baud, replies=LEVELING)

    scripted_links.factory = Reads
    monkeypatch.setattr(devices, "datetime", OneMillisecond)
    first = devices.start_leveling(port, probe=False, note="first", links=scripted_links)
    first.thread.join(5)
    second = devices.start_leveling(port, probe=False, note="second", links=scripted_links)
    second.thread.join(5)
    assert first.stage == second.stage == "saved" and first.record.at == second.record.at
    assert sorted(r.note for r in devices.leveling_records(port)) == ["first", "second"]
    assert first.record.id == "20261014T120000.123-dev_ttyFAKE1"
    assert second.record.id == "20261014T120000.123-dev_ttyFAKE1-2"
    kept = {r.id: r.note for r in devices.leveling_records(port)}
    assert kept == {first.record.id: "first", second.record.id: "second"}
    assert devices.leveling_record(second.record.id) == second.record
    assert second.snapshot()["record_id"] == second.record.id


def test_a_bed_probed_hot_is_heated_soaked_probed_twice_and_turned_off(
    fake_arduino_cli, scripted_links
):
    """Probe hot: the bed heated and waited for (M190), held, homed and probed twice --
    a reading each, noted how and which -- and turned off after; a probe that fails turns
    it off all the same, and what cannot be asked is refused before the port is touched."""
    port = "/dev/ttyFAKE1"
    scripted_links.control.arm(port)
    devices.printer_status(port, links=scripted_links)
    hot = {**LEVELING, "M190 S60": ["ok"], "M140 S0": ["ok"]}
    ScriptedTransport.instances[0].replies = hot
    job = devices.start_leveling(
        port, probe=True, heat_c=60, soak_s=0, times=2, note="shims in", links=scripted_links
    )
    job.thread.join(5)
    assert job.stage == "saved" and job.error is None, job.error
    sent = ScriptedTransport.instances[0].sent
    probes = [i for i, line in enumerate(sent) if line == gcode.PROBE_BED]
    assert len(probes) == 2
    assert sent.index("M190 S60") < sent.index("G28") < probes[0] < probes[1]
    assert sent[-1] == "M140 S0"
    first, second = job.records
    assert first.note == "heated 60 C, soaked 0 s, 1 of 2, shims in"
    assert second.note == "heated 60 C, soaked 0 s, 2 of 2, shims in"
    assert job.snapshot()["record_ids"] == [first.id, second.id]
    assert [r.id for r in devices.leveling_records(port)][:2] == [second.id, first.id]
    # A probe that fails: the bed is turned off all the same.
    ScriptedTransport.instances[0].replies = {**hot, gcode.PROBE_BED: ["Error:Probing failed"]}
    ScriptedTransport.instances[0].sent.clear()
    job = devices.start_leveling(port, probe=True, heat_c=60, links=scripted_links)
    job.thread.join(5)
    assert job.stage == "failed" and ScriptedTransport.instances[0].sent[-1] == "M140 S0"
    for asked, said in (
        ({"probe": False, "heat_c": 60}, "probed: a stored mesh is read cold"),
        ({"heat_c": 140}, "at most 130"),
        ({"times": 3}, "once or twice"),
    ):
        with pytest.raises(ValueError, match=said):
            devices.start_leveling(port, links=scripted_links, **asked)


def test_leveling_job_reports_a_board_that_will_not_probe(fake_arduino_cli, scripted_links):
    port = "/dev/ttyFAKE1"
    scripted_links.control.arm(port)
    devices.printer_status(port, links=scripted_links)
    ScriptedTransport.instances[0].replies = {**LEVELING, gcode.PROBE_BED: ["Error:Probing failed"]}
    job = devices.start_leveling(port, probe=True, links=scripted_links)
    job.thread.join(5)
    assert job.stage == "failed" and "Probing failed" in job.error
    assert job.record is None and devices.leveling_records(port) == []
    log = scripted_links.log_for(port).since(0)["entries"]
    assert any(e["kind"] == "sys" and "bed reading failed" in e["text"] for e in log)


def test_leveling_routes(fake_arduino_cli, fresh_task_runner, scripted_links):
    c = TestClient(app)
    port = "/dev/ttyFAKE1"
    assert c.get("/firmware/printers/level", params={"port": port}).json() == {
        "port": port,
        "running": False,
        "stage": None,
    }
    assert c.get("/firmware/printers/leveling", params={"port": port}).json() == []
    assert c.get("/firmware/printers/leveling/nope").status_code == 404
    assert c.get("/firmware/printers/level", params={"port": "bad port"}).status_code == 422
    # The listing filters take one port or "" for every port, and nothing else.
    assert c.get("/firmware/printers/leveling", params={"port": ""}).json() == []
    assert c.get("/firmware/printers/leveling", params={"port": "bad"}).status_code == 422
    assert c.get("/jobs", params={"machine": "bad"}).status_code == 422

    r = c.post("/firmware/printers/level", json={"port": port, "probe": True})
    assert r.status_code == 409 and "arm control" in r.json()["detail"]
    c.post("/firmware/printers/control", json={"port": port, "armed": True})
    c.get("/firmware/printers/status", params={"port": port})  # opens the link
    ScriptedTransport.instances[0].replies = LEVELING
    r = c.post("/firmware/printers/level", json={"port": port, "probe": True, "note": "first"})
    assert r.status_code == 202 and r.json()["kind"] == "leveling"
    for _ in range(500):
        job = c.get("/firmware/printers/level", params={"port": port}).json()
        if not job["running"]:
            break
        time.sleep(0.01)
    assert job["stage"] == "saved" and job["record_id"]
    records = c.get("/firmware/printers/leveling", params={"port": port}).json()
    assert len(records) == 1 and records[0]["id"] == job["record_id"]
    assert records[0]["note"] == "first" and records[0]["stats"]["rows"] == 3
    assert "lines" not in records[0] and "subdivided" not in records[0]
    full = c.get(f"/firmware/printers/leveling/{job['record_id']}").json()
    assert full["mesh"][2][2] == 0.25 and len(full["subdivided"]) == 5
    assert full["lines"][-1].startswith("ok T:")  # the temperatures, last of the reading
    assert c.get("/firmware/printers/leveling").json()[0]["port"] == port


# --- host printing: a file streamed one line per ok, with the polls between ------------

SMALL_PRINT = """; a sliced file, as a slicer writes one
M140 S60 ; bed
M104 S200
G28
G90
G1 Z0.2 F600
G1 X10 Y10 E0.5 F1200 ; first line
G1 X20 Y10 E1.0
(a bracket comment) G1 X20 Y20 E1.5
M107
M104 S0
M140 S0
M84
"""


def test_check_gcode_counts_lines_and_refuses_what_it_must():
    total, problems = gcode.check_gcode(SMALL_PRINT)
    assert total == 12 and problems == []
    total, problems = gcode.check_gcode("G28\nM500\nM104 S310\nM190 R140\nM997\n")
    assert total == 5
    assert problems == [
        "line 2: M500 saves settings to EEPROM",
        "line 3: M104 asks for 310 degC, above 300",
        "line 4: M190 asks for 140 degC, above 130",
        "line 5: M997 starts a firmware update",
    ]
    assert gcode.strip_gcode("  g1  x10 ; move") == "G1 X10"
    assert gcode.line_timeout("M109 S200") == gcode.PRINT_SLOW_TIMEOUT_S
    assert gcode.line_timeout("G1 X1") == gcode.PRINT_LINE_TIMEOUT_S


def test_print_files_are_kept_checked_and_forgotten(fake_arduino_cli):
    kept = devices.save_print_file("Bracket v2.gcode", SMALL_PRINT.encode(), machine="printer")
    assert kept.name == "Bracket v2.gcode" and kept.lines == 12 and kept.problems == []
    assert kept.id.endswith("-Bracket_v2") and kept.size == len(SMALL_PRINT)
    bad = devices.save_print_file("../../evil.gcode", b"M500\n", machine="printer")
    assert bad.problems == ["line 1: M500 saves settings to EEPROM"]
    assert "/" not in bad.id and (devices.prints_dir() / f"{bad.id}.gcode").is_file()
    assert [f.id for f in devices.print_files()] == [bad.id, kept.id]
    assert devices.print_file(kept.id) == kept and devices.print_file("nope") is None
    assert devices.delete_print_file(bad.id) is True
    assert devices.delete_print_file(bad.id) is False
    assert [f.id for f in devices.print_files()] == [kept.id]


@pytest.mark.parametrize("file_id", [".hidden", ".", "..", "..x", "-", "a/b"])
def test_an_id_of_another_shape_names_no_kept_file(fake_arduino_cli, file_id):
    """A kept file's id starts with its keeping time: one that starts with a dot or holds
    a separator names no file, to read, delete or print, even one in the prints folder."""
    private_folder(devices.prints_dir())
    for suffix in (".gcode", ".json"):
        (devices.prints_dir() / f".hidden{suffix}").write_text("{}", encoding="utf-8")
    assert devices.print_file(file_id) is None
    assert devices.delete_print_file(file_id) is False
    assert (devices.prints_dir() / ".hidden.gcode").is_file()
    with pytest.raises(ValueError):
        PrintRequest(port="/dev/ttyFAKE1", file_id=file_id)


def test_two_files_kept_in_one_millisecond_are_both_kept(fake_arduino_cli, monkeypatch):
    """A kept file's id is the moment to the millisecond and its name. A second file of
    the same name kept in the same millisecond takes that id with -2 after it, and the
    first file's lines are still its own."""
    monkeypatch.setattr(devices, "datetime", OneMillisecond)
    first = devices.save_print_file("cube.gcode", b"G28\n", machine="printer")
    second = devices.save_print_file("cube.gcode", b"G28\nG1 X5\n", machine="printer")
    assert sorted(f.lines for f in devices.print_files()) == [1, 2]
    assert first.id == "20261014T120000.123-cube" and second.id == "20261014T120000.123-cube-2"
    assert {f.id: f.lines for f in devices.print_files()} == {first.id: 1, second.id: 2}
    assert (devices.prints_dir() / f"{first.id}.gcode").read_text(encoding="utf-8") == "G28\n"
    assert devices.print_file(second.id) == second


def test_the_same_file_kept_again_is_the_file_already_kept_now_the_newest(fake_arduino_cli):
    """The same bytes under the same name for the same kind of machine are one file:
    kept again, it is the file already kept, listed first. Another name, another kind or
    other bytes is another file."""
    cube = devices.save_print_file("cube.gcode", b"G28\n", machine="printer")
    other = devices.save_print_file("other.gcode", b"G28\n", machine="printer")
    again = devices.save_print_file("cube.gcode", b"G28\n", machine="printer")
    assert again.id == cube.id and again.uploaded_at > cube.uploaded_at
    assert [f.id for f in devices.print_files()] == [cube.id, other.id]
    assert devices.print_file(cube.id) == again
    assert len(list(devices.prints_dir().glob("*.gcode"))) == 2
    for name, data, machine in [
        ("cube.gcode", b"G28\n", "router"),
        ("cube.gcode", b"G28\nG1 X5\n", "printer"),
    ]:
        assert devices.save_print_file(name, data, machine=machine).id != cube.id
    assert len(devices.print_files()) == 4


PRINTER_START = """; the start printer_1's slices send, then two layers
M140 S60
M104 S220
G28 ; home all axis
M190 S60 ; wait for bed temp to stabilize
G29 V3 ; probe the bed, saying each point
M420 S1 V ; levelling on
M109 S220 ; wait for nozzle temp to stabilize
G1 X5 Y20 E1 F1200 ; purge
;LAYER_CHANGE
G1 X20 Y10 E1.5
;LAYER_CHANGE
G1 X20 Y20 E2
M84
"""


@pytest.fixture
def let_go():
    """The gates a test holds a print at, and its prints. At the test's end, whatever
    failed, every gate is opened and every print's thread waited for, while the test's
    state folder is still the one its jobs began in; a thread that does not end fails the
    test, as it would end its job after the test had handed that folder back."""
    held = {"gates": [], "jobs": []}
    yield held
    for gate in held["gates"]:
        gate.set()
    alive = []
    for job in held["jobs"]:
        job.thread.join(30)
        if job.thread.is_alive():
            alive.append(job.job.id)
    assert not alive, f"prints still running at the test's end: {alive}"


def test_a_print_s_stage_is_the_line_in_flight_s_and_a_pause_holds_any_of_them(
    fake_arduino_cli, scripted_links, monkeypatch, let_go
):
    port = "/dev/ttyFAKE1"
    kept = devices.save_print_file("start.gcode", PRINTER_START.encode(), machine="printer")
    told = []
    announce = devices.PrintJob._announce

    def told_too(self):
        if not told or told[-1] != self.stage:
            told.append(self.stage)
        announce(self)

    monkeypatch.setattr(devices.PrintJob, "_announce", told_too)
    # The test holds the print at a line of each stage of its start, and on its first layer.
    gates = {line: threading.Event() for line in ("M140", "G28", "M190", "G29", "G1 X20 Y10")}
    let_go["gates"] += list(gates.values())

    class Held(ScriptedTransport):
        def write(self, data):
            line = data.decode().strip()
            for start, gate in gates.items():
                if line.startswith(start):
                    gate.wait(5)
            super().write(data)

    def held_in(stage, line):
        # The print is held with `line` in flight, in `stage`.
        gate = gates[line]
        for _ in range(300):
            if job.stage == stage and (job.current or "").startswith(line):
                break
            time.sleep(0.01)
        assert job.stage == stage and job.snapshot()["stage"] == stage
        assert job.current.startswith(line)
        job.pause()
        assert job.stage == "paused"
        gate.set()
        time.sleep(0.2)
        assert job.stage == "paused"
        job.resume()
        assert job.stage == stage

    scripted_links.factory = Held
    scripted_links.control.arm(port)
    job = devices.start_print(port, kept.id, links=scripted_links)
    let_go["jobs"].append(job)
    for stage, line in (("starting", "M140"), ("homing", "G28"), ("heating", "M190"),
                        ("probing", "G29"), ("first layer", "G1 X20 Y10")):
        held_in(stage, line)
    job.thread.join(30)
    assert not job.thread.is_alive()

    assert job.stage == "done" and job.error is None
    # The start's lines that are no heating, homing or probing (the temperatures set,
    # levelling on, the purge) keep the stage they are in: `starting`, then the one before.
    # A pause holds the print in each, and a resume gives it back.
    assert told == ["starting", "paused", "starting", "homing", "paused", "homing", "heating",
                    "paused", "heating", "probing", "paused", "probing", "heating",
                    "first layer", "paused", "first layer", "printing"]
    assert devices.print_phase("g28 X") == "homing" and devices.print_phase("G280") is None
    # The job's record keeps each stage and when it began, in order, the end's among them.
    stages = job.record.detail["stages"]
    assert [s["stage"] for s in stages] == [*told, "done"]
    began = [datetime.fromisoformat(s["from"]) for s in stages]
    assert began == sorted(began) and began[0] >= job.record.started_at
    assert jobs.get(job.record.id).detail["stages"] == stages


def test_a_file_that_marks_no_layers_is_printing_from_its_first_line(
    fake_arduino_cli, scripted_links, let_go
):
    port = "/dev/ttyFAKE1"
    square = (Path(__file__).resolve().parents[1] / "docs" / "validation" / "dry-run-square.gcode").read_bytes()
    kept = devices.save_print_file("dry-run-square.gcode", square, machine="printer")
    scripted_links.control.arm(port)
    job = devices.start_print(port, kept.id, links=scripted_links)
    let_go["jobs"].append(job)
    job.thread.join(30)

    assert not job.thread.is_alive()
    assert [s["stage"] for s in job.record.detail["stages"]] == [
        "starting", "printing", "homing", "printing", "done"]


def test_a_park_for_the_camera_is_the_jobs_parked_stage_from_the_spot_until_it_is_back(
    fake_arduino_cli, scripted_links, let_go
):
    """slicer/parking.py's marks: ``parked`` once the head stands at its spot (after the
    board has answered M400), held through the hold and the way back, then the print's own
    stage again."""
    from apothecary.slicer import parking

    port = "/dev/ttyFAKE1"
    text, did = parking.parked(
        "G90\nM83\n" + PRINTER_START.replace("G1 X20 Y10 E1.5", "G1 X20 Y10 Z0.4 E1.5"),
        parking.Kept(every=1, hold=0.5),
        (5.0, 220.0, False),
    )
    assert did.layers == [2]
    kept = devices.save_print_file("parked.gcode", text.encode(), machine="printer")
    scripted_links.control.arm(port)
    job = devices.start_print(port, kept.id, links=scripted_links)
    let_go["jobs"].append(job)
    job.thread.join(30)

    assert not job.thread.is_alive()
    assert [s["stage"] for s in job.record.detail["stages"]][-4:] == [
        "first layer", "parked", "printing", "done"]


@pytest.mark.parametrize("mark", ["  ;LAYER_CHANGE", "G1 X20 Y20 E2 ;LAYER_CHANGE"])
def test_a_layer_mark_is_one_at_the_start_of_a_line_and_only_there(
    fake_arduino_cli, scripted_links, let_go, mark
):
    # A marker indented, or in a comment after a move, marks no layer: the file marks none,
    # and it is printing from its first line rather than in its start to the end.
    port = "/dev/ttyFAKE1"
    text = PRINTER_START.replace(";LAYER_CHANGE\n", f"{mark}\n")
    assert devices.layer_mark(";LAYER_CHANGE") and not devices.layer_mark(mark)
    kept = devices.save_print_file("start.gcode", text.encode(), machine="printer")
    scripted_links.control.arm(port)
    job = devices.start_print(port, kept.id, links=scripted_links)
    let_go["jobs"].append(job)
    job.thread.join(30)

    assert not job.thread.is_alive()
    stages = [s["stage"] for s in job.record.detail["stages"]]
    assert "first layer" not in stages and stages[-2:] == ["printing", "done"]
    assert stages[1] == "printing"


def _held_at_the_bed(scripted_links, gate, let_go):
    """A print of PRINTER_START held in its wait for the bed, as the test holds it, and let
    go at the test's end whatever failed."""
    let_go["gates"].append(gate)

    class Held(ScriptedTransport):
        def write(self, data):
            if data.decode().strip().startswith("M190"):
                gate.wait(5)
            super().write(data)

    port = "/dev/ttyFAKE1"
    kept = devices.save_print_file("start.gcode", PRINTER_START.encode(), machine="printer")
    scripted_links.factory = Held
    scripted_links.control.arm(port)
    job = devices.start_print(port, kept.id, links=scripted_links)
    let_go["jobs"].append(job)
    for _ in range(300):
        if job.stage == "heating":
            break
        time.sleep(0.01)
    assert job.stage == "heating"
    return job


def test_a_pause_said_while_a_resume_is_landing_lands_after_it(
    fake_arduino_cli, scripted_links, let_go
):
    gate = threading.Event()
    job = _held_at_the_bed(scripted_links, gate, let_go)
    job.pause()
    realtime = job._realtime
    second = []

    def double_tap(name):
        # The second tap lands in the resume's own instant, between its stage and the feed's
        # gate: it waits for the resume, then pauses.
        if name == "RESUME" and not second:
            second.append(threading.Thread(target=job.pause))
            second[0].start()
            second[0].join(0.3)
        realtime(name)

    job._realtime = double_tap
    job.resume()
    second[0].join(5)

    assert job.stage == "paused" and not job._go.is_set()
    job.cancel()
    gate.set()
    job.thread.join(30)
    assert not job.thread.is_alive() and job.stage == "cancelled"


def test_a_cancel_said_while_a_line_s_stage_is_read_is_not_written_over(
    fake_arduino_cli, scripted_links, monkeypatch, let_go
):
    gate = threading.Event()
    job = _held_at_the_bed(scripted_links, gate, let_go)
    phase = devices.print_phase

    def cancelled_as_read(cmd):
        # The cancel lands after the loop sent its turn and while it reads G29's stage.
        if cmd.upper().startswith("G29"):
            job.cancel()
        return phase(cmd)

    monkeypatch.setattr(devices, "print_phase", cancelled_as_read)
    gate.set()
    job.thread.join(30)
    assert not job.thread.is_alive()

    stages = [s["stage"] for s in job.record.detail["stages"]]
    assert "probing" not in stages and stages[-2:] == ["cancelling", "cancelled"]


def test_print_job_streams_pauses_resumes_and_polls_between_lines(fake_arduino_cli, scripted_links):
    port = "/dev/ttyFAKE1"
    kept = devices.save_print_file("small.gcode", SMALL_PRINT.encode(), machine="printer")
    gate = threading.Event()
    gate.set()

    class GatedTransport(ScriptedTransport):
        def write(self, data):
            cmd = data.decode().strip()
            if cmd.startswith("G1 X20 Y10"):
                gate.wait(5)  # the test holds the stream here
            super().write(data)

    scripted_links.factory = GatedTransport
    with pytest.raises(gcode.ControlNotArmed):
        devices.start_print(port, kept.id, links=scripted_links)
    scripted_links.control.arm(port)
    with pytest.raises(ValueError, match="no such print file"):
        devices.start_print(port, "nope", links=scripted_links)
    gate.clear()
    job = devices.start_print(port, kept.id, links=scripted_links)
    transport = ScriptedTransport.instances[0]
    for _ in range(300):
        if "G1 X10 Y10 E0.5 F1200" in transport.sent:
            break
        time.sleep(0.01)
    assert job.stage == "printing" and job.snapshot()["running"] is True
    # The board is held mid-line: a poll declines to queue and says what holds it.
    st = devices.printer_status(port, links=scripted_links)
    assert st.job["kind"] == "print" and st.job["name"] == "small.gcode"
    assert st.state == "printing" and 0 < st.job["progress"] < 1
    # A second print, a bed reading, a release, a reset: all refused; a query and a
    # heater change wait their turn; motion is the job's.
    with pytest.raises(PortHeld, match="holds the port"):
        devices.start_print(port, kept.id, links=scripted_links)
    with pytest.raises(PortHeld, match="a print holds the port"):
        devices.start_leveling(port, probe=False, links=scripted_links)
    with pytest.raises(PortHeld, match="cancel it first"):
        scripted_links.close(port)
    with pytest.raises(PortHeld, match="not resetting"):
        devices.printer_reset(port, links=scripted_links)
    with pytest.raises(PortHeld, match="a print holds the port"):
        devices.printer_control(port, "G28", links=scripted_links)
    job.pause()
    assert job.stage == "paused"
    gate.set()  # the held line answers; the feed is paused so nothing follows it
    time.sleep(0.3)
    sent_while_paused = len(transport.sent)
    assert "G1 X20 Y20 E1.5" not in transport.sent
    # Paused, the link is free: a poll goes to the board and still says "paused".
    st = devices.printer_status(port, links=scripted_links)
    assert st.job["stage"] == "paused" and st.state == "printing" and "M105" in transport.sent
    assert devices.printer_control(port, "M104 S205", links=scripted_links).lines[-1] == "ok"
    assert devices.printer_query(port, "M119", links=scripted_links).lines[-1] == "ok"
    job.resume()
    job.thread.join(5)
    assert job.stage == "done" and job.error is None
    streamed = [
        c
        for c in transport.sent
        if c not in ("M105", "M114", "M27", "M119", "M31", "M115", "M104 S205")
    ]
    assert streamed == [
        "M140 S60",
        "M104 S200",
        "G28",
        "G90",
        "G1 Z0.2 F600",
        "G1 X10 Y10 E0.5 F1200",
        "G1 X20 Y10 E1.0",
        "G1 X20 Y20 E1.5",
        "M107",
        "M104 S0",
        "M140 S0",
        "M84",
    ]
    assert len(transport.sent) > sent_while_paused
    rec = job.record  # the print is a job, ended and kept
    assert rec is not None and rec.outcome == "done" and rec.reason is None
    assert rec.detail["sent"] == 12 == rec.detail["total"] and rec.progress == 1.0
    assert rec.detail["firmware"] == "Marlin TH3D UFW 2.94a (Jan 17 2025 11:35:34)"
    assert [r.id for r in jobs.list_jobs(machine=port)] == [rec.id]
    assert jobs.get(rec.id) == rec
    # The stream stays out of the comms log (a print is thousands of lines); the
    # job keeps the tail, and the log says how it started and how it ended.
    log = scripted_links.log_for(port).since(0)["entries"]
    assert not any(e["origin"] == "print" and e["kind"] == "tx" for e in log)
    assert any(
        e["kind"] == "sys" and "print started: small.gcode (12 lines)" in e["text"] for e in log
    )
    assert any(e["kind"] == "sys" and "print done: small.gcode, 12/12" in e["text"] for e in log)
    assert rec.log[-3:] == ["> M140 S0", "ok", "> M84"] or rec.log[-1] == "ok"
    # The port is free again: the poll goes to the board and the state is the card's.
    st = devices.printer_status(port, links=scripted_links)
    assert st.job is None and st.state == "idle"
    assert scripted_links.close(port) is True


def _laying(lines: int = 400, e: str = "M83\n") -> bytes:
    """A file that marks its layers, as a slicer's does: a start, then moves on layer 1."""
    return (f"G28\n{e};LAYER_CHANGE\n" + "G1 X1 E.1\n" * lines).encode()


class _Slow(ScriptedTransport):
    def write(self, data):
        if data.decode().strip().startswith("G1 X1"):
            time.sleep(0.02)  # a slow board: the stream is still going when it is stopped
        super().write(data)


def _ends(sent: list, lines: list) -> bool:
    """Whether ``sent`` ends with ``lines`` in their order, a poll's or a break-wait's
    line between them allowed: the board is asked other things while a job stops."""
    tail = [line for line in sent[-(len(lines) + 4) :] if line in lines]
    return tail[-len(lines) :] == lines


def _laid(job, most: float = 5.0) -> None:
    """Wait until the print has sent lines of its first layer."""
    until = time.monotonic() + most
    while job.sent < 6 and time.monotonic() < until:
        time.sleep(0.01)
    assert job.sent >= 6


LIFT = ["G91", "G1 E-2 F1800", "G1 Z5 F600", "G90"]
LOWER = ["G91", "G1 Z-5 F600", "G1 E2 F1800", "G90"]
SAFE_OFF = ["M104 S0", "M140 S0", "M107", "M84"]


def test_a_print_cancelled_while_it_lays_plastic_draws_back_and_lifts_first(
    fake_arduino_cli, scripted_links
):
    """Cancelled on a layer, a print draws its plastic back and raises the nozzle off the
    part, relative and straight up, puts absolute mode back, and only then turns the
    heat off. In its start, before the first layer, nothing is moved. A file that has
    not said its E is relative is lifted and not drawn back."""
    port = "/dev/ttyFAKE1"
    scripted_links.factory = _Slow
    scripted_links.control.arm(port)
    kept = devices.save_print_file("laid.gcode", _laying(), machine="printer")
    job = devices.start_print(port, kept.id, links=scripted_links)
    _laid(job)
    job.cancel()
    job.thread.join(5)
    sent = ScriptedTransport.instances[0].sent
    assert job.stage == "cancelled" and 2 < job.sent < 400
    assert _ends(sent, LIFT + SAFE_OFF), sent[-12:]
    assert "> G1 Z5 F600" in job.record.log
    # Absolute E, or none said: lifted, and no plastic moved.
    kept = devices.save_print_file("abs.gcode", _laying(e="M82\n"), machine="printer")
    drawn = sent.count("G1 E-2 F1800")
    job = devices.start_print(port, kept.id, links=scripted_links)
    _laid(job)
    job.cancel()
    job.thread.join(5)
    assert _ends(sent, ["G91", "G1 Z5 F600", "G90"] + SAFE_OFF), sent[-12:]
    assert sent.count("G1 E-2 F1800") == drawn
    # Cancelled in its start, before its first layer: the safe-off alone.
    start = ("G28\n" + "G4 P20\n" * 200 + ";LAYER_CHANGE\nG1 X1 E.1\n").encode()
    kept = devices.save_print_file("start.gcode", start, machine="printer")
    job = devices.start_print(port, kept.id, links=scripted_links)
    lifts = sent.count("G1 Z5 F600")
    time.sleep(0.2)
    job.cancel()
    job.thread.join(5)
    assert job.stage == "cancelled" and _ends(sent, SAFE_OFF)
    assert sent.count("G1 Z5 F600") == lifts


def test_a_print_held_while_it_lays_plastic_lifts_and_goes_on_from_where_it_was(
    fake_arduino_cli, scripted_links
):
    """Paused on a layer, the nozzle is raised off the part once; resumed, the lift is
    undone and the plastic pushed back before the next line of the file. Cancelled
    while held, it is not lifted a second time."""
    port = "/dev/ttyFAKE1"
    scripted_links.factory = _Slow
    scripted_links.control.arm(port)
    kept = devices.save_print_file("held.gcode", _laying(), machine="printer")
    job = devices.start_print(port, kept.id, links=scripted_links)
    _laid(job)
    job.pause()
    sent = ScriptedTransport.instances[0].sent

    def wait(seen, most: float = 5.0) -> None:
        until = time.monotonic() + most
        while not seen() and time.monotonic() < until:
            time.sleep(0.01)
        assert seen(), sent[-12:]

    wait(lambda: _ends(sent, LIFT))
    assert job.stage == "paused"
    time.sleep(0.4)
    assert sent.count("G1 Z5 F600") == 1  # once, and not again while it is held
    held_at = len(sent)
    job.resume()
    wait(lambda: sent.count("G1 X1 E.1") > sent[:held_at].count("G1 X1 E.1"))
    after = [line for line in sent[held_at:] if line in LOWER or line.startswith("G1 X1")]
    assert after[:4] == LOWER and after[4].startswith("G1 X1")
    job.pause()
    wait(lambda: sent.count("G1 Z5 F600") == 2 and _ends(sent, LIFT))
    job.cancel()
    job.thread.join(5)
    # The lift it held with, and no second one: two holds, two lifts, then the heat off.
    assert sent[-4:] == SAFE_OFF and sent.count("G1 Z5 F600") == 2, sent[-10:]
    assert sent.count("G1 Z-5 F600") == 1


def test_a_print_keeps_the_temperatures_its_printer_said_with_the_stage_it_was_in(
    fake_arduino_cli, scripted_links
):
    """A wait for heat says the nozzle and the bed once a second. The job keeps, for the
    stage it was in, what each read first and last, the least and the most, and what
    each was set to. A stage that said none keeps none."""
    port = "/dev/ttyFAKE1"
    scripted_links.control.arm(port)
    heating = [
        "T:151.0 /150.00 B:13.5 /60.00 @:0 B@:127",
        "T:149.2 /150.00 B:41.0 /60.00 @:20 B@:127",
        "T:150.4 /150.00 B:60.1 /60.00 @:18 B@:60",
        "ok",
    ]

    class Warm(ScriptedTransport):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.replies = {**self.replies, "M190 S60": heating}

    scripted_links.factory = Warm
    kept = devices.save_print_file("warm.gcode", b"G28\nM190 S60\nG1 X1\n", machine="printer")
    job = devices.start_print(port, kept.id, links=scripted_links)
    job.thread.join(5)
    stages = {s["stage"]: s for s in job.record.detail["stages"]}
    temps = stages["heating"]["temps"]
    assert temps["said"] == 3
    assert temps["first"] == {"nozzle": 151.0, "nozzle_to": 150.0, "bed": 13.5, "bed_to": 60.0}
    assert temps["last"]["bed"] == 60.1
    assert (temps["nozzle_least"], temps["nozzle_most"]) == (149.2, 151.0)
    assert (temps["bed_least"], temps["bed_most"]) == (13.5, 60.1)
    assert "temps" not in stages["homing"]


def test_print_job_cancel_sends_the_safe_off_and_a_stop_does_not(fake_arduino_cli, scripted_links):
    port = "/dev/ttyFAKE1"
    kept = devices.save_print_file("long.gcode", ("G1 X1\n" * 400).encode(), machine="printer")
    gate = threading.Event()

    class SlowTransport(ScriptedTransport):
        def write(self, data):
            if data.decode().strip() == "G1 X1":
                gate.wait(0.02)  # a slow board: the stream is still going when we cancel
            super().write(data)

    scripted_links.factory = SlowTransport
    scripted_links.control.arm(port)
    job = devices.start_print(port, kept.id, links=scripted_links)
    time.sleep(0.2)
    job.cancel()
    job.thread.join(5)
    transport = ScriptedTransport.instances[0]
    assert job.stage == "cancelled" and 0 < job.sent < 400
    assert transport.sent[-4:] == ["M104 S0", "M140 S0", "M107", "M84"]
    assert job.record.outcome == "cancelled" and job.record.detail["sent"] == job.sent
    assert "heaters" in job.record.reason
    assert jobs.get(job.record.id).outcome == "cancelled"
    # The stop: the board halts, the job is cancelled quietly, nothing more is sent.
    job = devices.start_print(port, kept.id, links=scripted_links)
    time.sleep(0.1)
    transport.replies = {**REPLIES, "M112": ["Error:Printer halted. kill() called!"]}
    devices.printer_control(port, "M112", links=scripted_links)
    job.thread.join(5)
    assert job.stage == "cancelled" and job.record.outcome == "cancelled"
    assert "emergency stop" in job.record.reason
    assert "M112" in transport.sent and transport.sent[-1] != "M84"
    assert transport.sent.index("M112") >= len(transport.sent) - 2  # at most one line after


def test_a_print_keeps_what_its_start_said_of_its_levelling(fake_arduino_cli, scripted_links):
    """A start that probes first (compose.PROBE_LINE) has the board say its levelling,
    the mesh and the probe's offset; the print keeps what was said before its first
    layer, and a start that says none of it keeps nothing."""
    from apothecary.slicer import compose

    port = "/dev/ttyFAKE1"

    class Levelling(ScriptedTransport):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.replies = {**REPLIES, **LEVELING, "M420 S1 V": MESH_REPORT}

    scripted_links.factory = Levelling
    scripted_links.control.arm(port)
    probed = "\n".join(
        ["G28", "M190 S60", compose.PROBE_LINE, "G1 Z0.28", ";LAYER_CHANGE", "G1 Z0.2", "M851"]
    )
    kept = devices.save_print_file("probed.gcode", probed.encode(), machine="printer")
    job = devices.start_print(port, kept.id, links=scripted_links)
    job.thread.join(5)
    assert job.record.outcome == "done"
    sent = ScriptedTransport.instances[0].sent
    assert sent[sent.index("G29 V3") :][:3] == ["G29 V3", "M420 S1 V", "M851"]
    start = job.record.detail["start"]
    # The mesh itself, as the board printed it and a bed reading keeps one.
    mesh = start.pop("mesh")
    assert mesh == gcode.parse_meshes(ScriptedTransport.instances[0].replies["M420 S1 V"])[0]
    assert len(mesh) == 3 and all(len(row) == 3 for row in mesh)
    assert start == {
        "leveling_on": True,
        "probe_offset": {"x": -44.0, "y": -10.0, "z": -3.15},
        "mesh_range": 0.4,
        "area": {"min": {"x": 10.0, "y": 10.0}, "max": {"x": 176.0, "y": 210.0}},
        "points": 9,
    }
    plain = devices.save_print_file("small.gcode", SMALL_PRINT.encode(), machine="printer")
    job = devices.start_print(port, plain.id, links=scripted_links)
    job.thread.join(5)
    assert job.record.outcome == "done" and "start" not in job.record.detail
    # Said after the first layer began, it is the print's and not its start's.
    late = devices.save_print_file(
        "late.gcode", ";LAYER_CHANGE\nG1 Z0.2\nM851\n".encode(), machine="printer"
    )
    job = devices.start_print(port, late.id, links=scripted_links)
    job.thread.join(5)
    assert "start" not in job.record.detail

    # A bed slow to heat reports its temperature for minutes before the probe, and a
    # probe says it is busy: none of it is kept, so the offset said after the mesh still
    # is. The board is the one the link holds open.
    board = ScriptedTransport.instances[0]
    heating = [f" T:150.00 /150.00 B:{20 + i / 10:.2f} /60.00 @:0 B@:127" for i in range(450)]
    board.replies = {**board.replies, "M190 S60": [*heating, "ok"]}
    job = devices.start_print(port, kept.id, links=scripted_links)
    job.thread.join(5)
    assert job.record.outcome == "done"
    assert job.record.detail["start"]["probe_offset"] == {"x": -44.0, "y": -10.0, "z": -3.15}
    assert devices.levelled_by(["echo:Bed Leveling OFF", "ok"]) == {
        "leveling_on": False,
        "probe_offset": None,
    }


def test_print_job_fails_on_a_board_error_and_still_turns_the_heat_off(
    fake_arduino_cli, scripted_links
):
    port = "/dev/ttyFAKE1"
    kept = devices.save_print_file("bad.gcode", b"G28\nG1 X5\nG1 X6\n", machine="printer")
    scripted_links.control.arm(port)
    devices.printer_status(port, links=scripted_links)
    ScriptedTransport.instances[0].replies = {
        **REPLIES,
        "G1 X5": ["Error:Failed to enable Bed Leveling"],
    }
    job = devices.start_print(port, kept.id, links=scripted_links)
    job.thread.join(5)
    assert job.stage == "failed" and "Failed to enable" in job.error
    log = scripted_links.log_for(port).since(0)["entries"]
    objected = [e for e in log if e["origin"] == "print" and e["kind"] in ("tx", "rx")]
    assert [e["text"] for e in objected][:2] == ["G1 X5", "Error:Failed to enable Bed Leveling"]
    # The safe-off is said out loud.
    assert [e["text"] for e in objected[2:] if e["kind"] == "tx"] == list(devices.PRINT_SAFE_OFF)
    sent = ScriptedTransport.instances[0].sent
    assert sent[-4:] == ["M104 S0", "M140 S0", "M107", "M84"] and "G1 X6" not in sent
    assert job.record.outcome == "failed" and job.record.detail["sent"] == 1
    assert "Failed to enable" in job.record.reason


def test_print_refuses_a_file_with_problems_and_a_card_that_is_printing(
    fake_arduino_cli, scripted_links
):
    port = "/dev/ttyFAKE1"
    bad = devices.save_print_file("bad.gcode", b"M500\n", machine="printer")
    empty = devices.save_print_file("empty.gcode", b"; nothing\n", machine="printer")
    good = devices.save_print_file("ok.gcode", b"G28\n", machine="printer")
    scripted_links.control.arm(port)
    with pytest.raises(ValueError, match="may not be sent"):
        devices.start_print(port, bad.id, links=scripted_links)
    with pytest.raises(ValueError, match="nothing to send"):
        devices.start_print(port, empty.id, links=scripted_links)
    devices.printer_status(port, links=scripted_links)
    ScriptedTransport.instances[0].replies = PRINTING
    devices.printer_status(port, links=scripted_links)
    with pytest.raises(PortHeld, match="the card is printing"):
        devices.start_print(port, good.id, links=scripted_links)


def test_print_routes(fake_arduino_cli, fresh_task_runner, scripted_links):
    c = TestClient(app)
    port = "/dev/ttyFAKE1"
    assert c.get("/firmware/printers/prints").json() == []
    empty = c.post(
        "/firmware/printers/prints", params={"name": "x.gcode", "machine": "printer"}, content=b""
    )
    assert empty.status_code == 422 and empty.json()["detail"] == "an empty file"
    r = c.post(
        "/firmware/printers/prints",
        params={"name": "small.gcode", "machine": "printer"},
        content=SMALL_PRINT.encode(),
    )
    assert r.status_code == 201 and r.json()["lines"] == 12 and r.json()["problems"] == []
    file_id = r.json()["id"]
    assert c.get("/firmware/printers/prints").json()[0]["id"] == file_id
    assert c.get("/firmware/printers/print", params={"port": port}).json()["running"] is False
    assert c.post("/firmware/printers/print/pause", json={"port": port}).status_code == 409

    r = c.post("/firmware/printers/print", json={"port": port, "file_id": file_id})
    assert r.status_code == 409 and "arm control" in r.json()["detail"]
    c.post("/firmware/printers/control", json={"port": port, "armed": True})
    assert (
        c.post("/firmware/printers/print", json={"port": port, "file_id": "nope"}).status_code
        == 422
    )
    r = c.post("/firmware/printers/print", json={"port": port, "file_id": file_id})
    assert r.status_code == 202 and r.json()["kind"] == "print" and r.json()["total"] == 12
    assert r.json()["job_id"] and r.json()["part"] is None
    # While it streams, the file cannot be forgotten and the link cannot be dropped.
    assert c.delete(f"/firmware/printers/prints/{file_id}").status_code in (409, 200)
    for _ in range(500):
        job = c.get("/firmware/printers/print", params={"port": port}).json()
        if not job["running"]:
            break
        time.sleep(0.01)
    assert job["stage"] == "done" and job["sent"] == 12 and job["record_id"] == job["job_id"]
    # Its history is the printer's print jobs.
    listed = c.get("/jobs", params={"machine": port, "kind": "print"}).json()
    assert [j["id"] for j in listed] == [job["job_id"]]
    assert listed[0]["outcome"] == "done" and "log" not in listed[0]
    full = c.get(f"/jobs/{job['job_id']}").json()
    assert full["log"][-1] == "ok"
    assert c.get("/firmware/printers/print/records", params={"port": port}).status_code == 404
    assert c.get(f"/firmware/printers/print/records/{job['job_id']}").status_code == 404
    assert c.post("/firmware/printers/release", json={"port": port}).json()["released"] is True
    assert c.delete(f"/firmware/printers/prints/{file_id}").json()["deleted"] is True
    assert c.delete(f"/firmware/printers/prints/{file_id}").status_code == 404


def test_release_reconnect_reset_and_upload_are_refused_mid_print(
    fake_arduino_cli, fresh_task_runner, scripted_links
):
    c = TestClient(app)
    port = "/dev/ttyFAKE1"
    gate = threading.Event()

    class HeldTransport(ScriptedTransport):
        def write(self, data):
            if data.decode().strip() == "G1 X2":
                gate.wait(5)
            super().write(data)

    scripted_links.factory = HeldTransport
    kept = devices.save_print_file("held.gcode", b"G1 X1\nG1 X2\nG1 X3\n", machine="printer")
    c.post("/firmware/printers/control", json={"port": port, "armed": True})
    assert (
        c.post("/firmware/printers/print", json={"port": port, "file_id": kept.id}).status_code
        == 202
    )
    time.sleep(0.2)
    assert c.post("/firmware/printers/release", json={"port": port}).status_code == 409
    assert c.post("/firmware/printers/reconnect", json={"port": port}).status_code == 409
    assert c.post("/firmware/printers/reset", json={"port": port}).status_code == 409
    # Moving the machine under a print is a conflict (409), not a failed engine (503).
    r = c.post("/firmware/printers/command", json={"port": port, "command": "G28"})
    assert r.status_code == 409 and "print holds the port" in r.json()["detail"]
    r = c.post(
        "/firmware/sketches/footpedal/upload",
        json={"fqbn": "arduino:avr:uno", "port": port, "replace_machine_firmware": True},
    )
    assert r.status_code == 409 and "print holds the port" in r.json()["detail"]
    # Pause needs no latch; resume does; cancel ends it and frees the port.
    c.post("/firmware/printers/control", json={"port": port, "armed": False})
    assert c.post("/firmware/printers/print/pause", json={"port": port}).json()["stage"] == "paused"
    assert c.post("/firmware/printers/print/resume", json={"port": port}).status_code == 409
    c.post("/firmware/printers/control", json={"port": port, "armed": True})
    assert (
        c.post("/firmware/printers/print/resume", json={"port": port}).json()["stage"] == "printing"
    )
    # Cancel while G1 X2 is still unanswered: once the gate opens, the last two
    # lines can finish the print before a cancel arrives, and that is a 409.
    r = c.post("/firmware/printers/print/cancel", json={"port": port})
    assert r.json()["stage"] == "cancelling"
    gate.set()
    devices.print_job(port).thread.join(5)
    assert devices.print_job(port).stage == "cancelled"
    assert c.get("/firmware/printers/print", params={"port": port}).json()["running"] is False
    assert c.post("/firmware/printers/release", json={"port": port}).status_code == 200


# --- a pin follows the board, not the socket -------------------------------------------


def test_a_pin_by_port_is_kept_as_the_board_and_survives_renumbering(
    fake_arduino_cli, fresh_task_runner, scripted_links, garage, monkeypatch
):
    """A port's number can change between one boot or plug and the next, so a pin is
    kept as the bridge's serial number when it has one, and matches the board
    wherever the kernel puts it; a by-id path or a udev name matches too."""
    c = TestClient(app)
    row = c.put(f"/sites/garage/nodes/{BOARD}/device", json={"identity": "/dev/ttyFAKE1"}).json()
    assert row["identity"] == "FAKESERIAL1" and row["binding_source"] == "manual"
    assert row["device"]["port"] == "/dev/ttyFAKE1"
    # A port with no serial number stays a port.
    row = c.put("/sites/garage/nodes/cnc_router/device", json={"identity": "/dev/ttyFAKE0"}).json()
    assert row["identity"] == "/dev/ttyFAKE0"
    c.delete("/sites/garage/nodes/cnc_router/device")
    # The board view and the status sync find the pin by the port it is on now.
    assert (
        c.get("/firmware/printers/where", params={"port": "/dev/ttyFAKE1"}).json()["board"]["path"]
        == BOARD
    )
    body = c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE1"}).json()
    assert body["synced"] and body["synced"][0]["via"] == BOARD

    # Overnight the kernel renumbers: the same bridge is now on /dev/ttyFAKE2.
    from apothecary.firmware import devices

    def renumbered(cli=None, state=None, fresh=False):
        found = list(_real_detected(cli, state, fresh))
        return [
            d.model_copy(update={"port": "/dev/ttyFAKE2"}) if d.port == "/dev/ttyFAKE1" else d
            for d in found
        ]

    _real_detected = devices.detected_devices
    monkeypatch.setattr(devices, "detected_devices", renumbered)
    monkeypatch.setattr(devices, "_SCAN", None)
    rows = c.get("/sites/garage/devices").json()["bindings"]
    row = next(r for r in rows if r["path"] == BOARD)
    assert row["identity"] == "FAKESERIAL1" and row["device"]["port"] == "/dev/ttyFAKE2"
    assert (
        c.get("/firmware/printers/where", params={"port": "/dev/ttyFAKE2"}).json()["board"]["path"]
        == BOARD
    )
    body = c.get("/firmware/printers/status", params={"port": "/dev/ttyFAKE2"}).json()
    assert body["synced"] and body["synced"][0]["via"] == BOARD


def test_a_pin_by_a_path_that_resolves_to_the_port_matches(tmp_path):
    from apothecary.firmware.bindings import same_device
    from apothecary.firmware.models import DeviceInfo, validate_identity

    real = tmp_path / "ttyUSB0"
    real.write_text("")
    link = tmp_path / "ender"
    link.symlink_to(real)
    assert same_device(str(link), str(real))
    assert same_device(str(real), str(real))
    assert not same_device(str(tmp_path / "other"), str(real))
    dev = DeviceInfo(port="/dev/ttyUSB0", serial_number="A1B2C3D4")
    assert same_device("a1b2c3d4", "/dev/ttyUSB0", dev) and dev.identity == "A1B2C3D4"
    assert not same_device("A1B2C3D4", "/dev/ttyUSB0", None)
    assert validate_identity("A1B2C3D4") == "A1B2C3D4"
    with pytest.raises(ValueError):
        validate_identity("no spaces here")


def test_where_answers_before_anyone_has_opened_the_viewer(fake_arduino_cli, garage):
    """On a fresh server, before the garage has been loaded, `where` still finds the
    pin: a pin names its site, and the route loads it."""
    c = TestClient(app)
    c.put(f"/sites/garage/nodes/{BOARD}/device", json={"identity": "/dev/ttyFAKE1"})
    sites.store._sites.pop("garage", None)  # as a server that just started
    assert "garage" not in sites.store.loaded()
    where = c.get("/firmware/printers/where", params={"port": "/dev/ttyFAKE1"}).json()
    assert where["site"] == "garage" and where["board"]["path"] == BOARD
    assert "garage" in sites.store.loaded()


# --- a job's link is the job's: nothing drops, reopens or resets it under a print ---


class _LossyBoard:
    """Answers every line; ``lose_next_m105`` swallows one poll reply, as a
    garbled USB line would."""

    def __init__(self, port, baud):
        self.pending, self.sent, self.closed, self.lose_next_m105 = b"", [], False, False

    def write(self, data):
        if self.closed:
            raise ToolchainError("port closed")
        cmd = data.decode().strip()
        self.sent.append(cmd)
        if cmd == "M105" and self.lose_next_m105:
            self.lose_next_m105 = False
            return
        self.pending += b"ok T:200.0 /200.0 B:60.0 /60.0\n" if cmd == "M105" else b"ok\n"

    def read(self, timeout):
        if not self.pending:
            time.sleep(min(timeout, 0.002))
            return b""
        out, self.pending = self.pending, b""
        return out

    def pulse_reset(self):
        self.sent.append("<DTR>")

    def close(self):
        self.closed = True


def _printing(tmp_path, monkeypatch, lines=400):
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    boards = []
    links = gcode.PrinterLinks(factory=lambda p, b: boards.append(_LossyBoard(p, b)) or boards[-1])
    monkeypatch.setattr(gcode, "line_timeout", lambda cmd: 1.0)
    # What its identification leaves: a printer, which a printer's file is sent to.
    answered = PrinterInfo(firmware_name="Marlin", identified_at=datetime.now(timezone.utc))
    devices.get_state().remember_device(DeviceInfo(port="/dev/ttyJOB", printer=answered))
    links.open("/dev/ttyJOB", 115200)
    kept = devices.save_print_file(
        "p.gcode", ("M104 S200\n" + "G1 X1\n" * lines).encode(), machine="printer"
    )
    links.control.arm("/dev/ttyJOB")
    job = devices.start_print("/dev/ttyJOB", kept.id, links=links)
    return links, boards[0], job


def test_a_lost_poll_reply_mid_print_keeps_the_link_and_the_print(tmp_path, monkeypatch):
    """One lost poll reply mid-print keeps the link and the print: closing the link
    under the print thread would end the print with no safe-off sent and the heaters
    on."""
    links, board, job = _printing(tmp_path, monkeypatch)
    board.lose_next_m105 = True
    for _ in range(40):  # until a poll reaches the board between two streamed lines
        status = devices.printer_status("/dev/ttyJOB", links=links)
        if not board.lose_next_m105:
            break
    assert not board.lose_next_m105, "no poll reached the board"
    assert links.get("/dev/ttyJOB") is not None and status.state == "printing"
    job.thread.join(20)
    assert job.stage == "done" and job.sent == job.total


def test_nothing_resets_reopens_or_closes_a_link_a_print_holds(tmp_path, monkeypatch):
    links, board, job = _printing(tmp_path, monkeypatch, lines=3000)
    link = links.get("/dev/ttyJOB")
    for attempt in (
        link.reset,
        lambda: links.open("/dev/ttyJOB", 250000),
        lambda: links.close("/dev/ttyJOB"),
    ):
        with pytest.raises(PortHeld, match="holds the port"):
            attempt()
    assert "<DTR>" not in board.sent and links.get("/dev/ttyJOB") is link
    job.cancel()
    job.thread.join(20)


def test_every_safe_off_line_is_tried_when_one_is_not_answered(tmp_path, monkeypatch):
    """Every safe-off line is sent even when one goes unanswered: the heaters, the fan
    and the motors are each a line of it."""
    links, board, job = _printing(tmp_path, monkeypatch, lines=3000)
    first = devices.PRINT_SAFE_OFF[0]
    real_write = board.write

    def mute_first_safe_off(data):
        if data.decode().strip() == first:
            board.sent.append(first)  # sent, never answered
            return
        real_write(data)

    board.write = mute_first_safe_off
    job.cancel()
    job.thread.join(30)
    assert [c for c in board.sent if c in devices.PRINT_SAFE_OFF] == list(devices.PRINT_SAFE_OFF)


# --- a print is a job -------------------------------------------------------------------

BOARD = "printer_1.frame_system.mainboard"


def _printer_1(garage):
    return next(s for s in garage.children if s.name == "printer_1")


def test_a_print_started_from_the_card_is_a_job_with_its_file_machine_part_and_outcome(
    fake_arduino_cli, fresh_task_runner, scripted_links, garage
):
    """Started on a printer pinned in the garage, naming a part of the garage: the job
    records its kind, the machine (port, board, pinned node), the site, the part, the
    file (name, size, hash), when it started; it lists under its machine and its site,
    and while it runs the printer is busy -- from the job, before any poll says so. It
    ends done, and the printer is idle again."""
    import hashlib

    c = TestClient(app)
    port = "/dev/ttyFAKE1"
    gate = threading.Event()

    class GatedTransport(ScriptedTransport):
        def write(self, data):
            if data.decode().strip().startswith("G1 X20 Y10"):
                gate.wait(5)  # the test holds the stream here
            super().write(data)

    scripted_links.factory = GatedTransport
    assert c.put(f"/sites/garage/nodes/{BOARD}/device", json={"identity": port}).is_success
    kept = c.post(
        "/firmware/printers/prints",
        params={"name": "bracket.gcode", "machine": "printer"},
        content=SMALL_PRINT.encode(),
    ).json()
    c.post("/firmware/printers/control", json={"port": port, "armed": True})
    # A part is one of the site's: anything else is refused before a line is sent.
    for bad in ("printer_1", "nowhere", "<img src=x>"):
        r = c.post(
            "/firmware/printers/print", json={"port": port, "file_id": kept["id"], "part": bad}
        )
        assert r.status_code == 422, (bad, r.text)
    assert jobs.list_jobs() == []

    r = c.post(
        "/firmware/printers/print", json={"port": port, "file_id": kept["id"], "part": "footpedal"}
    )
    assert r.status_code == 202, r.text
    snapshot = r.json()
    assert snapshot["part"] == "footpedal" and snapshot["running"] is True
    job = jobs.get(snapshot["job_id"])
    assert (job.kind, job.outcome, job.site) == ("print", "running", "garage")
    assert job.machine.model_dump() == {
        "kind": "printer",
        "port": port,
        "identity": "FAKESERIAL1",
        "path": BOARD,
    }
    assert job.part.model_dump() == {
        "path": "footpedal",
        "name": "footpedal",
        "picture": None,
        "camera": None,
        "registered": False,
    }
    assert job.input.model_dump() == {
        "name": "bracket.gcode",
        "size": len(SMALL_PRINT),
        "sha256": hashlib.sha256(SMALL_PRINT.encode()).hexdigest(),
        "file_id": kept["id"],
    }
    assert job.started_at is not None and job.finished_at is None
    assert _printer_1(garage).status == "printing"  # the running job's, not a poll's
    by_site = c.get("/jobs", params={"site": "garage"}).json()
    by_machine = c.get("/jobs", params={"machine": port, "kind": "print"}).json()
    assert [j["id"] for j in by_site] == [job.id] == [j["id"] for j in by_machine]
    assert by_site[0]["outcome"] == "running" and by_site[0]["detail"]["total"] == 12

    gate.set()
    devices.print_job(port).thread.join(5)
    ended = jobs.get(job.id)
    assert (ended.outcome, ended.reason, ended.progress) == ("done", None, 1.0)
    assert ended.finished_at >= ended.started_at and ended.part == job.part
    assert _printer_1(garage).status == "idle"
    c.delete(f"/sites/garage/nodes/{BOARD}/device")


def test_a_cancelled_print_ends_its_job_cancelled_and_frees_the_printer(
    fake_arduino_cli, fresh_task_runner, scripted_links, garage
):
    c = TestClient(app)
    port = "/dev/ttyFAKE1"

    class SlowTransport(ScriptedTransport):
        def write(self, data):
            if data.decode().strip() == "G1 X1":
                time.sleep(0.02)
            super().write(data)

    scripted_links.factory = SlowTransport
    c.put(f"/sites/garage/nodes/{BOARD}/device", json={"identity": port})
    kept = devices.save_print_file("long.gcode", ("G1 X1\n" * 400).encode(), machine="printer")
    c.post("/firmware/printers/control", json={"port": port, "armed": True})
    started = c.post("/firmware/printers/print", json={"port": port, "file_id": kept.id}).json()
    assert _printer_1(garage).status == "printing"
    time.sleep(0.2)
    assert c.post("/firmware/printers/print/cancel", json={"port": port}).status_code == 200
    devices.print_job(port).thread.join(5)
    job = c.get(f"/jobs/{started['job_id']}").json()
    assert job["outcome"] == "cancelled" and "heaters" in job["reason"]
    assert 0 < job["progress"] < 1 and job["finished_at"] and job["part"] is None
    assert _printer_1(garage).status == "idle"
    # A hand-set maintenance is the person's: a job neither sets nor clears it.
    c.post("/sites/garage/structures/printer_1/status", json={"status": "maintenance"})
    c.post("/firmware/printers/print", json={"port": port, "file_id": kept.id})
    assert _printer_1(garage).status == "maintenance"
    c.post("/firmware/printers/print/cancel", json={"port": port})
    devices.print_job(port).thread.join(5)
    assert _printer_1(garage).status == "maintenance"
    c.delete(f"/sites/garage/nodes/{BOARD}/device")


def test_a_print_on_a_printer_pinned_nowhere_is_a_job_of_no_site_and_names_no_part(
    fake_arduino_cli, scripted_links
):
    port = "/dev/ttyFAKE1"
    kept = devices.save_print_file("dot.gcode", b"G28\n", machine="printer")
    scripted_links.control.arm(port)
    with pytest.raises(ValueError, match="pinned in no site"):
        devices.start_print(port, kept.id, part="footpedal", links=scripted_links)
    job = devices.start_print(port, kept.id, links=scripted_links)
    job.thread.join(5)
    record = jobs.get(job.job.id)
    assert (record.site, record.part, record.machine.path) == (None, None, None)
    assert record.outcome == "done" and record.input.name == "dot.gcode"


# --- what a machine is left doing: off switches, stops, restarts, one act at a time ------


def test_what_only_turns_something_off_goes_with_the_latch_down(fake_arduino_cli, scripted_links):
    """A heater's target to zero, the fan off, a wait broken, the quickstop and the
    card's pause go unarmed and arm nothing; what heats or moves is refused."""
    port = "/dev/ttyFAKE1"
    for line in ("M104 S0", "M140 S0", "M107", "M108", "M410", "M25"):
        assert devices.printer_control(port, line, links=scripted_links).command == line
        assert not scripted_links.control.armed(port)
    for line in ("M104 S1", "M140 S60", "M106", "G28", "G1 X1 F600", "M24"):
        with pytest.raises(gcode.ControlNotArmed):
            devices.printer_control(port, line, links=scripted_links)
    sent = ScriptedTransport.instances[0].sent
    assert sent[-6:] == ["M104 S0", "M140 S0", "M107", "M108", "M410", "M25"]


class WaitingTransport(ScriptedTransport):
    """A board that answers ``waits_on`` only once ``M108`` has been written, as
    Marlin answers a heat-and-wait it was broken out of; then ``M108`` itself."""

    waits_on = "M190 S60"

    def write(self, data):
        cmd = data.decode().strip()
        if cmd == self.waits_on:
            self.sent.append(cmd)
            return
        super().write(data)
        if cmd == "M108" and self.waits_on in self.sent:
            # The wait's own `ok` first, then the one for M108, as the board sends them.
            self.pending = b"ok\n" + self.pending


def test_a_cancel_breaks_a_heat_and_wait_and_the_safe_off_follows_at_once(
    fake_arduino_cli, scripted_links
):
    port = "/dev/ttyFAKE1"
    kept = devices.save_print_file("hot.gcode", b"M190 S60\nG1 X1\n", machine="printer")
    scripted_links.factory = WaitingTransport
    scripted_links.control.arm(port)
    job = devices.start_print(port, kept.id, links=scripted_links)
    transport = ScriptedTransport.instances[0]
    for _ in range(300):
        if "M190 S60" in transport.sent:
            break
        time.sleep(0.01)
    assert transport.sent[-1] == "M190 S60" and job.finished is None
    job.cancel()
    job.thread.join(5)
    assert job.finished is not None and job.record.outcome == "cancelled"
    after = transport.sent[transport.sent.index("M190 S60") :]
    assert after == ["M190 S60", "M108", "M104 S0", "M140 S0", "M107", "M84"]
    # Each line after read its own reply: the poll that follows is a poll's.
    st = devices.printer_status(port, links=scripted_links)
    assert (
        st.state == "idle"
        and st.bed is not None
        and st.position
        == {
            "x": 0.0,
            "y": 0.0,
            "z": 0.0,
            "e": 0.0,
        }
    )


def test_a_reply_that_comes_late_is_not_read_as_the_next_lines():
    """A line whose `ok` did not come in time still owes it: when it comes, the next
    exchange reads it off first and returns its own reply."""
    transport = ScriptedTransport("/dev/ttyFAKE1", 115200, replies={**REPLIES, "M400": []})
    link = gcode.GcodeLink("/dev/ttyFAKE1", 115200, transport)
    with pytest.raises(ToolchainError, match="no `ok` for M400"):
        link.command("M400", timeout=0.2)
    transport.pending += b"ok\n"  # the board gets to it after all
    assert link.command("M105") == REPLIES["M105"]
    assert link.command("M114") == REPLIES["M114"]


def test_a_printer_jog_is_one_act_and_always_ends_absolute(fake_arduino_cli, scripted_links):
    """Relative, the move, absolute, with nothing of another jog between them; a move
    the board refuses, or one the latch lapsed under, still ends absolute; a move out
    of bounds sends nothing."""
    port = "/dev/ttyFAKE1"

    class SlowTransport(ScriptedTransport):
        def write(self, data):
            time.sleep(0.02)  # long enough for another thread's line to get between
            super().write(data)

    scripted_links.factory = SlowTransport
    scripted_links.control.arm(port)
    devices.printer_status(port, links=scripted_links)
    transport = ScriptedTransport.instances[0]
    start = len(transport.sent)
    threads = [
        threading.Thread(target=devices.printer_jog, args=(port, axis, mm, 3000))
        for axis, mm in (("X", 5), ("Z", -1), ("Y", 2.5))
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    jogs = transport.sent[start:]
    assert len(jogs) == 9
    for first in range(0, 9, 3):
        assert jogs[first] == "G91" and jogs[first + 2] == "G90"
        assert jogs[first + 1].startswith("G1 ")
    assert sorted(jogs[1::3]) == ["G1 X5 F3000", "G1 Y2.5 F3000", "G1 Z-1 F3000"]
    # Refused by the board: the refusal is the caller's, and absolute is put back.
    transport.replies = {**REPLIES, "G1 X7 F3000": ["Error:Printer stopped"]}
    start = len(transport.sent)
    with pytest.raises(ToolchainError, match="Printer stopped"):
        devices.printer_jog(port, "X", 7, 3000)
    assert transport.sent[start:] == ["G91", "G1 X7 F3000", "G90"]

    # The latch lets go between the first line and the move: absolute all the same.
    class Lapsing(SlowTransport):
        def write(self, data):
            super().write(data)
            if data.decode().strip() == "G91":
                scripted_links.control.disarm(port)

    transport.__class__ = Lapsing
    scripted_links.control.arm(port)
    start = len(transport.sent)
    with pytest.raises(gcode.ControlNotArmed):
        devices.printer_jog(port, "Y", 1, 3000)
    assert transport.sent[start:] == ["G91", "G90"]
    transport.__class__ = SlowTransport
    scripted_links.control.arm(port)
    start = len(transport.sent)
    with pytest.raises(ValueError, match="beyond"):
        devices.printer_jog(port, "X", 301, 3000)
    with pytest.raises(ValueError, match="X, Y or Z"):
        devices.printer_jog(port, "E", 1, 3000)
    assert transport.sent[start:] == []
    # The route: what the page's pad and the deck's knobs send.
    c = TestClient(app)
    r = c.post("/firmware/printers/jog", json={"port": port, "axis": "x", "mm": -2, "feed": 3000})
    assert r.status_code == 200, r.text
    assert r.json()["control"]["armed"] is True
    assert transport.sent[-3:] == ["G91", "G1 X-2 F3000", "G90"]


def test_two_starts_at_once_on_one_port_are_one_job_and_one_refusal(
    fake_arduino_cli, scripted_links, monkeypatch
):
    port = "/dev/ttyFAKE1"
    kept = devices.save_print_file("two.gcode", ("G1 X1\n" * 50).encode(), machine="printer")
    scripted_links.control.arm(port)
    devices.printer_status(port, links=scripted_links)
    real = devices._sha256_of

    def slow(file):
        time.sleep(0.2)  # between "does a job hold the port" and "this job holds it"
        return real(file)

    monkeypatch.setattr(devices, "_sha256_of", slow)
    outcomes: list = []

    def start():
        try:
            outcomes.append(devices.start_print(port, kept.id, links=scripted_links))
        except PortHeld as exc:
            outcomes.append(exc)

    threads = [threading.Thread(target=start) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    started = [o for o in outcomes if isinstance(o, devices.PrintJob)]
    assert len(started) == 1 and len(outcomes) == 2
    started[0].thread.join(10)
    sent = ScriptedTransport.instances[0].sent
    assert sent.count("G1 X1") == 50


def test_a_print_whose_board_restarts_while_paused_sends_no_more_of_the_file(
    fake_arduino_cli, scripted_links
):
    """A board that boots under a print -- its power cycled while the print is paused,
    say -- is cold and has no position: the print fails on its banner, and the next
    line of the file is never sent to it."""
    port = "/dev/ttyFAKE1"
    kept = devices.save_print_file("p.gcode", ("G1 X1\n" * 400).encode(), machine="printer")

    class SlowTransport(ScriptedTransport):
        def write(self, data):
            if data.decode().strip() == "G1 X1":
                time.sleep(0.01)
            super().write(data)

    scripted_links.factory = SlowTransport
    scripted_links.control.arm(port)
    job = devices.start_print(port, kept.id, links=scripted_links)
    time.sleep(0.15)
    job.pause()
    time.sleep(0.15)
    transport = ScriptedTransport.instances[0]
    moved = transport.sent.count("G1 X1")
    assert job.stage == "paused" and 0 < moved < 400
    transport.pending += "".join(line + "\n" for line in BOOT).encode()
    job.resume()
    job.thread.join(5)
    assert job.record.outcome == "failed" and "restarted" in job.record.reason
    assert transport.sent.count("G1 X1") == moved
    assert transport.sent[-4:] == ["M104 S0", "M140 S0", "M107", "M84"]


def test_a_server_that_stops_ends_its_jobs_and_makes_their_machines_safe(
    fake_arduino_cli, scripted_links
):
    """``stop_jobs``, as the server's shutdown calls it: a print is cancelled and its
    safe-off sent before the process goes; one stuck behind a line its board never
    answers is sent the stop."""
    port = "/dev/ttyFAKE1"
    kept = devices.save_print_file("long.gcode", ("G1 X1\n" * 400).encode(), machine="printer")

    class SlowTransport(ScriptedTransport):
        def write(self, data):
            if data.decode().strip() == "G1 X1":
                time.sleep(0.01)
            super().write(data)

    scripted_links.factory = SlowTransport
    scripted_links.control.arm(port)
    job = devices.start_print(port, kept.id, links=scripted_links)
    time.sleep(0.1)
    said = devices.stop_jobs(timeout=5)
    transport = ScriptedTransport.instances[0]
    assert job.finished is not None and job.record.outcome == "cancelled"
    assert transport.sent[-4:] == ["M104 S0", "M140 S0", "M107", "M84"]
    assert said == [f"{port}: print stopped with the server, and made safe"]
    assert devices.stop_jobs() == []  # nothing running: nothing sent, nothing said
    # Behind a home the board never answers: the stop itself, which waits for nothing.
    stuck = devices.save_print_file("home.gcode", b"G28\nG1 X1\n", machine="printer")
    halt = "Error:Printer halted. kill() called!"
    transport.replies = {**REPLIES, "G28": [], "M108": [], "M112": [halt]}
    scripted_links.control.arm(port)
    job = devices.start_print(port, stuck.id, links=scripted_links)
    for _ in range(300):
        if "G28" in transport.sent:
            break
        time.sleep(0.01)
    said = devices.stop_jobs(timeout=0.3)
    assert "M112" in transport.sent and "the stop was sent" in said[0]
    job.thread.join(5)
    assert job.finished is not None and "G1 X1" not in transport.sent[transport.sent.index("G28") :]


def test_the_app_ends_its_jobs_as_it_shuts_down(fake_arduino_cli, scripted_links):
    port = "/dev/ttyFAKE1"
    kept = devices.save_print_file("long.gcode", ("G1 X1\n" * 400).encode(), machine="printer")

    class SlowTransport(ScriptedTransport):
        def write(self, data):
            if data.decode().strip() == "G1 X1":
                time.sleep(0.01)
            super().write(data)

    scripted_links.factory = SlowTransport
    with TestClient(app) as c:
        c.post("/firmware/printers/control", json={"port": port, "armed": True}).raise_for_status()
        r = c.post("/firmware/printers/print", json={"port": port, "file_id": kept.id})
        assert r.status_code == 202, r.text
        time.sleep(0.1)
        job = devices.print_job(port)
        assert job.finished is None
    assert job.finished is not None and job.record.outcome == "cancelled"
    assert ScriptedTransport.instances[0].sent[-4:] == ["M104 S0", "M140 S0", "M107", "M84"]


def _orphan(port: str, identity: str = "FAKESERIAL1") -> jobs.Job:
    """A print kept as running that no thread runs: its server died under it."""
    started = datetime.now(timezone.utc)
    job = jobs.begin(
        jobs.Job(
            id=jobs.new_id(started, port),
            kind="print",
            machine=jobs.JobMachine(kind="printer", port=port, identity=identity),
            input=jobs.JobInput(name="lost.gcode", size=1, sha256="0" * 64, file_id="x"),
            started_at=started,
        ),
        live=lambda: None,
    )
    jobs._LIVE.pop(job.id)
    return job


def test_a_print_a_dead_server_left_running_is_made_safe_when_its_port_is_next_opened(
    fake_arduino_cli, scripted_links
):
    port = "/dev/ttyFAKE1"
    lost = _orphan(port)
    assert jobs.orphaned(port, "FAKESERIAL1")[0].id == lost.id
    devices.printer_status(port, links=scripted_links)
    transport = ScriptedTransport.instances[0]
    assert transport.sent[-4:] == ["M104 S0", "M140 S0", "M107", "M84"]
    kept = jobs.get(lost.id)
    assert kept.outcome == "failed" and "heaters and fan were turned off" in kept.reason
    assert jobs.orphaned(port, "FAKESERIAL1") == []
    log = scripted_links.log_for(port).since(0)["entries"]
    assert any(e["kind"] == "sys" and lost.id in e["text"] for e in log)
    # Once: the next poll, and the next open, send nothing of the kind.
    sent = len(transport.sent)
    devices.printer_status(port, links=scripted_links)
    assert not set(transport.sent[sent:]) & set(devices.PRINT_SAFE_OFF)


def test_a_printer_printing_from_its_card_is_not_turned_off_for_a_lost_print(
    fake_arduino_cli, scripted_links
):
    port = "/dev/ttyFAKE1"
    scripted_links.factory = lambda p, b: ScriptedTransport(p, b, replies=PRINTING)
    lost = _orphan(port)
    devices.printer_status(port, links=scripted_links)
    assert not set(ScriptedTransport.instances[0].sent) & set(devices.PRINT_SAFE_OFF)
    kept = jobs.get(lost.id)
    assert kept.outcome == "failed" and "printing from its card" in kept.reason


def test_a_stop_to_a_known_port_with_no_open_link_is_the_first_line_the_board_reads(
    fake_arduino_cli, scripted_links
):
    port = "/dev/ttyFAKE1"
    devices.printer_status(port, links=scripted_links)  # identified, and kept
    scripted_links.close(port)
    halt = "Error:Printer halted. kill() called!"
    scripted_links.factory = lambda p, b: ScriptedTransport(
        p, b, replies={**REPLIES, "M112": [halt]}
    )
    devices.printer_control(port, "M112", links=scripted_links)
    assert ScriptedTransport.instances[-1].sent == ["M112"]


def test_a_board_that_boots_as_its_port_is_opened_is_still_identified():
    """A port whose opening reboots its board says its banner into the first exchange:
    with no job on the link and no reset asked for, that is a board introducing
    itself, and its answer is waited for."""
    transport = ScriptedTransport("/dev/ttyFAKE1", 115200)
    link = gcode.GcodeLink("/dev/ttyFAKE1", 115200, transport)
    transport.pending += "".join(line + "\n" for line in BOOT).encode()
    info = gcode.identify_printer(link)
    assert info.firmware_name.startswith("Marlin TH3D UFW") and link.restarts == 1
    # Under a job, the same banner ends the exchange at once.
    link.job = {"kind": "print"}
    transport.pending += "".join(line + "\n" for line in BOOT).encode()
    with pytest.raises(ToolchainError, match="restarted before it answered M105"):
        link.command("M105")


# --- a poll while a job streams asks for temperatures and position only --------------


def _sent_by_poll(link, **kw):
    board = ScriptedTransport.instances[-1]
    before = len(board.sent)
    status = gcode.poll_printer(link, **kw)
    return status, board.sent[before:]


def test_an_idle_poll_asks_for_all_and_a_streaming_poll_for_all_but_the_card(
    scripted_links,
):
    link = scripted_links.open("/dev/ttyPOLL", 115200)
    status, sent = _sent_by_poll(link)
    assert sent == ["M105", "M114", "M27", "M119"]
    assert status.endstops["y_min"] == "TRIGGERED" and status.filament_present is True
    status, sent = _sent_by_poll(link, streaming=True)
    assert sent == ["M105", "M114", "M119"]
    assert status.hotends and status.position is not None
    # The runout sensor answers with the endstops, and a print is when filament runs out.
    assert status.endstops["y_min"] == "TRIGGERED" and status.filament_present is True
    assert (status.sd_printing, status.sd_progress, status.print_time_s) == (False, None, None)
    # A card print adds the time it has run, and only a poll that asks for the card.
    scripted_links.close("/dev/ttyPOLL")
    scripted_links.factory = lambda p, b: ScriptedTransport(p, b, replies=PRINTING)
    link = scripted_links.open("/dev/ttyPOLL", 115200)
    assert _sent_by_poll(link)[1] == ["M105", "M114", "M27", "M119", "M31"]
    assert _sent_by_poll(link, streaming=True)[1] == ["M105", "M114", "M119"]


class _Paced(ScriptedTransport):
    """A board that takes a moment per line, so a poll can come between two."""

    def write(self, data):
        time.sleep(0.002)
        super().write(data)


class _RunsOut(_Paced):
    """A board whose runout sensor opens once a hundred lines have been streamed to it."""

    def write(self, data):
        if data.decode().strip().startswith("G1"):
            self.streamed = getattr(self, "streamed", 0) + 1
            if self.streamed == 100:
                said = [ln for ln in self.replies["M119"] if not ln.startswith("filament:")]
                self.replies = {**self.replies, "M119": [*said[:-1], "filament: open", "ok"]}
        super().write(data)


def _stream_with_polls(port, scripted_links, lines=300, board=_Paced):
    scripted_links.factory = board
    devices.get_state().remember_device(
        DeviceInfo(
            port=port,
            printer=PrinterInfo(firmware_name="Marlin", identified_at=datetime.now(timezone.utc)),
        )
    )
    first = devices.printer_status(port, links=scripted_links)  # a full poll: the card is idle
    kept = devices.save_print_file("p.gcode", ("G1 X1\n" * lines).encode(), machine="printer")
    scripted_links.control.arm(port)
    board = ScriptedTransport.instances[-1]
    mark = len(board.sent)
    job = devices.start_print(port, kept.id, links=scripted_links)
    during = []
    while job.thread.is_alive():
        during.append(devices.printer_status(port, links=scripted_links))
        time.sleep(0.01)
    job.thread.join(20)
    return first, during, board.sent[mark:], job


def test_a_poll_made_while_a_print_streams_reads_the_endstops_and_not_the_card(
    scripted_links,
):
    port = "/dev/ttyPOLL"
    first, during, sent, job = _stream_with_polls(port, scripted_links)
    assert job.stage == "done"
    assert sent.count("M105") >= 2, "no poll came between two streamed lines"
    assert {"M105", "M114", "M119"} <= set(sent) and not {"M27", "M31"} & set(sent)
    # The fields it did not ask for are the full poll's, each with when it was read.
    streamed = [s for s in during if s.job is not None and s.raw]
    assert streamed and all(s.state == "printing" for s in streamed)
    for s in streamed:
        assert s.endstops == first.endstops and s.filament_present is first.filament_present
        assert set(s.held) == {
            "sd_printing",
            "sd_progress",
            "print_time_s",
        }
        assert all(at == first.polled_at for at in s.held.values())
        assert s.polled_at > first.polled_at
    # The first poll once the job has ended is a full one: all four lines, nothing held.
    board = ScriptedTransport.instances[-1]
    before = len(board.sent)
    after = devices.printer_status(port, links=scripted_links)
    assert board.sent[before:] == ["M105", "M114", "M27", "M119"]
    assert after.job is None and after.held == {} and after.state == "idle"


def test_filament_that_runs_out_while_a_host_print_streams_is_read_by_the_polls_during_it(
    scripted_links,
):
    """The runout sensor answers with the endstops, which a poll made while a job streams
    still asks for: filament that runs out mid-print is read as out by the next such poll,
    the print still streaming, and stays out."""
    first, during, sent, job = _stream_with_polls(
        "/dev/ttyPOLL", scripted_links, lines=400, board=_RunsOut
    )
    assert job.stage == "done" and first.filament_present is True
    streamed = [s for s in during if s.job is not None and s.raw]
    out = [i for i, s in enumerate(streamed) if s.filament_present is False]
    assert out, "no poll made during the print read the sensor once it had opened"
    assert all(s.filament_present is True for s in streamed[: out[0]])
    assert all(s.filament_present is False and s.state == "printing" for s in streamed[out[0] :])
    assert sent.count("M119") >= 2


def test_the_card_refusal_still_holds_while_a_host_print_streams(scripted_links):
    port = "/dev/ttyPOLL"
    first, during, sent, job = _stream_with_polls(port, scripted_links)
    streamed = [s for s in during if s.job is not None and s.raw]
    assert streamed
    # While a host job streams, what ``card_printing`` reads is the last full poll's
    # ``sd_printing``: the card was idle for the job to start, so it says nothing.
    assert all(can.card_printing(port, s) is None for s in streamed)
    # The refusals that hold then are the port's: one job at a time.
    scripted_links.close(port)
    # A card that prints, seen by a full poll, refuses a start and names the card.
    scripted_links.factory = lambda p, b: ScriptedTransport(p, b, replies=PRINTING)
    assert devices.printer_status(port, links=scripted_links).sd_printing
    kept = devices.save_print_file("q.gcode", b"G1 X1\n", machine="printer")
    scripted_links.control.arm(port)
    with pytest.raises(ToolchainError, match="the card is printing"):
        devices.start_print(port, kept.id, links=scripted_links)


def test_the_link_knows_the_axes_homed_since_the_board_started(scripted_links):
    """A `G28` answered `ok` homes what it names, all three where it names none; motors
    freed (`M84`) are no longer homed, and a board that restarts forgets them all."""
    port = "/dev/ttyFAKE1"
    link = scripted_links.open(port, 115200, settle=False)
    assert link.homed == set()
    link.command("G28 X Y")
    assert link.homed == {"X", "Y"}
    link.command("G28")
    assert link.homed == {"X", "Y", "Z"}
    link.command("G29 V3")
    assert link.homed == {"X", "Y", "Z"}
    link.command("M84 Z")
    assert link.homed == {"X", "Y"}
    link.command("M84")
    assert link.homed == set()
    link.command("G28")
    board = ScriptedTransport.instances[-1]
    board.pending += b"start\n"
    link._read_line(1.0)
    assert link.restarts >= 1 and link.homed == set()
    assert gcode.homes("G280") == set() and gcode.homes("g28 z") == {"Z"}


def test_a_stop_said_while_a_resume_is_landing_is_not_held_behind_it(
    fake_arduino_cli, scripted_links, let_go
):
    gate = threading.Event()
    job = _held_at_the_bed(scripted_links, gate, let_go)
    job.pause()
    realtime = job._realtime
    at = {}

    def stop():
        job.cancel(quiet=True)
        at["cancelled"] = time.monotonic()

    def slow_resume(name):
        # The resume's realtime character takes half a second to go, and a stop is said
        # meanwhile, as the emergency stop's cancel is: it lands at once, not after.
        if name == "RESUME" and "said" not in at:
            at["said"] = time.monotonic()
            threading.Thread(target=stop).start()
            time.sleep(0.5)
        realtime(name)

    job._realtime = slow_resume
    job.resume()
    for _ in range(300):
        if "cancelled" in at:
            break
        time.sleep(0.01)
    assert at["cancelled"] - at["said"] < 0.2, "the stop waited for the resume"
    gate.set()
    job.thread.join(30)
    assert not job.thread.is_alive() and job.stage == "cancelled"
