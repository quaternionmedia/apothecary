"""The Tool's windows: a router's end mill described, racked with a photograph, staged
and kept; and a printer's nozzle.

The garage's router with no board. Its Tool window draws the 6 mm end mill its part ships
with and What follows says what a toolpath takes from it. A 3 mm described, What follows
says what would follow and nothing is kept. To rack keeps it on the garage's rack, and a
photograph is chosen for it. Stage puts it on the router as Parameters stages a number,
and Keep here keeps it: the window says it is fitted, the rack marks it, and the Record
has a line. Runs against a server of its own with a state folder of its own. No real
port is opened.
"""

from __future__ import annotations

import base64
import re

import pytest
import windows
from doc_capture import moments
from playwright.sync_api import Page, expect

DRAWN_MS = 60000
# The Record's lines and the rack's thumbnails are dated: their moments are blanked.
CHANGING = tuple(moments(".panel", "#status"))
VIEWER = "window.fractalViewer"
# A one-pixel PNG: a photograph is any picture the browser hands over.
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


@pytest.fixture(scope="module")
def url(base_url, start_server, tmp_path_factory):
    """``base_url`` is asked for only so that with no server to run against this is
    skipped, as every browser test is."""
    return start_server(
        env_overrides={"APOTHECARY_STATE_DIR": str(tmp_path_factory.mktemp("tool-state"))}
    )


def _open(page: Page, url: str, path: str) -> list:
    errors: list = []
    page.on("pageerror", lambda error: errors.append(f"{error}\n{error.stack}"))
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    page.evaluate(f"(path) => {VIEWER}.selectPath(path)", path)
    page.evaluate(f"() => {VIEWER}.openView('tool')")
    return errors


def _line(page: Page, label: str):
    return windows.panel(page, "tool-follows").locator(f".tool-line[data-line='{label}']")


