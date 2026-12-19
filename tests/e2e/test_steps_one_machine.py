"""One Machine per board, a step at a time, as the bench checklist goes on the Ender
(governance/qm/project/bench-checklist.md, A to E): printer_1's Machine opened from its ring and watched,
a report asked in its one box, control armed, the bed heated and let cool, the head homed
and jogged, examples/gcode/dry-run-square.gcode printed from here to its end, control
disarmed and a jog refused; then the devkit's Machine opened in its place, and listened to.

Each step first checks that the page is where the step before it leaves it, then acts as
a person does and holds what the page says. Control lapses after minutes without a
command, so a step that needs it arms it again when it has lapsed, as a person would. Under
``--steps`` every step runs in order on a server of the test's own: the simulated printer
idle on ``/dev/ttyFAKE1`` pinned to printer_1's mainboard, and the simulated devkit on
``/dev/ttyFAKE2`` flashed with the Arduino esp32_blink, as the simulated server's are. Given ``--step
N`` and ``--base-url`` naming the simulated server, only step N runs, on the simulated server's walk tab, and the
tab is left there (tests/e2e/stepping.py); its picture is
``.cache/walk/one-machine-step-N.png``::

    uv run pytest tests/e2e/test_steps_one_machine.py --base-url http://127.0.0.1:6283 --step 1
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Callable, List, Tuple

import httpx
import pytest
import windows
from boards import ARDUINO, BOARD, DEVKIT, NODE, PRINTER
from garage import said as _said
from playwright.sync_api import Page, expect
from rings import open_on_row as _ring_on
from rings import press as _press
from stepping import ROOT, chosen, where
from viewer_ready import settled
from windows import MACHINE

DRY_RUN = ROOT / "examples" / "gcode" / "dry-run-square.gcode"
WITHIN_A_POLL = 10000  # the Machine polls every 2 s; a slow page gets a few


@dataclass
class Walk:
    """The page a step acts on, the server it is on, and whether it is the simulated server's tab."""

    page: Page
    base: str
    on_simulated: bool

    @property
    def machine(self):
        """Every window of the open Machine, to look in."""
        return windows.machine(self.page)

    def machine_open(self) -> bool:
        return self.page.locator(MACHINE).is_visible()

    @property
    def pad(self):
        """The control pad: a loud window of its own beside the world while armed, the
        Machine's otherwise."""
        return self.page.locator("#control")

    def on(self, name: str) -> bool:
        """Whether the Machine is open, and is this board's."""
        return self.machine_open() and name in (
            windows.tab(self.page, "machine").get_attribute("title") or ""
        )

    def armed(self) -> None:
        """Control armed: pressed again when it has lapsed, as a person would."""
        if not self.machine.locator("#ctl").is_checked():
            self.machine.locator("#ctl").check()
        expect(self.pad).to_be_visible(timeout=5000)


def open_(w: Walk) -> None:
    """printer_1's ring, Device › Open (⌗78): its Machine a tab beside Pictures (on the
    simulated server's tab, wherever the layout remembered there keeps it); the world's ring, Panels ›
    Windows › Machine view, lays its sections out beside it: idle, at room temperature, the
    chart filling as it is polled."""
    w.page.goto(f"{w.base}/viewer/sites/garage")
    expect(w.page.locator("#contents-list .contents-item").first).to_be_visible(timeout=15000)
    settled(w.page)
    _ring_on(w.page, "printer_1")
    assert _press(w.page, "Device", "Open") == "78"
    expect(w.page.locator(MACHINE)).to_be_visible(timeout=5000)
    expect(windows.tab(w.page, "machine")).to_contain_text("printer_1")
    if not w.on_simulated:  # the simulated server's tab keeps the layout its person left it in
        state = windows.state(w.page, "machine")
        assert state["where"] == "layout" and "pictures" in state["stack"], state
    _said(w.page, "Opened printer_1")
    windows.machine_ready(w.page, "printer", by_hand=True)
    expect(w.machine.locator("#c-state")).to_contain_text("idle", timeout=WITHIN_A_POLL)
    expect(w.machine.locator("#c-hot")).to_contain_text("/0°")
    expect(w.machine.locator("#c-bed")).to_contain_text("/0°")
    expect(w.machine.locator("#chart-span")).not_to_contain_text("no polls", timeout=WITHIN_A_POLL)
    settled(w.page)


