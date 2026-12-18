"""The Characters window: a font's characters to choose one from, handed to the control
that asked (apothecary/static/widgets/characters.js, GET /characters).

In the universe, the badge selected and the Badge window open on it: ☺ beside the
badge's emoji opens Characters on the emoji font asking for that field, a name typed in
Find lists what the server finds, and the character pressed is the badge's emoji, staged
and drawn. ☺ beside a word opens the word's own font and adds the character pressed to
the word. Parameters' own emoji field wears the same ☺.

Runs against a server of its own. No real port is opened.
"""

from __future__ import annotations

import pytest
import rings
import windows
from garage import row, select, to_site
from playwright.sync_api import Page, expect

DRAWN_MS = 60000
BADGE = "() => window.apothecaryBadge && window.apothecaryBadge.state()"
CHARACTERS = "() => window.apothecaryCharacters && window.apothecaryCharacters.state()"
VARIANT = "() => window.fractalViewer.variantByPart.badge || null"


@pytest.fixture(scope="module")
def url(base_url, start_server):
    return start_server()


def _badge_window(page: Page, url: str):
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    to_site(page, "apothecary")
    expect(row(page, "badge")).to_be_visible(timeout=20000)
    select(page, "badge")
    windows.from_the_windows_menu(page, "badge")
    window = windows.panel(page, "badge")
    expect(window.locator(".badge-head")).to_contain_text("badge", timeout=20000)
    return window


@pytest.mark.e2e
def test_an_emoji_found_by_its_name_and_pressed_is_the_badge_s_emoji(page: Page, url: str):
    """☺ beside the emoji asks Characters for it: the font's emoji a page at a time, the
    first page of as many as the server says the font draws; `rocket` typed lists the
    server's finds, 🚀 first; pressed, it is the badge's emoji, staged in its editor and
    drawn."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    badge = _badge_window(page, url)
    badge.locator(".badge-kind[data-kind='emoji']").click()
    expect(page.locator("#status")).to_contain_text("badge: the emoji 🤖 drawn", timeout=DRAWN_MS)
    before = page.evaluate(VARIANT)
    badge.locator(".badge-fields .param[data-field='emoji'] .param-pick").click()
    window = windows.panel(page, "characters")
    expect(window.locator(".characters-for")).to_have_text("For badge's emoji.", timeout=20000)
    fonts = page.evaluate("() => fetch('/characters').then((r) => r.json())")["fonts"]
    expect(window.locator(".characters-one")).to_have_count(96, timeout=20000)
    expect(window.locator(".characters-paging .pager-said")).to_have_text(
        f"1–96 of {fonts[0]['count']}"
    )
    state = page.evaluate(CHARACTERS)
    assert state["font"] == "Noto Emoji" and state["fonts"] == [font["name"] for font in fonts]
    find = window.locator(".characters-find")
    find.click()
    find.press_sequentially("rocket", delay=40)
    served = page.evaluate(
        "() => fetch('/characters?font=Noto%20Emoji&q=rocket').then((r) => r.json())"
    )
    expect(window.locator(".characters-one")).to_have_count(served["count"], timeout=20000)
    first = window.locator(".characters-one").first
    expect(first).to_have_attribute("data-character", "🚀")
    expect(first).to_have_attribute("title", "rocket")
    first.click()
    page.wait_for_function(f"() => ({BADGE})().staged.emoji === '🚀'", timeout=20000)
    page.wait_for_function(
        f"(before) => ({VARIANT})() && ({VARIANT})() !== before", arg=before, timeout=DRAWN_MS
    )
    staged = page.evaluate(
        "() => window.fractalViewer.partStages[window.fractalViewer.editorTarget.key].staged.emoji"
    )
    assert staged == "🚀"
    # An emoji pasted into Find finds itself.
    find.fill("🤖")
    expect(window.locator(".characters-one")).to_have_count(1, timeout=20000)
    expect(window.locator(".characters-one").first).to_have_attribute("data-character", "🤖")
    assert errors == [], errors


@pytest.mark.e2e
def test_a_letter_pressed_is_added_to_the_word_in_the_word_s_own_font(page: Page, url: str):
    """☺ beside a word opens Characters on the font the word is drawn in, and the
    character pressed is added at the end of the word."""
    badge = _badge_window(page, url)
    badge.locator(".badge-kind[data-kind='word']").click()
    expect(page.locator("#status")).to_contain_text("badge: the word drawn", timeout=DRAWN_MS)
    word = page.evaluate(BADGE)["staged"]
    badge.locator(".badge-fields .param[data-field='text'] .param-pick").click()
    window = windows.panel(page, "characters")
    expect(window.locator(".characters-for")).to_have_text("For badge's text.", timeout=20000)
    page.wait_for_function(f"(font) => ({CHARACTERS})().font === font", arg=word["font"])
    find = window.locator(".characters-find")
    find.click()
    find.press_sequentially("exclamation mark", delay=40)
    mark = window.locator(".characters-one[data-character='!']")
    expect(mark).to_have_attribute("title", "exclamation mark", timeout=20000)
    mark.click()
    page.wait_for_function(
        f"(text) => ({BADGE})().staged.text === text + '!'", arg=word["text"], timeout=20000
    )


@pytest.mark.e2e
def test_parameters_own_emoji_field_asks_characters_too(page: Page, url: str):
    """The emoji field in Parameters wears the same ☺: pressed, Characters asks for the
    part's emoji, and the character pressed is staged as typing it stages it."""
    badge = _badge_window(page, url)
    badge.locator(".badge-kind[data-kind='emoji']").click()
    expect(page.locator("#status")).to_contain_text("badge: the emoji", timeout=DRAWN_MS)
    page.evaluate("() => window.fractalViewer.panels.open('part-parameters')")
    pick = page.locator("#part-params .param[data-field='emoji'] .param-pick")
    expect(pick).to_be_visible(timeout=20000)
    pick.click()
    window = windows.panel(page, "characters")
    expect(window.locator(".characters-for")).to_contain_text("emoji", timeout=20000)
    find = window.locator(".characters-find")
    find.click()
    find.press_sequentially("octopus", delay=40)
    octopus = window.locator(".characters-one[data-character='🐙']")
    expect(octopus).to_be_visible(timeout=20000)
    octopus.click()
    page.wait_for_function(
        "() => window.fractalViewer.partStages[window.fractalViewer.editorTarget.key].staged.emoji === '🐙'",
        timeout=20000,
    )
    expect(page.locator("#part-params .param[data-field='emoji'] .param-text")).to_have_value("🐙")


