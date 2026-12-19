"""The router's Machine: cnc_router's controller pinned to the simulated GRBL router,
its Machine opened from its badge with a router's cards and words, control armed and
the pad's own verbs sent in GRBL's dialect, the soft reset as the stop, and a cut from
here streamed and followed.

Runs against a server of its own with the simulated router on ``/dev/ttyFAKE3``
(``APOTHECARY_SIMULATED_ROUTER``) and the scripted arduino-cli listing it
(``FAKE_ROUTER``), as ``apothecary serve --simulated`` has it. Nothing here opens a real
port.
"""

from __future__ import annotations

import json
import math
import re
import time

import doc_capture
import httpx
import pytest
import windows
from boards import wears
from doc_capture import moments
from garage import open_garage
from garage import select as _select
from playwright.sync_api import Page, expect

from apothecary import journeys

ROUTER = "/dev/ttyFAKE3"
CONTROLLER = "cnc_router.frame_system.controller"
POLL_MS = 2000
WITHIN_A_POLL = 3 * POLL_MS


# A printer's bed reading kept under the port name the router holds, as one was on
# the bench: the Ender's, taken while it had the name. It is there to be drawn, and
# is never the router's.
A_PRINTER_S_READING = {
    "id": "20260920T132512.468-dev_ttyFAKE3",
    "port": ROUTER,
    "board": "MADEUPENDER1",
    "machine": "printer",
    "at": "2026-09-20T13:25:12.468000Z",
    "method": "read",
    "mesh": [[0.0, 0.4, 0.9], [0.1, 0.5, 1.2], [0.2, 0.7, 1.6]],
    "stats": {"range": 1.6, "mean": 0.62},
    "firmware": "Marlin made up",
}


@pytest.fixture(scope="module")
def url(start_server, tmp_path_factory):
    """The router identified and its controller pinned: cnc_router wears its badge."""
    return _router_server(start_server, tmp_path_factory)


def _router_server(start_server, tmp_path_factory) -> str:
    """A server with the simulated router at a twentieth of real time, a printer's
    reading in its state folder, the router identified and its controller pinned."""
    state = tmp_path_factory.mktemp("router-state")
    (state / "leveling").mkdir()
    (state / "leveling" / f"{A_PRINTER_S_READING['id']}.json").write_text(
        json.dumps(A_PRINTER_S_READING)
    )
    url = start_server(
        env_overrides={
            "APOTHECARY_SIMULATED_ROUTER": ROUTER,
            "APOTHECARY_SIMULATED_SPEED": "0.05",
            "FAKE_ROUTER": "1",
            "APOTHECARY_STATE_DIR": str(state),
        }
    )
    with httpx.Client(base_url=url, timeout=15.0) as http:
        http.post("/firmware/devices/identify", json={"port": ROUTER}).raise_for_status()
        http.put(
            f"/sites/garage/nodes/{CONTROLLER}/device", json={"identity": ROUTER}
        ).raise_for_status()
    return url


@pytest.fixture(autouse=True)
def _disarmed(url):
    httpx.post(
        f"{url}/firmware/printers/control", json={"port": ROUTER, "armed": False}, timeout=15.0
    )


def _log(page: Page):
    return windows.in_machine(page, "#log")


# The page's test runs first, on the module's fresh server: the card it pictures is the
# one a person first meets, with no job run before it.

# --- walkthrough page 24: a cut from the card, as a person goes round it -----------------

# What changes on every run whatever the page does: a moment, a count of lines or a
# percentage as a cut streams, a position as the tool moves, the time an armed latch has
# left, the log and the bar.
STREAMED = r"\d+/\d+ lines|\(\d+(?:\.\d+)?%\)|\b\d+%|\bG\d+(?: [A-Z][\d.-]+)*"
POSITION = r"-?\d+\.\d+"
# The world drawn black in the pictures where the tool is wherever the cut was when it was
# pictured: the stream is live, and a cancel lands on whichever line it reaches.
WORLD = "#viewer-canvas"
# ... and the line and bar of its progress, which name the line it was at.
LIVE = (WORLD, "#print-progress-row", "#print-bar")
CHANGING = (
    *moments(windows.MACHINE_WINDOWS, "#status", ".world-badge", ".device-section"),
    *(
        (where, STREAMED)
        for where in (
            f"{windows.MACHINE_WINDOWS} #print-progress",
            f"{windows.MACHINE_WINDOWS} #print-history",
            f"{windows.MACHINE_WINDOWS} #c-state-s",
            ".world-badge",
            "#status",
        )
    ),
    *((f"{windows.MACHINE_WINDOWS} {part}", POSITION) for part in ("#c-pos", "#c-pos-s")),
    *(
        (where, doc_capture.TIME_LEFT)
        for where in (windows.MACHINE_WINDOWS, "#control", ".world-badge", "#contents-list")
    ),
    f"{windows.MACHINE_WINDOWS} #log",
    # The badge over the router is redrawn at every poll: its words, its time left among them.
    ".world-badge",
    f"{windows.MACHINE_WINDOWS} #b-print",
)


