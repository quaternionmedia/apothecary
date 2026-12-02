"""A printer's parking for the camera (slicer/parking.py): kept in its Print window, said
by GET /slicer/first-layer, taken by every slice made for it after -- its end parked as
OrcaSlicer's machine_end_gcode, and a park every so many layers written into the slice --
and said by the streamer as the job's ``parked`` stage."""

from __future__ import annotations

import re
import time

import pytest
from fastapi.testclient import TestClient

from apothecary import sites
from apothecary.api import app
from apothecary.firmware import devices
from apothecary.slicer import parking, service
from apothecary.slicer.profiles import load_profile

client = TestClient(app)

WHERE = {"site": "garage", "printer": "printer_1"}


@pytest.fixture(autouse=True)
def garage(tmp_path, monkeypatch):
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    sites.store.reset("garage")
    yield sites.store.get("garage")
    sites.store.reset("garage")


@pytest.fixture
def ender():
    return load_profile("ender3")


# A slice as OrcaSlicer writes one, small: its start, five layers of a square, its end, and
# the settings it closes with.
SLICE = "\n".join(
    [
        "G90",
        "M83",
        "G28",
        "G1 Z0.2 F600",
        *(
            line
            for n in range(1, 6)
            for line in (
                ";LAYER_CHANGE",
                f";Z:{n * 0.2:.1f}",
                f"G1 Z{n * 0.2:.1f} F600",
                "G1 X100 Y100 F9000",
                "G1 X120 Y100 E0.8",
                "G1 X120 Y120 E0.8",
            )
        ),
        "M84 X Y E",
        "; retraction_length = 2.5",
        "; retraction_speed = 50",
        "; deretraction_speed = 30",
        "; travel_speed = 200",
        "; printable_height = 250",
        "",
    ]
)


def test_a_slice_is_parked_every_so_many_layers_and_each_park_returns_where_it_left():
    held = parking.Kept(every=2, lift=5.0, hold=1.5)
    text, did = parking.parked(SLICE, held, (5.0, 220.0, False))
    assert did.parks == 2 and did.layers == [3, 5] and did.skipped == []
    lines = text.splitlines()
    start = lines.index(";CAMERA_PARK layer 3: clear of the part for the camera")
    # Left after layer 2's last move, at X120 Y120 Z0.4; the slice's own retraction.
    assert lines[start : start + 11] == [
        ";CAMERA_PARK layer 3: clear of the part for the camera",
        "G1 E-2.50 F3000",
        "G1 Z5.400 F600",
        "G1 X5.000 Y220.000 F12000",
        "M400",
        ";CAMERA_PARKED",
        "G4 P1500",
        "G1 X120.000 Y120.000 F12000",
        "G1 Z0.400 F600",
        "G1 E2.50 F1800",
        ";CAMERA_PARK_END",
    ]
    assert lines[start + 11] == ";LAYER_CHANGE"
    # Nothing of the slice's own is changed: taken out again, the parks leave it as it was.
    parks_out, inside = [], False
    for line in lines:
        if line.startswith(";CAMERA_PARK layer"):
            inside = True
        if not inside:
            parks_out.append(line)
        if line == ";CAMERA_PARK_END":
            inside = False
    assert "\n".join(parks_out) + "\n" == SLICE


def test_a_park_is_never_lifted_past_the_printers_height():
    tall = SLICE.replace("G1 Z0.4 F600", "G1 Z248.0 F600")
    text, did = parking.parked(tall, parking.Kept(every=2, lift=5.0), (5.0, 220.0, False))
    assert "G1 Z250.000 F600" in text and "G1 Z253.000" not in text


def test_a_park_with_absolute_extrusion_is_left_out_and_said():
    text, did = parking.parked(
        SLICE.replace("M83\n", "M82\n", 1), parking.Kept(every=2), (5.0, 220.0, False)
    )
    assert did.parks == 0 and did.skipped == [
        "layer 3: the extrusion is absolute",
        "layer 5: the extrusion is absolute",
    ]
    assert ";CAMERA_PARK" not in text


def test_a_park_where_the_head_is_not_known_is_left_out_and_said():
    """Homed again mid-print (as after a pause): where it stands is the board's to say,
    not the file's, until the next move says it."""
    homed = SLICE.replace(";LAYER_CHANGE\n;Z:0.6", "G28\n;LAYER_CHANGE\n;Z:0.6", 1)
    text, did = parking.parked(homed, parking.Kept(every=2), (5.0, 220.0, False))
    assert did.layers == [5] and did.skipped == ["layer 3: where the head is is not known"]


def test_parked_at_the_end_alone_writes_no_park_into_the_layers():
    text, did = parking.parked(SLICE, parking.Kept(every=0), (5.0, 220.0, False))
    assert text == SLICE and did.parks == 0


