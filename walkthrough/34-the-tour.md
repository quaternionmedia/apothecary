# 34 — The tour

Written by `tests/e2e/test_tour.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

The Tour box walks the page's journeys a stage at a time. Going to a stage takes the page there, and the stage is explored where it stands. One verdict is kept on the stage: ✓ Works, or ✗ Off with what is off. The box is the only place a journey is chosen and stepped. [docs/tour.md](../docs/tour.md) is the reference.

**Runtime-bound.** It drives a real browser against a real server of its own. The server's printer is a simulation pinned to printer_1's mainboard. The router's controller is not pinned. The slicer is a script that answers as OrcaSlicer's command line does. The server's state folder is this test's, so the feedback it keeps is the test's own.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. Tour, in the header, opens a box over the page on the first stage

Press Tour in the header. A box opens above the windows on the first stage with no verdict on this build. That stage is Design a part, at Choose. The head names the stage and counts the stages with a verdict. The drop-down holds the journeys in their order, and this journey's stages are under it. A verdict was given on this stage while the server ran an earlier commit. The box shows it as that, and the stage waits for a verdict again. Nothing in the page beneath has moved. ↻ beside the stage's words takes the page there.

![Tour, in the header, opens a box over the page on the first stage](screenshots/34-01-tour-in-the-header-opens-a-box-over-the-page-on-th.png)

```
✓ Works -- said by Grace …, of an earlier build (0000000): this stage waits for a word again
```

## 2. A journey chosen takes the page to its first stage

Choose Print a part in the box's drop-down. The page is taken to the journey's first stage: printer_1's Machine opens, the footpedal is chosen, and the journey is entered at Choose with its windows laid out. The box keeps what the page did, then what the page said, folded under one line, which is open here.

![A journey chosen takes the page to its first stage](screenshots/34-02-a-journey-chosen-takes-the-page-to-its-first-stage.png)

```
printer_1's Machine opened
footpedal chosen
footpedal named under makes in printer_1's Print window
Print a part entered, its windows laid out
Print a part › 1 Choose (the tour): Choose a part in Site. Parameters shows the numbers Design a part gave it.
```

## 3. ✓ Works keeps the word and takes the page to the next stage, with what to try

✓ Works is kept under a name. With none given, the box asks for it once, and this browser keeps it. With a name, the server keeps the verdict, and the box goes to Slice and takes the page there with the Print window in front. What there is to try on this stage is folded under the same line as what the page did. Each entry links to the step on its walkthrough page, where its picture is.

![✓ Works keeps the word and takes the page to the next stage, with what to try](screenshots/34-03-works-keeps-the-word-and-takes-the-page-to-the-nex.png)

```
Slice, in printer_1's Machine, slices the piece and chooses its G-code
```

## 4. See is reached from nothing: the piece sliced, its path drawn

Choose See among the journey's stages. The stage draws the chosen file's path, and no file is kept. The page does the stage before it, slicing the footpedal for printer_1 as Slice does. The path is then drawn on the machine and framed.

![See is reached from nothing: the piece sliced, its path drawn](screenshots/34-04-see-is-reached-from-nothing-the-piece-sliced-its-p.png)

```
footpedal chosen
footpedal sliced for printer_1, as Slice does: footpedal.gcode
Print a part › 3 See (the tour): footpedal.gcode's path is drawn on printer_1 and framed, all of it. The preview slider in printer_1's Print window steps through each layer. bed_shims, standing there, is not drawn while the path is.
```

## 5. ✗ Off keeps what is off, and only with it

✗ Off with the field empty is refused. The box says what it needs and stays on the stage. With what is off typed, the verdict is kept. The box goes to Print and takes the page there, with Jobs and the Print window, where ▶ Print is, in front. Nothing is armed.

```
Print a part › 4 Print (the tour): Arm control in the Machine, then press ▶ Print. The job appears in Jobs.
```

## 6. A view laid out moves the windows, and not the box

Choose ⚙ View › Reset layout. Every window goes where the page's own layout has it. The box stays where it was, open on the stage it showed. The journey's stages show what was said of each.

![A view laid out moves the windows, and not the box](screenshots/34-06-a-view-laid-out-moves-the-windows-and-not-the-box.png)

```
3/… · 1 earlier · 1 off
```

## 7. Panels › Windows › Tour: its cells are its buttons

On the canvas ring, Panels › Windows › Tour holds the box's buttons as cells. Back goes to See and takes the page there again, where the box shows what was said of it. Works gives a new verdict, and the latest verdict is the stage's. Off, Next, Take me here, Its page and Who, the name's field, are cells there too. Tour opens and closes the box.

```
Print a part · 4. Print
```

## 8. Reloaded, it is open where it was

Reload the page. The box is open again on the stage it showed, where it was left. This browser keeps where the box was, and the server keeps what was said.

```
Print a part · 4. Print
```

## 9. A machine whose board is not connected is taken as the site plans it

Choose Cut a part. Its stages are on the router's Machine, and this server's router is not connected. The Machine opens all the same, as its badge opens it. What the router makes is planned there, with its toolpath written and drawn. ▶ Cut works once the board is connected.

```
cnc_router's Machine opened. cnc_router is not connected, so what it makes is planned there.
router_coupon chosen
router_coupon named under makes in cnc_router's Cut window
cnc_router framed in the world
Cut a part entered, its windows laid out
Cut a part › 1 Choose (the tour): Choose a part in Site that says how it is cut.
```

## 10. A stage that needs what only a person brings says what it needs

Choose Flash a board. Its first stage pins the board on its port to its piece, and no board of esp32_blink's is connected. The page cannot say which device is which, so it pins nothing. It enters the stage all the same, which brings Selected, where a board is pinned, in front. The box opens on what the stage needs. Once the board is there, ↻ takes the page the rest of the way.

![A stage that needs what only a person brings says what it needs](screenshots/34-10-a-stage-that-needs-what-only-a-person-brings-says-.png)

```
esp32_blink's board is pinned to a board, but not connected: connect it, or ⟳ Rescan in its Device section
```

## 11. Every word kept is given back, oldest first

`GET /tour/feedback` gives back every verdict, none rewritten. Each has its stage, who gave it, the moment and the commit the server ran. The latest for a stage is its feedback. The rest is there for whoever reviews what was found.

```
design/choose	works	Grace
make/choose	works	Ada
make/see	off	Ada	the job's row is cut off at the window's foot
make/see	works	Ada
```

## 12. The box closed leaves the journey

Press the box's ✕, or Tour in the header again. The journey is left. Its windows stay where they are and the address names no journey. The status line says so, and says where to go next. Tour opens the box again on the stage it showed. The page is on no journey until ↻ or a stage takes it to one.

```
Left Flash a board. The windows stay where they are. Press Tour to take it up again. ⚙ View › Reset layout puts the page's own layout back.
```

## 13. An address that names a journey and a stage opens the box on it

Add `?journey=make&step=slice` to the end of the page's address, as a link or a bookmark holds it. The box opens on that stage, and the page is taken there as a reload takes it. No job is started on the way, and the windows stand as this browser has them.

```
Print a part · 2. Slice
```

## 14. ⇲ docks the box as a window under the world

Press ⇲ in the box's head. The box becomes a window of the page, Tour, under the world and as wide as it, so it covers nothing. The world gives it a quarter of its height. Wide, the window lays the journey and its stages on the left and the stage's words and buttons on the right. Its tab drags anywhere a window goes. ⇱, where ⇲ was, floats the box over the page again.

![⇲ docks the box as a window under the world](screenshots/34-14-docks-the-box-as-a-window-under-the-world.png)

```
Print a part · 2. Slice
```

## 15. Docked, a view laid out and a reload keep it under the world

Reset layout, or entering a journey, lays every other window out as its view has it. The Tour window stays under the world, on the stage it showed. After a reload the page is taken to that stage again and the box is docked where it was. This browser keeps that the box is docked.

```
Print a part · 2. Slice
```

## 16. Dock tour on the ring floats it again, and its window's ✕ leaves the journey

On the canvas ring, Panels › Windows › Dock tour does what ⇲ and ⇱ do. It floats the box over the page again where it was left. Its window is gone and the world is as tall as it was. Docked again, the Tour window's own ✕ closes the tour and leaves the journey, with its windows where they are.

```
Left Print a part. The windows stay where they are. Press Tour to take it up again. ⚙ View › Reset layout puts the page's own layout back.
```

## What this page does not show

- **A stage armed or started.** Print's stage brings the Print window and Jobs forward. The tour does not arm control or start a print.
- **What changes on every run.** Moments are blanked in the pictures and left out of the words. So is the number of stages the tour holds, which changes when a stage is added to a journey.

Run it yourself:

```sh
uv run pytest tests/e2e/test_tour.py --start-server   # this page alone
uv run apothecary test all                            # with every browser test
```
