# Badge

A face, a word or an emoji engraved in a plate, composed in the page's Badge window. A
face is drawn after its emoji -- 😮 open, 🙂 smile, 😐 neutral, 😉 wink, 🙁 frown, 😀 grin
-- from circles and strokes: its eyes and an open mouth round holes, a smile, a frown, a
line or a winking eye a stroke as wide as `stroke`. A word is `text` in `font`, on a
rounded plate `width` by `height`. An emoji is `emoji`, any one emoji, on a face's round
plate. Each is engraved `depth` into a plate `thickness` thick.

In the page the Badge window composes it: a face picked, the word typed and its font
chosen, or an emoji chosen in Characters, then ⚒ Print or ⚒ Cut; on the badge's ring,
Part › View › Badge. The window reads what a badge can be from the part
(`composing`, `GET /parts/badge/composing`), and lists what is wrong with the badge as
drawn. The faces and
the word are also the part's presets, each its numbers over the part's defaults, which
`apothecary parts info badge` lists.

## Built in Python

The badge is built by its wrapper, `apothecary/projects/parts/badge.py`, from
`apothecary/badges`: its fields say one mark on one plate, and the mark is ink, closed
lines with what is inside them said by a fill rule. A face's holes and strokes are
closed lines, a word's letters are read from the Liberation fonts copied into
`apothecary/fonts/liberation`, and an emoji's shapes from Noto Emoji in
`apothecary/fonts/noto-emoji`, each under the SIL Open Font License. So a badge is drawn
the same on every machine, whatever fonts it has, and a word's size is known before
anything renders. A word stands where OpenSCAD's own `text()` drew it in the same font.

`badge.scad` is what the wrapper generates at the defaults, for a reader and the
registry: polygons of points, the plate's edge with its hanging hole and the ink joined
as its font fills it. It is read and downloaded, and not edited: the badge's numbers are
what to change. `apothecary parts render badge -o parts/badge/badge.scad` rewrites it.

Shapes of an emoji that touch at one point are drawn two micrometres apart, so the mesh
has two faces at every edge.

## What is wrong with it as drawn

A badge is drawn as asked. Nothing is refused for how it would look, and no number
follows another by itself. What is wrong with it is said, and it is still made:

| | |
|---|---|
| `merged` | two parts of the mark run into one another: an eye and the mouth, two letters |
| `heavy` | a face's strokes are heavy for it, before anything runs together: wider than an eye, or a stroke closer to another part of the face than it is wide |
| `off_plate` | the mark leaves the plate, or the hanging hole breaks the plate's edge |
| `too_wide`, `too_tall` | a word wider or taller than its plate, with both sizes |
| `at_edge`, `at_hole` | ink within a nozzle's line of the plate's edge or the hanging hole, or into the hole |
| `too_fine` | ink finer than the nozzle that prints it, or than the end mill the badge names |
| `undrawn` | a character of the word its font has no shape for |
| `not_closed` | a render whose mesh has an edge two faces do not share |

Each says what is wrong in words, the fields that would change it, and the box round its
place on the plate, in the part's frame. `apothecary parts problems badge -p diameter=12`
says them at the command line, and `GET /parts/badge/problems?params={"diameter":12}`
serves them; with `variant` naming a render the cache holds, that render's mesh is read
too. What is too fine is what a round tool of that width does not reach: a whole piece it
does not go into, or a line it leaves at least as large as its own square. A corner's tip
is not counted.

Where a stroke starts to be heavy is the badge's own to set, in two fields that draw
nothing: `heavy_stroke`, the share of the face across past which a stroke is heavy (an
eye's width as it starts), and `heavy_gap`, how many strokes of room a stroke keeps to
another part of the face (one as it starts). Nought turns either off. A face at the
numbers `sized` gives is never heavy, and an open face has no stroke to be.

## Made

A face is printed, or cut on the router. The wrapper places every eye, mouth and stroke
as shares of the face's radius (`apothecary/badges/faces.py`), for the ink and for the
cuts alike, and says the cuts that make it from its stock: the eyes and an open mouth
bored to the depth, each stroke a groove its centre runs along, then the face cut
around, through. A stroke on the router is its tool's width, so a `stroke` of any other
width is refused there. The stock is the face's square plus `stock_margin` on every
side, its front-left top corner the work zero.

A badge is made from a charm 10 mm across to a sign 200 mm across. It names the router's
end mill (`tool`), so a small face is cut with a small one: an eye narrower than the
tool is refused, saying which tool or which face would cut it. `hang_hole` bores a hole
through the plate to hang it by, at a face's top or a word's left end. `skin` leaves
that much under a face when it is cut around, so the router does not throw a small one
as it comes free. `sized` in the wrapper gives the numbers that go with a diameter, and
the Badge window offers four of them: tiny, small, medium and large.

A word is printed alone, and its toolpath is refused, saying so.

An emoji is printed as its shape engraved. On the router the tool follows each closed
line of the emoji, its edges, then cuts the plate around. The lines are the tool's
width, so a small tool keeps an emoji's detail and a wide one closes it. One emoji is
one character: a flag, a family or another joined from several is refused, saying so.

Several badges as one part are [`badge_set`](../badge_set/README.md): marks on one
plate, a batch, or badges joined. The Cut window's tiles row
([docs/cam.md](../../docs/cam.md#tiles)) lays one badge's cuts in a grid for the router,
and `kind=emoji; emoji: 😀, 🤖, 🚀` there is three badges in one file, an emoji each.

[Walkthrough page 57](../../walkthrough/57-a-badge-composed.md) composes one at
the command line; the tour's *Compose a badge* in the page.
