# The Airgap

The `airgap` part is a rotor and stator pair of any base form. The Airgap window is that
part as a field, torque and dynamics model. The window
reads the part's top-level assignments and computes from them: the SCAD editor's text
while the part is being edited, the part's file otherwise. What the window chooses is
written back into that text, where the editor's check and render see it, so the
geometry has one source ([parts-authoring.md](parts-authoring.md), *the text is the
truth*).

## The part

[parts/airgap/airgap.scad](../parts/airgap/airgap.scad) computes every surface from the
assignments at its top, grouped as the customizer groups them: `[Scale]`, `[Rotor]`,
`[Stator]`, `[Windings]`.

- **Each side** starts from a base curve: circle, ellipse, superellipse, rounded polygon
  or constant-width support curve. It is scaled in its own frame by a nautilus step, a
  Möbius ribbon's reach and fractal teeth. It is then rotated and offset from the
  machine axis, and re-sampled as a polar profile about that axis.
- **The bore** is scaled so the closest approach over every rotor angle is the nominal
  gap.
- **The stator** can be cut into covered segments behind a concentric, round, square or
  hexagonal frame.
- **Windings** reduce to conductor stations: tooth coils, lap coils, wave windings,
  toroidal belts, a sinusoidal sheet or stations typed by hand. Each bundle is swept as
  one polyhedron.

Part › Edit edits it as any part ([walkthrough page
06](../walkthrough/06-editing-a-parts-scad.md)).

`apothecary/projects/parts/airgap.py` mirrors the pipeline in Python for the envelope
and the checks. `tests/test_airgap_part.py` runs the SCAD with `-D
echo_surfaces=true` and holds radii, coverage, stations and conductor paths to it. With
`--slow` it holds the declared envelope to the rendered one. The part's README lists the
parameters worth tuning first and what a render costs on each OpenSCAD. [Walkthrough
page 17](../walkthrough/17-a-part-that-computes-itself.md) runs the mirror and the
document in doctests.

## The window

Choose **Panels › Airgap › Airgap** on the canvas ring. The **Airgap** window opens as a
tab beside Pictures. It draws the section: the rotor at its angle, the stator's iron by
covered run, the gap field or the gap as colour, and each conductor with its phase and
its sense.

What it computes is in the windows below, grouped under Airgap in the header's ⊞ Windows
and in every stack's + ([the windows](viewer.md#the-windows)). One opened while the
Airgap is open is a tab beside it. Panels › Windows › Airgap view lays them all out, the
world among them. The Airgap is a focused system, and these windows are its entry in
`apothecary/systems.py`.

| Window | |
|---|---|
| Metrics | One document, `airgap/metrics/1`: geometry, windings, the static field and torque, the run |
| Winding functions and gap field | Each phase's N(θ), and the signed gap flux density at the rotor angle |
| Gap map g(θ, φ) | The gap over stator angle and rotor angle; rotor features sweep as diagonals, stator features stand as verticals |
| Phase inductance and commutation | Each phase's L against rotor angle, and the currents the rig's excitation applies |
| Co-energy and torque | W′ and T against rotor angle |
| Harmonic overlap | The orders both surfaces carry, and the dominant ripple order |
| Run-up, Rotor orbit, Vibration spectrum | The run: speed and torque against time, the rotor centre's path with the clearance and touchdown rings, the stator's modes, and their spectrum |
| Rig | The settings the geometry runs under, as one JSON document |
| Sweep | A metric mapped over two of the SCAD's names |

The window computes in the browser, in the same degrees and with the same nudges as the
SCAD, and fetches nothing from outside the page. It computes surfaces, winding
functions, the permeance tables, co-energy and torque by finite difference, the
generalized magnetic forces and stiffnesses per degree of freedom, and a run of the
rotor's spin, whirl and axial motion with the stator's modes under the rig (RK4).

### Following the text

While the airgap part is in the editor, the window follows every edit of its text within
the frame, and says *following the editor*. A preset chosen in the window is written
into the text, the editor checks and renders it as any edit, and the rig the preset
names is set. A sweep cell clicked writes its two values the same way.

