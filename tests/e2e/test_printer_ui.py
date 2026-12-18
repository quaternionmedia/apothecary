"""Printer UI end to end, with timing bounds: the viewer must stay snappy while it polls.

Runs against a server of its own from the conftest's ``start_server``: the
scripted ``arduino-cli`` (``/dev/ttyFAKE0`` an Uno, ``/dev/ttyFAKE1``
unmatched), the in-process ``SimulatedPrinter`` mid-way through an SD print,
and firmware state in a temp dir, so pins never touch ``~/.apothecary``.

The printer monitor's address (``/firmware/monitor?port=``) opens the viewer
with the board's Machine a tab beside Pictures, pinned or pinned nowhere: these tests
drive that Machine, by its ids.

Every test starts with nothing pinned, no file kept, the garage rebuilt and
both links released (the simulator mid-print again, control disarmed), and
identifies and pins what it needs through the API. A test that needs a
machine nothing has touched -- no port identified, no bed reading, an empty
comms log -- gets a server of its own.

Cadences are counted on the page's own clock (``page.clock``), held still and
moved one period at a time: each period brings exactly one poll or scan.

The bounds are deliberately loose enough for CI and tight enough to catch
the failure modes they name: a blocked event loop, stacked polls, a panel
rebuilt under the user's cursor.
"""

import re
import time

import httpx
import pytest
import rings
import windows
from boards import BOARD, PRINTER, wears
from garage import open_garage, said
from garage import select as _select
from playwright.sync_api import Page, expect
from viewer_ready import FRAMES, settled

UNO = "/dev/ttyFAKE0"
POLL_MS = 2000  # the Machine's default interval
WITHIN_A_POLL = POLL_MS + 3000  # an expect's timeout: the next poll and its round trip
MONITOR = "window.apothecaryMachine.state"  # the open Machine's polling state
MACHINE = windows.MACHINE


@pytest.fixture(scope="module")
def printer_url(start_server):
    return start_server()


@pytest.fixture
def fresh_url(start_server):
    """A server nothing has touched: no port identified, no bed reading, an empty log."""
    return start_server()


@pytest.fixture(autouse=True)
def _as_it_starts(printer_url):
    """Nothing pinned or kept, the garage rebuilt, both links released: the simulator
    starts over, mid-print and disarmed."""
    with httpx.Client(base_url=printer_url, timeout=15.0) as http:
        for pin in http.get("/firmware/pins").json()["pins"]:
            http.delete(f"/firmware/pins/{pin['site']}/{pin['path']}").raise_for_status()
        for kept in http.get("/firmware/printers/prints").json():
            http.delete(f"/firmware/printers/prints/{kept['id']}").raise_for_status()
        http.post("/sites/garage/reset").raise_for_status()
        for port in (UNO, PRINTER):
            http.post("/firmware/printers/release", json={"port": port}).raise_for_status()


def _identify(url: str, port: str = PRINTER):
    """Ask the port what it is (M115), as the Machine's M115 does."""
    r = httpx.post(f"{url}/firmware/devices/identify", json={"port": port}, timeout=15.0)
    r.raise_for_status()


def _pin(url: str, path: str, port: str = PRINTER):
    r = httpx.put(f"{url}/sites/garage/nodes/{path}/device", json={"identity": port}, timeout=15.0)
    r.raise_for_status()


def _read_the_bed(url: str, probe: bool = False) -> str:
    """A bed reading on the printer, read or (armed) probed; returns its record's id."""
    with httpx.Client(base_url=url, timeout=15.0) as http:
        if probe:
            arm = http.post("/firmware/printers/control", json={"port": PRINTER, "armed": True})
            arm.raise_for_status()
        http.post(
            "/firmware/printers/level", json={"port": PRINTER, "probe": probe}
        ).raise_for_status()
        for _ in range(600):  # 30 s
            job = http.get("/firmware/printers/level", params={"port": PRINTER}).json()
            if not job["running"]:
                break
            time.sleep(0.05)
        else:
            raise AssertionError(f"the bed reading did not finish: {job}")
    assert job["record_id"], job
    return job["record_id"]


def _keep(url: str, name: str, gcode: str) -> str:
    """Keep a G-code file on the host, as the printer's file picker does: for a printer.
    Returns its id."""
    r = httpx.post(
        f"{url}/firmware/printers/prints",
        params={"name": name, "machine": "printer"},
        content=gcode,
        timeout=15.0,
    )
    r.raise_for_status()
    return r.json()["id"]


def _monitor(page: Page, url: str, port: str = PRINTER):
    """The printer monitor's address for an identified printer: the viewer, the
    printer's Machine open, laid out in the Machine view."""
    page.goto(f"{url}/firmware/monitor?port={port}")
    windows.machine_ready(page, "printer")


def _hold_clock(page: Page):
    """From here the page's timers fire only when the test moves its clock.

    Needs page.clock.install() before the page loads. The clock is moved with
    fast_forward, which fires each due timer once: run_for would also draw every
    animation frame in between, seconds of software GL on the viewer."""
    page.clock.pause_at(page.evaluate("Date.now()") + 1000)


def _expand_to(page: Page, path: str):
    """Open the Contents tree carets down to ``path`` and select its row."""
    parts = path.split(".")
    for depth in range(1, len(parts)):
        row = page.locator(f"#contents-list .contents-item[data-path='{'.'.join(parts[:depth])}']")
        caret = row.locator(".tree-caret")
        if caret.text_content() == "▸":
            caret.click()
    page.locator(f"#contents-list .contents-item[data-path='{path}']").click()


