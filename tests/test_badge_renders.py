"""The badge rendered: OpenSCAD draws each of a set of badges and the STL is read.

For every badge of the set, four things hold of what was rendered: the render succeeds
and drops nothing; every edge of the mesh has two faces; the box round the mesh is the
box the part declares; and the area engraved is the area of the ink. The set is every
face at each size it is offered in, a face made smaller by its diameter alone, words
that fit their plate and words that do not, each font, emoji whose shapes touch or meet
at a point, and the smallest size with an emoji.

They are marked slow: `--slow` runs them, which CI's unit jobs and `apothecary test
all` pass, and the ordinary run does not. Where OpenSCAD is absent they skip, as the
repository's other render tests do; CI installs a pinned snapshot, so they run there.
Every emoji of the font is rendered by `--whole-font` alone, by hand: at about a third
of a second each it is some minutes, more than a unit job has. It is taken in parts, a
test each, since one test of the whole font runs past the bound every test here has.
"""

from __future__ import annotations

import pytest

from apothecary import emoji_outline
from apothecary.badges import unshared_edges
from apothecary.meshes import bounds, read_mesh
from apothecary.projects.parts.badge import DEFAULT, FACES, FONTS, SIZES, Params, badge_of, sized
from apothecary.projects.parts.stl_renderer import get_renderer, render_part

pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(not get_renderer().is_available, reason="OpenSCAD not installed"),
]

# Emoji whose shapes touch: each rendered with an edge four faces share when OpenSCAD
# joined its shapes. Joined here by the font's rule, they have no point in common.
TOUCHING = "🐙🎉☕"
# The emoji of the font whose ink, joined, still has two outlines with a point in common,
# at a badge's defaults: as joined each renders with edges four faces share, and drawn
# apart (`Ink.parted`) with none.
MEETING_AT_A_POINT = "🎑🏁🚕🚖🛃"


def _set() -> dict:
    cases: dict = {}
    for name, across in SIZES.items():
        for face in FACES:
            cases[f"{face} {name}"] = {**sized(across), "face": face}
    # The 80 mm face's strokes on a smaller face: its eyes and mouth one blob, off the plate.
    for across in (10, 12, 20):
        cases[f"smile {across} by its diameter alone"] = {"diameter": across}
    for font in FONTS:
        cases[f"word in {font}"] = {"kind": "word", "text": "Wolf, 2026!", "font": font}
    cases["word hung"] = {"kind": "word", "hang_hole": 6}
    cases["word too wide"] = {"kind": "word", "text": "HELLO WORLD AGAIN", "text_size": 20}
    cases["word too tall"] = {"kind": "word", "text_size": 60}
    for emoji in TOUCHING + MEETING_AT_A_POINT + "🤖":
        cases[f"{emoji} large"] = {"kind": "emoji", "emoji": emoji}
        cases[f"{emoji} small"] = {**sized(20.0), "kind": "emoji", "emoji": emoji, "hang_hole": 0}
    # The smallest size, hanging hole and all: the hole runs into the emoji, and it is drawn.
    cases["🤖 tiny"] = {**sized(SIZES["tiny"]), "kind": "emoji", "emoji": "🤖"}
    return cases


SET = _set()
_RENDERED: dict = {}


def _rendered(name: str, params: dict, folder):
    """The badge at ``params`` rendered once this session: the validated params, what
    OpenSCAD said, and the mesh."""
    if name not in _RENDERED:
        checked = DEFAULT.validate_overrides(params)
        stl = folder / f"badge-{len(_RENDERED)}.stl"
        result = render_part(DEFAULT, stl, checked, binary=True)
        mesh = read_mesh(stl) if result.success else []
        stl.unlink(missing_ok=True)
        _RENDERED[name] = (checked, result, mesh)
    return _RENDERED[name]


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp("badge_renders")


def _engraved_area(mesh, floor: float) -> float:
    """The area of the mesh's faces that lie flat at ``floor``: the bottom of what is
    engraved."""
    area = 0.0
    for a, b, c in mesh:
        if all(abs(corner[2] - floor) < 1e-4 for corner in (a, b, c)):
            area += abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) / 2
    return area


