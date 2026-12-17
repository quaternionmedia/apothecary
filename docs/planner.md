# A plan

A job makes one part. A **plan** is one job of many pieces of several parts, read before
anything is made. `apothecary/planner` holds it: `models.py` is a plan as data,
`reading.py` says what a plan holds and what is wrong with it, and `example.py` is the
worked example, a job of emoji ornaments.

[Walkthrough page 68](../walkthrough/68-a-job-of-many-pieces-read.md) reads the ornament
job. [The plan](plans/job-planner-2026-12-17.md) has what is built after this: pieces
placed on sheets, cuts ordered, files grouped by end mill and setup, and printed pieces
on plates.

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

A piece carries its part's own numbers. The plan adds none of its own to a part.

## What reading a plan says

`reading.held` stands each piece at its numbers and asks its part three things: its
size (`get_bounds`), its cuts (`cuts`) and what is wrong with it as drawn (`problems`).
From the cuts it takes the end mill and the thickness of stock they name.

It answers with:

- each piece: its size, the ways it can be made of those asked for, and for a cut piece
  its end mill and its thickness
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
| `no_way` | A piece made either way can be made neither way. What stops each way follows it |
| `of_the_part` | What the piece's own part says is wrong with it as drawn, with the part's name for it in `of_the_part`. A problem that is one machine's alone is said only where the piece is made on that machine |

A piece made `either` way is made the ways that work. What stops one way is said only
when no way works.

Every check here is one a plan fails whatever the placing. A plan that passes them all
may still not fit its sheets.

## At the command line

    uv run apothecary plan example > ornaments.json
    uv run apothecary plan read ornaments.json
    uv run apothecary plan read ornaments.json --json-out

`plan read` exits 0 whatever problems it lists. A file that is no plan is refused, with
the field that is wrong.

## Not built

- Pieces placed on sheets, a file's cuts ordered, files grouped by end mill and setup,
  printed pieces on plates, and stock kept for a site:
  [the plan](plans/job-planner-2026-12-17.md).
- A piece made either way given to one machine.
- A site's own machines read for a plan. A machine is named on the plan by its size.
- A plan kept by the server, and a window for one.
