"""The page's journeys: the paths a person takes through its windows.

A journey's windows are laid out together as a view, as each focused system's are
(systems.py), defined on the page from this registry by static/systems.js and laid
out by the tour going to a stage of it: ⚙ View and the ring's Panels › Windows list
the systems' views alone, so a journey is chosen in one place.
docs/plans/journeys-2026-11-11.md plans them.

A view is written as a system's is (systems.py's ``Layout``): window ids, a
``stack`` of tabs, a ``row`` or ``column`` of them, the world's window as
``{"world": True}``. A window the page has not got when the view is laid out --
a board's Machine while none is open -- is left out of it.

A journey is chosen and stepped in the Tour box (static/widgets/tour_popover.js,
tour.py), and nowhere else: its steps numbered there, the one a person is on marked,
‹ and › going to the one before and after. A step brings its windows forward, the one
it is about first; choosing a window it owns -- its tab, ⊞ Windows or a stack's + --
moves the box to it. The box closed, the journey is left, its windows where they are.

The journeys are in the order of the chain the page manages, each handing the next
what it made: a part designed; the part made on a printer, or cut on a router; the
router trued by a piece it cut, measured by hand; the board that runs a machine built,
flashed and heard; a deck's knobs on the machines;
the site brought up a step at a time through the family's hub, then watched; a print
watched by the family's members, a camera and a microphone at the printer; a
drawing photographed into pieces, which are parts to design; the shims that level a
printer's bed, computed from its readings, a part to print; a badge composed in a
window, a face or a word, to print or cut; and two ends joined by an adapter the server
derives between them, a part to print.

The tour takes the page to a stage by its ``puts``: what the page does to stand where
the stage is, each a verb the page already has and its subject, done only where it is
not so already (the template's ``stagePut``). Each journey names the site its subjects
stand in, which the tour opens first where another is open, so a stage is the same
from wherever a person opens the tour. None arms, starts or sends anything, and
none supplies what is a person's to bring -- a board plugged in, a photograph taken:
where that is missing the rest is left, the stage is entered all the same, and the
page says what the stage needs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

from .site_names import UNIVERSE
from .systems import FAMILY, PART, Layout


@dataclass(frozen=True)
class Step:
    id: str
    # Its name in the Tour box, after its number.
    label: str
    # The tour's words for the stage, and the status line's as it is entered.
    hint: str
    # The windows entering it brings forward, the one it is about first: that one is
    # in front where two share a stack. A closed one is opened again.
    forward: Tuple[str, ...]
    # The windows that say a person is on it, when chosen. Each window is one step's.
    owns: Tuple[str, ...] = ()
    # Whether entering it draws the path of the file the machine has chosen, as the
    # Machine view does.
    draws: bool = False
    # The walkthrough steps that go through it, ``page.md#step``, and the pages that
    # show it whole, ``page.md``: what the tour gives a person to try while on it
    # (apothecary/tour.py).
    shown_by: Tuple[str, ...] = ()
    # What the tour does to take the page to it, after its journey's ``staged_on``: (verb,
    # subject) pairs, in order.
    puts: Tuple[Tuple[str, str], ...] = ()
    # Whether it stands without what its journey is staged on: Flash a board's Bench
    # builds a sketch with no board there, so a board missing is not its need, and its
    # own puts are done all the same.
    stands_alone: bool = False


# What takes the page to a stage, each as a person would do it (the template's stagePut):
#   pin       a board on a port pinned to a piece, ``piece:port``, as Pin in the
#             piece's Device section does, where that port is listed: a piece with
#             no board pinned and no such port says to pin one
#   machine   a piece's Machine opened, the piece chosen first: with no board
#             connected, as the site plans it
#   part      a piece chosen
#   makes     the open Machine's Print window naming a piece under makes, and the file kept
#             made from it chosen where one is kept: nothing is sliced
#   file      the open Machine keeping a file for a part: sliced, or its toolpath
#             written, where none is kept
#   feedback  a part's cabinet in Part › Feedback, the piece chosen first, as its
#             Part › View › Feedback does; a part no piece of the site stands for -- one
#             a machine makes, as the router's 😮 -- by its name, as the window's pieces
#             reach it
#   fit       a piece chosen and framed in the world, as f does
#   edit      a part's editor opened, as Part › Edit does
#   scad      a part's SCAD in its window, as Part › View › SCAD editor does
#   bench     the Bench opened on a piece's sketch, as Device › Flash sketch does
#   working   the Workspace opened on a machine, or on the site ("")
#   picture   a picture of the folder pinned at a piece, ``piece:file``, and framed
#             where it lies
#   shapes    the shapes of the picture drawn at a piece found, ``piece:finder``
PUTS = (
    "pin",
    "machine",
    "part",
    "makes",
    "file",
    "feedback",
    "fit",
    "edit",
    "scad",
    "bench",
    "working",
    "picture",
    "shapes",
)


# The site every journey is staged in: the bench's own, whose pieces and machines
# their puts name.
SITE = "garage"


@dataclass(frozen=True)
class Journey:
    id: str
    title: str
    # The group of windows it is mostly in, whose colour its view's cell on the ring
    # wears; a journey with no cell there is drawn in no colour.
    group: str
    # The window its view needs open first, the page's own for a subject, and how
    # that subject is opened: until it is, the view is greyed and says so.
    requires: str
    opened_by: str
    view: Layout
    # What the tour calls it: what a person does and to what, the title's verb and one
    # thing (Design a part, Print a part).
    name: str = ""
    steps: Tuple[Step, ...] = ()
    # What the tour does for every stage of it, before the stage's own ``puts``: the
    # machine whose window it opens and the piece it chooses.
    staged_on: Tuple[Tuple[str, str], ...] = ()
    # The ids of the journeys it was made of, whose stages it keeps under their own
    # ids: a word kept on one of theirs is this journey's stage's (tour.feedback).
    made_of: Tuple[str, ...] = ()
    # The site its subjects stand in -- the pieces and machines its puts name -- which
    # the tour opens first where another is open: the garage, or the universe, where
    # every part stands.
    site: str = SITE


def _machine_view(*beside_the_machine: str, active: str) -> Layout:
    """The world beside a column of Site, Selected, Parameters and the chosen machine's
    windows in one stack at the column's foot."""
    return {
        "row": [
            {"world": True, "size": 62},
            {
                "column": [
                    {
                        "stack": ["site", "problems", "pinned", "jobs", "scad"],
                        "size": 16,
                        "active": "site",
                    },
                    {"stack": ["selected"], "size": 18},
                    {"stack": ["part-parameters"], "size": 36},
                    {"stack": ["machine", *beside_the_machine], "size": 30, "active": active},
                ],
                "size": 38,
            },
        ]
    }


