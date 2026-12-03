"""Ctrl+Enter in the ring, in a browser: the query sent to qmcp as an instruction for
apothecary, the status line saying what qmcp did with it, and the Instructions window
following it -- against the simulated qmcp, in the server's process.

docs/viewer.md, "The ring": the key is apothecary's, read before the query, so rad's
rules for a query (tests/e2e/test_ring_search.py) are as they were; with no query it does
nothing, never Enter on the lit wedge. tests/test_instructions.py holds what is sent.
"""

from __future__ import annotations

import json
import re

import pytest
from garage import open_garage, said, status
from playwright.sync_api import Page, expect
from rings import RING_MS, open_from_key, query, results

CAPTURE = (
    "window.__intents = []; "
    "window.addEventListener('apothecary:intent', (e) => window.__intents.push(e.detail));"
)
WINDOW = ".panel[data-panel='instructions']"


@pytest.fixture(scope="module")
def clone(tmp_path_factory):
    return tmp_path_factory.mktemp("clone")


@pytest.fixture(scope="module")
def url(start_server, clone):
    return start_server(
        {
            "APOTHECARY_QMCP": "simulated",
            "APOTHECARY_QMCP_RUNTIME": "scripted",
            "APOTHECARY_QMCP_CLONE": str(clone),
        }
    )


def _ask_line(page: Page) -> str:
    shown = page.locator("#ring-overlay .ask")
    return shown.text_content() or "" if shown.count() else ""


@pytest.mark.e2e
def test_ctrl_enter_sends_the_query_to_qmcp_and_the_window_follows_it(page: Page, url: str, clone):
    """`level the bed` typed in the canvas ring: the line under its results says what
    Ctrl+Enter does; pressed, the ring closes, qmcp records it for apothecary and is asked
    to act on it, and the Instructions window opens with it waiting for consent on qmcp's
    queue, which nothing on the page answers."""
    open_garage(page, url, settle=False)
    open_from_key(page)
    page.keyboard.type("level the bed")
    assert query(page) == "level the bed"
    expect(page.locator("#ring-overlay .ask")).to_have_text("Ctrl+Enter sends it to qmcp", timeout=RING_MS)
    assert "Ctrl+Enter sends it to qmcp" not in results(page)
    page.keyboard.press("Control+Enter")
    expect(page.locator("#ring-overlay")).to_have_count(0, timeout=RING_MS)
    said(page, "for apothecary, to be acted on once with scripted after consent on qmcp's queue")
    window = page.locator(WINDOW)
    expect(window).to_be_visible()
    row = window.locator("li[data-status='asking']").first
    expect(row.locator(".instructions-text")).to_have_text("level the bed")
    expect(row.locator(".instructions-standing")).to_contain_text("waiting for consent on qmcp's queue (instruction-")
    expect(window.locator(".instructions-note")).to_contain_text(f"once with scripted, in {clone}")
    listed = page.request.get(f"{url}/instructions").json()["instructions"]
    assert [(r["text"], r["source"], r["project"]) for r in listed] == [("level the bed", "page", "apothecary")]


@pytest.mark.e2e
def test_the_path_tab_is_on_is_what_is_sent(page: Page, url: str):
    """Tab completes the query to a result's path; Ctrl+Enter sends the text as shown."""
    open_garage(page, url, settle=False)
    open_from_key(page)
    page.keyboard.type("fit")
    page.keyboard.press("Tab")
    shown = query(page)
    assert shown == "View › Fit"
    page.keyboard.press("Control+Enter")
    expect(page.locator("#ring-overlay")).to_have_count(0, timeout=RING_MS)
    expect(status(page)).to_contain_text("recorded instruction")
    texts = [r["text"] for r in page.request.get(f"{url}/instructions").json()["instructions"]]
    assert texts[0] == shown


@pytest.mark.e2e
def test_with_no_query_ctrl_enter_does_nothing(page: Page, url: str):
    """No query: Ctrl+Enter is not Enter on the lit wedge. The ring stays open where it
    was, nothing is chosen and nothing is sent."""
    page.add_init_script(CAPTURE)
    open_garage(page, url, settle=False)
    before = len(page.request.get(f"{url}/instructions").json()["instructions"])
    open_from_key(page)
    page.keyboard.press("ArrowUp")
    lit = page.locator("#ring-overlay .wedge.hot")
    expect(lit).to_have_count(1, timeout=RING_MS)
    depth = page.evaluate("() => window.apothecaryRing.current().stack.length")
    page.keyboard.press("Control+Enter")
    page.wait_for_timeout(300)
    expect(page.locator("#ring-overlay")).to_have_count(1)
    expect(lit).to_have_count(1)
    assert page.evaluate("() => window.apothecaryRing.current().stack.length") == depth
    assert page.evaluate("() => window.__intents.length") == 0
    assert len(page.request.get(f"{url}/instructions").json()["instructions"]) == before
    page.keyboard.press("Escape")


@pytest.mark.e2e
def test_with_no_qmcp_the_status_line_says_nothing_was_sent(page: Page, url: str):
    """qmcp not configured, as the server answers it: no line under the results, and
    Ctrl+Enter says on the status line that nothing was sent."""
    none = {"state": "not configured", "says": "qmcp is not configured (APOTHECARY_QMCP): nothing was sent",
            "runtime": None, "clone": None, "instructions": []}

    def instructions(route):
        if route.request.method == "POST":
            route.fulfill(status=503, content_type="application/json", body=json.dumps({"detail": none["says"]}))
        else:
            route.fulfill(status=200, content_type="application/json", body=json.dumps(none))

    page.route(re.compile(r".*/instructions$"), instructions)
    open_garage(page, url, settle=False)
    open_from_key(page)
    page.keyboard.type("level")
    assert results(page)
    assert _ask_line(page) == ""
    page.keyboard.press("Control+Enter")
    expect(page.locator("#ring-overlay")).to_have_count(0, timeout=RING_MS)
    expect(status(page)).to_have_text("Ctrl+Enter: qmcp is not configured (APOTHECARY_QMCP): nothing was sent")
    expect(status(page)).to_have_class(re.compile(r"\berror\b"))
