# 69 — A pawn's profile, read

**Hermetic.** Nothing here runs OpenSCAD or opens a port. This page is run by `uv run
pytest` (the quick loop) and by `apothecary test run`, as a doctest: every value shown is
the value the run computed, and a run that computes another fails here.

The chess pieces of [scad-chess](../parts/chess/README.md) are parts here, each calling
its source's own module. A pawn turned on the router's rotary follows the pawn's
**profile**: its radius along its axis. This page reads it.
[The plan](../governance/qm/project/plans/chess-on-the-rotary-2026-12-17.md) has what is cut from it, and
nothing is cut here.

    >>> from apothecary.projects.parts import chess

## The section

The profile is not read from the source's SVG. OpenSCAD cuts the pawn through its axis,
and the outline it writes is read. So the shape and the size are the ones a render has,
whatever the SVG's units are.

The cut is kept beside the pawn's SCAD, so reading it runs nothing:

    >>> chess.kept_path("pawn").relative_to(chess.ROOT).as_posix()
    'parts/chess/chess_pawn/chess_pawn.section.json'

`chess.keep("pawn")` has OpenSCAD cut it and writes that file. `tests/test_chess.py` cuts
the pawn again wherever OpenSCAD is installed, and fails where the file is not that cut.
`section` reads it:

    >>> cut = chess.section("pawn")
    >>> foot = min(z for line in cut for _, z in line)
    >>> top = max(z for line in cut for _, z in line)
    >>> round(foot, 1), round(top, 1)
    (-0.1, 27.4)

The cut is the part's own box, from its foot to its top:

    >>> from apothecary.projects.parts.chess_pawn import DEFAULT as pawn
    >>> box = pawn.get_bounds()
    >>> abs(box.min_point.z - foot) < 0.01 and abs(box.max_point.z - top) < 0.01
    True

The pawn's cut is two lines, one each side of the axis. The source's profile begins a
hair off the axis, so the two halves do not meet:

    >>> len(cut)
    2
    >>> min(abs(x) for line in cut for x, _ in line) < 0.01
    True

## The radius along the axis

`profile` is the radius every `step` millimetres, from the foot to the top:

    >>> [(round(z, 1), round(r, 1)) for z, r in chess.profile("pawn", step=3.0)]  # doctest: +NORMALIZE_WHITESPACE
    [(-0.1, 10.1), (2.9, 9.1), (5.9, 6.0), (8.9, 5.0), (11.9, 3.4), (14.9, 3.0),
     (17.9, 5.2), (20.9, 4.3), (23.9, 4.6), (26.9, 2.1), (27.4, 0.1)]

The pawn is widest at its foot. Over its neck stands a collar, and over the collar a
head, with a hollow between them:

    >>> fine = chess.profile("pawn", step=0.1)
    >>> neck = min(r for z, r in fine if 8 < z < 16)
    >>> collar = max(r for z, r in fine if 15 < z < 19.5)
    >>> hollow = min(r for z, r in fine if 18 < z < 22)
    >>> head = max(r for z, r in fine if z > 20)
    >>> [round(r, 1) for r in (neck, collar, hollow, head)]
    [3.0, 5.5, 2.9, 4.7]

The hollow is narrower along the axis than the 6 mm end mill the router ships with:

    >>> inside = [z for z, r in fine if 17.3 < z < 23 and r < 4.0]
    >>> round(inside[-1] - inside[0], 1) < 6.0
    True

## At another size

A piece's size is a number. At `scale` 2 the profile is twice as far along and twice as
far out:

    >>> [(round(z, 1), round(r, 1)) for z, r in chess.profile("pawn", scale=2, step=6.0)]  # doctest: +NORMALIZE_WHITESPACE
    [(-0.1, 20.2), (5.9, 18.2), (11.9, 11.9), (17.9, 9.9), (23.9, 6.7), (29.9, 6.0),
     (35.9, 10.4), (41.9, 8.5), (47.9, 9.2), (53.9, 4.2), (54.8, 0.1)]

## What is not here

- A toolpath. The cut that follows a profile is the plan's next slice.
- The other pieces' bodies. A section is of the piece whole, so a rook's cup and a
  knight's horse are in its cut. Only the pawn's is kept. `chess.cut` cuts any piece
  now, and that runs OpenSCAD. A body alone is for the slice that turns one.
