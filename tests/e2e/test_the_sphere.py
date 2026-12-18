"""The universe seen from its middle (apothecary/static/sphere.js, docs/viewer.md's
"Apothecary is the universe"): the viewer stands at the middle of a sphere and never
travels; a drag pulls the sphere round with no up, and the wheel brings near what is
ahead; a node chosen turns to face the viewer and its continent comes nearer, and let
go, it goes back. A site is a continent with land under it and a kind's shelf an
outline, each named always; the nodes of the continent ahead are named. Every piece is
one neutral and the chosen one the one colour. A line joins a part to each part it is
built from, faint, and the chosen node's bright; each kind of line is a row of Layers.
Walkthrough page 62 is what it writes.

Runs against a server of its own, so the universe it draws is the code's.
"""

from __future__ import annotations

import math

import pytest
import rings
import windows
from doc_capture import moments
from garage import row, said, select
from playwright.sync_api import Page, expect
from viewer_ready import settled

UNIVERSE = "apothecary"
CHANGING = tuple(moments(".panel", "#status"))

# The view as the page holds it: where the camera stands, which way it faces (the site's
# frame), how many times nearer what is ahead is brought, whether the orbit is on, and
# whether a floor grid is drawn.
VIEW = """() => {
    const v = window.fractalViewer, c = v.camera;
    const facing = c.getWorldDirection(c.position.clone());
    return {
        inside: !!v.inside, at: c.position.length(), facing: v.siteAt(facing), zoom: c.zoom,
        orbit: v.orbitControls.enabled, grid: v.gridHelper.visible,
        rest: v.inside ? v.inside.rest : null,
    };
}"""

# Where a top-level piece's middle is on the page, and whether it is ahead of the viewer.
WHERE = """(key) => {
    const v = window.fractalViewer, r = v.canvas.getBoundingClientRect();
    const b = v.renderNodeByKey[key].world_bounds;
    const at = v.sceneAt(...[0, 1, 2].map((i) => (b.min[i] + b.max[i]) / 2));
    const facing = v.camera.getWorldDirection(at.clone());
    const s = at.clone().project(v.camera);
    return { x: r.left + (s.x + 1) / 2 * r.width, y: r.top + (1 - s.y) / 2 * r.height,
        ahead: at.dot(facing) > 0, centre: [r.left + r.width / 2, r.top + r.height / 2] };
}"""

# What the sphere draws of its own: each continent, whether it has land, whether its
# outline and name are drawn and in what colour; each line, its kind, its ends, whether
# it is drawn, how faint, in what colour; and whether any of them is a piece.
SPHERE = """() => {
    const v = window.fractalViewer, o = v.sphere;
    if (!o) return null;
    const pieces = new Set(Object.values(v.meshByName));
    const hex = (m) => '#' + m.color.getHexString();
    return {
        continents: o.continents.map((c) => ({ id: c.id, name: c.sprite.userData.text, site: c.site,
            land: !!c.land, landDrawn: !!c.land && c.land.visible, outline: c.edge.visible,
            named: c.sprite.visible, members: c.members, colour: hex(c.edge.material),
            piece: pieces.has(c.edge) || pieces.has(c.land) })),
        links: o.links.map((l) => ({ kind: l.kind, from: l.from, to: l.to, drawn: l.object.visible,
            opacity: l.object.material.opacity, colour: hex(l.object.material), chosen: l.chosen })),
        ahead: o.ahead ? o.ahead.id : null,
    };
}"""

# The colour each top-level piece is drawn in, and each box of a site's miniature.
COLOURS = """() => {
    const v = window.fractalViewer;
    const out = { pieces: {}, boxes: new Set() };
    for (const [key, mesh] of Object.entries(v.meshByName)) {
        if (key.includes('.')) continue;
        out.pieces[key] = '#' + mesh.material.color.getHexString();
        if (v.renderNodeByKey[key].site_ref) for (const box of mesh.children) if (box.isMesh) out.boxes.add('#' + box.material.color.getHexString());
    }
    return { pieces: out.pieces, boxes: [...out.boxes] };
}"""

