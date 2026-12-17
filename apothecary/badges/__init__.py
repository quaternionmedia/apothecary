"""What a badge is made of, apart from any one part.

A **mark** is a face, a word or an emoji, with a size, a place and a turn
(``marks.py``). Its **ink** is closed lines in millimetres about the mark's own centre,
with what is inside said by its font's rule (``ink.py``). A **plate** is round or a
rounded rectangle, with a thickness and a hanging hole (``plates.py``). A **badge** is a
plate, its marks and how deep they are engraved (``badge.py``); its geometry
(``scad.py``) is read from the same ink.

A part says a badge in fields of its own.
"""

from .badge import Badge
from .ink import Ink, Shape
from .marks import Emoji, Face, Mark, Word
from .plates import Plate

__all__ = [
    "Badge",
    "Emoji",
    "Face",
    "Ink",
    "Mark",
    "Plate",
    "Shape",
    "Word",
]