@pytest.mark.e2e
def test_a_cut_from_the_card_as_a_person_goes_round_it(
    page: Page, start_server, tmp_path_factory, walkthrough
):
    """Walkthrough page 24: the Cut card from makes to a cancelled cut, each control
    there once what it needs holds, pictured at each step. On a server of its own, so
    the card pictured is the one a person first meets, nothing kept and no job run, and
    the module's router stands where its other tests expect it."""
    url = _router_server(start_server, tmp_path_factory)
    story = walkthrough(
        ordinal="24",
        slug="a-cut-from-the-card",
        title="A cut from the card",
        intro=(
            "This page goes once round the router's Cut card. The coupon is chosen under "
            "makes, and its toolpath is written, drawn on the table and kept as the router's "
            "plan. Control is armed and the work zeroed. The cut is streamed, held, resumed "
            "and cancelled. The card shows each control once what it needs holds, and not "
            "before. [docs/cnc.md](../docs/cnc.md) is the router's reference and "
            "[docs/cam.md](../docs/cam.md) the toolpath's. "
            "[Page 20](20-a-part-through-the-router.md) runs the same loop in this process, "
            "and [page 21](21-a-toolpath-previewed.md) the preview's core."
        ),
        runtime=(
            "It drives a real browser against a real server of its own. The router is the "
            "simulated GRBL controller on a fake port, pinned to cnc_router's controller as "
            "the garage's real one is. Its moves take a twentieth of real time. Nothing "
            "opens a real port. The real router is section I of "
            "[governance/qm/project/bench-checklist.md](../governance/qm/project/bench-checklist.md)."
        ),
        does_not_show=[
            "**The real router.** Every line here goes to the simulated controller. The "
            "bench checklist's section I is the same cut on the AnoleX.",
            "**The toolpath's numbers.** [Page 20](20-a-part-through-the-router.md) shows "
            "what Toolpath writes, pass by pass, and the holes bored to the tool.",
            "**A cut run to its end.** The cut is held, resumed and cancelled, so the card's "
            "three verbs are seen. A cut that ends is a job done, listed the same way.",
            "**What changes on every run.** Moments, the lines streamed and the tool's "
            "position are blanked in the pictures.",
        ],
        browser_suite_only=True,
    )
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    open_garage(page, url, settle=False)
    wears(page, "cnc_router")
    _select(page, "cnc_router")
    page.locator(".device-section .dev-open").click()
    windows.machine_ready(page, "router", by_hand=True)
    machine = windows.machine(page)
    card = machine.locator("#print-card")
    expect(card.locator("#print-part")).to_be_visible()
    expect(card.locator("#print-file")).to_be_visible()
    for later in (
        "#print-slice",
        "#print-pick",
        "#print-delete",
        "#print-preview-row",
        "#print-plan-row",
        "#print-verbs",
        "#print-progress-row",
    ):
        expect(card.locator(later)).to_be_hidden()
    expect(page.locator("#status")).to_contain_text("No path is drawn: no file is kept yet")
    story.shows(
        "cnc_router's Cut, opened: makes, and Choose File",
        "Choose cnc_router in Site, press Open in its Device line, then choose Panels › "
        "Windows › Machine view on the canvas ring. The router's Machine and its windows "
        "are laid out together. Its Cut card offers the two ways in and nothing else yet: "
        "a part under makes, or a CAM post's file from Choose File. The status line says "
        "so.",
        blank=CHANGING,
    )

    # 2. The coupon under makes: Toolpath and Keep as plan are there, ▶ Cut is not.
    card.locator("#print-part").select_option("router_coupon")
    expect(card.locator("#print-slice")).to_be_visible()
    expect(card.locator("#print-slice")).to_have_text("Toolpath")
    expect(card.locator("#print-plan")).to_be_visible()
    expect(card.locator("#print-verbs")).to_be_hidden()
    story.shows(
        "router_coupon under makes: Toolpath, and Keep as plan",
        "Choose the coupon on the router's table under makes. Toolpath is there, since "
        "the part says how it is cut, and Keep as plan, since there is something to keep. "
        "▶ Cut is not, since there is no file yet.",
        blank=CHANGING,
    )

    # 3. Toolpath: the file kept and chosen, the card saying what it holds, the file's
    # row, the preview and ▶ Cut there; the path it wrote drawn, and framed by the Machine view.
    card.locator("#print-slice").click()
    expect(page.locator("#status")).to_contain_text("kept and chosen", timeout=15000)
    expect(card.locator("#print-pick option:checked")).to_contain_text(
        "router_coupon-cnc_router.nc"
    )
    expect(card.locator("#print-slice-said")).to_contain_text(
        "router_coupon toolpath for cnc_router"
    )
    for now in ("#print-pick", "#print-delete", "#print-preview-row", "#print-start"):
        expect(card.locator(now)).to_be_visible()
    # Control is not armed yet (step 5 arms it): the server would refuse the cut, so ▶ Cut
    # is greyed with its words.
    expect(card.locator("#print-start")).to_be_disabled()
    expect(card.locator("#print-start")).to_have_attribute(
        "title", re.compile(r"^Disabled: .*arm control first")
    )
    # The Machine view pressed again lands on the file: its path drawn, all of it, and
    # the world framed on it.
    windows.machine_ready(page, "router", by_hand=True)
    expect(card.locator("#print-preview-said")).to_contain_text("all of it", timeout=10000)
    story.shows(
        "Toolpath writes the coupon's cut: kept, chosen, said, and drawn on the table",
        "Toolpath writes the cut from what the coupon declares, in GRBL's dialect, then "
        "keeps and chooses it. The file's row, its ✕, the preview and ▶ Cut are there now, "
        "with ▶ Cut greyed until control is armed. The card says each operation with its "
        "passes and what it bored to the tool. Toolpath draws the path it wrote, all of "
        "it, on the table from the router's work zero. The Machine view, pressed again, "
        "frames the world on it.",
        blank=CHANGING,
    )

    # 4. Keep as plan: chosen again whenever the Machine opens.
    card.locator("#print-plan").click()
    expect(page.locator("#status")).to_contain_text("cnc_router's plan kept: router_coupon")
    expect(card.locator("#print-plan-said")).to_contain_text(
        "router_coupon, router_coupon-cnc_router.nc"
    )
    story.says(
        "Keep as plan keeps the part and the file as the router's plan",
        "The plan row says what is kept and when. cnc_router's Machine chooses the coupon "
        "and its toolpath whenever it opens, its board connected or not.",
        shown=_words(card.locator("#print-plan-said").inner_text()),
    )

    # 5. Armed: the pad, the probe going, and the work zeroed where the tool stands.
    machine.locator("#ctl").check()
    expect(page.locator("#control")).to_be_visible(timeout=5000)
    # A hold interrupts and goes with the latch down; a resume moves the machine again,
    # so the server answers for it as for any line that needs the latch (can.js
    # verbOfLine).
    hold, resume = (page.locator(f"#control button[data-cmd='{c}']") for c in ("HOLD", "RESUME"))
    expect(hold).to_have_attribute("data-can", "interrupt")
    expect(resume).to_have_attribute("data-can", "resume")
    expect(resume).to_be_enabled(timeout=WITHIN_A_POLL)
    expect(machine.locator("#level-probe")).to_be_enabled()
    # The tool over where a stock's corner is touched off, from wherever it stood: the
    # cut's depth under it and the safe height over it, within the travel.
    at = httpx.get(f"{url}/firmware/printers/status", params={"port": ROUTER}, timeout=15.0).json()
    dx, dy, dz = (
        want - at["position"][axis] for axis, want in zip("xyz", (-200, -300, -40), strict=True)
    )
    jogged = httpx.post(
        f"{url}/firmware/printers/command",
        json={"port": ROUTER, "command": f"$J=G91 G21 X{dx:.3f} Y{dy:.3f} Z{dz:.3f} F4000"},
        timeout=15.0,
    )
    assert jogged.status_code == 200 and jogged.json()["lines"] == ["ok"], jogged.text
    expect(machine.locator("#c-pos-s")).to_contain_text(
        "machine X-200.0 Y-300.0 Z-40.00", timeout=4 * WITHIN_A_POLL
    )
    page.locator("#control button[data-cmd='G10 L20 P1 X0 Y0 Z0']").click()
    expect(_log(page)).to_contain_text("> G10 L20 P1 X0 Y0 Z0", timeout=5000)
    expect(machine.locator("#c-pos")).to_contain_text("X0.0 Y0.0 Z0.00", timeout=WITHIN_A_POLL)
    story.shows(
        "⚙ Control armed: the pad, Probe table offered, and the work zeroed",
        "⚙ Control arms the latch for five minutes of activity and opens the control pad, "
        "a loud window beside the world. The Table map's Probe table goes now. It moves "
        "the machine, so it was greyed until the latch was armed. With the tool jogged "
        "over the stock's corner, the pad's XYZ zero here makes that the work zero, and "
        "the drawn path moves with it.",
        blank=CHANGING,
    )

    # 6. ▶ Cut: the cut streams, the operation named; Pause and Cancel while it runs.
    page.once("dialog", lambda d: d.accept())
    card.locator("#print-start").click()
    progress = card.locator("#print-progress")
    expect(progress).to_contain_text(re.compile(r"op \d/4 pass \d/\d: "), timeout=10000)
    # Pause and Cancel at once, before any poll has said the cut runs: the page knows it.
    expect(card.locator("#print-pause")).to_be_enabled(timeout=1000)
    expect(card.locator("#print-cancel")).to_be_enabled(timeout=1000)
    expect(card.locator("#print-resume")).to_be_hidden()
    expect(card.locator("#print-start")).to_be_disabled()
    expect(machine.locator("#c-state")).to_have_text("running", timeout=WITHIN_A_POLL)
    story.shows(
        "▶ Cut streams it: Pause and Cancel while it runs, the operation named",
        "▶ Cut asks first, then streams the file one line per ok. The progress line names "
        "the operation and the pass the cut is in, and the badge in the world says the "
        "cut. Pause and Cancel are there while it runs. ▶ Cut waits, disabled, until it "
        "ends.",
        blank=(*CHANGING, *LIVE),
    )

    # 7. Pause: a feed hold, and Resume in Pause's place.
    card.locator("#print-pause").click()
    expect(progress).to_contain_text("paused", timeout=5000)
    expect(machine.locator("#c-state-s")).to_contain_text("Hold", timeout=WITHIN_A_POLL)
    expect(card.locator("#print-resume")).to_be_visible()
    expect(card.locator("#print-pause")).to_be_hidden()
    story.shows(
        "Pause holds the controller: Resume takes Pause's place",
        "Pause is GRBL's feed hold. The controller stops where it is and nothing more is "
        "fed. The state card says Hold, and Resume stands where Pause did.",
        blank=(*CHANGING, *LIVE),
    )

    # 8. Resume, then Cancel pressed twice: the cut ends, and the card is at rest.
    card.locator("#print-resume").click()
    expect(progress).to_contain_text("running", timeout=10000)
    expect(card.locator("#print-pause")).to_be_visible()
    card.locator("#print-cancel").click()
    expect(page.locator("#status")).to_contain_text("press again to abort the cut", timeout=5000)
    card.locator("#print-cancel").click()
    expect(progress).to_contain_text("cancelled", timeout=20000)
    expect(machine.locator("#c-state")).to_have_text("idle", timeout=WITHIN_A_POLL)
    expect(card.locator("#print-pause")).to_be_hidden()
    expect(card.locator("#print-cancel")).to_be_hidden()
    expect(card.locator("#print-start")).to_be_enabled()
    expect(card.locator("#print-history")).to_contain_text("cut · router_coupon-cnc_router.nc")
    story.shows(
        "Cancel, pressed twice: the cut ends, and the card is at rest with its history",
        "Cancel asks to be pressed again, then holds and resets the controller. The queue "
        "empties and the spindle is off. The progress line says cancelled, and the job is "
        "in the card's history and in Site's Jobs. ▶ Cut is offered again, with the file "
        "still chosen.",
        blank=(*CHANGING, *LIVE),
    )
    assert errors == []


# --- walkthrough page 56: the router calibrated by its 😮, as Calibrate a router goes ---

# The Feedback window's pieces and drawers are named by when they were made and filed;
# its piece's drop-down, a moment in a control, is blanked whole.
FEEDBACK = ".panel[data-panel='part-feedback']"
# Once a cut has ended nothing streams: the status line's percentages are a measurement's.
AT_REST = tuple(b for b in CHANGING if b != ("#status", STREAMED))
# The 12 mm face, as the tiles box writes what every tile is cut at.
FACE_12 = journeys.FACE_12


