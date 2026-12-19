"""What a part composed in the page can be, and a part that is a set of items
(``BasePart.composing``, ``BasePart.set_of``, ``apothecary/routes/part_composing.py``):
the answers the Badge and Set windows read, each held to what the part itself computes."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from apothecary import api
from apothecary.projects.parts import badge, badge_set
from apothecary.projects.parts.params import params_spec

client = TestClient(api.app)


def asked(route: str, **values) -> dict:
    answer = client.get(route, params={"params": json.dumps(values)} if values else None)
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_a_badge_says_what_it_can_be_from_its_own_declarations():
    """Each kind with the fields the part says apply to it, each face with its emoji,
    each size with the numbers `sized` gives, the fonts, and the word's refusal on the
    router in the words `cuts` raises."""
    said = asked("/parts/badge/composing")["composing"]
    assert [kind["name"] for kind in said["kinds"]] == ["face", "emoji", "word"]
    for kind in said["kinds"]:
        assert set(kind["fields"]) == badge.DEFAULT.applies({"kind": kind["name"]})
        assert kind["cut"] is (kind["name"] != "word")
        assert kind["shown"] == list(badge.LED_WITH[kind["name"]])
        assert set(kind["shown"]) <= set(kind["fields"])
    with pytest.raises(badge.Refused) as refused:
        badge.DEFAULT.cuts({"kind": "word"})
    (word,) = [kind for kind in said["kinds"] if kind["name"] == "word"]
    assert word["not_cut"] == str(refused.value)
    assert [(face["name"], face["emoji"]) for face in said["faces"]] == list(badge.FACES.items())
    assert [size["name"] for size in said["sizes"]] == list(badge.SIZES)
    for size in said["sizes"]:
        numbers = {name: value for name, value in size.items() if name != "name"}
        assert numbers == badge.sized(badge.SIZES[size["name"]])
    assert said["fonts"] == list(badge.FONTS) and said["sized_for"] == "face"
    known = {field.name for field in params_spec(badge.DEFAULT).fields}
    assert {name for kind in said["kinds"] for name in kind["fields"]} <= known


def test_a_part_composed_nowhere_and_a_part_that_is_no_set_answer_null():
    assert asked("/parts/dust_port/composing") == {"part": "dust_port", "composing": None}
    assert asked("/parts/dust_port/set")["set"] is None
    assert asked("/parts/badge/set")["set"] is None
    assert not badge.DEFAULT.is_a_set and badge_set.DEFAULT.is_a_set


def test_a_batch_says_where_each_badge_stands_as_the_set_itself_computes():
    """Each badge's box is its plate's where the set stands it, in the set's frame, and
    the set's box is its bounds."""
    values = {"made": "batch", "badges": [{"kind": "emoji", "diameter": 30}] * 3, "gap": 4}
    said = asked("/parts/badge_set/set", **values)["set"]
    assert (said["field"], said["item"], said["pairs"]) == ("badges", "badge", [])
    assert [item["min"] for item in said["items"]] == [[0, 0], [34, 0], [68, 0]]
    assert [item["max"] for item in said["items"]] == [[30, 30], [64, 30], [98, 30]]
    made = badge_set.made_of(badge_set.Params(**values))
    assert [tuple(item["middle"]) for item in said["items"]] == made.stands()
    top = badge_set.DEFAULT.get_bounds(values).max_point
    assert said["box"] == [top.x, top.y]
    assert said["layout"] == ["made", "lay", "columns", "rows", "emoji", "fill", "gap"]
    assert said["new"]["kind"] == "emoji" and said["most"] == 24


def test_a_badge_moved_and_turned_stands_where_it_was_moved_to():
    """A move is the item's `at`: its box moves by it, and its own `at` and `turn` are
    answered as they were given."""
    still = asked("/parts/badge_set/set", made="batch")["set"]["items"]
    badges = [None, {**still[1]["given"], "at": [0, 7], "turn": 30}]
    moved = asked("/parts/badge_set/set", made="batch", badges=badges)["set"]["items"]
    assert (moved[1]["at"], moved[1]["turn"]) == ([0, 7], 30)
    assert moved[1]["middle"][1] == pytest.approx(still[1]["middle"][1] + 7)
    assert moved[0]["middle"] == still[0]["middle"]
    assert [item["label"] for item in moved] == ["😀", "🤖", "🚀"]