def test_the_end_parks_lifted_a_little_over_the_part_and_holds_for_the_camera(ender):
    held = parking.Kept(lift=7.0, hold=2.0)
    applied = parking.applied(ender, "garage", "printer_1", parking.MODULE)
    end = applied.sections["orcaslicer"]["set"]["machine"]["machine_end_gcode"]
    # OrcaSlicer's own placeholders, each closed: a brace left over is written into the
    # G-code as it is (`G1 Z15} F600`).
    assert end["value"].count("{") == end["value"].count("}")
    assert end["value"].splitlines()[0] == (
        "{if max_layer_z < printable_height}G1 Z{z_offset+min(max_layer_z+5, "
        "printable_height)} F600 ; lifted clear of the part{endif}"
    )
    assert end["value"].splitlines()[1:5] == [
        "G1 X5 Y220 F{travel_speed*60} ; parked for the camera",
        "M400 ; there",
        ";CAMERA_PARKED",
        "G4 P3000 ; held for the camera",
    ]
    assert "max_layer_z+5" in end["value"] and "as by default" in end["source"]
    assert (
        end["note"]
        == "parked every 10 layers and at the end, at 5, 220 (the plate's front-left), 5 mm over the part, held 3 s"
    )
    assert "max_layer_z+7" in parking.end_gcode(held, (5.0, 220.0, False))
    # Not at the end: the profile's own end, Creality's.
    parking.keep(ender, "garage", "printer_1", at_end=False)
    kept_end = parking.applied(ender, "garage", "printer_1", parking.MODULE)
    assert "machine_end_gcode" not in kept_end.sections["orcaslicer"]["set"]["machine"]


def test_a_printer_whose_profile_names_no_parking_keeps_none(ender):
    bare = ender.model_copy(update={"start": ender.start.model_copy(update={"modules": ["home"]})})
    assert parking.applied(bare, "garage", "printer_1", parking.MODULE) is bare
    with pytest.raises(parking.Refused, match="names no start piece 'parking'"):
        parking.keep(bare, "garage", "printer_1", every=5)


def _slice(part: str = "calibration_cube") -> dict:
    r = client.post("/slicer/slice", json={"part": part, **WHERE})
    assert r.status_code == 202, r.text
    task = r.json()
    deadline = time.monotonic() + 20
    while task["status"] == "running" and time.monotonic() < deadline:
        time.sleep(0.05)
        task = client.get(f"/slicer/tasks/{task['id']}").json()
    assert task["status"] == "succeeded", task["lines"]
    return task["slice"]["record"]


@pytest.fixture
def built(monkeypatch):
    real = service.part_target

    def part_target(name, site=None, path=None, variant=None):
        target = real(name, site=site, path=path, variant=variant)
        target.stl = lambda log: (
            b"solid box\nfacet normal 0 0 0\nouter loop\nvertex 0 0 0\nvertex 20 0 0\n"
            b"vertex 20 20 0\nendloop\nendfacet\nfacet normal 0 0 0\nouter loop\n"
            b"vertex 0 0 20\nvertex 0 20 20\nvertex 20 20 20\nendloop\nendfacet\nendsolid box\n"
        )
        return target

    monkeypatch.setattr(service, "part_target", part_target)


def test_kept_in_the_print_window_and_taken_by_the_printers_next_slices(
    fake_orcaslicer, built, monkeypatch
):
    monkeypatch.setenv("FAKE_ORCA_LAYERS", "25")
    asked = client.get("/slicer/first-layer", params={"part": "calibration_cube", **WHERE})
    assert asked.status_code == 200, asked.text
    said = asked.json()["parking"]
    assert said["named"] and said["every"] == 10 and said["at_end"] and not said["spot_kept"]
    assert said["choices"] == {"every": [0, 5, 10, 20], "hold": [1.0, 2.0, 3.0, 5.0]}

    record = _slice()
    names = {s["name"]: s for s in record["settings"]}
    assert "machine_end_gcode" in names and "parking" in names
    assert re.search(r"; 2 parks, about \d+(\.\d)? s more$", names["parking"]["note"])
    text = devices._print_file_path(record["file_id"]).read_text(encoding="utf-8")
    assert text.count(";CAMERA_PARKED") == 2

    kept = client.post(
        "/slicer/parking", json={**WHERE, "every": 5, "hold": 1.0, "x": 10, "y": 200}
    )
    assert kept.status_code == 200, kept.text
    assert (
        kept.json()["words"]
        == "parked every 5 layers and at the end, at 10, 200, 5 mm over the part, held 1 s"
    )
    again = devices._print_file_path(_slice()["file_id"]).read_text(encoding="utf-8")
    assert again.count(";CAMERA_PARKED") == 4 and "G1 X10.000 Y200.000" in again
    forgotten = client.post("/slicer/parking", json={**WHERE, "default_spot": True})
    assert forgotten.json()["spot_kept"] is False and forgotten.json()["x"] == 5


@pytest.mark.parametrize(
    "body, said",
    [
        ({"every": 101}, "a whole number 0 to 100"),
        ({"every": -1}, "a whole number 0 to 100"),
        ({"x": 10}, "both x and y"),
        ({"x": 500, "y": 10}, "off the plate"),
        ({"hold": 60}, "hold is 0.5 to 10"),
        ({"lift": 0}, "lift is 1 to 30"),
    ],
)
def test_parking_out_of_its_bounds_is_refused_and_nothing_is_kept(body, said):
    r = client.post("/slicer/parking", json={**WHERE, **body})
    assert r.status_code == 422 and said in r.json()["detail"], r.text
    assert parking.kept("garage", "printer_1") is None


def test_park_here_needs_the_printers_board():
    """Here asks the board pinned at the printer where its nozzle stands, as Fixes' Here
    does: with none pinned, none is asked and nothing is kept."""
    r = client.post("/slicer/parking", json={**WHERE, "here": True})
    assert r.status_code == 422 and "no board is pinned at printer_1" in r.json()["detail"], r.text
    assert parking.kept("garage", "printer_1") is None


def test_the_streamer_and_the_slicer_mark_a_park_alike():
    assert parking.PARKED == devices.PARKED_MARK and parking.PARK_END == devices.PARK_END_MARK
    assert devices.PARKED in {"parked"}
