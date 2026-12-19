"""The Stream Deck +, through the page: its piece on the bench opens the Deck window, a
program draws its keys and its strip through the routes, and the window shows them as
they were sent; a simulated deck is pressed, turned and tapped from the window, and what
it heard is listed, as the server keeps it.

This module is a walkthrough page too: `walkthrough/26-the-stream-deck.md` is what its
first test writes, its pictures taken as it goes. The browser suite alone writes it.

Runs against a server of its own with one simulated deck (APOTHECARY_SIMULATED_DECK),
under the simulated serial engine: no HID device is listed or opened, and nothing
reaches the network. A real deck is section J of the bench checklist
(governance/qm/project/bench-checklist.md).
"""

from __future__ import annotations

import json
import re

import httpx
import pytest
import windows
from garage import open_garage, select
from playwright.sync_api import Page, expect
from windows import DECK

DECK_ID = "SIMDECK"
LABELS = [
    ("X-", "blue"), ("Y+", "blue"), ("Y-", "blue"), ("X+", "blue"),
    ("Z-", "green"), ("Z+", "green"), ("1 mm", "amber"), ("STOP", "red"),
]  # fmt: skip


@pytest.fixture(scope="module")
def url(start_server):
    return start_server({"APOTHECARY_SIMULATED_DECK": DECK_ID})


def _heard(url: str) -> list:
    return httpx.get(f"{url}/firmware/decks/{DECK_ID}/events").json()["events"]