def report(w: Walk) -> None:
    """M119 in the Machine's one box: the endstops and the filament, answered in its log."""
    where("Report", "printer_1's Machine open", w.on("printer_1"))
    w.machine.locator("#q").fill("M119")
    w.machine.locator("#qform button").click()
    log = w.machine.locator("#log")
    expect(log).to_contain_text("Reporting endstop status", timeout=8000)
    expect(log).to_contain_text("filament: TRIGGERED")
    log.scroll_into_view_if_needed()


def arm(w: Walk) -> None:
    """⚙ Control: the latch armed and counting down from 5:00, the control pad a loud
    window of its own beside the world, naming the printer it heats and moves, and
    printer_1 framed in the world beside it. A latch still armed from before is let go
    first."""
    where("Arm", "printer_1's Machine open", w.on("printer_1"))
    if w.machine.locator("#ctl").is_checked():
        w.pad.locator("#ctl-disarm").click()
        expect(w.pad).to_be_hidden(timeout=5000)
    w.machine.locator("#ctl").check()
    expect(windows.panel(w.page, "control").locator("#control")).to_be_visible(timeout=5000)
    expect(w.pad).to_have_class(re.compile(r"\bout\b"))
    expect(w.pad.locator(".head")).to_contain_text("printer_1 armed: it can heat and move")
    expect(windows.tab(w.page, "control")).to_have_class(re.compile(r"\bloud\b"))
    expect(w.machine.locator("#ctl-ttl")).to_have_text(re.compile(r"^[45]:\d\d$"), timeout=5000)
    settled(w.page)
    framed = w.page.evaluate(FRAMED, "printer_1")
    assert framed["pad_beside_the_world"] and framed["in_the_world"], framed


# Where a piece's middle is drawn in the page, against the world, and whether the control
# pad's window stands beside the world, on its right.
FRAMED = """(key) => {
    const v = window.fractalViewer, b = v.renderNodeByKey[key].world_bounds;
    const s = v.sceneAt(...b.min.map((m, i) => (m + b.max[i]) / 2)).project(v.camera);
    const world = v.renderer.domElement.getBoundingClientRect();
    const pad = document.querySelector(".panel[data-panel='control']").getBoundingClientRect();
    const x = world.left + (s.x + 1) / 2 * world.width, y = world.top + (1 - s.y) / 2 * world.height;
    return {
        at: [Math.round(x), Math.round(y)],
        in_the_world: x > world.left && x < world.right && y > world.top && y < world.bottom,
        pad_beside_the_world: pad.width > 0 && pad.left >= world.right - 1,
    };
}"""


def heat(w: Walk) -> None:
    """The bed to 45° and Set: M140 S45 sent, the bed card's target 45 within a poll; Off,
    and the target 0 again."""
    where("Heat", "printer_1's Machine open", w.on("printer_1"))
    w.armed()
    bed, control, log = (
        w.machine.locator("#c-bed"),
        w.pad,
        w.machine.locator("#log"),
    )
    control.locator("#h-bed").fill("45")
    control.locator("button[data-cmd='M140 S{h-bed}']").click()
    expect(log.locator(".tx", has_text="M140 S45").last).to_be_visible(timeout=5000)
    expect(bed).to_contain_text("/45°", timeout=WITHIN_A_POLL)
    control.locator("button[data-cmd='M140 S0']").click()
    expect(log.locator(".tx", has_text="M140 S0").last).to_be_visible(timeout=5000)
    expect(bed).to_contain_text("/0°", timeout=WITHIN_A_POLL)
    log.scroll_into_view_if_needed()  # the two lines sent, the chart above them


