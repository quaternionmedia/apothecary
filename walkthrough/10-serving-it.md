# Serving it

**Hermetic.** The API is exercised in-process, and nothing binds a port.

    >>> from fastapi.testclient import TestClient
    >>> from apothecary.api import app
    >>> client = TestClient(app)
    >>> client.get("/health").json()
    {'status': 'healthy', 'version': '0.1.0'}

Six sites are registered. `apothecary` is the universe, `badges` a grid of badges,
`chess` a chess board with the full set on it, `datum_core` the sub-assembly, `garage`
the bench as it is, and `theatre` a theatre's shell with its lighting rig.

    >>> client.get("/sites").json()
    ['apothecary', 'badges', 'chess', 'datum_core', 'garage', 'theatre']

The universe is the inside of a sphere, seen from its middle. Every other site is one
piece, drawn in miniature from boxes its tree carries, and the middle of a continent.
Every registered part is a leaf on the continent of each site that holds it, or on its
kind's shelf. A part built from no other part stands nearest the viewer. A building
belongs to the site that holds it and is not a leaf:

    >>> tree = client.get("/sites/apothecary").json()["tree"]
    >>> sorted(piece["site_ref"] for piece in tree["children"] if piece["site_ref"])
    ['badges', 'chess', 'datum_core', 'garage', 'theatre']
    >>> parts = {leaf["part_ref"] for leaf in tree["children"] if leaf["part_ref"]}
    >>> "datum_core" in parts, "theatre" in parts
    (True, False)

Every site read carries its generated OpenSCAD, so the SCAD section of the viewer's Site
window fills on load:

    >>> body = client.get("/sites/datum_core").json()
    >>> body["is_valid"], "hull()" in body["scad"]
    (True, True)

## The viewer serves its own 3D library

The page loads three.js from this server, not from a CDN, so it draws with no
network:

    >>> page = client.get("/viewer/sites/datum_core").text
    >>> "jsdelivr" in page
    False
    >>> '"three": "/static/vendor/three/three.module.js"' in page
    True

The library is checked in under `apothecary/static/vendor/three/`, so a fresh clone
serves it with no install step. The README beside it says how to update it.

## One page

The viewer is the only page. `/firmware/monitor?port=…` opens it with that board's
Machine and the sections a link asks for: a printer's Status and Log, or a devkit's
Sketch and Log. `/firmware` opens it with the Bench in front of the world:

    >>> r = client.get("/firmware", follow_redirects=False)
    >>> r.status_code, r.headers["location"]
    (307, '/viewer/sites/garage?panel=bench')

A part's address opens the universe, focused on the part, with its Parameters open:

    >>> r = client.get("/viewer/parts/datum_core", follow_redirects=False)
    >>> r.status_code, r.headers["location"]
    (307, '/viewer/sites/apothecary?focus=datum_core')

## Recipes

| | |
|---|---|
| Start it | `apothecary serve` |
| Check the install | `apothecary check` |
| The assembly | `/viewer/sites/datum_core` |
| The universe: every part, and every other site | `/viewer/sites/apothecary` |
| One part, zoomed to | `/viewer/sites/apothecary?focus=datum_core` |
| The Bench | `/firmware` |
| A board's Machine | `/firmware/monitor?port=/dev/ttyUSB0` |
