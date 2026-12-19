# 32 — A quiet board, and a router's pins

Written by `tests/e2e/test_working_space.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

Two values are read here as the Workspace's table reads them from the site's evidence. A board that has not answered lately is last heard at its last answer. Each of its values is last known then, not at the poll that last changed it, because every answer says a value again. A value that is a list, such as the pins a router's poll says are on, reads as its items, or none. [Page 18](18-the-working-space.md) is the window from each of its doors. [docs/working-space.md](../docs/working-space.md#the-window) is the reference.

**Runtime-bound.** It drives a real browser against a real server of its own, the same as page 18's. That server has the simulated Ender, printing and answering every poll, and no router. So the site's document, as the page reads it, is given what neither can say. In that document, printer_1's board last answered ten minutes ago and its state last changed two hours ago. cnc_router's pins are X and Z, then none. What the window makes of that document is its own. It needs no network and opens no serial port.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. printer_1 not heard for ten minutes: last heard, and its state last known, then

Choose ⊞ Windows › Workspace, maximised by a double-click on its tab. printer_1's board last answered ten minutes ago, and its row says last heard then. Its state's row says last known at that same moment, not two hours ago when a poll last changed the state, because each answer says the state again. Its other rows were heard now.

![printer_1 not heard for ten minutes: last heard, and its state last known, then](screenshots/32-01-printer-1-not-heard-for-ten-minutes-last-heard-and.png)

```
printer_1
printing · hotend … °C · bed … °C
last heard … · no camera
printer_1's hour ›
state	printing	measured by its poll	last known …
```

## 2. A router's pins read as their items

cnc_router's pins row is at the foot of the table in the picture above. The pins its poll's `Pn:` says are on, X and Z, read as their items, as its Machine's Status card reads them.

```
pins	X · Z	measured by its poll	now
```

## 3. No pin on reads as none

The window asks for the site's document again every five seconds, and the next says no pin is on. The row reads none, as the Status card does, and not a blank cell.

![No pin on reads as none](screenshots/32-03-no-pin-on-reads-as-none.png)

```
pins	none	measured by its poll	now
```

## What this page does not show

- **A board going quiet at the bench.** The simulated printer answers every poll. A board unplugged is the bench's ([governance/qm/project/bench-checklist.md](../governance/qm/project/bench-checklist.md)).
- **A switch held.** The pins a real router reports are its switches and its probe. Section I of [governance/qm/project/bench-checklist.md](../governance/qm/project/bench-checklist.md) presses each.
- **What changes on every run.** The moments and a temperature to its tenth are blanked in the pictures and left out of the words.

Run it yourself:

```sh
uv run pytest tests/e2e/test_working_space.py --start-server   # this page alone
uv run apothecary test all                                     # with every browser test
```
