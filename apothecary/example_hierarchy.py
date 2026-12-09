"""Worked example: a garage workbench with a 3D printer on it, a CNC router on
its stand, inside its own building shell, alongside abstract utility fixtures
and storage.

A prototype, under hierarchy.py's draft record: it demonstrates
apothecary/hierarchy.py's fractal Assembly against a concrete, spatially
verifiable scene rather than an eyeballed one: one Site
("Garage") containing multiple independently-sourced Structures -- the
workbench, the 3D printer sitting on top of it, the boards beside it, the garage
building itself (walls with a door and a window cut into them), one
Structure per abstract utility fixture (lighting, HVAC, electrical, fluids),
a storage shelving unit, and a CNC router on a stand of its own. Each is
built from one or more named Substructure
systems -- a printer (and the building, and each fixture) is bought/built as
a whole unit, same as the bench, so all are Structures (siblings within the
Site); the *systems within* a Structure (a frame, a gantry, a wall, a
fixture's housing) are Substructures.

The fixtures and storage are deliberately simple stubs -- a
housing plus, where relevant, one named "output" Feature standing in for the
system's actual business end (a lens, a vent grille, a receptacle face, a
spigot, a shelf) -- left for further development, not modeled in functional
detail. The building shell's door and window are openings only, no panel or
pane.

"Verifiable" means more than "it renders": the printer and every board carry a
``footprint`` (see ``Structure.world_bounds()`` in ``hierarchy.py``), so
``tests/test_garage_workbench.py`` checks, in code, that each sits exactly on
the bench's top surface, stays within the bench's footprint, and doesn't
overlap its neighbours -- and that the rest (the building, fixtures, storage,
the router and its stand) don't overlap anything either, without being
held to that same bench-specific rule (see ``BENCH_MOUNTED_STRUCTURES`` and
``validate_garage_layout``) -- not just that the generated .scad "looks about
right."

A printer's ``status`` (``PRINTER_STATUSES``) is set by hand from the viewer
(maintenance, offline) and by the machine itself, through its polls; the
router's (``ROUTER_STATUSES``) the same way, from its controller's polls. The
router is an AnoleX 4060-Evo Ultra 2 (parts/anolex_4060_evo_ultra_2), drawn
as the machine is, its working area its ``build_volume`` and its controller
the node a port is pinned to.
"""

from __future__ import annotations

from typing import List, Optional

from .hierarchy import (
    Assembly,
    Feature,
    LayoutReport,
    LayoutViolation,
    Site,
    Structure,
    Substructure,
)
from .models.bounds import BoundingBox3D
from .models.vectors import Vector3D
from .primitives import Cube, Cylinder
from .projects.parts import anolex_4060_evo_ultra_2 as anolex
from .projects.parts import (
    bed_shims,
    ender3,
    footpedal,
    router_coupon,
    stream_deck_plus,
    whiteboard,
)
from .transforms import Translate

# Bench dimensions (mm)
BENCH_WIDTH = 1800.0
BENCH_DEPTH = 600.0
LEG_HEIGHT = 750.0
TABLETOP_THICKNESS = 30.0
BENCH_TOP_Z = LEG_HEIGHT + TABLETOP_THICKNESS  # world Z of the bench's usable surface

LEG_SIZE = 40.0
LEG_INSET = 50.0

# A printer is an Ender 3, drawn as the machine is (parts/ender3, from
# published dimensions): the frame's footprint, with the LCD hung off the
# front, the power supply on the right and the spool over it, is what the
# part's wrapper says it is. The posts and top bar below are the same
# extrusions the model draws, so the site's own render and the viewer's
# picture agree.
PRINTER_WIDTH = ender3.OVERALL.x  # 470: the frame is 400, the PSU and the spool tube make the rest
PRINTER_DEPTH = ender3.OVERALL.y  # 454: the frame is 410, the LCD hangs 41 off the front, at y < 0
PRINTER_HEIGHT = ender3.OVERALL.z  # with a spool on the holder
PRINTER_FRONT = -41.0  # where the LCD's bracket ends, in the printer's frame
POST_SIZE = 20.0  # 2020 / 2040 extrusion
UPRIGHT_Y = 150.0  # where the Z uprights stand along Y, the model's upright_y
UPRIGHT_HEIGHT = 420.0
TOP_BAR_Z = 440.0

# Where each printer sits on the bench (world X, world Y), at BENCH_TOP_Z: one
# 470 mm machine at the left end, the boards at the right end, and the bench's
# middle clear between them, so a camera added above the bench looks down at
# the bench -- see tests/test_garage_workbench.py for the checks this
# satisfies.
PRINTER_X_POSITIONS = [100.0]
PRINTER_Y_POSITION = 150.0

# Every printer Structure.status is one of these; enforced at the API layer
# (see api.py's PRINTER_STATUSES-checking endpoint), not in hierarchy.py --
# a Structure's status is a free-form string there, this is the scenario's
# closed set of meaningful values for *this* example.
PRINTER_STATUSES = ["idle", "printing", "offline", "maintenance"]
# The router's: its controller's state word folded to the site's vocabulary
# (apothecary/firmware/grbl.py says how), and the two a person sets by hand.
ROUTER_STATUSES = ["idle", "running", "hold", "alarm", "offline", "maintenance"]
# Every status a machine's polls may set on its node: what the status sync accepts.
MACHINE_STATUSES = list(dict.fromkeys([*PRINTER_STATUSES, *ROUTER_STATUSES]))

# Structures meant to sit on the workbench's top surface in this scenario --
# an explicit role list, not inferred from current position (which is
# exactly what validate_garage_layout's "is it still on the bench" check
# might be catching as wrong). Everything else in the garage (the building
# itself, wall-/ceiling-mounted fixtures, floor-standing tools, shelving) is
# still checked for generic overlap by Site.validate(), just not against
# this bench-specific rule.
BENCH_MOUNTED_STRUCTURES = {
    "printer_1",
    "esp32_blink",
    "footpedal",
    "arduino_uno",
    "raspberry_pi_4",
    "teensy_40",
    "stream_deck",
}

