"""Focused systems: one subject each, in windows of its own.

A focused system is a subject the page focuses on -- a rotor/stator pair, a
part, a board -- and how the page holds it: a main window with the subject and
its verbs, and sections, each a window of its own grouped under the system,
closed until asked for (a stack's +, the header's ⊞ Windows, a verb that acts
on it, or the system's view). The view lays the main window, every section and
the world out together.

Each system is one entry here, and everything else reads it: the page
registers its windows and its view from ``manifest()``, given to it as it is
rendered (``static/systems.js``); the canvas ring has a cell for its view under
Panels › Windows (``menu.py``); and the tests hold each widget's sections to its
entry. governance/qm/project/plans/focused-systems-2026-10-22.md is the plan these follow.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Union

# A view's layout is written in window ids, as panels.js's resolveView reads it:
# "id" is a window (a stack of its own); {"stack": [...ids], "size", "active"} a
# stack of tabs; {"row": [...]} and {"column": [...]} split, each child with an
# optional "size" (per cent); {"world": True, "size"} is the world's window.
Layout = Dict[str, Any]


@dataclass(frozen=True)
class Section:
    """One part of a system, a window of its own: ``<system>-<id>``."""

    id: str
    title: str
    # What it holds, said where the window is listed (its tooltip).
    holds: str
    # Where it opens when asked for outside its view: beside the system's main
    # window as a tab (None), as a tab beside another window (its id), in a stack of
    # its own in the column beside the world ("column"), or beside the world
    # ("beside") -- panels.js's homes.
    home: Optional[str] = None
    # The ring's verbs that act on it, which open it: an action named, or every
    # action under a prefix that ends with ":".
    verbs: Tuple[str, ...] = ()
    # Its title for a kind of subject where it differs from ``title`` (a Print
    # section is a router's Cut): the page titles its window by the subject's kind.
    titles: Dict[str, str] = field(default_factory=dict)
    # The kind of subject it is for (a board that is a printer, a router or a devkit),
    # where it is for some kinds only, one or a tuple: a subject of another kind has
    # no such window.
    kind: Optional[Union[str, Tuple[str, ...]]] = None
    # Opened when a link to its subject is followed: a link is a request for it.
    on_link: bool = False


@dataclass(frozen=True)
class System:
    id: str
    title: str
    # Its group in ⊞ Windows and a stack's +.
    group: str
    # The main window's id: the subject and its verbs.
    main: str
    sections: Tuple[Section, ...]
    # The view: the main window, every section and the world laid out together.
    view: Layout
    # Its view's cell under Panels › Windows (a ring label, twelve characters at most).
    cell: str
    # How a person opens its subject: said where its view is asked for without it.
    opened_by: str
    # The ring that holds its view's cell where that is not Panels › Windows, whose
    # eight cells are taken: a window's id, the view's cell being in that window's ring.
    cell_in: Optional[str] = None
    # Registered only while its subject is open (a board's Machine), and left out
    # of the layout a browser remembers.
    transient: bool = False

    def window(self, section: str) -> str:
        """A section's window id."""
        return f"{self.id}-{section}"

    def home(self, section: Section) -> str:
        """Where a section opens when asked for outside the view."""
        return section.home or self.main

    def windows(self) -> List[str]:
        """Every window of the system: the main window, then each section's."""
        return [self.main, *(self.window(s.id) for s in self.sections)]


