"""A grid of badges as a site: ``badges``.

The site holds one piece, ``set``: the ``badge_set`` part (parts/badge_set), drawn as
one piece at the numbers kept for it here. Its grid is its numbers, so Selected's
⇩ Keep here keeps the grid as it keeps any piece's (``apothecary/as_built.py``). The
set's cells are its badges. They are chosen in the Site window's pages, in the Set
window and by a click on the piece, and none is a piece of its own: no badge is drawn
twice, and no list holds one row for each.

Frame: millimetres, as every site is. The set's front-left corner stands at the
origin, on the floor.
"""

from __future__ import annotations

from .hierarchy import Assembly, LayoutReport, LayoutViolation, Site, Structure
from .models.vectors import Vector3D
from .projects.parts import badge_set

# What the page calls the site, and the set's piece in it.
SITE = "Badges"
SET = "set"


def create_badges_site() -> Assembly:
    """The set at the part's own numbers; what is kept for it is stood over them as the
    site is built."""
    return Site(
        SITE,
        structures=[
            Structure(
                SET,
                position=Vector3D(),
                footprint=badge_set.DEFAULT.get_bounds(),
                category="misc",
                part_ref="badge_set",
            )
        ],
    )


def validate_badges(site: Assembly) -> LayoutReport:
    """A site that has lost its set says so: the site is the set."""
    if any(child.part_ref == "badge_set" for child in site.children):
        return LayoutReport()
    return LayoutReport(
        violations=[
            LayoutViolation(
                kind="no_set",
                message="badges holds no badge_set: the site is made from one",
                structures=[],
            )
        ]
    )
