"""Every stage of every journey, the page taken there by the tour: the chain the page
manages, a stage at a time, on simulated machines as a person starts them. A part
designed; made on the printer; cut on the router; the router calibrated by its 😮; the
board a machine runs on built for and heard; a deck's knobs on the machines; the site
brought up through the family's hub, then watched; a print watched by the family's
members; a drawing photographed into shapes;
a badge composed; and two ends joined by an adapter. At each stage the tour's box says what the page did to stand there, and the
page stands there: its window in front, its subject chosen, what the stage needs made.
Walkthrough page 39 is what it writes.

Runs against `python -m apothecary serve --simulated` as a subprocess (simulated_process.py),
where every machine a stage is about is there to stand on, with the scripted OrcaSlicer
its slicer. Nothing is armed, started or made into a piece by the tour, and the test
says so at its end, with the serial guard's record empty.
"""

from __future__ import annotations

import re
from pathlib import Path

import httpx
import pytest
import windows
from doc_capture import MOMENT
from garage import open_garage
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import expect
from simulated_process import guarded_env, start_simulated, still_folder, stop
from slicer_helpers import write_fake_orcaslicer
from viewer_ready import settled

from apothecary import journeys
from apothecary.simulated import DECK, DEVKIT, PRINTER, ROUTER

BOX = "#tour-pop"
STAGES = r"(?<=\d/)\d+"
# What changes on every run whatever the page does: the moments, in the box, on the
# status line and in each window that says when it last heard its subject.
CHANGING = (
    (BOX, MOMENT),
    (BOX, STAGES),
    ("#status", MOMENT),
    *(
        (f".panel[data-panel='{pid}']", MOMENT)
        for pid in ("machine", "machine-status", "machine-sketch", "machine-log", "machine-print", "deck", "working", "procedure", "marks", "jobs")
    ),
)  # fmt: skip
STEP_ON = "() => window.fractalViewer.journey?.step"
VIEWER = "window.fractalViewer"

