"""Two ends joined by the adapter between them, in the page (docs/viewer.md, "Presets,
and the adapter between two ends"): the port part's presets in Parameters, one staged
and applied, an end kept with ⇄ Adapter, the other end's caliper reading typed over its
preset, and ⇄ Adapter again: the adapter derived by the server, chosen in the universe,
applied, and each end's fit said in its Selected; its numbers adjusted, each fit asked
again; and two ends that meet already refused, the end kept still kept.

The server is this module's own, its render cache a temp folder; every render is
OpenSCAD's on this machine."""

from __future__ import annotations

import re

import part_editing
import pytest
import windows
from garage import status as _status
from playwright.sync_api import Page, expect
from viewer_ready import settled

JOIN = "#part-join"
FITS = "#join-fits"


@pytest.fixture(scope="module")
def url(start_server, every_stl_built, tmp_path_factory):
    real = every_stl_built()["path"]
    if not real:
        pytest.skip("OpenSCAD not installed")
    folder = tmp_path_factory.mktemp("join-two-ends")
    return start_server(
        {"APOTHECARY_OPENSCAD": real, "APOTHECARY_CACHE_DIR": str(folder / "cache")}
    )


def _open(page: Page, url: str) -> None:
    page.goto(f"{url}/viewer/sites/apothecary")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=30000)


def _port(page: Page, url: str) -> None:
    _open(page, url)
    part_editing.edit(page, "dust_port", scad=False)
    expect(page.locator("#part-presets")).to_be_visible(timeout=15000)


def _number(page: Page, field: str, value: str) -> None:
    part_editing.param(page, field).locator(".param-number").fill(value)


def _applied(page: Page, part: str) -> None:
    expect(_status(page)).to_contain_text(re.compile(rf"{part} (from the cache|regenerated)"), timeout=120000)


@pytest.mark.e2e
def test_a_preset_is_staged_over_the_part_s_defaults_and_applied(page: Page, url):
    _port(page, url)
    options = page.locator("#part-preset option")
    expect(options).to_have_text(["as staged", "hose_40", "port_32", "port_25", "outlet_35"])
    page.select_option("#part-preset", "port_25")
    expect(_status(page)).to_contain_text("port_25 staged -- a rigid port with a 25 mm bore")
    expect(part_editing.param(page, "diameter").locator(".param-number")).to_have_value("25")
    page.locator("#apply-btn").click()
    _applied(page, "dust_port")
    # Nothing staged, the bar's Revert reads Defaults, which lets the preset go; then
    # Revert, the step back from it.
    going_back = page.locator("#revert-btn")
    expect(going_back).to_have_text("Defaults")
    going_back.click()
    expect(page.locator("#part-preset")).to_have_value("")
    expect(going_back).to_have_text("Revert")


