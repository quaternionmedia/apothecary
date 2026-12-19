# AnoleX 4th Axis Rotary Module

The rotary axis AnoleX sells for its 4030/4060-Evo Ultra 2 routers, as a workshop
model. It is a machined plate 410 × 125 mm with a motor housing at one end, a 50:1
harmonic reducer in the housing, and a four-jaw chuck on the reducer's output. A
tailstock with a centre on an ejector pin stands in one of five holes along the plate. It
is bolted across the router's table with its axis along the router's X, 60 mm over the
table. The router's controller turns it as its A axis, from the A-Motor socket.

The figures are the maker's manual's for the kit. [`manual.json`](manual.json) is that
manual as a profile, page by page, read from the maker's own folder. The SCAD says which
numbers are the maker's and which are chosen to look right; the manual gives no figure for
the chuck's body or the plate's thickness. None has been checked at the machine yet:
[governance/qm/project/bench-checklist.md](../../governance/qm/project/bench-checklist.md) has the checks.

What the router does with it, and how it is fitted, is in
[docs/cnc.md](../../docs/cnc.md#the-rotary-axis). The router draws it on its table when its
`rotary` slot is fitted ([parts/anolex_4060_evo_ultra_2](../anolex_4060_evo_ultra_2/README.md)).
Its parameters draw it alone: `a`, the chuck turned; `tailstock_gap`, the tailstock's
centre from the jaws; `stock_diameter`, a round stock between them.

It contains no one else's mesh: the model is this repository's own, MIT.
