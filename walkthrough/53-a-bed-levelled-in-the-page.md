# 53 — A bed levelled in the page

Written by `tests/e2e/test_level_a_bed.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

The tour's *Level a bed* runs on printer_1. Runs lists its bed readings. Differences shows the second of a heated pair less the first. What a shim fits is measured and kept. The shims are listed in Fixes, drawn at their screws in the world and sliced for the printer. A shim's thickness is read against its design. The pair taken after the shims is set against the pair before in Differences and History. [docs/bed-shims.md](../docs/bed-shims.md#in-the-page) is the reference.

**Runtime-bound.** It drives a real browser against `apothecary serve --simulated`, started as the reader starts it. A script answers as OrcaSlicer's command line does. The readings are written into the server's state folder as a bench keeps them. A heated pair is made up from printer_1's recorded probe of 2026-09-26, plus a probe's noise of about a hundredth from a fixed seed. A pair after the shims adds the shims' lift as a rigid plate would take it. The numbers are this page's and no bed's.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. Two heated runs, one drawn over the bed

Runs lists printer_1's readings, newest first. Each is a small heatmap of its grid, with its bed temperature marked heated, its range and its note. The older run is chosen and drawn over the bed in the world on the Bed mesh layer. Above the runs, Probe hot holds the filament's bed temperature and a hold of 90 s.

![Two heated runs, one drawn over the bed](screenshots/53-01-two-heated-runs-one-drawn-over-the-bed.png)

## 2. The floor, and the bow no shim fixes

Differences shows the second run less the first. That is the probe's repeatability, and the least a shim must be. There is no pair after shims yet. What the plane leaves is the plate's bow. The bow is over the bound for a stored mesh, so no shim brings a reading under it.

![The floor, and the bow no shim fixes](screenshots/53-02-the-floor-and-the-bow-no-shim-fixes.png)

## 3. What a shim fits, measured and kept

Parameters shows bed_shims at the thicknesses the readings call for, which Fixes stood on the piece. M3 is chosen as its bed screw, which sets the hole. 11.8 is typed as the ring, which is what calipers read across the mount. Keep mount in Fixes keeps both as printer_1's, in the state folder. Neither is marked a default now.

![What a shim fits, measured and kept](screenshots/53-03-what-a-shim-fits-measured-and-kept.png)

## 4. The shims at their screws, as wide as the mount

Fixes draws the bed from above. Each screw is where printer_1's profile puts it. The highest corner has no shim, a corner under a layer is skipped, and the others show their shim's thickness. In the world the shims stand at their screws, 11.8 mm across as kept, after a reload as before it.

![The shims at their screws, as wide as the mount](screenshots/53-04-the-shims-at-their-screws-as-wide-as-the-mount.png)

## 5. The shims sliced for the printer

Make these slices bed_shims as it is drawn, at the shims' thicknesses and the mount kept. The slice is for printer_1, in its Print window, where Print a part goes on. ▶ Print, with control armed, is left to the reader.

![The shims sliced for the printer](screenshots/53-05-the-shims-sliced-for-the-printer.png)

## 6. A shim's thickness read against its design

On Fit, Measure is shown in Layers. bed_shims is drawn as the shims were sliced and shows each shim's thickness across its ring. Click one to bring up its row in Part › Feedback, on the slice Make these kept. Type what calipers read and press Enter to keep it. The reading is checked against the designed thickness within the default ± 0.20 mm, since bed_shims' print settings state none. The shim's line and label in the world take the page's colour for within.

![A shim's thickness read against its design](screenshots/53-06-a-shim-s-thickness-read-against-its-design.png)

## 7. After less before, and the range over the readings

Differences shows the pair after the shims less the pair before. History shows each reading's range against the bound for a stored mesh. The tilt is taken out and the bow is left.

![After less before, and the range over the readings](screenshots/53-07-after-less-before-and-the-range-over-the-readings.png)

## What this page does not show

- **Heating, probing and fitting.** They are done at the printer. The tour names them at their stages and does none.
- **A real bed's readings.** Every probe here is made up. The bench checklist's boxes take the real ones.
- **What changes on every run.** Moments are blanked in the pictures.

Run it yourself:

```sh
uv run pytest tests/e2e/test_level_a_bed.py --start-server   # this page alone
uv run apothecary test all                                   # with every browser test
```
