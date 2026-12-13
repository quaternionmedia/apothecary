"""The router's rotary on the page: there in its Machine only where it is fitted, the
controller set for it from the pad, turned and zeroed from the pad and from the ring.

Runs against a server of its own with the simulated router on ``/dev/ttyFAKE3`` pinned
under cnc_router, as test_router_ui.py's is. The simulated router has the fourth axis
the bench's controller reports. Nothing here opens a real port.
"""

from __future__ import annotations

import re

import httpx
import pytest
import windows
from boards import wears
from garage import open_garage
from garage import select as _select
from playwright.sync_api import Page, expect

ROUTER = "/dev/ttyFAKE3"
CONTROLLER = "cnc_router.frame_system.controller"
WITHIN_A_POLL = 3 * 2000


@pytest.fixture(scope="module")
def url(start_server, tmp_path_factory):
    """The simulated router identified and its controller pinned, as test_router_ui.py's."""
    url = start_server(
        env_overrides={
            "APOTHECARY_SIMULATED_ROUTER": ROUTER,
            "APOTHECARY_SIMULATED_SPEED": "0.05",
            "FAKE_ROUTER": "1",
            "APOTHECARY_STATE_DIR": str(tmp_path_factory.mktemp("rotary-state")),
        }
    )
    with httpx.Client(base_url=url, timeout=15.0) as http:
        http.post("/firmware/devices/identify", json={"port": ROUTER}).raise_for_status()
        http.put(
            f"/sites/garage/nodes/{CONTROLLER}/device", json={"identity": ROUTER}
        ).raise_for_status()
    return url


def _log(page: Page):
    return windows.in_machine(page, "#log")


@pytest.fixture(autouse=True)
def _disarmed(url):
    httpx.post(
        f"{url}/firmware/printers/control", json={"port": ROUTER, "armed": False}, timeout=15.0
    )


def _open_armed(page: Page, url: str):
    open_garage(page, url, settle=False)
    wears(page, "cnc_router")
    _select(page, "cnc_router")
    page.locator("#selected-body .device-section .dev-open").click()
    windows.machine_ready(page, "router")
    machine = windows.machine(page)
    expect(machine.locator("#c-state")).to_have_text("idle", timeout=WITHIN_A_POLL)
    machine.locator("#ctl").check()
    pad = page.locator("#control")
    expect(pad).to_be_visible(timeout=5000)
    return machine, pad


def _fit(url: str, fitted: bool) -> None:
    httpx.put(
        f"{url}/sites/garage/nodes/cnc_router/slots/rotary",
        json={"filling": {"fitted": fitted}},
        timeout=15.0,
    ).raise_for_status()


@pytest.mark.e2e
def test_the_rotary_is_on_the_pad_only_where_it_is_fitted_and_turns_from_it(page: Page, url: str):
    """Not fitted: no Rotary on the pad, no A beside X, Y and Z, and a turn asked of the
    server is refused. Fitted: the pad's Rotary says the controller is not yet set for
    it, Set for the rotary writes the kit's three settings and says it is, Turn A turns
    it by the turn chosen, and A zero here zeroes it."""
    _fit(url, False)
    machine, pad = _open_armed(page, url)
    expect(pad.locator("#ctl-rotary")).to_be_hidden()
    expect(machine.locator("#c-pos")).not_to_contain_text("A")
    refused = page.request.post(
        f"{url}/firmware/printers/jog", data={"port": ROUTER, "axis": "A", "mm": 10, "feed": 1000}
    )
    assert refused.status >= 400 and "no rotary axis fitted" in refused.text()

    _fit(url, True)
    try:
        machine, pad = _open_armed(page, url)
        rotary = pad.locator("#ctl-rotary")
        expect(rotary).to_be_visible(timeout=5000)
        expect(machine.locator("#c-pos")).to_contain_text("A0.0°", timeout=WITHIN_A_POLL)
        said = pad.locator("#r-rotary-s")
        expect(said).to_contain_text("not set for it: $103 reads 100", timeout=WITHIN_A_POLL)

        rotary.locator("button[data-cmd='ROTARY-SETTINGS']").click()
        for line in ("> $103=444.444", "> $113=3000.000", "> $123=200.000"):
            expect(_log(page)).to_contain_text(line, timeout=5000)
        expect(said).to_have_text("the controller is set for it", timeout=WITHIN_A_POLL)

        rotary.locator("#r-turn").select_option("90")
        rotary.locator("button[data-jog='A']").click()
        expect(_log(page)).to_contain_text(re.compile(r"> \$J=G91 G21 A90 F\d+"), timeout=5000)
        expect(machine.locator("#c-pos")).to_contain_text("A90.0°", timeout=WITHIN_A_POLL)
        rotary.locator("button[data-cmd='G10 L20 P1 A0']").click()
        expect(_log(page)).to_contain_text("> G10 L20 P1 A0", timeout=5000)
        expect(machine.locator("#c-pos")).to_contain_text("A0.0°", timeout=WITHIN_A_POLL)
        expect(machine.locator("#c-pos-s")).to_contain_text("A90.0°")

        # The ring's A is the pad's Turn A: its address, typed on the ring, turns it the same.
        address = rotary.locator("button[data-jog='A']").get_attribute("data-address")
        assert address, "the pad's Turn A has a ring address"
        rotary.locator("#r-turn").select_option("-10")
        pad.click(button="right", modifiers=["Control"], position={"x": 10, "y": 10})
        expect(page.locator("#ring-overlay")).to_be_visible(timeout=5000)
        for digit in address:
            page.keyboard.press(digit)
        expect(page.locator("#ring-overlay")).to_have_count(0)
        expect(_log(page)).to_contain_text(re.compile(r"> \$J=G91 G21 A-10 F\d+"), timeout=5000)
        expect(machine.locator("#c-pos")).to_contain_text("A-10.0°", timeout=WITHIN_A_POLL)
    finally:
        _fit(url, False)


