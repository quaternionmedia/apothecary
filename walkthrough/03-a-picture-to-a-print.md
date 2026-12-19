# 03 — A picture to a print

Written by `tests/e2e/test_picture_to_print.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

A camera stands over the bench and takes a picture. Its shapes are found, and one is made a piece. The piece is adjusted, sliced for printer_1 and printed there, and the print is watched to its end in printer_1's Machine. A second round turns the camera for a second piece, slices it from its own ring and prints it. Every step uses the page's own controls.

**Runtime-bound.** It drives a real browser against a real server of its own. The browser's camera is Chromium's fake one, playing a drawing of three shapes. The slicer is a scripted stand-in for OrcaSlicer's command line. The printer is the simulated one, pinned to printer_1's board as the bench's real board is. It needs no network, opens no serial port, and refuses both.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. Camera › Add here stands a camera over the bench

Bring the view to the bench by hand, with Shift+drag and the wheel. Choose Camera › Add here on the bench's ring. camera_1 stands above the bench's middle, looking straight down, selected and a row of Site. The status line names the next step.

![Camera › Add here stands a camera over the bench](screenshots/03-01-camera-add-here-stands-a-camera-over-the-bench.png)

```
Add here: added camera_1 above workbench, looking straight down: its Device says which of this browser's cameras it is (⌗98)
```

## 2. Device says which of this browser's cameras it is

Choose Device on the camera's own ring, then the one camera this browser has. The status line names the next step, Take picture or P.

```
camera_1 is /tmp/apothecary-e2e/three-shapes.y4m: Take picture (P) keeps a frame where it looks
```

## 3. Take picture lays the frame on the bench

Choose Take picture on the camera's ring. The frame is kept, lies on the bench where the camera looks, and is the first thumbnail in the camera's section. Nothing is found in it yet.

![Take picture lays the frame on the bench](screenshots/03-03-take-picture-lays-the-frame-on-the-bench.png)

```
camera_1's picture lies on workbench: Picture › Find shapes finds what is in it
```

## 4. Find shapes outlines what the picture holds

Choose Picture › Find shapes on the bench's ring. The plain finder outlines each shape on the picture where it lies. A camera's picture is sized as it is taken, so the status line names Make at once.

![Find shapes outlines what the picture holds](screenshots/03-04-find-shapes-outlines-what-the-picture-holds.png)

```
3 shapes found at workbench, 693 mm across: Picture › Make makes them pieces
```

## 5. Make stands a shape up as a piece

Choose Picture › Make on the bench's ring, then the disc. disc_1 stands on its outline, selected and a row of Site. The status line names the two steps after it.

![Make stands a shape up as a piece](screenshots/03-05-make-stands-a-shape-up-as-a-piece.png)

```
disc 1: made disc_1: Part › Edit adjusts it, and a printer's Machine prints it (⌗332)
```

## 6. Part › Edit adjusts it in Parameters

Choose Part › Edit on the piece's ring. Its parameters are in Parameters, a window under Selected and where it came from. Set its thickness, which a picture cannot see, to 5 mm and apply it. The piece is rebuilt where it stands.

![Part › Edit adjusts it in Parameters](screenshots/03-06-part-edit-adjusts-it-in-parameters.png)

```
disc_1 rebuilt 173.2 × 172.2 × 5 mm; found 173.2 × 172.2, thickness a person's: a printer's Machine prints it
```

## 7. Slice, in printer_1's Machine, slices the piece and chooses its G-code

Choose Device › Open on printer_1's ring. Its Machine is a tab beside Pictures, below Selected. ⊞ Windows › Print opens its Print from here in a stack of its own under the Machine, so the Machine's head and its stop stay seen. Print from here lists the pieces of the garage under makes. Choose disc_1 and press Slice, which slices it for printer_1. The slicer's log is in the card while it runs. The G-code it kept is chosen in the card's files, and says what it was sliced from and for which printer. The card lists what the slice used, with the slicer's estimate. Each value is from the printer's profile, since a piece declares none. Print is maximised here to show the whole card.

![Slice, in printer_1's Machine, slices the piece and chooses its G-code](screenshots/03-07-slice-in-printer-1-s-machine-slices-the-piece-and-.png)

```
disc_1.gcode is kept and chosen. It is sliced from disc_1 for printer_1: 1h 2m 3s, 0.79 g of filament, 15 layers. ▶ Print prints it.
```

## 8. Print starts a job that names the piece

Choose Device › Control › Arm on printer_1's ring. A print needs this latch. Its pad is a loud window of its own beside the world, and Print stays in front. Press ▶ Print in Print from here. It asks first, naming the file, the port and disc_1. Then the file streams, one line per ok, and the job is the newest of printer_1's history, running.

```
Print disc_1.gcode on /dev/ttyFAKE1, making disc_1?
173 lines will stream from here; the printer will heat and move.

