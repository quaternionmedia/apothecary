"""A site's pieces as they are built: numbers kept for one piece, in one site.

The part is the machine as shipped. A piece of it standing in a site is kept at numbers
of its own in the state folder, and the site stands it at them: its footprint, and a
machine's working volume, where it starts, and how far its axes go. Nothing writes the
part. ``apothecary/as_built.py``.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from apothecary import as_built, sites
from apothecary.api import app
from apothecary.hierarchy import find_node_by_path
from apothecary.projects.parts import anolex_4060_evo_ultra_2 as anolex

client = TestClient(app)
LONGER = {"work_y": 800, "table_y": 900, "frame_d": 1150}


@pytest.fixture
def garage(tmp_path, monkeypatch):
    """The garage built again over a state folder of its own."""
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    sites.store._sites.pop("garage", None)
    yield "garage"
    sites.store._sites.pop("garage", None)


def _node(path: str):
    return find_node_by_path(sites.store.get("garage"), path)


def _tree(path: str) -> dict:
    tree = client.get("/sites/garage").json()["tree"]
    return next(child for child in tree["children"] if child["name"] == path)


def test_a_router_kept_with_a_longer_table_stands_so_for_everyone(garage):
    shipped = _tree("cnc_router")
    assert shipped["build_volume"] == [400.0, 600.0, 80.0]
    assert shipped["frame"]["volume_from"] == "site" and shipped["params"] is None

    kept = client.put("/sites/garage/nodes/cnc_router/built", json={"params": LONGER})
    assert kept.status_code == 200, kept.text
    assert kept.json()["kept"] == {k: float(v) for k, v in LONGER.items()}

    built = _tree("cnc_router")
    assert built["params"] == {k: float(v) for k, v in LONGER.items()}
    assert built["build_volume"] == [400.0, 800.0, 80.0]
    frame = built["frame"]
    assert frame["volume"] == [400.0, 800.0, 80.0] and frame["volume_from"] == "kept"
    assert frame["part_volume"] == [400.0, 600.0, 80.0]
    # The tool stands over the middle of the longer travel, and the axes go that far.
    assert frame["bed_moves_y"] == 400.0
    assert frame["kinematics"]["range"]["y"] == [0.0, 800.0]
    assert frame["kinematics"]["pieces"] == anolex.KINEMATICS["pieces"]
    # Its footprint is the part's bounds at its numbers: the base 220 mm deeper.
    deeper = built["footprint"]["max"][1] - shipped["footprint"]["max"][1]
    assert deeper == pytest.approx(220.0)
    assert client.get("/sites/garage/built").json()[0]["path"] == "cnc_router"


def test_what_is_kept_is_stood_in_the_site_when_it_is_built_again(garage):
    client.put("/sites/garage/nodes/cnc_router/built", json={"params": LONGER})
    sites.store._sites.pop("garage", None)  # a restart
    node = _node("cnc_router")
    assert (node.build_volume.x, node.build_volume.y, node.build_volume.z) == (400, 800, 80)
    assert node.params == {k: float(v) for k, v in LONGER.items()}


def test_let_go_it_stands_as_its_part_is_shipped(garage):
    client.put("/sites/garage/nodes/cnc_router/built", json={"params": LONGER})
    gone = client.delete("/sites/garage/nodes/cnc_router/built")
    assert gone.status_code == 200 and gone.json()["kept"] is None
    back = _tree("cnc_router")
    assert back["build_volume"] == [400.0, 600.0, 80.0] and back["params"] is None
    assert back["frame"]["volume_from"] == "site"
    assert client.get("/sites/garage/built").json() == []


def test_numbers_the_part_does_not_take_are_refused_in_its_words(garage):
    wide = client.put("/sites/garage/nodes/cnc_router/built", json={"params": {"work_x": 500}})
    assert wide.status_code == 400
    assert "a table 460 by 680 mm is smaller than the working area" in wide.json()["detail"]
    unknown = client.put("/sites/garage/nodes/cnc_router/built", json={"params": {"wings": 2}})
    assert unknown.status_code == 400
    assert _tree("cnc_router")["params"] is None
    no_part = client.put("/sites/garage/nodes/workbench/built", json={"params": {"x": 1}})
    assert no_part.status_code == 400 and "built from no part" in no_part.json()["detail"]
    assert client.put("/sites/garage/nodes/nowhere/built", json={"params": {}}).status_code == 404


def test_any_piece_of_a_part_keeps_numbers_of_its_own(garage):
    """Not machines alone: the coupon on the router's table, kept wider."""
    kept = client.put("/sites/garage/nodes/router_coupon/built", json={"params": {"plate_x": 150}})
    assert kept.status_code == 200, kept.text
    coupon = _tree("router_coupon")
    assert coupon["params"] == {"plate_x": 150.0}
    assert coupon["footprint"]["max"][0] == 150.0
    # The part's own numbers are not kept: kept again at them, nothing is.
    again = client.put("/sites/garage/nodes/router_coupon/built", json={"params": {"plate_x": 120}})
    assert again.json()["kept"] is None
    # Its dated record stays: kept, then let go.
    held = as_built.kept("garage", "router_coupon")
    assert not held["params"]
    assert [(line["what"], line["was"], line["now"]) for line in held["log"]] == [
        ("its numbers", {}, {"plate_x": 150.0}),
        ("its numbers", {"plate_x": 150.0}, {}),
    ]