# How far across each part's mesh is drawn (its own box's diagonal, at its scale), for
# the parts drawn from one STL.
ACROSS = """async () => {
    const v = window.fractalViewer;
    await v.waveDone;
    const out = {};
    for (const [key, mesh] of Object.entries(v.meshByName)) {
        const node = v.renderNodeByKey[key];
        if (key.includes('.') || !node.part_ref || mesh.userData.isPlaceholder || mesh.userData.kinematics) continue;
        mesh.geometry.computeBoundingBox();
        const b = mesh.geometry.boundingBox;
        out[key] = Math.hypot(b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z) * mesh.scale.x;
    }
    return out;
}"""

# The names shown in the world, by the slot each badge is in.
NAMES = """() => [...document.querySelectorAll('.world-badge.piece-name')].map((el) => el.dataset.anchor)"""

# A point of the canvas, on the page, over `key` and nothing else.
ON_PIECE = """(key) => {
    const v = window.fractalViewer, r = v.canvas.getBoundingClientRect();
    const over = [];
    for (let i = 1; i < 64; i++) for (let j = 1; j < 64; j++) {
        const at = { clientX: r.left + (r.width * i) / 64, clientY: r.top + (r.height * j) / 64 };
        if (document.elementFromPoint(at.clientX, at.clientY) !== v.canvas) continue;
        if (v.raycastChild(at) === key) over.push({ x: at.clientX, y: at.clientY });
    }
    if (!over.length) return null;
    const mx = over.reduce((sum, p) => sum + p.x, 0) / over.length;
    const my = over.reduce((sum, p) => sum + p.y, 0) / over.length;
    return over.reduce((best, p) => (Math.hypot(p.x - mx, p.y - my) < Math.hypot(best.x - mx, best.y - my) ? p : best));
}"""

# A point of the canvas, on the page, over no piece and no badge.
ON_NOTHING = """() => {
    const v = window.fractalViewer, r = v.canvas.getBoundingClientRect();
    for (let i = 2; i < 30; i++) for (let j = 2; j < 30; j++) {
        const at = { clientX: r.left + (r.width * i) / 32, clientY: r.top + (r.height * j) / 32 };
        if (document.elementFromPoint(at.clientX, at.clientY) !== v.canvas) continue;
        if (!v.raycastHits(at).length) return { x: at.clientX, y: at.clientY };
    }
    return null;
}"""

NEUTRAL = "#b8c4b8"
CHOSEN = "#9cd2ff"


@pytest.fixture(scope="module")
def url(start_server):
    return start_server()


def _universe(page: Page, url: str) -> None:
    page.goto(f"{url}/viewer/sites/{UNIVERSE}")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    page.wait_for_function("() => !!window.fractalViewer.sphere", timeout=20000)
    settled(page)


def _angle(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True)) / (math.hypot(*a) * math.hypot(*b))
    return math.acos(max(-1.0, min(1.0, dot)))


def _tick(page: Page, layer: str):
    return page.locator(
        f".panel[data-panel='layers'] input[data-layer='{layer}'][data-kind='shown']"
    )


@pytest.mark.e2e
def test_the_universe_opens_from_its_middle_facing_its_largest_site(page: Page, url: str):
    _universe(page, url)
    view = page.evaluate(VIEW)
    assert view["inside"] and view["at"] == 0, f"the viewer is not at the middle: {view}"
    assert view["orbit"] is False and view["grid"] is False
    assert view["zoom"] == 1 and view["rest"] is None
    sphere = page.evaluate(SPHERE)
    sites = [c for c in sphere["continents"] if c["id"].startswith("site:")]
    largest = max(sites, key=lambda c: (len(c["members"]), c["id"]))
    assert largest["id"] == "site:garage"
    assert sphere["ahead"] == "site:garage"
    piece = page.evaluate(WHERE, "site-garage")
    assert piece["ahead"]
    assert math.dist((piece["x"], piece["y"]), piece["centre"]) < 2


