"""The site ``badges``: one badge_set, its grid kept as its numbers (apothecary/badges_site.py)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from apothecary import api, sites
from apothecary.hierarchy import find_node_by_path
from apothecary.universe import continents_of

client = TestClient(api.app)


@pytest.fixture
def badges(tmp_path, monkeypatch):
    """The site built again over a state folder of its own."""
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    sites.store._sites.pop("badges", None)
    yield "badges"
    sites.store._sites.pop("badges", None)


def test_the_site_holds_one_set_drawn_as_one_piece_and_its_cells_are_none(badges):
    """The set is the site's one piece: its badges are its cells, not pieces of their
    own, so no list holds a row for each and none is drawn twice."""
    assert "badges" in sites.store.names()
    tree = client.get("/sites/badges").json()["tree"]
    assert tree["name"] == "Badges"
    assert [(c["name"], c["part_ref"], c["children"]) for c in tree["children"]] == [
        ("set", "badge_set", [])
    ]
    assert client.get("/sites/badges").json()["is_valid"] is True


def test_the_grid_is_kept_as_the_set_s_numbers_and_the_set_stands_at_them(badges):
    """⇩ Keep here keeps the grid as any piece's numbers: the set's footprint grows to
    a grid of 4 by 2, and the set answers eight cells at them."""
    kept = client.put(
        "/sites/badges/nodes/set/built", json={"params": {"columns": 4, "rows": 2}}
    )
    assert kept.status_code == 200, kept.text
    node = find_node_by_path(sites.store.get("badges"), "set")
    assert node.params == {"columns": 4, "rows": 2}
    size = node.footprint.max_point
    assert (size.x, size.y) == (4 * 30 + 3 * 4, 2 * 30 + 4)
    sites.store._sites.pop("badges", None)
    again = find_node_by_path(sites.store.get("badges"), "set")
    assert again.params == {"columns": 4, "rows": 2}
    from apothecary.projects.parts.badge_set import DEFAULT

    assert len(DEFAULT.set_of(again.params)["items"]) == 8
    refused = client.put("/sites/badges/nodes/set/built", json={"params": {"rows": 9, "columns": 9}})
    assert refused.status_code == 400 and "a set holds 24 at most" in refused.json()["detail"]


def test_the_universe_holds_the_set_on_the_site_s_continent_and_off_the_things_shelf():
    held = {name: members for name, members, _capital in continents_of(sites.store.get("apothecary"))}
    assert sorted(held["site:badges"]) == ["badge_set", "site-badges"]
    assert "badge_set" not in held["kind:Things"]
    # The garage still holds the most, so the universe still opens on it.
    biggest = max((m for name, m in held.items() if name.startswith("site:")), key=len)
    assert biggest is held["site:garage"]
