"""A toolpath, previewed in the page: the same steps on a printer and on a router.

The core is one (apothecary/preview); so is what the page does with it. Each case keeps
a file on its machine, moves the Print or Cut card's slider off the left, and reads what
the machine's marks draw in the world: every segment, then through one layer or pass,
then none. Then what differs: a router's file counts from its work zero, so its path
stands where the controller's zero says, and on the coupon once it is set there.

The Machine view lands on that path, from ⚙ View and from the ring: the selected
machine's Machine opened when none is, the file its card has chosen drawn and framed,
or how a file comes to be kept; and with no machine to open, why not.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import httpx
import pytest
import rings
import windows
from boards import PRINTER, wears
from garage import open_garage, status
from garage import select as _select
from playwright.sync_api import Page, expect

from apothecary.cam import toolpath
from apothecary.example_hierarchy import ROUTER_COUPON_MARGIN, ROUTER_COUPON_POSITION
from apothecary.preview import ADDITIVE, SUBTRACTIVE, of
from apothecary.projects.parts.router_coupon import DEFAULT as COUPON

ROUTER = "/dev/ttyFAKE3"
CONTROLLER = "cnc_router.frame_system.controller"
MAINBOARD = "printer_1.frame_system.mainboard"
POLL_MS = 2000
WITHIN_A_POLL = 3 * POLL_MS

PRINT = """G90
M83
;LAYER_CHANGE
G1 Z0.2 F600
G1 X105 Y105 F3000
G1 X115 Y105 E0.5
G1 X115 Y115 E0.5
;LAYER_CHANGE
G1 Z0.4 F600
G1 X105 Y105 F3000
G1 X115 Y105 E0.5
G1 X5 Y176 F3000
M84 X Y E
"""
CUT = toolpath.text(toolpath.write(COUPON.cuts(), "router_coupon"))


@dataclass(frozen=True)
class Machine:
    kind: str
    node: str
    port: str
    file: str
    text: str
    expected: object  # the core's own reading of the file, which the page must draw
    word: str
    ring: str  # the Control ring's cell that holds Preview


MACHINES = {
    "printer": Machine(
        "printer",
        "printer_1",
        PRINTER,
        "two_layers.gcode",
        PRINT,
        of(PRINT.splitlines(), ADDITIVE),
        "layer",
        "Print",
    ),
    "router": Machine(
        "router",
        "cnc_router",
        ROUTER,
        "coupon.nc",
        CUT,
        of(CUT.splitlines(), SUBTRACTIVE),
        "pass",
        "Cut",
    ),
}


@pytest.fixture(scope="module")
def url(start_server):
    """Both machines identified and pinned, on one server."""
    url = start_server(
        {
            "APOTHECARY_SIMULATED_ROUTER": ROUTER,
            "APOTHECARY_SIMULATED_SPEED": "0.2",
            "FAKE_ROUTER": "1",
        }
    )
    with httpx.Client(base_url=url, timeout=15.0) as http:
        for port, board in ((PRINTER, MAINBOARD), (ROUTER, CONTROLLER)):
            http.post("/firmware/devices/identify", json={"port": port}).raise_for_status()
            http.put(
                f"/sites/garage/nodes/{board}/device", json={"identity": port}
            ).raise_for_status()
    return url


@pytest.fixture(autouse=True)
def no_page_errors(page: Page):
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    yield
    assert errors == [], errors


def _drawn(page: Page, node: str):
    """What the machine's marks draw of a file's path, or None."""
    return page.evaluate(
        "(path) => { const m = window.fractalViewer.marks[path]; return m && m.marks ? m.marks.toolpath() : null; }",
        node,
    )


def _open(page: Page, url: str, machine: Machine):
    """The machine's Machine, its Print or Cut window in view, the file kept and chosen."""
    open_garage(page, url, settle=False)
    wears(page, machine.node)
    _select(page, machine.node)
    page.locator("#selected-body .device-section .dev-open").click()
    windows.machine_ready(page, machine.kind)
    body = windows.machine(page)
    windows.from_the_windows_menu(page, "machine-print")
    with page.expect_response(
        lambda r: r.request.method == "POST" and "/firmware/printers/prints" in r.url
    ) as kept:
        body.locator("#print-file").set_input_files(
            {"name": machine.file, "mimeType": "text/plain", "buffer": machine.text.encode()}
        )
    # Chosen by its id: the same bytes kept again keep their id, while the label's kept
    # time moves, so a label read before the list is drawn again names no option after.
    file_id = kept.value.json()["id"]
    expect(body.locator(f"#print-pick option[value='{file_id}']")).to_be_attached(timeout=5000)
    body.locator("#print-pick").select_option(file_id)
    return body