# The stage of each journey its picture is taken on, and the page's words for the
# journey: what it is given by the one before, and what it hands on.
PICTURED = {
    "design": (
        "numbers",
        "Design a part: its numbers, its text, what is kept of it, whether it is ready",
        "The chain starts at a part. The footpedal is chosen among the garage's pieces. "
        "Its editor is opened as Part › Edit opens it, with its numbers as controls in "
        "Parameters. Its SCAD is opened in the editor beside the world. Variants and "
        "History hold what was saved and applied. Readiness and Problems say whether the "
        "part can be made. The picture is Numbers. This journey hands on a part a "
        "machine can make.",
    ),
    "make": (
        "print",
        "Print a part: the part sliced for the printer, its path drawn, the job ready",
        "The part goes to a machine. printer_1's Machine is opened and the footpedal "
        "chosen. Slice's stage is the Machine's Print window, with the part under makes. "
        "See needs a file, so where none is kept the page slices the footpedal for "
        "printer_1 and draws its path on the bed. Print's stage is the Print window and "
        "Jobs. The picture is Print. The tour arms nothing and starts nothing.",
    ),
    "cut": (
        "see",
        "Cut a part: its toolpath written for the router, drawn on the table",
        "The same path runs through another machine. cnc_router's Machine is opened in "
        "front, with printer_1's kept open beside it. The router_coupon is chosen, a "
        "part that says how it is cut. Toolpath's stage is the router's Cut window. See "
        "writes the coupon's toolpath where none is kept and draws it on the table. "
        "Needs is the router's Status, which says what the router needs before it moves. "
        "Cut is the Machine and Jobs. Measure is the coupon's cabinet in Part › "
        "Feedback, with its toolpath among its pieces and what it names to measure under "
        "measured. The picture is See.",
    ),
    "calibrate": (
        "toolpath",
        "Calibrate a router: its 😮's toolpath, saying what to measure",
        "The router that cut a part is trued by a piece made to be measured. "
        "cnc_router's Machine stays open, and its Cut window names router_emoji under "
        "makes, a part no piece of the garage stands for. Tiles sets the Cut window to "
        "2 by 2. Toolpath writes the four faces where no cut is kept, draws them on the "
        "table and says what to measure: the spacing across and up between tiles, then "
        "an eye, the mouth and the face of tile a. Cut is the Machine and Jobs. Measure "
        "is the 😮's cabinet in Part › Feedback, opened by its name, with what to type "
        "under measured. Kept is the Cut window again, where the next Toolpath takes the "
        "allowance. Rotary names the 12 mm face under makes, tiled 4 by 3 for the "
        "rotary's bar; wrapped is chosen by the reader where a rotary is fitted. The "
        "picture is Toolpath. The tour does not cut or measure.",
    ),
    "board": (
        "hear",
        "Flash a board: its sketch on the Bench, its Flashing, what it says",
        "A machine runs on a board, and a board runs on firmware. The simulated devkit "
        "stands on its port unpinned. The page pins it to esp32_blink, as Pin in the "
        "piece's Device section does, and opens its Machine. Pin's stage is Selected, "
        "where the site says which device is which. The Bench is opened on esp32_blink's "
        "sketch, as its ring's Device › Flash sketch opens it, and lists each build of "
        "the sketch with its toolchain. Flash's stage is the board's Flashing window. "
        "Hear's stage is its Sketch and its Log. The picture is Hear. The tour leaves "
        "Compile, upload and Listen undone.",
    ),
    "hands": (
        "knobs",
        "Drive a machine: the Stream Deck, and the printer beside it",
        "Hands go on what was made to move. The stream_deck piece is chosen and the Deck "
        "window brought forward, with its keys and strip as the server draws them. Knobs "
        "opens printer_1's Machine beside it. That is the machine the deck has chosen, "
        "and its control is armed there before a knob moves anything. The picture is "
        "Knobs, with the printer disarmed.",
    ),
    "run": (
        "steps",
        "Run a site: its procedure, the family's members, the hub's audit, then its Workspace",
        "The machines become a site, brought up in order and then watched. No machine's "
        "window is in this journey, so each open one is closed. Steps is the Procedure. "
        "Each step belongs to a member of the family and is fired through the hub on GO. "
        "Members is each member and its door. Audit is the hub's deliveries. A site that "
        "is up is watched. Space is the Workspace on the garage, in front of the "
        "Procedure. Hour chooses printer_1 and opens its hour there, which shows its "
        "state poll by poll and where a camera over it would keep its frames. The "
        "picture is Steps. The tour does not press GO.",
    ),
    "watching": (
        "camera",
        "Watch a print: the members, a camera and a microphone at printer_1, and its drawer",
        "A site that is up is watched while it prints. printer_1's Machine is opened "
        "again. Members is where joe's token is made and shown once. The token is copied "
        "into joe's Workshop on joe's own page, where Mic chooses the microphone at the "
        "printer and the printer's node. Camera opens printer_1's hour in the Workspace. "
        "A camera over the printer is added there and its device chosen, and it records "
        "while a job streamed from here runs. Home is the Machine. Square is Print from "
        "here, a square traced with nothing heated. Print is the footpedal under makes, "
        "printed to the end. Heard is the footpedal's drawer in Part › Feedback, which "
        "holds what joe and alfred said of the job. The picture is Camera. The tour sets "
        "no microphone or camera and presses nothing.",
    ),
    "drawing": (
        "marks",
        "Read a drawing: the whiteboard photographed, squared, read",
        "Last, what is seen becomes parts, and the chain closes. The whiteboard is "
        "chosen on the garage's wall. Picture pins the folder's photograph of it there, "
        "as its ring's Picture › Folder does, squared and laid in front. Shapes finds "
        "its closed strokes. Marks sorts each mark. Models is where an image model is "
        "asked and never trusted. Pieces is where Picture › Make stands each shape up, "
        "which the tour does not do. A piece made is a part to design. The picture is "
        "Marks.",
    ),
    "extrusion": (
        "measure",
        "Feed a printer: what it feeds of what it is asked, and what its retractions lose",
        "A printer is checked before a part is printed on it. printer_1's Machine is "
        "opened. Heat is left to the reader: the nozzle at the filament's temperature, "
        "with control armed. Mark is a pen on the filament, 120 mm above the extruder. "
        "Feed is Extrude 100 mm in the Print window's extrusion row, which the tour does "
        "not press. Measure is what is left to the mark, typed and kept: the row says "
        "what was fed of what was asked. Return is Retract and return, and what the "
        "nozzle showed after. The picture is Measure. The tour heats nothing and feeds "
        "nothing.",
    ),
    "first-layer": (
        "ladder",
        "Place a nozzle: a ladder of strips, and the step that lays the first layer flat",
        "A printer's nozzle is placed over its bed for the first layer. Ladder is the "
        "button beside the Print window's first layer row, which slices strips each laid "
        "0.05 mm lower than the one before, as one print. Print is left to the reader. "
        "Read is the strips, from the left: the one pressed flat into one sheet. Keep is "
        "that strip's step chosen in the first layer row, which every slice after takes. "
        "The journey hands on to Level a bed and to Print a part. The picture is Ladder. "
        "The tour slices no ladder and keeps no offset.",
    ),
    "level": (
        "measure",
        "Level a bed: its readings, what a shim fits, and the shims that level it",
        "A printer's bed is levelled on its mounts. printer_1's Machine is opened. Heat "
        "and Probe are left to the reader. Runs lists what the bench kept, with the "
        "printer framed. Compare is the second run less the first, the floor a shim must "
        "clear. Measure chooses bed_shims, the piece on printer_1's bed, with its "
        "numbers in Parameters. The bed screw is chosen there and a mount's outer "
        "diameter typed from calipers, and Keep mount in Fixes keeps both as "
        "printer_1's. Shims draws each shim at its screw. Print slices them for the "
        "printer, where Print a part goes on. The picture is Measure. The measuring is "
        "left to the reader.",
    ),
    "setup": (
        "measure",
        "Set up a machine: chosen, pinned, asked, measured and kept as it is built",
        "A machine standing in a site for the first time is set up. cnc_router is chosen, "
        "and Selected says the part it is built from and where its working area's figure "
        "comes from. Pin is Pinned beside Selected, where Flash a board goes on for a "
        "board never flashed. Ask is its Machine, with what its board answered. Measure "
        "opens the router's own numbers in Parameters: its working area, its table and "
        "its base. Keep is the same window, where ⇩ Keep here keeps what is staged for "
        "this machine, in this site. Prove is its Cut window, where Calibrate a router "
        "goes on. The picture is Measure. The tour types no number and keeps none.",
    ),
    "upgrade": (
        "numbers",
        "Upgrade a machine: what changed, its new numbers, and what to probe again",
        "A machine already set up has changed. cnc_router is chosen, and Selected says "
        "what is kept for it now and what it is fitted with. Numbers opens the router's "
        "own numbers in Parameters, where a longer table or another end mill is typed "
        "and Apply draws it. Keep is the "
        "same window, where ⇩ Keep here replaces what was kept. Stale is its Machine: a "
        "table map and a tool's allowance were measured on the machine as it was. Prove "
        "is its Cut window, where Calibrate a router goes on. The picture is Numbers. "
        "The tour types no number and keeps none.",
    ),
    "retool": (
        "describe",
        "Change a tool: the one fitted, what follows from another, the rack and the record",
        "A machine's tool is changed. cnc_router is chosen, and the Tool window draws the "
        "end mill fitted to it. Describe is What follows, which says what a toolpath takes "
        "from the tool fitted, and from another once its numbers are set in the Tool "
        "window. Rack holds the tools not fitted. Keep opens the router's numbers in "
        "Parameters, where a tool staged is seen, and ⇩ Keep here keeps it. Again is the "
        "Record, and hands on to Calibrate a router, since an allowance is its bit's own. "
        "The picture is Describe. The tour describes no tool and keeps none.",
    ),
    "diagnose": (
        "board",
        "Diagnose a board: its circuit drawn, and what the readings taken on it rule out",
        "A controller that stopped answering is diagnosed. cnc_router is chosen, and Part "
        "› Circuit draws its board from the circuit kept beside its part: each socket, "
        "part and test point by the side of the board it is on, the board's outline dashed "
        "where its places were worked out and not read. Off, On and Cable are the order the checks are taken in: every "
        "one with the power off, then those with it on, and a cable last, held back until "
        "the rails it would meet have read good. A reading is filed at the command line, "
        "and Read again reads it. Fix is the failure left. The picture is Board. The tour "
        "files no reading and touches no machine.",
    ),
    "badge-cut": (
        "see",
        "Cut a part, a badge: one badge composed, saved, and its toolpath drawn on the table",
        "A badge is taken from its marks to its cabinet. The badges site opens on its set, "
        "and the set's editor opens at the numbers the set was kept with. Compose is the "
        "Badge window, with the Set window to choose a mark and Characters to choose an "
        "emoji. Save is the set's Variants, where its numbers are saved under a name. Then "
        "the garage opens, with the variants the tab drew. Toolpath is the router's Cut "
        "window, with badge_set under makes as it was drawn. See writes its toolpath and "
        "draws it on the table. Send is the Machine and Jobs, and Watch is Jobs and "
        "Status. Feedback is badge_set's cabinet, where New variant copies the saved "
        "variant and goes back to Compose. The picture is See. The tour arms nothing and "
        "starts nothing.",
    ),
    "compose": (
        "pick",
        "Compose a badge: a face, a word or an emoji, in the Badge window",
        "A part is composed in a window of its own. The universe opens, where every part "
        "stands, and the badge's editor is opened as Part › Edit opens it. Pick is the "
        "Badge window, which holds the badge's three kinds, a face, an emoji and a word, "
        "and for a face six faces, each drawn after its emoji. Each is staged in the "
        "badge's editor and drawn. Shape is the badge's word and font, its face's size, "
        "or its emoji chosen in Characters, with its other numbers in Parameters. What is "
        "wrong with the badge as drawn is listed there and marked on the piece. Make is "
        "⚒ Print or ⚒ Cut, which takes the badge drawn to the garage, where Print a part "
        "or Cut a part goes on. The picture is Pick. Choosing a kind is left to the "
        "reader.",
    ),
    "join": (
        "ends",
        "Join a hose: two ends, each one part at its numbers, and the adapter between them",
        "A part can be made between two others. In the universe, where every part "
        "stands, the dust port is chosen and its editor opened. Its presets stand above "
        "its numbers in Parameters: a hose's end, a port, a tool's stub. Each is typed "
        "over with what calipers read. ⇄ Adapter in Selected keeps one end. At the other "
        "end's numbers it asks the server for the adapter between them. Adapter is the "
        "adapter's editor, which says each end's fit. Ready is whether the adapter can "
        "be printed, and ⚒ Make takes it on. The picture is Ends. Keeping an end and "
        "measuring the numbers are left to the reader.",
    ),
}