def test_the_part_itself_is_not_changed(garage):
    client.put("/sites/garage/nodes/cnc_router/built", json={"params": LONGER})
    assert anolex.DEFAULT.machine_at({})["volume"].y == 600.0
    assert anolex.Params().work_y == 600.0
    assert client.get("/parts/anolex_4060_evo_ultra_2").json()["kinematics"]["range"]["y"] == [
        0.0,
        600.0,
    ]


def _slot(slots: list, slot_id: str) -> dict:
    return next(slot for slot in slots if slot["id"] == slot_id)


def test_a_machine_says_what_it_is_fitted_with_as_its_part_ships_it(garage):
    router = client.get("/sites/garage/nodes/cnc_router/slots").json()
    assert [slot["id"] for slot in router["slots"]] == [
        "tool",
        "spindle",
        "touch_plate",
        "rotary",
        "controller",
    ]
    tool = _slot(router["slots"], "tool")
    assert tool["filled"] == {"fitted": True, "diameter": 6.0, "flutes": 2, "length": 20.0}
    assert tool["from"] == "part" and "Every toolpath" in tool["feeds"]
    assert _slot(router["slots"], "controller")["filled"]["part"] == "anolex_grbl_esp32"
    assert router["record"] == []
    printer = client.get("/sites/garage/nodes/printer_1/slots").json()
    assert [slot["id"] for slot in printer["slots"]] == ["nozzle", "probe", "mainboard"]
    nozzle = _slot(printer["slots"], "nozzle")
    assert nozzle["filled"] == {"fitted": True, "diameter": 0.4, "material": "brass"}
    assert nozzle["from"] == "part" and "Every slice" in nozzle["feeds"]
    # A piece that is no machine has nothing fitted.
    assert client.get("/sites/garage/nodes/router_coupon/slots").json()["slots"] == []


def test_a_tool_fitted_to_a_router_cuts_every_toolpath_written_for_it(garage):
    """The coupon names no tool of its own: it is cut with the one fitted to the router,
    a pass no deeper than half of it and its feeds slower."""
    asked = {"part": "router_coupon", "site": "garage", "router": "cnc_router"}
    shipped = client.post("/cam/cut", json=asked).json()
    assert shipped["tool"]["diameter"] == 6.0 and shipped["feeds"]["cut"] == 800.0

    fitted = client.put(
        "/sites/garage/nodes/cnc_router/slots/tool", json={"filling": {"diameter": 3}}
    )
    assert fitted.status_code == 200, fitted.text
    tool = _slot(fitted.json()["slots"], "tool")
    assert tool["filled"]["diameter"] == 3.0 and tool["from"] == "kept"
    (line,) = fitted.json()["record"]
    assert line["what"] == "End mill"
    assert line["was"]["diameter"] == 6.0 and line["now"]["diameter"] == 3.0

    cut = client.post("/cam/cut", json=asked)
    assert cut.status_code == 200, cut.text
    assert cut.json()["tool"] == {"diameter": 3.0, "flutes": 2, "label": "3 mm two-flute end mill"}
    # What a machine is fitted with is among its own numbers, kept as they are.
    assert _tree("cnc_router")["params"] == {"tool_diameter": 3.0}
    assert cut.json()["feeds"]["cut"] == 400.0
    # A badge drawn for another tool is refused, saying which is fitted and what to do.
    badge = client.post("/cam/cut", json={**asked, "part": "badge"})
    assert badge.status_code == 400
    assert (
        "drawn for a 6 mm end mill, and cnc_router has a 3 mm one fitted" in badge.json()["detail"]
    )
    # Let go, the router has the tool its part ships with.
    back = client.delete("/sites/garage/nodes/cnc_router/slots/tool")
    assert _slot(back.json()["slots"], "tool")["from"] == "part"
    assert len(back.json()["record"]) == 2
    assert client.post("/cam/cut", json=asked).json()["tool"]["diameter"] == 6.0


