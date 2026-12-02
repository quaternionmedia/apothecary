# Connections

This page says how one part meets another. `parts/dust/` is the worked example: one
part for a round end of a dust system, with its sizes as presets, and an adapter whose
parameters are its two ends. [Walkthrough 43](../walkthrough/43-parts-that-meet.md)
runs it.

| Word | What it is | Where |
|---|---|---|
| interface | a named place on a part where another part meets it | `apothecary/models/interfaces.py` |
| fit | what the rule for a pair of interface types says of two | `fit(a, b)` there |
| connection | an interface of one child of a node paired with one of another child | `hierarchy.Connection`, `Assembly.connections` |
| profile | a round part as a stack of sections, giving its solid and its interfaces | `apothecary/fittings.py` |

A connection is not composition. `composition.py` says what a part is built from,
which sets its depth and its shell in the universe. A connection says how two parts
standing side by side meet, and changes neither.

## An interface

An interface is given in the part's own frame, which is the frame its SCAD draws it in
and the pose it prints in. Every interface has these fields:

| Field | |
|---|---|
| `name` | one per part |
| `type` | `spigot`, `socket`, `bolt_hole`, `slot` |
| `version` | the interface's own revision |
| `position`, `normal` | where it is on the part, and a unit vector pointing out of the part toward whatever meets it |
| `source` | where its numbers came from: `stub` (guessed), `measured`, `datasheet`, `standard` (then `cite` names it), `drawn` (the part's own drawing, which apothecary makes it to) |
| `excludes` | interfaces of the same part that cannot be in use with this one |
| `notes` | what a reader needs to know, such as what to measure |

A standard's numbers are cited, never copied in as the part's own. `source: standard`
without `cite` is refused.

| Type | Its sizes |
|---|---|
| `spigot` | Round, and goes in. It is `d_base` across at `position` and `d_tip` across at `position + normal * length`. It is a taper when the tip is narrower. The part widens past its base, so the spigot goes in no further than `length`. `reach` is how far the part goes on past `position` along the normal. What lies past the tip leads it in, and is at most `lead_d` across |
| `socket` | Round, and takes a spigot. Its bore is `diameter` across at the mouth (`position`) and holds over `depth`. `floor` is the narrowest opening past the depth, and with none nothing stops a spigot there. `stretch` is the fraction the bore opens when pushed, and 0 is rigid |
| `bolt_hole` | `diameter`. Declared and placed, with no fit rule yet |
| `slot` | `width`, `length`. Declared and placed, with no fit rule yet |

## A fit

`fit(a, b)` takes the pair in either order and applies the rule for their types:

- a spigot and a socket have a rule
- two spigots or two sockets `do not mate`
- any other pair has `no rule` yet

A spigot goes into a socket tip first. It touches the bore where its diameter at the
mouth reaches the bore. It then goes on, opening a compliant socket, until one of three
things stops it:

- it is as wide as the bore opens to
- its shoulder reaches the mouth
- a floor past the socket's depth stops its tip or what leads it

| Verdict | When |
|---|---|
| `seats` | it touches the bore within the socket's depth, and stops |
| `loose` | it is narrower than the bore all along, so nothing touches |
| `will not enter` | its tip, or what leads it, is wider than the bore opens to |
| `shallow` | it would touch the bore only past the depth the bore holds over |
| `tip blocked` | a floor stops it before it touches the bore |

Every verdict carries its `reason` in words. A fit that seats also says:

| | |
|---|---|
| `seat` | how far the tip goes past the mouth |
| `gap` | how far the spigot's shoulder then stands from the mouth |
| `interference` | how much wider than the bore the spigot is at the mouth, in mm across |
| `stretch` | the interference as a fraction of the bore |

A seated spigot points into its socket with its tip `seat` past the mouth
(`seated_frame`). Its position is the socket's position, plus the socket's normal times
the spigot's length less the seat. Its normal is the socket's reversed. A round
interface has no clocking, so turning it about its normal changes nothing.

## A round part, built with its interfaces

`fittings.Profile` holds a round part as a stack of `Section`s along +Z, with section 0
on the bed. Each section is a frustum with its outer diameter and its bore at its
bottom and its top. A section with no bore is solid. The one stack gives:

| | |
|---|---|
| `solid()` | Each section's outside is a cylinder. The bore is cut out of the whole and cleared past each open end. The result is cylinders under a difference, which OpenSCAD, JSCAD and the viewer draw with nothing new |
| `spigot(name, first, last, up=)` | the spigot a run of sections makes, pointing up or down, led by what lies past its tip |
| `socket(name, top=)` | the socket the bore makes at a mouth: its diameter there, how far it holds at that diameter, and the narrowest past that |
| `problems(wall, overhang)` | what would not print: a wall under `WALL` (2.0, five lines of a 0.4 nozzle), an outside leaning out or a bore closing in past `OVERHANG` (45 degrees from vertical), a ledge facing down, a flat ceiling over a bore, and a facet count that leaves a flat more than `SAGITTA` (0.01 mm) inside the widest circle |

The geometry and the interfaces come from the same numbers, so they cannot disagree.
`hose_adapter`'s `Params` refuses a set whose profile would not print, and says what
would not.

## Declaring them

A wrapper overrides `BasePart.interfaces(params)`, which returns none by default. A
part built from a profile returns the profile's interfaces. A described part lists them
in its `part.json`, at its defaults:

```json
"interfaces": [
  {"name": "port", "type": "socket", "source": "stub",
   "position": {"x": 0, "y": 0, "z": 30}, "normal": {"x": 0, "y": 0, "z": 1},
   "diameter": 32.0, "depth": 30.0,
   "notes": "Guessed: measure the bore at the mouth and 20 mm in."}
]
```

`part.interface(name)` finds one, and names the part's own interfaces when the name is
not there. A sidecar that repeats a name, or whose `excludes` names anything but the
part's own interfaces, is no part description.

## Held to the render

`apothecary parts verify` reads each round interface across the part's render
(`fittings.readings`, over `meshes.section_radii`). It cuts `READ_IN` (0.5 mm) in from
each end, square to the interface's normal and about the line through its position. It
reads a spigot's outside at its base and its tip, and a socket's bore at its mouth and
its depth. Two things fail:

- a diameter more than `--interface-tolerance` (`INTERFACE_TOLERANCE`, 0.05 mm) from
  the one declared
- a part drawn off the axis it declares

This is the gate for the pair interface ↔ rendered geometry, beside bounds ↔ rendered
geometry. A reading takes the widest the cut comes from the axis and the nearest, so it
suits a round part only. Anything else the plane cuts at that height reads as part of
the interface.

## Connections in an assembly

A node's `connections` each pair `child.interface` with `child.interface`. The two
children are the node's, and each is a registered part:

```python
Assembly(
    name="dust_hose_32",
    children=[
        Assembly(name="hose", part_ref="dust_port", params={"diameter": 40.0, "stretch": 5.0, ...}),
        Assembly(name="adapter", part_ref="hose_adapter"),
        Assembly(name="port", part_ref="dust_port", params={"diameter": 32.0, ...}),
    ],
    connections=[
        Connection(a="hose.end", b="adapter.a"),
        Connection(a="adapter.step", b="port.end"),
    ],
)
```

A child's `params` hold its part's parameters where they differ from the defaults. The
hose's end and the port above are two nodes of one part at two of its presets. A
connection reads each child's interfaces at those parameters, and `place` reads its
bounds at them.

`connections.check(node)` answers each connection's fit and names each interface whose
numbers are a stub's. It also names what is wrong:

- a child or an interface that is not there
- a pair that does not seat
- two children standing apart from where their connection puts them, by more than
  `PLACED_WITHIN` (0.01 mm) or not facing
- an interface in two connections
- two interfaces of one part that exclude each other, both in use

`connections.place(node)` returns the node with its connected children placed, and
`check`'s report on it:

- The first child of each connected group, in the node's order, stays where it stands,
  turned as it is.
- A child joined to a placed one by a connection that seats is turned so its interface
  faces the other's, by the smallest turn that does (`turn_toward`, as OpenSCAD's
  `rotate`). It is then moved so its interface stands where the fit puts it. A child
  with no `footprint` takes its part's bounds.