@pytest.mark.e2e
def test_a_site_is_a_continent_with_land_and_a_shelf_an_outline_and_each_is_named(
    page: Page, url: str
):
    _universe(page, url)
    sphere = page.evaluate(SPHERE)
    by_id = {c["id"]: c for c in sphere["continents"]}
    assert {"site:datum_core", "site:garage", "site:theatre"} <= set(by_id)
    assert any(i.startswith("kind:") for i in by_id)
    for continent in sphere["continents"]:
        assert continent["land"] == continent["site"] == continent["id"].startswith("site:")
        assert continent["outline"], continent["id"]
        assert continent["name"] == continent["id"].split(":", 1)[1]
        assert continent["colour"] == NEUTRAL
        assert continent["piece"] is False, "a continent's land or outline is picked as a piece"
    assert by_id["site:garage"]["landDrawn"] and by_id["site:garage"]["named"]
    # Named wherever the view turns to: each continent, faced, shows its name.
    for continent in sphere["continents"]:
        page.evaluate("(k) => window.fractalViewer.selectChild(k)", continent["members"][0])
        settled(page)
        now = {c["id"]: c for c in page.evaluate(SPHERE)["continents"]}
        assert now[continent["id"]]["named"], f"{continent['id']} faced and not named"
    # A click on the land lands on no piece: it lets the selection go.
    page.evaluate("() => window.fractalViewer.selectChild('site-garage')")
    settled(page)
    nothing = page.evaluate(ON_NOTHING)
    assert nothing, "no clear spot of the canvas"
    page.mouse.click(nothing["x"], nothing["y"])
    page.wait_for_function("() => window.fractalViewer.selectedName === null")


@pytest.mark.e2e
def test_a_drag_pulls_the_sphere_round_the_viewer_with_no_up(page: Page, url: str):
    _universe(page, url)
    before = page.evaluate(WHERE, "site-garage")
    nothing = page.evaluate(ON_NOTHING)
    page.mouse.move(nothing["x"], nothing["y"])
    page.mouse.down()
    page.mouse.move(nothing["x"] + 60, nothing["y"] + 35, steps=6)
    page.mouse.up()
    settled(page)
    after = page.evaluate(WHERE, "site-garage")
    view = page.evaluate(VIEW)
    assert view["at"] == 0, "the viewer travelled"
    # What was under the hand came with it, to a few pixels at this distance from it.
    assert after["x"] - before["x"] == pytest.approx(60, abs=8)
    assert after["y"] - before["y"] == pytest.approx(35, abs=8)
    assert page.evaluate("() => window.fractalViewer.selectedName") is None, "a drag selected"
    # No up: pulled on and on one way, the view goes over the top and comes round again.
    start = view["facing"]
    canvas = page.locator("#viewer-canvas").bounding_box()
    turned = 0.0
    seen = []
    for _ in range(12):
        page.mouse.move(nothing["x"], canvas["y"] + 20)
        page.mouse.down()
        page.mouse.move(nothing["x"], canvas["y"] + canvas["height"] - 20, steps=4)
        page.mouse.up()
        now = page.evaluate(VIEW)["facing"]
        seen.append(_angle(start, now))
    turned = max(seen)
    assert turned > 2.8, f"the view stopped at a pole: {seen}"
    assert seen[-1] < turned, f"the view did not come round: {seen}"


@pytest.mark.e2e
def test_the_wheel_brings_near_what_is_ahead_and_puts_it_back(page: Page, url: str):
    _universe(page, url)
    canvas = page.locator("#viewer-canvas").bounding_box()
    page.mouse.move(canvas["x"] + canvas["width"] / 2, canvas["y"] + canvas["height"] / 2)
    facing = page.evaluate(VIEW)["facing"]
    page.mouse.wheel(0, -400)
    settled(page)
    near = page.evaluate(VIEW)
    assert near["zoom"] > 1.1 and near["at"] == 0
    assert _angle(near["facing"], facing) < 1e-6, "the wheel turned the view"
    page.mouse.wheel(0, 400)
    settled(page)
    assert page.evaluate(VIEW)["zoom"] == pytest.approx(1.0)
    # No farther than it stands, and no nearer than the nearest.
    page.mouse.wheel(0, 400)
    assert page.evaluate(VIEW)["zoom"] == 1
    for _ in range(40):
        page.mouse.wheel(0, -400)
    assert page.evaluate(VIEW)["zoom"] == 6
    assert page.evaluate("() => window.fractalViewer.focusPath.length") == 0


def _choose_by_its_row(page: Page, key: str) -> None:
    select(page, key)