def _slide(page: Page, body, value: int) -> None:
    body.locator("#print-preview").evaluate(
        "(el, v) => { el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); }",
        value,
    )


@pytest.mark.e2e
@pytest.mark.parametrize("kind", list(MACHINES))
def test_a_kept_file_s_path_is_drawn_and_scrubbed(page: Page, url: str, kind: str):
    """Off until it is asked for; all of it at the right; through one group below that;
    nothing again at the left. What is drawn is what the core reads of the file."""
    machine = MACHINES[kind]
    expected = machine.expected
    body = _open(page, url, machine)
    slider, said = body.locator("#print-preview"), body.locator("#print-preview-said")
    expect(said).to_have_text("off")
    assert _drawn(page, machine.node) is None

    _slide(page, body, 1)
    groups = expected.groups
    expect(slider).to_have_attribute("max", str(len(groups)), timeout=5000)
    expect(said).to_contain_text("all of it")
    expect(said).to_contain_text(machine.expected.kinds[0])
    # The card's key: each kind's length in the colour its moves are drawn in, a move
    # through the air told from what makes the part.
    key = said.locator(".move-key").evaluate_all(
        "els => els.map((e) => [e.dataset.kind, getComputedStyle(e).color])"
    )
    assert [kind for kind, _ in key][0] == expected.kinds[0]
    assert {kind for kind, _ in key} <= set(expected.kinds)
    assert len({colour for _, colour in key}) == len(key) > 1
    drawn = _drawn(page, machine.node)
    assert drawn["process"] == expected.process
    assert drawn["segments"] == drawn["drawn"] == len(expected.kind_of)

    # Through the first group alone, and its name said.
    _slide(page, body, 1)
    expect(said).to_contain_text(groups[0].label)
    assert _drawn(page, machine.node)["drawn"] == groups[0].count < len(expected.kind_of)

    _slide(page, body, 0)
    expect(said).to_have_text("off")
    assert _drawn(page, machine.node) is None


@pytest.mark.e2e
@pytest.mark.parametrize("kind", list(MACHINES))
def test_the_ring_turns_it_on_and_off(page: Page, url: str, kind: str):
    machine = MACHINES[kind]
    body = _open(page, url, machine)
    on_the_ring = ("Device", "Control", machine.ring, "Preview")
    rings.on_row(page, machine.node, *on_the_ring)
    expect(body.locator("#print-preview-said")).to_contain_text("all", timeout=5000)
    assert _drawn(page, machine.node)["drawn"] == len(machine.expected.kind_of)
    rings.on_row(page, machine.node, *on_the_ring)
    expect(body.locator("#print-preview-said")).to_have_text("off")
    assert _drawn(page, machine.node) is None


@pytest.mark.e2e
def test_a_printer_s_file_stands_at_its_bed(page: Page, url: str):
    """A printer's file is in the bed's coordinates: its zero is the volume's."""
    machine = MACHINES["printer"]
    body = _open(page, url, machine)
    _slide(page, body, 1)
    expect(body.locator("#print-preview-said")).to_contain_text("all", timeout=5000)
    assert _drawn(page, machine.node)["origin"] == {"x": 0, "y": 0, "z": 0}