# Design a part: chosen among the site's pieces, its numbers in Parameters, its text in
# the SCAD editor, what was saved and applied, and whether it is ready. The Part
# system's own view (systems.py). What it hands on is a part a machine can make.
DESIGN = Journey(
    id="design",
    title="Design",
    group="Part",
    requires="selected",
    opened_by="a piece's row in Site",
    view=PART.view,
    name="Design a part",
    staged_on=(("part", "footpedal"),),
    steps=(
        Step(
            "choose",
            "Choose",
            "the part, among the site's pieces: what it is drawn from, and its envelope",
            forward=("site", "selected"),
            owns=("site",),
            puts=(("fit", "footpedal"),),
        ),
        Step(
            "numbers",
            "Numbers",
            "its numbers as controls in Parameters: staged, checked, then Apply in Selected",
            forward=("part-parameters", "selected"),
            owns=("selected", "part-parameters"),
            puts=(("edit", "footpedal"),),
            shown_by=(
                "04-designing-a-part.md#1",
                "04-designing-a-part.md#2",
                "04-designing-a-part.md#3",
                "08-fitting.md",
                "11-contested-numbers.md",
            ),
        ),
        Step(
            "text",
            "Text",
            "its SCAD in the editor: checked as typing stops, rendered once it reads",
            forward=("part-scad",),
            owns=("part-scad", "scad"),
            puts=(("scad", "footpedal"),),
            shown_by=(
                "06-editing-a-parts-scad.md#2",
                "06-editing-a-parts-scad.md#3",
                "06-editing-a-parts-scad.md#4",
                "17-a-part-that-computes-itself.md",
            ),
        ),
        Step(
            "kept",
            "Kept",
            "every variant saved of it, in Variants, and what this tab applied, in History: "
            "each drawn again from its row",
            forward=("part-variants", "part-history"),
            owns=("part-variants", "part-history"),
            puts=(("edit", "footpedal"),),
            shown_by=(
                "06-editing-a-parts-scad.md#7",
                "04-designing-a-part.md#11",
                "07-a-part.md",
            ),
        ),
        Step(
            "ready",
            "Ready",
            "whether the part is ready to make, in its Readiness; the header's Layout valid "
            "and Problems speak of the site's layout, not of the part",
            forward=("part-readiness", "problems"),
            owns=("part-readiness", "problems"),
            puts=(("edit", "footpedal"),),
            shown_by=(
                "12-ready-to-build.md",
                "13-status-and-progress.md",
                "14-problems-and-solutions.md",
            ),
        ),
    ),
)


# Print a part on a machine: a part chosen in Site at the numbers Design a part gave it,
# in Parameters, the machine's Print window to slice it and draw its path, the job in Jobs, and the piece
# printed measured or looked at in its part's cabinet, Part › Feedback, either fed back
# to the printer (docs/print-tuning.md). The machine's window, its Print window and the
# part's Feedback share a stack at the column's foot, Print in front: the windows its
# stages name and no other. Its stages that are Cut a part's too -- Choose, See, the one
# that starts the job, Measure -- say the same things the same way.
MAKE = Journey(
    id="make",
    title="Print",
    group="Machine",
    requires="machine",
    opened_by="a machine's badge or its row in Site, or Slice on a part's ring",
    view=_machine_view("machine-print", "part-feedback", active="machine-print"),
    name="Print a part",
    staged_on=(("machine", "printer_1"), ("part", "footpedal"), ("makes", "footpedal")),
    steps=(
        Step(
            "choose",
            "Choose",
            "a part, among the site's pieces, at the numbers Design a part gave it in Parameters",
            forward=("site", "selected"),
            owns=("site", "problems", "pinned", "scad", "selected", "part-parameters"),
        ),
        Step(
            "slice",
            "Slice",
            "the machine's Print window: the part under makes, then Slice",
            forward=("machine-print",),
            owns=("machine-print",),
            shown_by=("03-a-picture-to-a-print.md#7",),
        ),
        Step(
            "see",
            "See",
            "the slice's path drawn on the bed, a layer at a time under the preview's slider",
            forward=("machine-print",),
            draws=True,
            puts=(("file", "footpedal"),),
            shown_by=("34-the-tour.md#4",),
        ),
        Step(
            "print",
            "Print",
            "control armed in the Machine, ▶ Print, the job in Jobs",
            forward=("machine-print", "jobs"),
            owns=("machine", "jobs"),
            shown_by=("03-a-picture-to-a-print.md#8", "03-a-picture-to-a-print.md#9"),
        ),
        Step(
            "measure",
            "Measure",
            "the piece printed, in its part's cabinet, Part › Feedback: each feature it names "
            "typed under measured -- or its label clicked on the part, Measure shown in "
            "Layers -- and checked against its design, or each fault marked under seen, "
            "filed; Take turn takes either into the printer's next slices",
            forward=("part-feedback",),
            owns=("part-feedback",),
            shown_by=(
                "55-a-printed-piece-checked-against-its-design.md#1",
                "54-a-print-that-stopped.md#1",
                "46-a-printer-tuned-from-its-prints.md",
                "50-a-printer-tuned-from-what-it-shows.md",
            ),
            puts=(("file", "footpedal"), ("feedback", "footpedal")),
        ),
    ),
)