def _choose_in_the_world(page: Page, key: str) -> None:
    # Brought into view first, as a hand would turn to it, and let go.
    page.evaluate("(k) => window.fractalViewer.selectChild(k)", key)
    settled(page)
    page.evaluate("() => window.fractalViewer.deselect()")
    settled(page)
    page.mouse.move(1, 1)
    on_it = page.evaluate(ON_PIECE, key)
    assert on_it, f"{key} is nowhere under the pointer"
    page.mouse.click(on_it["x"], on_it["y"])


def _choose_by_the_ring(page: Page, key: str) -> None:
    # Typed in the open ring, the part is found among the level's Pieces: Tab steps to
    # that result and Enter chooses it.
    rings.open_from_key(page, "M")
    page.keyboard.type(key)
    page.wait_for_function(
        "(k) => [...document.querySelectorAll('#ring-overlay .found')].some((el) => el.textContent.startsWith('Pieces') && el.textContent.includes(k))",
        arg=key,
    )
    found = rings.results(page)
    at = next(i for i, text in enumerate(found) if text.startswith("Pieces") and key in text)
    for _ in range(at + 1):
        page.keyboard.press("Tab")
    page.keyboard.press("Enter")


@pytest.mark.e2e
@pytest.mark.parametrize("choose", [_choose_by_its_row, _choose_in_the_world, _choose_by_the_ring])
def test_a_node_chosen_turns_to_face_the_viewer_and_its_continent_comes_nearer(
    page: Page, url: str, choose
):
    _universe(page, url)
    # A part on a small shelf: a shelf that fills the view already comes no nearer, and
    # Things, with the chess pieces on it, is one.
    key = "airgap"
    choose(page, key)
    page.wait_for_function("(k) => window.fractalViewer.selectedName === k", arg=key)
    settled(page)
    there = page.evaluate(WHERE, key)
    view = page.evaluate(VIEW)
    assert there["ahead"] and math.dist((there["x"], there["y"]), there["centre"]) < 2
    assert view["at"] == 0, "the viewer travelled"
    assert view["zoom"] > 1.05, f"its continent came no nearer: {view}"
    assert view["rest"] == 1
    sphere = page.evaluate(SPHERE)
    assert sphere["ahead"] == "kind:Motors"
    # Let go, it goes back: as far as it was, the view left facing where it faced.
    page.keyboard.press("Escape")
    page.wait_for_function("() => window.fractalViewer.selectedName === null")
    settled(page)
    back = page.evaluate(VIEW)
    assert back["zoom"] == pytest.approx(1.0) and back["rest"] is None
    assert _angle(back["facing"], view["facing"]) < 1e-6


@pytest.mark.e2e
def test_one_choice_after_another_goes_back_to_where_the_first_began(page: Page, url: str):
    _universe(page, url)
    page.mouse.move(400, 300)
    page.mouse.wheel(0, -200)
    settled(page)
    began = page.evaluate(VIEW)["zoom"]
    assert began > 1
    for key in ("calibration_cube", "parametric_star", "site-theatre"):
        select(page, key)
        settled(page)
        assert page.evaluate(VIEW)["zoom"] >= began - 1e-9
        assert page.evaluate(VIEW)["rest"] == pytest.approx(began)
    page.keyboard.press("Escape")
    settled(page)
    assert page.evaluate(VIEW)["zoom"] == pytest.approx(began)


@pytest.mark.e2e
def test_the_nodes_of_the_continent_ahead_are_named_and_no_other(page: Page, url: str):
    _universe(page, url)
    sphere = page.evaluate(SPHERE)
    by_id = {c["id"]: c for c in sphere["continents"]}
    assert sphere["ahead"] == "site:garage"
    page.wait_for_function(
        "(n) => document.querySelectorAll('.world-badge.piece-name.near').length === n",
        arg=len(by_id["site:garage"]["members"]),
    )
    names = set(page.evaluate(NAMES))
    assert names == {f"piece-name:near:{key}" for key in by_id["site:garage"]["members"]}
    badge = page.locator("[data-anchor='piece-name:near:ender3']")
    expect(badge).to_contain_text("ender3")
    assert badge.evaluate("(el) => getComputedStyle(el).pointerEvents") == "none"
    expect(page.locator("[data-anchor='piece-name:near:site-garage']")).to_contain_text(
        "garage · site"
    )
    # Another continent faced: its nodes are named, the chosen one as the selection, and
    # the garage's no longer.
    select(page, "parametric_star")
    settled(page)
    things = by_id["kind:Things"]["members"]
    page.wait_for_function(
        "(n) => document.querySelectorAll('.world-badge.piece-name.near').length === n",
        arg=len(things) - 1,
    )
    names = set(page.evaluate(NAMES))
    assert names == {
        "piece-name:selected",
        *(f"piece-name:near:{key}" for key in things if key != "parametric_star"),
    }
    expect(page.locator("[data-anchor='piece-name:selected']")).to_contain_text("parametric_star")