def _words(text: str) -> str:
    return re.sub(STAGES, "…", re.sub(MOMENT, "…", text))


@pytest.fixture(scope="module")
def simulated(base_url):
    """The simulated machines as a person starts them, their folders temp ones, the
    serial guard on."""
    folder = still_folder("chain-simulated")
    env = guarded_env(folder)
    env["APOTHECARY_ORCASLICER"] = str(write_fake_orcaslicer(folder / "their-orcaslicer"))
    env["FAKE_ORCA_LAYERS"], env["FAKE_ORCA_DWELL"] = "6", "20"
    url, proc = start_simulated(folder, env)
    # The badges site's set kept drawn for the end mill the router starts with, as Keep
    # here leaves it: Cut a part's badge is refused a toolpath drawn for another tool.
    kept = httpx.put(
        f"{url}/sites/badges/nodes/set/built",
        json={"params": {"made": "plate", "plate": "round", "width": 54, "lay": "ring",
                         "ring_word": "⭐🌙", "centre_word": "ONE", "ring_count": 6,
                         "tool": 6}},
        timeout=60.0,
    )  # fmt: skip
    assert kept.status_code == 200, kept.text
    yield {"url": url, "touched": Path(env["APOTHECARY_TEST_SERIAL_GUARD"])}
    stop(proc)


