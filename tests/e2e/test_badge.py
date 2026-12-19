"""The Badge window: parts/badge composed in the page, a face, the word or an emoji
picked, the word typed, what is wrong with it as drawn listed, and the badge drawn made
on a machine (apothecary/static/widgets/badge.js).

In the universe, where every part stands, the badge selected and ⊞ Windows › Badge
opened: its three kinds and six faces, read from the server, a face and the word each a
cell of its ring's Part › View › Badge, staged in its editor and drawn at once; the word's text, font and size the Parameters
window's own controls, staged there too and drawn once they rest; ⚒ Cut greyed for a
word, in the part's own words; ⚒ Print and ⚒ Cut taking the badge drawn to the garage,
its printer's or router's window, as ⚒ Make does, the Machine view laid out round it; and
the tour going on with the badge handed over, from Compose a badge to Print a part or Cut
a part, and over a reload.

Runs against a server of its own, the scripted OrcaSlicer its slicer, nothing pinned:
the garage's printer and router open as the garage plans them. No real port is opened.
"""

from __future__ import annotations

import re

import pytest
import rings
import windows
from garage import row, select, to_site
from playwright.sync_api import Page, expect
from slicer_helpers import write_fake_orcaslicer

DRAWN_MS = 60000
BADGE = "badge"
STATE = "() => window.apothecaryBadge && window.apothecaryBadge.state()"
VARIANT = "() => window.fractalViewer.variantByPart.badge || null"


@pytest.fixture(scope="module")
def url(base_url, start_server, tmp_path_factory):
    """This module's own server, the scripted OrcaSlicer its slicer. ``base_url`` is
    asked for only so that with no server to run against this is skipped, as every
    browser test is."""
    orca = write_fake_orcaslicer(tmp_path_factory.mktemp("orca"))
    return start_server({"APOTHECARY_ORCASLICER": str(orca)})


def _badge_window(page: Page, url: str):
    """The universe, the badge selected and the Badge window opened from ⊞ Windows,
    showing the badge."""
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    to_site(page, "apothecary")
    expect(row(page, BADGE)).to_be_visible(timeout=20000)
    select(page, BADGE)
    windows.from_the_windows_menu(page, "badge")
    window = windows.panel(page, "badge")
    try:
        expect(window.locator(".badge-head")).to_contain_text(BADGE, timeout=20000)
    except AssertionError:
        said = page.evaluate(
            "() => ({ html: document.querySelector(\".panel[data-panel='badge']\")?.innerHTML,"
            " selected: window.fractalViewer.selectedName, status: document.getElementById('status').textContent,"
            " shown: window.apothecaryPanels.state('badge') })"
        )
        pytest.fail(f"the Badge window did not show the badge: {said}")
    return window


def _in_the_garage(page: Page) -> None:
    """The garage opened by ⚒ Print or ⚒ Cut, or the status line's words saying why not."""
    try:
        page.wait_for_function("() => window.fractalViewer.siteName === 'garage'", timeout=20000)
    except Exception:
        said = page.locator("#status").inner_text()
        pytest.fail(f"the garage did not open; the status line says: {said}")


@pytest.mark.e2e
def test_a_face_picked_is_staged_and_drawn_and_its_button_says_its_ring_cell(page: Page, url: str):
    """😉 pressed stages the face wink in the badge's editor and draws it, a variant of the
    badge in the world, the button pressed marked; each face's button wears the address
    of its cell, Part › View › Badge › it."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    window = _badge_window(page, url)
    faces = window.locator(".badge-face")
    expect(faces).to_have_count(6)
    assert faces.evaluate_all("(b) => b.map((x) => x.dataset.face)") == [
        "open",
        "smile",
        "neutral",
        "wink",
        "frown",
        "grin",
    ]
    # The kinds, the faces and the sizes are the server's answer of what a badge can be.
    served = page.evaluate("() => fetch('/parts/badge/composing').then((r) => r.json())")
    kinds = window.locator(".badge-kind")
    assert kinds.evaluate_all("(b) => b.map((x) => x.dataset.kind)") == [
        kind["name"] for kind in served["composing"]["kinds"]
    ]
    assert [face["name"] for face in served["composing"]["faces"]] == faces.evaluate_all(
        "(b) => b.map((x) => x.dataset.face)"
    )
    expect(window.locator(".badge-face[data-face='smile']")).to_have_attribute(
        "aria-pressed", "true"
    )
    window.locator(".badge-face[data-face='wink']").click()
    expect(page.locator("#status")).to_contain_text("badge: 😉 wink drawn", timeout=DRAWN_MS)
    page.wait_for_function(VARIANT, timeout=DRAWN_MS)
    assert page.evaluate(STATE)["staged"]["face"] == "wink"
    expect(window.locator(".badge-face[data-face='wink']")).to_have_attribute(
        "aria-pressed", "true"
    )
    # The face's own number is the Parameters window's control, here too.
    expect(window.locator(".badge-fields .param[data-field='diameter']")).to_be_visible()
    # Each face's button says its cell of the ring, once the ring is resolved.
    page.wait_for_function(
        "() => /⌗\\d+/.test(document.querySelector(\".badge-face[data-face='grin']\").title)",
        timeout=20000,
    )
    assert errors == [], errors


@pytest.mark.e2e
def test_the_word_is_typed_drawn_and_greyed_for_the_router_in_the_part_s_words(
    page: Page, url: str
):
    """✎ Word: the word's text, font and size shown, the text typed key by key staged in
    Parameters too, every key kept in the Badge window's field, and drawn once the controls
    rest; ⚒ Cut greyed, its tip the part's refusal."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    window = _badge_window(page, url)
    window.locator(".badge-kind[data-kind='word']").click()
    expect(page.locator("#status")).to_contain_text("badge: the word drawn", timeout=DRAWN_MS)
    for field in ("text", "font", "text_size"):
        expect(window.locator(f".badge-fields .param[data-field='{field}']")).to_be_visible()
    cut = window.locator(".badge-make[data-make='router']")
    expect(cut).to_be_disabled()
    # The part's refusal, then the address of ⚒ Cut's cell once the ring is resolved.
    expect(cut).to_have_attribute(
        "title",
        re.compile(
            r"^Disabled: a word is printed, not cut: its letters are a font's outlines, which the router's one end mill cannot follow -- choose a face to cut, or make the word on a printer( · ⌗\d+)?$"
        ),
    )
    expect(window.locator(".badge-make[data-make='printer']")).to_be_enabled()
    before = page.evaluate(VARIANT)
    text = window.locator(".badge-fields .param[data-field='text'] input")
    text.click()
    text.press("Control+a")
    text.press_sequentially("HI MOM", delay=60)
    expect(text).to_have_value("HI MOM")
    assert page.evaluate(
        "() => document.activeElement?.closest(\".panel[data-panel='badge']\") !== null"
    ), "a key typed in the Badge window moved the cursor out of it"
    expect(window.locator(".badge-what")).to_contain_text("the word HI MOM")
    page.wait_for_function(f"() => ({VARIANT})() && ({VARIANT})() !== {before!r}", timeout=DRAWN_MS)
    assert page.evaluate(STATE)["staged"]["text"] == "HI MOM"
    # Staged in the part's editor, so Parameters says the same.
    staged = page.evaluate(
        "() => window.fractalViewer.partStages[window.fractalViewer.editorTarget.key].staged.text"
    )
    assert staged == "HI MOM"
    assert errors == [], errors


