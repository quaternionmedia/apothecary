"""The characters a font draws, each with its name, and those a query finds.

The fonts are the ones copied in under ``apothecary/fonts``: Noto Emoji, which an emoji
is drawn from (``emoji_outline.py``), and the Liberation fonts a word is drawn in
(``badges/words.py``). A character is one the font has a shape for: an emoji font's are
its emoji, a word font's its letters, figures and signs that print.

A character's name is Unicode's own, in small letters: 🚀 is ``rocket``. The few the
standard gives no name are listed and are found by pasting them.

An emoji's **category** is read from its name and where it stands in Unicode
(``category_of``): faces, people, animals and plants, food, travel and places,
activities, objects, and symbols. The emoji font is listed a category at a time. A
letter of a word's font has none.

The emoji taken last and those marked as favourites are kept in the state folder,
``characters.json`` (``kept``, ``took``, ``favour``), so a reload and another browser
see them.

``matches`` is the one place a query is read against a name. It finds every word of the
query somewhere in the name, whole names that begin with the query first. Fuzzy search
replaces this function and nothing else: ``found`` hands it each name and orders what it
scores.
"""

from __future__ import annotations

import json
import re
import threading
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


# The emoji's categories, in the order they are listed, each with the words of a name
# that put an emoji in it, whole words. An emoji whose name has none of them goes by
# where it stands (``_BY_PLACE``), and else is a symbol.
CATEGORIES: Tuple[Tuple[str, str, Tuple[str, ...]], ...] = (
    ("faces", "Faces", ("face", "smiling", "grinning", "kiss", "kissing", "skull", "ghost",
                        "alien", "robot", "ogre", "goblin", "clown", "pile of poo")),
    ("people", "People", ("hand", "hands", "finger", "fingers", "thumbs", "person", "man",
                          "woman", "men", "women", "boy", "girl", "baby", "child", "adult",
                          "people", "ear", "eye", "eyes", "nose", "mouth", "tongue", "leg",
                          "foot", "muscle", "brain", "princess", "prince", "santa", "angel")),
    ("nature", "Animals and plants", ("cat", "dog", "tree", "flower", "leaf", "leaves",
                                      "blossom", "rose", "tulip", "cactus", "herb", "mushroom",
                                      "seedling", "bird", "fish", "bug", "paw", "dragon")),
    ("food", "Food", ("food", "drink", "cup", "bottle", "glass", "fork", "knife", "bowl",
                      "bread", "cake", "candy", "pizza", "rice", "noodles", "fruit", "pear",
                      "apple", "grapes", "melon", "banana", "cherries", "lemon", "peach",
                      "tomato", "egg", "cheese", "meat", "beer", "wine", "coffee", "tea",
                      "cookie", "doughnut", "popcorn", "honey", "milk", "beverage")),
    ("travel", "Travel and places", ("car", "train", "bus", "ship", "boat", "airplane",
                                     "rocket", "bicycle", "house", "building", "station",
                                     "bridge", "mountain", "volcano", "map", "globe",
                                     "earth", "moon", "sun", "star", "cloud", "rain",
                                     "snowflake", "fire", "water", "wave", "tent", "castle")),
    ("activities", "Activities", ("ball", "sport", "game", "trophy", "medal", "party",
                                  "balloon", "gift", "ribbon", "ticket", "fireworks",
                                  "sparkler", "dice", "chess", "guitar", "musical", "art",
                                  "performing", "dart", "bowling", "skis", "ski")),
    ("objects", "Objects", ("phone", "computer", "keyboard", "book", "books", "pen", "pencil",
                            "lock", "key", "bell", "clock", "watch", "lamp", "light",
                            "tool", "hammer", "wrench", "gear", "scissors", "envelope",
                            "package", "money", "bag", "hat", "shoe", "shirt", "camera",
                            "television", "battery", "magnet", "bomb", "pill", "door",
                            "candle", "box", "file", "folder", "calendar", "bookmark")),
)
# Where Unicode stands an emoji that its name does not place: (first, last, category).
_BY_PLACE: Tuple[Tuple[int, int, str], ...] = (
    (0x1F600, 0x1F64F, "faces"),
    (0x1F680, 0x1F6FF, "travel"),
    (0x1F400, 0x1F43F, "nature"),
    (0x1F330, 0x1F37F, "food"),
    (0x1F380, 0x1F3FF, "activities"),
    (0x1F980, 0x1F9AE, "nature"),
    (0x1F950, 0x1F96F, "food"),
    (0x1F9C0, 0x1F9CB, "food"),
)
LAST = ("symbols", "Symbols")
# How many emoji taken are kept as the recent ones.
RECENT = 24
_KEEPING = threading.Lock()