@pytest.mark.e2e
def test_a_router_s_file_stands_at_its_work_zero_and_on_the_coupon_once_zeroed_there(
    page: Page, url: str
):
    """A router's file counts from its work zero, which moves it. Touched off at the
    stock's corner, the file's outline stands on the coupon the garage draws."""
    machine = MACHINES["router"]
    body = _open(page, url, machine)
    _slide(page, body, 1)
    expect(body.locator("#print-preview-said")).to_contain_text("all", timeout=5000)
    with httpx.Client(base_url=url, timeout=15.0) as http:
        http.post(
            "/firmware/printers/control", json={"port": ROUTER, "armed": True}
        ).raise_for_status()
        at = http.get("/firmware/printers/status", params={"port": ROUTER}).json()["position"]
        # The stock's corner, in machine coordinates: the working area's corner, 15 mm up
        # (the spoilboard and the stock), counted down from the home corner.
        dx, dy, dz = -400 - at["x"], -600 - at["y"], -65 - at["z"]
        jog = f"$J=G91 G21 X{dx:.3f} Y{dy:.3f} Z{dz:.3f} F4000"
        http.post(
            "/firmware/printers/command", json={"port": ROUTER, "command": jog}
        ).raise_for_status()
        expect(body.locator("#c-pos-s")).to_contain_text(
            "machine X-400.0 Y-600.0 Z-65.00", timeout=4 * WITHIN_A_POLL
        )
        http.post(
            "/firmware/printers/command", json={"port": ROUTER, "command": "G10 L20 P1 X0 Y0 Z0"}
        ).raise_for_status()
    page.wait_for_function(
        "() => { const t = window.fractalViewer.marks.cnc_router.marks.toolpath(); return t && t.origin.z === 15; }",
        timeout=2 * WITHIN_A_POLL,
    )
    placed = page.evaluate(
        """() => { const m = window.fractalViewer.marks.cnc_router.marks;
            return { machine: { x: m.group.position.x, y: -m.group.position.z, z: m.group.position.y },
                     volume: m.volumeOrigin, origin: m.toolpath().origin }; }"""
    )
    assert placed["origin"] == {"x": 0, "y": 0, "z": 15}
    # In the world, in the site's coordinates: the file's zero is the stock's corner, and
    # the plate stands the margin in from it, its top the file's z 0.
    for axis in "xy":
        zero = placed["machine"][axis] + placed["volume"][axis] + placed["origin"][axis]
        assert zero == pytest.approx(getattr(ROUTER_COUPON_POSITION, axis) - ROUTER_COUPON_MARGIN)
    top = placed["machine"]["z"] + placed["volume"]["z"] + placed["origin"]["z"]
    assert top == pytest.approx(ROUTER_COUPON_POSITION.z + COUPON.cuts().stock.thickness)
    # The table has carried the work to the tool, and the path with it. The coupon rides
    # the table too, so the path is still on it: it is the path's own piece, seen through.
    page.wait_for_function(
        "() => window.fractalViewer.ownPath.has('router_coupon')", timeout=2 * WITHIN_A_POLL
    )
    rode = page.evaluate(
        """() => { const v = window.fractalViewer, m = v.marks.cnc_router.marks;
            return { bed: m.bedOffset(), rides: v.meshByName.router_coupon.userData.rides,
                     under: v.underPath.has('router_coupon') }; }"""
    )
    assert rode["bed"] != 0, rode
    assert rode["rides"] == pytest.approx(-rode["bed"]), rode
    assert not rode["under"], rode


# --- a router's zero, before its controller's settings are read ---------------------------

# The router's polls, wherever the page reads one: its own, a scan's rows, its card.
POLLED = re.compile(r"/(firmware/printers/(status|info)\?|sites/garage/devices)")
FRAMED = re.compile(r"/firmware/printers/where\?port=" + re.escape(ROUTER.replace("/", "%2F")))


def _unread(answer) -> None:
    """``answer`` as the server gives it before a router's controller has said its
    settings ($$): a poll places neither the tool nor the work zero in the volume, and
    says no travel and no homing. The work offset its reports carry stays."""
    if isinstance(answer, dict):
        if answer.get("dialect") == "grbl":
            for key in ("work_origin", "tool_position", "travel", "homing"):
                answer[key] = None
        for value in answer.values():
            _unread(value)
    elif isinstance(answer, list):
        for value in answer:
            _unread(value)


