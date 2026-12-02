"""Layers and depth: how deep a click reaches, and which layers are drawn and which a
click can select (apothecary/static/pick_scope.js, the Layers window beside the world).

In the universe -- a sphere of nested shells, seen from outside -- the shells are sparse,
so the view is turned until a piece of an outer shell stands in front of one of an inner
shell, as a person orbits to line them up; the nearest hit wins, and with the outer
shell not selectable a click on it selects what is behind. A shell hidden is neither drawn
nor hit. Depth 2 lets a click reach a piece of a piece. What was chosen is kept by the
browser over a reload, and Select walls is the wall layer's Selectable tick.
Walkthrough page 40 is what it writes.

A layer's colour and opacity are the server's, kept for the site: set from its row or its
ring, drawn by the world, the same after a reload, put back by Own, and stepped by Ctrl+Z
and Ctrl+Shift+Z. A piece layer's are read from the meshes, a picture layer's from the
picture laid on the bench. A set of layers is the ticks and depth saved under a name,
kept for the site too: saved, applied from the window and the ring, listed after a reload,
forgotten, and each step taken back by Ctrl+Z. A world layer's finer rows, one thing of it
each, hide one camera's cone while another's stands, and one place's picture alone.

Runs against a server of its own, so the site it draws is the code's whatever ran before.
"""

from __future__ import annotations

import re

import pytest
import windows
from doc_capture import moments
from garage import drawn, open_garage, pin, row, said
from playwright.sync_api import Page, expect
from rings import on_world
from viewer_ready import settled

UNIVERSE = "apothecary"
CHANGING = tuple(moments(".panel", "#status"))

# A point of the world, in page pixels, where the nearest mesh a ray from the camera
# meets, whatever the scope says, satisfies ``first``, and a mesh behind it satisfies
# ``behind``: found by casting through a grid of points, as a click there would, where
# nothing stands over the canvas. ``mode`` 'shell': the nearest is on a shell and a mesh
# behind it is on an inner shell; 'wall': the nearest is a wall and another piece is
# behind or inside it.
FIND = """(mode) => {
    const v = window.fractalViewer;
    const rect = v.canvas.getBoundingClientRect();
    const meshes = Object.values(v.meshByName);
    const node = (k) => v.renderNodeByKey[k];
    const shell = (k) => (node(k) && Number.isInteger(node(k).shell) ? node(k).shell : null);
    for (let gy = 0.1; gy < 0.95; gy += 0.02) {
        for (let gx = 0.05; gx < 0.95; gx += 0.02) {
            const x = rect.left + gx * rect.width, y = rect.top + gy * rect.height;
            if (document.elementFromPoint(x, y) !== v.canvas) continue;
            v.pointer.set(gx * 2 - 1, -(gy * 2 - 1));
            v.raycaster.setFromCamera(v.pointer, v.camera);
            const hits = v.raycaster.intersectObjects(meshes, false).map((h) => h.object.userData.key);
            const first = hits[0];
            if (!first) continue;
            if (mode === 'shell' && shell(first) !== null) {
                const behind = hits.find((k) => shell(k) !== null && shell(k) < shell(first));
                if (behind) return { x, y, first, behind, shell: shell(first), inner: shell(behind) };
            }
            if (mode === 'wall' && node(first)?.category === 'wall') {
                const behind = hits.find((k) => k !== first && !k.startsWith(first + '.'));
                if (behind) return { x, y, first, behind };
            }
        }
    }
    return null;
}"""

# The view turned, as a person orbits it, until a piece of one shell stands in front of
# a piece of the shell inside it: the camera on the line from the inner one's middle
# through the outer one's, beyond the outer by half again its size, looking at the
# inner. The two are the largest of the two innermost shells, so a grid of points finds
# the one over the other. At the opening view the shells are too sparse for that.
LINE_UP = """() => {
    const v = window.fractalViewer;
    const on = Object.entries(v.renderNodeByKey)
        .filter(([key, n]) => Number.isInteger(n.shell) && n.world_bounds && v.meshByName[key]);
    const middle = (n) => v.sceneAt(...n.world_bounds.min.map((m, i) => (m + n.world_bounds.max[i]) / 2));
    const across = (n) => Math.hypot(...n.world_bounds.max.map((m, i) => m - n.world_bounds.min[i]));
    const shells = [...new Set(on.map(([, n]) => n.shell))].sort((a, b) => a - b);
    if (shells.length < 2) return null;
    const largest = (s) => on.filter(([, n]) => n.shell === s).sort(([, a], [, b]) => across(b) - across(a))[0];
    const [[innerKey, inner], [outerKey, outer]] = [largest(shells[0]), largest(shells[1])];
    const from = middle(inner), through = middle(outer);
    const ray = through.clone().sub(from).normalize();
    v.orbitControls.target.copy(from);
    v.camera.position.copy(through.clone().addScaledVector(ray, 1.5 * across(outer)));
    v.orbitControls.update();
    v.invalidate();
    return { inner: innerKey, outer: outerKey };
}"""

