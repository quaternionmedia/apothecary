"""An emoji as its outline, read from the Noto Emoji font copied in
(``apothecary/emoji_outline.py``, ``apothecary/fonts/noto-emoji``)."""

from __future__ import annotations

import hashlib

import pytest
from PIL import Image, ImageChops, ImageDraw, ImageFont

from apothecary import emoji_outline
from apothecary.emoji_outline import FONT, Filled, NoSuchEmoji, contours, one, winds

SEEN = "🤖😀🚀❤⭐🐙🎸🦊"


def test_the_font_is_the_one_published_and_its_licence_is_beside_it():
    """The file is unmodified, as its README says by its SHA-256, and the licence that
    lets it be bundled is beside it and named in REUSE.toml."""
    readme = (FONT.parent / "README.md").read_text(encoding="utf-8")
    assert hashlib.sha256(FONT.read_bytes()).hexdigest() in readme
    licence = (FONT.parent / "OFL.txt").read_text(encoding="utf-8")
    assert licence.startswith("Copyright 2013 Google LLC")
    assert "SIL Open Font License, Version 1.1" in licence
    assert "may be bundled," in licence and "redistributed and/or sold with any software" in licence
    root = FONT.parents[3]
    reuse = (root / "REUSE.toml").read_text(encoding="utf-8")
    assert 'SPDX-License-Identifier = "OFL-1.1"' in reuse
    assert (root / "LICENSES" / "OFL-1.1.txt").read_text(encoding="utf-8") == licence


@pytest.mark.parametrize("emoji", list(SEEN))
def test_an_emoji_is_closed_lines_as_wide_as_asked_about_its_middle(emoji):
    lines = contours(emoji, 40)
    assert lines and all(line[0] == line[-1] and len(line) > 3 for line in lines)
    xs = [x for line in lines for x, _ in line]
    ys = [y for line in lines for _, y in line]
    assert max(max(xs) - min(xs), max(ys) - min(ys)) == pytest.approx(40, abs=0.01)
    assert max(xs) + min(xs) == pytest.approx(0, abs=0.01)
    assert max(ys) + min(ys) == pytest.approx(0, abs=0.01)
    # Half the size is the same lines at half the scale.
    half = contours(emoji, 20)
    assert len(half) == len(lines)
    assert half[0][0] == pytest.approx((lines[0][0][0] / 2, lines[0][0][1] / 2), abs=0.002)


# Emoji whose lines overlap, or lie three and four deep: a moon's dark side over its
# disc, a chart's grid over its frame, a target's rings.
DEEP = "🌒📈🔟🎯⏰🍱"


def _points(emoji: str, across: float):
    """Points a hair to each side of the emoji's edges, where what is ink changes."""
    for line in contours(emoji, across):
        beside = emoji_outline._beside(line)
        yield from beside[:: max(1, len(beside) // 24)]


@pytest.mark.parametrize("emoji", list(SEEN + DEEP))
def test_what_is_filled_is_what_the_font_s_lines_wind_round(emoji):
    """The layers a drawing program joins and cuts say ink exactly where the font's own
    count does: wherever its lines wind round a point a number of times not nought."""
    filled = Filled(emoji, 60)
    points = list(_points(emoji, 60))
    assert len(points) > 20
    wrong = [p for p in points if filled.ink(p) != (winds(emoji, 60, p) != 0)]
    assert not wrong, f"{emoji}: {len(wrong)} of {len(points)} points"


@pytest.mark.parametrize("emoji", list(SEEN))
def test_the_filled_emoji_is_the_picture_the_font_draws(emoji):
    """Filled a pixel at a time from the layers, against the font drawn by FreeType at
    the same size: the same picture but for the edges' pixels."""
    size, across, step = 80, 60, 1
    filled = Filled(emoji, across)
    ours = [
        filled.ink((x - size / 2 + 0.5, size / 2 - y - 0.5))
        for y in range(0, size, step)
        for x in range(0, size, step)
    ]
    font = ImageFont.truetype(str(FONT), 400)
    big = Image.new("L", (800, 800), 255)
    ImageDraw.Draw(big).text((400, 400), emoji, font=font, fill=0, anchor="mm")
    glyph = big.crop(ImageChops.invert(big).getbbox())
    scale = across / max(glyph.size)
    glyph = glyph.resize((round(glyph.width * scale), round(glyph.height * scale)))
    theirs = Image.new("L", (size, size), 255)
    theirs.paste(glyph, ((size - glyph.width) // 2, (size - glyph.height) // 2))
    font_s = [p < 128 for p in theirs.getdata()]
    both = sum(a and b for a, b in zip(ours, font_s, strict=True))
    either = sum(a or b for a, b in zip(ours, font_s, strict=True))
    # Thin lines a pixel apart agree less than broad shapes: the heart's stripes least.
    assert both / either > 0.7, f"{emoji}: {both} of {either} pixels of ink agree"


def test_what_is_no_one_emoji_is_refused_in_words():
    assert one("🤖") == 0x1F916 and one("❤️") == 0x2764
    for text, says in (
        ("", "no emoji is given"),
        ("ab", "is 2 characters"),
        ("🇸🇪", "not a flag, a family"),
        ("A", "is no emoji Noto Emoji draws"),
    ):
        with pytest.raises(NoSuchEmoji, match=says):
            one(text)
    assert issubclass(NoSuchEmoji, ValueError)


def test_a_joiner_alone_or_a_tag_is_no_emoji_and_the_largest_fits_one_argument():
    """A character the font names and draws nothing for is refused where the emoji is
    given, not later. The most detailed emoji, at the largest badge, is still within
    what one argument to OpenSCAD may hold."""
    from apothecary.projects.parts.badge import DEFAULT, Params
    from apothecary.projects.parts.stl_renderer import scad_literal

    for text in ("\u200d", "\U000e0030"):
        with pytest.raises(NoSuchEmoji, match="is no emoji Noto Emoji draws"):
            one(text)
        with pytest.raises(ValueError):
            Params(kind="emoji", emoji=text)
    said = DEFAULT.scad_overrides({"kind": "emoji", "emoji": "📓", "diameter": 200})
    for name in ("emoji_one_way", "emoji_other_way", "emoji_layers"):
        assert len(scad_literal(said[name]).encode()) < 120_000, name
