# Circuits

A machine's controller is a circuit board. `apothecary/circuits` keeps a board's
**circuit** beside its part, files the **readings** a person takes on it, and reads them
against the ways the board fails to say which are ruled out and which check to take
next. `apothecary circuit` is the command, and it writes the whole of it out as a graph
for codecarto.

It solves nothing and holds no component's value. A failure nobody wrote down is not
found. The order it gives checks in is a caution, and a person at the bench decides what
is safe to touch.

## The circuit

A part's circuit is `parts/<part>/circuit.json`, or `parts/<category>/<part>/circuit.json`
where the part is in a category's folder. It is written by hand and held to
`apothecary/circuits/models.py` when it is read. A record that does not hold together is
refused with its file's name: a pin on a net the record has not, two ranges of a check
that cover one number, a failure mode allowing an outcome its check cannot show.

| | |
|---|---|
| `part` | The part's name, which is its folder's: a record under another name is refused |
| `about` | A line saying what the circuit is, which `circuit show` prints first |
| `board` | What the board is marked and its size; `placed`, where its places came from; `edges`, a word for an edge; `landmarks`, what a person finds their way by and nothing more is said of |
| `nets` | A conductor by name, the voltage it should carry, and its side: `motor`, `logic`, `mains` or `unknown` |
| `connectors` | A socket's pins in order, each with its name and its net. `first` says which end pin 1 is at, and `rows` how many rows its pins stand in |
| `components` | A part on the board: what it is, its marking, the nets it joins |
| `points` | A place a probe goes that is no connector's pin |
| `checks` | What a person does at the board, and what it may show |
| `modes` | The ways the board fails |

A place is in millimetres from the board's lower-left corner, X to the right and Y up,
where one is known.

### Where a fact came from

Every net, pin, component and place carries a `source`: how it is known, and what that
source says.

| `how` | |
|---|---|
| `silkscreen` | Printed on the board |
| `maker` | The maker's document, or a standard the part is made to |
| `community` | A page somebody else wrote of the board |
| `measured` | A reading |
| `inferred` | Worked out, and not yet confirmed |

`circuit show` says the source beside each fact. A check may **confirm** places: when
it reads the outcome named, those places are as the record has them, and the seam says
their source is a reading.

### A place by name

A test point is named as it is called. A connector's pin is the connector and the pin,
by number or by name: `A-CLM.4` and `A-CLM.GND` are one pin.

## Checks

A check is one thing done at the board.

| `kind` | Read as |
|---|---|
| `continuity` | An outcome's name: the meter beeps or it does not |
| `resistance` | Ohms, or an outcome's name |
| `voltage` | Volts, or an outcome's name |
| `look` | An outcome's name |
| `act` | An outcome's name: a page opened, a cable plugged in |

Each check names the `power` it is taken in: `off`, `on`, or `cabled` where a cable to
another machine is plugged in. Its `outcomes` are words. For a number, each outcome has
the range that reads as it, from `least` up to and not reaching `most`.

A check may **need** another to have read something first. The router's cable is not
plugged in until both logic rails read good and its USB socket reads safe.

## Readings

A reading is one check taken once. It is filed under a **board**: a name a person gives
the board on their bench, so two boards of one part are read apart. The name is of
lower-case letters, digits, `_`, `.` and `-`, and any other is refused. A board's
readings are one part's: a reading for another part under its name is refused.

```bash
apothecary circuit read bench supply-short 480 --part anolex_4060_evo_ultra_2
apothecary circuit read bench logic-load 1200 --note "the supply unplugged"
apothecary circuit undo bench r2
```

The part is named with the first reading and kept with them. A number is read as the
outcome whose range holds it, and one no outcome covers is refused. The newest reading
of a check is the one that counts. One undone is kept and counts for nothing. Readings
are in the state folder, `circuits/<board>.json`.

`apothecary circuit` alone lists every part a circuit is kept beside, with its checks
and failure modes counted, and every board with its part and its readings counted.

## The diagnosis

A **failure mode** says what happened, what it affects, the fix, and what it `allows`:
for each check it speaks of, the outcomes that fit it. A reading rules out every mode
that speaks of its check and does not allow what was read. A mode silent about a check
is left as it was.

