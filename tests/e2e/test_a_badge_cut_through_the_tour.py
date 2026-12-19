"""Cut a part, a badge: a worked example of Cut a part in the Tour box, the guided job of one
badge from its marks to its cabinet (apothecary/journeys.py, BADGE_CUT).

Its first two stages stand in the site badges, on its set: Compose brings forward the Badge
and Set windows, Characters behind the Badge window, where the middle word is made larger
in Parameters and drawn; Save is the SCAD window's name and Ctrl+S, which saves the set's
numbers as the variant ONE, and Variants. Then the page is taken to the garage,
the variants it drew going with it: the router's Cut window has badge_set under makes,
See writes its toolpath and draws it on the table, Send and Watch are the Machine and Jobs,
and Feedback is badge_set's cabinet, whose New variant copies ONE as ONE-2 and goes back
to Compose.
⚒ Cut pressed in the Badge window on Compose keeps the box on the example, at Toolpath.

Every step is a press in the Tour box or the page, as a person would make it. Runs against
a simulated server of its own. Nothing is armed or sent, and no real port is opened.
"""

from __future__ import annotations

import re

import httpx
import pytest
import windows
from playwright.sync_api import Page, expect
from simulated_process import guarded_env, start_simulated, still_folder, stop

from apothecary import journeys

BOX = "#tour-pop"
KEPT = {
    "made": "plate", "plate": "round", "width": 54, "lay": "ring", "ring_word": "⭐🌙", "centre_word": "ONE",
    "ring_count": 6, "ring_size": 6, "centre_size": 7, "gap": 3, "thickness": 6.5,
    "stock_margin": 6, "tool": 1,
}  # fmt: skip
VIEWER = "window.fractalViewer"
STAGED_MS = 120000


@pytest.fixture(scope="module")
def simulated(base_url):
    """``base_url`` is asked for only so that with no server to run against this is
    skipped, as every browser test is."""
    folder = still_folder("badge-cut-simulated")
    url, proc = start_simulated(folder, guarded_env(folder))
    # What stands at the bench before the job, as Change a tool and Keep here leave it:
    # the router with a 1 mm end mill fitted, and the set kept as one plate, a ring of
    # stars and moons round ONE, drawn for that end mill.
    with httpx.Client(base_url=url, timeout=60.0) as http:
        fitted = http.post(
            "/sites/garage/nodes/cnc_router/switch",
            json={"thing": "tool", "value": {"diameter": 1.0, "flutes": 2, "length": 7.0}},
        )
        assert fitted.status_code == 200, fitted.text
        kept = http.put("/sites/badges/nodes/set/built", json={"params": KEPT})
        assert kept.status_code == 200, kept.text
    yield url
    stop(proc)


def _on(page: Page, step: str) -> None:
    expect(page.locator(BOX)).not_to_have_class(re.compile(r"\bbusy\b"), timeout=STAGED_MS)
    page.wait_for_function(f"(s) => {VIEWER}.journey?.step === s", arg=step, timeout=15000)


def _shown(page: Page, pid: str) -> None:
    try:
        page.wait_for_function(
            "(id) => window.apothecaryPanels.state(id)?.shown", arg=pid, timeout=15000
        )
    except Exception:
        state = page.evaluate("(id) => window.apothecaryPanels.state(id)", pid)
        said = page.locator(f"{BOX} .tour-pop-did li").all_text_contents()
        pytest.fail(f"{pid} is not shown: {state}; the box says {said}")


def _next(page: Page) -> None:
    """Next › in the Tour box, the box unfolded first where the page folded it to its head
    for the world beside it, by a double-click on its head as a person does."""
    box = page.locator(BOX)
    if "folded" in (box.get_attribute("class") or ""):
        box.locator(".tour-pop-title").dblclick()
        expect(box).not_to_have_class(re.compile(r"\bfolded\b"))
    box.get_by_role("button", name="Next", exact=True).click()


