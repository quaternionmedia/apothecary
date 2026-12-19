"""The Set window: a part that is a set of items composed in the page, an item added,
removed, chosen, moved and turned (apothecary/static/widgets/set.js, GET /parts/{name}/set).

In the universe, `badge_set` selected and ⊞ Windows › Set opened: its badges listed as
the server answers them, one chosen by its button or by a click on it in the world and
outlined on the piece where the part says it stands, moved and turned by typing, and the
Badge window composing the one chosen. The single badge is no set, and the window says
so.

Runs against a server of its own. No real port is opened.
"""

from __future__ import annotations

import json

import pytest
import windows
from garage import row, select, to_site
from playwright.sync_api import Page, expect

DRAWN_MS = 60000
SET = "() => window.apothecarySet && window.apothecarySet.state()"
BADGE = "() => window.apothecaryBadge && window.apothecaryBadge.state()"
VARIANT = "() => window.fractalViewer.variantByPart.badge_set || null"
STAGED = "() => window.fractalViewer.partStages[window.fractalViewer.editorTarget.key].staged"
# The chosen item's outline on the piece, as its box in the part's own frame, read back
# off the mesh the way the page put it there.
OUTLINE = """() => {
    const v = window.fractalViewer, d = v.problemsDrawn;
    if (!d || d.mesh !== v.meshByName.badge_set) return null;
    const line = d.group.children.find((each) => each.userData.chosen !== undefined);
    if (!line) return null;
    d.mesh.geometry.computeBoundingBox();
    const b = d.mesh.geometry.boundingBox, p = line.geometry.attributes.position, xs = [], ys = [];
    for (let i = 0; i < p.count; i++) { xs.push(p.getX(i) - b.min.x); ys.push(b.max.z - p.getZ(i)); }
    return { index: line.userData.chosen, min: [Math.min(...xs), Math.min(...ys)], max: [Math.max(...xs), Math.max(...ys)] };
}"""
# Where an item's middle is on the screen, through the page's own camera.
ON_SCREEN = """(index) => {
    const v = window.fractalViewer, mesh = v.meshByName.badge_set, item = v.partSays.set.items[index];
    mesh.geometry.computeBoundingBox();
    const b = mesh.geometry.boundingBox;
    const at = mesh.localToWorld(mesh.position.clone().set(b.min.x + item.middle[0], b.max.y, b.max.z - item.middle[1]));
    at.project(v.camera);
    const r = v.canvas.getBoundingClientRect();
    return { x: r.left + (at.x + 1) / 2 * r.width, y: r.top + (1 - at.y) / 2 * r.height };
}"""


# Each problem's mark of the set: the badge it is about, where the mark stands along Y in
# the part's frame, and that badge's far edge. Marks that stand together are drawn as one
# count, so a mark is read where it stands and not where it is seen.
MARKS_STAND = """() => {
    const v = window.fractalViewer, said = v.partSays, shown = v.problemsDrawn.marks;
    const problems = said.problems.filter((p) => p.where && Number.isInteger(p.badge));
    return [...document.querySelectorAll('.world-badge.problem-mark')].map((el, n) => {
        const badge = problems[n].badge;
        return { badge, y: Number(el.dataset.at.split(',')[1]), edge: said.set.items[badge].max[1] };
    });
}"""


@pytest.fixture(scope="module")
def url(base_url, start_server):
    return start_server()


def _served(page: Page) -> dict:
    """The set as the server answers it for what the editor has staged."""
    staged = page.evaluate(STAGED)
    return page.evaluate(
        "(q) => fetch('/parts/badge_set/set?params=' + encodeURIComponent(q)).then((r) => r.json())",
        json.dumps(staged),
    )["set"]


def _set_window(page: Page, url: str):
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    to_site(page, "apothecary")
    expect(row(page, "badge_set")).to_be_visible(timeout=20000)
    select(page, "badge_set")
    windows.from_the_windows_menu(page, "set")
    window = windows.panel(page, "set")
    expect(window.locator(".set-head")).to_contain_text("badge_set", timeout=20000)
    return window


def _typed(box, value: str) -> None:
    box.click()
    box.press("Control+a")
    box.press_sequentially(value, delay=40)


