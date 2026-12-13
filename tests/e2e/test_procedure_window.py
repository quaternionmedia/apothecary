"""The Procedure window, as a person goes through it on the simulated bench: walkthrough
page 25, written by the test here.

The Procedure says how each step stands, and the Family view's Members and Deliveries who
the family is and what it was sent. GO on a step of your own does it. A step's node is a door to the window its work is in, and the status
line says why not where it has none; a step fired opens the section its member works
in, where that Machine is open. GO on a machine's step with its control down is refused
in the member's own words, the node's door right after them, and may be fired again;
with control armed it homes the machine and the next step stands by, because the log
now says the printer is idle. A member's name is a door too. Start over counts all of
that no more.
"""

from __future__ import annotations

import re

import httpx
import pytest
import rings
import windows
from boards import ARDUINO, BOARD, DEVKIT, NODE, PRINTER
from doc_capture import TEMPERATURE, moments
from garage import open_garage
from playwright.sync_api import Page, expect

MACHINE = f"garage:{BOARD}"
BLINK = f"garage:{NODE}"
WITHIN = 15_000
# A flash through the scripted arduino-cli, and a hello heard: a member's work, longer
# than an answer.
WORK = 30_000
PROCEDURE = ".panel[data-panel='procedure']"

STEPS = [
    {
        "number": "1",
        "name": "Check the devkit's lead",
        "discipline": "electrical",
        "node": BLINK,
        "notes": "A person's own step: its GO says the person did it.",
    },
    {
        "number": "2",
        "name": "Flash the devkit",
        "discipline": "firmware",
        "node": BLINK,
        "family": {"board": {"flash": {"port": DEVKIT, "sketch": ARDUINO}}},
    },
    {
        "number": "3",
        "name": "Hear its hello",
        "discipline": "firmware",
        "node": BLINK,
        "family": {"board": {"expect": {"node": BLINK}}},
    },
    {
        "number": "4",
        "name": "Home the printer",
        "discipline": "mechanical",
        "node": MACHINE,
        "notes": "Arm its control in the Machine window first: GO never does.",
        "family": {"machine": {"home": {"node": MACHINE}}},
    },
    {
        "number": "5",
        "name": "See it idle",
        "discipline": "mechanical",
        "waits": {"subject": "garage:printer_1", "property": "state", "value": "idle"},
    },
]


@pytest.fixture(scope="module")
def url(start_server):
    """The simulated Ender idle and pinned, the simulated devkit on its port with the
    scripted arduino-cli to flash it, and a procedure under the garage."""
    url = start_server(
        env_overrides={
            "APOTHECARY_SIMULATED_PRINTER": "idle",
            "APOTHECARY_SIMULATED_SPEED": "0",
            "APOTHECARY_SIMULATED_DEVKIT": "",
            "FAKE_DEVKIT": "1",
        }
    )
    with httpx.Client(base_url=url, timeout=15.0) as http:
        http.post("/firmware/devices/identify", json={"port": PRINTER}).raise_for_status()
        http.put(
            f"/sites/garage/nodes/{BOARD}/device", json={"identity": PRINTER}
        ).raise_for_status()
        http.put("/sites/garage/procedures/bring-up", json={"steps": STEPS}).raise_for_status()
    return url


# What changes from run to run whatever the page does: moments, how long a member took
# to answer, the devkit's log and the flash's output, and the printer's temperatures.
CHANGING = (
    *moments(windows.MACHINE_WINDOWS, "#status", ".world-badge", ".device-section"),
    (".procedure-ui", r"\d+ ms"),
    (".family-delivery", r" in \d+ ms.*"),
    "#log",
    "#flash-task",
    *(
        (where, TEMPERATURE)
        for where in (windows.MACHINE_WINDOWS, ".world-badge", "#selected-body")
    ),
)


def _step(page: Page, number: str):
    return page.locator(f'.procedure-step[data-number="{number}"]')


def _stands(step, status: str, timeout: int = WITHIN) -> None:
    expect(step.locator(".procedure-status")).to_have_text(status, timeout=timeout)


def _machine_of_kind(page: Page, kind: str) -> None:
    """The open board's Machine once it is of this kind, however it was laid out."""
    expect(page.locator(f"{windows.MACHINE_ROOT}.kind-{kind}")).to_be_attached(timeout=WITHIN)


