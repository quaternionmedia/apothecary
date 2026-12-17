"""A machine switched between the states a person changes it to by hand
(apothecary/switching.py): what each machine has to switch is what its part names, what
each can be switched to is worked out from the part and the site's rack, and one act
keeps a switch where every reader of the machine reads it. Through the routes, with a
state folder of the test's own."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from apothecary import as_built, sites, switching
from apothecary.api import app
from apothecary.hierarchy import find_node_by_path

client = TestClient(app)

ROUTER, PRINTER = "anolex_4060_evo_ultra_2", "ender3"


@pytest.fixture(autouse=True)
def garage(tmp_path, monkeypatch, fake_orcaslicer):
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    sites.store.reset("garage")
    yield sites.store.get("garage")
    sites.store.reset("garage")


def _said(path: str = "cnc_router") -> dict:
    r = client.get(f"/sites/garage/nodes/{path}/switches")
    assert r.status_code == 200, r.text
    return r.json()


def _things(path: str = "cnc_router") -> dict:
    return {t["id"]: t for t in _said(path)["things"]}


def _switch(path: str, **body):
    return client.post(f"/sites/garage/nodes/{path}/switch", json=body)


def _rack(tool_id: str, part: str, slot: str, **filling):
    r = client.put(
        f"/sites/garage/rack/{tool_id}",
        json={"name": tool_id.replace("-", " "), "part": part, "slot": slot, "filling": filling},
    )
    assert r.status_code == 200, r.text


def _fitted(path: str, slot: str) -> dict:
    node = find_node_by_path(sites.store.get("garage"), path)
    return as_built.fitted(node.part_ref, node.params, slot)


def test_what_a_machine_switches_is_what_its_part_names_and_no_board():
    router, printer = _things("cnc_router"), _things("printer_1")
    # Each slot that can stand empty or has numbers of its own, in the part's order; the
    # controller and the mainboard are told by their pin and are not switched.
    assert list(router) == ["tool", "spindle", "touch_plate", "rotary"]
    assert list(printer) == ["nozzle", "probe", "filament", "plate"]
    assert [o["id"] for o in router["spindle"]["options"]] == ["on", "off"]
    assert [(o["id"], o["now"]) for o in router["tool"]["options"]] == [("shipped", True)]
    assert router["tool"]["now"] == "diameter 6, flutes 2, length 20"
    assert router["rotary"]["now"] == "not fitted"
    assert router["rotary"]["settle"] == "control:rotary-settings"
    # Nothing in the mechanism names a machine: what it answers is each part's slots.
    for path, part in (("cnc_router", ROUTER), ("printer_1", PRINTER)):
        slots = {s.id for s in as_built.part_of(part).slots if s.fitted or s.params}
        assert {k for k, t in _things(path).items() if t["kind"] == "slot"} == slots


def test_a_piece_that_is_no_machine_has_nothing_to_switch():
    r = client.get("/sites/garage/nodes/nope/switches")
    assert r.status_code == 400 and "no piece at nope" in r.json()["detail"]


def test_the_rack_s_tools_are_what_a_tool_is_switched_to():
    _rack("three-mm", ROUTER, "tool", diameter=3, flutes=1)
    _rack("point-six", PRINTER, "nozzle", diameter=0.6, material="hardened steel")
    tool = _things()["tool"]
    # A nozzle is no option of a router, nor a bit of a printer.
    assert [o["id"] for o in tool["options"]] == ["rack:three-mm", "shipped"]
    assert [o["id"] for o in _things("printer_1")["nozzle"]["options"]] == [
        "rack:point-six",
        "shipped",
    ]

    done = _switch("cnc_router", thing="tool", option="rack:three-mm")
    assert done.status_code == 200, done.text
    said = done.json()
    assert said["switched"] == {
        "thing": "tool",
        "name": "End mill",
        "was": "diameter 6, flutes 2, length 20",
        "now": "three mm · diameter 3, flutes 1, length 20",
    }
    assert said["settle"] is None  # nothing of a controller is set for an end mill
    # One place: the machine's own numbers, where a toolpath and the Tool window read it.
    assert _fitted("cnc_router", "tool")["diameter"] == 3
    assert client.get("/sites/garage/nodes/cnc_router/tool").json()["filled"]["flutes"] == 1
    assert [o["id"] for o in _things()["tool"]["options"] if o["now"]] == ["rack:three-mm"]
    # And a dated line of it, by the slot's name.
    assert [(line["what"], line["now"]["diameter"]) for line in said["record"]] == [
        ("End mill", 3.0)
    ]

    back = _switch("cnc_router", thing="tool", option="shipped").json()
    assert back["switched"]["now"] == "diameter 6, flutes 2, length 20"
    assert client.get("/sites/garage/nodes/cnc_router/built").json()["kept"] in (None, {})


def test_a_tool_kept_that_is_on_no_rack_is_listed_as_kept():
    client.put("/sites/garage/nodes/cnc_router/slots/tool", json={"filling": {"diameter": 4}})
    options = _things()["tool"]["options"]
    assert [(o["id"], o["now"], o["words"]) for o in options] == [
        ("kept", True, "diameter 4, flutes 2, length 20"),
        ("shipped", False, "diameter 6, flutes 2, length 20"),
    ]


def test_the_rotary_switched_on_stands_where_it_was_bolted_and_offers_its_settings():
    client.put(
        "/sites/garage/nodes/cnc_router/slots/rotary",
        json={"filling": {"fitted": False, "chuck_x": 120, "stock": 25}},
    )
    on = _switch("cnc_router", thing="rotary", option="on").json()
    # Only whether it is fitted changed: where it stands and what it holds stay.
    assert _fitted("cnc_router", "rotary") == {
        "fitted": True,
        "chuck_x": 120.0,
        "axis_y": 300.0,
        "stock": 25.0,
        "stock_length": 120.0,
        "part": "anolex_rotary_module",
    }
    # The act that sets the controller is named, and is not done: no board is asked.
    assert on["settle"] == "control:rotary-settings"
    off = _switch("cnc_router", thing="rotary", option="off").json()
    assert off["settle"] is None and _fitted("cnc_router", "rotary")["fitted"] is False
    assert _fitted("cnc_router", "rotary")["chuck_x"] == 120
    # Switched to what it is already, nothing is offered again.
    assert _switch("cnc_router", thing="rotary", option="off").json()["settle"] is None


def test_a_switch_is_refused_in_the_thing_s_own_words():
    no_thing = _switch("cnc_router", thing="nozzle", option="shipped")
    assert no_thing.status_code == 400
    assert "has no nozzle to switch: it has tool, spindle, touch_plate, rotary" in no_thing.text
    no_option = _switch("cnc_router", thing="tool", option="rack:gone")
    assert no_option.status_code == 400 and "has no option 'rack:gone'" in no_option.text
    wide = _switch("cnc_router", thing="tool", value={"diameter": 900})
    assert wide.status_code == 400 and "End mill" in wide.text
    stray = _switch("cnc_router", thing="tool", value={"bore": 3})
    assert stray.status_code == 400 and "takes diameter, flutes, length, not bore" in stray.text
    both = _switch("cnc_router", thing="tool", option="shipped", value={"diameter": 3})
    assert both.status_code == 400
    assert _fitted("cnc_router", "tool")["diameter"] == 6  # and nothing was kept


def test_a_machine_is_not_switched_while_a_job_runs_on_it(monkeypatch):
    monkeypatch.setattr(
        as_built,
        "BUSY",
        [lambda site, path: "a cut is running on it" if path == "cnc_router" else None],
    )
    assert _said()["busy"] == "a cut is running on it"
    held = _switch("cnc_router", thing="rotary", option="on")
    assert held.status_code == 409 and "a cut is running" in held.text
    assert _fitted("cnc_router", "rotary")["fitted"] is False
    # Another machine of the site is switched meanwhile.
    assert _switch("printer_1", thing="probe", option="off").status_code == 200


def test_the_controller_s_last_word_is_set_beside_what_is_fitted(monkeypatch):
    said = {"set": False, "rows": [{"setting": "$113", "reads": 1000.0, "kit": 3000.0}]}
    monkeypatch.setattr(
        switching, "CONTROLLER", [lambda site, path, thing: said if thing == "rotary" else None]
    )
    assert _things()["rotary"]["controller"]["gap"] is None  # not fitted: nothing to set
    assert _things()["tool"]["controller"] is None
    _switch("cnc_router", thing="rotary", option="on")
    gap = _things()["rotary"]["controller"]["gap"]
    assert "is fitted and the controller, as last read, is not set for it" in gap
    said["set"] = True
    assert _things()["rotary"]["controller"]["gap"] is None


def _setups(path: str = "cnc_router") -> dict:
    return {s["id"]: s for s in _said(path)["setups"]}


def _set_up(path: str, setup: str):
    return client.post(f"/sites/garage/nodes/{path}/setup", json={"setup": setup})


def test_each_machine_s_part_ships_the_setups_it_is_switched_to_whole():
    router, printer = _setups("cnc_router"), _setups("printer_1")
    assert {k: (v["from"], v["now"]) for k, v in router.items()} == {
        "flat": ("part", True),
        "rotary": ("part", False),
    }
    assert router["rotary"]["words"] == "Rotary axis: fitted"
    assert {k: v["now"] for k, v in printer.items()} == {"nozzle-04": True, "nozzle-06": False}

    done = _set_up("cnc_router", "rotary")
    assert done.status_code == 200, done.text
    said = done.json()
    assert said["switched"] == [
        {
            "thing": "rotary",
            "name": "Rotary axis",
            "was": "not fitted",
            "now": "chuck x 250, axis y 300, stock 40, stock length 120",
        }
    ]
    assert said["settle"] == ["control:rotary-settings"]
    assert {s["id"]: s["now"] for s in said["setups"]} == {"flat": False, "rotary": True}
    # A setup leaves what it does not name: the nozzle's material stays as kept.
    client.put(
        "/sites/garage/nodes/printer_1/slots/nozzle",
        json={"filling": {"material": "hardened steel"}},
    )
    _set_up("printer_1", "nozzle-06")
    assert _fitted("printer_1", "nozzle") == {
        "fitted": True,
        "diameter": 0.6,
        "material": "hardened steel",
    }
    # Switched to what the machine is at already, nothing is kept and nothing offered.
    again = _set_up("cnc_router", "rotary").json()
    assert again["switched"] == [] and again["settle"] == []


def test_a_site_keeps_setups_of_its_own_from_what_a_machine_is_now():
    _rack("three-mm", ROUTER, "tool", diameter=3, flutes=1)
    _switch("cnc_router", thing="tool", option="rack:three-mm")
    _switch("cnc_router", thing="rotary", option="on")
    kept = client.put(
        "/sites/garage/nodes/cnc_router/setups/rotary-3mm",
        json={"name": "Rotary, 3 mm bit", "only": ["rotary", "tool"]},
    )
    assert kept.status_code == 200, kept.text
    mine = {s["id"]: s for s in kept.json()["setups"]}["rotary-3mm"]
    assert mine["from"] == "kept" and mine["now"] is True
    assert list(mine["sets"]) == ["tool", "rotary"]  # the machine's own order

    _set_up("cnc_router", "flat")
    _switch("cnc_router", thing="tool", option="shipped")
    assert _setups()["rotary-3mm"]["now"] is False
    back = _set_up("cnc_router", "rotary-3mm").json()
    assert [line["thing"] for line in back["switched"]] == ["tool", "rotary"]
    assert _fitted("cnc_router", "tool")["diameter"] == 3
    assert _fitted("cnc_router", "rotary")["fitted"] is True
    # It outlasts the site being built again, and is this machine's alone.
    sites.store.reset("garage")
    assert "rotary-3mm" in _setups() and "rotary-3mm" not in _setups("printer_1")

    assert client.delete("/sites/garage/nodes/cnc_router/setups/rotary-3mm").status_code == 200
    assert client.delete("/sites/garage/nodes/cnc_router/setups/rotary-3mm").status_code == 404
    # The part's own are the part's.
    assert client.delete("/sites/garage/nodes/cnc_router/setups/flat").status_code == 404
    taken = client.put("/sites/garage/nodes/cnc_router/setups/flat", json={"name": "Mine"})
    assert taken.status_code == 400 and "ships a setup called flat" in taken.text
    stray = client.put(
        "/sites/garage/nodes/cnc_router/setups/odd", json={"name": "Odd", "only": ["nozzle"]}
    )
    assert stray.status_code == 400 and "not nozzle" in stray.text


def test_a_setup_a_machine_cannot_take_whole_changes_nothing(tmp_path):
    # A setup kept, then one of its numbers made one the part refuses, as a file edited
    # by hand or kept by an older part would be.
    _switch("cnc_router", thing="rotary", option="on")
    client.put("/sites/garage/nodes/cnc_router/setups/both", json={"name": "Both"})
    import json

    from apothecary.state_folder import state_dir

    file = state_dir() / "setups" / "garage.json"
    held = json.loads(file.read_text())
    held["machines"]["cnc_router"]["both"]["sets"]["tool"]["diameter"] = 900
    held["machines"]["cnc_router"]["both"]["sets"]["rotary"]["fitted"] = False
    file.write_text(json.dumps(held))
    refused = _set_up("cnc_router", "both")
    assert refused.status_code == 400 and "End mill" in refused.text
    # The rotary, which it could have switched off, is as it was.
    assert _fitted("cnc_router", "rotary")["fitted"] is True
    # A thing refused after another was kept: the one kept is put back as it was.
    held["machines"]["cnc_router"]["both"]["sets"]["tool"]["diameter"] = 3
    held["machines"]["cnc_router"]["both"]["sets"]["touch_plate"]["fitted"] = "maybe"
    file.write_text(json.dumps(held))
    refused = _set_up("cnc_router", "both")
    assert refused.status_code == 400 and "Touch plate" in refused.text
    assert _fitted("cnc_router", "tool")["diameter"] == 6
    assert _set_up("cnc_router", "nope").status_code == 400


def test_a_part_refuses_a_setup_that_is_not_of_its_slots():
    from apothecary.projects.parts.base import Setup

    part = as_built.part_of(ROUTER)
    for fits, why in (
        ({"nozzle": {"diameter": 0.4}}, "has no slot 'nozzle'"),
        ({"tool": {"bore": 3}}, "not bore"),
        ({"tool": {"diameter": 900}}, "End mill"),
        ({"tool": {"fitted": False}}, "not fitted"),
        ({}, "fits nothing"),
    ):
        with pytest.raises(ValueError, match=why):
            type(part).model_validate({**part.model_dump(), "setups": {"odd": Setup(fits=fits)}})


def test_a_printer_s_filament_is_switched_through_its_own_keeper():
    filament = _things("printer_1")["filament"]
    assert "filament" not in _things("cnc_router")  # a router slices nothing
    assert filament["now"] == "Creality Generic PLA, the profile's own"
    assert [(o["id"], o["now"]) for o in filament["options"]] == [
        ("Creality Generic PLA", True),
        ("Creality Generic PETG", False),
    ]
    done = _switch("printer_1", thing="filament", option="Creality Generic PETG")
    assert done.status_code == 200, done.text
    assert done.json()["switched"]["now"] == "Creality Generic PETG"
    # One place: what the slicer's own route says is loaded, and so what a slice takes.
    loaded = client.get("/slicer/filaments", params={"site": "garage", "printer": "printer_1"})
    assert loaded.json()["loaded"]["loaded"]["filament"] == "Creality Generic PETG"
    odd = _switch("printer_1", thing="filament", value="Creality Generic PLA @K1")
    assert odd.status_code == 400 and "is no filament printer_1 can load" in odd.text


def test_a_printer_s_plate_is_named_and_switched_back_to():
    from apothecary import bed_shims
    from apothecary.slicer import print_area

    assert _things("printer_1")["plate"]["now"] == "no plate kept: the profile's own area"
    unnamed = client.put(
        "/sites/garage/nodes/printer_1/switches/plate/options/glass", json={"name": "Glass"}
    )
    assert unnamed.status_code == 400 and "not kept by name" in unnamed.text

    bed_shims.keep_position("garage", "printer_1", "plate_front_left", 5, 5)
    bed_shims.keep_position("garage", "printer_1", "plate_back_right", 295, 295)
    assert _things("printer_1")["plate"]["now"] == "290 x 290 mm, kept with Here and not named"
    named = client.put(
        "/sites/garage/nodes/printer_1/switches/plate/options/glass", json={"name": "Glass"}
    )
    assert named.status_code == 200, named.text
    bed_shims.keep_position("garage", "printer_1", "plate_back_right", 225, 225)
    client.put("/sites/garage/nodes/printer_1/switches/plate/options/pei", json={"name": "PEI"})
    plate = _things("printer_1")["plate"]
    assert plate["now"] == "PEI · 220 x 220 mm"
    assert [(o["id"], o["words"], o["now"]) for o in plate["options"]] == [
        ("glass", "290 x 290 mm", False),
        ("pei", "220 x 220 mm", True),
    ]

    # A plate whose corners were found and never named is not written over.
    bed_shims.keep_position("garage", "printer_1", "plate_back_right", 250, 250)
    lost = _switch("printer_1", thing="plate", option="glass")
    assert lost.status_code == 400 and "has corners kept and no name" in lost.text
    assert print_area.area("garage", "printer_1") == (5.0, 5.0, 250.0, 250.0)
    bed_shims.keep_position("garage", "printer_1", "plate_back_right", 225, 225)

    done = _switch("printer_1", thing="plate", option="glass")
    assert done.json()["switched"]["now"] == "Glass · 290 x 290 mm"
    # One place: the corners a slice's print area is read from.
    assert print_area.area("garage", "printer_1") == (5.0, 5.0, 295.0, 295.0)
    assert _switch("printer_1", thing="plate", value="steel").status_code == 400

    gone = client.delete("/sites/garage/nodes/printer_1/switches/plate/options/pei")
    assert gone.status_code == 200
    assert (
        client.delete("/sites/garage/nodes/printer_1/switches/plate/options/pei").status_code == 404
    )
    assert print_area.area("garage", "printer_1") == (5.0, 5.0, 295.0, 295.0)  # the one on it stays


def test_a_tool_fitted_is_kept_on_the_rack_by_name_and_let_go():
    _switch("cnc_router", thing="tool", value={"diameter": 3, "flutes": 1})
    kept = client.put(
        "/sites/garage/nodes/cnc_router/switches/tool/options/three", json={"name": "3 mm single"}
    )
    assert kept.status_code == 200, kept.text
    tool = {t["id"]: t for t in kept.json()["things"]}["tool"]
    assert [(o["id"], o["now"]) for o in tool["options"]] == [
        ("rack:three", True),
        ("shipped", False),
    ]
    # It is the site's rack, where the Tool's windows keep theirs.
    assert [t["id"] for t in client.get("/sites/garage/rack").json()["tools"]] == ["three"]
    no = client.put("/sites/garage/nodes/cnc_router/switches/spindle/options/x", json={"name": "x"})
    assert no.status_code == 400 and "not kept by name" in no.text
    assert (
        client.delete("/sites/garage/nodes/cnc_router/switches/tool/options/rack:three").status_code
        == 200
    )
    assert client.get("/sites/garage/rack").json()["tools"] == []


def test_a_setup_of_a_printer_holds_its_filament_and_a_plate_that_has_a_name():
    from apothecary import bed_shims

    client.put("/sites/garage/nodes/printer_1/setups/all", json={"name": "All of it"})
    sets = _setups("printer_1")["all"]["sets"]
    # A plate never named has nothing to be switched back to, and is left out.
    assert list(sets) == ["nozzle", "probe", "filament"]
    asked = client.put(
        "/sites/garage/nodes/printer_1/setups/plated", json={"name": "Plated", "only": ["plate"]}
    )
    assert asked.status_code == 400 and "has no name to be switched back to" in asked.text

    bed_shims.keep_position("garage", "printer_1", "plate_front_left", 5, 5)
    bed_shims.keep_position("garage", "printer_1", "plate_back_right", 295, 295)
    client.put("/sites/garage/nodes/printer_1/switches/plate/options/glass", json={"name": "Glass"})
    _switch("printer_1", thing="filament", option="Creality Generic PETG")
    client.put(
        "/sites/garage/nodes/printer_1/setups/petg-glass",
        json={"name": "PETG on glass", "only": ["filament", "plate"]},
    )
    _switch("printer_1", thing="filament", option="Creality Generic PLA")
    assert _setups("printer_1")["petg-glass"]["now"] is False
    back = _set_up("printer_1", "petg-glass").json()
    assert [line["thing"] for line in back["switched"]] == ["filament"]
    assert _setups("printer_1")["petg-glass"]["now"] is True


def test_a_toolpath_and_a_job_follow_the_switch_by_the_board_s_pin(family_bench, monkeypatch):
    """The readers a switch must reach on a real bench: a toolpath asked with a port alone
    is written for the machine that port drives, the file it writes is started only while
    that tool is fitted, and a machine with a job running is not switched."""
    from apothecary import api
    from apothecary.firmware import can, devices
    from apothecary.simulated import ROUTER as PORT

    _rack("three-mm", ROUTER, "tool", diameter=3, flutes=1)
    _switch("cnc_router", thing="tool", option="rack:three-mm")
    cut = client.post("/cam/cut", json={"part": "router_coupon", "port": PORT})
    assert cut.status_code == 200, cut.text
    record = cut.json()
    assert (record["tool"]["diameter"], record["tool"]["flutes"]) == (3.0, 1)
    assert (record["router"]["site"], record["router"]["path"]) == ("garage", "cnc_router")
    assert api._file_written_for(record["file_id"]) == {"tool": {"diameter": 3.0, "flutes": 1}}
    assert devices.written_for(record["file_id"])["tool"]["diameter"] == 3.0

    kept = devices.print_file(record["file_id"])
    assert can.written_for_another(kept, PORT) is None
    _switch("cnc_router", thing="tool", option="shipped")
    said = can.written_for_another(kept, PORT)
    assert "written for a tool of diameter 3, flutes 1" in said
    assert "the machine has diameter 6, flutes 2 fitted now" in said

    class Running:
        finished, kind = None, "cut"

    monkeypatch.setitem(devices._PRINTS, PORT, Running())
    assert "a cut is running on it" in _said()["busy"]
    assert _switch("cnc_router", thing="rotary", option="on").status_code == 409
    assert _switch("printer_1", thing="probe", option="off").status_code == 200
    Running.finished = "ended"
    assert _said()["busy"] is None


def test_every_keeper_tells_the_pages_that_follow_a_machine_was_switched():
    """A page holds what it read of a machine. Whoever keeps something of one says so on
    the ``switches`` surface, whichever route it was kept through, and the page reads the
    machine again."""
    import asyncio

    from apothecary import bed_shims, surfaces

    async def follow():
        following = surfaces.subscribe(["switches"])
        try:
            _switch("cnc_router", thing="rotary", option="on")
            # Selected's Keep here, which is no switch, is told the same.
            client.put(
                "/sites/garage/nodes/cnc_router/built", json={"params": {"tool_diameter": 3}}
            )
            client.delete("/sites/garage/nodes/cnc_router/built")
            _switch("printer_1", thing="filament", option="Creality Generic PETG")
            bed_shims.keep_position("garage", "printer_1", "plate_front_left", 5, 5)
            got, _missed = await following.next(1.0)
            return [(e["key"], e["body"]["path"]) for e in got]
        finally:
            following.close()

    assert asyncio.run(follow()) == [
        ("garage", "cnc_router"),
        ("garage", "cnc_router"),
        ("garage", "cnc_router"),
        ("garage", "printer_1"),
        ("garage", "printer_1"),
    ]
    read = client.get("/surfaces/switches", params={"site": "garage", "path": "cnc_router"})
    assert read.status_code == 200, read.text
    assert [t["id"] for t in read.json()["snapshot"]["things"]][0] == "tool"


def _ring(machine: str | None) -> dict:
    """Panels › Machine › Switch on the canvas ring, told the machine in front."""
    asked = {"context": {"pointing": "canvas", "targets": []}, "site": "garage", "machine": machine}
    r = client.post("/menu/resolve", json=asked)
    assert r.status_code == 200, r.text
    panels = next(o for o in r.json()["options"] if o["id"] == "panels")
    group = next(o for o in panels["children"] if o["id"] == "panels:machine")
    return next(o for o in group["children"] if o["id"] == "panels:switch")


def _intent(action: str):
    body = {
        "intent": {
            "action": action,
            "option_id": action,
            "context": {"pointing": "canvas", "targets": []},
        },
        "site": "garage",
    }
    return client.post("/menu/intent", json=body)


def test_the_ring_has_a_cell_for_each_setup_and_option_of_the_machine_in_front(monkeypatch):
    _rack("three-mm", ROUTER, "tool", diameter=3, flutes=1)
    ring = _ring("cnc_router")
    assert ring["label"] == "Switch"
    cells = {c["label"]: c for c in ring["children"]}
    assert list(cells) == [
        "Window",
        "Setups",
        "End mill",
        "Trim router",
        "Touch plate",
        "Rotary axis",
    ]
    assert cells["Window"]["action"] == "panel:toggle:tool-switch"
    assert [(c["label"], c["action"], c["marked"]) for c in cells["Setups"]["children"]] == [
        ("Flat table", "setup:cnc_router:flat", True),
        ("Rotary", "setup:cnc_router:rotary", False),
    ]
    assert [(c["label"], c["action"], c["marked"]) for c in cells["End mill"]["children"]] == [
        ("three mm", "switch:cnc_router:tool:rack:three-mm", False),
        ("As shipped", "switch:cnc_router:tool:shipped", True),
    ]
    # With no machine in front, or a piece that switches nothing, its window alone: the
    # cell is always there, so no address after it moves.
    assert [c["label"] for c in _ring(None)["children"]] == ["Window"]
    assert [c["label"] for c in _ring("router_coupon")["children"]] == ["Window"]
    # A printer's is its own things; its plate has no named plate to be switched to yet.
    assert [c["label"] for c in _ring("printer_1")["children"]] == [
        "Window",
        "Setups",
        "Nozzle",
        "Bed probe",
        "Filament",
    ]

    # While a job runs on the machine every cell that switches is greyed, saying so.
    monkeypatch.setattr(as_built, "BUSY", [lambda site, path: "a cut is running on it"])
    busy = {c["label"]: c for c in _ring("cnc_router")["children"]}
    assert busy["Window"]["enabled"] is True
    assert [(c["enabled"], c["why"]) for c in busy["Setups"]["children"]] == [
        (False, "a cut is running on it")
    ] * 2
    assert _intent("setup:cnc_router:rotary").status_code == 409


def test_the_ring_s_cells_switch_the_machine_and_the_server_carries_them():
    _rack("three-mm", ROUTER, "tool", diameter=3, flutes=1)
    done = _intent("switch:cnc_router:tool:rack:three-mm")
    assert done.status_code == 200, done.text
    said = done.json()
    assert said["carried_by"] == "the server carries it out"
    assert said["did"] == "cnc_router: End mill is three mm · diameter 3, flutes 1, length 20"
    # The site answered is the site as it stands, which the page draws.
    router = next(c for c in said["site"]["tree"]["children"] if c["name"] == "cnc_router")
    assert router["params"]["tool_diameter"] == 3.0

    setup = _intent("setup:cnc_router:rotary").json()
    assert setup["did"].startswith("cnc_router: Rotary axis is chuck x 250")
    assert "nothing was sent to the board" in setup["did"]
    assert _fitted("cnc_router", "rotary")["fitted"] is True
    assert _intent("setup:cnc_router:rotary").json()["did"] == "cnc_router: as it was already"

    odd = _intent("switch:cnc_router:tool:rack:gone")
    assert odd.status_code == 400 and "has no option" in odd.text
    assert _intent("setup:router_coupon:flat").status_code == 400
    assert _intent("switch").status_code == 400


def test_a_setup_s_name_typed_in_the_ring_finds_its_cell_and_the_keys_that_press_it():
    asked = {
        "context": {"pointing": "canvas", "targets": []},
        "site": "garage",
        "machine": "cnc_router",
        "query": "flat table",
        "opener": "Shift+m",
    }
    found = client.post("/menu/search", json=asked)
    assert found.status_code == 200, found.text
    first = found.json()[0]
    assert (first["label"], first["address"]) == ("Flat table", "44168")


def test_a_setup_refused_late_puts_back_what_it_kept_in_the_machine_s_order():
    """A setup's later thing refused after earlier ones were kept: the earlier ones go
    back in the order they were switched, since one follows from another (a filament from
    the nozzle), and the refusal answered is the one that stopped it."""
    from apothecary import bed_shims

    bed_shims.keep_position("garage", "printer_1", "plate_front_left", 5, 5)
    bed_shims.keep_position("garage", "printer_1", "plate_back_right", 295, 295)
    client.put("/sites/garage/nodes/printer_1/switches/plate/options/glass", json={"name": "Glass"})
    _switch("printer_1", thing="nozzle", value={"diameter": 0.6})
    _switch("printer_1", thing="filament", option="Creality Generic PETG")
    assert (
        client.put("/sites/garage/nodes/printer_1/setups/six", json={"name": "Six"}).status_code
        == 200
    )
    # Back in the order one follows from the other: the nozzle, then a filament it loads.
    assert _switch("printer_1", thing="nozzle", option="shipped").status_code == 200
    assert _switch("printer_1", thing="filament", option="Creality Generic PLA").status_code == 200
    record = len(_said("printer_1")["record"])
    # The plate the setup names is gone, so its last thing is refused.
    client.delete("/sites/garage/nodes/printer_1/switches/plate/options/glass")

    refused = _set_up("printer_1", "six")
    assert refused.status_code == 400 and "keeps no plate 'glass'" in refused.text
    assert _fitted("printer_1", "nozzle")["diameter"] == 0.4
    assert _things("printer_1")["filament"]["value"] == "Creality Generic PLA"
    # The record says both the switch and the putting back: nothing is hidden.
    assert len(_said("printer_1")["record"]) == record + 2


def test_a_machine_with_a_job_running_keeps_what_it_is_fitted_with_by_every_route(monkeypatch):
    """Not the Switch routes alone: Selected's Keep here and a slot's own route keep the
    same record, and a running job was written for what it holds."""
    monkeypatch.setattr(
        as_built,
        "BUSY",
        [lambda site, path: "a cut is running on it" if path == "cnc_router" else None],
    )
    for asked in (
        client.put(
            "/sites/garage/nodes/cnc_router/slots/rotary", json={"filling": {"fitted": True}}
        ),
        client.delete("/sites/garage/nodes/cnc_router/slots/tool"),
        client.put("/sites/garage/nodes/cnc_router/built", json={"params": {"with_rotary": True}}),
        client.delete("/sites/garage/nodes/cnc_router/built"),
    ):
        assert asked.status_code == 409 and "a cut is running on it" in asked.text, asked.text
    assert _fitted("cnc_router", "rotary")["fitted"] is False
    # A piece that is no machine with a job, and another machine, are kept as ever.
    assert (
        client.put(
            "/sites/garage/nodes/printer_1/slots/probe", json={"filling": {"fitted": False}}
        ).status_code
        == 200
    )


def test_a_bed_reading_holds_a_machine_from_being_switched_as_a_job_does(family_bench, monkeypatch):
    from apothecary.firmware import devices
    from apothecary.simulated import PRINTER as PORT

    class Reading:
        finished, what, stage = None, "a bed reading", "probing"

    monkeypatch.setitem(devices._LEVELING, PORT, Reading())
    assert "a bed reading" in _said("printer_1")["busy"]
    assert _switch("printer_1", thing="probe", option="off").status_code == 409
    Reading.finished = "ended"
    assert _said("printer_1")["busy"] is None


def test_two_machines_switched_at_once_are_both_in_the_file():
    """Each keep reads the site's file, changes one machine in it and writes it whole: two
    at once are taken one after the other."""
    import threading

    for _ in range(25):
        gate = threading.Barrier(2)

        def go(path, thing, value, gate=gate):
            gate.wait()
            _switch(path, thing=thing, value=value)

        both = [
            threading.Thread(target=go, args=("cnc_router", "tool", {"diameter": 3})),
            threading.Thread(target=go, args=("printer_1", "nozzle", {"diameter": 0.6})),
        ]
        for t in both:
            t.start()
        for t in both:
            t.join()
        kept = as_built.pieces("garage")
        assert kept["cnc_router"]["params"] == {"tool_diameter": 3.0}, kept
        assert kept["printer_1"]["params"] == {"nozzle_diameter": 0.6}, kept
        _switch("cnc_router", thing="tool", option="shipped")
        _switch("printer_1", thing="nozzle", option="shipped")


def test_two_tools_alike_are_one_option_and_a_second_is_not_kept_by_name():
    _rack("a-three", ROUTER, "tool", diameter=3, flutes=1)
    again = client.put(
        "/sites/garage/rack/b-three",
        json={
            "name": "b three",
            "part": ROUTER,
            "slot": "tool",
            "filling": {"diameter": 3, "flutes": 1},
        },
    )
    assert again.status_code == 400 and "is already on the rack as a three" in again.text
    # The same tool kept again under its own id is its name or note changed.
    _rack("a-three", ROUTER, "tool", diameter=3, flutes=1)

    from apothecary import bed_shims

    bed_shims.keep_position("garage", "printer_1", "plate_front_left", 5, 5)
    bed_shims.keep_position("garage", "printer_1", "plate_back_right", 295, 295)
    client.put("/sites/garage/nodes/printer_1/switches/plate/options/glass", json={"name": "Glass"})
    twice = client.put(
        "/sites/garage/nodes/printer_1/switches/plate/options/pei", json={"name": "PEI"}
    )
    assert twice.status_code == 400 and "is already kept as Glass" in twice.text


def test_a_tool_put_on_the_rack_or_taken_off_is_told_to_the_pages_that_follow():
    import asyncio

    from apothecary import surfaces

    async def follow():
        following = surfaces.subscribe(["switches"])
        try:
            _rack("three-mm", ROUTER, "tool", diameter=3, flutes=1)
            client.delete("/sites/garage/rack/three-mm")
            got, _missed = await following.next(1.0)
            return [e["key"] for e in got]
        finally:
            following.close()

    assert asyncio.run(follow()) == ["garage", "garage"]
