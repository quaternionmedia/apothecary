# 65 — A machine switched

**Hermetic.** Nothing here opens a port or a browser. This page is run by `uv run
pytest` (the quick loop) and by `apothecary test run`, as a doctest: every value shown is
the value the run computed, and a run that computes another fails here.

Between two jobs a person changes a machine by hand: another bit in the router, the
rotary axis bolted on or taken off, another nozzle on the printer. Each is something the
machine is fitted with, which its part names. `apothecary/switching.py` says, for any
machine, what of it is switched and what each thing can be switched to, and one act
keeps a switch where every toolpath, slice, guard and window reads it
([docs/switching.md](../docs/switching.md)). A switch records what was done at the
machine. It moves nothing and sends nothing to a board.

The garage, in a state folder of this page's own:

    >>> import os, tempfile
    >>> before = os.environ.get("APOTHECARY_STATE_DIR")
    >>> os.environ["APOTHECARY_STATE_DIR"] = tempfile.mkdtemp()
    >>> from fastapi.testclient import TestClient
    >>> from apothecary import sites
    >>> from apothecary.api import app
    >>> client = TestClient(app)
    >>> _ = sites.store.reset("garage")
    >>> router = "/sites/garage/nodes/cnc_router"

## What a machine switches

The router's part names five things it is fitted with. Four are switched by hand. Its
controller is not: a board is told by the port it is pinned to.

    >>> said = client.get(router + "/switches").json()
    >>> [(t["id"], t["name"], t["now"]) for t in said["things"]]  # doctest: +NORMALIZE_WHITESPACE
    [('tool', 'End mill', 'diameter 6, flutes 2, length 20'),
     ('spindle', 'Trim router', 'fitted'),
     ('touch_plate', 'Touch plate', 'fitted'),
     ('rotary', 'Rotary axis', 'not fitted')]

Nothing in the mechanism is written for the router. What a thing can be switched to is
worked out from what its part says of it. One that can stand empty is fitted or not:

    >>> things = {t["id"]: t for t in said["things"]}
    >>> [(o["id"], o["label"], o["now"]) for o in things["rotary"]["options"]]
    [('on', 'Fitted', False), ('off', 'Not fitted', True)]

One with numbers of its own is as the part ships it, or any tool the site's rack holds
for it. The rack is empty, so the end mill has the one:

    >>> [(o["id"], o["words"], o["now"]) for o in things["tool"]["options"]]
    [('shipped', 'diameter 6, flutes 2, length 20', True)]

## A bit from the rack

A 3 mm single-flute bit is kept on the garage's rack, as the Tool's windows keep one
([page 64](64-a-tool-changed.md)). It is then something the end mill is switched to:

    >>> bit = {"name": "3 mm single flute", "part": "anolex_4060_evo_ultra_2", "slot": "tool",
    ...        "filling": {"diameter": 3, "flutes": 1}}
    >>> client.put("/sites/garage/rack/three", json=bit).status_code
    200
    >>> done = client.post(router + "/switch", json={"thing": "tool", "option": "rack:three"}).json()
    >>> done["switched"]  # doctest: +NORMALIZE_WHITESPACE
    {'thing': 'tool', 'name': 'End mill', 'was': 'diameter 6, flutes 2, length 20',
     'now': '3 mm single flute · diameter 3, flutes 1, length 20'}

It is kept in one place, the machine's own numbers, so what reads the machine reads the
switch. The Tool window's answer says the 3 mm is fitted and what a toolpath takes from
it:

    >>> tool = client.get(router + "/tool").json()
    >>> tool["filled"]
    {'diameter': 3.0, 'flutes': 1, 'length': 20.0}
    >>> tool["follows"][0]["value"]
    'no deeper than 1.5 mm a pass'

And the machine's dated record has a line, by the slot's name:

    >>> [(line["what"], line["was"]["diameter"], line["now"]["diameter"]) for line in done["record"]]
    [('End mill', 6.0, 3.0)]

## The rotary axis, and its controller

The rotary switched on stands where it was last bolted: a switch changes whether it is
fitted and leaves its other numbers.

    >>> on = client.post(router + "/switch", json={"thing": "rotary", "option": "on"}).json()
    >>> on["switched"]["now"]
    'chuck x 250, axis y 300, stock 40, stock length 120'

The router's controller is set for a rotary by an act of its own, which writes three of
its settings with its control armed. A switch names that act and does not do it:

    >>> on["settle"]
    'control:rotary-settings'

## A setup: several things at once

The router's part ships two setups, which differ in the rotary alone. The machine is at
the one that matches it:

    >>> setups = client.get(router + "/switches").json()["setups"]
    >>> [(s["id"], s["name"], s["from"], s["now"]) for s in setups]
    [('flat', 'Flat table', 'part', False), ('rotary', 'Rotary', 'part', True)]