@pytest.mark.e2e
def test_a_procedure_through_the_window(page: Page, url: str, walkthrough):
    """Walkthrough page 25: the Procedure window on the simulated bench, each step
    pictured as a person reaches it."""
    story = walkthrough(
        ordinal="25",
        slug="a-procedure-through-the-window",
        title="A procedure through the window",
        intro=(
            "The Procedure window takes a site's procedure step by step on the simulated "
            "bench. GO fires a step and opens the section its member works in. A step's node "
            "is a door to the window its work is in. A machine's step is refused in the "
            "member's words, the latch is armed through its door, and the step fires again. "
            "The Family view adds Members and Deliveries. "
            "[docs/family.md](../docs/family.md) is the reference, and "
            "[page 23](23-a-procedure.md) runs a procedure in this process."
        ),
        runtime=(
            "It drives a real browser against a real server of its own, the family's own "
            "members hosted in it. The simulated Ender stands idle on a fake port, pinned to "
            "printer_1's mainboard. The simulated devkit is on another, flashed by the "
            "scripted arduino-cli. Nothing opens a real port."
        ),
        does_not_show=[
            "**Members beside the hub.** carlos and joe are not started here, so the family is "
            "the hub's own three. No member's name opens a page in a new tab.",
            "**The camera's work.** A camera is a pull member that a page reads. No step here "
            "fires one.",
            "**What each member answered, beyond the audit's recent deliveries.** The hub keeps "
            "a few of them. A step shows the outcome of its own last fire.",
            "**What changes on every run.** Moments, how long a member took to answer, the "
            "devkit's log and the flash's output are blanked in the pictures.",
        ],
        browser_suite_only=True,
    )
    errors: list = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    open_garage(page, url)
    expect(page.locator(PROCEDURE)).to_be_visible(timeout=WITHIN)

    # 1. The steps, the first standing by.
    first, second, third, fourth, fifth = (_step(page, n) for n in "12345")
    _stands(first, "standing by")
    expect(first).to_contain_text("A person's own step: its GO says the person did it.")
    expect(first.locator(".procedure-node")).to_have_text(BLINK)
    _stands(second, "waiting")
    expect(second.locator(".procedure-go")).to_have_count(0)
    story.shows(
        "The Procedure, beside the world: the steps",
        "The garage has a procedure, so the Procedure stands unasked at the foot of the "
        "column beside the world, under Pictures. The world keeps its room. Each step has "
        "its number, its discipline and its node, a door to the window its work is in. The "
        "first stands by with its GO, and the rest wait.",
        blank=CHANGING,
    )

    # 2. A person's own step: GO says the person did it.
    first.locator(".procedure-go").click()
    _stands(first, "done")
    _stands(second, "standing by")
    story.says(
        "GO on a step of your own: done, and the next stands by",
        "The first step hands nothing to a member, so it is done by hand. Its GO says it "
        "was done, and the flash stands by.",
        shown=(
            f"1 {first.locator('.procedure-status').inner_text()} · "
            f"2 {second.locator('.procedure-status').inner_text()}"
        ),
    )

    # 3. The devkit's door before a port runs its sketch: why not, said.
    second.locator(".procedure-node").click()
    expect(page.locator("#status")).to_contain_text("not connected", timeout=WITHIN)
    expect(page.locator(windows.MACHINE)).to_have_count(0)
    story.says(
        "A node's door with its board not connected: why not, said",
        "esp32_blink's board is pinned but not connected until a port runs its sketch. Its "
        "door opens no window, and the status line says so.",
        shown=page.locator("#status").inner_text(),
    )

    # 4. GO flashes the devkit through the board member; the sketch names the board now,
    # so the door opens its Machine.
    second.locator(".procedure-go").click()
    _stands(second, "done", timeout=WORK)
    expect(second.locator(".procedure-outcome")).to_contain_text("board answered 202")
    second.locator(".procedure-node").click()
    _machine_of_kind(page, "devkit")
    expect(page.locator("#status")).to_contain_text(f"Opened {NODE}'s Machine")
    story.shows(
        "GO flashes the devkit through the board member, and its door opens its Machine",
        "GO hands the flash to the board member, which builds the sketch and uploads it to "
        "the devkit's port. The step is done once that work ends, and the outcome says what "
        "the member answered. The devkit's port now runs the sketch, so the node's door "
        "opens its Machine, a tab beside Pictures. No Machine was open when the step fired, "
        "so the fire opened nothing.",
        blank=CHANGING,
    )

    # 5. The hello: the board member listens, and the Log opens where the Machine is open.
    _stands(third, "standing by")
    third.locator(".procedure-go").click()
    _stands(third, "done", timeout=WORK)
    expect(windows.panel(page, "machine-log")).to_be_visible(timeout=WITHIN)
    story.shows(
        "GO hears its hello: the Log opens, where the Machine is open",
        "The board member listens on the port for the sketch's hello, and the step is done "
        "once it is heard. The devkit's Machine is open, so the fire opens its Log, the "
        "section the member works in.",
        blank=CHANGING,
    )

    # 6. The printer's step with control down: refused in the member's words, the node's
    # door right after them.
    _stands(fourth, "standing by")
    fourth.locator(".procedure-go").click()
    _stands(fourth, "refused")
    expect(page.locator("#status")).to_contain_text("Step 4: refused")
    expect(fourth.locator(".procedure-why")).to_contain_text("arm its control first")
    expect(fourth.locator(".procedure-outcome")).to_contain_text("machine answered 422")
    expect(fourth.locator(".procedure-why + .meta .procedure-node")).to_have_text(MACHINE)
    _stands(fifth, "waiting")
    story.shows(
        "The printer's step, refused: the member's words, and the node's door after them",
        "Press GO on the printer's step with its control down. The machine member refuses "
        "it in its own words, and the node's door stands right after them, one press from "
        "the latch. The step may be fired again.",
        blank=CHANGING,
    )

    # 7. The door opens the printer's Machine, and control is armed there by hand.
    fourth.locator(".procedure-node").click()
    _machine_of_kind(page, "printer")
    machine = windows.machine(page)
    machine.locator("#ctl").check()
    expect(windows.panel(page, "control").locator("#control")).to_be_visible(timeout=5000)
    story.shows(
        "The door opens the printer's Machine; ⚙ Control armed there",
        "The printer's Machine comes to the front, and the devkit's stays open beside it. "
        "⚙ Control arms the latch for five minutes of activity and opens the control pad. "
        "GO never does.",
        blank=CHANGING,
    )

    # 8. GO again: homed through the member, the Status opened, the next standing by.
    fourth.locator(".procedure-go").click()
    _stands(fourth, "done")
    expect(fourth.locator(".procedure-outcome")).to_contain_text("machine answered 202")
    expect(windows.panel(page, "machine-status")).to_be_visible(timeout=WITHIN)
    _stands(fifth, "standing by")
    story.shows(
        "GO again: homed through the member, its Status open, and the next step stands by",
        "Armed, the step goes through. The machine member homes the printer, and the fire "
        "opens the Machine's Status. The next step waits for the printer idle in the log, "
        "which the homing's poll writes, so it stands by.",
        blank=CHANGING,
    )

    # 9. The Family view: Members and Deliveries under the Procedure, a member's name a door.
    rings.on_world(page, "Panels", "Windows", "Family view")
    members = windows.panel(page, "family-members")
    deliveries = windows.panel(page, "family-deliveries")
    for member in ("machine", "board", "camera"):
        expect(members).to_contain_text(member, timeout=WITHIN)
    expect(members.locator("button.family-member")).to_have_count(2)  # machine and board
    expect(members.locator("span.family-member")).to_have_count(1)  # camera, a pull member
    for member in ("machine", "board"):
        expect(deliveries.locator(".family-delivery", has_text=member).first).to_be_visible(
            timeout=WITHIN
        )
        # The member a delivery went to is the door its name is in Members.
        door = members.locator(f"button.family-member[data-member='{member}']")
        taken = deliveries.locator(f"button.family-member[data-member='{member}']").first
        expect(taken).to_be_visible(timeout=WITHIN)
        assert taken.get_attribute("title") in door.get_attribute("title")
    story.shows(
        "The Family view: Members and Deliveries",
        "Panels › Windows › Family view lays the Procedure tall beside the world, with "
        "Members and Deliveries under it. Members lists the hub's own three. machine and "
        "board, hosted here, are doors, and camera, a pull member, is a name. Deliveries "
        "is the hub's audit, newest first. It lists each step's delivery, the member that "
        "took it and how it was answered. The member's name there is the same door.",
        blank=CHANGING,
    )

    # 9b. A member's name: the window of the node its next step names.
    members.locator("button.family-member[data-member='board']").click()
    _machine_of_kind(page, "devkit")
    expect(windows.tab(page, "kept-machine-1")).to_have_text(re.compile("🔓 printer_1"))
    story.says(
        "A member's name is a door: board's opens the devkit's Machine",
        "A member hosted here leads to the window of the node its next step names, or the "
        "last it worked on when none is left. Press board's name to open esp32_blink's "
        "Machine. The printer's Machine stays open beside it as a red tab of its own. Its "
        "pad, armed since step 7, stays armed.",
        shown=page.locator("#status").inner_text(),
    )

    # 10. Start over, and the ring's GO and Start over on the step the window offers.
    page.locator(".procedure-again").click()
    _stands(first, "standing by")
    _stands(second, "waiting")
    rings.on_world(page, "Panels", "Family", "Procedure", "GO")
    _stands(first, "done")
    rings.on_world(page, "Panels", "Family", "Procedure", "Start over")
    _stands(first, "standing by")
    story.says(
        "Start over counts what came before no more; the ring's GO and Start over do the same",
        "Start over puts every step back, and what came before stays in the log. On the "
        "canvas ring, Panels › Family › Procedure › GO fires the step the window offers it "
        "on, and its Start over is the window's.",
        shown=f"1 {first.locator('.procedure-status').inner_text()}",
    )
    assert errors == []


