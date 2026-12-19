"""What the router's state asks of a person, read in its Machine and not in its log: a
controller in alarm says what it needs before anything moves, a line that did not go
stays in the Needs you card until one goes, each axis's home says beside its button
which way it will seek and what the port must show first, the router armed says so
on its badge and its row in Site, and the ring greys a home not proved as the pad does,
with the same reason. Walkthrough page 31 is what it writes.

Runs against a server of its own with the simulated router on ``/dev/ttyFAKE3``, started
in alarm and held to the homing proof as a real one is
(``APOTHECARY_SIMULATED_ROUTER_UNPROVED``). A switch pressed by hand is the bench's
(governance/qm/project/bench-checklist.md, section I). Nothing here opens a real port.
"""

from __future__ import annotations

import re

import httpx
import pytest
import windows
from boards import wears
from doc_capture import TIME_LEFT, moments
from garage import open_garage
from garage import select as _select
from playwright.sync_api import Page, expect
from rings import open_on_row as _ring_on
from rings import press as _press

ROUTER = "/dev/ttyFAKE3"
CONTROLLER = "cnc_router.frame_system.controller"
WITHIN_A_POLL = 6000

# What changes on every run whatever the page does: a moment, the time an armed latch
# has left, the tool's position, and the log.
CHANGING = (
    *moments(windows.MACHINE_WINDOWS, "#status", ".world-badge", ".device-section"),
    *(
        (where, TIME_LEFT)
        for where in (
            windows.MACHINE_WINDOWS,
            "#control",
            ".world-badge",
            "#contents-list",
            ".device-section",
        )
    ),
    *((f"{windows.MACHINE_WINDOWS} {part}", r"-?\d+\.\d+") for part in ("#c-pos", "#c-pos-s")),
    f"{windows.MACHINE_WINDOWS} #log",
    # The badge over the router is redrawn at every poll: its words, its time left among them.
    ".world-badge",
)


@pytest.fixture(scope="module")
def url(start_server):
    url = start_server(
        env_overrides={
            "APOTHECARY_SIMULATED_ROUTER": ROUTER,
            "APOTHECARY_SIMULATED_ROUTER_STATE": "alarm",
            "APOTHECARY_SIMULATED_ROUTER_UNPROVED": "1",
            "APOTHECARY_SIMULATED_SPEED": "0.05",
            "FAKE_ROUTER": "1",
        }
    )
    with httpx.Client(base_url=url, timeout=15.0) as http:
        http.post("/firmware/devices/identify", json={"port": ROUTER}).raise_for_status()
        http.put(
            f"/sites/garage/nodes/{CONTROLLER}/device", json={"identity": ROUTER}
        ).raise_for_status()
    return url


def _position(url: str) -> dict:
    return httpx.get(f"{url}/firmware/printers/status", params={"port": ROUTER}).json()["position"]


