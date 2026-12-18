"""A window of the Part's that does not apply to the piece selected is greyed, saying why.

Motion, Feedback, the Badge and Circuit are each for some pieces only. The server answers
which apply to a piece (``GET /menu/windows``), and every place says the one sentence:
the window's entry in ⊞ Windows, greyed and pressed all the same; its tab; the window
itself, in place of its own content; and its cell under Panels › Part on the canvas ring.
In the universe, where every part stands: a dust port has no motion and is no badge, the
rolling rotor has a motion, and the badge has its window. In the garage: its workbench is
drawn from no part, and as the page opens nothing is selected.

What the page says is held to the server's answer for the same piece, asked here over
HTTP, and not to sentences written in this file.
"""

from __future__ import annotations

import re

import httpx
import pytest
import rings
import windows
from garage import row, select, to_site
from playwright.sync_api import Page, expect

ANSWER_MS = 10000
ENTRY = ".windows-menu-body .window-item[data-window='{}']"


def _universe(page: Page, url: str) -> None:
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    to_site(page, "apothecary")
    expect(row(page, "badge")).to_be_visible(timeout=20000)


def _garage(page: Page, url: str) -> None:
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)


def _answer(url: str, path: str | None, site: str = "apothecary") -> dict:
    """The server's answer for a piece of a site: window -> why, None where it applies."""
    params = {"site": site, **({"path": path} if path else {})}
    said = httpx.get(f"{url}/menu/windows", params=params).json()
    return {window: (None if verdict["ok"] else verdict["why"]) for window, verdict in said.items()}


def _greyed_as(page: Page, answer: dict) -> None:
    """Every one of the four windows is greyed, or not, as ``answer`` says, once the page
    has asked."""
    for window, why in answer.items():
        try:
            page.wait_for_function(
                "([id, why]) => (window.apothecaryPanels.state(id) || {}).off === why",
                arg=[window, why],
                timeout=ANSWER_MS,
            )
        except Exception:
            pytest.fail(
                f"{window} is greyed as {windows.state(page, window)['off']!r}, not {why!r}"
            )


def _entries(page: Page) -> dict:
    """⊞ Windows opened: the entry of each window the answer names, as it stands; then
    closed."""
    page.locator("#windows-menu > summary").click()
    said = {}
    for window in ("motion", "part-feedback", "badge", "part-circuit", "set"):
        entry = page.locator(ENTRY.format(window))
        expect(entry).to_be_visible()
        said[window] = {
            "off": "off" in (entry.get_attribute("class") or "").split(),
            "aria": entry.get_attribute("aria-disabled"),
            "title": entry.get_attribute("title") or "",
            # The control itself: Playwright counts aria-disabled as disabled.
            "disabled": entry.evaluate("el => el.disabled"),
        }
    page.locator("#windows-menu > summary").click()
    expect(page.locator(".windows-menu-body")).to_be_hidden()
    return said


@pytest.mark.e2e
def test_a_window_that_does_not_apply_is_greyed_in_the_menu_opens_and_says_why(
    page: Page, base_url: str
):
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    _universe(page, base_url)
    select(page, "dust_port")
    answer = _answer(base_url, "dust_port")
    # The server's answer is a mixed one, or nothing below is being tested.
    assert answer["motion"] and answer["badge"] and answer["part-feedback"] is None
    _greyed_as(page, answer)

    entries = _entries(page)
    for window, why in answer.items():
        entry = entries[window]
        assert entry["off"] is bool(why), window
        # Greyed to assistive technology and in its look; pressed all the same.
        assert entry["aria"] == ("true" if why else None), window
        assert entry["disabled"] is False, window
        if why:
            assert entry["title"].startswith(f"Disabled: {why}. "), entry["title"]

    # Pressed all the same: Motion opens, and says the sentence in place of its content.
    windows.from_the_windows_menu(page, "motion")
    motion = windows.panel(page, "motion")
    expect(motion).to_be_visible()
    expect(motion.locator(".panel-off")).to_have_text(f"{answer['motion']}.")
    expect(motion.locator(".panel-body-slot")).to_be_hidden()
    expect(windows.tab(page, "motion")).to_have_class(re.compile(r"(^| )off( |$)"))
    assert (windows.tab(page, "motion").get_attribute("title") or "").startswith(
        f"Greyed: {answer['motion']}. "
    )
    assert errors == []


