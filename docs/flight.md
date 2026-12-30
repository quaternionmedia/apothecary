# Wings and frames

Two parts that fly: `airfoil_wing`, half a wing on a NACA four-digit section, and
`multirotor_frame`, three to eight arms round a hub.
[parts/flight/README.md](../parts/flight/README.md) says how to print them;
[walkthrough 71](../walkthrough/71-a-wing-and-a-frame.md) goes through the numbers.
Neither has been printed or flown.

## The section

`apothecary/airfoils.py` holds the published equations (NACA Report 460, 1933),
on a chord of one with `m` the camber, `p` where it is greatest and `t` the
thickness:

| | |
|---|---|
| Half thickness | `5 t (0.2969 √x − 0.1260 x − 0.3516 x² + 0.2843 x³ − 0.1015 x⁴)` |
| Camber line, ahead of `p` | `m / p² (2 p x − x²)` |
| Camber line, behind it | `m / (1 − p)² (1 − 2 p + 2 p x − x²)` |
| The surfaces | the half thickness laid off square to the camber line, either side |

`tests/test_airfoils.py` holds them to the tabulated ordinates of NACA 2412 and
4412 and to a computed 0012. As published the trailing edge is open, 0.25 % of
the chord thick on a 12 % section; `closed` swaps the last coefficient for
−0.1036, which brings it to a point. At the default tip the open edge is
about a quarter of a millimetre, less than one line of a 0.4 mm nozzle.

The parameters are a designation's digits, each free to be a fraction: NACA 2412
is `camber=2`, `camber_at=40`, `thickness=12`.

```bash
uv run apothecary flight section 2412 --points 60 > naca2412.dat   # the ordinates, in the Selig layout
```

## The wing

The root's section stands on the bed with its quarter chord at the origin, x aft,
y up as it flies and z out along the span. At each of `sections` stations the
section is scaled to the chord there, turned nose down by its share of `washout`
about its quarter chord, and moved by the sweep and the dihedral. So `sweep` is
the quarter chord line's, and with neither sweep nor dihedral the bore at the
quarter chord stands upright but for the camber line's fall with the chord.
`sections` matters only where the wing twists; without `washout` two draw the
same wing.

That is the left half; `hand=right` is its mirror image. The bore, `spar` across
and 0.2 mm more, runs straight from the root's camber line to the tip's at
`spar_at`. A bore that would leave less than 0.8 mm of wing round it at any
station is refused, naming the tightest.

The SCAD is the source, and `apothecary/projects/parts/airfoil_wing.py` mirrors
it for the envelope, the bore's interface and the figures;
`tests/test_airfoil_wing_part.py` holds the two together.

## The frame

Two round plates clamp the arms, two bolts to an arm. A mount and a leg each
slide on by a sleeve and take one bolt. Each length follows from what it has to
clear:

| | Set by |
|---|---|
| Where the arms begin | The flight controller's bolts and their nuts, a `stack` square, or the arm beside |
| Where they end | The motor's pad, so the motor's bolts are reached from under it |
| Where the leg stands | Midway between the hub and the mount |
| The strap's slots | As far apart as they fit inside the arms' ends |

The motor's bolts are two pairs, `motor_bolts` apart along the arm and
`motor_bolts_across` across it. The defaults, 19 and 16 mm of M3, are the cross
many 28 mm motors have; a motor on a square of bolts is its diagonal, both ways
(16 mm square: 22.6). A motor's own drawing decides.

`arm=tube` clamps bought square tube, `arm_size` by `arm_wall`, and `piece=arm`
draws it cut and drilled. `arm=ibeam` prints the arms, a solid block at each
bolt. Values that do not go together are refused, each in words
(`problems_of`): a plate too small to hold two bolts, legs that would meet the
mounts, motors that would meet one another.

| Preset | |
|---|---|
| `printed_arms` | The default frame, its arms printed |
| `quad_250` | 10 mm tube on a 250 mm circle, for 5 inch propellers |
| `hex_550` | Six arms on a 550 mm circle |

## The figures

```bash
uv run apothecary flight metrics airfoil_wing -p span=500
uv run apothecary flight metrics multirotor_frame@quad_250 --format json   # flight/metrics/1
```

`flight/metrics/1` is computed from the parameters
(`apothecary/flight_metrics.py`), nothing rendered. A wing's are of both halves:
its area, aspect ratio, mean aerodynamic chord and volume. A frame's are the
largest propeller whose tips clear the next one's by 10 mm, what an arm is cut to
and drilled at, and its section's area and second moment, which compare a tube
with an I-beam of one material: what a printed arm lacks is mostly its
material's stiffness, which is not in them.

What they are not: lift, drag, thrust, strength or a flying weight. No control
surface or hinge is drawn, and no joint between a wing and a frame.

## Where they come from

The frame's idea is Matteo Novelli's parametric quadcopter (15 February 2016): a
hub, square arms and printed mounts and landing gear, sized by parameters. No
licence was found for that design, so nothing of it is here: this frame is drawn
afresh, from what its parts have to hold and clear. The wing grew out of Peter
Kagstrom's 2018 experiments in lofting a wing between ribs and drawing a NACA
section in OpenSCAD, and the printed I-beam arm out of a sketch of the same time;
the section is the published one here.
