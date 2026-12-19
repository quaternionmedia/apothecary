# 26 — The Stream Deck +

Written by `tests/e2e/test_deck.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

An Elgato Stream Deck + stands at the garage's bench and is found on USB. Its keys and its touch strip are drawn from here, and its keys, knobs and touches are heard. The deck in this page is simulated, so every step can be shown. The device's own reports are the same events.

**Runtime-bound.** It drives a real browser against a real server of its own, with one simulated deck under the simulated serial engine. No HID device is listed or opened and nothing reaches the network.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. The stream_deck piece's Open Deck opens the Deck window

The Stream Deck + stands on the bench's right end. Press Open Deck on its piece. The Deck window opens on the one deck found, a simulated one, named with Elgato's vendor id and the model's product id. Nothing is drawn on it yet.

![The stream_deck piece's Open Deck opens the Deck window](screenshots/26-01-the-stream-deck-piece-s-open-deck-opens-the-deck-w.png)

## 2. A program draws its eight keys and its strip

A PUT to the deck's routes sets each key and the strip: a label on a colour, drawn here and sent as the JPEG the device takes. A deck cannot be asked what it shows, so the window shows what was sent. The strip's two lines are written under its picture, where they can be read and selected.

![A program draws its eight keys and its strip](screenshots/26-02-a-program-draws-its-eight-keys-and-its-strip.png)

## 3. A key pressed, knobs turned and pressed, the strip tapped

Key 3 is pressed, knob 1 turned two steps clockwise, knob 0 one step the other way, knob 2 pressed and the strip tapped. Each is the event a real deck reports. The window lists them newest first and the server keeps them, where a program reads them with `GET /firmware/decks/{id}/events`. The strip's tap carries its position in the strip's own pixels, 800 across.

![A key pressed, knobs turned and pressed, the strip tapped](screenshots/26-03-a-key-pressed-knobs-turned-and-pressed-the-strip-t.png)

## 4. A key held down is marked in the window

Key 5 is down and not yet let go. Its picture is outlined for as long as it is held, as a pressed knob's is. A press, a turn's direction and a touch's place on the strip are each lit for a moment as they are heard. The window answers a hand on the deck as well as listing it.

![A key held down is marked in the window](screenshots/26-04-a-key-held-down-is-marked-in-the-window.png)

## What this page does not show

- **A real deck.** What only a deck shows is section J of the bench checklist (governance/qm/project/bench-checklist.md): its screen, its knobs' feel, the udev rule.
- **The knobs jogging a machine.** That is the controller (docs/stream-deck.md).

Run it yourself:

```sh
uv run pytest tests/e2e/test_deck.py --start-server   # this page alone
uv run apothecary test all                            # with every browser test
```
