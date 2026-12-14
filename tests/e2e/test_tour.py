"""The tour, as a person takes it: Tour in the header opens a box over the page, on the
first stage with no word on this build, a word said of an earlier one shown as that; the
journey Print a part chosen takes the page to its first stage -- the machine opened, the
piece chosen, the stage entered; ✓ Works keeps a person's word, under the name asked of
them once, and takes the page to the next stage, with what there is to try there; the See stage slices the piece where no file is kept, and its path is drawn;
✗ Off keeps what is off, and only with it; a view laid out moves the windows and not the
box; the ring's Panels › Windows › Tour cells do what its buttons do; a reload opens it
where it was, and starts no job on the way; a machine whose board is not connected is taken as the site plans it; a stage
that needs what only a person brings is entered, the box saying what it needs; and the
server gives back every word kept. Docked, the box is a window under the world, kept
there by a view and a reload, floated again by the ring, and its window's ✕ leaves the
journey. Walkthrough page 34 is what it writes.

Runs against a server of its own, with the simulated printer pinned to printer_1's
mainboard, the router's controller not pinned, and the scripted OrcaSlicer its slicer;
its state folder is this module's, so the feedback it keeps is its own, beside one word
left there as said of an earlier build.
"""

from __future__ import annotations

import json
import re

import httpx
import pytest
import windows
from boards import BOARD, DWELL, LAYERS, PRINTER
from doc_capture import MOMENT
from firmware_helpers import write_fake_arduino_cli
from garage import open_garage
from playwright.sync_api import expect
from rings import open_from_key, press
from simulated_process import still_folder
from slicer_helpers import write_fake_orcaslicer
from viewer_ready import settled

BOX = "#tour-pop"
NOTE = "the job's row is cut off at the window's foot"
BY = "Ada"
# A word kept before the server ran this commit.
EARLIER = {
    "stage": "design/choose",
    "verdict": "works",
    "note": "",
    "by": "Grace",
    "at": "2026-11-01T10:00:00+00:00",
    "commit": "0000000",
    "changed": False,
}
PLANNED = (
    "cnc_router's Machine opened. cnc_router is not connected, so what it makes is planned there."
)
NO_BOARD = (
    "esp32_blink's board is pinned to a board, but not connected: connect it, or ⟳ Rescan in "
    "its Device section"
)
# What changes on every run whatever the page does: the moments; and what changes with
# any stage added to a journey, how many the tour holds.
STAGES = r"(?<=\d/)\d+"
CHANGING = ((BOX, MOMENT), (BOX, STAGES), ("#status", MOMENT))
STEP_ON = "() => window.fractalViewer.journey?.step"


def _words(text: str) -> str:
    """What the box says, its moments and the count of stages left out, as its pictures
    blank them."""
    return re.sub(STAGES, "…", re.sub(MOMENT, "…", text))


@pytest.fixture(scope="module")
def state():
    return still_folder("tour-state")


@pytest.fixture(scope="module")
def url(start_server, state):
    # Every folder the Bench's card names is at a name of its own: nothing of a pytest temp's
    # run number is in a picture.
    kit = still_folder("tour-kit")
    orca = write_fake_orcaslicer(kit / "orca")
    (state / "tour").mkdir()
    (state / "tour" / "feedback.jsonl").write_text(json.dumps(EARLIER) + "\n", encoding="utf-8")
    url = start_server(
        {
            "APOTHECARY_STATE_DIR": str(state),
            "APOTHECARY_TOOLS_DIR": str(kit / "tools"),
            "APOTHECARY_CACHE_DIR": str(kit / "cache"),
            "ARDUINO_CLI": str(write_fake_arduino_cli(kit / "arduino-cli")),
            "APOTHECARY_SIMULATED_PRINTER": "idle",
            "APOTHECARY_ORCASLICER": str(orca),
            "FAKE_ORCA_LAYERS": LAYERS,
            "FAKE_ORCA_DWELL": DWELL,
        }
    )
    with httpx.Client(base_url=url, timeout=15.0) as http:
        http.post("/firmware/devices/identify", json={"port": PRINTER}).raise_for_status()
        http.put(
            f"/sites/garage/nodes/{BOARD}/device", json={"identity": PRINTER}
        ).raise_for_status()
    return url


def _feedback(url: str) -> dict:
    journeys = httpx.get(f"{url}/tour", timeout=15.0).json()["journeys"]
    return {s["id"]: s["feedback"] for j in journeys for s in j["stages"]}