@pytest.mark.e2e
def test_the_router_calibrated_by_its_face_from_makes_to_the_allowance_kept(
    page: Page, start_server, tmp_path_factory, walkthrough
):
    """Walkthrough page 56, the tour's Calibrate a router a stage at a time: the 😮 under
    makes, its toolpath written and saying what to measure, control armed, the work zeroed
    and the cut run to its end, its drawer opened in Part › Feedback at the end, its three
    sizes typed and kept, and the next toolpath taking the allowance. On a server of its
    own, so the router keeps no allowance before it."""
    url = _router_server(start_server, tmp_path_factory)
    story = walkthrough(
        ordinal="56",
        slug="a-router-calibrated-by-a-face",
        title="A router calibrated by a face",
        intro=(
            "The router's calibration piece, a 😮 (`parts/router_emoji`), goes from makes to "
            "the allowance kept, as the tour's *Calibrate a router* goes. It is chosen in "
            "the Cut window and laid as four tiles. Its toolpath is written and says what "
            "to measure. It is cut, and its drawer opens in its cabinet at the cut's end. "
            "The spacing between its tiles is measured across and up, which says how far X "
            "and Y moved. Tile a's eye, mouth and face are measured across, and the next "
            "toolpath takes the tool's allowance they give. On the rotary a 12 mm badge is "
            "tiled round the bar, and the spacing round it says how far A turned. "
            "[docs/cam.md](../docs/cam.md#the-spacing-between-tiles) is the reference. "
            "[Page 20](20-a-part-through-the-router.md) measures one 😮 in this process, "
            "and [page 24](24-a-cut-from-the-card.md) goes round the Cut card on the coupon."
        ),
        runtime=(
            "It drives a real browser against a real server of its own. The router is the "
            "simulated GRBL controller on a fake port, pinned to cnc_router's controller as "
            "the garage's real one is. Its moves take a twentieth of real time. It cuts "
            "exactly its tool's diameter, so the sizes typed are made up, as a real tool's "
            "might read. Nothing opens a real port. The real router is section I of "
            "[governance/qm/project/bench-checklist.md](../governance/qm/project/bench-checklist.md)."
        ),
        does_not_show=[
            "**A real piece.** The simulated router cuts nothing, and the sizes typed are "
            "made up for a tool cutting about 0.14 mm wider than its diameter. The bench "
            "checklist's section I is the 😮 cut from stock and read with calipers.",
            "**A setting changed.** What the spacings say of X, Y and A is said with the "
            "controller's setting that would correct each, `$100`, `$101` and `$103`, and "
            "nothing here changes one.",
            "**The rotary's faces cut and read.** The page writes the rotary's toolpath and "
            "measures it over the API with a reading made up for a rotary turning 1% far. "
            "It is not cut here.",
            "**A measurement refused.** A size more than 5% off what was designed is "
            "refused and nothing is kept. [Page 20](20-a-part-through-the-router.md) "
            "shows it.",
            "**What changes on every run.** Moments, the lines streamed and the tool's "
            "position are blanked in the pictures.",
        ],
        browser_suite_only=True,
    )
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    blank = (*CHANGING, *moments(FEEDBACK), f"{FEEDBACK} #feedback-piece")
    still = (*AT_REST, *moments(FEEDBACK), f"{FEEDBACK} #feedback-piece", *LIVE)
    open_garage(page, url, settle=False)
    wears(page, "cnc_router")
    _select(page, "cnc_router")
    page.locator(".device-section .dev-open").click()
    windows.machine_ready(page, "router", by_hand=True)
    machine = windows.machine(page)
    card = machine.locator("#print-card")

    # 1. Choose: the 😮 under makes, a part the router makes that no piece of the garage is.
    card.locator("#print-part").select_option("router_emoji")
    expect(card.locator("#print-slice")).to_have_text("Toolpath")
    expect(card.locator("#print-slice")).to_be_visible()
    story.shows(
        "router_emoji, the 😮, under makes in the router's Cut window",
        "Open cnc_router's Machine from its Device line, and choose router_emoji under "
        "makes in its Cut window. The router makes this part, though no piece of the "
        "garage stands for it. Its face is cut around from outside, and its two eyes and "
        "its mouth are bored, each a circle calipers read across. Toolpath is there, since "
        "the part says how it is cut.",
        blank=blank,
    )

    # 2. Tiles: four faces in one file, a known distance apart each way.
    card.locator("#print-tile-columns").fill("2")
    card.locator("#print-tile-rows").fill("2")
    card.locator("#print-tile-rows").press("Tab")
    expect(card.locator("#print-tile-said")).to_have_text(
        "4 tiles in one file, lettered a on, front row first"
    )
    story.shows(
        "Tiles, 2 by 2: four faces in one file",
        "Set tiles to 2 by 2 in the Cut window. Toolpath will lay the 😮 four times on one "
        "piece of stock, 84 mm from one to the next along X and along Y. The faces are "
        "alike. What is measured between two of them is how far the router moved, "
        "whatever its tool's width, since the tool cuts both the same.",
        blank=blank,
    )

    # 3. Toolpath: the cut written and drawn, and what to measure said, in the status line
    # and in the card.
    card.locator("#print-slice").click()
    expect(page.locator("#status")).to_contain_text(
        "▶ Cut cuts it. Then measure across and up between its tiles, and its eye, mouth "
        "and face across, under measured in Part › Feedback.",
        timeout=15000,
    )
    said = card.locator("#print-slice-said")
    expect(said).to_contain_text("tiled 2 by 2, 4 mm apart: 4 alike")
    expect(said).to_contain_text("across: from tile a to tile b along X")
    expect(said).to_contain_text(
        "eye: the hole across, 10 mm; mouth: the hole across, 20 mm; face: the disc across, 60 mm"
    )
    assert "tool_allowance" not in said.inner_text()
    windows.machine_ready(page, "router", by_hand=True)
    expect(card.locator("#print-preview-said")).to_contain_text("all of it", timeout=10000)
    to_measure = said.locator(".declared", has_text="measure")
    expect(to_measure).to_have_count(1)
    to_measure.scroll_into_view_if_needed()
    story.shows(
        "Toolpath writes the four faces, draws them, and says what to measure",
        "Toolpath writes the four faces as one cut, then keeps and chooses it. The path "
        "is drawn on the table, tile a at the front left. The card's tiles row says how "
        "it was tiled. Its measure row says what to measure once it is cut: across, from "
        "tile a to tile b, and up, from tile a to tile c, each from an edge of a cut to "
        "the same edge on the other tile; then an eye, the mouth and the face of tile a "
        "across. No tool_allowance is in the card, since the router keeps none yet.",
        blank=blank,
    )

    # 4. Cut: armed, the work zeroed where the tool stands, ▶ Cut run to its end; at the
    # end the piece's drawer opens in Part › Feedback.
    machine.locator("#ctl").check()
    expect(page.locator("#control")).to_be_visible(timeout=5000)
    at = httpx.get(f"{url}/firmware/printers/status", params={"port": ROUTER}, timeout=15.0).json()
    dx, dy, dz = (
        want - at["position"][axis] for axis, want in zip("xyz", (-200, -300, -40), strict=True)
    )
    jogged = httpx.post(
        f"{url}/firmware/printers/command",
        json={"port": ROUTER, "command": f"$J=G91 G21 X{dx:.3f} Y{dy:.3f} Z{dz:.3f} F4000"},
        timeout=15.0,
    )
    assert jogged.status_code == 200 and jogged.json()["lines"] == ["ok"], jogged.text
    expect(machine.locator("#c-pos-s")).to_contain_text(
        "machine X-200.0 Y-300.0 Z-40.00", timeout=4 * WITHIN_A_POLL
    )
    page.locator("#control button[data-cmd='G10 L20 P1 X0 Y0 Z0']").click()
    expect(machine.locator("#c-pos")).to_contain_text("X0.0 Y0.0 Z0.00", timeout=WITHIN_A_POLL)
    page.once("dialog", lambda d: d.accept())
    card.locator("#print-start").click()
    expect(card.locator("#print-progress")).to_contain_text("done", timeout=240000)
    expect(card.locator("#print-history")).to_contain_text("cut · router_emoji-cnc_router.nc")
    feedback = windows.panel(page, "part-feedback")
    expect(feedback.locator("#feedback-title")).to_have_text(
        "Feedback · router_emoji", timeout=15000
    )
    field = feedback.locator("#feedback-measure")
    measure_said = feedback.locator("#feedback-measure-said")
    expect(measure_said).to_have_text(
        "of across 84 × up 84 × eye 10 × mouth 20 × face 60 mm designed", timeout=10000
    )
    expect(field).to_have_attribute("placeholder", "across × up × eye × mouth × face mm")
    drawers = httpx.get(f"{url}/cabinet/router_emoji", timeout=15.0).json()["drawers"]
    assert len(drawers) == 1 and drawers[0]["job"], drawers
    feedback.locator("#feedback-measure-row").scroll_into_view_if_needed()
    story.shows(
        "Armed, zeroed, ▶ Cut: at the cut's end its drawer opens in Part › Feedback",
        "Arm ⚙ Control, jog the tool over the stock's front-left corner and press the "
        "pad's XYZ zero here. ▶ Cut asks first, then streams the cut to the end. The job "
        "is done and in the card's history. The piece's drawer opens in its cabinet in "
        "Part › Feedback, and its measured row names what to type, in order, and what was "
        "designed: the two spacings first, then tile a's three sizes.",
        blank=still,
    )

    # 5. Measure: the two spacings and tile a's three sizes typed, as calipers read a tool
    # cutting a little wide on a router whose X moves a little far, and kept.
    field.fill("84.1 × 83.9 × 10.12 × 20.14 × 59.84")
    feedback.locator("#feedback-keep").click()
    status = page.locator("#status")
    expect(status).to_contain_text(
        "router_emoji measured across +0.10, up -0.10, eye +0.12, mouth +0.14, face -0.16 mm "
        "against what was designed; scale -0.04%, the steps per millimetre's, not applied",
        timeout=10000,
    )
    expect(status).to_contain_text(
        "X moved +0.12% of what it was told: its $100 times 0.9988 corrects it, not applied; "
        "Y moved -0.12% of what it was told: its $101 times 1.0012 corrects it, not applied; "
        "tool_allowance +0.000 -> +0.136 mm: filed in router_emoji's drawer, and kept for "
        "cnc_router"
    )
    expect(measure_said).to_contain_text("cnc_router's tool +0.136 mm")
    expect(feedback.locator("#feedback-filed li")).to_contain_text("measured (tool_allowance)")
    feedback.locator("#feedback-measure-row").scroll_into_view_if_needed()
    story.shows(
        "The spacings and tile a's eye, mouth and face measured, and kept",
        "Type the five numbers under measured as calipers read them, and press Keep. Each "
        "is checked against what was designed. The spacings are the axes': X moved a "
        "little far and Y a little short, each said with the controller's setting that "
        "would correct it. Nothing is sent to the controller. Tile a's holes came out big "
        "and its face small by about the same, which is the tool's: its allowance is kept "
        "for cnc_router and its 6 mm tool, and the measurement is filed in the piece's "
        "drawer.",
        blank=still,
    )

    # 6. Kept: the next toolpath makes its offsets with it, and says where it came from.
    card.locator("#print-slice").click()
    expect(said).to_contain_text("tool_allowance +0.136 measured", timeout=10000)
    kept = httpx.get(
        f"{url}/cam/corrections", params={"site": "garage", "router": "cnc_router"}, timeout=15.0
    ).json()["correction"]
    assert (kept["value"], kept["tool"], len(kept["measurements"])) == (0.136, 6.0, 1)
    assert kept["measurements"][0]["axes"] == {"X": 0.00119, "Y": -0.00119}
    said.locator("div", has_text=re.compile(r"^tool_allowance")).last.scroll_into_view_if_needed()
    story.shows(
        "Toolpath again takes the allowance: tool_allowance, measured",
        "Toolpath, pressed again, writes the four faces with the tool as wide as it cuts. "
        "The card says tool_allowance +0.136, its origin measured, and each face's path "
        "stands a little further out. Every later toolpath for cnc_router with a 6 mm "
        "tool takes it. What the spacings said of X and Y is kept with the measurement.",
        blank=still,
    )

    # 7. Rotary: with the rotary and a 1 mm end mill fitted, the 12 mm face tiled four
    # along the stock and three round it, wrapped; what is measured says X and A.
    for slot, filling in (
        ("rotary", {"fitted": True}),
        ("tool", {"diameter": 1, "flutes": 2, "length": 6}),
    ):
        httpx.put(
            f"{url}/sites/garage/nodes/cnc_router/slots/{slot}",
            json={"filling": filling},
            timeout=15.0,
        ).raise_for_status()
    open_garage(page, url, settle=False)
    wears(page, "cnc_router")
    _select(page, "cnc_router")
    page.locator(".device-section .dev-open").click()
    windows.machine_ready(page, "router", by_hand=True)
    machine = windows.machine(page)
    card = machine.locator("#print-card")
    card.locator("#print-part").select_option("badge")
    card.locator("#print-tile-columns").fill("4")
    card.locator("#print-tile-rows").fill("3")
    card.locator("#print-tile-vary").fill(FACE_12)
    card.locator("#print-tile-vary").press("Tab")
    expect(card.locator("#print-rotary-row")).to_be_visible(timeout=5000)
    card.locator("#print-rotary").select_option("wrap")
    card.locator("#print-rotary-size").fill("0.3")
    card.locator("#print-slice").click()
    expect(page.locator("#status")).to_contain_text(
        "Then measure across, round and stock between its tiles, under measured in "
        "Part › Feedback.",
        timeout=15000,
    )
    said = card.locator("#print-slice-said")
    expect(said).to_contain_text("tiled 4 by 3, 4 mm apart, every tile diameter 12, tool 1")
    expect(said).to_contain_text("26 mm round stock 40 mm across is 24.207 mm straight")
    record = httpx.get(f"{url}/cam/cuts", timeout=15.0).json()[0]
    assert record["stock"]["kind"] == "round" and record["operations"][0]["cut"]
    assert [f["name"] for f in record["features"]] == ["across", "round", "stock"]
    # A turning 1% far, read straight across on stock that is 40 mm: it is said, with $103.
    read = round(40 * math.sin(26 / 40 * 1.01), 2)
    measured = httpx.post(
        f"{url}/cam/cuts/{record['file_id']}/measured",
        json={"sizes": {"across": 26.0, "round": read, "stock": 40.0}},
        timeout=15.0,
    )
    assert measured.status_code == 200, measured.text
    axes = measured.json()["correction"]["measurements"][-1]["axes"]
    assert axes["X"] == 0 and abs(axes["A"] - 0.01) < 5e-4, axes
    to_measure = said.locator(".declared", has_text="measure")
    to_measure.scroll_into_view_if_needed()
    story.shows(
        "On the rotary: the 12 mm face, four along the stock and three round it",
        "With the rotary and a 1 mm end mill fitted, name badge under makes, set tiles "
        "to 4 by 3 and write the 12 mm face in the tiles box as what every tile is cut "
        f"at (`{FACE_12}`). Choose wrapped in the rotary row. Toolpath engraves twelve "
        "faces round the 40 mm bar the rotary holds. Its measure row names across, along "
        "the stock, which is X; round, from tile a to the tile a row round from it, "
        "straight across with calipers; and the stock across. 26 mm round the bar is "
        "24.21 mm straight. A reading a little long there is A turning far, said with "
        "its `$103`. Nothing is sent to the controller.",
        blank=blank,
    )
    assert errors == [], errors


