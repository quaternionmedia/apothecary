"""A site's rack (apothecary/rack.py): bits and nozzles kept beside its machines, each
what fills one slot of one part, checked as the part checks it, with a photograph where
one was taken. Through the routes, with a state folder of the test's own."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from apothecary import sites
from apothecary.api import app
from apothecary.state_folder import state_dir

client = TestClient(app)

ROUTER = "anolex_4060_evo_ultra_2"
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 32


@pytest.fixture(autouse=True)
def garage(tmp_path, monkeypatch):
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    sites.store.reset("garage")
    yield sites.store.get("garage")
    sites.store.reset("garage")


def _keep(tool_id: str, **body) -> dict:
    asked = {"name": tool_id, "part": ROUTER, "slot": "tool", "filling": {}, **body}
    r = client.put(f"/sites/garage/rack/{tool_id}?path=cnc_router", json=asked)
    assert r.status_code == 200, r.text
    return {t["id"]: t for t in r.json()["tools"]}


def test_a_bit_is_kept_on_the_rack_whole_and_said_as_the_machine_takes_it():
    assert client.get("/sites/garage/rack").json()["tools"] == []
    held = _keep("three", name="3 mm single flute", filling={"diameter": 3, "flutes": 1})
    # What was not said is as the part ships it: the rack holds the whole of a tool.
    assert held["three"]["filling"] == {"diameter": 3.0, "flutes": 1, "length": 20.0}
    assert held["three"]["takes"] is True and held["three"]["fitted"] is False
    held = _keep("six", name="6 mm two flute", note="the one it came with")
    assert held["six"]["fitted"] is True and held["six"]["note"] == "the one it came with"
    assert list(held) == ["three", "six"]

    # Fitted to the router, the rack says which is in it.
    fit = client.put(
        "/sites/garage/nodes/cnc_router/slots/tool",
        json={"filling": held["three"]["filling"]},
    )
    assert fit.status_code == 200, fit.text
    now = {
        t["id"]: t["fitted"]
        for t in client.get("/sites/garage/rack?path=cnc_router").json()["tools"]
    }
    assert now == {"three": True, "six": False}
    # A printer takes no end mill: listed, and not its to fit.
    printer = client.get("/sites/garage/rack?path=printer_1").json()["tools"]
    assert [(t["takes"], t["fitted"]) for t in printer] == [(False, False), (False, False)]

    # Kept again under its id it is replaced, in place.
    held = _keep("three", name="3 mm, new", filling={"diameter": 3, "flutes": 2})
    assert list(held) == ["three", "six"] and held["three"]["name"] == "3 mm, new"
    assert client.delete("/sites/garage/rack/three").status_code == 200
    assert client.delete("/sites/garage/rack/three").status_code == 404


def test_a_nozzle_is_kept_on_the_same_rack():
    r = client.put(
        "/sites/garage/rack/hard-06?path=printer_1",
        json={
            "name": "Hardened 0.6",
            "part": "ender3",
            "slot": "nozzle",
            "filling": {"diameter": 0.6, "material": "hardened steel"},
        },
    )
    assert r.status_code == 200, r.text
    (tool,) = r.json()["tools"]
    assert tool["filling"] == {"diameter": 0.6, "material": "hardened steel"}
    assert tool["takes"] is True and tool["fitted"] is False


@pytest.mark.parametrize(
    "tool_id, body, said",
    [
        ("Three", {}, "lower-case letters"),
        ("wide", {"filling": {"diameter": 40}}, "tool_diameter"),
        (
            "odd",
            {"filling": {"colour": "red"}},
            "End mill takes diameter, flutes, length, not colour",
        ),
        ("laser", {"slot": "laser"}, "has no laser to fit"),
        ("plate", {"slot": "touch_plate"}, "has no numbers of its own"),
        ("ghost", {"part": "no_such_part"}, "no part named"),
    ],
)
def test_what_is_no_tool_is_refused_in_the_slots_own_words(tool_id, body, said):
    asked = {"name": "x", "part": ROUTER, "slot": "tool", "filling": {}, **body}
    r = client.put(f"/sites/garage/rack/{tool_id}", json=asked)
    assert r.status_code == 400, r.text
    assert said in r.json()["detail"]
    assert client.get("/sites/garage/rack").json()["tools"] == []


def test_a_tool_has_a_photograph_where_one_was_taken():
    _keep("six")
    url = "/sites/garage/rack/six/photo"
    assert client.get(url).status_code == 404
    refused = client.put(url, content=b"GIF89a", headers={"Content-Type": "image/gif"})
    assert refused.status_code == 400 and "image/jpeg" in refused.json()["detail"]
    assert client.put(url, content=b"", headers={"Content-Type": "image/png"}).status_code == 400
    none = client.put(
        "/sites/garage/rack/none/photo", content=PNG, headers={"Content-Type": "image/png"}
    )
    assert none.status_code == 404

    kept = client.put(url, content=PNG, headers={"Content-Type": "image/png"})
    assert kept.status_code == 200, kept.text
    (tool,) = kept.json()["tools"]
    assert tool["photo"] == "image/png" and tool["photo_url"] == url
    served = client.get(url)
    assert served.content == PNG and served.headers["content-type"] == "image/png"
    assert (state_dir() / "rack" / "garage" / "six.png").is_file()

    # Its numbers kept again, the photograph stays; another replaces it, type and all.
    assert _keep("six", note="resharpened")["six"]["photo"] == "image/png"
    jpeg = b"\xff\xd8\xff" + b"\0" * 16
    client.put(url, content=jpeg, headers={"Content-Type": "image/jpeg"})
    assert client.get(url).content == jpeg
    assert not (state_dir() / "rack" / "garage" / "six.png").exists()

    assert client.delete(url).status_code == 200
    assert client.get(url).status_code == 404
    client.put(url, content=PNG, headers={"Content-Type": "image/png"})
    client.delete("/sites/garage/rack/six")
    assert not (state_dir() / "rack" / "garage" / "six.png").exists()
