"""The tour followed from a badge composed to the badge cut, on a simulated router: the
Tour box on Compose a badge stepped by its ›, a face drawn, ⚒ Cut, and Cut a part gone
on with from there by the same ›, the badge under makes at every stage, its toolpath
drawn, control armed, the work zeroed, ▶ Cut run to its end and the badge's cabinet
opened to measure it.

Runs against a server of its own with the simulated router at a twentieth of real time,
identified and its controller pinned, as tests/e2e/test_router_ui.py starts one. No real
port is opened.
"""

from __future__ import annotations

import re

import httpx
import pytest
import windows
from playwright.sync_api import Page, expect
from playwright.sync_api import TimeoutError as PlaywrightTimeout

ROUTER = "/dev/ttyFAKE3"
CONTROLLER = "cnc_router.frame_system.controller"
WITHIN_A_POLL = 6000
DRAWN_MS = 60000
BOX = "#tour-pop"
VIEWER = "window.fractalViewer"
VARIANT = f"() => {VIEWER}.variantByPart.badge || null"


@pytest.fixture(scope="module")
def url(base_url, start_server, tmp_path_factory):
    """``base_url`` is asked for only so that with no server to run against this is
    skipped, as every browser test is."""
    url = start_server(
        env_overrides={
            "APOTHECARY_SIMULATED_ROUTER": ROUTER,
            "APOTHECARY_SIMULATED_SPEED": "0.05",
            "FAKE_ROUTER": "1",
            "APOTHECARY_STATE_DIR": str(tmp_path_factory.mktemp("compose-to-cut-state")),
        }
    )
    with httpx.Client(base_url=url, timeout=15.0) as http:
        http.post("/firmware/devices/identify", json={"port": ROUTER}).raise_for_status()
        http.put(
            f"/sites/garage/nodes/{CONTROLLER}/device", json={"identity": ROUTER}
        ).raise_for_status()
    return url


def _taken_to(page: Page, journey: str, step: str) -> None:
    """The box done taking the page to ``step`` of ``journey``."""
    expect(page.locator(BOX)).not_to_have_class(re.compile(r"\bbusy\b"), timeout=90000)
    try:
        page.wait_for_function(
            f"([j, s]) => {VIEWER}.journey?.id === j && {VIEWER}.journey.step === s",
            arg=[journey, step],
            timeout=DRAWN_MS,
        )
    except PlaywrightTimeout:
        on = page.evaluate(f"() => {VIEWER}.journey")
        said = page.locator(f"{BOX} .tour-pop-did li").all_text_contents()
        pytest.fail(f"the page is on {on}, not {journey} › {step}: the box says {said}")


def _next(page: Page, journey: str, step: str) -> None:
    page.locator(f"{BOX} .tour-pop-next").click()
    _taken_to(page, journey, step)


