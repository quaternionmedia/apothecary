"""What a badge is made of, apart from any one part.

**Ink** is closed lines in millimetres, with what is inside them said by a fill rule
(``ink.py``): what a face, a word or an emoji puts on a plate.
"""

from .ink import Ink, Shape

__all__ = ["Ink", "Shape"]
