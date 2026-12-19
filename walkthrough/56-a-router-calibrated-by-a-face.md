# 56 — A router calibrated by a face

Written by `tests/e2e/test_router_ui.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

The router's calibration piece, a 😮 (`parts/router_emoji`), goes from makes to the allowance kept, as the tour's *Calibrate a router* goes. It is chosen in the Cut window and laid as four tiles. Its toolpath is written and says what to measure. It is cut, and its drawer opens in its cabinet at the cut's end. The spacing between its tiles is measured across and up, which says how far X and Y moved. Tile a's eye, mouth and face are measured across, and the next toolpath takes the tool's allowance they give. On the rotary a 12 mm badge is tiled round the bar, and the spacing round it says how far A turned. [docs/cam.md](../docs/cam.md#the-spacing-between-tiles) is the reference. [Page 20](20-a-part-through-the-router.md) measures one 😮 in this process, and [page 24](24-a-cut-from-the-card.md) goes round the Cut card on the coupon.

**Runtime-bound.** It drives a real browser against a real server of its own. The router is the simulated GRBL controller on a fake port, pinned to cnc_router's controller as the garage's real one is. Its moves take a twentieth of real time. It cuts exactly its tool's diameter, so the sizes typed are made up, as a real tool's might read. Nothing opens a real port. The real router is section I of [governance/qm/project/bench-checklist.md](../governance/qm/project/bench-checklist.md).

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. router_emoji, the 😮, under makes in the router's Cut window

Open cnc_router's Machine from its Device line, and choose router_emoji under makes in its Cut window. The router makes this part, though no piece of the garage stands for it. Its face is cut around from outside, and its two eyes and its mouth are bored, each a circle calipers read across. Toolpath is there, since the part says how it is cut.

![router_emoji, the 😮, under makes in the router's Cut window](screenshots/56-01-router-emoji-the-under-makes-in-the-router-s-cut-w.png)

## 2. Tiles, 2 by 2: four faces in one file

Set tiles to 2 by 2 in the Cut window. Toolpath will lay the 😮 four times on one piece of stock, 84 mm from one to the next along X and along Y. The faces are alike. What is measured between two of them is how far the router moved, whatever its tool's width, since the tool cuts both the same.

![Tiles, 2 by 2: four faces in one file](screenshots/56-02-tiles-2-by-2-four-faces-in-one-file.png)

## 3. Toolpath writes the four faces, draws them, and says what to measure

Toolpath writes the four faces as one cut, then keeps and chooses it. The path is drawn on the table, tile a at the front left. The card's tiles row says how it was tiled. Its measure row says what to measure once it is cut: across, from tile a to tile b, and up, from tile a to tile c, each from an edge of a cut to the same edge on the other tile; then an eye, the mouth and the face of tile a across. No tool_allowance is in the card, since the router keeps none yet.

![Toolpath writes the four faces, draws them, and says what to measure](screenshots/56-03-toolpath-writes-the-four-faces-draws-them-and-says.png)

## 4. Armed, zeroed, ▶ Cut: at the cut's end its drawer opens in Part › Feedback

Arm ⚙ Control, jog the tool over the stock's front-left corner and press the pad's XYZ zero here. ▶ Cut asks first, then streams the cut to the end. The job is done and in the card's history. The piece's drawer opens in its cabinet in Part › Feedback, and its measured row names what to type, in order, and what was designed: the two spacings first, then tile a's three sizes.

![Armed, zeroed, ▶ Cut: at the cut's end its drawer opens in Part › Feedback](screenshots/56-04-armed-zeroed-cut-at-the-cut-s-end-its-drawer-opens.png)

## 5. The spacings and tile a's eye, mouth and face measured, and kept

Type the five numbers under measured as calipers read them, and press Keep. Each is checked against what was designed. The spacings are the axes': X moved a little far and Y a little short, each said with the controller's setting that would correct it. Nothing is sent to the controller. Tile a's holes came out big and its face small by about the same, which is the tool's: its allowance is kept for cnc_router and its 6 mm tool, and the measurement is filed in the piece's drawer.

![The spacings and tile a's eye, mouth and face measured, and kept](screenshots/56-05-the-spacings-and-tile-a-s-eye-mouth-and-face-measu.png)

## 6. Toolpath again takes the allowance: tool_allowance, measured

Toolpath, pressed again, writes the four faces with the tool as wide as it cuts. The card says tool_allowance +0.136, its origin measured, and each face's path stands a little further out. Every later toolpath for cnc_router with a 6 mm tool takes it. What the spacings said of X and Y is kept with the measurement.

![Toolpath again takes the allowance: tool_allowance, measured](screenshots/56-06-toolpath-again-takes-the-allowance-tool-allowance-.png)

## 7. On the rotary: the 12 mm face, four along the stock and three round it

With the rotary and a 1 mm end mill fitted, name badge under makes, set tiles to 4 by 3 and write the 12 mm face in the tiles box as what every tile is cut at (`diameter=12, tool=1, stroke=1, thickness=2, depth=0.6, stock_margin=5`). Choose wrapped in the rotary row. Toolpath engraves twelve faces round the 40 mm bar the rotary holds. Its measure row names across, along the stock, which is X; round, from tile a to the tile a row round from it, straight across with calipers; and the stock across. 26 mm round the bar is 24.21 mm straight. A reading a little long there is A turning far, said with its `$103`. Nothing is sent to the controller.

![On the rotary: the 12 mm face, four along the stock and three round it](screenshots/56-07-on-the-rotary-the-12-mm-face-four-along-the-stock-.png)

## What this page does not show

- **A real piece.** The simulated router cuts nothing, and the sizes typed are made up for a tool cutting about 0.14 mm wider than its diameter. The bench checklist's section I is the 😮 cut from stock and read with calipers.
- **A setting changed.** What the spacings say of X, Y and A is said with the controller's setting that would correct each, `$100`, `$101` and `$103`, and nothing here changes one.
- **The rotary's faces cut and read.** The page writes the rotary's toolpath and measures it over the API with a reading made up for a rotary turning 1% far. It is not cut here.
- **A measurement refused.** A size more than 5% off what was designed is refused and nothing is kept. [Page 20](20-a-part-through-the-router.md) shows it.
- **What changes on every run.** Moments, the lines streamed and the tool's position are blanked in the pictures.

Run it yourself:

```sh
uv run pytest tests/e2e/test_router_ui.py --start-server   # this page alone
uv run apothecary test all                                 # with every browser test
```