AIRGAP = System(
    id="airgap",
    title="Airgap",
    group="Airgap",
    main="airgap",
    cell="Airgap view",
    opened_by="Panels › Airgap › Airgap",
    sections=(
        Section(
            "metrics",
            "Metrics",
            "the metrics document, grouped: geometry, windings, field, dynamics",
        ),
        Section(
            "field",
            "Winding functions and gap field",
            "each phase's N(θ) and the gap flux density at the rotor angle",
        ),
        Section("gap-map", "Gap map g(θ, φ)", "the gap over stator angle and rotor angle"),
        Section(
            "inductance",
            "Phase inductance and commutation",
            "each phase's L against rotor angle, and the currents applied",
        ),
        Section("torque", "Co-energy and torque", "W′ and T against rotor angle"),
        Section(
            "harmonics",
            "Harmonic overlap",
            "the orders both surfaces carry, and the dominant ripple order",
        ),
        Section("run-up", "Run-up: speed and torque", "the run's speed and torque against time"),
        Section(
            "orbit",
            "Rotor orbit and stator modes",
            "the rotor centre's path, the clearance and touchdown rings, the stator's modes",
        ),
        Section("vibration", "Vibration spectrum", "the run's vibration spectrum"),
        Section("rig", "Rig", "the settings the geometry runs under, one JSON document"),
        Section(
            "sweep",
            "Sweep",
            "a metric mapped over two of the SCAD's names",
            verbs=("airgap:sweep",),
        ),
    ),  # fmt: skip
    view={
        "row": [
            {
                "column": [
                    {"stack": ["airgap"], "size": 60},
                    {
                        "stack": ["airgap-metrics", "airgap-rig", "airgap-sweep", "selected"],
                        "size": 40,
                        "active": "airgap-metrics",
                    },
                ],
                "size": 34,
            },
            {
                "column": [
                    {"stack": ["airgap-field", "airgap-gap-map"], "size": 50},
                    {
                        "stack": ["airgap-torque", "airgap-inductance", "airgap-harmonics"],
                        "size": 50,
                    },
                ],
                "size": 33,
            },
            {
                "column": [
                    {"world": True, "size": 44},
                    {"stack": ["airgap-run-up", "airgap-orbit", "airgap-vibration"], "size": 56},
                ],
                "size": 33,
            },
        ]
    },
)