# What the scope and the drawn world say, at once.
STATE = """() => {
    const v = window.fractalViewer;
    return { scope: v.pickScope.toJSON(), selected: v.selectedName,
             walls: document.getElementById('walls-toggle').checked };
}"""

# A mesh: whether the world draws it, and whether a cast reaches it.
MESH = """(key) => {
    const v = window.fractalViewer, mesh = v.meshByName[key];
    return { drawn: !!mesh && mesh.visible };
}"""

# Whether any ray of a grid over the canvas reaches the piece, as a click would.
REACHED = """(key) => {
    const v = window.fractalViewer, r = v.canvas.getBoundingClientRect();
    for (let i = 1; i < 64; i++) for (let j = 1; j < 64; j++) {
        const at = { clientX: r.left + (r.width * i) / 64, clientY: r.top + (r.height * j) / 64 };
        if (v.raycastHits(at).some((h) => h.object.userData.key === key)) return true;
    }
    return false;
}"""

# A point where a click picks `key`: of those a grid finds, the one nearest their middle.
PICKING = """(key) => {
    const v = window.fractalViewer, r = v.canvas.getBoundingClientRect();
    const over = [];
    for (let i = 1; i < 64; i++) for (let j = 1; j < 64; j++) {
        const at = { clientX: r.left + (r.width * i) / 64, clientY: r.top + (r.height * j) / 64 };
        if (document.elementFromPoint(at.clientX, at.clientY) !== v.canvas) continue;
        const pick = v.raycastPick(at);
        if (pick && pick.key === key) over.push({ x: at.clientX, y: at.clientY });
    }
    if (!over.length) return null;
    const mx = over.reduce((s, p) => s + p.x, 0) / over.length;
    const my = over.reduce((s, p) => s + p.y, 0) / over.length;
    return over.reduce((b, p) => (Math.hypot(p.x - mx, p.y - my) < Math.hypot(b.x - mx, b.y - my) ? p : b));
}"""

# What a click at a point would pick now.
PICK_AT = """([x, y]) => {
    const pick = window.fractalViewer.raycastPick({ clientX: x, clientY: y });
    return pick && pick.key ? pick.key : null;
}"""

# The level's grid: whether it is drawn, whether it is a machine's bed's, and how many
# build-volume boxes are drawn.
GRID = """() => {
    const v = window.fractalViewer;
    return { drawn: v.gridHelper.visible, bed: v.gridHelper.userData.path === v.focusPath.join('.'),
             volumes: Object.values(v.buildVolumeMeshByName).filter((m) => m.visible).length };
}"""

# A piece of the level that holds pieces of its own, and one of those.
NESTED = """() => {
    const v = window.fractalViewer;
    for (const [key, node] of Object.entries(v.renderNodeByKey)) {
        if (key.includes('.') || !node.children.length || !node.world_bounds) continue;
        const inner = node.children.find((c) => c.world_bounds);
        if (inner) return { outer: key, inner: `${key}.${inner.name}` };
    }
    return null;
}"""


@pytest.fixture(scope="module")
def url(start_server):
    return start_server()


def _universe(page: Page, url: str) -> None:
    page.goto(f"{url}/viewer/sites/{UNIVERSE}")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    settled(page)


def _lined_up(page: Page) -> dict:
    """The view turned until an outer shell's piece stands in front of an inner one's,
    and drawn so; where a click lands on the one in front, the other behind it."""
    assert page.evaluate(LINE_UP), "the site has fewer than two shells"
    settled(page)
    spot = page.evaluate(FIND, "shell")
    assert spot, "no point of the sphere where an outer shell stands in front of an inner one"
    return spot


def _tick(page: Page, layer: str, kind: str):
    """A layer's Shown or Selectable tick in the Layers window."""
    return page.locator(
        f".panel[data-panel='layers'] input[data-layer='{layer}'][data-kind='{kind}']"
    )


