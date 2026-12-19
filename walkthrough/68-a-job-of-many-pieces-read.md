# 68 — A job of many pieces, read

**Hermetic.** Nothing here opens a port or a browser. This page is run by `uv run
pytest` (the quick loop) and by `apothecary test run`, as a doctest: every value shown is
the value the run computed, and a run that computes another fails here.

A job makes one part. A **plan** is one job of many pieces of several parts, worked out
before anything is made ([docs/planner.md](../docs/planner.md)). This page reads a plan:
what its pieces are as their parts answer for them, what they need, and what is wrong
before anything is placed. It then lays the cut pieces on their sheets and writes a
toolpath for each sheet. Nothing is started here. [The plan](../governance/qm/project/plans/job-planner-2026-12-17.md) has the
slices that do.

## The ornament job

The worked example is a job of emoji ornaments. Each is the part `badge` with an emoji
and a hole to hang it by, two of each of six:

    >>> from apothecary.planner import ornaments, held, lines
    >>> plan = ornaments()
    >>> [(p.name, p.count, p.made) for p in plan.pieces]  # doctest: +NORMALIZE_WHITESPACE
    [('🎄 small', 2, 'cut'), ('⭐ medium', 2, 'cut'), ('🔔 large', 2, 'cut'),
     ('🎁 small', 2, 'printed'), ('⛄ medium', 2, 'printed'), ('🎅 large', 2, 'printed')]

A piece carries its part's own numbers, and nothing else. The badge gives each size an
end mill, a thickness and a hanging hole to go with it:

    >>> tree = plan.pieces[0].params
    >>> [(name, tree[name]) for name in ("emoji", "diameter", "tool", "thickness", "hang_hole")]
    [('emoji', '🎄'), ('diameter', 20.0), ('tool', 2.0), ('thickness', 2.0), ('hang_hole', 2.0)]

The plan names its own stock and machines. Nothing is kept between plans yet:

    >>> [(s.x, s.y, s.thickness, s.material, s.grain) for s in plan.stock.sheets]  # doctest: +NORMALIZE_WHITESPACE
    [(300.0, 200.0, 2.0, 'birch plywood', 'x'), (300.0, 200.0, 3.0, 'birch plywood', 'x'),
     (300.0, 200.0, 6.0, 'birch plywood', 'x')]
    >>> [(f.profile, f.grams) for f in plan.stock.filament]
    [('PLA', 250.0)]
    >>> [(m.name, m.kind, m.x, m.y) for m in plan.machines]
    [('cnc_router', 'router', 400.0, 600.0), ('printer_1', 'printer', 220.0, 220.0)]

## What it holds

`held` stands each piece at its numbers and asks its part. A dozen pieces, half cut:

    >>> found = held(plan)
    >>> (found.count, found.cut, found.printed)
    (12, 6, 6)