# Cut a part on the router: the same path as Print a part's through another machine. The part
# says how it is cut, the router's Cut window writes its toolpath and draws it on the
# table, the router says what it needs before it moves, the cut is a job, and the piece
# cut is measured in its part's cabinet, Part › Feedback, its tool's allowance fed back
# to the router.
CUT = Journey(
    id="cut",
    title="Cut",
    group="Machine",
    requires="machine",
    opened_by="the router's badge or its row in Site, or Toolpath on a part's ring",
    view=_machine_view(
        "machine-print",
        "part-feedback",
        "machine-status",
        "machine-level",
        active="machine-print",
    ),
    name="Cut a part",
    staged_on=(("machine", "cnc_router"), ("part", "router_coupon"), ("makes", "router_coupon")),
    steps=(
        Step(
            "choose",
            "Choose",
            "a part that says how it is cut, among the site's pieces",
            forward=("site", "selected"),
            owns=("site", "problems", "pinned", "scad"),
            shown_by=("20-a-part-through-the-router.md",),
        ),
        Step(
            "toolpath",
            "Toolpath",
            "the router's Cut window: the part under makes, then Toolpath",
            forward=("machine-print",),
            owns=("machine-print",),
            shown_by=("24-a-cut-from-the-card.md#1", "24-a-cut-from-the-card.md#2"),
        ),
        Step(
            "see",
            "See",
            "the toolpath drawn on the table, a pass at a time under the preview's slider",
            forward=("machine-print",),
            draws=True,
            puts=(("file", "router_coupon"),),
            shown_by=("24-a-cut-from-the-card.md#3", "21-a-toolpath-previewed.md"),
        ),
        Step(
            "needs",
            "Needs",
            "what the router needs before it moves: its state, its pins, each axis's home",
            forward=("machine-status", "machine"),
            owns=("machine-status", "machine-level"),
            shown_by=(
                "31-what-the-router-needs.md#3",
                "31-what-the-router-needs.md#5",
                "31-what-the-router-needs.md#6",
                "19-the-router.md",
            ),
        ),
        Step(
            "cut",
            "Cut",
            "control armed in the Machine, the work zeroed, ▶ Cut, the job in Jobs",
            forward=("machine-print", "jobs"),
            owns=("machine", "jobs"),
            shown_by=(
                "24-a-cut-from-the-card.md#5",
                "24-a-cut-from-the-card.md#6",
                "24-a-cut-from-the-card.md#8",
            ),
        ),
        Step(
            "measure",
            "Measure",
            "the piece cut, in its part's cabinet, Part › Feedback: each size it names "
            "typed under measured, checked against what was designed, filed, and the "
            "tool's allowance kept for the router's next toolpaths",
            forward=("part-feedback",),
            owns=("part-feedback",),
            puts=(("file", "router_coupon"), ("feedback", "router_coupon")),
            shown_by=("56-a-router-calibrated-by-a-face.md#4", "20-a-part-through-the-router.md"),
        ),
    ),
)