@pytest.mark.e2e
def test_with_the_outer_shell_not_selectable_a_click_on_it_selects_the_piece_behind(
    page: Page, url: str, walkthrough
):
    """A click where an outer shell's piece stands over
    an inner shell's selects the outer one; with the outer shell's Selectable ticked off
    in the Layers window it selects what is behind, the outer shell still drawn."""
    story = walkthrough(
        ordinal="40",
        slug="layers-and-depth",
        title="Layers and depth",
        intro=(
            "A click in the world selects the nearest thing under it. The universe is a "
            "sphere of shells. Where the view lines a piece of an outer shell up in "
            "front of a piece of an inner shell, the click selects the outer one. The "
            "Layers window, beside the world, says which layers a click may select, "
            "which layers the world draws, and how many levels down a click reaches. "
            "[docs/viewer.md](../docs/viewer.md#layers) is the reference."
        ),
        runtime=(
            "It drives a real browser against a real server of its own, on the universe as "
            "the code has it. The browser keeps what is chosen, as it keeps the reader's "
            "settings. Nothing is kept on the server."
        ),
        does_not_show=[
            "**Another browser.** The choice is this browser's own.",
            "**What changes on every run.** Moments are blanked in the pictures.",
        ],
        browser_suite_only=True,
    )
    _universe(page, url)
    windows.from_the_windows_menu(page, "layers")
    spot = _lined_up(page)
    outer = f"shell:{spot['shell']}"

    page.mouse.click(spot["x"], spot["y"])
    assert page.evaluate("() => window.fractalViewer.selectedName") == spot["first"]
    story.shows(
        "A click on the outer shell picks the outer shell's piece",
        "The Layers window is beside the world, with every layer shown and selectable. "
        "The view is turned until an outer shell's piece stands in front of an inner "
        "one. A click there selects the outer piece.",
        blank=CHANGING,
    )

    # The outer shell no longer selectable: still drawn, and the click passes through.
    _tick(page, outer, "selectable").uncheck()
    said(page, "a click passes through it")
    assert page.evaluate(MESH, spot["first"])["drawn"] is True
    assert page.evaluate(PICK_AT, [spot["x"], spot["y"]]) not in (None, spot["first"])
    page.mouse.click(spot["x"], spot["y"])
    picked = page.evaluate("() => window.fractalViewer.selectedName")
    assert picked != spot["first"]
    assert picked is not None
    shell = page.evaluate("(k) => window.fractalViewer.renderNodeByKey[k].shell", picked)
    assert shell != spot["shell"], (picked, shell)
    expect(_tick(page, outer, "shown")).to_be_checked()
    story.shows(
        "With the outer shell not selectable, the click selects what is behind",
        "The outer shell's Selectable is ticked off and its Shown is still on. The shell "
        "is drawn as it was, and the same click selects the piece behind it.",
        blank=CHANGING,
    )


@pytest.mark.e2e
def test_a_hidden_shell_is_not_drawn_and_not_hit_and_the_choice_survives_a_reload(
    page: Page, url: str
):
    """Shown ticked off on a shell: its meshes are not drawn and no ray reaches
    them; Selectable goes with it, and comes back with Shown ticked on again. The scope
    is the browser's own: after a reload the tick is still off."""
    _universe(page, url)
    windows.from_the_windows_menu(page, "layers")
    spot = _lined_up(page)
    outer = f"shell:{spot['shell']}"
    assert page.evaluate(REACHED, spot["first"]) is True

    _tick(page, outer, "shown").uncheck()
    said(page, "hidden")
    expect(_tick(page, outer, "selectable")).not_to_be_checked()
    assert page.evaluate(MESH, spot["first"])["drawn"] is False
    assert page.evaluate(REACHED, spot["first"]) is False
    settled(page)

    page.reload()
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    settled(page)
    assert outer in page.evaluate(STATE)["scope"]["hidden"]
    assert page.evaluate(MESH, spot["first"])["drawn"] is False
    windows.from_the_windows_menu(page, "layers")
    expect(_tick(page, outer, "shown")).not_to_be_checked()
    expect(_tick(page, outer, "selectable")).not_to_be_checked()

    _tick(page, outer, "shown").check()
    assert page.evaluate(MESH, spot["first"])["drawn"] is True
    expect(_tick(page, outer, "selectable")).to_be_checked()

    # A mesh whose node the level no longer holds, a stale one, is drawn and never
    # picked: what the scope cannot place is not picked past it.
    assert page.evaluate(REACHED, spot["first"]) is True
    page.evaluate("(k) => { delete window.fractalViewer.renderNodeByKey[k]; }", spot["first"])
    assert page.evaluate(MESH, spot["first"])["drawn"] is True
    assert page.evaluate(REACHED, spot["first"]) is False


@pytest.mark.e2e
def test_a_shell_s_row_says_what_the_sphere_calls_it(page: Page, url: str):
    """Layers' row for a shell is worded as the world's label on that shell is
    (orbits.js shellLabel): one name for one shell."""
    _universe(page, url)
    windows.from_the_windows_menu(page, "layers")
    rows = page.locator(".layers-table tr[data-row^='shell:'] > th")
    expect(rows.first).to_be_visible(timeout=10000)
    said = rows.all_inner_texts()
    shells = page.locator(".layers-table tr[data-row^='shell:']").evaluate_all(
        "(trs) => trs.map((tr) => Number(tr.dataset.row.slice('shell:'.length)))"
    )
    sphere = page.evaluate(
        """async (shells) => {
            const { shellLabel } = await import('/static/orbits.js');
            const v = window.fractalViewer;
            return shells.map((n) => shellLabel(n, v.sphereNodes()));
        }""",
        shells,
    )
    assert said == sphere and said[0] == "Shell 0 · built from nothing", (said, sphere)


