"""Layout verification for the garage-workbench worked example (not ratified API).

"Verifiable" here means checked in code with apothecary.models.bounds.BoundingBox3D,
not eyeballed from a rendered .scad file: every printer Structure must sit exactly
on the bench's top surface, stay within the bench's footprint, and not overlap
its neighbors.
"""

import itertools

import pytest

from apothecary.example_hierarchy import (
    BENCH_DEPTH,
    BENCH_MOUNTED_STRUCTURES,
    BENCH_TOP_Z,
    BENCH_WIDTH,
    create_example_site,
    validate_garage_layout,
)
from apothecary.hierarchy import Site, Structure, Substructure
from apothecary.models.bounds import BoundingBox3D
from apothecary.models.vectors import Vector3D
from apothecary.primitives import Cube


def _printer_structures(site):
    return [s for s in site.children if s.name in BENCH_MOUNTED_STRUCTURES]


def test_site_has_the_bench_printer_and_the_expanded_garage_systems():
    """One printer: printer_1, which the real board is pinned to, at the bench's left
    end, the bench's middle clear."""
    site = create_example_site()
    names = {s.name for s in site.children}
    assert {"workbench", "printer_1"} <= names
    assert not {"printer_2", "printer_3"} & names
    assert {
        "garage_building",
        "lighting",
        "hvac",
        "electrical",
        "fluids",
        "storage_shelving",
        "cnc_stand",
        "cnc_router",
    } <= names


def test_every_printer_sits_exactly_on_the_bench_top_surface():
    site = create_example_site()
    for printer in _printer_structures(site):
        bounds = printer.world_bounds()
        assert bounds is not None, f"{printer.name} has no footprint set"
        assert bounds.min_point.z == BENCH_TOP_Z


def test_every_printer_footprint_is_contained_within_the_bench_top():
    site = create_example_site()
    for printer in _printer_structures(site):
        bounds = printer.world_bounds()
        assert 0 <= bounds.min_point.x and bounds.max_point.x <= BENCH_WIDTH, (
            f"{printer.name} overhangs the bench in X: {bounds.min_point.x}..{bounds.max_point.x} "
            f"vs bench width {BENCH_WIDTH}"
        )
        assert 0 <= bounds.min_point.y and bounds.max_point.y <= BENCH_DEPTH, (
            f"{printer.name} overhangs the bench in Y: {bounds.min_point.y}..{bounds.max_point.y} "
            f"vs bench depth {BENCH_DEPTH}"
        )


def test_no_two_printers_overlap():
    site = create_example_site()
    printers = _printer_structures(site)
    for a, b in itertools.combinations(printers, 2):
        bounds_a, bounds_b = a.world_bounds(), b.world_bounds()
        assert not bounds_a.intersects(bounds_b), f"{a.name} and {b.name} overlap"


def test_bench_and_printers_render_with_expected_systems():
    site = create_example_site()
    rendered = site.render()
    assert "Structure: workbench (Steel frame, pine top)" in rendered
    assert "Substructure: frame_system" in rendered
    assert "Substructure: gantry_system" in rendered
    assert "Structure: printer_1 (Aluminum extrusion + PETG)" in rendered
    assert rendered.count("Feature: leg_") == 4
    assert "Feature: cable_pass_through" in rendered
    assert rendered.count("Feature: left_post") == 1
    assert rendered.count("Feature: right_post") == 1
    assert rendered.count("Feature: gantry_bar") == 1


def test_garage_shell_fixtures_storage_and_cnc_router_render():
    site = create_example_site()
    rendered = site.render()
    assert "Structure: garage_building (Wood-framed, steel siding)" in rendered
    for wall in ("north_wall", "south_wall", "west_wall", "east_wall"):
        assert f"Substructure: {wall}" in rendered
    assert "Feature: door_opening" in rendered
    assert "Feature: window_opening" in rendered

    for fixture, output in (
        ("lighting", "light_output"),
        ("hvac", "vent_output"),
        ("electrical", "outlet_output"),
        ("fluids", "spigot_output"),
    ):
        assert f"Structure: {fixture}" in rendered
        assert f"Feature: {output}" in rendered

    assert "Structure: storage_shelving (Powder-coated steel)" in rendered
    assert rendered.count("Feature: shelf_") == 3

    assert "Structure: cnc_router" in rendered
    assert "Feature: cable_pass_through" in rendered  # unaffected by the additions above


