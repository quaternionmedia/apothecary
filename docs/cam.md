# The toolpath

`apothecary/cam` writes the router's toolpath from the cuts a part declares, as the
slicer does on the additive side. A part cut on the router says, beside its geometry,
the stock it is cut from and the 2.5D operations that make it. `apothecary/cam` turns
them into GRBL's dialect, keeps the file where the router's Cut card keeps one, records
what made it, and measures where the simulated router's tool went against the design.

[Walkthrough page 20](../walkthrough/20-a-part-through-the-router.md) runs a part
through the whole loop. [docs/cnc.md](cnc.md) is the router itself, and
[governance/qm/project/plans/subtractive-loop-2026-11-04.md](../governance/qm/project/plans/subtractive-loop-2026-11-04.md) is
what is planned around it.

## What a part says

A part's wrapper defines `cuts(params)`, which answers `apothecary.cam.models.Cuts`
from its parameters as `Params` reads them:

- **The stock** is a blank of `x` by `y` by `thickness`, its front-left top corner the
  work zero. Every coordinate the toolpath writes counts from that corner, X to the
  right, Y to the back, Z up, so every cut goes to a negative Z. Zero the router at
  that corner before a cut: the pad's Zero, `G10 L20 P1 X0 Y0 Z0`, with the tool
  touched down there.
- **The tool** is one end mill, with its diameter and flutes. The default is a 6 mm
  two-flute.
- **The feeds** are along a cut, straight down, and the spindle's speed. Each is
  bounded by the router's figures (`grbl.FEED_MAX`, `grbl.SPINDLE_MAX_RPM`), so a
  declaration past them is refused before anything is written.
- **The operations** are made in the order given, each of a kind in the table below.
  A depth per pass, a stepover and a safe height complete them.