PART = System(
    id="part",
    title="Part",
    group="Part",
    # Selected: the piece, its place and facts, its part, what it is drawn from, its
    # envelope and ghost, Download SCAD, and the staged changes' bar (Apply, Revert,
    # Defaults, Undo, Redo). Its board, a camera's own and its pictures are sections.
    main="selected",
    cell="Part view",
    opened_by="a piece's row in Site",
    sections=(
        # In a stack of its own under Selected, so the bar's Apply stays in view.
        Section(
            "parameters",
            "Parameters",
            "the piece's numbers as controls, tied to its text",
            home="column",
            verbs=("part:edit",),
            on_link=True,
        ),
        # Beside the world, as tall as it.
        Section(
            "scad",
            "SCAD editor",
            "the part's SCAD in the editor: checked as typing stops, rendered, and saved "
            "under the name beside Save, as a variant Variants lists",
            home="beside",
            verbs=("part:scad", "part:save"),
        ),
        # Every saved variant: Part › Variants' cells, and Part › Variants › Deleted's.
        Section(
            "variants",
            "Variants",
            "every saved variant of the part, with what it changes: drawn from its row, "
            "renamed, duplicated, an earlier save restored, compared, deleted to the trash "
            "and restored from it; and the pieces made of each, and of none, each opening "
            "its drawer in Feedback",
            home="part-parameters",
            verbs=("part:variant:", "part:trash:"),
        ),
        Section(
            "history",
            "History",
            "this tab's recent applies of the part, each drawn again from the cache",
            home="part-parameters",
        ),
        Section(
            "readiness",
            "Readiness",
            "whether the part is ready to print and check against a real one",
            home="part-parameters",
        ),
        # What the piece selected has beside its name, place and facts. Selected draws
        # each, and the page lifts it into its window (liftPieceSections): a piece newly
        # selected that has one has its window opened under Selected.
        Section(
            "device",
            "Device",
            "the board that is this piece: opened as its Machine, pinned to it from the "
            "ports that answer or by its identity, unpinned, scanned for, and flashed "
            "with the sketch the piece names",
            home="column",
            verbs=("device:pin", "device:unpin", "device:rescan"),
        ),
        Section(
            "camera",
            "Camera",
            "what a camera is and sees: its device, where its picture lands, Take "
            "picture, its preview and the pictures it took",
            home="column",
        ),
        Section(
            "pictures",
            "Picture views",
            "the pictures the piece, or the floor, is seen in: each view a row that "
            "draws it, the shape chosen on its mat, and how wide the picture is",
            home="column",
            verbs=("picture:views",),
        ),
        # The part's cabinet (apothecary/cabinet.py): filled by its own widget
        # (widgets/feedback.js), not the editor, on the part a piece's ring or a print's
        # end opened it on.
        Section(
            "feedback",
            "Feedback",
            "the part's cabinet: a drawer for each piece made of it, and what is said of a "
            "piece filed there -- what calipers read, the faults it shows, a note -- with "
            "the turn it makes taken into its printer's next slices, or undone",
            home="part-parameters",
            verbs=("feedback:",),
        ),
        # The part's board (apothecary/circuits): filled by its own widget
        # (widgets/circuit.js), on the part a piece's ring opened it on.
        Section(
            "circuit",
            "Circuit",
            "the part's board, or any circuit kept, drawn from its circuit: a map where its "
            "things have places, each by the side of the board it is on, and a schematic; "
            "and what the readings filed at the bench say: the failures that remain, those "
            "ruled out, and the check to take next",
            # Beside the world, as tall as it: a map and what to do next want the room.
            home="beside",
            verbs=("circuit:",),
        ),
    ),  # fmt: skip
    view={
        "row": [
            {"world": True, "size": 44},
            {
                "column": [
                    {"stack": ["selected"], "size": 28},
                    # What the piece has beside its facts: minimised to its tabs while
                    # the piece has none of them.
                    {"stack": ["part-device", "part-camera", "part-pictures"], "size": 18},
                    {
                        "stack": [
                            "part-parameters",
                            "part-variants",
                            "part-history",
                            "part-readiness",
                            "part-feedback",
                            "part-circuit",
                        ],
                        "size": 54,
                        "active": "part-parameters",
                    },
                ],
                "size": 26,
            },
            {
                "column": [
                    {"stack": ["part-scad"], "size": 68},
                    {"stack": ["site", "problems", "scad"], "size": 32},
                ],
                "size": 30,
            },
        ]
    },
)

