# Wings and frames

Two parts that fly: `airfoil_wing`, half a wing on a NACA four-digit section, and
`multirotor_frame`, three to eight arms round a hub.
[parts/flight/README.md](../parts/flight/README.md) says how to print them;
[Worked](#worked) goes through the numbers.
Neither has been printed or flown.

## The section

`apothecary/projects/airfoils.py` holds the published equations (NACA Report 460, 1933),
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
bolt. `apothecary parts verify multirotor_frame` reads each of the flight controller's and
the motors' bolt holes on the render. Values that do not go together are refused, each in words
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
(`apothecary/projects/flight_metrics.py`), nothing rendered. A wing's are of both halves:
its area, aspect ratio, mean aerodynamic chord and volume. A frame's are the
largest propeller whose tips clear the next one's by 10 mm, what an arm is cut to
and drilled at, and its section's area and second moment, which compare a tube
with an I-beam of one material: what a printed arm lacks is mostly its
material's stiffness, which is not in them.

What they are not: lift, drag, thrust, strength or a flying weight. No control
surface or hinge is drawn, and no joint between a wing and a frame.

## Worked

Nothing here runs OpenSCAD, and `tests/test_flight_metrics.py` runs every line.

### A section from its digits

The digits are the camber, where along the chord it is greatest, and the
thickness, in the published equations:

    >>> from apothecary.projects import airfoils
    >>> m, p, t = airfoils.digits("2412")
    >>> m, p, t
    (0.02, 0.4, 0.12)
    >>> round(100 * airfoils.half_thickness(0.3, t), 3)
    6.002
    >>> airfoils.camber_line(p, m, p)
    (0.02, 0.0)

They are digits, not a number: 0020 is a symmetrical section 20 % thick.

    >>> airfoils.digits("0020")
    (0.0, 0.0, 0.2)
    >>> airfoils.digits("20")
    Traceback (most recent call last):
    ValueError: '20' is not four digits, as NACA 2412 is

As published the trailing edge is a quarter of a hundredth of the chord thick;
closed, it is a point:

    >>> round(200 * airfoils.half_thickness(1, t), 3)
    0.252
    >>> abs(airfoils.half_thickness(1, t, closed=True)) < 1e-12
    True

### A wing on it

    >>> from apothecary.projects.parts import airfoil_wing as aw
    >>> wing = aw.Params()
    >>> wing.root_chord, wing.tip_chord, wing.span, wing.washout
    (120.0, 90.0, 160.0, 2.0)

It stands on its root, its quarter chord at the origin. The tip is a smaller
section turned two degrees nose down, its leading edge below the quarter chord:

    >>> nose = aw.ring(wing, 1)[wing.points]
    >>> [round(v, 2) for v in nose]
    [-22.49, -0.79, 160.0]

A 5 mm rod goes from root to tip. One that would break the skin is refused, and
the refusal says where:

    >>> [(rod.name, rod.diameter, round(rod.length)) for rod in aw.DEFAULT.bought()]
    [('spar rod', 5.0, 160)]
    >>> aw.DEFAULT.validate_overrides({"spar": 10})
    Traceback (most recent call last):
    pydantic_core._pydantic_core.ValidationError: 1 validation error for Params
      Value error, a 10 rod at 25 % of the chord leaves less than 0.8 of wing round it 160 mm out, where the chord is 90 ...

What the wing comes to, both halves:

    >>> from apothecary.projects.flight_metrics import metrics_of
    >>> at = metrics_of("airfoil_wing").flat()
    >>> at["section.designation"], at["planform.span"], at["planform.area"]
    ('NACA 2412', 320.0, 336.0)
    >>> round(at["planform.aspect_ratio"], 2), round(at["planform.mean_chord"], 1)
    (3.05, 105.7)

### A frame round a hub

    >>> from apothecary.projects.parts import multirotor_frame as mf
    >>> frame = mf.Params()
    >>> frame.arms, frame.wheelbase, frame.arm, frame.headings
    (4, 400.0, 'tube', [45.0, 135.0, 225.0, 315.0])

An arm begins clear of the flight controller's bolts and ends short of the
motor, which leaves a tube to cut and four holes to drill in it:

    >>> at = metrics_of("multirotor_frame").flat()
    >>> round(at["arm.length"], 1), at["arm.drill"]
    (154.9, '6.0, 22.9, 76.9, 139.9')

Six arms on a circle stand as far apart as from the middle, less for the
propellers' tips to clear one another:

    >>> six = metrics_of("multirotor_frame", mf.DEFAULT.preset("hex_550")).flat()
    >>> round(six["layout.motor_spacing"], 6), round(six["layout.largest_propeller"], 6)
    (275.0, 265.0)

Printed as I-beams the arms are nothing to buy, and have less in them against
bending than a tube of the same wall:

    >>> beam = metrics_of("multirotor_frame", mf.DEFAULT.preset("printed_arms")).flat()
    >>> round(at["arm.second_moment"]), round(beam["arm.second_moment"])
    (2999, 2777)
    >>> [b.name for b in mf.DEFAULT.bought({"arm": "ibeam"})]
    ['hub bolt', 'sleeve bolt', 'stack bolt', 'motor bolt', 'motor']

A set of values that does not go together says what would:

    >>> mf.problems_of(mf.Params.model_construct(**{**frame.model_dump(), "wheelbase": 260.0}))
    ["between the hub and the mount an arm shows 26, and a leg's sleeve is 30: a wheelbase of 272 or more"]

## Where they come from

The frame's idea is Matteo Novelli's parametric quadcopter (15 February 2016): a
hub, square arms and printed mounts and landing gear, sized by parameters. No
licence was found for that design, so nothing of it is here: this frame is drawn
afresh, from what its parts have to hold and clear. The wing grew out of Peter
Kagstrom's 2018 experiments in lofting a wing between ribs and drawing a NACA
section in OpenSCAD, and the printed I-beam arm out of a sketch of the same time;
the section is the published one here.