# Calibrate a router: the piece made to be measured, cut, measured, and fed back. The 😮 of
# parts/router_emoji is no piece of the site, a part the router makes: chosen under makes
# in its Cut window, its toolpath written and drawn, saying what a person measures of the
# piece; cut; its eye, mouth and face read across with calipers and typed in its cabinet,
# Part › Feedback; and the tool's allowance they give kept for the router, which its next
# toolpath takes (docs/cam.md, measured by hand, fed back).
CALIBRATE = Journey(
    id="calibrate",
    title="Calibrate",
    group="Machine",
    requires="machine",
    opened_by="the router's badge or its row in Site, then router_emoji under makes in its Cut window",
    view=_machine_view("machine-print", "part-feedback", active="machine-print"),
    name="Calibrate a router",
    staged_on=(("machine", "cnc_router"), ("makes", "router_emoji")),
    steps=(
        Step(
            "choose",
            "Choose",
            "the 😮 under makes in the router's Cut window: a face cut around, two eyes and a "
            "mouth bored, each a circle calipers read across",
            forward=("machine-print",),
            owns=("machine-print",),
            shown_by=("56-a-router-calibrated-by-a-face.md#1",),
        ),
        Step(
            "toolpath",
            "Toolpath",
            "Toolpath writes its cut and draws it on the table, and says what to measure of "
            "the piece: an eye, the mouth, the face",
            forward=("machine-print",),
            draws=True,
            puts=(("file", "router_emoji"),),
            shown_by=("56-a-router-calibrated-by-a-face.md#2",),
        ),
        Step(
            "cut",
            "Cut",
            "control armed in the Machine, the work zeroed, ▶ Cut, the job in Jobs; at its end "
            "the piece's drawer opens in Part › Feedback",
            forward=("machine-print", "jobs"),
            owns=("machine", "jobs"),
            shown_by=("56-a-router-calibrated-by-a-face.md#3",),
        ),
        Step(
            "measure",
            "Measure",
            "the 😮 cut, in its cabinet, Part › Feedback: an eye, the mouth and the face "
            "across, typed under measured, Keep: each checked against what was designed, filed",
            forward=("part-feedback",),
            owns=("part-feedback",),
            puts=(("file", "router_emoji"), ("feedback", "router_emoji")),
            shown_by=(
                "56-a-router-calibrated-by-a-face.md#4",
                "20-a-part-through-the-router.md",
            ),
        ),
        Step(
            "kept",
            "Kept",
            "the tool's allowance kept for this router and its tool: Toolpath again takes it, "
            "tool_allowance measured, the face's path a little further out",
            forward=("machine-print", "part-feedback"),
            puts=(("file", "router_emoji"),),
            shown_by=("56-a-router-calibrated-by-a-face.md#5",),
        ),
    ),
)


# Flash a board: the firmware a machine runs. The board on its port pinned to
# its piece, the piece's sketch on the Bench with its builds, the devkit's Flashing
# window where it is built and uploaded, and its Sketch and Log, where what it says is
# heard. The port is the simulated devkit's (simulated.py's DEVKIT).
BOARD = Journey(
    id="board",
    title="Flash",
    group="Machine",
    requires="machine",
    opened_by="a board's ring, Device › Open",
    view={
        "row": [
            {"world": True, "size": 36},
            {
                "column": [
                    {"stack": ["machine"], "size": 28},
                    {
                        "stack": ["machine-sketch", "machine-flashing"],
                        "size": 36,
                        "active": "machine-sketch",
                    },
                    {"stack": ["machine-log"], "size": 36},
                ],
                "size": 32,
            },
            {
                "column": [
                    {"stack": ["bench"], "size": 62},
                    {"stack": ["selected", "site"], "size": 38, "active": "selected"},
                ],
                "size": 32,
            },
        ]
    },
    name="Flash a board",
    staged_on=(("pin", "esp32_blink:/dev/ttyFAKE2"), ("machine", "esp32_blink")),
    steps=(
        Step(
            "pin",
            "Pin",
            "the board on its port pinned to its piece, in Selected: which device is which",
            forward=("selected", "site"),
            owns=("selected", "site"),
            puts=(("fit", "esp32_blink"),),
        ),
        Step(
            "bench",
            "Bench",
            "the part's sketch on the Bench: each build of it with its toolchain, and Compile",
            forward=("bench",),
            owns=("bench",),
            puts=(("bench", "esp32_blink"),),
            stands_alone=True,
            shown_by=("05-firmware.md#1", "05-firmware.md#2", "05-firmware.md#6"),
        ),
        Step(
            "flash",
            "Flash",
            "the board's Flashing window: the sketch built and uploaded to its port, after asking",
            forward=("machine-flashing", "machine"),
            owns=("machine-flashing", "machine"),
            shown_by=("05-firmware.md#3", "05-firmware.md#5", "05-firmware.md#7"),
        ),
        Step(
            "hear",
            "Hear",
            "its Sketch and its Log: what it should run, and what it was heard saying",
            forward=("machine-sketch", "machine-log"),
            owns=("machine-sketch", "machine-log"),
            shown_by=("05-firmware.md#4", "05-firmware.md#8"),
        ),
    ),
)


# Drive a machine: the Stream Deck +, drawn by the server, whose knobs jog the
# machine chosen on it once that machine's control is armed, and whose screens show what
# each machine is doing.
HANDS = Journey(
    id="hands",
    title="Drive",
    group="Tools",
    requires="deck",
    opened_by="⊞ Windows › Deck, or Open Deck on the stream_deck piece",
    view={
        "row": [
            {"world": True, "size": 40},
            {"stack": ["deck"], "size": 28},
            {
                "column": [
                    {"stack": ["machine", "machine-status"], "size": 62, "active": "machine"},
                    {"stack": ["selected", "site"], "size": 38, "active": "selected"},
                ],
                "size": 32,
            },
        ]
    },
    name="Drive a machine",
    staged_on=(("part", "stream_deck"),),
    steps=(
        Step(
            "deck",
            "Deck",
            "the Stream Deck + as the server draws it: its keys, its strip, and what it heard",
            forward=("deck", "selected"),
            owns=("deck", "selected"),
            puts=(("fit", "stream_deck"),),
            shown_by=(
                "26-the-stream-deck.md#1",
                "26-the-stream-deck.md#2",
                "26-the-stream-deck.md#3",
            ),
        ),
        Step(
            "knobs",
            "Knobs",
            "its knobs jog the machine chosen on it, once armed: the printer's Machine beside it",
            forward=("deck", "machine"),
            owns=("machine", "machine-status"),
            puts=(("machine", "printer_1"),),
            shown_by=(
                "27-the-deck-jogging-the-machines.md#1",
                "27-the-deck-jogging-the-machines.md#2",
                "27-the-deck-jogging-the-machines.md#3",
                "27-the-deck-jogging-the-machines.md#5",
            ),
        ),
        Step(
            "screens",
            "Screens",
            "its six screens, named along its strip: a tap on a name shows one, a knob pressed "
            "the next; Temps draws the printer's heaters, the Bench both machines",
            forward=("deck",),
            shown_by=(
                "41-the-deck-while-a-print-streams.md#1",
                "41-the-deck-while-a-print-streams.md#3",
                "41-the-deck-while-a-print-streams.md#4",
                "41-the-deck-while-a-print-streams.md#5",
            ),
        ),
    ),
)


