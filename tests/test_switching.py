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
def garage(tmp_path, monkeypatch):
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
    assert list(printer) == ["nozzle", "probe"]
    assert [o["id"] for o in router["spindle"]["options"]] == ["on", "off"]
    assert [(o["id"], o["now"]) for o in router["tool"]["options"]] == [("shipped", True)]
    assert router["tool"]["now"] == "diameter 6, flutes 2, length 20"
    assert router["rotary"]["now"] == "not fitted"
    assert router["rotary"]["settle"] == "control:rotary-settings"
    # Nothing in the mechanism names a machine: what it answers is each part's slots.
    for path, part in (("cnc_router", ROUTER), ("printer_1", PRINTER)):
        slots = {s.id for s in as_built.part_of(part).slots if s.fitted or s.params}
        assert set(_things(path)) == slots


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
        switching,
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
    assert router["rotary"]["words"] == "Rotary axis: fitted yes"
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
    assert list(mine["sets"]) == ["rotary", "tool"]

    _set_up("cnc_router", "flat")
    _switch("cnc_router", thing="tool", option="shipped")
    assert _setups()["rotary-3mm"]["now"] is False
    back = _set_up("cnc_router", "rotary-3mm").json()
    assert [line["thing"] for line in back["switched"]] == ["rotary", "tool"]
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
