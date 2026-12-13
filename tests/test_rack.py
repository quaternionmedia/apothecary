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
    assert held["three"]["allowance"] is None  # never measured on this router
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


def test_a_racked_bit_says_the_allowance_its_router_keeps_for_it():
    """The 6 mm measured on the router (cam/measured.py): its rack row says the
    allowance, and a bit never measured there says none."""
    from apothecary.cam import measured, service
    from apothecary.cam.models import CutFor

    router = CutFor(name="cnc_router", site="garage", path="cnc_router")
    measured.measure(service.cut_into("router_emoji", router), {"face": 59.9})
    six = _keep("six")["six"]["allowance"]
    assert six["value"] == 0.1 and "router_emoji measured" in six["source"]
    assert _keep("three", filling={"diameter": 3})["three"]["allowance"] is None
    # Asked with no machine, or of a printer, a bit has no allowance to say.
    assert client.get("/sites/garage/rack").json()["tools"][0]["allowance"] is None
    printer = client.get("/sites/garage/rack?path=printer_1").json()["tools"]
    assert [t["allowance"] for t in printer] == [None, None]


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


# --- a machine's tool, and what follows from it (apothecary/tooling.py) ----------------


def _follows(answer: dict) -> dict:
    return {line["label"]: line for line in answer["follows"]}


def test_a_router_says_its_end_mill_and_what_follows_from_it():
    said = client.get("/sites/garage/nodes/cnc_router/tool")
    assert said.status_code == 200, said.text
    tool = said.json()
    assert tool["machine"] == "router" and tool["slot"]["id"] == "tool"
    assert tool["filled"] == tool["shipped"] == {"diameter": 6.0, "flutes": 2, "length": 20.0}
    assert tool["proposed"] is None
    assert [f["name"] for f in tool["fields"]] == ["diameter", "flutes", "length"]
    # Each as the Parameters window's control needs it, under the slot's word for it.
    width = tool["fields"][0]
    assert width["param"] == "tool_diameter" and width["field"]["name"] == "tool_diameter"
    assert (width["field"]["type"], width["field"]["max"]) == ("number", 12)
    lines = _follows(tool)
    assert lines["Pass depth"]["value"] == "no deeper than 3 mm a pass"
    assert lines["Feeds"]["value"].startswith("cut 800, plunge 300 mm/min")
    assert lines["Deepest cut"]["value"].startswith("20 mm")
    assert lines["Allowance"]["value"].startswith("none")

    # Asked about a 3 mm in its place: what would follow, and nothing kept.
    asked = client.post(
        "/sites/garage/nodes/cnc_router/tool/follows", json={"filling": {"diameter": 3}}
    )
    assert asked.status_code == 200, asked.text
    would = asked.json()
    assert would["proposed"] == {"diameter": 3.0, "flutes": 2, "length": 20.0}
    assert would["filled"]["diameter"] == 6.0
    assert _follows(would)["Pass depth"]["value"] == "no deeper than 1.5 mm a pass"
    assert _follows(would)["Feeds"]["value"].startswith("cut 400, plunge 150 mm/min")
    assert client.get("/sites/garage/nodes/cnc_router/tool").json()["filled"]["diameter"] == 6.0

    wide = client.post(
        "/sites/garage/nodes/cnc_router/tool/follows", json={"filling": {"diameter": 40}}
    )
    assert wide.status_code == 400 and "tool_diameter" in wide.json()["detail"]


def test_a_printer_says_its_nozzle_and_what_its_slices_take(fake_orcaslicer):
    tool = client.get("/sites/garage/nodes/printer_1/tool").json()
    assert tool["machine"] == "printer" and tool["slot"]["id"] == "nozzle"
    assert tool["filled"] == {"diameter": 0.4, "material": "brass"}
    material = next(f for f in tool["fields"] if f["name"] == "material")
    assert material["field"]["type"] == "enum"
    assert "hardened steel" in [o["value"] for o in material["field"]["options"]]
    lines = _follows(tool)
    assert lines["Slicer's machine"]["value"] == "Creality Ender-3 0.4 nozzle"
    assert lines["Bores the slicer has"]["value"] == "0.4, 0.6 mm"
    assert lines["First-layer offset"]["state"] == "warn"

    would = client.post(
        "/sites/garage/nodes/printer_1/tool/follows", json={"filling": {"diameter": 0.6}}
    ).json()
    assert _follows(would)["Slicer's machine"]["value"] == "Creality Ender-3 0.6 nozzle"
    assert _follows(would)["Process"]["value"] == "0.20mm Standard @Creality Ender3 0.6"
    none = client.post(
        "/sites/garage/nodes/printer_1/tool/follows", json={"filling": {"diameter": 0.8}}
    ).json()
    refused = _follows(none)["Slices"]
    assert refused["state"] == "refused"
    assert "would have a 0.8 mm nozzle fitted" in refused["source"]


def test_a_piece_that_is_no_machine_has_no_tool():
    r = client.get("/sites/garage/nodes/router_coupon/tool")
    assert r.status_code == 400 and "no machine with a tool of its own" in r.json()["detail"]
    assert client.get("/sites/garage/nodes/nowhere/tool").status_code == 404