@pytest.mark.e2e
def test_another_piece_selected_before_the_controls_rest_stays_selected(page: Page, url: str):
    """A diameter typed, then another piece selected before the controls rest: what
    waited to be drawn is let go, so the selection stays where the person put it and the
    window, greyed, says why it has nothing for that piece."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    window = _badge_window(page, url)
    diameter = window.locator(".badge-fields .param[data-field='diameter'] input.param-number")
    diameter.click()
    diameter.press("Control+a")
    diameter.press_sequentially("41")
    select(page, "dust_port")
    page.wait_for_timeout(1500)  # past the window's rest, 700 ms
    assert page.evaluate("() => window.fractalViewer.selectedName") == "dust_port"
    expect(window.locator(".panel-off")).to_have_text(
        "dust_port is no badge: the Badge window composes parts/badge."
    )
    expect(window.locator(".badge-none")).to_be_hidden()
    assert errors == [], errors


@pytest.mark.e2e
def test_cut_takes_a_face_drawn_to_the_garage_s_router_and_writes_its_toolpath(
    page: Page, url: str
):
    """A face drawn, ⚒ Cut: the garage opened with the variant drawn, cnc_router's Cut
    window in front, badge under makes, its toolpath written as the variant drawn -- a
    groove for its smile -- and nothing armed or started."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    window = _badge_window(page, url)
    window.locator(".badge-face[data-face='frown']").click()
    expect(page.locator("#status")).to_contain_text("badge: 🙁 frown drawn", timeout=DRAWN_MS)
    page.wait_for_function(VARIANT, timeout=DRAWN_MS)
    variant = page.evaluate(VARIANT)
    window.locator(".badge-make[data-make='router']").click()
    _in_the_garage(page)
    try:
        expect(page.locator("#status")).to_contain_text("kept and chosen", timeout=DRAWN_MS)
    except AssertionError:
        card = page.evaluate(
            "() => ({ part: document.querySelector('#print-part')?.value,"
            " said: document.querySelector('#print-slice-said')?.innerText,"
            " machine: window.fractalViewer.machine && { path: window.fractalViewer.machine.path,"
            " kind: window.fractalViewer.machine.handle?.kind?.() } })"
        )
        pytest.fail(f"no toolpath was kept: the page's errors {errors}, the Cut card {card}")
    machine = windows.machine(page)
    expect(machine.locator("#print-title")).to_have_text("Cut from here")
    expect(machine.locator("#print-part")).to_have_value(BADGE)
    said = machine.locator("#print-slice-said")
    expect(said).to_contain_text(f"badge (the variant {variant[:8]}) toolpath for cnc_router")
    expect(said).to_contain_text("groove of 12 strokes")
    # The toolpath written is drawn, all of it, with nothing more pressed.
    expect(machine.locator("#print-preview-said")).to_contain_text("all of it", timeout=10000)
    assert page.evaluate("() => window.fractalViewer.machine.armed") in (False, None)
    # The garage has no badge to compose: the Machine view is laid out, the Badge window
    # not left over it with nothing to show, and Selected says the router.
    page.wait_for_function(
        "() => !window.apothecaryPanels.isOpen('badge')"
        " && window.fractalViewer.selectedName === 'cnc_router'",
        timeout=15000,
    )
    expect(machine.locator("#print-part")).to_be_visible()
    assert errors == [], errors