def _taken_to(page, step: str) -> None:
    """The box done taking the page to ``step``, and the page's journey on it."""
    expect(page.locator(BOX)).not_to_have_class(re.compile(r"\bbusy\b"), timeout=90000)
    try:
        page.wait_for_function(f"(s) => ({STEP_ON})() === s", arg=step, timeout=15000)
    except PlaywrightTimeout:
        said = page.locator(f"{BOX} .tour-pop-did li").all_text_contents()
        pytest.fail(f"the page was not taken to {step}: the box says {said}")


def _shown(page, pid: str) -> None:
    page.wait_for_function(
        "(id) => window.apothecaryPanels.state(id)?.shown", arg=pid, timeout=15000
    )


def _seen(page, selector: str) -> None:
    """The control a stage names is drawn, not only written in a row that is hidden."""
    expect(page.locator(selector)).to_be_visible(timeout=20000)


def _says(page, pid: str, words) -> None:
    expect(windows.panel(page, pid)).to_contain_text(words, timeout=20000)


def _machine_port(page) -> str | None:
    return page.evaluate(f"() => {VIEWER}.machine ? {VIEWER}.machine.port : null")


def _drawn(page) -> dict:
    return page.evaluate("() => window.apothecaryPictures.drawnAt('whiteboard')") or {}


# What stands at each stage once it is put on, beyond its first window in front and the
# page's journey on it: (journey, stage) -> a check of the page.
def _selected(name):
    return lambda page: page.wait_for_function(
        f"(n) => {VIEWER}.selectedName === n", arg=name, timeout=10000
    )


def _on(port):
    return lambda page: page.wait_for_function(
        f"(p) => {VIEWER}.machine && {VIEWER}.machine.port === p", arg=port, timeout=15000
    )


def _path_drawn_on(machine):
    return lambda page: expect(page.locator("#status")).to_contain_text(
        f"path is drawn on {machine} and framed", timeout=30000
    )