# Run a site: brought up, then watched. The procedure, each step a member's of the
# family and fired through the hub on GO; the members, each with its door; the hub's
# audit of what it delivered; then the Workspace, the site as its evidence has it, and
# one machine's hour of it. The Family system's own view, as Design a part's is the
# Part's: the Procedure tall beside the world, and the Workspace and Site behind Jobs.
RUN = Journey(
    id="run",
    title="Run",
    group="Family",
    requires="procedure",
    opened_by="⊞ Windows › Procedure",
    view=FAMILY.view,
    name="Run a site",
    made_of=("bring-up", "watch"),
    steps=(
        Step(
            "steps",
            "Steps",
            "the site's procedure: each step a member's, fired through the family's hub on GO",
            forward=("procedure",),
            owns=("procedure",),
            shown_by=(
                "25-a-procedure-through-the-window.md#1",
                "25-a-procedure-through-the-window.md#2",
                "25-a-procedure-through-the-window.md#6",
                "23-a-procedure.md",
            ),
        ),
        Step(
            "members",
            "Members",
            "each member of the family: how it is reached, and its door to where its step "
            "works; joe and alfred each a window of its own beside it, driven from here",
            forward=("family-members", "procedure"),
            owns=("family-members", "family-joe", "family-alfred"),
            shown_by=(
                "25-a-procedure-through-the-window.md#9",
                "25-a-procedure-through-the-window.md#10",
                "22-the-irl-hub.md",
            ),
        ),
        Step(
            "audit",
            "Audit",
            "the hub's deliveries, newest first: each step, its member, and how it answered",
            forward=("family-deliveries", "jobs"),
            owns=("family-deliveries", "jobs"),
            shown_by=("25-a-procedure-through-the-window.md#4",),
        ),
        Step(
            "space",
            "Space",
            "the site as its evidence has it: each machine's state, heard or quiet, and its pins",
            forward=("working", "site"),
            owns=("working",),
            puts=(("working", ""),),
            shown_by=(
                "18-the-working-space.md#1",
                "32-a-quiet-board-and-a-router-s-pins.md#1",
                "32-a-quiet-board-and-a-router-s-pins.md#2",
            ),
        ),
        Step(
            "hour",
            "Hour",
            "one machine's hour: its state and heaters poll by poll, and the cameras over it",
            forward=("working", "selected"),
            owns=("selected",),
            puts=(("fit", "printer_1"), ("working", "printer_1")),
            shown_by=(
                "18-the-working-space.md#2",
                "18-the-working-space.md#3",
                "18-the-working-space.md#6",
            ),
        ),
    ),
)