@pytest.mark.e2e
def test_the_garage_s_own_toolpath_makes_the_face_drawn_elsewhere_and_says_so(
    page: Page, url: str
):
    """The garage opened from the banner, not by ⚒ Cut: its router's Toolpath makes the
    badge as the variant drawn in the universe, by the rule ⚒ Make follows, and the Cut
    window's as line says so. A part with no variant drawn is said as saved."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    window = _badge_window(page, url)
    window.locator(".badge-face[data-face='frown']").click()
    expect(page.locator("#status")).to_contain_text("badge: 🙁 frown drawn", timeout=DRAWN_MS)
    page.wait_for_function(VARIANT, timeout=DRAWN_MS)
    variant = page.evaluate(VARIANT)
    to_site(page, "garage")
    _in_the_garage(page)
    assert page.evaluate(VARIANT) is None  # this site draws no variant of the badge
    page.wait_for_function(
        "() => window.fractalViewer.openMachine('cnc_router')"
        " && window.fractalViewer.machine?.handle?.kind() === 'router'",
        timeout=20000,
    )
    machine = windows.machine(page)
    assert page.evaluate("() => window.fractalViewer.machine.handle.print.choose('badge')")
    as_row = machine.locator("#print-as-row")
    expect(as_row).to_be_visible()
    expect(machine.locator("#print-as-said")).to_have_text(
        f"the variant drawn in apothecary ({variant[:8]})"
    )
    done = page.evaluate("() => window.fractalViewer.machine.handle.print.slice('badge')")
    assert "refused" not in done, done
    said = machine.locator("#print-slice-said")
    expect(said).to_contain_text(f"badge (the variant {variant[:8]}) toolpath for cnc_router")
    assert page.evaluate("() => window.fractalViewer.machine.handle.print.choose('router_coupon')")
    expect(machine.locator("#print-as-said")).to_have_text("the part as saved")
    assert errors == [], errors


@pytest.mark.e2e
def test_the_tour_s_cut_a_part_opens_the_garage_with_the_face_drawn_and_toolpath_cuts_it(
    page: Page, url: str
):
    """A face drawn in the universe, then the tour's Cut a part, which stands in the
    garage: the variant drawn goes with it, so badge under makes and Toolpath write the
    face drawn, not the part as saved."""
    window = _badge_window(page, url)
    window.locator(".badge-face[data-face='frown']").click()
    expect(page.locator("#status")).to_contain_text("badge: 🙁 frown drawn", timeout=DRAWN_MS)
    page.wait_for_function(VARIANT, timeout=DRAWN_MS)
    variant = page.evaluate(VARIANT)
    staged = page.evaluate("() => window.fractalViewer.stageJourney('cut', 'toolpath')")
    assert not staged["refused"], staged
    _in_the_garage(page)
    assert page.evaluate(VARIANT) == variant
    assert f"variant=badge%3A{variant}" in page.evaluate("() => location.search")
    assert page.evaluate("() => window.fractalViewer.machine.handle.print.choose('badge')")
    machine = windows.machine(page)
    machine.locator("#print-slice").click()
    said = machine.locator("#print-slice-said")
    expect(said).to_contain_text(
        f"badge (the variant {variant[:8]}) toolpath for cnc_router", timeout=DRAWN_MS
    )
    expect(machine.locator("#print-preview-said")).to_contain_text("all of it", timeout=10000)


@pytest.mark.e2e
def test_cut_a_part_goes_on_with_the_badge_cut_handed_to_the_router(page: Page, url: str):
    """A face drawn and ⚒ Cut, then the tour's Cut a part stepped through: the badge stays
    under makes with its toolpath chosen, where the journey would name router_coupon, and
    the tour says so; router_coupon chosen under makes by hand, the journey stages its
    own again."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    window = _badge_window(page, url)
    window.locator(".badge-face[data-face='frown']").click()
    expect(page.locator("#status")).to_contain_text("badge: 🙁 frown drawn", timeout=DRAWN_MS)
    page.wait_for_function(VARIANT, timeout=DRAWN_MS)
    variant = page.evaluate(VARIANT)
    window.locator(".badge-make[data-make='router']").click()
    _in_the_garage(page)
    expect(page.locator("#status")).to_contain_text("kept and chosen", timeout=DRAWN_MS)
    machine = windows.machine(page)
    wrote = f"badge (the variant {variant[:8]}) toolpath for cnc_router"
    expect(machine.locator("#print-slice-said")).to_contain_text(wrote)
    kept = machine.locator("#print-pick").input_value()
    assert kept
    for stage in ("toolpath", "see", "needs", "cut", "measure"):
        staged = page.evaluate(f"() => window.fractalViewer.stageJourney('cut', '{stage}')")
        assert not staged["refused"], (stage, staged)
        expect(machine.locator("#print-part")).to_have_value(BADGE)
        assert machine.locator("#print-pick").input_value() == kept, (stage, staged)
        if stage == "toolpath":
            assert any("badge stays under makes" in line for line in staged["did"]), staged
            # The stage says what is so of the badge, not what to press to get there.
            handed = "badge is under makes in the router's Cut window, and its toolpath is written."
            assert staged["words"].startswith(handed), staged
            assert handed in staged["said"] and "Choose the part" not in staged["said"], staged
            assert (staged["follows"], staged["inPlaceOf"]) == (BADGE, "router_coupon"), staged
    assert page.evaluate("() => window.fractalViewer.feedback.part()") == BADGE
    # Another part chosen under makes: the journey stages its own.
    assert page.evaluate("() => window.fractalViewer.machine.handle.print.choose('router_coupon')")
    staged = page.evaluate("() => window.fractalViewer.stageJourney('cut', 'toolpath')")
    expect(machine.locator("#print-part")).to_have_value("router_coupon")
    assert not any("stays under makes" in line for line in staged["did"]), staged
    assert "words" not in staged and "Choose the part under makes" in staged["said"], staged
    assert errors == [], errors


