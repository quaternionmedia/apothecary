# 38 — A whiteboard's corners

Written by `tests/e2e/test_marks_window.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

A photograph pinned at a whiteboard is squared to it from the whiteboard's four corners, found on the photograph. The Marks window shows the corners as handles. Dragging or nudging a corner squares the photograph again. [docs/pictures.md](../docs/pictures.md#pinned-at-a-whiteboard) is the reference.

**Runtime-bound.** It drives a real browser against a real server of its own. The test draws a photograph of a whiteboard taken from one side. The picture is pinned at the garage's whiteboard and searched by the outline finder.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. ⊞ Windows › Marks: the photograph it was squared from, its corners found

Choose Marks in the header's ⊞ Windows. The window shows the photograph pinned at the whiteboard, as taken from one side. The whiteboard's four corners, found on it, are handles.

![⊞ Windows › Marks: the photograph it was squared from, its corners found](screenshots/38-01-windows-marks-the-photograph-it-was-squared-from-i.png)

```
found; drag a corner the finder got wrong, or nudge it with the arrow keys and Enter
```

## 2. A corner nudged and set: squared again with it

Focus the top-right corner, press the left arrow five times, then press Enter. The whiteboard is squared again with the corners as placed, and its shapes are found again. Marks says the corners were placed by you.

![A corner nudged and set: squared again with it](screenshots/38-02-a-corner-nudged-and-set-squared-again-with-it.png)

```
the whiteboard squared again with your corners: 3 shapes found in it
```

## What this page does not show

- **A corner dragged.** The corner here is nudged with the arrow keys. A drag sets it the same way, on release.
- **What changes on every run.** Moments are blanked in the pictures.

Run it yourself:

```sh
uv run pytest tests/e2e/test_marks_window.py --start-server   # this page alone
uv run apothecary test all                                    # with every browser test
```