started disc_1.gcode on /dev/ttyFAKE1, making disc_1: its Print window follows it to its end, and Site's Jobs lists it
```

## 9. The job ends, and says so where it is watched

The status line says the print ended and how. The Machine's progress reads done, with every line sent. Its history keeps the job with the piece it made, and Site's Jobs lists it under printer_1. The job's record keeps the picture and the camera the piece came from, and its row does not show them. The pad's 🔒 Disarm lets the latch go, and the pad with it, while the next piece is made.

```
disc_1.gcode on /dev/ttyFAKE1, making disc_1, ended: done, 173/173 lines
disc_1.gcode · done · 173/173 lines (100.0%)
printer_1 · print · disc_1.gcode → disc_1 · done
```

## 10. Turned by its ring, the camera takes a second picture with P

camera_1, selected, wears its turn ring. Drag it half a turn, and its next picture lands on the bench the other way round. Press P to take it. It is the second thumbnail.

![Turned by its ring, the camera takes a second picture with P](screenshots/03-10-turned-by-its-ring-the-camera-takes-a-second-pictu.png)

```
camera_1 turned to 180°: its next picture lands on workbench
camera_1's picture lies on workbench: Picture › Find shapes finds what is in it
```

## 11. A second piece, made and adjusted

Choose Find shapes and Make on the second picture. plate_1 stands beside disc_1, with the view brought to it by hand. Part › Edit narrows it to 40 mm and applies it.

![A second piece, made and adjusted](screenshots/03-11-a-second-piece-made-and-adjusted.png)

```
plate_1 rebuilt 40 × 129.9 × 19.5 mm; found 238.2 × 129.9, thickness a guess: a printer's Machine prints it
```

## 12. Slice, on the piece's ring, slices it in printer_1's Machine

plate_1's ring ends with Print and Slice, since a printer is pinned in the garage. Slice brings printer_1's Machine forward with plate_1 chosen under makes, and slices it there. The piece is listed there already, though the Machine stayed open while it was made. Its G-code is chosen beside the first piece's, and each says what it was sliced from.

![Slice, on the piece's ring, slices it in printer_1's Machine](screenshots/03-12-slice-on-the-piece-s-ring-slices-it-in-printer-1-s.png)

```
plate_1.gcode is kept and chosen. It is sliced from plate_1 for printer_1: 1h 2m 3s, 0.79 g of filament, 15 layers. ▶ Print prints it.
```

## 13. Send file prints the second, and both jobs name their pieces

Device › Control › Arm on printer_1's ring opens the pad's loud window beside the world again. Control › Print › Send file prints what the card has chosen, plate_1, and the status line says when it ends. The Machine's history and Site's Jobs keep both jobs, newest first, each with the piece it made.

![Send file prints the second, and both jobs name their pieces](screenshots/03-13-send-file-prints-the-second-and-both-jobs-name-the.png)

```
plate_1.gcode on /dev/ttyFAKE1, making plate_1, ended: done, 173/173 lines
printer_1 · print · plate_1.gcode → plate_1 · done
printer_1 · print · disc_1.gcode → disc_1 · done
```

## What this page does not show

- **A real camera, a real slicer or a real printer.** The camera plays a drawing. The slicer is a script that answers as OrcaSlicer's command line does and writes a few layers of moves and dwells, whatever the piece. The printer is a simulation that answers as Marlin does. docs/slicer.md has OrcaSlicer's real slices. Sections A to G of the bench checklist (governance/qm/project/bench-checklist.md) have the printer's real runs, and the optional last step of its section F has the camera's.
- **A print that heats.** The start the slice writes sets the hotend and the bed, and the simulated printer is at once at what it is told. Nothing warms, and the file turns both off at its end.
- **What changes on every run.** When a print started and ended, how long it took, and the names pictures are kept under, which are the times they were taken, are blanked in the pictures and left out of the words. The page changes when the loop does, not when the clock does. A running print is described, not pictured, for the same reason.

Run it yourself:

```sh
uv run pytest tests/e2e/test_picture_to_print.py --start-server   # this page alone
uv run apothecary test all                                        # with every browser test
```