STANDS = {
    ("design", "choose"): _selected("footpedal"),
    ("design", "numbers"): lambda page: expect(
        windows.panel(page, "part-parameters").locator("input").first
    ).to_be_visible(),
    ("design", "text"): lambda page: _says(page, "part-scad", re.compile(r"\S")),
    ("design", "kept"): lambda page: _shown(page, "part-variants"),
    ("design", "ready"): lambda page: _shown(page, "part-readiness"),
    ("make", "choose"): _on(PRINTER),
    ("make", "slice"): lambda page: _says(page, "machine-print", "footpedal"),
    ("make", "see"): _path_drawn_on("printer_1"),
    ("make", "print"): lambda page: _shown(page, "machine-print"),
    # The footpedal's cabinet in Part › Feedback, its slice among its pieces, nothing filed.
    ("make", "measure"): lambda page: _says(page, "part-feedback", "Feedback · footpedal"),
    ("cut", "choose"): _on(ROUTER),
    ("cut", "toolpath"): lambda page: _says(page, "machine-print", "Toolpath"),
    ("cut", "see"): _path_drawn_on("cnc_router"),
    ("cut", "needs"): lambda page: _says(page, "machine-status", "Pins on"),
    ("cut", "cut"): lambda page: _shown(page, "machine-print"),
    # The coupon's cabinet in Part › Feedback, what its toolpath names to measure under
    # measured, nothing filed.
    ("cut", "measure"): lambda page: _says(page, "part-feedback", "mm designed"),
    ("calibrate", "choose"): lambda page: (
        _on(ROUTER)(page),
        expect(windows.panel(page, "machine-print").locator("#print-part")).to_have_value(
            "router_emoji"
        ),
    ),
    ("calibrate", "tiles"): lambda page: (
        expect(windows.panel(page, "machine-print").locator("#print-tile-columns")).to_have_value(
            "2"
        ),
        expect(windows.panel(page, "machine-print").locator("#print-tile-rows")).to_have_value("2"),
    ),
    ("calibrate", "toolpath"): lambda page: (
        _path_drawn_on("cnc_router")(page),
        _says(page, "machine-print", "tiled 2 by 2, 4 mm apart: 4 alike"),
        _says(page, "machine-print", "eye: the hole across, 10 mm"),
    ),
    ("calibrate", "cut"): lambda page: _shown(page, "machine-print"),
    # The 😮's cabinet, opened by its name: what to type under measured, nothing filed.
    ("calibrate", "measure"): lambda page: _says(
        page, "part-feedback", "of across 84 × up 84 × eye 10 × mouth 20 × face 60 mm designed"
    ),
    ("calibrate", "kept"): lambda page: _says(page, "machine-print", "router_emoji toolpath"),
    # The 12 mm face named and tiled; wrapped and Toolpath are the reader's, with a rotary.
    ("calibrate", "rotary"): lambda page: (
        expect(windows.panel(page, "machine-print").locator("#print-part")).to_have_value("badge"),
        expect(windows.panel(page, "machine-print").locator("#print-tile-columns")).to_have_value(
            "4"
        ),
        expect(windows.panel(page, "machine-print").locator("#print-tile-vary")).to_have_value(
            journeys.FACE_12
        ),
    ),
    ("board", "pin"): lambda page: (
        _on(DEVKIT)(page),
        _selected("esp32_blink")(page),
        # Its board's port is said in the piece's Device window, which this stage keeps.
        _says(page, "part-device", DEVKIT),
    ),
    ("board", "bench"): lambda page: _says(page, "bench", "esp32_blink"),
    ("board", "flash"): lambda page: _shown(page, "machine-flashing"),
    ("board", "hear"): lambda page: _says(page, "machine-sketch", "should run"),
    ("hands", "deck"): lambda page: (_selected("stream_deck")(page), _says(page, "deck", DECK)),
    ("hands", "knobs"): lambda page: (_on(PRINTER)(page), _says(page, "machine", "Control")),
    # The six screens are named along the strip, which the Deck window shows as drawn.
    ("hands", "screens"): lambda page: expect(
        windows.panel(page, "deck").locator(".deck-strip-tap img:visible")
    ).to_have_count(1, timeout=15000),
    # The procedure it says is the simulated garage's own, which is named bring-up.
    ("run", "steps"): lambda page: (
        page.wait_for_function(f"() => {VIEWER}.machine === null"),
        _says(page, "procedure", "bring-up"),
    ),
    ("run", "members"): lambda page: _says(page, "family-members", "board"),
    ("run", "audit"): lambda page: _shown(page, "family-deliveries"),
    ("run", "space"): lambda page: _says(page, "working", "Choose a machine"),
    ("run", "hour"): lambda page: (
        _selected("printer_1")(page),
        _says(page, "working", "printer_1"),
    ),
    # The members' windows, in front: this server's table names no address for either --
    # alfred is read by a page, joe is not named -- which each window says.
    ("watching", "tokens"): lambda page: _says(
        page, "family-alfred", "the family's table names no"
    ),
    ("watching", "mic"): lambda page: _says(page, "family-joe", "the family's table names no"),
    ("watching", "camera"): lambda page: (
        _selected("printer_1")(page),
        _says(page, "working", "Add a camera above printer_1"),
    ),
    ("watching", "home"): lambda page: (_on(PRINTER)(page), _says(page, "machine", "Control")),
    ("watching", "square"): lambda page: _says(page, "machine-print", "Print from here"),
    ("watching", "print"): lambda page: (
        _shown(page, "jobs"),
        expect(windows.panel(page, "machine-print").locator("#print-part")).to_have_value(
            "footpedal"
        ),
    ),
    # The footpedal's cabinet, the piece its job made chosen: nothing said of it here.
    ("watching", "heard"): lambda page: _says(page, "part-feedback", "Feedback · footpedal"),
    ("drawing", "board"): _selected("whiteboard"),
    ("drawing", "picture"): lambda page: page.wait_for_function(
        "() => (window.apothecaryPictures.drawnAt('whiteboard') || {}).squared", timeout=30000
    ),
    ("drawing", "shapes"): lambda page: page.wait_for_function(
        "() => (window.apothecaryPictures.drawnAt('whiteboard') || {}).shapes?.length === 3",
        timeout=30000,
    ),
    ("drawing", "marks"): lambda page: _says(page, "marks", "whiteboard.png · whiteboard"),
    ("drawing", "models"): lambda page: _says(page, "models", "qmcp"),
    ("drawing", "pieces"): _selected("whiteboard"),
    ("extrusion", "heat"): _on(PRINTER),
    ("extrusion", "mark"): lambda page: _seen(page, "#print-unchecked-go"),
    ("extrusion", "feed"): lambda page: _seen(page, "#print-extrude"),
    ("extrusion", "measure"): lambda page: _seen(page, "#print-extrusion-left"),
    ("extrusion", "return"): lambda page: _seen(page, "#print-retract"),
    ("first-layer", "ladder"): lambda page: _seen(page, "#print-ladder"),
    ("first-layer", "print"): _on(PRINTER),
    ("first-layer", "read"): lambda page: _seen(page, "#print-offset"),
    ("first-layer", "keep"): lambda page: _seen(page, "#print-offset"),
    ("level", "heat"): _on(PRINTER),
    ("level", "probe"): lambda page: _says(page, "bed-runs", "printer_1's board"),
    ("level", "compare"): lambda page: _says(page, "bed-differences", "No heated pair yet"),
    ("level", "measure"): lambda page: (
        _selected("bed_shims")(page),
        expect(
            windows.panel(page, "part-parameters").locator(".param[data-field='screw']")
        ).to_be_visible(),
        _says(page, "bed-fixes", "default"),
    ),
    ("level", "shims"): lambda page: _says(page, "bed-fixes", "Probe bed first"),
    ("level", "print"): lambda page: _shown(page, "machine-print"),
    ("level", "fit"): lambda page: _shown(page, "bed-runs"),
    ("level", "after"): lambda page: _shown(page, "bed-history"),
    ("setup", "stand"): _selected("cnc_router"),
    ("setup", "pin"): lambda page: _shown(page, "pinned"),
    ("setup", "ask"): _on(ROUTER),
    # The router's own numbers, its working area and its table among them.
    ("setup", "measure"): lambda page: _says(page, "part-parameters", "work_y"),
    ("setup", "keep"): lambda page: expect(page.locator("#keep-here-btn")).to_be_visible(),
    ("setup", "prove"): lambda page: _shown(page, "machine-print"),
    ("upgrade", "changed"): _selected("cnc_router"),
    ("upgrade", "numbers"): lambda page: _says(page, "part-parameters", "table_y"),
    ("upgrade", "keep"): lambda page: expect(page.locator("#part-own-btn")).to_be_visible(),
    ("upgrade", "stale"): _on(ROUTER),
    ("upgrade", "axis"): _on(ROUTER),
    ("upgrade", "prove"): lambda page: _shown(page, "machine-print"),
    # The router's end mill as its part ships it, in the Tool's windows.
    ("retool", "fitted"): lambda page: (
        _selected("cnc_router")(page),
        _says(page, "tool", "6 mm two-flute end mill, cuts 20 mm deep"),
    ),
    ("retool", "describe"): lambda page: _says(page, "tool-follows", "no deeper than 3 mm a pass"),
    ("retool", "rack"): lambda page: _says(page, "tool-rack", "To rack"),
    ("retool", "keep"): lambda page: (
        _says(page, "part-parameters", "tool_diameter"),
        expect(page.locator("#keep-here-btn")).to_be_visible(),
    ),
    ("retool", "again"): lambda page: _says(page, "tool-record", "has not been changed here"),
    # The router's board as its circuit has it, nothing read on it yet.
    ("diagnose", "board"): lambda page: (
        _selected("cnc_router")(page),
        _says(page, "part-circuit", "Circuit: anolex_4060_evo_ultra_2, A-X5.8.6"),
    ),
    ("diagnose", "off"): lambda page: (
        _says(page, "part-circuit", "POWER OFF"),
        _says(page, "part-circuit", "(supply-short)"),
    ),
    ("diagnose", "on"): lambda page: _says(page, "part-circuit", "apothecary circuit read bench"),
    ("diagnose", "cable"): lambda page: _says(page, "part-circuit", "usb waits for rail-5v"),
    ("diagnose", "fix"): lambda page: _says(page, "part-circuit", "7 of 7 remain."),
    ("badge-cut", "compose"): lambda page: (
        _selected("set")(page),
        _shown(page, "set"),
    ),
    ("badge-cut", "save"): lambda page: _shown(page, "part-variants"),
    ("badge-cut", "toolpath"): lambda page: _says(page, "machine-print", "badge_set"),
    ("badge-cut", "see"): _path_drawn_on("cnc_router"),
    ("badge-cut", "send"): lambda page: _shown(page, "jobs"),
    ("badge-cut", "watch"): lambda page: _shown(page, "machine-status"),
    ("badge-cut", "feedback"): lambda page: _says(page, "part-feedback", "badge_set"),
    ("compose", "pick"): lambda page: (
        _selected("badge")(page),
        _says(page, "badge", "printed, or cut on the router"),
    ),
    ("compose", "shape"): lambda page: _shown(page, "part-parameters"),
    ("compose", "make"): lambda page: _says(page, "badge", "⚒ Print"),
    ("join", "ends"): lambda page: (
        _selected("dust_port")(page),
        expect(windows.panel(page, "part-parameters").locator("#part-preset")).to_be_visible(),
    ),
    ("join", "adapter"): lambda page: (
        _selected("dust_port")(page),
        _says(page, "selected", "dust_port"),
    ),
    ("join", "ready"): lambda page: _shown(page, "part-readiness"),
}
# What the box says the page did, somewhere among a journey's stages, the first time round.
DID = {
    "design": [
        "footpedal chosen",
        "footpedal framed in the world, as f does",
        "footpedal's editor opened, as Part › Edit does",
        "footpedal's SCAD opened in its window, as Part › SCAD does",
    ],
    "make": ["printer_1's Machine opened", "footpedal sliced for printer_1, as Slice does"],
    "cut": [
        "cnc_router's Machine opened",
        "router_coupon chosen",
        "router_coupon's toolpath written for cnc_router, as Toolpath does",
    ],
    "calibrate": [
        "router_emoji named under makes in cnc_router's Cut window",
        "tiles set to 2 by 2 in cnc_router's Cut window",
        "router_emoji's toolpath written for cnc_router, as Toolpath does",
        "router_emoji's cabinet in Part › Feedback",
        "badge named under makes in cnc_router's Cut window",
        "tiles set to 4 by 3, every tile diameter=12",
    ],
    "board": [
        f"{DEVKIT} pinned to esp32_blink, as Pin in its Device section does",
        "esp32_blink's Machine opened",
        "the Bench opened on esp32_blink@arduino",
    ],
    "hands": ["stream_deck chosen", "printer_1's Machine opened"],
    "run": [
        "printer_1's, cnc_router's and esp32_blink's Machines closed: Run a site has no "
        "machine in it",
        "the Workspace opened: the Workspace of garage",
        "printer_1 framed in the world, as f does",
        "the Workspace opened: printer_1's hour in the Workspace",
    ],
    "watching": [
        "printer_1's Machine opened",
        "the Workspace opened: printer_1's hour in the Workspace",
        "footpedal's cabinet in Part › Feedback",
    ],
    "drawing": [
        "whiteboard chosen",
        "whiteboard.png pinned at whiteboard, as its Picture › Folder does",
        "3 shapes found at whiteboard, as its Picture › Find shapes › outline does",
    ],
    "extrusion": ["printer_1's Machine opened"],
    "first-layer": [],
    "level": [
        "printer_1 framed in the world, as f does",
        "bed_shims chosen",
        "bed_shims's cabinet in Part › Feedback",
    ],
    "setup": [
        "cnc_router's Machine opened",
        "cnc_router's editor opened, as Part › Edit does",
    ],
    "upgrade": ["cnc_router framed in the world, as f does"],
    # The router is chosen and its editor open already, from Upgrade a machine before it.
    "retool": ["Machines closed: Change a tool has no machine in it"],
    "diagnose": [
        "anolex_4060_evo_ultra_2's board in Part › Circuit, as Part › View › Circuit does"
    ],
    "badge-cut": [
        "badges opened, where Cut a part, a badge › Compose stands",
        "set's editor opened, as Part › Edit does",
        "garage opened, where Cut a part, a badge › Toolpath stands",
        "badge_set named under makes in cnc_router's Cut window",
        "badge_set's toolpath written for cnc_router, as Toolpath does",
    ],
    "compose": [
        "apothecary opened, where Design a part, a badge › Pick stands (garage was open)",
        "badge's editor opened, as Part › Edit does",
    ],
    "join": [
        "dust_port's editor opened, as Part › Edit does",
        "hose_adapter's editor opened, as Part › Edit does",
    ],
}