- A connection between two children already placed closes a loop. It is checked, not
  solved again.
- A connection that does not seat places nothing.

`Assembly.validate()` does not check two connected children for overlap with each
other, since a spigot is in its socket by design.

`apothecary/projects/assemblies/dust_hose.py` builds the example. The hose stays, its
end up. The adapter is pushed all the way into it. The port is turned over onto the
adapter's step, as far as it goes.

## The adapter between two ends

`apothecary/adapters.py` generates an adapter between two round ends that do not meet.
An **end** is a round interface of a part at its parameters. `dust_port@hose_40.end`
names the part, the preset its parameters start from, and the interface. The interface
may be left out where the part has one round interface. Measured numbers go over the
preset: a caliper's reading of the real end, with `measured` ticked.

`between(x, y)` reads each end's interface and derives the parameters of `hose_adapter`,
the one adapter part, whose parameters are its two ends:

| An end that is | is met by |
|---|---|
| a socket that opens when pushed (a hose) | a spigot end with a hose's taper and length (`HOSE`, 2.0 across over 40). Where it is end `a`, it has the collar a hose stops against |
| a rigid socket (a port) | a spigot end with a fitting's taper and length (`FITTING`, 1.2 across over 25). It is never longer than twice the depth the bore holds over, so it touches the bore within that depth |
| a spigot (a tool's outlet stub) | a socket end whose bore is that spigot's diameter at its middle. It is as deep as the spigot is long, with a lip of the wall under it to stop the spigot |

The end with the wider outside stands on the bed as end `a`, so every outside narrows
going up. The transition between the ends is as long as its bore needs to close in at
`OVERHANG` (45 degrees), and no shorter than the adapter's own 8. Nothing is stepped. A
step belongs to a hand-made adapter that goes into either of two fittings.

**The nominal rule** (`hose_adapter.NOMINAL`). A spigot end straddles the bore it meets
by half its taper either side, so it touches a rigid bore halfway in. A socket end's
bore is the outside it takes, at that spigot's middle. **No clearance is added.** How
true a printer draws a bore and an outside, and how a fit feels, are for the first
print to say.

The adapter is refused, with the reason, when:

| Refused | Because |
|---|---|
| an end is a bolt hole or a slot | an adapter is generated between round ends |
| a part with several round interfaces is named alone | the interface has to be named, as in `hose_adapter.b` |
| the two ends meet already | `fit` says the one seats in the other, so no adapter is needed |
| an end would leave no bore | a spigot into a bore under twice the wall and its taper has no inside |
| it would not print without support | `Profile.problems` names a wall, an overhang or a ledge |
| the adapter derived does not seat on both ends | the round trip: an adapter is never answered that does not fit the ends it was made from |

Given the adapter's own parameters, `between` derives nothing and checks them against
the two ends. An adjusted adapter, with a longer end or a bore opened by what the first
print showed, is checked again and says which end no longer seats.

`Adapter.placed()` stands the two ends and the adapter where their interfaces meet
(`connections.place`), each node at its part's parameters. The end that `a` meets stays
where it is, the adapter is pushed on, and the other end is turned over onto it.

### What is checked, and what only a print shows

| Checked here | Only the real things show |
|---|---|
| each end seats by the rule for a spigot and a socket | how tight it feels, and whether a 1.2 taper holds without a clamp |
| the profile prints without support at a 2.0 wall | whether the printer draws a bore and an outside to size. That is measured and fed back to the printer's slices ([slicer.md](slicer.md#a-printer-tuned-from-its-prints)) |
| the render is the interfaces declared, to 0.05 (`apothecary parts verify`) | a hose's real bore and give, and a port's real bore, measured with calipers at the mouth and 20 mm in |

So measure each end and tick `measured` before generating. If the printed adapter is
too tight or too loose at an end, open or close that end's `a_d` or `b_d` by what was
felt, and check again. With a 1.2 taper over 25, each 0.1 of diameter moves the seat
about 2 mm.

## Asking

| | Command line | HTTP |
|---|---|---|
| a part's interfaces | `apothecary parts interfaces NAME[@PRESET]` (`--json-out`, `-p`) | `GET /parts/{name}/interfaces?preset=` |
| how two fit | `apothecary parts fit PART[@PRESET][.INTERFACE] PART[@PRESET][.INTERFACE]` | `GET /parts/{name}/interfaces/{interface}/fit?to=part[@preset].interface&preset=` |
| on the render | `apothecary parts verify NAME` | |
| the adapter between two ends | `apothecary parts adapter END END` (`-a`, `-b` a number over an end's preset; `-p` the adapter's own; `--json-out`) | `POST /parts/hose_adapter/between` with `{a, b, params?}`, each end `{part, preset?, interface?, params?}` |

`apothecary parts adapter` ends with the `-p` pairs that slice what it derived.
`apothecary slicer slice hose_adapter -p ...` slices that variant for a printer
([slicer.md](slicer.md#slicing)).

`parts fit` with a part named alone tries each of its interfaces against each of the
other's, those that seat first, and exits 1 when nothing seats. `PART@PRESET` stands a
part at one of its presets ([parts-authoring.md](parts-authoring.md#presets)).

In the page, ⇄ Adapter in **Selected** keeps one end, then makes the adapter between it
and the other
([viewer.md](viewer.md#presets-and-the-adapter-between-two-ends)). *Join a hose* is
that journey in the tour.

## In the problems index

`apothecary problems` lists two kinds from here (`apothecary/spaces.py`):

- `unmeasured` is an interface whose numbers are a stub's. A measurement closes it.
- `misfit` is a site's connection that does not fit, or does not stand where it meets.
  A change in apothecary closes it.

## Not yet

- The viewer draws no interface and makes no connection. The adapter it makes is the
  one exception, drawn with its two ends stood where `Adapter.placed()` says.
- A site's connections are not placed when it loads.
- A node's `params` are read by connections and by nothing that draws, so a viewer
  draws its part at the part's defaults.
- Only the spigot and the socket have a rule. A thread, a DIN rail, a VESA pattern or a
  bolt pattern is each a type with its own rule, citing its standard.
