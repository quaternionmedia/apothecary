"""A part's cuts laid as tiles across one piece of stock, each able to differ:
``apothecary/cam/tiles.py``, ``docs/cam.md``, Tiles. The badge is the part tiled, flat on
the table and on the rotary.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from apothecary import as_built, sites
from apothecary.api import app
from apothecary.cam import rotary, service, tiles, toolpath
from apothecary.cam.models import Cuts, FacesOf, Groove, TileOf, Vary, WrapOf
from apothecary.slicer.profiles import load_part

client = TestClient(app)
BADGE = load_part("badge")


@pytest.fixture
def garage(tmp_path, monkeypatch):
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    sites.store._sites.pop("garage", None)
    yield sites.store.get("garage")
    sites.store._sites.pop("garage", None)


def _fit_rotary(garage):
    as_built.fit(
        "garage", garage, sites.store.programmed("garage"), "cnc_router", "rotary", {"fitted": True}
    )


def test_tiles_alike_are_the_parts_cuts_moved_a_tile_and_a_gap_at_a_time():
    one = BADGE.cuts({})
    whole, laid = tiles.tiled(BADGE, {}, TileOf(columns=3, rows=2, gap=5))
    assert (whole.stock.x, whole.stock.y) == (3 * one.stock.x + 10, 2 * one.stock.y + 5)
    assert whole.stock.thickness == one.stock.thickness and whole.tool == one.tool
    assert len(whole.operations) == 6 * len(one.operations)
    assert [(t.letter, t.column, t.row, t.x, t.y) for t in laid.tiles] == [
        ("a", 1, 1, 0, 0),
        ("b", 2, 1, 105, 0),
        ("c", 3, 1, 210, 0),
        ("d", 1, 2, 0, 105),
        ("e", 2, 2, 105, 105),
        ("f", 3, 2, 210, 105),
    ]
    # Tile e's cuts are tile a's, 105 mm along each way.
    n = len(one.operations)
    for was, now in zip(one.operations, whole.operations[4 * n : 5 * n], strict=True):
        if isinstance(was, Groove):
            assert now.points[0] == (
                round(was.points[0][0] + 105, 3),
                round(was.points[0][1] + 105, 3),
            )
        else:
            assert (now.x, now.y) == (round(was.x + 105, 3), round(was.y + 105, 3))
    assert laid.words == "tiled 3 by 2, 5 mm apart: 6 alike"


def test_a_parameter_is_varied_by_column_and_another_by_row():
    tile = TileOf(
        columns=3,
        rows=2,
        across=Vary(param="depth", values=[0.5, 1, 1.5]),
        up=Vary(param="face", values=["smile", "open"]),
    )
    whole, laid = tiles.tiled(BADGE, {}, tile)
    assert [t.varied for t in laid.tiles] == [
        {"depth": 0.5, "face": "smile"},
        {"depth": 1, "face": "smile"},
        {"depth": 1.5, "face": "smile"},
        {"depth": 0.5, "face": "open"},
        {"depth": 1, "face": "open"},
        {"depth": 1.5, "face": "open"},
    ]
    # Each tile is what the part says at its own numbers: tile f's cuts are an open
    # face's at 1.5 mm, a mouth bored where a smile has a groove.
    alone = BADGE.cuts({"depth": 1.5, "face": "open"})
    n = len(alone.operations)
    last = whole.operations[-n:]
    assert [op.kind for op in last] == [op.kind for op in alone.operations]
    assert [op.depth for op in last] == [op.depth for op in alone.operations]
    assert "a depth 0.5, face smile; b depth 1, face smile" in laid.words
    written = toolpath.write(whole, "badge")
    assert written.bounds.max[0] <= whole.stock.x and written.bounds.max[1] <= whole.stock.y


def test_tiles_of_different_sizes_stand_in_columns_as_wide_as_their_widest():
    whole, laid = tiles.tiled(
        BADGE, {}, TileOf(columns=2, rows=2, gap=4, up=Vary(param="diameter", values=[40, 80]))
    )
    small, large = BADGE.cuts({"diameter": 40}).stock, BADGE.cuts({"diameter": 80}).stock
    assert whole.stock.x == 2 * large.x + 4 and whole.stock.y == small.y + 4 + large.y
    assert [t.x for t in laid.tiles] == [0, large.x + 4, 0, large.x + 4]
    assert [t.y for t in laid.tiles] == [0, 0, small.y + 4, small.y + 4]


def test_a_named_cut_keeps_its_name_with_its_tiles_letter():
    coupon = load_part("router_coupon")
    whole, _ = tiles.tiled(coupon, {}, TileOf(columns=2))
    names = [f.name for f in toolpath.write(whole, "router_coupon").features]
    assert "plate a" in names and "plate b" in names and "plate" not in names
    alone, _ = tiles.tiled(coupon, {}, TileOf())
    assert "plate" in [f.name for f in toolpath.write(alone, "router_coupon").features]


def test_tiling_refuses_in_words_what_it_cannot_lay():
    with pytest.raises(ValidationError, match="24 at most"):
        TileOf(columns=5, rows=5)
    with pytest.raises(ValidationError, match="3 values for 2 columns"):
        TileOf(columns=2, across=Vary(param="depth", values=[1, 2, 3]))
    with pytest.raises(ValidationError, match="one parameter each way"):
        TileOf(
            columns=2,
            rows=2,
            across=Vary(param="depth", values=[1, 2]),
            up=Vary(param="depth", values=[1, 2]),
        )
    with pytest.raises(ValueError, match="deep is no parameter of badge: .*depth"):
        tiles.tiled(BADGE, {}, TileOf(columns=2, across=Vary(param="deep", values=[1, 2])))
    # The part's own refusal, naming the tile it refused.
    with pytest.raises(ValueError, match=r"tile b \(kind word\): a word is printed, not cut"):
        tiles.tiled(
            BADGE, {}, TileOf(columns=2, across=Vary(param="kind", values=["face", "word"]))
        )
    with pytest.raises(ValueError, match="one file is cut with one tool"):
        tiles.tiled(_TwoTools(), {}, TileOf(columns=2, across=Vary(param="tool", values=[3, 6])))
    with pytest.raises(ValueError, match="the tiles are one piece of stock"):
        tiles.tiled(BADGE, {}, TileOf(columns=2, across=Vary(param="thickness", values=[6, 8])))
    with pytest.raises(ValueError, match="cut on the rotary by its own cuts"):
        tiles.tiled(load_part("rotary_coupon"), {}, TileOf(columns=2))


class _TwoTools:
    """The badge, its strokes following its tool, so a tile may ask for another tool."""

    name = "badge"
    params_model = BADGE.params_model

    def cuts(self, params):
        return BADGE.cuts({**params, "stroke": params.get("tool", 6)})


def test_the_tiles_are_cut_on_the_rotary_as_one_parts_cuts_are():
    """On faces the columns lie along the stock; wrapped, the rows go round it."""
    tile = TileOf(columns=2, gap=4, across=Vary(param="face", values=["smile", "open"]))
    small = {"diameter": 40, "stock_margin": 3}
    whole, _ = tiles.tiled(BADGE, small, tile)
    assert isinstance(whole, Cuts) and whole.stock.x == 2 * 46 + 4
    faced = rotary.on_faces_of(whole, FacesOf(faces=4, across=46.5, diameter=66, length=150, x=10))
    said = rotary.write(faced, "badge")
    assert all(op.cut for op in said.operations), said.messages
    wrapped = rotary.wrapped_of(whole, WrapOf(diameter=66, length=150, x=10, depth=0.5))
    assert rotary.write(wrapped, "badge").operations[0].cut
    with pytest.raises(ValueError, match="past stock 60 mm long"):
        rotary.wrapped_of(whole, WrapOf(diameter=66, length=60, x=10, depth=0.5))


def test_a_tiled_toolpath_is_written_through_the_route_and_kept_with_its_tiles(garage):
    body = {
        "part": "badge",
        "site": "garage",
        "router": "cnc_router",
        "tile": {"columns": 2, "rows": 1, "across": {"param": "depth", "values": [1, 2]}},
    }
    done = client.post("/cam/cut", json=body)
    assert done.status_code == 200, done.text
    record = done.json()
    assert record["stock"]["x"] == 204 and record["tiled"]["columns"] == 2
    assert record["tiled"]["words"] == "tiled 2 by 1, 4 mm apart: a depth 1; b depth 2"
    assert [t["varied"] for t in record["tiled"]["tiles"]] == [{"depth": 1}, {"depth": 2}]
    assert service.get_record(record["file_id"]).tiled.tiles[1].x == 104
    # One tile alike is the part's own cuts, and its record says no tiling.
    assert client.post("/cam/cut", json={**body, "tile": None}).json()["tiled"] is None
    refused = client.post(
        "/cam/cut",
        json={**body, "tile": {"columns": 2, "across": {"param": "deep", "values": [1, 2]}}},
    )
    assert (
        refused.status_code == 400 and "deep is no parameter of badge" in refused.json()["detail"]
    )
    counted = client.post(
        "/cam/cut",
        json={**body, "tile": {"columns": 3, "across": {"param": "depth", "values": [1, 2]}}},
    )
    assert counted.status_code == 422 and "2 values for 3 columns" in counted.text


def test_a_tiled_badge_is_cut_on_the_rotary_through_the_route_only_where_one_is_fitted(garage):
    body = {
        "part": "badge",
        "site": "garage",
        "router": "cnc_router",
        "variant": None,
        "tile": {"columns": 2, "across": {"param": "face", "values": ["smile", "wink"]}},
        "wrap": {"diameter": 60, "length": 250, "x": 10, "depth": 0.5},
    }
    refused = client.post("/cam/cut", json=body)
    assert refused.status_code == 400 and "no rotary axis fitted" in refused.json()["detail"]
    _fit_rotary(garage)
    done = client.post("/cam/cut", json=body)
    assert done.status_code == 200, done.text
    record = done.json()
    assert record["operations"][0]["kind"] == "wrapped" and record["tiled"]["columns"] == 2
    assert record["stock"]["diameter"] == 60
    assert record["tiled"]["words"] == "tiled 2 by 1, 4 mm apart: a face smile; b face wink"
