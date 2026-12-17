# Switching a machine

Between two jobs a person changes a machine by hand: another bit in the router, the
rotary axis bolted on or taken off, another nozzle on the printer, another filament,
another plate. This page is how apothecary keeps that: one description of what a machine
switches, one act that switches it, one place each thing is kept, and every reader of
the machine following it.

A switch records what was done at the machine. It moves nothing and sends nothing to a
board.

## What is switched

`apothecary/switching.py` answers, for any machine of a site, each thing that is
switched, what it is now and what it can be switched to. Nothing in it is written for
one machine. What a machine switches is what its part names
([cnc.md](cnc.md#the-machines-size-and-changing-it), `BasePart.slots`), and what each
thing can be switched to is worked out:

| A slot that… | is switched to |
|---|---|
| can stand empty (`Slot.fitted`): a trim router, a touch plate, a bed probe, the rotary axis | *Fitted*, or *Not fitted*. One with numbers too, as the rotary has where it is bolted, keeps them: only whether it is fitted changes |
| has numbers of its own (`Slot.params`): an end mill, a nozzle | each tool the site's rack holds for it ([tool.md](tool.md#the-rack)), or *As shipped*. One kept that is on no rack is listed *As kept* |
| has neither: a controller, a mainboard | nothing. A board is told by the port it is pinned to |

A machine has things besides its part's slots, each kept by a keeper of its own. A
`Provider` answers them and keeps a switch through that keeper:

| Thing | Of a machine that | Its options | Kept by |
|---|---|---|---|
| Filament | has a slicer profile that chooses one | the filaments the installed slicer has for the nozzle fitted | `slicer/filaments.py` ([slicer.md](slicer.md)) |
| Plate | has a slicer profile | the plates kept by name for it | the bed's positions, `bed_shims.use_plate` |

A printer's plate is its two corners, each kept with **⌖ Here** where the nozzle stood
over it ([bed-shims.md](bed-shims.md)). **Keep by name** keeps those corners under a
name, and the plate is then switched back to without its corners being found again. A
plate whose corners are kept and that has no name is not switched away from: its corners
were found by hand, and another plate in their place would lose them.

What a thing is now is kept as an option of it under a name by the same act
(`PUT …/switches/{thing}/options/{id}`): a tool goes to the site's rack, where the
Tool's windows keep theirs.

A machine keeps what its tool's numbers are, and not which tool of the rack is in it; a
plate is told by its corners. So two options alike could not be told apart once
switched to, and neither store takes a second: a tool of the numbers of one on the rack,
or a name for a plate whose corners are kept under another, is refused, naming the one
there.

## Setups

A setup is several things switched at once under a name.

- **A part ships some** (`BasePart.setups`). The router ships *Flat table* and *Rotary*,
  which differ in the rotary axis alone. The printer ships *0.4 nozzle* and *0.6
  nozzle*, which set the bore and leave what the nozzle is made of. A setup that names a
  slot the part has not, or a value the part refuses, is refused when the part loads.
- **A site keeps more of its own** for a machine, from what the machine is now: every
  thing it switches, or the ones named. *Rotary, 3 mm bit* holds the rotary and the end
  mill and leaves the rest. They are kept in the state folder as `setups/<site>.json`,
  and are not committed.

A setup names what it sets and leaves everything else as it is. Switching to one takes
its things in the machine's own order, each checked as the machine then stands, since
the filaments a printer loads follow from its nozzle. Where one is refused, those kept
before it are put back in that same order and the refusal is the answer. The machine's
record has a line for the switch and a line for the putting back. A thing with nothing
to be switched back to, a plate never named, is left out of a setup of everything.

## The controller

Some of what is switched has settings in the machine's controller. The rotary axis has
three (`$103`, `$113`, `$123`), written by **Set for the rotary** in the router's pad
with its control armed ([cnc.md](cnc.md)).

A switch never writes them. The slot names the act (`Slot.settle`), and a switch that
fits the thing answers that name. The Switch window then says that nothing was sent to
the board and offers **Set the controller for it…**, which opens the machine's Machine,
where the act is armed and pressed. Where the controller's last poll says its settings
are not the kit's while the thing is fitted, the window says so until they are.

## Who reads a switch

Each thing is kept in one place, so what reads the machine reads the switch.

| Reader | Reads |
|---|---|
| A toolpath (`cam/service.py`) | the end mill, the trim router and the rotary fitted to the router. Asked with a port alone, it is written for the machine that port is pinned to |
| A slice (`slicer/nozzle.py`, `slicer/filaments.py`, `slicer/print_area.py`) | the slicer's machine for the nozzle fitted, the filament loaded and the plate kept |
| A line sent to a board (`firmware/devices.py`, `check_rotary`) | whether the rotary is fitted, on every line that turns A |
| A job's start (`firmware/can.py`, `written_for_another`) | what the file was written for beside what is fitted now, below |
| The Stream Deck's fourth knob | whether the rotary is fitted ([stream-deck.md](stream-deck.md)) |
| Selected's Fitted, the Machine's greyed buttons, the Tool's windows | the site as the server answers it, read again whenever the `switches` surface tells a change |

**A file is started only on a machine fitted with what it was written for.** A
toolpath's record names its end mill, by diameter and flutes, and a slice's names its
nozzle's bore. Where the machine has another fitted now, the start is refused before a
line is sent, saying both and to switch back or write the file again. What the record
does not name is not compared. A file with no record, one a person uploaded, and a
board pinned to no machine have nothing said of them and are let through.

**Every open page hears a switch.** Whoever keeps something of a machine says so on the
`switches` surface ([surfaces.md](surfaces.md)): a switch, a setup, Selected's ⇩ Keep
here, a filament loaded, a plate kept. A page following it reads the site again.

**While a machine is at work what it is fitted with is not changed.** What it is cutting
or printing was written for what it has, and the guards its lines pass read it as they
go. A job streaming to its board, a reading of its bed or table and a heater experiment
each hold it. It is who keeps a machine's numbers that refuses (`as_built.keep`), so the
Switch routes, a slot's own route and Selected's ⇩ Keep here all answer 409, saying why,
and the window's buttons and the ring's cells are greyed. A filament and a plate are
kept by keepers a running job does not read: their own routes stay open, as a filament
is changed mid-print, and a switch of them from here waits with the rest.

Two keepings at once are taken one after the other: each reads its file, changes one
machine in it and writes it whole.

A site reset leaves what is kept for a machine: it is how the machine is built, not
where it was put.

A slice made at the command line for a part's printer, with no site named, is for the
nozzle its profile ships with: no machine of a site is asked. `apothecary slicer slice
garage/PIECE` slices for the site's printer as it is switched.

## On the page

**Switch** is a window of the Tool's ([tool.md](tool.md#the-windows)), on the machine in
front. It lists each thing with what it is now and a button for each thing it can be,
the one it is at lit. Above them are the setups, with a name box and **Keep as setup**,
and **×** on a setup this site keeps to let it go.

On the ring it is Panels › Machine › Switch (⇧M 4 4 1): **Window**, then **Setups**
with a cell for each setup, then a cell for each thing with its options under it. The
cells are built for the machine in front from the server's answer, and the one the
machine is at is marked. Typed in the ring, a setup's or an option's name finds its
cell, and the status line then says the digits that press it. The server carries each
cell and answers the site as it then stands, which the page draws.

## At the command line

`apothecary machine` asks the running server, as the page does: what a machine is fitted
with is stood in the server's site, so a file changed beside it would not be read until
the server started again.

| Command | |
|---|---|
| `apothecary machine show NAME` | Each thing, what it is now (`*`) and its options, and the setups. `--json` is the server's answer |
| `apothecary machine switch NAME THING OPTION` | One thing switched to one of its options, by the ids `show` lists |
| `apothecary machine setup NAME SETUP` | The machine switched to a setup |
| `apothecary machine keep-setup NAME ID WORDS` | The machine as it is now kept as a setup; `--only THING`, repeated, for some of it |
| `apothecary machine forget-setup NAME ID` | A setup this site keeps let go |

`--site` names the site, the garage unless said, and `--url` the server.

## The routes

| Route | |
|---|---|
| `GET /sites/{site}/nodes/{path}/switches` | `things`, each `{id, name, kind, feeds, now, value, options, settle, needs, names, controller}`; `setups`, each `{id, name, description, from, sets, words, now, why}`; `busy`; and the machine's `record` |
| `POST /sites/{site}/nodes/{path}/switch` | `{thing, option}`, or `{thing, value}` for a value its keeper takes. The machine as switched, with `switched` `{thing, name, was, now}` and `settle`. 409 while a job runs on it; 400 in the thing's own words |
| `POST /sites/{site}/nodes/{path}/setup` | `{setup}`. `switched` is a line for each thing that changed, `settle` the acts for what was switched in |
| `PUT`, `DELETE /sites/{site}/nodes/{path}/setups/{id}` | `{name, only, description}`: a setup kept from what the machine is now, or let go. A setup the part ships is not let go (404) |
| `PUT`, `DELETE /sites/{site}/nodes/{path}/switches/{thing}/options/{id}` | `{name}`: what the thing is now kept as an option of it, or one let go |
| `GET /surfaces/switches?site=&path=` | The first route's answer, as a surface |

## Adding to it

- **A machine.** Its part names its slots and, where it has some, its setups. Nothing
  else is written: its things, its options, its ring cells and its window follow.
- **A thing kept somewhere else.** A `Provider` in `apothecary/switching.py`: `things`
  for a machine, `checked` and `keep` through the thing's own keeper, which calls
  `as_built.told` when it keeps.
- **A controller setting that follows a slot.** The slot's `settle` names the page's act
  that writes it, and the poll's field of the slot's id says `set`.

## Not built

- The Stream Deck has no screen for it: its eight keys are taken, and no key of it
  changes what is kept.
- No key of the keyboard is bound to a setup. The ring's digits are the shortcut.
- A first-layer offset is kept for each bore of nozzle and not for each plate.
- A tool put on the site's rack or taken off it tells no page: a Switch window open
  elsewhere lists it once that page next reads its machine. Telling it was tried and
  taken out, since the page's redraw replaced the rack's photograph chooser while a
  photograph was being chosen.
- The tour has no journey through it. *Change a tool* and *Upgrade a machine* keep a
  tool and an axis through Parameters and ⇩ Keep here, which keep the same record.
