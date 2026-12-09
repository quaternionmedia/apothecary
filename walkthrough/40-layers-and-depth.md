# 40 — Layers and depth

Written by `tests/e2e/test_layers.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

A click in the world selects the nearest thing under it. Where one piece stands in front of another, the click selects the one in front. The Layers window, beside the world, says which layers a click may select, which layers the world draws, and how many levels down a click reaches. [docs/viewer.md](../docs/viewer.md#layers) is the reference.

**Runtime-bound.** It drives a real browser against a real server of its own, on the garage as the code has it. The browser keeps what is chosen, as it keeps the reader's settings. Nothing is kept on the server.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. A click on the piece in front selects it

The Layers window is beside the world, with every layer shown and every layer but the walls selectable. The view is turned until one piece stands in front of another. A click there selects the piece in front.

![A click on the piece in front selects it](screenshots/40-01-a-click-on-the-piece-in-front-selects-it.png)

## 2. With its layer not selectable, the click selects what is behind

The layer's Selectable is ticked off and its Shown is still on. The piece in front is drawn as it was, and the same click selects the piece behind it.

![With its layer not selectable, the click selects what is behind](screenshots/40-02-with-its-layer-not-selectable-the-click-selects-wh.png)

## What this page does not show

- **Another browser.** The choice is this browser's own.
- **What changes on every run.** Moments are blanked in the pictures.

Run it yourself:

```sh
uv run pytest tests/e2e/test_layers.py --start-server   # this page alone
uv run apothecary test all                              # with every browser test
```
