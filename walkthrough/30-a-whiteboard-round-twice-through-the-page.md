# 30 — A whiteboard, round twice through the page

Written by `tests/e2e/test_whiteboard_round_twice.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

A drawing on the garage's whiteboard becomes pieces on its floor, and goes round again when the drawing changes. This page goes through both rounds in the page. A photograph is pinned at the whiteboard from its ring, squared to it and laid in front of it. Its shapes are found, its writing typed in Marks and its shapes made. Then a second photograph of the changed drawing is pinned, the whiteboard's history is shown, a change is taken, and a moment of the history is placed on the bench. [docs/pictures.md](../docs/pictures.md#a-whiteboards-history) is the reference, and [page 29](29-a-whiteboard-round-twice.md) goes round by the commands.

**Runtime-bound.** It drives a real browser against a real server of its own. The two photographs are drawn to order and lie in the server's picture folder. They show a whiteboard on a wall, square on. It needs no network.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. The whiteboard, on the garage's south wall

The garage's whiteboard hangs on its south wall beside the door, facing the room. It is a part, and its width and height are its writing surface's. Selected, its ring holds Picture, as the ring of any place a picture can lie does.

![The whiteboard, on the garage's south wall](screenshots/30-01-the-whiteboard-on-the-garage-s-south-wall.png)

## 2. Picture › Folder pins a photograph: squared, sized and laid in front

Choose Picture › Folder › monday on the whiteboard's ring. The photograph's corners are found and it is redrawn square on. It is as wide as the whiteboard's surface with no width typed. It is laid flat on the floor in front of the whiteboard, with its top towards the wall.

![Picture › Folder pins a photograph: squared, sized and laid in front](screenshots/30-02-picture-folder-pins-a-photograph-squared-sized-and.png)

## 3. Find shapes › outline outlines each closed stroke

Choose Picture › Find shapes › outline. The plate, the disc and the wedge are outlined where they lie in front of the whiteboard. The writing is not a shape.

![Find shapes › outline outlines each closed stroke](screenshots/30-03-find-shapes-outline-outlines-each-closed-stroke.png)

## 4. Marks: each mark sorted, and the writing typed

⊞ Windows › Marks lists the photograph's marks, each a diagram's or writing, and its one note. Type what the note says and press Enter. Over the picture in the world, each mark's box is in its kind's colour, and the note's ✎ is where it is written.

![Marks: each mark sorted, and the writing typed](screenshots/30-04-marks-each-mark-sorted-and-the-writing-typed.png)

## 5. Make all stands each shape up as a piece, at full size

Choose Picture › Make › Make all. The plate, the disc and the wedge stand on the floor in front of the whiteboard where they were drawn, as big as they are drawn on it.

![Make all stands each shape up as a piece, at full size](screenshots/30-05-make-all-stands-each-shape-up-as-a-piece-at-full-s.png)

## 6. Tuesday's photograph, and what changed since Monday

The drawing changed: the plate is wider, the disc has moved and the wedge is rubbed out. The second photograph is pinned and searched as the first was, and it is the whiteboard now. Marks shows the whiteboard's history under When, with a tick for each photograph, word and piece. It also lists what changed since Monday, a row each. Nothing has changed yet, and Monday's pieces stand.

![Tuesday's photograph, and what changed since Monday](screenshots/30-06-tuesday-s-photograph-and-what-changed-since-monday.png)

```
resized rect: its long side is 1.23 times what it was
moved disc: it is 0.038 of the picture's width from where it was
gone tri: it is not on the whiteboard now: drop it
note same note: the same writing: carry "lid, 3 off"
```

## 7. Take on one row changes that piece and no other

Press Take on the disc's row. Its piece is dropped and made again from Tuesday's photograph, where the disc is now. The plate's and the wedge's rows are left, and their pieces stand as Monday made them.

```
taken: disc_1 made; disc_1 dropped
```

## 8. Earlier, the whiteboard as it stood on Monday

On the canvas ring, Panels › Pictures › Marks › Earlier steps the slider to the event before. Pressed twice, it goes to Tuesday's photograph, then to Monday's pieces being made. Monday's photograph is drawn in front of the whiteboard again, with its note's words as they were then.

![Earlier, the whiteboard as it stood on Monday](screenshots/30-08-earlier-the-whiteboard-as-it-stood-on-monday.png)

## 9. A moment placed on the bench

Select the bench in the world and press Place. Monday's drawing is pinned on the bench, as wide as it was on the whiteboard and searched by the same finder, with its words. Its shapes are there to make beside the pieces.

![A moment placed on the bench](screenshots/30-09-a-moment-placed-on-the-bench.png)

## What this page does not show

- **A real photograph.** Both are drawn to order. A whiteboard seen from one side is squared in tests/test_whiteboard.py, and its corners are moved in tests/e2e/test_marks_window.py.
- **Anything kept across a restart.** The photographs' views, their words and the pieces made are kept in the server's memory.
- **A note sent out.** Neither looksatwords nor qmcp is reached here.
- **What changes on every run.** The moments on the status line and under When are blanked in the pictures.

Run it yourself:

```sh
uv run pytest tests/e2e/test_whiteboard_round_twice.py --start-server   # this page alone
uv run apothecary test all                                              # with every browser test
```
