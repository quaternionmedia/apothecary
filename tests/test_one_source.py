"""Numbers that are typed in two places are held to one.

Each of these was found typed twice with nothing holding the copies equal: a site's
figure beside the part's, a simulator's beside the machine's, a page's fallback beside
the model's. Where one could be read from the other it now is, and this holds the rest.
"""

from __future__ import annotations

import re
from pathlib import Path

from apothecary import example_hierarchy as garage
from apothecary.firmware.grbl import SimulatedRouter
from apothecary.projects.parts import anolex_4060_evo_ultra_2 as anolex
from apothecary.projects.parts import ender3, footpedal, router_coupon
from apothecary.projects.parts.base import scad_variables

ROOT = Path(garage.__file__).parents[1]


def _scad_number(text: str, name: str) -> float:
    return float(re.search(rf"^{name} = ([\d.]+);", text, re.M).group(1))


def test_the_garage_s_coupon_and_pedal_are_their_parts_own_sizes():
    coupon = router_coupon.Params()
    assert (garage.ROUTER_COUPON_SIZE.x, garage.ROUTER_COUPON_SIZE.y) == (
        coupon.plate_x,
        coupon.plate_y,
    )
    assert garage.ROUTER_COUPON_SIZE.z == coupon.thickness
    assert garage.ROUTER_COUPON_MARGIN == coupon.stock_margin
    bounds = router_coupon.DEFAULT.get_bounds().max_point
    assert (bounds.x, bounds.y, bounds.z) == (
        garage.ROUTER_COUPON_SIZE.x,
        garage.ROUTER_COUPON_SIZE.y,
        garage.ROUTER_COUPON_SIZE.z,
    )
    pedal = footpedal.FootpedalParams()
    assert (garage.FOOTPEDAL_SIZE.x, garage.FOOTPEDAL_SIZE.y, garage.FOOTPEDAL_SIZE.z) == (
        pedal.x,
        pedal.y,
        pedal.z,
    )


def test_the_simulated_router_travels_the_part_s_working_area():
    assert SimulatedRouter.TRAVEL == {"x": anolex.WORK.x, "y": anolex.WORK.y, "z": anolex.WORK.z}


def test_the_garage_s_printer_frame_is_the_scad_s():
    """The uprights and the top bar the garage draws round printer_1 are where
    parts/ender3/ender3.scad has them."""
    scad = ROOT / "parts" / "ender3" / "ender3.scad"
    text = scad.read_text(encoding="utf-8")
    assert {"upright_y", "upright_h", "top_bar_z", "bed_plate"} <= scad_variables(scad)
    assert garage.UPRIGHT_Y == _scad_number(text, "upright_y")
    assert garage.UPRIGHT_HEIGHT == _scad_number(text, "upright_h")
    assert re.search(r"^top_bar_z = 20 \+ upright_h;", text, re.M)
    assert garage.TOP_BAR_Z == 20 + garage.UPRIGHT_HEIGHT
    assert ender3.BED_PLATE == _scad_number(text, "bed_plate")


def test_the_bed_window_s_fallback_plate_is_the_printer_s_volume():
    """widgets/bed_shims.js draws a plate of the printer's own volume where a story
    carries none."""
    source = (ROOT / "apothecary" / "static" / "widgets" / "bed_shims.js").read_text(
        encoding="utf-8"
    )
    (x, y) = re.search(r"story\.volume \|\| \[(\d+), (\d+)\]", source).groups()
    assert (float(x), float(y)) == (ender3.BUILD.x, ender3.BUILD.y)


def test_a_bed_s_relief_and_its_shims_place_the_grid_by_the_same_words():
    """A reading that does not say where its grid lies is placed by the profile's
    measured area, else by the profile's probe offset: the frame the page draws the
    relief by carries both, as the shim maths reads them."""
    from apothecary import api
    from apothecary.slicer.profiles import load_profile

    site = garage.create_example_site()
    printer = next(piece for piece in site.children if piece.name == "printer_1")
    frame = api.machine_frame(printer, printer.position)
    held = load_profile("ender3").measured
    assert frame["probe_offset"] == held["probe_offset"].value
    assert frame["mesh_area"] == (held["mesh_area"].value if held.get("mesh_area") else None)
    marks = (ROOT / "apothecary" / "static" / "machine_marks.js").read_text(encoding="utf-8")
    assert "const area = record.area || frame.mesh_area;" in marks
    assert "meshBounds(frame.volume, record.probe_offset || frame.probe_offset)" in marks
    router = next(piece for piece in site.children if piece.name == "cnc_router")
    assert api.machine_frame(router, router.position)["probe_offset"] is None