@pytest.mark.e2e
def test_depth_two_lets_a_click_select_a_piece_of_a_piece(page: Page, url: str):
    """At depth 1 a piece that holds pieces is drawn as one; at depth 2 its own
    pieces are drawn inside it and a click on one selects it, from the Layers window's
    stepper and from the ring's View › Depth."""
    open_garage(page, url)
    nested = page.evaluate(NESTED)
    assert nested, "no piece of the level holds pieces of its own"
    assert page.evaluate("(k) => !!window.fractalViewer.meshByName[k]", nested["inner"]) is False

    windows.from_the_windows_menu(page, "layers")
    less = page.locator(".panel[data-panel='layers'] button[data-act='depth-less']")
    more = page.locator(".panel[data-panel='layers'] button[data-act='depth-more']")
    # At depth 1 the stepper's − is greyed as every control of the page is, saying why;
    # the window's buttons wear the page's controls, not the browser's own.
    expect(less).to_be_disabled()
    expect(less).to_have_attribute("aria-disabled", "true")
    expect(less).to_have_attribute("title", re.compile(r"^Disabled: the depth is 1, .*One level less"))
    expect(less).to_have_css("opacity", "0.45")
    for button in (more, page.locator(".panel[data-panel='layers'] button[data-act='reset']")):
        expect(button).to_have_css("background-color", "rgb(35, 40, 35)")
        expect(button).to_have_css("border-radius", "4px")
        expect(button).to_have_css("cursor", "pointer")
    more.click()
    said(page, "Depth: 2 levels")
    expect(less).to_be_enabled()
    expect(less).not_to_have_attribute("aria-disabled", "true")
    expect(less).to_have_attribute("title", re.compile(r"^One level less"))
    settled(page)
    assert page.evaluate("(k) => !!window.fractalViewer.meshByName[k]", nested["inner"]) is True
    spot = page.evaluate(PICKING, nested["inner"])
    assert spot, "no point of the canvas where a click picks the inner piece"
    page.mouse.click(spot["x"], spot["y"])
    assert page.evaluate("() => window.fractalViewer.selectedName") == nested["inner"]

    # Back to one level: the inner piece is gone from the world, and the choice is kept.
    page.locator(".panel[data-panel='layers'] button[data-act='depth-less']").click()
    said(page, "Depth: 1 level")
    settled(page)
    assert page.evaluate("(k) => !!window.fractalViewer.meshByName[k]", nested["inner"]) is False
    assert page.evaluate(STATE)["scope"]["depth"] == 1


@pytest.mark.e2e
def test_select_walls_is_the_wall_layers_selectable_tick_and_a_click_still_passes_a_wall(
    page: Page, url: str
):
    """A click passes through the garage's faded walls to what is behind; the
    View menu's Select walls and the Layers window's wall row are one tick, and ticked,
    a click picks the wall. The wall tick is the session's: a reload puts it back."""
    open_garage(page, url)
    windows.from_the_windows_menu(page, "layers")
    settled(page)
    spot = page.evaluate(FIND, "wall")
    assert spot, "no point of the world where a wall stands in front of a piece"
    wall = "system:building"  # the walls are the Building System's
    expect(_tick(page, wall, "selectable")).not_to_be_checked()
    page.mouse.click(spot["x"], spot["y"])
    assert page.evaluate("() => window.fractalViewer.selectedName") == spot["behind"]

    _tick(page, wall, "selectable").check()
    said(page, "Select walls: on")
    assert page.evaluate(STATE)["walls"] is True
    page.mouse.click(spot["x"], spot["y"])
    assert page.evaluate("() => window.fractalViewer.selectedName") == spot["first"]

    # The View menu's tick unticks the layer's.
    page.locator("#view-menu > summary").click()
    page.locator("#walls-toggle").uncheck()
    said(page, "Select walls: off")
    expect(_tick(page, wall, "selectable")).not_to_be_checked()
    # Folded away again: the Building System's row, the first, lies under the open menu.
    page.keyboard.press("Escape")
    expect(page.locator("#view-menu")).not_to_have_attribute("open", "")

    _tick(page, wall, "selectable").check()
    page.reload()
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    settled(page)
    assert page.evaluate(STATE)["walls"] is False


@pytest.mark.e2e
def test_the_alignment_grid_hidden_is_no_grid_on_a_machines_bed_either(page: Page, url: str):
    """The Alignment grid's Shown ticked off: the floor grid and the build volumes are not
    drawn, and a machine stepped into lays its bed's grid by the same tick, so none is
    drawn there either until the tick is on again."""
    open_garage(page, url)
    windows.from_the_windows_menu(page, "layers")
    assert page.evaluate(GRID)["drawn"] is True
    _tick(page, "grid", "shown").uncheck()
    said(page, "Alignment grid: hidden")
    seen = page.evaluate(GRID)
    assert seen["drawn"] is False and seen["volumes"] == 0, seen

    row(page, "printer_1").dblclick()
    said(page, "Stepped into printer_1")
    settled(page)
    seen = page.evaluate(GRID)
    assert seen["bed"] is True, seen
    assert seen["drawn"] is False, f"the bed's grid is drawn with the grid layer hidden: {seen}"

    _tick(page, "grid", "shown").check()
    seen = page.evaluate(GRID)
    assert seen["bed"] is True and seen["drawn"] is True, seen