@pytest.mark.e2e
def test_a_set_s_badges_are_its_grid_s_cells_listed_chosen_moved_and_turned(page: Page, url: str):
    """The window lists the badges the server answers, and the part's own fields that lay
    them out. Badge 2 chosen is outlined where the part says it stands. Its move typed is
    its `at`, staged at its place alone, drawn, and the outline moves with it. A turn is
    its `turn`. A batch's badges are its grid's cells: no + or −, and its rows typed
    make the cells."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    window = _set_window(page, url)
    served = _served(page)
    assert (served["field"], served["item"]) == ("badges", "badge")
    items = window.locator(".set-item")
    expect(items).to_have_count(len(served["items"]))
    assert page.evaluate(SET)["labels"] == [item["label"] for item in served["items"]]
    shown = window.locator(".set-fields .param").evaluate_all(
        "(all) => all.map((x) => x.dataset.field)"
    )
    assert shown == served["layout"]
    items.nth(1).click()
    expect(items.nth(1)).to_have_attribute("aria-pressed", "true")
    page.wait_for_function(f"() => ({OUTLINE})()?.index === 1", timeout=20000)
    outline = page.evaluate(OUTLINE)
    for edge in ("min", "max"):
        assert outline[edge] == pytest.approx(served["items"][1][edge], abs=0.05)
    before = page.evaluate(VARIANT)
    _typed(window.locator(".set-placing .param[data-field='at'] .param-coord").nth(1), "6")
    page.wait_for_function(f"() => ({STAGED})().badges[1]?.at[1] === 6", timeout=20000)
    assert page.evaluate(STAGED)["badges"][0] is None
    page.wait_for_function(
        f"(before) => ({VARIANT})() && ({VARIANT})() !== before", arg=before, timeout=DRAWN_MS
    )
    moved = _served(page)
    assert moved["items"][1]["at"] == [0, 6]
    assert moved["items"][1]["middle"][1] == served["items"][1]["middle"][1] + 6
    page.wait_for_function(
        f"(y) => Math.abs((({OUTLINE})()?.min[1] ?? -99) - y) < 0.05",
        arg=moved["items"][1]["min"][1],
        timeout=DRAWN_MS,
    )
    _typed(window.locator(".set-placing .param[data-field='turn'] .param-number"), "30")
    page.wait_for_function(f"() => ({STAGED})().badges[1]?.turn === 30", timeout=20000)
    assert [b and b["turn"] for b in page.evaluate(STAGED)["badges"]] == [None, 30]
    expect(window.locator(".set-add, .set-remove")).to_have_count(0)
    _typed(window.locator(".set-fields .param[data-field='rows'] .param-number"), "2")
    expect(window.locator(".set-item")).to_have_count(6, timeout=DRAWN_MS)
    assert page.evaluate(SET)["labels"] == ["😀", "🤖", "🚀", "😀", "🤖", "🚀"]
    assert page.evaluate(STAGED)["badges"][1]["turn"] == 30
    assert errors == [], errors


@pytest.mark.e2e
def test_a_badge_clicked_in_the_world_is_chosen_and_the_badge_window_composes_it(
    page: Page, url: str
):
    """A click on the third badge of the set selected chooses it: its button pressed, its
    outline drawn, and the Badge window on badge 3 of 3. A face pressed there changes
    that badge alone: the list staged holds it at its place, and the other cells stay
    the grid's."""
    # Made on either machine, so the router's marks are drawn: each stands behind its
    # badge, clear of it, and the click meant for a badge reaches it.
    window = _set_window(page, url)
    page.wait_for_function("() => window.fractalViewer.partSays?.set?.items?.length === 3")
    # Marks that stand together are drawn as one, so they are counted, not looked at.
    expect(page.locator(".world-badge.problem-mark")).not_to_have_count(0, timeout=20000)
    stand = page.evaluate(MARKS_STAND)
    assert stand and all(each["y"] > each["edge"] for each in stand), stand
    at = page.evaluate(ON_SCREEN, 2)
    page.mouse.click(at["x"], at["y"])
    page.wait_for_function(f"() => ({SET})().place === 2", timeout=20000)
    expect(window.locator(".set-item").nth(2)).to_have_attribute("aria-pressed", "true")
    assert page.evaluate("() => window.fractalViewer.selectedName") == "badge_set"
    page.wait_for_function(f"() => ({OUTLINE})()?.index === 2", timeout=20000)
    windows.from_the_windows_menu(page, "badge")
    badge = windows.panel(page, "badge")
    expect(badge.locator(".badge-what")).to_contain_text(
        "badge 3 of 3, the emoji 🚀", timeout=20000
    )
    shown = badge.locator(".badge-fields .param").evaluate_all(
        "(all) => all.map((x) => x.dataset.field)"
    )
    assert "emoji" in shown and "kind" not in shown and "tool" not in shown
    badge.locator(".badge-kind[data-kind='face']").click()
    expect(page.locator("#status")).to_contain_text("badge_set:", timeout=DRAWN_MS)
    page.wait_for_function(f"() => ({STAGED})().badges[2].kind === 'face'", timeout=DRAWN_MS)
    kinds = [each and each["kind"] for each in page.evaluate(STAGED)["badges"]]
    assert kinds == [None, None, "face"]
    assert page.evaluate(BADGE)["place"] == 2


