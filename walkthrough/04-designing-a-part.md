# 04 — Designing a part

Written by `tests/e2e/test_part_loop.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

A part is chosen from its ring, and a size is moved, checked and applied. Apply draws the part in this tab with what it measures beside what it declares, and a reload draws it again. OpenSCAD's refusal is shown by line, then put back, undone and redone. A second round types the size, draws an earlier apply from the cache, keeps a staged size over a reload and applies in two tabs at once. The parameters and the part's SCAD are one draft. A control rewrites its line, and Apply renders the text. Every step uses the page's own controls.

**Runtime-bound.** It drives a real browser against a real server of its own. The server's OpenSCAD is the one every test server runs, wrapped by the test. The wrapper refuses a cube of 60 mm or more, as an assertion at the SCAD's size line would. So the error met is OpenSCAD's own shape. The server's cache of variants is a temporary folder. It needs no network, and refuses one.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. Part › Edit opens the part's editor at what is drawn

In the universe, /viewer/sites/apothecary, every part is a leaf. Choose calibration_cube's row in Site, then Part › Edit on its ring, then Panels › Windows › Part view. Parameters, under Selected, starts from what is drawn, the part's own STL as its params sidecar records it. What that STL measures is beside the envelope the part declares. Nothing marks the saved part. The view is brought to the part by hand, with a drag and the wheel.

![Part › Edit opens the part's editor at what is drawn](screenshots/04-01-part-edit-opens-the-part-s-editor-at-what-is-drawn.png)

```
envelope 10 × 10 × 10 mm · measured 10 × 10 × 10 mm
```

## 2. A size dragged is checked once the slider rests

Drag the size slider through 5 values without a pause. Its line in the part's SCAD, in the editor below, is rewritten as it moves and keeps its comment. The size is checked once, when the slider rests, against the part's own model and the envelope it would produce. Nothing is rendered yet.

![A size dragged is checked once the slider rests](screenshots/04-02-a-size-dragged-is-checked-once-the-slider-rests.png)

```
1 change staged, valid → 30.00 × 30.00 × 30.00 mm
size = 30;              // [10:1:50] Cube size in mm
```

## 3. Apply draws the variant, marked as not saved

Press Apply. The text is rendered into the cache of variants and drawn in this tab at that size, grown from where the part stood. What it measures is beside the envelope the part declares, and Selected's Footprint follows it. The editor's amber edge, an amber dot over the part in the world and the status line say it is an applied variant and not the saved part.

![Apply draws the variant, marked as not saved](screenshots/04-03-apply-draws-the-variant-marked-as-not-saved.png)

```
calibration_cube regenerated: an applied variant, not saved; Save in the SCAD editor, or Part › Save, keeps it in git
envelope 30 × 30 × 30 mm · measured 30 × 30 × 30 mm
```

## 4. A reload draws what the tab applied, marked at a glance

The tab's address keeps the variant, so a reload, a bookmark or a link draws it again, and no other tab is touched. The universe opens facing its largest continent, so the view is turned to calibration_cube. With nothing selected, the amber dot over calibration_cube says it is drawn from a variant and not the saved part.

![A reload draws what the tab applied, marked at a glance](screenshots/04-04-a-reload-draws-what-the-tab-applied-marked-at-a-gl.png)

## 5. Reopened, the editor starts from the variant

Choose Part › Edit again. The size slider stands at 30.00 mm and the measured bounds are the variant's. Nothing is staged.

## 6. OpenSCAD's refusal, by line, drawn greyed

Stage a size of 70 mm. This run's OpenSCAD is the test's stand-in, which refuses a cube of 60 mm or more where a real OpenSCAD renders it. Like a snapshot, it says the error and still writes the geometry it built, which is a failed render and never a variant. Apply lists OpenSCAD's words by file and line under the stage bar, marks the line in the part's source below and carries them on the status line. What OpenSCAD built is drawn greyed where the part stands, under a red flag naming the line. Part › Save refuses it in the same words. The refused size is still staged. Walkthrough 06 meets a refusal of the SCAD's own.

![OpenSCAD's refusal, by line, drawn greyed](screenshots/04-06-openscad-s-refusal-by-line-drawn-greyed.png)

```
Error: STL generation failed: OpenSCAD said an error after writing part of it (calibration_cube.scad, line 19: Assertion '(size < 60.0)' failed: "it fits the bed"); what it built before the error is drawn greyed, flagged at line 19 -- a failed render, never a variant
```

## 7. Part › Revert puts back what was staged

Choose Part › Revert on calibration_cube's ring. The refused size is put back to what is drawn, 30.00 mm. The greyed failure is gone and nothing is staged. Part › Defaults is the way to the saved part.

```
calibration_cube: what was staged is put back to what is drawn; nothing is staged (⌗34)
```

## 8. Ctrl+Z and Redo step the draft back and forward

Press Ctrl+Z with the focus on the slider. The Revert is undone and 70 mm is staged again, in its box and its line together, since this is the SCAD editor's own history. Press the editor's Redo, under Apply. Nothing is staged again. Part › History holds the same two.

```
calibration_cube: its draft one step forward again, nothing staged against what is drawn
```

## 9. Part › Defaults, then Part › Apply: the saved part again, for nothing

Choose Part › Defaults on calibration_cube's ring. The part's SCAD as saved is back in its editor with its numbers, and the status line names Apply. Part › Apply renders nothing, since the cache already holds the saved part, and draws it. The amber marks are gone, and the address names no variant.

![Part › Defaults, then Part › Apply: the saved part again, for nothing](screenshots/04-09-part-defaults-then-part-apply-the-saved-part-again.png)

```
calibration_cube from the cache, nothing rendered: drawn as saved
```

## 10. Round two, the size typed in its box

Type a second size, 47.50 mm, a key at a time in the box beside the slider. It is checked once. Choose Part › Apply on the part's ring, which renders, draws and marks it as the editor's Apply does. Then press the bar's Revert, which reads Defaults once nothing is staged, and Apply. The saved part is drawn again and nothing is rendered.

```
calibration_cube from the cache, nothing rendered: drawn as saved
```

## 11. Recent applies draws an earlier one again, from the cache

Recent applies, in History, a tab beside Parameters, lists this tab's applies of calibration_cube, newest first. Choose the first round's, 30.00 mm. It is drawn again from the cache of variants, and nothing is rendered.

![Recent applies draws an earlier one again, from the cache](screenshots/04-11-recent-applies-draws-an-earlier-one-again-from-the.png)

```
calibration_cube: drawn again from the cache, the variant applied then; nothing rendered
envelope 30 × 30 × 30 mm · measured 30 × 30 × 30 mm
```

## 12. A size staged and not applied is kept over a reload

Stage a size of 20 mm without applying it, then reload the page. The browser asks before leaving. The status line names the part with work kept. Part › Edit puts the size back, staged in its line and its control and not drawn. Revert discards it.

```
Put back from before the reload: its SCAD edited, size 20. Apply draws it. Revert discards it.
```

## 13. Two tabs apply at once, and each draws its own

Open a second tab of the same page. This tab stages 24.00 mm and the other 36.00 mm, and both press Apply without waiting. Each renders into a file of its own and draws its own variant, before and after a reload. The picture is the first tab, reloaded, with its editor open and the view brought to the cube by hand.

![Two tabs apply at once, and each draws its own](screenshots/04-13-two-tabs-apply-at-once-and-each-draws-its-own.png)

## What this page does not show

- **Editing the SCAD.** The part's source is in the editor below its parameters, with its refused line marked there. Walkthrough 06 edits it.
- **A variant kept for good.** An applied variant lives in its tab's address and in the cache, which keeps the most recently drawn of each part. Walkthrough 06 saves one as a variant in git.
- **Which OpenSCAD measured.** The editor says whether the measured bounds are OpenSCAD's own summary of the render or were read off the STL. That depends on the machine's OpenSCAD, so the words here leave it out.
- **What changes from machine to machine.** A variant's key is a hash of what made it, its OpenSCAD included. The address that carries the key is in neither the pictures nor the words.

Run it yourself:

```sh
uv run pytest tests/e2e/test_part_loop.py --start-server   # this page alone
uv run apothecary test all                                 # with every browser test
```
