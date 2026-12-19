# 27 — The deck jogging the machines

Written by `tests/e2e/test_deck_jog.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

The Stream Deck +'s knobs jog the garage's machines through the control path the page's own pad uses. Control is armed in the Machine window or by two long presses of a machine's key, and DISARM lets it go. The same path holds the dialect's bounds, the machine's own stop, and UNLOCK after an alarm. The deck, the router and the printer in this page are simulated, so every step can be shown. A turn is the report a real deck sends.

**Runtime-bound.** It drives a real browser against a real server of its own, with one simulated deck whose layout is started. The simulated printer is idle. The printer and the simulated router are each pinned to its node. No HID device or serial port is opened and nothing reaches the network.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. The deck's layout, drawn by the server, with the router chosen

The top row's first two keys choose the machine. Each is a tile of what its machine is doing, and the chosen one is framed. The third key is the screen's own. On Jog it is STEP, which cycles the step. The bottom row holds the stops, one per machine, then a bright red STOP ALL last, nearest the knobs. The strip names the deck's six screens along its top, with Jog lit. Over each knob it says what the knob moves and where the tool is. Under them it says that the machine's control is disarmed.

![The deck's layout, drawn by the server, with the router chosen](screenshots/27-01-the-deck-s-layout-drawn-by-the-server-with-the-rou.png)

## 2. Disarmed, three turns of knob one move nothing

Control is armed in the Machine window, or by two long presses of the machine's key. Until then the strip says *disarmed* and nothing is sent. The router has not moved.

![Disarmed, three turns of knob one move nothing](screenshots/27-02-disarmed-three-turns-of-knob-one-move-nothing.png)

## 3. Armed, three turns jog X by 3 mm and the X key shows where the tool is

Each click is one `$J=G91 G21 X1 F1000`, GRBL's own jog line, sent through the same function as the page's pad. The X key reads the tool's new position from the next poll.

![Armed, three turns jog X by 3 mm and the X key shows where the tool is](screenshots/27-03-armed-three-turns-jog-x-by-3-mm-and-the-x-key-show.png)

## 4. The router's stop key stops it and disarms it

The step key made the last click 10 mm. The router's own stop key is the bottom row's second. It sends the router's soft reset whatever the latch says, and disarms the router. The spindle that was turning is off, and the next turn moves nothing until the router's control is armed again. The machine's own red button is faster, and stays the stop to reach for.

![The router's stop key stops it and disarms it](screenshots/27-04-the-router-s-stop-key-stops-it-and-disarms-it.png)

## 5. Two long presses of the router's key arm it, and DISARM is lit

The router's key is the top row's second. Hold it a second, let go, and hold it a second again. The first press says to press again within 5 s. The second arms the router's control for the latch's five minutes, as ⚙ Control in its Machine does. DISARM, the top row's last, is lit while any machine is armed.

![Two long presses of the router's key arm it, and DISARM is lit](screenshots/27-05-two-long-presses-of-the-router-s-key-arm-it-and-di.png)

## 6. DISARM lets go of every machine's control

The printer is armed in its own Machine meanwhile. Press DISARM once. Both machines' control is let go, the strip names them, and DISARM is grey with nothing armed. A turn moves nothing again.

![DISARM lets go of every machine's control](screenshots/27-06-disarm-lets-go-of-every-machine-s-control.png)

## 7. After a stop mid-move the router is in alarm, and UNLOCK is lit

The router is sent 100 mm along X slowly, and its stop key is pressed while it moves. The controller is in alarm, as a real one is after a reset mid-move, and UNLOCK lights in the middle of the bottom row. Armed again, a turn moves nothing, and the strip says to press UNLOCK.

![After a stop mid-move the router is in alarm, and UNLOCK is lit](screenshots/27-07-after-a-stop-mid-move-the-router-is-in-alarm-and-u.png)

## 8. UNLOCK sends $X, and the next turn moves the router

Press UNLOCK. It sends the router's `$X` through the latch. The alarm is cleared and the key is STOP JOG again. The next turn of knob one jogs X.

![UNLOCK sends $X, and the next turn moves the router](screenshots/27-08-unlock-sends-x-and-the-next-turn-moves-the-router.png)

## What this page does not show

- **A real deck or machine.** What only they show is section J of the bench checklist (governance/qm/project/bench-checklist.md): the knobs' feel, a gantry that stops, which stop is faster. The machine's own red button is faster than the deck's stop key, and the docs say so.
- **The printer.** The same turns jog it as `G91`, `G1 .. F3000`, `G90`. Its fourth knob extrudes within the bound the firmware guide names. tests/test_firmware_deck_control.py holds both.
- **The strip's picture, armed.** The server draws the time an armed control has left into the strip, and that time differs on every run. After the first step the strip is greyed in the pictures. The window writes the strip's words under it, with the time blanked there as everywhere.

Run it yourself:

```sh
uv run pytest tests/e2e/test_deck_jog.py --start-server   # this page alone
uv run apothecary test all                                # with every browser test
```