@pytest.mark.e2e
def test_one_plate_s_marks_are_the_set_and_the_single_badge_is_no_set(page: Page, url: str):
    """`made` set to one plate in the window: the items are the plate's marks, as the
    server answers them. The single badge selected, the Set window does not apply, and
    says why in the server's words."""
    window = _set_window(page, url)
    window.locator(".set-fields .param[data-field='made'] select").select_option(label="plate")
    page.wait_for_function(f"() => ({SET})().field === 'marks'", timeout=DRAWN_MS)
    served = _served(page)
    assert served["item"] == "mark"
    assert page.evaluate(SET)["labels"] == [item["label"] for item in served["items"]]
    expect(window.locator(".set-what")).to_contain_text("3 marks, made as one plate")
    select(page, "badge")
    page.wait_for_function(
        "() => (window.fractalViewer.whyNot('set') || '').includes('badge is no set')",
        timeout=20000,
    )
    assert page.evaluate(SET)["field"] is None


@pytest.mark.e2e
def test_two_words_typed_make_a_ring_and_one_letter_is_made_a_path_from_an_svg_file(
    page: Page, url: str, tmp_path
):
    """One plate laid round a ring, `LOVE HOME` typed in the Set window's words: HOME in
    the middle and LOVE's letters round it, each an item of its own. The O chosen, the
    Badge window makes it a path, and an SVG file's paths are read into it: that mark
    alone is held at its place in the list staged."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    window = _set_window(page, url)
    window.locator(".set-fields .param[data-field='made'] select").select_option(label="plate")
    page.wait_for_function(f"() => ({SET})().field === 'marks'", timeout=DRAWN_MS)
    window.locator(".set-fields .param[data-field='lay'] select").select_option(label="ring")
    ring = window.locator(".set-fields .param[data-field='ring_word'] .param-text")
    expect(ring).to_be_visible(timeout=DRAWN_MS)
    _typed(ring, "LOVE")
    _typed(window.locator(".set-fields .param[data-field='centre_word'] .param-text"), "HOME")
    page.wait_for_function(
        f"() => JSON.stringify(({SET})().labels) === JSON.stringify(['HOME','L','O','V','E'])",
        timeout=DRAWN_MS,
    )
    expect(window.locator(".set-add, .set-remove")).to_have_count(0)
    served = _served(page)
    assert served["grid"] is True and [i["held"] for i in served["items"]] == [False] * 5
    window.locator(".set-item").nth(2).click()
    windows.from_the_windows_menu(page, "badge")
    badge = windows.panel(page, "badge")
    expect(badge.locator(".badge-what")).to_contain_text("mark 3 of 5", timeout=20000)
    badge.locator(".badge-kind[data-kind='path']").click()
    page.wait_for_function(f"() => ({STAGED})().marks[2]?.kind === 'path'", timeout=DRAWN_MS)
    svg = tmp_path / "heart.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><path d="M 10 30 A 20 20 0 0 1 50 30 '
        'A 20 20 0 0 1 90 30 Q 90 60 50 90 Q 10 60 10 30 Z"/></svg>'
    )
    badge.locator(".param[data-field='d'] .param-file input").set_input_files(str(svg))
    page.wait_for_function(
        f"() => ({STAGED})().marks[2]?.d?.startsWith('M 10 30 A 20 20')", timeout=DRAWN_MS
    )
    staged = page.evaluate(STAGED)["marks"]
    assert staged[:2] == [None, None] and len(staged) == 3
    page.wait_for_function(
        "() => (window.fractalViewer.partSaysOf('badge_set')?.set?.items || [])[2]?.held === true",
        timeout=DRAWN_MS,
    )
    assert errors == [], errors


# How wide a field's box is against its window: (box, window) in pixels.
WIDTHS = """(sel) => {
    const box = document.querySelector(sel);
    const holder = box.closest('.panel') || box.closest('#part-params');
    return [box.getBoundingClientRect().width, holder.getBoundingClientRect().width];
}"""


@pytest.mark.e2e
def test_the_ring_word_and_the_middle_word_are_two_fields_each_as_wide_as_its_window(
    page: Page, url: str
):
    """A ring of twelve emoji and a middle word with a space, each typed in a field of its
    own in the Set window, make twelve marks round the middle word. Each field's box takes
    three quarters of its window's width or more, in the Set window and in Parameters, and widens with it."""
    window = _set_window(page, url)
    window.locator(".set-fields .param[data-field='made'] select").select_option(label="plate")
    page.wait_for_function(f"() => ({SET})().field === 'marks'", timeout=DRAWN_MS)
    window.locator(".set-fields .param[data-field='lay'] select").select_option(label="ring")
    ring = window.locator(".set-fields .param[data-field='ring_word'] .param-text")
    middle = window.locator(".set-fields .param[data-field='centre_word'] .param-text")
    expect(ring).to_be_visible(timeout=DRAWN_MS)
    _typed(ring, "🤰🩺🫀🥁🌍♟🤰🩺🫀🥁🌍♟")
    _typed(middle, "FAMILY 27")
    try:
        page.wait_for_function(f"() => ({SET})().labels.length === 13", timeout=DRAWN_MS)
    except Exception:
        staged = page.evaluate(STAGED)
        pytest.fail(f"SAID {page.evaluate(f'() => ({SET})().labels')} {staged.get('ring_word')!r} {staged.get('centre_word')!r} {staged.get('made')} {staged.get('lay')} | {page.locator('#status').inner_text()}")
    labels = page.evaluate(f"() => ({SET})().labels")
    assert labels[0] == "FAMILY 27" and "".join(labels[1:]) == "🤰🩺🫀🥁🌍♟🤰🩺🫀🥁🌍♟", labels
    for field in ("ring_word", "centre_word"):
        for where in (".panel[data-panel='set'] .set-fields", "#part-params"):
            box, whole = page.evaluate(WIDTHS, f"{where} .param[data-field='{field}'] .param-text")
            assert box > 0.75 * whole, (field, where, box, whole)
    # Narrowed and widened again, the box follows its window.
    sel = ".panel[data-panel='set'] .set-fields .param[data-field='ring_word'] .param-text"
    wide = page.evaluate(WIDTHS, sel)[0]
    page.set_viewport_size({"width": 960, "height": 800})
    # The windows are laid out again once the page has its new size.
    page.wait_for_function(f"(w) => ({WIDTHS})({sel!r})[0] < w", arg=wide, timeout=10000)
    narrow, whole = page.evaluate(WIDTHS, sel)
    page.set_viewport_size({"width": 1280, "height": 800})
    assert narrow < wide and narrow > 0.75 * whole, (wide, narrow, whole)