# Watch a print: the site's members watching printer_1 while it prints, as the bench
# runs it. joe and alfred driven from their windows here, each handed its token by the
# hub; joe hears printer_1 through a microphone at it; the Workspace records a camera
# over it while a job streamed from here runs, which alfred reads; printer_1 homed, a
# square traced with nothing heated, then a part printed to the end; and what each
# member said of the job in its piece's drawer. The microphone, the camera and every
# press are the person's.
WATCH = Journey(
    id="watching",
    title="Watch",
    group="Family",
    requires="machine",
    opened_by="a printer's badge or its row in Site",
    view={
        "row": [
            {"world": True, "size": 62},
            {
                "column": [
                    # A member's window holds its state, its choices and its acts:
                    # room for them whole, taken from the Workspace and the Machine.
                    {
                        "stack": ["family-joe", "family-alfred", "family-members"],
                        "size": 34,
                        "active": "family-joe",
                    },
                    {"stack": ["working", "jobs"], "size": 30, "active": "working"},
                    {
                        "stack": ["machine", "machine-print", "part-feedback"],
                        "size": 36,
                        "active": "machine",
                    },
                ],
                "size": 38,
            },
        ]
    },
    name="Watch a print",
    staged_on=(("machine", "printer_1"),),
    steps=(
        Step(
            "tokens",
            "Tokens",
            "the members watching, each in a window of its own beside Members: Hand alfred a "
            "token in Family › alfred, then Start following, and Hand joe a token in Family › "
            "joe -- the hub gives each its own, shown nowhere -- and Members says both hold one",
            forward=("family-alfred", "family-members"),
            owns=("family-alfred", "family-members"),
        ),
        Step(
            "mic",
            "Mic",
            "joe's window: At the machine printer_1.frame_system.mainboard, the microphone at "
            "the printer chosen by its name, not the camera's own, and Test the microphone "
            "saying how loud it hears the printer; Listens when joe starts yes, then Start "
            "listening, and the preview under it says what joe heard last",
            forward=("family-joe",),
            owns=("family-joe",),
        ),
        Step(
            "camera",
            "Camera",
            "printer_1's hour in the Workspace: Add a camera above printer_1, and camera_1's "
            "device chosen in its row; kept open, the window records it while a job "
            "streamed from here runs",
            forward=("working",),
            owns=("working",),
            puts=(("fit", "printer_1"), ("working", "printer_1")),
            shown_by=("18-the-working-space.md#3", "18-the-working-space.md#4"),
        ),
        Step(
            "home",
            "Home",
            "control armed in printer_1's Machine, then Home all: the server started again "
            "forgets that it was homed",
            forward=("machine",),
            owns=("machine",),
            shown_by=("25-a-procedure-through-the-window.md#7",),
        ),
        Step(
            "square",
            "Square",
            "nothing heated: Print from here › Choose File › docs/validation/"
            "dry-run-square.gcode, then ▶ Print, and the head traces a square 10 mm over the "
            "bed; joe's window counts the job heard of, the Workspace says it records",
            forward=("machine-print", "jobs"),
            owns=("machine-print",),
        ),
        Step(
            "print",
            "Print",
            "a part under makes, Slice, then ▶ Print, to the end: the Machine says each "
            "stage as it comes -- homing, heating, first layer, printing, parked for the "
            "camera every 10 layers as the Print window's camera row keeps it, done -- and "
            "the job is in Jobs",
            forward=("machine-print", "jobs"),
            owns=("jobs",),
            puts=(("makes", "footpedal"),),
            shown_by=(
                "03-a-picture-to-a-print.md#7",
                "03-a-picture-to-a-print.md#8",
                "03-a-picture-to-a-print.md#9",
            ),
        ),
        Step(
            "heard",
            "Heard",
            "the piece's drawer in Part › Feedback, once its job ends: under how it was made, "
            "what the members said of the job, joe what it heard of each stage, alfred what "
            "camera_1 recorded of each and what it missed",
            forward=("part-feedback",),
            owns=("part-feedback",),
            puts=(("feedback", "footpedal"),),
            shown_by=("54-a-print-that-stopped.md#3", "51-a-part-s-cabinet.md"),
        ),
    ),
)


# Read a drawing: the whiteboard on the wall, a photograph of it pinned and
# squared, its strokes found as shapes, its marks sorted, a model asked and never
# trusted, and the shapes ready to stand up as pieces: parts, to design.
DRAWING = Journey(
    id="drawing",
    title="Read",
    group="Pictures",
    requires="pictures",
    opened_by="⊞ Windows › Pictures",
    view={
        "row": [
            {"world": True, "size": 52},
            {
                "column": [
                    {
                        "stack": ["pictures", "marks", "models"],
                        "size": 58,
                        "active": "pictures",
                    },
                    {"stack": ["selected", "site"], "size": 42, "active": "selected"},
                ],
                "size": 48,
            },
        ]
    },
    name="Read a drawing",
    staged_on=(("part", "whiteboard"),),
    steps=(
        Step(
            "board",
            "Board",
            "the whiteboard on the garage's wall: a place a picture can lie",
            forward=("selected", "site"),
            owns=("site",),
            puts=(("fit", "whiteboard"),),
            shown_by=("30-a-whiteboard-round-twice-through-the-page.md#1",),
        ),
        Step(
            "picture",
            "Picture",
            "a photograph of it pinned there: squared to it, sized by it, laid in front",
            forward=("pictures", "selected"),
            owns=("pictures",),
            puts=(("picture", "whiteboard:whiteboard.png"),),
            shown_by=(
                "30-a-whiteboard-round-twice-through-the-page.md#2",
                "28-a-whiteboard-to-a-model.md",
            ),
        ),
        Step(
            "shapes",
            "Shapes",
            "each closed stroke outlined as a shape, with a word for it and how sure it is",
            forward=("selected",),
            owns=("selected",),
            puts=(("picture", "whiteboard:whiteboard.png"), ("shapes", "whiteboard:outline")),
            shown_by=("30-a-whiteboard-round-twice-through-the-page.md#3",),
        ),
        Step(
            "marks",
            "Marks",
            "each mark sorted, a diagram's or writing; the corners it was squared from",
            forward=("marks",),
            owns=("marks",),
            puts=(("picture", "whiteboard:whiteboard.png"), ("shapes", "whiteboard:outline")),
            shown_by=(
                "30-a-whiteboard-round-twice-through-the-page.md#4",
                "37-marks-worn-in-the-world.md#1",
                "38-a-whiteboard-s-corners.md#1",
            ),
        ),
        Step(
            "models",
            "Models",
            "an image model asked about a shape chosen on the picture, and never trusted",
            forward=("models",),
            owns=("models",),
            puts=(("picture", "whiteboard:whiteboard.png"), ("shapes", "whiteboard:outline")),
            shown_by=(
                "35-the-models-window.md#1",
                "35-the-models-window.md#3",
                "35-the-models-window.md#4",
                "36-the-models-window-narrow-and-wide.md#2",
            ),
        ),
        Step(
            "pieces",
            "Pieces",
            "Picture › Make stands each shape up as a piece: a part, to design and to make",
            forward=("selected", "site"),
            puts=(("picture", "whiteboard:whiteboard.png"), ("shapes", "whiteboard:outline")),
            shown_by=(
                "30-a-whiteboard-round-twice-through-the-page.md#5",
                "29-a-whiteboard-round-twice.md",
            ),
        ),
    ),
)


