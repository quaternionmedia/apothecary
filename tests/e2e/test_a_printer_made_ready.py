"""A printer made ready before a part is printed on it, in the page: the Print window's
word that its extrusion is not checked and no first-layer offset is kept, with a link to
the journey that does each; the extrusion row's buttons, refused where control is not
armed or the nozzle is cold, and sending the check's own lines where they are; and what
was measured and seen kept for the printer (apothecary/slicer/extrusion_check.py,
apothecary/journeys.py; docs/slicer.md, docs/tour.md).

Runs against ``apothecary serve --simulated``, with the scripted OrcaSlicer its slicer.
No real port is touched.
"""

from __future__ import annotations

import time
from pathlib import Path

import httpx
import pytest
import windows
from garage import open_garage
from playwright.sync_api import Page, expect
from rings import on_row
from simulated_process import guarded_env, start_simulated, still_folder, stop
from slicer_helpers import write_fake_orcaslicer

from apothecary.simulated import PRINTER
from apothecary.slicer import extrusion_check

WHERE = {"site": "garage", "printer": "printer_1"}


@pytest.fixture(scope="module")
def simulated(base_url):
    folder = still_folder("printer-made-ready")
    env = guarded_env(folder)
    env["APOTHECARY_ORCASLICER"] = str(write_fake_orcaslicer(folder / "their-orcaslicer"))
    url, proc = start_simulated(folder, env)
    yield {"url": url, "touched": Path(env["APOTHECARY_TEST_SERIAL_GUARD"])}
    stop(proc)


def _sent(http: httpx.Client) -> list:
    log = http.get("/firmware/printers/log", params={"port": PRINTER}).json()
    entries = log["entries"] if isinstance(log, dict) else log
    return [e["text"] for e in entries if e.get("kind") == "tx"]


@pytest.mark.e2e
def test_a_printer_s_extrusion_is_checked_from_its_print_window_and_kept(page: Page, simulated):
    url = simulated["url"]
    http = httpx.Client(base_url=url, timeout=15.0)
    status = page.locator("#status")
    open_garage(page, url)
    page.locator("#contents-list .contents-item[data-path='bed_shims']").click()
    page.locator("#make-here").click()
    machine = windows.machine(page)
    expect(status).to_contain_text("bed_shims.gcode is kept and chosen", timeout=60000)

    # Not yet checked, and no offset kept: said over ▶ Print, with a link to the journey.
    unchecked = machine.locator("#print-unchecked")
    expect(unchecked).to_contain_text(
        "printer_1's extrusion is not checked and no first-layer offset is kept for it.",
        timeout=10000,
    )
    go = machine.locator("#print-unchecked-go")
    expect(go).to_have_text("Check its extrusion ›")
    row = machine.locator("#print-extrusion-row")
    expect(row).to_be_visible()
    said = machine.locator("#print-extrusion-said")
    expect(said).to_contain_text("not checked: mark the filament 120 mm above")

    # Disarmed, then armed with a cold nozzle: refused, each with its reason.
    machine.locator("#print-extrude").click()
    expect(status).to_contain_text("Extrude 100 mm: control is not armed")
    on_row(page, "printer_1", "Device", "Control", "Arm")
    expect(page.locator("#control")).to_be_visible(timeout=5000)
    machine.locator("#print-extrude").click()
    expect(status).to_contain_text("heat it to the filament's temperature first")
    assert not [line for line in _sent(http) if line.startswith("G1 E")]

    # Hot: the check's own lines are sent, the feed and then the retractions.
    http.post(
        "/firmware/printers/command", json={"port": PRINTER, "command": "M104 S210"}
    ).raise_for_status()
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        hot = http.get("/firmware/printers/status", params={"port": PRINTER}).json()["hotends"][0]
        if hot["actual"] >= extrusion_check.HOT:
            break
        time.sleep(0.3)
    else:
        raise AssertionError(f"the simulated nozzle never got hot: {hot}")
    # The page's own reading of the nozzle is its next poll's: pressed until it has it.
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        machine.locator("#print-extrude").click()
        if "feeding" in (status.text_content() or ""):
            break
        page.wait_for_timeout(700)
    expect(status).to_contain_text("Extrude 100 mm: feeding", timeout=10000)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and _sent(http).count("G1 E10 F100") < 10:
        time.sleep(0.2)
    assert _sent(http).count("G1 E10 F100") == 10
    machine.locator("#print-retract").click()
    expect(status).to_contain_text("Retract and return: five retractions", timeout=10000)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and _sent(http).count("G1 E4 F2400") < 5:
        time.sleep(0.2)
    lines = _sent(http)
    assert (lines.count("G1 E-4 F3600"), lines.count("G1 E4 F2400")) == (5, 5)

    # What was measured and seen, kept for the printer and said in the row.
    machine.locator("#print-extrusion-left").fill("27")
    machine.locator("#print-extrusion-keep").click()
    expect(said).to_contain_text("fed 93 mm of 100 asked, 7% short", timeout=10000)
    machine.locator("#print-extrusion-hesitates").click()
    expect(said).to_contain_text("after retractions plastic waited or came thin", timeout=10000)
    kept = http.get("/slicer/extrusion", params=WHERE).json()
    assert (kept["kept"]["left"], kept["kept"]["retraction"], kept["sound"]) == (
        27.0,
        "hesitates",
        False,
    )

    # Checked: the word is now the offset alone, and its link opens the next journey.
    expect(unchecked).to_have_text(
        "No first-layer offset is kept for printer_1. Find its first layer ›"
    )
    go.click()
    box = page.locator("#tour-pop")
    expect(box).to_be_visible(timeout=15000)
    expect(box.locator(".tour-pop-title")).to_have_text("Place a nozzle · 1. Ladder", timeout=15000)
    box.locator(".tour-pop-close").click()
    # An offset kept in the first layer row: nothing is left to say.
    machine.locator("#print-offset").select_option("-0.05")
    expect(unchecked).to_be_hidden(timeout=10000)

    http.post("/firmware/printers/command", json={"port": PRINTER, "command": "M104 S0"})
    touched = simulated["touched"]
    assert not touched.exists() or not touched.read_text().strip()
