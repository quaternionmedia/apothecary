# Badge set

Several badges as one part, beside the single [badge](../badge/README.md). `made` says
how:

| `made` | |
|---|---|
| `plate` | several marks engraved in one plate, or raised from it: `marks`, each a face, a word, an emoji or a path with its size, on a plate `width` by `height` (a round one `width` across) |
| `batch` | separate badges laid out for one job, `gap` between them: `badges`, each the single badge's own fields. One file of several solids, which a printer is given whole |
| `joined` | the same badges held as one piece, by what `join` says |

The presets are each way of making it: `plate`, `batch`, `grid` (a batch of four by
two), `ring` (a ring word round a middle word on a round plate, its edge rounded), `wreath` (an emoji round a word, eight
times), `wreaths` (a row of four wreaths, a word each), and the four joins.

## A grid of cells

A batch and a joined piece are a grid of `columns` by `rows` cells, 24 at most. `emoji`
is the emoji the cells take in order, written together or apart by spaces. Past the
last one, `fill` says what a cell takes: `cycle` starts again from the first, and `last`
takes the last one again. As it starts, the grid is one row of three, `😀🤖🚀`.

`badges` holds the cells changed by hand, each at its place, with `null` where a cell is
the grid's own. A cell held there keeps its own numbers when the emoji change. A list
longer than the grid adds its cells after it.

## As a site

The site `badges` (`apothecary/badges_site.py`, `/viewer/sites/badges`) holds one
piece, `set`: this part, drawn as one piece. Selected's ⇩ Keep here keeps its grid in
that site, as it keeps any piece's numbers. Its cells are its badges, and none is a
piece of its own.

## A ring

`lay` `ring` stands the marks or the badges round a circle. With `centre`, the first
stands in the middle. The first round the ring stands at `ring_start` degrees, 90 being
the top, and the rest follow clockwise, evenly apart. `ring_face` turns each one:
`outward`, its top away from the middle, as a coin's letters read; `upright`; or
`inward`. `ring_radius` 0 stands the ring in from a round plate's rim by `gap`, or as
close in as holds them `gap` apart and clear of the middle, whichever is further out. A
joined piece round a ring is joined round it, and its middle to the first.

## Two words

On one plate, two fields make the marks: `centre_word` in the middle, `centre_size`
high, and round the ring `ring_word`'s letters or emoji, one mark each, `ring_size` high.
`ring_count` fills the ring by repeating them in order, as `🌙⭐🌸` round ten times, so
one emoji changed in the ring word changes every place it stands; 0 puts each round
once. The ring word's emoji may be written together or apart by spaces. `ring_of`
`word` puts the ring word round whole, `ring_count` times (eight for 0).
The middle word keeps its spaces, as `SWEET DREAMS`, and is drawn in a text font, so an
emoji in it is not drawn and is listed as a problem. A ring word alone goes round with
nothing in the middle, and a middle word alone stands with no ring. The preset `ring`
is LOVE round HOME on a round plate 100 mm across.

Each mark the words make is an item of its own, changed by itself as any mark is.
`marks` then holds only the marks changed by hand, each at its place, `null` where a mark
is the words' own. A mark changed keeps its own numbers when the words change.

## A path

A mark of kind `path` is the shapes an SVG path's data draws, `size` across (`d`, as in
`M 0 0 L 10 0 L 5 8 Z`). Every command of a path is read, its curves drawn as short
straight pieces, and what is inside it is said by SVG's `nonzero` rule, so a subpath
drawn the other way round inside another is a hole. An SVG file gives `d` every path's
data it holds, one after the other: the Badge window's **SVG file…** beside `d` reads
one. A path's transforms, strokes and fills are not read. The router cuts a path's lines
as it cuts an emoji's (`apothecary/badges/paths.py`).

## A batch of plates

`made` `plates` is a batch whose cells are plates, each laid out as one plate is, round
a ring: a grid of wreaths. Every plate takes the set's own plate, ring and numbers, so
the ring's emoji are changed for all of them at once in `ring_word`. `centres` is each
plate's own middle word, in order, apart by commas, as `ONE, TWO, THREE, FOUR`. The
preset `wreaths` is a row of four.

Each plate is also composed by itself: choose it in the Set window, and the Badge window
composes it as **◎ Plate**, its own middle word (`centre`), its ring (`ring`), and their
numbers. Its ☺ beside the ring adds the emoji chosen in Characters at the end. Written
out place by place, as `⭐🌙🍀⭐🌙⭐`, one place of the ring is swapped alone. A plate so
composed is held in `plates` at its place, and keeps its own ring when the set's
changes; the others go on taking the set's.

On the router each plate's own cuts stand where the
plate does, and each is cut round; a batch of plates is cut for round plates.

## The edge

`edge` is one plate's top edge, and each plate's of a batch of plates: `square`, as it
starts; `rounded`, rounded over a quarter circle of `edge_size`; or `domed`, its top
rising `edge_size` in the middle under a sphere's cap as wide as the plate's narrower
side. A rounded or domed plate is drawn in steps from the bottom up, fine enough to print
smooth (`Plate.steps`). On a domed top the marks are cut from above it down to their
depth under the flat top, so they are deeper in the middle by as much as the dome
rises.

## The edge on the router