@pytest.mark.e2e
def test_the_tour_on_compose_a_badge_goes_on_to_cut_a_part_when_cut_is_pressed(
    page: Page, url: str
):
    """The Tour box on Compose a badge, a face drawn, ⚒ Cut: the garage opened and the box
    gone on to Cut a part › Toolpath with the router's Cut window in front, the badge under
    makes, its toolpath written as the variant drawn and drawn, all of it."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    page.evaluate("() => window.apothecaryTourPop.openOn('compose', 'pick')")
    page.wait_for_function("() => window.fractalViewer.siteName === 'apothecary'", timeout=20000)
    window = windows.panel(page, "badge")
    window.locator(".badge-face[data-face='frown']").click()
    expect(page.locator("#status")).to_contain_text("badge: 🙁 frown drawn", timeout=DRAWN_MS)
    page.wait_for_function(VARIANT, timeout=DRAWN_MS)
    variant = page.evaluate(VARIANT)
    window.locator(".badge-make[data-make='router']").click()
    _in_the_garage(page)
    page.wait_for_function(
        "() => window.fractalViewer.journey?.id === 'cut'"
        " && window.fractalViewer.journey.step === 'toolpath'",
        timeout=DRAWN_MS,
    )
    machine = windows.machine(page)
    expect(machine.locator("#print-part")).to_be_visible()
    expect(machine.locator("#print-part")).to_have_value(BADGE)
    expect(machine.locator("#print-slice-said")).to_contain_text(
        f"badge (the variant {variant[:8]}) toolpath for cnc_router", timeout=DRAWN_MS
    )
    expect(machine.locator("#print-preview-said")).to_contain_text("all of it", timeout=10000)
    kept = machine.locator("#print-pick").input_value()
    # A reload: the box takes the page to the stage again, the badge still what it is of.
    page.reload()
    page.wait_for_function(
        "() => window.fractalViewer?.journey?.id === 'cut'"
        " && window.fractalViewer.machine?.handle?.print?.part?.() === 'badge'",
        timeout=DRAWN_MS,
    )
    machine = windows.machine(page)
    expect(machine.locator("#print-part")).to_have_value(BADGE)
    expect(machine.locator("#print-pick")).to_have_value(kept, timeout=15000)
    # The box done taking the page there: a › pressed while it is on its way is not taken.
    expect(page.locator("#tour-pop")).not_to_have_class(re.compile(r"\bbusy\b"), timeout=DRAWN_MS)
    page.locator("#tour-pop .tour-pop-next").click()
    page.wait_for_function("() => window.fractalViewer.journey?.step === 'see'", timeout=DRAWN_MS)
    expect(machine.locator("#print-part")).to_have_value(BADGE)
    # The badge's path is drawn on the router's table, where the garage's router_coupon
    # stands: the coupon is not drawn while the path is, selected or not, and the status
    # line says so. The router itself stays.
    not_drawn = (
        "(key) => window.fractalViewer.underPath.has(key)"
        " && window.fractalViewer.meshByName[key].visible === false"
    )
    page.wait_for_function(not_drawn, arg="router_coupon", timeout=DRAWN_MS)
    expect(page.locator("#status")).to_contain_text(
        "router_coupon, standing there, is not drawn while the path is."
    )
    assert not page.evaluate("() => window.fractalViewer.underPath.has('cnc_router')")
    assert page.evaluate("() => window.fractalViewer.meshByName.cnc_router.visible")
    page.evaluate("() => window.fractalViewer.selectPath('router_coupon')")
    page.wait_for_timeout(500)
    assert page.evaluate(not_drawn, "router_coupon")
    # Level a bed between, on the printer, then Cut a part again: the router's hand-over
    # is its own, and the badge is still what Cut a part goes on with. Level a bed's
    # Print stage names bed_shims under makes, whatever the Print window made last.
    page.evaluate("() => window.apothecaryTourPop.openOn('level', 'print')")
    page.wait_for_function(
        "() => window.fractalViewer.journey?.id === 'level'"
        " && window.fractalViewer.machine?.path === 'printer_1'",
        timeout=DRAWN_MS,
    )
    expect(windows.machine(page).locator("#print-part")).to_have_value("bed_shims", timeout=15000)
    # The world goes to the printer with the journey, and the coupon is drawn again.
    expect(page.locator("#tour-pop .tour-pop-did")).to_contain_text(
        "printer_1 framed in the world", timeout=DRAWN_MS
    )
    assert not page.evaluate("() => window.fractalViewer.underPath.has('router_coupon')")
    assert page.evaluate("() => window.fractalViewer.meshByName.router_coupon.visible")
    page.evaluate("() => window.apothecaryTourPop.openOn('cut', 'see')")
    page.wait_for_function(
        "() => window.fractalViewer.journey?.id === 'cut'"
        " && window.fractalViewer.machine?.handle?.print?.part?.() === 'badge'",
        timeout=DRAWN_MS,
    )
    expect(windows.machine(page).locator("#print-pick")).to_have_value(kept, timeout=15000)
    assert errors == [], errors


@pytest.mark.e2e
def test_a_face_s_size_is_staged_with_the_tool_that_cuts_it_and_drawn(page: Page, url: str):
    """small pressed stages a face 20 mm across with the numbers the part gives for it,
    its 2 mm end mill among them, and draws it; the size pressed is marked, and its tool
    and hanging hole are controls of the window."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    window = _badge_window(page, url)
    sizes = window.locator(".badge-size")
    assert sizes.evaluate_all("(b) => b.map((x) => x.dataset.size)") == [
        "tiny",
        "small",
        "medium",
        "large",
    ]
    expect(window.locator(".badge-size[data-size='large']")).to_have_attribute(
        "aria-pressed", "true"
    )
    window.locator(".badge-size[data-size='small']").click()
    expect(page.locator("#status")).to_contain_text(
        "badge: small, 20 mm across, drawn. The router cuts it with a 2 mm end mill.",
        timeout=DRAWN_MS,
    )
    page.wait_for_function(VARIANT, timeout=DRAWN_MS)
    staged = page.evaluate(STATE)["staged"]
    assert {k: float(staged[k]) for k in ("diameter", "tool", "stroke", "hang_hole", "skin")} == {
        "diameter": 20.0,
        "tool": 2.0,
        "stroke": 2.0,
        "hang_hole": 2.0,
        "skin": 0.3,
    }
    expect(window.locator(".badge-size[data-size='small']")).to_have_attribute(
        "aria-pressed", "true"
    )
    for field in ("diameter", "tool", "hang_hole"):
        expect(window.locator(f".badge-fields .param[data-field='{field}']")).to_be_visible()
    # The face drawn is 20 mm across in the world.
    size = page.evaluate(
        """() => { const v = window.fractalViewer, mesh = v.meshByName.badge;
            mesh.geometry.computeBoundingBox(); const b = mesh.geometry.boundingBox;
            return [b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z].map((n) => Math.round(n * 10) / 10).sort((a, b) => a - b); }"""
    )
    assert size == [2.0, 20.0, 20.0], size
    assert errors == [], errors