# The boards at the bench's right end, from x 1620 on, so the firmware seam has scene nodes to bind real devices to: an ESP32 devkit
# running parts/esp32_blink/, drawn as the board it is (parts/boards/
# esp32_devkitc), the footpedal part (parts/footpedal/, which carries its
# own sketch), and an Arduino Uno, a Raspberry Pi 4 and a Teensy 4.0 lying
# where a person would put them -- each a board model from its maker's
# published drawing (parts/boards/). All inside the 600 mm bench depth.
ESP32_BLINK_SIZE = Vector3D(x=55.0, y=28.0, z=16.0)  # a DevKitC standing on its pins
ESP32_BLINK_POSITION = Vector3D(x=1640.0, y=150.0, z=BENCH_TOP_Z)
_PEDAL = footpedal.FootpedalParams()
FOOTPEDAL_SIZE = Vector3D(x=_PEDAL.x, y=_PEDAL.y, z=_PEDAL.z)
FOOTPEDAL_POSITION = Vector3D(x=1620.0, y=20.0, z=BENCH_TOP_Z)
# The Stream Deck + (parts/stream_deck_plus, from the maker's published size) at the
# bench's right end, behind the boards and facing the front, within reach of a person
# standing at the bench: the controller whose knobs jog the machines
# (apothecary/firmware/deck_control.py). Outside the bench's clear stretch between
# printer_1 and the boards, where a picture pinned at the bench is laid
# (apothecary/vision/free_space.py), so a pinned picture stands where it would without
# it; and clear of printer_1 moved along the bench to the footpedal, the one overlap
# the site tests ask a person to see.
STREAM_DECK_SIZE = stream_deck_plus.OVERALL
STREAM_DECK_POSITION = Vector3D(x=1650.0, y=440.0, z=BENCH_TOP_Z)
BENCH_BOARDS = [
    # (node name, part, position on the bench, footprint the model fits in)
    (
        "arduino_uno",
        "arduino_uno",
        Vector3D(x=1650.0, y=210.0, z=BENCH_TOP_Z),
        Vector3D(x=76.0, y=54.0, z=14.0),
    ),
    (
        "raspberry_pi_4",
        "raspberry_pi_4",
        Vector3D(x=1640.0, y=290.0, z=BENCH_TOP_Z),
        Vector3D(x=88.0, y=58.0, z=18.0),
    ),
    (
        "teensy_40",
        "teensy_40",
        Vector3D(x=1660.0, y=380.0, z=BENCH_TOP_Z),
        Vector3D(x=38.0, y=18.0, z=16.0),
    ),
]

# --- Garage building shell (mm) -- wraps around the workbench with room to
# walk in front of it; a hollow rectangular shell, not a solid one, so the
# Structure itself carries no footprint (see _build_garage_building's
# docstring for why) -- only its four walls do.
#
# Depth (y) runs well past the workbench/printer/storage cluster (all of
# which sit within y=0..900) -- a single-car garage is normally longer than
# its equipment needs, with open floor between the door and the workbench,
# not a room sized to shrink-wrap its contents. Width (x) is 6000 mm, set by
# the east wall (GARAGE_MAX.x): electrical and fluids stand by the west wall,
# and storage_shelving and the router's stand are placed from GARAGE_MAX.x,
# below, so they stand against the east wall wherever it is.
GARAGE_MIN = Vector3D(x=-500.0, y=-500.0, z=0.0)
GARAGE_MAX = Vector3D(x=5500.0, y=5500.0, z=2600.0)
WALL_THICKNESS = 100.0
# The whiteboard (parts/whiteboard) on the south wall's inner face, between the door
# and the east wall: its back against the wall, its face to the room, its lower edge
# at a standing person's waist. The far wall as the garage is first seen, so it
# stands in front of nothing. What a drawing is made on and a photograph of one is
# squared to (docs/pictures.md).
WHITEBOARD_SIZE = whiteboard.OVERALL
WHITEBOARD_POSITION = Vector3D(
    x=3950.0, y=GARAGE_MAX.y - WALL_THICKNESS - whiteboard.OVERALL.y, z=900.0
)

DOOR_WIDTH = 2400.0
DOOR_HEIGHT = 2100.0

WINDOW_SIZE = 900.0
WINDOW_SILL_HEIGHT = 900.0

# --- Utility fixtures (mm) -- abstract stubs for systems a real garage
# needs (lighting, HVAC, electrical, fluids/plumbing), each just a housing
# with one "output" Feature standing in for its actual business end (a
# lens, a vent grille, a receptacle face, a spigot) -- left for further
# development, not modeled in any functional detail here.
LIGHTING_POSITION = Vector3D(x=900.0, y=900.0, z=2500.0)
HVAC_POSITION = Vector3D(x=1400.0, y=1000.0, z=2450.0)
ELECTRICAL_POSITION = Vector3D(x=-400.0, y=300.0, z=900.0)
FLUIDS_POSITION = Vector3D(x=-400.0, y=1200.0, z=400.0)

# --- Storage (mm) -- shelving stub against the wall opposite the fixtures.
# x is GARAGE_MAX.x - 600 (100mm clearance + 500mm own width), not a literal
# constant, so it stays flush against the east wall wherever that is.
STORAGE_POSITION = Vector3D(x=GARAGE_MAX.x - 600.0, y=100.0, z=0.0)
STORAGE_SIZE = Vector3D(x=500.0, y=600.0, z=2000.0)
SHELF_THICKNESS = 30.0
SHELF_HEIGHTS = [400.0, 900.0, 1400.0]