```bash
apothecary circuit diagnose bench
```

It says each reading that counts, each mode ruled out with the reading that did it, each
that remains, and the check to take next with what each of its outcomes would rule out.

The next check is one that could rule out something that remains. Every such check with
the power off comes before any with it on, and a cable goes in last. Among checks of one
power, the one that rules out the most on average is first. A check that waits on
another is held back and says what it waits for, and the check it waits for is offered
in its place.

One mode left says its fix. None left says so: what is wrong is then nothing that was
written down.

## On the page

A piece whose part has a circuit has **Circuit** under its ring's Part › View. It opens
the **Circuit** window, one of the Part's, on the part's board.

- **The circuit** drop-down, over all of it, holds every part a circuit is kept
  beside. One chosen is shown, so a cable, which stands nowhere in the world, has its
  circuit here. It is not shown while one circuit alone is kept.
- **What to do** comes first: how many failures remain, then the power the next check
  is taken in on a line of its own, then the check. The power is a badge: outlined for
  **POWER OFF**, filled for **POWER ON** and for **POWER ON, CABLED**, with what that
  power is beside it.
- **A row of pips** under it is the failures the record names, one each: filled while
  it remains, hollow and struck once a reading has ruled it out.
- **Probe at** has a button for each place the check is taken at, A and B. A check
  that is looked at or done, and not measured, may have one place or none, and then
  there is one button or no row. Pressed, the place is chosen on the drawing. Under the
  pointer, or with the keys on it, it rings its mark or box.
- **Copy the command**, under those, puts the command that files the check's reading on
  the clipboard, VALUE left to type over. With no board filed for the part yet it names
  one, `bench`, or `<part>-bench` where `bench` holds another part's readings.
- **Map** and **Schematic** choose the drawing, and **KiCad file** saves the sheet as a
  KiCad schematic. A circuit with no place kept for anything, as a cable's has none, is
  its schematic alone, and Map is not offered.
- **The nets** are a button each over the drawing. One pressed is lit on the drawing
  shown and said: its pins on the schematic, the marks on it on the map. Pressed again,
  it is let go. A net lit is joined: on the map by the shortest lines that reach every
  mark on it, which are no trace of the board, and on the schematic by a trunk beside
  its names, dashed from one column to the next.
- **The map** is the board from above, drawn from the record's places. Each connector,
  component and test point is a numbered mark, coloured by the side of the board its
  nets are on. A test point is round.
- **To turn the board by**, the map has a word on an edge, the landmarks the record
  names, and a 10 mm bar. Under the names is where the places came from. They are one
  source for the whole board (`board.placed`), and the outline is dashed where that is
  an inference.
- **The next check's two places** wear a ring on the map. Their letters stand outside
  the board's nearest edge with a line to the mark, so no letter covers a number.
- **A halo** is on the marks that the most of the failures still remaining reach, by
  the thing itself or by a net it is on. There is none until a reading has ruled
  something out, and none where they reach every mark alike.
- **The schematic** is the circuit as one sheet: a box for each thing with its reference
  and the map's number, each pin with its net's name. A net's name pressed is that net's
  button pressed. A box wears the same halo as its mark, and is chosen by a click as its
  mark is. A and B stand at the pin each is, the pin's line ringed, and side by side
  where their pins are next to each other. Its three columns stand side by side where
  the window is wide enough to read them, and one under another where it is not.
- **The names** under the drawing list every mark by its number, a button each. A name
  pressed, or its mark clicked, chooses the thing. Pressed again, it is let go. A name
  under the pointer, or with the keys on it, rings its mark. A circuit drawn as its
  schematic alone has no list of names.
- **By the keys**, the arrows go from one button to the next in the lists of nets,
  names and places, round from the last to the first, and Home and End to the ends.
  Escape lets go of the net lit, then
  of the thing chosen.
- **A thing chosen** says, right under the names, what it is, its pins or nets, where
  each fact came from, the checks taken there with what each read, and the failures
  that reach it.
- **The key** is for the drawing shown.
- **What it may show** has each outcome of the next check with the failures it would
  rule out, by their titles, the command that files it, and the checks that come later.