@pytest.mark.e2e
def test_the_coupon_s_own_path_is_drawn_on_the_coupon_where_it_stands(page: Page, url: str):
    """Cut a part on the garage's planned router, the coupon under makes: its toolpath is
    drawn with its z 0 at the top of the coupon standing on the table, and the coupon is
    seen through with its path in it, not hidden and not a second plate beside the path."""
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    page.evaluate("() => window.apothecaryTourPop.openOn('cut', 'toolpath')")
    page.wait_for_function(
        "() => window.fractalViewer.journey?.id === 'cut'"
        " && window.fractalViewer.machine?.path === 'cnc_router'",
        timeout=DRAWN_MS,
    )
    machine = windows.machine(page)
    expect(machine.locator("#print-part")).to_have_value("router_coupon", timeout=15000)
    machine.locator("#print-slice").click()
    expect(machine.locator("#print-preview-said")).to_contain_text(
        "drawn on router_coupon, where it stands in the working area", timeout=DRAWN_MS
    )
    page.wait_for_function(
        "() => window.fractalViewer.ownPath.has('router_coupon')", timeout=DRAWN_MS
    )
    placed = page.evaluate(
        """() => { const v = window.fractalViewer, m = v.marks.cnc_router.marks,
            coupon = v.renderNodeByKey.router_coupon, router = v.renderNodeByKey.cnc_router,
            mesh = v.meshByName.router_coupon;
          return { top: router.position.z + m.volume().min.z + m.toolpath().origin.z,
                   stands: coupon.world_bounds.max[2], visible: mesh.visible,
                   through: mesh.userData.passThrough === true,
                   under: v.underPath.has('router_coupon') }; }"""
    )
    assert placed["top"] == pytest.approx(placed["stands"]), placed
    assert placed["visible"] and placed["through"] and not placed["under"], placed
    # The coupon moved off its path is the same part in a second place: not drawn.
    page.evaluate(
        """() => { const v = window.fractalViewer, node = v.renderNodeByKey.router_coupon;
            node.position.x += 200; v.recomputeWorldBounds(node); v.rebuildSingleMesh(node);
            v.fadeUnderPaths(); }"""
    )
    moved = page.evaluate(
        """() => { const v = window.fractalViewer;
            return { own: v.ownPath.has('router_coupon'), under: v.underPath.has('router_coupon'),
                     visible: v.meshByName.router_coupon.visible }; }"""
    )
    assert moved == {"own": False, "under": True, "visible": False}, moved


@pytest.mark.e2e
def test_selected_says_where_a_machine_s_working_volume_comes_from(page: Page, url: str):
    """The router with no board: Selected says its working volume is the site's figure,
    from its part, that its controller's travel is drawn in its place once polled, and
    that a router built otherwise keeps its own numbers. The printer's says where a slice
    is laid."""
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    page.evaluate("() => window.fractalViewer.selectPath('cnc_router')")
    said = page.locator("[data-facts='volume-from']")
    expect(page.locator("[data-facts='volume']")).to_have_text("400 × 600 × 80", timeout=15000)
    # A router no board is pinned to is a router by the site's plan: its volume is its
    # working area, as its Machine calls it.
    expect(page.locator("#selected-body")).to_contain_text("Working area:")
    expect(said).to_contain_text("The site's figure, from parts/anolex_4060_evo_ultra_2.")
    expect(said).to_contain_text("Its controller's travel ($130 to $132) is drawn in its place")
    expect(said).to_contain_text("keeps its own numbers in Parameters (Keep here)")
    page.evaluate("() => window.fractalViewer.selectPath('printer_1')")
    expect(said).to_contain_text("The site's figure, from parts/ender3.", timeout=15000)
    expect(said).to_contain_text("the plate kept with Here (Bed › Fixes)")


@pytest.mark.e2e
def test_a_router_kept_with_a_longer_table_is_drawn_so_and_let_go(page: Page, url: str):
    """cnc_router's numbers opened, a longer working area, table and base staged, Keep
    here: the router is drawn at them, its working volume with it, Selected says they are
    kept for it in this site, and another page opened on the garage sees the same. The
    part's own lets them go."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    page.evaluate("() => window.fractalViewer.selectPath('cnc_router')")
    staged = page.evaluate(
        """async () => { const v = window.fractalViewer;
            const target = await v.editorOn('cnc_router', { focus: false });
            const stage = v.partStages[target.key];
            Object.assign(stage.staged, { work_y: 800, table_y: 900, frame_d: 1150 });
            return Object.keys(stage.staged).sort(); }"""
    )
    assert {"work_x", "work_y", "work_z", "table_x", "table_y", "frame_w", "frame_d"} <= set(staged)
    try:
        page.locator("#keep-here-btn").click()
        expect(page.locator("#status")).to_contain_text(
            "cnc_router is kept as it is built, in garage", timeout=DRAWN_MS
        )
        expect(page.locator("#status")).to_contain_text("frame_d 1150")
        expect(page.locator("[data-facts='volume']")).to_have_text("400 × 800 × 80", timeout=15000)
        expect(page.locator("[data-facts='volume-from']")).to_contain_text(
            "Kept for cnc_router as it is built, in this site."
        )
        # Drawn at its numbers: the base 220 mm deeper than the part as shipped.
        page.wait_for_function(
            """() => { const v = window.fractalViewer, n = v.renderNodeByKey.cnc_router;
                return n && n.params && n.params.frame_d === 1150
                    && Math.abs((n.footprint.max[1] - n.footprint.min[1]) - 1241.5) < 0.6; }""",
            timeout=DRAWN_MS,
        )
        # For everyone: a page opened afresh has it from the server.
        other = page.context.new_page()
        other.goto(f"{url}/viewer/sites/garage")
        other.wait_for_function(
            "() => window.fractalViewer?.renderNodeByKey?.cnc_router?.build_volume?.[1] === 800",
            timeout=DRAWN_MS,
        )
        other.close()
    finally:
        page.evaluate("() => window.fractalViewer.forgetBuilt('cnc_router')")
        page.wait_for_function(
            "() => window.fractalViewer.renderNodeByKey?.cnc_router?.build_volume?.[1] === 600",
            timeout=DRAWN_MS,
        )
    assert errors == [], errors


@pytest.mark.e2e
def test_the_shims_ride_printer_1_s_bed_where_it_is_drawn(page: Page, url: str):
    """printer_1 with no board is drawn at its part's own axes, its bed forward of where
    its frame has it. The shims standing on that bed are drawn the same way forward, so
    they stay at the middle of the bed as it is drawn, where a slice's path is."""
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    page.wait_for_function(
        "() => window.fractalViewer.meshByName.bed_shims?.userData.rides !== undefined",
        timeout=DRAWN_MS,
    )
    rode = page.evaluate(
        """() => { const v = window.fractalViewer, node = v.renderNodeByKey.printer_1,
            frame = v.frameOf('printer_1', node), shims = v.renderNodeByKey.bed_shims,
            mesh = v.meshByName.bed_shims;
          return { bed: v.bedOffsetOf('printer_1', frame), rides: mesh.userData.rides,
                   stock: v.stockOn('printer_1'), y: shims.position.y, drawn: -mesh.position.z,
                   deep: (shims.world_bounds.max[1] - shims.world_bounds.min[1]) / 2 }; }"""
    )
    assert rode["stock"] == ["bed_shims"], rode
    assert rode["bed"] != 0, rode
    assert rode["rides"] == pytest.approx(-rode["bed"]), rode
    # Drawn the bed's offset along Y from where the site has it; the node has not moved.
    assert rode["drawn"] == pytest.approx(rode["y"] + rode["deep"] + rode["bed"], abs=1.0), rode