# --- Subtractive manufacturing (mm) -- the CNC router, an AnoleX 4060-Evo
# Ultra 2 drawn as the machine is (parts/anolex_4060_evo_ultra_2, from
# published dimensions), on a steel stand of its own next to storage, against
# the east wall. The stand is the router's bench: the machine sits on its top
# as printer_1 sits on the workbench's, and its working area is its
# build_volume, where the tool's (0, 0, 0) is on the table.
CNC_STAND_SIZE = Vector3D(x=800.0, y=1100.0, z=750.0)
CNC_STAND_POSITION = Vector3D(x=GARAGE_MAX.x - 100.0 - CNC_STAND_SIZE.x, y=900.0, z=0.0)
CNC_STAND_LEG = 50.0
CNC_STAND_TOP = 40.0
CNC_ROUTER_SIZE = anolex.OVERALL  # the frame, with the X and Y motors past it
# Where the router stands on its stand (world X, world Y): centred on the top,
# so a person can reach round it.
CNC_ROUTER_POSITION = Vector3D(
    x=CNC_STAND_POSITION.x + (CNC_STAND_SIZE.x - CNC_ROUTER_SIZE.x) / 2,
    y=CNC_STAND_POSITION.y + (CNC_STAND_SIZE.y - CNC_ROUTER_SIZE.y) / 2,
    z=CNC_STAND_SIZE.z,
)


def _leg_corners() -> list[tuple[float, float]]:
    far_x = BENCH_WIDTH - LEG_INSET - LEG_SIZE
    far_y = BENCH_DEPTH - LEG_INSET - LEG_SIZE
    return [
        (LEG_INSET, LEG_INSET),
        (far_x, LEG_INSET),
        (LEG_INSET, far_y),
        (far_x, far_y),
    ]


def _build_workbench() -> Assembly:
    tabletop = Translate(
        v=Vector3D(z=LEG_HEIGHT),
        children=[Cube(size=Vector3D(x=BENCH_WIDTH, y=BENCH_DEPTH, z=TABLETOP_THICKNESS))],
    )

    legs = [
        Feature(
            name=f"leg_{i}",
            geometry=Translate(
                v=Vector3D(x=x, y=y, z=0),
                children=[Cube(size=Vector3D(x=LEG_SIZE, y=LEG_SIZE, z=LEG_HEIGHT))],
            ),
        )
        for i, (x, y) in enumerate(_leg_corners())
    ]

    cable_pass_through = Feature(
        name="cable_pass_through",
        geometry=Translate(
            v=Vector3D(x=BENCH_WIDTH / 2, y=BENCH_DEPTH - 50, z=LEG_HEIGHT - 1),
            children=[Cylinder(h=TABLETOP_THICKNESS + 2, r=15, center=False)],
        ),
    )

    frame_system = Substructure(
        name="frame_system",
        footprint=BoundingBox3D(
            min_point=Vector3D(),
            max_point=Vector3D(x=BENCH_WIDTH, y=BENCH_DEPTH, z=BENCH_TOP_Z),
        ),
        base=tabletop,
        additions=legs,
        subtractions=[cable_pass_through],
    )

    return Structure(
        name="workbench",
        material="Steel frame, pine top",
        footprint=BoundingBox3D(
            min_point=Vector3D(),
            max_point=Vector3D(x=BENCH_WIDTH, y=BENCH_DEPTH, z=BENCH_TOP_Z),
        ),
        category="furniture",
        substructures=[frame_system],
    )


# The printer's controller board, in the electronics box under the bed at
# the front left: a Creality V4.2.2, drawn as the board it is
# (parts/boards/creality_v422). This is the node a real printer's serial
# port is pinned to (see firmware/bindings.py): the board is what Apothecary
# talks to, and the printer Structure above it takes its status from the
# board's polls (api.py's _sync_printer_status walks up to the nearest
# status-bearing ancestor). Binding the Structure itself still works; the
# board is where the monitoring belongs.
MAINBOARD_SIZE = Vector3D(x=102.0, y=74.0, z=15.0)
MAINBOARD_POSITION = Vector3D(x=14.0, y=50.0, z=5.0)  # in the electronics box's frame
ELECTRONICS_BOX = ender3.ELECTRONICS_BOX  # the box, in the printer's frame


def _build_mainboard() -> Assembly:
    return Substructure(
        name="mainboard",
        position=MAINBOARD_POSITION,
        footprint=BoundingBox3D(min_point=Vector3D(), max_point=MAINBOARD_SIZE),
        part_ref="creality_v422",
        comment="Controller board -- pin the printer's port here",
    )


