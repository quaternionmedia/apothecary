"""The page's journeys, the paths the reader takes through its windows.

A journey's windows are laid out together as a view, as each focused system's windows
are (systems.py). static/systems.js defines the views on the page from this registry.
The tour lays a journey's view out when it goes to one of the journey's stages. ⚙ View
and the ring's Panels › Windows list only the systems' views, so a journey is chosen in
one place. governance/qm/project/plans/journeys-2026-11-11.md plans the journeys.

A view is written as a system's is, in systems.py's ``Layout``: window ids, a ``stack``
of tabs, and a ``row`` or ``column`` of stacks. The world's window is
``{"world": True}``. A window the page does not have when the view is laid out is left
out of the view. A board's Machine is such a window while no Machine is open.

A journey is chosen and stepped in the Tour box. ⚒ Make pressed on a journey of
another site moves the box on to the journey of the machine the piece went to. The box's code is in
static/widgets/tour_popover.js and tour.py. The box numbers the journey's stages and
marks the one the reader is on. ‹ and › go to the stage before and after. Entering a
stage brings its windows forward, the one it is about first. Choosing a window the
stage owns moves the box to that stage. A window is chosen by its tab, by ⊞ Windows or
by a stack's +. Closing the box leaves the journey, and its windows stay where they are.

The journeys are in the order of the chain the page manages. Each hands the next what it
made:

1. A part is designed.
2. The part is made on a printer, or cut on a router.
3. The router is trued by pieces it cut as tiles, measured by hand: its tool's width, and
   how far each axis moves.
4. The board that runs a machine is built, flashed and heard.
5. A deck's knobs move the machines.
6. The site is brought up a step at a time through the family's hub, then watched.
7. The family's members watch a print through a camera and a microphone at the printer.
8. A photographed drawing is read into pieces, which are parts to design.
9. A printer is made ready before a part is printed on it: that it feeds the plastic it
   is asked for, and where its nozzle stands on the first layer.
10. The shims that level a printer's bed are computed from its readings, a part to print.
11. A badge is composed in a window, a face or a word, to print or cut.
12. Two ends are joined by an adapter the server derives between them, a part to print.

The tour takes the page to a stage by the stage's ``puts``. A put is what the page does
to stand where the stage is. Each put is a verb the page already has, with its subject.
The template's ``stagePut`` does a put only where it is not already done. Each journey
names the site its subjects stand in. The tour opens that site first if another is
open, so a stage is the same wherever the tour was opened. No put arms, starts or sends
anything. No put supplies what the reader brings: a board plugged in, a photograph
taken. Where one is missing, the page leaves the rest and enters the stage all the
same. The page then says what the stage needs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

from .site_names import UNIVERSE
from .systems import FAMILY, PART, TOOL, Layout


@dataclass(frozen=True)
class Step:
    id: str
    # The stage's name in the Tour box, after its number.
    label: str
    # The tour's words for the stage. The status line says them as the stage is entered.
    hint: str
    # The windows that entering the stage brings forward, the one it is about first.
    # Where two share a stack, the first is in front. A closed window is opened again.
    forward: Tuple[str, ...]
    # The windows that, when chosen, say the reader is on this stage. A window is one
    # stage's at most.
    owns: Tuple[str, ...] = ()
    # Whether entering the stage draws the path of the file the machine has chosen, as
    # the Machine view does.
    draws: bool = False
    # What the tour gives the reader to try on the stage, read by apothecary/tour.py. A
    # walkthrough step that goes through the stage is ``page.md#step``. A page that shows
    # the stage whole is ``page.md``.
    shown_by: Tuple[str, ...] = ()
    # What the tour does to take the page to the stage, after the journey's
    # ``staged_on``. The puts are (verb, subject) pairs, done in order.
    puts: Tuple[Tuple[str, str], ...] = ()
    # Whether the stage stands without what its journey is staged on. Such a stage's own
    # puts are done all the same. Flash a board's Bench is one. It builds a sketch with
    # no board there, so a missing board is not its need.
    stands_alone: bool = False
    # The stage's words where ⚒ Make handed its piece on and the piece's file is chosen
    # already, in place of ``hint``. ``{part}`` is the piece.
    handed: str = ""
    # Where the stage hands on: each a journey and a stage of it, by their ids, that goes
    # on from here with what this stage made or changed. The Tour box offers each by
    # name. Journeys are kept small and chained by these, so one does not repeat
    # another's stages.
    hands_to: Tuple[Tuple[str, str], ...] = ()
    # The site the stage stands in, where it is not its journey's: the page opens it, the
    # variants the tab drew going with it, and the stage's puts name its pieces.
    site: str = ""


# The verbs of a put. Each takes the page toward a stage as the reader would, and the
# template's stagePut does it.
#   pin       Pins a board on a port to a piece, as Pin in the piece's Device section
#             does, where that port is listed. The subject is ``piece:port``. A piece
#             with no board pinned and no such port says to pin one.
#   machine   Chooses a piece, then opens its Machine. With no board connected, the
#             Machine opens as the site plans it.
#   part      Chooses a piece.
#   makes     Names a piece under makes in the open Machine's Print window. Chooses the
#             kept file made from the piece, where one is kept. Nothing is sliced.
#   file      Has the open Machine keep a file for a part. Where none is kept, the
#             part is sliced or its toolpath is written.
#   tiles     Sets the open Machine's Cut window to lay what it makes as tiles. The
#             subject is ``part:columns by rows``. Nothing is written: file does that.
#   feedback  Chooses a piece, then shows its part's cabinet in Part › Feedback, as the
#             piece's Part › View › Feedback does. A part that no piece of the site
#             stands for is shown by its name, as the window's pieces reach it. A part a
#             machine makes is such a part, as the router's 😮 is.
#   circuit   Chooses a piece, then shows its part's board in Part › Circuit, as the
#             piece's Part › View › Circuit does.
#   fit       Chooses a piece and frames it in the world, as f does.
#   edit      Opens a part's editor, as Part › Edit does.
#   scad      Shows a part's SCAD in its window, as Part › View › SCAD editor does.
#   bench     Opens the Bench on a piece's sketch, as Device › Flash sketch does.
#   working   Opens the Workspace on a machine, or on the site when the subject is "".
#   picture   Pins a picture of the folder at a piece and frames it where it lies. The
#             subject is ``piece:file``.
#   shapes    Finds the shapes of the picture drawn at a piece. The subject is
#             ``piece:finder``.
PUTS = (
    "pin",
    "machine",
    "part",
    "makes",
    "file",
    "tiles",
    "feedback",
    "circuit",
    "fit",
    "edit",
    "scad",
    "bench",
    "working",
    "picture",
    "shapes",
)


# The site a journey is staged in unless it names another. It is the bench's own site,
# and the journeys' puts name its pieces and machines.
SITE = "garage"


@dataclass(frozen=True)
class Journey:
    id: str
    title: str
    # The group of windows the journey is mostly in. The cell of the journey's view on
    # the ring wears that group's colour. A journey with no cell there is drawn in no
    # colour.
    group: str
    # ``requires`` is the window the journey's view needs open first, the page's own
    # window for a subject. ``opened_by`` says how that subject is opened. Until it is
    # opened, the view is greyed and says so.
    requires: str
    opened_by: str
    view: Layout
    # What the tour calls the journey. It is the title's verb and the one thing the
    # reader does it to, as in Design a part and Print a part.
    name: str = ""
    steps: Tuple[Step, ...] = ()
    # What the tour does for every stage of the journey, before the stage's own
    # ``puts``. It names the machine whose window the tour opens and the piece the tour
    # chooses. A part ⚒ Make took to that machine, still under makes, stands in for the
    # journey's own part in these and in each stage's puts.
    staged_on: Tuple[Tuple[str, str], ...] = ()
    # The ids of the journeys this one was made of. It keeps their stages under the
    # stages' own ids. tour.feedback shows a verdict kept on one of their stages on this
    # journey's stage.
    made_of: Tuple[str, ...] = ()
    # The site the journey's subjects stand in, the pieces and machines its puts name.
    # The tour opens this site first if another is open. It is the garage, or the
    # universe, where every part stands.
    site: str = SITE
    # A worked example of another journey: that journey's id, and what the example is
    # of, as in "a badge". The Tour box and docs/tour.md show its stages inside that
    # journey, after the journey's own, and it is no journey of the list. It keeps its
    # id, its stages, its site and its view, so the page is taken to its stages as
    # before and what was said of them stays theirs.
    example_of: str = ""
    example: str = ""


def _machine_view(*beside_the_machine: str, active: str, piece: tuple = ()) -> Layout:
    """A view of the world beside a column of Site, Selected and Parameters. The chosen
    machine's windows share one stack at the column's foot. `piece` names windows of the
    piece selected (its Device, Camera or Picture views) laid out under Selected, with
    the height they take from Parameters."""
    own = [{"stack": list(piece), "size": 14}] if piece else []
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
                    *own,
                    {"stack": ["part-parameters"], "size": 22 if piece else 36},
                    {"stack": ["machine", *beside_the_machine], "size": 30, "active": active},
                ],
                "size": 38,
            },
        ]
    }


def _part_view_on(front: str) -> Layout:
    """The Part's view with ``front``, one of the Part's windows, in front of its
    stack."""
    import copy

    view = copy.deepcopy(PART.view)

    def walk(node) -> None:
        if isinstance(node, dict):
            if front in node.get("stack", ()):
                node["active"] = front
            for child in node.get("row", []) + node.get("column", []):
                walk(child)

    walk(view)
    return view


# Design a part. The part is chosen among the site's pieces. Its numbers are in
# Parameters, and its text is in the SCAD editor. Variants and History list what was
# saved and applied, and Readiness says whether the part is ready. The journey's view is
# the Part system's own (systems.py). Design a part hands on a part a machine can make.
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
            "Choose the part in Site. Selected shows what it is drawn from and its footprint.",
            forward=("site", "selected"),
            owns=("site",),
            puts=(("fit", "footpedal"),),
        ),
        Step(
            "numbers",
            "Numbers",
            "Change its numbers in Parameters. Changes are staged and checked. Apply, over them, "
            "applies them.",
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
            "Edit its SCAD in the editor. The text is checked when typing stops and rendered once"
            " it reads.",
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
            "Variants lists every saved variant, and History what this tab applied. A row draws "
            "its entry again.",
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
            "Readiness says whether the part is ready to make. Layout valid and Problems are "
            "about the site's layout, not the part.",
            forward=("part-readiness", "problems"),
            owns=("part-readiness", "problems"),
            puts=(("edit", "footpedal"),),
            shown_by=(
                "12-ready-to-build.md",
                "13-status-and-progress.md",
                "14-problems-and-solutions.md",
            ),
            hands_to=(
                ("make", "slice"),
                ("cut", "toolpath"),
            ),
        ),
    ),
)


# Print a part on a machine. A part is chosen in Site, and Parameters shows the numbers
# Design a part gave it. The machine's Print window slices the part and draws its path.
# The job appears in Jobs. The printed piece is measured or looked at in its part's
# cabinet in Part › Feedback, and either is fed back to the printer
# (docs/print-tuning.md). The machine's window, its Print window and the part's Feedback
# share a stack at the column's foot, with Print in front. Those are the windows the
# stages name, and no other. The stages Print a part shares with Cut a part say the same
# things the same way: Choose, See, the stage that starts the job, and Measure.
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
            "Choose a part in Site. Parameters shows the numbers Design a part gave it.",
            forward=("site", "selected"),
            owns=("site", "problems", "pinned", "scad", "selected", "part-parameters"),
        ),
        Step(
            "slice",
            "Slice",
            "Open the machine's Print window. Choose the part under makes, then press Slice.",
            forward=("machine-print",),
            owns=("machine-print",),
            handed="{part} is under makes in the machine's Print window, and it is sliced. "
            "Slice slices it again.",
            shown_by=("03-a-picture-to-a-print.md#7",),
        ),
        Step(
            "see",
            "See",
            "The slice's path is drawn on the bed. The preview's slider steps through it a layer "
            "at a time.",
            forward=("machine-print",),
            draws=True,
            puts=(("file", "footpedal"),),
            shown_by=("34-the-tour.md#4",),
        ),
        Step(
            "print",
            "Print",
            "Arm control in the Machine, then press ▶ Print. The job appears in Jobs.",
            forward=("machine-print", "jobs"),
            owns=("machine", "jobs"),
            shown_by=("03-a-picture-to-a-print.md#8", "03-a-picture-to-a-print.md#9"),
        ),
        Step(
            "measure",
            "Measure",
            "Measure the printed piece in Part › Feedback. Type each feature under measured, or "
            "mark each fault under seen. Each is checked against the design and filed. Take turn "
            "carries it into the printer's next slices.",
            forward=("part-feedback",),
            owns=("part-feedback",),
            shown_by=(
                "55-a-printed-piece-checked-against-its-design.md#1",
                "54-a-print-that-stopped.md#1",
                "46-a-printer-tuned-from-its-prints.md",
                "50-a-printer-tuned-from-what-it-shows.md",
            ),
            puts=(("file", "footpedal"), ("feedback", "footpedal")),
            hands_to=(("design", "numbers"),),
        ),
    ),
)


# Cut a part on the router. It is Print a part's path through another machine. The part
# says how it is cut. The router's Cut window writes its toolpath and draws it on the
# table. The router says what it needs before it moves. The cut is a job. The cut piece
# is measured in its part's cabinet in Part › Feedback, and the tool's allowance is fed
# back to the router.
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
            "Choose a part in Site that says how it is cut.",
            forward=("site", "selected"),
            owns=("site", "problems", "pinned", "scad"),
            shown_by=("20-a-part-through-the-router.md",),
        ),
        Step(
            "toolpath",
            "Toolpath",
            "Open the router's Cut window. Choose the part under makes, then press Toolpath.",
            forward=("machine-print",),
            owns=("machine-print",),
            handed="{part} is under makes in the router's Cut window, and its toolpath is "
            "written. Toolpath writes it again.",
            shown_by=("24-a-cut-from-the-card.md#1", "24-a-cut-from-the-card.md#2"),
        ),
        Step(
            "see",
            "See",
            "The toolpath is drawn on the table. The preview's slider steps through it a pass at "
            "a time.",
            forward=("machine-print",),
            draws=True,
            puts=(("file", "router_coupon"),),
            shown_by=("24-a-cut-from-the-card.md#3", "21-a-toolpath-previewed.md"),
        ),
        Step(
            "needs",
            "Needs",
            "The router says what it needs before it moves. Its Machine says its state and what "
            "clears it. Status shows its pins, and each axis's home is under the pad once "
            "control is armed.",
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
            "Arm control in the Machine, zero the work, then press ▶ Cut. The job appears in Jobs.",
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
            "Measure the cut piece in Part › Feedback. Type each size under measured. Each is "
            "checked against the design and filed, and the tool's allowance is kept for the "
            "router's next toolpaths.",
            forward=("part-feedback",),
            owns=("part-feedback",),
            puts=(("file", "router_coupon"), ("feedback", "router_coupon")),
            shown_by=("56-a-router-calibrated-by-a-face.md#5", "20-a-part-through-the-router.md"),
            hands_to=(
                ("calibrate", "choose"),
                ("design", "numbers"),
            ),
        ),
    ),
)


# Calibrate a router. A piece made to be measured is cut, measured and fed back. The 😮
# of parts/router_emoji is no piece of the site. It is a part the router makes. The 😮 is
# chosen under makes in the router's Cut window and laid as four tiles. Its toolpath is
# written and drawn, and says what to measure. Then it is cut. The spacing between its
# tiles is read with calipers, and tile a's eye, mouth and face, and typed in its cabinet
# in Part › Feedback. The tool's allowance is kept for the router, and its next toolpath
# takes it. The spacings say how far X and Y moved. The last stage tiles a 12 mm badge
# round the rotary's bar, where the spacing round says how far A turned. docs/cam.md says
# more under Measured by hand, fed back, and The spacing between tiles.
# The 12 mm face: the badge as cut on cnc_router with a 1 mm end mill, a face small
# enough to stand twelve times on the rotary's 40 mm bar. What every tile of the rotary's
# stage is cut at, as the Cut window's tiles box writes it.
FACE_12 = "diameter=12, tool=1, stroke=1, thickness=2, depth=0.6, stock_margin=5"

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
            "Choose the 😮 under makes in the router's Cut window. Its face, eyes and mouth are "
            "circles calipers read across.",
            forward=("machine-print",),
            owns=("machine-print",),
            shown_by=("56-a-router-calibrated-by-a-face.md#1",),
        ),
        Step(
            "tiles",
            "Tiles",
            "Set tiles to 2 by 2 in the Cut window. Four faces are cut in one file, a known "
            "distance apart along X and along Y. The distance between two of them says how far "
            "each axis moves, whatever the tool's width.",
            forward=("machine-print",),
            puts=(("tiles", "router_emoji:2 by 2"),),
            shown_by=("56-a-router-calibrated-by-a-face.md#2",),
        ),
        Step(
            "toolpath",
            "Toolpath",
            "Press Toolpath. It writes the four faces as one cut, draws them on the table and "
            "says what to measure: the spacing across and up, then an eye, the mouth and the "
            "face of tile a.",
            forward=("machine-print",),
            draws=True,
            puts=(("tiles", "router_emoji:2 by 2"), ("file", "router_emoji")),
            shown_by=("56-a-router-calibrated-by-a-face.md#3",),
        ),
        Step(
            "cut",
            "Cut",
            "Arm control in the Machine, zero the work, then press ▶ Cut. The job appears in "
            "Jobs. When it ends, the piece's drawer opens in Part › Feedback.",
            forward=("machine-print", "jobs"),
            owns=("machine", "jobs"),
            shown_by=("56-a-router-calibrated-by-a-face.md#4",),
        ),
        Step(
            "measure",
            "Measure",
            "Measure in Part › Feedback. Across and up are from an edge of a cut on tile a to the "
            "same edge on the tile beside it and behind it. Then tile a's eye, mouth and face. "
            "Type them under measured and press Keep.",
            forward=("part-feedback",),
            owns=("part-feedback",),
            puts=(
                ("tiles", "router_emoji:2 by 2"),
                ("file", "router_emoji"),
                ("feedback", "router_emoji"),
            ),
            shown_by=(
                "56-a-router-calibrated-by-a-face.md#5",
                "20-a-part-through-the-router.md",
            ),
        ),
        Step(
            "kept",
            "Kept",
            "The tool's allowance is kept for this router and its tool, and the next Toolpath "
            "takes it. What the spacings say of X and Y is said with the controller's setting "
            "that would correct each. Nothing is sent to the controller.",
            forward=("machine-print", "part-feedback"),
            puts=(("tiles", "router_emoji:2 by 2"), ("file", "router_emoji")),
            shown_by=("56-a-router-calibrated-by-a-face.md#6",),
        ),
        Step(
            "rotary",
            "Rotary",
            "Where the rotary is fitted, with the 1 mm end mill: the 12 mm face is under makes, "
            "tiled 4 by 3. Choose wrapped in the rotary row and press Toolpath. It engraves "
            "twelve faces, four along the stock and three round it. Measure across along the "
            "stock, round straight across with calipers, and the stock across. Round says how "
            "far A turns.",
            forward=("machine-print",),
            puts=(("makes", "badge"), ("tiles", f"badge:4 by 3:{FACE_12}")),
            shown_by=("56-a-router-calibrated-by-a-face.md#7",),
            hands_to=(("cut", "toolpath"),),
        ),
    ),
)


# Flash a board. It is about the firmware a machine runs. The board on its port is
# pinned to its piece. The piece's sketch is on the Bench with its builds. The devkit's
# Flashing window builds the sketch and uploads it. What the board says is heard in the
# devkit's Sketch and Log windows. The port is the simulated devkit's, DEVKIT in
# simulated.py.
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
                    {"stack": ["bench"], "size": 54},
                    {"stack": ["selected", "site"], "size": 26, "active": "selected"},
                    {"stack": ["part-device"], "size": 20},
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
            "Pin the board on its port to its piece, in its Device window. That says which "
            "device is which.",
            forward=("part-device", "selected", "site"),
            owns=("part-device", "selected", "site"),
            puts=(("fit", "esp32_blink"),),
        ),
        Step(
            "bench",
            "Bench",
            "Open the part's sketch on the Bench. Each build is listed with its toolchain, and "
            "Compile builds it.",
            forward=("bench",),
            owns=("bench",),
            puts=(("bench", "esp32_blink"),),
            stands_alone=True,
            shown_by=("05-firmware.md#1", "05-firmware.md#2", "05-firmware.md#6"),
        ),
        Step(
            "flash",
            "Flash",
            "Open the board's Flashing window. It builds the sketch and uploads it to the port, "
            "after asking.",
            forward=("machine-flashing", "machine"),
            owns=("machine-flashing", "machine"),
            shown_by=("05-firmware.md#3", "05-firmware.md#5", "05-firmware.md#7"),
        ),
        Step(
            "hear",
            "Hear",
            "Sketch shows what the board should run. Log shows what it was heard saying.",
            forward=("machine-sketch", "machine-log"),
            owns=("machine-sketch", "machine-log"),
            shown_by=("05-firmware.md#4", "05-firmware.md#8"),
            hands_to=(("setup", "ask"),),
        ),
    ),
)


# Drive a machine. The server draws the Stream Deck +. Its knobs jog the machine chosen
# on it once that machine's control is armed. Its screens show what each machine is
# doing.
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
            "The Stream Deck + is shown as the server draws it: its keys, its strip and what it "
            "heard.",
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
            "Once armed, its knobs jog the machine chosen on it. The printer's Machine is open "
            "beside it.",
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
            "Its six screens are named along its strip. Tap a name to show one, or press a knob "
            "for the next. Temps draws the printer's heaters, and Bench shows both machines.",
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


# Run a site. The site is brought up, then watched. Each step of the procedure is a
# family member's, and GO fires it through the hub. The members are listed, each with
# its door. The hub's audit lists what it delivered. Then the Workspace shows the site
# as its evidence has it, and one machine's hour of it. The journey's view is the Family
# system's own, as Design a part's is the Part system's. The Procedure stands tall
# beside the world, and the Workspace and Site are behind Jobs.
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
            "The site's procedure lists its steps. Each step is a member's, and GO fires it "
            "through the family's hub.",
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
            "Members lists each member, how it is reached and its door to where its step works. "
            "joe and alfred each have a window of their own beside it.",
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
            "The hub's deliveries are listed newest first: each step, its member and how it "
            "answered.",
            forward=("family-deliveries", "jobs"),
            owns=("family-deliveries", "jobs"),
            shown_by=("25-a-procedure-through-the-window.md#4",),
        ),
        Step(
            "space",
            "Space",
            "The Workspace shows the site as its evidence has it: each machine's state, heard or "
            "quiet, and its pins.",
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
            "One machine's hour shows its state and heaters poll by poll, and the cameras over it.",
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


# Watch a print. The site's members watch printer_1 while it prints, as the bench runs
# it. joe and alfred are driven from their windows here, and the hub hands each its
# token. joe hears printer_1 through a microphone at the printer. The Workspace records a
# camera over printer_1 while a job streamed from here runs, and alfred reads the
# recording. printer_1 is homed, traces a square with nothing heated, then prints a part
# to the end. The piece's drawer holds what each member said of the job. The microphone,
# the camera and every press are the reader's.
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
                    # A member's window holds its state, its choices and its acts. Its
                    # stack has room for them whole, taken from the Workspace and the
                    # Machine.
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
            "In Family › alfred, press Hand alfred a token, then Start following. In Family › "
            "joe, press Hand joe a token. The hub shows a token nowhere. Members says both hold "
            "one.",
            forward=("family-alfred", "family-members"),
            owns=("family-alfred", "family-members"),
            shown_by=("59-members-driven-from-their-windows.md#4",),
        ),
        Step(
            "mic",
            "Mic",
            "In joe's window, set At the machine to printer_1.frame_system.mainboard and choose "
            "the microphone at the printer. Test the microphone says how loud it hears the "
            "printer. Set Listens when joe starts to yes, then press Start listening.",
            forward=("family-joe",),
            owns=("family-joe",),
            shown_by=(
                "59-members-driven-from-their-windows.md#2",
                "59-members-driven-from-their-windows.md#3",
                "59-members-driven-from-their-windows.md#5",
            ),
        ),
        Step(
            "camera",
            "Camera",
            "Open printer_1's hour in the Workspace. Press Add a camera above printer_1 and "
            "choose camera_1's device. Keep the window open: it records while a job streamed from"
            " here runs.",
            forward=("working",),
            owns=("working",),
            puts=(("fit", "printer_1"), ("working", "printer_1")),
            shown_by=("18-the-working-space.md#3", "18-the-working-space.md#4"),
        ),
        Step(
            "home",
            "Home",
            "Arm control in printer_1's Machine, then press Home all. A restarted server forgets "
            "that the printer was homed.",
            forward=("machine",),
            owns=("machine",),
            shown_by=("25-a-procedure-through-the-window.md#7",),
        ),
        Step(
            "square",
            "Square",
            "This stage heats nothing. Under Print from here, choose examples/gcode/dry-run-"
            "square.gcode, then press ▶ Print. The head traces a square 10 mm over the bed. joe's"
            " window counts the job, and the Workspace says it is recording.",
            forward=("machine-print", "jobs"),
            owns=("machine-print",),
        ),
        Step(
            "print",
            "Print",
            "Choose a part under makes, press Slice, then ▶ Print. The Machine names each stage: "
            "homing, heating, first layer, printing, parked for the camera every 10 layers, done."
            " The Print window's camera row sets the parking.",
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
            "When the job ends, open the piece's drawer in Part › Feedback. It lists what the "
            "members said of the job: what joe heard at each stage, and what alfred's camera_1 "
            "recorded and missed.",
            forward=("part-feedback",),
            owns=("part-feedback",),
            puts=(("feedback", "footpedal"),),
            shown_by=("54-a-print-that-stopped.md#3", "51-a-part-s-cabinet.md"),
        ),
    ),
)


# Read a drawing. A photograph of the whiteboard on the wall is pinned and squared. Its
# strokes are found as shapes, and its marks are sorted. A model is asked and never
# trusted. The shapes are then ready to stand up as pieces, which are parts to design.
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
            "The whiteboard on the garage's wall is a place a picture can lie.",
            forward=("selected", "site"),
            owns=("site",),
            puts=(("fit", "whiteboard"),),
            shown_by=("30-a-whiteboard-round-twice-through-the-page.md#1",),
        ),
        Step(
            "picture",
            "Picture",
            "A photograph of the whiteboard is pinned there: squared to it, sized by it and laid "
            "in front.",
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
            "Each closed stroke is outlined as a shape, with a word for it and how sure that word"
            " is.",
            forward=("selected",),
            owns=("selected",),
            puts=(("picture", "whiteboard:whiteboard.png"), ("shapes", "whiteboard:outline")),
            shown_by=("30-a-whiteboard-round-twice-through-the-page.md#3",),
        ),
        Step(
            "marks",
            "Marks",
            "Each mark is sorted as a diagram's or as writing. The corners the picture was "
            "squared from are shown.",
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
            "Choose a shape on the picture and ask an image model about it. Its answer is shown "
            "and never trusted.",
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
            "Picture › Make stands each shape up as a piece: a part to design and to make.",
            forward=("selected", "site"),
            puts=(("picture", "whiteboard:whiteboard.png"), ("shapes", "whiteboard:outline")),
            shown_by=(
                "30-a-whiteboard-round-twice-through-the-page.md#5",
                "29-a-whiteboard-round-twice.md",
            ),
            hands_to=(("design", "choose"),),
        ),
    ),
)


# Cut a badge, a worked example of Cut a part. The badges site's set is one plate whose
# marks are an emoji ring round a word (parts/badge_set). Its marks are changed in the
# Badge window, an emoji chosen in Characters, and its numbers saved as a variant. The
# router's Cut window then makes it as drawn, writes its toolpath and draws it, and the job
# is sent and followed. What was measured of the piece is kept in its cabinet, and
# New variant goes back to the first stage on a copy of the variant.
BADGES = "badges"
BADGE_CUT = Journey(
    id="badge-cut",
    title="Cut",
    group="Machine",
    requires="selected",
    opened_by="the badges site's set, and Cut a part in the Tour box",
    view={
        "row": [
            {"world": True, "size": 62},
            {
                "column": [
                    {"stack": ["badge", "characters", "machine"], "size": 26, "active": "badge"},
                    {"stack": ["set", "part-variants"], "size": 14, "active": "set"},
                    {"stack": ["site", "selected", "jobs"], "size": 12, "active": "site"},
                    {
                        "stack": ["part-parameters", "part-scad", "part-feedback"],
                        "size": 20,
                        "active": "part-parameters",
                    },
                    # The Machine stands apart from its Cut window, so that at Send its arm
                    # and ▶ Cut are both in sight.
                    {
                        "stack": ["machine-print", "machine-status"],
                        "size": 28,
                        "active": "machine-print",
                    },
                ],
                "size": 38,
            },
        ]
    },
    name="Cut a badge",
    example_of="cut",
    example="a badge",
    steps=(
        Step(
            "compose",
            "Compose",
            "Choose a mark in the Set window and change it in the Badge window. Press ☺ to "
            "choose an emoji in Characters, or type the word. The plate is drawn once the "
            "controls rest.",
            forward=("badge", "set"),
            owns=("badge", "set", "characters"),
            puts=(("edit", "set"),),
            site=BADGES,
            shown_by=("67-several-badges-as-one-part.md", "57-a-badge-composed.md"),
        ),
        Step(
            "save",
            "Save",
            "Type the variant's name in the SCAD window and press Save there, or Ctrl+S. Its "
            "numbers are saved in git and listed in Variants, and what is cut of it is filed "
            "under it.",
            forward=("part-scad", "part-variants"),
            owns=("part-scad", "part-variants", "part-parameters"),
            puts=(("edit", "set"), ("scad", "set")),
            site=BADGES,
        ),
        Step(
            "toolpath",
            "Toolpath",
            "The router's Cut window has the badge under makes, as it was drawn. Set the "
            "stock, the depth and the tool, then press Toolpath.",
            forward=("machine-print",),
            owns=("machine-print",),
            puts=(("machine", "cnc_router"), ("makes", "badge_set")),
            shown_by=("24-a-cut-from-the-card.md#1", "24-a-cut-from-the-card.md#2"),
        ),
        Step(
            "see",
            "See",
            "The toolpath is drawn on the table. The preview's slider steps through it a pass "
            "at a time.",
            forward=("machine-print",),
            draws=True,
            puts=(("machine", "cnc_router"), ("makes", "badge_set"), ("file", "badge_set")),
            shown_by=("24-a-cut-from-the-card.md#3", "21-a-toolpath-previewed.md"),
        ),
        Step(
            "send",
            "Send",
            "Arm control in the Machine, zero the work, then press ▶ Cut. The job appears in "
            "Jobs.",
            forward=("machine", "machine-print", "jobs"),
            owns=("machine",),
            puts=(("machine", "cnc_router"), ("makes", "badge_set")),
            shown_by=("24-a-cut-from-the-card.md#5", "24-a-cut-from-the-card.md#6"),
        ),
        Step(
            "watch",
            "Watch",
            "Jobs follows the job as it runs, and Status shows the router's state.",
            forward=("jobs", "machine-status"),
            owns=("jobs", "machine-status"),
            puts=(("machine", "cnc_router"),),
            shown_by=("24-a-cut-from-the-card.md#8",),
        ),
        Step(
            "feedback",
            "Feedback",
            "Type what you measured of the badge in Feedback and press Keep. New variant "
            "saves a copy of the variant under a new name and goes back to Compose.",
            forward=("part-feedback",),
            owns=("part-feedback",),
            puts=(("machine", "cnc_router"), ("feedback", "badge_set")),
        ),
    ),
)


# Compose a badge. The badge is a face drawn after its emoji, a word in a font, or an
# emoji, engraved in a plate (parts/badge). It is composed in the Badge window. The badge's
# numbers are in Parameters, and it is drawn in the world. ⚒ Print or ⚒ Cut then takes
# the badge drawn to the first printer or router in the garage that makes it. Print a
# part or Cut a part goes on from there. The journey stands in the universe, where every
# part stands.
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
    example_of="design",
    example="a badge",
    site=UNIVERSE,
    staged_on=(("edit", "badge"),),
    steps=(
        Step(
            "pick",
            "Pick",
            "In the Badge window, choose a face, the word or an emoji. A face and the word are "
            "cells of the badge's ring, Part › View › Badge.",
            forward=("badge", "selected"),
            owns=("badge", "selected"),
            shown_by=("57-a-badge-composed.md",),
        ),
        Step(
            "shape",
            "Shape",
            "Type the word and choose its font, set the face's size, or press ☺ to choose an "
            "emoji in Characters. Set depth and plate in Parameters. The badge is drawn once "
            "the controls rest. What is wrong with it is listed, and marked on the piece.",
            forward=("badge", "part-parameters"),
            owns=("part-parameters", "part-readiness"),
            shown_by=("57-a-badge-composed.md",),
        ),
        Step(
            "make",
            "Make",
            "At the foot of the Badge window, ⚒ Print takes the badge to the first printer that "
            "makes it, and ⚒ Cut takes a face or an emoji to the router. From there, Print a part "
            "or Cut a part goes on.",
            forward=("badge",),
            owns=("site",),
            shown_by=("57-a-badge-composed.md",),
            hands_to=(
                ("make", "slice"),
                ("cut", "toolpath"),
            ),
        ),
    ),
)


# Join a hose. Each of two ends is one part at its numbers. A preset is chosen, and what
# calipers read is typed over it. The server derives the adapter between the ends and
# draws it, and each end's fit is said. The adapter's numbers are adjusted, and each fit
# is said again. The journey stands in the universe, where the port part and the
# adapter are. It hands on the adapter, which ⚒ Make takes to a printer. Print a part
# goes on from there.
JOIN = Journey(
    id="join",
    title="Join",
    group="Part",
    requires="selected",
    opened_by="a part's row in Site, and ⇄ Adapter in its Selected",
    view=PART.view,
    name="Join a hose",
    example_of="design",
    example="a hose",
    site=UNIVERSE,
    steps=(
        Step(
            "ends",
            "Ends",
            "Each end is one part at its own numbers. Choose a preset in Parameters, or type what"
            " calipers read. ⇄ Adapter in Selected keeps the first end.",
            forward=("part-parameters", "selected"),
            owns=("part-parameters",),
            puts=(("edit", "dust_port"),),
            shown_by=("43-parts-that-meet.md",),
        ),
        Step(
            "adapter",
            "Adapter",
            "Set the other end's numbers and press ⇄ Adapter again. The adapter between the two "
            "is derived and drawn, and Selected says how each end fits.",
            forward=("selected",),
            owns=("selected",),
            puts=(("edit", "dust_port"),),
            shown_by=("43-parts-that-meet.md",),
        ),
        Step(
            "ready",
            "Ready",
            "Adjust the adapter's numbers. After Apply, each fit is said again, and whether it is"
            " ready to print. ⚒ Make takes it to a printer, where Print a part goes on.",
            forward=("part-readiness", "selected"),
            owns=("part-readiness", "problems"),
            puts=(("edit", "hose_adapter"),),
            shown_by=("43-parts-that-meet.md",),
            hands_to=(("make", "slice"),),
        ),
    ),
)


# Level a bed. printer_1's bed is heated and probed twice. The two runs are set against
# each other for the floor a shim must clear. What the shims fit is measured at the bench
# and kept for the printer. The shims that lift the bed's low corners to the highest are
# computed and drawn at the bed's screws, then handed to Print a part. Each shim's
# thickness is read against its design in Part › Feedback, with the Measure layer, and
# the shim is fitted. The bed is probed again and set against what it was. Heating,
# probing, measuring and fitting are the reader's. A stage that needs one says so, and
# the tour does none of them. The journey hands on the shims, a part to print, as Join a
# hose hands on its adapter.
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
            "Arm control in the Machine. ▤ Probe hot, in the next stage, heats the bed to the "
            "loaded filament's bed temperature and holds it there for the seconds typed beside "
            "it. The bed is held because the plate and the probe move as they warm.",
            forward=("machine",),
            owns=("machine",),
            shown_by=("52-shims-that-level-a-bed.md",),
        ),
        Step(
            "probe",
            "Probe",
            "Press ▤ Probe hot in Runs. The bed is heated, held and probed twice. Runs lists each"
            " run, and the one chosen is drawn over the bed.",
            forward=("bed-runs", "machine"),
            owns=("bed-runs",),
            puts=(("fit", "printer_1"),),
            shown_by=("53-a-bed-levelled-in-the-page.md#1",),
        ),
        Step(
            "compare",
            "Compare",
            "Differences shows the second run less the first. That gives the floor a shim must "
            "clear, and the bow, which no shim fixes.",
            forward=("bed-differences",),
            owns=("bed-differences",),
            shown_by=("53-a-bed-levelled-in-the-page.md#2",),
        ),
        Step(
            "measure",
            "Measure",
            "In bed_shims' Parameters, choose the bed screw, M3 or M4, and type the mount's outer"
            " diameter where it meets the bed as the ring. ⇩ Keep mount in Fixes keeps both as "
            "printer_1's.",
            forward=("part-parameters", "bed-fixes"),
            owns=("part-parameters", "selected"),
            puts=(("part", "bed_shims"),),
            shown_by=("53-a-bed-levelled-in-the-page.md#3",),
        ),
        Step(
            "shims",
            "Shims",
            "Press Home all in printer_1's Machine, jog the nozzle over each screw and press ⌖ "
            "Here in Fixes. Fixes lists each corner's shim, drawn at its screw. The highest "
            "corner gets none, and a shim thinner than a layer is skipped.",
            forward=("bed-fixes",),
            owns=("bed-fixes",),
            puts=(("fit", "printer_1"),),
            shown_by=("53-a-bed-levelled-in-the-page.md#4",),
        ),
        Step(
            "print",
            "Print",
            "Press Make these in Fixes. The shims are rendered and sliced in the printer's Print "
            "window. The slice probes first, because the bed is not yet level. The tour does not "
            "press ▶ Print.",
            forward=("machine-print", "bed-fixes"),
            owns=("machine-print",),
            puts=(("makes", "bed_shims"),),
            shown_by=("53-a-bed-levelled-in-the-page.md#5",),
        ),
        Step(
            "fit",
            "Fit",
            "With Measure shown in Layers, click each shim's thickness on bed_shims and type what"
            " calipers read in Part › Feedback. Fit each shim on the mount its label names, slot "
            "first, tab out. Then press ▤ Probe hot in Runs again.",
            forward=("bed-runs",),
            puts=(("feedback", "bed_shims"),),
            shown_by=("53-a-bed-levelled-in-the-page.md#6", "52-shims-that-level-a-bed.md"),
        ),
        Step(
            "after",
            "After",
            "Differences shows after less before. History shows each reading's range against the "
            "bound for a stored mesh.",
            forward=("bed-history", "bed-differences"),
            owns=("bed-history",),
            shown_by=("53-a-bed-levelled-in-the-page.md#7",),
        ),
    ),
)


# The journeys in the order of the chain, each handing the next what it made. Calibrate
# a router follows Cut a part, and trues the router that cut a part by a piece made to be
# measured. Watch a print follows Run a site. In Watch a print, a site that is up is
# watched by its members while it prints. Level a bed, Compose a badge and Join a hose
# come last. Each makes a part and hands it back to a machine. Level a bed hands the
# shims a printer's readings compute to Print a part. Compose a badge hands a badge
# composed in a window to Print a part or Cut a part. Join a hose hands an adapter the
# server designs between two ends to Print a part, as Design a part does. Join a hose is
# the last of all.
# Set up a machine. A machine standing in a site for the first time is chosen, its board
# pinned and asked what it is, and the machine measured: its working area, its table or
# bed, its base. The numbers are kept for it as it is built, in this site
# (apothecary/as_built.py), so it is drawn and checked at them and its part is not
# changed. It is proved by a piece it makes, which another journey goes through. The
# journey is staged on the garage's router and is the same on a printer. It is small:
# flashing a board, levelling a bed and calibrating a router are each a journey it hands
# on to.
SETUP = Journey(
    id="setup",
    title="Set up",
    group="Machine",
    requires="machine",
    opened_by="a machine's badge or its row in Site",
    view=_machine_view("machine-print", active="machine", piece=("part-device",)),
    name="Set up a machine",
    staged_on=(("machine", "cnc_router"),),
    steps=(
        Step(
            "stand",
            "Stand",
            "Choose the machine in Site. Selected says the part it is built from, its working "
            "area and where that figure comes from.",
            forward=("selected", "site"),
            owns=("selected", "site"),
            puts=(("fit", "cnc_router"),),
        ),
        Step(
            "pin",
            "Pin",
            "Plug its board in and pin it to the machine in its Device window. Pinned lists "
            "every pin. A board that was never flashed is flashed first.",
            forward=("pinned", "part-device", "selected"),
            owns=("pinned",),
            hands_to=(("board", "pin"),),
        ),
        Step(
            "ask",
            "Ask",
            "Its Machine says what the board answered: its firmware and its state. Selected says "
            "how far it travels. Until a board answers, the Machine opens as the site plans it.",
            forward=("machine",),
            owns=("machine",),
        ),
        Step(
            "measure",
            "Measure",
            "Measure the machine: its working area, its table or bed, its base. Type each in "
            "Parameters where it is not the part's own, and what it is fitted with: its end "
            "mill, and a tick for each thing it has. Apply draws the machine at them.",
            forward=("part-parameters", "selected"),
            owns=("part-parameters",),
            puts=(("edit", "cnc_router"),),
        ),
        Step(
            "keep",
            "Keep",
            "Press ⇩ Keep here. The numbers are kept for this machine, in this site. It is "
            "drawn at them for everyone, and its working volume follows. The part is not "
            "changed.",
            forward=("part-parameters", "selected"),
            puts=(("edit", "cnc_router"),),
        ),
        Step(
            "prove",
            "Prove",
            "A machine set up is proved by a piece it makes. Calibrate a router cuts a face and "
            "keeps the tool's allowance. Level a bed probes a printer's bed and makes its shims. "
            "Drive a machine moves it by hand.",
            forward=("machine-print", "machine"),
            owns=("machine-print",),
            hands_to=(("calibrate", "choose"), ("level", "heat"), ("hands", "deck")),
        ),
    ),
)


# Upgrade a machine. Something changed on a machine already set up: a longer table, more
# travel, another base. The new numbers are staged and drawn beside the machine as it
# was, kept in place of the old, and what the change made untrue is probed or measured
# again in the journey that does it. What a machine is fitted with is among its numbers
# (its part's slots): another end mill, a spindle, a touch plate or a probe fitted or
# taken off, or a router's rotary axis. A board swapped for another kind of board is not
# kept by the page yet, and its first stage says so. An axis fitted is more than its
# numbers: the controller is set for it, it is turned to see it turns, and it is zeroed on
# itself. Axis is that stage, in every upgrade, and says to go on where no axis changed.
UPGRADE = Journey(
    id="upgrade",
    title="Upgrade",
    group="Machine",
    requires="machine",
    opened_by="a machine's badge or its row in Site",
    view=_machine_view("machine-print", active="machine"),
    name="Upgrade a machine",
    staged_on=(("machine", "cnc_router"),),
    steps=(
        Step(
            "changed",
            "Changed",
            "Choose the machine that changed. Selected says what is kept for it now and lists "
            "what it is fitted with. A change is one of its numbers: a longer table, another "
            "end mill, a probe fitted or taken off. A board swapped for another kind is not "
            "kept by the page yet.",
            forward=("selected", "site"),
            owns=("selected", "site"),
            puts=(("fit", "cnc_router"),),
        ),
        Step(
            "numbers",
            "Numbers",
            "Type the new numbers in Parameters: its size, its end mill's diameter, or a tick "
            "for what it has, its rotary among them (with_rotary, and where its chuck and axis "
            "stand). Apply draws the machine at them, and Ghost shows it as it was.",
            forward=("part-parameters", "selected"),
            owns=("part-parameters",),
            puts=(("edit", "cnc_router"),),
        ),
        Step(
            "keep",
            "Keep",
            "Press ⇩ Keep here. The numbers kept before are replaced, and the machine is drawn "
            "as it is built now for everyone. The part's own lets them go.",
            forward=("part-parameters", "selected"),
            puts=(("edit", "cnc_router"),),
        ),
        Step(
            "stale",
            "Stale",
            "A change makes some of what was kept untrue. A table map and a bed's readings were "
            "probed on the bed as it was: probe again. A tool's allowance is kept for the tool "
            "it was measured with. A file kept for the old size is checked against the working "
            "area when it is started.",
            forward=("machine",),
            owns=("machine",),
        ),
        Step(
            "axis",
            "Axis",
            "Where the rotary is what changed: plug it into A-Motor, arm the Machine, and press "
            "Set for the rotary in its pad's Rotary. It says when the controller is set. Turn A "
            "90° and watch the chuck turn a quarter. Then jog the bit's tip onto the tailstock "
            "centre's point, zero X, Y, Z and A there, and X again where the stock begins. Where "
            "no axis changed, go on.",
            forward=("machine",),
            puts=(("machine", "cnc_router"),),
        ),
        Step(
            "prove",
            "Prove",
            "The machine as it is now is proved by a piece it makes. Calibrate a router cuts a "
            "face and keeps the tool's allowance. Level a bed probes a printer's bed again.",
            forward=("machine-print", "machine"),
            owns=("machine-print",),
            hands_to=(("calibrate", "choose"), ("level", "heat")),
        ),
    ),
)


# Change a tool. The bit in a router or the nozzle on a printer is what touches the work,
# and it is changed more often than anything else on the machine. The Tool's windows show
# the one fitted, what follows from another before it is kept, the rack of those not
# fitted, and the machine's record. It is kept as any of the machine's numbers are, with
# Keep here, and what was found with the old tool is found again in the journey that
# does it.
RETOOL = Journey(
    id="retool",
    title="Change",
    group="Machine",
    requires="tool",
    opened_by="a printer or a router selected in Site",
    view=TOOL.view,
    name="Change a tool",
    staged_on=(("part", "cnc_router"),),
    steps=(
        Step(
            "fitted",
            "Fitted",
            "Choose the machine whose tool is changed. The Tool window draws the end mill or "
            "the nozzle fitted to it now, to its numbers, and says whether that is kept here "
            "or as its part ships it.",
            forward=("tool", "selected"),
            shown_by=("64-a-tool-changed.md#1",),
            owns=("tool", "selected"),
        ),
        Step(
            "describe",
            "Describe",
            "Set the numbers of the tool going on: an end mill's width, flutes and cutting "
            "length, or a nozzle's bore and what it is made of. What follows says what a "
            "toolpath or a slice would take from it, and what it would refuse, before "
            "anything is kept.",
            forward=("tool-follows", "tool"),
            shown_by=("64-a-tool-changed.md#2",),
            owns=("tool-follows",),
        ),
        Step(
            "rack",
            "Rack",
            "The Rack holds the tools not fitted. To rack keeps the one described under a "
            "name, and Use on a row puts that tool in the controls. A photograph of the "
            "tool coming off or going on may be chosen in the Tool window, or from a row's "
            "Photo. It is optional.",
            forward=("tool-rack", "tool"),
            shown_by=("64-a-tool-changed.md#3",),
            owns=("tool-rack",),
        ),
        Step(
            "keep",
            "Keep",
            "Press Stage in the Tool window. The numbers are staged on the machine, as "
            "Parameters shows. ⇩ Keep here keeps them, in the Tool window or in Selected, "
            "and the machine has the new tool for everyone. The part's own lets it go.",
            forward=("part-parameters", "selected", "tool"),
            shown_by=("64-a-tool-changed.md#4",),
            owns=("part-parameters",),
            puts=(("edit", "cnc_router"),),
        ),
        Step(
            "again",
            "Again",
            "The Record has the change, dated. What was found with the old tool is not the "
            "new one's. A router's allowance is kept for the width it was measured with: "
            "Calibrate a router cuts a face with the new one. A printer's first-layer "
            "offset is kept for each bore: print a one-layer square and keep what it shows.",
            forward=("tool-record", "tool"),
            shown_by=("64-a-tool-changed.md#5",),
            owns=("tool-record",),
            hands_to=(("calibrate", "choose"), ("level", "heat")),
        ),
    ),
)


# A printer made ready to print, before any part is printed on it. Feed a printer checks
# that it feeds the plastic it is asked for, and Place a nozzle finds where its nozzle
# stands on the first layer. Two short journeys, chained: the first hands on to the second, and the second to Level a bed and
# Print a part. Neither sends the printer a line itself: the Print window's buttons do,
# pressed by the reader, with control armed.
EXTRUSION = Journey(
    id="extrusion",
    title="Feed",
    group="Machine",
    requires="machine",
    opened_by="a printer's badge or its row in Site, then its Print window",
    view=_machine_view("machine-print", active="machine-print"),
    name="Feed a printer",
    staged_on=(("machine", "printer_1"),),
    steps=(
        Step(
            "heat",
            "Heat",
            "Arm control in the Machine and set the hotend to the filament's temperature in "
            "its pad, under Heaters. The check feeds plastic through a hot nozzle, and is "
            "refused through a cold one.",
            forward=("machine",),
            owns=("machine",),
        ),
        Step(
            "mark",
            "Mark",
            "Mark the filament 120 mm above where it enters the extruder, with a pen or a "
            "piece of tape. What is left to the mark after the feed says what was fed.",
            forward=("machine-print",),
            owns=("machine-print",),
        ),
        Step(
            "feed",
            "Feed",
            "Press Extrude 100 mm in the Print window's extrusion row. It feeds for about a "
            "minute, in ten slow moves. The tour does not press it.",
            forward=("machine-print",),
        ),
        Step(
            "measure",
            "Measure",
            "Measure from the extruder's inlet to the mark, type it under mm left and press "
            "Keep. 20 mm left is all that was asked. The row says what was fed, and what to "
            "look at where the printer fed short.",
            forward=("machine-print",),
        ),
        Step(
            "return",
            "Return",
            "Press Retract and return and watch the nozzle: five retractions at a print's "
            "speeds, then a little fed. Press Came at once, or Hesitated where the plastic "
            "waited or came thin.",
            forward=("machine-print",),
            hands_to=(("first-layer", "ladder"),),
        ),
    ),
)

FIRST_LAYER = Journey(
    id="first-layer",
    title="Place",
    group="Machine",
    requires="machine",
    opened_by="a printer's badge or its row in Site, then its Print window",
    view=_machine_view("machine-print", active="machine-print"),
    name="Place a nozzle",
    staged_on=(("machine", "printer_1"),),
    steps=(
        Step(
            "ladder",
            "Ladder",
            "Press Ladder beside the first layer row in the Print window. It slices a row of "
            "strips for this printer, the first as the probe puts the nozzle and each after "
            "it 0.05 mm lower, as one print.",
            forward=("machine-print",),
            owns=("machine-print",),
        ),
        Step(
            "print",
            "Print",
            "Arm control in the Machine and press ▶ Print. The strips are laid after the "
            "bed's wait and its probe. The tour does not press ▶ Print.",
            forward=("machine-print",),
            owns=("machine",),
        ),
        Step(
            "read",
            "Read",
            "Read the strips from the left. Lines pressed flat into one smooth sheet are "
            "right. Lines round and standing apart are high: look to the right. Lines thin, "
            "see-through or scraped are low: look to the left.",
            forward=("machine-print",),
        ),
        Step(
            "keep",
            "Keep",
            "Choose the right strip's step in the first layer row: the second strip is 0.05 "
            "mm lower, the third 0.10. The row keeps it for the printer, and every slice "
            "made after takes it.",
            forward=("machine-print",),
            hands_to=(("level", "heat"), ("make", "choose")),
        ),
    ),
)

# Diagnose a board. The router's controller is the board. Its circuit is drawn in Part ›
# Circuit, and the readings a person takes at the bench are filed at the command line.
# The window says the check to take next: every one with the power off, then those with
# it on, and a cable last. The tour files nothing and touches no machine.
DIAGNOSE = Journey(
    id="diagnose",
    title="Diagnose",
    group="Part",
    requires="selected",
    opened_by="a piece's row in Site, then Part › View › Circuit in its ring",
    view=_part_view_on("part-circuit"),
    name="Diagnose a board",
    staged_on=(("circuit", "cnc_router"),),
    steps=(
        Step(
            "board",
            "Board",
            "The router's controller board, drawn from its circuit. Each thing is coloured "
            "by the side of the board it is on, and the board's outline is dashed where its "
            "places were worked out and not read. Click one to see what it is and where that came from.",
            forward=("part-circuit",),
            owns=("part-circuit",),
        ),
        Step(
            "off",
            "Off",
            "Unplug the supply and every cable. Take the check the window names next with "
            "a meter, and file what it reads with the command under it. Press Read again. "
            "Each reading rules out the failures that do not fit it.",
            forward=("part-circuit",),
        ),
        Step(
            "on",
            "On",
            "When no check with the power off is left, the window names one with it on. "
            "Plug the supply in with the motor and the USB cable still out, and read the "
            "rails it asks for.",
            forward=("part-circuit",),
        ),
        Step(
            "cable",
            "Cable",
            "A cable goes in last. The window holds that check back until both rails and the "
            "socket itself have read good, and says what it waits for.",
            forward=("part-circuit",),
        ),
        Step(
            "fix",
            "Fix",
            "One failure left says its fix. Where none is left, what is wrong is nothing "
            "written for this board. apothecary circuit export writes the board, its "
            "readings and what they say as a graph for codecarto.",
            forward=("part-circuit",),
        ),
    ),
)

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
    EXTRUSION,
    FIRST_LAYER,
    LEVEL,
    SETUP,
    UPGRADE,
    RETOOL,
    DIAGNOSE,
    BADGE_CUT,
    COMPOSE,
    JOIN,
)


def by_id(journey_id: str) -> Journey:
    return next(j for j in JOURNEYS if j.id == journey_id)


def _now(site: str, put: Tuple[str, str]) -> List[str]:
    """A put as the page reads it. Its piece is at the name the piece has now, however
    the piece was renamed (``apothecary/renames.py``). A part's name is no piece's, and
    it stays as it is."""
    from .renames import current

    verb, subject = put
    if verb in ("pin", "picture", "shapes") and ":" in subject:
        piece, _, rest = subject.partition(":")
        return [verb, f"{current(site, piece)}:{rest}"]
    return [verb, current(site, subject)]


def manifest(journeys: Tuple[Journey, ...] = JOURNEYS) -> List[Dict[str, Any]]:
    """Every journey as the page reads it, in plain JSON. A test may give its own
    journeys instead. Each put is at the names its site's pieces have now."""
    return [
        {
            "id": j.id,
            "title": j.title,
            "group": j.group,
            "requires": j.requires,
            "opened_by": j.opened_by,
            "view": j.view,
            # A worked example is called by the journey it is an example of, and what of.
            "name": f"{by_id(j.example_of).name}, {j.example}" if j.example_of else j.name,
            "staged_on": [_now(j.site, put) for put in j.staged_on],
            "site": j.site,
            "example_of": j.example_of,
            "example": j.example,
            "steps": [
                {
                    "id": s.id,
                    "label": s.label,
                    "hint": s.hint,
                    "handed": s.handed,
                    "hands_to": [list(to) for to in s.hands_to],
                    "forward": list(s.forward),
                    "owns": list(s.owns),
                    "draws": s.draws,
                    "puts": [_now(s.site or j.site, put) for put in s.puts],
                    "stands_alone": s.stands_alone,
                    "site": s.site or j.site,
                }
                for s in j.steps
            ],
        }
        for j in journeys
    ]