def _at_compose(page: Page, url: str) -> None:
    """The badges site open, the Tour box on Cut a part, its badge's first stage chosen."""
    page.goto(f"{url}/viewer/sites/badges")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    page.locator("#tour-pop-open").click()
    box = page.locator(BOX)
    expect(box).to_be_visible()
    heads = [j for j in journeys.JOURNEYS if not j.example_of]
    box.locator(".tour-pop-journeys").select_option(value=str(heads.index(journeys.CUT)))
    _on(page, journeys.CUT.steps[0].id)
    box.locator(".tour-pop-stages button[data-stage='badge-cut/compose']").click()
    _on(page, "compose")
    expect(box.locator(".tour-pop-title")).to_have_text("a badge · 1. Compose")


@pytest.mark.e2e
def test_a_badge_is_composed_saved_cut_and_fed_back_a_stage_at_a_time(page: Page, simulated):
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    _at_compose(page, simulated)
    box = page.locator(BOX)
    assert page.evaluate(f"() => {VIEWER}.siteName") == "badges"
    page.wait_for_function(f"() => {VIEWER}.selectedName === 'set'", timeout=15000)
    # The editor opens at the set's kept numbers.
    expect(windows.panel(page, "badge").locator(".badge-head")).to_contain_text("ONE", timeout=STAGED_MS)
    # The Badge window and the Set window side by side; Characters behind the Badge
    # window until ☺ asks it for an emoji.
    for pid in ("badge", "set"):
        _shown(page, pid)
    expect(box.locator(".tour-pop-needs")).to_be_empty()

    # The middle word made larger, and drawn.
    size = page.locator("#part-params .param[data-field='centre_size'] .param-number")
    size.click()
    size.press("Control+a")
    size.press_sequentially("8", delay=30)
    page.locator("#apply-btn").click()
    expect(page.locator("#status")).to_contain_text("an applied variant, not saved", timeout=STAGED_MS)

    _next(page)
    _on(page, "save")
    _shown(page, "part-scad")
    _shown(page, "part-variants")
    assert page.evaluate(f"() => {VIEWER}.siteName") == "badges"
    page.locator("#scad-name").fill("ONE")
    page.keyboard.press("Control+s")
    expect(page.locator("#status")).to_contain_text("badge_set saved as the variant ONE, its numbers alone", timeout=20000)
    expect(page.locator("#part-saved .saved-row[data-variant='ONE'] .saved-kind")).to_have_text("numbers")

    # The garage, its router's Cut window making the badge as it was drawn.
    _next(page)
    _on(page, "toolpath")
    assert page.evaluate(f"() => {VIEWER}.siteName") == "garage"
    expect(box.locator(".tour-pop-did")).to_contain_text("garage opened, where Cut a part, a badge › Toolpath stands")
    expect(windows.panel(page, "machine-print")).to_contain_text("badge_set", timeout=20000)
    assert page.locator("#print-part").input_value() == "badge_set"
    # Made as it was drawn: the set's kept numbers with its larger word, carried from badges.
    drawn = page.evaluate(f"() => {VIEWER}.variantRecords.badge_set?.params ?? null")
    assert drawn and drawn["ring_word"] == KEPT["ring_word"] and drawn["tool"] == 1, drawn
    assert drawn["centre_size"] == 8, drawn

    _next(page)
    _on(page, "see")
    needs = box.locator(".tour-pop-needs")
    assert needs.inner_text() == "", (needs.inner_text(), box.locator(".tour-pop-did li").all_text_contents())
    expect(page.locator("#status")).to_contain_text("path is drawn on cnc_router and framed", timeout=STAGED_MS)

    _next(page)
    _on(page, "send")
    _shown(page, "machine")
    _next(page)
    _on(page, "watch")
    _shown(page, "jobs")

    _next(page)
    _on(page, "feedback")
    feedback = windows.panel(page, "part-feedback")
    expect(feedback).to_contain_text("badge_set", timeout=20000)
    again = feedback.locator("#feedback-another")
    expect(again).to_be_visible()
    # ONE copied as ONE-2, and the journey back at Compose in badges, on the copy.
    again.click()
    expect(page.locator("#status")).to_contain_text("ONE-2 saved, a copy of ONE", timeout=20000)
    _on(page, "compose")
    assert page.evaluate(f"() => {VIEWER}.siteName") == "badges"
    saved = page.request.get(f"{simulated}/parts/badge_set/saved").json()
    assert {v["name"] for v in saved} >= {"ONE", "ONE-2"}
    assert errors == [], errors