@pytest.mark.e2e
def test_the_cut_window_cuts_a_part_on_faces_or_wrapped_where_the_rotary_is_fitted(
    page: Page, url: str
):
    """Not fitted, the Cut window has no rotary row. Fitted, it has one under makes: a
    part's own cuts written flat, on faces of the stock the rotary holds, or wrapped round
    it, the number beside it across the faces or the depth. Its ring's Rotary steps it."""
    _fit(url, False)
    machine, _pad = _open_armed(page, url)
    machine.locator("#print-part").select_option("router_emoji")
    expect(machine.locator("#print-rotary-row")).to_be_hidden()
    _fit(url, True)
    try:
        machine, _pad = _open_armed(page, url)
        machine.locator("#print-part").select_option("router_emoji")
        row = machine.locator("#print-rotary-row")
        expect(row).to_be_visible(timeout=5000)
        expect(machine.locator("#print-rotary-size")).to_be_hidden()  # flat, as it starts
        machine.locator("#print-rotary").select_option("wrap")
        machine.locator("#print-rotary-size").fill("1")
        expect(machine.locator("#print-rotary-said")).to_contain_text(
            "mm deep, round stock 40 mm across and 120 long"
        )
        machine.locator("#print-slice").click()
        expect(page.locator("#status")).to_contain_text("kept and chosen", timeout=10000)
        record = httpx.get(f"{url}/cam/cuts", timeout=15.0).json()[0]
        assert record["part"] == "router_emoji" and record["stock"]["kind"] == "round"
        assert [o["kind"] for o in record["operations"]] == ["wrapped"]
        # On four faces, 30 across: the flats first, then the 😮's cuts that fit a face.
        machine.locator("#print-rotary").select_option("4")
        machine.locator("#print-rotary-size").fill("30")
        machine.locator("#print-slice").click()
        expect(page.locator("#status")).to_contain_text("kept and chosen", timeout=10000)
        record = httpx.get(f"{url}/cam/cuts", timeout=15.0).json()[0]
        assert [o["kind"] for o in record["operations"]] == ["flats", "on_faces"]
        # The ring's Rotary steps the row, from on 4 faces to on 6.
        address = machine.locator("#print-rotary").get_attribute("data-address")
        assert address, "the rotary row has a ring address"
        page.locator("#control").click(
            button="right", modifiers=["Control"], position={"x": 10, "y": 10}
        )
        expect(page.locator("#ring-overlay")).to_be_visible(timeout=5000)
        for digit in address:
            page.keyboard.press(digit)
        expect(machine.locator("#print-rotary")).to_have_value("6", timeout=5000)
    finally:
        _fit(url, False)