def _build_printer(name: str, *, x: float, y: float, status: str = "idle") -> Assembly:
    # The electronics box under the bed, holding the mainboard. The box's
    # walls are the printer model's; this node is where the board lives.
    frame_system = Substructure(
        name="frame_system",
        position=ELECTRONICS_BOX.min_point,
        footprint=BoundingBox3D(
            min_point=Vector3D(),
            max_point=ELECTRONICS_BOX.max_point - ELECTRONICS_BOX.min_point,
        ),
        children=[_build_mainboard()],
    )

    # A Substructure nested inside a Substructure, containing a Feature with
    # its own child Feature: Structure -> Substructure -> Substructure ->
    # Feature -> Feature, one level deeper than the ADR's fixed four.
    # Demonstrates apothecary/hierarchy.py's Assembly is unbounded in depth,
    # not just recursive at one level. On an
    # Ender 3 the Y belt's tensioner is at the front of the Y rail.
    tensioner_boss = Feature.boss(
        "belt_tensioner_boss",
        position=Vector3D(x=PRINTER_WIDTH / 2 - 35, y=4, z=2 * POST_SIZE),
        diameter=10,
        height=8,
    )
    tensioner_boss.children = [
        Feature.boss(
            "belt_tensioner_relief_chamfer",
            position=Vector3D(x=PRINTER_WIDTH / 2 - 35, y=4, z=2 * POST_SIZE + 8),
            diameter=12,
            height=1,
        )
    ]
    belt_tensioner_system = Substructure(
        name="belt_tensioner_system",
        footprint=BoundingBox3D(
            min_point=Vector3D(x=PRINTER_WIDTH / 2 - 45, y=0, z=2 * POST_SIZE),
            max_point=Vector3D(x=PRINTER_WIDTH / 2 - 25, y=12, z=2 * POST_SIZE + 9),
        ),
        additions=[tensioner_boss],
    )

    # The Z uprights and the top crossbar: the same 2040 and 2020 extrusions
    # the printer model draws, in the same places, so the site's own render
    # and the viewer's picture of the machine agree.
    frame_w = ender3.FRAME.x
    gantry_system = Substructure(
        name="gantry_system",
        children=[belt_tensioner_system],
        additions=[
            Feature(
                name="left_post",
                geometry=Translate(
                    v=Vector3D(x=0, y=UPRIGHT_Y, z=POST_SIZE),
                    children=[Cube(size=Vector3D(x=POST_SIZE, y=2 * POST_SIZE, z=UPRIGHT_HEIGHT))],
                ),
            ),
            Feature(
                name="right_post",
                geometry=Translate(
                    v=Vector3D(x=frame_w - POST_SIZE, y=UPRIGHT_Y, z=POST_SIZE),
                    children=[Cube(size=Vector3D(x=POST_SIZE, y=2 * POST_SIZE, z=UPRIGHT_HEIGHT))],
                ),
            ),
            Feature(
                name="gantry_bar",
                geometry=Translate(
                    v=Vector3D(x=0, y=UPRIGHT_Y + POST_SIZE / 2, z=TOP_BAR_Z),
                    children=[Cube(size=Vector3D(x=frame_w, y=POST_SIZE, z=POST_SIZE))],
                ),
            ),
        ],
    )

    return Structure(
        name=name,
        material="Aluminum extrusion + PETG",
        position=Vector3D(x=x, y=y, z=BENCH_TOP_Z),
        # The whole machine as the model draws it: the LCD hangs off the front
        # (y < 0), the PSU and the spool tube reach past the frame's right side.
        footprint=BoundingBox3D(
            min_point=Vector3D(x=-2.0, y=PRINTER_FRONT, z=0.0),
            max_point=Vector3D(
                x=PRINTER_WIDTH - 2.0, y=PRINTER_DEPTH + PRINTER_FRONT, z=PRINTER_HEIGHT
            ),
        ),
        build_volume=ender3.BUILD,
        build_origin=ender3.BUILD_ORIGIN,
        status=status,
        category="machine",
        part_ref="ender3",
        substructures=[frame_system, gantry_system],
    )


def _wall_substructure(
    name: str, min_point: Vector3D, max_point: Vector3D, *, subtraction: Optional[Assembly] = None
) -> Assembly:
    """One wall as its own Substructure: an accurate footprint (so zooming
    into the garage shows four real walls, not one placeholder box for the
    whole building -- see _build_garage_building), positioned in the
    building's own local frame the same way every other Substructure is.
    """
    size = Vector3D(
        x=max_point.x - min_point.x, y=max_point.y - min_point.y, z=max_point.z - min_point.z
    )
    return Substructure(
        name=name,
        position=min_point,
        footprint=BoundingBox3D(min_point=Vector3D(), max_point=size),
        base=Cube(size=size),
        subtractions=[subtraction] if subtraction else [],
    )


def _build_garage_building() -> Assembly:
    """The garage's own building shell: four walls with a door and a window
    cut into them. North/south walls run the full exterior width; east/west
    walls fit between them -- standard construction practice, and what keeps
    adjacent walls from claiming the same corner volume (they'd otherwise be
    checked against each other as overlapping siblings, since they're both
    children of this Structure).

    The door and window are openings only (subtracted volume) -- no door
    panel or window pane modeled, a deliberate stub left for further
    development rather than an oversight.
    """
    door_opening = Feature(
        name="door_opening",
        geometry=Translate(
            v=Vector3D(x=(GARAGE_MAX.x - GARAGE_MIN.x - DOOR_WIDTH) / 2, y=-1, z=0),
            children=[Cube(size=Vector3D(x=DOOR_WIDTH, y=WALL_THICKNESS + 2, z=DOOR_HEIGHT))],
        ),
    )
    window_opening = Feature(
        name="window_opening",
        geometry=Translate(
            v=Vector3D(
                x=-1,
                y=(GARAGE_MAX.y - GARAGE_MIN.y - 2 * WALL_THICKNESS - WINDOW_SIZE) / 2,
                z=WINDOW_SILL_HEIGHT,
            ),
            children=[Cube(size=Vector3D(x=WALL_THICKNESS + 2, y=WINDOW_SIZE, z=WINDOW_SIZE))],
        ),
    )

    north_wall = _wall_substructure(
        "north_wall",
        GARAGE_MIN,
        Vector3D(x=GARAGE_MAX.x, y=GARAGE_MIN.y + WALL_THICKNESS, z=GARAGE_MAX.z),
    )
    south_wall = _wall_substructure(
        "south_wall",
        Vector3D(x=GARAGE_MIN.x, y=GARAGE_MAX.y - WALL_THICKNESS, z=GARAGE_MIN.z),
        GARAGE_MAX,
        subtraction=door_opening,
    )
    west_wall = _wall_substructure(
        "west_wall",
        Vector3D(x=GARAGE_MIN.x, y=GARAGE_MIN.y + WALL_THICKNESS, z=GARAGE_MIN.z),
        Vector3D(x=GARAGE_MIN.x + WALL_THICKNESS, y=GARAGE_MAX.y - WALL_THICKNESS, z=GARAGE_MAX.z),
        subtraction=window_opening,
    )
    east_wall = _wall_substructure(
        "east_wall",
        Vector3D(x=GARAGE_MAX.x - WALL_THICKNESS, y=GARAGE_MIN.y + WALL_THICKNESS, z=GARAGE_MIN.z),
        Vector3D(x=GARAGE_MAX.x, y=GARAGE_MAX.y - WALL_THICKNESS, z=GARAGE_MAX.z),
    )

    return Structure(
        name="garage_building",
        material="Wood-framed, steel siding",
        # No footprint at this level, deliberately: an AABB spanning the
        # whole exterior envelope would register as "overlapping" the
        # workbench, the printers, and every fixture this building actually
        # contains -- this model has no notion of a hollow shell, only solid
        # bounding boxes. Each wall's own footprint above is accurate and is
        # what the viewer shows once you zoom in.
        category="wall",
        substructures=[north_wall, south_wall, west_wall, east_wall],
    )