def motion(w: Walk) -> None:
    """Home XY, then a step of 10 and Y+: the position card at X0 Y0, then Y10, each within
    a poll."""
    where("Motion", "printer_1's Machine open", w.on("printer_1"))
    w.armed()
    pos, control = w.machine.locator("#c-pos"), w.pad
    control.locator("button[data-cmd='G28 X Y']").click()
    expect(pos).to_contain_text("X0.0 Y0.0", timeout=WITHIN_A_POLL)
    control.locator("button[data-step='10']").click()
    control.locator("button[data-jog='Y+']").click()
    expect(pos).to_contain_text("X0.0 Y10.0", timeout=WITHIN_A_POLL)
    pos.scroll_into_view_if_needed()


def print_(w: Walk) -> None:
    """Print from here: the bench's dry run chosen, 23 lines; ▶ Print, after asking, streams
    it to its end, and the state is idle again."""
    where("Print from here", "printer_1's Machine open", w.on("printer_1"))
    w.armed()
    card = w.machine.locator("#print-card")
    card.locator("#print-file").set_input_files(str(DRY_RUN))
    expect(card.locator("#print-pick option:checked")).to_contain_text(
        "dry-run-square.gcode · 23 lines", timeout=8000
    )
    asked: List[str] = []
    w.page.once("dialog", lambda d: (asked.append(d.message), d.accept()))
    card.locator("#print-start").click()
    progress = card.locator("#print-progress")
    expect(progress).to_contain_text("dry-run-square.gcode · printing", timeout=10000)
    assert asked and asked[0].startswith(f"Print dry-run-square.gcode on {PRINTER}"), asked
    expect(progress).to_contain_text("dry-run-square.gcode · done · 23/23", timeout=60000)
    expect(card.locator("#print-history")).to_contain_text("dry-run-square.gcode · done")
    expect(w.machine.locator("#c-state")).to_contain_text("idle", timeout=WITHIN_A_POLL)
    card.scroll_into_view_if_needed()


def disarm(w: Walk) -> None:
    """🔒 Disarm: the pad's window gone; the ring's Control › Jog › Y+ (⌗7728) then greyed
    with the server's reason, and chosen anyway, refused: said in the status bar as an
    error, the ring left where it was until Escape."""
    where("Disarm", "printer_1's Machine open", w.on("printer_1"))
    if w.machine.locator("#ctl").is_checked():
        w.pad.locator("#ctl-disarm").click()
    expect(w.pad).to_be_hidden(timeout=5000)
    expect(w.machine.locator("#ctl-label")).not_to_have_class(re.compile(r"\barmed\b"))
    _ring_on(w.page, "printer_1")
    assert _press(w.page, "Device", "Control", "Jog") == "772"
    why = f"{PRINTER}: control is not armed -- arm it first"
    up = w.page.locator("#ring-overlay .wedge[data-cell='8']")
    expect(up).to_have_class(re.compile(r"\bdisabled\b"))
    expect(up.locator("title")).to_have_text(f"Disabled: {why}")
    assert _press(w.page, "Y+") == "8"
    status = w.page.locator("#status")
    expect(status).to_have_text(f"Y+ (⌗7728): {why}", timeout=5000)
    expect(status).to_have_class(re.compile(r"\berror\b"))
    w.page.keyboard.press("Escape")
    expect(w.page.locator("#ring-overlay")).to_have_count(0)


