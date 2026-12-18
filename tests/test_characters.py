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
    assert rocket["characters"][0] == {"character": "🚀", "name": "rocket"}
    grin = [c["name"] for c in found(characters.EMOJI, "grinning")["characters"]]
    assert grin[0] == "grinning face" and all("grinning" in name for name in grin)
    both = [c["name"] for c in found(characters.EMOJI, "face cat")["characters"]]
    assert both and all("face" in name and "cat" in name for name in both)
    assert found(characters.EMOJI, "no such thing at all") == {
        "font": "Noto Emoji",
        "query": "no such thing at all",
        "count": 0,
        "start": 0,
        "characters": [],
    }


def test_an_emoji_pasted_finds_itself():
    assert found(characters.EMOJI, " 🚀 ")["characters"] == [{"character": "🚀", "name": "rocket"}]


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
