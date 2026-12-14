# 63 — A piece against the one before it

**Hermetic.** Nothing here opens a port or a browser. This page is run by `uv run
pytest` (the quick loop) and by `apothecary test run`, as a doctest: every value shown is
the value the run computed, and a run that computes another fails here.

A part is made, looked at, changed and made again. What the change was is spread over
the two slices, the two kept files, the two jobs and the machine's tuning.
`apothecary/between.py` reads them together and says what is so of a piece and the one
before it ([docs/cabinet.md](../docs/cabinet.md#a-piece-against-the-one-before-it)). It
does not say better or worse. That is filed by whoever holds the piece.

This page shows the part of it that reads two kept files. `tests/test_cabinet.py` holds
two drawers set against each other whole, through the routes and the command line.

## Two files, their comments left out

A start, and two layers. The second file is the first with a warmer bed.

    >>> from apothecary import between
    >>> def a_file(bed: int, nozzle_first: bool = True) -> str:
    ...     hot = "M104 S220 ; set final nozzle temp\n"
    ...     return (
    ...         f"M140 S{bed}\nM104 S150 ; standby\nG28\nG1 X2 Y10 F3000\n"
    ...         + (hot if nozzle_first else "")
    ...         + f"M190 S{bed} ; wait for the bed\nG29 V3 ; probe\n"
    ...         + ("" if nozzle_first else hot)
    ...         + "M109 S220\nG1 Y140 E10 F1500 ; prime\n"
    ...         ";LAYER_CHANGE\nG1 F1800\nG1 X10 Y10 E.5\nG1 X20 Y10 E.5\n"
    ...         ";LAYER_CHANGE\nM106 S255\nG1 X10 Y20 E.5\nM104 S0\n"
    ...     )
    >>> was, now = between.read_file(a_file(60)), between.read_file(a_file(65))
    >>> (now.layers, now.feeds_first, now.plastic_first)
    (2, {'1800': 2}, 1.0)

A file sliced again with nothing changed differs only in its comments, and is the same:

    >>> again = between.read_file(a_file(60) + "; sliced later\n")
    >>> between.files_between(again, was).same
    True

The warmer bed is two commands in each file, and nothing else of the print:

    >>> files = between.files_between(now, was)
    >>> (files.same, files.differ)
    (False, 4)
    >>> [(k.kind, k.before, k.after) for k in files.kinds]
    [('temperatures', 'M140 S60; M190 S60', 'M140 S65; M190 S65')]

## What a start holds hot while it waits

The order of a start's lines says what stands hot through its waits. This one sets the
nozzle to its temperature and then waits for the bed and probes it:

    >>> hot = between.hot_wait(now.start)
    >>> (hot.nozzle, hot.through)
    (220.0, ["the bed's wait", 'the probe'])

A start that keeps the nozzle standing by until the probe is done holds nothing hot
([docs/slicer.md](../docs/slicer.md#a-probe-before-the-nozzle-is-hot)):

    >>> between.hot_wait(between.read_file(a_file(60, nozzle_first=False)).start) is None
    True

How long those waits took is the job's to say, from its stages, and the comparison of
two drawers adds it.

## Recipes

| | |
|---|---|
| A piece against the one before it | `apothecary cabinet PART DRAWER --against` |
| A piece against a drawer named | `apothecary cabinet PART DRAWER --against OTHER` |
| The same, as JSON | `GET /cabinet/{part}/drawers/{id}/between`, `?before=` for a drawer named |