@pytest.mark.e2e  # the browser suite's alone: not walkthrough, so `test run` stays quick
def test_the_deck_is_drawn_from_here_and_what_it_hears_is_listed(page: Page, url: str, walkthrough):
    """The stream_deck piece's Open Deck opens the Deck window on the one deck found,
    its keys and strip empty; a program draws all eight keys and the strip and the window
    shows each as it was sent; a key pressed, a knob turned and pressed, and the strip
    tapped from the window are the events a real deck reports, listed there and kept by
    the server. Walkthrough 26 is what it writes."""
    story = walkthrough(
        ordinal="26",
        slug="the-stream-deck",
        title="The Stream Deck +",
        browser_suite_only=True,
        intro=(
            "An Elgato Stream Deck + stands at the garage's bench and is found on USB. "
            "Its keys and its touch strip are drawn from here, and its keys, knobs and "
            "touches are heard. The deck in this page is simulated, so every step can be "
            "shown. The device's own reports are the same events."
        ),
        runtime=(
            "It drives a real browser against a real server of its own, with one simulated "
            "deck under the simulated serial engine. No HID device is listed or opened and "
            "nothing reaches the network."
        ),
        does_not_show=[
            "**A real deck.** What only a deck shows is section J of the bench checklist "
            "(governance/qm/project/bench-checklist.md): its screen, its knobs' feel, the udev rule.",
            "**The knobs jogging a machine.** That is the controller (docs/stream-deck.md).",
        ],
        page=page,
    )
    open_garage(page, url)
    # 1. The piece on the bench, and its door to the Deck.
    select(page, "stream_deck")
    door = page.locator("#selected-body .deck-open")
    expect(door).to_be_visible(timeout=5000)
    door.click()
    deck = page.locator(DECK)
    expect(deck).to_be_visible(timeout=5000)
    expect(deck.locator(".deck-name")).to_contain_text(
        f"Stream Deck + · {DECK_ID} · 0x0fd9:0x0084 · simulated", timeout=10000
    )
    expect(deck.locator(".deck-key img:visible")).to_have_count(0)
    expect(deck.locator(".deck-events")).to_contain_text("nothing heard yet")
    story.shows(
        "The stream_deck piece's Open Deck opens the Deck window",
        "The Stream Deck + stands on the bench's right end. Press Open Deck on its "
        "piece. The Deck window opens on the one deck found, a simulated one, named with "
        "Elgato's vendor id and the model's product id. Nothing is drawn on it yet.",
    )

    # 2. A program draws it, through the routes.
    for index, (text, colour) in enumerate(LABELS):
        sent = httpx.put(
            f"{url}/firmware/decks/{DECK_ID}/keys/{index}", json={"text": text, "colour": colour}
        )
        assert sent.status_code == 200, sent.text
    strip = httpx.put(
        f"{url}/firmware/decks/{DECK_ID}/strip",
        json={"text": "cnc_router", "small": "disarmed", "colour": "grey"},
    )
    assert strip.status_code == 200, strip.text
    expect(deck.locator(".deck-key img:visible")).to_have_count(8, timeout=10000)
    expect(deck.locator(".deck-strip-tap img:visible")).to_have_count(1, timeout=10000)
    sizes = deck.locator(".deck-key img").evaluate_all(
        "(is) => is.map((i) => [i.naturalWidth, i.naturalHeight])"
    )
    assert sizes == [[120, 120]] * 8, sizes
    assert deck.locator(".deck-strip-tap img").evaluate(
        "(i) => [i.naturalWidth, i.naturalHeight]"
    ) == [
        800,
        100,
    ]
    # The strip's two lines, as text under its picture, to be read at any width.
    expect(deck.locator(".deck-strip-said .deck-strip-text")).to_have_text("cnc_router")
    expect(deck.locator(".deck-strip-said .deck-strip-small")).to_have_text("disarmed")
    story.shows(
        "A program draws its eight keys and its strip",
        "A PUT to the deck's routes sets each key and the strip: a label on a colour, "
        "drawn here and sent as the JPEG the device takes. A deck cannot be asked what "
        "it shows, so the window shows what was sent. The strip's two lines are written "
        "under its picture, where they can be read and selected.",
    )

    # 3. The deck is pressed, turned and tapped, as a real one reports.
    deck.locator(".deck-key[data-key='3']").click()
    deck.locator(".deck-knob[data-knob='1'] .deck-turn[data-dir='1']").click()
    deck.locator(".deck-knob[data-knob='1'] .deck-turn[data-dir='1']").click()
    deck.locator(".deck-knob[data-knob='0'] .deck-turn[data-dir='-1']").click()
    deck.locator(".deck-knob[data-knob='2'] .deck-press").click()
    deck.locator(".deck-strip-tap").click()  # its middle
    expect(deck.locator(".deck-touch")).to_be_visible(timeout=5000)  # where it was tapped
    events = deck.locator(".deck-events li")
    expect(events).to_have_count(8, timeout=10000)  # 2 + 2 + 1 + 2 + 1
    heard = _heard(url)
    assert [(e["kind"], e["index"], e["value"]) for e in heard[:2]] == [
        ("key", 3, True),
        ("key", 3, False),
    ]
    assert [(e["kind"], e["index"], e["value"]) for e in heard[2:5]] == [
        ("knob-turn", 1, 1),
        ("knob-turn", 1, 1),
        ("knob-turn", 0, -1),
    ]
    assert heard[-1]["kind"] == "touch" and heard[-1]["value"]["kind"] == "short"
    assert abs(heard[-1]["value"]["x"] - 400) <= 3 and abs(heard[-1]["value"]["y"] - 50) <= 3
    expect(events.first).to_contain_text("strip short at")
    expect(events.nth(1)).to_contain_text("knob 2 released")
    expect(deck.locator(".deck-events")).to_contain_text("key 3 pressed")
    expect(deck.locator(".deck-events")).to_contain_text("knob 1 turned +1")
    expect(deck.locator(".deck-events")).to_contain_text("knob 0 turned −1")
    expect(deck.locator(".deck-heard")).to_have_count(0, timeout=5000)  # each lit a moment
    story.shows(
        "A key pressed, knobs turned and pressed, the strip tapped",
        "Key 3 is pressed, knob 1 turned two steps clockwise, knob 0 one step the other "
        "way, knob 2 pressed and the strip tapped. Each is the event a real deck "
        "reports. The window lists them newest first and the server keeps them, where a "
        "program reads them with `GET /firmware/decks/{id}/events`. The strip's tap "
        "carries its position in the strip's own pixels, 800 across.",
    )

    # 4. A key held is marked where it is, for as long as it is down.
    events_url = f"{url}/firmware/decks/{DECK_ID}/events"
    held = httpx.post(events_url, json={"kind": "key", "index": 5, "value": True})
    assert held.status_code == 201, held.text
    key = deck.locator(".deck-key[data-key='5']")
    expect(key).to_have_class(re.compile(r"\bdeck-down\b"), timeout=5000)
    expect(events.first).to_contain_text("key 5 pressed")
    expect(deck.locator(".deck-heard")).to_have_count(0, timeout=5000)
    expect(deck.locator(".deck-down")).to_have_count(1)
    story.shows(
        "A key held down is marked in the window",
        "Key 5 is down and not yet let go. Its picture is outlined for as long as it is "
        "held, as a pressed knob's is. A press, a turn's direction and a touch's place "
        "on the strip are each lit for a moment as they are heard. The window answers a "
        "hand on the deck as well as listing it.",
    )
    let_go = httpx.post(events_url, json={"kind": "key", "index": 5, "value": False})
    assert let_go.status_code == 201, let_go.text
    expect(deck.locator(".deck-down")).to_have_count(0, timeout=5000)
    assert windows.state(page, "deck")["open"]