def test_a_cut_deeper_than_the_end_mill_fitted_cuts_is_refused(garage):
    """The coupon is cut through its stock: an end mill whose cutting length is shorter
    than that writes no toolpath, saying both figures; a longer one cuts it."""
    asked = {"part": "router_coupon", "site": "garage", "router": "cnc_router"}
    through = client.post("/cam/cut", json=asked).json()["stock"]["thickness"] + 0.5
    short = client.put(
        "/sites/garage/nodes/cnc_router/slots/tool", json={"filling": {"length": through - 1}}
    )
    assert short.status_code == 200, short.text
    refused = client.post("/cam/cut", json=asked)
    assert refused.status_code == 400, refused.text
    assert f"cut {through:g} mm deep" in refused.json()["detail"]
    assert f"cnc_router cuts {through - 1:g} mm" in refused.json()["detail"]
    client.put("/sites/garage/nodes/cnc_router/slots/tool", json={"filling": {"length": through}})
    assert client.post("/cam/cut", json=asked).status_code == 200


def test_a_printer_s_nozzle_is_kept_as_its_own_and_takes_only_a_nozzle(garage):
    fitted = client.put(
        "/sites/garage/nodes/printer_1/slots/nozzle",
        json={"filling": {"diameter": 0.6, "material": "hardened steel"}},
    )
    assert fitted.status_code == 200, fitted.text
    nozzle = _slot(fitted.json()["slots"], "nozzle")
    assert nozzle["filled"] == {"fitted": True, "diameter": 0.6, "material": "hardened steel"}
    assert nozzle["from"] == "kept"
    wide = client.put(
        "/sites/garage/nodes/printer_1/slots/nozzle", json={"filling": {"diameter": 4}}
    )
    assert wide.status_code == 400 and "nozzle_diameter" in wide.json()["detail"]
    wood = client.put(
        "/sites/garage/nodes/printer_1/slots/nozzle", json={"filling": {"material": "wood"}}
    )
    assert wood.status_code == 400
    back = client.delete("/sites/garage/nodes/printer_1/slots/nozzle")
    assert _slot(back.json()["slots"], "nozzle")["from"] == "part"


def test_a_slot_takes_only_what_it_is_and_a_capability_can_be_taken_off(garage):
    wide = client.put(
        "/sites/garage/nodes/cnc_router/slots/tool", json={"filling": {"diameter": 40}}
    )
    assert wide.status_code == 400 and "tool_diameter" in wide.json()["detail"]
    off = client.put(
        "/sites/garage/nodes/cnc_router/slots/tool", json={"filling": {"fitted": False}}
    )
    assert off.status_code == 400 and "End mill takes diameter, flutes" in off.json()["detail"]
    none = client.put("/sites/garage/nodes/cnc_router/slots/laser", json={"filling": {}})
    assert none.status_code == 400 and "has no laser to fit" in none.json()["detail"]
    # The trim router taken off: the machine is drawn without it, and cuts nothing.
    bare = client.put(
        "/sites/garage/nodes/cnc_router/slots/spindle", json={"filling": {"fitted": False}}
    )
    assert bare.status_code == 200, bare.text
    assert _tree("cnc_router")["params"] == {"with_router": False}
    cut = client.post(
        "/cam/cut", json={"part": "router_coupon", "site": "garage", "router": "cnc_router"}
    )
    assert cut.status_code == 400
    assert "cnc_router has no trim router fitted, and cuts nothing" in cut.json()["detail"]
    # What is fitted stands when the site is built again, and beside numbers kept: its
    # numbers are the whole of what is kept for it, what it is fitted with among them.
    client.put(
        "/sites/garage/nodes/cnc_router/built", json={"params": {**LONGER, "with_router": False}}
    )
    sites.store._sites.pop("garage", None)
    node = _node("cnc_router")
    assert node.params == {**{k: float(v) for k, v in LONGER.items()}, "with_router": False}


