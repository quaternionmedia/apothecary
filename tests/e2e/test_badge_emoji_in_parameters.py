"""An emoji asked for in Parameters is the badge drawn, and not its plate alone.

In the universe, where every part stands: the badge selected, Part › Edit, its ``kind``
changed to emoji in Parameters, an emoji typed over the one the field starts with, and
Apply. The piece drawn where the badge stands is that emoji engraved in its plate.

It is held by what a plate alone cannot have, a floor. The variant the page drew is read
from the server, and its faces lying flat at the engraving's depth are the emoji's ink,
by the area the badge's own ink has (apothecary/badges). A plate with nothing engraved
has a top and a bottom and no face between them, so its floor is nothing. The mesh in
the world is then that variant, triangle for triangle, so what was measured is what is
drawn.

Runs against a server of its own, which renders with OpenSCAD.
"""

from __future__ import annotations

import httpx
import pytest
from garage import row, select, status
from part_editing import edit, param
from playwright.sync_api import Page, expect

from apothecary.meshes import read_stl
from apothecary.projects.parts.badge import Params, badge_of

BADGE = "badge"
EMOJI = "🚀"
DRAWN_MS = 60000
VARIANT = "() => window.fractalViewer.variantByPart.badge || null"
STAGED = "(name) => window.fractalViewer.partParams[name]"
# How many triangles the badge's mesh in the world has; none while it is a placeholder.
TRIANGLES = """() => {
    const mesh = window.fractalViewer.meshByName['badge'];
    if (!mesh || mesh.userData.isPlaceholder) return 0;
    const g = mesh.geometry;
    return (g.index ? g.index.count : g.attributes.position.count) / 3;
}"""


@pytest.fixture(scope="module")
def url(start_server, every_stl_built):
    if not every_stl_built()["path"]:
        pytest.skip("OpenSCAD not installed")
    return start_server()


def _ink(params: Params) -> float:
    """The area engraved in the badge ``params`` say: its ink where its plate is."""
    badge = badge_of(params)
    return badge.engraved().meet(badge.plate.face()).area()


def _floor(mesh, at: float) -> float:
    """The area of the mesh's faces lying flat at the height ``at``."""
    area = 0.0
    for a, b, c in mesh:
        if all(abs(corner[2] - at) < 1e-4 for corner in (a, b, c)):
            area += abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) / 2
    return area


@pytest.mark.e2e
def test_an_emoji_typed_in_parameters_and_applied_is_the_badge_drawn(page: Page, url: str):
    """``kind`` set to emoji and 🚀 typed in Parameters, Apply: the variant drawn has the
    rocket's ink as its floor, which a plate alone has none of, and the badge's mesh in
    the world is that variant."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    asked = Params(kind="emoji", emoji=EMOJI)
    ink = _ink(asked)
    # The emoji typed is not the one the field starts with, nor of its area: a floor
    # that is the starting emoji's would not pass for the one typed.
    assert asked.emoji != Params().emoji
    assert ink > 0 and ink != pytest.approx(_ink(Params(kind="emoji")), rel=0.01)

    page.goto(f"{url}/viewer/sites/apothecary")
    expect(row(page, BADGE)).to_be_visible(timeout=20000)
    select(page, BADGE)
    edit(page, BADGE, scad=False)
    page.wait_for_function(f"() => ({TRIANGLES})() > 0", timeout=DRAWN_MS)

    param(page, "kind").locator("select").select_option(label="emoji")
    box = param(page, "emoji").locator(".param-text")
    expect(box).to_be_visible(timeout=10000)
    box.fill(EMOJI)
    page.wait_for_function(
        f"(emoji) => ({STAGED})('kind') === 'emoji' && ({STAGED})('emoji') === emoji", arg=EMOJI
    )
    apply = page.locator("#apply-btn")
    expect(apply).to_be_enabled(timeout=10000)
    apply.click()
    expect(status(page)).to_contain_text("an applied variant, not saved", timeout=DRAWN_MS)
    page.wait_for_function(VARIANT, timeout=DRAWN_MS)
    variant = page.evaluate(VARIANT)

    got = httpx.get(f"{url}/parts/{BADGE}/variants/{variant}/stl")
    assert got.status_code == 200, got.text[:300]
    mesh = read_stl(got.content)
    at = asked.thickness - asked.depth
    floor = _floor(mesh, at)
    assert floor == pytest.approx(ink, rel=1e-3), (
        f"{EMOJI} engraved is {ink:.1f} mm² of floor at {at} mm; the variant drawn has "
        f"{floor:.1f} mm² there, in {len(mesh)} triangles"
    )
    # What stands in the world is that variant.
    try:
        page.wait_for_function(f"(n) => ({TRIANGLES})() === n", arg=len(mesh), timeout=20000)
    except Exception:
        pytest.fail(
            f"the badge in the world has {page.evaluate(TRIANGLES)} triangles, "
            f"the variant {variant[:8]} has {len(mesh)}"
        )
    assert errors == [], errors