@pytest.mark.e2e
def test_the_greying_follows_the_piece_selected(page: Page, base_url: str):
    """The rolling rotor has a motion and the badge its window: each window comes back as
    its piece is selected, its own content in it, and the other is greyed again."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    _universe(page, base_url)
    select(page, "dust_port")
    _greyed_as(page, _answer(base_url, "dust_port"))
    windows.from_the_windows_menu(page, "motion")
    motion = windows.panel(page, "motion")
    expect(motion.locator(".panel-off")).to_be_visible()

    select(page, "rolling_rotor")
    rotor = _answer(base_url, "rolling_rotor")
    assert rotor["motion"] is None and rotor["badge"]
    _greyed_as(page, rotor)
    windows.show(page, "motion")
    expect(motion.locator(".panel-off")).to_have_count(0)
    expect(motion.locator(".panel-body-slot")).to_be_visible()
    assert "off" not in (windows.tab(page, "motion").get_attribute("class") or "").split()

    select(page, "badge")
    badge = _answer(base_url, "badge")
    assert badge["badge"] is None and badge["motion"]
    _greyed_as(page, badge)
    windows.show(page, "motion")
    expect(motion.locator(".panel-off")).to_have_text(f"{badge['motion']}.")
    assert errors == []


@pytest.mark.e2e
def test_the_canvas_ring_greys_panels_part_with_the_same_sentence(page: Page, base_url: str):
    """The page tells the canvas ring the piece selected, and Panels › Part's cells are
    greyed by the answer the windows are greyed by."""
    _garage(page, base_url)
    select(page, "workbench")
    answer = _answer(base_url, "workbench", "garage")
    assert answer["motion"] and answer["badge"]
    _greyed_as(page, answer)
    rings.open_on_world(page)
    rings.press(page, "Panels", "Part")
    seats, greyed = rings.by_label(page), rings.greyed(page)
    assert set(seats) >= {"Selected", "Motion", "Badge"}
    assert str(seats["Selected"]) not in {str(cell) for cell in greyed}
    for label, window in (("Motion", "motion"), ("Badge", "badge")):
        reason = greyed.get(str(seats[label]))
        assert reason is not None, f"{label} is not greyed on the ring: {greyed}"
        assert answer[window] in reason, (label, reason)


@pytest.mark.e2e
def test_with_nothing_selected_motion_and_the_badge_are_greyed_and_say_so(
    page: Page, base_url: str
):
    _garage(page, base_url)
    assert page.evaluate("() => window.fractalViewer.selectedName") is None
    answer = _answer(base_url, None, "garage")
    assert answer["motion"] and answer["part-feedback"] is None and answer["part-circuit"] is None
    _greyed_as(page, answer)
    entries = _entries(page)
    assert entries["motion"]["off"] and entries["badge"]["off"]
    assert not entries["part-feedback"]["off"] and not entries["part-circuit"]["off"]


@pytest.mark.e2e
def test_a_list_open_while_the_answer_changes_holds_the_new_one(page: Page, base_url: str):
    """⊞ Windows opened on one piece and left open while another is selected: its
    entries are marked again, so none is greyed for a piece no longer selected."""
    _universe(page, base_url)
    select(page, "dust_port")
    _greyed_as(page, _answer(base_url, "dust_port"))
    page.locator("#windows-menu > summary").click()
    entry = page.locator(ENTRY.format("badge"))
    expect(entry).to_have_attribute("aria-disabled", "true")
    page.evaluate("() => window.fractalViewer.selectPath('badge')")
    _greyed_as(page, _answer(base_url, "badge"))
    expect(entry).not_to_have_attribute("aria-disabled", "true")
    assert "off" not in (entry.get_attribute("class") or "").split()
