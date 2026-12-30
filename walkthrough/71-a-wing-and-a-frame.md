# A wing and a frame

**Hermetic.** Nothing here runs OpenSCAD; `apothecary.airfoils`, the two parts'
Python and `apothecary.flight_metrics` compute.

`airfoil_wing` is half a wing on a NACA four-digit section, and
`multirotor_frame` three to eight arms round a hub.
[docs/flight.md](../docs/flight.md) is the reference.

## A section from its digits

The digits are the camber, where along the chord it is greatest, and the
thickness, in the published equations:

    >>> from apothecary import airfoils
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

## A wing on it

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

    >>> from apothecary.flight_metrics import metrics_of
    >>> at = metrics_of("airfoil_wing").flat()
    >>> at["section.designation"], at["planform.span"], at["planform.area"]
    ('NACA 2412', 320.0, 336.0)
    >>> round(at["planform.aspect_ratio"], 2), round(at["planform.mean_chord"], 1)
    (3.05, 105.7)

## A frame round a hub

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

## Recipes

| | |
|---|---|
| Render the wing's halves | `apothecary parts generate-stl airfoil_wing`, and with `-p hand=right` |
| A section's ordinates in a file | `apothecary flight section 2412 > naca2412.dat` |
| One printed piece of the frame | `apothecary parts generate-stl multirotor_frame -p piece=mount` |
| What either comes to | `apothecary flight metrics multirotor_frame@quad_250` |