# Compose a badge: a face drawn after its emoji, or a word in a font, engraved in a plate
# (parts/badge), in the Badge window; its numbers in Parameters, drawn in the world; then
# ⚒ Print or ⚒ Cut takes the badge drawn to the first printer or router that makes it, in
# the garage, where Print a part or Cut a part goes on. It stands in the universe, where
# every part stands.
COMPOSE = Journey(
    id="compose",
    title="Compose",
    group="Part",
    requires="selected",
    opened_by="the badge's row in the universe's Site, and ⊞ Windows › Badge",
    view={
        "row": [
            {"world": True, "size": 58},
            {
                "column": [
                    {"stack": ["badge"], "size": 42},
                    {"stack": ["selected", "site"], "size": 22, "active": "selected"},
                    {
                        "stack": ["part-parameters", "part-readiness"],
                        "size": 36,
                        "active": "part-parameters",
                    },
                ],
                "size": 42,
            },
        ]
    },
    name="Compose a badge",
    site=UNIVERSE,
    staged_on=(("edit", "badge"),),
    steps=(
        Step(
            "pick",
            "Pick",
            "a face drawn after its emoji, or the word, in the Badge window: each a cell of "
            "the badge's ring, Part › View › Badge, staged and drawn",
            forward=("badge", "selected"),
            owns=("badge", "selected"),
            shown_by=("57-a-badge-composed.md",),
        ),
        Step(
            "shape",
            "Shape",
            "the word typed and its font chosen, or the face's size, in the Badge window; "
            "its depth and plate in Parameters; drawn once the controls rest",
            forward=("badge", "part-parameters"),
            owns=("part-parameters", "part-readiness"),
            shown_by=("57-a-badge-composed.md",),
        ),
        Step(
            "make",
            "Make",
            "⚒ Print takes the badge drawn to the first printer that makes it, ⚒ Cut a face "
            "to the router: there Print a part or Cut a part goes on",
            forward=("badge",),
            owns=("site",),
            shown_by=("57-a-badge-composed.md",),
        ),
    ),
)


# Join a hose: two ends, each one part at its numbers -- a preset chosen, what calipers
# read typed over it -- and the adapter between them derived by the server, drawn, and
# each end's fit said; its numbers adjusted, each fit said again. It stands in the
# universe, where the port part and the adapter are. What it hands on is the adapter,
# which ⚒ Make takes to a printer, where Print a part goes on.
JOIN = Journey(
    id="join",
    title="Join",
    group="Part",
    requires="selected",
    opened_by="a part's row in Site, and ⇄ Adapter in its Selected",
    view=PART.view,
    name="Join a hose",
    site=UNIVERSE,
    steps=(
        Step(
            "ends",
            "Ends",
            "each end one part at its numbers: a preset chosen in Parameters, what calipers "
            "read typed over it; ⇄ Adapter in Selected keeps the first",
            forward=("part-parameters", "selected"),
            owns=("part-parameters",),
            puts=(("edit", "dust_port"),),
            shown_by=("43-parts-that-meet.md",),
        ),
        Step(
            "adapter",
            "Adapter",
            "⇄ Adapter again at the other end's numbers: the adapter between them derived, "
            "drawn, and each end's fit said in Selected",
            forward=("selected",),
            owns=("selected",),
            puts=(("edit", "dust_port"),),
            shown_by=("43-parts-that-meet.md",),
        ),
        Step(
            "ready",
            "Ready",
            "its numbers adjusted and each fit said again after Apply; whether it is ready "
            "to print; ⚒ Make takes it to a printer, where Print a part goes on",
            forward=("part-readiness", "selected"),
            owns=("part-readiness", "problems"),
            puts=(("edit", "hose_adapter"),),
            shown_by=("43-parts-that-meet.md",),
        ),
    ),
)


