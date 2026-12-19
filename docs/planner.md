# A plan

A job makes one part. A **plan** is one job of many pieces of several parts, read before
anything is made. `apothecary/planner` holds it: `models.py` is a plan as data,
`reading.py` says what a plan holds and what is wrong with it, and `example.py` is the
worked example, a job of emoji ornaments. `nesting.py` lays the cut pieces on their
sheets, `drawing.py` draws them there, and `files.py` writes a toolpath for each sheet.

[Walkthrough page 68](../walkthrough/68-a-job-of-many-pieces-read.md) reads the ornament
job, nests it and writes its files. [The plan](../governance/qm/project/plans/job-planner-2026-12-17.md) has what
is built after this: files grouped by end mill and setup, and printed pieces on plates.

A plan goes through three steps, each standing on the one before:

1. **Read.** Each piece as its part answers for it, and what is wrong before anything
   is placed.
2. **Nested.** The cut pieces laid on their sheets.
3. **Written.** A toolpath for each sheet and end mill.

Nothing is started. A file is a file until it is sent to a router as any other is.

## What a plan names

A plan is JSON. It is written by hand or by `apothecary plan example`, and nothing in it
is worked out.

| | |
|---|---|
| `name` | What the job is called |
| `pieces` | Each a `part`, a `preset` of the part and `params` over it, a `name` in the plan's own words, a `count`, and how it is `made`: `cut`, `printed` or `either` |
| `stock.sheets` | Each a size `x` by `y`, a `thickness`, a `material`, a `count`, and the axis its `grain` runs along: `none`, `x` or `y` |
| `stock.filament` | Each a `profile` and the `grams` there are |
| `machines` | Each a `name`, a `kind`, `router` or `printer`, and the size `x` by `y` of its table or bed |
| `lay` | How cut pieces are laid and held: the `gap` of sheet left between two cuts, the `margin` between a cut and a sheet's edge, and the `hold` with its numbers ([a file for each sheet](#a-file-for-each-sheet)) |

A piece carries its part's own numbers. The plan adds none of its own to a part.

Each field, and what it is where a plan leaves it out:

| Field | What it is | Left out |
|---|---|---|
| `name` | The job's name, which its files are named after | must be given |
| `pieces[].part` | A registered part's name | must be given |
| `pieces[].name` | What the piece is called in every line said of it | the part's name |
| `pieces[].preset` | One of the part's presets | none |
| `pieces[].params` | The part's own parameters, over the preset | the part's own |
| `pieces[].count` | How many are made | 1 |
| `pieces[].made` | `cut`, `printed` or `either` | `either` |
| `stock.sheets[].x`, `.y`, `.thickness` | The sheet's size, in millimetres | must be given |
| `stock.sheets[].material` | What it is, in words. Nothing is worked out from it | must be given |
| `stock.sheets[].count` | How many such sheets there are | 1 |
| `stock.sheets[].grain` | `none`, `x` or `y` | `none` |
| `stock.filament[].profile`, `.grams` | A filament and how much there is | must be given |
| `machines[].name`, `.kind`, `.x`, `.y` | A router's table or a printer's bed | must be given |
| `lay.gap` | Sheet left between two kerfs | 2 mm |
| `lay.margin` | Sheet left between a kerf and the sheet's edge | 5 mm |
| `lay.hold` | `skin`, `tabs` or `drawn` | `skin` |
| `lay.skin` | A skin's thickness | 0.3 mm |
| `lay.tabs`, `lay.tab_width`, `lay.tab_thickness` | How many tabs, how long, how high | 3, 4 mm, 1 mm |