def _build_fixture(
    name: str,
    *,
    material: str,
    position: Vector3D,
    housing_size: Vector3D,
    output: Assembly,
    category: str,
) -> Assembly:
    """An abstract utility fixture: a housing plus one "output" Feature
    standing in for its actual business end. Shared shape for lighting,
    HVAC, electrical, and fluids below -- each is a stub left for further
    development, not a functional system.
    """
    fixture = Substructure(
        name="fixture",
        base=Cube(size=housing_size),
        additions=[output],
        footprint=BoundingBox3D(min_point=Vector3D(), max_point=housing_size),
    )
    return Structure(
        name=name,
        material=material,
        position=position,
        footprint=BoundingBox3D(min_point=Vector3D(), max_point=housing_size),
        category=category,
        substructures=[fixture],
    )


def _build_lighting() -> Assembly:
    return _build_fixture(
        "lighting",
        material="Aluminum housing, LED panel",
        position=LIGHTING_POSITION,
        housing_size=Vector3D(x=400.0, y=100.0, z=50.0),
        output=Feature.boss(
            "light_output", position=Vector3D(x=200, y=50, z=-1), diameter=100, height=2
        ),
        # Lighting runs on the same wiring system as the receptacles --
        # standard M/E/P (mechanical/electrical/plumbing) trade grouping.
        category="electrical",
    )


def _build_hvac() -> Assembly:
    return _build_fixture(
        "hvac",
        material="Galvanized steel ductwork",
        position=HVAC_POSITION,
        housing_size=Vector3D(x=300.0, y=300.0, z=100.0),
        output=Feature.boss(
            "vent_output", position=Vector3D(x=150, y=150, z=-1), diameter=200, height=2
        ),
        category="mechanical",
    )


def _build_electrical() -> Assembly:
    return _build_fixture(
        "electrical",
        material="PVC junction box",
        position=ELECTRICAL_POSITION,
        housing_size=Vector3D(x=100.0, y=150.0, z=200.0),
        output=Feature.boss(
            "outlet_output", position=Vector3D(x=50, y=75, z=90), diameter=60, height=15
        ),
        category="electrical",
    )


def _build_fluids() -> Assembly:
    return _build_fixture(
        "fluids",
        material="Copper pipe stub",
        position=FLUIDS_POSITION,
        housing_size=Vector3D(x=100.0, y=100.0, z=300.0),
        output=Feature.boss(
            "spigot_output", position=Vector3D(x=50, y=50, z=280), diameter=30, height=40
        ),
        category="fluid",
    )


def _build_storage() -> Assembly:
    """Shelving stub: a back panel plus a few shelf Features at increasing
    height -- enough nested structure to demonstrate the shape, not a real
    shelving design.
    """

    def _shelf(name: str, height: float) -> Assembly:
        return Feature(
            name=name,
            geometry=Translate(
                v=Vector3D(z=height),
                children=[
                    Cube(size=Vector3D(x=STORAGE_SIZE.x, y=STORAGE_SIZE.y, z=SHELF_THICKNESS))
                ],
            ),
        )

    shelf_unit = Substructure(
        name="shelf_unit",
        base=Cube(
            size=Vector3D(x=STORAGE_SIZE.x, y=SHELF_THICKNESS, z=STORAGE_SIZE.z),
            comment="Back panel",
        ),
        additions=[_shelf(f"shelf_{i + 1}", height) for i, height in enumerate(SHELF_HEIGHTS)],
        footprint=BoundingBox3D(min_point=Vector3D(), max_point=STORAGE_SIZE),
    )
    return Structure(
        name="storage_shelving",
        material="Powder-coated steel",
        position=STORAGE_POSITION,
        footprint=BoundingBox3D(min_point=Vector3D(), max_point=STORAGE_SIZE),
        category="furniture",
        substructures=[shelf_unit],
    )


def _build_cnc_stand() -> Assembly:
    """The steel stand the router sits on: four legs and a top, the router's bench."""
    legs = [
        Feature(
            name=f"stand_leg_{i}",
            geometry=Translate(
                v=Vector3D(x=x, y=y, z=0),
                children=[
                    Cube(size=Vector3D(x=CNC_STAND_LEG, y=CNC_STAND_LEG, z=CNC_STAND_SIZE.z))
                ],
            ),
        )
        for i, (x, y) in enumerate(
            [
                (0.0, 0.0),
                (CNC_STAND_SIZE.x - CNC_STAND_LEG, 0.0),
                (0.0, CNC_STAND_SIZE.y - CNC_STAND_LEG),
                (CNC_STAND_SIZE.x - CNC_STAND_LEG, CNC_STAND_SIZE.y - CNC_STAND_LEG),
            ]
        )
    ]
    top = Feature(
        name="stand_top",
        geometry=Translate(
            v=Vector3D(x=0, y=0, z=CNC_STAND_SIZE.z - CNC_STAND_TOP),
            children=[Cube(size=Vector3D(x=CNC_STAND_SIZE.x, y=CNC_STAND_SIZE.y, z=CNC_STAND_TOP))],
        ),
    )
    return Structure(
        name="cnc_stand",
        material="Steel, powder-coated",
        position=CNC_STAND_POSITION,
        footprint=BoundingBox3D(min_point=Vector3D(), max_point=CNC_STAND_SIZE),
        category="furniture",
        substructures=[Substructure(name="frame", additions=[*legs, top])],
    )