@pytest.mark.e2e
def test_cut_pressed_in_the_badge_window_goes_on_to_the_example_s_toolpath(page: Page, simulated):
    """⚒ Cut on Compose takes the badge to the garage's router, and the box with it to the
    example's own Toolpath, not to Cut a part's."""
    _at_compose(page, simulated)
    badge = windows.panel(page, "badge")
    cut = badge.get_by_role("button", name=re.compile("⚒ Cut"))
    expect(cut).to_be_enabled(timeout=STAGED_MS)
    cut.click()
    _on(page, "toolpath")
    assert page.evaluate(f"() => {VIEWER}.journey?.id") == "badge-cut"
    assert page.evaluate(f"() => {VIEWER}.siteName") == "garage"
    expect(page.locator(f"{BOX} .tour-pop-title")).to_have_text("a badge · 3. Toolpath")


@pytest.mark.e2e
def test_the_badge_s_cut_is_written_started_and_measured_by_the_stages_own_controls(
    page: Page, simulated
):
    """The job run, not only walked: at Toolpath the file is written and names the plate to
    measure; at Send the router is armed and the cut started, seen running, and cancelled,
    being half an hour long; at Feedback the plate measured across is typed under measured
    and kept, and the router keeps the tool's allowance from it."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    _at_compose(page, simulated)
    for stage in ("save", "toolpath"):
        _next(page)
        _on(page, stage)
    machine = windows.panel(page, "machine-print")
    expect(machine).to_contain_text("badge_set", timeout=20000)
    machine.locator("#print-slice").click()
    expect(page.locator("#status")).to_contain_text("kept and chosen", timeout=STAGED_MS)
    cut = machine.locator("#print-pick").input_value()
    record = httpx.get(f"{simulated}/cam/cuts/{cut}", timeout=15.0).json()
    assert [f["name"] for f in record["features"]] == ["plate"], record["features"]

    _next(page)
    _on(page, "see")
    _next(page)
    _on(page, "send")
    _shown(page, "machine")
    page.locator("#ctl").check()
    expect(page.locator("#control")).to_be_visible(timeout=5000)
    page.once("dialog", lambda d: d.accept())
    machine.locator("#print-start").click()
    progress = machine.locator("#print-progress")
    expect(progress).to_contain_text("running", timeout=20000)
    machine.locator("#print-cancel").click()  # pressed twice: the first press asks
    expect(page.locator("#status")).to_contain_text("press again to abort the cut", timeout=5000)
    machine.locator("#print-cancel").click()
    expect(progress).to_contain_text("cancelled", timeout=20000)
    _next(page)
    _on(page, "watch")
    _shown(page, "jobs")

    _next(page)
    _on(page, "feedback")
    feedback = windows.panel(page, "part-feedback")
    piece = feedback.locator("#feedback-piece")
    expect(piece.locator("option:checked")).to_contain_text("cut on cnc_router", timeout=20000)
    said = feedback.locator("#feedback-measure-said")
    expect(said).to_have_text("of plate 54 mm designed", timeout=20000)
    feedback.locator("#feedback-measure").fill("54.12")
    feedback.locator("#feedback-keep").click()
    expect(page.locator("#status")).to_contain_text("kept for cnc_router", timeout=20000)
    kept = httpx.get(
        f"{simulated}/cam/corrections", params={"site": "garage", "router": "cnc_router"}, timeout=15.0
    ).json()
    assert kept, kept
    assert errors == [], errors
