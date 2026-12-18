# 57 — A badge composed

**Hermetic.** Nothing here runs OpenSCAD or opens a port. `uv run pytest` (the quick
loop) and `apothecary test run` run this page as a doctest. Every value shown is the
value the run computed, and a run that computes another fails here.

A badge is a face, a word or an emoji engraved in a plate (`parts/badge`). A face is
drawn after its emoji from circles and strokes, and a printer prints it or the router
cuts it. A word is in a font, and a printer prints it. An emoji is the font's own
outline, printed or cut along its edges. In the page a badge is composed in the Badge
window and handed to a machine by ⚒ Print or ⚒ Cut, the tour's *Compose a badge*. This
page takes the same part at the command line.
[parts/badge/README.md](../parts/badge/README.md) is the part's reference, and
[docs/cam.md](../docs/cam.md) the router's.

## What the Badge window reads

The Badge window holds no table of the badge. It asks the part what a badge can be, and
draws its buttons and its fields from the answer, which `GET /parts/badge/composing`
serves. Each kind names the fields the window leads with, and whether the router cuts
it:

    >>> from apothecary.projects.parts.badge import DEFAULT
    >>> said = DEFAULT.composing()
    >>> for kind in said["kinds"]:
    ...     how = "cut" if kind["cut"] else "printed alone"
    ...     print(kind["name"], "|", kind["label"], "|", ", ".join(kind["shown"]), "|", how)
    face | 🙂 Face | diameter, tool, hang_hole | cut
    emoji | 🤖 Emoji | emoji, diameter, hang_hole | cut
    word | ✎ Word | text, font, text_size, width, height, hang_hole | printed alone
    >>> [face["emoji"] for face in said["faces"]], [size["name"] for size in said["sizes"]]
    (['😮', '🙂', '😐', '😉', '🙁', '😀'], ['tiny', 'small', 'medium', 'large'])

An emoji is chosen in the Characters window, which lists the font's characters and finds
one by the words of its Unicode name. ☺ beside the badge's emoji opens it:

    >>> from apothecary import characters
    >>> [(c["character"], c["name"]) for c in characters.found("Noto Emoji", "rocket")["characters"]]
    [('🚀', 'rocket')]

## A face or the word: its presets

Six faces and the word are the part's
presets too, each its numbers over the part's defaults, and `apothecary parts info
badge` lists them.

    >>> from apothecary.projects.parts.badge import FONTS, PRESETS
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

A word is drawn in one of the Liberation fonts, read from the copies in
`apothecary/fonts/liberation`, so it draws the same wherever the part renders:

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

## What is wrong with it as drawn

A badge is drawn as asked, and nothing is refused for how it would look. What is wrong
with it is said, with the fields that would change it. Here the 80 mm face is made 12 mm
by its diameter alone, so its strokes stay 6 mm wide:

    >>> small = DEFAULT.problems({"diameter": 12})
    >>> for problem in small:
    ...     print(problem.kind, "|", problem.says, "|", ", ".join(problem.fields))
    merged | the left eye and the mouth of the face run into one another | stroke, diameter
    merged | the right eye and the mouth of the face run into one another | stroke, diameter
    heavy | the strokes of the face are 6 mm wide, heavy for a face 12 mm across: over 1.8 mm they are wider than an eye | stroke, diameter
    off_plate | the face leaves the plate | diameter, stroke

Each has its place on the plate, a box in the part's frame, for a page to mark:

    >>> (small[0].where.min, small[0].where.max)
    ((3.326, 6.899), (4.223, 7.106))

With the numbers that go with that size, nothing is said:

    >>> DEFAULT.problems(sized(12.0))
    []

At 20 mm with the same strokes nothing runs together and nothing leaves the plate, and
the face reads as a blob. Its strokes are heavy for it, which two rules say: the stroke
is wider than an eye, and the mouth stands closer to each eye than a stroke is wide.

    >>> for problem in DEFAULT.problems({"diameter": 20}):
    ...     if problem.kind == "heavy":
    ...         print(problem.says)
    the strokes of the face are 6 mm wide, heavy for a face 20 mm across: over 3 mm they are wider than an eye
    the left eye and the mouth of the face stand closer than a stroke is wide, 6 mm: they read as one
    the right eye and the mouth of the face stand closer than a stroke is wide, 6 mm: they read as one

Where each rule starts is a field of the badge, `heavy_stroke` and `heavy_gap`, and
nought turns either off:

    >>> [p.kind for p in DEFAULT.problems({"diameter": 20, "heavy_stroke": 0, "heavy_gap": 0}) if p.machine is None]
    []

A word wider than its plate is drawn running off it, and said with both widths:

    >>> for problem in DEFAULT.problems({**word, "text": "HELLO WORLD AGAIN", "text_size": 20}):
    ...     print(problem.says)
    the word is 299.2 mm wide and runs off its plate, 120 mm wide

`apothecary parts problems badge -p diameter=12` says the same at the command line, and
`GET /parts/badge/problems` serves it. The Badge window lists it for what is staged,
outlines the fields a problem names, and the world draws each problem's box on the
piece with a ⚠ mark over it. A badge with problems is still made, and the Print
or Cut window it goes to says the problems of that machine again. What the
router refuses so that a tool does not break stays refused, as above.

## Who makes it

A printer makes either, and a router makes a face. ⚒ Print and ⚒ Cut take it to the
first machine of each kind that makes it, in whichever site it stands, as ⚒ Make does.
From there *Print a part* and *Cut a part* go on:

    >>> from apothecary.machine_plans import kinds_that_make
    >>> kinds_that_make("badge")
    ('printer', 'router')

This page does not show the badge drawn. OpenSCAD draws it from the SCAD the part
generates: `tests/test_badge_renders.py` renders a set of badges and reads each mesh,
under `--slow`, and the Badge window's browser test (`tests/e2e/test_badge.py`) watches
the page draw one.
