"""Switch: a machine switched between what is changed on it by hand, in a window.

The garage's router with no board. Its Switch window lists what its part names that is
switched, each with a button for what it can be, and its setups. The rotary axis is
switched on: the window says what it is now and that nothing was sent to its board, and
Selected's Fitted says the same. A second page open on the garage hears the switch and
reads the router again without being touched. The machine is kept as a setup, switched
back to it from the flat table, and the setup let go. Runs against a server of its own
with a state folder of its own. No real port is opened.
"""

from __future__ import annotations

import pytest
import windows
from playwright.sync_api import Page, expect

DRAWN_MS = 60000
VIEWER = "window.fractalViewer"
ROTARY_FITTED = (
    f"() => ({VIEWER}.renderNodeByKey['cnc_router'].slots || [])"
    ".find((s) => s.id === 'rotary').filled.fitted"
)


def _rotary_is(page: Page, fitted: bool) -> None:
    """The page's own copy of the router says its rotary is fitted, or not: waited for,
    as a function the page calls (its policy lets no string be evaluated)."""
    page.wait_for_function(f"(want) => ({ROTARY_FITTED})() === want", arg=fitted, timeout=DRAWN_MS)


@pytest.fixture(scope="module")
def url(base_url, start_server, tmp_path_factory):
    """``base_url`` is asked for only so that with no server to run against this is
    skipped, as every browser test is."""
    return start_server(
        env_overrides={"APOTHECARY_STATE_DIR": str(tmp_path_factory.mktemp("switch-state"))}
    )


def _open(page: Page, url: str) -> list:
    errors: list = []
    page.on("pageerror", lambda error: errors.append(f"{error}\n{error.stack}"))
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    page.evaluate(f"() => {VIEWER}.selectPath('cnc_router')")
    return errors


@pytest.mark.e2e
def test_a_router_is_switched_in_its_window_and_another_page_hears_it(
    page: Page, url: str, session_browser
):
    errors = _open(page, url)
    page.evaluate(f"() => {VIEWER}.openView('tool')")
    windows.open_window(page, "tool-switch")
    switch = windows.panel(page, "tool-switch")
    rotary = switch.locator(".switch-thing[data-thing='rotary']")
    expect(switch.locator(".switch-machine")).to_have_text("cnc_router", timeout=DRAWN_MS)
    # Each thing its part names that is switched, and no board.
    expect(switch.locator(".switch-thing .switch-name b")).to_have_text(
        ["End mill", "Trim router", "Touch plate", "Rotary axis"]
    )
    expect(rotary.locator(".switch-now")).to_have_text("not fitted")
    expect(rotary.locator(".switch-option[aria-pressed='true']")).to_have_text("Not fitted")
    expect(switch.locator(".switch-setup[aria-pressed='true']")).to_have_text("Flat table")

    # A second page on the same site, which nothing here touches again: another browser's,
    # in a context of its own.
    elsewhere = session_browser.new_context()
    other = elsewhere.new_page()
    other_errors = _open(other, url)
    assert other.evaluate(ROTARY_FITTED) is False

    rotary.locator(".switch-option", has_text="Fitted").first.click()
    expect(rotary.locator(".switch-now")).to_have_text(
        "chuck x 250, axis y 300, stock 40, stock length 120", timeout=DRAWN_MS
    )
    expect(switch.locator(".switch-said")).to_contain_text("Nothing was sent to its board")
    # The act that sets the controller is offered, and is the Machine's: with no board
    # pinned, pressing it says so and writes nothing.
    expect(rotary.locator(".switch-settle-act")).to_be_visible()
    expect(switch.locator(".switch-setup[aria-pressed='true']")).to_have_text("Rotary")
    # This page read the site again: Selected's Fitted says the rotary is kept here.
    expect(page.locator("[data-facts='fitted'] [data-slot='rotary']")).to_contain_text(
        "kept here", timeout=DRAWN_MS
    )
    # And the other page heard it, on the switches surface.
    _rotary_is(other, True)

    # The machine as it is now, kept as a setup of this site's.
    switch.locator(".switch-setup-name").fill("Turning")
    switch.locator(".switch-setup-keep").click()
    kept = switch.locator(".switch-setup", has_text="Turning")
    expect(kept).to_have_attribute("aria-pressed", "true", timeout=DRAWN_MS)

    switch.locator(".switch-setup", has_text="Flat table").click()
    expect(rotary.locator(".switch-now")).to_have_text("not fitted", timeout=DRAWN_MS)
    expect(kept).to_have_attribute("aria-pressed", "false")
    _rotary_is(other, False)

    kept.click()
    expect(rotary.locator(".switch-now")).to_contain_text("chuck x 250", timeout=DRAWN_MS)
    switch.locator(".switch-setup-forget").click()
    expect(switch.locator(".switch-setup", has_text="Turning")).to_have_count(0, timeout=DRAWN_MS)
    expect(rotary.locator(".switch-now")).to_contain_text("chuck x 250")  # the machine stays

    elsewhere.close()
    assert errors == [] and other_errors == [], (errors, other_errors)


@pytest.mark.e2e
def test_the_ring_switches_the_machine_in_front_and_the_page_draws_the_site_again(
    page: Page, url: str
):
    errors = _open(page, url)
    flat = page.request.post(f"{url}/sites/garage/nodes/cnc_router/setup", data={"setup": "flat"})
    assert flat.ok
    _rotary_is(page, False)
    # The canvas ring, then Panels, Machine, Switch, Setups, Rotary: by their digits, as
    # the status line says them after a search (Shift+M 4 4 1 6 6).
    page.keyboard.press("Shift+M")
    ring = page.locator("#ring-overlay")
    expect(ring).to_be_visible(timeout=5000)
    for digit, entered in (("4", "Panels"), ("4", "Machine"), ("1", "Switch"), ("6", "Setups")):
        page.keyboard.press(digit)
        expect(ring.locator(".title")).to_contain_text(entered, timeout=5000)
    expect(ring.locator(".wedge[aria-label='Rotary']")).to_have_count(1)
    page.keyboard.press("6")
    expect(page.locator("#status")).to_contain_text(
        "cnc_router: Rotary axis is chuck x 250", timeout=DRAWN_MS
    )
    expect(page.locator("#status")).to_contain_text("nothing was sent to the board")
    _rotary_is(page, True)
    assert errors == [], errors
