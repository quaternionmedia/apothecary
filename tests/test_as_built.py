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
    assert again.json()["kept"] is None and as_built.kept("garage", "router_coupon") is None


def test_the_part_itself_is_not_changed(garage):
    client.put("/sites/garage/nodes/cnc_router/built", json={"params": LONGER})
    assert anolex.DEFAULT.machine_at({})["volume"].y == 600.0
    assert anolex.Params().work_y == 600.0
    assert client.get("/parts/anolex_4060_evo_ultra_2").json()["kinematics"]["range"]["y"] == [
        0.0,
        600.0,
    ]