@pytest.mark.e2e
def test_the_tour_followed_from_a_badge_composed_to_the_badge_cut(page: Page, url: str):
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)

    # Compose a badge, by the box's own ›: a face picked and drawn.
    page.evaluate("() => window.apothecaryTourPop.openOn('compose', 'pick')")
    _taken_to(page, "compose", "pick")
    badge = windows.panel(page, "badge")
    badge.locator(".badge-face[data-face='wink']").click()
    expect(page.locator("#status")).to_contain_text("badge: 😉 wink drawn", timeout=DRAWN_MS)
    page.wait_for_function(VARIANT, timeout=DRAWN_MS)
    variant = page.evaluate(VARIANT)
    _next(page, "compose", "shape")
    _next(page, "compose", "make")
    assert page.evaluate(VARIANT) == variant

    # ⚒ Cut: the garage, and the box gone on to Cut a part with the Cut window in front.
    badge.locator(".badge-make[data-make='router']").click()
    _taken_to(page, "cut", "toolpath")
    assert page.evaluate(f"() => {VIEWER}.siteName") == "garage"
    page.wait_for_function(f"(p) => {VIEWER}.machine?.port === p", arg=ROUTER, timeout=15000)
    machine = windows.machine(page)
    part, pick = machine.locator("#print-part"), machine.locator("#print-pick")
    expect(part).to_be_visible()
    expect(part).to_have_value("badge")
    wrote = f"badge (the variant {variant[:8]}) toolpath for cnc_router"
    expect(machine.locator("#print-slice-said")).to_contain_text(wrote, timeout=DRAWN_MS)
    expect(machine.locator("#print-preview-said")).to_contain_text("all of it", timeout=10000)
    kept = pick.input_value()
    assert kept.endswith("badge-cnc_router.nc"), kept
    # The box says what is so of the badge, and that the pages it names show the coupon.
    box = page.locator(BOX)
    expect(box.locator(".tour-pop-said")).to_have_text(
        "badge is under makes in the router's Cut window, and its toolpath is written. "
        "Toolpath writes it again."
    )
    expect(box.locator(".tour-pop-tries li").first).to_have_text(
        "These pages show router_coupon. badge goes the same way."
    )

    # See, Needs, Cut: the badge and its file stay, the path drawn.
    for step in ("see", "needs", "cut"):
        _next(page, "cut", step)
        expect(part).to_have_value("badge")
        assert pick.input_value() == kept, step
    expect(machine.locator("#print-slice-said")).to_contain_text(wrote)
    expect(machine.locator("#print-preview-said")).to_contain_text("all of it")

    # Armed, the tool jogged over a stock's corner, the work zeroed there, ▶ Cut to its end.
    # The Machine's own tab, behind its Cut window on this stage, chosen as a person does.
    page.evaluate("() => window.apothecaryPanels.open('machine')")
    machine.locator("#ctl").check()
    expect(page.locator("#control")).to_be_visible(timeout=5000)
    at = httpx.get(f"{url}/firmware/printers/status", params={"port": ROUTER}, timeout=15.0).json()
    dx, dy, dz = (
        want - at["position"][axis] for axis, want in zip("xyz", (-300, -400, -40), strict=True)
    )
    jogged = httpx.post(
        f"{url}/firmware/printers/command",
        json={"port": ROUTER, "command": f"$J=G91 G21 X{dx:.3f} Y{dy:.3f} Z{dz:.3f} F4000"},
        timeout=15.0,
    )
    assert jogged.status_code == 200 and jogged.json()["lines"] == ["ok"], jogged.text
    expect(machine.locator("#c-pos-s")).to_contain_text(
        "machine X-300.0 Y-400.0 Z-40.00", timeout=4 * WITHIN_A_POLL
    )
    page.locator("#control button[data-cmd='G10 L20 P1 X0 Y0 Z0']").click()
    expect(machine.locator("#c-pos")).to_contain_text("X0.0 Y0.0 Z0.00", timeout=WITHIN_A_POLL)
    page.evaluate("() => window.apothecaryPanels.open('machine-print')")
    start = machine.locator("#print-start")
    expect(start).to_be_enabled(timeout=WITHIN_A_POLL)
    page.once("dialog", lambda d: d.accept())
    start.click()
    progress = machine.locator("#print-progress")
    try:
        expect(progress).to_contain_text(re.compile(r"op \d/\d pass \d+/\d+: "), timeout=15000)
    except AssertionError:
        said = page.locator("#status").inner_text()
        pytest.fail(f"the cut did not start: the status line says {said}; {progress.inner_text()}")
    expect(machine.locator("#print-history")).to_contain_text(
        "cut · badge-cnc_router.nc", timeout=120000
    )
    expect(start).to_be_enabled(timeout=120000)
    done = httpx.get(f"{url}/firmware/printers/status", params={"port": ROUTER}, timeout=15.0)
    assert done.json().get("job") in (None, {}) or not done.json()["job"].get("running"), done.text

    # Measure: the badge's cabinet, not the coupon's.
    _next(page, "cut", "measure")
    expect(part).to_have_value("badge")
    assert page.evaluate(f"() => {VIEWER}.feedback.part()") == "badge"
    assert errors == [], errors