# The router's controller, in the control box at the back of the base: the
# Grbl_ESP32 board the machine's USB lead reaches, drawn as the board it is
# assumed to be (parts/boards/anolex_grbl_esp32: the maker publishes no
# drawing, and the part's README says what is assumed). This is the node a
# real router's serial port is pinned to (firmware/bindings.py), as
# printer_1's mainboard is: the controller is what Apothecary talks to, and
# the router Structure above it takes its status from the controller's polls.
CONTROLLER_SIZE = Vector3D(x=100.0, y=80.0, z=12.6)  # the board's declared bounds
# In the control box's frame: standing on posts, its USB jack at the box's back
# face, where the part draws the socket.
CONTROLLER_POSITION = Vector3D(x=50.0, y=10.0, z=10.0)
CONTROL_BOX = anolex.CONTROL_BOX  # the box, in the router's frame


def _build_controller() -> Assembly:
    return Substructure(
        name="controller",
        position=CONTROLLER_POSITION,
        footprint=BoundingBox3D(min_point=Vector3D(), max_point=CONTROLLER_SIZE),
        part_ref="anolex_grbl_esp32",
        comment="Controller (Grbl_ESP32) -- pin the router's port here",
    )


def _build_gantry() -> Assembly:
    """The gantry standing on the base over the table, with the axes where the part's defaults put
    them: a leg on each side beam, the cross beam between their tops, and on the
    beam's front the Z carriage holding the trim router in its 65 mm clamp. The
    same plates, beam and cylinder the router model draws, in the same places,
    so the site's own render and the viewer's picture of the machine agree.
    """
    # The Z carriage: the X carriage plate on the beam's front face, the Z plate
    # riding it, the clamp on the plate's front, and the spindle in the clamp's
    # bore, its tip at the tool. A Substructure nested inside a Substructure,
    # holding a Feature with its own child Feature, as printer_1's belt
    # tensioner is: the spindle is a Feature of the clamp that holds it.
    tool = anolex.TOOL
    carriage_y = anolex.GANTRY_Y - anolex.CROSS_BEAM.y / 2 - anolex.BLOCK_HEIGHT - anolex.CARRIAGE.y
    z_plate_y = carriage_y - anolex.Z_PLATE.y
    clamp_y = z_plate_y - anolex.CLAMP.y
    clamp = Feature(
        name="clamp",
        geometry=Translate(
            v=Vector3D(x=tool.x - anolex.CLAMP.x / 2, y=clamp_y, z=tool.z + anolex.COLLET),
            children=[Cube(size=anolex.CLAMP)],
        ),
    )
    clamp.children = [
        Feature(
            name="spindle",
            geometry=Translate(
                v=Vector3D(
                    x=tool.x,
                    y=z_plate_y - anolex.CLAMP.y / 2 - anolex.CLAMP_BORE,
                    z=tool.z + anolex.COLLET,
                ),
                children=[
                    Cylinder(
                        h=anolex.SPINDLE_LENGTH,
                        r=anolex.SPINDLE_DIAMETER / 2,
                        center=False,
                        comment="The 800 W trim router's body; its collet and tool are under it",
                    )
                ],
            ),
        )
    ]
    z_carriage_system = Substructure(
        name="z_carriage_system",
        footprint=BoundingBox3D(
            min_point=Vector3D(
                x=tool.x - anolex.CARRIAGE.x / 2, y=tool.y - anolex.SPINDLE_DIAMETER / 2, z=tool.z
            ),
            max_point=Vector3D(
                x=tool.x + anolex.CARRIAGE.x / 2,
                y=carriage_y + anolex.CARRIAGE.y,
                z=anolex.GANTRY_Z - anolex.CARRIAGE_DROP + anolex.CARRIAGE.z,
            ),
        ),
        additions=[
            Feature(
                name="x_carriage",
                geometry=Translate(
                    v=Vector3D(
                        x=tool.x - anolex.CARRIAGE.x / 2,
                        y=carriage_y,
                        z=anolex.GANTRY_Z - anolex.CARRIAGE_DROP,
                    ),
                    children=[Cube(size=anolex.CARRIAGE)],
                ),
            ),
            Feature(
                name="z_plate",
                geometry=Translate(
                    v=Vector3D(
                        x=tool.x - anolex.Z_PLATE.x / 2,
                        y=z_plate_y,
                        z=tool.z + anolex.COLLET + anolex.CLAMP.z + 10,
                    ),
                    children=[Cube(size=anolex.Z_PLATE)],
                ),
            ),
            clamp,
        ],
    )

    # The legs stand centred on the side beams, each on its Y block; the cross
    # beam spans the frame between their tops.
    leg_inset = (anolex.BEAM.x - anolex.LEG.x) / 2
    leg_y = anolex.GANTRY_Y - anolex.LEG.y / 2
    return Substructure(
        name="gantry_system",
        children=[z_carriage_system],
        additions=[
            Feature(
                name="left_leg",
                geometry=Translate(
                    v=Vector3D(x=leg_inset, y=leg_y, z=anolex.LEG_Z),
                    children=[Cube(size=anolex.LEG)],
                ),
            ),
            Feature(
                name="right_leg",
                geometry=Translate(
                    v=Vector3D(
                        x=anolex.FRAME.x - anolex.BEAM.x + leg_inset, y=leg_y, z=anolex.LEG_Z
                    ),
                    children=[Cube(size=anolex.LEG)],
                ),
            ),
            Feature(
                name="cross_beam",
                geometry=Translate(
                    v=Vector3D(x=0, y=anolex.GANTRY_Y - anolex.CROSS_BEAM.y / 2, z=anolex.GANTRY_Z),
                    children=[Cube(size=anolex.CROSS_BEAM)],
                ),
            ),
        ],
    )


