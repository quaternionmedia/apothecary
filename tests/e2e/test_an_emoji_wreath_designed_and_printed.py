"""An emoji wreath designed in the page and printed, through the page's own controls alone.

In the universe, badge_set's Parameters takes the preset ❀ Wreath and Apply draws it. In
the Set window its two words are typed again, a moon round DREAM, and the ring made ten
round. One of the ten is chosen there and made another emoji in Characters, found by its
name, while the other nine stay the words'. The Badge window's ⚒ Print takes the wreath
to the garage's printer_1 and slices it as drawn; control is armed and ▶ Print sends it,
and the print runs to its end on the simulated printer.

Nothing is driven by script: every step is a click, a choice or a key, as a person would
make it. What is checked is what the page shows. Runs against a simulated server of its
own, its slicer a scripted OrcaSlicer. No real port is opened.
"""

from __future__ import annotations

import pytest
import windows
from garage import row, select
from part_editing import edit, param
from playwright.sync_api import Page, expect
from simulated_process import guarded_env, start_simulated, still_folder, stop
from slicer_helpers import write_fake_orcaslicer

DRAWN_MS = 120000
PRINTED_MS = 180000


@pytest.fixture(scope="module")
def simulated(base_url):
    """``base_url`` is asked for only so that with no server to run against this is
    skipped, as every browser test is."""
    folder = still_folder("emoji-wreath-simulated")
    env = guarded_env(folder)
    env["APOTHECARY_ORCASLICER"] = str(write_fake_orcaslicer(folder / "their-orcaslicer"))
    # A short print: a few layers, no dwell after each move.
    env["FAKE_ORCA_LAYERS"], env["FAKE_ORCA_DWELL"] = "3", "0"
    url, proc = start_simulated(folder, env)
    yield url
    stop(proc)


def _typed(box, value: str) -> None:
    box.click()
    box.press("Control+a")
    box.press_sequentially(value, delay=40)