def _words(text: str) -> str:
    """A line with its moment blanked, so the page's words hold from run to run."""
    return re.sub(doc_capture.MOMENT, "<moment>", text)


@pytest.mark.e2e
def test_the_router_s_machine_has_a_router_s_cards_and_pad(page: Page, url: str):
    """The badge says the router's state; its Machine is a router's: $I, the controller's
    word, both positions, the spindle, the pins, and no hotend, bed or Slice. Armed, the
    pad has the router's groups; Home sends $H, a jog $J=, the spindle M3 S; E-STOP is the
    soft reset, which answers with the banner and disarms the router, its pad gone; a
    printer's line typed is refused."""
    open_garage(page, url, settle=False)
    wears(page, "cnc_router")
    badge = page.locator(".world-badge[data-path='cnc_router']")
    expect(badge).to_contain_text("🪚")
    expect(badge).to_contain_text("idle", timeout=WITHIN_A_POLL)
    _select(page, "cnc_router")
    page.locator(".device-section .dev-open").click()
    windows.machine_ready(page, "router")
    machine = windows.machine(page)
    expect(machine.locator("#ident")).to_contain_text("Grbl 1.3a")
    expect(machine.locator("#identify")).to_have_text("$I")
    expect(machine.locator("#c-state")).to_have_text("idle", timeout=WITHIN_A_POLL)
    expect(machine.locator("#c-state-s")).to_contain_text("Idle")
    expect(machine.locator("#c-pos")).to_contain_text("X-200.0 Y-300.0 Z-40.00")
    expect(machine.locator("#c-pos-s")).to_contain_text("from the work zero · machine X-200.0")
    expect(machine.locator("#c-spindle")).to_have_text("off")
    expect(machine.locator("#c-pins")).to_contain_text("none")
    expect(machine.locator("#print-title")).to_have_text("Cut from here")
    expect(machine.locator("#print-start")).to_have_text("▶ Cut")
    # The Level card is a router's too, as its Table map (test_router_table_map.py).
    for printers_own in ("#c-hot", "#c-bed", "#level-read", "#chart"):
        expect(machine.locator(printers_own)).to_be_hidden()
    # Where a printer's card has Slice, a router's has Toolpath (docs/cam.md).
    expect(machine.locator("#print-slice")).to_have_text("Toolpath")
    # The queries offered are the dialect's.
    codes = page.evaluate(
        "() => [...document.querySelectorAll('#qcodes option')].map((o) => o.value)"
    )
    assert "$$" in codes and "M503" not in codes

    # Armed: the pad, with the router's groups and none of the printer's.
    machine.locator("#ctl").check()
    pad = page.locator("#control")
    expect(pad).to_be_visible(timeout=5000)
    expect(pad.locator("#ctl-can")).to_have_text("turn and move")
    expect(pad.locator("button[data-cmd='HOME']")).to_be_visible()
    expect(pad.locator("button[data-cmd='$X']")).to_be_visible()
    expect(pad.locator("button[data-cmd='M3 S{r-rpm}']")).to_be_visible()
    expect(pad.locator("button[data-cmd='G38.2 Z-{r-probe} F100']")).to_be_visible()
    expect(pad.locator("button[data-cmd='M104 S{h-hot}']")).to_be_hidden()
    expect(pad.locator("button[data-cmd='M24']")).to_be_hidden()
    pad.locator("button[data-cmd='HOME']").click()
    expect(_log(page)).to_contain_text("> $H", timeout=5000)
    pad.locator("button[data-cmd='M3 S{r-rpm}']").click()
    expect(_log(page)).to_contain_text("> M3 S12000", timeout=5000)
    expect(machine.locator("#c-spindle")).to_have_text("12000 rpm", timeout=WITHIN_A_POLL)
    pad.locator("button[data-jog='X-']").click()
    expect(_log(page)).to_contain_text(re.compile(r"> \$J=G91 G21 X-10 F\d+"), timeout=5000)
    expect(machine.locator("#c-pos")).to_contain_text(
        "X-13.0", timeout=WITHIN_A_POLL
    )  # homed to -3, then 10 back
    pad.locator("button[data-cmd='M5']").click()
    expect(machine.locator("#c-spindle")).to_have_text("off", timeout=WITHIN_A_POLL)

    # A printer's query is refused in the dialect's words; the stop is the soft reset.
    machine.locator("#q").fill("M503")
    machine.locator("#q").press("Enter")
    expect(page.locator("#status")).to_contain_text("M503", timeout=5000)
    expect(page.locator("#status")).to_have_class(re.compile(r"\berror\b"))
    machine.locator("#estop").click()
    expect(page.locator("#status")).to_contain_text("E-STOP (RESET) sent to", timeout=5000)
    expect(page.locator("#status")).to_contain_text("control is disarmed")
    expect(_log(page)).to_contain_text("> RESET", timeout=5000)
    expect(_log(page)).to_contain_text("Grbl 1.3a ['$' for help]")
    expect(_log(page)).to_contain_text("control disarmed by the stop")
    expect(pad).to_be_hidden(timeout=5000)
    expect(windows.tab(page, "control")).to_have_count(0)
    expect(machine.locator("#c-state")).to_have_text("idle", timeout=WITHIN_A_POLL)


