"""The worked example: a job of emoji ornaments.

Each ornament is the part ``badge`` with an emoji and a hole to hang it by, in three of
the badge's sizes. Half are cut from sheet and half are printed. ``sized`` gives each
size its own end mill and its own thickness, so the job needs several of both.
"""

from __future__ import annotations

from typing import Any, Dict

from ..projects.parts import anolex_4060_evo_ultra_2 as router
from ..projects.parts import ender3 as printer
from ..projects.parts.badge import SIZES, sized
from .models import Filament, Machine, Piece, Plan, Sheet, Stock

# Each ornament: its emoji, its size by the badge's own name for it, and how it is made.
ORNAMENTS = (
    ("🎄", "small", "cut"),
    ("⭐", "medium", "cut"),
    ("🔔", "large", "cut"),
    ("🎁", "small", "printed"),
    ("⛄", "medium", "printed"),
    ("🎅", "large", "printed"),
)
OF_EACH = 2


def ornament(emoji: str, size: str) -> Dict[str, Any]:
    """The badge's numbers for one ornament: an emoji at one of the badge's sizes, with
    a hole to hang it by. A size the badge gives no hole gets one its end mill bores."""
    numbers = sized(SIZES[size])
    if not numbers["hang_hole"]:
        numbers["hang_hole"] = numbers["tool"]
    return {"kind": "emoji", "emoji": emoji, **numbers}


def ornaments() -> Plan:
    """A dozen ornaments, two of each of six, with the sheets and filament to make them
    and the garage's two machines by their makers' sizes."""
    thicknesses = sorted({sized(SIZES[size])["thickness"] for _, size, _ in ORNAMENTS})
    return Plan(
        name="ornaments",
        pieces=[
            Piece(
                part="badge",
                name=f"{emoji} {size}",
                params=ornament(emoji, size),
                count=OF_EACH,
                made=made,
            )
            for emoji, size, made in ORNAMENTS
        ],
        stock=Stock(
            sheets=[
                Sheet(x=300, y=200, thickness=thickness, material="birch plywood", grain="x")
                for thickness in thicknesses
            ],
            filament=[Filament(profile="PLA", grams=250)],
        ),
        machines=[
            Machine(name="cnc_router", kind="router", x=router.WORK.x, y=router.WORK.y),
            Machine(name="printer_1", kind="printer", x=printer.BUILD.x, y=printer.BUILD.y),
        ],
    )
