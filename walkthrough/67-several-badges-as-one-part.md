# 67 — Several badges as one part

**Hermetic.** Nothing here runs OpenSCAD or opens a port. `uv run pytest` (the quick
loop) and `apothecary test run` run this page as a doctest. Every value shown is the
value the run computed, and a run that computes another fails here.

One badge is a mark engraved in a plate ([page 57](57-a-badge-composed.md)). Several
badges as one part are `parts/badge_set`: marks on one plate, a batch of separate
badges, or badges joined into one piece. This page takes it at the command line.
[parts/badge_set/README.md](../parts/badge_set/README.md) is the part's reference.

## The ways of making it: its presets

`made` says how the set is made, and for a joined piece `join` says by what. Each is a
preset:

    >>> from apothecary.projects.parts.badge_set import DEFAULT, PRESETS, Params, made_of
    >>> for name, preset in PRESETS.items():
    ...     box = DEFAULT.get_bounds(DEFAULT.preset(name)).max_point
    ...     print(name, "|", preset.params, "|", f"{box.x:g} by {box.y:g} by {box.z:g}")
    plate | {'made': 'plate'} | 160 by 50 by 4
    batch | {'made': 'batch'} | 98 by 30 by 3
    grid | {'made': 'batch', 'columns': 4, 'rows': 2, 'emoji': '⭐🌙'} | 132 by 64 by 3
    ring | {'made': 'plate', 'plate': 'round', 'width': 100, 'lay': 'ring', 'ring_word': 'LOVE', 'centre_word': 'HOME', 'centre_size': 12, 'edge': 'rounded'} | 100 by 100 by 4
    wreath | {'made': 'plate', 'plate': 'round', 'width': 100, 'lay': 'ring', 'ring_word': '⭐', 'centre_word': 'WISH', 'ring_of': 'word', 'ring_count': 8, 'ring_size': 14, 'centre_size': 12} | 100 by 100 by 4
    wreaths | {'made': 'plates', 'plate': 'round', 'width': 80, 'columns': 4, 'rows': 1, 'ring_word': '⭐🌙', 'ring_count': 6, 'ring_size': 9, 'centre_size': 10, 'centres': 'ONE, TWO, THREE, FOUR', 'gap': 6, 'tool': 1} | 338 by 80 by 4
    tabs | {'made': 'joined', 'join': 'tabs'} | 98 by 30 by 3
    bars | {'made': 'joined', 'join': 'bars'} | 98 by 30 by 3
    overlap | {'made': 'joined', 'join': 'overlap'} | 78 by 30 by 3
    runner | {'made': 'joined', 'join': 'runner'} | 98 by 38 by 3

As it starts, the set is three emoji badges 30 mm across. A batch stands them 4 mm
apart. The grid is a batch of four by two, its cells a star and a moon. The wreath is
a star round WISH, eight times. Plates that overlap stand 6 mm into one another, and a runner lies below the row.

## A grid of cells

A batch and a joined piece are a grid. `columns` by `rows` says how many cells it has,
and `emoji` says what the cells take, in order. Past the last emoji, `fill` `cycle`
starts again from the first, and `last` takes the last one again. Three emoji are
nothing the part holds. They are the grid as it starts, one row of three:

    >>> [cell.emoji for cell in Params().cells()]
    ['😀', '🤖', '🚀']
    >>> twelve = Params(columns=4, rows=3, emoji="⭐ 🌙")
    >>> "".join(cell.emoji for cell in twelve.cells())
    '⭐🌙⭐🌙⭐🌙⭐🌙⭐🌙⭐🌙'
    >>> box = DEFAULT.get_bounds(twelve.model_dump()).max_point
    >>> f"{box.x:g} by {box.y:g}"
    '132 by 98'

`badges` holds the cells changed by hand, each at its place, and null where a cell is
the grid's own. A wink in the third cell stays a wink when the emoji change:

    >>> wink = {"kind": "face", "face": "wink", "diameter": 30, "stroke": 2, "thickness": 3}
    >>> moons = Params(columns=2, rows=2, emoji="🌙", badges=[None, None, wink])
    >>> [cell.emoji if cell.kind == "emoji" else cell.face for cell in moons.cells()]
    ['🌙', '🌙', 'wink', '🌙']