@pytest.mark.e2e
def test_the_layers_are_the_systems_and_the_kinds_over_their_categories(page: Page, url: str):
    """The garage's Layers: its Systems, then the Kinds of its loose parts, each a heading
    over its categories' rows; the bench's boards (`category:electrical`) a row apart from
    the wiring's Electrical System. A Kind's Shown tick hides every one of its categories
    at once, and is half set when one of them alone is shown again. Stepped into the
    printer, the one System beneath it."""
    open_garage(page, url)
    windows.from_the_windows_menu(page, "layers")
    settled(page)
    rows = page.locator(".panel[data-panel='layers'] .layers-table tbody tr[data-row]")
    expect(rows.first).to_be_attached(timeout=10000)
    listed = rows.evaluate_all("(rows) => rows.map((r) => r.dataset.row)")
    assert listed[: listed.index("grid")] == [
        "system:building",
        "system:furniture",
        "system:machines",
        "system:mechanical",
        "system:electrical",
        "system:plumbing",
        "kind:electronics",
        "category:electrical",
        "category:electronics",
        "kind:test-pieces",
        "category:calibration",
        "category:coupon",
        "kind:things",
        "category:furniture",
    ], listed

    _tick(page, "kind:electronics", "shown").uncheck()
    said(page, "Electronics: hidden, and a click passes through it")
    for layer in ("category:electrical", "category:electronics"):
        expect(_tick(page, layer, "shown")).not_to_be_checked()
    expect(_tick(page, "system:electrical", "shown")).to_be_checked()
    hidden = page.evaluate(
        "() => ['arduino_uno', 'electrical'].map((k) => window.fractalViewer.meshByName[k]?.visible)"
    )
    assert hidden == [False, True], hidden

    _tick(page, "category:electrical", "shown").check()
    heading = _tick(page, "kind:electronics", "shown")
    assert heading.evaluate("(box) => [box.checked, box.indeterminate]") == [False, True]
    _tick(page, "kind:electronics", "shown").check()
    expect(_tick(page, "category:electronics", "shown")).to_be_checked()

    page.goto(f"{url}/viewer/sites/garage?focus=printer_1")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    settled(page)
    windows.from_the_windows_menu(page, "layers")
    rows = page.locator(".panel[data-panel='layers'] .layers-table tbody tr[data-row]")
    listed = rows.evaluate_all("(rows) => rows.map((r) => r.dataset.row)")
    assert listed[: listed.index("grid")] == ["system:machines"], listed


# The garage's furniture: the bench, the shelving and the router's stand, which wear their
# System's colour (no part of their own, no state).
FURNITURE = "system:furniture"

# Each top-level mesh of a layer as the world draws it: its colour, its opacity against the
# opacity it was made with, and whether it is drawn see-through where it was made solid.
LOOK = """(layer) => {
    const v = window.fractalViewer;
    return Object.keys(v.meshByName).filter((k) => !k.includes('.') && v.renderNodeByKey[k]?.layer === layer).sort().map((k) => {
        const m = v.meshByName[k], solid = m.userData.solid;
        return { key: k, colour: '#' + m.material.color.getHexString(), opacity: m.material.opacity / solid.opacity,
                 seenThrough: m.material.transparent && !m.material.depthWrite, madeSolid: !solid.transparent || solid.depthWrite };
    });
}"""


# Every top-level mesh of a layer drawn at an opacity of itself, read on another page.
AT_OPACITY = (
    "([layer, opacity]) => { const looks = ("
    + LOOK
    + ")(layer); return looks.length > 0 && looks.every((l) => Math.abs(l.opacity - opacity) < 1e-6); }"
)


def _look(page: Page, layer: str, kind: str):
    """A layer's colour box, opacity slider or Own in the Layers window."""
    return page.locator(f".panel[data-panel='layers'] [data-layer='{layer}'][data-kind='{kind}']")


def _drawn_at(page: Page, layer: str, colour: str, opacity: float) -> None:
    """Every top-level piece of `layer` is drawn in `colour` at `opacity` of itself."""
    looks = page.evaluate(LOOK, layer)
    assert looks, f"no piece of {layer} is drawn"
    for look in looks:
        assert look["colour"] == colour, looks
        assert abs(look["opacity"] - opacity) < 1e-6, looks
        # Below 1 it is drawn see-through, and what stands behind it is drawn too.
        if opacity < 1:
            assert look["seenThrough"], looks
        else:
            assert look["seenThrough"] is not look["madeSolid"], looks


def _step(page: Page, keys: str, words: str) -> None:
    """Ctrl+Z or Ctrl+Shift+Z pressed with the world in focus, and what the status line says."""
    page.locator("#viewer-canvas").focus()
    page.keyboard.press(keys)
    said(page, words)


@pytest.fixture
def looks_put_back(page: Page):
    """After the test, the garage's layers back to the table's own on every server it set
    one on (`put_back(url)`), so no later test meets them."""
    servers = []
    yield servers.append
    for server in servers:
        page.request.delete(f"{server}/sites/garage/layers")


