# The Stream Deck +

An Elgato Stream Deck + has eight LCD keys in two rows of four, a touch strip under them
and four knobs under those. Apothecary finds one on USB, draws its keys and its strip,
and hears its keys, knobs and touches. The part that stands on the garage's workbench is
[parts/stream_deck_plus](../parts/stream_deck_plus/README.md). The code that speaks to
the device is `apothecary/firmware/deck.py`.

## Setting up

The Python package is an optional dependency, and the HID library is the system's:

```bash
uv sync --extra deck                    # python-elgato-streamdeck (MIT, no Python dependency of its own)
sudo apt install libhidapi-libusb0      # Debian and Ubuntu: the hidapi the package loads with ctypes
uv run apothecary firmware decks        # the decks found; none is opened
```

`apothecary check` and the Bench's toolchain card list the module, **Stream Deck +**,
with its two tools as found and what each missing one needs. Its Install is refused and
says the same: nothing here fetches a package or a system library. Without either tool
the module is not installed, and `GET /firmware/decks` answers `{"decks": [], "problem":
"..."}` naming what to install. The rest of apothecary works as before.

**The udev rule.** The library opens the deck through libusb, and the deck's USB device
is root's to write, so an account that is not root needs a udev rule. Elgato's vendor id
is `0x0fd9` and the Stream Deck +'s product id is `0x0084`. The library's documentation
gives this rule, for every Elgato deck:

```bash
printf 'SUBSYSTEMS=="usb", ATTRS{idVendor}=="0fd9", GROUP="users", TAG+="uaccess"\n' | sudo tee /etc/udev/rules.d/10-streamdeck.rules
sudo udevadm control --reload-rules     # then unplug the deck and plug it in again
```

Without the rule the deck is listed and not opened. `GET /firmware/decks/{id}` answers
503 naming the rule, and the Deck window says the same.

Apothecary connects to nothing off this machine for the deck. The library enumerates and
reads HID reports through the system's hidapi, and the process stays under the guard of
`apothecary/stays_local.py`.

## What is found, drawn and heard

- **Found.** The library's enumeration finds a deck by Elgato's vendor id and the Stream
  Deck +'s product id. A deck of another model is not listed. Listing opens nothing. A
  deck is opened by the first thing that acts on it (a key set, the events read, a
  controller started) and stays open until `POST /firmware/decks/{id}/release`.
- **Drawn.** A key is 120 by 120 pixels and the strip 800 by 100, each a JPEG, as the
  device takes them. A label is a line of text on a colour (`black`, `grey`, `blue`,
  `green`, `amber`, `red` or `#rrggbb`) with an optional smaller line under it, drawn
  with Pillow. The controller below draws more, each from an `art`, a plain description
  kept with the words it says (`firmware/deck_draw.py`):
  - a key as a tile: a title on a band of colour, a number, a line under it and a spark
    line or a bar at its foot;
  - the strip as a screen: the screens' names along its top, and a body of four panels,
    a graph, a progress bar, a bed's mesh or two machines side by side.

  A deck cannot be asked what it shows, so what was sent is kept: its words, its art and
  a short digest of the picture, `v`. `GET /firmware/decks/{id}/keys/{n}/image` and
  `.../strip/image` serve it.
- **Heard.** Each report becomes an event with a sequence number. The last two hundred
  are kept, and `GET /firmware/decks/{id}/events?since=N` reads the ones after N.

| Event | What it carries |
|---|---|
| `key` | a key's index 0 to 7, pressed or released |
| `knob-turn` | a knob's index 0 to 3 and so many steps, negative counter-clockwise |
| `knob-press` | pressed or released |
| `touch` | the strip tapped, held or dragged, with its coordinates in strip pixels, and the drag's end |

```
GET  /firmware/decks                           → the decks found (nothing is opened)
GET  /firmware/decks/{id}                      → one as drawn: keys, strip, brightness, last event
PUT  /firmware/decks/{id}/keys/{n}             {"text": "X+", "small": "1 mm", "colour": "blue"}
PUT  /firmware/decks/{id}/strip                {"text": "cnc_router", "colour": "green"}
PUT  /firmware/decks/{id}/brightness           {"percent": 60}
GET  /firmware/decks/{id}/keys/{n}/image       → the JPEG last sent to a key
GET  /firmware/decks/{id}/strip/image
GET  /firmware/decks/{id}/events?since=N       → what was heard
POST /firmware/decks/{id}/events               a simulated deck's event, given (a real deck: 409)
POST /firmware/decks/{id}/release              → let go of the device
```