A set holds 24 badges at most, so a grid of more cells is refused in words:

    >>> Params(columns=5, rows=5)
    Traceback (most recent call last):
    ...
    pydantic_core._pydantic_core.ValidationError: 1 validation error for Params
      Value error, 25 cells: a set holds 24 at most, as columns by rows [type=value_error, input_value={'columns': 5, 'rows': 5}, input_type=dict]
        For further information visit https://errors.pydantic.dev/2.12/v/value_error

At the command line the grid is three numbers:

```bash
uv run apothecary parts problems badge_set -p columns=4 -p rows=3 -p 'emoji=⭐ 🌙'
```

## A batch, arranged here

A batch is arranged by the part: it lays its badges out and is one file of separate
solids, which a printer is given whole. Each badge stands by its middle in the set's own
frame, the box round them all:

    >>> batch = made_of(Params(made="batch"))
    >>> batch.stands()
    [(15.0, 15.0), (49.0, 15.0), (83.0, 15.0)]

Every badge has its own numbers. Here a wink 40 mm across stands beside a star, in a grid
two wide with a third badge below:

    >>> three = [
    ...     {"kind": "face", "face": "wink", "diameter": 40, "stroke": 3, "thickness": 3, "depth": 1},
    ...     {"kind": "emoji", "emoji": "⭐", "diameter": 30, "thickness": 3, "depth": 1},
    ...     {"kind": "emoji", "emoji": "🚀", "diameter": 30, "thickness": 3, "depth": 1},
    ... ]
    >>> grid = made_of(Params(badges=three, lay="grid", columns=2))
    >>> grid.stands()
    [(20.0, 54.0), (59.0, 54.0), (20.0, 15.0)]

## Moved and turned by hand

A set is arranged by hand as well as by rule. Each badge has an `at`, which moves it
from where the layout puts it, and a `turn` about its own middle. The star nudged down
and the rocket turned a quarter:

    >>> three[1]["at"] = [0, -6]
    >>> three[2]["turn"] = 90
    >>> made_of(Params(badges=three, lay="grid", columns=2)).stands()
    [(20.0, 54.0), (59.0, 48.0), (20.0, 15.0)]

`lay` `placed` lays nothing out: each badge stands where its `at` says.

## What the Set window reads

In the page the Set window composes the list, and the Badge window the one badge or
mark chosen in it. The Set window knows no badge. The part says that it is a set, and
where each item stands in the part's own frame, which `GET /parts/badge_set/set`
serves:

    >>> DEFAULT.is_a_set
    True
    >>> said = DEFAULT.set_of({})
    >>> said["field"], said["item"], said["layout"], said["box"]
    ('badges', 'badge', ['made', 'lay', 'columns', 'rows', 'emoji', 'fill', 'gap'], [98.0, 30.0])
    >>> for item in said["items"]:
    ...     print(item["index"] + 1, item["label"], item["min"], item["max"])
    1 😀 [0.0, 0.0] [30.0, 30.0]
    2 🤖 [34.0, 0.0] [64.0, 30.0]
    3 🚀 [68.0, 0.0] [98.0, 30.0]

A move in the window is the item's `at` and a turn its `turn`, staged at the item's
place in the list alone. The robot moved up by 6 mm stands 6 mm higher, and the set's box grows to
hold it:

    >>> moved = [None, {**said["items"][1]["given"], "at": [0, 6]}]
    >>> after = DEFAULT.set_of({"badges": moved})
    >>> after["items"][1]["min"], after["items"][1]["max"], after["box"]
    ([34.0, 6.0], [64.0, 36.0], [98.0, 36.0])

One plate's items are its marks:

    >>> plate = DEFAULT.set_of({"made": "plate"})
    >>> plate["item"], [item["label"] for item in plate["items"]]
    ('mark', ['🚀', 'GO', '😀'])

