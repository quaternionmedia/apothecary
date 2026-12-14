# The tool

A machine's tool is the thing that touches the work: the end mill in a router, the
nozzle on a printer. It is changed more often than anything else on the machine, and
more follows from it than from anything else. This page is the tool as apothecary keeps
it: on the machine, on the site's rack, and in what a toolpath or a slice takes from it.

The tool fitted is one of the machine's slots
([cnc.md](cnc.md#the-machines-size-and-changing-it)), so it is among the machine's
numbers and is kept as they are, with **⇩ Keep here**.

## The rack

A machine has one tool fitted at a time and a workshop has several. A site's rack
(`apothecary/rack.py`) holds the ones not fitted, so fitting one is choosing it and not
describing it again.

A tool on the rack is what fills one slot of one part. Its part and slot say which
machines take it: an end mill is the router's, a nozzle the printer's. Its numbers are
the slot's, read whole and checked as the part checks any, so a tool the slot would
refuse is not kept. It has a name, a note, and optionally a photograph: a JPEG, PNG or
WebP of at most 8 MB.

Nothing on the rack fits a tool. A machine's numbers are kept one way.

The rack is kept in the state folder as `rack/<site>.json`, and each photograph beside
it as `rack/<site>/<id>.<type>`. Neither is committed.

| Route | |
|---|---|
| `GET /sites/{site}/rack` | Every tool on the rack. With `?path=` a machine's node, each says whether that machine takes it (`takes`) and whether it is the one fitted now (`fitted`) |
| `PUT /sites/{site}/rack/{id}` | `{name, part, slot, filling, note}`: a tool kept, or the one of that id replaced, its photograph staying. 400 in the slot's own words where it is no such tool |
| `DELETE /sites/{site}/rack/{id}` | The tool taken off the rack, its photograph with it |
| `PUT /sites/{site}/rack/{id}/photo` | The request's body kept as the tool's photograph, by its `Content-Type` |
| `GET`, `DELETE /sites/{site}/rack/{id}/photo` | The photograph served, or let go |