@pytest.mark.e2e
def test_a_piece_layer_s_colour_and_opacity_are_kept_for_the_site(
    page: Page, url: str, looks_put_back
):
    """The Furniture row's slider and colour box draw the bench, the shelving and the
    router's stand at half opacity in the colour chosen, and another browser on the site
    draws them so as the surfaces' stream tells it. A reload draws them so, from the
    server. Ctrl+Z and Ctrl+Shift+Z step the change. The ring's Opacity steps it again
    and its Colour brings the row's colour box in front. Own puts both back."""
    looks_put_back(url)
    other = page.context.new_page()
    open_garage(other, url)
    other.wait_for_function("() => window.fractalViewer.looksTold.readyState === 1")
    open_garage(page, url)
    windows.from_the_windows_menu(page, "layers")
    settled(page)
    own = page.evaluate(LOOK, FURNITURE)[0]["colour"]
    _drawn_at(page, FURNITURE, own, 1)
    expect(_look(page, FURNITURE, "own")).to_be_disabled()

    _look(page, FURNITURE, "opacity").fill("50")
    said(page, "Furniture: drawn at 50 %, kept for garage")
    _drawn_at(page, FURNITURE, own, 0.5)
    other.wait_for_function(AT_OPACITY, arg=[FURNITURE, 0.5], timeout=10000)
    other.close()
    _look(page, FURNITURE, "colour").fill("#ff8800")
    said(page, "Furniture: coloured #ff8800, kept for garage")
    _drawn_at(page, FURNITURE, "#ff8800", 0.5)
    expect(
        page.locator(".panel[data-panel='layers'] tr[data-row='system:furniture'] .layers-colour")
    ).to_have_value("#ff8800")
    expect(
        page.locator(".panel[data-panel='layers'] tr[data-look='system:furniture'] output")
    ).to_have_text("50 %")
    expect(_look(page, FURNITURE, "own")).to_be_enabled()

    # Done in the world: Ctrl+Z sends what the layer had before, Ctrl+Shift+Z the change.
    _step(page, "Control+z", "Undid: Furniture: coloured #ff8800, kept for garage")
    _drawn_at(page, FURNITURE, own, 0.5)
    _step(page, "Control+Shift+z", "Redid: Furniture: coloured #ff8800, kept for garage")
    _drawn_at(page, FURNITURE, "#ff8800", 0.5)

    # Kept by the server: a reload draws it so, and the row says so.
    page.reload()
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    settled(page)
    _drawn_at(page, FURNITURE, "#ff8800", 0.5)
    windows.from_the_windows_menu(page, "layers")
    expect(_look(page, FURNITURE, "opacity")).to_have_value("50")
    expect(_look(page, FURNITURE, "colour")).to_have_value("#ff8800")

    # The ring: Opacity's steps, and Colour, which brings the row's colour box in front.
    on_world(page, "View", "Layers", "Systems", "Furniture", "Opacity", "25 %")
    said(page, "Furniture: drawn at 25 %, kept for garage")
    _drawn_at(page, FURNITURE, "#ff8800", 0.25)
    on_world(page, "View", "Layers", "Systems", "Furniture", "Colour")
    said(page, "Furniture: its colour box is in front in Layers")
    focused = "() => [document.activeElement.className, document.activeElement.dataset.layer]"
    assert page.evaluate(focused) == ["layers-colour", FURNITURE]

    # Own: the table's colour, drawn whole, and Own greyed again.
    _look(page, FURNITURE, "own").click()
    said(page, "Furniture: its own colour, drawn whole, kept for garage")
    _drawn_at(page, FURNITURE, own, 1)
    expect(_look(page, FURNITURE, "own")).to_be_disabled()
    _step(page, "Control+z", "Undid: Furniture: its own colour, drawn whole")
    _drawn_at(page, FURNITURE, "#ff8800", 0.25)


@pytest.mark.e2e
def test_a_picture_layer_s_opacity_is_kept_and_drawn_over_the_bench(
    page: Page, base_url: str, fixture_picture, leaves_garage_as_found, looks_put_back
):
    """The Pictures row's slider draws the picture laid on the bench at half its own
    opacity, and its colour box gives the row and the ring its colour. Ctrl+Z and
    Ctrl+Shift+Z step it. A reload draws it so, and Own puts it back."""
    looks_put_back(base_url)
    pin(page, base_url, "workbench", fixture_picture, mm_across=1800)
    open_garage(page, base_url)
    page.wait_for_function(
        "() => window.apothecaryPictures.state().some((e) => e.host === 'workbench' && e.mat)",
        timeout=5000,
    )
    windows.from_the_windows_menu(page, "layers")

    def mat() -> dict:
        return drawn(page, "workbench")["mat"]

    assert mat()["opacity"] == 0.5, "a picture is seen through at half"

    _look(page, "pictures", "opacity").fill("50")
    said(page, "Pictures: drawn at 50 %, kept for garage")
    assert mat()["opacity"] == 0.25 and mat()["visible"]
    _look(page, "pictures", "colour").fill("#00ccff")
    said(page, "Pictures: coloured #00ccff, kept for garage")
    pictures_row = page.locator(".panel[data-panel='layers'] tr[data-row='pictures']")
    expect(pictures_row).to_have_attribute("data-colour", "#00ccff")

    _step(page, "Control+z", "Undid: Pictures: coloured #00ccff")
    expect(pictures_row).not_to_have_attribute("data-colour", "#00ccff")
    _step(page, "Control+z", "Undid: Pictures: drawn at 50 %")
    assert mat()["opacity"] == 0.5
    _step(page, "Control+Shift+z", "Redid: Pictures: drawn at 50 %")
    assert mat()["opacity"] == 0.25

    page.reload()
    page.wait_for_function(
        "() => window.apothecaryPictures.state().some((e) => e.host === 'workbench' && e.mat)",
        timeout=10000,
    )
    assert mat()["opacity"] == 0.25
    windows.from_the_windows_menu(page, "layers")
    expect(_look(page, "pictures", "opacity")).to_have_value("50")
    _look(page, "pictures", "own").click()
    said(page, "Pictures: its own colour, drawn whole, kept for garage")
    assert mat()["opacity"] == 0.5


