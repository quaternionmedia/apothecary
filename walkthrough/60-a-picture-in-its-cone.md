# 60 — A picture in its cone

Written by `tests/e2e/test_a_picture_in_its_cone.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

A camera's picture lies on the place it looked at. It also stands in its cone, from the spot it was taken at. The cone stays there when the camera moves. Four rows of the Layers window show or hide what is drawn. A frame kept with a printer's poll stands in the world the same way while the Workspace shows that printer. A slider under the Workspace's camera rows, labelled in the world, chooses which set stands there. [docs/pictures.md](../docs/pictures.md) is the reference for a picture, and [docs/working-space.md](../docs/working-space.md#the-window) for the slider. [Page 18](18-the-working-space.md) is the Workspace from each of its doors.

**Runtime-bound.** It drives a real browser against a real server of its own. The printer is the simulated one, printing with its progress held at 42 %. It is pinned to printer_1's board as the bench's real board is. The browser's one camera is Chromium's fake one, playing a still drawing of three shapes, so every picture and frame is that drawing. It needs no network and opens no serial port.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. Take picture lays the picture on the bench, in its cone

Choose Camera › Add here on the bench's ring. A camera stands above the bench, looking straight down. On the camera's own ring, choose Device, then this browser's camera. Press Take picture on the same ring. The picture lies on the bench where the camera looked. It also stands in its cone, which runs from the spot the camera stood at to the picture's corners. The picture stands across the cone, facing that spot, part-way down. Press Escape to let go of the camera, so its pyramid and handles are not drawn. The view is brought to the bench by hand.

![Take picture lays the picture on the bench, in its cone](screenshots/60-01-take-picture-lays-the-picture-on-the-bench-in-its-.png)

```
camera_1's picture lies on workbench: Picture › Find shapes finds what is in it
```

## 2. Moved, the camera leaves the cone where the picture was taken

Choose the camera's row in Site. Type a new X and a new Z in Selected's Position, and the camera moves there. Press Escape to let go of it. The cone stays where the picture was taken, because the cone is the picture's and not the camera's. The camera's body and its 📷 badge stand at its new place.

![Moved, the camera leaves the cone where the picture was taken](screenshots/60-02-moved-the-camera-leaves-the-cone-where-the-picture.png)

## 3. Picture cones hidden in the Layers window

Choose Layers in ⊞ Windows. Four of its rows are the pictures' layers: Pictures, Picture shapes, Picture cones and Live video. Clear the Shown tick of Picture cones. The cone is no longer drawn, and the picture still lies on the bench.

![Picture cones hidden in the Layers window](screenshots/60-03-picture-cones-hidden-in-the-layers-window.png)

```
Picture cones: hidden, and a click passes through it
```

## 4. Pictures hidden, and the cone shown alone

Tick Shown for Picture cones again, and clear it for Pictures. The picture no longer lies on the bench. Its cone still stands, with the picture across it, from where the camera stood. Each row hides its own layer and leaves the others.

![Pictures hidden, and the cone shown alone](screenshots/60-04-pictures-hidden-and-the-cone-shown-alone.png)

```
Pictures: hidden, and a click passes through it
```

## 5. A frame kept with printer_1's poll stands in the world over it

Choose Camera › Workspace on printer_1's ring. The Workspace opens on printer_1's hour. The ring selected printer_1, so press Escape to let go of it. Press Add a camera above printer_1, then choose this browser's camera in camera_2's row. This browser has one camera, so the choice takes it off camera_1. A frame set is kept with printer_1's next poll. While the Workspace shows printer_1, that set stands in the world over the printer, each frame in its cone from where its camera stood. camera_1's picture still lies on the bench beside it, in its own cone. The frame in camera_2's row is outlined, and the slider under the rows is at its one set. Here the splitters beside and above the Workspace's stack are dragged to make it wider and taller.

![A frame kept with printer_1's poll stands in the world over it](screenshots/60-05-a-frame-kept-with-printer-1-s-poll-stands-in-the-w.png)

```
printer_1 printing: a frame from camera_2 kept with the poll at …: click one to see it beside the poll's lines
```

## 6. Turned by its ring, the camera keeps another set, and the newest stands there

Choose camera_2's row in Site, and drag its turn ring a quarter turn. Press Escape to let go of it. Press Keep a set now in the Workspace. A second set is kept with the next poll, and the slider follows it to its right end. The newest set stands in the world, its frame turned with the camera.

![Turned by its ring, the camera keeps another set, and the newest stands there](screenshots/60-06-turned-by-its-ring-the-camera-keeps-another-set-an.png)

```
printer_1 printing: a frame from camera_2 kept with the poll at …: click one to see it beside the poll's lines
```

## 7. The slider dragged back stands the older set in the world

Drag the slider labelled in the world to its left end. The older set stands in the world in place of the newest, its frame as the camera stood before it was turned. Its frame is the one outlined in camera_2's row. The status line says which of the hour's sets it is.

![The slider dragged back stands the older set in the world](screenshots/60-07-the-slider-dragged-back-stands-the-older-set-in-th.png)

```
printer_1's frames of … in the world, 1 of 2: camera_2, each in its cone from where it stood
```

## 8. Camera › Frame after and Frame before on printer_1's ring step the slider

Choose Camera › Frame after on printer_1's ring. The slider moves one set later, here to the newest, and that set stands in the world. Frame before moves it one set earlier.

```
printer_1's frames of … in the world, 2 of 2: the newest (⌗99)
printer_1's frames of … in the world, 1 of 2 (⌗94)
```

## What this page does not show

- **A real camera.** The browser's one camera is Chromium's fake one, playing a still drawing of three shapes, so a picture of the bench shows the drawing and not the bench.
- **Live video.** A camera's live video stands in a cone too, from where the camera stands, and Live video is its layer. `tests/e2e/test_camera.py` holds it. This page does not go live.
- **Picture shapes.** No shapes are found in the picture here, so the Picture shapes row has nothing to hide. [Page 03](03-a-picture-to-a-print.md) finds them.
- **A print going by.** The progress is held still, so no frame set is kept at a 5 % step or at a change of state. The sets here are kept when a camera is newly this browser's and when Keep a set now asks.
- **What changes on every run.** The moments, the hour's chart of the printer's state and heaters, a temperature to its tenth and how much the frames take are blanked in the pictures and left out of the words. [Page 18](18-the-working-space.md) shows the chart.

Run it yourself:

```sh
uv run pytest tests/e2e/test_a_picture_in_its_cone.py --start-server   # this page alone
uv run apothecary test all                                             # with every browser test
```