@pytest.mark.e2e
def test_a_deck_that_will_not_open_says_why_in_its_window(page: Page, url: str):
    """A deck listed whose state is refused, as a real one's is while this account may not
    write its USB device, says why in the window's note in place of what the deck is, and
    every control its routes would refuse -- ▶ Knobs, a key, a knob, the strip -- is greyed
    with the deck's answer's reason; the note is the deck's again, and the controls live,
    on the first beat the deck answers."""
    said = (
        "the Stream Deck + is found but would not open (Could not open HID device.): this "
        "account may not write its USB device; docs/stream-deck.md gives the udev rule"
    )
    refused = {"ok": False, "why": said, "kind": "offline"}
    knobs = {
        "running": False,
        "can": {
            **{v: refused for v in ("knobs.start", "knobs.stop", "inject")},
            **{
                v: {"ok": False, "why": "the knobs are not started", "kind": "idle"}
                for v in ("knobs.machine", "knobs.step", "knobs.screen")
            },
        },
    }
    state = re.compile(rf".*/firmware/decks/{DECK_ID}$")
    answer = re.compile(rf".*/firmware/decks/{DECK_ID}/control$")
    page.route(
        state,
        lambda route: route.fulfill(
            status=503, content_type="application/json", body=json.dumps({"detail": said})
        ),
    )
    page.route(
        answer,
        lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps(knobs)
        ),
    )
    open_garage(page, url)
    select(page, "stream_deck")
    page.locator("#selected-body .deck-open").click()
    deck = page.locator(DECK)
    expect(deck.locator(".deck-note")).to_have_text(said, timeout=10000)
    expect(deck.locator(".deck-events")).to_contain_text("nothing heard yet")
    run = deck.locator(".deck-run")
    expect(run).to_be_disabled(timeout=10000)
    expect(run).to_have_attribute("title", re.compile(rf"^Disabled: {re.escape(said)}\. Start"))
    for control in (".deck-key[data-key='0']", ".deck-turn >> nth=0", ".deck-strip-tap"):
        expect(deck.locator(control)).to_be_disabled()
        expect(deck.locator(control)).to_have_attribute("title", re.compile(r"^Disabled: "))
    page.unroute(state)
    page.unroute(answer)
    expect(deck.locator(".deck-note")).to_contain_text("a simulated deck", timeout=10000)
    expect(run).to_be_enabled(timeout=10000)
    expect(deck.locator(".deck-key[data-key='0']")).to_be_enabled()


@pytest.mark.e2e
def test_the_decks_knobs_wear_the_rings_addresses_and_its_words(page: Page, url: str):
    """The Deck window's knobs controls are the cells of Panels › Tools › Deck: the ring
    writes each one's address after its tip, as it does on a Machine's buttons, where the
    window once spelled the path out; and the deck's screens are called as the deck's own
    tabs along its strip call them."""
    open_garage(page, url)
    select(page, "stream_deck")
    page.locator("#selected-body .deck-open").click()
    deck = page.locator(DECK)
    run = deck.locator(".deck-run")
    expect(run).to_be_enabled(timeout=10000)
    expect(run).to_have_attribute("title", re.compile(r" · ⌗\d+$"), timeout=10000)
    assert "Panels" not in (run.get_attribute("title") or "")
    run.click()
    step = deck.locator(".deck-step").first
    expect(step).to_have_attribute("title", re.compile(r"cycles it · ⌗\d+$"), timeout=10000)
    assert "Panels" not in (step.get_attribute("title") or "")
    expect(deck.locator(".deck-screen-to")).to_have_text(
        ["Bench", "Jog", "Home", "Print", "Temps", "Bed"], timeout=10000
    )
    expect(deck.locator(".deck-screen")).to_contain_text("Jog (2/6)")


@pytest.mark.e2e
def test_with_no_deck_found_the_window_says_so_and_why(page: Page, url: str):
    """The list finding no deck: the window says so, its controls off; the list saying
    why it cannot look (no HID library): the window says that."""
    listing = re.compile(r".*/firmware/decks$")
    answer = {"decks": [], "problem": None}
    page.route(
        listing,
        lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps(answer)
        ),
    )
    open_garage(page, url)
    select(page, "stream_deck")
    page.locator("#selected-body .deck-open").click()
    deck = page.locator(DECK)
    expect(deck.locator(".deck-name")).to_have_text("no Stream Deck + found", timeout=10000)
    expect(deck.locator(".deck-key:enabled, .deck-turn:enabled")).to_have_count(0)
    answer["problem"] = "the HID library cannot be used: no hidapi"
    expect(deck.locator(".deck-name")).to_have_text(
        "no Stream Deck +: the HID library cannot be used: no hidapi", timeout=10000
    )
