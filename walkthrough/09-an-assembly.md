# Navigating a sub-assembly

**Hermetic.**

A printable part is one solid. A printer needs that shape, but a mesh cannot say how
tall the standoff is.

So `datum_core` is also an `Assembly` tree, the same enclosure with every feature
addressable.

    >>> from apothecary.datum_core_site import create_datum_core_site
    >>> site = create_datum_core_site()
    >>> [s.name for s in site.children]
    ['tray', 'lid']

Cuts are nodes. `_assembly_tree` folds `children`, `additions` and `subtractions` into
one list, so a subtraction is reached in the viewer like a child.

    >>> tray = site.children[0]
    >>> shell = tray.children[0]
    >>> shell.name, [s.name for s in shell.subtractions]
    ('shell', ['cavity', 'connector-opening'])

The tree is four levels deep, and every node compiles on its own:

    >>> def walk(node, path=""):
    ...     here = f"{path}.{node.name}" if path else node.name
    ...     yield here
    ...     for child in [*node.children, *node.additions, *node.subtractions]:
    ...         yield from walk(child, here)
    >>> paths = list(walk(site))
    >>> len(paths), max(p.count(".") for p in paths)
    (22, 4)
    >>> "datum_core.tray.mounting.boss-front-left.pilot-hole" in paths
    True

## It is a model, so it is gated

The tree is built from primitives, because an imported STL has no interior to navigate.
That makes it a second description of one object. `tests/test_datum_core_site.py` reads
the SCAD file's own defaults and holds all shared dimensions to them.

    >>> from apothecary import datum_core_site as dc
    >>> dc.WALLS, dc.TOLERENCE
    (3.0, 0.4)
    >>> round(dc.OUTER_X, 1), round(dc.TRAY_H, 1)
    (46.8, 15.6)

The lid sits above the tray by the documented gap, and a validator checks it:

    >>> from apothecary.datum_core_site import validate_datum_core
    >>> validate_datum_core(site).is_valid
    True
    >>> site.children[1].position.z = 5.0        # lid sunk into the tray
    >>> report = validate_datum_core(site)
    >>> report.is_valid
    False
    >>> "inside the tray" in report.violations[0].message
    True

## Recipes

| | |
|---|---|
| Every registered site | `curl localhost:6283/sites` |
| One node's geometry | `curl localhost:6283/sites/datum_core/nodes/tray.shell/stl` |
| The generated OpenSCAD | `curl localhost:6283/sites/datum_core` → `scad` |