def _settings_unread(page: Page, homing) -> None:
    """The router's polls answered as before its settings are read, and its frame saying
    of the way each axis homes only ``homing`` (None: nothing)."""

    def polled(route):
        response = route.fetch()
        answer = response.json()
        _unread(answer)
        route.fulfill(response=response, json=answer)

    def framed(route):
        response = route.fetch()
        answer = response.json()
        answer["printer"]["frame"]["homing"] = homing
        route.fulfill(response=response, json=answer)

    page.route(POLLED, polled)
    page.route(FRAMED, framed)


@pytest.mark.e2e
def test_a_router_s_file_stands_where_its_frame_says_each_axis_homes(page: Page, url: str):
    """No poll has placed the work zero, and the frame says how each axis homes -- X to
    its minimum, as the AnoleX's does, Y and Z to their maximum: the file's zero is the
    work offset counted up from X's switch and down from Y's and Z's, not the far
    corner of every axis."""
    machine = MACHINES["router"]
    with httpx.Client(base_url=url, timeout=15.0) as http:
        wco = http.get("/firmware/printers/status", params={"port": ROUTER}).json()["work_offset"]
        frame = http.get("/firmware/printers/where", params={"port": ROUTER}).json()["printer"][
            "frame"
        ]
    _settings_unread(page, {"x": "min", "y": "max", "z": "max"})
    body = _open(page, url, machine)
    _slide(page, body, 1)
    expect(body.locator("#print-preview-said")).to_contain_text("all", timeout=5000)
    _, vy, vz = frame["volume"]
    assert _drawn(page, machine.node)["origin"] == pytest.approx(
        {"x": wco["x"], "y": wco["y"] + vy, "z": wco["z"] + vz}
    )


@pytest.mark.e2e
def test_a_router_whose_zero_is_not_known_draws_no_path_and_says_why(page: Page, url: str):
    """Neither a poll nor the frame has said how the router's axes home: its file's path
    is drawn nowhere rather than a travel off, the Machine view and the card say why,
    and the controller's word, once a poll carries it, draws it where the server says."""
    machine = MACHINES["router"]
    _keep_only(url, machine)
    _settings_unread(page, None)
    _selected(page, url, machine.node)
    _from_view(page)
    expect(page.locator(f"{windows.MACHINE_ROOT}.kind-router")).to_be_attached(timeout=20000)
    body = windows.machine(page)
    said = body.locator("#print-preview-said")
    expect(said).to_contain_text("not drawn", timeout=10000)
    expect(status(page)).to_contain_text(f"{machine.file}'s path is not drawn: ")
    expect(status(page)).to_contain_text("settings")
    expect(status(page)).to_have_class(re.compile(r"\berror\b"))
    assert _drawn(page, machine.node) is None
    page.unroute(POLLED)
    page.unroute(FRAMED)
    expect(said).to_contain_text("all of it", timeout=2 * WITHIN_A_POLL)
    with httpx.Client(base_url=url, timeout=15.0) as http:
        zero = http.get("/firmware/printers/status", params={"port": ROUTER}).json()["work_origin"]
    assert _drawn(page, machine.node)["origin"] == zero


# --- the Machine view lands on the path ---------------------------------------------------


def _keep_only(url: str, *machines: Machine, cut: bool = False) -> None:
    """The files kept on the host: these machines' alone, in this order, each as a
    person keeps one with Choose File; then, with ``cut``, the coupon's toolpath written
    for the router as its Cut card's Toolpath writes it, recorded as the router's."""
    with httpx.Client(base_url=url, timeout=15.0) as http:
        for kept in http.get("/firmware/printers/prints").json():
            http.delete(f"/firmware/printers/prints/{kept['id']}").raise_for_status()
        for machine in machines:
            http.post(
                "/firmware/printers/prints",
                params={"name": machine.file, "machine": machine.kind},
                content=machine.text,
            ).raise_for_status()
        if cut:
            http.post(
                "/cam/cut",
                json={
                    "part": "router_coupon",
                    "site": "garage",
                    "router": CONTROLLER,
                    "port": ROUTER,
                },
            ).raise_for_status()