@pytest.mark.e2e
def test_an_emoji_wreath_is_designed_in_the_page_and_printed_on_the_simulated_printer(
    page: Page, simulated
):
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    status = page.locator("#status")
    page.goto(f"{simulated}/viewer/sites/apothecary")
    expect(row(page, "badge_set")).to_be_visible(timeout=30000)

    # The wreath, from its preset in Parameters, drawn by Apply.
    edit(page, "badge_set", scad=False)
    page.select_option("#part-preset", "wreath")
    expect(status).to_contain_text("wreath staged")
    expect(param(page, "ring_word").locator(".param-text")).to_have_value("⭐")
    expect(param(page, "centre_word").locator(".param-text")).to_have_value("WISH")
    page.locator("#apply-btn").click()
    expect(status).to_contain_text("badge_set", timeout=DRAWN_MS)

    # Its words and its count in the Set window: a moon round DREAM, ten times.
    select(page, "badge_set")
    windows.from_the_windows_menu(page, "set")
    set_window = windows.panel(page, "set")
    expect(set_window.locator(".set-item")).to_have_count(9, timeout=DRAWN_MS)
    _typed(set_window.locator(".set-fields .param[data-field='ring_word'] .param-text"), "🌙")
    _typed(set_window.locator(".set-fields .param[data-field='centre_word'] .param-text"), "DREAM")
    _typed(set_window.locator(".set-fields .param[data-field='ring_count'] .param-number"), "10")
    items = set_window.locator(".set-item")
    expect(items).to_have_count(11, timeout=DRAWN_MS)
    expect(items.first).to_contain_text("DREAM", timeout=DRAWN_MS)
    expect(items.nth(1)).to_contain_text("🌙")
    expect(items.nth(10)).to_contain_text("🌙")

    # One character of the ring changed by itself: the fourth moon, a sparkle found by
    # its name in Characters.
    items.nth(4).click()
    expect(items.nth(4)).to_have_attribute("aria-pressed", "true")
    windows.from_the_windows_menu(page, "badge")
    badge = windows.panel(page, "badge")
    expect(badge.locator(".badge-what")).to_contain_text("mark 5 of 11", timeout=20000)
    badge.locator(".badge-fields .param[data-field='emoji'] .param-pick").click()
    palette = windows.panel(page, "characters")
    palette.locator(".characters-find").fill("sparkles")
    sparkles = palette.locator(".characters-one[data-character='✨']")
    expect(sparkles).to_be_visible(timeout=20000)
    sparkles.click()
    windows.tab(page, "set").click()
    expect(items.nth(4)).to_contain_text("✨", timeout=DRAWN_MS)
    expect(items.nth(4)).to_have_attribute("data-held", "true", timeout=DRAWN_MS)
    expect(items.nth(3)).to_have_attribute("data-held", "false")
    expect(items.nth(5)).to_contain_text("🌙")

    # ⚒ Print: the garage's printer_1, the wreath sliced as drawn.
    windows.tab(page, "badge").click()
    badge.locator(".badge-make[data-make='printer']").click()
    expect(status).to_contain_text("kept and chosen", timeout=DRAWN_MS)
    windows.machine_ready(page, "printer")
    machine = windows.machine(page)
    expect(machine.locator("#print-title")).to_have_text("Print from here")
    expect(machine.locator("#print-part")).to_have_value("badge_set")
    # What is sliced is the variant drawn last in the universe, the sparkle with it: the
    # as line and the slice name the same one.
    as_said = machine.locator("#print-as-said")
    expect(as_said).to_contain_text("the variant drawn in apothecary")
    key = as_said.inner_text().rsplit("(", 1)[1].rstrip(")")
    expect(machine.locator("#print-slice-said")).to_contain_text(f"badge_set (the variant {key})")

    # Armed, ▶ Print sends it, and the print runs to its end.
    windows.tab(page, "machine").click()
    machine.locator("#ctl").check()
    windows.tab(page, "machine-print").click()
    start = machine.locator("#print-start")
    expect(start).to_be_enabled(timeout=20000)
    page.once("dialog", lambda dialog: dialog.accept())
    start.click()
    expect(status).to_contain_text("ended: done", timeout=PRINTED_MS)
    assert errors == [], errors