@pytest.mark.e2e
def test_the_machine_says_what_it_needs_and_what_did_not_go(page: Page, url: str, walkthrough):
    story = walkthrough(
        ordinal="31",
        slug="what-the-router-needs",
        title="What the router needs",
        intro=(
            "The router's Machine, not its log, says what stops work. A controller in alarm "
            "says what clears it before anything moves. A line that did "
            "not go stays in the **Needs you** card until one goes. Each axis's home says "
            "beside its button which way it will seek and what the port must show first. A "
            "home not proved does not go. [docs/cnc.md](../docs/cnc.md#what-the-state-asks-of-a-person) "
            "is the reference. [Page 24](24-a-cut-from-the-card.md) is a cut from the same "
            "Machine once nothing is asked."
        ),
        runtime=(
            "It drives a real browser against a real server of its own. The router is the "
            "simulated GRBL controller on a fake port, pinned to cnc_router's controller. "
            "It starts in alarm and is held to the homing proof, as the real one is. "
            "Nothing opens a real port."
        ),
        does_not_show=[
            "**A limit switch pressed.** The simulated router has no switch to press, so no "
            "home here is proved. Section I of "
            "[governance/qm/project/bench-checklist.md](../governance/qm/project/bench-checklist.md) presses each.",
            "**What changes on every run.** Moments, the time an armed latch has left, the "
            "tool's position and the log are blanked in the pictures.",
        ],
        browser_suite_only=True,
    )
    open_garage(page, url, settle=False)
    wears(page, "cnc_router")
    _select(page, "cnc_router")
    page.locator(".device-section .dev-open").click()
    windows.machine_ready(page, "router", by_hand=True)
    machine = windows.machine(page)
    needs = machine.locator("#c-needs-card")

    # 1. In alarm: the card is there before anything is asked, saying what clears it.
    expect(needs).to_be_visible(timeout=WITHIN_A_POLL)
    expect(needs).to_contain_text("In alarm")
    expect(needs).to_contain_text("until Unlock ($X) or a home")
    # And that no cut starts yet: no axis has been homed or given a work zero here.
    expect(needs).to_contain_text("No cut yet: X, Y, Z have been neither homed nor given")
    expect(needs.locator(".needs-unlock")).to_have_count(1)  # on the alarm's own line
    needs.scroll_into_view_if_needed()
    story.shows(
        "In alarm, Needs you says what clears it",
        "Choose cnc_router in Site, press Open in its Device line, then choose Panels › "
        "Windows › Machine view on the canvas ring. The controller came up in alarm. The "
        "Machine's **Needs you** card says so before anything is asked, and says nothing "
        "moves until Unlock (`$X`) or a home.",
        blank=CHANGING,
    )

    # 2. A jog in alarm: the controller would refuse it, so its button is greyed and
    #    says so, and Unlock and the homes are not.
    machine.locator("#ctl").check()
    pad = page.locator("#control")
    expect(pad).to_be_visible(timeout=5000)
    pad.locator("button[data-step='1']").click()
    jog_z = pad.locator("button[data-jog='Z+']")
    expect(jog_z).to_be_disabled(timeout=WITHIN_A_POLL)
    expect(jog_z).to_have_attribute("title", re.compile(r"^Disabled: .*in alarm"))
    expect(pad.locator("button[data-cmd='$X']")).to_be_enabled()
    # The pad's head says so too: armed, and what an alarm leaves it.
    expect(pad.locator(".head")).to_contain_text("armed: it can only unlock or home, in alarm")
    needs.scroll_into_view_if_needed()
    story.shows(
        "A jog in alarm is greyed, and its tip says why",
        "Arm ⚙ Control and set the pad's step to 1 mm. The controller takes no jog in "
        "alarm, so Z+ is greyed with the reason in its tip. Unlock is not greyed.",
        blank=CHANGING,
    )

    # 3. Each axis's home beside its button: not proved, and what to do first.
    z = pad.locator("#ctl-homing .home-axis[data-axis='Z']")
    expect(z).to_contain_text("seeks +Z · switch ✗ · way ✗", timeout=WITHIN_A_POLL)
    expect(z).to_contain_text("first: jog Z 1 mm toward +Z")
    expect(pad.locator("button[data-cmd='HOME-Z']")).to_be_disabled()
    pad.locator("#ctl-homing").scroll_into_view_if_needed()
    story.shows(
        "Each axis's home, beside its button: not proved, and what to do first",
        "Under the pad, each axis says which way its home seeks, whether its switch was "
        "seen, whether the axis was jogged that way, and what to do first. A Home not yet "
        "proved is greyed.",
        blank=CHANGING,
    )

    # 4. Unlock: the alarm is gone and the line that went clears the one that did not.
    #    What is left is what a cut still waits for, which Unlock does not give.
    needs.locator(".needs-unlock").click()  # the card's own Unlock: where it says so
    expect(needs).not_to_contain_text("In alarm", timeout=WITHIN_A_POLL)
    expect(needs.locator(".need")).to_have_count(1)
    expect(needs).to_contain_text("No cut yet: X, Y, Z")
    expect(needs.locator(".needs-unlock")).to_have_count(0)
    expect(pad.locator("#ctl-can")).to_have_text("turn and move")
    story.shows(
        "Unlock in the card: the alarm is cleared, and a cut still waits",
        "Press the card's own Unlock, which sends `$X`. The alarm is cleared, and the line "
        "that went clears the one that did not. The one line left says no cut starts "
        "until each axis has been homed or given a work zero on this port. Unlock does "
        "neither.",
        blank=CHANGING,
    )

    # 5. A home not proved is greyed, and its tip says why in the controller's figures.
    before = _position(url)
    home_z = pad.locator("button[data-cmd='HOME-Z']")
    expect(home_z).to_be_disabled(timeout=WITHIN_A_POLL)
    expect(home_z).to_have_attribute(
        "title", re.compile(r"^Disabled: .*home refused: Z will seek \+Z at")
    )
    assert _position(url) == before
    pad.locator("#ctl-homing").scroll_into_view_if_needed()
    story.shows(
        "A home not proved is greyed, and its tip says why",
        "Until Z has shown its switch or its way, Home Z is greyed. Its tip gives the "
        "reason in the controller's own figures for where Z will seek and how fast. "
        "Nothing is sent and the router has not moved.",
        blank=CHANGING,
    )

    # 6. Jogged the way it homes, the axis has shown its way; its switch is the bench's.
    pad.locator("button[data-jog='Z+']").click()
    expect(z).to_contain_text("switch ✗ · way ✓", timeout=WITHIN_A_POLL)
    expect(needs.locator(".need.bad")).to_have_count(0, timeout=WITHIN_A_POLL)  # the jog went
    expect(pad.locator("button[data-cmd='HOME-Z']")).to_be_disabled()
    story.shows(
        "Jogged the way it homes, Z has shown its way",
        "Press Z+. The jog goes, so the card no longer says a line did not go, and Z's "
        "line says its way is shown. Its switch is not, so Home Z stays greyed. A "
        "switch is pressed by hand at the bench.",
        blank=CHANGING,
    )

    # 7. Armed in its Machine, the router says so on its badge and its row in Site.
    badge = page.locator(".world-badge[data-path='cnc_router']")
    row = page.locator("#contents-list .contents-item[data-path='cnc_router'] .dev-badge")
    expect(badge).to_contain_text(re.compile(r"🔓 armed \d:\d\d"), timeout=WITHIN_A_POLL)
    expect(badge).to_have_class(re.compile(r"\barmed\b"))
    expect(row).to_have_text(re.compile(r"^🪚 🔓 armed \d:\d\d$"))
    expect(row).to_have_class(re.compile(r"\barmed\b"))
    row.scroll_into_view_if_needed()
    story.shows(
        "Armed, the router says so on its badge and its row in Site",
        "Control was armed in the Machine at the second step. The router's badge in the "
        "world and its row in Site say so, with the time its control has left. The "
        "deck's two long presses arm it the same way.",
        blank=CHANGING,
    )

    # 8. The ring greys the same act from the same answer: Device › Control › Home › Z,
    #    chosen by its digit, does nothing and says why under the ring and in the status
    #    line, in the server's own words.
    before = _position(url)
    _ring_on(page, "cnc_router")
    assert _press(page, "Device", "Control", "Home") == "778"
    z_cell = page.locator("#ring-overlay .wedge[aria-label='Z']")
    expect(z_cell).to_have_class(re.compile(r"\bdisabled\b"))
    expect(z_cell.locator("title")).to_have_text(
        re.compile(r"^Disabled: .*home refused: Z will seek \+Z at")
    )
    assert _press(page, "Z") == "4"
    expect(page.locator("#status")).to_contain_text("Z (⌗7784): ", timeout=5000)
    expect(page.locator("#status")).to_contain_text("home refused: Z will seek +Z at")
    expect(page.locator("#ring-overlay .why")).to_contain_text("home refused")
    assert _position(url) == before
    story.shows(
        "On the ring, a home not proved is greyed with the same reason",
        "Choose Device › Control › Home on cnc_router's ring. Z is greyed from the same "
        "answer as the pad's Home Z. Chosen by its digit anyway, Z does nothing. The ring "
        "stays with the reason under it, and the status line says the reason with the "
        "cell's address.",
        blank=CHANGING,
    )
    page.keyboard.press("Escape")
    expect(page.locator("#ring-overlay")).to_have_count(0)