@pytest.mark.e2e
def test_the_tour_on_compose_a_badge_goes_on_to_print_a_part_when_print_is_pressed(
    page: Page, url: str
):
    """The Tour box on Compose a badge, the word drawn, ⚒ Print: the garage opened and the
    box gone on to Print a part › Slice with the printer's Print window in front, the badge
    under makes where the journey names footpedal, sliced as the variant drawn."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    page.evaluate("() => window.apothecaryTourPop.openOn('compose', 'pick')")
    page.wait_for_function("() => window.fractalViewer.siteName === 'apothecary'", timeout=20000)
    window = windows.panel(page, "badge")
    window.locator(".badge-kind[data-kind='word']").click()
    expect(page.locator("#status")).to_contain_text("badge: the word drawn", timeout=DRAWN_MS)
    page.wait_for_function(VARIANT, timeout=DRAWN_MS)
    variant = page.evaluate(VARIANT)
    window.locator(".badge-make[data-make='printer']").click()
    _in_the_garage(page)
    page.wait_for_function(
        "() => window.fractalViewer.journey?.id === 'make'"
        " && window.fractalViewer.journey.step === 'slice'",
        timeout=DRAWN_MS,
    )
    machine = windows.machine(page)
    expect(machine.locator("#print-title")).to_have_text("Print from here")
    expect(machine.locator("#print-part")).to_be_visible()
    expect(machine.locator("#print-part")).to_have_value(BADGE)
    expect(machine.locator("#print-slice-said")).to_contain_text(
        f"badge (the variant {variant[:8]}) sliced", timeout=DRAWN_MS
    )
    assert errors == [], errors


@pytest.mark.e2e
def test_print_takes_the_word_drawn_to_the_garage_s_printer_and_slices_it(page: Page, url: str):
    """The word drawn, ⚒ Print: the garage opened with the variant drawn, printer_1's
    Print window in front, badge under makes and sliced as the variant drawn."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    window = _badge_window(page, url)
    window.locator(".badge-kind[data-kind='word']").click()
    expect(page.locator("#status")).to_contain_text("badge: the word drawn", timeout=DRAWN_MS)
    page.wait_for_function(VARIANT, timeout=DRAWN_MS)
    variant = page.evaluate(VARIANT)
    window.locator(".badge-make[data-make='printer']").click()
    _in_the_garage(page)
    expect(page.locator("#status")).to_contain_text("kept and chosen", timeout=DRAWN_MS)
    machine = windows.machine(page)
    expect(machine.locator("#print-title")).to_have_text("Print from here")
    expect(machine.locator("#print-part")).to_have_value(BADGE)
    expect(machine.locator("#print-slice-said")).to_contain_text(
        f"badge (the variant {variant[:8]}) sliced"
    )
    assert errors == [], errors


def _typed(window, field: str, value: str) -> None:
    """A number typed into one of the Badge window's own controls."""
    box = window.locator(f".badge-fields .param[data-field='{field}'] input.param-number")
    box.click()
    box.press("Control+a")
    box.press_sequentially(value, delay=40)