# Whether each top-level piece of a layer is drawn.
DRAWN_OF = """(layer) => {
    const v = window.fractalViewer;
    return Object.keys(v.meshByName).filter((k) => !k.includes('.') && v.renderNodeByKey[k]?.layer === layer)
        .map((k) => v.meshByName[k].visible);
}"""


def _sets(page: Page, what: str):
    """The Layers window's sets line: its choice, name box, Save or Forget."""
    return page.locator(f".panel[data-panel='layers'] .layers-set-{what}")


@pytest.fixture
def sets_put_back(page: Page):
    """After the test, every set the garage keeps forgotten on every server it saved one on
    (`put_back(url)`), so no later test meets them."""
    servers = []
    yield servers.append
    for server in servers:
        kept = page.request.get(f"{server}/sites/garage/layers").json()["layer_settings"]
        for name in kept.get("sets", {}):
            page.request.delete(f"{server}/sites/garage/layers/sets/{name}")


@pytest.mark.e2e
def test_a_set_of_layers_is_saved_applied_kept_and_forgotten(page: Page, url: str, sets_put_back):
    """Furniture hidden at depth 2, saved as Bench only: the choice shows it chosen. A tick
    changed afterwards shows none chosen, and choosing the set puts the ticks and depth back,
    which Ctrl+Z takes back and Ctrl+Shift+Z puts again. After a reload the set is listed
    and chosen, and the ring's View › Layers › Sets applies it too. Forget forgets it, and
    Ctrl+Z keeps it again. The ring's Save, with no name typed, brings the name box in
    front."""
    sets_put_back(url)
    open_garage(page, url)
    windows.from_the_windows_menu(page, "layers")
    settled(page)
    expect(_sets(page, "choice")).to_be_disabled()
    expect(_sets(page, "choice")).to_have_value("")
    expect(_sets(page, "forget")).to_be_disabled()
    assert all(page.evaluate(DRAWN_OF, FURNITURE))

    _tick(page, FURNITURE, "shown").uncheck()
    page.locator(".panel[data-panel='layers'] button[data-act='depth-more']").click()
    said(page, "Depth: 2 levels")
    _sets(page, "name").fill("Bench only")
    _sets(page, "save").click()
    said(page, "Set saved: Bench only, kept for garage")
    expect(_sets(page, "choice")).to_have_value("Bench only")
    expect(_sets(page, "name")).to_have_value("")
    expect(_sets(page, "forget")).to_be_enabled()
    kept = page.request.get(f"{url}/sites/garage/layers").json()["layer_settings"]["sets"]
    assert kept == {"Bench only": {"depth": 2, "hidden": [FURNITURE], "unselectable": []}}

    # A tick changed afterwards: none chosen, Forget greyed.
    _tick(page, FURNITURE, "shown").check()
    expect(_sets(page, "choice")).to_have_value("")
    expect(_sets(page, "forget")).to_be_disabled()
    assert all(page.evaluate(DRAWN_OF, FURNITURE))

    # Chosen, the set is applied and its ticks and depth worn. It is done in the world.
    _sets(page, "choice").select_option("Bench only")
    said(page, "Set applied: Bench only")
    expect(_tick(page, FURNITURE, "shown")).not_to_be_checked()
    expect(page.locator(".panel[data-panel='layers'] .layers-depth-value")).to_have_text("2")
    assert not any(page.evaluate(DRAWN_OF, FURNITURE))
    _step(page, "Control+z", "Undid: Set applied: Bench only")
    expect(_tick(page, FURNITURE, "shown")).to_be_checked()
    expect(_sets(page, "choice")).to_have_value("")
    _step(page, "Control+Shift+z", "Redid: Set applied: Bench only")
    expect(_sets(page, "choice")).to_have_value("Bench only")

    # Kept for the site: listed after a reload, and chosen, the ticks being this browser's.
    page.reload()
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    settled(page)
    windows.from_the_windows_menu(page, "layers")
    expect(_sets(page, "choice")).to_have_value("Bench only")
    assert _sets(page, "choice").locator("option").all_inner_texts() == [
        "None chosen",
        "Bench only",
    ]

    # The ring applies it as the choice does.
    _tick(page, FURNITURE, "shown").check()
    expect(_sets(page, "choice")).to_have_value("")
    on_world(page, "View", "Layers", "Sets", "Bench only")
    said(page, "Set applied: Bench only")
    expect(_tick(page, FURNITURE, "shown")).not_to_be_checked()

    # Forgotten, and kept again by Ctrl+Z.
    _sets(page, "forget").click()
    said(page, "Set forgotten: Bench only")
    expect(_sets(page, "choice")).to_have_value("")
    expect(_sets(page, "choice")).to_be_disabled()
    assert page.request.get(f"{url}/sites/garage/layers").json()["layer_settings"]["sets"] == {}
    _step(page, "Control+z", "Undid: Set forgotten: Bench only")
    expect(_sets(page, "choice")).to_have_value("Bench only")
    kept = page.request.get(f"{url}/sites/garage/layers").json()["layer_settings"]["sets"]
    assert list(kept) == ["Bench only"]

    # The ring's Save with no name typed: the name box in front.
    on_world(page, "View", "Layers", "Sets", "Save")
    said(page, "Type a name for the set in Layers")
    focused = "() => document.activeElement.className"
    assert page.evaluate(focused) == "layers-set-name"