@pytest.mark.e2e
def test_every_stage_has_what_stands_there_written_down():
    """This module's own tables name every stage of every journey, and a pictured one each."""
    stages = {(j.id, s.id) for j in journeys.JOURNEYS for s in j.steps}
    assert set(STANDS) == stages
    assert set(PICTURED) == set(DID) == {j.id for j in journeys.JOURNEYS}
    for journey in journeys.JOURNEYS:
        assert PICTURED[journey.id][0] in {s.id for s in journey.steps}


@pytest.mark.e2e
def test_the_tour_takes_the_page_to_every_stage_of_the_chain(page, simulated, walkthrough):
    url = simulated["url"]
    story = walkthrough(
        ordinal="39",
        slug="the-chain-a-stage-at-a-time",
        title="The chain, a stage at a time",
        intro=(
            "The [tour](34-the-tour.md) takes the page to every stage of every journey, "
            "in the order of the chain the page manages. A part is designed, then made "
            "on the printer or cut on the router. The router is calibrated by a piece it "
            "cut, measured by hand. The board a machine runs on is flashed. A deck's "
            "knobs move the machines. The site is brought up and watched. A print is "
            "watched by the family's members through a camera and a microphone at the "
            "printer. A photographed drawing is read into shapes, which stand up as "
            "parts to design. A printer's bed is levelled by shims computed from its "
            "readings. A machine is set up as it is built, its numbers kept for it, and "
            "upgraded when it changes. Its end mill or its nozzle is changed. Cut a part has a worked "
            "example, a badge composed in the badges site, saved, cut on the router and fed "
            "back. Design a part has two, shown inside "
            "it in the Tour box: a badge composed in a window, as a face, a word or an emoji, and a "
            "hose, two ends joined by an adapter the server derives between them. Each "
            "journey hands the next what it made, and the box names where a stage goes on. Under each journey is what the Tour box said "
            "the page did to stand on each stage, then what the page said of it. "
            "[docs/tour.md](../docs/tour.md) is the reference."
        ),
        runtime=(
            "It drives a real browser against `apothecary serve --simulated`, started as "
            "the reader starts it. The server has a simulated printer, router, devkit and "
            "Stream Deck, the scripted firmware tools, and a script that answers as "
            "OrcaSlicer's command line does. Every Python process of that server refuses a "
            "real serial port."
        ),
        does_not_show=[
            "**Anything armed, started, sent or made.** Those are done at a stage and "
            "not by the tour: ▶ Print, ▶ Cut, Upload, GO, a knob turned, Picture › Make. "
            "Each has its own page, named at its stage in the Tour box.",
            "**A machine that is not there.** Where a stage's board is not pinned or not "
            "connected, the page stops short and says what the stage needs. [Page "
            "34](34-the-tour.md) shows it.",
            "**A camera's picture.** The tour does not point a browser's camera. Pages "
            "01 to 03 go through it.",
            "**What changes on every run.** Moments are blanked in the pictures and "
            "left out of the words.",
        ],
        browser_suite_only=True,
    )
    box = page.locator(BOX)
    did = box.locator(".tour-pop-did li")
    title = box.locator(".tour-pop-title")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    open_garage(page, url)
    page.locator("#tour-pop-open").click()
    expect(box).to_be_visible()
    served = httpx.get(f"{url}/tour", timeout=15.0).json()["journeys"]
    assert [j["id"] for j in served] == [j.id for j in journeys.JOURNEYS]

    made = None
    # The box lists each journey that is no worked example, and shows a worked example's
    # stages inside the journey it is an example of, after that journey's own and any
    # example before it, named for what it is of.
    heads = [j for j in journeys.JOURNEYS if not j.example_of]
    for journey in journeys.JOURNEYS:
        said_of = []
        done = []
        parent = journeys.by_id(journey.example_of) if journey.example_of else journey
        # A worked example is named for what it is of, its stages numbered from its first.
        named = journey.example if journey.example_of else journey.name
        chip = ".tour-pop-stages button[data-stage='{}']"
        for n, step in enumerate(journey.steps):
            # The journey chosen takes the page to its first stage; Next › each one after.
            # A worked example's first stage is chosen among its journey's stages.
            if n == 0:
                box.locator(".tour-pop-journeys").select_option(value=str(heads.index(parent)))
                if journey.example_of:
                    _taken_to(page, parent.steps[0].id)
                    box.locator(chip.format(f"{journey.id}/{step.id}")).click()
            else:
                if "folded" in (box.get_attribute("class") or ""):
                    said = did.all_text_contents()
                    pytest.fail(f"the box is folded at {title.inner_text()}: it says {said}")
                box.get_by_role("button", name="Next", exact=True).click()
            expect(title).to_have_text(f"{named} · {n + 1}. {step.label}")
            _taken_to(page, step.id)
            expect(box.locator(".tour-pop-needs")).to_be_empty()
            _shown(page, step.forward[0])
            STANDS[journey.id, step.id](page)
            said = [_words(t) for t in did.all_text_contents()]
            done += said[:-1]
            said_of.append(
                f"{n + 1} {step.label}: "
                + ("; ".join(said[:-1]) or "nothing more to do")
                + f"\n    {said[-1]}"
            )
        for expected in DID[journey.id]:
            assert any(expected in d for d in done), (journey.id, expected, done)

        # Back on the stage its picture is of: chosen among the journey's stages, the page
        # taken there again with nothing left to do but what its windows need.
        stage, heading, words = PICTURED[journey.id]
        box.locator(chip.format(f"{journey.id}/{stage}")).click()
        _taken_to(page, stage)
        STANDS[journey.id, stage](page)
        page.mouse.move(640, 700)
        settled(page)
        # What the picture of a journey leaves unpictured because the page does not hold it
        # still: the marks' badges on the whiteboard come and go as the occlusion test fades
        # them; Selected is the deck's piece or the printer the deck chose, and shows a device
        # to pin or the deck's own button, as the poll and the choice fall.
        marks = {"drawing": (".world-badge",), "hands": (".panel[data-panel='selected']",)}
        marks = marks.get(journey.id, ())
        story.shows(heading, words, shown="\n".join(said_of), blank=(*CHANGING, *marks))
        # The pieces made from the whiteboard's shapes, read while its site is open: a
        # journey after it stands in another.
        if journey.id == "drawing":
            made = _drawn(page).get("made")

    # Nothing armed, nothing started, no piece made, no word given, nothing filed, no real
    # port touched.
    with httpx.Client(base_url=url, timeout=15.0) as http:
        assert http.get("/firmware/printers/armed").json() == {"armed": {}}
        assert http.get("/cabinet").json() == {"parts": []}
        assert (
            http.get("/firmware/printers/print", params={"port": PRINTER}).json()["running"]
            is False
        )
        assert http.get("/tour/feedback").json() == {"feedback": []}
    assert made == {}
    assert errors == []
    assert not simulated["touched"].exists() or simulated["touched"].read_text() == ""
