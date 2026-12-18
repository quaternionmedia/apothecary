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
    """☺ beside the emoji asks Characters for it: every emoji of the font listed, as many
    as the server says the font draws; `rocket` typed lists the server's finds, 🚀 first;
    pressed, it is the badge's emoji, staged in its editor and drawn."""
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
    expect(window.locator(".characters-one")).to_have_count(fonts[0]["count"], timeout=20000)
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