@pytest.mark.e2e
def test_a_router_armed_with_no_machine_open_says_so_on_its_badge_and_its_row(page: Page, url: str):
    """Armed with its Machine not open -- by the deck's two long presses, or here the
    latch's own route, which they arm -- the router's badge in the world and its row in
    Site say it is armed and the time it has left; disarmed, they say it no more."""
    open_garage(page, url, settle=False)
    wears(page, "cnc_router")
    badge = page.locator(".world-badge[data-path='cnc_router']")
    row = page.locator("#contents-list .contents-item[data-path='cnc_router'] .dev-badge")
    expect(badge).to_contain_text("idle", timeout=WITHIN_A_POLL)
    expect(badge).not_to_contain_text("armed")
    httpx.post(
        f"{url}/firmware/printers/control", json={"port": ROUTER, "armed": True}, timeout=15.0
    ).raise_for_status()
    expect(badge).to_contain_text(re.compile(r"🔓 armed [45]:\d\d"), timeout=5000)
    expect(badge).to_have_class(re.compile(r"\barmed\b"))
    expect(row).to_have_text(re.compile(r"^🪚 🔓 armed [45]:\d\d$"))
    expect(row).to_have_class(re.compile(r"\barmed\b"))
    # The time left counts down between the asks.
    left = re.search(r"armed (\d:\d\d)", row.inner_text()).group(1)
    expect(row).not_to_have_text(re.compile(f"armed {left}$"), timeout=3000)
    expect(windows.tab(page, "machine")).to_have_count(0)
    httpx.post(
        f"{url}/firmware/printers/control", json={"port": ROUTER, "armed": False}, timeout=15.0
    ).raise_for_status()
    expect(badge).not_to_contain_text("armed", timeout=5000)
    expect(badge).not_to_have_class(re.compile(r"\barmed\b"))
    expect(row).not_to_have_class(re.compile(r"\barmed\b"))


@pytest.mark.e2e
def test_each_axis_of_the_router_homes_alone_and_only_while_armed(page: Page, url: str):
    """Home X, Home Y and Home Z each send `$HX`, `$HY` or `$HZ` and no other line, and
    only that axis goes back to its switch; disarmed, the pad is not there and the
    controller is refused the line."""
    open_garage(page, url, settle=False)
    wears(page, "cnc_router")
    _select(page, "cnc_router")
    page.locator(".device-section .dev-open").click()
    windows.machine_ready(page, "router")
    machine = windows.machine(page)
    expect(page.locator("#control")).to_be_hidden()
    refused = page.request.post(
        f"{url}/firmware/printers/command", data={"port": ROUTER, "command": "$HX"}
    )
    assert refused.status == 409

    machine.locator("#ctl").check()
    pad = page.locator("#control")
    expect(pad).to_be_visible(timeout=5000)

    def machine_position() -> dict:
        return {a: float(v) for a, v in re.findall(r"([XYZ])\s*(-?\d+(?:\.\d+)?)", _where(machine))}

    def sent() -> list:
        return [t for t in _log(page).locator(".tx.control").all_inner_texts()]

    # All three home, then each axis is pulled 10 mm off its switch, so each home that
    # follows has somewhere to come back from.
    pad.locator("button[data-cmd='HOME']").click()
    expect(machine.locator("#c-pos-s")).to_contain_text("X-3.0", timeout=WITHIN_A_POLL)
    pad.locator("button[data-step='10']").click()
    for jog in ("X-", "Y-", "Z-"):
        pad.locator(f"button[data-jog='{jog}']").click()
        expect(_log(page)).to_contain_text(re.compile(rf"> \$J=G91 G21 {jog[0]}-10"), timeout=5000)
    expect(machine.locator("#c-pos-s")).to_contain_text("Z-13.0", timeout=WITHIN_A_POLL)
    assert machine_position() == {"X": -13.0, "Y": -13.0, "Z": -13.0}

    expect_at = {"X": {"X": -3.0, "Y": -13.0, "Z": -13.0}, "Y": {"X": -3.0, "Y": -3.0, "Z": -13.0}}
    expect_at["Z"] = {"X": -3.0, "Y": -3.0, "Z": -3.0}
    for axis in "XYZ":
        before = len(sent())
        home = pad.locator(f"button[data-cmd='HOME-{axis}']")
        expect(home).to_have_attribute(
            "title",
            re.compile(
                rf"^Home {axis} alone \(\$H{axis}\): the other axes stay where they stand\. "
                r"Moves the machine: control must be armed · ⌗\d+$"
            ),
        )
        home.click()
        expect(_log(page)).to_contain_text(f"> $H{axis}", timeout=5000)
        expect(machine.locator("#c-pos-s")).to_contain_text(f"{axis}-3.0", timeout=WITHIN_A_POLL)
        assert machine_position() == expect_at[axis], axis
        assert sent()[before:] == [f"> $H{axis}"], (axis, sent()[before:])
    pad.locator("#ctl-disarm").click()
    expect(pad).to_be_hidden(timeout=3000)


def _where(machine) -> str:
    """The machine position the card shows, as text."""
    return machine.locator("#c-pos-s").inner_text()