A rounded or domed edge is cut on round plates, from the stock's top, step by step,
shallow first: each step's band outside it cut down to its height, round after round of
the tool. `edge_cut` `stairs` uses the flat end mill fitted and leaves stairs of
`edge_step`; `ball` writes the file for a ball-nose bit of `tool`'s width, in steps half
as high, its round end smoothing what is between them. The router's record of what is
fitted knows a tool's width and not its end, so a ball-nose file is not checked against
a flat end mill fitted. A domed plate is cut from stock as thick as its top, and its
marks end under the flat top. A rounded rectangle's edge is refused in words: print it,
or cut it square. A dome cleared with a small bit is long: a row of four domed wreaths
with a 1 mm bit is hours of cutting, which the toolpath says.

## Engraved or raised

`marks_are` `engraved` cuts one plate's marks `depth` into it. `raised` stands them up
from its top, `depth` high, in relief. The printer makes it, and the router refuses it:
it has no cut that clears the plate round them.

## Laid out, and moved by hand

`lay` stands the marks or the badges in a `row`, in a `grid` of `columns` read as a page
is, the top row first, round a `ring`, or `placed`. Each mark and each badge has an `at`, which moves it
from where the layout puts it, and a `turn` about its own middle: in a row or a grid
`at` is a nudge, and placed it is the place itself. A badge turned takes its plate with
it, and the row makes room. A set's frame is the box round everything in it, its
front-left corner the origin.

## Joined

| `join` | | its numbers |
|---|---|---|
| `tabs` | a thin, narrow tab at the bottom between neighbours, snapped or cut after making | `tab_width`, `tab_thickness` |
| `bars` | a bar between neighbours as thick as the thinner of the two plates: the piece stays one | `bar_width` |
| `overlap` | nothing between them: each plate stands `overlap` into the next | `overlap` |
| `runner` | a strip below each row, with a stub up into each badge | `runner_width`, `runner_off`, `stub_width` |

A tab or a bar stands between each badge and the next along a row, in a grid also the
one below, and placed each and the next in the list. `pairs` names them outright, as
`1-2 2-3`. It reaches a millimetre into each plate it joins and stops short of a hanging
hole. A joined piece is one solid: every plate and join together, and then every
badge's ink and hole cut from it, so an engraving where two plates overlap is not
filled by the other.

## Built in Python, and what is wrong with it said

The part is built by its wrapper, `apothecary/projects/parts/badge_set.py`, from
`apothecary/badges`, as the badge is: `badge_set.scad` is what it generates at the
defaults, rewritten by `apothecary parts render badge_set -o
parts/badge_set/badge_set.scad`.

It is drawn as asked, and `apothecary parts problems badge_set` says what is wrong with
it: every problem a [single badge](../badge/README.md#what-is-wrong-with-it-as-drawn)
has, said of the mark or the badge it is of by its place in the list, and of the set:

| | |
|---|---|
| `touching` | two badges' plates touch or run together. In a batch they are then one piece where they meet, and its mesh is not closed there, which is why a batch keeps a gap |
| `too_close` | the router's tool does not pass between two plates, or between the runner and the badges |
| `too_fine` | a tab, a bar or a stub finer than the nozzle that prints it |
| `off_bed` | the set is larger than the bed or the stock it is made on, where that size is named |

## On the router

The set is cut from one piece of stock, its box and `stock_margin` on every side, with
the end mill it names (`tool`). First each badge's or mark's own engraving where it
stands, turned with it: a face's eyes bored and its strokes grooves, an emoji's lines
grooves, a hanging hole through. Then what is cut round, through, or down to `skin`
where one is asked for:

| | |
|---|---|
| a batch | each badge cut round |
| one plate | the plate cut round: a round one as a disc, one with rounded corners by a groove along its edge set out by the tool's radius |
| joined, `hold` `drawn` | the piece as it is drawn. Tabs: each plate cut round, the cut rising over every tab to the tab's top, so the tab drawn is the tab left. Bars, overlap, a runner: the tool once round the whole edge |
| joined, `hold` `skin` | each plate cut round down to the skin, which holds the pieces; the join is not cut |

One plate's word is cut along its letters' outlines, each a closed groove, as an
emoji's lines are. A badge's word, the single badge's, is not cut, and the refusal names
the badge. Badges of different thickness are not cut from one piece of stock. A face's
strokes are the tool's width, as a single badge's are. The router has no cut that
leaves a tab of its own making: the cut over a tab is the same groove stopped short.

A cut set names what is measured of it: one round plate is `plate`, measured across, and
its hanging hole `hole`, where the tool bores it; each plate of a batch is `plate a`,
`plate b` and on. Its cabinet's **measured** row takes them and keeps the tool's
allowance for that router, as it does the 😮's ([docs/cam.md](../../docs/cam.md#measured-by-hand-fed-back)).
A groove is the tool's own width and is not named.

## The lists

`marks` and `badges` are lists, and the page's Parameters has no editor for a list. The
Set window edits the list: a mark added and removed, and an item chosen, moved and
turned. The Badge
window composes the item chosen ([docs/viewer.md](../../docs/viewer.md#the-windows)). At the command line `-p` takes either as JSON:

```bash
uv run apothecary parts problems badge_set@tabs -p 'badges=[{"kind": "emoji", "emoji": "⭐", "diameter": 30, "thickness": 3, "depth": 1}, {"kind": "face", "face": "wink", "diameter": 30, "stroke": 2, "thickness": 3, "depth": 1, "at": [0, -6], "turn": 15}]'
```

[Walkthrough page 67](../../walkthrough/67-several-badges-as-one-part.md) takes the set at
the command line.
