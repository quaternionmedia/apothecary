# The tool

A machine's tool is the thing that touches the work: the end mill in a router, the
nozzle on a printer. It is changed more often than anything else on the machine, and
more follows from it than from anything else. This page is the tool as apothecary keeps
it: on the machine, on the site's rack, and in what a toolpath or a slice takes from it.

The tool fitted is one of the machine's slots
([cnc.md](cnc.md#the-machines-size-and-changing-it)), so it is among the machine's
numbers and is kept as they are, with **⇩ Keep here**.

## The windows

The Tool is a system of windows of its own ([viewer.md](viewer.md#the-windows)), in the
Machine group. Its subject is the machine in front: the piece selected where that is a
printer or a router, else the last one that was, which the browser keeps for the site.
⚙ View › Tool view lays its windows out with Selected and Parameters, and the tour's
*Change a tool* goes through them ([tour.md](tour.md)).

| Window | |
|---|---|
| Tool | The machine and its slot, the tool fitted in words, and a drawing to its numbers: an end mill by its width, flutes and cutting length, a nozzle in section by its bore and what it is made of. Under it, each of the slot's numbers as the control Parameters builds for it, two places to choose a photograph, and **Stage**, **⇩ Keep here** and **Revert** |
| What follows | The lines of [What follows](#what-follows) for the tool fitted. Once a number is changed it says what would follow from the tool described, headed *Were … fitted (not kept)* |
| Rack | The site's [rack](#the-rack): the tools this machine takes, each with its photograph, its numbers and its note, then other machines'. A name box and **To rack**; on each row **Use**, **Photo** and **Remove** |
| Record | The machine's dated record of its tool: what was fitted, and what it replaced |
| Switch | The machine switched between everything changed on it by hand, its tool among it: a button for each thing each can be, and its setups ([switching.md](switching.md#on-the-page)) |

Changing a number in the Tool window describes a tool and keeps nothing. The drawing
shows the tool described over a dashed outline of the one fitted.

- **Stage** puts the tool described on the machine as Parameters stages any number. The
  window then says what is staged and not kept.
- **⇩ Keep here** keeps what is staged for the machine, as the same button in Selected
  does. The machine has the new tool for everyone, and its record has a line.
- **Revert** puts the controls back on the tool fitted.
- **Use** on a rack row puts that tool in the controls and stages it.

**A photograph** is optional. Choose one of the tool coming off, of the tool going on,
or both, before Stage: each tool is then kept on the rack, under its description where
it had no name, with its photograph. **Photo** on a rack row takes or replaces that
tool's photograph at any time. On a phone the chooser opens the camera.

The Tool's verbs are cells of the ring, Panels › Machine › Tool: the window, What
follows, Rack, Record, Tool view, Stage and Revert. Rack is its window, then To rack,
Use, Photo and Remove, the last three on the rack's tool chosen by a click on its row.
The Tool view's cell is here because Panels › Windows has its eight.

The Tool is meant to have a group of its own on the ring, beside the Airgap. Panels has
its eight groups, so that waits for the ring's top level to be laid out again. Until
then the Tool is the Machine's: its cell, and its colour.

## The rack

A tool on the rack is something its machine's tool is switched to: the Switch window
and the ring's Panels › Machine › Switch fit one in one press, with nothing staged
([switching.md](switching.md)).

A machine has one tool fitted at a time and a workshop has several. A site's rack
(`apothecary/rack.py`) holds the ones not fitted, so fitting one is choosing it and not
describing it again.

A tool on the rack is what fills one slot of one part. Its part and slot say which
machines take it: an end mill is the router's, a nozzle the printer's. Its numbers are
the slot's, read whole and checked as the part checks any, so a tool the slot would
refuse is not kept. It has a name, a note, and optionally a photograph: a JPEG, PNG or
WebP of at most 8 MB.

Nothing on the rack fits a tool. A machine's numbers are kept one way.

The rack holds one tool of any numbers: a second alike, for the same slot of the same
part, is refused and names the one there. A machine keeps its tool's numbers and not
which rack tool they came from, so two alike would both read as fitted.

A router keeps an allowance for each bit measured on it
([cam.md](cam.md#measured-by-hand-fed-back)), and the rack's row for a bit says the one
kept for it, or that none was measured. A bit is told by its diameter and its flutes:
two bits alike in both are one bit to the router.

The rack is kept in the state folder as `rack/<site>.json`, and each photograph beside
it as `rack/<site>/<id>.<type>`. Neither is committed.

| Route | |
|---|---|
| `GET /sites/{site}/rack` | Every tool on the rack. With `?path=` a machine's node, each says whether that machine takes it (`takes`), whether it is the one fitted now (`fitted`), and for a router's bit the `allowance` that router keeps for it |
| `PUT /sites/{site}/rack/{id}` | `{name, part, slot, filling, note}`: a tool kept, or the one of that id replaced, its photograph staying. 400 in the slot's own words where it is no such tool |
| `DELETE /sites/{site}/rack/{id}` | The tool taken off the rack, its photograph with it |
| `PUT /sites/{site}/rack/{id}/photo` | The request's body kept as the tool's photograph, by its `Content-Type` |
| `GET`, `DELETE /sites/{site}/rack/{id}/photo` | The photograph served, or let go |

## What follows

`apothecary/tooling.py` answers for one machine of a site: which slot is its tool, what
fills it, what its part ships it with, the machine's dated record, and what follows from
the tool, line by line. Each line is computed by the code that applies it and says
where it comes from.

| | A router's end mill | A printer's nozzle |
|---|---|---|
| What is made | Pass depth: no deeper than half its width | The slicer's machine and its process ([slicer.md](slicer.md#the-nozzle-fitted)) |
| How fast | The feeds a part that names none is cut at, in proportion to its width | |
| A limit | Deepest cut: its cutting length | The bores the installed slicer has a machine for |
| A correction found with it | The allowance kept for that bit, or that none is ([cam.md](cam.md#measured-by-hand-fed-back)) | The first-layer offset kept for that bore, or that none is ([slicer.md](slicer.md#a-printers-first-layer-offset)) |
| A part drawn for a tool | Cut only where it names that width | Sliced only where it declares that bore, or none |

A line is `ok`, `warn` where something found with another tool is missing, or `refused`
where nothing would be made: a bore the slicer has no machine for.

Asked with another tool, it says what would follow were that fitted. Nothing is kept by
asking.

| Route | |
|---|---|
| `GET /sites/{site}/nodes/{path}/tool` | The machine's tool: `slot`, `filled`, `shipped`, `fields` (each of the slot's numbers as the Parameters window's control needs it), `follows` and `record`. 400 for a piece that is no machine with a tool |
| `POST /sites/{site}/nodes/{path}/tool/follows` | `{filling}`: the same for that tool in its place, as `proposed`. 400 where the slot refuses it |
