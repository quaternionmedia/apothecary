"""What a badge is made of, apart from any one part.

A **mark** is a face, a word or an emoji, with a size, a place and a turn
(``marks.py``). Its **ink** is closed lines in millimetres about the mark's own centre,
with what is inside said by its font's rule (``ink.py``). A **plate** is round or a
rounded rectangle, with a thickness and a hanging hole (``plates.py``). A **badge** is a
plate, its marks and how deep they are engraved (``badge.py``); its geometry
(``scad.py``) and what is wrong with it as drawn (``problems.py``) are read from the
same ink.

Several badges for one job are a **set** (``sets.py``): a batch laid out a gap apart, or
badges joined by tabs, each moved and turned by hand as well as laid in a row or a grid.

A part says a badge in fields of its own: ``apothecary/projects/parts/badge.py`` is one
mark on one plate.
"""

from .badge import Badge
from .ink import Ink, Shape
from .marks import Emoji, Face, Mark, Path, Word
from .plates import Plate
from .problems import Problem, Where, mesh_problems, problems, set_problems, unshared_edges
from .sets import BadgeSet, Stood, laid, neighbours

__all__ = [
    "Badge",
    "BadgeSet",
    "Emoji",
    "Face",
    "Ink",
    "Mark",
    "Path",
    "Plate",
    "Problem",
    "Shape",
    "Stood",
    "Where",
    "Word",
    "laid",
    "mesh_problems",
    "neighbours",
    "problems",
    "set_problems",
    "unshared_edges",
]