A site keeps setups of its own, from what a machine is now. This one holds the rotary and
the bit, and leaves the trim router and the touch plate out of it:

    >>> kept = client.put(router + "/setups/rotary-3mm",
    ...                   json={"name": "Rotary, 3 mm bit", "only": ["rotary", "tool"]}).json()
    >>> [s["words"] for s in kept["setups"] if s["id"] == "rotary-3mm"]  # doctest: +NORMALIZE_WHITESPACE
    ['End mill: diameter 3, flutes 1, length 20;
      Rotary axis: chuck x 250, axis y 300, stock 40, stock length 120']

The router goes back to flat work with its 6 mm bit, one thing at a time:

    >>> _ = client.post(router + "/setup", json={"setup": "flat"})
    >>> _ = client.post(router + "/switch", json={"thing": "tool", "option": "shipped"})

And to the kept setup in one act, which says each thing that changed:

    >>> back = client.post(router + "/setup", json={"setup": "rotary-3mm"}).json()
    >>> [(line["name"], line["was"]) for line in back["switched"]]
    [('End mill', 'diameter 6, flutes 2, length 20'), ('Rotary axis', 'not fitted')]
    >>> back["settle"]
    ['control:rotary-settings']

## From the ring, and from a shell

The ring has **Switch** under Panels › Machine, built from the same answer for the
machine in front: a cell for each setup, and for each thing a cell for each option. The
one the machine is at is marked.

    >>> asked = {"context": {"pointing": "canvas", "targets": []}, "site": "garage",
    ...          "machine": "cnc_router"}
    >>> panels = next(o for o in client.post("/menu/resolve", json=asked).json()["options"]
    ...               if o["id"] == "panels")
    >>> machine = next(o for o in panels["children"] if o["id"] == "panels:machine")
    >>> switch = next(o for o in machine["children"] if o["id"] == "panels:switch")
    >>> [c["label"] for c in switch["children"]]
    ['Window', 'Setups', 'End mill', 'Trim router', 'Touch plate', 'Rotary axis']
    >>> [(c["label"], c["action"], c["marked"]) for c in switch["children"][1]["children"]]  # doctest: +NORMALIZE_WHITESPACE
    [('Flat table', 'setup:cnc_router:flat', False), ('Rotary', 'setup:cnc_router:rotary', True),
     ('Rot 3 mm bit', 'setup:cnc_router:rotary-3mm', True)]

`apothecary machine` does the same from a shell, through the running server:
`apothecary machine show cnc_router`, `apothecary machine switch cnc_router rotary off`,
`apothecary machine setup cnc_router rotary-3mm`.

## The printer, by the same mechanism

The printer's part names a nozzle and a bed probe, and ships two setups for its nozzle.
A printer also has a filament loaded and a plate its slices are laid on. Each is kept by
its own keeper, and is switched here with the rest:

    >>> printer = client.get("/sites/garage/nodes/printer_1/switches").json()
    >>> [(t["id"], t["kind"]) for t in printer["things"]]
    [('nozzle', 'slot'), ('probe', 'slot'), ('filament', 'filament'), ('plate', 'plate')]
    >>> [(s["id"], s["name"], s["now"]) for s in printer["setups"]]
    [('nozzle-04', '0.4 nozzle', True), ('nozzle-06', '0.6 nozzle', False)]

## What it refuses

A thing a machine has not, in the machine's own words:

    >>> no = client.post(router + "/switch", json={"thing": "nozzle", "option": "shipped"})
    >>> (no.status_code, no.json()["detail"])
    (400, 'cnc_router has no nozzle to switch: it has tool, spindle, touch_plate, rotary')

And a file is started only on a machine fitted with what it was written for. A toolpath
written for the 6 mm bit, with the 3 mm fitted
(`apothecary/firmware/can.py`, `written_for_another`):

    >>> from types import SimpleNamespace
    >>> from apothecary.firmware import can, devices
    >>> devices.WRITTEN_FOR.insert(0, lambda file_id: {"tool": {"diameter": 6.0, "flutes": 2}})
    >>> devices.FITTED_ON_PORT.insert(0, lambda port, slot: tool["filled"] | {"fitted": True})
    >>> print(can.written_for_another(SimpleNamespace(id="coupon", name="coupon.nc"), "the port"))  # doctest: +NORMALIZE_WHITESPACE
    coupon.nc was written for a tool of diameter 6, flutes 2, and the machine has diameter 3,
    flutes 1 fitted now: switch the machine back to it (Switch), or write the file again for
    what is fitted
    >>> _ = devices.WRITTEN_FOR.pop(0), devices.FITTED_ON_PORT.pop(0)

    >>> _ = sites.store._sites.pop("garage", None)
    >>> _ = os.environ.pop("APOTHECARY_STATE_DIR") if before is None else os.environ.update(APOTHECARY_STATE_DIR=before)

## What this page does not show

- **The Switch window.** `tests/e2e/test_switch_window.py` presses its buttons in a
  browser, and a second page hears the switch.
- **A filament or a plate switched.** `tests/test_switching.py` does both on the scripted
  slicer: which filaments a printer loads depends on the slicer installed.
- **A job refused at a real board.** `tests/test_written_for.py` starts a file on the
  simulated router with another bit fitted.
- **The controller set.** Setting it is the Machine's act, with its control armed
  ([docs/cnc.md](../docs/cnc.md)).
