# 55 — A printed piece checked against its design

Written by `tests/e2e/test_a_piece_against_its_design.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

A part's dimensions are what calipers read of a piece of it. With the Measure layer shown, a selected piece shows its part's dimensions in the world. Click a dimension's label to bring up Part › Feedback on the piece, with the dimension's row ready for what calipers read. The reading is kept in the piece's drawer and checked against the design, in Feedback and on the dimension in the world. [docs/cabinet.md](../docs/cabinet.md#dimensions) is the reference.

**Runtime-bound.** It drives a real browser against a real server of its own. The slicer is a scripted OrcaSlicer. The footpedal is sliced for printer_1, and nothing is printed, armed or sent. The test types the readings into the page as the reader types them.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. A dimension clicked, read, and checked against its design

Measure is shown, and the footpedal is selected and framed. Its x is a dimension of the piece as sliced, and is marked on the part. Clicking x's label brings up Part › Feedback on the kept slice, with the caret in x's row. What calipers read is typed and kept with Enter. Feedback's row and the filed check say how far the reading is from the design, outside the default ± 0.20 mm. In the world, x's line and label take the page's colour for outside. The part is drawn as it rests, so its y and z are read in Feedback alone, as the reading under Layers says.

![A dimension clicked, read, and checked against its design](screenshots/55-01-a-dimension-clicked-read-and-checked-against-its-d.png)

## 2. Kept: the readings on the part after a reload

The page is reloaded, Measure is shown again and the footpedal is selected. x shows its reading from the piece's drawer, outside its tolerance. Clicking its label again says its designed size and its last reading. Feedback's rows say the same of the same drawer, with y read within.

![Kept: the readings on the part after a reload](screenshots/55-02-kept-the-readings-on-the-part-after-a-reload.png)

## What this page does not show

- **A part that names a plan.** The print coupon's dimensions are its plan's features, each drawn along the line its jaws close on. This page reads a box's dimensions (`tests/test_cabinet.py`, `tests/test_measure_world.py`).
- **A tolerance from the part or the printer.** The footpedal's print settings and printer_1's profile state none, so the default is used and said (`test_the_tolerance_is_the_part_s_else_the_printer_s_profile_s_else_a_default`).
- **What changes on every run.** Moments are blanked in the pictures.

Run it yourself:

```sh
uv run pytest tests/e2e/test_a_piece_against_its_design.py --start-server   # this page alone
uv run apothecary test all                                                  # with every browser test
```