@pytest.mark.e2e
def test_parameters_is_a_line_a_field_with_its_acts_pinned_over_them(page: Page, url):
    """Parameters lays itself out for the room it has (docs/viewer.md, "Parameters"): a
    field is one line, its caption its tooltip and under the field with the focus; the
    fields stand in columns where the window is wide; and the preset, Apply and Revert
    are in its pinned bar while it is in front, back in the stage bar when it is not."""
    _port(page, url)
    settled(page)
    diameter = part_editing.param(page, "diameter")
    name, box = diameter.locator(".head .name"), diameter.locator(".param-number")
    # One line: the name and the number's box stand side by side, and the field is no
    # taller than a control.
    at = [name.bounding_box(), box.bounding_box(), diameter.bounding_box()]
    assert abs((at[0]["y"] + at[0]["height"] / 2) - (at[1]["y"] + at[1]["height"] / 2)) < 8
    assert at[0]["x"] + at[0]["width"] <= at[1]["x"] and at[2]["height"] < 40
    # Its caption is the line's tooltip, and is drawn under the field that has the focus.
    caption = diameter.locator(".caption")
    said = caption.text_content()
    assert said and diameter.get_attribute("title") == said
    expect(caption).to_be_hidden()
    box.focus()
    expect(caption).to_be_visible()
    assert caption.bounding_box()["y"] >= box.bounding_box()["y"] + box.bounding_box()["height"] - 2
    # A press on a field under it does not move that field between the press and its
    # release: the caption changes once the press is over.
    below = page.locator("#part-params > .param:not([data-field='diameter']) .param-number").first
    target = below.bounding_box()
    page.mouse.move(target["x"] + target["width"] / 2, target["y"] + target["height"] / 2)
    page.mouse.down()
    expect(below).to_be_focused()
    expect(caption).to_be_visible()
    assert below.bounding_box() == target
    page.mouse.up()
    expect(caption).to_be_hidden()
    page.locator("#part-preset").focus()
    expect(page.locator("#part-params .param.captioned")).to_have_count(0)
    # In front, its pinned bar holds the preset, Apply and Revert, which do not scroll
    # with the fields.
    pinned = page.locator(f"{part_editing.PARAMETERS} > .panel-pinned")
    for act in ("#part-preset", "#apply-btn", "#revert-btn"):
        expect(pinned.locator(act)).to_be_visible()
    fields = page.locator(f"{part_editing.PARAMETERS} > .panel-body-slot")
    fields.evaluate("(el) => { el.scrollTop = el.scrollHeight; }")
    expect(pinned.locator("#apply-btn")).to_be_in_viewport(ratio=1)
    # However short the window, the acts are whole and under the hand: the fields give
    # way, and Apply is what a click at its middle finds.
    hit = page.locator(part_editing.PARAMETERS).evaluate(
        """(panel) => {
            const was = panel.style.cssText;
            panel.style.flex = 'none';
            panel.style.height = '70px';
            const b = panel.querySelector(':scope > .panel-pinned #apply-btn').getBoundingClientRect();
            const top = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2);
            panel.style.cssText = was;
            return top?.closest('#apply-btn') ? 'apply' : (top?.className || top?.tagName);
        }"""
    )
    assert hit == "apply", hit
    # Behind another tab of its stack, the two buttons are back in the stage bar, and
    # the preset over the fields; in front again, pinned again.
    windows.show(page, "part-history")
    expect(page.locator("#stage-bar .stage-actions #apply-btn")).to_have_count(1)
    expect(page.locator("#part-params").locator("xpath=..").locator("#part-presets")).to_have_count(1)
    expect(pinned.locator("*")).to_have_count(0)
    windows.show(page, "part-parameters")
    expect(pinned.locator("#apply-btn")).to_be_visible()
    # Wide, the fields stand in columns: two of them side by side.
    one = page.locator("#part-params").evaluate("(el) => getComputedStyle(el).columnCount")
    assert one == "auto"
    page.evaluate("() => window.apothecaryPanels.maximise('part-parameters')")
    settled(page)
    assert page.locator("#part-params").evaluate("(el) => getComputedStyle(el).columnCount") in ("2", "3")
    tops = page.locator("#part-params > .param").evaluate_all(
        "(els) => els.map((el) => { const b = el.getBoundingClientRect(); return [Math.round(b.left), Math.round(b.top)]; })"
    )
    assert len({x for x, _ in tops}) >= 2
    page.evaluate("() => window.apothecaryPanels.maximise('part-parameters', false)")


@pytest.mark.e2e
def test_two_ends_make_the_adapter_drawn_with_each_fit_said_and_checked_again(page: Page, url):
    _port(page, url)
    join = page.locator(JOIN)
    expect(join).to_be_visible()
    page.select_option("#part-preset", "hose_40")
    page.locator("#join-btn").click()
    expect(_status(page)).to_contain_text("dust_port@hose_40 kept as one end")
    expect(join).to_contain_text("dust_port@hose_40 is kept as one end")
    # The other end: a 32 port, its bore read with calipers at 31.6.
    page.select_option("#part-preset", "port_32")
    _number(page, "diameter", "31.6")
    part_editing.param(page, "measured").locator(".param-tick").check()
    page.locator("#join-btn").click()
    expect(_status(page)).to_contain_text("derived and drawn", timeout=180000)
    page.wait_for_function("() => window.fractalViewer.selectedName === 'hose_adapter'")
    fits = page.locator(FITS)
    # What is joined, each end's fit, and the end whose numbers are still a guess.
    expect(fits.locator("li")).to_have_count(4, timeout=20000)
    expect(fits).to_contain_text("a ↔ dust_port@hose_40.end: seats, 40 in")
    expect(fits).to_contain_text("b ↔ dust_port@port_32.end (diameter=31.6, measured=true): seats, 12.5 in")
    expect(fits.locator("li").last).to_have_text("stub numbers: dust_port@hose_40.end")
    expect(page.locator(f"{JOIN} .join-said")).to_contain_text("each seats at what is drawn")
    expect(part_editing.param(page, "b_d").locator(".param-number")).to_have_value("31.6")
    # Opened past the bore: checked again once applied, and said.
    _number(page, "b_d", "33")
    page.locator("#apply-btn").click()
    _applied(page, "hose_adapter")
    expect(fits).to_contain_text("b ↔ dust_port@port_32.end (diameter=31.6, measured=true): will not enter", timeout=20000)
    expect(page.locator(f"{JOIN} .join-said")).to_contain_text(
        "an end does not seat -- b ↔ dust_port@port_32.end (diameter=31.6, measured=true): will not enter"
    )


