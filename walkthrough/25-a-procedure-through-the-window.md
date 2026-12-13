# 25 — A procedure through the window

Written by `tests/e2e/test_procedure_window.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

The Procedure window takes a site's procedure step by step on the simulated bench. GO fires a step and opens the section its member works in. A step's node is a door to the window its work is in. A machine's step is refused in the member's words, the latch is armed through its door, and the step fires again. The Family view adds Members and Deliveries. [docs/family.md](../docs/family.md) is the reference, and [page 23](23-a-procedure.md) runs a procedure in this process.

**Runtime-bound.** It drives a real browser against a real server of its own, the family's own members hosted in it. The simulated Ender stands idle on a fake port, pinned to printer_1's mainboard. The simulated devkit is on another, flashed by the scripted arduino-cli. Nothing opens a real port.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. The Procedure, beside the world: the steps

The garage has a procedure, so the Procedure stands unasked at the foot of the column beside the world, under Pictures. The world keeps its room. Each step has its number, its discipline and its node, a door to the window its work is in. The first stands by with its GO, and the rest wait.

![The Procedure, beside the world: the steps](screenshots/25-01-the-procedure-beside-the-world-the-steps.png)

## 2. GO on a step of your own: done, and the next stands by

The first step hands nothing to a member, so it is done by hand. Its GO says it was done, and the flash stands by.

```
1 done · 2 standing by
```

## 3. A node's door with its board not connected: why not, said

esp32_blink's board is pinned but not connected until a port runs its sketch. Its door opens no window, and the status line says so.

```
esp32_blink's board is pinned to a board, but not connected: connect it, or ⟳ Rescan in its Device section
```

## 4. GO flashes the devkit through the board member, and its door opens its Machine

GO hands the flash to the board member, which builds the sketch and uploads it to the devkit's port. The step is done once that work ends, and the outcome says what the member answered. The devkit's port now runs the sketch, so the node's door opens its Machine, a tab beside Pictures. No Machine was open when the step fired, so the fire opened nothing.

![GO flashes the devkit through the board member, and its door opens its Machine](screenshots/25-04-go-flashes-the-devkit-through-the-board-member-and.png)

## 5. GO hears its hello: the Log opens, where the Machine is open

The board member listens on the port for the sketch's hello, and the step is done once it is heard. The devkit's Machine is open, so the fire opens its Log, the section the member works in.

![GO hears its hello: the Log opens, where the Machine is open](screenshots/25-05-go-hears-its-hello-the-log-opens-where-the-machine.png)

## 6. The printer's step, refused: the member's words, and the node's door after them

Press GO on the printer's step with its control down. The machine member refuses it in its own words, and the node's door stands right after them, one press from the latch. The step may be fired again.

![The printer's step, refused: the member's words, and the node's door after them](screenshots/25-06-the-printer-s-step-refused-the-member-s-words-and-.png)

## 7. The door opens the printer's Machine; ⚙ Control armed there

The printer's Machine comes to the front, and the devkit's stays open beside it. ⚙ Control arms the latch for five minutes of activity and opens the control pad. GO never does.

![The door opens the printer's Machine; ⚙ Control armed there](screenshots/25-07-the-door-opens-the-printer-s-machine-control-armed.png)

## 8. GO again: homed through the member, its Status open, and the next step stands by

Armed, the step goes through. The machine member homes the printer, and the fire opens the Machine's Status. The next step waits for the printer idle in the log, which the homing's poll writes, so it stands by.

![GO again: homed through the member, its Status open, and the next step stands by](screenshots/25-08-go-again-homed-through-the-member-its-status-open-.png)

## 9. The Family view: Members and Deliveries

Panels › Windows › Family view lays the Procedure tall beside the world, with Members and Deliveries under it. Members lists the hub's own three. machine and board, hosted here, are doors, and camera, a pull member, is a name. Deliveries is the hub's audit, newest first. It lists each step's delivery, the member that took it and how it was answered. The member's name there is the same door.

![The Family view: Members and Deliveries](screenshots/25-09-the-family-view-members-and-deliveries.png)

## 10. A member's name is a door: board's opens the devkit's Machine

A member hosted here leads to the window of the node its next step names, or the last it worked on when none is left. Press board's name to open esp32_blink's Machine. The printer's Machine stays open beside it as a red tab of its own. Its pad, armed since step 7, stays armed.

```
esp32_blink's Machine in front again, printer_1 (armed) kept open beside it
```

## 11. Start over counts what came before no more; the ring's GO and Start over do the same

Start over puts every step back, and what came before stays in the log. On the canvas ring, Panels › Family › Procedure › GO fires the step the window offers it on, and its Start over is the window's.

```
1 standing by
```

## What this page does not show

- **Members beside the hub.** carlos and joe are not started here, so the family is the hub's own three. No member's name opens a page in a new tab.
- **The camera's work.** A camera is a pull member that a page reads. No step here fires one.
- **What each member answered, beyond the audit's recent deliveries.** The hub keeps a few of them. A step shows the outcome of its own last fire.
- **What changes on every run.** Moments, how long a member took to answer, the devkit's log and the flash's output are blanked in the pictures.

Run it yourself:

```sh
uv run pytest tests/e2e/test_procedure_window.py --start-server   # this page alone
uv run apothecary test all                                        # with every browser test
```