@pytest.mark.e2e
def test_a_routers_end_mill_is_described_racked_staged_and_kept(page: Page, url: str, walkthrough):
    """Walkthrough page 64, the tour's Change a tool a stage at a time."""
    story = walkthrough(
        ordinal="64",
        slug="a-tool-changed",
        title="A tool changed",
        intro=(
            "The garage's router has its 6 mm end mill changed for a 3 mm, as the tour's "
            "*Change a tool* goes. The Tool window draws the one fitted. A 3 mm is "
            "described, and What follows says what a toolpath would take from it before "
            "anything is kept. It is kept on the rack with a photograph, staged on the "
            "router, and kept with Keep here. [docs/tool.md](../docs/tool.md) is the "
            "reference. [Page 56](56-a-router-calibrated-by-a-face.md) finds the "
            "allowance of the tool now fitted."
        ),
        runtime=(
            "It drives a real browser against a real server of its own, with a state "
            "folder of its own. The router has no board and nothing is cut. The "
            "photograph is a one-pixel picture the test hands the chooser. Nothing opens "
            "a real port."
        ),
        does_not_show=[
            "**A nozzle.** A printer's tool is its nozzle, in the same windows. "
            "`tests/e2e/test_tool_windows.py` opens them on printer_1, and "
            "[docs/slicer.md](../docs/slicer.md#the-nozzle-fitted) says what a slice "
            "takes from it.",
            "**A photograph taken.** On a phone the chooser opens the camera. Here it is "
            "handed a file.",
            "**The allowance found again.** The router's allowance is kept for the width "
            "it was measured with. [Page 56](56-a-router-calibrated-by-a-face.md) cuts "
            "the 😮 and measures it.",
            "**What changes on every run.** Moments are blanked in the pictures.",
        ],
        browser_suite_only=True,
    )
    errors = _open(page, url, "cnc_router")
    tool = windows.panel(page, "tool")
    expect(tool.locator(".tool-machine")).to_have_text("cnc_router", timeout=15000)
    expect(tool.locator(".tool-slot")).to_have_text("End mill")
    expect(tool.locator(".tool-fitted-said")).to_have_text(
        "6 mm two-flute end mill, cuts 20 mm deep"
    )
    expect(tool.locator(".tool-drawing svg")).to_have_attribute(
        "aria-label", "6 mm two-flute end mill, cuts 20 mm deep"
    )
    # Every window of the view is laid out, none behind another but the Record.
    for pid in ("tool", "tool-follows", "tool-rack"):
        assert windows.state(page, pid)["shown"], pid
    assert windows.state(page, "tool-record")["open"]
    expect(_line(page, "Pass depth").locator(".tool-value")).to_have_text(
        "no deeper than 3 mm a pass"
    )
    expect(tool.locator(".tool-stage")).to_be_disabled()
    expect(tool.locator(".tool-keep")).to_be_disabled()
    story.shows(
        "The Tool window draws the end mill fitted to cnc_router",
        "Choose cnc_router in Site, then ⚙ View › Tool view. The Tool window draws the "
        "end mill fitted to the router: 6 mm across, two flutes, cutting 20 mm deep, as "
        "its part ships it. What follows says what a toolpath takes from it. The Rack is "
        "empty, and Stage and Keep here are greyed, since nothing is described.",
        blank=CHANGING,
    )

    # A 3 mm described with the Parameters window's own control: drawn, and what would
    # follow said, with the 6 still fitted.
    width = tool.locator(".tool-fields [data-field='diameter'] input[type='number']")
    width.fill("3")
    width.press("Tab")
    follows = windows.panel(page, "tool-follows")
    expect(follows.locator("[data-of]")).to_have_attribute("data-of", "described", timeout=15000)
    expect(follows.locator(".tool-follows-head")).to_contain_text("Were 3 mm two-flute end mill")
    expect(_line(page, "Pass depth").locator(".tool-value")).to_have_text(
        "no deeper than 1.5 mm a pass"
    )
    expect(tool.locator(".tool-drawing .tool-ghost")).to_have_count(1)
    expect(tool.locator(".tool-fitted-said")).to_contain_text("6 mm")
    expect(tool.locator(".tool-stage")).to_be_enabled()
    story.shows(
        "A 3 mm described, and what would follow from it",
        "Type 3 for the diameter in the Tool window. The drawing shows the 3 mm over a "
        "dashed outline of the 6 mm fitted. What follows is headed with the tool "
        "described and says it is not kept: a pass no deeper than 1.5 mm, and half the "
        "feeds. The router still has its 6 mm.",
        blank=CHANGING,
    )

    # Kept on the rack under a name, and photographed from its row.
    rack = windows.panel(page, "tool-rack")
    rack.locator(".tool-rack-name").fill("Three, single use")
    rack.locator(".tool-to-rack").click()
    row = rack.locator(".tool-row[data-tool='three-single-use']")
    expect(row).to_contain_text("Three, single use", timeout=15000)
    expect(row.locator(".tool-thumb.none")).to_have_count(1)
    with page.expect_file_chooser() as chooser:
        row.locator(".tool-photo").click()
    chooser.value.set_files({"name": "three.png", "mimeType": "image/png", "buffer": PNG})
    expect(row.locator("img.tool-thumb")).to_be_visible(timeout=15000)
    assert page.request.get(f"{url}/sites/garage/rack/three-single-use/photo").body() == PNG
    story.shows(
        "The 3 mm kept on the rack, with its photograph",
        "Type a name in the Rack window and press To rack. The tool described is kept on "
        "the garage's rack. Press Photo on its row and choose a picture: the row shows "
        "it. The rack keeps the tools not fitted, so this one is chosen again with Use "
        "and not described again.",
        blank=CHANGING,
    )

    # Staged as Parameters stages a number, then kept with Keep here.
    tool.locator(".tool-stage").click()
    expect(tool.locator(".tool-staged")).to_contain_text(
        "Staged on cnc_router, not kept: 3 mm two-flute end mill", timeout=DRAWN_MS
    )
    kept = page.request.get(f"{url}/sites/garage/nodes/cnc_router/tool").json()
    assert kept["filled"]["diameter"] == 6.0  # staged is not kept
    expect(tool.locator(".tool-keep")).to_be_enabled()
    story.shows(
        "Stage puts the 3 mm on the router as Parameters stages a number",
        "Press Stage in the Tool window. The router's tool_diameter is staged at 3 in "
        "Parameters, and the Tool window says what is staged and not kept. The server "
        "still says 6 mm. ⇩ Keep here is offered now.",
        blank=CHANGING,
    )
    tool.locator(".tool-keep").click()
    expect(page.locator("#status")).to_contain_text(
        "cnc_router is kept as it is built, in garage", timeout=DRAWN_MS
    )
    expect(tool.locator(".tool-fitted-said")).to_have_text(
        "3 mm two-flute end mill, cuts 20 mm deep", timeout=DRAWN_MS
    )
    expect(tool.locator(".tool-fitted")).to_contain_text("kept here")
    expect(row.locator(".tool-is-fitted")).to_have_text("fitted")
    expect(row.locator(".tool-use")).to_be_disabled()
    windows.show(page, "tool-record")
    expect(windows.panel(page, "tool-record").locator(".tool-record li").first).to_contain_text(
        "6 mm two-flute end mill, cuts 20 mm deep → 3 mm two-flute end mill, cuts 20 mm deep"
    )
    story.shows(
        "Keep here keeps it: fitted, marked on the rack, and in the Record",
        "Press ⇩ Keep here. The Tool window says the 3 mm is fitted and kept here, its "
        "rack row is marked fitted, and the Record has the change with its date. What "
        "follows is the 3 mm's now. The allowance is none: it is kept for the width it "
        "was measured with, so the router is calibrated again with this tool.",
        blank=CHANGING,
    )
    assert errors == [], errors


