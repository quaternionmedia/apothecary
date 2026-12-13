# 64 — A tool changed

Written by `tests/e2e/test_tool_windows.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

The garage's router has its 6 mm end mill changed for a 3 mm, as the tour's *Change a tool* goes. The Tool window draws the one fitted. A 3 mm is described, and What follows says what a toolpath would take from it before anything is kept. It is kept on the rack with a photograph, staged on the router, and kept with Keep here. [docs/tool.md](../docs/tool.md) is the reference. [Page 56](56-a-router-calibrated-by-a-face.md) finds the allowance of the tool now fitted.

**Runtime-bound.** It drives a real browser against a real server of its own, with a state folder of its own. The router has no board and nothing is cut. The photograph is a one-pixel picture the test hands the chooser. Nothing opens a real port.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. The Tool window draws the end mill fitted to cnc_router

Choose cnc_router in Site, then ⚙ View › Tool view. The Tool window draws the end mill fitted to the router: 6 mm across, two flutes, cutting 20 mm deep, as its part ships it. What follows says what a toolpath takes from it. The Rack is empty, and Stage and Keep here are greyed, since nothing is described.

![The Tool window draws the end mill fitted to cnc_router](screenshots/64-01-the-tool-window-draws-the-end-mill-fitted-to-cnc-r.png)

## 2. A 3 mm described, and what would follow from it

Type 3 for the diameter in the Tool window. The drawing shows the 3 mm over a dashed outline of the 6 mm fitted. What follows is headed with the tool described and says it is not kept: a pass no deeper than 1.5 mm, and half the feeds. The router still has its 6 mm.

![A 3 mm described, and what would follow from it](screenshots/64-02-a-3-mm-described-and-what-would-follow-from-it.png)

## 3. The 3 mm kept on the rack, with its photograph

Type a name in the Rack window and press To rack. The tool described is kept on the garage's rack. Press Photo on its row and choose a picture: the row shows it. The rack keeps the tools not fitted, so this one is chosen again with Use and not described again.

![The 3 mm kept on the rack, with its photograph](screenshots/64-03-the-3-mm-kept-on-the-rack-with-its-photograph.png)

## 4. Stage puts the 3 mm on the router as Parameters stages a number

Press Stage in the Tool window. The router's tool_diameter is staged at 3 in Parameters, and the Tool window says what is staged and not kept. The server still says 6 mm. ⇩ Keep here is offered now.

![Stage puts the 3 mm on the router as Parameters stages a number](screenshots/64-04-stage-puts-the-3-mm-on-the-router-as-parameters-st.png)

## 5. Keep here keeps it: fitted, marked on the rack, and in the Record

Press ⇩ Keep here. The Tool window says the 3 mm is fitted and kept here, its rack row is marked fitted, and the Record has the change with its date. What follows is the 3 mm's now. The allowance is none: it is kept for the width it was measured with, so the router is calibrated again with this tool.

![Keep here keeps it: fitted, marked on the rack, and in the Record](screenshots/64-05-keep-here-keeps-it-fitted-marked-on-the-rack-and-i.png)

## What this page does not show

- **A nozzle.** A printer's tool is its nozzle, in the same windows. `tests/e2e/test_tool_windows.py` opens them on printer_1, and [docs/slicer.md](../docs/slicer.md#the-nozzle-fitted) says what a slice takes from it.
- **A photograph taken.** On a phone the chooser opens the camera. Here it is handed a file.
- **The allowance found again.** The router's allowance is kept for the width it was measured with. [Page 56](56-a-router-calibrated-by-a-face.md) cuts the 😮 and measures it.
- **What changes on every run.** Moments are blanked in the pictures.

Run it yourself:

```sh
uv run pytest tests/e2e/test_tool_windows.py --start-server   # this page alone
uv run apothecary test all                                    # with every browser test
```
