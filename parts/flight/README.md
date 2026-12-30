# flight

Parts that fly, each sized by its parameters. [docs/flight.md](../../docs/flight.md)
is the reference: the section's equations, what goes together and what is
refused, and the figures `apothecary flight` says.

| Part | What it is |
|---|---|
| `airfoil_wing` | Half a wing on a NACA four-digit section, tapered, swept, raised and twisted, bored for a rod; `hand` picks which half |
| `multirotor_frame` | Three to eight arms, bought square tube or printed I-beam, between two plates, a motor mount and a leg on each; `piece` picks one to print |

## airfoil_wing

[airfoil_wing.scad](airfoil_wing/airfoil_wing.scad) computes the section, the
skin and the bore from the assignments at its top, so it is edited as text in
the page. It prints standing on its root and rests as it flies.

```bash
uv run apothecary parts generate-stl airfoil_wing                       # the left half: NACA 2412, 120 to 90 mm of chord
uv run apothecary parts generate-stl airfoil_wing -p hand=right         # its other half
uv run apothecary parts generate-stl airfoil_wing -p camber=4 -p washout=3 -p spar=4
```

The two halves meet at their roots, flat. A rod of `spar` diameter through both
bores joins them where the wing has no sweep and no dihedral; with either, the
two bores meet at an angle, and the joiner is the builder's.

## multirotor_frame

Built in Python (`apothecary/projects/parts/multirotor_frame.py`);
[multirotor_frame.scad](multirotor_frame/multirotor_frame.scad) is it at its
defaults, for a reader. The default `piece`, `assembly`, is the frame standing,
which no printer prints whole: print the pieces.

```bash
uv run apothecary parts generate-stl multirotor_frame -p piece=mount    # one for each arm
uv run apothecary parts generate-stl multirotor_frame -p piece=leg      # one for each arm
uv run apothecary parts generate-stl multirotor_frame -p piece=top      # one, and one of piece=bottom
uv run apothecary parts generate-stl multirotor_frame -p arm=ibeam -p piece=arm   # one for each arm
uv run apothecary flight metrics multirotor_frame                       # what a tube is cut to, and where it is drilled
```

Every piece lies flat on the bed. A mount prints with its motor's face down, a
leg on its side, and an I-beam on its side, its web bridging between its
flanges. Bought: the tube, the bolts and the motors, each counted by the part's
`bought` list.
