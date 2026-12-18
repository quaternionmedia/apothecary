"""The windows that show the piece selected follow one event from the hub.

The page says a piece was selected once, as the selection changes
(``apothecary:selected`` on ``window``), with the piece, the part it is drawn as and the
server's answer for which of the Part's windows apply to it. Motion and the Badge listen
for it (tests/e2e/test_part_motion.py, test_badge.py). Here: the event itself; Circuit,
which follows it to the part selected and says why where that part has none; and
Feedback, which follows it, stays on a part asked for until another piece is selected,
and stays on its piece while something typed in it is not filed, saying another piece is
selected. Each follows while it is in front: behind another tab it stays on what it shows,
and is on the piece selected once it is brought forward.

Runs against a server of its own, the scripted OrcaSlicer its slicer: a footpedal is
sliced over HTTP and its drawer opened, so Feedback has a piece to type about. Nothing is
armed, started or sent to a machine.
"""

from __future__ import annotations

import time

import httpx
import pytest
import windows
from garage import row, select, to_site
from playwright.sync_api import Page, expect
from slicer_helpers import write_fake_orcaslicer

FOLLOW_MS = 10000
ROUTER_PART = "anolex_4060_evo_ultra_2"
FEEDBACK = "() => window.apothecaryFeedback && window.apothecaryFeedback.part()"
CIRCUIT = "() => window.apothecaryCircuit && window.apothecaryCircuit.part()"


@pytest.fixture(scope="module")
def url(base_url, start_server, tmp_path_factory):
    """This module's own server, the scripted OrcaSlicer its slicer."""
    orca = write_fake_orcaslicer(tmp_path_factory.mktemp("orca"))
    return start_server({"APOTHECARY_ORCASLICER": str(orca)})


@pytest.fixture(scope="module")
def a_footpedal_made(url) -> str:
    """A footpedal sliced for printer_1 and its drawer opened, over HTTP: its id."""
    where = {"part": "footpedal", "site": "garage", "printer": "printer_1"}
    answer = httpx.post(f"{url}/slicer/slice", json=where, timeout=30)
    assert answer.status_code == 202, answer.text
    task, deadline = answer.json(), time.monotonic() + 60
    while task["status"] == "running" and time.monotonic() < deadline:
        time.sleep(0.2)
        task = httpx.get(f"{url}/slicer/tasks/{task['id']}", timeout=30).json()
    assert task["status"] == "succeeded", task.get("lines")
    file_id = task["slice"]["record"]["file_id"]
    drawer = httpx.post(f"{url}/cabinet/footpedal/drawers", json={"file_id": file_id}, timeout=30)
    assert drawer.status_code == 200, drawer.text
    return drawer.json()["id"]


def _garage(page: Page, url: str) -> None:
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)


def _universe(page: Page, url: str) -> None:
    _garage(page, url)
    to_site(page, "apothecary")
    expect(row(page, "badge")).to_be_visible(timeout=20000)


def _shows(page: Page, widget: str, part: str | None) -> None:
    """The widget is on ``part`` (None: on none), once it has followed."""
    try:
        page.wait_for_function(f"(part) => ({widget})() === part", arg=part, timeout=FOLLOW_MS)
    except Exception:
        pytest.fail(f"the window is on {page.evaluate(widget)!r}, not {part!r}")


@pytest.mark.e2e
def test_the_hub_says_each_piece_selected_once(page: Page, url: str):
    """One event at the moment the selection changes, and none as Selected is drawn again.
    As the page opens it says once that nothing is selected."""
    _garage(page, url)
    page.evaluate(
        "() => { window.__said = []; window.addEventListener('apothecary:selected',"
        " (e) => window.__said.push({ ...e.detail, held: window.fractalViewer.selectedName })); }"
    )
    for path in ("footpedal", "workbench", "footpedal"):
        select(page, path)
        page.wait_for_function(
            "(key) => window.__said.length && window.__said.at(-1).key === key",
            arg=path,
            timeout=2000,
        )
    said = page.evaluate("() => window.__said")
    assert [(d["site"], d["key"], d["part"]) for d in said] == [
        ("garage", "footpedal", "footpedal"),
        ("garage", "workbench", None),
        ("garage", "footpedal", "footpedal"),
    ]
    assert all(sorted(d) == ["held", "key", "part", "site"] for d in said)
    assert all(d["held"] == d["key"] for d in said), "said as the selection changed"
    # Selected drawn again says nothing: the selection did not change.
    page.evaluate(
        "() => { for (let i = 0; i < 3; i += 1) window.fractalViewer.renderSelectedPanel(); }"
    )
    page.wait_for_timeout(500)
    assert len(page.evaluate("() => window.__said")) == 3