def _taken_to(page, step: str) -> None:
    """The box done taking the page to ``step``, and the page's journey on it."""
    expect(page.locator(BOX)).not_to_have_class(re.compile(r"\bbusy\b"), timeout=60000)
    page.wait_for_function(f"(s) => ({STEP_ON})() === s", arg=step, timeout=15000)


def _off_the_buttons(page) -> None:
    """The mouse on the status line, so no button pressed last is drawn hovered in a
    picture: whether it is depends on when the picture is taken."""
    page.mouse.move(640, 700)


@pytest.mark.e2e
def test_the_tour_takes_the_page_to_each_stage_and_keeps_a_person_s_word(
    page, url, state, walkthrough
):
    story = walkthrough(
        ordinal="34",
        slug="the-tour",
        title="The tour",
        intro=(
            "The Tour box walks the page's journeys a stage at a time. Going to a stage "
            "takes the page there, and the stage is explored where it stands. One "
            "verdict is kept on the stage: ✓ Works, or ✗ Off with what is off. The box "
            "is the only place a journey is chosen and stepped. "
            "[docs/tour.md](../docs/tour.md) is the reference."
        ),
        runtime=(
            "It drives a real browser against a real server of its own. The server's "
            "printer is a simulation pinned to printer_1's mainboard. The router's "
            "controller is not pinned. The slicer is a script that answers as "
            "OrcaSlicer's command line does. The server's state folder is this test's, "
            "so the feedback it keeps is the test's own."
        ),
        does_not_show=[
            "**A stage armed or started.** Print's stage brings the Print window and "
            "Jobs forward. The tour does not arm control or start a print.",
            "**What changes on every run.** Moments are blanked in the pictures and left "
            "out of the words. So is the number of stages the tour holds, which changes "
            "when a stage is added to a journey.",
        ],
        browser_suite_only=True,
    )
    box = page.locator(BOX)
    did = box.locator(".tour-pop-did li")
    title = box.locator(".tour-pop-title")
    open_garage(page, url)

    # 1. Tour, in the header: the box over the page, on the first stage with no word on
    # this build, the page as it was. What was said of an earlier build is shown as that.
    expect(box).to_be_hidden()
    page.locator("#tour-pop-open").click()
    expect(box).to_be_visible()
    assert page.evaluate("() => document.querySelector('#tour-pop').matches(':popover-open')")
    # The earlier build's word counts, apart: no progress is lost to a deploy.
    expect(box.locator(".tour-pop-name")).to_have_text(re.compile(r"^1/\d+ · 1 earlier$"))
    expect(title).to_have_text("Design a part · 1. Choose")
    expect(box.locator(".tour-pop-put")).to_be_enabled()
    # On the first stage ‹ is greyed as every control of the page is, saying why.
    back = box.locator(".tour-pop-back")
    expect(back).to_be_disabled()
    expect(back).to_have_attribute("aria-disabled", "true")
    expect(back).to_have_attribute(
        "title",
        re.compile(r"^Disabled: this is the journey's first stage\. The stage before · ⌗\d+$"),
    )
    expect(back).to_have_css("opacity", "0.45")
    expect(box.locator(".tour-pop-feedback")).to_contain_text("✓ Works -- said by Grace ")
    expect(box.locator(".tour-pop-feedback")).to_contain_text(
        "of an earlier build (0000000): this stage waits for a word again"
    )
    expect(box.locator(".tour-pop-stages button").first).to_have_class(re.compile(r"\bearlier\b"))
    assert page.evaluate("() => window.fractalViewer.journey") is None
    assert page.evaluate("() => window.fractalViewer.machine") is None
    settled(page)
    story.shows(
        "Tour, in the header, opens a box over the page on the first stage",
        "Press Tour in the header. A box opens above the windows on the first stage with "
        "no verdict on this build. That stage is Design a part, at Choose. The head "
        "names the stage and counts the stages with a verdict. The drop-down holds the "
        "journeys in their order, and this journey's stages are under it. A verdict was "
        "given on this stage while the server ran an earlier commit. The box shows it as "
        "that, and the stage waits for a verdict again. Nothing in the page beneath has "
        "moved. ↻ beside the stage's words takes the page there.",
        shown=_words(box.locator(".tour-pop-feedback").inner_text()),
        blank=CHANGING,
    )

    # 2. Print a part chosen: the page taken to its first stage.
    journeys = httpx.get(f"{url}/tour", timeout=15.0).json()["journeys"]
    at = next(i for i, j in enumerate(journeys) if j["name"] == "Print a part")
    box.locator(".tour-pop-journeys").select_option(value=str(at))
    expect(title).to_have_text("Print a part · 1. Choose")
    _taken_to(page, "choose")
    # What the page did is folded under one line, and stays open once a person opens it.
    expect(did.first).to_be_hidden()
    box.locator(".tour-pop-more summary").click()
    expect(did.first).to_be_visible()
    expect(did).to_contain_text(
        ["printer_1's Machine opened", "footpedal chosen", "Print a part entered", "1 Choose"]
    )
    assert page.evaluate("() => window.fractalViewer.selectedName") == "footpedal"
    assert windows.state(page, "site")["shown"] is True
    settled(page)
    story.shows(
        "A journey chosen takes the page to its first stage",
        "Choose Print a part in the box's drop-down. The page is taken to the journey's "
        "first stage: printer_1's Machine opens, the footpedal is chosen, and the "
        "journey is entered at Choose with its windows laid out. The box keeps what the "
        "page did, then what the page said, folded under one line, which is open here.",
        shown="\n".join(_words(t) for t in did.all_inner_texts()),
        blank=CHANGING,
    )

    # 3. ✓ Works: kept under a name, asked once, and the page taken to the next stage,
    # with what to try there.
    box.get_by_role("button", name="✓ Works").click()
    expect(box.locator(".tour-pop-feedback")).to_have_text(
        "Not kept: say who you are, once, in the field below."
    )
    expect(box.locator(".tour-pop-by")).to_be_focused()
    assert _feedback(url)["make/choose"] is None
    box.locator(".tour-pop-by").fill(BY)
    box.get_by_role("button", name="✓ Works").click()
    expect(title).to_have_text("Print a part · 2. Slice")
    _taken_to(page, "slice")
    said = _feedback(url)["make/choose"]
    assert (said["verdict"], said["by"], said["current"]) == ("works", BY, True)
    page.wait_for_function("() => window.apothecaryPanels.state('machine-print').shown")
    expect(box.locator(".tour-pop-name")).to_have_text(re.compile(r"^2/\d+ · 1 earlier$"))
    tries = box.locator(".tour-pop-tries li")
    expect(tries).to_have_text(
        ["Slice, in printer_1's Machine, slices the piece and chooses its G-code"]
    )
    # Each a link to the step on its page, its words and picture under the page's bar.
    expect(tries.first.locator("a")).to_have_attribute(
        "href",
        re.compile(
            r"/walkthrough/03-a-picture-to-a-print\.md"
            r"#7-slice-in-printer_1s-machine-slices-the-piece-and-chooses-its-g-code$"
        ),
    )
    expect(box.locator(".tour-pop-page")).to_have_attribute(
        "href", tries.first.locator("a").get_attribute("href")
    )
    _off_the_buttons(page)
    settled(page)
    story.shows(
        "✓ Works keeps the word and takes the page to the next stage, with what to try",
        "✓ Works is kept under a name. With none given, the box asks for it once, and "
        "this browser keeps it. With a name, the server keeps the verdict, and the box "
        "goes to Slice and takes the page there with the Print window in front. What "
        "there is to try on this stage is folded under the same line as what the page "
        "did. Each entry links to the step on its walkthrough page, where its picture "
        "is.",
        shown="\n".join(tries.all_inner_texts()),
        blank=CHANGING,
    )

    # 4. See, chosen in the box: no file is kept, so the piece is sliced, and its path drawn.
    box.locator(".tour-pop-stages button", has_text="3 See").click()
    _taken_to(page, "see")
    expect(did).to_contain_text(["footpedal sliced for printer_1, as Slice does"])
    expect(did.last).to_contain_text("path is drawn on printer_1 and framed")
    settled(page)
    story.shows(
        "See is reached from nothing: the piece sliced, its path drawn",
        "Choose See among the journey's stages. The stage draws the chosen file's path, "
        "and no file is kept. The page does the stage before it, slicing the footpedal "
        "for printer_1 as Slice does. The path is then drawn on the machine and framed.",
        shown="\n".join(_words(t) for t in did.all_inner_texts()),
        blank=CHANGING,
    )

    # 5. ✗ Off keeps what is off, and only with it.
    refused = []
    page.on("response", lambda r: refused.append(r.url) if r.status == 422 else None)
    box.get_by_role("button", name="✗ Off").click()
    expect(box.locator(".tour-pop-feedback")).to_have_text("Not kept: say what is off.")
    assert _feedback(url)["make/see"] is None
    # The caret is in the field, so what is typed next is what is off, and Enter keeps it.
    expect(box.locator(".tour-pop-note")).to_be_focused()
    assert refused == [], "✗ Off with nothing said was sent to be refused"
    page.keyboard.type(NOTE)
    page.keyboard.press("Enter")
    expect(title).to_have_text("Print a part · 4. Print")
    _taken_to(page, "print")
    see = _feedback(url)["make/see"]
    assert (see["verdict"], see["note"]) == ("off", NOTE)
    page.wait_for_function("() => window.apothecaryPanels.state('machine-print').shown")
    story.says(
        "✗ Off keeps what is off, and only with it",
        "✗ Off with the field empty is refused. The box says what it needs and stays on "
        "the stage. With what is off typed, the verdict is kept. The box goes to Print "
        "and takes the page there, with Jobs and the Print window, where ▶ Print is, in "
        "front. Nothing is armed.",
        shown=_words(did.last.inner_text()),
    )

    # 6. A view laid out moves the windows, and not the box.
    before = box.bounding_box()
    assert before["y"] >= 0 and before["y"] + before["height"] <= page.viewport_size["height"]
    page.evaluate("() => window.fractalViewer.openView('default')")
    expect(page.locator("#status")).to_contain_text("The page's own layout again")
    expect(box).to_be_visible()
    assert page.evaluate("() => document.querySelector('#tour-pop').matches(':popover-open')")
    assert box.bounding_box() == before
    _off_the_buttons(page)
    settled(page)
    story.shows(
        "A view laid out moves the windows, and not the box",
        "Choose ⚙ View › Reset layout. Every window goes where the page's own layout has "
        "it. The box stays where it was, open on the stage it showed. The journey's "
        "stages show what was said of each.",
        shown=_words(box.locator(".tour-pop-name").inner_text()),
        blank=CHANGING,
    )

    # 7. The ring: Panels › Windows › Tour's cells do what its buttons do.
    # (Opened by its key: See framed the machine, so a click on the world lands on a piece.)
    open_from_key(page)
    press(page, "Panels", "Windows", "Tour", "Back")
    expect(title).to_have_text("Print a part · 3. See")
    _taken_to(page, "see")
    expect(box.locator(".tour-pop-feedback")).to_contain_text(f"✗ Off: {NOTE} -- said by {BY} ")
    open_from_key(page)
    press(page, "Panels", "Windows", "Tour", "Works")
    expect(title).to_have_text("Print a part · 4. Print")
    assert _feedback(url)["make/see"]["verdict"] == "works"  # the latest is its feedback
    _taken_to(page, "print")
    story.says(
        "Panels › Windows › Tour: its cells are its buttons",
        "On the canvas ring, Panels › Windows › Tour holds the box's buttons as cells. "
        "Back goes to See and takes the page there again, where the box shows what was "
        "said of it. Works gives a new verdict, and the latest verdict is the stage's. "
        "Off, Next, Take me here, Its page and Who, the name's field, are cells there "
        "too. Tour opens and closes the box.",
        shown=_words(box.locator(".tour-pop-title").inner_text()),
    )

    # 8. Reloaded: open again, where it was.
    page.reload()
    expect(box).to_be_visible(timeout=30000)
    expect(title).to_have_text("Print a part · 4. Print")
    # And the page is taken to that stage again, not left bare under a box that says
    # where it was: its machine open, its part chosen.
    page.wait_for_function(
        "() => window.fractalViewer.machine?.handle?.kind() && window.fractalViewer.selectedName === 'footpedal'",
        timeout=60000,
    )
    expect(box).not_to_have_class(re.compile(r"\bbusy\b"), timeout=60000)
    story.says(
        "Reloaded, it is open where it was",
        "Reload the page. The box is open again on the stage it showed, where it was "
        "left. This browser keeps where the box was, and the server keeps what was said.",
        shown=_words(title.inner_text()),
    )

    # 9. A machine whose board is not connected: its Machine as the site plans it.
    at = next(i for i, j in enumerate(journeys) if j["name"] == "Cut a part")
    box.locator(".tour-pop-journeys").select_option(value=str(at))
    expect(title).to_have_text("Cut a part · 1. Choose")
    _taken_to(page, "choose")
    expect(did).to_contain_text([PLANNED, "router_coupon chosen", "Cut a part entered"])
    expect(box.locator(".tour-pop-needs")).to_be_empty()
    assert page.evaluate("() => window.fractalViewer.machine.plan") is True
    # The one file kept is the printer's slice: listed in the router's Cut, and not chosen.
    pick = page.locator(".panel[data-panel='machine-print'] #print-pick")
    expect(pick.locator("option").first).to_have_text("— none kept for a router —")
    expect(pick).to_have_value("")
    story.says(
        "A machine whose board is not connected is taken as the site plans it",
        "Choose Cut a part. Its stages are on the router's Machine, and this server's "
        "router is not connected. The Machine opens all the same, as its badge opens it. "
        "What the router makes is planned there, with its toolpath written and drawn. ▶ "
        "Cut works once the board is connected.",
        shown="\n".join(_words(t) for t in did.all_inner_texts()),
    )

    # 10. A stage that needs what only a person brings: entered, and what it needs said.
    at = next(i for i, j in enumerate(journeys) if j["name"] == "Flash a board")
    box.locator(".tour-pop-journeys").select_option(value=str(at))
    expect(title).to_have_text("Flash a board · 1. Pin")
    _taken_to(page, "pin")
    expect(box.locator(".tour-pop-more summary")).to_have_text("This stage needs something first")
    expect(box.locator(".tour-pop-needs")).to_have_text(NO_BOARD)
    expect(did).to_contain_text(["Flash a board entered"])
    assert windows.state(page, "selected")["shown"] is True
    # Nothing was pinned for the person.
    assert page.evaluate(
        "() => window.fractalViewer.bindingFor('esp32_blink').row?.binding_source !== 'manual'"
    )
    _off_the_buttons(page)
    settled(page)
    story.shows(
        "A stage that needs what only a person brings says what it needs",
        "Choose Flash a board. Its first stage pins the board on its port to its piece, "
        "and no board of esp32_blink's is connected. The page cannot say which device is "
        "which, so it pins nothing. It enters the stage all the same, which brings "
        "Selected, where a board is pinned, in front. The box opens on what the stage "
        "needs. Once the board is there, ↻ takes the page the rest of the way.",
        shown=_words(box.locator(".tour-pop-needs").inner_text()),
        blank=CHANGING,
    )

    # Its Bench stands without the board: the sketch is built with none there, so the
    # missing board is not what it needs, and the Bench opens on its sketch.
    box.locator(".tour-pop-stages button").nth(1).click()
    expect(title).to_have_text("Flash a board · 2. Bench")
    _taken_to(page, "bench")
    expect(box.locator(".tour-pop-needs")).to_be_empty()
    expect(did).to_contain_text([re.compile(r"the Bench opened on")])
    assert windows.state(page, "bench")["shown"] is True

    # 11. Every word kept is the server's to give back, oldest first.
    kept = httpx.get(f"{url}/tour/feedback", timeout=15.0).json()["feedback"]
    assert [(r["stage"], r["verdict"], r["note"], r["by"]) for r in kept] == [
        ("design/choose", "works", "", "Grace"),
        ("make/choose", "works", "", BY),
        ("make/see", "off", NOTE, BY),
        ("make/see", "works", "", BY),
    ]
    assert all(r["at"] and "commit" in r and "changed" in r for r in kept)
    assert (state / "tour" / "feedback.jsonl").read_text(encoding="utf-8").count("\n") == 4
    story.says(
        "Every word kept is given back, oldest first",
        "`GET /tour/feedback` gives back every verdict, none rewritten. Each has its "
        "stage, who gave it, the moment and the commit the server ran. The latest for a "
        "stage is its feedback. The rest is there for whoever reviews what was found.",
        shown="\n".join(
            f"{r['stage']}\t{r['verdict']}\t{r['by']}" + (f"\t{r['note']}" if r["note"] else "")
            for r in kept
        ),
    )

    # 12. The box closed: the journey left, its windows where they are.
    before = windows.state(page, "selected")["shown"]
    box.locator(".tour-pop-close").click()
    expect(box).to_be_hidden()
    assert page.evaluate("() => window.fractalViewer.journey") is None
    expect(page).not_to_have_url(re.compile(r"[?&](journey|step)="))
    expect(page.locator("#status")).to_contain_text(
        "Left Flash a board. The windows stay where they are."
    )
    assert windows.state(page, "selected")["shown"] == before
    story.says(
        "The box closed leaves the journey",
        "Press the box's ✕, or Tour in the header again. The journey is left. Its "
        "windows stay where they are and the address names no journey. The status line "
        "says so, and says where to go next. Tour opens the box again on the stage it "
        "showed. The page is on no journey until ↻ or a stage takes it to one.",
        shown=_words(page.locator("#status").inner_text()),
    )

    # 13. An address that names a journey and a stage: the box opened there.
    page.goto(f"{url}/viewer/sites/garage?journey=make&step=slice")
    expect(box).to_be_visible(timeout=30000)
    expect(title).to_have_text("Print a part · 2. Slice")
    _taken_to(page, "slice")
    expect(page).to_have_url(re.compile(r"[?&]journey=make\b"))
    expect(page).to_have_url(re.compile(r"[?&]step=slice\b"))
    story.says(
        "An address that names a journey and a stage opens the box on it",
        "Add `?journey=make&step=slice` to the end of the page's address, as a link or a "
        "bookmark holds it. The box opens on that stage, and the page is taken there as "
        "a reload takes it. No job is started on the way, and the windows stand as this "
        "browser has them.",
        shown=_words(title.inner_text()),
    )

    # 14. ⇲ in its head: the box docked, a window of its own under the world.
    dock = box.locator(".tour-pop-dock")
    expect(dock).to_have_attribute("aria-label", "Dock")
    dock.click()
    docked = page.locator(".panel[data-panel='tour']").locator(BOX)
    expect(docked).to_be_visible()
    expect(dock).to_have_attribute("aria-label", "Float")
    assert page.evaluate("() => !document.querySelector('#tour-pop').hasAttribute('popover')")
    assert windows.state(page, "tour")["shown"] is True
    expect(title).to_have_text("Print a part · 2. Slice")
    world, tour = page.locator(windows.WORLD).bounding_box(), docked.bounding_box()
    assert tour["y"] >= world["y"] + world["height"] - 2
    assert abs(tour["x"] - world["x"]) <= 12 and tour["width"] >= world["width"] - 24
    _off_the_buttons(page)
    settled(page)
    story.shows(
        "⇲ docks the box as a window under the world",
        "Press ⇲ in the box's head. The box becomes a window of the page, Tour, under "
        "the world and as wide as it, so it covers nothing. The world gives it a quarter "
        "of its height. Wide, the window lays the journey and its stages on the left and "
        "the stage's words and buttons on the right. Its tab drags anywhere a window "
        "goes. ⇱, where ⇲ was, floats the box over the page again.",
        shown=_words(title.inner_text()),
        blank=CHANGING,
    )

    # 15. Docked, it stays docked: a view laid out and a reload keep it under the world.
    page.evaluate("() => window.fractalViewer.openView('default')")
    expect(page.locator("#status")).to_contain_text("The page's own layout again")
    expect(docked).to_be_visible()
    assert windows.state(page, "tour")["shown"] is True
    page.reload()
    expect(docked).to_be_visible(timeout=30000)
    expect(title).to_have_text("Print a part · 2. Slice")
    _taken_to(page, "slice")
    expect(docked).to_be_visible()
    world, tour = page.locator(windows.WORLD).bounding_box(), docked.bounding_box()
    assert tour["y"] >= world["y"] + world["height"] - 2
    story.says(
        "Docked, a view laid out and a reload keep it under the world",
        "Reset layout, or entering a journey, lays every other window out as its view "
        "has it. The Tour window stays under the world, on the stage it showed. After a "
        "reload the page is taken to that stage again and the box is docked where it "
        "was. This browser keeps that the box is docked.",
        shown=_words(title.inner_text()),
    )

    # 16. The ring's Panels › Windows › Dock tour floats it again; docked again, its
    # window's ✕ closes the tour and leaves the journey.
    open_from_key(page)
    press(page, "Panels", "Windows", "Dock tour")
    expect(box).to_be_visible()
    assert page.evaluate("() => document.querySelector('#tour-pop').matches(':popover-open')")
    assert windows.state(page, "tour") is None
    expect(dock).to_have_attribute("aria-label", "Dock")
    dock.click()
    expect(docked).to_be_visible()
    windows.close(page, "tour")
    expect(box).to_be_hidden()
    assert page.evaluate("() => window.fractalViewer.journey") is None
    expect(page.locator("#status")).to_contain_text(
        "Left Print a part. The windows stay where they are."
    )
    story.says(
        "Dock tour on the ring floats it again, and its window's ✕ leaves the journey",
        "On the canvas ring, Panels › Windows › Dock tour does what ⇲ and ⇱ do. It "
        "floats the box over the page again where it was left. Its window is gone and "
        "the world is as tall as it was. Docked again, the Tour window's own ✕ closes "
        "the tour and leaves the journey, with its windows where they are.",
        shown=_words(page.locator("#status").inner_text()),
    )


