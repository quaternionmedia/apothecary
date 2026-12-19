"""The site ``chess``: a board of 8 by 8 and the full set on it (apothecary/chess_site.py)."""

from __future__ import annotations

from collections import Counter

from fastapi.testclient import TestClient

from apothecary import api, chess_site, sites
from apothecary.universe import continents_of

client = TestClient(api.app)


def test_the_full_set_stands_on_its_squares_as_a_game_starts():
    site = chess_site.create_chess_site()
    pieces = [c for c in site.children if c.part_ref]
    assert site.name == "Chess" and len(pieces) == 32
    assert Counter(p.part_ref for p in pieces) == {
        "chess_pawn": 16, "chess_rook": 4, "chess_knight": 4, "chess_bishop": 4,
        "chess_queen": 2, "chess_king": 2,
    }  # fmt: skip
    at = {p.name: (p.position.x, p.position.y, p.position.z) for p in pieces}
    top = chess_site.BOARD_TOP
    assert at["white_rook_a1"] == (16, 16, top) and at["white_queen_d1"] == (112, 16, top)
    assert at["white_pawn_e2"] == (144, 48, top) and at["black_king_e8"] == (144, 240, top)
    turned = {p.name for p in pieces if p.turn is not None and p.turn.z == 180}
    assert turned == {p.name for p in pieces if p.name.startswith("black_")}
    board = next(c for c in site.children if c.name == "board")
    assert [c.name for c in board.children] == ["light", "dark"]
    assert board.footprint.max_point.x == 8 * chess_site.SQUARE


def test_the_site_is_registered_valid_and_drawn_by_its_parts():
    assert "chess" in sites.store.names()
    said = client.get("/sites/chess").json()
    assert said["is_valid"] is True
    refs = [c["part_ref"] for c in said["tree"]["children"] if c["part_ref"]]
    assert len(refs) == 32 and set(refs) == {f"chess_{k}" for k in chess_site.PARTS}
    off = chess_site.create_chess_site()
    off.children[1].position.x = -40
    assert [v.kind for v in chess_site.validate_chess(off).violations] == ["off_board"]


def test_the_chess_parts_leave_the_things_shelf_for_the_board_s_continent():
    held = {n: m for n, m, _ in continents_of(sites.store.get("apothecary"))}
    assert sorted(held["site:chess"]) == sorted(
        ["site-chess", *(f"chess_{k}" for k in chess_site.PARTS)]
    )
    assert not any(name.startswith("chess_") for name in held["kind:Things"])
    biggest = max((m for name, m in held.items() if name.startswith("site:")), key=len)
    assert biggest is held["site:garage"]
