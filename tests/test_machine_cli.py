"""`apothecary machine`: a machine switched from the command line, through a running
server as the page switches it (apothecary/cli/machine.py). The requests go to the app
in this process."""

from __future__ import annotations

import click
import pytest
from click.testing import CliRunner
from fastapi.testclient import TestClient

from apothecary import sites
from apothecary.api import app
from apothecary.cli import machine as machine_cli
from apothecary.cli.main import cli

client = TestClient(app)


@pytest.fixture(autouse=True)
def garage(tmp_path, monkeypatch, fake_orcaslicer):
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    sites.store.reset("garage")

    def call(base, method, path, body=None):
        r = client.request(method, path, json=body)
        if r.status_code >= 400:
            raise click.ClickException(f"{r.json().get('detail')} ({r.status_code})")
        return r.json()

    monkeypatch.setattr(machine_cli, "_call", call)
    yield
    sites.store.reset("garage")


def _run(*args: str):
    return CliRunner().invoke(cli, ["machine", *args])


def test_show_lists_each_thing_its_options_and_the_setups():
    shown = _run("show", "cnc_router")
    assert shown.exit_code == 0, shown.output
    assert "rotary: Rotary axis, now not fitted" in shown.output
    assert "* off: Not fitted" in shown.output and "  on: Fitted" in shown.output
    assert "* flat: Flat table (the part's): Rotary axis: not fitted" in shown.output


def test_switch_and_setup_say_what_changed_and_what_is_left_to_the_controller():
    on = _run("switch", "cnc_router", "rotary", "on")
    assert on.exit_code == 0, on.output
    assert "Rotary axis: not fitted -> chuck x 250" in on.output
    assert "control:rotary-settings" in on.output and "Nothing was sent to the board" in on.output
    kept = _run("keep-setup", "cnc_router", "turning", "Turning", "--only", "rotary")
    assert kept.exit_code == 0 and "Turning kept: Rotary axis:" in kept.output
    flat = _run("setup", "cnc_router", "flat")
    assert "-> not fitted" in flat.output
    assert "nothing changed" in _run("setup", "cnc_router", "flat").output
    assert _run("setup", "cnc_router", "turning").exit_code == 0
    assert _run("forget-setup", "cnc_router", "turning").exit_code == 0


def test_a_refusal_is_the_server_s_words_and_a_failed_exit():
    odd = _run("switch", "cnc_router", "nozzle", "on")
    assert odd.exit_code == 1 and "has no nozzle to switch" in odd.output


def test_without_a_server_it_says_how_to_start_one(monkeypatch):
    monkeypatch.undo()
    result = _run("show", "cnc_router", "--url", "http://127.0.0.1:9")
    assert result.exit_code == 1 and "apothecary serve" in result.output