def _says_nothing(result) -> list:
    return [
        line
        for line in (result.stderr or "").splitlines()
        if line.startswith(("WARNING", "ERROR", "DEPRECATED"))
    ]


@pytest.mark.parametrize("name", list(SET))
def test_the_render_succeeds_and_drops_nothing(name, folder):
    _, result, mesh = _rendered(name, SET[name], folder)
    assert result.success, f"{result.error_message}\n{(result.stderr or '')[-800:]}"
    assert result.dropped == [] and _says_nothing(result) == []
    assert len(mesh) > 100


@pytest.mark.parametrize("name", list(SET))
def test_every_edge_of_the_mesh_has_two_faces(name, folder):
    _, result, mesh = _rendered(name, SET[name], folder)
    assert result.success
    assert unshared_edges(mesh) == []
    assert "not_closed" not in [p.kind for p in DEFAULT.problems(SET[name], mesh=mesh)]


@pytest.mark.parametrize("name", list(SET))
def test_the_bounds_measured_are_the_bounds_declared(name, folder):
    params, result, mesh = _rendered(name, SET[name], folder)
    assert result.success
    declared = DEFAULT.get_bounds(params)
    low, high = bounds(mesh)
    assert list(low) == pytest.approx(declared.min_point.to_list(), abs=1e-3)
    assert list(high) == pytest.approx(declared.max_point.to_list(), abs=1e-3)
    if result.measured:  # what OpenSCAD itself measured, where it writes a summary
        assert result.measured["max"] == pytest.approx(declared.max_point.to_list(), abs=1e-3)


@pytest.mark.parametrize("name", list(SET))
def test_the_area_engraved_is_the_area_of_the_ink(name, folder):
    """The floor of what is engraved, measured from the mesh, is the badge's ink where
    the plate is: less where it runs off the plate or into the hanging hole."""
    params, result, mesh = _rendered(name, SET[name], folder)
    assert result.success
    p = Params(**params)
    badge = badge_of(p)
    ink = badge.engraved().meet(badge.plate.face()).area()
    assert ink > 1
    assert _engraved_area(mesh, p.thickness - p.depth) == pytest.approx(ink, rel=2e-4, abs=1e-3)


# The font is rendered in this many parts, a test each: one test of all of it outlasts
# the bound the suite puts on every test.
FONT_PARTS = 24


@pytest.mark.whole_font
@pytest.mark.parametrize("part", range(FONT_PARTS))
def test_every_emoji_of_the_font_renders_closed_within_its_plate_and_as_its_ink(part, folder):
    """Every emoji the font draws, on a badge at its defaults: all four things, of each.
    By hand, with `--whole-font`; each test takes every ``FONT_PARTS``-th emoji from its
    own place, so together they render the font once."""
    wrong = {}
    every = emoji_outline.every()
    assert len(every) > 1000
    drawn = every[part::FONT_PARTS]
    for emoji in drawn:
        params = DEFAULT.validate_overrides({"kind": "emoji", "emoji": emoji})
        stl = folder / "font.stl"
        result = render_part(DEFAULT, stl, params, binary=True)
        if not result.success or result.dropped or _says_nothing(result):
            wrong[emoji] = f"render: {result.error_message or result.dropped or _says_nothing(result)}"
            continue
        mesh = read_mesh(stl)
        p = Params(**params)
        badge = badge_of(p)
        ink = badge.engraved().meet(badge.plate.face()).area()
        if unshared_edges(mesh):
            wrong[emoji] = f"{len(unshared_edges(mesh))} edges not shared by two faces"
        elif bounds(mesh)[1] != pytest.approx((p.diameter, p.diameter, p.thickness), abs=1e-3):
            wrong[emoji] = f"bounds {bounds(mesh)}"
        elif _engraved_area(mesh, p.thickness - p.depth) != pytest.approx(ink, rel=2e-4, abs=1e-3):
            wrong[emoji] = f"engraved {_engraved_area(mesh, p.thickness - p.depth):.3f}, ink {ink:.3f}"
    assert not wrong, f"{len(wrong)} of {len(drawn)}: {wrong}"