@pytest.mark.e2e
def test_the_tools_verbs_are_cells_of_the_ring_and_act_on_the_machine_in_front(
    page: Page, url: str
):
    """Panels › Machine › Tool › Revert and Stage are the window's buttons; the machine
    in front stays the last one selected when a piece that is no machine is."""
    errors = _open(page, url, "cnc_router")
    tool = windows.panel(page, "tool")
    expect(tool.locator(".tool-machine")).to_have_text("cnc_router", timeout=15000)
    # Its button wears the address of its cell, Panels › Machine › Tool › Stage.
    expect(tool.locator(".tool-stage")).to_have_attribute("title", re.compile(r"⌗4433$"))
    flutes = tool.locator(".tool-fields [data-field='flutes'] input[type='number']")
    flutes.fill("1")
    flutes.press("Tab")
    expect(tool.locator(".tool-revert")).to_be_enabled()
    page.evaluate(f"() => {VIEWER}.selectPath('router_coupon')")
    expect(tool.locator(".tool-machine")).to_have_text("cnc_router")
    page.evaluate("() => window.apothecaryTool.act('revert')")
    expect(tool.locator(".tool-revert")).to_be_disabled()
    expect(page.locator("#status")).to_contain_text("back on the end mill fitted to cnc_router")
    assert errors == [], errors


@pytest.mark.e2e
def test_a_printers_tool_is_its_nozzle(page: Page, url: str):
    errors = _open(page, url, "printer_1")
    tool = windows.panel(page, "tool")
    expect(tool.locator(".tool-slot")).to_have_text("Nozzle", timeout=15000)
    expect(tool.locator(".tool-fitted-said")).to_have_text("brass 0.4 mm nozzle")
    expect(_line(page, "Parts drawn for a nozzle").locator(".tool-value")).to_have_text(
        "sliced only where they declare 0.4 mm, or none"
    )
    material = tool.locator(".tool-fields [data-field='material'] select")
    material.select_option("hardened steel")
    expect(tool.locator(".tool-drawing svg")).to_have_attribute(
        "aria-label", "hardened steel 0.4 mm nozzle"
    )
    expect(windows.panel(page, "tool-follows").locator("[data-of]")).to_have_attribute(
        "data-of", "described", timeout=15000
    )
    assert errors == [], errors