## A ring round a middle word

`lay` `ring` stands the items round a circle, the first in the middle where `centre`
says so. On one plate, two fields make the marks: `centre_word` in the middle, and round
it `ring_word`'s letters or emoji, one mark each. `ring_of` `word` puts the ring word
round whole, `ring_count` times. The middle word keeps its spaces, and the ring word's
emoji may be written together or apart. The preset `ring` is the example, LOVE round
HOME on a round plate 100 mm across, HOME 12 mm high, its edge rounded over:

    >>> ring = DEFAULT.preset("ring")
    >>> ring["ring_word"], ring["centre_word"], ring["lay"]
    ('LOVE', 'HOME', 'ring')
    >>> for mark in made_of(Params(**ring)).marks:
    ...     print(mark.text, [round(v, 1) for v in mark.at], round(mark.turn))
    HOME [0.0, 0.0] 0
    L [0.0, 40.1] 0
    O [40.1, 0.0] 270
    V [0.0, -40.1] 180
    E [-40.1, 0.0] 90

The first round the ring stands at `ring_start`, 90 degrees being the top, and the rest
follow clockwise. `ring_face` `outward` turns each so its top points away from the
middle. `ring_radius` 0 stands the ring in from a round plate's rim by `gap`, or as close
in as holds the marks `gap` apart and clear of the middle, whichever is further out.

Each mark the words make is an item of its own, changed by itself in the Set and Badge
windows. `marks` then holds only the marks changed by hand, each at its place. Here
the O is a star drawn from an SVG path, a mark of kind `path`:

    >>> star = {"kind": "path", "size": 12}
    >>> said = DEFAULT.set_of({**ring, "marks": [None, None, star]})
    >>> [(item["label"], item["held"]) for item in said["items"]]
    [('HOME', False), ('L', False), ('✎', True), ('V', False), ('E', False)]

`marks_are` `raised` stands the marks up from the plate, `depth` high, in place of
engraving them. The printer makes it, and the router refuses it:

    >>> DEFAULT.get_bounds({**ring, "marks_are": "raised"}).max_point.z
    5.2

At the command line each word is a value of its own:

```bash
uv run apothecary parts problems badge_set@ring -p 'ring_word=🌍' -p 'centre_word=PLANET EARTH' -p ring_of=word -p ring_count=8
```

## A row of wreaths

`made` `plates` is a batch whose cells are plates, each laid out round a ring as one
plate is. The ring's emoji are the set's `ring_word`, the same on every plate, and each
plate's middle word is its own, from `centres`. The preset `wreaths` is a row of four:

    >>> row = made_of(Params(**DEFAULT.preset("wreaths")))
    >>> [stood.badge.marks[0].text for stood in row.badges]
    ['ONE', 'TWO', 'THREE', 'FOUR']
    >>> "".join(mark.emoji for mark in row.badges[0].badge.marks[1:])
    '⭐🌙⭐🌙⭐🌙'

The router cuts the row from one piece of flat stock, each plate's own cuts where it
stands, then each plate round:

    >>> cuts = DEFAULT.cuts(DEFAULT.preset("wreaths"))
    >>> cuts.stock.x, cuts.stock.y
    (354.0, 96.0)

## Its edge

`edge` rounds one plate's top edge over, or domes its top, `edge_size` mm. The router
cuts it from the stock's top in stairs with the flat end mill (`edge_cut` `stairs`,
each `edge_step` high), or in passes half as high with a ball-nose bit (`ball`). A
dome's stock is as thick as its top:

    >>> domed = DEFAULT.cuts({**DEFAULT.preset("ring"), "edge": "domed", "edge_size": 2, "tool": 1})
    >>> domed.stock.thickness, domed.tool.label
    (6.0, '1 mm two-flute end mill')

## As a site

The site `badges` holds the set as its one piece, drawn whole. Its grid is the piece's
numbers, kept there by ⇩ Keep here, and its cells are no pieces of their own:

    >>> from apothecary import sites
    >>> badges = sites.store.programmed("badges")
    >>> badges.name, [(piece.name, piece.part_ref, piece.children) for piece in badges.children]
    ('Badges', [('set', 'badge_set', [])])

