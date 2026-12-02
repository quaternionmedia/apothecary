# 42 — Measuring in the world

Written by `tests/e2e/test_measure.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

Tick the Measure layer in the Layers window. The selection then reads its size along its own axes, each number with where it comes from. A click in the world drops a point to measure between and does not select. The click also reads the shape under it from the mesh drawn: a curved face reads a diameter and a flat face reads a wall. A reading is of the model and of the mesh drawn, not of a made part. [docs/viewer.md](../docs/viewer.md#layers) is the reference.

**Runtime-bound.** It drives a real browser against a real server of its own, on the universe as the code has it. A measurement is kept nowhere: Measure is off after a reload.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. The selection reads its size, with its source

Measure is ticked, and the calibration cube is selected from Site's rows and framed with `f`. A dimension line runs along each of the cube's own axes. Each length is labelled with where it comes from. The same words are text under the Layers window's rows.

![The selection reads its size, with its source](screenshots/42-01-the-selection-reads-its-size-with-its-source.png)

## 2. Two clicks read the distance between the points

Click two corners of the cube. Each click snaps to a vertex where one is near. The world draws the line between the points. The reading gives its straight length, and dx, dy and dz in the site's millimetres. Each point says whether it is a vertex or the surface.

![Two clicks read the distance between the points](screenshots/42-02-two-clicks-read-the-distance-between-the-points.png)

## 3. A click inside a bore reads its diameter, beside the declared socket

The dust port is stepped into and framed. Click the far side of its bore. A circle is fitted to the bore's facets and drawn round its axis at the click, with a labelled line across it. The reading under the Layers window's rows says it is a hole, what it was fitted to and how well. It also gives the socket the part declares on the same axis, and how far apart the two are. The status line says it in a line, and how to read the others.

![A click inside a bore reads its diameter, beside the declared socket](screenshots/42-03-a-click-inside-a-bore-reads-its-diameter-beside-th.png)

## 4. A click on a flat face reads the wall behind it

The router coupon, a plate, is stepped into and framed. Click its top. A line runs from the click through the plate to the face beneath, labelled with the wall's thickness. The reading under the Layers window's rows says the two faces are parallel.

![A click on a flat face reads the wall behind it](screenshots/42-04-a-click-on-a-flat-face-reads-the-wall-behind-it.png)

## What this page does not show

- **A made part.** A reading is of the model's declared bounds and of the mesh drawn. A printed part differs by what the printer does, and a printed hole is smaller than its mesh's.
- **What it cannot tell.** A steep cone, a sphere drawn as triangles and a face too small for the pointer get no number, and the reading says why (`test_a_face_that_cannot_decide_says_why_and_gives_no_number`).
- **What changes on every run.** Moments are blanked in the pictures.

Run it yourself:

```sh
uv run pytest tests/e2e/test_measure.py --start-server   # this page alone
uv run apothecary test all                               # with every browser test
```