@pytest.mark.e2e
def test_circuit_follows_the_piece_selected_and_says_why_where_it_has_none(page: Page, url: str):
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    _garage(page, url)
    select(page, "cnc_router")
    windows.from_the_windows_menu(page, "part-circuit")
    circuit = windows.panel(page, "part-circuit")
    _shows(page, CIRCUIT, ROUTER_PART)
    expect(circuit.locator(".panel-off")).to_have_count(0)

    # A printer has no circuit kept: the window lets the router's go, and says so over
    # its own list of every circuit, which is kept.
    select(page, "printer_1")
    _shows(page, CIRCUIT, None)
    expect(circuit.locator(".panel-off")).to_have_text("ender3 has no circuit kept.")
    expect(circuit.locator("#circuit-part")).to_be_visible()

    select(page, "cnc_router")
    _shows(page, CIRCUIT, ROUTER_PART)
    expect(circuit.locator(".panel-off")).to_have_count(0)
    assert errors == []


@pytest.mark.e2e
def test_feedback_follows_the_piece_selected_and_a_part_asked_for_stands(
    page: Page, url: str, a_footpedal_made: str
):
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    _universe(page, url)
    select(page, "footpedal")
    windows.from_the_windows_menu(page, "part-feedback")
    feedback = windows.panel(page, "part-feedback")
    _shows(page, FEEDBACK, "footpedal")

    select(page, "dust_port")
    _shows(page, FEEDBACK, "dust_port")

    # A part asked for stands, the window brought forward again or not, until another
    # piece is selected.
    page.evaluate("() => window.fractalViewer.openFeedback('badge')")
    _shows(page, FEEDBACK, "badge")
    windows.show(page, "selected")
    windows.show(page, "part-feedback")
    page.wait_for_timeout(500)
    assert page.evaluate(FEEDBACK) == "badge"
    select(page, "footpedal")
    _shows(page, FEEDBACK, "footpedal")

    # A piece drawn from no part: the window is on none, and says why over its own list.
    select(page, "site-garage")
    _shows(page, FEEDBACK, None)
    expect(feedback.locator(".panel-off")).to_have_text("site-garage is drawn from no part.")
    # Showing no part it gives the front of its stack away; brought forward, its own
    # list of every part's pieces is there under the sentence.
    windows.show(page, "part-feedback")
    expect(feedback.locator("#feedback-card")).to_be_visible()
    assert errors == []


@pytest.mark.e2e
def test_feedback_stays_on_its_piece_while_what_is_typed_is_not_filed(
    page: Page, url: str, a_footpedal_made: str
):
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    _universe(page, url)
    select(page, "footpedal")
    windows.from_the_windows_menu(page, "part-feedback")
    feedback = windows.panel(page, "part-feedback")
    _shows(page, FEEDBACK, "footpedal")
    note, held = feedback.locator("#feedback-note"), feedback.locator("#feedback-held")
    expect(note).to_be_visible(timeout=FOLLOW_MS)
    expect(held).to_be_hidden()

    note.fill("a little rough on the top face")
    select(page, "dust_port")
    expect(held).to_have_text(
        "dust_port is selected. This window stays on footpedal while what is typed here is not filed."
    )
    assert page.evaluate(FEEDBACK) == "footpedal"
    expect(note).to_have_value("a little rough on the top face")

    # What was typed taken back: the next piece selected is followed, and the line goes.
    note.fill("")
    select(page, "badge")
    _shows(page, FEEDBACK, "badge")
    expect(held).to_be_hidden()
    assert errors == []


def _answered(page: Page) -> None:
    """The server has answered for the piece selected, and a window that follows it has
    had the time to: for a check that one did not."""
    page.wait_for_function(
        "() => { const v = window.fractalViewer; return v.windowsFor === v.windowsAsked; }",
        timeout=FOLLOW_MS,
    )
    page.wait_for_timeout(500)


def _behind(page: Page, pid: str, front: str) -> None:
    """``front`` brought in front of the stack it shares with ``pid``."""
    assert front in windows.state(page, pid)["stack"], windows.state(page, pid)
    if windows.state(page, pid)["shown"]:
        windows.show(page, front)
    page.wait_for_function(
        "(id) => !window.apothecaryPanels.isShown(id)", arg=pid, timeout=FOLLOW_MS
    )


@pytest.mark.e2e
def test_feedback_behind_another_tab_follows_once_it_is_brought_forward(
    page: Page, url: str, a_footpedal_made: str
):
    """In the Part view Feedback is a tab behind Parameters. There it takes no piece
    selected: on no part, it stays on none as a piece is selected and let go, so it does
    not come in front of the stack of its own accord. Brought forward it is on the piece
    selected, and behind again it stays on that one."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    _universe(page, url)
    windows.part_view(page)
    select(page, "footpedal")
    _behind(page, "part-feedback", "part-parameters")
    _answered(page)
    assert page.evaluate(FEEDBACK) is None
    page.evaluate("() => window.fractalViewer.deselect()")
    _answered(page)
    assert page.evaluate(FEEDBACK) is None
    assert not windows.state(page, "part-feedback")["shown"]

    select(page, "dust_port")
    windows.show(page, "part-feedback")
    _shows(page, FEEDBACK, "dust_port")

    _behind(page, "part-feedback", "part-parameters")
    select(page, "footpedal")
    _answered(page)
    assert page.evaluate(FEEDBACK) == "dust_port"
    windows.show(page, "part-feedback")
    _shows(page, FEEDBACK, "footpedal")
    assert errors == []