- **The board** drop-down holds the boards readings are filed under for the part, and
  **Read again** beside it asks for the circuit and its readings anew, so a reading
  filed at the bench since is on the page without a reload.
- **The ring** has the window's verbs under Part › View › Circuit: Circuit, Read again,
  Map and Schematic.
- **Last**, under a heading each, are the failures still possible with their fixes,
  those ruled out with the reading that did it, and the readings that count.

The page files nothing. `/circuits` serves what it draws:

| | |
|---|---|
| `GET /circuits` | The parts with a circuit, and the boards read |
| `GET /circuits/{part}` | The circuit, its `map`, and `unread`: the diagnosis of a board nothing is read on |
| `GET /circuits/{part}/sheet` | The circuit laid out as one schematic sheet |
| `GET /circuits/{part}/schematic.kicad_sch` | That sheet as a KiCad schematic, a file to save |
| `GET /circuits/{part}/boards/{board}` | The board's readings that count, and the diagnosis |
| `GET /circuits/{part}/boards/{board}/seam` | The seam, as `circuit export` writes it |

A part with no circuit answers 404, a board whose readings are another part's 409, and
a record that does not hold together or a name that is no board's 422.

## As a schematic, and in KiCad

A circuit kept here is no drawn schematic. It says what is on which net, and a sheet is
laid out from that by rule (`apothecary/circuits/schematic.py`), the same each time.

- A connector, a component and a test point are each a **box**, its pins down its right
  side. A connector's pins are its own. A component has a pin for each net it is across,
  named for the net, since which of its legs is which is not kept.
- Boxes stand in three **columns** by the side of the board they are on: the motor side,
  what is across both or on neither, and the logic side.
- Each pin on a net has a short wire and the net's name. Pins with one name are one net.
  A pin on no net carries a cross.
- A box's reference is J, U or TP and a number, in the record's order.

```bash
apothecary circuit schematic anolex_4060_evo_ultra_2 --out router.kicad_sch --check
```

`circuit schematic` writes the sheet as a KiCad schematic, in the format KiCad 10 saves
(`apothecary/circuits/kicad.py`). Its symbols are drawn here and carried in the file.
Nothing of KiCad's symbol libraries is used, and KiCad is not needed to write it. Every
id in the file is made from the names in it, so one circuit is one file.

`--check` asks KiCad, and ends with 1 where KiCad is not installed: the nets KiCad reads in the file are set
beside the record's, pin for pin, and KiCad's own rules check is run. A net that differs
or an error ends the command with 1. KiCad's command line is `kicad-cli` on `PATH`, the
Flatpak `org.kicad.KiCad`, or what `APOTHECARY_KICAD_CLI` names. The tests that ask
KiCad skip where it is not installed.

KiCad warns of two things in such a file, and both are so: its symbols are in no
library of KiCad's, and a net may have one pin.