def _selected(page: Page, url: str, node: str | None) -> None:
    """The garage with no Machine open, and ``node`` selected (or nothing)."""
    open_garage(page, url, settle=False)
    wears(page, MACHINES["printer"].node)
    wears(page, MACHINES["router"].node)
    if node:
        _select(page, node)
    assert page.evaluate("() => window.fractalViewer.machine") is None


def _from_view(page: Page) -> None:
    """⚙ View › Machine view, as a person presses it, greyed or not."""
    windows.from_the_view_menu(page, "machine")


def _from_the_ring(page: Page) -> None:
    """The canvas ring's Panels › Windows › Machine view, the ring opened from its key:
    a world framed on a machine has a piece under any point of it."""
    rings.open_from_key(page)
    rings.press(page, "Panels", "Windows", "Machine view")


def _framed(page: Page, node: str) -> dict:
    """The middle of the drawn path's box and what the world's view turns about, in the
    world's own coordinates, and how far the eye stands from it."""
    return page.evaluate(
        """(path) => { const v = window.fractalViewer, box = v.marks[path].marks.toolpathBox();
            const mid = ["x", "y", "z"].map((k) => (box.min[k] + box.max[k]) / 2);
            const t = v.orbitControls.target;
            return { mid, target: [t.x, t.y, t.z], eye: v.camera.position.distanceTo(t),
                     across: box.min.distanceTo(box.max) }; }""",
        node,
    )


@pytest.mark.e2e
@pytest.mark.parametrize("kind", list(MACHINES))
def test_view_machine_opens_the_selected_machine_and_lands_on_its_file_s_path(
    page: Page, url: str, kind: str
):
    """A machine selected, its Machine not open, its file kept: ⚙ View › Machine view opens
    the Machine, lays its windows out, draws the whole of the file's path in the world
    and frames it, the slider that goes through it beside it."""
    machine = MACHINES[kind]
    expected = machine.expected
    _keep_only(url, machine)
    _selected(page, url, machine.node)
    page.locator("#view-menu > summary").click()
    entry = windows.view_entry(page, "machine")
    expect(entry).not_to_have_attribute("aria-disabled", "true")
    expect(entry).to_have_attribute("title", re.compile(f"Opens {machine.node}'s Machine"))
    entry.click(timeout=5000)
    expect(page.locator(windows.VIEW_MENU)).to_be_hidden()

    expect(page.locator(f"{windows.MACHINE_ROOT}.kind-{kind}")).to_be_attached(timeout=20000)
    body = windows.machine(page)
    expect(body.locator("#print-preview-said")).to_contain_text("all of it", timeout=10000)
    assert windows.state(page, "machine-print")["shown"] is True
    slider = body.locator("#print-preview")
    expect(slider).to_have_attribute("max", str(len(expected.groups)))
    assert slider.input_value() == str(len(expected.groups))
    drawn = _drawn(page, machine.node)
    assert drawn["process"] == expected.process
    assert drawn["segments"] == drawn["drawn"] == len(expected.kind_of)

    said = status(page)
    expect(said).to_contain_text(f"{machine.file}'s path is drawn on {machine.node} and framed")
    expect(said).to_contain_text(
        f"The preview slider in {machine.node}'s {machine.ring} window steps through each"
    )
    expect(said).to_contain_text(machine.word)
    expect(said).not_to_have_class(re.compile(r"\berror\b"))
    # Framed: the view turns about the path's middle, from near enough to read it.
    framed = _framed(page, machine.node)
    assert framed["target"] == pytest.approx(framed["mid"], abs=1.0)
    assert framed["eye"] < 6 * max(framed["across"], 30)