@pytest.mark.e2e
def test_an_emoji_is_a_kind_with_its_own_fields_and_is_the_badge_drawn(page: Page, url: str):
    """🤖 Emoji pressed stages the kind and draws it: the window reads as an emoji and
    not as the face it last was, shows the emoji's own fields and none of a face's, and
    a face pressed after it keeps the emoji staged."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    window = _badge_window(page, url)
    window.locator(".badge-kind[data-kind='emoji']").click()
    expect(page.locator("#status")).to_contain_text("badge: the emoji 🤖 drawn", timeout=DRAWN_MS)
    page.wait_for_function(VARIANT, timeout=DRAWN_MS)
    state = page.evaluate(STATE)
    assert (state["kind"], state["chosen"]) == ("emoji", "emoji")
    expect(window.locator(".badge-what")).to_contain_text("the emoji 🤖")
    expect(window.locator(".badge-kind[data-kind='emoji']")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(window.locator(".badge-face")).to_have_count(0)
    expect(window.locator(".badge-size")).to_have_count(0)
    shown = window.locator(".badge-fields .param").evaluate_all(
        "(all) => all.map((x) => x.dataset.field)"
    )
    served = page.evaluate("() => fetch('/parts/badge/composing').then((r) => r.json())")
    (emoji,) = [kind for kind in served["composing"]["kinds"] if kind["name"] == "emoji"]
    assert shown == emoji["shown"] and "emoji" in shown and "tool" not in shown
    expect(window.locator(".badge-make[data-make='router']")).to_be_enabled()
    window.locator(".badge-kind[data-kind='face']").click()
    expect(page.locator("#status")).to_contain_text("badge: the face smile drawn", timeout=DRAWN_MS)
    assert page.evaluate(STATE)["staged"]["emoji"] == "🤖"
    assert errors == [], errors


@pytest.mark.e2e
def test_what_is_wrong_is_listed_its_control_outlined_and_cleared_by_the_number(
    page: Page, url: str
):
    """A face made small by its diameter alone keeps its strokes: the window lists what
    the part says is wrong, as the server answers it for what is staged, and outlines
    the control a problem names. Nothing is refused: the badge is drawn all the same.
    The diameter put back, the list is empty and nothing is outlined."""
    window = _badge_window(page, url)
    expect(window.locator(".badge-problem")).to_have_count(0)
    before = page.evaluate(VARIANT)
    _typed(window, "diameter", "24")
    expect(window.locator(".badge-problem[data-kind='heavy']").first).to_be_visible(timeout=20000)
    staged = page.evaluate(STATE)["staged"]
    assert staged["diameter"] == 24
    served = page.evaluate(
        "(staged) => fetch('/parts/badge/problems?params=' + encodeURIComponent(JSON.stringify(staged)))"
        ".then((r) => r.json())",
        staged,
    )
    assert [p["kind"] for p in served["problems"]].count("heavy") == 3
    listed = window.locator(".badge-problem").all_inner_texts()
    assert len(listed) == len(served["problems"])
    for line, problem in zip(listed, served["problems"], strict=True):
        assert problem["says"] in line
    expect(window.locator(".badge-fields .param[data-field='diameter']")).to_have_class(
        re.compile(r"\bhas-problem\b")
    )
    expect(window.locator(".badge-fields .param[data-field='hang_hole']")).not_to_have_class(
        re.compile(r"\bhas-problem\b")
    )
    # Drawn as asked, problems and all.
    page.wait_for_function(
        f"(before) => ({VARIANT})() && ({VARIANT})() !== before", arg=before, timeout=DRAWN_MS
    )
    expect(window.locator(".badge-make[data-make='printer']")).to_be_enabled()
    expect(window.locator(".badge-make[data-make='router']")).to_be_enabled()
    _typed(window, "diameter", "80")
    expect(window.locator(".badge-problem")).to_have_count(0, timeout=20000)
    expect(window.locator(".badge-fields .param.has-problem")).to_have_count(0)


@pytest.mark.e2e
def test_a_router_s_problem_is_not_listed_for_a_badge_made_on_a_printer(page: Page, url: str):
    """Every emoji starts with a problem that is the router's alone. Made on either
    machine it is listed, saying whose it is; made on a printer it is not; made on the
    router it is. The choice is kept over a reload."""
    window = _badge_window(page, url)
    window.locator(".badge-kind[data-kind='emoji']").click()
    expect(page.locator("#status")).to_contain_text("badge: the emoji 🤖 drawn", timeout=DRAWN_MS)
    fine = window.locator(".badge-problem[data-kind='too_fine']")
    expect(fine).to_have_count(1, timeout=20000)
    expect(fine).to_contain_text("the router's")
    expect(window.locator(".badge-making[data-making='either']")).to_have_attribute(
        "aria-pressed", "true"
    )
    window.locator(".badge-making[data-making='printer']").click()
    expect(window.locator(".badge-problem")).to_have_count(0)
    assert page.evaluate(STATE)["problems"] == []
    window.locator(".badge-making[data-making='router']").click()
    expect(fine).to_have_count(1)
    window.locator(".badge-making[data-making='printer']").click()
    page.reload()
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    assert page.evaluate("() => window.fractalViewer.makingOn()") == "printer"
    page.evaluate("() => localStorage.removeItem('apothecary.made-on')")


DRAWN_ON = """() => {
    const v = window.fractalViewer, d = v.problemsDrawn;
    if (!d || d.mesh !== v.meshByName.badge) return null;
    const g = d.mesh.geometry, at = g.attributes.position;
    g.computeBoundingBox();
    const b = g.boundingBox, floor = b.max.y - 2;
    // The engraved floor's vertices in the front half of the plate: the mouth's.
    const mouth = { x0: Infinity, x1: -Infinity, z0: Infinity, z1: -Infinity };
    for (let i = 0; i < at.count; i++) {
        if (Math.abs(at.getY(i) - floor) > 0.01 || at.getZ(i) <= 0) continue;
        mouth.x0 = Math.min(mouth.x0, at.getX(i)); mouth.x1 = Math.max(mouth.x1, at.getX(i));
        mouth.z0 = Math.min(mouth.z0, at.getZ(i)); mouth.z1 = Math.max(mouth.z1, at.getZ(i));
    }
    const lines = d.group.children.map((line) => {
        const p = line.geometry.attributes.position, xs = [], zs = [];
        for (let i = 0; i < p.count; i++) { xs.push(p.getX(i)); zs.push(p.getZ(i)); }
        return { kind: line.userData.problem, over: p.getY(0) - b.max.y,
                 x0: Math.min(...xs), x1: Math.max(...xs), z0: Math.min(...zs), z1: Math.max(...zs) };
    });
    const marks = [...document.querySelectorAll('.world-badge.problem-mark')].map((el) => el.querySelector('.badge-words').textContent);
    return { mouth, lines, marks };
}"""


@pytest.mark.e2e
def test_each_problem_is_drawn_on_the_piece_where_the_part_says_it_is(page: Page, url: str):
    """A face's heavy strokes: each problem listed has its box outlined on the piece, just
    over its top, and a mark with its words. The box of the strokes is where the mesh
    itself has the mouth engraved, so a place the part says in its own frame is drawn at
    that place on the piece. Made on a printer, the router's box and mark go. The
    diameter put back, nothing is drawn."""
    window = _badge_window(page, url)
    assert page.evaluate("() => window.fractalViewer.problemsDrawn") is None
    before = page.evaluate(VARIANT)
    _typed(window, "diameter", "24")
    page.wait_for_function(
        f"(before) => ({VARIANT})() && ({VARIANT})() !== before", arg=before, timeout=DRAWN_MS
    )
    page.wait_for_function(f"() => ({DRAWN_ON})() !== null", timeout=20000)
    drawn = page.evaluate(DRAWN_ON)
    listed = window.locator(".badge-problem").all_inner_texts()
    assert len(drawn["lines"]) == len(drawn["marks"]) == len(listed) == 4
    assert [line["kind"] for line in drawn["lines"]] == ["heavy", "heavy", "heavy", "too_fine"]
    for words, line in zip(drawn["marks"], listed, strict=True):
        assert words.split(" the router's")[0].strip() in line
    strokes, mouth = drawn["lines"][0], drawn["mouth"]
    for edge in ("x0", "x1", "z0", "z1"):
        assert strokes[edge] == pytest.approx(mouth[edge], abs=0.3), (edge, strokes, mouth)
    assert all(0 < line["over"] < 0.5 for line in drawn["lines"])
    window.locator(".badge-making[data-making='printer']").click()
    made_on_a_printer = page.evaluate(DRAWN_ON)
    assert [line["kind"] for line in made_on_a_printer["lines"]] == ["heavy"] * 3
    assert len(made_on_a_printer["marks"]) == 3
    window.locator(".badge-making[data-making='either']").click()
    _typed(window, "diameter", "80")
    page.wait_for_function("() => window.fractalViewer.problemsDrawn === null", timeout=20000)
    expect(page.locator(".world-badge.problem-mark")).to_have_count(0)


@pytest.mark.e2e
def test_the_ring_s_emoji_cell_asks_characters_and_print_and_cut_are_cells(page: Page, url: str):
    """Part › View › Badge's first cell holds Open, 🤖 Emoji, ⚒ Print and ⚒ Cut, and no
    size. Emoji pressed there stages the emoji's kind and opens Characters asking for the
    badge's emoji. The window's own buttons wear the cells' addresses."""
    window = _badge_window(page, url)
    rings.open_on_row(page, BADGE)
    address = rings.press(page, "Part", "View", "Badge", "Badge")
    assert rings.labels(page) == ["Open", "🤖 Emoji", "⚒ Print", "⚒ Cut"]
    address += rings.press(page, "🤖 Emoji")
    page.wait_for_function(f"() => ({STATE})().kind === 'emoji'", timeout=DRAWN_MS)
    characters = windows.panel(page, "characters")
    expect(characters.locator(".characters-for")).to_have_text("For badge's emoji.", timeout=20000)
    windows.from_the_windows_menu(page, "badge")
    page.wait_for_function(
        "() => /⌗\\d+/.test(document.querySelector(\".badge-kind[data-kind='emoji']\").title)",
        timeout=20000,
    )
    emoji = window.locator(".badge-kind[data-kind='emoji']").get_attribute("title")
    assert emoji.endswith(f"⌗{address}"), (emoji, address)
    for machine in ("printer", "router"):
        title = window.locator(f".badge-make[data-make='{machine}']").get_attribute("title")
        assert re.search(r"⌗\d+$", title), title
    sizes = window.locator(".badge-size")
    expect(sizes).to_have_count(0)
    window.locator(".badge-kind[data-kind='face']").click()
    expect(page.locator("#status")).to_contain_text("drawn", timeout=DRAWN_MS)
    expect(window.locator(".badge-size")).to_have_count(4)
    assert "⌗" not in window.locator(".badge-size[data-size='small']").get_attribute("title")