On the page, **Schematic** beside **Map** draws the same sheet
([On the page](#on-the-page)), and **KiCad file** saves it.

## Written out for codecarto

```bash
apothecary circuit export bench --out bench.circuit.json
```

The document is a **seam**: produced here and read by codecarto, with nothing else
between the two. `apothecary/circuits/seam.py` writes it.

| Field | |
|---|---|
| `schema` | `1`. Raised when a field's meaning changes, so a reader that does not know the number declines the document |
| `kind` | `apothecary.circuit` |
| `part`, `about`, `board`, `subject` | The part, the record's line about it, the board's marking, and the board the readings are filed under |
| `generated_at` | When it was written |
| `nodes` | Each with an `id`, a `kind` and a `label` |
| `relations` | Each with a `source`, a `target` and a `kind` |
| `diagnosis` | What remains, what is ruled out and by which reading, the next check, what is held back |

A node's `kind` is `board`, `net`, `connector`, `pin`, `component`, `point`, `check`,
`mode` or `reading`. Its `id` is the kind and the name: `pin:A-CLM.4`, `net:24V`,
`mode:usb-ground`, `reading:r3`. A place a reading confirmed has `measured` as its
source's `how`, and the source it had before under `was`.

| Relation | From, to | |
|---|---|---|
| `has` | board to what is on it; connector to its pin | |
| `on` | pin or test point to net | The conductor it is on |
| `joins` | component to net | A net the part is across |
| `probes` | check to pin or test point | Where the check is taken |
| `needs` | check to check | What must have been read first, with the outcomes |
| `affects` | mode to a thing | What the failure damages |
| `allows` | mode to check | The outcomes the mode allows |
| `of` | reading to check | |
| `rules_out` | reading to mode | |
| `confirms` | reading to pin or test point | |

A fact's source rides on its node as `source`. A mode's node says `remains` or
`ruled_out`. A check's node says what it last read. Only the readings that count are
nodes. What a kind looks like is codecarto's to decide.

## The router's board

`parts/anolex_4060_evo_ultra_2/circuit.json` is the controller's, the board marked
A-X5.8.6. The maker publishes no schematic. The record is taken from the maker's
photograph of the board, its documents and a community page, and most of what joins what
is inferred and says so. Its places are scaled from the photograph.

Its failure modes are the ways the board stops answering over USB: a short across the
supply, a damaged 5 V converter, a weak 3.3 V regulator, a short on the logic side, 24 V
reaching the logic side at a motor socket and damaged pins of the USB chip, with the one
that is not the board's fault, a cable or a port. `apothecary circuit show
anolex_4060_evo_ultra_2` lists them with its checks.

Two of its checks ask the processor and not a meter. `wifi` looks for the controller's
page, on a network of its own or at its address on the house's network, and is left
untaken where the radio is turned off, since no page opens then on a sound board.
`answers`, taken once the cable is in and the CH340 listed, asks the controller what it
is: one that says its version has power and a processor that runs.

## Common boards

Two boards of `parts/boards` have a circuit, each from its maker's documents and with
nothing read from a board on the bench.

| Part | What is kept |
|---|---|
| `arduino_uno` | The Uno R3's five headers pin by pin, its USB socket and DC jack, the processor, the USB chip, both regulators, the fuse and the switch in USB's 5 V. Its failures tell the DC jack's regulator from USB's 5 V, a computer that does not see the board from a processor that does not take a sketch |
| `raspberry_pi_4` | The Pi 4's 40-pin header, its USB-C power socket and its two lights. Its failures tell a supply that sags from a board that makes no 3.3 V, and both from a board that is powered and cannot start |

Raspberry Pi publishes no schematic of the whole board, so what is past the Pi's header
is `community` and says so. Each is placed on the garage's bench, so its piece's ring has
Part › View › Circuit.

Where a board's failure may be its cable's, its fix says to check the cable first.

## Cables

A cable is kept as a circuit too: its two plugs are its connectors, its wires its nets,
and its failures the ways a cable fails. `parts/cables` holds them.

| Part | |
|---|---|
| `usb_a_to_b` | USB-A to USB-B: a printer, an Arduino Uno |
| `usb_a_to_micro_b` | USB-A to Micro-B: a development board, a controller |
| `usb_a_to_c` | USB-A to USB-C, a USB 2.0 cable |

```bash
apothecary circuit read desk-cable power-short clear --part usb_a_to_b
apothecary circuit diagnose desk-cable
```

The checks are taken with the cable out of everything: ohms across the two power wires,
then continuity along each wire from plug to plug and from shell to shell, then
the same while the cable is bent. Plugging it between a port and a device that work is
last, and is not offered for a cable that read shorted.

The failures tell a **charging cable**, made without data wires, from a cable with one
data wire broken; a broken power or return wire; a wire that is broken inside its jacket
and touches as the cable lies; and a cable with no braid. For `usb_a_to_c` the resistor
in the C plug is read as well: about 56 kΩ from CC to VBUS is right, and a lower one
tells a device it may draw more than an A port gives. That check is the one offered
first for it.

A Micro-B or C plug's contacts are too fine for a meter's probes. A breakout board with
the matching socket brings them out.

A cable has no drawn part and stands nowhere in the world. The Circuit window's
**circuit** drop-down shows it all the same, as its schematic
([On the page](#on-the-page)).

A cable stands on no site, so no ring opens the window on it: its readings are filed and
diagnosed at the command line, as a board's are.