def _build_cnc_router() -> Assembly:
    """The router: the AnoleX 4060-Evo Ultra 2 part, built as printer_1 is. The
    control box at the back of the base holds the controller, and the gantry
    carries the Z carriage and the spindle. Its working area is its build
    volume, starting where the part says the tool's (0, 0, 0) is: on the table,
    at the working area's front-left corner.
    """
    # The control box, holding the controller. The box's walls are the router
    # model's; this node is where the board lives.
    frame_system = Substructure(
        name="frame_system",
        position=CONTROL_BOX.min_point,
        footprint=BoundingBox3D(
            min_point=Vector3D(), max_point=CONTROL_BOX.max_point - CONTROL_BOX.min_point
        ),
        children=[_build_controller()],
    )
    return Structure(
        name="cnc_router",
        material="Aluminium beams and plates, steel rails and screws",
        position=CNC_ROUTER_POSITION,
        footprint=BoundingBox3D(min_point=Vector3D(), max_point=CNC_ROUTER_SIZE),
        build_volume=anolex.WORK,
        build_origin=anolex.WORK_ORIGIN,
        status="idle",
        category="machine",
        part_ref="anolex_4060_evo_ultra_2",
        substructures=[frame_system, _build_gantry()],
    )


def _build_esp32_blink() -> Assembly:
    """A devkit on the bench: the sketch it runs is ``sketch_ref`` (parts/esp32_blink/
    is a sketch, not a part), and the board it is comes from the boards library
    (parts/boards/esp32_devkitc), so the viewer draws the devkit and the site's
    render imports it.
    """
    return Assembly(
        name="esp32_blink",
        role="structure",
        position=ESP32_BLINK_POSITION,
        footprint=BoundingBox3D(min_point=Vector3D(), max_point=ESP32_BLINK_SIZE),
        part_ref="esp32_devkitc",
        sketch_ref="esp32_blink",
    )


def _build_bench_board(name: str, part: str, position: Vector3D, size: Vector3D) -> Assembly:
    """A board lying on the bench, drawn as the board it is."""
    return Assembly(
        name=name,
        role="structure",
        position=position,
        footprint=BoundingBox3D(min_point=Vector3D(), max_point=size),
        part_ref=part,
    )


# The router coupon (parts/router_coupon) on the router's table: its stock's
# front-left top corner at the router's work zero, the plate the toolpath leaves
# standing stock_margin in from it on each side (the part's own defaults).
_COUPON = router_coupon.Params()
ROUTER_COUPON_SIZE = Vector3D(x=_COUPON.plate_x, y=_COUPON.plate_y, z=_COUPON.thickness)
ROUTER_COUPON_MARGIN = _COUPON.stock_margin
# The sacrificial board a through cut goes into, which the garage does not draw: the
# router's Z travel ends at its table, so a cut through stock lying on the table would
# leave the travel.
ROUTER_SPOILBOARD = 5.0
ROUTER_COUPON_POSITION = Vector3D(
    x=CNC_ROUTER_POSITION.x + anolex.WORK_ORIGIN.x + ROUTER_COUPON_MARGIN,
    y=CNC_ROUTER_POSITION.y + anolex.WORK_ORIGIN.y + ROUTER_COUPON_MARGIN,
    z=CNC_ROUTER_POSITION.z + anolex.WORK_ORIGIN.z + ROUTER_SPOILBOARD,
)
# The toolpath's work zero, in the router's working area: the stock's front-left top corner.
ROUTER_COUPON_WORK_ZERO = Vector3D(x=0.0, y=0.0, z=ROUTER_SPOILBOARD + ROUTER_COUPON_SIZE.z)


def _build_router_coupon() -> Assembly:
    """The router coupon on the router's table, where its toolpath cuts it: the
    part walkthrough 20 takes through the subtractive loop. ``part_ref`` gives the
    viewer the real STL and the toolpath the part's declared cuts; the Cube is the
    envelope the site render and layout checks need."""
    return Assembly(
        name="router_coupon",
        role="structure",
        position=ROUTER_COUPON_POSITION,
        base=Cube(
            size=ROUTER_COUPON_SIZE, comment="router coupon envelope (real STL in the viewer)"
        ),
        footprint=BoundingBox3D(min_point=Vector3D(), max_point=ROUTER_COUPON_SIZE),
        part_ref="router_coupon",
    )


# printer_1's bed shims (parts/bed_shims) on its bed, where they are printed: stock in its
# working volume, as the router coupon is on the router's table, at the middle of the bed,
# which is where the slicer lays a part, so the piece and its slice's path are in one
# place. Their numbers are set here, in Parameters, as the Level a bed tour's Measure
# does: the bed screw and the ring a mount's outer diameter needs.


def _build_bed_shims() -> Assembly:
    """printer_1's bed shims on its bed, at the part's defaults. ``part_ref`` gives the
    viewer the real STL; the Cube is the envelope the layout checks need."""
    size = bed_shims.DEFAULT.get_bounds().max_point
    printer = Vector3D(x=PRINTER_X_POSITIONS[0], y=PRINTER_Y_POSITION, z=BENCH_TOP_Z)
    return Assembly(
        name="bed_shims",
        role="structure",
        position=printer
        + ender3.BUILD_ORIGIN
        + Vector3D(x=(ender3.BUILD.x - size.x) / 2, y=(ender3.BUILD.y - size.y) / 2, z=0.0),
        base=Cube(size=size, comment="bed shims envelope (real STL in the viewer)"),
        footprint=BoundingBox3D(min_point=Vector3D(), max_point=size),
        part_ref="bed_shims",
    )


