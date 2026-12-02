# 02 — The bench as it is, and a camera looking at it

Written by `tests/e2e/test_docs_bench_walkthrough.py`, and
rewritten by the ordinary test command (`uv run apothecary test run`).
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

A mesh made in another program is brought in measured, not trusted. A part can be a folder with a sidecar and no Python. The garage's printer is an Ender 3 from published dimensions, and its boards are the boards. A camera placed at a piece is drawn at the level where that piece is, and nowhere else. Nothing here leaves the machine, by construction and not by anyone's care.

**Runtime-bound.** The model half runs in this process. The browser half drives a real browser against a real server of its own. The server's picture folder holds only the pictures this page puts there. The browser is launched with a fake camera, so there is a camera to place. It needs no network, and it refuses one.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. A file made elsewhere is measured, not trusted

The file says nothing about its units or which way is up, so whoever brings it in says both. The mesh is turned into millimetres, Z-up, before anything reads its size. `apothecary parts import` does this and keeps the answer beside the file, with where it came from.

```
in the file: 1.0 x 2.0 x 0.5 (inches, Y up)
kept: x 0.0..25.4  y -12.7..0.0  z 0.0..50.8 mm, Z up
```

## 2. Or moved in the model rather than in the file

The same turns are written as OpenSCAD transforms, so a file that is not in the scene's frame can be left as it is. `bounds()` reads the file and says where the transformed mesh ends up, which is the footprint that places it.

```
rotate([90.0, 0.0, 0.0]) scale(25.4) import(...)
ends up at z 0.0..50.8 mm
```

## 3. A part can be a folder with a sidecar and no Python

A `part.json` beside a SCAD says what a wrapper module would have said: category, colour, bounds, and who made it under what licence. The registry loads such a part from that file, with no module to import.

```
parts/boards/esp32_devkitc/part.json
electrical; Quaternion Media, MIT; 56 x 28 x 17.1 mm
```

## 4. The printer is an Ender 3 from published dimensions

A printer piece names the part it is, and its children live inside it: the Creality mainboard in the electronics box, the gantry at the uprights. `build_origin` puts the bed where it is, so a job's build volume and a board's marks stand on the real bed and not on the floor.

```
printer_1: part ender3, 470 x 454 x 570 mm overall
bed at z = 95; mainboard: part creality_v422
```

## 5. The bench at the garage's root: an Ender 3 at one end, the boards at the other

The root shows the whole building. The view is brought to the bench by hand, with Shift+drag and the wheel. Every machine and board is the part it names, drawn from its own STL, and the site places each by its footprint.

![The bench at the garage's root: an Ender 3 at one end, the boards at the other](screenshots/02-05-the-bench-at-the-garage-s-root-an-ender-3-at-one-e.png)

## 6. A printer is the part it names

Choose printer_1. Selected shows its rows and, below them, the part its body is. The power supply stands on the right behind the upright, the spool on its bracket over the top bar, and the electronics box under the bed at the front.

![A printer is the part it names](screenshots/02-06-a-printer-is-the-part-it-names.png)

## 7. Inside it, the mainboard is the Creality V4.2.2

Step into the printer, then its frame, by a double-click on their rows in Site. What the frame holds is drawn and the printer is not. The board is in its box, with the pins that would be pinned to a port. Its outline, holes, headers and jacks are from the maker's drawing.

![Inside it, the mainboard is the Creality V4.2.2](screenshots/02-07-inside-it-the-mainboard-is-the-creality-v4-2-2.png)

## 8. The DevKitC standing on its pins

Press Backspace twice to step out to the root, then double-click to step into esp32_blink. It is a sketch and the board it runs on, drawn as the board. This is the described part from the model half of this page, in the world.

![The DevKitC standing on its pins](screenshots/02-08-the-devkitc-standing-on-its-pins.png)

## 9. A camera added above the bench is drawn there

Choose Camera › Add here on the bench's own ring. A camera part stands above the bench looking straight down. It has its body, its 📷 badge and, while it is selected, its pyramid from the lens to the bench's top, with a ring to turn it and an arc to tilt it beside the move arrows. Device, on its own ring, says which of this browser's cameras it is. The server keeps the camera, so every browser looking at this site sees it. The status line names the next step, Take picture (P), which keeps a frame where it looks.

![A camera added above the bench is drawn there](screenshots/02-09-a-camera-added-above-the-bench-is-drawn-there.png)

## 10. Looking into a printer, the camera stays in the garage

A camera is a piece of the site, drawn at the level its site is. Stepped into, the printer is its part, whole, with its frame and its gantry drawn inside it and listed in Site. Neither the camera's badge nor its pyramid follows, and stepping back out brings them back.

![Looking into a printer, the camera stays in the garage](screenshots/02-10-looking-into-a-printer-the-camera-stays-in-the-gar.png)

## 11. Removed, it leaves the world

A camera is a piece of the site and a record on this machine, and nothing more. Removing it takes it out of the site for every browser. The pictures it took stay.

```
GET /sites/garage/attached -> cameras: []
```

## 12. What the browser put here, it can take back

Site's Pinned lists what a page pinned in every site: cameras, views and boards. Each row names its site and carries the button that takes it back, without switching to that site. A pin whose site or piece is gone is shown as such, and this is the one place it can be seen. Pictures lists every picture in the picture folder as thumbnails, grouped by the camera that took them. Here none did. The list holds the folder's own pictures and the ones the browser kept. Those added from its file picker are kept as they were named under uploads/. Each picture says where it is pinned as a view, and a kept one has Forget. A picture kept and pinned nowhere waits to be chosen. Choose one, as shelf.png is here, and the ring's Picture › Folder pins it where the ring stands, as the status line says. Folder holds the 7 newest by modification time. With more in the folder, its last cell pins the one chosen when that one is older.

![What the browser put here, it can take back](screenshots/02-12-what-the-browser-put-here-it-can-take-back.png)

## 13. And a purge forgets only what the browser put here

A picture put in the folder by hand is not the tool's, and the tool never deletes one from a page. What the tool kept, a camera's frames and the pictures added here, it forgets on request, after asking once.

```
forgotten: uploads/shelf.png, uploads/shelf_again.png
left where it was: a_person_put_this_here.png
GET /firmware/pins -> []
```

## 14. And none of it leaves the machine

The guard is on every apothecary process, installed before anything else in the server or the command line runs. A connection past this machine is refused before any name is looked up. The server answers this machine alone. A page from anywhere else asking it for a site's cameras and pictures gets a refusal, not the list. Neither is a setting. Backups are the reader's, not the program's. apothecary keeps no copy of anything anywhere else.

```
socket.create_connection: refused to reach ('example.com', 80). Apothecary keeps personal data on this machine by construction; nothing in it connects anywhere else. (The named exception, secured user accounts, is not built.)

Origin: http://elsewhere.test -> 403 Apothecary answers this machine only. Personal data stays on the device by construction; the named exception, secured user accounts, is not built.
```

## What this page does not show

- **A real camera.** The camera placed here is Chromium's test pattern. Nothing of anyone's room is in these pictures.
- **A printer or board that is connected.** The Ender 3 and the boards are drawn as what they are. None is pinned to a port, and the status each shows is the site's own.
- **The import command writing into the repository.** `apothecary parts import` brings a file in for keeps. This run measures the file in a temporary folder and leaves `parts/` as it found it.
- **The pieces without OpenSCAD.** A part is drawn from an STL OpenSCAD builds, and a server builds the missing ones as it starts. On a machine without OpenSCAD the pieces are their footprint boxes.

Run it yourself:

```sh
uv run apothecary test run
```
