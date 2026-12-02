# Lighting: a theatre, its rig, and a console's levels

A site can carry a lighting rig: fixture types, a patch (channel, universe and address,
position, orientation), and live levels from a console. The viewer draws each placed
fixture in the colour its levels give it, with a beam. Its **Lighting** window, a tab
beside Pictures while the site has a rig, lists the patches that have no position, with
the console's own words.

`apothecary/lighting.py` is the model, and is tied to no one theatre.
`apothecary/theatre_site.py` is the example that uses it, the `theatre` site.

## The theatre

**The shell** is the `theatre` part (`parts/theatre/theatre.scad`): the stage floor,
its side and upstage walls, the proscenium wall with its opening, the pit below the
stage, and the side walls running downstage into the house. Each size is a slider under
Part › Edit on the shell's ring, at `/viewer/sites/theatre`:

- stage width and depth
- wall height
- how far the house runs downstage
- the proscenium opening's width and height
- the pit's width, length and depth

Apply draws the resized shell. Every default is a measurement of one real stage house,
traced from its plan. The shell is a few boxes, not the outline. The house's seating,
its back wall and the fly tower are not drawn.

**The site's pieces** are its subsystems, as the garage's are:

| Piece | What it is |
|---|---|
| `theatre` | The shell, the building's walls. It is drawn faded, and a click passes through it to what hangs inside |
| `lighting` | The rig, by its hanging positions: `foh`, `1st_electric`, `2nd_electric`, `3rd_electric_cyc`, `groundrow`, `house`. Each holds the fixtures whose label names it ("FOH 3" hangs on `foh`). A step into `lighting` shows the positions, and a step into a position shows its fixtures, each named by its channel and label (`ch3_FOH_3`) |
| `scenery` | The scenic elements |

Site's chips (wall, lighting, scenic) expand a subsystem at any depth.

**The frame** is in millimetres. The origin is the plaster line's centre on the stage
floor. +x is to the right as the house sees the stage, +y is upstage, and +z is up. The
rig's positions are metres in the same frame.

## The rig, and another in its place

A rig is a folder of a console's two exports:

- `patches.csv`: channel, fixture type, address, label, position, orientation
- `fixture-parameters.csv`: each type's parameters

The site reads the folder `APOTHECARY_THEATRE_RIG` names, else `examples/theatre-rig/`.
That is a made-up rig of front of house, three electrics, a cyc groundrow, house lights
and two scenic elements, hung for the shell at its defaults. Any console's exports,
saved under those two names in a folder, stand in for it:

    APOTHECARY_THEATRE_RIG=/path/to/a/rig uv run apothecary serve

A beam starts pointing straight down. The patch's ORIENTATION is Euler degrees in the
site's frame, with X tilting the beam towards upstage. The site's check names:

- a fixture the shell at its defaults does not hold
- an unknown fixture type
- a DMX map that does not fit its address span
- two patches on one address

The rig hangs where its exports place it, so a shell resized by its sliders does not
move it. A rig that follows the shell would hang electrics at fractions of the stage
depth and spread fixtures across the opening. That needs the site rebuilt from the
part's applied numbers, which the server does not know: an applied variant belongs to
the page's tab.

## Getting levels in

| Way | What it does |
|---|---|
| `apothecary serve --console-sacn` | Listens on UDP 5568 for a console's sACN (E1.31), multicast or unicast to this machine, for the universes the rig patches. Point the console's (or Eos Visualizer's) sACN output at this machine. Only addressed fixtures carry DMX. The DMX channel order of each fixture type is in `lighting.DMX_MAPS` |
| `apothecary serve --console-osc` | Listens on UDP 8001 for an Eos console's OSC output, and shows its status (command line, active channels) beside the lighting. It keeps the latest arguments of each `/eos/out/...` message (`status` in the state). It carries no levels: Eos sends per-channel levels only to a program that has subscribed, and a subscription is a message sent to the console, which the guard refuses |
| `PUT /sites/{site}/lighting/state` | Takes levels by channel number (`{"levels": {"1": {"Intens": 0.5}}}`), or a universe's slots as base64. A bridge feeds what has no address this way: movers, virtual layers and servers, scenic elements |
| `apothecary lighting simulate` | Sweeps every fixture, to show the viewer with no console. `apothecary serve --simulated` runs the same sweep itself, unless a real console is listened for |

For OSC, in Eos open Setup > System > Show Control. Set OSC to UDP, the TX IP to this
machine's address, and the TX port to 8001.

`GET /sites/{site}/lighting` is the rig and its checks. `GET .../lighting/state` is the
latest levels, their age, and each channel's colour.

## What the guard allows

`apothecary/stays_local.py` still refuses every connect and send beyond this machine.
The one change is `console_listener()`: a UDP socket on a console port that may bind
beyond loopback, on 5568 (sACN) or 8001 (OSC) alone, and receives only. A test holds it
to the two receivers.

Not built: asking the console for anything (OSC subscribe or get).