@pytest.mark.e2e
def test_two_ends_that_meet_already_are_refused_and_the_end_kept_stays_kept(page: Page, url):
    _port(page, url)
    page.select_option("#part-preset", "outlet_35")
    page.locator("#join-btn").click()
    expect(_status(page)).to_contain_text("dust_port@outlet_35 kept as one end")
    page.select_option("#part-preset", "port_32")
    _number(page, "diameter", "35")
    page.locator("#join-btn").click()
    expect(_status(page)).to_contain_text("No adapter: dust_port@outlet_35.end and dust_port@port_32.end (diameter=35) meet without an adapter", timeout=30000)
    expect(_status(page)).to_contain_text("dust_port@outlet_35 is still kept")
    assert page.evaluate("() => window.fractalViewer.selectedName") == "dust_port"


@pytest.mark.e2e
def test_the_kept_end_survives_a_reload_and_a_cross_lets_it_go(page: Page, url):
    _port(page, url)
    page.select_option("#part-preset", "outlet_35")
    page.locator("#join-btn").click()
    expect(page.locator(f"{JOIN} .join-said")).to_contain_text("dust_port@outlet_35 is kept as one end")
    expect(page.locator("#join-let-go")).to_be_visible()
    # A reload forgets the page's state, not this tab's kept end.
    _port(page, url)
    expect(page.locator(f"{JOIN} .join-said")).to_contain_text("dust_port@outlet_35 is kept as one end")
    # Let go, it stays let go across another reload.
    page.locator("#join-let-go").click()
    expect(_status(page)).to_contain_text("dust_port@outlet_35 let go")
    expect(page.locator(f"{JOIN} .join-said")).to_contain_text("⇄ Adapter keeps it")
    expect(page.locator("#join-let-go")).to_be_hidden()
    _port(page, url)
    expect(page.locator(f"{JOIN} .join-said")).to_contain_text("⇄ Adapter keeps it")


@pytest.mark.e2e
def test_both_ends_stand_beside_the_adapter_made_between_them(page: Page, url):
    _port(page, url)
    page.select_option("#part-preset", "hose_40")
    page.locator("#join-btn").click()
    expect(_status(page)).to_contain_text("dust_port@hose_40 kept as one end")
    page.select_option("#part-preset", "port_32")
    page.locator("#join-btn").click()
    expect(_status(page)).to_contain_text("between its two ends", timeout=180000)
    # Each end is drawn, and stands against the adapter: the bounding spheres of the two
    # meshes meet, where the adapter alone was a metre from the port.
    reach = page.evaluate(
        """() => {
            const v = window.fractalViewer;
            const radius = (m) => { m.geometry.computeBoundingSphere(); return m.geometry.boundingSphere.radius; };
            const adapter = v.meshByName.hose_adapter;
            return v.joinEnds.map((end) => ({
                part: end.userData.joinEnd,
                apart: end.position.distanceTo(adapter.position),
                touching: radius(end) + radius(adapter),
            }));
        }"""
    )
    assert [r["part"] for r in reach] == ["dust_port", "dust_port"]
    for r in reach:
        assert 0 < r["apart"] <= r["touching"] + 1, reach
