# 62 — The universe from its middle

Written by `tests/e2e/test_the_sphere.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

Apothecary, the universe, is the inside of a sphere, and the viewer stands at its middle. Every other site is a continent with its parts round it. Every other part stands on its kind's shelf. Nothing here moves the viewer: the sphere is pulled round, and what is chosen comes nearer. [docs/viewer.md](../docs/viewer.md#apothecary-is-the-universe) is the reference.

**Runtime-bound.** It drives a real browser against a real server of its own, on the universe as the code has it. Nothing is kept on the server.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. The universe opens facing its largest continent

The garage is a site, so it is a continent with land under it. The garage's piece stands in the middle and the parts the garage holds stand round it, each drawn as far across as the others. The continent ahead has its parts named.

![The universe opens facing its largest continent](screenshots/62-01-the-universe-opens-facing-its-largest-continent.png)

## 2. A part chosen comes to the viewer

Choose fifel's row in Site. The view turns to face fifel and its shelf, Things, comes near enough to fill the view. The chosen part is drawn in the one colour, and every other part stays neutral.

![A part chosen comes to the viewer](screenshots/62-02-a-part-chosen-comes-to-the-viewer.png)

## 3. Let go, the shelf goes back

Press Escape. The shelf goes back as far as it was. The view keeps facing where it faced.

![Let go, the shelf goes back](screenshots/62-03-let-go-the-shelf-goes-back.png)

## 4. A drag pulls the sphere round

Drag in the world. The sphere follows the pointer round the viewer, with no up to keep. Every continent in view wears its name.

![A drag pulls the sphere round](screenshots/62-04-a-drag-pulls-the-sphere-round.png)

## 5. A chosen part's lines are bright

Choose ender3's row in Site. The garage comes back to the viewer. ender3 is built from creality_v422, which stands beside it, and the line between the two is drawn bright. Every other line stays faint.

![A chosen part's lines are bright](screenshots/62-05-a-chosen-part-s-lines-are-bright.png)

## What this page does not show

- **A part in two sites.** No part of the universe as it stands is in two, so no Stands in line is drawn. `tests/test_sphere_drawn.py` holds one.
- **A touch screen.** The pointer here is a mouse.
- **What changes on every run.** Moments are blanked in the pictures.

Run it yourself:

```sh
uv run pytest tests/e2e/test_the_sphere.py --start-server   # this page alone
uv run apothecary test all                                  # with every browser test
```