@pytest.mark.e2e
@pytest.mark.parametrize("kind", list(MACHINES))
def test_view_machine_lands_on_the_path_of_the_machine_stepped_into(
    page: Page, url: str, kind: str
):
    """Double-clicked into, nothing selected: the machine stepped into is the one its
    view opens, and its file's path is drawn and framed, still stepped in."""
    machine = MACHINES[kind]
    _keep_only(url, machine)
    _selected(page, url, None)
    page.locator(f"#contents-list .contents-item[data-path='{machine.node}']").dblclick()
    expect(status(page)).to_contain_text(f"Stepped into {machine.node}")
    assert not page.evaluate("() => window.fractalViewer.selectedName")
    _from_view(page)
    expect(page.locator(f"{windows.MACHINE_ROOT}.kind-{kind}")).to_be_attached(timeout=20000)
    body = windows.machine(page)
    expect(body.locator("#print-preview-said")).to_contain_text("all of it", timeout=10000)
    assert _drawn(page, machine.node)["drawn"] == len(machine.expected.kind_of)
    expect(status(page)).to_contain_text(
        f"{machine.file}'s path is drawn on {machine.node} and framed"
    )
    assert page.evaluate("() => window.fractalViewer.focusPath.join('.')") == machine.node


@pytest.mark.e2e
def test_stepped_into_a_piece_with_no_board_the_machine_view_says_which(page: Page, url: str):
    """The piece stepped into is what the view is asked of, and it has no board to open."""
    _selected(page, url, None)
    page.locator("#contents-list .contents-item[data-path='workbench']").dblclick()
    expect(status(page)).to_contain_text("Stepped into workbench")
    _from_view(page)
    expect(status(page)).to_contain_text("no Machine is open, and workbench has no board pinned")
    assert page.evaluate("() => window.fractalViewer.machine") is None


@pytest.mark.e2e
def test_view_machine_lands_on_the_path_in_a_site_reached_through_the_universe(
    page: Page, url: str
):
    """The garage stepped into from its piece in the universe is the garage: its
    router selected, ⚙ View › Machine view opens the Machine and draws and frames the
    file's path, as it does in the garage opened by its address."""
    machine = MACHINES["router"]
    _keep_only(url, machine)
    page.goto(f"{url}/viewer/sites/apothecary")
    piece = page.locator("#contents-list .contents-item[data-path='site-garage']")
    piece.dblclick(timeout=20000)
    page.wait_for_function("() => window.fractalViewer.siteName === 'garage'")
    wears(page, machine.node)
    _select(page, machine.node)
    assert page.evaluate("() => window.fractalViewer.machine") is None
    _from_view(page)
    expect(page.locator(f"{windows.MACHINE_ROOT}.kind-router")).to_be_attached(timeout=20000)
    body = windows.machine(page)
    expect(body.locator("#print-preview-said")).to_contain_text("all of it", timeout=10000)
    assert _drawn(page, machine.node)["drawn"] == len(machine.expected.kind_of)
    expect(status(page)).to_contain_text(
        f"{machine.file}'s path is drawn on {machine.node} and framed"
    )
    framed = _framed(page, machine.node)
    assert framed["target"] == pytest.approx(framed["mid"], abs=1.0)


@pytest.mark.e2e
@pytest.mark.parametrize("kind", list(MACHINES))
def test_the_ring_s_machine_view_draws_the_open_machine_s_file_and_keeps_a_slider_left_part_way(
    page: Page, url: str, kind: str
):
    """The ring's Panels › Windows › Machine view on an open Machine whose preview is
    off: the chosen file's path drawn, all of it. Asked for again with the slider left
    on one layer or pass, it stays there."""
    machine = MACHINES[kind]
    expected = machine.expected
    body = _open(page, url, machine)
    said = body.locator("#print-preview-said")
    expect(said).to_have_text("off")
    _from_the_ring(page)
    expect(said).to_contain_text("all of it", timeout=10000)
    assert _drawn(page, machine.node)["drawn"] == len(expected.kind_of)
    expect(status(page)).to_contain_text(f"{machine.file}'s path is drawn on {machine.node}")

    _slide(page, body, 1)
    first = expected.groups[0]
    expect(said).to_contain_text(first.label)
    _from_the_ring(page)
    expect(status(page)).to_contain_text(f"and framed, {first.label}")
    assert body.locator("#print-preview").input_value() == "1"
    assert _drawn(page, machine.node)["drawn"] == first.count


