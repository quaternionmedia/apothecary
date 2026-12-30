"""What a wing and a frame come to (``flight/metrics/1``), and the ``flight`` commands."""

from __future__ import annotations

import doctest
import json
import math

import pytest
from click.testing import CliRunner

from apothecary.cli import cli
from apothecary.projects.flight_metrics import SCHEMA, FlightMetrics, metrics_of, render_markdown
from apothecary.projects.parts.skeleton import ROOT


def run(*args):
    return CliRunner().invoke(cli, ["flight", *args])


def test_a_straight_wing_is_its_span_by_its_chord():
    at = metrics_of("airfoil_wing", {"root_chord": 100, "tip_chord": 100, "span": 500}).flat()
    assert at["planform.span"] == 1000
    assert at["planform.area"] == pytest.approx(1000)
    assert at["planform.aspect_ratio"] == pytest.approx(10)
    assert at["planform.mean_chord"] == pytest.approx(100)
    assert at["section.designation"] == "NACA 2412"
    assert at["section.thickness_root"] == pytest.approx(12)


def test_a_tapered_wings_mean_chord_leans_to_its_root():
    at = metrics_of("airfoil_wing", {"root_chord": 200, "tip_chord": 100, "spar": 0}).flat()
    assert at["planform.mean_chord"] == pytest.approx(155.5556, abs=1e-3)  # 2/3 of 200, 1.75/1.5 of it
    assert at["planform.taper"] == 0.5


@pytest.mark.parametrize("params", [{"spar": 0}, {}], ids=["solid", "bored"])
def test_the_volume_is_the_renders(tmp_path, params):
    from apothecary.meshes import read_mesh
    from apothecary.projects.parts.airfoil_wing import DEFAULT
    from apothecary.projects.parts.stl_renderer import get_renderer, render_part

    if not get_renderer().is_available:
        pytest.skip("OpenSCAD not installed")
    params = {**params, "sections": 9, "points": 16}
    done = render_part(DEFAULT, tmp_path / "w.stl", params=params, timeout=120)
    assert done.success, done.stderr
    six = 0.0
    for a, b, c in read_mesh(done.stl_path):
        six += a[0] * (b[1] * c[2] - b[2] * c[1])
        six += a[1] * (b[2] * c[0] - b[0] * c[2])
        six += a[2] * (b[0] * c[1] - b[1] * c[0])
    both = 2 * six / 6 / 1000
    assert metrics_of("airfoil_wing", params).flat()["planform.volume"] == pytest.approx(both, rel=2e-3)


def test_a_frames_propellers_clear_one_another():
    four = metrics_of("multirotor_frame").flat()
    assert four["layout.motor_spacing"] == pytest.approx(400 / math.sqrt(2))
    assert four["layout.largest_propeller"] == pytest.approx(400 / math.sqrt(2) - 10)
    six = metrics_of("multirotor_frame", {"arms": 6, "wheelbase": 550, "plate": 130}).flat()
    assert six["layout.motor_spacing"] == pytest.approx(275)  # a hexagon's side is its radius


def test_an_arms_section_is_what_the_solid_is_made_of():
    """The area and the second moment, summed over the section a tenth of a mm at a time."""
    a, w, step = 15.0, 2.0, 0.1
    n = round(a / step)
    centres = [(i + 0.5) * step for i in range(n)]
    for arm in ("tube", "ibeam"):

        def solid(y, z, arm=arm):
            if z < w or z > a - w:
                return True
            return (y < w or y > a - w) if arm == "tube" else abs(y - a / 2) < w / 2

        inside = [z for y in centres for z in centres if solid(y, z)]
        at = metrics_of("multirotor_frame", {"arm": arm}).flat()
        assert at["arm.section_area"] == pytest.approx(len(inside) * step**2, rel=0.01)
        moment = sum((z - a / 2) ** 2 for z in inside) * step**2
        assert at["arm.second_moment"] == pytest.approx(moment, rel=0.01)


def test_the_document_reads_back_and_its_view_says_each_figure():
    doc = metrics_of("multirotor_frame", {"arm": "ibeam"})
    said = doc.model_dump_json(by_alias=True)
    assert json.loads(said)["schema"] == SCHEMA
    assert FlightMetrics.model_validate_json(said).flat() == doc.flat()
    text = render_markdown(doc)
    assert "At `arm=ibeam`" in text
    assert all(f"`{key}`" in text for key in doc.flat())


def test_the_command_takes_a_preset_and_a_value_over_it():
    said = run("metrics", "multirotor_frame@quad_250", "-p", "wheelbase=260", "--format", "json")
    assert said.exit_code == 0, said.output
    doc = json.loads(said.output)
    assert doc["params"]["wheelbase"] == 260 and doc["params"]["arm_size"] == 10
    assert "largest propeller: 273 mm" in run("metrics", "multirotor_frame").output


@pytest.mark.parametrize(
    "args, says",
    [
        (["fifel"], "is none of"),
        (["airfoil_wing.spar"], "is none of"),
        (["airfoil_wing@nosuch"], "no preset"),
        (["airfoil_wing", "-p", "spar"], "name=value"),
        (["airfoil_wing", "-p", "chrod=3"], "unknown parameter"),
        (["airfoil_wing", "-p", "spar=30"], "leaves less than"),
    ],
)
def test_the_command_refuses_in_words(args, says):
    said = run("metrics", *args)
    assert said.exit_code == 1 and says in said.output


def test_a_sections_ordinates_are_a_file_airfoil_programs_read():
    lines = run("section", "2412", "--points", "10").output.splitlines()
    assert lines[0] == "NACA 2412" and len(lines) == 22
    assert [float(v) for v in lines[11].split()] == [0, 0]
    closed = run("section", "2412", "--points", "10", "--closed", "--chord", "100").output.splitlines()
    assert len(closed) == 22 and closed[1] == closed[-1]
    assert float(closed[1].split()[0]) == pytest.approx(100)
    refused = run("section", "20")
    assert refused.exit_code == 1 and "four digits" in refused.output


def test_the_pages_worked_numbers_are_what_the_code_says():
    ran = doctest.testfile(
        str(ROOT / "docs" / "flight.md"),
        module_relative=False,
        optionflags=doctest.ELLIPSIS,
        encoding="utf-8",
    )
    assert ran.failed == 0 and ran.attempted > 20