def category_of(character: str) -> str:
    """The category an emoji is listed under: by the words of its name first, then by
    where it stands, and else a symbol."""
    words = set(re.findall(r"[a-z]+", name_of(character)))
    name = name_of(character)
    for key, _shown, by in CATEGORIES:
        if any((" " in word and word in name) or word in words for word in by):
            return key
    point = ord(character[0]) if character else 0
    for first, last, key in _BY_PLACE:
        if first <= point <= last:
            return key
    return LAST[0]


def categories(font: str) -> List[Dict[str, Any]]:
    """The emoji font's categories, each with how many emoji it holds; none for a word's
    font."""
    if font != EMOJI:
        return []
    counts: Dict[str, int] = {}
    for character in characters(font):
        key = category_of(character)
        counts[key] = counts.get(key, 0) + 1
    shown = [(key, words) for key, words, _by in CATEGORIES] + [LAST]
    return [{"name": key, "shown": words, "count": counts.get(key, 0)} for key, words in shown]


def _kept_file():
    from .state_folder import state_dir

    return state_dir() / "characters.json"


def kept() -> Dict[str, List[str]]:
    """The emoji taken last, the latest first, and those marked as favourites, as kept."""
    try:
        held = json.loads(_kept_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        held = {}
    return {
        "recent": [c for c in held.get("recent", []) if isinstance(c, str)][:RECENT],
        "favourites": [c for c in held.get("favourites", []) if isinstance(c, str)],
    }


def _keep(held: Dict[str, List[str]]) -> Dict[str, List[str]]:
    from .state_folder import write_whole

    write_whole(_kept_file(), json.dumps(held, ensure_ascii=False, indent=1))
    return held


def _one(character: str) -> str:
    if not character or len(character) > 8 or any(c.isspace() for c in character):
        raise ValueError(f"{character!r} is no one character")
    return character


def took(character: str) -> Dict[str, List[str]]:
    """``character`` taken: first among the recent ones, which keep ``RECENT``."""
    character = _one(character)
    with _KEEPING:
        held = kept()
        held["recent"] = [character, *(c for c in held["recent"] if c != character)][:RECENT]
        return _keep(held)


def favour(character: str, on: bool) -> Dict[str, List[str]]:
    """``character`` marked as a favourite, at the end of them, or the mark taken off."""
    character = _one(character)
    with _KEEPING:
        held = kept()
        rest = [c for c in held["favourites"] if c != character]
        held["favourites"] = [*rest, character] if on else rest
        return _keep(held)


def found(
    font: str, query: str = "", limit: int = 0, start: int = 0, category: str = ""
) -> Dict[str, Any]:
    """The characters of ``font`` a query finds, best first, from ``start`` and no more
    than ``limit`` (all of them at 0), with how many there are in all. No query finds
    every character, in the font's order. A query that is one of the font's characters,
    pasted, finds that character. A ``category`` of the emoji font keeps those of it;
    ``recent`` and ``favourites`` are the emoji kept as such, in their own order."""
    if category in ("recent", "favourites"):
        every = tuple(c for c in kept()[category] if c in set(characters(font)))
    else:
        every = characters(font)
        if category:
            known = [c["name"] for c in categories(font)]
            if category not in known:
                raise ValueError(f"{category!r} is no category of {font}: {', '.join(known) or 'it has none'}")
            every = tuple(c for c in every if category_of(c) == category)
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
        "category": category,
        "count": len(hits),
        "start": start,
        "characters": [
            {"character": c, "name": name_of(c), **({"category": category_of(c)} if font == EMOJI else {})}
            for c in shown
        ],
    }