@pytest.mark.e2e
def test_the_palette_is_paged_by_category_and_keeps_the_recent_and_the_favourites(
    page: Page, url: str
):
    """The emoji font a category at a time and a page at a time; an emoji pressed is
    first among Recent; ★ Mark on, a press makes a favourite and hands it to nobody; both
    are kept by the server, so a reload lists them again."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    badge = _badge_window(page, url)
    badge.locator(".badge-kind[data-kind='emoji']").click()
    expect(page.locator("#status")).to_contain_text("badge: the emoji", timeout=DRAWN_MS)
    badge.locator(".badge-fields .param[data-field='emoji'] .param-pick").click()
    window = windows.panel(page, "characters")
    kinds = window.locator(".characters-kind")
    expect(kinds.first).to_have_text("All", timeout=20000)
    served = page.evaluate(
        "() => fetch('/characters?font=Noto%20Emoji&category=food&limit=1').then((r) => r.json())"
    )
    window.locator(".characters-kind[data-kind='food']").click()
    expect(window.locator(".characters-kind[data-kind='food']")).to_have_attribute("aria-pressed", "true")
    expect(window.locator(".characters-paging .pager-said")).to_have_text(f"1–96 of {served['count']}")
    window.locator(".characters-paging .pager-step").nth(1).click()
    expect(window.locator(".characters-paging .pager-said")).to_have_text(
        f"97–{served['count']} of {served['count']}"
    )
    assert page.evaluate(CHARACTERS)["page"] == 1
    window.locator(".characters-find").fill("pizza")
    pizza = window.locator(".characters-one[data-character='🍕']")
    expect(pizza).to_be_visible(timeout=20000)
    pizza.click()
    page.wait_for_function(f"() => ({BADGE})().staged.emoji === '🍕'", timeout=20000)
    page.wait_for_function(f"() => ({CHARACTERS})().recent[0] === '🍕'", timeout=20000)
    window.locator(".characters-mark").click()
    expect(window.locator(".characters-mark")).to_have_attribute("aria-pressed", "true")
    # Find looks within the category chosen: All, for an animal.
    window.locator(".characters-kind[data-kind='']").click()
    window.locator(".characters-find").fill("octopus")
    octopus = window.locator(".characters-one[data-character='🐙']")
    expect(octopus).to_be_visible(timeout=20000)
    octopus.click()
    expect(octopus).to_have_attribute("data-favourite", "true", timeout=20000)
    assert page.evaluate(f"() => ({BADGE})().staged.emoji") == "🍕"  # handed to nobody
    kept = page.evaluate("() => fetch('/characters/kept').then((r) => r.json())")
    assert kept["favourites"][-1] == "🐙" and kept["recent"][0] == "🍕"
    page.reload()
    _badge_window(page, url)
    windows.from_the_windows_menu(page, "characters")
    window = windows.panel(page, "characters")
    window.locator(".characters-kind[data-kind='favourites']").click()
    expect(window.locator(".characters-one[data-character='🐙']")).to_be_visible(timeout=20000)
    assert errors == [], errors


@pytest.mark.e2e
def test_the_palette_s_page_and_mark_are_cells_of_panels_part_characters(page: Page, url: str):
    """Panels › Part › Characters on the canvas ring: Open, then the palette's page before
    and after and ★ Mark, each doing what its button does."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    _badge_window(page, url)
    rings.open_on_world(page)
    rings.press(page, "Panels", "Part", "Characters")
    assert rings.labels(page) == ["Open", "‹ Page", "Page ›", "★ Mark"]
    rings.press(page, "Page ›")
    window = windows.panel(page, "characters")
    page.wait_for_function(f"() => ({CHARACTERS})()?.page === 1", timeout=20000)
    expect(window.locator(".characters-paging .pager-said")).to_contain_text("97–192 of")
    rings.open_on_world(page)
    rings.press(page, "Panels", "Part", "Characters", "★ Mark")
    page.wait_for_function(f"() => ({CHARACTERS})().marking === true", timeout=20000)
    expect(window.locator(".characters-mark")).to_have_attribute("aria-pressed", "true")
    rings.open_on_world(page)
    rings.press(page, "Panels", "Part", "Characters", "‹ Page")
    page.wait_for_function(f"() => ({CHARACTERS})().page === 0", timeout=20000)
    assert errors == [], errors