Page 68 [writes a plan by hand](../walkthrough/68-a-job-of-many-pieces-read.md#a-plan-written-by-hand)
with only what must be given.

Where a way of making something has several that work, it is a field with a value it
starts at, as `hold` is. A plan is not asked which.

## What reading a plan says

`reading.held` stands each piece at its numbers and asks its part three things: its
size (`get_bounds`), its cuts (`cuts`) and what is wrong with it as drawn (`problems`).
From the cuts it takes the end mill and the thickness of stock they name.

It answers with:

- each piece: its size, the ways it can be made of those asked for, and for a cut piece
  its end mill, its thickness and its outline
- how many pieces there are, and how many are cut and printed. A piece that could still
  be either is in neither count
- the end mills the pieces name, the widest first
- for each thickness, the pieces cut from it and the sheets of it, with the area of each
- the problems

## What is wrong with a plan

A plan with problems is still read. Each problem has a `kind`, what is wrong in words
(`says`), and the `piece` it is about by its place in the plan.

| Kind | What is wrong |
|---|---|
| `no_part` | No part has the piece's name |
| `bad_numbers` | The part refuses the piece's preset or numbers |
| `not_cut` | The part declares no cuts, or refuses them at these numbers. The part's own words are said |
| `no_router`, `no_printer` | The plan names no machine of the kind that makes the piece |
| `off_table`, `off_bed` | The piece is larger than every router's table, or every printer's bed |
| `no_sheet` | No sheet is as thick as the piece's cuts name |
| `too_large` | The piece is larger than every sheet of its thickness. A piece is turned a quarter only on a sheet with no grain |
| `sheets_short` | The pieces of one thickness cover more than the sheets of it, by area alone |
| `no_filament` | A piece is printed and the plan names no filament |
| `left_over` | Nested: pieces no sheet of their thickness had room left for |
| `sheet_off_table` | A sheet's files: the sheet is larger than every router's table |
| `no_way` | A piece made either way can be made neither way. What stops each way follows it |
| `of_the_part` | What the piece's own part says is wrong with it as drawn, with the part's name for it in `of_the_part`. A problem that is one machine's alone is said only where the piece is made on that machine |

A piece made `either` way is made the ways that work. What stops one way is said only
when no way works.

Every check here is one a plan fails whatever the placing. A plan that passes them all
may still not fit its sheets.

## Nested onto sheets

`nesting.nest` lays a plan's cut pieces on its sheets.

A cut piece's **outline** is the last of its part's cuts that cuts it round: a circle
(`Disc`) or a rectangle (`Outline`). A part whose cuts cut nothing round is laid by its
size.

The end mill cuts a **kerf** its own width outside the outline. Two pieces are laid so
that the plan's `gap` of sheet stands between their kerfs, and every kerf stands the
plan's `margin` in from the sheet's edge.

Pieces are laid outline against outline:

1. The largest pieces are placed first, each on the first sheet of its thickness with
   room for it. A second sheet is opened only when the first is full.
2. A piece goes where it touches what is already laid, as far left as it goes and then
   as far forward.
3. Where it may stand is worked out from the two outlines. For two convex outlines, the
   places one cannot stand beside the other are the outline of their difference. So a
   round piece settles into the hollow between two others.
4. A piece is turned a quarter only on a sheet with no grain, and only when turned it
   reaches less far across.

A circle is laid as a polygon that holds it. Two round pieces are therefore a hair
farther apart than asked, and never nearer.

Settling into hollows is not always closer. On a sheet that holds an exact number of
rows, straight rows hold more. So the pieces are laid twice, by their outlines and by
the squares round them, and one laying is kept: the one that leaves fewer pieces over,
then uses fewer sheets, then reaches less far across them.

A nest says:

- each sheet a piece lies on, with each piece's middle from the sheet's front-left
  corner, and whether it is turned
- the share of the sheet its pieces cover
- the **offcuts**: the rectangle past the pieces' kerfs for the sheet's whole depth,
  and the rectangle behind them. An offcut under 20 mm either way is not said
- the sheets nothing lies on
- the pieces left over, each a `left_over` problem
- how many pieces are made either way, which are not placed

This is a way of placing that is quick and never wrong about spacing. It is not the
closest laying there is.

## A file for each sheet

`files.files` writes a toolpath for each sheet a piece lies on, one for each end mill
its pieces name, the widest first. A file holds one end mill, as every toolpath here
does ([cam.md](cam.md)).

Each piece's cuts are the ones its part declares, moved to where the piece lies and
turned with it. The file's stock is the sheet, its front-left top corner the work zero.
A file is fed no harder than the gentlest of its pieces asks.

### The hold

What holds a piece in its sheet once it is cut round is `lay.hold`:

| `hold` | The cut round | Its numbers |
|---|---|---|
| `skin` | Stops short of the sheet's underside. The skin is cut with a knife | `skin`, 0.3 mm as it starts, and never more than half the sheet |
| `tabs` | Goes through, but for a few places where the tool rises and sheet is left standing | `tabs`, three as it starts. `tab_width`, 4 mm. `tab_thickness`, 1 mm, and never more than half the sheet |
| `drawn` | As the piece's own part draws it: a badge leaves a small face a skin and cuts a large one through | none |

`skin` is the hold a plan starts with. It is the cut the toolpath already makes for a
badge, with its depth changed.

Tabs are grooves along the tool's path round the piece: one down to the tab's top over
each tab, and one through between two tabs. Over a tab the tool's middle goes the
tab's width and the tool's own. The tabs are spread evenly, and take no more than half
the way round a small piece.

### The order of the cuts

Three rules:

1. A piece's inner cuts are made before it is cut round.
2. Small pieces are cut round before large ones.
3. The next cut is the nearest one left.

More than one order keeps them. Every inner cut of the sheet can be made first, and
then each piece cut round. Or one piece can be finished before the next is started,
with its inner cuts nearest-first or as its part declares them. Each order is written
as a toolpath, and the one that travels least between cuts is kept.

The travel is the toolpath's own `rapid_mm`, which counts each lift and plunge with the
way across. A file says it twice: in the order kept, and in the order the pieces were
laid with each part's cuts as declared.

A file also says how far it cuts and how long it takes at the feeds written. A sheet
larger than every router's table is a `sheet_off_table` problem, and its file is still
written.

## What each answer carries

Each step answers with a model, which `--json-out` prints whole.

| Answer | Fields |
|---|---|
| A plan read (`Held`) | `name`, `pieces`, `count`, `cut`, `printed`, `bits`, `thicknesses`, `problems` |
| A piece read (`PieceRead`) | `name`, `part`, `count`, `made`, `ways`, its size `x` `y` `z`, and cut: `tool`, `thickness`, `outline` |
| An outline (`Shape`) | `round`, and `x` across, or `x` by `y` |
| A thickness (`Thickness`) | `thickness`, `pieces`, the area `needed`, `sheets`, the area `there` |
| A problem (`Problem`) | `kind`, `says`, `piece`, `of_the_part` |
| A nest (`Nest`) | `name`, `sheets`, `untouched`, `left_over`, `unsettled`, `problems` |
| A sheet nested (`Nested`) | `sheet`, its place in the plan's sheets, and `number`, which of its count. `x`, `y`, `thickness`, `material`, `placed`, `used`, `offcuts` |
| A piece placed (`Placed`) | `piece`, its place in the plan's pieces. `name`, its middle `x` `y`, `turned`, `round`, `w` by `h` as it lies, `tool` |
| An offcut (`Offcut`) | Its front-left corner `x0` `y0`, and `x` by `y` |
| Pieces left over (`LeftOver`) | `piece`, `name`, `count` |
| The files (`Files`) | `name`, `hold`, `files`, `problems` |
| A file (`SheetFile`) | `name`, `sheet`, `number`, `thickness`, `tool`, `pieces`, `cuts`, `length_mm`, `rapid_mm`, `time_s`, `laid_rapid_mm`, `messages` |

Every place is in millimetres from a sheet's front-left corner, which is the work zero
of its file. `sheet` and `piece` count from 0, as places in the plan's lists. `number`
counts from 1.

A file's `cuts` are `apothecary.cam.models.Cuts`, the same model a part declares, so a
plan's file is written and previewed as a part's is.

## From Python

Everything is in `apothecary.planner`, and page 68 calls each of these as it goes.

| Call | Answers |
|---|---|
| `ornaments()` | The worked example, a `Plan` |
| `Plan.model_validate_json(text)` | A plan from its JSON |
| `held(plan)` | The plan read |
| `reading.cuts_of(piece)` | The cuts a piece's part declares at the piece's numbers |
| `nesting.nest(plan)` | The plan nested. It reads the plan where it is given none read |
| `nesting.lay(plan, found, squares)` | One laying: by outlines, or by the squares round them |
| `drawing.svg(nested)` | The nest as an SVG |
| `files.files(plan)` | The plan's files. It nests the plan where it is given none nested |
| `files.text(file)` | A file as the lines a router is sent |
| `lines(found, plan)`, `nesting.lines(nested)`, `files.lines(found)` | Each answer in words, as the command prints it |

The planner is layer 3 of the package ([boundaries.md](boundaries.md#the-layers)). It
reads the parts registry and `apothecary.cam`, and nothing reads it but the command.

## Adding to it

- **A part a plan can cut.** Nothing is added here. A part that declares `cuts` is cut,
  and it is nested by the last `Disc` or `Outline` of them. A part with `get_bounds`
  has a size, and one with `problems` has them said
  ([parts-authoring.md](parts-authoring.md)).
- **A problem.** A name in `Kind` in `reading.py`, a row in the table above, and where
  it is found. `tests/test_planner.py` holds the page to the code.
- **A hold.** A value of `Lay.hold` in `models.py`, a branch of `held_round` in
  `files.py` that answers with the operations that cut a piece round, and a row in the
  table above.
- **A way of laying.** `nesting.lay` is one laying, and `nest` keeps the closest of
  those it tries by `_reach`. Another way is another laying tried there.
- **An order of cuts.** `files.orders` answers every order that keeps the rules, and
  the one that travels least is kept. Another order is another list there.
- **An outline that is not convex.** `no_fit` is right for convex outlines only. A
  hollow outline needs the general no-fit polygon, and `Shape` a list of points.

## At the command line

    uv run apothecary plan example > ornaments.json
    uv run apothecary plan read ornaments.json
    uv run apothecary plan read ornaments.json --json-out
    uv run apothecary plan nest ornaments.json
    uv run apothecary plan nest ornaments.json --svg ornaments.svg
    uv run apothecary plan files ornaments.json --out cut
    uv run apothecary plan files ornaments.json --hold tabs

`plan read`, `plan nest` and `plan files` exit 0 whatever problems they list. A file
that is no plan is refused, with the field that is wrong. `--svg` draws the sheets with their pieces,
the kerf round each, and the offcuts. `--out` writes each toolpath as `NAME.gcode`, and
`--hold` takes another hold than the plan's. Nothing is sent to a router.

## Not built

- Files grouped by end mill and setup, printed pieces on plates, and stock kept for a
  site: [the plan](../governance/qm/project/plans/job-planner-2026-12-17.md).
- A piece made either way given to one machine. It is not nested.
- An outline that is not convex, and a set of badges nested as one piece.
- A file fitted to a router: its fitted end mill, and the allowance measured for it
  ([cam.md](cam.md#measured-by-hand-fed-back)). A plan's file is written from the plan alone.
- A file kept by the server beside the Cut card's, and a file cut. A plan's files pass
  the check of the router's dialect (`grbl.check_gcode`). None has run on a router,
  simulated or real.
- A site's own machines read for a plan. A machine is named on the plan by its size.
- A plan kept by the server, and a window for one.