- **Names** say what to measure. An operation may carry a `name`, and each named one
  that is cut is a feature of the piece: inside for a pocket or a hole bored, outside
  for an outline or a disc. The toolpath's record lists each with its size as designed
  ([below](#measured-by-hand-fed-back)).

| Operation | What it is |
|---|---|
| `Pocket` | a rectangle at a corner, a depth |
| `Hole` | a centre, a diameter, a depth |
| `Outline` | a rectangle cut around from outside |
| `Disc` | a circle cut around from outside: a round part's edge |
| `Groove` | the tool's centre along two or more points, closed where the last is the first: a stroke engraved |

Among the parts that declare cuts:

- `parts/router_coupon` is a plate with a pocket and a column of holes, every size a
  parameter. It stands on the router's table in the garage, where its toolpath cuts
  it. Its pocket, its holes and its plate are named.
- `parts/router_emoji` is the piece made for calibrating the router: a 😮, its face a
  disc and its eyes and mouth holes bored through it, each a circle measured across.
- `parts/badge` engraves an emoji as its edges, read from a font, the tool following
  each closed line of it.
- `parts/badge` engraves a face: its eyes bored, its smile or frown a groove
  ([walkthrough page 57](../walkthrough/57-a-badge-composed.md)).

A part whose `cuts` raises a `ValueError` at the numbers asked is refused with its
words, and no toolpath is written. A badge's word, which no end mill follows, is one.

## What the toolpath does

`apothecary.cam.toolpath.write` makes one file, in this order:

1. a header naming the part, the tool, the stock and the feeds
2. `G21 G90 G17 G54`
3. the tool lifted to the safe height, and the spindle up to speed with a dwell
4. each operation, in passes of the depth set. The tool comes down through the air at
   the rapid rate to `approach` (half a millimetre) over the stock's top, and is fed in
   from there at the plunge's feed, so the slow feed is spent in material. On the
   rotary, where the stock has no flat top, it is fed down from where it stands
5. the spindle off, the tool up and back over the zero, and `M30`

Each pass is announced on the line before it, so the cut that streams the file can say
which operation it is in: `(op 2/4 pass 1/6: hole 3 mm at 110,36.667 plunged to z -2)`.

- **A pocket** is cleared in raster lines inset from its walls by the tool's radius,
  then its walls are taken in one lap. One narrower than the tool is left out, and
  said.
- **A hole** wider than the tool is bored in a circle that leaves the hole its
  diameter. One the tool's size or smaller is plunged, and the smaller one is said:
  *bored to the tool*.
- **An outline** is cut around from outside, the tool's radius beyond its edge, to its
  depth. One asking for more than the stock's thickness stops a millimetre into the
  spoilboard, and says so. **A disc** is the same around a circle.
- **A groove** is the tool's centre along its points, each pass to its depth. An open
  one goes back the way it came on the next pass, and a closed one goes round again.
  It is the tool's width, so it is never a size to measure. It stops a millimetre into
  the spoilboard as an outline does.
- **A circle**, a hole bored or a disc, is written as chords: 36 of them, or as many
  more as keep each within a hundredth of a millimetre of the circle.
- **Every offset** is the tool's radius as it cuts: a pocket's inset, a hole's circle,
  an outline's or a disc's distance out. The radius comes from the tool's diameter
  plus the router's measured allowance, where one is kept for that tool. The header
  names the allowance on the line after the tool.

Every move is written with its feed, so the controller's bounds and the seam's hold on
every line (`grbl.check_gcode`, the same check a file a CAM post wrote gets). The
toolpath's bounds, its length along the cuts and its time at the feeds written are
recorded with it. What it leaves out or changes is its `messages`.

## Kept, recorded, offered

`POST /cam/cut` writes a part's toolpath for a router. It takes `part`, `site` and
`router` as the Cut card names them, or a registry name alone. The toolpath is kept as
a cut file, checked as any streamed file is and listed in the Cut card's files. What
made it is recorded beside the file (`GET /cam/cuts`, by `file_id`): the part, the
variant drawn when it was one, its parameters, the router, the stock, the tool, the
feeds, each operation with its passes, the lines, the length, the time, the messages,
and the problems the check found.

A variant's parameters are its record's. A variant drawn from a draft of the part's
text carries its numbers in that text and none on the side. It is cut at the text's
top-level values the part's model names, so a number changed in the text is the number
cut. An edit of the text's body is drawn and not cut.

In the page, a router's Cut card has **Toolpath** where a printer's has Slice, once a
part is chosen under *makes*. Toolpath writes that part's toolpath for this router,
keeps it, chooses it and draws it on the table, so ▶ Cut follows. What it holds is said under makes: each
operation with its passes, and every message. A part's ring offers Toolpath when the
site has a router, as it offers Slice for a printer. The cell opens the router's
Machine with the part chosen and writes the toolpath there. None of it needs the
router's board: with none connected, the Machine is the router's plan
([docs/firmware.md](firmware.md#a-machine-planned-before-its-board-is-connected)).

## The cut, and as cut

A cut streams the file as a print does (`docs/cnc.md`), and names the operation it is
in: the job's `operation`, shown on the Machine's progress line beside the percentage.
The simulated router keeps every block it ran in work coordinates, with whether it was
a rapid (`SimulatedRouter.trace`). `apothecary.cam.measure.extent` takes the cutting
moves at or below a depth, widened by the tool's radius, inside a window, and gives
their extent, which is what a caliper would find on the piece.

## Measured by hand, fed back

The piece a router cut is measured with calipers and fed back into that router's
toolpaths (`apothecary/cam/measured.py`), a turn at a time, as a printed piece is fed
back into its printer's slices ([Print tuning](print-tuning.md)). The piece made for it
is the 😮 of `parts/router_emoji`. Its face is an outside size, and its eyes and its
mouth are inside ones. A tool that cuts wider than its diameter, run out or bent,
leaves the face small and the holes big by the same amount.

- **What to measure** is what the toolpath's record names (`features`). For the 😮 that
  is an `eye`, the `mouth` and the `face`, each across, at its size as designed. A
  part that names nothing has nothing to measure.
- **Checked first.** A size not within 5% of its size as designed is refused, saying
  so: it is not that toolpath's piece. Nothing is kept from a refused measurement.
- **What is fed back** is the tool's allowance (`tool_allowance`): what every offset
  adds to the tool's diameter. An inside size comes out over by what the tool cuts
  wider than the offsets took, and an outside one under by as much. A scale the steps
  per millimetre are off by moves both the same way, in proportion to their size, so a
  piece measured inside and out tells the two apart. The tool's share is fed back,
  taken from the allowance the measured toolpath was written with. The scale's share
  is said and recorded, not applied: it is the controller's `$100` and `$101`, which
  nothing here changes. Measured on one side alone, the error is taken as the tool's.
  An error past half a millimetre is refused: that far off is the tool chosen, or the
  steps per millimetre.
- **The router's own, and its tool's.** The allowance is kept per machine node in the
  state folder (`corrections/<site>/<node>.json`, beside a printer's), with the
  diameter of the tool it was measured with and every measurement that made it. Every
  later toolpath for that router takes it, and its record says the allowance, with the
  origin `measured` and the measurement as its source. A toolpath for a router
  standing in no site keeps and takes none.
- **Each bit's own.** A bit is told by its diameter and its flutes. Measured with
  another bit, the allowance of the one before is set aside in the same file, under
  `others`, and not let go. A toolpath written once that bit is fitted again takes it,
  and a measurement goes on from where it was. A toolpath with a bit never measured on
  the router takes none, and says so. Two bits alike in diameter and flutes are one bit
  here, since nothing on a machine says which of them is in it. The site's rack says
  each bit's allowance on its row ([tool.md](tool.md#the-rack)).

In the page it is the **measured** row of the part's Feedback window
([cabinet.md](cabinet.md)), under a piece whose toolpath names what to measure. Type the
sizes in the order the row's placeholder shows (`eye × mouth × face mm`, any left out
as `-`), then press **Keep**, which files the measurement in the piece's drawer.
Part › View › Feedback › Measure, on the ring of a part's piece, is that Keep. The row
says what was designed and the allowance kept. The next Toolpath shows `tool_allowance`
with the origin `measured`.

A part that stands in no site, as the 😮 does, has its drawer opened there at the end
of a cut of it. It is also reached from the Feedback window's pieces, which list every
part's kept toolpaths.

*Cut a part* ends on the measured row. *Calibrate a router* takes the 😮 the whole way
round, tiled 2 by 2 so the [spacing between tiles](#the-spacing-between-tiles) says X and
Y as well ([walkthrough page 56](../walkthrough/56-a-router-calibrated-by-a-face.md)). The
Cut window measures nothing.

`POST /cam/cuts/{file_id}/measured` `{"sizes": {name: mm}}` measures the piece a kept
toolpath cut. `GET /cam/corrections?site=&router=` reads what a router keeps.
[Walkthrough page 20](../walkthrough/20-a-part-through-the-router.md#measured-by-hand-fed-back)
cuts the 😮 and feeds it back.

## On the rotary

With the router's rotary fitted ([docs/cnc.md](cnc.md#the-rotary-axis)), a part may be cut
from round stock turned as A (`apothecary/cam/rotary.py`). Its cuts are `RotaryCuts`:
the stock is `RoundStock`, its diameter and length, held between the chuck and the
tailstock. The work zero is on the rotary's axis, Y 0 and Z 0, with X 0 where the stock
begins at its tailstock end, as the kit's manual has a person set it, so Z is a distance
from the axis and the stock's top is its radius.

The work is **indexed**: the rotary is turned to each face in turn and a flat cut is made
there. It turns only with the tool at the stock's radius and `clearance` over it, never
lower. Each face is said before its cuts, `(face 2/4 at A 90)`, and each operation is
named as a flat toolpath's is.

- **Flats** (`Flats`): flats round the stock, each the same distance from the axis,
  `across` twice that. Each is cut a pass at a time, a raster along X across the chord the
  stock has at that depth. The tool goes down beside the stock, never into it.
- **On faces** (`OnFaces`): a part's own flat cuts made on each face, by the flat
  toolpath, the part's zero at the face's front-left top corner. A cut that is not on the
  face, past its edges, past the stock's end, or too near the axis, is left out and said.
- **Any part's cuts on faces**: `POST /cam/cut` with `faces` (`FacesOf`: how many, across,
  the stock's diameter and length, where the part's zero stands along it) writes a flat
  part's own cuts on faces of round stock, the flats that make the faces cut first.

The work may also be **wrapped**: A turns while the tool cuts, along a line on the stock's
surface unrolled, X along the stock and the distance round it turned into A by the radius.
A move of X and A together is one straight line on that unrolled surface, written as one
line. Its F gives the cut feed along the surface at the depth cut, since Grbl moves by
the length of (X, A) as though degrees were millimetres, and it is held so A turns no
faster than the kit's 3000° a minute (`rotary.wrapped_feed`). The tool is let down into
the surface where each groove begins.

- **A ring** (`Ring`): a groove once round the stock at one X.
- **A helix** (`Helix`): a groove wound along the stock, `pitch` along X each turn.
- **A part's own cuts, wrapped** (`Wrapped`): `POST /cam/cut` with `wrap` (`WrapOf`: the
  stock's diameter and length, where the part's X 0 stands along it, the depth) engraves a
  flat part's cuts round the stock as their centre lines: a groove's points, an outline's
  or a pocket's edge (a pocket is not cleared), a disc's or a bored hole's circle, a
  plunged hole's point. The part's X runs along the stock and its Y round it, centred on
  the top at A 0, true to size on the surface. A part more than once round the stock is
  said and not cut. `faces` and `wrap` are one or the other.
- **A word** (`parts/rotary_text`): a word engraved round a bar in single strokes, each
  letter the lines one end mill's centre follows (`apothecary/cam/letters.py`, an
  alphabet drawn here: capitals, digits and `- . ! ? : ' /`, a small letter cut as its
  capital). The word runs along the bar, its letters standing round it, centred on the
  top. Its strokes are the end mill's width, a tool it names, so it is cut only where that
  is the one fitted, and refused otherwise, saying which to fit. It is drawn in Python from
  the same strokes the toolpath follows.

The work may be **turned**: A turns without stopping while the tool, over the axis, steps
along X and Z follows a profile.

- **A profile turned** (`Turned`): the radius left at each distance along the stock from
  `x`. The stock is roughed a pass at a time, each pass only where something is left, and
  each place is finished at its radius. Each span begins and ends with one turn in place,
  so its ends are square. A line moves X, Z and A together, with the F `wrapped_feed`
  gives at the radius cut.
- **The tool is a flat end mill.** Its bottom comes no nearer the axis than the profile
  stands anywhere under it, so nothing of the profile is cut away. A hollow narrower than
  the tool is left proud, and the toolpath says by how much.
- **The pawn of scad-chess** (`parts/chess`) is its first piece: its profile as OpenSCAD
  cuts it, a neck that holds it to the bar, and its own bar and end mill among its
  numbers ([walkthrough page 70](../walkthrough/70-a-pawn-turned.md)).

A file ends with the rotary standing as it began. Where it has gone round more than
once it goes on to the whole turn it is in, and nothing is unwound.

A rotary toolpath is written only for a router with its rotary fitted, and the end mill's
cutting length is held to the deepest cut from the stock's round surface. Stock wider than
the chuck holds, 67 mm with its jaws reversed, or longer than 260 mm, is refused. The file
turns A, so it is cut only where a rotary is fitted, and its preview is drawn wrapped onto
the stock ([docs/toolpath-preview.md](toolpath-preview.md#a-file-that-turns-the-rotary)).

**In the Cut window.** Where the router has its rotary fitted, the Cut window has a
**rotary** row under makes: *flat, on the table*, *on 3, 4, 6 or 8 faces*, or *wrapped
round*. Beside it, one number: across two opposite faces, or how deep the wrapped lines
go. The stock is the one the rotary holds, its `stock` and `stock_length` among what
the rotary slot is fitted with (Parameters, `rotary_stock`, `rotary_stock_length`), and the
part's X 0 stands 10 mm along it, as the kit's manual's example starts. **Toolpath**
asks for `faces` or `wrap` as chosen. A part cut on the rotary by its own cuts, the rotary
coupon or a word, is cut so whatever the row says. The router's Cut ring has **Rotary**,
which steps the row.

**The rotary coupon** (`parts/rotary_coupon`) is the rotary's first piece: four flats
round a bar 30 mm round, and a hole in each. Measured across two opposite flats with
calipers, it says how the rotary was set up. More than designed says the work zero's Z stood
above the axis. A pair unequal says its Y stood off the axis. Flats not square to each other
say the rotary turns more or less than it is told, its `$103`. Nothing of that is kept as an
allowance: it is the set-up's, not the tool's.

## Tiles

A part's cuts are laid several times across one piece of stock, in one file
(`apothecary/cam/tiles.py`). The Cut window's **tiles** row, under *makes*, takes how many
columns along X and how many rows along Y. The stock is the one that holds them all, 4 mm
between tiles, its front-left top corner the work zero as for one.

Tiles are one part, one end mill and one thickness. Pieces of several parts, sizes or
end mills on the sheets there are, nested outline against outline, are a plan
([planner.md](planner.md)).

The tiles may differ. The row's third box names one of the part's parameters and a value
for each column, then after a semicolon another and a value for each row:

```
depth: 0.5, 1, 1.5; face: smile, open
```

is three columns by two rows of a badge, a smile in the front row and an open mouth in the
back, each cut 0.5, 1 and 1.5 mm deep. Typing the values sets the counts. Each tile is
what the part says at its own numbers, so a tile the part refuses is refused by its
letter, in the part's words. Tiles of different sizes stand in columns as wide as their
widest and rows as deep as their deepest.

What every tile is cut at, over the part's own numbers, is written in the same box with
equals signs: `diameter=12, tool=1, stroke=1` is a 12 mm badge on every tile.
`kind=emoji; emoji: 😀, 🤖, 🚀` is a grid of emoji badges, an emoji a column
([parts/badge](../parts/badge/README.md)).

Tiles are one part's cuts in a grid, for calibration and for many of one thing. Badges
that differ, each with its own numbers, are a set
([parts/badge_set](../parts/badge_set/README.md)), which lays itself out and says its own
cuts from one stock. Pieces of several parts on sheets are a plan's nesting
([planner.md](planner.md)).

The tiles are lettered in the order they are cut, a on, the front row first and left to
right. The toolpath says under its stock how it was tiled and what each tile was cut at,
and its record keeps that (`tiled`). Where tiles differ, a named cut keeps its name with
its tile's letter, `plate a` and `plate b`, so each tile is measured by itself. Where they
are alike, tile a's cuts alone keep their names. The whole file is cut with the gentlest
of the tiles' feeds and steps.

### The spacing between tiles

A tiled toolpath names what to measure between its tiles, before anything of a tile:
**across**, from tile a to the tile beside it along X, and **up**, from tile a to the tile
behind it along Y. Each is measured from an edge of a cut on one tile to the same edge of
the same cut on the other. The tool cuts both edges the same, so its width does not
count, and what is left is how far the axis moved against what it was told.

Kept with a measurement, a spacing is said for its axis with the controller's setting
that would correct it: `X moved +0.12% of what it was told: its $100 times 0.9988 corrects
it, not applied`. Y is `$101`. Nothing is sent to the controller, and the tool's allowance
does not take it. Spacings measured alone leave the allowance as it was.

Wrapped round the rotary, the rows go round the stock, and the spacing between two rows
is **round**: measured straight across with calipers, a chord of the stock. The toolpath
says the distance round and what it is straight across, `26 mm round stock 40 mm across
is 24.207 mm straight`. It also names **stock**, the round stock across where the tiles
are, since the chord of a turn depends on it. Left out, the stock is taken as designed.
The turn worked out is A's, said with `$103`. Tiles more than a quarter of the way round
from each other have no spacing round named: a reading straight across tells too little
of the turn there.

*Calibrate a router* cuts the 😮 2 by 2 on the table for X, Y and the tool's allowance,
and a 12 mm badge 4 by 3 round the rotary's bar for X and A
([walkthrough page 56](../walkthrough/56-a-router-calibrated-by-a-face.md)).

Every tile is cut with one tool from one thickness of stock: a parameter that changes
either is refused, saying which tile differs. A file holds 24 tiles at most.

On the rotary the tiles are taken as one part's cuts are. On faces the columns lie along
the stock, and every face has them. Wrapped, the columns lie along it and the rows go
round it. A part cut on the rotary by its own cuts is not tiled. `POST /cam/cut` takes
`tile`: `columns`, `rows`, `gap`, `across` and `up`, each a `param` and its `values`,
and `every`, a value for each parameter named.
The ring's Cut › Tiles steps the columns and the rows.

A piece larger than the table cut as several files is not this, and is not built:
[the plan](../governance/qm/project/plans/split-cuts-2026-12-13.md).

## Previewing it

The Cut card's preview slider draws a kept toolpath in the world before it is cut
([docs/toolpath-preview.md](toolpath-preview.md)). ⚙ View › Machine view lands on it,
with the router chosen or its Machine open.

## Not built

- Tabs on an outline as a cut of a part's own. A plan's file leaves tabs round a nested
  piece, as grooves ([planner.md](planner.md#the-hold)). A climb or conventional choice.
  A second tool. Arcs: a circle is written as its segments.
- A piece larger than the router's table, split into files cut one after another:
  [the plan](../governance/qm/project/plans/split-cuts-2026-12-13.md). Tiles drawn in the world before Toolpath.
- Three-axis surfacing, or any toolpath from a mesh. A toolpath here comes from a
  part's declared cuts only.
- On the rotary: a ball-nose bit, a toolpath from a mesh, and a piece parted from its bar. A word on flat stock: the alphabet would cut one, and
  the badge's word is drawn in a font's outlines, which it is not. These are planned with
  [chess on the rotary](../governance/qm/project/plans/chess-on-the-rotary-2026-12-17.md).
- The real machine. The toolpath has run on the simulated controller alone. Section I
  of [governance/qm/project/bench-checklist.md](../governance/qm/project/bench-checklist.md) is the bench.
- The scale a measured piece tells. It is said and recorded, never written to the
  controller's steps per millimetre.