MACHINE = System(
    id="machine",
    title="Machine",
    group="Machine",
    # The Machine: the board's head -- its link verbs, the control latch, ⏹ E-STOP --
    # what it is and its link, and its state.
    main="machine",
    cell="Machine view",
    opened_by="a board's ring, Device › Open",
    transient=True,
    # In one stack of their own under the Machine, so its head and E-STOP stay in view.
    # A printer's Machine has a printer's sections, a router's a router's and a
    # devkit's a devkit's: the page attaches those of the board's kind, again when it
    # is identified as another. Status and Print serve the two G-code machines, each
    # showing that machine's cards and words.
    sections=(
        Section(
            "status",
            "Status",
            "a printer's hotend, bed, position, SD print, endstops and filament; "
            "a router's state, positions, spindle, feed and pins",
            home="column",
            verbs=("device:poll",),
            kind=("printer", "router"),
            on_link=True,
        ),
        Section(
            "temperature",
            "Temperature",
            "a printer's hotend and bed against time, their targets dashed",
            home="column",
            kind="printer",
        ),
        Section(
            "print",
            "Print",
            "a printer's print from here, or a router's cut: the files kept, what it "
            "makes, Slice (a printer's) or Toolpath (a router's), the file's path drawn in "
            "the world, the job",
            home="column",
            verbs=("print:", "slice:", "toolpath:"),
            kind=("printer", "router"),
            titles={"router": "Cut"},
        ),
        Section(
            "level",
            "Bed level",
            "a printer's bed: probed or read, its mesh, its corners, its records; a "
            "router's table, mapped by its probe at a grid of points, the same",
            home="column",
            verbs=("level:",),
            kind=("printer", "router"),
            titles={"router": "Table map"},
        ),
        Section(
            "sketch",
            "Sketch",
            "a devkit's sketch: what it should run, and what it was heard saying",
            home="column",
            # A hello heard is said here as well as in the log.
            verbs=("device:query", "device:listen"),
            kind="devkit",
            on_link=True,
        ),
        Section(
            "flashing",
            "Flashing",
            "a devkit's sketch built and uploaded to this port, and the task's output",
            home="column",
            verbs=("device:flash",),
            kind="devkit",
        ),
        Section(
            "log",
            "Log",
            "the board's one log: a printer's comms, or a devkit's serial output",
            home="column",
            verbs=("device:listen", "device:query", "device:probe"),
            on_link=True,
        ),
    ),  # fmt: skip
    # Every window of the board's kind in view, none behind another: a printer's
    # Status and Temperature under the Machine, its Print, Bed level and Log beside them;
    # a devkit's Sketch and Flashing under it, its Log beside them. Selected and Site
    # stay, each at a foot, so a board's row and its Device line are there to act on.
    view={
        "row": [
            {"world": True, "size": 34},
            {
                "column": [
                    {"stack": ["machine"], "size": 26},
                    {"stack": ["machine-status", "machine-sketch"], "size": 25},
                    {"stack": ["machine-temperature", "machine-flashing"], "size": 25},
                    {"stack": ["selected"], "size": 24},
                ],
                "size": 33,
            },
            {
                "column": [
                    {"stack": ["machine-print"], "size": 34},
                    {"stack": ["machine-level"], "size": 22},
                    {"stack": ["machine-log"], "size": 22},
                    {"stack": ["site", "jobs", "pinned"], "size": 22, "active": "site"},
                ],
                "size": 33,
            },
        ]
    },
)


FAMILY = System(
    id="family",
    title="Family",
    group="Family",
    # The Procedure: the site's steps and GO. It keeps the id it had, so every address
    # that names it holds still.
    main="procedure",
    cell="Family view",
    opened_by="⊞ Windows › Procedure",
    sections=(
        Section(
            "members",
            "Members",
            "each member of the family, how it is reached, its state where the hub started "
            "it, and its door to the window its next step works in",
        ),
        Section(
            "deliveries",
            "Deliveries",
            "the hub's audit, newest first: each delivery's step, member, status, "
            "milliseconds and the instance that took it",
        ),
        # A member's window each, driven through this server (family/plugins.py), tabs
        # beside Members.
        Section(
            "joe",
            "joe",
            "joe, the microphone at a machine: whether it answers, what it hears, the "
            "machine and microphone it keeps, its token handed by the hub, and listening "
            "started or stopped",
            home="family-members",
        ),
        Section(
            "alfred",
            "alfred",
            "alfred, the camera's record of each job: whether it answers, what it holds, "
            "its token handed by the hub, and following started or stopped",
            home="family-members",
        ),
    ),  # fmt: skip
    # The Procedure tall beside the world, alone in its stack; Members and Deliveries in
    # the column, then Jobs with the Workspace and Site behind it, the tallest there, as a
    # machine's hour holds its cameras' frames, and Selected. A window
    # the page opens later -- a step's door opening a Machine, whose home is with the
    # tabbed windows, the Workspace among them -- opens there, never over the Procedure.
    # Run a site lays out the same (journeys.py), so the view and the journey agree.
    view={
        "row": [
            {"world": True, "size": 34},
            {"stack": ["procedure"], "size": 30},
            {
                "column": [
                    {
                        "stack": ["family-members", "family-joe", "family-alfred"],
                        "size": 18,
                        "active": "family-members",
                    },
                    {"stack": ["family-deliveries"], "size": 22},
                    {"stack": ["jobs", "working", "site"], "size": 36, "active": "jobs"},
                    {"stack": ["selected"], "size": 24},
                ],
                "size": 36,
            },
        ]
    },
)


