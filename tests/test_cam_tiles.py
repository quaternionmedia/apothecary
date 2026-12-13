"""A part's cuts laid as tiles across one piece of stock, each able to differ:
``apothecary/cam/tiles.py``, ``docs/cam.md``, Tiles. The badge is the part tiled, flat on
the table and on the rotary.
"""

from __future__ import annotations

import math

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from apothecary import as_built, sites
from apothecary.api import app
from apothecary.cam import measured, rotary, service, tiles, toolpath
from apothecary.cam.models import CutFor, Cuts, FacesOf, Groove, TileOf, Vary, WrapOf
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


def _fit_tool(garage, diameter: float):
    as_built.fit(
        "garage",
        garage,
        sites.store.programmed("garage"),
        "cnc_router",
        "tool",
        {"diameter": diameter, "flutes": 2, "length": 6},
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


def test_a_named_cut_is_measured_on_one_tile_alike_and_on_each_where_they_differ():
    coupon = load_part("router_coupon")
    alike, _ = tiles.tiled(coupon, {}, TileOf(columns=2))
    assert [f.name for f in toolpath.write(alike, "router_coupon").features] == ["pocket", "plate"]
    one, _ = tiles.tiled(coupon, {}, TileOf())
    assert [f.name for f in toolpath.write(one, "router_coupon").features] == ["pocket", "plate"]
    differ, _ = tiles.tiled(
        coupon, {}, TileOf(columns=2, across=Vary(param="pocket_depth", values=[2, 3]))
    )
    names = [f.name for f in toolpath.write(differ, "router_coupon").features]
    assert names == ["pocket a", "plate a", "pocket b", "plate b"]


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


# The 12 mm face: the badge as it is cut with a 1 mm end mill, small enough for the rotary.
FACE_12 = {"diameter": 12, "tool": 1, "stroke": 1, "thickness": 2, "depth": 0.6, "stock_margin": 5}


def test_every_tile_is_cut_at_what_the_tiling_says_of_every_one():
    whole, laid = tiles.tiled(BADGE, {}, TileOf(columns=4, rows=3, every=FACE_12))
    assert (whole.stock.x, whole.stock.y, whole.stock.thickness) == (100, 74, 2)
    assert whole.tool.diameter == 1 and (laid.pitch_x, laid.pitch_y) == (26, 26)
    assert laid.words.startswith("tiled 4 by 3, 4 mm apart, every tile diameter 12, tool 1,")
    with pytest.raises(ValueError, match="wide is no parameter of badge"):
        tiles.tiled(BADGE, {}, TileOf(columns=2, every={"wide": 3}))
    with pytest.raises(ValidationError, match="set for every tile and varied"):
        TileOf(columns=2, every={"depth": 1}, across=Vary(param="depth", values=[1, 2]))


def test_the_spacings_between_tiles_are_what_is_measured_of_each_axis():
    """Across and up on the table. Wrapped round the rotary the rows go round the stock,
    and the spacing round it is a chord of the stock, measured with the stock across."""
    _, laid = tiles.tiled(load_part("router_emoji"), {}, TileOf(columns=2, rows=2))
    flat = tiles.spacings(laid)
    assert [(f.name, f.side, f.axis, f.size) for f in flat] == [
        ("across", "spacing", "X", 84),
        ("up", "spacing", "Y", 84),
    ]
    assert "from tile a to tile b along X" in flat[0].words
    assert "from tile a to tile c along Y" in flat[1].words
    _, laid = tiles.tiled(BADGE, {}, TileOf(columns=4, rows=3, every=FACE_12))
    bar = WrapOf(diameter=40, length=120, x=10, depth=0.3)
    wrapped = tiles.spacings(laid, bar)
    assert [(f.name, f.side, f.axis) for f in wrapped] == [
        ("across", "spacing", "X"),
        ("round", "spacing", "A"),
        ("stock", "stock", None),
    ]
    # 26 mm round a 40 mm bar is 74.5 degrees, and 24.21 mm straight across.
    assert wrapped[1].size == pytest.approx(40 * math.sin(26 / 40), abs=1e-3)
    assert "26 mm round stock 40 mm across is 24.207 mm straight" in wrapped[1].words
    # Two faces half a turn apart: straight across tells nothing of the turn.
    _, far = tiles.tiled(load_part("router_emoji"), {}, TileOf(rows=2))
    assert [f.name for f in tiles.spacings(far, bar)] == []
    # One column, one row: nothing between tiles to measure.
    assert tiles.spacings(tiles.tiled(BADGE, {}, TileOf())[1]) == []


def test_a_tiled_face_measured_says_each_axis_and_keeps_the_tools_allowance(garage):
    """The spacings are X's and Y's, said with the setting that corrects each and not
    applied. Tile a's eye, mouth and face are the tool's, as a face cut alone."""
    where = CutFor(name="cnc_router", site="garage", path="cnc_router")
    record = service.cut_into("router_emoji", where, tile=TileOf(columns=2, rows=2))
    assert [f.name for f in record.features] == ["across", "up", "eye", "mouth", "face"]
    kept = measured.measure(
        record, {"across": 84.1, "up": 83.9, "eye": 10.12, "mouth": 20.14, "face": 59.84}
    )
    last = kept.measurements[-1]
    assert last.axes == {
        "X": pytest.approx(0.00119, abs=1e-5),
        "Y": pytest.approx(-0.00119, abs=1e-5),
    }
    assert kept.value == 0.136  # as the same three sizes give on a face cut alone
    said = measured.said(last)
    assert (
        "X moved +0.12% of what it was told: its $100 times 0.9988 corrects it, not applied" in said
    )
    assert (
        "Y moved -0.12% of what it was told: its $101 times 1.0012 corrects it, not applied" in said
    )
    # Spacings alone say the axes and leave the allowance where it was.
    again = measured.measure(record, {"across": 84.0, "up": 84.0})
    assert again.value == 0.136 and again.measurements[-1].axes == {"X": 0, "Y": 0}
    with pytest.raises(measured.Refused, match="more than 5% off"):
        measured.measure(record, {"across": 60})


def test_a_spacing_round_the_rotary_says_how_far_a_turned(garage):
    _fit_rotary(garage)
    where = CutFor(name="cnc_router", site="garage", path="cnc_router")
    bar = WrapOf(diameter=40, length=120, x=10, depth=0.3)
    refused = pytest.raises(service.CamError, match="1 mm")
    with refused:  # the router's 6 mm end mill is not the 12 mm face's
        service.cut_into("badge", where, wrap=bar, tile=TileOf(columns=4, rows=3, every=FACE_12))
    _fit_tool(garage, 1)
    record = service.cut_into(
        "badge", where, wrap=bar, tile=TileOf(columns=4, rows=3, every=FACE_12)
    )
    assert record.operations[0].kind == "wrapped" and record.operations[0].cut
    assert [f.name for f in record.features] == ["across", "round", "stock"]
    told = 26 / 40  # half the turn between two rows, in radians
    # A turning 1% far, on stock that is 40 mm: the chord calipers would read.
    read = 40 * math.sin(told * 1.01)
    last = measured.measure(record, {"across": 26.0, "round": round(read, 2), "stock": 40.0})
    assert last.measurements[-1].axes == {"X": 0, "A": pytest.approx(0.01, abs=5e-4)}
    assert "its $103 times 0.99" in measured.said(last.measurements[-1])
    # The same reading on stock that is really 39.6 mm is a wider turn still.
    thin = measured.measure(record, {"round": round(read, 2), "stock": 39.6})
    assert thin.measurements[-1].axes["A"] > 0.02
    # The stock left out, it is taken as designed.
    plain = measured.measure(record, {"round": round(40 * math.sin(told), 2)})
    assert plain.measurements[-1].axes == {"A": pytest.approx(0, abs=5e-4)}
    assert last.value == 0  # nothing was measured of the tool


def test_a_grid_of_emoji_badges_is_one_toolpath_an_emoji_a_column(garage):
    """Every tile an emoji badge, the emoji differing by column: each tile's lines are
    its own emoji's, and the record says which is where."""
    from apothecary import emoji_outline

    faces = ["😀", "🤖", "🚀"]
    tile = TileOf(columns=3, every={"kind": "emoji"}, across=Vary(param="emoji", values=faces))
    whole, laid = tiles.tiled(BADGE, {}, tile)
    assert laid.words == (
        "tiled 3 by 1, 4 mm apart, every tile kind emoji: a emoji 😀; b emoji 🤖; c emoji 🚀"
    )
    grooves = [op for op in whole.operations if isinstance(op, Groove)]
    assert len(grooves) == sum(len(emoji_outline.contours(f, 0.62 * 80)) for f in faces)
    written = toolpath.write(whole, "badge")
    assert all(op.cut for op in written.operations), written.messages
    done = client.post(
        "/cam/cut",
        json={
            "part": "badge",
            "site": "garage",
            "router": "cnc_router",
            "tile": {
                "columns": 2,
                "rows": 2,
                "every": {"kind": "emoji"},
                "across": {"param": "emoji", "values": ["🐙", "⭐"]},
                "up": {"param": "diameter", "values": [60, 80]},
            },
        },
    )
    assert done.status_code == 200, done.text
    assert [t["varied"] for t in done.json()["tiled"]["tiles"]] == [
        {"emoji": "🐙", "diameter": 60},
        {"emoji": "⭐", "diameter": 60},
        {"emoji": "🐙", "diameter": 80},
        {"emoji": "⭐", "diameter": 80},
    ]
    refused = client.post(
        "/cam/cut",
        json={
            "part": "badge",
            "site": "garage",
            "router": "cnc_router",
            "tile": {
                "columns": 2,
                "every": {"kind": "emoji"},
                "across": {"param": "emoji", "values": ["🤖", "no"]},
            },
        },
    )
    assert refused.status_code == 400
    assert refused.json()["detail"] == (
        "badge: tile b (emoji no): 'no' is 2 characters: one emoji, and not a flag, a "
        "family or another joined from several"
    )


def test_a_spacing_is_named_only_between_tiles_whose_cuts_lie_alike():
    """Tiles that differ in depth lie alike, and their spacing is a pitch. Tiles that
    differ in size or margin do not: the same edge is not a pitch apart, so no spacing
    is offered that would read as an axis off."""
    emoji = load_part("router_emoji")
    _, deep = tiles.tiled(BADGE, {}, TileOf(columns=2, across=Vary(param="depth", values=[1, 2])))
    assert [f.name for f in tiles.spacings(deep)] == ["across"]
    for vary in (
        Vary(param="stock_margin", values=[10, 20]),
        Vary(param="face_diameter", values=[50, 60]),
        Vary(param="eye_diameter", values=[8, 10]),
    ):
        _, laid = tiles.tiled(emoji, {}, TileOf(columns=2, across=vary))
        assert laid.pitch_x is None and tiles.spacings(laid) == [], vary.param
    # Rows alike under columns that differ: up is measured, across is not.
    _, laid = tiles.tiled(
        emoji, {}, TileOf(columns=2, rows=2, across=Vary(param="face_diameter", values=[50, 60]))
    )
    assert [f.name for f in tiles.spacings(laid)] == ["up"]


def test_a_number_given_for_a_parameter_that_is_text_is_its_text():
    assert tiles._as_asked(BADGE, "text", 42) == "42"
    assert tiles._as_asked(BADGE, "depth", 2) == 2 and tiles._as_asked(BADGE, "text", "A") == "A"