@pytest.mark.e2e
def test_a_piece_kept_at_its_own_numbers_opens_at_them_and_its_word_can_be_cut(page: Page, url: str):
    """The badges site's set kept as one plate, a ring of stars round ONE: selected after
    a reload, its editor stages the kept numbers rather than the part's own, the Set
    window lists the plate's marks as the server answers them for those numbers, and the
    Badge window says the middle word can be cut on the router."""
    kept = {
        "made": "plate", "plate": "round", "width": 54, "lay": "ring", "ring_word": "⭐", "centre_word": "ONE",
        "ring_count": 6, "ring_size": 6, "centre_size": 7,
    }  # fmt: skip
    put = page.request.put(f"{url}/sites/badges/nodes/set/built", data={"params": kept})
    assert put.ok, put.text()
    try:
        page.goto(f"{url}/viewer/sites/badges")
        expect(row(page, "set")).to_be_visible(timeout=20000)
        select(page, "set")
        windows.from_the_windows_menu(page, "set")
        window = windows.panel(page, "set")
        page.wait_for_function(f"() => ({SET})()?.field === 'marks'", timeout=DRAWN_MS)
        staged = page.evaluate(STAGED)
        assert {name: staged[name] for name in kept} == kept
        served = _served(page)
        page.wait_for_function(
            f"(labels) => JSON.stringify(({SET})().labels) === JSON.stringify(labels)",
            arg=[item["label"] for item in served["items"]],
            timeout=DRAWN_MS,
        )
        word = [item["label"] for item in served["items"]].index("ONE")
        window.locator(".set-item").nth(word).click()
        windows.from_the_windows_menu(page, "badge")
        badge = windows.panel(page, "badge")
        expect(badge.locator(".badge-head")).to_contain_text("the word ONE", timeout=DRAWN_MS)
        expect(badge.locator(".badge-head")).to_contain_text("or cut on the router")
    finally:
        page.request.delete(f"{url}/sites/badges/nodes/set/built")
