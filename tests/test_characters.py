"""A font's characters, each with its name, and those a query finds
(``apothecary/characters.py``, ``GET /characters``)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from apothecary import api, characters, emoji_outline
from apothecary.badges.words import FONTS

client = TestClient(api.app)


def found(font: str, q: str = "", **more) -> dict:
    answer = client.get("/characters", params={"font": font, "q": q, **more})
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_the_fonts_are_the_emoji_s_and_each_a_word_is_drawn_in():
    fonts = client.get("/characters").json()["fonts"]
    assert [font["name"] for font in fonts] == [characters.EMOJI, *FONTS]
    assert fonts[0] == {
        "name": "Noto Emoji",
        "draws": "emoji",
        "count": len(emoji_outline.every()),
    }
    assert all(font["draws"] == "letters" and font["count"] > 90 for font in fonts[1:])


def test_no_query_lists_every_character_in_the_font_s_order_a_page_at_a_time():
    every = found(characters.EMOJI)
    assert [c["character"] for c in every["characters"]] == emoji_outline.every()
    assert every["count"] == len(emoji_outline.every())
    page = found(characters.EMOJI, limit=8, start=16)
    assert [c["character"] for c in page["characters"]] == emoji_outline.every()[16:24]
    assert page["count"] == every["count"] and page["start"] == 16


def test_a_name_s_words_find_its_emoji_the_name_that_begins_with_them_first():
    rocket = found(characters.EMOJI, "rocket", limit=8)
    assert rocket["characters"][0] == {"character": "🚀", "name": "rocket", "category": "travel"}
    grin = [c["name"] for c in found(characters.EMOJI, "grinning")["characters"]]
    assert grin[0] == "grinning face" and all("grinning" in name for name in grin)
    both = [c["name"] for c in found(characters.EMOJI, "face cat")["characters"]]
    assert both and all("face" in name and "cat" in name for name in both)
    none = found(characters.EMOJI, "no such thing at all")
    assert none.pop("categories") == characters.categories(characters.EMOJI)
    assert none == {
        "font": "Noto Emoji",
        "query": "no such thing at all",
        "category": "",
        "count": 0,
        "start": 0,
        "characters": [],
    }


def test_an_emoji_pasted_finds_itself():
    assert found(characters.EMOJI, " 🚀 ")["characters"] == [
        {"character": "🚀", "name": "rocket", "category": "travel"}
    ]


def test_a_word_s_font_lists_what_it_draws_and_not_an_emoji():
    sans = [c["character"] for c in found("Liberation Sans")["characters"]]
    assert {"A", "z", "7", "é", "&"} <= set(sans) and "🚀" not in sans and " " not in sans
    assert found("Liberation Sans", "latin capital letter a", limit=1)["characters"] == [
        {"character": "A", "name": "latin capital letter a"}
    ]
    assert found("Liberation Sans", "🚀")["count"] == 0


def test_a_font_that_is_none_of_them_is_refused_naming_those_there_are():
    refused = client.get("/characters", params={"font": "Comic Sans"})
    assert refused.status_code == 404 and "Noto Emoji" in refused.json()["detail"]


@pytest.mark.parametrize(
    "query, name, better_than",
    [
        ("rocket", "rocket", "rocket ship of sorts"),
        ("face", "face with tears of joy", "grinning face"),
        ("cat", "cat face", "grinning cat face with smiling eyes"),
    ],
)
def test_matches_is_the_one_place_a_query_is_read(query, name, better_than):
    """The seam fuzzy search replaces: less is better, None is no match, and `found`
    orders by nothing else."""
    assert characters.matches(query, name) < characters.matches(query, better_than)
    assert characters.matches(query, "umbrella") is None
    assert characters.matches("", name) == 0


def test_found_orders_by_what_matches_scores(monkeypatch):
    monkeypatch.setattr(
        characters, "matches", lambda query, name: -len(name) if "moon" in name else None
    )
    names = [c["name"] for c in characters.found(characters.EMOJI, "anything")["characters"]]
    assert names and names == sorted(names, key=lambda name: -len(name))
    assert all("moon" in name for name in names)


def test_the_emoji_are_listed_a_category_at_a_time_and_every_one_has_one():
    """Each emoji's category from its name, or where it stands; every emoji in one, and a
    word's font has none."""
    kinds = characters.categories(characters.EMOJI)
    assert [k["name"] for k in kinds] == [
        "faces", "people", "nature", "food", "travel", "activities", "objects", "symbols",
    ]  # fmt: skip
    assert sum(k["count"] for k in kinds) == len(characters.characters(characters.EMOJI))
    assert all(k["count"] > 0 for k in kinds)
    said = {e: characters.category_of(e) for e in "😀👍🐙🍕☕🚀🎉🔒❤"}
    assert said == {
        "😀": "faces", "👍": "people", "🐙": "nature", "🍕": "food", "☕": "food",
        "🚀": "travel", "🎉": "activities", "🔒": "objects", "❤": "symbols",
    }  # fmt: skip
    food = found(characters.EMOJI, "", limit=10, category="food")
    assert food["count"] == kinds[3]["count"] and len(food["characters"]) == 10
    assert all(c["category"] == "food" for c in food["characters"])
    assert characters.categories("Liberation Sans") == []
    with pytest.raises(ValueError, match="'drinks' is no category of Noto Emoji"):
        characters.found(characters.EMOJI, category="drinks")
    assert client.get("/characters", params={"font": characters.EMOJI, "category": "drinks"}).status_code == 404


def test_the_emoji_taken_and_the_favourites_are_kept_in_the_state_folder(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from apothecary import api

    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    client = TestClient(api.app)
    assert client.get("/characters/kept").json() == {"recent": [], "favourites": []}
    for emoji in "😀🚀😀":
        client.post("/characters/kept/took", json={"character": emoji})
    assert client.get("/characters/kept").json()["recent"] == ["😀", "🚀"]
    client.put("/characters/kept/favourites", json={"character": "🐙"})
    client.put("/characters/kept/favourites", json={"character": "⭐"})
    client.put("/characters/kept/favourites", json={"character": "🐙", "on": False})
    assert client.get("/characters/kept").json()["favourites"] == ["⭐"]
    assert (tmp_path / "state" / "characters.json").exists()
    page = client.get("/characters", params={"font": characters.EMOJI, "category": "recent"})
    assert [c["character"] for c in page.json()["characters"]] == ["😀", "🚀"]
    for i in range(characters.RECENT + 5):
        characters.took(chr(0x1F600 + i))
    assert len(characters.kept()["recent"]) == characters.RECENT
    assert client.post("/characters/kept/took", json={"character": "a b"}).status_code == 400