@pytest.mark.e2e
def test_every_piece_is_one_neutral_and_the_chosen_one_the_one_colour(page: Page, url: str):
    _universe(page, url)
    colours = page.evaluate(COLOURS)
    assert set(colours["pieces"].values()) == {NEUTRAL}, colours["pieces"]
    assert colours["boxes"] == [NEUTRAL], "a site's miniature wears its site's colours"
    select(page, "raspberry_pi_4")
    settled(page)
    colours = page.evaluate(COLOURS)["pieces"]
    assert colours.pop("raspberry_pi_4") == CHOSEN
    assert set(colours.values()) == {NEUTRAL}
    page.keyboard.press("Escape")
    page.wait_for_function("() => window.fractalViewer.selectedName === null")
    assert set(page.evaluate(COLOURS)["pieces"].values()) == {NEUTRAL}


@pytest.mark.e2e
def test_every_part_is_drawn_as_far_across_as_any_other(page: Page, url: str):
    _universe(page, url)
    across = page.evaluate(ACROSS)
    assert len(across) > 20
    assert {"whiteboard", "calibration_cube", "fifel"} <= set(across)
    for key, size in across.items():
        assert size == pytest.approx(200, rel=0.02), f"{key} is drawn {size:.0f} mm across"
    # Selected says a part's own size, and that it is drawn at another here.
    select(page, "whiteboard")
    facts = page.locator("#selected-body [data-facts='footprint']")
    expect(facts).to_contain_text("evened with the others", timeout=20000)
    expect(facts).to_contain_text("1230")


@pytest.mark.e2e
def test_a_line_joins_a_part_to_what_it_is_built_from_faint_and_the_chosen_nodes_bright(
    page: Page, url: str
):
    _universe(page, url)
    sphere = page.evaluate(SPHERE)
    links = {(k["from"], k["to"]): k for k in sphere["links"]}
    assert ("ender3", "creality_v422") in links and ("webcam_desk_stand", "webcam") in links
    for link in sphere["links"]:
        assert link["kind"] == "built-from"
        assert link["drawn"] and link["colour"] == NEUTRAL and link["opacity"] <= 0.35
        assert not link["chosen"]
    assert page.locator("#viewer-canvas").get_attribute("data-sphere-links-bright") == "0"
    # Chosen at either end, its lines are bright and in the one colour; the others stay.
    for chosen, bright in (("ender3", 1), ("creality_v422", 1), ("webcam", 3)):
        select(page, chosen)
        page.wait_for_function(
            "(n) => window.fractalViewer.canvas.dataset.sphereLinksBright === String(n)",
            arg=bright,
        )
        for link in page.evaluate(SPHERE)["links"]:
            mine = chosen in (link["from"], link["to"])
            assert link["chosen"] is mine
            assert link["colour"] == (CHOSEN if mine else NEUTRAL)
            assert (link["opacity"] == 1) is mine
    page.keyboard.press("Escape")
    page.wait_for_function("() => window.fractalViewer.canvas.dataset.sphereLinksBright === '0'")