def test_the_rotary_axis_is_fitted_where_it_is_bolted_and_only_within_reach(garage):
    """The router ships without its rotary: fitted, it is kept with where it stands, its
    chuck along X and its axis along Y, and a rotary past the working area is refused."""
    shipped = _slot(client.get("/sites/garage/nodes/cnc_router/slots").json()["slots"], "rotary")
    assert shipped["filled"] == {
        "fitted": False,
        "chuck_x": 250.0,
        "axis_y": 300.0,
        "stock": 40.0,
        "stock_length": 120.0,
        "part": "anolex_rotary_module",
    }
    assert shipped["from"] == "part" and "Turns the stock as A, in degrees" in shipped["feeds"]
    fitted = client.put(
        "/sites/garage/nodes/cnc_router/slots/rotary",
        json={"filling": {"fitted": True, "axis_y": 120}},
    )
    assert fitted.status_code == 200, fitted.text
    rotary = _slot(fitted.json()["slots"], "rotary")
    assert rotary["filled"]["fitted"] is True and rotary["filled"]["axis_y"] == 120
    assert rotary["from"] == "kept"
    assert _tree("cnc_router")["params"] == {"with_rotary": True, "rotary_y": 120}
    # A filling is the whole of the slot: named alone, the chuck's place is the place of a
    # rotary not fitted, and stands. Fitted there, it is past the tool's reach.
    past = client.put(
        "/sites/garage/nodes/cnc_router/slots/rotary",
        json={"filling": {"fitted": True, "chuck_x": 900}},
    )
    assert past.status_code == 400 and "stands past the working area" in past.json()["detail"]


def test_a_toolpath_asked_from_the_router_s_board_is_written_for_the_router(garage):
    """A Machine opened on the router's board asks for a toolpath with the board's path,
    as its Cut window has it (the pin's). What the router is fitted with is the router's:
    its end mill, and no trim router, hold for a toolpath asked from its board as from
    the router itself."""
    from apothecary.cam import service
    from apothecary.cam.models import CutFor

    client.put("/sites/garage/nodes/cnc_router/slots/tool", json={"filling": {"diameter": 3}})
    board = CutFor(name="cnc_router", site="garage", path="cnc_router.frame_system.controller")
    record = service.cut_into("router_coupon", board)
    assert record.tool.diameter == 3.0
    client.put(
        "/sites/garage/nodes/cnc_router/slots/spindle", json={"filling": {"fitted": False}}
    )
    with pytest.raises(service.CamError, match="no trim router fitted"):
        service.cut_into("router_coupon", board)


def test_a_site_reset_stands_its_pieces_as_they_are_kept(garage):
    kept = client.put("/sites/garage/nodes/cnc_router/slots/tool", json={"filling": {"diameter": 3}})
    assert kept.status_code == 200, kept.text
    assert client.post("/sites/garage/reset").status_code == 200
    # What a machine is fitted with is the workshop's, not the layout's: a reset of where
    # things stand leaves it, and every reader of the site still reads it.
    assert as_built.fitted("anolex_4060_evo_ultra_2", _node("cnc_router").params, "tool")[
        "diameter"
    ] == 3
    assert client.get("/sites/garage/nodes/cnc_router/built").json()["params"]["tool_diameter"] == 3


def test_a_set_with_a_badge_and_a_mark_changed_by_hand_is_kept_and_read_back(tmp_path, monkeypatch):
    """badge_set's lists hold the items changed by hand as models: kept, they are written
    as their numbers, not refused for being no JSON, and stood again after a restart."""
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    sites.store._sites.pop("badges", None)
    held = {
        "made": "plate", "plate": "round", "lay": "ring", "ring_word": "🤰🩺",
        "centre_word": "Family'27",
        "badges": [None, {"kind": "emoji", "emoji": "🤰", "diameter": 30}],
        "marks": [None, {"kind": "emoji", "emoji": "♟", "size": 6}],
    }  # fmt: skip
    kept = client.put("/sites/badges/nodes/set/built", json={"params": held})
    assert kept.status_code == 200, kept.text
    sites.store._sites.pop("badges", None)  # a restart
    back = client.get("/sites/badges/nodes/set/built").json()["kept"]
    assert back["marks"][0] is None and back["marks"][1]["emoji"] == "♟"
    assert back["badges"][1]["emoji"] == "🤰"
    sites.store._sites.pop("badges", None)