def _laid(page: Page, url: str, camera: str, picture: str) -> str:
    """A picture taken by ``camera`` through the server, as Take picture keeps one: laid
    where the camera looks. The host it lies on."""
    taken = page.request.post(
        f"{url}/sites/garage/views", data={"camera": camera, "picture": picture}
    )
    assert taken.status == 201, taken.text()
    return taken.json()["host"]


@pytest.mark.e2e
def test_one_camera_s_cone_and_one_place_s_picture_each_have_a_row_of_their_own(
    page: Page, base_url: str, fixture_picture, leaves_garage_as_found
):
    """Two cameras, one above the bench and one above the floor, each with a picture. The
    Picture cones row of the first hides its cone while the second's stands, and the
    Pictures row of the bench hides the picture laid there while the floor's stays. Hiding
    the Pictures layer and showing it again leaves the bench's tick as it was. The ring's
    Pictures › Cones › Each shows the first camera's cone again, and Only this hides it
    once more."""
    added = [
        page.request.post(f"{base_url}/sites/garage/cameras", data={"host": host}).json()
        for host in ("workbench", "")
    ]
    bench, floor = (answer["camera"]["name"] for answer in added)
    assert _laid(page, base_url, bench, fixture_picture) == "workbench"
    other = _laid(page, base_url, floor, fixture_picture)
    assert other != "workbench"
    open_garage(page, base_url)
    page.wait_for_function(
        """(hosts) => hosts.every((h) => window.apothecaryPictures.state()
            .some((e) => e.host === h && e.mat && e.mat.cone))""",
        arg=["workbench", other],
        timeout=10000,
    )

    def cone(host: str) -> bool:
        return drawn(page, host)["mat"]["drawn"]["cone"]

    def laid(host: str) -> bool:
        return drawn(page, host)["mat"]["drawn"]["picture"]

    windows.from_the_windows_menu(page, "layers")
    listed = page.locator(".panel[data-panel='layers'] tr.layers-finer[data-row]").evaluate_all(
        "(rows) => rows.map((r) => r.dataset.row)"
    )
    place = f"pictures:place:{other or '@floor'}"
    for listed_row in (
        f"pictures:{bench}",
        f"pictures:{floor}",
        "pictures:place:workbench",
        place,
        f"picture-cones:{bench}",
        f"picture-cones:{floor}",
        f"picture-shapes:{bench}",
        f"video:{floor}",
    ):
        assert listed_row in listed, (listed_row, listed)

    _tick(page, f"picture-cones:{bench}", "shown").uncheck()
    said(page, f"Picture cones › {bench}: hidden")
    assert (cone("workbench"), cone(other)) == (False, True)
    assert (laid("workbench"), laid(other)) == (True, True)

    _tick(page, "pictures:place:workbench", "shown").uncheck()
    said(page, "Pictures › workbench: hidden")
    assert (laid("workbench"), laid(other)) == (False, True)
    # The layer hidden and shown again: the bench's row keeps its tick.
    _tick(page, "pictures", "shown").uncheck()
    assert (laid("workbench"), laid(other)) == (False, False)
    _tick(page, "pictures", "shown").check()
    expect(_tick(page, "pictures:place:workbench", "shown")).not_to_be_checked()
    assert (laid("workbench"), laid(other)) == (False, True)

    # The ring: the first camera's cone shown again, then alone of the cones' rows hidden.
    on_world(page, "View", "Layers", "World", "Pictures", "Cones", "Each", bench, "Shown")
    said(page, f"Picture cones › {bench}: shown")
    assert (cone("workbench"), cone(other)) == (True, True)
    on_world(page, "View", "Layers", "World", "Pictures", "Cones", "Each", floor, "Only this")
    said(page, f"Picture cones › {floor} alone of its set shown")
    assert (cone("workbench"), cone(other)) == (False, True)
