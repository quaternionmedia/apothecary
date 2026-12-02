# 37 — Marks worn in the world

Written by `tests/e2e/test_marks_window.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

The Marks window sorts a whiteboard's marks, and the world shows them over the whiteboard's picture. Each mark's box is in its kind's colour, and each note is a ✎ where it is written. A kind chosen for a mark in the window is read back by the picture's shapes. A note typed offers the size it states for its line. [docs/pictures.md](../docs/pictures.md#the-marks-window) is the reference. [Page 30](30-a-whiteboard-round-twice-through-the-page.md) is a whiteboard round twice.

**Runtime-bound.** It drives a real browser against a real server of its own. A whiteboard drawn here is pinned at the workbench and read by the outline finder. The whiteboard shows a plate, a ring alone, a line and its size.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. ⊞ Windows › Marks: four marks sorted, worn over the picture

Choose Marks under Pictures in the header's ⊞ Windows. The window shows the whiteboard pinned at the workbench. Its four marks each have the kind the sorter gave: two diagrams, writing, and the ring alone unsure. It has one note. The camera is turned to look straight down on the workbench. Each mark's box is drawn over the picture in its kind's colour, and the note is a ✎ where it is written.

![⊞ Windows › Marks: four marks sorted, worn over the picture](screenshots/37-01-windows-marks-four-marks-sorted-worn-over-the-pict.png)

```
A word here is read back by this picture's shapes.
```

## 2. A person's word: the ring is a diagram's, and a second shape there

Choose diagram in the ring's drop-down. The row says the kind was chosen by hand and that the sorter said unsure. The picture's shapes read it back, and there is a second shape now.

![A person's word: the ring is a diagram's, and a second shape there](screenshots/37-02-a-person-s-word-the-ring-is-a-diagram-s-and-a-seco.png)

```
m4 is diagram, as you said: 2 shapes in the picture now
```

## 3. Chosen, the ring's Nothing takes the shape away

The ring's row is chosen, then Nothing. Nothing is the cell of Panels › Pictures › Marks, and its verb is handed to the window as the ring hands it. The ring is now nothing, and its shape is gone. With no mark chosen, the cell says to choose one and changes nothing.

```
choose a mark in Marks first: its number, at the start of its row
```

## 4. The note's ✎ opens its box; typed, it offers the size it states

Press the ✎ in the world. The note's box comes in front in Marks. Type 120 mm and press Enter. The note says it, and so does its ✎. Marks offers the size the note states for its line, and this picture's width from it.

![The note's ✎ opens its box; typed, it offers the size it states](screenshots/37-04-the-note-s-opens-its-box-typed-it-offers-the-size-.png)

```
if m2 is 120 mm long, this picture is 423.7 mm across
```

## What this page does not show

- **A photograph.** The whiteboard is drawn by the test, square to the camera. A photograph from one side is [page 38](38-a-whiteboard-s-corners.md).
- **What changes on every run.** Moments are blanked in the pictures.

Run it yourself:

```sh
uv run pytest tests/e2e/test_marks_window.py --start-server   # this page alone
uv run apothecary test all                                    # with every browser test
```
