# 41 — The deck while a print streams

Written by `tests/e2e/test_deck_screens.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

The Stream Deck + has six screens, named along the top of its touch strip: the Bench, with both machines, then the chosen machine's Jog, Home, Print, Temps and Bed. A tap on a name shows that screen, and a knob pressed shows the next. While a print streams, the deck shows how far it is, the printer's heaters as a graph, and what each machine is doing on its key. The deck and the printer in this page are simulated. Each tap and press is the event a real deck reports.

**Runtime-bound.** It drives a real browser against a real server of its own, with one simulated deck whose layout is started. The simulated printer is pinned to its node. No HID device or serial port is opened and nothing reaches the network.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. A print begun brings Print forward

The simulated printer is streaming a kept file. The strip names the file, how far it is as a number and a bar, the stage and how long it has run. Print is lit among the six screens' names along its top. No time remaining is shown, since the job's record carries none. The third key is the screen's own and shows the print's number. The printer's key carries the print's bar. The print is paused where it is so the picture can be read.

![A print begun brings Print forward](screenshots/41-01-a-print-begun-brings-print-forward.png)

```
bench_coupon.gcode · 0%
printer_1 · paused · elapsed ‒:‒‒ · 4/6
```

## 2. A tap on Jog shows the knobs, which say a print holds the port

A tap on a name along the top of the strip shows that screen. The knobs' screen no longer looks live. What each knob moves is greyed, because the print holds the port and the server refuses a jog. The strip says so in the server's own words, as the window's line for the knobs does. Print was brought forward once for this print and is not brought forward again.

![A tap on Jog shows the knobs, which say a print holds the port](screenshots/41-02-a-tap-on-jog-shows-the-knobs-which-say-a-print-hol.png)

## 3. A knob pressed shows Home, where a turn moves nothing

Pressing a knob shows the next screen, and from the last screen the first. Home says where each axis stands and its switch as the last poll read it. The third key is HOME. Held a second, it homes every axis through the page's own path. The knobs move a machine on Jog alone. Turned here, they send nothing and the strip says so.

![A knob pressed shows Home, where a turn moves nothing](screenshots/41-03-a-knob-pressed-shows-home-where-a-turn-moves-nothi.png)

## 4. Temps draws the heaters as they rise

Temps shows the printer's hotend and bed over the last ten minutes. Each is drawn as it was read, with what it was asked to reach dashed and the newest reading written at the right. The graph is drawn from the polls anyone made, and the deck asks for nothing to draw it. Here the polls are the deck's own, made while the printer's control is armed. The third key is the hotend's number.

![Temps draws the heaters as they rise](screenshots/41-04-temps-draws-the-heaters-as-they-rise.png)

## 5. The Bench shows both machines

The first screen is both machines, half the strip each, with each machine's state, its numbers and its job's bar. The printer's control was let go first, as the Site's row says. An armed machine says so here with the time it has left. The knobs move nothing here.

![The Bench shows both machines](screenshots/41-05-the-bench-shows-both-machines.png)

```
Bench · printer_1 paused · cnc_router no reading
printer_1: hotend 200/200 · bed 60/60 · cnc_router: not polled yet · 1/6
```

## 6. A print that ended stays on Print until a touch

The print was cancelled. The strip says how it ended and after how long, and keeps saying it. Only a touch of this screen clears it.

![A print that ended stays on Print until a touch](screenshots/41-06-a-print-that-ended-stays-on-print-until-a-touch.png)

```
bench_coupon.gcode · 0%
printer_1 · cancelled (heaters and fan off, motors free) after ‒:‒‒ · tap to clear · 4/6
```

## What this page does not show

- **The clocks.** Print says how long a print has run, which differs on every run. The server draws that time into the strip's picture. Where it shows, the strip is greyed in the picture and its words are written under it, with the time as ‒:‒‒. The graph on Temps and the spark line on the printer's key are drawn from this run's polls, so their shape differs from run to run.
- **A real deck.** What only it shows is section J of the bench checklist (governance/qm/project/bench-checklist.md): a finger's tap on a name, a knob's press, the strip's brightness under a hand.
- **A cut, Home's and Bed's keys.** A router's job is the same record, and its screens are Cut, Status and Table. HOME and PROBE, held, send the page's own home and probe. tests/test_firmware_deck_control.py holds them.

Run it yourself:

```sh
uv run pytest tests/e2e/test_deck_screens.py --start-server   # this page alone
uv run apothecary test all                                    # with every browser test
```