## A deck lost and found

A deck that leaves USB for a moment comes back as another device at the same place.
`Deck.mend` opens it again and sends it every key, the strip and the brightness as they
were last drawn. What listened to it goes on listening. The layout looks at its deck twice a second and mends it as soon as it is back. A draw
that fails mends the deck and is sent once more. `GET /firmware/decks/{id}` mends a deck
no layout runs on.

While the deck is gone its state says `"alive": false` with when it was lost, a draw
answers 503 in words, and the Deck window says the deck is not answering. `"mended"`
counts the times. A key held when the deck went, or a first long press, is forgotten.

## In the page

The **Deck** window shows the first deck found. Open it with ⊞ Windows › Deck, the
ring's Panels › Tools › Deck › Deck, or **Open Deck** on the garage's `stream_deck`
piece (its ring's Deck). It shows the deck's eight keys and its strip as the images last sent to them
(`–` where nothing has been drawn from here), its four knobs, and the events it has
heard, newest first.

**Following the deck.** While the window is in front it follows the deck every second
and a half, which opens the deck, and asks for its events four times a second between.
So what is heard is shown as it happens.

**Pressing it.** A simulated deck is pressed from the window: a key, a knob turned a
step either way or pressed, the strip tapped. Each is the event a real deck reports,
posted to the deck's routes. For a real deck those controls are off.

**The strip's words.** Under the strip's picture the window writes the strip's two
lines as the server drew them, as text to read and select. Where the line under the
screen says more (what the layout said last, a refusal), the window writes that too.

[Walkthrough 26](../walkthrough/26-the-stream-deck.md) goes round the window, written by
`tests/e2e/test_deck.py`.

### What the Deck window would be refused

The knobs' state carries `can`: for each of the window's controls, whether its route
would take it now, as `{"ok", "why", "kind"}`, in the shape a port's answer has
([firmware.md](firmware.md#what-a-command-would-be-refused-for)). The state is `GET
/firmware/decks/{id}/control`, and each running layout's is in `GET
/firmware/decks/control`.

| Control | What it is |
|---|---|
| `knobs.start`, `knobs.stop` | ▶ Knobs |
| `knobs.machine`, `knobs.step`, `knobs.screen` | a machine, a step, a screen chosen |
| `inject` | a simulated deck's key, knob or strip |
| `here`, asked with `?port=` | a Control pad's Knobs here for that port's machine |

`kind` says what stands in the way:

| `kind` | What stands in the way |
|---|---|
| `name` | no deck's name |
| `found` | no such deck |
| `offline` | the deck library or the HID library is missing, the deck's last opening failed, or it is lost on USB and not back |
| `idle` | the knobs are not started |
| `kind` | a real deck, which reports for itself |
| `machine` | no machine of the deck's has its board on that port |

Each is a predicate in `firmware/can.py` that the deck's routes raise from, so the
answer and the refusal are one check. `tests/test_deck_can.py` puts the deck in each
condition and requires `ok: false` exactly where the route answers 4xx or 5xx.

Asking opens no deck. A deck not yet opened is judged by its listing. A deck whose
opening failed is judged by that failure until it opens, and the window's own look at
the deck tries it again every beat. An open deck lost on USB is opened again if it is
back, as every route that names it does first.

The window greys each control the answer refuses, with the reason in its title
(`static/can.js`). With no deck found, or no answer yet, every control is refused for
that. A Control pad's 🎛 Knobs here is greyed from the same answer for its port.

## The controller

The knobs jog the garage's two machines. `apothecary/firmware/deck_control.py` runs one
layout on a deck.

**Keys 0 and 1, PRINTER and ROUTER,** choose the machine. Held twice, they arm its
control (below). Each is a tile of what its machine is doing, on every screen:

- the printer's hotend as read, its bed, and a spark line of both over the last ten
  minutes, or the router's state and its spindle;
- a job's bar in place of the spark line;
- a band in its state's colour: red in alarm, amber when it asks something of the
  operator or a job is held, green while it works or its control is armed;
- the time its control has left, while it is armed;
- a white frame on the chosen machine.

**Key 2** is the screen's own (below).

**Key 3, DISARM,** lets go of every machine's control at one press. It is red while any
is armed. It stops nothing: a move under way finishes.

**Key 6** depends on the chosen machine:

- **UNLOCK**, amber, while the chosen router is in alarm. It sends the router's `$X`
  through the latch, moves nothing, and keeps the position the controller believes. A
  knob turned while the router is in alarm says to press it.
- **STOP JOG** on a router out of alarm (GRBL's jog cancel, which keeps the position),
  and **QUICKSTOP** on the printer (`M410`). Each stops the move under way and no more.
  Neither needs control armed. Each is sent at once, ahead of any turn still waiting,
  which is then not sent.

The deck asks a machine nothing while its control is let go, and a stop lets it go. So
after a stop mid-move, UNLOCK lights from the next poll by anyone: the router's Machine,
a program, or the deck once armed again.

**The bottom row's stops** are of two classes:

- 4 **STOP printer_1** and 5 **STOP cnc_router** each stop that machine alone.
- 7 **STOP ALL**, last and nearest a hand resting on the knobs, stops every machine this
  server knows of, each by its own dialect's stop and all at once. That is the garage's
  two, and any other board that answered as a printer or a router.

**The knobs**, on the Jog screen alone (below):

- Knobs one to three jog X, Y and Z by their steps of the chosen size.
- The fourth turns the router's spindle speed in steps of 1000 rpm, or extrudes 1 mm a
  step on the printer. The spindle is turned only from a reading a few seconds old at
  most, and never down to nothing. Off is the Machine's, or a stop.
- On a router with its rotary fitted ([docs/cnc.md](cnc.md#the-rotary-axis)), the fourth
  on Jog turns the rotary instead: 1°, 10° or 90° a step for the steps 0.1, 1 and 10,
  at 1000° a minute, one jog as the pad's **Turn A** sends. Its panel says A, where it
  stands and the degrees a step. A turn of more than a turn in one jog is refused, and
  so is any where the site says no rotary is fitted. On Cut it is the spindle's still.
- A turn made while the machine was busy with something else, a home or a probe, is
  dropped once it is two seconds old, and the strip says so. It is never sent when the
  machine comes free.

**The machines are found by where they are pinned.** The printer and the router are the
boards pinned to the garage's `printer_1` and `cnc_router`. With nothing pinned there and
plugged in, each is the one board of its kind this server knows, wherever it is pinned.
Two of a kind and no pin is no machine for the knobs, and both of them for that kind's
stop key.

The Jog screen says which machine is chosen, whether its control is armed and for how
long, the machine's newest poll, the deck's own or anyone's, the step, and what the last
turn did or why it did nothing.

## The screens

The deck has six screens, named along the top of its strip, each name a sixth of the
strip. `apothecary/firmware/deck_screens.py` holds what each says and how a touch moves
between them, and `deck_control.py` holds which is showing. The first is both machines'.
The other five are the chosen machine's, named as that machine calls them:

| Screen | printer_1 | cnc_router | Key 2 | What it shows |
|---|---|---|---|---|
| `bench` | Bench | Bench | a readout | Both machines, half the strip each: its state, its numbers and its job's bar. |
| `knobs` | Jog | Jog | **STEP** | X, Y, Z and the fourth quantity over their knobs, the step, what the last turn did. The one the deck starts on. |
| `home` | Home | Home | **HOME** | Each axis where it stands and its switch: a printer's endstop as its last poll read it, a router's homing as its controller says it will seek, and whether the server has seen its switch. |
| `progress` | Print | Cut | the job's number | The job, how far it is, its stage and how long it has run. |
| `status` | Temps | Status | the hotend's, or the spindle's | A printer's hotend and bed as a graph of the last ten minutes; a router's state, pins, spindle and work zero. |
| `bed` | Bed | Table | **PROBE** | The newest reading of the bed or the table: its mesh as coloured cells, its range, when it was taken and how warm the bed was; a reading under way, its stage. |

**Moving between them.**

- **Tap** a name, or long-press it, to show that screen.
- **Press a knob** to show the next screen, and from the last, the first.
- **Swipe** left to show the next screen, right for the one before. A swipe stops at
  either end and does not come round.

A swipe is the strip's drag event (`{"kind": "drag", "x", "y", "x_out", "y_out"}`, where
`x` and `y` are where the finger went down and `x_out` and `y_out` where it came up) of
200 pixels or more along the strip's 800. A shorter drag moves nothing.

None of these sends a line to a machine or asks one for a poll. Every key but key 2 is
the same on every screen. Choosing the other machine keeps the screen.

**The knobs move a machine on Jog alone.** On any other screen a turn sends nothing, and
the strip says so. The one exception is a router's fourth knob
on Cut, which turns its spindle there too.

**Key 2 is the screen's.**

- On Jog it is **STEP**, cycling 0.1, 1 and 10 mm.
- On Home it is **HOME**, and on Bed **PROBE**. Each is held a second (`LONG_PRESS_S`)
  and let go to act, on the screen it was pressed on. A shorter press says to hold it
  and sends nothing.
- On the other screens it shows the screen's number: the job's per cent, the hotend's
  temperature, the spindle's speed. A press of it does nothing.

HOME sends the dialect's home of every axis (`G28`, `$H`) through
`devices.printer_control`, the function behind the Machine's ⌂. So the latch, a router's
home not yet proved and a job holding the port refuse it as they refuse the page. It is
sent on its own thread, and the strip says *homed*, or why not, when the machine has
answered.

PROBE begins a reading through `devices.start_leveling` with the route's defaults (`POST
/firmware/printers/level`: a printer's bed probed as it stands, a router's table mapped
three by three). It is refused while the latch is down, a job holds the port or a task
writes to it.

**What is drawn is what anyone's polls read.** Every poll that lands in
`devices.notify_status` leaves its numbers in `apothecary/firmware/readings.py`, whoever
made it: a Machine's auto-poll, the Site, a loop, or the deck while a machine's control
is armed. The numbers are a printer's hotend and bed, each as read and as asked for, and
a router's spindle and feed. Half an hour of them is kept per port, at most two a
second. The Temps graph and the printer's spark line are drawn from them, and the Bench
and every key from the newest poll. The deck asks a machine for nothing to draw. A
machine no one polls is drawn as it was last read, and Temps says how long ago that was.

**A job** begun on the chosen machine brings Print (or Cut) forward once. A tap or a
swipe away from it is never undone. A job begun on the other machine brings nothing
forward. A job that has ended stays on Print, saying how it ended (done, cancelled or
failed, and after how long), until a touch of that screen clears it. The screens follow
the job's own thread, with no poller, and the layout's two-second tick draws the elapsed
time.

**The footer** under each screen's body is what the screen says of itself, or for a few
seconds what the layout said last. A refusal stays, in red, until something else is
said.

**The screen, from the page.** The Deck window says which screen the deck shows, and
changes it, on a real deck as on a simulated one. It has a button for each screen, and
the ring's Panels › Tools › Deck › Screen has Jog, Progress, Status, Back and Next, then
Bench, Home and Bed. Each is `PUT /firmware/decks/{id}/control` with a `screen`: its
name, `next` or `previous`. Like a
swipe, it stops at either end and sends nothing to a machine. Unlike a touch, it clears
no ended job from Print.

Click a simulated deck's strip in the window to tap it there. Drag a quarter of its
length or more to swipe it.

While a job holds the chosen machine's port, the window's line under the knobs says
*held* in the Jog screen's words (`screens.held_words`: the server's own refusal of a
jog, and what the knobs still do), whichever screen the deck shows.

**Nothing the deck sends bypasses what bounds a jog from the page.** A jog goes through
`devices.printer_jog`, the function behind `POST /firmware/printers/jog` and the page's
pad, so it is one act on the port whoever makes it. Every other line goes through
`devices.printer_control`, the function behind `POST /firmware/printers/command`.

- **The latch.** The port's control latch must be armed. A turn while disarmed sends
  nothing, and the strip says *disarmed*. The latch is armed the page's way (⚙ Control in
  the Machine window) or by **two sequential long presses** of the machine's key:
  1. Hold the key 0.8 s. That chooses the machine, and the strip says a second press
     will arm its control.
  2. Begin a second press of the same key within 5 s of letting the first go, and hold
     it as long as it likes. That arms control for the latch's own five minutes, through
     the same `ControlLatch`.

    Nothing is armed by one long press alone, a second press after the 5 s, a short press,
  another key or a knob turned between them, or a long press of the other machine's key.
  Armed this way, the machine's badge in the world and its row in Site say so with the
  time left, whether its Machine is open or not.
- **The bounds.** The line is normalised in the port's dialect and refused outside its
  bounds before it reaches the port.
  - A router's jog is `$J=G91 G21 X.. F1000`, at most 600 mm.
  - A printer's jog is `G91`, `G1 X.. F3000` and `G90`, at most 300 mm. The return to
    absolute positioning is sent even when the move was refused.
  - The spindle is clamped to `SPINDLE_MAX_RPM`, and turned only while it turns.
  - An extrude is the one bounded line of [the firmware
    guide](firmware.md#control-behind-a-latch), 10 mm at most and 300 mm/min, with
    `M83` before it.
- **A job** holding the port refuses a line its dialect does not allow a job.
- **The kind.** A key for one kind of machine never moves a board of another. The port
  is polled and its kind checked before a line goes.
- **A stop key** sends the port's dialect's own stop,
  `devices.emergency_stop_for(port)`: a printer's `M112`, a router's soft reset. It goes
  whatever the latch says, as the pad's E-STOP does, and waits on no poll. It disarms
  the machine it stops.
  STOP ALL sends each machine's own, one after another, and goes on to the next when one
  cannot be reached. The strip names which it reached.

**The machine's own red button is faster than any of this.** The deck's stop keys are a
USB report, a host process, a link and a queue away from the controller. Keep a hand on
the machine's own switch, as the bench checklist says.

**Starting the layout.** The layout starts on a deck when `APOTHECARY_DECK_CONTROL` is
set (`serve --simulated` sets it), or when `POST /firmware/decks/{id}/control` with
`{"on": true}` asks. `GET` on the same route says whether it runs, the machine chosen,
the step, the control's seconds left, what it said last and the lines it sent. The
layout opens a real deck, which takes the device from any other program that has it, so
it is started on purpose.

**The knobs are one state, the server's:** whether the layout runs, the machine its
knobs move and their step. `GET /firmware/decks/control` lists every running layout's
state. `PUT /firmware/decks/{id}/control` with a `machine`, a `port`, a `step_mm` or a
`screen` chooses. The page shows and changes that state in three places:

- **The Deck window** shows it, whoever chose it. **▶ Knobs** starts or stops the
  layout, a machine's name chooses what the knobs move, and a step chooses theirs.
- **Each Machine's Control pad**, while its control is armed, says where the knobs are
  and their step. Its **🎛 Knobs here** points them at its machine.
- **The ring's Panels › Tools › Deck** holds the same verbs and the Deck window.
  **Here** is the open Machine's machine. Each is greyed as the deck answers for it.
  With no deck found, every one but the Deck window is greyed.

None of them arms anything.

[Walkthrough 27](../walkthrough/27-the-deck-jogging-the-machines.md) goes round it on the
simulated bench, written by `tests/e2e/test_deck_jog.py`.

## Simulated

With `APOTHECARY_SERIAL_ENGINE=simulated` no HID device is listed or opened. The decks
found are the ones `APOTHECARY_SIMULATED_DECK` names (comma-separated). Each is a
pretend Stream Deck + that keeps the images it is sent and hears the events `POST
/firmware/decks/{id}/events` gives it. Those are validated as a real deck's reports
could be: a knob turns by a whole number of steps, and a touch is a tap, a hold or a
drag. `apothecary serve --simulated` has one, `SIMDECK`.

`tests/test_firmware_deck.py` holds the seam against the simulated deck, against a
stand-in for the library's device that counts what is opened, and against the library's
own dummy transport, which enumerates every model it knows with nothing behind it. Where
the optional package is not installed, that last test skips and says so.


No test opens a HID device. What only a deck shows is a row of [the bench
checklist](bench-checklist.md).
