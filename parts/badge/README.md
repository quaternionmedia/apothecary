# Badge

A face or a word engraved in a plate, composed in the page's Badge window. A
face is drawn after its emoji -- 😮 open, 🙂 smile, 😐 neutral, 😉 wink, 🙁
frown, 😀 grin -- from circles and strokes: its eyes and an open mouth round
holes, a smile, a frown, a line or a winking eye a stroke as wide as `stroke`.
A word is drawn in a font's outlines, `text` in `font`, one of OpenSCAD's own
Liberation family, on a rounded plate `width` by `height`. Either is engraved
`depth` into a plate `thickness` thick.

In the page the Badge window composes it: a face picked, or the word typed
and its font chosen, and ⚒ Print or ⚒ Cut; on the badge's ring, Part › View ›
Badge. The faces and the word are also the part's presets, each its numbers
over the part's defaults, which `apothecary parts info badge` lists.

A face is printed, or cut on the router. The wrapper,
`apothecary/projects/parts/badge.py`, places every eye, mouth and stroke as
`badge.scad` does, as shares of the face's radius, and says the cuts that
make it from its stock: the eyes and an open mouth bored to the depth, each
stroke a groove its centre runs along, then the face cut around, through. A
stroke on the router is its tool's width, so a `stroke` of any other width
is refused there. The stock is the face's square plus `stock_margin` on
every side, its front-left top corner the work zero.

A badge is made from a charm 10 mm across to a sign 200 mm across. It names
the router's end mill (`tool`), so a small face is cut with a small one: an
eye narrower than the tool is refused, saying which tool or which face would
cut it. `hang_hole` bores a hole through the plate to hang it by, at a
face's top or a word's left end. `skin` leaves that much under a face when
it is cut around, so the router does not throw a small one as it comes free.
`sized` in the wrapper gives the numbers that go with a diameter, and the
Badge window offers four of them: tiny, small, medium and large.

A word is printed alone: its letters are a font's outlines, which the
router's one end mill cannot follow, and its toolpath is refused, saying so.

An emoji is the third kind: `kind` emoji and `emoji` any one emoji, on a
face's round plate `diameter` across. Its shapes are read from Noto Emoji, a
monochrome font copied into `apothecary/fonts/noto-emoji` under the SIL Open
Font License, by `apothecary/emoji_outline.py`. The wrapper hands them to
`badge.scad` as points, with what is ink said as the font's own rule has it,
so the emoji is drawn the same on every machine. A line of an emoji that
crosses itself is filled as OpenSCAD fills one, which in a few emoji differs
from the font by a sliver.
OpenSCAD's own `text()` draws no emoji where a colour emoji font is
installed. Printed, the emoji's shape is engraved `depth` into the plate. On
the router the tool follows each closed line of the emoji, its edges, then
cuts the plate around. The lines are the tool's width, so a small tool keeps
an emoji's detail and a wide one closes it. One emoji is one character: a
flag, a family or another joined from several is refused, saying so.

A grid of emoji badges is the Cut window's tiles row
([docs/cam.md](../../docs/cam.md#tiles)): `kind=emoji; emoji: 😀, 🤖, 🚀` is
three badges in one file, an emoji each.

[Walkthrough page 57](../../walkthrough/57-a-badge-composed.md) composes one at
the command line; the tour's *Compose a badge* in the page.