def test_a_joined_piece_says_the_pairs_its_tabs_join():
    said = asked("/parts/badge_set/set", made="joined")["set"]
    assert said["pairs"] == [[0, 1], [1, 2]]
    assert said["layout"] == [
        "made", "lay", "columns", "rows", "emoji", "fill", "gap", "join", "hold",
    ]  # fmt: skip
    named = asked("/parts/badge_set/set", made="joined", pairs="1-3")["set"]
    assert named["pairs"] == [[0, 2]]
    grid = asked("/parts/badge_set/set", made="joined", lay="grid")["set"]
    assert "columns" in grid["layout"]
    overlap = asked("/parts/badge_set/set", made="joined", join="overlap")["set"]
    assert overlap["pairs"] == [] and "gap" not in overlap["layout"]


def test_one_plate_s_marks_are_the_set_and_each_kind_has_a_mark_s_fields():
    """One plate's items are its marks, each in the room it takes on the plate, and what
    a mark can be has a mark's own fields: its size, not a badge's diameter."""
    said = asked("/parts/badge_set/set", made="plate")["set"]
    assert (said["field"], said["item"]) == ("marks", "mark")
    assert [item["label"] for item in said["items"]] == ["🚀", "GO", "😀"]
    assert said["box"] == [160, 50]
    for item in said["items"]:
        assert 0 <= item["min"][0] < item["max"][0] <= 160
    fields = {kind["name"]: kind["fields"] for kind in said["composing"]["kinds"]}
    assert fields == {
        "face": ["face", "size", "stroke"],
        "emoji": ["emoji", "size"],
        "word": ["text", "font", "size"],
        "path": ["d", "size"],
    }
    assert said["composing"]["sizes"] == []
    served = {field["name"] for field in said["fields"]}
    assert {name for names in fields.values() for name in names} <= served
    assert "kind" not in served


def test_a_badge_of_a_set_has_the_badge_s_fields_less_what_the_set_cuts_it_with():
    said = asked("/parts/badge_set/set", made="batch")["set"]
    for kind in said["composing"]["kinds"]:
        assert not set(kind["fields"]) & set(badge.OF_A_CUT)
        assert kind["shown"] == [name for name in kind["fields"] if name != "kind"]
        assert said["composing"]["of_a_set"] is True
        assert set(kind["fields"]) <= {field["name"] for field in said["fields"]}
    assert {"at", "turn"} <= {field["name"] for field in said["fields"]}


def test_values_the_part_refuses_are_refused_in_words():
    assert client.get("/parts/badge_set/set", params={"params": "["}).status_code == 400
    assert client.get("/parts/badge_set/set", params={"params": "[]"}).status_code == 400
    refused = client.get("/parts/badge_set/set", params={"params": '{"made": "welded"}'})
    assert refused.status_code == 422 and "made" in refused.json()["detail"]
    pairs = client.get(
        "/parts/badge_set/set", params={"params": '{"made": "joined", "pairs": "1-9"}'}
    )
    assert pairs.status_code == 422 and "joins two different badges" in pairs.json()["detail"]


def test_a_field_that_picks_a_character_says_which_font_it_is_picked_from():
    """The badge's emoji is one character of the emoji font, and its word takes the
    font its `font` names: `picks` on each, for the badge and for a set's marks, and on
    no other field. One plate's path picks an SVG file's paths."""
    picks = {f.name: f.picks for f in params_spec(badge.DEFAULT).fields if f.picks}
    assert picks == {"emoji": "Noto Emoji", "text": "@font"}
    for made, more in (("plate", {"d": "svg"}), ("batch", {})):
        fields = asked("/parts/badge_set/set", made=made)["set"]["fields"]
        assert {f["name"]: f["picks"] for f in fields if f["picks"]} == {**picks, **more}
    fonts = [font["name"] for font in client.get("/characters").json()["fonts"]]
    assert picks["emoji"] in fonts and badge.Params().font in fonts


def test_the_set_window_applies_to_a_set_and_the_badge_window_to_a_set_of_badges():
    """`badge_set` is tagged `badge`, so the Badge window composes its chosen item, and
    it is a set, so the Set window applies. The single badge is no set, in words."""
    from apothecary.routes.menu import _windows_seen

    on_the_set = _windows_seen("apothecary", "badge_set")
    assert on_the_set["set"].ok and on_the_set["badge"].ok
    on_the_badge = _windows_seen("apothecary", "badge")
    assert on_the_badge["badge"].ok and not on_the_badge["set"].ok
    assert on_the_badge["set"].why == (
        "badge is no set: the Set window composes a part that is a set of items"
    )
    assert not _windows_seen("apothecary", None)["set"].ok