def _build_footpedal() -> Assembly:
    """The footpedal part on the bench. ``part_ref`` gives the viewer the real
    STL and gives the firmware seam the sketch in the same folder; the Cube
    is only the envelope the site render and layout checks need.
    """
    return Assembly(
        name="footpedal",
        role="structure",
        position=FOOTPEDAL_POSITION,
        base=Cube(size=FOOTPEDAL_SIZE, comment="footpedal envelope (real STL in the viewer)"),
        footprint=BoundingBox3D(min_point=Vector3D(), max_point=FOOTPEDAL_SIZE),
        part_ref="footpedal",
    )


def _build_stream_deck() -> Assembly:
    """The Stream Deck + on the bench, drawn as the device is. It names no sketch and
    is pinned to no port: the deck is found on USB by its own seam
    (apothecary/firmware/deck.py), and its node leads to the Deck window."""
    return Assembly(
        name="stream_deck",
        role="structure",
        position=STREAM_DECK_POSITION,
        footprint=BoundingBox3D(min_point=Vector3D(), max_point=STREAM_DECK_SIZE),
        part_ref="stream_deck_plus",
    )


def _build_whiteboard() -> Assembly:
    """The whiteboard on the south wall, drawn as the part is."""
    return Assembly(
        name="whiteboard",
        role="structure",
        position=WHITEBOARD_POSITION,
        footprint=BoundingBox3D(min_point=Vector3D(), max_point=WHITEBOARD_SIZE),
        part_ref="whiteboard",
    )


def create_example_site() -> Assembly:
    """A garage: a workbench with a printer on top of it, inside its
    own building shell, alongside abstract utility fixtures, storage, the
    router on its stand, and the boards on the bench that the
    firmware seam binds devices to -- see this module's docstring.
    """

    workbench = _build_workbench()
    printers = [
        _build_printer(f"printer_{i + 1}", x=x, y=PRINTER_Y_POSITION)
        for i, x in enumerate(PRINTER_X_POSITIONS)
    ]

    return Site(
        name="Garage",
        structures=[
            workbench,
            *printers,
            _build_garage_building(),
            _build_lighting(),
            _build_hvac(),
            _build_electrical(),
            _build_fluids(),
            _build_storage(),
            _build_cnc_stand(),
            _build_cnc_router(),
            _build_router_coupon(),
            _build_bed_shims(),
            _build_esp32_blink(),
            _build_footpedal(),
            *(_build_bench_board(*board) for board in BENCH_BOARDS),
            _build_stream_deck(),
            _build_whiteboard(),
        ],
    )


def _stock_in_a_working_area(site: Assembly, violation: LayoutViolation) -> bool:
    """Whether an overlap is a piece standing in a machine's working area -- stock
    on the router's table, as the coupon is -- which is where a machine's work
    belongs rather than two things in one place."""
    if violation.kind != "overlap" or len(violation.paths) != 2:
        return False
    pieces = [next((c for c in site.children if c.name == path), None) for path in violation.paths]
    if any(piece is None for piece in pieces):
        return False
    for machine, piece in (pieces, pieces[::-1]):
        if machine.build_volume is None or machine.build_origin is None:
            continue
        bounds = piece.world_bounds()
        if bounds is None:
            continue
        low = machine.position + machine.build_origin
        high = low + machine.build_volume
        if (
            low.x <= bounds.min_point.x
            and low.y <= bounds.min_point.y
            and low.z <= bounds.min_point.z + 1e-6
            and bounds.max_point.x <= high.x
            and bounds.max_point.y <= high.y
            and bounds.max_point.z <= high.z + 1e-6
        ):
            return True
    return False


def validate_garage_layout(site: Assembly) -> LayoutReport:
    """Garage-specific layout rules, layered on top of ``Site.validate()``'s generic overlap check.

    Every structure in BENCH_MOUNTED_STRUCTURES must rest exactly on the
    workbench's top surface and stay within its footprint -- a scenario
    rule ("machines sit on the bench"), not a general hierarchy invariant,
    so it lives here rather than in ``hierarchy.py``. Everything else in the
    garage (the building shell, fixtures, storage, the router on its own
    stand) is still checked for generic overlap by ``site.validate()``
    above, just not against this bench-specific rule -- they were never
    meant to be bench-mounted in the first place.
    """
    violations: List[LayoutViolation] = [
        v for v in site.validate().violations if not _stock_in_a_working_area(site, v)
    ]

    bench = next((s for s in site.children if s.name == "workbench"), None)
    if bench is None:
        return LayoutReport(violations=violations)

    bench_bounds = bench.world_bounds()
    if bench_bounds is None:
        return LayoutReport(violations=violations)

    from .renames import written

    for structure in site.children:
        # By the name the program gives it, whatever a person renamed it (renames.py).
        if written("garage", structure.name) not in BENCH_MOUNTED_STRUCTURES:
            continue
        bounds = structure.world_bounds()
        if bounds is None:
            continue

        if bounds.min_point.z != bench_bounds.max_point.z:
            violations.append(
                LayoutViolation(
                    kind="not_on_bench",
                    message=(
                        f"{structure.name} is not resting on the bench surface "
                        f"(z={bounds.min_point.z}, bench top={bench_bounds.max_point.z})"
                    ),
                    structures=[structure.name],
                    paths=[structure.name],
                )
            )
            continue

        within_x = (
            bench_bounds.min_point.x <= bounds.min_point.x
            and bounds.max_point.x <= bench_bounds.max_point.x
        )
        within_y = (
            bench_bounds.min_point.y <= bounds.min_point.y
            and bounds.max_point.y <= bench_bounds.max_point.y
        )
        if not (within_x and within_y):
            violations.append(
                LayoutViolation(
                    kind="out_of_bounds",
                    message=f"{structure.name} overhangs the bench",
                    structures=[structure.name],
                    paths=[structure.name],
                )
            )

    return LayoutReport(violations=violations)