def test_the_cnc_router_is_idle_on_its_stand_with_its_working_area():
    """The router sits on its stand's top as printer_1 sits on the bench's, its
    working area its build volume, its controller in the control box the board a
    port is pinned to, and its gantry built as the printer's is: the legs and the
    cross beam, the Z carriage inside it, and the spindle in the clamp."""
    site = create_example_site()
    router = next(s for s in site.children if s.name == "cnc_router")
    stand = next(s for s in site.children if s.name == "cnc_stand")
    assert router.status == "idle"
    assert router.build_volume == Vector3D(x=400, y=600, z=80)
    assert router.world_bounds().min_point.z == stand.world_bounds().max_point.z
    top, machine = stand.world_bounds(), router.world_bounds()
    assert top.min_point.x <= machine.min_point.x and machine.max_point.x <= top.max_point.x
    assert top.min_point.y <= machine.min_point.y and machine.max_point.y <= top.max_point.y
    assert [c.name for c in router.children] == ["frame_system", "gantry_system"]
    box = next(c for c in router.children if c.name == "frame_system")
    controller = next(c for c in box.children if c.name == "controller")
    assert controller.category is None and controller.part_ref == "anolex_grbl_esp32"
    gantry = next(c for c in router.children if c.name == "gantry_system")
    assert {a.name for a in gantry.additions} == {"left_leg", "right_leg", "cross_beam"}
    z_carriage = next(c for c in gantry.children if c.name == "z_carriage_system")
    assert {a.name for a in z_carriage.additions} == {"x_carriage", "z_plate", "clamp"}
    clamp = next(a for a in z_carriage.additions if a.name == "clamp")
    assert [f.name for f in clamp.children] == ["spindle"]
    rendered = site.render()
    pieces = ("left_leg", "right_leg", "cross_beam", "x_carriage", "z_plate", "clamp", "spindle")
    for feature in pieces:
        assert rendered.count(f"Feature: {feature}") == 1, feature


def test_site_renders_valid_jscad():
    site = create_example_site()
    rendered = site.render_jscad()
    assert "export const main" in rendered
    assert "cuboid(" in rendered


def test_validate_garage_layout_is_clean_by_default():
    site = create_example_site()
    report = validate_garage_layout(site)
    assert report.is_valid
    assert report.violations == []


def test_validate_garage_layout_catches_overlap():
    site = create_example_site()
    printer_1 = site.children[1]
    uno = next(s for s in site.children if s.name == "arduino_uno")
    uno.position = Vector3D(x=printer_1.position.x, y=printer_1.position.y, z=uno.position.z)

    report = validate_garage_layout(site)
    assert not report.is_valid
    kinds = {v.kind for v in report.violations}
    assert "overlap" in kinds


def test_validate_garage_layout_catches_overhang():
    site = create_example_site()
    printer_1 = site.children[1]
    printer_1.position = Vector3D(
        x=BENCH_WIDTH - 10, y=printer_1.position.y, z=printer_1.position.z
    )

    report = validate_garage_layout(site)
    assert not report.is_valid
    kinds = {v.kind for v in report.violations}
    assert "out_of_bounds" in kinds


def test_validate_garage_layout_catches_wrong_height():
    site = create_example_site()
    printer_1 = site.children[1]
    printer_1.position = Vector3D(x=printer_1.position.x, y=printer_1.position.y, z=0)

    report = validate_garage_layout(site)
    assert not report.is_valid
    kinds = {v.kind for v in report.violations}
    assert "not_on_bench" in kinds


def test_validate_garage_layout_with_no_workbench_only_runs_generic_check():
    site = Site(
        name="no_bench",
        structures=[
            Structure(name="printer_1", substructures=[Substructure(name="s", base=Cube())])
        ],
    )
    report = validate_garage_layout(site)
    assert report.is_valid  # no bench, no overlaps -- nothing to flag


def test_validate_garage_layout_with_bench_missing_footprint_only_runs_generic_check():
    site = Site(
        name="bad_bench",
        structures=[
            Structure(name="workbench", substructures=[Substructure(name="s", base=Cube())]),
            Structure(
                name="printer_1",
                footprint=BoundingBox3D(max_point=Vector3D(x=10, y=10, z=10)),
                substructures=[Substructure(name="s", base=Cube())],
            ),
        ],
    )
    report = validate_garage_layout(site)
    assert report.is_valid  # workbench has no footprint, so nothing to check printers against


def test_validate_garage_layout_skips_structures_with_no_footprint():
    site = Site(
        name="garage",
        structures=[
            Structure(
                name="workbench",
                footprint=BoundingBox3D(max_point=Vector3D(x=100, y=100, z=10)),
                substructures=[Substructure(name="s", base=Cube())],
            ),
            Structure(
                name="mystery_object",  # no footprint, and not bench-mounted either
                substructures=[Substructure(name="s", base=Cube())],
            ),
        ],
    )
    report = validate_garage_layout(site)
    assert report.is_valid  # not in BENCH_MOUNTED_STRUCTURES -- nothing to check it against


def test_the_bed_shims_stand_at_the_middle_of_printer_1_s_bed_where_a_slice_lays_them():
    """The slicer lays a part at the middle of the bed, so the piece the garage stands
    on the bed is there too, and the piece and its slice's path are in one place."""
    from apothecary.example_hierarchy import create_example_site
    from apothecary.projects.parts import ender3

    site = create_example_site()
    shims = next(piece for piece in site.children if piece.name == "bed_shims")
    printer = next(piece for piece in site.children if piece.name == "printer_1")
    size = shims.footprint.max_point
    for axis in "xy":
        bed = getattr(printer.position, axis) + getattr(ender3.BUILD_ORIGIN, axis)
        middle = getattr(shims.position, axis) + getattr(size, axis) / 2 - bed
        assert middle == pytest.approx(getattr(ender3.BUILD, axis) / 2)