@pytest.mark.e2e
def test_a_reload_takes_the_page_to_its_stage_and_starts_no_job(page, url):
    """A reload that finds the box open on a stage whose work is a job -- Cut a part's See,
    with no toolpath of router_coupon kept -- takes the page there and starts none: no one
    pressed anything, so the box says what ↻ does. ↻ pressed starts it."""
    box = page.locator(BOX)
    open_garage(page, url)
    page.evaluate(
        "() => localStorage.setItem('apothecary.tour', JSON.stringify({ open: true, stage: 'cut/see' }))"
    )
    jobs = []

    def asked(request):
        if request.method == "POST" and ("/cam/cut" in request.url or "/slicer/slice" in request.url):
            jobs.append(request.url)

    page.on("request", asked)
    page.reload()
    expect(box).to_be_visible(timeout=30000)
    expect(box.locator(".tour-pop-title")).to_have_text("Cut a part · 3. See")
    page.wait_for_function(
        "() => window.fractalViewer.machine?.handle?.kind() === 'router'"
        " && window.fractalViewer.selectedName === 'router_coupon'",
        timeout=60000,
    )
    expect(box).not_to_have_class(re.compile(r"\bbusy\b"), timeout=60000)
    assert jobs == []
    expect(box.locator(".tour-pop-needs")).to_have_text(
        "No toolpath of router_coupon is kept for cnc_router, and a reload starts none: "
        "↻ writes one, as Toolpath does"
    )
    # A person's press is what starts it.
    with page.expect_request(
        lambda r: r.method == "POST" and "/cam/cut" in r.url, timeout=30000
    ):
        box.locator(".tour-pop-put").click()