## Joined

Joined by tabs, a thin tab stands between each badge and the next, a millimetre into
each plate. `pairs` names the badges joined where the layout's neighbours are not what
is wanted:

    >>> tabs = made_of(Params(made="joined"))
    >>> (tabs.joins(), tabs.tab_width, tabs.tab_thickness)
    ([(0, 1), (1, 2)], 2.0, 0.6)
    >>> made_of(Params(made="joined", pairs="1-3")).joins()
    [(0, 2)]

The other three joins are choices of the same field. Bars are as thick as the plates,
plates that overlap have nothing between them, and a runner is a strip with a stub up to
each badge:

    >>> for join in ("bars", "overlap", "runner"):
    ...     piece = made_of(Params(made="joined", join=join))
    ...     print(join, "|", len(piece.joining()), "joined |", len(piece.edge().shapes()), "edge")
    bars | 2 joined | 1 edge
    overlap | 0 joined | 1 edge
    runner | 1 joined | 1 edge

## What is wrong with it as drawn

A set is drawn as asked, and what is wrong with it is said, as a badge's problems are.
A batch with no gap has plates that touch:

    >>> for problem in DEFAULT.problems({"made": "batch", "gap": 0}):
    ...     if problem.machine is None:
    ...         print(problem.kind, "|", problem.says, "|", ", ".join(problem.fields))
    touching | badges 1 and 2 touch: separate badges are one piece where they meet, and its mesh is not closed there | gap, badges
    touching | badges 2 and 3 touch: separate badges are one piece where they meet, and its mesh is not closed there | gap, badges

A set larger than the bed it is made on is said where the bed's size is handed in, here
eight badges in a row for a bed 220 mm square:

    >>> [p.says for p in DEFAULT.problems({"columns": 8}, bed=(220, 220)) if p.kind == "off_bed"]
    ['the set is 268 by 30 mm, larger than the 220 by 220 mm it is made on']

`apothecary parts problems badge_set --bed 220,220` says the same, and `GET
/parts/badge_set/problems?bed=220,220` serves it.

## On the router

The set is cut from one piece of stock: each badge's own engraving where it stands,
then what is cut round. A batch has each badge cut round. Joined by tabs and held as
drawn, each plate is cut round by arcs, through between the tabs and stopping at the
tab's top over each:

    >>> from collections import Counter
    >>> from apothecary.cam import toolpath
    >>> cuts = DEFAULT.cuts({"made": "joined"})
    >>> (cuts.stock.x, cuts.stock.y, cuts.stock.thickness, cuts.tool.diameter)
    (114.0, 46.0, 3.0, 3.0)
    >>> arcs = [op for op in cuts.operations if op.points[0] != op.points[-1]]
    >>> sorted(Counter(round(op.depth, 1) for op in arcs).items())
    [(2.4, 4), (3.5, 4)]
    >>> toolpath.write(cuts, "badge_set").messages
    []

Held by a skin, each plate is cut round down to it and the join is not cut. That is
the field `hold`:

    >>> skin = DEFAULT.cuts({"made": "joined", "hold": "skin", "skin": 0.3})
    >>> [(type(op).__name__, round(op.depth, 1)) for op in skin.operations[-3:]]
    [('Disc', 2.7), ('Disc', 2.7), ('Disc', 2.7)]

One plate's word is cut along its letters' outlines, each a closed groove, as an
emoji's lines are. A badge's word alone, the single badge's, is printed and not cut:

    >>> from apothecary.cam.models import Groove
    >>> grooves = [op for op in DEFAULT.cuts({"made": "plate"}).operations if isinstance(op, Groove)]
    >>> all(op.points[0] == op.points[-1] for op in grooves)
    True

This page does not show the set drawn. OpenSCAD draws it from the SCAD the part
generates: `tests/test_badge_renders.py` renders each way of making it and reads each
mesh, under `--slow`. A joined piece's cut is untried on the machine.
