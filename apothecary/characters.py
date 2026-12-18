"""The characters a font draws, each with its name, and those a query finds.

The fonts are the ones copied in under ``apothecary/fonts``: Noto Emoji, which an emoji
is drawn from (``emoji_outline.py``), and the Liberation fonts a word is drawn in
(``badges/words.py``). A character is one the font has a shape for: an emoji font's are
its emoji, a word font's its letters, figures and signs that print.

A character's name is Unicode's own, in small letters: 🚀 is ``rocket``. The few the
standard gives no name are listed and are found by pasting them.

``matches`` is the one place a query is read against a name. It finds every word of the
query somewhere in the name, whole names that begin with the query first. Fuzzy search
replaces this function and nothing else: ``found`` hands it each name and orders what it
scores.
"""

from __future__ import annotations

import unicodedata
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

from .emoji_outline import NAME as EMOJI


def fonts() -> List[Dict[str, Any]]:
    """Each font, as its characters are asked for, with what it draws and how many."""
    from .badges.words import FONTS

    return [
        {"name": EMOJI, "draws": "emoji", "count": len(characters(EMOJI))},
        *({"name": name, "draws": "letters", "count": len(characters(name))} for name in FONTS),
    ]


@lru_cache(maxsize=None)
def characters(font: str) -> Tuple[str, ...]:
    """Every character ``font`` draws, in the order of their code points. ValueError,
    in words, for a font that is none of them."""
    from . import emoji_outline
    from .badges import words

    if font == EMOJI:
        return tuple(emoji_outline.every())
    if font not in words.FONTS:
        raise ValueError(
            f"{font!r} is no font here: {EMOJI}, or one a word is drawn in "
            f"({', '.join(words.FONTS)})"
        )
    return tuple(c for c in words.drawn(font) if c.isprintable() and not c.isspace())


def name_of(character: str) -> str:
    """Unicode's name for the character, in small letters; empty where it has none."""
    return unicodedata.name(character, "").lower()


def matches(query: str, name: str) -> Optional[float]:
    """How well ``name`` answers ``query``, less being better, or None where it does not:
    every word of the query is somewhere in the name. A name that begins with the query
    comes first, then one with a word that does, then the rest; a shorter name before a
    longer. The seam for fuzzy search: replace this, and ``found`` orders by it."""
    words = query.lower().split()
    if not words:
        return 0.0
    if not all(word in name for word in words):
        return None
    whole = " ".join(words)
    if name.startswith(whole):
        rank = 0
    elif any(part.startswith(words[0]) for part in name.split()):
        rank = 1
    else:
        rank = 2
    return rank + min(len(name), 999) / 1000


def found(font: str, query: str = "", limit: int = 0, start: int = 0) -> Dict[str, Any]:
    """The characters of ``font`` a query finds, best first, from ``start`` and no more
    than ``limit`` (all of them at 0), with how many there are in all. No query finds
    every character, in the font's order. A query that is one of the font's characters,
    pasted, finds that character."""
    every = characters(font)
    asked = query.strip()
    if asked and asked in every:
        hits = [asked]
    elif asked:
        scored = []
        for place, character in enumerate(every):
            score = matches(asked, name_of(character))
            if score is not None:
                scored.append((score, place, character))
        hits = [character for _, _, character in sorted(scored)]
    else:
        hits = list(every)
    shown = hits[start : start + limit] if limit else hits[start:]
    return {
        "font": font,
        "query": asked,
        "count": len(hits),
        "start": start,
        "characters": [{"character": c, "name": name_of(c)} for c in shown],
    }
