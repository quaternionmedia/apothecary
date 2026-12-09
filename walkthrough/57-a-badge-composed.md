# 57 — A badge composed

**Hermetic.** Nothing here runs OpenSCAD or opens a port. `uv run pytest` (the quick
loop) and `apothecary test run` run this page as a doctest. Every value shown is the
value the run computed, and a run that computes another fails here.

A badge is a face or a word engraved in a plate (`parts/badge`). A face is drawn after
its emoji from circles and strokes, and a printer prints it or the router cuts it. A
word is in a font, and a printer prints it. In the page a badge is composed in the Badge
window and handed to a machine by ⚒ Print or ⚒ Cut, the tour's *Compose a badge*. This
page takes the same part at the command line.
[parts/badge/README.md](../parts/badge/README.md) is the part's reference, and
[docs/cam.md](../docs/cam.md) the router's.

## A face or the word: its presets

The Badge window's buttons choose one of six faces or the word. They are the part's
presets too, each its numbers over the part's defaults, and `apothecary parts info
badge` lists them.

    >>> from apothecary.projects.parts.badge import DEFAULT, FONTS, PRESETS
    >>> for name, preset in PRESETS.items():
    ...     print(name, "|", preset.label, "|", preset.params)
    open | 😮 Open | {'kind': 'face', 'face': 'open'}
    smile | 🙂 Smile | {'kind': 'face', 'face': 'smile'}
    neutral | 😐 Neutral | {'kind': 'face', 'face': 'neutral'}
    wink | 😉 Wink | {'kind': 'face', 'face': 'wink'}
    frown | 🙁 Frown | {'kind': 'face', 'face': 'frown'}
    grin | 😀 Grin | {'kind': 'face', 'face': 'grin'}
    word | ✎ Word | {'kind': 'word'}

## A face, cut on the router

A face says how it is cut. The 😉's open eye is bored. Its smile and its closed eye are
each a groove the tool's width, centred along the stroke. Then the face is cut around
from outside, through the stock. The stock is the face's square and its margin, with the
work zero at its front-left top corner.

    >>> from apothecary.cam import toolpath
    >>> cuts = DEFAULT.cuts(DEFAULT.preset("wink"))
    >>> (cuts.stock.x, cuts.stock.y, cuts.stock.thickness, cuts.tool.diameter)
    (100.0, 100.0, 6.0, 6.0)
    >>> written = toolpath.write(cuts, "badge")
    >>> for op in written.operations:
    ...     print(op.index, "|", op.words, "|", op.passes, "pass" if op.passes == 1 else "passes")
    1 | hole 12 mm at 36,62, 2 deep | 1 pass
    2 | groove of 12 strokes from 31.979,37.381, 2 deep | 1 pass
    3 | groove of 1 stroke from 58,62, 2 deep | 1 pass
    4 | disc 80 mm at 50,50, 6.5 deep | 4 passes
    >>> (written.messages, written.features)
    ([], [])

Nothing is named to measure. A badge is no calibration piece, and a groove is the tool's
width whatever the router's allowance. The face of [page
56](56-a-router-calibrated-by-a-face.md) is one. A stroke on the router is its tool's
width, so a face composed with thinner strokes for a printer is refused there:

    >>> DEFAULT.cuts({"face": "smile", "stroke": 3})
    Traceback (most recent call last):
    apothecary.projects.parts.badge.Refused: a face's strokes are 3 mm wide and the router cuts them its 6 mm tool's width: stroke 6 to cut it, or tool 3

## A small face

A badge is made from a charm to a sign. The badge names its own end mill (`tool`), so a
small face is cut with a small tool. `sized` gives the numbers that go with a face's
diameter, and the Badge window offers four of them by name:

    >>> from apothecary.projects.parts.badge import SIZES, sized
    >>> for name, across in SIZES.items():
    ...     n = sized(across)
    ...     print(name, "|", f"{across:g} mm | tool {n['tool']:g} | plate {n['thickness']:g} | hole {n['hang_hole']:g} | skin {n['skin']:g}")
    tiny | 12 mm | tool 1 | plate 2 | hole 1.5 | skin 0.3
    small | 20 mm | tool 2 | plate 2 | hole 2 | skin 0.3
    medium | 40 mm | tool 3 | plate 3 | hole 3 | skin 0.3
    large | 80 mm | tool 6 | plate 6 | hole 0 | skin 0

The tool is the widest that is no wider than an eye, which it bores, or a tenth of the
face. A face under 50 mm gets a hole to hang it by, bored through at its top. It is cut
around down to a skin, so the router does not throw a piece that small when it comes
free. The skin is cut with a knife. A small tool takes less at a pass and is fed slower:

    >>> small = DEFAULT.cuts({**sized(20.0), "face": "wink"})
    >>> (small.stock.x, small.tool.label, small.step_down, small.feeds.cut)
    (30.0, '2 mm two-flute end mill', 1.0, 267.0)
    >>> for op in toolpath.write(small, "badge").operations:
    ...     print(op.index, "|", op.words, "|", op.passes, "pass" if op.passes == 1 else "passes")
    1 | hole 3 mm at 11.5,18, 0.6 deep | 1 pass
    2 | groove of 12 strokes from 10.495,11.845, 0.6 deep | 1 pass
    3 | groove of 1 stroke from 17,18, 0.6 deep | 1 pass
    4 | hole 2 mm at 15,23, 2.5 deep | 3 passes
    5 | disc 20 mm at 15,15, 1.7 deep | 2 passes

A face too small for the tool it names is refused, saying what would cut it:

    >>> DEFAULT.cuts({"diameter": 20})
    Traceback (most recent call last):
    apothecary.projects.parts.badge.Refused: the eyes of a 20 mm face are 3 mm across, narrower than the 6 mm tool: a tool of 3 mm or less, or a face 40 mm or more across

## A word, printed

A word is drawn in one of the fonts OpenSCAD's manual says it includes, so it draws the
same wherever the part renders:

    >>> FONTS
    ('Liberation Sans:style=Bold', 'Liberation Sans', 'Liberation Serif:style=Bold', 'Liberation Serif:style=Italic', 'Liberation Mono:style=Bold')
    >>> word = DEFAULT.validate_overrides({**DEFAULT.preset("word"), "text": "HI MOM"})
    >>> word
    {'kind': 'word', 'text': 'HI MOM'}
    >>> DEFAULT.get_bounds(word).max_point
    Vector3D(x=120.0, y=40.0, z=6.0)

Its letters are a font's outlines, which the router's one end mill cannot follow. So the
router refuses it, and ⚒ Cut in the Badge window is greyed with the same words:

    >>> DEFAULT.cuts(word)
    Traceback (most recent call last):
    apothecary.projects.parts.badge.Refused: a word is printed, not cut: its letters are a font's outlines, which the router's one end mill cannot follow -- choose a face to cut, or make the word on a printer

## Who makes it

A printer makes either, and a router makes a face. ⚒ Print and ⚒ Cut take it to the
first machine of each kind that makes it, in whichever site it stands, as ⚒ Make does.
From there *Print a part* and *Cut a part* go on:

    >>> from apothecary.machine_plans import kinds_that_make
    >>> kinds_that_make("badge")
    ('printer', 'router')

This page does not show the badge drawn. OpenSCAD draws it, and the Badge window's
browser test (`tests/e2e/test_badge.py`) watches the page draw it.
