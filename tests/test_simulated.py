"""`apothecary serve --simulated`'s folder and seed (apothecary/simulated.py).

The simulated server runs on a state folder of its own, never the person's ``~/.apothecary``
or their pins, and every port it has is the simulated engine's. These hold the
folder -- where it is, what is in it, that it is kept between runs and that
nothing is written outside it -- and the seed, printer_1's mainboard pinned to the
simulated Ender, with every real port refused. tests/e2e/test_simulated_machines.py goes
round each loop against the simulated server's own server.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from click.testing import CliRunner
from firmware_helpers import _isolate_firmware_state
from slicer_helpers import write_fake_orcaslicer

from apothecary import simulated
from apothecary.cli.main import cli
from apothecary.cli.server import DEFAULT_PORT, PORT_ENV
from apothecary.projects.parts.skeleton import ROOT

PATHS = (
    "APOTHECARY_STATE_DIR",
    "APOTHECARY_PICTURE_ROOT",
    "APOTHECARY_TOOLS_DIR",
    "APOTHECARY_CACHE_DIR",
    "APOTHECARY_VARIANTS_REPO",
    "ARDUINO_CLI",
    "CARGO",
    "ESPFLASH",
)


@pytest.fixture
def person(tmp_path, monkeypatch):
    """A person's own folders, which the simulated server must leave as it found them: their
    state, their tools (with nothing installed) and their render cache."""
    folders = {name: tmp_path / name for name in ("state", "tools", "cache")}
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(folders["state"]))
    monkeypatch.setenv("APOTHECARY_TOOLS_DIR", str(folders["tools"]))
    monkeypatch.setenv("APOTHECARY_CACHE_DIR", str(folders["cache"]))
    monkeypatch.setenv("APOTHECARY_ORCASLICER", "none")
    return folders


def test_the_simulated_server_folder_is_the_checkouts_cache_unless_the_cache_is_elsewhere(
    monkeypatch,
):
    monkeypatch.delenv("APOTHECARY_CACHE_DIR", raising=False)
    assert simulated.simulated_root() == ROOT / ".cache" / "simulated"
    assert simulated.shown(simulated.simulated_root()) == ".cache/simulated"
    monkeypatch.setenv("APOTHECARY_CACHE_DIR", "/somewhere/else")
    assert simulated.simulated_root() == Path("/somewhere/else/simulated")


def test_the_simulated_server_runs_on_a_folder_of_its_own(person):
    made = simulated.prepare()
    root = person["cache"] / "simulated"
    assert made.root == root.resolve()
    for name in PATHS:
        where = Path(made.env[name])
        assert where.is_relative_to(made.root), (name, where)
        assert where.exists(), name
    home = Path.home() / ".apothecary"
    assert not any(Path(v).is_relative_to(home) for v in made.env.values() if v.startswith("/"))
    # Every port the simulated engine's; the scripted bench, its devkit on; no esptool.
    assert made.env["APOTHECARY_SERIAL_ENGINE"] == "simulated"
    assert made.env["APOTHECARY_SIMULATED_PRINTER"] == "idle"
    assert made.env["ESPTOOL"] == "none" and made.env["FAKE_DEVKIT"] == "1"
    for tool in ("ARDUINO_CLI", "CARGO", "ESPFLASH"):
        assert os.access(made.env[tool], os.X_OK), tool
    # Pictures beside the state, never inside it: the picture root refuses that.
    assert not Path(made.env["APOTHECARY_PICTURE_ROOT"]).is_relative_to(
        made.env["APOTHECARY_STATE_DIR"]
    )
    # The person's state and tools are as they were: nothing written there.
    assert not person["state"].exists() and not person["tools"].exists()
    assert sorted(p.name for p in person["cache"].iterdir()) == ["simulated"]


def test_the_simulated_server_has_a_drawn_whiteboard_among_its_pictures_and_leaves_a_changed_one(
    person,
):
    """The examples' drawn whiteboard is copied in once, and a person's own picture
    of that name is left as it is on the next run."""
    made = simulated.prepare()
    there = Path(made.env["APOTHECARY_PICTURE_ROOT"]) / simulated.WHITEBOARD
    drawn = simulated.ROOT / "examples" / "pictures" / simulated.WHITEBOARD
    assert there.read_bytes() == drawn.read_bytes()
    there.write_bytes(b"a person's own")
    simulated.prepare()
    assert there.read_bytes() == b"a person's own"


def test_the_simulated_server_is_kept_between_runs(person):
    first = simulated.prepare()
    kept = Path(first.env["APOTHECARY_PICTURE_ROOT"]) / "captures" / "a.png"
    kept.parent.mkdir(parents=True)
    kept.write_bytes(b"a picture taken last time")
    variants = Path(first.env["APOTHECARY_VARIANTS_REPO"])
    saved = subprocess.run(
        ["git", "rev-parse", "--git-dir"], cwd=variants, capture_output=True, text=True
    )
    assert saved.returncode == 0, saved.stderr
    again = simulated.prepare()
    assert again.root == first.root and again.env == first.env
    assert kept.read_bytes() == b"a picture taken last time"


def test_the_simulated_server_slices_with_the_persons_orcaslicer_read_where_it_is(
    person, tmp_path, monkeypatch
):
    """Found as their own serve finds it, and named where it is: the simulated server's tools
    folder is its own, so it is named rather than looked for there."""
    orca = write_fake_orcaslicer(tmp_path / "theirs")
    monkeypatch.setenv("APOTHECARY_ORCASLICER", str(orca))
    made = simulated.prepare()
    assert made.orcaslicer == orca and made.env["APOTHECARY_ORCASLICER"] == str(orca)
    monkeypatch.setenv("APOTHECARY_ORCASLICER", "none")
    made = simulated.prepare()
    assert made.orcaslicer is None and "APOTHECARY_ORCASLICER" not in made.env


@pytest.mark.parametrize("failure", ["missing", "hung"])
def test_a_git_that_is_missing_or_does_not_answer_leaves_the_simulated_server_without_saves(
    tmp_path, monkeypatch, failure
):
    """The simulated server's variants repository is made by git, each call given a time: a git that
    is not there, or does not answer in time, leaves the simulated server running without one."""
    calls = []

    def run(argv, **kwargs):
        calls.append(kwargs.get("timeout"))
        if failure == "missing":
            raise FileNotFoundError("git")
        raise subprocess.TimeoutExpired(argv, kwargs.get("timeout"))

    monkeypatch.setattr(simulated.subprocess, "run", run)
    assert simulated._variants_repo(tmp_path / "variants.git") is None
    assert calls and all(t == simulated.GIT_TIMEOUT_S for t in calls)


def test_the_seed_refuses_outside_the_simulated_server(monkeypatch):
    monkeypatch.delenv(simulated.SIMULATED_ENV, raising=False)
    with pytest.raises(RuntimeError, match="their own environment only"):
        simulated.seed()


def test_the_seed_pins_printer_1s_mainboard_and_touches_no_real_port(person, monkeypatch, tmp_path):
    """printer_1's mainboard pinned to the simulated Ender, identified as a printer;
    pyserial is never asked to open or list a port."""
    import serial
    import serial.tools.list_ports

    from apothecary.firmware import devices, gcode, toolchains

    touched: list = []

    def refuse(*args, **kwargs):
        touched.append(args)
        raise AssertionError("the simulated server touched a real serial port")

    monkeypatch.setattr(serial.Serial, "open", refuse)
    monkeypatch.setattr(serial.tools.list_ports, "comports", refuse)
    made = simulated.prepare()
    for key, value in made.env.items():
        monkeypatch.setenv(key, value)
    _isolate_firmware_state(monkeypatch, tmp_path)
    monkeypatch.setenv("APOTHECARY_STATE_DIR", made.env["APOTHECARY_STATE_DIR"])
    toolchains.reset_toolchains()
    links = gcode.PrinterLinks()
    monkeypatch.setattr(gcode, "_LINKS", links)
    try:
        identity = simulated.seed()
        assert identity == "FAKESERIAL1"
        pins = {b.path: b.identity for b in devices.get_state().bindings(simulated.SITE)}
        assert pins == {simulated.BOARD: "FAKESERIAL1", simulated.CONTROLLER: "FAKEROUTER3"}
        printer = devices.known_device(simulated.PRINTER)
        assert printer.printer.machine_type == "Simulated Ender"
        # The router's work zero is the coupon's stock, wherever the tool stands: a file's
        # zero, in the working area, is the machine's offset plus its travel.
        from apothecary.example_hierarchy import ROUTER_COUPON_WORK_ZERO as zero
        from apothecary.projects.parts.anolex_4060_evo_ultra_2 import WORK

        offset = devices.printer_status(simulated.ROUTER).work_offset
        assert (offset["x"] + WORK.x, offset["y"] + WORK.y, offset["z"] + WORK.z) == (
            zero.x,
            zero.y,
            zero.z,
        )
        router = devices.known_device(simulated.ROUTER)
        assert router.printer.dialect == "grbl" and router.printer.machine == "router"
        # Every port the simulated server has is the scripted bench's: the printer, the devkit and
        # the router.
        ports = [d.port for d in devices.detected_devices(fresh=True)]
        assert set(ports) == {
            "/dev/ttyFAKE0",
            simulated.PRINTER,
            simulated.DEVKIT,
            simulated.ROUTER,
        }, ports
    finally:
        links.stop_all()
        toolchains.reset_toolchains()
    assert touched == []
    assert Path(made.env["APOTHECARY_STATE_DIR"], "firmware-state.json").exists()
    assert not person["state"].exists()


def test_a_real_board_plugged_in_is_neither_listed_nor_opened(person, monkeypatch, tmp_path):
    """With a board on COM3 and a Stream Deck on USB, the simulated server's environment lists
    neither, and a request naming COM3 is answered by the simulated printer: what opens a
    port, what listens to one and what looks for a deck all take the simulated engine."""
    from types import SimpleNamespace

    import serial
    import serial.tools.list_ports

    from apothecary.firmware import deck, devices, gcode, serial_monitor, toolchains

    touched: list = []

    def listed():
        touched.append("listed")
        return [
            SimpleNamespace(
                device="COM3", vid=0x10C4, pid=0xEA60, serial_number="REAL", location=None
            )
        ]

    def looked():
        touched.append("looked for a deck")
        raise AssertionError("the simulated server looked for a real deck")

    def opened(self):
        touched.append(self.port)

    monkeypatch.setattr(serial.Serial, "open", opened)
    monkeypatch.setattr(serial.tools.list_ports, "comports", listed)
    monkeypatch.setattr(deck, "_manager", looked)
    monkeypatch.setenv("APOTHECARY_SERIAL_ENGINE", "pyserial")
    assert [b.port for b in serial_monitor.list_ports()] == ["COM3"]  # it is there to be found
    assert touched.pop() == "listed"

    made = simulated.prepare()
    for key, value in made.env.items():
        monkeypatch.setenv(key, value)
    _isolate_firmware_state(monkeypatch, tmp_path)
    toolchains.reset_toolchains()
    try:
        assert "COM3" not in [d.port for d in devices.detected_devices(fresh=True)]
        assert serial_monitor.list_ports() == []
        assert isinstance(gcode.open_transport("COM3", 115200), gcode.SimulatedPrinter)
        assert [d.id for d in deck.Decks().list()] == [simulated.DECK]
    finally:
        toolchains.reset_toolchains()
    assert touched == []


def test_the_simulated_console_sweeps_every_rig_as_a_put_would(monkeypatch):
    """The simulated server's simulated console sets the theatre's levels in the server's own
    state: its fixtures show a colour, and a sweep a moment later a different one."""
    from fastapi.testclient import TestClient

    from apothecary.api import app
    from apothecary.routes import lighting as lighting_routes

    monkeypatch.setattr(lighting_routes, "_states", {})
    here = TestClient(app)
    assert simulated.sweep_the_rigs_once(0.0) >= 1
    first = here.get("/sites/theatre/lighting/state").json()
    assert first["seq"] > 0 and any(any(rgb) for rgb in first["rgb"].values()), first
    simulated.sweep_the_rigs_once(2.0)
    second = here.get("/sites/theatre/lighting/state").json()
    assert second["seq"] > first["seq"] and second["rgb"] != first["rgb"]


def test_serve_help_describes_simulated_machines_and_shows_the_defaults():
    said = CliRunner().invoke(cli, ["serve", "--help"], terminal_width=200).output
    assert "--simulated" in said and "simulated Ender" in said and ".cache/simulated" in said
    flat = " ".join(said.split())
    assert "Serve without --simulated for the real ones" in flat
    assert "A simulated console sweeps the theatre's lighting rig" in flat
    assert "[default: 127.0.0.1]" in said
    assert f"[env var: {PORT_ENV}; default: {DEFAULT_PORT}]" in said


def test_the_simulated_server_names_alfred_and_joe_with_published_tokens(monkeypatch, tmp_path):
    """The simulated state folder's table lists both, each token is the documented one,
    a table or token already kept is not replaced, and none is seeded outside the
    simulated server's own environment (the real state folder is never written)."""
    import json

    from apothecary.family import hub, roster, tokens

    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.delenv(simulated.SIMULATED_ENV, raising=False)
    with pytest.raises(RuntimeError, match="simulated server's folder only"):
        simulated.seed_family()
    assert not (tmp_path / "state").exists()
    monkeypatch.setenv(simulated.SIMULATED_ENV, str(tmp_path))
    hub.close()
    simulated.seed_family()
    assert json.loads(hub.table_file().read_text(encoding="utf-8")) == {"pull": ["alfred", "joe"]}
    assert tokens.check("alfred", "simulated-alfred-token")
    assert tokens.check("joe", "simulated-joe-token")
    assert not tokens.check("joe", "simulated-alfred-token")
    assert {r["name"]: r["token"] for r in roster.listing()}["joe"] is True
    kept = tokens.make("joe")
    simulated.seed_family()
    assert tokens.check("joe", kept)  # a token the owner made is kept
    hub.close()