@pytest.mark.e2e
def test_panel_opens_before_devices_finish_loading(page: Page, printer_url: str):
    """Selecting a node never waits for the device scan: the scan is held unanswered,
    and the panel, its Device section among it, is up all the same."""
    held = []
    page.route("**/sites/garage/devices*", lambda route: held.append(route))
    page.goto(f"{printer_url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=15000)
    page.locator("#contents-list .contents-item", has_text="printer_1").first.click()
    expect(page.locator("#selected-body .prop-row", has_text="Name")).to_be_visible()
    # The Device section is part of the panel from the first render, and settles
    # once the scan answers rather than holding the panel up.
    expect(page.locator(".device-section")).to_be_visible()
    assert held, "the device scan was never asked for"
    for route in held:
        route.continue_()
    page.unroute("**/sites/garage/devices*")
    expect(page.locator(".device-section .dev-pick")).to_be_visible(timeout=8000)
    options = page.locator(".dev-pick option").all_text_contents()
    assert any("/dev/ttyFAKE1" in o for o in options)


def _polls_in_the_chart(page: Page, n: int):
    """The open Machine's chart holds this many polls."""
    expect(page.locator(f"{windows.MACHINE_WINDOWS} #chart-span")).to_have_text(
        f"last {n} poll{'' if n == 1 else 's'}", timeout=WITHIN_A_POLL
    )


@pytest.mark.e2e
def test_pin_identify_open_poll_and_sync(page: Page, fresh_url: str):
    """Pin → Open → M115: a poll each period, never stacked, and the node follows. The
    board's own Pin asks it nothing: pinned before anyone asked it what it is, its
    Machine opens as a devkit's, its port closed until Listen; listened to, it says a
    hello (the scripted monitor says one on every port). printer_1's own Pin pins the
    board inside it and, nothing being known to print on it, asks it once what it is
    (M115): its Machine is a printer's, polling, and printer_1's Selected takes the
    pin back with its own Unpin."""
    page.clock.install()
    page.goto(f"{fresh_url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=15000)
    _expand_to(page, BOARD)
    section = page.locator(".device-section")
    pick = page.locator(".dev-pick")
    expect(pick).to_be_visible(timeout=8000)
    pick.select_option("/dev/ttyFAKE1")

    page.locator(".dev-pin").click()
    expect(section.locator(".dev-unpin")).to_be_visible(timeout=5000)
    expect(section.locator(".device-line")).to_contain_text("/dev/ttyFAKE1")
    expect(page.locator("#status")).to_contain_text(
        f"{BOARD} ← FAKESERIAL1, the board on /dev/ttyFAKE1"
    )
    expect(page.locator("#status")).not_to_contain_text("M115")  # the board's own Pin asks nothing
    expect(
        page.locator("#contents-list .contents-item[data-path='printer_1'] .dev-badge")
    ).to_be_visible()
    # Not asked what it is: its Machine is a devkit's, and Listen opens its port.
    section.locator(".dev-open").click()
    windows.machine_ready(page, "devkit")
    machine = windows.machine(page)
    expect(machine.locator("#c-sketch")).to_be_visible(timeout=5000)
    machine.locator("#listen").click()
    expect(machine.locator("#log")).to_contain_text("blink", timeout=10000)
    page.evaluate("() => window.fractalViewer.closeMachine()")
    section.locator(".dev-unpin").click()

    # printer_1's Pin: its board pinned, and asked once what it is (M115) -- a printer;
    # its link held, it is polled once.
    _select(page, "printer_1")
    expect(pick).to_be_visible(timeout=5000)
    pick.select_option("/dev/ttyFAKE1")
    section.locator(".dev-pin").click()
    expect(page.locator("#status")).to_contain_text(
        "asked it once what it is (M115): Marlin Apothecary Simulator 1.0 (simulated)",
        timeout=8000,
    )
    expect(section.locator(".dev-via")).to_have_text("frame_system.mainboard")
    expect(section.locator(".dev-unpin")).to_be_visible()
    expect(section.locator(".temps")).to_be_visible(timeout=8000)

    # Open: one poll at once, then one each period, each after the last has answered.
    _hold_clock(page)
    section.locator(".dev-open").click()
    windows.machine_ready(page, "printer")
    expect(machine.locator("#ident")).to_contain_text("Marlin Apothecary Simulator", timeout=8000)
    _polls_in_the_chart(page, 1)
    for n in (2, 3, 4):
        page.clock.fast_forward(POLL_MS)
        _polls_in_the_chart(page, n)
    page.clock.resume()

    # What the polls said reached the panel, the badge and the node's status.
    expect(section).to_contain_text("printing")
    expect(section.locator(".temps")).to_contain_text("/210°")
    badge = page.locator("#contents-list .contents-item[data-path='printer_1'] .dev-badge")
    expect(badge).to_contain_text("🖨 210°/60°")
    assert "printing" in badge.get_attribute("class")
    expect(page.locator("#status-select")).to_have_value("printing", timeout=WITHIN_A_POLL)

    # The CNC router is untouched, and the pinned port is no longer offered to it.
    _select(page, "cnc_router")
    expect(page.locator("#status-select")).to_have_value("idle")
    expect(page.locator(".device-section")).not_to_contain_text("/dev/ttyFAKE1")


@pytest.mark.e2e
def test_a_piece_s_board_is_in_its_device_window_while_that_is_open(page: Page, printer_url: str):
    """Selected holds what a piece is, and its board is in the Part's Device window
    while that is open (docs/viewer.md, "The piece's own windows"). Where Selected's
    column has no room for it, the block stays in Selected. Laid out by the Part view,
    the window takes the block; closed, the block is back in Selected and the window
    stays closed for this piece; another piece with a board opens it again; a piece with
    none has it say so; a view that leaves it out puts the block back in Selected; and
    opened by hand it takes it."""
    _identify(printer_url)
    _pin(printer_url, "printer_1")
    page.goto(f"{printer_url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=15000)
    device = windows.panel(page, "part-device")
    in_selected = page.locator("#selected-body .device-section")
    # The page's own layout: Site, Selected and Pictures fill the column, so the block
    # stays in Selected and the window stays closed.
    _select(page, "printer_1")
    expect(in_selected.locator(".dev-open")).to_be_visible(timeout=8000)
    assert windows.state(page, "part-device")["open"] is False
    # The Part view gives the piece's own windows a stack under Selected.
    page.evaluate("() => window.apothecaryPanels.applyView('part')")
    expect(device.locator(".device-section .dev-open")).to_be_visible(timeout=8000)
    expect(in_selected).to_have_count(0)
    state = windows.state(page, "part-device")
    assert state["group"] == "Part" and "selected" not in state["stack"]
    assert device.bounding_box()["y"] > windows.panel(page, "selected").bounding_box()["y"]

    # Closed by a person: the block stands in Selected, and the window stays closed
    # while this piece is selected, however often Selected is drawn.
    page.evaluate("() => window.apothecaryPanels.close('part-device')")
    expect(in_selected.locator(".dev-open")).to_be_visible()
    page.evaluate("() => window.fractalViewer.renderSelectedPanel()")
    assert windows.state(page, "part-device")["open"] is False
    expect(in_selected.locator(".dev-unpin")).to_be_visible()

    # Another piece that holds a board: opened again beside the piece's other windows,
    # its block in it.
    _select(page, "cnc_router")
    expect(device.locator(".device-section")).to_be_visible(timeout=8000)
    expect(in_selected).to_have_count(0)

    # A piece with none: the window is greyed and says so.
    _select(page, "workbench")
    expect(device.locator(".panel-off")).to_have_text("workbench has no Device.")

    # A view that leaves the window out: the block is back in Selected.
    _select(page, "printer_1")
    expect(device.locator(".device-section .dev-open")).to_be_visible(timeout=8000)
    assert page.evaluate("() => window.apothecaryPanels.reset()") is True
    assert windows.state(page, "part-device")["open"] is False
    expect(in_selected.locator(".dev-open")).to_have_count(1)
    # Opened by hand, it takes its block.
    windows.open_window(page, "part-device")
    expect(device.locator(".device-section .dev-open")).to_be_visible()
    expect(in_selected).to_have_count(0)


@pytest.mark.e2e
def test_editing_survives_polling(page: Page, printer_url: str):
    """A position edit in progress is not wiped by the 2 s poll re-render."""
    _identify(printer_url)
    _pin(printer_url, "printer_1")
    page.clock.install()
    page.goto(f"{printer_url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=15000)
    _select(page, "printer_1")
    expect(page.locator(".device-section .dev-open")).to_be_visible(timeout=8000)
    _hold_clock(page)
    page.locator(".dev-open").click()
    windows.machine_ready(page, "printer")
    _polls_in_the_chart(page, 1)

    x = page.locator("#pos-x")
    x.click()
    x.fill("")
    x.type("123")
    for n in (2, 3):  # two polls land while the field is being edited
        page.clock.fast_forward(POLL_MS)
        _polls_in_the_chart(page, n)
    assert page.evaluate("document.activeElement && document.activeElement.id") == "pos-x"
    expect(x).to_have_value("123")
    # And the panel's device section did keep updating underneath.
    expect(page.locator(".device-section .temps")).to_contain_text("/210°")
    page.clock.resume()

    # Unpin from the panel: immediate (no second scan), badge gone, node keeps its last status.
    page.locator(".dev-unpin").click()
    expect(page.locator(".dev-pick")).to_be_visible(timeout=3000)
    expect(
        page.locator("#contents-list .contents-item[data-path='printer_1'] .dev-badge")
    ).to_have_count(0)


@pytest.mark.e2e
def test_a_printer_s_machine_polls_it_within_a_bound(page: Page, printer_url: str):
    """⟳ Poll in an identified printer's Machine polls it within a bound."""
    _identify(printer_url)
    _monitor(page, printer_url)
    machine = windows.machine(page)
    expect(machine.locator("#poll")).to_be_visible(timeout=15000)
    expect(machine.locator("#poll")).to_have_text("⟳ Poll")  # identified: a printer's Machine
    machine.locator("#interval").select_option("0")
    machine.locator("#poll").click()
    expect(machine.locator("#c-state")).to_contain_text("printing", timeout=5000)
    expect(machine.locator("#c-hot")).to_contain_text("/210°")  # the simulator wobbles ±0.3°


@pytest.mark.e2e
def test_query_from_panel_and_the_machine(page: Page, printer_url: str):
    """Query asks M115 without pinning; the Machine's query box runs allowlisted codes only."""
    _identify(printer_url)
    _pin(printer_url, "printer_1")
    page.goto(f"{printer_url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=15000)
    _select(page, "cnc_router")
    section = page.locator(".device-section")
    # printer_1 holds /dev/ttyFAKE1; FAKE0 (the Uno) is free.
    expect(section.locator(".dev-pick")).to_be_visible(timeout=8000)
    section.locator(".dev-pick").select_option("/dev/ttyFAKE0")
    section.locator(".dev-query").click()
    expect(section.locator(".device-query")).to_contain_text("/dev/ttyFAKE0", timeout=8000)
    # The simulated engine answers M115 on any port, so FAKE0 identifies as a printer too --
    # and querying did not pin it.
    expect(section.locator(".device-query")).to_contain_text("Marlin Apothecary Simulator")
    expect(section.locator(".dev-unpin")).to_have_count(0)
    expect(section.locator(".dev-pick")).to_be_visible()

    # The Machine's query box: a printer's; refuses non-report codes via the API.
    _select(page, "printer_1")
    page.locator(".dev-open").click()
    windows.machine_ready(page, "printer")
    machine = windows.machine(page)
    expect(machine.locator("#qform")).to_be_visible(timeout=8000)
    machine.locator("#q").fill("M119")
    machine.locator("#qform button").click()
    expect(machine.locator("#log")).to_contain_text("y_min: TRIGGERED", timeout=5000)
    machine.locator("#q").fill("M104 S200")
    machine.locator("#qform button").click()
    expect(machine.locator("#log")).to_contain_text("query refused", timeout=5000)
    expect(machine.locator("#qcodes option")).not_to_have_count(0)
    assert machine.locator("#qcodes option").count() >= 10


@pytest.mark.e2e
def test_manual_pin_poll_and_rescan(page: Page, printer_url: str):
    """Pin by typed identity; a poll lands in the badge without a Machine; Rescan scans
    once, and nothing scans on a schedule."""
    _identify(printer_url)
    _pin(printer_url, "printer_1")
    page.clock.install()
    page.goto(f"{printer_url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=15000)

    # A typed identity that nothing detects pins as "not connected" and offers Rescan.
    _select(page, "cnc_router")
    section = page.locator(".device-section")
    expect(section.locator(".dev-manual")).to_be_visible(timeout=8000)
    section.locator(".dev-manual").fill("/dev/ender")
    section.locator(".dev-manual").press("Enter")
    expect(section).to_contain_text("not connected", timeout=5000)
    expect(section.locator(".dev-rescan")).to_be_visible()
    section.locator(".dev-unpin").click()
    expect(section.locator(".dev-pick")).to_be_visible(timeout=5000)

    # A poll of the bound printer, through the board model, updates the badge with no
    # Machine open.
    _select(page, "printer_1")
    expect(page.locator(".dev-open")).to_be_visible(timeout=8000)
    page.evaluate("() => window.fractalViewer.pollNow('/dev/ttyFAKE1')")
    badge = page.locator("#contents-list .contents-item[data-path='printer_1'] .dev-badge")
    expect(badge).to_contain_text("/", timeout=5000)  # temps, not the bare 🖨
    expect(page.locator(MACHINE)).to_have_count(0)

    # Rescan is one fresh scan; time passing is none.
    scans = []
    page.on("request", lambda r: scans.append(r.url) if "/devices?fresh=1" in r.url else None)
    scan_done = "() => !window.fractalViewer.bindingsInFlight"
    _hold_clock(page)
    page.wait_for_function(scan_done)
    _select(page, "cnc_router")
    section.locator(".dev-rescan").click()
    expect(page.locator("#status")).to_contain_text("device(s) detected", timeout=8000)
    page.wait_for_function(scan_done)
    assert len(scans) == 1
    page.clock.fast_forward(30000)
    page.wait_for_function(scan_done)
    assert len(scans) == 1, "the page looked for boards on a schedule"


@pytest.mark.e2e
def test_focused_monitor_page(page: Page, fresh_url: str):
    """The printer monitor's address: the printer's Machine, pinned nowhere, a tab beside
    Pictures on the default site, its port kept in the address -- status within
    a bound, cadence, log, query, reconnect, reset. A server of its own, so the log holds
    only this test's lines."""
    _identify(fresh_url)
    page.clock.install()
    _monitor(page, fresh_url)
    expect(page).to_have_url(re.compile(r"/viewer/sites/garage\?machine=%2Fdev%2FttyFAKE1$"))
    expect(page.locator("#c-state")).to_contain_text("printing", timeout=15000)
    expect(page.locator("#ident")).to_contain_text("Marlin Apothecary Simulator")
    assert page.evaluate("() => window.apothecaryPanels.state('machine').where") == "layout"
    expect(page.locator("#c-board")).to_contain_text("held", timeout=5000)
    expect(page.locator("#c-hot")).to_contain_text("/210°")

    # Cadence: from a fresh schedule, each period brings one poll -- charted, logged, and
    # the next one scheduled, which is when the timer changes -- never two.
    _hold_clock(page)
    page.evaluate("() => window.apothecaryMachine.schedule()")
    # A poll asked before the clock was held may still be answering: its answer
    # adds to the history, so the count starts once it has landed.
    page.wait_for_function(f"() => !{MONITOR}.polling")
    polls = page.evaluate(f"() => {MONITOR}.history.length")
    for n in (1, 2, 3):
        timer = page.evaluate(f"() => {MONITOR}.timer")
        page.clock.fast_forward(POLL_MS)
        page.wait_for_function(f"(t) => {MONITOR}.timer !== t", arg=timer)
        count = polls + n  # the history this file's earlier tests left, if any, then one per poll
        expect(page.locator("#chart-span")).to_have_text(
            f"last {count} poll{'' if count == 1 else 's'}"
        )
    expect(page.locator("#chart path")).to_have_count(4)  # two series + two targets

    # Poll traffic shows when asked for; hidden, only the story is left: open, M115,
    # queries, sys lines.
    sends = page.locator("#log .tx", has_text="M105")
    page.locator("#show-polls").check()
    expect(sends.first).to_be_visible()
    page.locator("#show-polls").uncheck()
    expect(sends).to_have_count(0)
    page.locator("#q").fill("M119")
    page.locator("#qform button").click()
    expect(page.locator("#log")).to_contain_text("y_min: TRIGGERED", timeout=5000)
    page.locator("#q").fill("G28")
    page.locator("#qform button").click()
    expect(page.locator("#log")).to_contain_text("query refused", timeout=5000)

    # Reconnect keeps the log and comes back polling; reset shows the boot banner.
    page.locator("#reconnect").click()
    expect(page.locator("#log .sys", has_text="closed /dev/ttyFAKE1")).to_be_visible(timeout=6000)
    expect(page.locator("#log .sys", has_text="opened /dev/ttyFAKE1").last).to_be_visible()
    expect(page.locator("#log")).to_contain_text("y_min: TRIGGERED")  # earlier entries survived
    # A reboot cannot be undone: pressed twice, the button saying so between.
    page.locator("#reset").click()
    expect(page.locator("#reset")).to_have_text("Again to reboot")
    page.locator("#reset").click()
    expect(page.locator("#log .boot", has_text="start")).to_be_visible(timeout=8000)

    # Release drops the link and stops polling: no poll is left scheduled to reopen it.
    page.locator("#release").click()
    expect(page.locator("#c-board")).to_contain_text("not held", timeout=5000)
    expect(page.locator("#interval")).to_have_value("0")
    assert page.evaluate(f"() => {MONITOR}.timer") is None
    n1 = page.locator("#log .sys").count()
    page.clock.fast_forward(3 * POLL_MS)
    expect(page.locator("#c-board")).to_contain_text("not held")
    assert page.locator("#log .sys").count() == n1


@pytest.mark.e2e
def test_board_inside_the_printer_drives_it(page: Page, printer_url: str):
    """Pin the port to the mainboard: the printer row and panel speak for it; its status follows."""
    page.clock.install()
    page.goto(f"{printer_url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=15000)
    section = page.locator(".device-section")
    _expand_to(page, BOARD)
    expect(page.locator("#selected-body .prop-row", has_text="Name")).to_contain_text("mainboard")
    expect(section.locator(".dev-pick")).to_be_visible(timeout=8000)
    section.locator(".dev-pick").select_option("/dev/ttyFAKE1")
    section.locator(".dev-query").click()  # identifies the port (M115) without pinning
    expect(section.locator(".device-query")).to_contain_text("Marlin", timeout=8000)
    section.locator(".dev-pin").click()
    expect(section.locator(".dev-unpin")).to_be_visible(timeout=5000)

    # The printer's row carries the board's badge (dimmed, "via"), and its panel says so.
    badge = page.locator("#contents-list .contents-item[data-path='printer_1'] .dev-badge")
    expect(badge).to_be_visible()
    assert "via" in badge.get_attribute("class")
    assert badge.get_attribute("title").startswith("via frame_system.mainboard")
    _select(page, "printer_1")
    expect(section).to_contain_text("via frame_system.mainboard")
    # The printer's Selected takes its board's pin back too: Unpin, the ring's
    # Device › Unpin on the printer.
    unpin = section.locator(".dev-unpin")
    expect(unpin).to_have_attribute("title", re.compile(r"^Take the pin on its board"))
    expect(unpin).to_have_attribute("data-address", "79", timeout=8000)
    section.locator(".dev-open").click()
    expect(page.locator(MACHINE)).to_be_visible(timeout=5000)
    # The poll's sync lands on the tree even though an earlier request had already
    # moved the server's node, so printer_1 turns "printing" without a refresh.
    expect(page.locator("#status-select")).to_have_value("printing", timeout=5000)
    page.evaluate("() => window.fractalViewer.closeMachine()")

    # The via link jumps to the board's own row and panel.
    section.locator(".dev-via").click()
    expect(page.locator("#selected-body .prop-row", has_text="Name")).to_contain_text("mainboard")
    expect(section.locator(".dev-unpin")).to_be_visible()
    section.locator(".dev-unpin").click()
    expect(section.locator(".dev-manual")).to_be_visible(timeout=5000)
    expect(
        page.locator("#contents-list .contents-item[data-path='printer_1'] .dev-badge")
    ).to_have_count(0)


# A node's body as the world draws it, in apothecary's frame (z up), read back through the
# viewer's own siteAt: the real geometry, centred on the node's envelope. None while the
# placeholder box stands in for it.
# A machine drawn as its pieces is its still piece and the moving ones hung from it.
DRAWN_BODY = """(key) => {
    const v = window.fractalViewer, mesh = v.meshByName[key];
    if (!mesh || mesh.userData.isPlaceholder || mesh.userData.isDot) return null;
    const box = (m, at) => { m.geometry.computeBoundingBox();
        return m.geometry.boundingBox.clone().translate(at); };
    const b = box(mesh, mesh.position);
    for (const piece of mesh.children.filter((c) => c.isMesh && c.name.startsWith('piece:')))
        b.union(box(piece, mesh.position.clone().add(piece.position)));
    const [lo, hi] = [v.siteAt(b.min.clone()), v.siteAt(b.max.clone())];
    const [x, y, z] = [0, 1, 2].map((i) => [Math.min(lo[i], hi[i]), Math.max(lo[i], hi[i])]);
    return { min: { x: x[0], y: y[0], z: z[0] }, max: { x: x[1], y: y[1], z: z[1] } };
}"""

# The world's wire box for a printer's build volume: a unit box scaled and placed.
WIRE_VOLUME = """(name) => {
    const v = window.fractalViewer, box = v.buildVolumeMeshByName[name];
    if (!box) return null;
    const c = box.position, half = box.scale.clone().multiplyScalar(0.5);
    const [lo, hi] = [v.siteAt(c.clone().sub(half)), v.siteAt(c.clone().add(half))];
    const [x, y, z] = [0, 1, 2].map((i) => [Math.min(lo[i], hi[i]), Math.max(lo[i], hi[i])]);
    return { min: { x: x[0], y: y[0], z: z[0] }, max: { x: x[1], y: y[1], z: z[1] } };
}"""

# The build volume the board's port lays its marks in (the bed, the nozzle, a reading),
# in the printer's frame and placed at the printer.
MARKED_VOLUME = """(path) => {
    const m = window.fractalViewer.marks[path];
    if (!m || !m.marks) return null;
    const v = m.marks.volume(), [x, y, z] = window.fractalViewer.siteAt(m.marks.group.position);
    const at = { x, y, z };
    const add = (p) => ({ x: p.x + at.x, y: p.y + at.y, z: p.z + at.z });
    return { min: add(v.min), max: add(v.max) };
}"""


@pytest.mark.e2e
def test_the_printer_s_drawing_encloses_its_board_and_its_build_volume(
    page: Page, printer_url: str
):
    """The bodies land where the site puts them, in the world: printer_1 drawn at the
    garage's root encloses its mainboard, drawn inside its frame, and its build volume,
    both the world's wire box and the marks its board's port lays on the bed. (A node's
    STL arrives in its parent's frame, so it is translated; drawn untranslated, the
    printer would sit a bench-width away.)"""
    _pin(printer_url, BOARD)
    _identify(printer_url)
    page.goto(f"{printer_url}/viewer/sites/garage")
    contents = page.locator("#contents-list .contents-item")
    expect(contents.first).to_be_visible(timeout=15000)
    page.wait_for_function(
        "() => { const m = window.fractalViewer.marks['printer_1']; return m && m.marks; }",
        timeout=15000,
    )
    page.evaluate("() => window.fractalViewer.waveDone")
    printer = page.evaluate(DRAWN_BODY, "printer_1")
    assert printer, "printer_1 is drawn from its part's STL"
    wire = page.evaluate(WIRE_VOLUME, "printer_1")
    marked = page.evaluate(MARKED_VOLUME, "printer_1")
    origin = page.evaluate("() => window.fractalViewer.nodeByPath('printer_1').position")

    page.evaluate("() => { const v = window.fractalViewer; v.zoomIn('printer_1'); }")
    page.evaluate("() => window.fractalViewer.zoomIn('frame_system')")
    expect(contents.filter(has_text="mainboard")).to_be_visible(timeout=10000)
    page.evaluate("() => window.fractalViewer.waveDone")
    board = page.evaluate(DRAWN_BODY, BOARD)
    assert board, "the mainboard is drawn from its part's STL"

    drawn = {"printer": printer, "board": board, "wire": wire, "marked": marked}
    for name in ("board", "wire", "marked"):
        inner = drawn[name]
        for axis in "xyz":
            assert printer["min"][axis] - 1 <= inner["min"][axis], (name, axis, drawn)
            assert inner["max"][axis] <= printer["max"][axis] + 1, (name, axis, drawn)
    # An Ender 3, drawn as it is: 472 wide with the PSU and the spool tube, and its
    # board on the floor of the electronics box (21 up, the board 5 in it).
    assert printer["max"]["x"] - printer["min"]["x"] == pytest.approx(472, abs=1)
    assert board["min"]["z"] - origin["z"] == pytest.approx(26, abs=1)


# The wire box and the marks of one machine read at one instant, with how far its bed
# stands along Y from where its frame's origin has it.
ONE_FRAME = f"""(path) => ({{
    wire: ({WIRE_VOLUME})(path),
    marked: ({MARKED_VOLUME})(path),
    offset: window.fractalViewer.marks[path].marks.bedOffset(),
}})"""


@pytest.mark.e2e
def test_the_printer_s_wire_box_and_marks_stand_in_one_frame_wherever_the_layout_moves_it(
    page: Page, printer_url: str
):
    """printer_1's wire box and the marks its board's port lays on its bed are drawn from
    one frame: the box is the marks' volume, moved along Y by what the bed carries. Moved
    100 mm by its Position, both stand where it now stands. Stepped into, its grid lies
    on its bed, in lines 10 mm apart from the volume's corner, riding the bed."""
    _pin(printer_url, BOARD)
    _identify(printer_url)
    page.goto(f"{printer_url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=15000)
    page.wait_for_function(
        "() => { const m = window.fractalViewer.marks['printer_1'];"
        " return m && m.marks && m.marks.known(); }",
        timeout=15000,
    )
    page.evaluate("() => window.fractalViewer.waveDone")

    def one_frame():
        seen = page.evaluate(ONE_FRAME, "printer_1")
        wire, marked, offset = seen["wire"], seen["marked"], seen["offset"]
        for axis in "xz":
            for end in ("min", "max"):
                assert wire[end][axis] == pytest.approx(marked[end][axis], abs=0.01), seen
        for end in ("min", "max"):
            assert wire[end]["y"] == pytest.approx(marked[end]["y"] + offset, abs=0.01), seen
        return seen

    before = one_frame()
    _select(page, "printer_1")
    x = page.evaluate("() => window.fractalViewer.nodeByPath('printer_1').position.x")
    page.locator("#pos-x").fill(str(x + 100))
    page.locator("#pos-x").dispatch_event("change")
    expect(page.locator("#status")).to_contain_text("Layout", timeout=10000)
    after = one_frame()
    for name in ("wire", "marked"):
        assert after[name]["min"]["x"] - before[name]["min"]["x"] == pytest.approx(100, abs=0.01)

    page.evaluate("() => window.fractalViewer.zoomIn('printer_1')")
    page.wait_for_function("() => window.fractalViewer.focusPath.join('.') === 'printer_1'")
    grid = page.evaluate(
        """() => {
            const v = window.fractalViewer, g = v.gridHelper, m = v.marks['printer_1'].marks;
            const [x, y, z] = v.siteAt(g.position), at = v.siteAt(m.group.position);
            const lo = m.volume().min;
            return { path: g.userData.path, pitch: g.userData.pitch, at: [x, y, z],
                     bed: [at[0] + lo.x, at[1] + lo.y + m.bedOffset(), at[2] + lo.z] };
        }"""
    )
    assert grid["path"] == "printer_1" and grid["pitch"] == 10, grid
    assert grid["at"][0] == pytest.approx(grid["bed"][0], abs=0.01), grid
    assert grid["at"][1] == pytest.approx(grid["bed"][1], abs=0.01), grid
    assert grid["at"][2] == pytest.approx(grid["bed"][2] + 0.3, abs=0.01), grid


@pytest.mark.e2e
def test_a_poll_answered_after_arming_does_not_disarm_the_page(page: Page, printer_url: str):
    """A poll asked before Control is armed carries the latch as it was then
    (disarmed). If its answer lands after the arm's, the page must not take it:
    the server is armed, and the pad stays open."""
    _identify(printer_url)
    _monitor(page, printer_url)
    expect(page.locator("#c-state")).not_to_have_text("—", timeout=10000)
    page.locator("#interval").select_option("0")  # only the poll this test sends

    # The poll's answer is read at once (disarmed) and handed to the page only once
    # the arm has answered: inside the page, so the arm is not held up.
    page.evaluate(
        """() => {
            const real = window.fetch;
            let release;
            const armed = new Promise((ok) => { release = ok; });
            window.__release = release;
            window.__held = 0;
            window.__taken = false;
            window.fetch = async (url, opts) => {
                const r = await real(url, opts);
                if (String(url).includes('/firmware/printers/status')) {
                    window.__held++;
                    await armed;
                } else if (window.__held && String(url).includes('/firmware/printers/log')) {
                    window.__taken = true;  // a poll pulls the log once its answer is taken
                }
                return r;
            };
        }"""
    )
    page.locator("#poll").click()
    page.wait_for_function("() => window.__held >= 1")
    page.locator("#ctl").click()
    expect(page.locator("#control")).to_be_visible(timeout=5000)
    page.evaluate("() => window.__release()")
    page.wait_for_function("() => window.__taken")
    assert page.locator("#ctl").is_checked()
    expect(page.locator("#control")).to_be_visible()
    page.locator("#ctl-disarm").click()


@pytest.mark.e2e
def test_control_overlay_is_latched(page: Page, printer_url: str):
    """Nothing heats or moves until Control is armed; armed, the effect shows within a poll."""
    _identify(printer_url)
    _monitor(page, printer_url)
    expect(page.locator("#c-state")).not_to_have_text("—", timeout=10000)
    expect(page.locator("#control")).to_be_hidden()
    assert not page.locator("#ctl").is_checked()
    # The API refuses control while disarmed; only the emergency stop would go.
    r = page.request.post(
        f"{printer_url}/firmware/printers/command",
        data={"port": "/dev/ttyFAKE1", "command": "M140 S60"},
    )
    assert r.status == 409

    page.locator("#ctl").check()
    expect(page.locator("#control")).to_be_visible(timeout=5000)
    expect(page.locator("#ctl-ttl")).to_contain_text(":")
    page.locator("#h-bed").fill("45")
    page.locator("#control button[data-cmd='M140 S{h-bed}']").click()
    expect(page.locator("#c-bed")).to_contain_text("/45°", timeout=WITHIN_A_POLL)
    expect(page.locator("#log .tx.control", has_text="M140 S45")).to_be_visible()

    # An out-of-bounds value never reaches the board.
    page.locator("#h-hot").fill("900")
    page.locator("#control button[data-cmd='M104 S{h-hot}']").click()
    expect(page.locator("#ctl-sent")).to_contain_text("above 300", timeout=5000)
    assert page.locator("#log .tx.control", has_text="M104 S900").count() == 0

    # Pause the SD print, then a jog: three lines, relative mode restored, the
    # position card follows; resume afterwards.
    page.locator("#control button[data-cmd='M25']").click()
    expect(page.locator("#c-state")).to_contain_text("idle", timeout=WITHIN_A_POLL)
    page.locator("#control button[data-step='10']").click()
    page.locator("#control button[data-jog='Y+']").click()
    expect(page.locator("#log .tx.control", has_text="G90").last).to_be_visible(timeout=8000)
    expect(page.locator("#c-pos")).to_contain_text("Y10.0", timeout=WITHIN_A_POLL)
    page.locator("#control button[data-cmd='M24']").click()
    expect(page.locator("#c-state")).to_contain_text("printing", timeout=WITHIN_A_POLL)

    # Disarm: overlay gone, commands refused again; the latch state survives a reload.
    page.locator("#ctl-disarm").click()
    expect(page.locator("#control")).to_be_hidden(timeout=3000)
    assert not page.locator("#ctl").is_checked()
    page.locator("#ctl").check()
    expect(page.locator("#control")).to_be_visible(timeout=5000)
    page.reload()
    expect(page.locator("#c-state")).not_to_have_text("—", timeout=10000)
    expect(page.locator("#control")).to_be_visible(timeout=5000)
    page.locator("#ctl-disarm").click()
    expect(page.locator("#control")).to_be_hidden(timeout=3000)


# Whether a piece's middle is drawn inside the world's window.
FRAMED = """(key) => {
    const v = window.fractalViewer, b = v.renderNodeByKey[key].world_bounds;
    const s = v.sceneAt(...b.min.map((m, i) => (m + b.max[i]) / 2)).project(v.camera);
    const world = v.renderer.domElement.getBoundingClientRect();
    const x = world.left + (s.x + 1) / 2 * world.width, y = world.top + (1 - s.y) / 2 * world.height;
    return world.width > 0 && Math.abs(s.x) < 0.5 && Math.abs(s.y) < 0.5
        && x > world.left && x < world.right && y > world.top && y < world.bottom;
}"""


@pytest.mark.e2e
def test_each_axis_of_the_printer_homes_alone_and_only_while_armed(page: Page, printer_url: str):
    """Home X, Home Y and Home Z each send `G28 X`, `G28 Y` or `G28 Z` and no other line,
    and only that axis goes back to zero; disarmed, the pad is not there and the board is
    refused the line."""
    _identify(printer_url)
    _monitor(page, printer_url)
    expect(page.locator("#c-state")).not_to_have_text("—", timeout=10000)
    expect(page.locator("#control")).to_be_hidden()
    refused = page.request.post(
        f"{printer_url}/firmware/printers/command", data={"port": PRINTER, "command": "G28 X"}
    )
    assert refused.status == 409

    page.locator("#ctl").check()
    pad = page.locator("#control")
    expect(pad).to_be_visible(timeout=5000)

    def position() -> dict:
        text = page.locator("#c-pos").inner_text()
        return {a: float(v) for a, v in re.findall(r"([XYZ])\s*(-?\d+(?:\.\d+)?)", text)}

    def sent() -> list:
        return page.locator("#log .tx.control").all_inner_texts()

    # The SD print paused, each axis 10 mm from zero, so each home has somewhere to
    # come back from.
    pad.locator("button[data-cmd='M25']").click()
    expect(page.locator("#c-state")).to_contain_text("idle", timeout=WITHIN_A_POLL)
    pad.locator("button[data-step='10']").click()
    for jog in ("X+", "Y+", "Z+"):
        pad.locator(f"button[data-jog='{jog}']").click()
    expect(page.locator("#c-pos")).to_contain_text("Z10.0", timeout=WITHIN_A_POLL)
    assert position() == {"X": 10.0, "Y": 10.0, "Z": 10.0}

    homes = []
    for axis, left in (("X", {"Y": 10.0, "Z": 10.0}), ("Y", {"Z": 10.0}), ("Z", {})):
        home = pad.locator(f"button[data-cmd='HOME-{axis}']")
        expect(home).to_have_attribute(
            "title",
            re.compile(
                rf"^Home {axis} alone \(G28 {axis}\): the other axes stay where they stand\. "
                r"Moves the machine: control must be armed · ⌗\d+$"
            ),
        )
        home.click()
        expect(page.locator("#log .tx.control", has_text=f"G28 {axis}").last).to_be_visible(
            timeout=5000
        )
        expect(page.locator("#c-pos")).to_contain_text(f"{axis}0.0", timeout=WITHIN_A_POLL)
        got = position()
        assert got[axis] == 0.0 and all(got[a] == v for a, v in left.items()), (axis, got)
        homes.append(f"G28 {axis}")
        said = [m.group(0) for t in sent() if (m := re.search(r"G28(?: [XYZ])*$", t.strip()))]
        assert sorted(said) == homes, (axis, sent())
    page.locator("#ctl-disarm").click()
    expect(pad).to_be_hidden(timeout=3000)


def _ring_control_pad(page: Page) -> None:
    """The canvas ring's Panels › Machine › Control pad."""
    page.locator("#viewer-canvas").click(
        button="right", modifiers=["Control"], position={"x": 30, "y": 30}
    )
    expect(page.locator("#ring-overlay")).to_be_visible(timeout=5000)
    page.keyboard.press("4")  # Panels
    page.keyboard.press("4")  # Machine
    page.keyboard.press("6")  # Control pad
    expect(page.locator("#ring-overlay")).to_have_count(0)


@pytest.mark.e2e
def test_armed_the_pad_opens_a_loud_window_beside_the_world_and_goes_back(
    page: Page, printer_url: str
):
    """Armed, the control pad leaves the Machine for a window of its own beside the
    world: its tab red and saying Control pad, as the ring names it, its tooltip naming
    the printer it heats and moves, its frame loud,
    the world narrower with printer_1 framed in the middle of it, and still there with
    another tab in front of the Machine. Its ⇥ Put back, its tab's ✕ and the ring's
    Panels › Machine › Control pad put it back as the Machine's last child, and the world is as
    wide as it was; ⧉ Pop out and the ring pop it out again. Disarmed, it goes back;
    armed again, it pops out."""
    _pin(printer_url, BOARD)
    _identify(printer_url)
    page.goto(f"{printer_url}/firmware/monitor?port=/dev/ttyFAKE1")
    expect(page.locator("#c-state")).not_to_have_text("—", timeout=10000)
    machine, pad = page.locator(MACHINE), page.locator("#control")
    expect(machine.locator("#control")).to_be_hidden()
    width = windows.world_width(page)

    page.locator("#ctl").check()
    window = windows.panel(page, "control")
    expect(window.locator("#control")).to_be_visible(timeout=5000)
    expect(machine.locator("#control")).to_have_count(0)
    expect(pad).to_have_class(re.compile(r"\bout\b"))
    expect(pad.locator(".head")).to_contain_text("printer_1 armed: it can heat and move")
    expect(pad.locator("#ctl-pop")).to_have_text("⇥ Put back")
    tab = windows.tab(page, "control")
    expect(tab).to_have_class(re.compile(r"\bloud\b"))
    expect(tab).to_have_text("🔓 Control pad")
    expect(tab).to_have_attribute("title", re.compile(r"^printer_1's control pad"))
    expect(page.locator(".panel-window.loud", has=pad)).to_be_visible()
    # Beside the world, on its right: the world narrower, printer_1 framed in it.
    world = page.locator(windows.WORLD).bounding_box()
    assert window.bounding_box()["x"] >= world["x"] + world["width"] - 1
    assert world["width"] < width - 100, (world, width)
    page.wait_for_function(FRAMED, arg="printer_1", timeout=5000)
    # Another tab in front of the Machine: the Machine is hidden, the pad is not.
    windows.show(page, "pictures")
    expect(machine).to_be_hidden(timeout=5000)
    expect(pad).to_be_visible()
    windows.show(page, "machine")
    expect(machine).to_be_visible(timeout=5000)

    # ⇥ Put back: in the Machine, its window gone, the world as wide as it was.
    pad.locator("#ctl-pop").click()
    expect(machine.locator("#control")).to_be_visible()
    expect(pad).not_to_have_class(re.compile(r"\bout\b"))
    expect(windows.tab(page, "control")).to_have_count(0)
    expect(pad.locator("#ctl-pop")).to_have_text("⧉ Pop out")
    windows.world_is(page, width)
    # ⧉ Pop out: out again; its tab's ✕: back.
    pad.locator("#ctl-pop").click()
    expect(window.locator("#control")).to_be_visible(timeout=5000)
    windows.close(page, "control")
    expect(machine.locator("#control")).to_be_visible()
    windows.world_is(page, width)
    # The toggle is the canvas ring's Panels › Machine › Control pad, and wears its address.
    expect(pad.locator("#ctl-pop")).to_have_attribute("data-address", "446", timeout=5000)
    _ring_control_pad(page)
    expect(window.locator("#control")).to_be_visible(timeout=5000)
    expect(page.locator("#status")).to_contain_text(
        "printer_1's control pad is in a loud window of its own beside the world"
    )
    _ring_control_pad(page)
    expect(machine.locator("#control")).to_be_visible()
    expect(page.locator("#status")).to_contain_text(
        "printer_1's control pad put back in its Machine"
    )

    # Put back, then disarmed and armed again: out again.
    page.locator("#ctl-disarm").click()
    expect(machine.locator("#control")).to_be_hidden(timeout=3000)
    page.locator("#ctl").check()
    expect(window.locator("#control")).to_be_visible(timeout=5000)
    expect(machine.locator("#control")).to_have_count(0)
    pad.locator("#ctl-disarm").click()
    expect(machine.locator("#control")).to_be_hidden(timeout=3000)
    expect(windows.tab(page, "control")).to_have_count(0)
    windows.world_is(page, width)


GONE = "printer_1 disarmed, its pad gone with its Machine"


def _armed(page: Page, url: str):
    """printer_1's board pinned, its Machine open, control armed there: the pad out."""
    _pin(url, BOARD)
    _identify(url)
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=15000)
    _select(page, "printer_1")
    page.locator(".dev-open").click()
    windows.machine_ready(page, "printer")
    page.locator("#ctl").check()
    expect(windows.panel(page, "control").locator("#control")).to_be_visible(timeout=5000)


def _armed_now(url: str) -> bool:
    r = httpx.get(f"{url}/firmware/printers/control", params={"port": PRINTER}, timeout=15.0)
    return r.json()["armed"]


def _disarmed(url: str):
    for _ in range(50):
        if not _armed_now(url):
            return
        time.sleep(0.1)
    raise AssertionError("printer_1 is still armed with its Machine gone")


@pytest.mark.e2e
def test_another_board_s_machine_keeps_the_armed_one_open_beside_it(page: Page, printer_url: str):
    """Another board's Machine opened, the armed one is kept open beside it, in a window of
    its own with its pad, latch and ⏹, and stays armed: its pad never leaves the screen.
    Its own Machine opened again is the same Machine, and leaves it armed. Closed by its
    kept window's ✕, it goes, and its board is disarmed, said."""
    _armed(page, printer_url)
    page.evaluate("() => window.fractalViewer.openMachine('printer_1')")
    expect(windows.tab(page, "control")).to_have_count(1)
    assert _armed_now(printer_url)

    page.evaluate(f"() => window.fractalViewer.openMachineFor('{UNO}')")
    expect(windows.tab(page, "control")).to_have_count(0, timeout=5000)
    expect(page.locator("#status")).to_have_text(
        f"Opened {UNO}'s Machine: ⌗ Panels › Windows › Machine view lays out its sections"
    )
    expect(windows.tab(page, "kept-machine-1")).to_have_text("🔓 printer_1")
    kept = windows.panel(page, "kept-machine-1")
    expect(kept.locator("#ctl")).to_be_checked()
    windows.show(page, "kept-machine-1")
    expect(kept.locator("#control")).to_be_visible()
    expect(kept.locator("#estop")).to_be_visible()
    assert _armed_now(printer_url)

    windows.close(page, "kept-machine-1")
    expect(page.locator("#status")).to_have_text(GONE)
    _disarmed(printer_url)


@pytest.mark.e2e
def test_the_machine_closed_by_its_cross_disarms_its_board(page: Page, printer_url: str):
    """The Machine's ✕: its board disarmed, said alone."""
    _armed(page, printer_url)
    windows.close(page, "machine")
    expect(windows.tab(page, "control")).to_have_count(0, timeout=5000)
    expect(page.locator("#status")).to_have_text(GONE)
    _disarmed(printer_url)


@pytest.mark.e2e
def test_another_site_loaded_disarms_the_board_it_leaves(page: Page, printer_url: str):
    """Another site loaded: the board left in the garage disarmed, said ahead of Loaded."""
    _armed(page, printer_url)
    page.evaluate("() => window.fractalViewer.loadSite('theatre')")
    expect(windows.tab(page, "control")).to_have_count(0, timeout=5000)
    expect(page.locator("#status")).to_have_text(re.compile(f"^{GONE} · Loaded: "), timeout=15000)
    _disarmed(printer_url)


@pytest.mark.e2e
def test_its_board_unpinned_disarms_it(page: Page, printer_url: str):
    """The board leaving the site, its pin taken back in Selected: its Machine goes with
    it, and it is disarmed, said ahead of the unpin."""
    _armed(page, printer_url)
    page.locator(".dev-unpin").click()
    expect(windows.tab(page, "control")).to_have_count(0, timeout=5000)
    expect(page.locator("#status")).to_have_text(
        re.compile(f"^{GONE} · printer_1's board {BOARD}: device unpinned"), timeout=5000
    )
    _disarmed(printer_url)


@pytest.mark.e2e
def test_a_bed_reading_needs_no_latch_and_a_probe_does(page: Page, fresh_url: str):
    """Read mesh needs no latch and fills the heatmap; Probe bed needs it, shows its stage
    while the port is held, and saves a record the history lists. A server of its own:
    no reading yet, and a log that holds only this test's lines."""
    _identify(fresh_url)
    _monitor(page, fresh_url)
    expect(page.locator("#c-state")).not_to_have_text("—", timeout=10000)
    expect(page.locator("#level-stats")).to_contain_text("no reading yet")
    expect(page.locator("#level-history > div")).to_have_count(0)

    # A read: no latch, no movement, a 5x5 mesh from the simulator within a few seconds.
    page.locator("#level-read").click()
    expect(page.locator("#mesh .cell")).to_have_count(25, timeout=15000)
    expect(page.locator("#level-stats")).to_contain_text("read ·")
    expect(page.locator("#level-stats")).to_contain_text("probe offset X-44 Y-10 Z-3.15")
    expect(page.locator("#level-history > div")).to_have_count(1)
    expect(page.locator("#level-history .pick.on")).to_contain_text("read")
    assert page.locator("#log .tx.control", has_text="G29").count() == 0

    # Disarmed, the probe is greyed, saying why, and one asked for all the same is refused
    # before it reaches the board.
    expect(page.locator("#level-probe")).to_be_disabled()
    expect(page.locator("#level-probe")).to_have_attribute(
        "title", re.compile(r"^Disabled: .*arm control first")
    )
    page.evaluate("() => window.apothecaryMachine.level.start(true)")
    expect(page.locator("#log .sys", has_text="arm control first")).to_be_visible(timeout=3000)
    assert page.locator("#log .tx.control", has_text="G29").count() == 0

    # Armed, the page asks, then homes and probes; the state card says the port is
    # held for the duration, and the record appears when it is done.
    page.locator("#ctl").check()
    expect(page.locator("#control")).to_be_visible(timeout=5000)
    expect(page.locator("#level-probe")).to_be_enabled()
    page.once("dialog", lambda d: d.accept())
    page.locator("#level-probe").click()
    expect(page.locator("#level-job")).to_contain_text("…", timeout=5000)
    expect(page.locator("#level-job")).to_have_text("", timeout=30000)
    expect(page.locator("#level-history > div")).to_have_count(2, timeout=5000)
    expect(page.locator("#level-stats")).to_contain_text("probe ·")
    # The probe said where each point lies (G29 V3), and the line says where the grid is.
    expect(page.locator("#level-stats")).to_contain_text("probed X 10–176, Y 10–210 mm")
    expect(page.locator("#log .tx.control", has_text="G29")).to_have_count(1)
    expect(page.locator("#log .sys", has_text="bed reading saved")).to_have_count(2)
    record_id = page.evaluate("() => window.apothecaryMachine.level.shown().id")
    r = page.request.get(f"{fresh_url}/firmware/printers/leveling/{record_id}")
    assert r.ok and len(r.json()["mesh"]) == 5 and r.json()["method"] == "probe"


@pytest.mark.e2e
def test_the_reading_shown_is_drawn_over_the_bed(page: Page, printer_url: str):
    """The reading a printer's Machine shows is the one the world draws over its bed:
    the newest at first, a 5x5 surface; picking another from the Machine's history
    swaps the heatmap and the surface."""
    _pin(printer_url, BOARD)
    _identify(printer_url)
    read_id = _read_the_bed(printer_url)
    probe_id = _read_the_bed(printer_url, probe=True)
    _monitor(page, printer_url)
    machine = windows.machine(page)
    expect(machine.locator("#c-state")).not_to_have_text("—", timeout=15000)
    assert page.evaluate("() => window.apothecaryPanels.state('machine').where") == "layout"
    marks = "window.fractalViewer.marks['printer_1']"
    shown = f"() => {marks} && {marks}.marks && {marks}.marks.mesh()"
    page.wait_for_function(f"(id) => ({shown})() && ({shown})().record_id === id", arg=probe_id)
    assert page.evaluate(f"() => {marks}.marks.mesh().rows") == 5
    # Drawn where the probe said its points lie, not by the estimate.
    assert page.evaluate(f"() => {marks}.marks.mesh().bounds") == {
        "min": {"x": 10, "y": 10},
        "max": {"x": 176, "y": 210},
    }
    machine.locator("#level-history .pick", has_text="read").first.click()
    expect(machine.locator("#level-stats")).to_contain_text("read ·")
    page.wait_for_function(f"(id) => ({shown})().record_id === id", arg=read_id)


# How many bed readings the scene draws now: three.js passes over what is hidden, and
# over everything a hidden thing holds, as the renderer does.
BED_MESH_DRAWN = (
    "() => { let n = 0; window.fractalViewer.scene.traverseVisible("
    "(o) => { if (o.userData.layer === 'bed-mesh') n += 1; }); return n; }"
)
# A reading the page's own event shows after the layer is hidden: the printer's.
A_LATER_READING = {
    "id": "20260921T090000.000-dev_ttyFAKE1",
    "port": PRINTER,
    "board": "FAKESERIAL1",
    "machine": "printer",
    "at": "2026-09-21T09:00:00.000000Z",
    "method": "read",
    "mesh": [[0.0, 0.2, 0.3], [0.1, 0.25, 0.4], [0.05, 0.3, 0.5]],
    "stats": {"range": 0.5, "mean": 0.23},
    "firmware": "Marlin made up",
}


@pytest.mark.e2e
def test_the_bed_mesh_is_a_layer_hidden_and_shown_again(page: Page, printer_url: str):
    """The reading over the printer's bed is the Bed mesh layer's: its Shown tick in the
    Layers window takes it out of the scene, kept rather than dropped; a reading shown
    afterwards is drawn hidden too; the choice holds over a reload, as every layer's;
    and the ring's View › Layers › World › Bed mesh › Shown puts it back."""
    _pin(printer_url, BOARD)
    _identify(printer_url)
    read_id = _read_the_bed(printer_url)
    open_garage(page, printer_url, settle=False)
    wears(page, "printer_1")
    marks = "window.fractalViewer.marks['printer_1']"
    shown = f"() => {marks} && {marks}.marks && {marks}.marks.mesh()"
    page.wait_for_function(
        f"(id) => ({shown})() && ({shown})().record_id === id", arg=read_id, timeout=15000
    )
    assert page.evaluate(BED_MESH_DRAWN) == 1

    windows.from_the_windows_menu(page, "layers")
    tick = page.locator(
        ".panel[data-panel='layers'] input[data-layer='bed-mesh'][data-kind='shown']"
    )
    expect(tick).to_be_checked()
    tick.uncheck()
    said(page, "Bed mesh: hidden")
    assert page.evaluate(BED_MESH_DRAWN) == 0
    assert page.evaluate(f"() => {marks}.marks.mesh().record_id") == read_id

    page.evaluate(
        "(reading) => window.dispatchEvent(new CustomEvent('apothecary:mesh', { detail: reading }))",
        A_LATER_READING,
    )
    page.wait_for_function(f"(id) => ({shown})().record_id === id", arg=A_LATER_READING["id"])
    assert page.evaluate(BED_MESH_DRAWN) == 0

    page.reload()
    wears(page, "printer_1")
    page.wait_for_function(
        f"(id) => ({shown})() && ({shown})().record_id === id", arg=read_id, timeout=15000
    )
    assert "bed-mesh" in page.evaluate("() => window.fractalViewer.pickScope.toJSON().hidden")
    assert page.evaluate(BED_MESH_DRAWN) == 0

    rings.on_world(page, "View", "Layers", "World", "Bed mesh", "Shown")
    said(page, "Bed mesh: shown")
    assert page.evaluate(BED_MESH_DRAWN) == 1


@pytest.mark.e2e
def test_a_corner_button_is_four_lines_to_paper_height(page: Page, printer_url: str):
    """A corner button: four absolute lines, the last one at paper height, sent armed; the
    corners are the printer's own, from the build volume where it is pinned."""
    _pin(printer_url, BOARD)
    _identify(printer_url)
    _monitor(page, printer_url)
    expect(page.locator("#c-state")).not_to_have_text("—", timeout=10000)
    # None until the printer's frame has said its volume: no corner is guessed.
    page.wait_for_function("() => window.apothecaryMachine.level.lines('BR')", timeout=10000)
    lines = page.evaluate("() => window.apothecaryMachine.level.lines('BR')")
    assert lines == ["G90", "G1 Z5 F3000", "G1 X190 Y190 F3000", "G1 Z0.2 F600"]
    page.locator("#ctl").check()
    expect(page.locator("#control")).to_be_visible(timeout=5000)
    page.locator("#control button[data-cmd='M25']").click()  # the simulator is printing
    expect(page.locator("#c-state")).to_contain_text("idle", timeout=WITHIN_A_POLL)
    page.locator("#level-card button[data-corner='FL']").click()
    expect(page.locator("#log .tx.control", has_text="G1 X30 Y30 F3000")).to_be_visible(
        timeout=8000
    )
    expect(page.locator("#c-pos")).to_contain_text("X30.0", timeout=WITHIN_A_POLL)


# Seconds to stream, dwell or no dwell: each line is a round trip to the simulator, a
# millisecond at least, so a pause and a cancel land mid-file.
SLOW = "".join(f"G1 X{i % 200} Y{i % 200}\n" for i in range(6000))
# A minute at the least, whatever else the machine is doing: each move dwells 20 ms
# on the simulator's own clock, so a print still running when a slow page gets to
# it is not left to the page's speed.
A_MINUTE = "".join(f"G1 X{i % 200} Y{i % 200}\nG4 P20\n" for i in range(3000))


@pytest.mark.e2e
def test_a_file_is_kept_or_refused_and_nothing_leaves_disarmed(page: Page, printer_url: str):
    """Keep a file from the page; one the seam refuses is kept and said so; disarmed,
    Print sends nothing."""
    _identify(printer_url)
    _monitor(page, printer_url)
    expect(page.locator("#c-state")).not_to_have_text("—", timeout=10000)
    expect(page.locator("#print-start")).to_be_hidden()
    with page.expect_response(
        lambda r: r.request.method == "POST" and "/firmware/printers/prints" in r.url
    ) as slow:
        page.locator("#print-file").set_input_files(
            {"name": "slow cube.gcode", "mimeType": "text/plain", "buffer": SLOW.encode()}
        )
    expect(page.locator("#print-pick")).to_contain_text(
        "slow cube.gcode · 6000 lines", timeout=8000
    )
    expect(page.locator("#log .sys", has_text="kept slow cube.gcode: 6000 lines")).to_be_visible()
    expect(page.locator("#print-start")).to_be_visible()  # shown for a kept file; greyed below
    # A file the seam refuses is kept, said so, and never sent.
    page.locator("#print-file").set_input_files(
        {"name": "eeprom.gcode", "mimeType": "text/plain", "buffer": b"G28\nM500\n"}
    )
    expect(page.locator("#print-pick")).to_contain_text("refused: line 2: M500", timeout=8000)
    # By its id, which keeping it again keeps; its label's kept time moves.
    page.locator("#print-pick").select_option(slow.value.json()["id"])

    # Disarmed: the button is greyed and says why, so nothing leaves the page.
    expect(page.locator("#print-start")).to_be_disabled(timeout=8000)
    expect(page.locator("#print-start")).to_have_attribute(
        "title", re.compile(r"^Disabled: .*arm control first")
    )
    assert not page.evaluate("() => window.apothecaryMachine.print.job().running")


def _armed_with_the_card_paused(page: Page, url: str, file_id: str):
    """The printer's Machine with a kept file picked, control armed and the card's own
    print paused, which a print from here needs."""
    _identify(url)
    _monitor(page, url)
    expect(page.locator("#c-state")).not_to_have_text("—", timeout=10000)
    expect(page.locator(f"#print-pick option[value='{file_id}']")).to_be_attached()
    page.locator("#print-pick").select_option(file_id)
    page.locator("#ctl").check()
    expect(page.locator("#control")).to_be_visible(timeout=5000)
    page.locator("#control button[data-cmd='M25']").click()
    expect(page.locator("#c-state")).to_contain_text("idle", timeout=WITHIN_A_POLL)


@pytest.mark.e2e
def test_a_print_from_here_pauses_from_the_ring_and_cancels(page: Page, printer_url: str):
    """Print a kept file armed; the ring's Print cell pauses it, Resume resumes, Cancel
    cancels, and the record says so."""
    # A minute at the least, so the cancel lands mid-file however long the page takes to
    # get to it.
    _armed_with_the_card_paused(page, printer_url, _keep(printer_url, "slow cube.gcode", A_MINUTE))
    page.once("dialog", lambda d: d.accept())
    page.locator("#print-start").click()
    expect(page.locator("#print-progress")).to_contain_text(
        "slow cube.gcode · printing", timeout=5000
    )
    expect(page.locator("#c-state")).to_contain_text("printing", timeout=WITHIN_A_POLL)
    expect(page.locator("#c-state-s")).to_contain_text("print from here: printing")
    expect(
        page.locator("#log .sys", has_text="print started: slow cube.gcode (6000 lines)")
    ).to_be_visible()
    # The stream stays out of the log; the progress bar moves.
    page.wait_for_function("() => window.apothecaryMachine.print.job().sent >= 6", timeout=8000)
    assert page.locator("#log .tx", has_text="G1 X3 Y3").count() == 0

    # Pause from the ring: Control > Print > Pause goes to the print from here, not the card.
    # Nothing is selected and the Machine stands for a port pinned nowhere, so m opens its
    # device ring.
    m25_before = page.locator("#log .tx.control", has_text="M25").count()
    page.keyboard.press("m")
    expect(page.locator("#ring-overlay")).to_be_visible(timeout=5000)
    page.keyboard.press("7")
    page.keyboard.press("9")
    expect(page.locator("#ring-overlay .title")).to_have_text("Print")
    page.keyboard.press("6")
    expect(page.locator("#ring-overlay")).to_have_count(0)
    expect(page.locator("#print-progress")).to_contain_text("· paused ·", timeout=5000)
    assert page.locator("#log .tx.control", has_text="M25").count() == m25_before
    sent = page.evaluate("() => window.apothecaryMachine.print.job().sent")
    # The server's job is paused too; that a paused job feeds nothing is test_firmware_gcode's.
    job = page.request.get(f"{printer_url}/firmware/printers/print?port=/dev/ttyFAKE1").json()
    assert job["stage"] == "paused" and job["sent"] <= sent + 1
    expect(page.locator("#print-resume")).to_be_enabled()
    page.locator("#print-resume").click()
    expect(page.locator("#print-progress")).to_contain_text("· printing ·", timeout=5000)
    page.wait_for_function(
        "(n) => window.apothecaryMachine.print.job().sent > n + 2", arg=sent, timeout=8000
    )
    page.locator("#print-cancel").click()
    expect(page.locator("#print-cancel")).to_have_text("Again to abort")
    page.locator("#print-cancel").click()
    expect(page.locator("#print-progress")).to_contain_text("· cancelled ·", timeout=8000)
    expect(page.locator("#print-history")).to_contain_text(
        "print · slow cube.gcode · cancelled", timeout=5000
    )
    expect(page.locator("#log .tx.control", has_text="M104 S0").last).to_be_visible()
    expect(page.locator("#print-start")).to_be_enabled(timeout=5000)
    # Cancel ended the print's job, cancelled, and said why.
    job_id = page.evaluate("() => window.apothecaryMachine.print.job().job_id")
    job = page.request.get(f"{printer_url}/jobs/{job_id}").json()
    assert job["outcome"] == "cancelled" and "heaters" in job["reason"], job
    assert job["input"]["name"] == "slow cube.gcode" and job["finished_at"]


@pytest.mark.e2e
def test_a_short_file_prints_to_the_end(page: Page, printer_url: str):
    """A short file runs to the end: done, recorded, and the state card is the board's again."""
    dot = _keep(printer_url, "dot.gcode", "G28\nG1 X5 Y5 E0.1\nM84\n")
    _armed_with_the_card_paused(page, printer_url, dot)
    expect(page.locator("#print-pick")).to_contain_text("dot.gcode · 3 lines")
    page.once("dialog", lambda d: d.accept())
    page.locator("#print-start").click()
    expect(page.locator("#print-progress")).to_contain_text("dot.gcode · done · 3/3", timeout=10000)
    expect(page.locator("#print-history")).to_contain_text("dot.gcode · done · 3/3")
    expect(page.locator("#c-state")).to_contain_text("idle", timeout=WITHIN_A_POLL)
    r = page.request.get(f"{printer_url}/jobs?machine=/dev/ttyFAKE1&kind=print")
    newest = r.json()[0]
    assert (newest["input"]["name"], newest["outcome"]) == ("dot.gcode", "done")


@pytest.mark.e2e
def test_a_print_asked_and_declined_says_nothing_is_started(page: Page, printer_url: str):
    """▶ Print asks first. Answered Cancel, the status line says so and no job starts."""
    dot = _keep(printer_url, "declined.gcode", "G28\nM84\n")
    _armed_with_the_card_paused(page, printer_url, dot)
    jobs = f"{printer_url}/jobs?machine=/dev/ttyFAKE1&kind=print"
    before = len(page.request.get(jobs).json())
    page.once("dialog", lambda d: d.dismiss())
    page.locator("#print-start").click()
    said(page, "▶ Print was asked and answered Cancel. Nothing is started on /dev/ttyFAKE1.")
    assert len(page.request.get(jobs).json()) == before


@pytest.mark.e2e
def test_a_print_from_the_card_is_a_job_that_names_the_part_it_makes(page: Page, printer_url: str):
    """Pinned in the garage, the card offers the garage's parts and pieces, the printer's
    own left out; a print started naming one is a job of the garage with its file, its
    machine, the part and how it ended, and the card's history is the printer's jobs."""
    _pin(printer_url, BOARD)
    _identify(printer_url)
    dot = _keep(printer_url, "dot.gcode", "G28\nG1 X5 Y5 E0.1\nM84\n")
    _armed_with_the_card_paused(page, printer_url, dot)
    part = page.locator("#print-part")
    expect(part.locator("option[value='footpedal']")).to_be_attached(timeout=5000)
    expect(part.locator("option[value^='printer_1']")).to_have_count(0)
    expect(page.locator("#print-where")).to_have_text("in garage")
    part.select_option("footpedal")
    page.once("dialog", lambda d: d.accept())
    page.locator("#print-start").click()
    expect(page.locator("#print-progress")).to_contain_text("dot.gcode · done · 3/3", timeout=10000)
    expect(page.locator("#print-history")).to_contain_text(
        "print · dot.gcode → footpedal · done · 3/3 lines", timeout=5000
    )
    newest = page.request.get(f"{printer_url}/jobs?site=garage").json()[0]
    assert (newest["kind"], newest["input"]["name"], newest["outcome"]) == (
        "print",
        "dot.gcode",
        "done",
    )
    assert newest["part"] == {
        "path": "footpedal",
        "name": "footpedal",
        "picture": None,
        "camera": None,
        "registered": False,
    }
    assert (newest["machine"]["port"], newest["machine"]["path"]) == (PRINTER, BOARD)
    assert newest["started_at"] and newest["finished_at"]


def _printing(url: str, file_id: str, part: str | None = None) -> dict:
    """A print started over the API, as the card starts one: armed, the card's own print
    paused (the simulator is mid-way through one) and polled, then the file sent."""
    with httpx.Client(base_url=url, timeout=15.0) as http:
        http.post(
            "/firmware/printers/control", json={"port": PRINTER, "armed": True}
        ).raise_for_status()
        http.post(
            "/firmware/printers/command", json={"port": PRINTER, "command": "M25"}
        ).raise_for_status()
        http.get("/firmware/printers/status", params={"port": PRINTER}).raise_for_status()
        r = http.post(
            "/firmware/printers/print", json={"port": PRINTER, "file_id": file_id, "part": part}
        )
        r.raise_for_status()
        return r.json()


def _until_it_ends(url: str, cancel: bool = False) -> dict:
    with httpx.Client(base_url=url, timeout=15.0) as http:
        if cancel:
            http.post("/firmware/printers/print/cancel", json={"port": PRINTER})
        for _ in range(600):  # 30 s
            job = http.get("/firmware/printers/print", params={"port": PRINTER}).json()
            if not job["running"]:
                return job
            time.sleep(0.05)
    raise AssertionError(f"the print did not end: {job}")


@pytest.mark.e2e
def test_site_lists_the_sites_jobs_and_a_row_opens_its_machine(page: Page, printer_url: str):
    """Site's Jobs, a window beside Site, lists the jobs of the garage's machines -- its
    tab counts them and the running ones: a print running on printer_1 on top, then the
    one before it with the part it made and how it ended; the row of either selects
    printer_1 and opens its Machine, from whatever level is shown."""
    _pin(printer_url, BOARD)
    _identify(printer_url)
    dot = _keep(printer_url, "dot.gcode", "G28\nG1 X5 Y5 E0.1\nM84\n")
    slow = _keep(printer_url, "slow cube.gcode", A_MINUTE)
    before = _printing(printer_url, dot, part="footpedal")
    assert _until_it_ends(printer_url)["stage"] == "done"
    running = _printing(printer_url, slow)
    try:
        page.goto(f"{printer_url}/viewer/sites/garage")
        expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=15000)
        expect(windows.tab(page, "jobs")).to_have_text(
            re.compile(r"^Jobs · \d+ · 1 running$"), timeout=10000
        )
        windows.show(page, "jobs")
        rows = page.locator("#site-jobs-list li[data-job]")
        expect(rows.first).to_have_attribute("data-job", running["job_id"])
        expect(rows.first).to_have_class(re.compile(r"\brunning\b"))
        expect(rows.first).to_contain_text("printer_1 · print · slow cube.gcode · running")
        # Held where it stands, its row says paused, and running once it is resumed.
        for verb, word in (("pause", "paused"), ("resume", "running")):
            httpx.post(
                f"{printer_url}/firmware/printers/print/{verb}", json={"port": PRINTER}
            ).raise_for_status()
            expect(rows.first).to_contain_text(
                f"slow cube.gcode · {word}", timeout=2 * WITHIN_A_POLL
            )
        expect(rows.nth(1)).to_have_attribute("data-job", before["job_id"])
        expect(rows.nth(1)).to_contain_text("printer_1 · print · dot.gcode → footpedal · done")
        # From a level below, the row steps out to printer_1, selects it and opens it:
        # Site in front to step in, Jobs in front again to press the row.
        windows.show(page, "site")
        page.locator("#contents-list .contents-item[data-path='workbench']").dblclick()
        expect(page.locator("#contents-list .contents-item[data-path='printer_1']")).to_have_count(
            0, timeout=10000
        )
        windows.show(page, "jobs")
        rows.first.click()
        machine = page.locator(".panel[data-panel='machine']")
        expect(machine).to_be_visible(timeout=10000)
        expect(windows.tab(page, "machine")).to_have_attribute("title", "printer_1 · /dev/ttyFAKE1")
        # A machine's name is a field, which renames it (renames.py).
        expect(page.locator("#selected-body #name-input")).to_have_value("printer_1")
        # It ends: the row says how, and running is no longer said.
        ended = _until_it_ends(printer_url, cancel=True)
        assert ended["stage"] == "cancelled"
        expect(rows.first).to_contain_text("slow cube.gcode · cancelled", timeout=10000)
        expect(windows.tab(page, "jobs")).not_to_contain_text("running")
    finally:
        _until_it_ends(printer_url, cancel=True)


def _wearing_its_badge(page: Page, url: str):
    """The garage with the printer's board pinned and identified: the badge, keyed by
    printer_1, at the board's own spot inside it."""
    _pin(url, BOARD)
    # Until the board is identified its badge is keyed by its own node; once it is
    # known to be a printer, by the printer it drives. It stands at the board either way.
    _identify(url)
    page.clock.install()
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=15000)
    badge = page.locator(".world-badge[data-path='printer_1']")
    expect(badge).to_be_visible(timeout=15000)
    return badge


@pytest.mark.e2e
def test_the_world_wears_its_machines(page: Page, printer_url: str):
    """A pinned printer's board wears a badge in the 3D view, at the board, that follows
    it as the camera moves and updates within a poll; its nozzle is drawn at its node."""
    badge = _wearing_its_badge(page, printer_url)
    expect(badge).to_contain_text("🖨")
    expect(badge.locator(".badge-icon")).to_have_text("⚡")
    assert page.evaluate("() => window.fractalViewer.anchors.keys()") == ["printer_1"]

    # Fixed to the board: drawn where the top of its envelope projects, to the pixel.
    def projected():
        return page.evaluate(
            """() => {
                const v = window.fractalViewer;
                const p = v.anchorPointFor('printer_1.frame_system.mainboard').project(v.camera);
                const w = v.canvas.clientWidth, h = v.canvas.clientHeight;
                const at = v.anchors.at('printer_1');
                return { x: (p.x + 1) / 2 * w, y: (1 - p.y) / 2 * h, at };
            }"""
        )

    got = projected()
    assert abs(got["at"]["x"] - got["x"]) < 1 and abs(got["at"]["y"] - got["y"]) < 1
    # The camera moves: the badge is where the printer now projects, within a frame.
    page.evaluate(  # a pan: camera and target move together, the world slides across
        "() => { const v = window.fractalViewer; v.camera.position.x += 1500;"
        " v.orbitControls.target.x += 1500; v.orbitControls.update(); }"
    )
    page.evaluate(FRAMES, 2)
    moved = projected()
    assert abs(moved["at"]["x"] - got["at"]["x"]) > 20
    assert abs(moved["at"]["x"] - moved["x"]) < 1 and abs(moved["at"]["y"] - moved["y"]) < 1

    # A poll lands in the badge within the poll interval, and moves the nozzle marker.
    page.evaluate("() => window.fractalViewer.pollNow('/dev/ttyFAKE1')")
    expect(badge).to_contain_text("printing", timeout=WITHIN_A_POLL)
    expect(badge).to_contain_text("°/")
    page.wait_for_function(
        "() => { const m = window.fractalViewer.marks['printer_1']; return m && m.marks; }",
        timeout=10000,
    )
    st = page.evaluate(
        "() => window.fractalViewer.bindings['printer_1.frame_system.mainboard'].printer_status"
    )
    target = page.evaluate("() => window.fractalViewer.marks['printer_1'].marks.target()")
    assert target["x"] == pytest.approx(st["position"]["x"], abs=0.01)


# Where the board's badge is drawn, where its point projects, and where the tool mark it
# stands aside from is drawn: boxes and points in canvas pixels.
BADGE_AND_MARK = """() => {
    const a = window.fractalViewer.anchors;
    return { badge: a.drawn('printer_1'), at: a.at('printer_1'), mark: a.toolMark('printer_1') };
}"""


# The world drawn now, and its pixel where the middle of the nozzle's cone is projected.
CONE_SEEN = """() => {
    const v = window.fractalViewer, a = v.anchors;
    let mark = null;
    for (const g of v.scene.children) if (g.userData.key === 'printer_1') g.traverse((o) => { if (!mark && o.userData.toolMark) mark = o; });
    const cone = mark.children.find((c) => c.isMesh);
    const at = cone.getWorldPosition(cone.position.clone()).project(v.camera);
    const w = v.canvas.clientWidth, h = v.canvas.clientHeight, k = v.renderer.getPixelRatio();
    const x = Math.round(((at.x + 1) / 2) * w * k), y = Math.round(((at.y + 1) / 2) * h * k);
    v.renderer.render(v.scene, v.camera);
    const gl = v.renderer.getContext(), pixel = new Uint8Array(4);
    gl.readPixels(x, y, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
    return { pixel: [...pixel], at: [x, y] };
}"""


def _meets(a: dict, b: dict) -> bool:
    return a["l"] < b["r"] and b["l"] < a["r"] and a["t"] < b["b"] and b["t"] < a["b"]


@pytest.mark.e2e
def test_stepped_into_its_printer_the_boards_badge_stands_clear_of_the_tools_mark(
    page: Page, printer_url: str
):
    """Mid-print, printer_1's board stands under the head's working area, so its ⚡ stood
    over the nozzle's mark. Stepped into the printer, where the mark is drawn large, the
    badge stands beside it at its own height; at the garage's level, where the mark is a
    few pixels, the badge stays on its own spot. The mark is seen over the head that
    carries it and over a bed reading's mesh, which is seen through."""
    record_id = _read_the_bed(printer_url)
    _wearing_its_badge(page, printer_url)
    page.wait_for_function(
        "(id) => { const m = window.fractalViewer.marks['printer_1'];"
        " return !!(m && m.marks && m.marks.known() && m.marks.mesh()"
        " && m.marks.mesh().record_id === id); }",
        arg=record_id,
        timeout=15000,
    )
    settled(page)
    garage = page.evaluate(BADGE_AND_MARK)
    badge, at, mark = garage["badge"], garage["at"], garage["mark"]
    assert mark is not None, garage
    width = badge["r"] - badge["l"]
    assert mark["r"] - mark["l"] < width / 2, garage
    assert abs((badge["l"] + badge["r"]) / 2 - at["x"]) < 1, garage  # on its own spot
    page.evaluate("() => window.fractalViewer.stepIn('printer_1', 'a test')")
    page.wait_for_function("() => window.fractalViewer.focusPath.join('.') === 'printer_1'")
    settled(page)
    stepped = page.evaluate(BADGE_AND_MARK)
    badge, at, mark = stepped["badge"], stepped["at"], stepped["mark"]
    assert mark is not None and mark["r"] - mark["l"] >= width / 2, stepped
    assert not _meets(badge, mark), stepped
    assert abs(badge["b"] - (at["y"] - 6)) < 1, stepped  # at its own height, beside it
    # The mark stands inside the drawn head that carries the nozzle, the bed reading's
    # mesh drawn across it, and is seen: the world drawn, the canvas's pixel at the cone's
    # middle is the cone's red.
    seen = page.evaluate(CONE_SEEN)
    red, green, blue = seen["pixel"][:3]
    assert red > 100 and red > 1.6 * green and red > 1.6 * blue, seen


@pytest.mark.e2e
def test_a_reading_lies_on_the_bed_and_the_badge_selects_its_printer(page: Page, printer_url: str):
    """A bed reading saved on the port is drawn on the printer's bed; zoomed in, the badge
    stays over the printer, a click on it selects the printer, and unpinned it goes."""
    badge = _wearing_its_badge(page, printer_url)
    marks = "window.fractalViewer.marks['printer_1']"
    page.wait_for_function(f"() => {marks} && {marks}.marks", timeout=10000)
    record_id = _read_the_bed(printer_url)
    page.clock.fast_forward(5000)  # the world asks for the newest reading at most every 5 s
    page.evaluate("() => window.fractalViewer.rescanDevices()")
    page.wait_for_function(
        f"(id) => {marks}.marks.mesh() && {marks}.marks.mesh().record_id === id",
        arg=record_id,
        timeout=15000,
    )
    assert page.evaluate(f"() => {marks}.marks.mesh().rows") == 5

    # Zoomed into the printer the badge stays over it; a click on it selects the printer.
    contents = page.locator("#contents-list .contents-item")
    page.evaluate("() => window.fractalViewer.zoomIn('printer_1')")
    expect(contents.filter(has_text="gantry_system")).to_be_visible(timeout=10000)
    page.evaluate(FRAMES, 2)
    expect(badge).to_be_visible()
    page.evaluate("() => window.fractalViewer.jumpTo(0)")
    expect(contents.filter(has_text="workbench")).to_be_visible(timeout=10000)
    page.evaluate(FRAMES, 2)
    badge.click()
    expect(page.locator("#selected-body #name-input")).to_have_value("printer_1", timeout=5000)
    # Unpinned, the badge and the marks go.
    page.request.delete(f"{printer_url}/sites/garage/nodes/{BOARD}/device")
    page.evaluate("() => window.fractalViewer.rescanDevices()")
    expect(badge).to_have_count(0, timeout=10000)
    assert page.evaluate("() => Object.keys(window.fractalViewer.marks)") == []


@pytest.mark.e2e
def test_the_machine_stands_in_front_of_the_world(page: Page, printer_url: str):
    """A badge click opens the Machine as a tab beside Pictures, its cards and latch on
    its own module (static/widgets/machine.js); a jog from it moves the world's
    nozzle ahead of the poll; its comms log is in it, the board's one log; the ring's
    verbs go to it; closing it stops its polling."""
    _pin(printer_url, BOARD)
    _identify(printer_url)
    page.goto(f"{printer_url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=15000)
    badge = page.locator(".world-badge[data-path='printer_1']")
    expect(badge).to_be_visible(timeout=15000)
    badge.click()
    machine = page.locator(".panel[data-panel='machine']")
    expect(machine).to_be_visible(timeout=3000)
    assert page.evaluate("() => window.apothecaryPanels.state('machine').where") == "layout"
    expect(machine.locator("#c-state")).to_contain_text("printing", timeout=10000)
    expect(machine.locator("#ident")).to_contain_text("Marlin")
    # The Machine's module: its ids, its latch.
    expect(machine.locator("#control")).to_be_hidden()
    assert page.evaluate("() => window.apothecaryMachine.host") == "world"
    # Its comms log is a section of it, the board's one log: no panel of the page's own.
    expect(page.locator(".panel[data-panel='log']")).to_have_count(0)
    windows.open_window(page, "machine-log")
    log = windows.panel(page, "machine-log")
    expect(log.locator("#log")).to_contain_text("M115", timeout=8000)  # polls are hidden by default
    assert page.locator(".viewer-panel").bounding_box()["width"] >= 1280 / 3 - 2

    # Armed, a jog from the Machine moves the world's nozzle marker ahead of the poll.
    machine.locator("#ctl").check()
    pad = page.locator("#control")  # armed, popped out of the Machine into a window of its own
    expect(pad).to_be_visible(timeout=5000)
    pad.locator("button[data-cmd='M25']").click()
    expect(machine.locator("#c-state")).to_contain_text("idle", timeout=WITHIN_A_POLL)
    before = page.evaluate("() => window.fractalViewer.marks['printer_1'].marks.target()")
    pad.locator("button[data-step='10']").click()
    # Ahead of the poll, by mechanism rather than by the clock: where the marker
    # stands at the moment the jog's own event is dispatched, before any poll can
    # answer. (A wall-clock bound here would measure the machine's load, not the page.)
    page.evaluate(
        """() => {
            window.__atJog = null;
            window.addEventListener('apothecary:position', (ev) => {
                if (ev.detail && ev.detail.source === 'jog' && window.__atJog === null)
                    window.__atJog = window.fractalViewer.marks['printer_1'].marks.target().x;
            });
        }"""
    )
    pad.locator("button[data-jog='X+']").click()
    page.wait_for_function("() => window.__atJog !== null", timeout=8000)
    assert page.evaluate("() => window.__atJog") == before["x"] + 10
    expect(log.locator("#log .tx.control", has_text="G1 X10 F3000").last).to_be_visible(
        timeout=8000
    )
    # The ring's control verbs go to the machine in front of the world: Control > Jog > Y+.
    page.locator("#viewer-canvas").click(
        button="right", modifiers=["Control"], position={"x": 30, "y": 30}
    )
    expect(page.locator("#ring-overlay")).to_be_visible(timeout=5000)
    page.keyboard.press("Escape")
    page.locator("#contents-list .contents-item[data-path='printer_1']").click(
        button="right", modifiers=["Control"]
    )
    expect(page.locator("#ring-overlay")).to_be_visible(timeout=5000)
    page.keyboard.press("7")  # Device, seated last
    page.keyboard.press("7")  # Control
    page.keyboard.press("2")  # Jog
    page.keyboard.press("8")  # Y+
    expect(page.locator("#ring-overlay")).to_have_count(0)
    expect(log.locator("#log .tx.control", has_text="G1 Y10 F3000").last).to_be_visible(
        timeout=8000
    )
    pad.locator("button[data-cmd='M24']").click()
    pad.locator("#ctl-disarm").click()
    expect(machine.locator("#control")).to_be_hidden(timeout=3000)

    # Closing it stops its polling, and its log goes with it.
    page.evaluate("() => window.fractalViewer.closeMachine()")
    expect(machine).to_have_count(0)
    expect(log).to_have_count(0)
    assert page.evaluate("() => window.apothecaryMachine") is None