Three sizes are three end mills and three thicknesses of sheet. The tiles row, which
cuts one part several times, refuses tiles that differ in either
([docs/cam.md](../docs/cam.md#tiles)). That is why this job needs a plan:

    >>> found.bits
    [6.0, 3.0, 2.0]
    >>> [(row.thickness, row.pieces, row.sheets) for row in found.thicknesses]
    [(2.0, 2, 1), (3.0, 2, 1), (6.0, 2, 1)]

In words, as `apothecary plan read` prints it:

    >>> print("\n".join(lines(found, plan)[:7]))
    ornaments: 12 pieces, 6 cut and 6 printed
      2 x 🎄 small, a badge 20 by 20 by 2 mm: cut with a 2 mm end mill from 2 mm sheet
      2 x ⭐ medium, a badge 40 by 40 by 3 mm: cut with a 3 mm end mill from 3 mm sheet
      2 x 🔔 large, a badge 80 by 80 by 6 mm: cut with a 6 mm end mill from 6 mm sheet
      2 x 🎁 small, a badge 20 by 20 by 2 mm: printed
      2 x ⛄ medium, a badge 40 by 40 by 3 mm: printed
      2 x 🎅 large, a badge 80 by 80 by 6 mm: printed

## What is wrong with it

A plan with problems is still read. Each problem is said, with the piece it is about by
its place in the plan.

The ornament job has every sheet and machine it needs. What is wrong with it is what
the badge says of three of its pieces: an emoji has lines finer than the end mill that
cuts it. That is the router's problem alone, so the printed ornaments say nothing:

    >>> [(p.kind, p.of_the_part, p.piece) for p in found.problems]
    [('of_the_part', 'too_fine', 0), ('of_the_part', 'too_fine', 1), ('of_the_part', 'too_fine', 2)]
    >>> found.problems[1].says
    '⭐ medium: the emoji is finer than the 3 mm tool that cuts it in 1 place'

Take the 6 mm sheet away, and the bell has nothing to be cut from:

    >>> from apothecary.planner import Plan
    >>> short = Plan.model_validate(plan.model_dump())
    >>> short.stock.sheets = short.stock.sheets[:2]
    >>> without = held(short)
    >>> [(p.kind, p.piece, p.says) for p in without.problems if p.kind != "of_the_part"]
    [('no_sheet', 2, '🔔 large: no sheet is 6 mm thick')]
    >>> (without.cut, without.pieces[2].ways)
    (4, [])

Ask for more trees than the 2 mm sheet has room for by area alone, and that is said
before any is placed:

    >>> many = Plan.model_validate(plan.model_dump())
    >>> many.pieces[0].count = 200
    >>> [p.says for p in held(many).problems if p.kind == "sheets_short"]
    ['the 2 mm pieces cover more than the 2 mm sheet there is, before any is placed']

A piece made either way is made the ways that work. With no 2 mm sheet, a tree that
could be either is printed, and nothing is wrong with that:

    >>> either = Plan.model_validate(plan.model_dump())
    >>> either.pieces[0].made = "either"
    >>> either.stock.sheets = either.stock.sheets[1:]
    >>> read = held(either)
    >>> (read.pieces[0].ways, [p.kind for p in read.problems if p.piece == 0])
    (['printed'], [])

## Kept as JSON

A plan is data. The command writes the example as the JSON a plan is kept as, and reads
a file of it back:

    >>> import os, tempfile
    >>> from click.testing import CliRunner
    >>> from apothecary.cli.main import cli
    >>> written = CliRunner().invoke(cli, ["plan", "example"])
    >>> Plan.model_validate_json(written.output) == plan
    True
    >>> file = os.path.join(tempfile.mkdtemp(), "ornaments.json")
    >>> with open(file, "w", encoding="utf-8") as out:
    ...     _ = out.write(written.output)
    >>> print(CliRunner().invoke(cli, ["plan", "read", file]).output.splitlines()[0])
    ornaments: 12 pieces, 6 cut and 6 printed

## A plan written by hand

A plan needs little. Two of the router's coupons from one sheet of oak, on one router:

    >>> by_hand = Plan.model_validate_json("""
    ... {"name": "two coupons",
    ...  "pieces": [{"part": "router_coupon", "count": 2, "made": "cut"}],
    ...  "stock": {"sheets": [{"x": 300, "y": 200, "thickness": 10, "material": "oak"}]},
    ...  "machines": [{"name": "router", "kind": "router", "x": 400, "y": 600}]}
    ... """)
    >>> held(by_hand).problems
    []

What it leaves out is as a plan starts: no grain, one sheet, the piece called by its
part's name, and how pieces are laid and held.

    >>> (by_hand.stock.sheets[0].grain, by_hand.stock.sheets[0].count, held(by_hand).pieces[0].name)
    ('none', 1, 'router_coupon')
    >>> by_hand.lay
    Lay(gap=2.0, margin=5.0, hold='skin', skin=0.3, tabs=3, tab_width=4.0, tab_thickness=1.0)

A field that is not a plan's is refused by its name:

    >>> from pydantic import ValidationError
    >>> try:
    ...     Plan.model_validate_json('{"name": "x", "lay": {"hold": "glue"}}')
    ... except ValidationError as refused:
    ...     print(refused.errors()[0]["loc"])
    ('lay', 'hold')

## Nested onto sheets

`nest` lays the cut pieces on the sheets of their thickness. A piece's outline is what
its part's cuts cut it round: a badge's is a circle.

    >>> from apothecary.planner.nesting import nest
    >>> from apothecary.planner import nesting
    >>> found.pieces[0].outline
    Shape(round=True, x=20.0, y=20.0)
    >>> nested = nest(plan)
    >>> print("\n".join(nesting.lines(nested)[:5]))
    2 mm birch plywood, 300 by 200 mm, sheet 1: 2 pieces, 1% of it
      🎄 small at 17, 17
      🎄 small at 17, 43.056
      left: 271 by 200 mm from 29, 0
      left: 29 by 144.94 mm from 0, 55.06

The first tree's middle is 17 mm in from the sheet's front-left corner: half its 20 mm,
the 2 mm kerf its end mill cuts round it, and the plan's 5 mm margin. The second is a
tree, two kerfs and the plan's 2 mm gap farther back, and a hair more: a circle is laid
as a polygon that holds it, so two round pieces are never nearer than asked.

    >>> (plan.lay.gap, plan.lay.margin)
    (2.0, 5.0)
    >>> a, b = nested.sheets[0].placed
    >>> round(b.y - a.y - (20 + 2 + 2 + 2), 3)
    0.056

What is left of a sheet is said as rectangles no kerf reaches, since a rectangle is
what a later job can use.

Pieces are laid outline against outline. Sixty trees settle into one another's hollows,
and reach less far across the sheet than straight rows of them would:

    >>> sixty = Plan.model_validate(plan.model_dump())
    >>> sixty.pieces[0].count = 60
    >>> sheet = nest(sixty).sheets[0]
    >>> (len(sheet.placed), [(o.x0, o.x, o.y) for o in sheet.offcuts])
    (60, [(222.28, 77.72, 200.0)])
    >>> rows = nesting.lay(sixty, held(sixty), squares=True).sheets[0]
    >>> max(p.x + p.w / 2 + p.tool for p in rows.placed)
    237.0

Hollows are not always closer. On a sheet that holds an exact number of rows, rows hold
more, so the pieces are laid both ways and the closer laying is kept
([docs/planner.md](../docs/planner.md#nested-onto-sheets)).

Two hundred trees are more than the sheet holds. What has no room is left over, and
said:

    >>> many_nested = nest(many)
    >>> (len(many_nested.sheets[0].placed), [p.says for p in many_nested.problems])
    (84, ['🎄 small: 116 left over, with no room on a 2 mm sheet'])

The coupon is a rectangle, 120 by 80. The oak has no grain, so both are turned a
quarter, which reaches less far across the sheet:

    >>> [(p.x, p.y, p.turned, p.w, p.h) for p in nest(by_hand).sheets[0].placed]
    [(51.0, 71.0, True, 80.0, 120.0), (145.0, 71.0, True, 80.0, 120.0)]

`apothecary plan nest FILE` prints a nest, and with `--svg` draws it: each sheet with
its pieces, the kerf round each, and its offcuts.

    >>> picture = os.path.join(os.path.dirname(file), "ornaments.svg")
    >>> done = CliRunner().invoke(cli, ["plan", "nest", file, "--svg", picture])
    >>> done.output.splitlines()[1]
    '  🎄 small at 17, 17'
    >>> with open(picture, encoding="utf-8") as drawn:
    ...     drawn.read().count('class="piece"')
    6

## A file for each sheet

A file holds one end mill, so `files` writes one toolpath for each sheet and each end
mill its pieces name. Each piece's own cuts, as its part declares them, are moved to
where the piece lies:

    >>> from apothecary.planner import files as sheet_files
    >>> cut = sheet_files.files(plan)
    >>> [(f.name, f.pieces, f.tool) for f in cut.files]  # doctest: +NORMALIZE_WHITESPACE
    [('ornaments-2mm-sheet-1-1-2mm', 2, 2.0), ('ornaments-3mm-sheet-2-1-3mm', 2, 3.0),
     ('ornaments-6mm-sheet-3-1-6mm', 2, 6.0)]
    >>> print("\n".join(sheet_files.text(cut.files[0]).splitlines()[:3]))
    (apothecary toolpath: ornaments-2mm-sheet-1-1-2mm)
    (tool: 2 mm two-flute end mill, 2 mm, 2 flutes)
    (stock: 300 x 200 x 2 mm, zero at its front-left top corner)

What holds a piece in its sheet once it is cut round is the plan's to choose
(`lay.hold`). As it starts, a skin: the cut round stops 0.3 mm above the sheet's
underside.

    >>> (plan.lay.hold, plan.lay.skin)
    ('skin', 0.3)
    >>> [(op.kind, op.depth) for op in cut.files[0].cuts.operations[-2:]]
    [('disc', 1.7), ('disc', 1.7)]

With tabs, a piece is cut round as grooves along the tool's path: through, but for
three places where the tool rises and leaves a millimetre standing. A bell, from its
6 mm sheet:

    >>> tabbed = Plan.model_validate(plan.model_dump())
    >>> tabbed.lay.hold = "tabs"
    >>> [(op.kind, op.depth) for op in sheet_files.files(tabbed).files[2].cuts.operations[-6:]]  # doctest: +NORMALIZE_WHITESPACE
    [('groove', 5.0), ('groove', 6.5), ('groove', 5.0), ('groove', 6.5), ('groove', 5.0),
     ('groove', 6.5)]

`drawn` is the third: the piece is cut round as its own part draws it.

The cuts are in order. A piece's inner cuts are made before it is cut round, small
pieces are cut round before large ones, and the next cut is the nearest one left. The
toolpath itself measures the travel between cuts, in this order and in the order the
pieces were laid, so the saving is read and not claimed. For two dozen trees:

    >>> dozens = Plan.model_validate(plan.model_dump())
    >>> dozens.pieces[0].count = 24
    >>> trees = sheet_files.files(dozens).files[0]
    >>> (trees.pieces, round(trees.rapid_mm), round(trees.laid_rapid_mm))
    (24, 11679, 12782)

For the two bells there is nothing to gain, and the file says so:

    >>> print(sheet_files.lines(cut)[-1])
      travel between cuts 804 mm, 804 mm in the order laid

`apothecary plan files FILE --out DIR` writes each toolpath, and `--hold` takes
another hold than the plan's.

    >>> folder = os.path.join(os.path.dirname(file), "cut")
    >>> done = CliRunner().invoke(cli, ["plan", "files", file, "--hold", "tabs", "--out", folder])
    >>> done.output.splitlines()[0]
    'held by tabs'
    >>> sorted(os.listdir(folder))  # doctest: +NORMALIZE_WHITESPACE
    ['ornaments-2mm-sheet-1-1-2mm.gcode', 'ornaments-3mm-sheet-2-1-3mm.gcode',
     'ornaments-6mm-sheet-3-1-6mm.gcode']

## What this does not show

The files grouped by end mill and setup, and printed pieces on their plates: each is a
slice of [the plan](../governance/qm/project/plans/job-planner-2026-12-17.md) not built. A piece made
either way is not yet given to one machine, and is not placed on a sheet. A machine is
named on the plan by its size, and a site's own machines are not read. A file is not
fitted to a router's own end mill or its measured allowance, and none has been cut.