@pytest.mark.e2e
def test_a_row_of_four_wreaths_a_name_each_is_made_on_the_router(page: Page, simulated):
    """The preset ⁘ Wreaths in Parameters, applied: four wreaths in the Set window, listed
    by their middle words. The names typed in `centres` and the ring's emoji swapped in
    `words`, once for all four; drawn for the 6 mm end mill the router has, ⚒ Make in the
    header writes the row's toolpath on the garage's router, from one piece of flat
    stock. Every step a click, a choice or a key."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    status = page.locator("#status")
    page.goto(f"{simulated}/viewer/sites/apothecary")
    expect(row(page, "badge_set")).to_be_visible(timeout=30000)
    edit(page, "badge_set", scad=False)
    page.select_option("#part-preset", "wreaths")
    expect(status).to_contain_text("wreaths staged")
    page.locator("#apply-btn").click()
    expect(status).to_contain_text("badge_set", timeout=DRAWN_MS)
    select(page, "badge_set")
    windows.from_the_windows_menu(page, "set")
    set_window = windows.panel(page, "set")
    items = set_window.locator(".set-item")
    expect(items).to_have_count(4, timeout=DRAWN_MS)
    expect(items).to_have_text(["ONE1", "TWO2", "THREE3", "FOUR4"])
    _typed(set_window.locator(".set-fields .param[data-field='centres'] .param-text"), "ANNA, BEN, CLEO, DEV")
    expect(items).to_have_text(["ANNA1", "BEN2", "CLEO3", "DEV4"], timeout=DRAWN_MS)
    _typed(set_window.locator(".set-fields .param[data-field='ring_word'] .param-text"), "🌸❤")
    expect(status).to_contain_text("badge_set", timeout=DRAWN_MS)
    # The garage's router has its 6 mm end mill fitted, as it ships: the row is drawn
    # for it in Parameters, and what is finer than it is said, not refused.
    tool = param(page, "tool").locator(".param-number")
    tool.fill("6")
    page.locator("#apply-btn").click()
    expect(status).to_contain_text("badge_set", timeout=DRAWN_MS)
    make = page.locator("#make-here")
    expect(make).to_contain_text("cnc_router", timeout=DRAWN_MS)
    make.click()
    expect(status).to_contain_text("kept and chosen", timeout=DRAWN_MS)
    windows.machine_ready(page, "router")
    machine = windows.machine(page)
    expect(machine.locator("#print-part")).to_have_value("badge_set")
    expect(machine.locator("#print-slice-said")).to_contain_text("badge_set (the variant")
    expect(machine.locator("#print-slice-said")).to_contain_text("stock 354 x 96")
    assert errors == [], errors


@pytest.mark.e2e
def test_one_plate_of_the_row_is_composed_in_the_badge_window_by_itself(page: Page, simulated):
    """⁘ Wreaths applied, the second plate chosen in the Set window: the Badge window
    composes it as ◎ Plate, its own middle word typed and a clover added to its ring from
    the palette. That plate alone is held, the Set window lists it by its new word, and
    the other three stay the set's. Every step a click, a choice or a key."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    status = page.locator("#status")
    page.goto(f"{simulated}/viewer/sites/apothecary")
    expect(row(page, "badge_set")).to_be_visible(timeout=30000)
    edit(page, "badge_set", scad=False)
    page.select_option("#part-preset", "wreaths")
    expect(status).to_contain_text("wreaths staged")
    page.locator("#apply-btn").click()
    expect(status).to_contain_text("badge_set", timeout=DRAWN_MS)
    select(page, "badge_set")
    windows.from_the_windows_menu(page, "set")
    set_window = windows.panel(page, "set")
    items = set_window.locator(".set-item")
    expect(items).to_have_count(4, timeout=DRAWN_MS)
    items.nth(1).click()
    windows.from_the_windows_menu(page, "badge")
    badge = windows.panel(page, "badge")
    expect(badge.locator(".badge-kind[data-kind='plate']")).to_have_attribute("aria-pressed", "true", timeout=20000)
    expect(badge.locator(".badge-what")).to_contain_text("plate 2 of 4, TWO in the middle, ⭐🌙 round it")
    _typed(badge.locator(".param[data-field='centre'] .param-text"), "BEN")
    badge.locator(".param[data-field='ring'] .param-pick").click()
    palette = windows.panel(page, "characters")
    palette.locator(".characters-find").fill("four leaf clover")
    clover = palette.locator(".characters-one[data-character='🍀']")
    expect(clover).to_be_visible(timeout=20000)
    clover.click()
    windows.tab(page, "badge").click()
    expect(badge.locator(".param[data-field='ring'] .param-text")).to_have_value("⭐🌙🍀", timeout=DRAWN_MS)
    windows.tab(page, "set").click()
    expect(items).to_have_text(["ONE1", "BEN2", "THREE3", "FOUR4"], timeout=DRAWN_MS)
    expect(items.nth(1)).to_have_attribute("data-held", "true", timeout=DRAWN_MS)
    for other in (0, 2, 3):
        expect(items.nth(other)).to_have_attribute("data-held", "false")
    # What the server makes at what is staged, read and not driven: plate 2 is BEN with
    # the clover in its ring, and the others the set's.
    said = page.evaluate(
        """() => { const v = window.fractalViewer, staged = v.partStages[v.editorTarget.key].staged;
            return fetch('/parts/badge_set/set?params=' + encodeURIComponent(JSON.stringify(staged)))
                .then((r) => r.json()).then((b) => b.set.items.map((i) => i.label + ':' + i.given.ring)); }"""
    )
    assert said == ["ONE:⭐🌙", "BEN:⭐🌙🍀", "THREE:⭐🌙", "FOUR:⭐🌙"], said
    assert errors == [], errors