@pytest.mark.e2e
@pytest.mark.parametrize("kind", list(MACHINES))
def test_with_no_file_kept_the_machine_view_says_how_one_comes_to_be(
    page: Page, url: str, kind: str
):
    """Nothing kept: the Machine opens and is laid out, nothing is drawn, and the status
    line names the card and the two ways a file comes to be kept in it."""
    machine = MACHINES[kind]
    _keep_only(url)
    _selected(page, url, machine.node)
    _from_view(page)
    expect(page.locator(f"{windows.MACHINE_ROOT}.kind-{kind}")).to_be_attached(timeout=20000)
    said = status(page)
    expect(said).to_contain_text("No path is drawn: no file is kept yet", timeout=10000)
    expect(said).to_contain_text(
        f"In {machine.node}'s {machine.ring}, choose a part under makes, or Choose File"
    )
    expect(said).not_to_have_class(re.compile(r"\berror\b"))
    assert windows.state(page, "machine-print")["shown"] is True
    assert windows.machine(page).locator("#print-preview").input_value() == "0"
    assert _drawn(page, machine.node) is None


@pytest.mark.e2e
def test_with_no_machine_to_open_the_entry_is_greyed_and_a_press_says_why(page: Page, url: str):
    """No Machine open, and nothing selected or a piece with no board: the entry is
    greyed, and pressed it says what to select and leaves the layout as it was."""
    _selected(page, url, None)
    before = page.evaluate(
        "() => window.apothecaryPanels.list().filter((w) => w.open).map((w) => w.id)"
    )
    page.locator("#view-menu > summary").click()
    entry = windows.view_entry(page, "machine")
    expect(entry).to_have_attribute("aria-disabled", "true")
    expect(entry).to_have_attribute(
        "title", re.compile(r"^Disabled: no Machine is open and nothing is selected")
    )
    other = windows.view_entry(page, "part")
    grey = "(el) => getComputedStyle(el).opacity"
    assert entry.evaluate(grey) == "0.45" and other.evaluate(grey) == "1"
    # Pressed all the same, as a person can: aria-disabled alone, which Playwright's own
    # wait for an enabled element counts as disabled.
    entry.click(timeout=5000, force=True)
    expect(page.locator(windows.VIEW_MENU)).to_be_hidden()
    said = status(page)
    expect(said).to_contain_text("Machine view: no Machine is open and nothing is selected")
    expect(said).to_contain_text("select a machine with a board pinned to it")
    expect(said).to_have_class(re.compile(r"\berror\b"))

    _select(page, "workbench")
    rings.on_world(page, "Panels", "Windows", "Machine view")
    expect(said).to_have_text(
        re.compile(r"^Machine view \(⌗\d+\): no Machine is open, and workbench has no board pinned")
    )
    assert page.evaluate("() => window.fractalViewer.machine") is None
    after = page.evaluate(
        "() => window.apothecaryPanels.list().filter((w) => w.open).map((w) => w.id)"
    )
    assert after == before


@pytest.mark.e2e
def test_a_printer_draws_its_own_file_not_the_router_s_newer_toolpath(page: Page, url: str):
    """The files kept are every machine's. A router's toolpath, the newest kept, is not
    what a printer's card chooses or its Machine view draws while a file of its own is
    kept; with the toolpath alone kept, the card chooses none, nothing is drawn and the
    status line says whose the file is."""
    printer = MACHINES["printer"]
    _keep_only(url, printer, cut=True)
    _selected(page, url, printer.node)
    _from_view(page)
    body = windows.machine(page)
    expect(body.locator("#print-preview-said")).to_contain_text("all of it", timeout=10000)
    expect(body.locator("#print-pick option:checked")).to_contain_text(printer.file)
    assert _drawn(page, printer.node)["process"] == printer.expected.process

    _keep_only(url, cut=True)
    _selected(page, url, printer.node)
    _from_view(page)
    said = status(page)
    expect(said).to_contain_text(
        "No path is drawn: the file kept, router_coupon-cnc_router.nc, was made for a router, "
        "and none is kept for this printer yet",
        timeout=10000,
    )
    pick = windows.machine(page).locator("#print-pick")
    expect(pick.locator("option").first).to_have_text("— none kept for a printer —")
    expect(pick).to_have_value("")
    assert _drawn(page, printer.node) is None