@pytest.mark.e2e
def test_cut_goes_ahead_with_an_emoji_and_its_cut_window_says_the_router_s_problem_again(
    page: Page, url: str
):
    """An emoji is too fine for its tool, the router's problem alone. ⚒ Cut is not
    refused for it: the toolpath is written, and cnc_router's Cut window says the
    problem again under the toolpath, in the part's own words."""
    window = _badge_window(page, url)
    window.locator(".badge-kind[data-kind='emoji']").click()
    expect(page.locator("#status")).to_contain_text("badge: the emoji 🤖 drawn", timeout=DRAWN_MS)
    fine = window.locator(".badge-problem[data-kind='too_fine']")
    expect(fine).to_have_count(1, timeout=20000)
    listed = fine.inner_text().removeprefix("⚠ ").split(" · the router's")[0]
    variant = page.evaluate(VARIANT)
    window.locator(".badge-make[data-make='router']").click()
    _in_the_garage(page)
    expect(page.locator("#status")).to_contain_text("kept and chosen", timeout=DRAWN_MS)
    said = windows.machine(page).locator("#print-slice-said")
    expect(said).to_contain_text(f"badge (the variant {variant[:8]}) toolpath for cnc_router")
    again = said.locator(".slice-problems")
    expect(again).to_have_count(1, timeout=20000)
    expect(again.locator(".slice-problems-head")).to_have_text(
        "As drawn, badge has one thing wrong for a router. It is made all the same:"
    )
    expect(again.locator(".warn")).to_have_text(f"⚠ {listed}")


@pytest.mark.e2e
def test_print_goes_ahead_with_a_heavy_face_and_says_a_printer_s_problems_and_not_the_router_s(
    page: Page, url: str
):
    """A face made small by its diameter alone has heavy strokes, which either machine
    has, and is too fine for the router's tool. ⚒ Print slices it all the same, and
    printer_1's Print window says the three heavy strokes again and not the router's."""
    window = _badge_window(page, url)
    before = page.evaluate(VARIANT)
    _typed(window, "diameter", "24")
    page.wait_for_function(
        f"(before) => ({VARIANT})() && ({VARIANT})() !== before", arg=before, timeout=DRAWN_MS
    )
    expect(window.locator(".badge-problem")).to_have_count(4, timeout=20000)
    variant = page.evaluate(VARIANT)
    window.locator(".badge-make[data-make='printer']").click()
    _in_the_garage(page)
    expect(page.locator("#status")).to_contain_text("kept and chosen", timeout=DRAWN_MS)
    said = windows.machine(page).locator("#print-slice-said")
    expect(said).to_contain_text(f"badge (the variant {variant[:8]}) sliced")
    again = said.locator(".slice-problems")
    expect(again).to_have_count(1, timeout=20000)
    expect(again.locator(".slice-problems-head")).to_contain_text("3 things wrong for a printer")
    kinds = again.locator(".warn").evaluate_all("(all) => all.map((x) => x.dataset.kind)")
    assert kinds == ["heavy", "heavy", "heavy"]