@pytest.mark.e2e
def test_a_cut_from_here_streams_pauses_and_is_a_job(page: Page, url: str):
    """A CAM post's file kept and cut: the controller holds when paused and runs again
    when resumed, the badge says the cut, and the job is listed as a cut of the router."""
    open_garage(page, url, settle=False)
    wears(page, "cnc_router")
    _select(page, "cnc_router")
    page.locator(".device-section .dev-open").click()
    windows.machine_ready(page, "router")
    machine = windows.machine(page)
    machine.locator("#ctl").check()
    expect(page.locator("#control")).to_be_visible(timeout=5000)
    # Twenty dwells of two seconds at a fifth of real time: a cut of some ten seconds
    # on the controller, long enough to be seen running, held and resumed.
    text = (
        "G21 G90\nM3 S10000\n"
        + "".join(f"G1 X-{5 * i} Y-{5 * i} F600\nG4 P2\n" for i in range(1, 21))
        + "M5\nM30\n"
    )
    machine.locator("#print-file").set_input_files(
        {"name": "pocket.nc", "mimeType": "text/plain", "buffer": text.encode()}
    )
    expect(machine.locator("#print-pick option").first).to_contain_text("pocket.nc", timeout=5000)
    page.once("dialog", lambda d: d.accept())
    machine.locator("#print-start").click()
    expect(machine.locator("#print-progress")).to_contain_text("pocket.nc · running", timeout=5000)
    # A poll mid-cut lands in the badge: the router's state is the job's word, and the cut.
    page.evaluate(f"() => window.fractalViewer.pollNow('{ROUTER}')")
    expect(page.locator(".world-badge[data-path='cnc_router']")).to_contain_text(
        "cut", timeout=WITHIN_A_POLL
    )
    expect(page.locator(".world-badge[data-path='cnc_router']")).to_contain_text("running")
    machine.locator("#print-pause").click()
    expect(machine.locator("#print-progress")).to_contain_text("paused", timeout=5000)
    expect(machine.locator("#c-state-s")).to_contain_text("Hold", timeout=WITHIN_A_POLL)
    machine.locator("#print-resume").click()
    expect(machine.locator("#print-progress")).to_contain_text(
        re.compile(r"· done ·"), timeout=20000
    )
    expect(machine.locator("#print-history")).to_contain_text("cut · pocket.nc")
    expect(machine.locator("#print-history")).to_contain_text("done")
    jobs = httpx.get(f"{url}/jobs", params={"machine": ROUTER, "kind": "cut"}, timeout=15.0).json()
    assert jobs and jobs[0]["machine"]["kind"] == "router" and jobs[0]["outcome"] == "done"
    expect(machine.locator("#c-state")).to_have_text("idle", timeout=WITHIN_A_POLL)


@pytest.mark.e2e
def test_toolpath_writes_the_coupon_s_cut_and_the_cut_names_its_operation(page: Page, url: str):
    """The router's Cut card has Toolpath where a printer's has Slice: the coupon on the
    table, chosen under makes, gets its toolpath written from the cuts it declares --
    kept, chosen and said, the holes bored to the tool -- and the cut, started after the
    work is zeroed where the tool stands, names the operation it is in. The part's ring
    offers the same."""
    from rings import labels as _labels
    from rings import open_on_row as _ring_on

    open_garage(page, url, settle=False)
    wears(page, "cnc_router")
    # On the coupon's ring, Toolpath, since a router is pinned in the garage.
    _ring_on(page, "router_coupon")
    assert "Toolpath" in _labels(page)
    page.keyboard.press("Escape")
    _select(page, "cnc_router")
    page.locator(".device-section .dev-open").click()
    windows.machine_ready(page, "router")
    machine = windows.machine(page)
    expect(machine.locator("#print-slice")).to_have_text("Toolpath")
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    machine.locator("#print-part").select_option("router_coupon")
    machine.locator("#print-slice").click()
    page.wait_for_timeout(1500)
    assert errors == [], errors
    expect(page.locator("#status")).to_contain_text("kept and chosen", timeout=5000)
    expect(machine.locator("#print-pick option").first).to_contain_text(
        "router_coupon-cnc_router.nc", timeout=5000
    )
    said = machine.locator("#print-slice-said")
    expect(said).to_contain_text("router_coupon toolpath for cnc_router")
    expect(said).to_contain_text("pocket 40 x 30 at 30,35, 4 deep · 2 passes")
    expect(said).to_contain_text(
        "hole 3 mm at 110,36.667 is smaller than the 6 mm tool: bored to the tool"
    )
    record = httpx.get(f"{url}/cam/cuts", timeout=15.0).json()[0]
    assert record["part"] == "router_coupon" and record["router"]["name"] == "cnc_router"
    # Armed, the work zeroed where the tool stands, then the cut: its progress line
    # names the operation, from the first pass of the pocket.
    machine.locator("#ctl").check()
    expect(page.locator("#control")).to_be_visible(timeout=5000)
    # The tool jogged over where a stock's corner would be touched off, from wherever an
    # earlier test left it: the cut's depth under it and the safe height over it, within
    # the travel. Then the pad's Zero makes it the work zero.
    at = httpx.get(f"{url}/firmware/printers/status", params={"port": ROUTER}, timeout=15.0).json()
    dx, dy, dz = (
        want - at["position"][axis] for axis, want in zip("xyz", (-200, -300, -40), strict=True)
    )
    jogged = httpx.post(
        f"{url}/firmware/printers/command",
        json={"port": ROUTER, "command": f"$J=G91 G21 X{dx:.3f} Y{dy:.3f} Z{dz:.3f} F4000"},
        timeout=15.0,
    )
    assert jogged.status_code == 200 and jogged.json()["lines"] == ["ok"], jogged.text
    expect(machine.locator("#c-pos-s")).to_contain_text(
        "machine X-200.0 Y-300.0 Z-40.00", timeout=4 * WITHIN_A_POLL
    )
    page.locator("#control button[data-cmd='G10 L20 P1 X0 Y0 Z0']").click()
    expect(_log(page)).to_contain_text("> G10 L20 P1 X0 Y0 Z0", timeout=5000)
    expect(machine.locator("#c-pos")).to_contain_text("X0.0 Y0.0 Z0.00", timeout=WITHIN_A_POLL)
    page.once("dialog", lambda d: d.accept())
    machine.locator("#print-start").click()
    # It names the operation it is in, and goes on past every depth to the last of them:
    # the outline, below the stock's top and within the travel. The lines go faster than
    # the polls that show them, so which pass a poll finds is not said here.
    progress = machine.locator("#print-progress")
    expect(progress).to_contain_text(re.compile(r"op \d/4 pass \d/\d: "), timeout=10000)
    expect(progress).to_contain_text(
        re.compile(r"op 4/4 pass \d/6: outline 120 x 80 at 10,10 to z -"), timeout=30000
    )
    machine.locator("#print-cancel").click()  # pressed twice: the first press asks
    expect(page.locator("#status")).to_contain_text("press again to abort the cut", timeout=5000)
    machine.locator("#print-cancel").click()
    expect(machine.locator("#print-progress")).to_contain_text("cancelled", timeout=20000)
    expect(machine.locator("#c-state")).to_have_text("idle", timeout=WITHIN_A_POLL)


@pytest.mark.e2e
def test_a_part_changed_in_its_editor_gets_its_toolpath_from_the_variant_drawn(
    page: Page, url: str
):
    """One turn of the design loop in the page: the coupon's holes are smaller than the
    tool and the toolpath says so; the hole's size typed in Part › Edit and applied, the
    Cut card's Toolpath writes the variant drawn, and has nothing to say."""
    from part_editing import edit, param

    open_garage(page, url, settle=False)
    wears(page, "cnc_router")
    edit(page, "router_coupon", view=False)
    box = param(page, "hole_diameter").locator(".param-number")
    box.fill("8")
    box.press("Tab")
    apply = page.locator("#apply-btn")
    expect(apply).to_be_enabled(timeout=10000)
    with page.expect_response(lambda r: "/draft/render" in r.url and r.ok, timeout=60000):
        apply.click()
    _select(page, "cnc_router")
    page.locator(".device-section .dev-open").click()
    windows.machine_ready(page, "router")
    machine = windows.machine(page)
    machine.locator("#print-part").select_option("router_coupon")
    machine.locator("#print-slice").click()
    said = machine.locator("#print-slice-said")
    expect(said).to_contain_text("(the variant", timeout=10000)
    expect(said).to_contain_text("hole 8 mm at 110,36.667")
    expect(said).not_to_contain_text("bored to the tool")
    record = httpx.get(f"{url}/cam/cuts", timeout=15.0).json()[0]
    assert record["variant"] and record["params"]["hole_diameter"] == 8
    assert record["messages"] == []