# A kept file as the server lists one, less the kind of machine it was kept for.
A_FILE_OF_NO_KIND = {
    "id": "20260920T132512.468-square",
    "name": "square.gcode",
    "size": 16,
    "sha256": None,
    "lines": 2,
    "uploaded_at": "2026-09-20T13:25:12.468000Z",
    "problems": [],
}


@pytest.mark.e2e
def test_a_file_that_says_no_kind_of_machine_is_no_card_s_to_choose(page: Page, url: str):
    """A kept file says the kind of machine it was kept for, and a card chooses a file
    of its own kind. Told of a file that says none (the list answered as the server
    answers none), the printer's card chooses none: its list opens on none kept for a
    printer, and nothing is drawn."""
    printer = MACHINES["printer"]
    _keep_only(url)
    page.route(
        re.compile(r".*/firmware/printers/prints$"),
        lambda route: route.fulfill(json=[A_FILE_OF_NO_KIND]),
    )
    _selected(page, url, printer.node)
    _from_view(page)
    pick = windows.machine(page).locator("#print-pick")
    expect(pick.locator("option").first).to_have_text("— none kept for a printer —", timeout=10000)
    expect(pick.locator("option", has_text=A_FILE_OF_NO_KIND["name"])).to_be_attached()
    expect(pick).to_have_value("")
    assert _drawn(page, printer.node) is None


# A bed reading as the server lists one, less the kind of machine that took it.
A_READING_OF_NO_KIND = {
    "id": "20260920T132512.468-dev_ttyFAKE1",
    "port": PRINTER,
    "board": "FAKESERIAL1",
    "at": "2026-09-20T13:25:12.468000Z",
    "method": "read",
    "mesh": [[0.0, 0.4, 0.9], [0.1, 0.5, 1.2], [0.2, 0.7, 1.6]],
    "stats": {"range": 1.6, "mean": 0.62},
    "firmware": "Marlin made up",
}


@pytest.mark.e2e
def test_a_reading_that_names_no_kind_of_machine_is_laid_over_no_bed(page: Page, url: str):
    """The page lays a bed reading over the marks of the kind of machine the reading
    names. One that names none, answered to the printer's marks when they ask for
    their readings and told by the page's own event for the printer's port, is drawn
    over no bed; the same reading naming a printer is drawn over the printer's."""
    asked: list[str] = []

    def of_no_kind(route):
        asked.append(route.request.url)
        route.fulfill(json=[A_READING_OF_NO_KIND])

    page.route(re.compile(r".*/firmware/printers/leveling\?port=.*ttyFAKE1.*"), of_no_kind)
    open_garage(page, url, settle=False)
    wears(page, "printer_1")
    marks = "window.fractalViewer.marks['printer_1']"
    page.wait_for_function(f"() => {marks} && {marks}.marks", timeout=15000)
    tell = (
        "(reading) => window.dispatchEvent(new CustomEvent('apothecary:mesh', { detail: reading }))"
    )
    page.evaluate(
        f"() => {{ {marks}.readingAt = 0; window.fractalViewer.refreshReading('printer_1'); }}"
    )
    page.evaluate(tell, A_READING_OF_NO_KIND)
    page.wait_for_timeout(1000)
    assert asked and page.evaluate(f"() => {marks}.kind") == "printer"
    assert page.evaluate(f"() => {marks}.marks.mesh()") is None
    page.evaluate(tell, {**A_READING_OF_NO_KIND, "machine": "printer"})
    page.wait_for_function(f"() => {marks}.marks.mesh() && {marks}.marks.mesh().rows === 3")
