"""Part › Circuit: a board drawn from its circuit, a cable as its schematic, and what the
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
    _file(state, "grounds-joined", "open", 1)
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
    expect(window.locator("#circuit-board-said")).to_have_text("2 readings filed")
    # The map: every thing the record places, by the side of the board it is on.
    names = window.locator("#circuit-map .thing").evaluate_all(
        "(all) => all.map((g) => g.dataset.thing)"
    )
    assert {"A-CLM", "A-Motor", "USB", "ESP32", "USB chip", "DC24V+", "USB shell"} <= set(names)
    mark = "#circuit-map [data-thing='{}']".format
    assert "side-motor" in window.locator(mark("A-CLM")).get_attribute("class")
    assert "side-logic" in window.locator(mark("USB")).get_attribute("class")
    # Each mark wears its number, and the list under the map names it by the same.
    expect(window.locator(mark("A-CLM") + " text")).to_have_text("1")
    expect(window.locator(".circuit-name[data-thing='A-CLM']")).to_have_text("1 A-CLM")
    expect(window.locator("#circuit-names .circuit-name")).to_have_count(len(names))
    expect(window.locator("#circuit-nets .circuit-net")).to_have_count(9)
    # What a person turns the board by, and how far its places are to be trusted.
    expect(window.locator("#circuit-map .edge").first).to_have_text("USB end")
    assert window.locator("#circuit-map .landmark").count() >= 8
    assert "approx" in window.locator("#circuit-map .outline").get_attribute("class")
    expect(window.locator("#circuit-placed")).to_contain_text(
        "Places are inferred: scaled from the maker's photograph"
    )
    # What the two readings say: two modes ruled out, each by its reading.
    expect(window.locator("#circuit-said p").first).to_have_text("5 of 7 remain.")
    ruled = window.locator("#circuit-ruled li.ruled")
    expect(ruled).to_have_count(2)
    expect(ruled.nth(0)).to_contain_text("ruled out: supply-short read clear")
    expect(ruled.nth(1)).to_contain_text("ruled out: grounds-joined read open")
    # Under a heading each: what is still possible first, then what is ruled out.
    expect(window.locator("#circuit-modes-head")).to_have_text("Still possible (5)")
    expect(window.locator("#circuit-modes li.remains")).to_have_count(5)
    expect(window.locator("#circuit-ruled-head")).to_have_text("Ruled out (2)")
    expect(window.locator("#circuit-readings-head")).to_have_text("Readings filed (2)")
    expect(window.locator("#circuit-readings li")).to_have_text(
        ["supply-short: 480 Ω, clear", "grounds-joined: open"]
    )
    # The check to take next, with the command that files it at the bench.
    # The power it is taken in is a line of its own, before the check.
    expect(window.locator("#circuit-said p.power b")).to_have_text("POWER OFF")
    expect(window.locator("#circuit-said p.power")).to_contain_text("the supply unplugged")
    expect(window.locator("#circuit-said p.circuit-check")).to_contain_text(
        "Next: Ohms from the header"
    )
    # What an outcome would rule out is said by the failures' titles.
    expect(window.locator("#circuit-next li").nth(1)).to_contain_text(
        "Rules out: A part on the logic side failed shorted"
    )
    expect(window.locator("#circuit-next code")).to_contain_text("apothecary circuit read bench ")
    # Two checks wait on another's answer, each on a line of its own: the cable's on the
    # 5 V rail, and whether the controller says what it is on the cable.
    held = window.locator("#circuit-next .held")
    expect(held.filter(has_text="usb waits")).to_have_text(
        "Later: usb waits for rail-5v to read good"
    )
    expect(held.filter(has_text="answers waits")).to_have_text(
        "Later: answers waits for usb to read listed"
    )
    # The next check's two places are lettered on the map, each letter outside the board
    # with a line to its mark, and are a button each over the drawing.
    expect(window.locator("#circuit-map .probe text")).to_have_text(["A", "B"])
    expect(window.locator("#circuit-map .probe line")).to_have_count(2)
    outside = window.locator("#circuit-map .probe circle").evaluate_all(
        "(all) => all.map((c) => +c.getAttribute('cx'))"
    )
    assert all(x < 0 for x in outside), outside
    assert "probed" in window.locator(mark("header 5V")).get_attribute("class")
    expect(window.locator(".circuit-probe")).to_have_text(["A 14 header 5V", "B 13 USB shell"])
    expect(window.locator(".circuit-name[data-thing='USB shell'] .at")).to_have_text("B")
    # A halo is where the most of the failures that remain reach, and nowhere else.
    expect(window.locator(mark("3V3 regulator") + " .halo")).to_have_count(1)
    expect(window.locator("#circuit-map .halo")).to_have_count(1)
    # A failure that remains says its fix in the open.
    expect(window.locator("#circuit-modes li.remains .fix").first).to_contain_text("Fix: ")


@pytest.mark.e2e
def test_a_thing_chosen_on_the_map_says_what_it_is_and_what_was_read_there(page: Page, url: str):
    _open(page, url)
    window = _circuit(page)
    chosen = window.locator("#circuit-chosen")
    expect(chosen).to_be_hidden()
    window.locator("#circuit-map [data-thing='A-CLM']").click()
    expect(chosen).to_be_visible()
    expect(chosen.locator("ol.pins li")).to_have_count(5)
    expect(chosen.locator("ol.pins li").nth(3)).to_have_text("GND on GND (0 V) silkscreen")
    assert "EN at the end beside A-Motor" in (
        chosen.locator("ol.pins li .src").nth(3).get_attribute("title")
    )
    expect(chosen).to_contain_text("Pin 1 is at the end beside A-Motor.")
    # The checks taken at it, and what each read.
    expect(chosen.locator("ul.checks")).to_contain_text("pin-order, power off: not read")
    assert "chosen" in window.locator("#circuit-map [data-thing='A-CLM']").get_attribute("class")
    # By the keyboard: its button in the list under the map, which says it is pressed.
    name = window.locator(".circuit-name[data-thing='USB chip']")
    name.focus()
    page.keyboard.press("Enter")
    expect(name).to_have_attribute("aria-pressed", "true")
    expect(chosen).to_contain_text("the USB serial chip, a CH340")
    expect(chosen).to_contain_text("Known by measured: ")
    expect(chosen.locator("ul.reach li.remains")).to_contain_text(
        ["A part on the logic side failed shorted: remains"]
    )
    # Pressed again, it is let go.
    page.keyboard.press("Enter")
    expect(chosen).to_be_hidden()
    expect(name).to_have_attribute("aria-pressed", "false")


@pytest.mark.e2e
def test_read_again_reads_a_reading_filed_at_the_bench_since(page: Page, url: str, state):
    _open(page, url)
    window = _circuit(page)
    expect(window.locator("#circuit-readings li")).to_have_count(2)
    _file(state, "pin-order", "joined", 2)
    window.locator("#circuit-again").click()
    said(page, "Read again: bench's readings read again: 5 of 7 remain.")
    expect(window.locator("#circuit-readings li")).to_have_count(3)
    window.locator("#circuit-map [data-thing='A-CLM']").click()
    expect(window.locator("#circuit-chosen ol.pins li").nth(3)).to_contain_text(
        "confirmed by a reading"
    )
    # The ring's Read again is the same act.
    rings.on_row(page, ROUTER, "Part", "View", "Circuit", "Read again")
    said(page, "Read again: bench's readings read again: 5 of 7 remain.")


@pytest.mark.e2e
def test_a_part_with_no_circuit_has_its_circuit_cell_greyed_saying_so(page: Page, url: str):
    """The cell is in its seat on every part of the parts folder, and greyed where no
    circuit is kept beside the part, with the sentence the window says."""
    open_garage(page, url)
    rings.on_row(page, "printer_1", "Part", "View")
    seats, greyed = rings.by_label(page), rings.greyed(page)
    assert "Circuit" in seats
    assert "ender3 has no circuit kept" in greyed[str(seats["Circuit"])]


@pytest.mark.e2e
def test_schematic_shows_the_circuit_as_one_sheet_and_a_net_s_name_lights_its_pins(
    page: Page, url: str
):
    _open(page, url)
    window = _circuit(page)
    sheet = window.locator("#circuit-sheet")
    expect(sheet).to_be_hidden()
    window.locator("#circuit-view-schematic").click()
    said(page, f"Schematic: {PART}'s circuit as one schematic sheet, 15 boxes")
    expect(sheet).to_be_visible()
    expect(window.locator("#circuit-map")).to_be_hidden()
    expect(window.locator("#circuit-view-schematic")).to_have_attribute("aria-pressed", "true")
    # A box for each thing, its reference and the map's number over it, its pins named.
    expect(sheet.locator(".box")).to_have_count(15)
    clm = sheet.locator(".box[data-thing='A-CLM']")
    expect(clm.locator(".ref")).to_have_text("J1 · map 1")
    expect(clm.locator(".pin-name")).to_have_text(["EN", "DIR", "STP", "GND", "DC"])
    # The motor's four pins are on no net: a cross each.
    assert sheet.locator(".unjoined").count() == 6
    # The next check's places wear their letters here as on the map, and the halo too.
    expect(sheet.locator(".box[data-thing='header 5V'] .probe text")).to_have_text("A")
    expect(sheet.locator(".box[data-thing='3V3 regulator'] .halo")).to_have_count(1)
    # A net's name pressed lights every pin on it and says them; again lets it go.
    sheet.locator(".net[data-net='24V']").first.click()
    expect(sheet.locator(".net.lit")).to_have_count(4)
    expect(sheet.locator(".pin.lit")).to_have_count(4)
    # Its four names are joined, one to the next, so the eye finds them.
    expect(sheet.locator(".net-line")).to_have_count(3)
    said_net = window.locator("#circuit-net-said")
    expect(said_net).to_contain_text("24V, 24 V, motor side: A-CLM DC; ")
    sheet.locator(".net[data-net='24V']").first.click()
    expect(sheet.locator(".net.lit")).to_have_count(0)
    expect(sheet.locator(".net-line")).to_have_count(0)
    expect(said_net).to_be_hidden()
    # By the keyboard: a net's button under the drawing, which says it is pressed.
    ground = window.locator(".circuit-net[data-net='GND']")
    ground.focus()
    page.keyboard.press("Enter")
    expect(ground).to_have_attribute("aria-pressed", "true")
    expect(sheet.locator(".pin.lit")).to_have_count(3)
    # The key is the schematic's own: a cross is said, a landmark is not.
    expect(window.locator("#circuit-key")).to_contain_text("a pin on no net")
    expect(window.locator("#circuit-key")).not_to_contain_text("landmark")
    # In a window too narrow for three columns side by side they stand one under
    # another, so the logic side's boxes are in the window's width.
    row = window.locator("#circuit-sheet-row")
    assert row.evaluate("(el) => el.scrollWidth <= el.clientWidth + 1")
    box = sheet.locator(".box[data-thing='header 5V']").bounding_box()
    frame = row.bounding_box()
    assert frame["x"] <= box["x"] and box["x"] + box["width"] <= frame["x"] + frame["width"]
    # A box is chosen as its mark is.
    clm.click()
    expect(window.locator("#circuit-chosen")).to_contain_text("Pin 1 is at the end beside A-Motor.")
    assert "chosen" in clm.get_attribute("class")
    # The file KiCad opens is the sheet drawn.
    link = window.locator("#circuit-kicad")
    assert link.get_attribute("href").endswith(f"/circuits/{PART}/schematic.kicad_sch")
    # The ring's Map is the other drawing again, the net still lit: on its marks there.
    rings.on_row(page, ROUTER, "Part", "View", "Circuit", "Map")
    said(page, f"Map: {PART}'s board from above")
    expect(sheet).to_be_hidden()
    expect(window.locator("#circuit-map")).to_be_visible()
    assert "on-net" in window.locator("#circuit-map [data-thing='DC24V-']").get_attribute("class")
    assert "on-net" not in window.locator("#circuit-map [data-thing='USB']").get_attribute("class")
    # The marks on it are joined by one line, and the key says it is no trace.
    expect(window.locator("#circuit-map .net-line")).to_have_count(1)
    expect(window.locator("#circuit-key")).to_contain_text("the marks on GND joined")
    # Escape lets go of the net, with the keys in the window.
    ground.focus()
    page.keyboard.press("Escape")
    expect(ground).to_have_attribute("aria-pressed", "false")
    expect(window.locator("#circuit-map .net-line")).to_have_count(0)
    # A place of the next check pressed over the drawing chooses it.
    window.locator(".circuit-probe").first.click()
    assert "chosen" in window.locator("#circuit-map [data-thing='header 5V']").get_attribute(
        "class"
    )
    expect(window.locator("#circuit-chosen")).to_be_in_viewport()


@pytest.mark.e2e
def test_a_common_board_s_ring_shows_its_circuit_and_names_the_pins_to_probe(page: Page, url: str):
    open_garage(page, url)
    rings.on_row(page, "raspberry_pi_4", "Part", "View", "Circuit", "Circuit")
    said(page, "raspberry_pi_4's board in Part › Circuit")
    window = _circuit(page)
    expect(window.locator("#circuit-title")).to_have_text(
        "Circuit: raspberry_pi_4, Raspberry Pi 4 Model B"
    )
    # Nothing is read on it: every failure remains, and the first check is with no power.
    expect(window.locator("#circuit-board-said")).to_have_text(
        "nothing is read on a board of this part yet"
    )
    expect(window.locator("#circuit-said p").first).to_have_text("6 of 6 remain.")
    expect(window.locator("#circuit-said p.power b")).to_have_text("POWER OFF")
    # Both places are pins of the one header: each button names its pin, and the header's
    # mark wears both letters.
    expect(window.locator(".circuit-probe")).to_have_text(["A 1 J8, pin 2 5V", "B 1 J8, pin 6 GND"])
    expect(window.locator("#circuit-map .probe text")).to_have_text("A B")
    # The command that files the first reading names the part, since no board is filed,
    # and a board of its own: bench holds the router's readings here.
    expect(window.locator("#circuit-next code")).to_have_text(
        "apothecary circuit read raspberry_pi_4-bench supply-short VALUE --part raspberry_pi_4"
    )
    # Its forty pins are the header's, in a mark no longer than the board.
    window.locator("#circuit-map [data-thing='J8']").click()
    expect(window.locator("#circuit-chosen ol.pins li")).to_have_count(40)
    mark = window.locator("#circuit-map [data-thing='J8'] .mark").bounding_box()
    board = window.locator("#circuit-map .outline").bounding_box()
    assert mark["width"] < board["width"]
    # On the schematic each letter stands at its own pin of the header, the pin ringed.
    window.locator("#circuit-view-schematic").click()
    header = window.locator("#circuit-sheet .box[data-thing='J8']")
    expect(header.locator(".probe text")).to_have_text(["A", "B"])
    expect(header.locator(".pin.probed-pin")).to_have_count(2)
    heights = header.locator(".probe circle").evaluate_all(
        "(all) => all.map((c) => Number(c.getAttribute('cy')))"
    )
    assert heights[0] < heights[1], heights
    assert _letters_stand_clear(window) == 2


def _letters_stand_clear(window) -> int:
    """How many letters the schematic wears, each whole inside the drawing and no two
    one over another: as they are on the screen, a stacked column being moved."""
    circles, box = window.locator("#circuit-sheet").evaluate(
        """(svg) => {
            const rect = (e) => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };
            return [[...svg.querySelectorAll('.probe circle')].map(rect), rect(svg)];
        }"""
    )
    for left, top, right, bottom in circles:
        assert box[0] <= left + 0.5 and right - 0.5 <= box[2], (left, right, box)
        assert box[1] <= top + 0.5 and bottom - 0.5 <= box[3], (top, bottom, box)
    for i, a in enumerate(circles):
        for b in circles[i + 1 :]:
            apart = (
                a[2] <= b[0] + 0.5 or b[2] <= a[0] + 0.5 or a[3] <= b[1] + 0.5 or b[3] <= a[1] + 0.5
            )
            assert apart, circles
    return len(circles)


@pytest.mark.e2e
def test_the_circuit_drop_down_shows_a_cable_as_its_schematic(page: Page, url: str):
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    open_garage(page, url)
    rings.on_row(page, "raspberry_pi_4", "Part", "View", "Circuit", "Circuit")
    said(page, "raspberry_pi_4's board in Part › Circuit")
    window = _circuit(page)
    # Every circuit kept is in the drop-down, the one shown chosen.
    chooser = window.locator("#circuit-part")
    expect(chooser).to_have_value("raspberry_pi_4")
    assert chooser.locator("option").count() == len(record.parts())
    chooser.select_option("usb_a_to_b")
    said(page, "Circuit: usb_a_to_b's circuit, USB-A to USB-B cable")
    expect(window.locator("#circuit-title")).to_have_text(
        "Circuit: usb_a_to_b, USB-A to USB-B cable"
    )
    # A cable has no place kept for anything: it is its schematic, and Map is not offered.
    expect(window.locator("#circuit-sheet")).to_be_visible()
    expect(window.locator("#circuit-map")).to_be_hidden()
    expect(window.locator("#circuit-view-map")).to_be_disabled()
    expect(window.locator("#circuit-placed")).to_be_hidden()
    # A pip for each failure its record names, every one remaining.
    cable = record.of("usb_a_to_b")
    expect(window.locator("#circuit-tally .pip")).to_have_count(len(cable.modes))
    expect(window.locator("#circuit-tally .pip.remains")).to_have_count(len(cable.modes))
    # The first check's two places are two pins of one plug, a letter at each.
    expect(window.locator(".circuit-probe")).to_have_text(
        ["A A plug, pin 1 VBUS", "B A plug, pin 4 GND"]
    )
    plug = window.locator("#circuit-sheet .box[data-thing='A plug']")
    expect(plug.locator(".probe text")).to_have_text(["A", "B"])
    # A place under the pointer rings its box, with nothing chosen.
    window.locator(".circuit-probe").first.hover()
    assert "pointed" in plug.get_attribute("class")
    assert "chosen" not in plug.get_attribute("class")
    # The arrow keys go along the nets, and Escape lets go of one lit.
    first = window.locator(".circuit-net").first
    first.focus()
    page.keyboard.press("ArrowRight")
    second = window.locator(".circuit-net").nth(1)
    expect(second).to_be_focused()
    page.keyboard.press("Enter")
    expect(second).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("Escape")
    expect(window.locator(".circuit-net[aria-pressed='true']")).to_have_count(0)
    # The command that files the first reading, copied.
    command = "apothecary circuit read usb_a_to_b-bench power-short VALUE --part usb_a_to_b"
    expect(window.locator("#circuit-next code")).to_have_text(command)
    window.locator("#circuit-copy").click()
    expect(window.locator("#circuit-copy-said")).to_have_text(
        "Copied. Type the reading over VALUE."
    )
    assert page.evaluate("navigator.clipboard.readText()") == command
    # The ring's Map says why it is not shown.
    window_verb = page.evaluate("window.apothecaryCircuit.verb('circuit:map')")
    assert "it is drawn as its schematic" in window_verb["refused"]
    # Two places at pins next to each other have their letters side by side.
    chooser.select_option("usb_a_to_c")
    expect(window.locator("#circuit-title")).to_contain_text("usb_a_to_c")
    plug = window.locator("#circuit-sheet .box[data-thing='C plug']")
    expect(plug.locator(".probe text")).to_have_text(["A", "B"])
    heights = plug.locator(".probe circle").evaluate_all(
        "(all) => all.map((c) => Number(c.getAttribute('cy')))"
    )
    assert abs(heights[0] - heights[1]) < 5, heights
    assert _letters_stand_clear(window) == 2
