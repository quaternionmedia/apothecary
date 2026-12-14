"""Part › Circuit: the router's controller board drawn from its circuit, and what the
readings filed at the bench say. Two readings are filed under the board ``bench`` before
the server starts, as ``apothecary circuit read`` files them. The ring's Part › View ›
Circuit on cnc_router shows the board's map, a thing chosen on it says what it is and
where that came from, and the window says what remains and the check to take next. A
third reading filed while the page is open is read by Read again.

Runs against a server of its own, its state folder this module's. Nothing is armed,
started or sent to a machine, and the page files nothing.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pytest
import rings
import windows
from garage import open_garage, said
from playwright.sync_api import Page, expect

from apothecary.circuits import readings, record

PART = "anolex_4060_evo_ultra_2"
ROUTER = "cnc_router"
SAID_MS = 15000


def _file(state, check: str, value, minutes: int) -> None:
    """One reading filed under ``bench`` in the server's state folder."""
    before = os.environ.get("APOTHECARY_STATE_DIR")
    os.environ["APOTHECARY_STATE_DIR"] = str(state)
    try:
        readings.take(
            record.of(PART),
            "bench",
            check,
            value,
            at=datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc) + timedelta(minutes=minutes),
        )
    finally:
        if before is None:
            del os.environ["APOTHECARY_STATE_DIR"]
        else:
            os.environ["APOTHECARY_STATE_DIR"] = before


@pytest.fixture(scope="module")
def state(tmp_path_factory):
    return tmp_path_factory.mktemp("circuit") / "state"


@pytest.fixture(scope="module")
def url(start_server, state):
    """This module's own server, two readings filed under ``bench`` in its state folder."""
    _file(state, "supply-short", 480, 0)
    _file(state, "browned-pin", "ground", 1)
    return start_server({"APOTHECARY_STATE_DIR": str(state)})


def _circuit(page: Page):
    return windows.panel(page, "part-circuit")


def _open(page: Page, url: str) -> None:
    open_garage(page, url)
    rings.on_row(page, ROUTER, "Part", "View", "Circuit", "Circuit")
    said(page, f"{PART}'s board in Part › Circuit")
    expect(_circuit(page).locator("#circuit-map .thing").first).to_be_visible(timeout=SAID_MS)


@pytest.mark.e2e
def test_the_ring_shows_a_part_s_board_and_what_its_readings_say(page: Page, url: str):
    _open(page, url)
    window = _circuit(page)
    expect(window.locator("#circuit-title")).to_have_text(f"Circuit: {PART}, A-X5.8.6")
    expect(window.locator("#circuit-board")).to_have_value("bench")
    expect(window.locator("#circuit-board-said")).to_have_text("2 readings that count")
    # The map: every thing the record places, by the side of the board it is on.
    names = window.locator("#circuit-map .thing").evaluate_all(
        "(all) => all.map((g) => g.dataset.thing)"
    )
    assert {"A-CLM", "A-Motor", "USB", "ESP32", "USB chip", "DC24V+", "USB shell"} <= set(names)
    assert "side-motor" in window.locator("[data-thing='A-CLM']").get_attribute("class")
    assert "side-logic" in window.locator("[data-thing='USB']").get_attribute("class")
    assert "how-inferred" in window.locator("[data-thing='USB shell']").get_attribute("class")
    # What the two readings say: two modes ruled out, each by its reading.
    expect(window.locator("#circuit-said p").first).to_have_text("5 of 7 remain.")
    ruled = window.locator("#circuit-modes li.ruled")
    expect(ruled).to_have_count(2)
    expect(ruled.nth(0)).to_contain_text("ruled out: supply-short read clear")
    expect(ruled.nth(1)).to_contain_text("ruled out: browned-pin read ground")
    expect(window.locator("#circuit-readings li")).to_have_text(
        ["supply-short: 480 Ω, clear", "browned-pin: ground"]
    )
    # The check to take next, with the command that files it at the bench.
    expect(window.locator("#circuit-said p").nth(1)).to_contain_text("Next, power off: ")
    expect(window.locator("#circuit-next code")).to_contain_text("apothecary circuit read bench ")
    expect(window.locator("#circuit-next .held")).to_contain_text("usb waits for rail-5v")
    # A thing a mode that remains affects is ringed; one only a ruled-out mode affects is not.
    assert "suspect" in window.locator("[data-thing='USB chip']").get_attribute("class")
    assert "suspect" not in window.locator("[data-thing='A driver']").get_attribute("class")


@pytest.mark.e2e
def test_a_thing_chosen_on_the_map_says_what_it_is_and_what_was_read_there(page: Page, url: str):
    _open(page, url)
    window = _circuit(page)
    chosen = window.locator("#circuit-chosen")
    expect(chosen).to_be_hidden()
    window.locator("[data-thing='A-CLM']").click()
    expect(chosen).to_be_visible()
    expect(chosen.locator("ol.pins li")).to_have_count(5)
    expect(chosen.locator("ol.pins li").nth(3)).to_contain_text("GND on GND")
    expect(chosen.locator("ol.pins li").nth(3)).to_have_text("GND on GND silkscreen")
    assert "EN at the end beside A-Motor" in (
        chosen.locator("ol.pins li .src").nth(3).get_attribute("title")
    )
    expect(chosen).to_contain_text("Pin 1 is at the end beside A-Motor.")
    # The checks taken at it, and what each read.
    expect(chosen.locator("ul.checks")).to_contain_text("browned-pin, power off: read ground")
    expect(chosen.locator("ul.checks")).to_contain_text("pin-order, power off: not read")
    assert "chosen" in window.locator("[data-thing='A-CLM']").get_attribute("class")
    # By the keyboard: Enter on another.
    window.locator("[data-thing='USB chip']").focus()
    page.keyboard.press("Enter")
    expect(chosen).to_contain_text("the USB serial chip, a CH340")
    expect(chosen).to_contain_text("measured: ")
    expect(chosen).to_contain_text("Fault current returned through the USB cable: remains")


@pytest.mark.e2e
def test_read_again_reads_a_reading_filed_at_the_bench_since(page: Page, url: str, state):
    _open(page, url)
    window = _circuit(page)
    expect(window.locator("#circuit-readings li")).to_have_count(2)
    _file(state, "pin-order", "joined", 2)
    window.locator("#circuit-again").click()
    said(page, "Read again: bench's readings read again: 5 of 7 remain.")
    expect(window.locator("#circuit-readings li")).to_have_count(3)
    window.locator("[data-thing='A-CLM']").click()
    expect(window.locator("#circuit-chosen ol.pins li").nth(3)).to_contain_text(
        "confirmed by a reading"
    )
    # The ring's Read again is the same act.
    rings.on_row(page, ROUTER, "Part", "View", "Circuit", "Read again")
    said(page, "Read again: bench's readings read again: 5 of 7 remain.")


@pytest.mark.e2e
def test_a_part_with_no_circuit_has_no_circuit_cell(page: Page, url: str):
    open_garage(page, url)
    rings.on_row(page, "printer_1", "Part", "View")
    assert "Circuit" not in rings.labels(page)
