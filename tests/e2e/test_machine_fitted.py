"""What a machine is fitted with, kept as its own numbers and gated by.

The garage's router with no board: its end mill set to 3 mm in its numbers and kept with
Keep here. Selected lists it as fitted and kept here, and the coupon's toolpath is written
for the 3 mm tool. Its trim router taken off, Toolpath is greyed, saying the machine has
none fitted. Runs against a server of its own with a state folder of its own. No real port
is opened.
"""

from __future__ import annotations

import pytest
import windows
from playwright.sync_api import Page, expect

DRAWN_MS = 60000
VIEWER = "window.fractalViewer"
STAGE = f"""async (numbers) => {{ const v = {VIEWER};
    v.selectPath('cnc_router');
    const target = await v.editorOn('cnc_router', {{ focus: false }});
    Object.assign(v.partStages[target.key].staged, numbers); }}"""


@pytest.fixture(scope="module")
def url(base_url, start_server, tmp_path_factory):
    """``base_url`` is asked for only so that with no server to run against this is
    skipped, as every browser test is."""
    return start_server(
        env_overrides={"APOTHECARY_STATE_DIR": str(tmp_path_factory.mktemp("fitted-state"))}
    )


def _keep(page: Page, numbers: dict) -> None:
    page.evaluate(STAGE, numbers)
    page.locator("#keep-here-btn").click()
    expect(page.locator("#status")).to_contain_text(
        "cnc_router is kept as it is built, in garage", timeout=DRAWN_MS
    )


@pytest.mark.e2e
def test_a_router_s_end_mill_is_kept_and_cuts_and_no_spindle_greys_toolpath(page: Page, url: str):
    errors: list = []
    page.on("pageerror", lambda error: errors.append(f"{error}\n{error.stack}"))
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    page.evaluate(f"() => {VIEWER}.selectPath('cnc_router')")
    fitted = page.locator("[data-facts='fitted']")
    expect(fitted.locator("[data-slot='tool']")).to_have_text(
        "End mill diameter 6, flutes 2, length 20", timeout=15000
    )
    expect(fitted.locator("[data-slot='controller']")).to_contain_text("parts/anolex_grbl_esp32")

    # Another end mill, kept: listed as this machine's own, and the next toolpath's tool.
    _keep(page, {"tool_diameter": 3})
    expect(fitted.locator("[data-slot='tool']")).to_have_text(
        "End mill diameter 3, flutes 2, length 20 · kept here", timeout=15000
    )
    page.evaluate(f"() => {VIEWER}.openMachine('cnc_router')")
    machine = windows.machine(page)
    part = machine.locator("#print-part")
    expect(part).to_be_visible(timeout=15000)
    part.select_option("router_coupon")
    machine.locator("#print-slice").click()
    expect(machine.locator("#print-slice-said")).to_contain_text(
        "3 mm two-flute end mill", timeout=DRAWN_MS
    )

    # Its trim router taken off: drawn without it, and Toolpath greyed, saying why.
    _keep(page, {"tool_diameter": 3, "with_router": False})
    expect(fitted.locator("[data-slot='spindle']")).to_have_text(
        "Trim router not fitted · kept here", timeout=15000
    )
    page.evaluate(f"() => {VIEWER}.openMachine('cnc_router')")
    toolpath = windows.machine(page).locator("#print-slice")
    expect(toolpath).to_be_disabled(timeout=15000)
    expect(toolpath).to_have_attribute("data-unfitted", "spindle")
    assert "has no trim router fitted" in toolpath.get_attribute("title")

    # Let go, the router is as its part ships it.
    page.evaluate(f"() => {VIEWER}.forgetBuilt('cnc_router')")
    expect(fitted.locator("[data-slot='tool']")).to_have_text(
        "End mill diameter 6, flutes 2, length 20", timeout=DRAWN_MS
    )
    assert errors == [], errors
