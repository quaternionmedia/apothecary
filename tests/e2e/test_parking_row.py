"""printer_1's parking for the camera in its Print window (slicer/parking.py): its camera
row says how the printer is parked, keeps a choice of when and how long as it is made,
steps from the ring's Print › Next slice › Parking as the row does, and Park here keeps
where the nozzle stands, refused until the printer has homed. Against the simulated
printer: no serial port is opened."""

from __future__ import annotations

import httpx
import pytest
import windows
from boards import BOARD, PRINTER
from garage import open_garage
from playwright.sync_api import Page, expect
from rings import open_on_row, press

WITHIN = 15_000
AT = {"site": "garage", "printer": "printer_1"}


@pytest.fixture(scope="module")
def url(start_server):
    """The printer identified and its mainboard pinned, idle: printer_1 wears its badge."""
    url = start_server({"APOTHECARY_SIMULATED_PRINTER": "idle"})
    with httpx.Client(base_url=url, timeout=15.0) as http:
        http.post("/firmware/devices/identify", json={"port": PRINTER}).raise_for_status()
        http.put(
            f"/sites/garage/nodes/{BOARD}/device", json={"identity": PRINTER}
        ).raise_for_status()
    return url


def _parking_kept(url: str) -> dict:
    asked = httpx.get(f"{url}/slicer/first-layer", params={"part": "footpedal", **AT}, timeout=15)
    asked.raise_for_status()
    return asked.json()["parking"]


@pytest.mark.e2e
def test_the_print_window_keeps_when_and_how_long_printer_1_parks_for_the_camera(
    page: Page, url: str
):
    open_garage(page, url, settle=False)
    page.locator(".world-badge[data-path='printer_1']").click()
    windows.machine_ready(page, "printer")
    windows.show(page, "machine-print")
    windows.in_machine(page, "#print-part").select_option("footpedal")
    row = windows.in_machine(page, "#print-parking-row")
    expect(row).to_be_visible(timeout=WITHIN)
    when, hold = row.locator("#print-parking"), row.locator("#print-park-hold")
    expect(when).to_have_value("10:1")
    expect(hold).to_have_value("3")
    expect(row.locator("#print-parking-said")).to_have_text(
        "parked every 10 layers and at the end, at 5, 220 (the plate's front-left), "
        "5 mm over the part, held 3 s"
    )

    when.select_option("5:1")
    expect(page.locator("#status")).to_contain_text(
        "printer_1 parked every 5 layers and at the end", timeout=WITHIN
    )
    hold.select_option("1")
    expect(row.locator("#print-parking-said")).to_contain_text("held 1 s", timeout=WITHIN)
    kept = _parking_kept(url)
    assert (kept["every"], kept["at_end"], kept["hold"]) == (5, True, 1.0), kept

    # The ring's Parking steps the row to its next choice, and keeps it.
    open_on_row(page, "printer_1")
    press(page, "Device", "Control", "Print", "Next slice", "Parking")
    expect(when).to_have_value("10:1", timeout=WITHIN)
    assert _parking_kept(url)["every"] == 10

    # Park here, before the printer has homed: refused, said, and nothing kept.
    row.locator("#print-park-here").click()
    expect(page.locator("#status")).to_contain_text("has not homed X and Y", timeout=WITHIN)
    assert _parking_kept(url)["spot_kept"] is False
