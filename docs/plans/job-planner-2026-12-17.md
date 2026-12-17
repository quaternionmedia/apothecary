# A job of many pieces, planned before it is made: a plan

*A plan, dated. Built: slice 1, a plan read ([planner.md](../planner.md)). Built beside it: tiles, one part cut several times
on one piece of stock ([cam.md](../cam.md#tiles)), and a set of badges laid out a gap
apart ([the badges plan](badges-2026-12-17.md)). Decided: the answers under
[Decided](#decided).*

## What this plans

A job makes one part. It is one kept file, sent to one machine, and it makes one piece
or a grid of one part's tiles. Making a dozen things of several sizes is a dozen jobs,
and everything between them is worked out by hand: which pieces share a sheet, which
file is cut first, when the bit is changed, whether the filament will last.

This plans a **plan**: one job of many pieces of several parts, on a router and a
printer, worked out before anything is made. A plan says what goes on which sheet and
which plate, the order the files are made in, the bit, nozzle and filament each needs,
the changes made by hand between them, and the material used and left.

A plan starts nothing. Each of its files is started as a job is today.

## The job it plans

The worked example is a job of emoji ornaments. Each ornament is the part `badge` with
`kind` emoji and a hole to hang it by. The job asks for a dozen of them, of several
emoji, in three of the badge's sizes. Half are cut from sheet on the router and half are
printed.

The example is small and it is not easy. `sized` in `apothecary/projects/parts/badge.py`
gives each size its own bit, its own thickness and its own margin of stock. So three
sizes are up to three bits and three thicknesses of sheet. The tiles row refuses tiles
that differ in either. Every page and test of every slice plans this one job.

## What is there to build on

| | |
|---|---|
| A job | `Operation`, `Job` and their store (`apothecary/jobs.py`). A job is begun by `start_print` in `apothecary/firmware/devices.py`, and what a machine would refuse is in `apothecary/firmware/can.py` |
| A part planned for a machine | `MachinePlan`: one part and one file for one machine of a site (`apothecary/machine_plans.py`). `makers_of` in `apothecary/api.py` says which machines of a site make a piece |
| A part's cuts | `Cuts`: one piece of stock, one tool, feeds and operations in the order they are made (`apothecary/cam/models.py`) |
| A file's length | `toolpath.write` returns a `Toolpath` with `length_mm`, `rapid_mm` and `time_s` (`apothecary/cam/toolpath.py`). The travel between cuts is already counted |
| Several pieces on one stock | `tiles.tiled`: a grid, each column as wide as its widest tile, one tool and one thickness (`apothecary/cam/tiles.py`) |
| The bit fitted | `service.fitted_to` holds a part's cuts to the bit on the router (`apothecary/cam/service.py`). `measured.applied` is the allowance kept for that bit (`apothecary/cam/measured.py`) |
| An outline | `Ink`: closed lines joined, set in or out, measured and compared (`apothecary/badges/ink.py`) |
| Badges laid out | `BadgeSet`: a row, a grid or places, a gap, and `problems` that say `touching`, `too_close` and `off_bed` (`apothecary/badges/sets.py`) |
| What is changed by hand | `apothecary/switching.py`: a machine's slots, filament and plate, the setups kept for it, and `set_up`. The tools kept at a site are in `apothecary/rack.py` |
| A slice | `slice_into` slices one part to one file (`apothecary/slicer/service.py`). Its `Estimate` has the filament in millimetres and grams (`apothecary/slicer/models.py`) |
| A printer's plate | `print_area.area`: the part of the bed a print may use (`apothecary/slicer/print_area.py`). The filament loaded is in `apothecary/slicer/filaments.py` |
| Pieces made | A drawer for each piece made, by variant (`apothecary/cabinet.py`) |

Not there:

- A sheet, a material, an offcut or a spool. A part's `cuts` names its own blank, and a
  printer keeps the profile loaded and not how much is left.
- A second tool in one file, and tabs on an outline. [cam.md](../cam.md#not-built) lists
  both.
- Any placing of pieces but the grid, and any order of cuts but the order declared.
- More than one part in a slice.

## Decided

1. **The job it plans is emoji ornaments.** The planner is general. The ornament job is
   its worked example, on every page and in every test.
2. **Material is named on the job.** A plan lists the sheets and the filament it may
   use. Nothing is kept between jobs yet. The model is shaped so that stock kept for a
   site can feed a plan in a later slice.
3. **A plan is optimised four ways.** Pieces are nested onto sheets. A file's cuts are
   ordered. Files are grouped by bit and setup. Printed pieces fill plates.
4. **The plan is read before anything is built.** This document is the first draft.

## How it goes

### The plan

A plan is data, kept by the server and never in source.

- **Pieces.** Each names a part, a variant or numbers, how many, and what makes it: the
  router, a printer, or either.
- **Stock.** Sheets, each with a size, a thickness, a material, how many, and whether it
  has a grain. Filament, each with a profile and the grams there are.
- **Machines.** A site's machines, or sizes named on the plan so it can be worked out
  with no site.

### Nesting onto sheets

Each piece has an outline. A badge's is its plate, as `Ink`. Any other part's is its
bounds. The outline is set out by half the bit and a gap, and the pieces are placed on
the fewest sheets of their thickness. A piece is turned where the sheet has no grain and
the part allows it.

The plan says the share of each sheet used. It says each offcut left as a rectangle,
since a rectangle is what a later job can use.

Two ways to place are compared in [Open](#open-for-the-slice-that-reaches-it): rows of
bounds, and outline against outline.

### The order of cuts

A planned file's cuts are ordered by three rules. A piece's inner cuts are made before
the piece is cut free. Small pieces are cut free before large ones, while the sheet
still holds them well. The next cut is the nearest one left.

`Toolpath.rapid_mm` measures it. The command prints the travel in the order declared
and in the order planned, so the saving is a number read and not one claimed.

### Bit and setup

A file holds one bit. A plan groups its files so that each bit is fitted once, each
sheet is clamped once, and each nozzle, filament and plate is changed once. Between two
files the plan lists the changes made by hand, each a step of `switching.py`.

A bit the plan needs that is not on the rack is a problem the plan says.

### Plates and filament

Printed pieces are grouped by filament and nozzle. Each group is arranged on the fewest
plates inside `print_area.area`, a gap apart, as a batch of badges is arranged. One file
is sliced for each plate.

The filament each plate uses is its slice's `Estimate`. The plan sums it against the
grams the job names and says when it falls short.

### What a plan says

A plan is read top to bottom as the job will go:

1. The sheets, each with its pieces drawn in place.
2. The files in order, each with its machine, its bit or nozzle, and its time.
3. The changes made by hand between them.
4. The material used and left.
5. The problems.

A problem is said and the plan is still made, as a badge's problems are. The problems
are a piece that fits no sheet, pieces left over when the sheets are full, filament
short, a bit not on the rack, and every problem a piece's own part says.

## Slices

Each is a short stack of its own, in the order given, with a walkthrough page that
plans the ornament job.

1. **The plan.** The model, the ornament job as an example, and a command that reads a
   plan and says what it holds. No page file.
2. **Nesting.** Pieces onto sheets, the share used and the offcuts.
3. **A sheet's file.** One file for each sheet and bit, its cuts ordered.
4. **Bit and setup.** The files grouped, and the changes by hand between them.
5. **Plates.** Printed pieces onto plates, and filament.
6. **Stock kept.** Sheets, offcuts and spools kept for a site. A plan draws from them
   and a finished job writes back what is left.
7. **The Plan window.** A plan read and changed in the page, and its pieces drawn on
   their sheets in the world.

Slices 2 and 5 stand on the badges lane's set. Slice 4 stands on `switching.py`. Slice 7
is the first to touch a page file.

## Open, for the slice that reaches it

Each is laid out with its costs and asked, not settled in passing.

- **How pieces are placed.** Rows of bounds are simple to build and to test, and waste
  the corners round every round ornament. Outline against outline is tighter. It is
  slower, it has more to test, and it needs the outline of every part and not a badge's
  alone.
- **A set of badges.** The planner places each badge of a set itself, or it takes a set
  as one piece laid out by its part.
- **The hold on a nested sheet.** Tabs, or a skin left under every piece. The badges
  plan has the same question open for a joined piece.
- **Turning a piece.** A sheet's grain forbids it. Whether an engraved face does is the
  part's to say, and no part says it yet.
- **A dependency for packing**, or none.
- **Where a plan is kept.** The state folder's `plans/` holds a machine's plan already.
- **A piece larger than the table.** How a plan's files meet the several files of one
  piece in [split cuts](split-cuts-2026-12-13.md).

## What this is not

- A queue that starts machines one after another.
- A schedule across days, or across people.
- What a job costs.
- A second tool in one file.