@pytest.mark.e2e
def test_the_page_says_a_router_in_a_router_s_words(page: Page, url: str):
    """What a printer's words would get wrong, on a router: its row and its badge say its
    state once, its facts call its volume its working area, a negative position never
    breaks inside a number, and its hour in the Workspace names the states it was in
    and the spindle, with no printer's words among them."""
    open_garage(page, url, settle=False)
    wears(page, "cnc_router")
    row = page.locator("#contents-list .contents-item[data-path='cnc_router']")
    expect(row).to_contain_text("🪚 idle", timeout=WITHIN_A_POLL)
    expect(row).not_to_contain_text("(structure)")
    badge = page.locator(".world-badge[data-path='cnc_router']")
    assert "idle · idle" not in badge.evaluate("(b) => b.textContent")
    _select(page, "cnc_router")
    facts = page.locator("#selected-body .prop-readonly:not(.picture-facts)")
    expect(facts).to_contain_text("Working area: 400 × 600 × 80 mm")
    expect(facts).not_to_contain_text("Build volume")
    page.locator(".device-section .dev-open").click()
    windows.machine_ready(page, "router")
    machine = windows.machine(page)
    windows.from_the_windows_menu(page, "machine-print")
    expect(windows.tab(page, "machine-print")).to_contain_text("Cut")
    windows.from_the_windows_menu(page, "machine-status")
    expect(machine.locator("#c-pos .nb")).to_have_count(3, timeout=WITHIN_A_POLL)
    windows.from_the_windows_menu(page, "working")
    space = page.locator(".working-space")
    hour = space.locator(".ws-hour[data-path='cnc_router']")
    expect(hour).to_be_visible(timeout=WITHIN_A_POLL)
    hour.click()
    legend = space.locator(".ws-legend")
    expect(legend).to_contain_text("idle", timeout=2 * WITHIN_A_POLL)
    expect(legend).to_contain_text("spindle")
    for printers_own in ("printing", "hotend", "bed"):
        expect(legend).not_to_contain_text(printers_own)


@pytest.mark.e2e
def test_a_printer_s_reading_under_the_router_s_port_is_never_laid_over_its_table(
    page: Page, url: str
):
    """The server lists the router no reading of a printer's; and the page, asking for
    the router's own maps and told a printer's reading anyway (the request answered as
    a server that listed readings by port name alone would), lays none over the
    router's table: a reading is laid over the kind of machine that took it."""
    every = httpx.get(f"{url}/firmware/printers/leveling", timeout=15.0).json()
    assert [r["id"] for r in every if r["port"] == ROUTER] == [A_PRINTER_S_READING["id"]]
    mine = httpx.get(f"{url}/firmware/printers/leveling", params={"port": ROUTER}, timeout=15.0)
    assert mine.json() == []
    asked = []

    def by_port_name(route):
        asked.append(route.request.url)
        route.fulfill(json=[A_PRINTER_S_READING])

    page.route(re.compile(r".*/firmware/printers/leveling\?port=.*ttyFAKE3.*"), by_port_name)
    open_garage(page, url)
    page.wait_for_function(
        "() => { const m = window.fractalViewer.marks['cnc_router']; return m && m.marks; }",
        timeout=15000,
    )
    page.evaluate(
        "() => { const v = window.fractalViewer; v.marks['cnc_router'].readingAt = 0;"
        " v.refreshReading('cnc_router');"
        " window.dispatchEvent(new CustomEvent('apothecary:mesh',"
        f" {{ detail: {json.dumps(A_PRINTER_S_READING)} }})); }}"
    )
    page.wait_for_timeout(1000)
    assert page.evaluate("() => window.fractalViewer.marks['cnc_router'].kind") == "router"
    assert page.evaluate("() => window.fractalViewer.marks['cnc_router'].marks.mesh()") is None
    # A router's marks ask, for the router's own table maps (test_router_table_map.py);
    # what they are answered here is a printer's, and is not theirs.
    assert asked and all("ttyFAKE3" in url for url in asked)


def _poll_at_rest(url: str) -> dict:
    """Polls until the router's moves are done and it reports itself idle."""
    for _ in range(60):
        st = httpx.get(f"{url}/firmware/printers/status", params={"port": ROUTER}, timeout=15.0)
        if st.json().get("machine_state") == "Idle":
            return st.json()
        time.sleep(0.25)
    raise AssertionError("the router never came to rest")


@pytest.mark.e2e
def test_the_router_is_drawn_as_its_pieces_and_they_ride_its_axes_as_it_moves(page: Page, url: str):
    """The router is drawn as what stands still and what moves -- the table, the X
    carriage, the Z slide -- and as its tool's mark moves toward each poll, each piece
    moves with it: the table along Y by what the work's Y under the tool is, the carriage
    along X, the Z slide along X and Z. The gantry never moves. A click on a moving piece
    is a click on the machine."""
    open_garage(page, url, settle=False)
    wears(page, "cnc_router")
    page.wait_for_function(
        "() => { const v = window.fractalViewer, m = v.meshByName['cnc_router'];"
        " return m && m.userData.kinematics && v.marks['cnc_router'] && v.marks['cnc_router'].marks; }",
        timeout=60000,
    )
    pieces = page.evaluate(
        "() => window.fractalViewer.meshByName['cnc_router'].children"
        ".filter((c) => c.name.startsWith('piece:')).map((c) => c.name)"
    )
    assert pieces == ["piece:table", "piece:x", "piece:z"], pieces
    # Its Machine open, polling: the world follows a machine through the page's polls.
    _select(page, "cnc_router")
    page.locator(".device-section .dev-open").click()
    windows.machine_ready(page, "router")
    httpx.post(
        f"{url}/firmware/printers/control", json={"port": ROUTER, "armed": True}, timeout=15.0
    ).raise_for_status()
    start = _poll_at_rest(url)["tool_position"]  # wherever the tests before left it
    read = (
        "() => { const v = window.fractalViewer, m = v.meshByName['cnc_router'];"
        " const at = (n) => { const p = m.getObjectByName(n).position; return [p.x, p.y, p.z]; };"
        " return { table: at('piece:table'), x: at('piece:x'), z: at('piece:z'),"
        " mark: v.marks['cnc_router'].marks.position() }; }"
    )
    page.wait_for_function(
        "(s) => { const p = window.fractalViewer.marks['cnc_router'].marks.position();"
        " return Math.abs(p.x - s.x) < 0.01 && Math.abs(p.y - s.y) < 0.01; }",
        arg=start,
        timeout=WITHIN_A_POLL,
    )
    before = page.evaluate(read)
    dx, dy = (-10, -25) if start["x"] >= 10 and start["y"] >= 25 else (10, 25)
    for line in (f"$J=G91 G21 X{dx} F1000", f"$J=G91 G21 Y{dy} F1000"):
        _command(url, line)
    _poll_at_rest(url)
    page.wait_for_function(
        "([x, y]) => { const p = window.fractalViewer.marks['cnc_router'].marks.position();"
        " return Math.abs(p.x - x) < 0.01 && Math.abs(p.y - y) < 0.01; }",
        arg=[start["x"] + dx, start["y"] + dy],
        timeout=WITHIN_A_POLL,
    )
    after = page.evaluate(read)
    moved = {
        k: [round(a - b, 2) for a, b in zip(after[k], before[k], strict=True)]
        for k in ("table", "x", "z")
    }
    # In the scene, X is X and the part's Y is -Z: the table moved along the part's Y by
    # minus the jog, the carriage and the slide along X by the jog, and nothing else.
    clamp = lambda v, lo, hi: min(hi, max(lo, v))  # noqa: E731 -- the part's range
    want_x = clamp(start["x"] + dx, 0, 400) - clamp(start["x"], 0, 400)
    want_y = clamp(start["y"] + dy, 0, 600) - clamp(start["y"], 0, 600)
    assert moved["table"] == pytest.approx([0, 0, want_y], abs=0.05), moved
    assert moved["x"] == pytest.approx([want_x, 0, 0], abs=0.05), moved
    assert moved["z"] == pytest.approx([want_x, 0, 0], abs=0.05), moved
    for line in (f"$J=G91 G21 X{-dx} F1000", f"$J=G91 G21 Y{-dy} F1000"):
        _command(url, line)
    _poll_at_rest(url)


def _command(url: str, line: str) -> None:
    httpx.post(
        f"{url}/firmware/printers/command", json={"port": ROUTER, "command": line}, timeout=15.0
    ).raise_for_status()


# Where the world draws the router now: its tool's mark, its table piece, and its wire
# box's middle in the site's frame, with the frame its marks stand in.
ROUTER_NOW = """() => {
    const v = window.fractalViewer, m = v.marks['cnc_router'], mesh = v.meshByName['cnc_router'];
    const box = v.buildVolumeMeshByName['cnc_router'], t = mesh.getObjectByName('piece:table').position;
    return { mark: m.marks.position(), known: m.marks.known(), frame: m.marks.frame,
             table: [t.x, t.y, t.z], box: v.siteAt(box.position), size: [box.scale.x, box.scale.y, box.scale.z] };
}"""