def _beside_the_world(page: Page) -> bool:
    """The Procedure's window stands right of the world's and does not overlap it."""
    return page.evaluate(
        """() => {
            const w = document.querySelector('.world-window').getBoundingClientRect();
            const p = document.querySelector(".panel[data-panel='procedure']").getBoundingClientRect();
            return p.width > 0 && p.left >= w.right - 1;
        }"""
    )


@pytest.mark.e2e
def test_the_procedure_stands_beside_the_world_while_the_site_has_one(page: Page, url: str):
    """The Procedure opens on a site with a procedure in the column beside the world,
    a stack of its own at its foot, and takes none of the world's room; it closes on a
    site with none and returns with the procedure; a person's ✕ keeps it closed, and a
    window a person opened is not closed by the page."""
    open_garage(page, url)
    expect(page.locator(PROCEDURE)).to_be_visible(timeout=WITHIN)
    assert _beside_the_world(page)
    assert windows.state(page, "procedure")["stack"] == ["procedure"]
    assert windows.panel(page, "procedure").bounding_box()["y"] > (
        windows.panel(page, "pictures").bounding_box()["y"]
    )
    width = windows.world_width(page)

    # A site with no procedure: closed, and the world as wide as it was.
    from garage import to_site

    to_site(page, "apothecary")
    expect(page.locator(PROCEDURE)).to_have_count(0, timeout=WITHIN)
    assert abs(windows.world_width(page) - width) <= 2, (windows.world_width(page), width)
    to_site(page, "garage")
    expect(page.locator(PROCEDURE)).to_be_visible(timeout=WITHIN)

    # A person's ✕: closed, and it stays closed on the next visit.
    page.locator(".lm_tab", has_text="Procedure").locator(".lm_close_tab").click()
    expect(page.locator(PROCEDURE)).to_have_count(0)
    page.reload()
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=WITHIN)
    page.wait_for_timeout(1500)
    expect(page.locator(PROCEDURE)).to_have_count(0)

    # Opened by a person from ⊞ Windows: the page does not take it back.
    windows.from_the_windows_menu(page, "procedure")
    expect(page.locator(PROCEDURE)).to_be_visible()
    to_site(page, "apothecary")
    page.wait_for_timeout(1500)
    expect(page.locator(PROCEDURE)).to_be_visible()
    expect(page.locator(f"{PROCEDURE} .procedure-none")).to_have_text(
        "no procedure under apothecary yet", timeout=WITHIN
    )


@pytest.mark.e2e
def test_a_site_with_no_procedure_has_no_procedure_window(page: Page, start_server):
    """On a state with no procedure the page opens as it always did."""
    url = start_server()
    open_garage(page, url)
    page.wait_for_timeout(1500)
    expect(page.locator(PROCEDURE)).to_have_count(0)