@pytest.mark.e2e
def test_a_stage_keeps_its_windows_and_puts_the_other_stacks_aside(page, url):
    """A stage entered: the stacks holding its windows keep their room, and every other
    stack standing in a column with one of them is minimised to its tabs. A tab pressed
    brings its stack back, and the box closed brings every stack back."""
    box = page.locator(BOX)
    open_garage(page, url)
    page.evaluate(
        "() => localStorage.setItem('apothecary.tour', JSON.stringify({ open: true, stage: 'design/numbers' }))"
    )
    page.reload()
    expect(box).to_be_visible(timeout=30000)
    _taken_to(page, "numbers")
    listed = """() => window.apothecaryPanels.list()
        .filter((w) => w.open && w.id !== 'world')
        .map((w) => ({ id: w.id, stack: w.stack, aside: w.aside, low: w.minimised, loud: w.loud, empty: w.empty }))"""
    stage = {"part-parameters", "selected", "tour"}
    now = page.evaluate(listed)
    aside = [w["id"] for w in now if w["aside"]]
    assert aside, now
    for w in now:
        kept = bool(stage & set(w["stack"])) or w["loud"]
        assert w["aside"] == (not kept) or not w["aside"], w
        if w["aside"]:
            assert w["low"] and not kept, w
    for name in ("part-parameters", "selected"):
        assert not windows.state(page, name)["minimised"], name
    # A tab pressed: its stack has its height back, the others stay aside.
    windows.tab(page, aside[0]).click()
    assert not windows.state(page, aside[0])["minimised"]
    # The box closed: the journey is left, and nothing is aside.
    box.locator(".tour-pop-close").click()
    expect(box).to_be_hidden()
    # A window with nothing to show is low for that, as it is outside a tour: the
    # piece's own windows, for a piece that has none of them.
    after = page.evaluate(listed)
    assert [w["id"] for w in after if w["aside"] or (w["low"] and not w["empty"])] == []
