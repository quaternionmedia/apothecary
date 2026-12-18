"""An emoji as its outline, read from the Noto Emoji font copied in
(``apothecary/emoji_outline.py``, ``apothecary/fonts/noto-emoji``)."""

from __future__ import annotations

import hashlib

import pytest
from PIL import Image, ImageChops, ImageDraw, ImageFont

from apothecary.badges.ink import Ink
from apothecary.emoji_outline import FONT, NoSuchEmoji, contours, one, winds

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


def _beside(line):
    """Points a hair to each side of the closed ``line``, off the middle of each edge."""
    out = []
    for (x0, y0), (x1, y1) in zip(line, line[1:], strict=False):
        length = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        if length < 0.01:
            continue
        hair = min(0.02, length / 4)
        nx, ny = -(y1 - y0) / length * hair, (x1 - x0) / length * hair
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        out += [(mx + nx, my + ny), (mx - nx, my - ny)]
    return out


def _points(emoji: str, across: float):
    """Points a hair to each side of the emoji's edges, where what is ink changes."""
    for line in contours(emoji, across):
        beside = _beside(line)
        yield from beside[:: max(1, len(beside) // 24)]


@pytest.mark.parametrize("emoji", list(SEEN + DEEP))
def test_what_is_ink_is_what_the_font_s_lines_wind_round(emoji):
    """The emoji's lines joined into shapes (``Ink``) say ink exactly where the font's own
    count does: wherever its lines wind round a point a number of times not nought. That
    holds however deep the lines lie over one another."""
    ink = Ink(contours(emoji, 60))
    points = list(_points(emoji, 60))
    assert len(points) > 20
    wrong = [p for p in points if ink.holds(p) != (winds(emoji, 60, p) != 0)]
    assert not wrong, f"{emoji}: {len(wrong)} of {len(points)} points"


@pytest.mark.parametrize("emoji", list(SEEN))
def test_the_emoji_s_ink_is_the_picture_the_font_draws(emoji):
    """The ink read a pixel at a time, against the font drawn by FreeType at the same
    size: the same picture but for the edges' pixels."""
    size, across, step = 80, 60, 1
    ink = Ink(contours(emoji, across))
    ours = [
        ink.holds((x - size / 2 + 0.5, size / 2 - y - 0.5))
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


def test_a_joiner_alone_or_a_tag_is_no_emoji():
    """A character the font names and draws nothing for is refused where the emoji is
    given, not later."""
    from apothecary.projects.parts.badge import Params

    for text in ("\u200d", "\U000e0030"):
        with pytest.raises(NoSuchEmoji, match="is no emoji Noto Emoji draws"):
            one(text)
        with pytest.raises(ValueError):
            Params(kind="emoji", emoji=text)


def test_an_emoji_drawn_many_lines_deep_is_ink_all_the_same():
    """How deep an emoji's lines lie over one another sets no limit: the most detailed
    emoji is joined into shapes, at the largest badge, in a moment."""
    ink = Ink(contours("📓", 0.62 * 200))
    assert ink.area() > 100 and len(ink.shapes()) >= 1
