"""The nozzle fitted to a printer (slicer/nozzle.py): its slices take the slicer's machine
and process for its bore, the filaments offered are that machine's, a bore the slicer has
no machine for is refused.
Through the routes, with a fake OrcaSlicer whose Ender-3 comes for 0.4 and 0.6."""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from apothecary import sites
from apothecary.api import app
from apothecary.slicer import service
from apothecary.slicer.profiles import load_part

client = TestClient(app)

WHERE = {"site": "garage", "printer": "printer_1"}
NOZZLE = "/sites/garage/nodes/printer_1/slots/nozzle"


def _box_stl(x: float, y: float, z: float) -> bytes:
    facets = (((0, 0, 0), (x, 0, 0), (x, y, 0)), ((0, 0, z), (0, y, z), (x, y, z)))
    lines = ["solid box"]
    for facet in facets:
        lines += ["facet normal 0 0 0", "outer loop"]
        lines += [f"vertex {a} {b} {c}" for a, b, c in facet]
        lines += ["endloop", "endfacet"]
    return ("\n".join(lines + ["endsolid box"]) + "\n").encode()


@pytest.fixture(autouse=True)
def garage(tmp_path, monkeypatch):
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    sites.store.reset("garage")
    yield sites.store.get("garage")
    sites.store.reset("garage")


@pytest.fixture
def built(monkeypatch):
    real = service.part_target

    def part_target(name, site=None, path=None, variant=None):
        target = real(name, site=site, path=path, variant=variant)
        b = load_part(name).get_bounds().size
        target.stl = lambda log: _box_stl(b.x, b.y, b.z)
        return target

    monkeypatch.setattr(service, "part_target", part_target)


def _task(part: str = "parametric_star") -> dict:
    r = client.post("/slicer/slice", json={"part": part, **WHERE})
    assert r.status_code == 202, r.text
    task = r.json()
    deadline = time.monotonic() + 20
    while task["status"] == "running" and time.monotonic() < deadline:
        time.sleep(0.05)
        task = client.get(f"/slicer/tasks/{task['id']}").json()
    return task


def _slice(part: str = "parametric_star") -> dict:
    """A slice of a part that declares no nozzle of its own, so any bore may print it."""
    task = _task(part)
    assert task["status"] == "succeeded", task["lines"]
    return task["slice"]["record"]


def _setting(record: dict, name: str) -> dict:
    return next(s for s in record["settings"] if s["name"] == name)


def _fit(diameter: float) -> None:
    r = client.put(NOZZLE, json={"filling": {"diameter": diameter}})
    assert r.status_code == 200, r.text


def test_a_slice_takes_the_slicers_machine_for_the_nozzle_fitted(fake_orcaslicer, built):
    # As its part ships it, the printer slices with its profile's own machine and process.
    own = _slice()
    assert _setting(own, "machine profile")["value"] == "Creality Ender-3 0.4 nozzle"
    assert _setting(own, "process profile")["value"] == "0.20mm Standard @Creality Ender3"
    assert "nozzle fitted" not in (_setting(own, "machine profile")["note"] or "")
    said = client.get("/slicer/nozzle", params=WHERE).json()
    assert said["fitted"] == {"fitted": True, "diameter": 0.4, "material": "brass"}
    assert said["profile"] == 0.4 and said["bores"] == [0.4, 0.6]
    assert said["chosen"] is None and said["refused"] is None

    _fit(0.6)
    wide = _slice()
    machine = _setting(wide, "machine profile")
    assert machine["value"] == "Creality Ender-3 0.6 nozzle"
    assert "for the 0.6 mm nozzle fitted to garage's printer_1" in machine["note"]
    assert "the profile's own is for 0.4 mm" in machine["note"]
    assert _setting(wide, "process profile")["value"] == "0.20mm Standard @Creality Ender3 0.6"
    assert _setting(wide, "nozzle_diameter")["value"] in ("0.6", ["0.6"], 0.6)
    said = client.get("/slicer/nozzle", params=WHERE).json()
    assert said["machine"] == "Creality Ender-3 0.6 nozzle"
    assert said["process"] == "0.20mm Standard @Creality Ender3 0.6"
    assert "0.6 mm nozzle fitted" in said["chosen"]

    # Let go, the next slice is the profile's own again.
    assert client.delete(NOZZLE).status_code == 200
    assert _setting(_slice(), "machine profile")["value"] == "Creality Ender-3 0.4 nozzle"


def test_a_bore_the_slicer_has_no_machine_for_is_refused_saying_which_it_has(
    fake_orcaslicer, built
):
    _fit(0.8)
    task = _task()
    assert task["status"] == "failed", task
    said = "\n".join(task["lines"])
    assert "garage's printer_1 has a 0.8 mm nozzle fitted" in said
    assert "it has Creality Ender-3 for 0.4, 0.6 mm" in said
    answer = client.get("/slicer/nozzle", params=WHERE).json()
    assert "no machine 'Creality Ender-3 0.8 nozzle'" in answer["refused"]
    assert answer["machine"] == "Creality Ender-3 0.4 nozzle"  # the profile's, not taken


def test_a_part_drawn_for_another_nozzle_is_refused_naming_the_one_fitted(fake_orcaslicer, built):
    """The calibration cube declares a 0.4 mm nozzle: with a 0.6 fitted it is not sliced."""
    assert _task("calibration_cube")["status"] == "succeeded"
    _fit(0.6)
    task = _task("calibration_cube")
    assert task["status"] == "failed"
    assert (
        "declares a 0.4 mm nozzle; the printer ender3 has 0.6 mm (the one fitted to it)"
        in "\n".join(task["lines"])
    )


def test_the_filaments_offered_are_the_fitted_nozzles_machines(fake_orcaslicer):
    def names() -> list:
        offered = client.get("/slicer/filaments", params=WHERE).json()["choices"]
        return [c["name"] for c in offered]

    assert names() == ["Creality Generic PLA", "Creality Generic PETG"]
    _fit(0.6)
    # The fake's PLA is for the 0.4 machine alone; its PETG for both.
    assert names() == ["Creality Generic PETG"]
    refused = client.post(
        "/slicer/filaments/loaded", json={**WHERE, "filament": "Creality Generic PLA"}
    )
    assert refused.status_code == 422, refused.text