@pytest.mark.e2e
def test_each_kind_of_line_is_a_row_of_layers_shown_or_hidden(page: Page, url: str):
    _universe(page, url)
    windows.from_the_windows_menu(page, "layers")
    panel = page.locator(".panel[data-panel='layers']")
    expect(panel.locator("tr.layers-section", has_text="Lines")).to_be_visible()
    for layer, label in (("built-from", "Built from"), ("stands-in", "Stands in")):
        expect(_tick(page, layer)).to_be_checked()
        expect(panel.locator(f"input[data-layer='{layer}'][data-kind='selectable']")).to_have_count(
            0
        )
        expect(panel.locator(f"tr[data-row='{layer}']")).to_contain_text(label)
    assert all(link["drawn"] for link in page.evaluate(SPHERE)["links"])
    _tick(page, "built-from").uncheck()
    said(page, "Built from: hidden")
    assert not any(link["drawn"] for link in page.evaluate(SPHERE)["links"])
    # The chosen node's too: a hidden layer draws nothing.
    select(page, "ender3")
    page.wait_for_function("() => window.fractalViewer.selectedName === 'ender3'")
    assert not any(link["drawn"] for link in page.evaluate(SPHERE)["links"])
    assert page.locator("#viewer-canvas").get_attribute("data-sphere-links-bright") == "0"
    _tick(page, "built-from").check()
    said(page, "Built from: shown")
    assert all(link["drawn"] for link in page.evaluate(SPHERE)["links"])
    # A line is drawn while both its nodes are.
    _tick(page, "shell:0").uncheck()
    drawn = {(k["from"], k["to"]): k["drawn"] for k in page.evaluate(SPHERE)["links"]}
    assert drawn[("ender3", "creality_v422")] is False
    _tick(page, "shell:0").check()
    # In a site there are no such lines, and no rows for them.
    row(page, "site-garage").dblclick()
    page.wait_for_function("() => window.fractalViewer.siteName === 'garage'")
    expect(panel.locator("input[data-layer='built-from']")).to_have_count(0)
    expect(panel.locator("tr.layers-section", has_text="Lines")).to_have_count(0)


@pytest.mark.e2e
def test_the_arrows_turn_the_sphere_while_the_world_has_the_keys(page: Page, url: str):
    _universe(page, url)
    before = page.evaluate(WHERE, "site-garage")
    page.locator("#viewer-canvas").focus()
    page.keyboard.press("ArrowLeft")
    settled(page)
    after = page.evaluate(WHERE, "site-garage")
    # The view turned left: what was ahead is now to the right, and no higher or lower.
    assert after["x"] > before["x"] + 20
    assert after["y"] == pytest.approx(before["y"], abs=3)
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowUp")
    settled(page)
    up = page.evaluate(WHERE, "site-garage")
    assert up["x"] == pytest.approx(before["x"], abs=3) and up["y"] > before["y"] + 20
    assert page.evaluate(VIEW)["at"] == 0
    # With the keys elsewhere, an arrow is that place's.
    page.keyboard.press("ArrowDown")
    settled(page)
    page.locator("#view-menu > summary").focus()
    still = page.evaluate(VIEW)["facing"]
    page.keyboard.press("ArrowLeft")
    assert _angle(page.evaluate(VIEW)["facing"], still) < 1e-9


@pytest.mark.e2e
def test_a_step_into_a_part_and_out_again_comes_back_to_the_view_it_left(page: Page, url: str):
    _universe(page, url)
    select(page, "calibration_cube")
    settled(page)
    left = page.evaluate(VIEW)
    page.locator("#viewer-canvas").focus()
    page.keyboard.press("PageDown")
    said(page, "Stepped into calibration_cube")
    settled(page)
    alone = page.evaluate(VIEW)
    # The part alone is seen from outside it, as any level: the orbit on, nothing brought near.
    assert alone["inside"] is False and alone["orbit"] is True and alone["zoom"] == 1
    assert alone["at"] > 0
    across = page.evaluate(
        """() => { const m = window.fractalViewer.meshByName['calibration_cube'];
            m.geometry.computeBoundingBox(); const b = m.geometry.boundingBox;
            return [(b.max.x - b.min.x) * m.scale.x, m.quaternion.w]; }"""
    )
    tree = page.request.get(f"{url}/sites/{UNIVERSE}").json()["tree"]
    leaf = next(c for c in tree["children"] if c["name"] == "calibration_cube")
    own = (leaf["footprint"]["max"][0] - leaf["footprint"]["min"][0]) / leaf["scale"]
    assert leaf["scale"] > 2, "the cube is evened larger on the sphere"
    assert across[0] == pytest.approx(own, abs=0.5), "stepped into, a part is its own size"
    assert across[1] == 1, "and upright"
    page.keyboard.press("PageUp")
    said(page, "Stepped out of calibration_cube")
    page.wait_for_function("() => !!window.fractalViewer.inside")
    settled(page)
    back = page.evaluate(VIEW)
    assert back["at"] == 0 and back["orbit"] is False
    there = page.evaluate(WHERE, "calibration_cube")
    assert math.dist((there["x"], there["y"]), there["centre"]) < 2
    assert back["zoom"] == pytest.approx(left["zoom"])


