# 35 — The Models window

Written by `tests/e2e/test_models_window.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

The Models window asks image models through qmcp, and only when asked to. A shape is chosen on a picture's mat. The plain reader reads its colour off its pixels, beside each model's guess at its colour, material and label. Every guess is shown and used for nothing, and a typed answer comes ahead of any guess. [governance/qm/project/models-checklist.md](../governance/qm/project/models-checklist.md) walks the same paths by hand.

**Runtime-bound.** It drives a real browser against a real server of its own, with the simulated qmcp and its one model. The stated picture is pinned at the workbench, and its shapes are found. No model runs, and nothing reaches a network.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. ⊞ Windows › Models: qmcp answering, and no guess trusted

Choose Models under Pictures in the header's ⊞ Windows. The window opens beside the world. qmcp answers with its one model, and the plain reader and the model each have a switch, both on. Checking a model is not built, so the window says none of its guesses is trusted. Nothing is chosen yet.

![⊞ Windows › Models: qmcp answering, and no guess trusted](screenshots/35-01-windows-models-qmcp-answering-and-no-guess-trusted.png)

## 2. A shape clicked on the bench's mat is the one Models asks about

The view looks straight down on the workbench's mat. Click the coin. Models names it, its shape and the picture it is in, and offers Ask.

![A shape clicked on the bench's mat is the one Models asks about](screenshots/35-02-a-shape-clicked-on-the-bench-s-mat-is-the-one-mode.png)

```
Shape 1, a disc, in world_bench.png at workbench
```

## 3. Ask: the colour read off its pixels, and each guess not checked

Press Ask. The window lists a row for each property asked: colour, material, label. The colour's row holds what the plain reader read off the coin's pixels, with its swatch. Each row holds the model's guess, marked not checked.

![Ask: the colour read off its pixels, and each guess not checked](screenshots/35-03-ask-the-colour-read-off-its-pixels-and-each-guess-.png)

## 4. A person's word comes first, the model's guess struck through

Type lens cap in the label's row and press Enter. What was typed is the label now, and the model's guess is struck through, overruled by a person.

![A person's word comes first, the model's guess struck through](screenshots/35-04-a-person-s-word-comes-first-the-model-s-guess-stru.png)

## 5. The model switched off: its guesses leave every row

Switch the model off. Its guesses leave every row, and each row says a guess is not shown. What the plain reader read and what was typed stay.

![The model switched off: its guesses leave every row](screenshots/35-05-the-model-switched-off-its-guesses-leave-every-row.png)

## 6. Reloaded, the model is still switched off

The page is opened again, and Models with it. qmcp answers, the plain reader is on, and the model is still off, as it was left. It is switched on again afterwards.

```
the simulated qmcp is answering: simulated-vlm 0
```

## What this page does not show

- **A real model.** The simulated qmcp answers the same each time. A model through a real qmcp is the checklist's.
- **Checking a model.** It is not built ([the plan](../governance/qm/project/plans/image-models-through-qmcp-2026-10-30.md)), so no guess is trusted, and the window says so.
- **What changes on every run.** Moments are blanked in the pictures.

Run it yourself:

```sh
uv run pytest tests/e2e/test_models_window.py --start-server   # this page alone
uv run apothecary test all                                     # with every browser test
```
