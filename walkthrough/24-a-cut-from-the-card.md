# 24 — A cut from the card

Written by `tests/e2e/test_router_ui.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

This page goes once round the router's Cut card. The coupon is chosen under makes, and its toolpath is written, drawn on the table and kept as the router's plan. Control is armed and the work zeroed. The cut is streamed, held, resumed and cancelled. The card shows each control once what it needs holds, and not before. [docs/cnc.md](../docs/cnc.md) is the router's reference and [docs/cam.md](../docs/cam.md) the toolpath's. [Page 20](20-a-part-through-the-router.md) runs the same loop in this process, and [page 21](21-a-toolpath-previewed.md) the preview's core.

**Runtime-bound.** It drives a real browser against a real server of its own. The router is the simulated GRBL controller on a fake port, pinned to cnc_router's controller as the garage's real one is. Its moves take a twentieth of real time. Nothing opens a real port. The real router is section I of [governance/qm/project/bench-checklist.md](../governance/qm/project/bench-checklist.md).

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. cnc_router's Cut, opened: makes, and Choose File

Choose cnc_router in Site, press Open in its Device line, then choose Panels › Windows › Machine view on the canvas ring. The router's Machine and its windows are laid out together. Its Cut card offers the two ways in and nothing else yet: a part under makes, or a CAM post's file from Choose File. The status line says so.

![cnc_router's Cut, opened: makes, and Choose File](screenshots/24-01-cnc-router-s-cut-opened-makes-and-choose-file.png)

## 2. router_coupon under makes: Toolpath, and Keep as plan

Choose the coupon on the router's table under makes. Toolpath is there, since the part says how it is cut, and Keep as plan, since there is something to keep. ▶ Cut is not, since there is no file yet.

![router_coupon under makes: Toolpath, and Keep as plan](screenshots/24-02-router-coupon-under-makes-toolpath-and-keep-as-pla.png)

## 3. Toolpath writes the coupon's cut: kept, chosen, said, and drawn on the table

Toolpath writes the cut from what the coupon declares, in GRBL's dialect, then keeps and chooses it. The file's row, its ✕, the preview and ▶ Cut are there now, with ▶ Cut greyed until control is armed. The card says each operation with its passes and what it bored to the tool. Toolpath draws the path it wrote, all of it, on the table from the router's work zero. The Machine view, pressed again, frames the world on it.

![Toolpath writes the coupon's cut: kept, chosen, said, and drawn on the table](screenshots/24-03-toolpath-writes-the-coupon-s-cut-kept-chosen-said-.png)

## 4. Keep as plan keeps the part and the file as the router's plan

The plan row says what is kept and when. cnc_router's Machine chooses the coupon and its toolpath whenever it opens, its board connected or not.

```
Kept <moment>: router_coupon, router_coupon-cnc_router.nc
```

## 5. ⚙ Control armed: the pad, Probe table offered, and the work zeroed

⚙ Control arms the latch for five minutes of activity and opens the control pad, a loud window beside the world. The Table map's Probe table goes now. It moves the machine, so it was greyed until the latch was armed. With the tool jogged over the stock's corner, the pad's XYZ zero here makes that the work zero, and the drawn path moves with it.

![⚙ Control armed: the pad, Probe table offered, and the work zeroed](screenshots/24-05-control-armed-the-pad-probe-table-offered-and-the-.png)

## 6. ▶ Cut streams it: Pause and Cancel while it runs, the operation named

▶ Cut asks first, then streams the file one line per ok. The progress line names the operation and the pass the cut is in, and the badge in the world says the cut. Pause and Cancel are there while it runs. ▶ Cut waits, disabled, until it ends.

![▶ Cut streams it: Pause and Cancel while it runs, the operation named](screenshots/24-06-cut-streams-it-pause-and-cancel-while-it-runs-the-.png)

## 7. Pause holds the controller: Resume takes Pause's place

Pause is GRBL's feed hold. The controller stops where it is and nothing more is fed. The state card says Hold, and Resume stands where Pause did.

![Pause holds the controller: Resume takes Pause's place](screenshots/24-07-pause-holds-the-controller-resume-takes-pause-s-pl.png)

## 8. Cancel, pressed twice: the cut ends, and the card is at rest with its history

Cancel asks to be pressed again, then holds and resets the controller. The queue empties and the spindle is off. The progress line says cancelled, and the job is in the card's history and in Site's Jobs. ▶ Cut is offered again, with the file still chosen.

![Cancel, pressed twice: the cut ends, and the card is at rest with its history](screenshots/24-08-cancel-pressed-twice-the-cut-ends-and-the-card-is-.png)

## What this page does not show

- **The real router.** Every line here goes to the simulated controller. The bench checklist's section I is the same cut on the AnoleX.
- **The toolpath's numbers.** [Page 20](20-a-part-through-the-router.md) shows what Toolpath writes, pass by pass, and the holes bored to the tool.
- **A cut run to its end.** The cut is held, resumed and cancelled, so the card's three verbs are seen. A cut that ends is a job done, listed the same way.
- **What changes on every run.** Moments, the lines streamed and the tool's position are blanked in the pictures.

Run it yourself:

```sh
uv run pytest tests/e2e/test_router_ui.py --start-server   # this page alone
uv run apothecary test all                                 # with every browser test
```