@pytest.mark.e2e
def test_the_cut_window_tiles_a_badge_flat_and_round_the_rotary(page: Page, url: str):
    """The Cut window's tiles row lays what makes names several times in one file. A badge
    is cut as two faces side by side, flat; then, with the rotary fitted, as two faces one
    after the other round the stock it holds. What each tile was cut at is said under the
    toolpath and kept with it, and the ring's Tiles steps the row."""
    _fit(url, False)
    machine, _pad = _open_armed(page, url)
    machine.locator("#print-part").select_option("badge")
    row = machine.locator("#print-tile-row")
    expect(row).to_be_visible(timeout=5000)
    expect(machine.locator("#print-tile-said")).to_have_text("one, as the part says it")
    # A value a column typed is that many columns.
    machine.locator("#print-tile-vary").fill("face: smile, wink")
    machine.locator("#print-tile-vary").press("Tab")
    expect(machine.locator("#print-tile-columns")).to_have_value("2")
    expect(machine.locator("#print-tile-said")).to_contain_text("2 tiles in one file")
    machine.locator("#print-slice").click()
    expect(page.locator("#status")).to_contain_text("kept and chosen", timeout=10000)
    expect(machine.locator("#print-slice-said")).to_contain_text(
        "tiled 2 by 1, 4 mm apart: a face smile; b face wink"
    )
    record = httpx.get(f"{url}/cam/cuts", timeout=15.0).json()[0]
    assert record["part"] == "badge" and record["stock"]["x"] == 204
    assert [t["varied"] for t in record["tiled"]["tiles"]] == [{"face": "smile"}, {"face": "wink"}]
    # A parameter no part of the badge is refused in the part's words.
    machine.locator("#print-tile-vary").fill("deep: 1, 2")
    machine.locator("#print-tile-vary").press("Tab")
    machine.locator("#print-slice").click()
    expect(page.locator("#status")).to_contain_text("deep is no parameter of badge")
    # The ring's Tiles › Rows steps the row.
    address = machine.locator("#print-tile-rows").get_attribute("data-address")
    assert address, "the tiles row has a ring address"
    page.locator("#control").click(
        button="right", modifiers=["Control"], position={"x": 10, "y": 10}
    )
    expect(page.locator("#ring-overlay")).to_be_visible(timeout=5000)
    for digit in address:
        page.keyboard.press(digit)
    expect(machine.locator("#print-tile-rows")).to_have_value("2", timeout=5000)

    _fit(url, True)
    try:
        machine, _pad = _open_armed(page, url)
        machine.locator("#print-part").select_option("badge")
        # Round stock 40 mm across holds two 40 mm faces round it, one column of them.
        machine.locator("#print-tile-vary").fill("diameter: 40; face: smile, wink")
        machine.locator("#print-tile-vary").press("Tab")
        expect(machine.locator("#print-tile-columns")).to_have_value("1")
        expect(machine.locator("#print-tile-rows")).to_have_value("2")
        machine.locator("#print-rotary").select_option("wrap")
        machine.locator("#print-rotary-size").fill("0.5")
        machine.locator("#print-slice").click()
        expect(page.locator("#status")).to_contain_text("kept and chosen", timeout=10000)
        record = httpx.get(f"{url}/cam/cuts", timeout=15.0).json()[0]
        assert record["stock"]["kind"] == "round"
        assert [o["kind"] for o in record["operations"]] == ["wrapped"]
        assert record["tiled"]["words"] == (
            "tiled 1 by 2, 4 mm apart: a diameter 40, face smile; b diameter 40, face wink"
        )
    finally:
        _fit(url, False)


@pytest.mark.e2e
def test_the_cut_window_tiles_a_grid_of_emoji_badges(page: Page, url: str):
    """Every tile an emoji badge and the emoji differing by column, written in the tiles
    box: one toolpath of three badges, each its own emoji's edges, drawn on the table."""
    _fit(url, False)
    machine, _pad = _open_armed(page, url)
    machine.locator("#print-part").select_option("badge")
    machine.locator("#print-tile-vary").fill("kind=emoji; emoji: 😀, 🤖, 🚀")
    machine.locator("#print-tile-vary").press("Tab")
    expect(machine.locator("#print-tile-columns")).to_have_value("3")
    machine.locator("#print-slice").click()
    expect(page.locator("#status")).to_contain_text("kept and chosen", timeout=15000)
    expect(machine.locator("#print-slice-said")).to_contain_text(
        "tiled 3 by 1, 4 mm apart, every tile kind emoji: a emoji 😀; b emoji 🤖; c emoji 🚀"
    )
    expect(machine.locator("#print-preview-said")).to_contain_text("all of it", timeout=10000)
    record = httpx.get(f"{url}/cam/cuts", timeout=15.0).json()[0]
    assert record["part"] == "badge" and record["stock"]["x"] == 308
    assert all(o["cut"] for o in record["operations"]), record["messages"]
    assert [o["kind"] for o in record["operations"]].count("disc") == 3
    # What is no one emoji is refused by its tile, in the part's words.
    machine.locator("#print-tile-vary").fill("kind=emoji; emoji: 🤖, no")
    machine.locator("#print-tile-vary").press("Tab")
    machine.locator("#print-slice").click()
    expect(page.locator("#status")).to_contain_text(
        "tile b (emoji no): 'no' is 2 characters: one emoji"
    )