TOOL = System(
    id="tool",
    title="Tool",
    # A machine's tool is the machine's: its windows wear the Machine's colour and its
    # cell is Panels › Machine › Tool.
    group="Machine",
    # The Tool: the bit in a router or the nozzle on a printer, drawn to its numbers,
    # with a control for each, and Stage, Keep here and Revert.
    main="tool",
    cell="Tool view",
    cell_in="tool",
    opened_by="a printer or a router selected in Site",
    sections=(
        Section(
            "follows",
            "What follows",
            "what a toolpath or a slice takes from the tool fitted, or would from the one "
            "described: passes, feeds, the deepest cut and the allowance; the slicer's "
            "machine, its process and the first-layer offset",
            home="column",
            verbs=("tool:stage", "tool:revert"),
        ),
        Section(
            "rack",
            "Rack",
            "the site's bits and nozzles not fitted, each with its numbers, a note and a "
            "photograph where one was taken: kept from the one described, used from its "
            "row, removed",
            home="column",
            verbs=("tool:rack", "tool:use", "tool:photo", "tool:remove"),
        ),
        Section(
            "record",
            "Record",
            "the machine's dated record of its tool: what was fitted, and what it replaced",
            home="tool-follows",
        ),
        Section(
            "switch",
            "Switch",
            "the machine switched between what is changed on it by hand: each thing, what "
            "it is now and a button for each thing it can be, and its setups, which switch "
            "several at once",
            home="tool-rack",
        ),
    ),  # fmt: skip
    # The Tool beside the world with what follows under it, then the rack over Selected
    # and Parameters, where what is staged is seen and Keep here keeps it.
    view={
        "row": [
            {"world": True, "size": 36},
            {
                "column": [
                    {"stack": ["tool"], "size": 56},
                    {
                        "stack": ["tool-follows", "tool-record"],
                        "size": 44,
                        "active": "tool-follows",
                    },
                ],
                "size": 32,
            },
            {
                "column": [
                    {"stack": ["tool-rack", "tool-switch"], "size": 40, "active": "tool-rack"},
                    {"stack": ["selected", "site"], "size": 30, "active": "selected"},
                    {"stack": ["part-parameters"], "size": 30},
                ],
                "size": 32,
            },
        ]
    },
)


# In the order their views are listed: under Panels › Windows, after the
# layout's own two cells, and in ⚙ View after Default. The Tool's view is listed in
# ⚙ View and has its cell in the Tool's own ring (``cell_in``).
SYSTEMS: Tuple[System, ...] = (PART, MACHINE, AIRGAP, FAMILY, TOOL)


def by_id(system_id: str) -> System:
    return next(s for s in SYSTEMS if s.id == system_id)


def manifest(systems: Tuple[System, ...] = SYSTEMS) -> List[Dict[str, Any]]:
    """Every system (or those given: a test's own) as the page reads it: plain JSON."""
    return [
        {
            "id": s.id,
            "title": s.title,
            "group": s.group,
            "main": s.main,
            "cell": s.cell,
            "cell_in": s.cell_in,
            "opened_by": s.opened_by,
            "transient": s.transient,
            "sections": [
                {
                    "id": sec.id,
                    "title": sec.title,
                    "titles": dict(sec.titles),
                    "holds": sec.holds,
                    "window": s.window(sec.id),
                    "home": s.home(sec),
                    "verbs": list(sec.verbs),
                    "kind": list(sec.kind) if isinstance(sec.kind, tuple) else sec.kind,
                    "on_link": sec.on_link,
                }
                for sec in s.sections
            ],
            "view": s.view,
        }
        for s in systems
    ]