@pytest.mark.e2e
def test_the_universe_is_gone_through_from_its_middle(page: Page, url: str, walkthrough):
    """The view as a person meets it, a step at a time: as it opens, a part chosen, the
    part let go, the sphere pulled round, and a part with a line."""
    story = walkthrough(
        ordinal="62",
        slug="the-universe-from-its-middle",
        title="The universe from its middle",
        intro=(
            "Apothecary, the universe, is the inside of a sphere, and the viewer stands "
            "at its middle. Every other site is a continent with its parts round it. "
            "Every other part stands on its kind's shelf. Nothing here moves the "
            "viewer: the sphere is pulled round, and what is chosen comes nearer. "
            "[docs/viewer.md](../docs/viewer.md#apothecary-is-the-universe) is the "
            "reference."
        ),
        runtime=(
            "It drives a real browser against a real server of its own, on the universe as "
            "the code has it. Nothing is kept on the server."
        ),
        does_not_show=[
            "**A part in two sites.** No part of the universe as it stands is in two, "
            "so no Stands in line is drawn. `tests/test_sphere_drawn.py` holds one.",
            "**A touch screen.** The pointer here is a mouse.",
            "**What changes on every run.** Moments are blanked in the pictures.",
        ],
        browser_suite_only=True,
    )
    _universe(page, url)
    view = page.evaluate(VIEW)
    assert view["inside"] and view["at"] == 0 and view["zoom"] == 1
    assert page.evaluate(SPHERE)["ahead"] == "site:garage"
    story.shows(
        "The universe opens facing its largest site",
        "The garage is a site, so it is a continent with land under it. The garage's "
        "piece stands in the middle and the parts the garage holds stand round it, each "
        "drawn as far across as the others. The continent ahead has its parts named.",
        blank=CHANGING,
    )

    select(page, "airgap")
    settled(page)
    there = page.evaluate(WHERE, "airgap")
    assert math.dist((there["x"], there["y"]), there["centre"]) < 2
    assert page.evaluate(VIEW)["zoom"] > 1.05
    story.shows(
        "A part chosen comes to the viewer",
        "Choose airgap's row in Site. The view turns to face it and its shelf, "
        "Motors, comes near enough to fill the view. The chosen part is drawn in the "
        "one colour, and every other part stays neutral.",
        blank=CHANGING,
    )

    page.keyboard.press("Escape")
    page.wait_for_function("() => window.fractalViewer.selectedName === null")
    settled(page)
    assert page.evaluate(VIEW)["zoom"] == pytest.approx(1.0)
    story.shows(
        "Let go, the shelf goes back",
        "Press Escape. The shelf goes back as far as it was. The view keeps facing where it faced.",
        blank=CHANGING,
    )

    nothing = page.evaluate(ON_NOTHING)
    before = page.evaluate(VIEW)["facing"]
    page.mouse.move(nothing["x"], nothing["y"])
    page.mouse.down()
    page.mouse.move(nothing["x"] + 220, nothing["y"] + 90, steps=8)
    page.mouse.up()
    settled(page)
    after = page.evaluate(VIEW)
    assert after["at"] == 0 and _angle(after["facing"], before) > 0.2
    story.shows(
        "A drag pulls the sphere round",
        "Drag in the world. The sphere follows the pointer round the viewer, with no "
        "up to keep. Every continent in view wears its name.",
        blank=CHANGING,
    )

    select(page, "ender3")
    page.wait_for_function("() => window.fractalViewer.canvas.dataset.sphereLinksBright === '1'")
    settled(page)
    story.shows(
        "A chosen part's lines are bright",
        "Choose ender3's row in Site. The garage comes back to the viewer. ender3 is "
        "built from creality_v422, which stands beside it, and the line between the "
        "two is drawn bright. Every other line stays faint.",
        blank=CHANGING,
    )
