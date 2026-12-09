"""A print and a cut run at once from one page, each reached by its own journey of the tour.

Level a bed's Print stage is opened on the simulated printer_1. bed_shims is sliced there
and ▶ Print started. With the print streaming, the Tour box goes to Cut a part. printer_1's
Machine is kept in a window of its own, armed, and the router's Machine comes in front.
router_coupon's toolpath is written, the work zeroed and ▶ Cut started, so both machines
run a job at once. Both end, and Level a bed's Fit stage brings printer_1's Machine in
front again with the router's kept.

The shims are sliced by Slice in the Print window, at the part's own thicknesses: Make
these needs two heated runs, which tests/e2e/test_level_a_bed.py covers. Runs against a
simulated server of its own. No real port is opened.
"""

from __future__ import annotations

import re
import time

import httpx
import pytest
import windows
from garage import open_garage
from playwright.sync_api import Page, expect
from simulated_process import guarded_env, start_simulated, still_folder, stop
from slicer_helpers import write_fake_orcaslicer

from apothecary.simulated import PRINTER, ROUTER

VIEWER = "window.fractalViewer"
BOX = "#tour-pop"
SLICED_MS = 120000


@pytest.fixture(scope="module")
def simulated(base_url):
    """``base_url`` is asked for only so that with no server to run against this is
    skipped, as every browser test is."""
    folder = still_folder("print-and-cut-simulated")
    env = guarded_env(folder)
    env["APOTHECARY_ORCASLICER"] = str(write_fake_orcaslicer(folder / "their-orcaslicer"))
    # A print long enough to still be streaming when the cut starts, and a cut that ends
    # within the test: the router at a twentieth of real time, the print dwelling after
    # each move.
    env["APOTHECARY_SIMULATED_SPEED"] = "0.05"
    env["FAKE_ORCA_LAYERS"], env["FAKE_ORCA_DWELL"] = "30", "4000"
    url, proc = start_simulated(folder, env)
    yield url
    stop(proc)


def _go(page: Page, journey: str, step: str) -> None:
    page.evaluate("([j, s]) => window.apothecaryTourPop.openOn(j, s)", [journey, step])
    expect(page.locator(BOX)).not_to_have_class(re.compile(r"\bbusy\b"), timeout=90000)
    page.wait_for_function(
        f"([j, s]) => {VIEWER}.journey?.id === j && {VIEWER}.journey.step === s",
        arg=[journey, step],
        timeout=60000,
    )


def _running(url: str, port: str) -> bool:
    job = httpx.get(f"{url}/firmware/printers/status", params={"port": port}, timeout=15.0).json()
    return bool((job.get("job") or {}).get("running"))


@pytest.mark.e2e
def test_a_print_and_a_cut_run_at_once_each_from_its_own_journey(page: Page, simulated):
    url = simulated
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    open_garage(page, url, settle=False)
    try:
        # Level a bed › Print, on printer_1: the shims sliced, control armed, ▶ Print.
        _go(page, "level", "print")
        windows.machine_ready(page, "printer")
        machine = windows.machine(page)
        machine.locator("#print-part").select_option("bed_shims")
        machine.locator("#print-slice").click()
        expect(page.locator("#status")).to_contain_text(
            "bed_shims.gcode is kept and chosen", timeout=SLICED_MS
        )
        page.evaluate("() => window.apothecaryPanels.open('machine')")
        machine.locator("#ctl").check()
        page.evaluate("() => window.apothecaryPanels.open('machine-print')")
        start = machine.locator("#print-start")
        expect(start).to_be_enabled(timeout=10000)
        page.once("dialog", lambda d: d.accept())
        start.click()
        deadline = time.monotonic() + 20
        while not _running(url, PRINTER) and time.monotonic() < deadline:
            time.sleep(0.2)
        assert _running(url, PRINTER), "the print did not start"

        # Cut a part, by the Tour box, while the print streams: printer_1's Machine kept
        # in a window of its own, still armed and still printing, the router's in front.
        _go(page, "cut", "toolpath")
        windows.machine_ready(page, "router")
        expect(windows.tab(page, "kept-machine-1")).to_have_text(re.compile("🔓 printer_1"))
        assert _running(url, PRINTER), "the print ended when the router's Machine opened"
        assert page.evaluate(f"() => {VIEWER}.machine?.port") == ROUTER
        machine = windows.machine(page)
        expect(machine.locator("#print-part")).to_have_value("router_coupon")
        machine.locator("#print-slice").click()
        expect(page.locator("#status")).to_contain_text(
            "router_coupon-cnc_router.nc is kept and chosen", timeout=30000
        )
        _go(page, "cut", "cut")
        page.evaluate("() => window.apothecaryPanels.open('machine')")
        machine.locator("#ctl").check()
        expect(windows.panel(page, "control").locator("#control")).to_be_visible(timeout=5000)
        at = httpx.get(
            f"{url}/firmware/printers/status", params={"port": ROUTER}, timeout=15.0
        ).json()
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
            "machine X-300.0 Y-400.0 Z-40.00", timeout=30000
        )
        windows.panel(page, "control").locator("button[data-cmd='G10 L20 P1 X0 Y0 Z0']").click()
        expect(machine.locator("#c-pos")).to_contain_text("X0.0 Y0.0 Z0.00", timeout=10000)
        page.evaluate("() => window.apothecaryPanels.open('machine-print')")
        start = machine.locator("#print-start")
        expect(start).to_be_enabled(timeout=10000)
        page.once("dialog", lambda d: d.accept())
        start.click()
        deadline = time.monotonic() + 20
        while not _running(url, ROUTER) and time.monotonic() < deadline:
            time.sleep(0.2)
        said = page.locator("#status").inner_text()
        assert _running(url, ROUTER), f"the cut did not start: {said}"
        # Both at once.
        assert _running(url, PRINTER), "the print had ended before the cut started"

        # Each to its end: the cut in the Machine in front, the print in its kept window.
        expect(machine.locator("#print-history")).to_contain_text(
            "cut · router_coupon-cnc_router.nc", timeout=180000
        )
        deadline = time.monotonic() + 300
        while (_running(url, PRINTER) or _running(url, ROUTER)) and time.monotonic() < deadline:
            time.sleep(0.5)
        assert not _running(url, PRINTER), "the print did not end"
        assert not _running(url, ROUTER), "the cut did not end"
        expect(start).to_be_enabled(timeout=30000)

        # Level a bed › Fit: printer_1's Machine in front again, the router's kept.
        _go(page, "level", "fit")
        expect(windows.tab(page, "kept-machine-1")).to_have_text(re.compile("cnc_router"))
        assert page.evaluate(f"() => {VIEWER}.machine?.port") == PRINTER
        assert errors == [], errors
    finally:
        for port in (PRINTER, ROUTER):
            httpx.post(
                f"{url}/firmware/printers/control",
                json={"port": port, "armed": False},
                timeout=15.0,
            )