With no editor on the part, the window holds its own values (*the panel's own values*)
until To editor writes them.

### The verbs

Panels › Airgap holds the window and seven verbs. Each is also the window's button of
the same name, which wears the cell's address.

| Cell | |
|---|---|
| Airgap | The window shown or hidden |
| Play | The rotor spun, or the run played, and paused; what Play moves is the rig's `playback` |
| Sweep | The metric the sweep line names mapped over its two ranges, in the Sweep window, opened if it was closed |
| To editor | The window's values written into the airgap part's text; Part › Edit opened on it first where this site has it |
| From editor | The part's text read again |
| Copy SCAD | The part's text with the window's values written in, copied |
| Copy metrics | The metrics document copied |
| Reset | The window back on the part's own text, its rig and sweep as they start |

### The rig

The rig is what the geometry runs under, one JSON document in the Rig window. It holds
the excitation (`excite` auto · sin · dc · uniform, `current` in A, `advance` in
electrical degrees) and the drive, load, bearing, axial, carrier, yoke and playback
settings. A value outside its range is clamped and said. An unknown name is refused.
The settings and their ranges are `DYN_SPECS` in `apothecary/static/widgets/airgap.js`.

### The sweep

The sweep is one line: `stator_teeth_n 3..24 × rotor_rib_k 0..12 → mean_torque`. It
names two of the SCAD's names with their ranges, and the metric: `mean_torque`,
`ripple`, `peak_b`, `mean_coenergy` or `dominant_order`. Run maps it.

## The metrics document

The window says its figures as one document, `airgap/metrics/1`. It has at most one each
of the groups `geometry`, `windings`, `field` and `dynamics`, in that order of meaning.
A metric is `{key, label, value, unit, note}`. Its value is a finite number, a string, a
boolean, or `null` for *unavailable*.

Only the window computes a figure. Python validates and renders:

- `GET /airgap/metrics/schema`: the JSON Schema, the published contract.
- `POST /airgap/metrics/validate`: a document read back normalized, or as Markdown with
  `?format=md`. A 422 names what is wrong with one.
- `apothecary airgap metrics validate <file> [--format summary|json|md]` and
  `apothecary airgap metrics schema`: the same from the shell.

The Markdown view rounds for display and never recomputes.
`tests/test_airgap_metrics.py` holds the contract and that promise.

## What the gap is taken to be

The airgap part and its window take the machine to be two rigid bodies about one axis.
The figures of the metrics document stand on these assumptions:

- The rotor turns rigidly about that axis, and the stator stands still. An offset rotor
  is an eccentric turning with the axis, a cam.
- The gap is read along rays from the axis: the bore's radius less the rotor's, `g(θ,
  φ)`. It is the same all along the stack.

- The field counts the gap's reluctance alone, as though the iron took none, with no
  fringing.
- The masses are of steel's density.
- The run moves the rotor's centre and the stator's modes as small changes added to that
  same radial gap.

## A gap that is not one number

`apothecary/gap_geometry.py` measures a gap that varies along the machine and with the
pose of what moves, for bodies that are not one rigid pair about one axis. A body is a
polygon in its own frame, and a pose places it. Both bodies may move.

It reads two gaps, and gives each one's least, its mean and where the least is:

- **The radial gap** along rays from a centre, which is the airgap's.
- **The clearance** from each point of one boundary to the nearest of the other. It is
  what closes at a contact, and what a collision is.

For bodies a ray crosses once, the clearance is never more than the radial gap on the
same ray.

Through a sequence of poses it follows the closest approach, and says how far the
approach goes round each body and along each:

| It | When the closest approach |
|---|---|
| *sweeps* | goes round the stator and stays at one place on the rotor (a cam, the airgap's offset rotor) |
| *stands* | stays at one place on the stator and goes round the rotor |
| *rolls* | goes round both the same distance |
| *slips* | goes round both, by different distances |
| *rocks* | goes round neither |

Every distance is between polygons, within a circle's sagitta of the circle. The module
knows no field, force or material. Its figures are not in the metrics document.

[Walkthrough page 44](../walkthrough/44-a-gap-that-travels.md) runs it on the airgap's
eccentric rotor and on the rolling and flexure rotors below. [Page
49](../walkthrough/49-a-disc-on-its-pins.md) runs it on the cycloidal disc.

## Rotors that do not turn on a shaft

A conventional machine is a rigid rotor, a rigid stator and a uniform gap, and its
motion is one rigid turn. Each family below lets one of those go.

| Family | The motion | The gap | Here |
|---|---|---|---|
| Rolling and eccentric | The rotor's centre goes round and the rotor turns slowly back under it, rolling on the stator: a rolling rotor, a wobble plate, a cycloidal disc on pins | Closes at one point, or a few, that travels with the orbit | `rolling_rotor`, `cycloidal_disc` |
| Travelling and strain wave | A flexible ring is pushed into a wave that goes round; the ring creeps by its difference in length or teeth from what it rolls in: a strain-wave gear's flexspline, a peristaltic drive | Closes at the wave's crests, several at once, travelling | the panel's run drives a travelling wave across the yoke (its peristaltic preset); no part |
| Compliant and flexure-borne | The rotor turns or oscillates a few degrees on printed leaves instead of a bearing; the rotor and the stator are one piece | Unchanged along the rays; a gap at a flank closes to a stop | `flexure_rotor` |
| Segmented and distributed | Many movers in one stator's field: tiles, a chain, a track; the gap unrolled along a line or wrapped on a cone or a sphere | One gap per mover, each its own function of position | none |
| Soft and bio-shaped | Fins, inchworms, antagonistic pairs: the stator is whatever is anchored at the moment | Between each actuator and its anchor, changing with the gait | none |

### The rolling rotor

[`rolling_rotor`](../parts/rolling_rotor/README.md) is the airgap's pair with the shaft
taken away: a disc of radius `bore - eccentricity` in a track of radius `bore`.

- **The pose.** At `orbit` the disc's centre stands `eccentricity` off the axis, where
  the disc touches the track. Rolling without slip, it has turned back `orbit *
  eccentricity / (bore - eccentricity)`.
- **The gap.** The pole teeth stand back from the track by `gap`. The gap to the poles
  is `gap` where the rotor touches, and `gap` plus twice the eccentricity opposite.
- **The closest approach** goes once round the stator and `bore / (bore -
  eccentricity)` times round the rotor each orbit.

The roll without slip is the pose's assumption, and nothing in the part enforces it.

### The flexure rotor

[`flexure_rotor`](../parts/flexure_rotor/README.md) is the airgap's pair with the
bearing printed in: a hub with lobes inside a ring with posts, joined by leaves, in one
piece.

- **The gap along the rays.** The hub turns rigidly about the axis by bending the
  leaves, so its gap along the rays is the airgap's `g(θ, φ)` over a few degrees.
- **The flank gap.** Each lobe has a post `stop` degrees round from it. Turned that way,
  the gap between their flanks is `post_r * sin(stop - swing)` until they touch.
- **A leaf.** Drawn at `swing`, each leaf is the cubic of a beam built in at both ends.
  The strain at its surface is half its thickness times its sharpest curvature. For a
  small turn `a` that is `leaf * a * (2 L + 3 hub) / L^2`, with `L` the leaf's length.

A pocket in each lobe and each post takes what is bought.

### The cycloidal disc

[`cycloidal_disc`](../parts/cycloidal_disc/README.md) is the rolling rotor with teeth.
`pins` pins stand in a ring of radius `pin_circle` in the stator's floor, and the disc
inside them has one lobe fewer. A crank carries the disc's centre round a circle of
radius `eccentricity`. At `crank` the disc has turned `-crank / (pins - 1)`, so `pins -
1` turns of the crank turn it once. A disc turned any other way would stand in a pin.

**The flank is constructed, not quoted.** Seen from the disc as the pose turns it, every
pin's centre runs on one curve, `c(s) = (R cos s - E cos N s, R sin s - E sin N s)`
with `R = pin_circle`, `E = eccentricity` and `N = pins`. The flank is that curve's
inner parallel at the pin's radius plus `clearance`. So each pin stands `clearance` from
the flank at every turn of the crank, all of them at once. That holds where the curve
does not loop (`R > E N`) and its parallel does not fold at a lobe's tip. A set that
does either is refused.

**The part's two guards** are measured from the outlines:

- At every crank, every pin stands the clearance from the flank, within how far the
  drawn polygon stands from its curve (`profile_sagitta`). A flank moved in by 0.02 mm
  fails this guard.
- The disc can turn a little either way about its own centre before it meets a pin.
  That is its backlash as drawn, and the middle of it is the pose's turn. A pose turned
  back by the pins' count instead of the lobes' fails both guards.

**What rolls and what slides.** The pitch circles, `E N` and `E (N - 1)`, roll on each
other. A fixed pin's contact with the flank does not roll. It stays on the pin, sweeping
back and forth across the pin's face, and goes a lobe round the disc each turn of the
crank. That is several times as far along the flank as across the pin, so the flank
slides on the pin.

**The output's pins**, on a disc turning on the axis, each run round the wall of a hole
a pin's diameter and twice the eccentricity across. Their centres are the eccentricity
from the holes' centres at every crank.

## The motion view

A part whose pieces move against one another as one of its parameters goes declares a
motion (`BasePart.motion`, [docs/parts-authoring.md](parts-authoring.md#a-part-that-moves)).
The motion names the parameter and its range, the piece that stands still and those that
move, each drawn by the SCAD alone in its own frame (`piece`), and the wrapper's pose
function.

`GET /parts/{name}/motion` samples that function at the motion's step into one document,
`motion/1` (`apothecary/motion.py`):

- each moving piece's pose at each sample, a turn about the part's z axis and a shift
  across it;
- each bent piece's outlines at each sample;
- each gap the part follows, measured there with `gap_geometry`: its least, and where
  that is on each body.

**The Motion window** (Part › View › Motion on the part's ring, a window of the Part
group) draws each piece once through OpenSCAD and from then on only moves them: Play,
Back, Step, Reset and a slider over the parameter. The
part is framed looking down the axis its pieces turn about, a little off it. Its still
piece is drawn see-through.

**Between two samples** the page takes each of x, y and turn in proportion. The table
says how far that puts any point of a piece from where the part's own pose function
puts it, the worst over the middle of every step. A gap is read as the nearest sample's,
as the server measured it. The page computes none.

| Part | Its motion | What moves | What is followed |
|---|---|---|---|
| `rolling_rotor` | `orbit`, 0 to 360 | The rotor, rolling on its track without slip, as the pose assumes | The rotor on its track, its contact going round; the poles to the rotor |
| `flexure_rotor` | `swing`, `-stop` to `stop` | The hub and its lobes, turned rigidly; each leaf redrawn at each sample from the model's own cubic, which is the drawing's shape and not a simulation of the bending | Each lobe's flank to its post, closing to the stop |
| `cycloidal_disc` | `crank`, 0 to 360 | The disc, carried round and turned back by its lobes; the output's pins, bought and not drawn, turning with it | Each pin to the disc |

A machine whose pieces ride its axes with its tool's mark keeps `kinematics`
([docs/cnc.md](cnc.md)). A motion is a part's own, followed by no poll.

### Which view shows which machine

The Airgap window and its metrics document take the machine to be the airgap part. Its
gap is `g(θ, φ) =
S(θ) - R(θ - φ)`: the bore's radius along the ray at `θ`, less the rotor's radius along
the same ray in the rotor's own frame, which a rigid turn by `φ` shifts round.

That subtraction is the whole pose. A rotor whose centre moves, or that turns
back as it goes round, is not a shift of `R` round the axis. The formula, its document
(`airgap/metrics/1`) and the record that governs them stop there.

So the Airgap window shows the airgap part. The motion view shows the rolling rotor, the
flexure rotor and the cycloidal disc, each gap measured from their outlines at each
pose.

### What is bought, drawn

Printed plastic carries next to no magnetic flux, so as drawn none of the three can pull
anything. Each takes inserts in pockets cut from the top, each parameter 0 for none.

| Part | Its pockets | Cut at its defaults |
|---|---|---|
| The rolling rotor | In its teeth and round its rotor's rim (`pole_insert`, `rim_insert`) | no |
| The flexure rotor | In its lobes and posts (`pocket`) | yes |
| The cycloidal disc | Under its lobes and in its wall between the pins (`lobe_insert`, `pole_insert`) | no |

The wrapper lists what goes in each hole as bought (`BasePart.bought`), with the pins,
bearings and output pins. It gives each kind's count, an insert's diameter 0.2 mm under
its pocket's, its length, and the interfaces it sits in.

The SCAD never draws them, so no printed STL holds one. While the Motion window's Bought
is ticked, the window draws them riding the piece each sits in. Their material is the
owner's to choose. Nothing here says what one would pull, or how hard.

## What is measured, and what is not

The parts are measured from their outlines, by the functions their modules name. Their
tests hold each measure to an answer known without it: a closed form, the SCAD's echo,
or a render.

| Measured from geometry | Not measured here |
|---|---|
| The gap at every point of the stator, the posts or the pins, at any orbit, swing or crank, its least and where that is | Force, torque, flux, inductance: no field is solved |
| Each pin's gap to the cycloidal disc's flank, and how far the disc can turn at a standing crank before it meets one: its backlash as drawn | The backlash of a print on bought pins, and whether its disc runs or binds |
| Where the closest approach goes through a cycle, on each body, and whether it rolls or slips | Whether a real track rolls without slipping |
| That nothing touches but what is meant to, through the whole motion, and the swing at which a stop is reached | How hard the stop is met, and what wears |
| A slot's cross-section, the room its coils share | How many turns of which wire fit, and how warm they run |
| A leaf's bending strain at a swing | The leaves' stiffness, the hub's ringing, and whether a leaf survives the strain: the filament's and the print's |
| Where a pin's contact slides along the disc's flank, and how far | What the sliding costs and how the flanks wear |
| Each piece's solid volume | Its mass, which is that times the filament's density and the slicer's fill |

A textbook relation can say which way a figure goes and not how far. The pull across a
gap between iron faces rises as the gap closes, for a given current. Nothing here puts a
number on it for these parts.

## At the bench

The printed parts settle what the geometry leaves open:

1. **Does the rotor roll?** Drive the rolling rotor's orbit by hand, with a crank
   through a bearing in its centre hole, for a counted number of orbits. Mark how far
   the rotor turns back. Without slip it turns back the eccentricity over its radius of
   a turn each orbit. The difference is the slip. Measure it with the rotor free, and
   again with a weight hung from it.
2. **How stiff are the leaves, and how do they ring?** Hang known weights from an arm on
   the flexure rotor's hub and read the swing, or read the arm's pull at the stop with a
   force gauge. Then pluck the hub and film it ring down. That gives the leaves' turning
   stiffness, the hub's frequency and how fast it dies away, for that filament and
   print. Cycling it to the stop many times says whether the leaves last.
3. **How does the pull grow as the gap closes?** Set a magnet in a lobe's pocket and a
   steel slug in its post's. Read the force at the lobe with a gauge at several swings,
   with each swing's flank gap read from `flank_gap`. That gives the curve of pull
   against gap for those pieces, and whether it beats the leaves before the stop.
4. **How much does the cycloidal disc's output give?** Hold the crank still and turn the
   output by hand each way against a dial or a long pointer at a known radius. The angle
   between the two stops is the backlash of that print on those pins, beside the
   `free_turn` drawn for its clearance. Repeat at several cranks, since the drawn one
   changes with the crank.
5. **Do the pins bind?** Turn the crank through whole turns of the output, once with
   bought dowels and once with `printed_pins`, and note where it catches or stops. Then
   step the disc's `clearance` down. That says whether a printed disc runs on its pins
   at a clearance, and whether printed pins hold their size.

## What it costs the page

The Airgap adds controls of the viewer's own, some of them ring-backed, which
`apothecary census` counts ([census.md](census.md)). It adds one cell to the canvas
ring's Panels, seated last, so no address before it moved.

The Motion window's controls are each a cell of Part › View › Motion, seated after Fit,
so no cell of View moved. `apothecary census` counts them among the viewer's own and the
ring-backed.