# Level a bed: printer_1's bed heated and probed twice, the two runs set against each
# other for the floor a shim must clear, what the shims fit measured at the bench and
# kept for the printer, the shims that lift its low corners to the highest computed and
# drawn at its screws, handed to Print a part, each shim's thickness read against its
# design (Part › Feedback, the Measure layer), fitted, and the bed probed again and set
# against what it was. Heating, probing, measuring and fitting are a person's: a stage
# that needs one says so, and the tour does none of them. What it hands on is the shims,
# a part to print, as Join a hose hands on its adapter.
LEVEL = Journey(
    id="level",
    title="Level",
    group="Machine",
    requires="machine",
    opened_by="a printer's badge or its row in Site, then Panels › Machine › Bed",
    view=_machine_view(
        "bed-runs",
        "bed-differences",
        "bed-fixes",
        "bed-history",
        "machine-print",
        active="bed-runs",
    ),
    name="Level a bed",
    staged_on=(("machine", "printer_1"),),
    steps=(
        Step(
            "heat",
            "Heat",
            "the bed on at the loaded filament's printing temperature, control armed in the "
            "Machine, then about ten minutes' soak: the plate and the probe move as they warm",
            forward=("machine",),
            owns=("machine",),
            shown_by=("52-shims-that-level-a-bed.md",),
        ),
        Step(
            "probe",
            "Probe",
            "▤ Probe hot in Runs: the bed heated, held and probed twice; each run in Runs, "
            "heated or cold, the one chosen drawn over the bed",
            forward=("bed-runs", "machine"),
            owns=("bed-runs",),
            puts=(("fit", "printer_1"),),
            shown_by=("53-a-bed-levelled-in-the-page.md#1",),
        ),
        Step(
            "compare",
            "Compare",
            "the second run less the first in Differences: the floor a shim must clear, and the "
            "bow, which no shim fixes",
            forward=("bed-differences",),
            owns=("bed-differences",),
            shown_by=("53-a-bed-levelled-in-the-page.md#2",),
        ),
        Step(
            "measure",
            "Measure",
            "what a shim fits, measured at the bench and typed in bed_shims' Parameters: the "
            "bed screw chosen, M3 or M4, and the hole typed over where it needs another; the "
            "mount's outer diameter where it meets the bed, read with calipers, as the ring; "
            "then ⇩ Keep mount in Fixes keeps both as printer_1's",
            forward=("part-parameters", "bed-fixes"),
            owns=("part-parameters", "selected"),
            puts=(("part", "bed_shims"),),
            shown_by=("53-a-bed-levelled-in-the-page.md#3",),
        ),
        Step(
            "shims",
            "Shims",
            "where each screw is, first: Home all in printer_1's Machine, the nozzle jogged "
            "over the screw, and ⌖ Here in Fixes keeps it; then each corner's shim in Fixes, "
            "drawn at its screw in the world as wide as the mount: the highest none, one "
            "under a layer or under the floor skipped",
            forward=("bed-fixes",),
            owns=("bed-fixes",),
            puts=(("fit", "printer_1"),),
            shown_by=("53-a-bed-levelled-in-the-page.md#4",),
        ),
        Step(
            "print",
            "Print",
            "Make these in Fixes: the shims rendered at their thicknesses and the mount kept, "
            "and sliced for the printer in its Print window to probe first, the bed not yet "
            "level; ▶ Print is a person's",
            forward=("machine-print", "bed-fixes"),
            owns=("machine-print",),
            shown_by=("53-a-bed-levelled-in-the-page.md#5",),
        ),
        Step(
            "fit",
            "Fit",
            "each shim's thickness clicked on bed_shims, Measure shown in Layers, what "
            "calipers read typed in its row in Part › Feedback and checked against its design; "
            "each on the mount its label names, slot first, its tab out past the mount; then "
            "the bed heated, soaked and probed twice again",
            forward=("bed-runs",),
            puts=(("feedback", "bed_shims"),),
            shown_by=("53-a-bed-levelled-in-the-page.md#6", "52-shims-that-level-a-bed.md"),
        ),
        Step(
            "after",
            "After",
            "after less before in Differences, and each reading's range in History against "
            "the bound for a stored mesh",
            forward=("bed-history", "bed-differences"),
            owns=("bed-history",),
            shown_by=("53-a-bed-levelled-in-the-page.md#7",),
        ),
    ),
)


# In the order of the chain, each handing the next what it made. Calibrate a router follows Cut a part: the router that cut
# a part is trued by a piece made to be measured. Watch a print follows Run a site: a site
# that is up is watched by its members while it prints. Level a bed, Compose a badge and Join a
# hose come last, each a part made and handed back to a machine: the shims a printer's
# readings compute, to Print a part; a badge composed in a window, to Print a part or Cut
# a part; an adapter between two ends, designed by the server, to Print a part as Design
# a part does. Join a hose is the last of all.
JOURNEYS: Tuple[Journey, ...] = (
    DESIGN,
    MAKE,
    CUT,
    CALIBRATE,
    BOARD,
    HANDS,
    RUN,
    WATCH,
    DRAWING,
    LEVEL,
    COMPOSE,
    JOIN,
)


def by_id(journey_id: str) -> Journey:
    return next(j for j in JOURNEYS if j.id == journey_id)


def _now(site: str, put: Tuple[str, str]) -> List[str]:
    """A put as the page reads it: its piece at the name it has now, however a person
    renamed it (``apothecary/renames.py``); a part's name is no piece's and stays."""
    from .renames import current

    verb, subject = put
    if verb in ("pin", "picture", "shapes") and ":" in subject:
        piece, _, rest = subject.partition(":")
        return [verb, f"{current(site, piece)}:{rest}"]
    return [verb, current(site, subject)]


def manifest(journeys: Tuple[Journey, ...] = JOURNEYS) -> List[Dict[str, Any]]:
    """Every journey (or those given: a test's own) as the page reads it: plain JSON,
    each put at the names its site's pieces have now."""
    return [
        {
            "id": j.id,
            "title": j.title,
            "group": j.group,
            "requires": j.requires,
            "opened_by": j.opened_by,
            "view": j.view,
            "name": j.name,
            "staged_on": [_now(j.site, put) for put in j.staged_on],
            "site": j.site,
            "steps": [
                {
                    "id": s.id,
                    "label": s.label,
                    "hint": s.hint,
                    "forward": list(s.forward),
                    "owns": list(s.owns),
                    "draws": s.draws,
                    "puts": [_now(j.site, put) for put in s.puts],
                    "stands_alone": s.stands_alone,
                }
                for s in j.steps
            ],
        }
        for j in journeys
    ]
