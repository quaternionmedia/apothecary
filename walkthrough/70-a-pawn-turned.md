# 70 — A pawn, turned

**Hermetic.** Nothing here runs OpenSCAD, opens a port or moves a machine. This page is
run by `uv run pytest` (the quick loop) and by `apothecary test run`, as a doctest: every
value shown is the value the run computed, and a run that computes another fails here.

[Page 69](69-a-pawns-profile-read.md) reads the pawn's profile. This page writes the
toolpath that turns it on the router's rotary: the bar turns without stopping while the
tool steps along it and follows the profile ([docs/cam.md](../docs/cam.md#on-the-rotary)).
The file is written and drawn. Nothing has cut it.

## The bar and the bit

The pawn says its own cuts. Its bar and its end mill are among its numbers:

    >>> from apothecary.projects.parts.chess_pawn import DEFAULT as pawn
    >>> cuts = pawn.cuts()
    >>> cuts.stock.diameter, cuts.stock.length
    (22.0, 50.459)
    >>> cuts.tool.label, cuts.step_down
    ('1 mm end mill', 0.5)

The bar is the pawn, a neck that holds it, and what the chuck grips. As shipped the
pawn's base faces the tailstock, so its foot is the bar's end and the neck is over its
head:

    >>> (turned,) = cuts.operations
    >>> turned.kind, turned.profile[0], turned.profile[-1]
    ('turned', (0.0, 10.077), (30.459, 2.0))

`toward_tailstock` turns it round. A stub the neck's width then stands under the
tailstock's centre, and the neck is under the base:

    >>> other = pawn.cuts({"toward_tailstock": "head"})
    >>> other.operations[0].profile[:2], other.stock.length
    ([(0.0, 2.0), (3.0, 2.0)], 53.46)

## The file

    >>> from apothecary.cam import rotary
    >>> file = rotary.write(cuts, "chess_pawn")
    >>> [(o.kind, o.passes, o.cut) for o in file.operations]
    [('turned', 18, True)]

The stock is roughed half a millimetre a pass, each pass only where something is left,
and each place is finished at its radius. Every cutting line turns A on, with X and Z
where they change:

    >>> [line for line in file.lines if line.startswith("(op")][0]
    '(op 1/1 pass 1/18: profile turned from x 0 for 30.459 to z 10.5)'
    >>> import re
    >>> cutting = [line for line in file.lines if re.match(r"G1 .*A", line)]
    >>> len(cutting) > 8000, cutting[1][:2], "X" in cutting[1], "A" in cutting[1]
    (True, 'G1', True, True)

The rotary turns one way from the first line to the last. The file ends on a whole turn
and unwinds nothing:

    >>> turns = [float(m.group(1)) for line in file.lines for m in [re.search(r"A([\d.]+)", line)] if m and line[0] == "G"]
    >>> turns == sorted(turns), turns[-1] % 360
    (True, 0.0)
    >>> file.lines[-3:] == [f"G0 A{turns[-1]:g}", "M5", "M30"]
    True

## What a 1 mm bit leaves

A flat end mill reaches no hollow narrower than itself. The pawn has one: the crease
between its collar and its head. The file says how much is left there:

    >>> file.messages
    ['profile turned from x 0 for 30.459: a hollow narrower than the 1 mm tool is left up to 0.53 mm proud']

A wider bit is quicker and leaves more:

    >>> for tool in (1, 2, 3):
    ...     wider = rotary.write(pawn.cuts({"tool": tool}), "chess_pawn")
    ...     print(tool, round(wider.time_s / 60), re.search(r"up to [\d.]+ mm", wider.messages[0]).group())
    1 95 up to 0.53 mm
    2 24 up to 1.17 mm
    3 12 up to 1.55 mm

The minutes are at the kit's own rate for A. A controller that turns A slower takes
longer ([docs/cnc.md](../docs/cnc.md#the-rotary-axis)).

## Drawn on the bar

The toolpath preview draws a file that turns A wrapped onto its stock. No point the
tool's tip is fed through stands inside the pawn:

    >>> import math
    >>> from apothecary.preview import SUBTRACTIVE, of
    >>> two = pawn.cuts({"tool": 2})
    >>> drawn = of(rotary.write(two, "chess_pawn").lines, SUBTRACTIVE)
    >>> cut = drawn.kinds.index("cut")
    >>> tips = [drawn.points[k * 6 : k * 6 + 3] for k, kind in enumerate(drawn.kind_of) if kind == cut]
    >>> along = two.operations[0].profile
    >>> all(math.hypot(y, z) >= rotary.radius_on(along, x) - 0.005 for x, y, z in tips)
    True
    >>> round(min(math.hypot(y, z) for x, y, z in tips), 3)
    2.0

## Only with its own bit

The pawn names its end mill, so a router fitted with another refuses it and says which
to fit, as a small badge is refused (`tests/test_cam_turned.py`). The simulated router
runs the file to its end there too.

## What is not here

- The cut. Nothing has turned the real rotary: [the bench
  checklist](../governance/qm/project/bench-checklist.md#the-rotary-axis).
- The other pieces, more than one pawn on a bar, and a plan that counts bars:
  [the plan](../governance/qm/project/plans/chess-on-the-rotary-2026-12-17.md).
