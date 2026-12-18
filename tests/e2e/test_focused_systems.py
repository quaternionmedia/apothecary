"""Every focused system the registry names (apothecary/systems.py), in the viewer: one
test each, parameterized over the registry, so a system or a section added there is
held here with no test of its own.

For each system: opened, its main window shows, with the one section it is opened for
where it has one (a printer's Print, a router's Cut), and every other section is a
window closed until asked for; each section opened from the header's ⊞ Windows shows its part
of the subject; its view, a cell of Panels › Windows, lays out every window of it; and
a reload keeps the sections of a system that lasts and forgets those of one made for
the moment. How each system is opened, and what each section shows, are the two
tables below: a system or a section the registry gains without a line there fails
`test_every_system_and_section_has_a_line_here`, which is where a new one is said.

What the window manager does with any window -- homes, views, memory -- is
test_window_manager.py's; what each system does with its subject is its own tests'.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import httpx
import pytest
import rings
import windows
from boards import PRINTER
from playwright.sync_api import Page, expect
from rings import RING_MS

from apothecary.systems import SYSTEMS, by_id


@dataclass(frozen=True)
class Opening:
    """Where a system's subject is, how a person opens it there, and what kind of
    subject it is: a system whose sections are for one kind (a board's Machine) shows
    that kind's alone."""

    system: str
    url: str
    open: Callable[[Page], None]
    kind: str | None = None


UNO = "/dev/ttyFAKE0"
# The simulated GRBL router, on the port the scripted arduino-cli lists with FAKE_ROUTER
# (test_router_ui.py): identified and pinned to cnc_router's controller, it has a Machine.
ROUTER = "/dev/ttyFAKE3"
CONTROLLER = "cnc_router.frame_system.controller"

# Each subject a test opens, by case: a system with subjects of more than one kind has a
# case for each.
OPENING = {
    # A part of the universe, selected by its address: Selected, its main window,
    # shows it. (Part › Edit asks for the editor, so it opens Parameters too.)
    "part": Opening(
        "part",
        "/viewer/parts/calibration_cube",
        lambda page: page.evaluate("() => window.apothecaryPanels.open('selected')"),
    ),
    # printer_1's board, pinned at the start: a printer's Machine, once the page has
    # read where its boards are pinned.
    "machine-printer": Opening(
        "machine",
        "/viewer/sites/garage",
        lambda page: page.wait_for_function(
            "() => window.fractalViewer.openMachine('printer_1')", timeout=RING_MS
        ),
        kind="printer",
    ),
    # cnc_router's controller, pinned at the start: a router's Machine, the same way.
    "machine-router": Opening(
        "machine",
        "/viewer/sites/garage",
        lambda page: page.wait_for_function(
            "() => window.fractalViewer.openMachine('cnc_router')", timeout=RING_MS
        ),
        kind="router",
    ),
    # The scripted Uno, pinned nowhere: a devkit's Machine, by its port.
    "machine-devkit": Opening(
        "machine",
        "/viewer/sites/garage",
        lambda page: page.evaluate(f"() => window.fractalViewer.openMachineFor('{UNO}')"),
        kind="devkit",
    ),
    # The Airgap, Panels › Airgap › Airgap.
    "airgap": Opening(
        "airgap",
        "/viewer/parts/airgap",
        lambda page: rings.on_world(page, "Panels", "Airgap", "Airgap"),
    ),
    # The family: the Procedure, its main window, opened from the windows' own api (the
    # state here has no procedure, so the page does not open it itself).
    "family": Opening(
        "family",
        "/viewer/sites/garage",
        lambda page: page.evaluate("() => window.apothecaryPanels.open('procedure')"),
    ),
    # The Tool: the garage's router chosen, its end mill the machine in front's tool.
    "tool": Opening(
        "tool",
        "/viewer/sites/garage",
        lambda page: page.evaluate(
            "() => { window.fractalViewer.selectPath('cnc_router');"
            " window.apothecaryPanels.open('tool'); }"
        ),
    ),
}

# Where a system's view has its cell on the ring, where that is not Panels › Windows
# (its entry's `cell_in`).
VIEW_AT = {"tool": ("Panels", "Machine", "Tool")}


# What a section's window shows once its subject is open: a selector inside it that is
# visible. A printer's Machine shows a devkit's sections as a line saying so. A window
# two kinds share names a card of each, the one shown: Status, a printer's hotend or a
# router's spindle (the other kind's card is in the page, hidden).
SHOWS = {
    "part-parameters": "#part-params input",
    "part-scad": ".scad-editor .cm-content",
    "part-variants": "#part-saved",
    "part-history": "#part-history-none",
    "part-readiness": "#part-checklist",
    "part-feedback": "#feedback-card",
    "part-circuit": "#circuit-card",
    # The piece's own sections, on a piece that has none of them: each is greyed and
    # says so, in the sentence every greyed window says (panels.js setApplies).
    "part-device": ".panel-off",
    "part-camera": ".panel-off",
    "part-pictures": ".panel-off",
    "machine-status": "#c-hot:visible, #c-spindle:visible",
    "machine-temperature": "#chart",
    "machine-print": "#print-part",
    "machine-level": "#level-stats",
    "machine-sketch": "#c-sketch",
    "machine-flashing": "#flash-form",
    "machine-log": "#log",
    "airgap-metrics": "[data-airgap='readouts'] .metric",
    "airgap-field": "canvas[data-airgap='mmf']",
    "airgap-gap-map": "canvas[data-airgap='gapmap']",
    "airgap-inductance": "canvas[data-airgap='induct']",
    "airgap-torque": "canvas[data-airgap='energy']",
    "airgap-harmonics": "canvas[data-airgap='spectra']",
    "airgap-run-up": "canvas[data-airgap='dynSpeed']",
    "airgap-orbit": "canvas[data-airgap='dynOrbit']",
    "airgap-vibration": "canvas[data-airgap='dynSpec']",
    "airgap-rig": ".airgap-rig",
    "airgap-sweep": ".airgap-sweep",
    "family-members": ".family-members",
    "family-deliveries": ".family-deliveries",
    "family-joe": ".member-ui[data-member='joe'] .member-said",
    "family-alfred": ".member-ui[data-member='alfred'] .member-said",
    "tool-follows": ".tool-follows .tool-line",
    "tool-rack": ".tool-rack-name",
    "tool-record": ".tool-none, .tool-record",
    "tool-switch": ".switch-none, .switch-machine",
}

# A verb on a ring that acts on a section, carried as a person carries it: the ring
# opened on a piece's row (or on the world, for ""), its cells pressed in turn.
VERB = {
    "part": ("calibration_cube", ("Part", "Edit"), "part-parameters"),
    "machine-printer": ("printer_1", ("Device", "Poll"), "machine-status"),
    "machine-router": ("cnc_router", ("Device", "Poll"), "machine-status"),
    "airgap": ("", ("Panels", "Airgap", "Sweep"), "airgap-sweep"),
    # Revert keeps nothing: the controls are on the tool fitted already.
    "tool": ("", ("Panels", "Machine", "Tool", "Revert"), "tool-follows"),
}

CASES = list(OPENING)

# The section a case's main window opens with: what the machine is opened for, a
# printer's Print and a router's Cut (the page's makingWith). Every other is closed.
WITH = {"machine-printer": "print", "machine-router": "print"}

# A link to each case's subject: what it opens is the registry's (each section's
# `on_link`), for the subject's kind.
LINK = {
    "part": "/viewer/parts/calibration_cube",
    "machine-printer": f"/firmware/monitor?port={PRINTER}",
    "machine-router": f"/firmware/monitor?port={ROUTER}",
    "machine-devkit": f"/firmware/monitor?port={UNO}",
}

# How a case's sections come to have nothing to show, on the page given: a system
# whose sections can be empty has a line here.
EMPTY = {
    # The universe, nothing selected: no part is being edited.
    "part": (
        "/viewer/sites/apothecary",
        lambda page: page.evaluate("() => window.fractalViewer.deselect()"),
    ),
}


def _kinds(section) -> tuple[str, ...]:
    """The kinds of subject a section is for: one, or several (a Machine's Status is
    a printer's and a router's); none for a section every kind has."""
    kind = section.kind
    return () if kind is None else kind if isinstance(kind, tuple) else (kind,)


def _sections(case: str):
    """The sections a case's subject has: its system's, those for another kind of
    subject left out."""
    opening = OPENING[case]
    system = by_id(opening.system)
    return system, [s for s in system.sections if s.kind is None or opening.kind in _kinds(s)]


@pytest.fixture(autouse=True)
def no_page_errors(page: Page):
    """Nothing the page runs throws, in any of these tests."""
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    yield
    assert errors == [], errors


@pytest.fixture(scope="module")
def url(start_server):
    url = start_server({"APOTHECARY_SIMULATED_ROUTER": ROUTER, "FAKE_ROUTER": "1"})
    # The simulated printer identified and pinned to printer_1, and the simulated router
    # to cnc_router's controller, so each has a Machine.
    for port, node in ((PRINTER, "printer_1"), (ROUTER, CONTROLLER)):
        httpx.post(f"{url}/firmware/devices/identify", json={"port": port}, timeout=15.0)
        r = httpx.put(
            f"{url}/sites/garage/nodes/{node}/device", json={"identity": port}, timeout=15.0
        )
        assert r.status_code == 200, r.text
    return url


def _linked(page: Page, case: str) -> list[str]:
    """The windows a link to the case's subject asks for, waited for until open."""
    system, sections = _sections(case)
    linked = [system.window(s.id) for s in sections if s.on_link]
    for window in linked:
        page.wait_for_function(
            "(id) => window.apothecaryPanels.isOpen(id)", arg=window, timeout=RING_MS
        )
    return linked


def _opened(page: Page, url: str, case: str) -> None:
    opening = OPENING[case]
    page.goto(f"{url}{opening.url}")
    _loaded(page)
    if opening.url == LINK.get(case):
        _linked(page, case)  # the link's request answered before the layout is reset
    page.evaluate(
        "() => { localStorage.removeItem('apothecary.layout'); window.apothecaryPanels.reset(); }"
    )
    opening.open(page)
    main = by_id(opening.system).main
    page.wait_for_function("(id) => window.apothecaryPanels.isShown(id)", arg=main, timeout=RING_MS)


def _loaded(page: Page) -> None:
    """The page up, its site's rows drawn: what a person sees before acting. (The
    status line may be saying something else: a Machine the address reopened.)"""
    page.wait_for_function(
        "() => !!window.apothecaryPanels && !!window.fractalViewer", timeout=20000
    )
    expect(page.locator("#contents-list .contents-item").first).to_be_attached(timeout=20000)


@pytest.mark.e2e
def test_every_system_and_section_has_a_line_here():
    """A system the registry gains says how it is opened, and each section what its
    window shows: the two tables above."""
    assert {o.system for o in OPENING.values()} == {system.id for system in SYSTEMS}
    assert set(VIEW_AT) == {system.id for system in SYSTEMS if system.cell_in}
    # A system with sections for kinds of subject has a case for each kind.
    for system in SYSTEMS:
        kinds = {k for s in system.sections for k in _kinds(s)}
        assert kinds <= {o.kind for o in OPENING.values() if o.system == system.id}, system.id
    assert {OPENING[c].system for c in VERB} == {
        system.id for system in SYSTEMS if any(s.verbs for s in system.sections)
    }
    assert set(SHOWS) == {system.window(s.id) for system in SYSTEMS for s in system.sections}
    # A system with sections a link asks for has a link for each kind of its subject.
    for system in SYSTEMS:
        kinds = {k for s in system.sections if s.on_link for k in _kinds(s)}
        if kinds:
            linked = {OPENING[c].kind for c in LINK if OPENING[c].system == system.id}
            assert linked and kinds <= linked, system.id


@pytest.mark.e2e
@pytest.mark.parametrize("case", CASES)
def test_a_system_opens_its_main_window_and_each_section_opened_from_windows_shows_its_part(
    page: Page, url: str, case: str
):
    """Opened, its main window shows with the one section it is opened for, and every
    other section of its subject's kind is a window closed until asked for; then each,
    opened from ⊞ Windows, shows its part of the subject, in the page's own dark controls
    rather than the browser's."""
    _opened(page, url, case)
    system, sections = _sections(case)
    if case in WITH:
        page.wait_for_function(
            "(id) => window.apothecaryPanels.isShown(id)",
            arg=system.window(WITH[case]),
            timeout=RING_MS,
        )
    for section in sections:
        state = windows.state(page, system.window(section.id))
        opened = section.id == WITH.get(case)
        assert state is not None and state["open"] is opened, (section.id, state)
        assert state["group"] == system.group, section.id
    # A section for another kind of subject is no window of this one.
    for section in system.sections:
        if section not in sections:
            assert windows.state(page, system.window(section.id)) is None, section.id

    for section in sections:
        window = system.window(section.id)
        windows.from_the_windows_menu(page, window)
        expect(windows.panel(page, window), window).to_be_visible(timeout=RING_MS)
        expect(windows.panel(page, window).locator(SHOWS[window]).first, window).to_be_visible(
            timeout=RING_MS
        )
        assert windows.light_controls(page, window) == [], window


@pytest.mark.e2e
@pytest.mark.parametrize("case", CASES)
def test_a_systems_view_lays_out_every_window_of_it(page: Page, url: str, case: str):
    _opened(page, url, case)
    system, sections = _sections(case)
    rings.on_world(page, *VIEW_AT.get(system.id, ("Panels", "Windows")), system.cell)
    expect(page.locator("#status")).to_contain_text(f"The {system.title} view")
    for window in [system.main, *(system.window(s.id) for s in sections)]:
        assert windows.state(page, window)["open"] is True, window
    expect(page.locator(windows.WORLD_HEADER)).to_be_hidden()


@pytest.mark.e2e
@pytest.mark.parametrize("case", CASES)
def test_a_reload_keeps_a_lasting_systems_sections_and_forgets_a_passing_ones(
    page: Page, url: str, case: str
):
    _opened(page, url, case)
    system, sections = _sections(case)
    # A section no link asks for: an address that keeps the subject (a board's Machine,
    # ?machine=) is a link a reload follows, and opens what a link asks for.
    # Nor the one it opens with, which opens again with the subject.
    first = system.window(
        next((s for s in sections if not s.on_link and s.id != WITH.get(case)), sections[0]).id
    )
    windows.from_the_windows_menu(page, first)
    windows.remembered(page)
    page.reload()
    _loaded(page)
    state = windows.state(page, first)
    if system.transient:
        # Not remembered: what was open of it is not, whatever the address asks for.
        assert state is None or state["open"] is False
    else:
        # Open again, and showing its part of the subject, not an empty window.
        assert state["open"] is True
        expect(windows.panel(page, first).locator(SHOWS[first]).first).to_be_visible(
            timeout=RING_MS
        )


@pytest.mark.e2e
@pytest.mark.parametrize("case", [c for c in CASES if c in VERB])
def test_a_verb_on_the_ring_opens_the_section_it_acts_on(page: Page, url: str, case: str):
    _opened(page, url, case)
    row, labels, window = VERB[case]
    assert windows.state(page, window)["open"] is False
    if row:
        rings.on_row(page, row, *labels)
    else:
        rings.on_world(page, *labels)
    page.wait_for_function(
        "(id) => window.apothecaryPanels.isOpen(id)", arg=window, timeout=RING_MS
    )


@pytest.mark.e2e
@pytest.mark.parametrize("system", [s.id for s in SYSTEMS if s.transient])
def test_a_view_asked_for_without_its_subject_says_how_to_open_it(
    page: Page, url: str, system: str
):
    """A system whose subject is open only while it is (a board's Machine): its view,
    asked for with none open, lays nothing out and says how to open one."""
    page.goto(f"{url}/viewer/sites/garage")
    _loaded(page)
    s = by_id(system)
    before = windows.state(page, "site")
    rings.on_world(page, "Panels", "Windows", s.cell)
    expect(page.locator("#status")).to_contain_text(f"open {s.title} first ({s.opened_by})")
    assert windows.state(page, "site") == before


@pytest.mark.e2e
@pytest.mark.parametrize("case", list(LINK))
def test_a_link_to_a_subject_opens_what_it_asks_for(page: Page, url: str, case: str):
    """A link is a request: the subject's sections the registry names for a link open,
    the first in front showing its part, and no other."""
    page.goto(f"{url}{LINK[case]}")
    _loaded(page)
    linked = _linked(page, case)
    assert linked, case
    expect(windows.panel(page, linked[0]).locator(SHOWS[linked[0]]).first).to_be_visible(
        timeout=RING_MS
    )
    system, sections = _sections(case)
    for section in sections:
        window = system.window(section.id)
        if section.id == WITH.get(case):
            # Open with the subject, behind what the link asked for.
            page.wait_for_function(
                "(id) => window.apothecaryPanels.isOpen(id)", arg=window, timeout=RING_MS
            )
        elif window not in linked:
            assert windows.state(page, window)["open"] is False, window


@pytest.mark.e2e
@pytest.mark.parametrize("case", list(EMPTY))
def test_sections_with_nothing_to_show_are_minimised_until_they_have(
    page: Page, url: str, case: str
):
    """Laid out by its view with its subject gone, every section says it is empty and
    its stack is minimised; the subject back, they have their height again."""
    where, emptied = EMPTY[case]
    page.goto(f"{url}{where}")
    _loaded(page)
    system, sections = _sections(case)
    rings.on_world(page, *VIEW_AT.get(system.id, ("Panels", "Windows")), system.cell)
    emptied(page)
    for section in sections:
        state = windows.state(page, system.window(section.id))
        assert state["empty"] and state["minimised"], (section.id, state)
    # Emptied one by one, a stack keeps the window its view put in front.
    assert windows.state(page, system.window(sections[0].id))["shown"] is True
    opening = OPENING[case]
    page.goto(f"{url}{opening.url}")
    _loaded(page)
    first = _linked(page, case)[0]
    assert windows.state(page, first)["minimised"] is False
    expect(windows.panel(page, first).locator(SHOWS[first]).first).to_be_visible(timeout=RING_MS)
