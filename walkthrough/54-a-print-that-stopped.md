# 54 — A print that stopped

Written by `tests/e2e/test_a_print_that_stopped.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

A print of bed_shims on printer_1 is cancelled on its first layer, as a first layer that will not hold is cancelled. The piece's drawer opens by itself in Part › Feedback and says the layer the print stopped on. A fault is filed there, and the piece is tried again on a raft. Site's Jobs opens the Machine and the drawer together. The printer's first layer is kept 0.05 mm lower, and the piece is sliced with it. [docs/cabinet.md](../docs/cabinet.md) and [docs/slicer.md](../docs/slicer.md#a-printers-first-layer-offset) are the reference.

**Runtime-bound.** It drives a real browser against `apothecary serve --simulated`, started as the reader starts it. A script answers as OrcaSlicer's command line does. Each move of the file the script writes is followed by a dwell, so the print is seen running. The simulated printer prints, and the test cancels the print once a line of its first layer is sent.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. Cancelled on its first layer, its drawer open where it stopped

The print is cancelled once a line of its first layer is sent. Its end opens the piece's drawer in Part › Feedback. The drawer says the print was cancelled on layer 1 of the file's layers. It says how the piece was made, in the Print window's words: the part's own values, probe first, no skirt and no brim, as bed_shims declares. It says what the board said of its levelling as the print began: on, its probe's offset, the mesh's range and where the probe found the grid. It offers what to try. Raft slices the piece again. Probe first is greyed, because the piece was already made with it, as bed_shims declares. Brim is greyed, because bed_shims declares none. Feedback is maximised here from its stack, so the drawer is seen whole.

![Cancelled on its first layer, its drawer open where it stopped](screenshots/54-01-cancelled-on-its-first-layer-its-drawer-open-where.png)

## 2. Tried again on a raft

First layer, bad, is kept as a look and filed on the layer the print stopped on. Raft slices the piece again for printer_1 in its Print window. Its adhesion row is on a raft, and its levelling is the part's own, which bed_shims declares as probe first. ▶ Print is not pressed. Print is maximised here from its stack.

![Tried again on a raft](screenshots/54-02-tried-again-on-a-raft.png)

## 3. A job's row opens its Machine and its drawer

Site's Jobs lists the cancelled print. Its row selects printer_1, opens its Machine, and opens the piece's drawer in Part › Feedback beside it. That is the job's own drawer, chosen among bed_shims's pieces. The job's row in the Print window's own jobs opens the drawer too.

![A job's row opens its Machine and its drawer](screenshots/54-03-a-job-s-row-opens-its-machine-and-its-drawer.png)

## 4. The first layer kept lower

A first layer that did not hold, with its lines round and apart, means a nozzle too high over the bed. Choose 0.05 mm lower in the Print window's first layer row. The row keeps it as printer_1's first-layer offset as it is chosen, and Slice makes the piece again with it. Every slice made for printer_1 afterwards takes it as its z_offset, on top of the probe's own offset. A one-layer square, first_layer_square, says which way to go. Print is maximised here from its stack.

![The first layer kept lower](screenshots/54-04-the-first-layer-kept-lower.png)

## What this page does not show

- **Why a first layer does not hold.** A level bed, a clean bed and which way the nozzle's height is off are found at the bench, read on a one-layer square (`first_layer_square`). The page says where the print stopped, offers what to slice again with, and keeps the height chosen.
- **What changes on every run.** Moments are blanked in the pictures.

Run it yourself:

```sh
uv run pytest tests/e2e/test_a_print_that_stopped.py --start-server   # this page alone
uv run apothecary test all                                            # with every browser test
```