@pytest.mark.e2e
def test_the_world_follows_the_router_with_no_machine_open(page: Page, url: str):
    """No Machine open: the world polls the router it draws by a watcher of its own, so a
    jog sent from elsewhere moves the tool's mark, and the table with what rides it --
    its piece and the wire box of the working volume, by the same amount along Y. The box
    is the volume the controller says (its $130-$132), and the grid of the router stepped
    into lies on its table."""
    _poll_at_rest(url)  # a poll holds the link: the world opens none
    open_garage(page, url, settle=False)
    wears(page, "cnc_router")
    page.wait_for_function(
        "() => { const v = window.fractalViewer, m = v.marks['cnc_router'];"
        " return m && m.marks && m.marks.known() && m.marks.frame.volume_from === 'controller'"
        " && v.meshByName['cnc_router'].userData.kinematics; }",
        timeout=60000,
    )
    assert page.evaluate("() => window.fractalViewer.machine") is None
    watchers = page.evaluate(
        "(port) => [...window.fractalViewer.boards.board(port).watchers.keys()]"
        ".map((who) => who.world || 'another')",
        ROUTER,
    )
    assert watchers == [ROUTER], watchers
    httpx.post(
        f"{url}/firmware/printers/control", json={"port": ROUTER, "armed": True}, timeout=15.0
    ).raise_for_status()
    start = _poll_at_rest(url)["tool_position"]
    at = "(s) => { const p = window.fractalViewer.marks['cnc_router'].marks.position();"
    at += " return Math.abs(p.x - s.x) < 0.01 && Math.abs(p.y - s.y) < 0.01; }"
    page.wait_for_function(at, arg=start, timeout=WITHIN_A_POLL)
    before = page.evaluate(ROUTER_NOW)
    vx, vy, vz = before["frame"]["volume"]
    assert before["size"] == pytest.approx([vx, vz, vy]), before  # three.js's y is the site's z
    dx, dy = (-10, -25) if start["x"] >= 10 and start["y"] >= 25 else (10, 25)
    for line in (f"$J=G91 G21 X{dx} F1000", f"$J=G91 G21 Y{dy} F1000"):
        _command(url, line)
    _poll_at_rest(url)
    page.wait_for_function(
        at, arg={"x": start["x"] + dx, "y": start["y"] + dy}, timeout=WITHIN_A_POLL
    )
    after = page.evaluate(ROUTER_NOW)
    # The table carries Y: its piece and the box move together, minus the jog along the
    # site's Y (three.js's -z for the piece); along X neither moves.
    table_moved_y = -(after["table"][2] - before["table"][2])
    box_moved = [a - b for a, b in zip(after["box"], before["box"], strict=True)]
    assert box_moved == pytest.approx([0, table_moved_y, 0], abs=0.05), (before, after)
    assert table_moved_y == pytest.approx(-dy, abs=0.05), (before, after)

    page.evaluate("() => window.fractalViewer.zoomIn('cnc_router')")
    page.wait_for_function("() => window.fractalViewer.focusPath.join('.') === 'cnc_router'")
    grid = page.evaluate(
        "() => { const v = window.fractalViewer, g = v.gridHelper, f = v.marks['cnc_router'].marks.frame;"
        " return { path: g.userData.path, pitch: g.userData.pitch, z: v.siteAt(g.position)[2], bed: f.bed_z }; }"
    )
    assert grid["path"] == "cnc_router" and grid["pitch"] == 10, grid
    assert grid["z"] == pytest.approx(grid["bed"] + 0.3, abs=0.01), grid
    for line in (f"$J=G91 G21 X{-dx} F1000", f"$J=G91 G21 Y{-dy} F1000"):
        _command(url, line)
    _poll_at_rest(url)


@pytest.mark.e2e
def test_no_tool_is_drawn_while_a_poll_does_not_say_where_it_is_in_the_volume(page: Page, url: str):
    """A router's machine position is a place in its volume only by the way each axis
    homes, which the server reads from its controller's settings. A poll without that
    word (no tool_position) draws no tool, rather than one counted as if every axis homed
    to its maximum; the next poll that says it draws it again."""
    _poll_at_rest(url)  # a poll holds the link: the world opens none
    open_garage(page, url, settle=False)
    wears(page, "cnc_router")
    known = "() => { const m = window.fractalViewer.marks['cnc_router']; return m && m.marks && m.marks.known(); }"
    page.wait_for_function(known, timeout=60000)

    def without_its_place(route):
        answer = route.fetch()
        body = answer.json()
        body["tool_position"] = None
        route.fulfill(response=answer, json=body)

    page.route(re.compile(r".*/firmware/printers/status\?port=.*ttyFAKE3.*"), without_its_place)
    page.wait_for_function(f"() => !({known})()", timeout=WITHIN_A_POLL)
    assert not page.evaluate(
        "() => window.fractalViewer.marks['cnc_router'].marks.group.children[1].visible"
    )
    page.unroute(re.compile(r".*/firmware/printers/status\?port=.*ttyFAKE3.*"))
    page.wait_for_function(known, timeout=WITHIN_A_POLL)


# Last in the file: the allowance it keeps stays in this module's state folder, and every
# toolpath written for cnc_router after it takes it.
@pytest.mark.e2e
def test_the_emoji_cut_and_measured_is_fed_back_into_the_router_s_toolpaths(page: Page, url: str):
    """The router's calibration piece, a 😮, its toolpath written in the Cut window, which
    measures nothing. In Part › Feedback, opened from ⊞ Windows, the emoji's toolpath is
    a piece made elsewhere, among every part's: chosen, under measured it names what to
    measure, an eye, the mouth and the face, as designed. Its sizes typed and kept, the
    piece's drawer is opened and the measurement filed there, the tool's allowance kept for
    cnc_router, and its next toolpath takes it, saying so; that one measured too is filed
    in a drawer of its own."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    open_garage(page, url, settle=False)
    wears(page, "cnc_router")
    _select(page, "cnc_router")
    page.locator(".device-section .dev-open").click()
    windows.machine_ready(page, "router")
    machine = windows.machine(page)
    machine.locator("#print-part").select_option("router_emoji")
    machine.locator("#print-slice").click()
    expect(page.locator("#status")).to_contain_text("kept and chosen", timeout=10000)
    assert machine.locator("#print-measure").count() == 0
    first = machine.locator("#print-pick").input_value()
    windows.from_the_windows_menu(page, "part-feedback")
    feedback = windows.panel(page, "part-feedback")
    piece = feedback.locator("#feedback-piece")
    expect(piece.locator(f"option[value='file:{first}']")).to_have_count(1, timeout=10000)
    piece.select_option(f"file:{first}")
    expect(feedback.locator("#feedback-title")).to_have_text("Feedback · router_emoji")
    field, said = feedback.locator("#feedback-measure"), feedback.locator("#feedback-measure-said")
    expect(said).to_have_text("of eye 10 × mouth 20 × face 60 mm designed", timeout=10000)
    expect(field).to_have_attribute("placeholder", "eye × mouth × face mm")
    field.fill("10.12 × 20.14 × 59.84")
    feedback.locator("#feedback-keep").click()
    expect(page.locator("#status")).to_contain_text(
        "scale -0.04%, the steps per millimetre's, not applied; "
        "tool_allowance +0.000 -> +0.136 mm: filed in router_emoji's drawer, and kept for "
        "cnc_router",
        timeout=10000,
    )
    expect(said).to_contain_text("cnc_router's tool +0.136 mm")
    expect(feedback.locator("#feedback-filed li")).to_contain_text("measured (tool_allowance)")
    # The next toolpath makes its offsets with it, and says where it came from.
    machine.locator("#print-slice").click()
    expect(machine.locator("#print-slice-said")).to_contain_text(
        "tool_allowance +0.136 measured", timeout=10000
    )
    # Measured again from that one, the eye alone: a piece of its own, in a drawer of its own.
    second = machine.locator("#print-pick").input_value()
    assert second != first
    expect(piece.locator(f"option[value='file:{second}']")).to_have_count(1, timeout=10000)
    piece.select_option(f"file:{second}")
    field.fill("10.02")
    feedback.locator("#feedback-keep").click()
    expect(page.locator("#status")).to_contain_text(
        "tool_allowance +0.136 -> +0.156 mm: filed in router_emoji's drawer", timeout=10000
    )
    expect(said).to_contain_text("cnc_router's tool +0.156 mm")
    kept = httpx.get(
        f"{url}/cam/corrections", params={"site": "garage", "router": "cnc_router"}, timeout=15.0
    ).json()["correction"]
    assert kept["value"] == 0.156 and len(kept["measurements"]) == 2
    drawers = httpx.get(f"{url}/cabinet/router_emoji", timeout=15.0).json()["drawers"]
    assert sorted(d["file"]["file_id"] for d in drawers) == sorted([first, second])
    assert errors == [], errors