def devkit(w: Walk) -> None:
    """esp32_blink's ring, Device › Open: the one Machine is the devkit's now, and the
    Machine view lays out a devkit's sections: what it should run, and no port opened
    until Listen."""
    where("The devkit's Machine", "printer_1's Machine open", w.on("printer_1"))
    _ring_on(w.page, NODE)
    _press(w.page, "Device", "Open")
    expect(w.page.locator(MACHINE)).to_have_count(1)
    expect(windows.tab(w.page, "machine")).to_contain_text(NODE, timeout=5000)
    windows.machine_ready(w.page, "devkit", by_hand=True)
    expect(w.machine.locator("#c-board")).to_contain_text(DEVKIT)
    expect(w.machine.locator("#c-sketch")).to_contain_text(f"should run {NODE}@", timeout=8000)
    expect(w.machine.locator("#listen")).to_be_visible()
    expect(w.pad).to_be_hidden()
    assert not w.page.evaluate(f"() => !!window.fractalViewer.boards.board('{DEVKIT}').stream")
    settled(w.page)


def listen(w: Walk) -> None:
    """Listen: the port opened and the hello, the chip line and a blink in the one log;
    Release lets it go."""
    where("Listen", "esp32_blink's Machine open", w.on(NODE))
    log = w.machine.locator("#log")
    w.machine.locator("#listen").click()
    expect(log).to_contain_text("apothecary esp32_blink: hello", timeout=10000)
    expect(log).to_contain_text("chip: ESP32-D0WD-V3")
    expect(log).to_contain_text("blink 1")
    w.machine.locator("#release").click()
    w.page.wait_for_function(
        f"() => !window.fractalViewer.boards.board('{DEVKIT}').stream", timeout=5000
    )
    log.scroll_into_view_if_needed()


STEPS: List[Tuple[str, Callable[[Walk], None]]] = [
    ("Device › Open: printer_1's Machine", open_),
    ("A report in the one box", report),
    ("⚙ Control armed", arm),
    ("The bed heated, then off", heat),
    ("Home XY, then Y+", motion),
    ("The dry run printed from here", print_),
    ("Disarmed, a jog refused", disarm),
    ("The devkit's Machine", devkit),
    ("Listen", listen),
]


@pytest.fixture
def steps(request, base_url):
    """One step on the simulated server's walk tab under --step; every step on a server of the
    test's own otherwise (stepping.chosen)."""

    def own():
        return request.getfixturevalue("page"), request.getfixturevalue("own_server")

    yield from chosen(request, base_url, "one-machine", STEPS, own)


@pytest.fixture
def own_server(start_server):
    """The test's own server, as the simulated server is: the simulated printer idle on
    ``/dev/ttyFAKE1``, identified and pinned to printer_1's mainboard, and the simulated
    devkit on ``/dev/ttyFAKE2`` flashed with the Arduino esp32_blink, which binds the
    garage's esp32_blink to it."""
    url = start_server(
        {
            "APOTHECARY_SIMULATED_PRINTER": "idle",
            "APOTHECARY_SIMULATED_DEVKIT": "",
            "FAKE_DEVKIT": "1",
        }
    )
    with httpx.Client(base_url=url, timeout=15.0) as http:
        http.post("/firmware/devices/identify", json={"port": PRINTER}).raise_for_status()
        http.put(
            f"/sites/garage/nodes/{BOARD}/device", json={"identity": PRINTER}
        ).raise_for_status()
        task = http.post(
            f"/firmware/sketches/{ARDUINO}/upload",
            json={"fqbn": "esp32:esp32:esp32", "port": DEVKIT},
        )
        task.raise_for_status()
        deadline = time.monotonic() + 30
        while (done := http.get(f"/firmware/tasks/{task.json()['id']}").json())[
            "status"
        ] == "running":
            assert time.monotonic() < deadline, done
            time.sleep(0.05)
    assert done["status"] == "succeeded", done
    return url


@pytest.mark.e2e
def test_one_machine_a_step_at_a_time(steps):
    page, url, on_simulated, numbers = steps
    walk = Walk(page, url, on_simulated)
    for n in numbers:
        STEPS[n - 1][1](walk)
