"""The Workspace, as a person goes through it, from each of its doors.

⊞ Windows › Workspace opens it on the site: a row per pinned printer, each
with its hour's button, and its first line naming the next step. printer_1's
hour has no camera yet, so that line offers to add one above it; three added,
each chooses its device in its own row, and a frame set is kept with the next
poll. A frame opens beside the poll it rests on, the budget is set, ‹ garage
goes back to the site, and printer_1's ring (Camera › Workspace) and the canvas
ring (Panels › Site › Workspace) open the same two views.

This module writes two walkthrough pages, `walkthrough/18-the-working-space.md` and
`walkthrough/32-a-quiet-board-and-a-router-s-pins.md`, as the browser suite runs it,
and not the quicker `apothecary test run`.

Its server is the module's own: the simulated Ender printing, its progress held
still so the pictures are the same on every run, identified and pinned to
printer_1's mainboard as the bench's real board is. Its browser has three fake
cameras, as the bench plan has the Ender's three: the bed, the head, the room.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta

import httpx
import pytest
import windows
from boards import BOARD, PRINTER
from browsers import launch
from doc_capture import MOMENT, TEMPERATURE, moments
from garage import open_garage, said, status
from playwright.sync_api import expect
from rings import on_row, on_world

CAMERAS = 3
HELD = "0.42"  # the simulated print held at 42 %, so what it shows is the same each run
WINDOW = ".working-space"
FRAMES_MS = 30000  # a newly chosen camera's first frame waits for a poll, ten seconds apart
KEEP_APART_MS = 10000  # widgets/working_space.js: no two frame sets closer together than this
REFRESH_MS = 5000  # widgets/working_space.js: the document asked for again

# What changes on every run whatever the page does: the moments, how many observations
# the hour holds, the frames (the fake camera's moving picture), the heaters' lines
# and dots (where each poll fell in the hour), a temperature to its tenth, and how
# much the kept frames take; in a poll's lines, a temperature beside its target.
CHANGING = (
    *moments(WINDOW, "#status"),
    f"{WINDOW} .ws-said",
    f"{WINDOW} .ws-frames",
    f"{WINDOW} .ws-frame-large",
    f"{WINDOW} .ws-chart path",
    f"{WINDOW} .ws-chart circle",
    (WINDOW, r"\d+(?:\.\d)? °C"),
    (f"{WINDOW} pre", TEMPERATURE),
    (f"{WINDOW} .ws-budget", r"\d+ frames? kept, \d+(?:\.\d)? [kMG]B"),
)


def _words(text: str) -> str:
    """A status line as the page keeps it: its moments left out, as its pictures blank them."""
    return re.sub(MOMENT, "…", text)


@pytest.fixture(scope="module")
def url(base_url, start_server):
    """This module's own server: the simulated printer printing, held at 42 %, identified
    and pinned to printer_1's mainboard. ``base_url`` is asked for only so that with no
    server to run against this is skipped, as every browser test is."""
    url = start_server(
        {"APOTHECARY_SIMULATED_PRINTER": "printing", "APOTHECARY_SIMULATED_PROGRESS": HELD}
    )
    with httpx.Client(base_url=url, timeout=15.0) as http:
        http.post("/firmware/devices/identify", json={"port": PRINTER}).raise_for_status()
        http.put(
            f"/sites/garage/nodes/{BOARD}/device", json={"identity": PRINTER}
        ).raise_for_status()
    return url


@pytest.fixture(scope="module")
def _three_camera_browser(browser_type):
    browser = launch(
        browser_type,
        args=[
            "--use-fake-ui-for-media-stream",
            f"--use-fake-device-for-media-stream=device-count={CAMERAS}",
        ],
    )
    yield browser
    browser.close()


@pytest.fixture
def page(_three_camera_browser, url):
    """A page of the three-camera browser on this module's server, the camera allowed."""
    context = _three_camera_browser.new_context(
        viewport={"width": 1280, "height": 900}, base_url=url
    )
    context.grant_permissions(["camera"], origin=url)
    yield context.new_page()
    context.close()


@pytest.mark.e2e
def test_the_working_space_from_each_of_its_doors(page, url, walkthrough):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    story = walkthrough(
        ordinal="18",
        slug="the-working-space",
        title="The workspace",
        intro=(
            "The Workspace shows a site as its evidence has it, and a printer's hour in it: "
            "its state, its heaters, a frame from each camera that looks at it, kept with its "
            "polls, and what each value rests on. Three doors open the window: ⊞ Windows, a "
            "printer's ring and the canvas ring. Whichever opens it, its first line names the "
            "next step and carries the button that takes it. Every step uses the page's own "
            "controls."
        ),
        runtime=(
            "It drives a real browser against a real server of its own. The printer is "
            "the simulated one, printing with its progress held at 42 %. It is pinned "
            "to printer_1's board as the bench's real board is. The browser's three "
            "cameras are Chromium's fake ones, each playing its moving test picture. It "
            "needs no network, opens no serial port, and refuses both."
        ),
        does_not_show=[
            "**A real camera or a real printer.** The bench's three cameras, at the bed, "
            "the head and the room, and where each stands are the working-space plan's "
            "slice 1 (governance/qm/project/plans/working-space-view-2026-10-30.md). The frames here are "
            "the fake cameras' test picture, blanked because it moves.",
            "**A print going by.** The progress is held still, so the frames kept at "
            "every 5 % of a job and at each change of its state are not shown. This page "
            "keeps a set when a camera is newly chosen and when asked.",
            "**What changes on every run.** The moments, how many observations the hour "
            "holds, where each poll fell in it, a temperature to its tenth and how much "
            "the frames take are blanked in the pictures and left out of the words.",
            "**Looking back past the hour.** The window shows the last hour. An earlier "
            "one is `apothecary evidence changed --since` and the evidence document's "
            "`at` and `since` (docs/working-space.md).",
        ],
        page=page,
        browser_suite_only=True,
    )
    window = page.locator(WINDOW)
    lead = window.locator(".ws-next")
    said_first = lead.locator("span").first  # its words, without its buttons
    open_garage(page, url)

    # 1. ⊞ Windows › Workspace: the site, a row per pinned printer.
    windows.from_the_windows_menu(page, "working")
    expect(lead).to_contain_text("Choose a machine to see its hour")
    printer = window.locator(".ws-printer[data-printer='printer_1']")
    expect(printer).to_contain_text("printing", timeout=FRAMES_MS)
    expect(printer).to_contain_text("answering now")
    expect(printer).to_contain_text("no camera")
    # Maximised, as a double-click on its tab does: every step after is the window's own.
    windows.tab(page, "working").dblclick()
    story.shows(
        "⊞ Windows › Workspace opens it on the site",
        "Choose Workspace under Site in the header's ⊞ Windows. The window opens on the "
        "garage, maximised here by a double-click on its tab. Its first line names the "
        "next step: choose a printer. printer_1's row says what it is doing, that it is "
        "answering now and that no camera looks at it. Its button opens its hour. Under "
        "it is every subject the log speaks of, named in plain words, each value with "
        "how it is known and when.",
        shown=said_first.inner_text(),
        blank=CHANGING,
    )

    # 2. printer_1's hour: its state and heaters, and no camera yet.
    printer.get_by_role("button", name="printer_1's hour ›").click()
    said(page, "printer_1's hour in the Workspace: No camera looks at printer_1 yet")
    expect(window.locator(".ws-title")).to_have_text("garage › printer_1")
    expect(window.locator("rect.ws-state.ws-printing")).to_have_count(1)
    expect(window.locator("path.ws-hotend")).to_have_count(1)
    add = lead.get_by_role("button", name="Add a camera above printer_1")
    expect(add).to_be_visible()
    story.shows(
        "printer_1's hour ›: its state, its heaters, and no camera yet",
        "Press its row's button. The window shows printer_1's last hour. The strip is its "
        "state, printing all along, and the lines are its hotend and bed, with a dot at "
        "each poll and a key under them. ‹ garage goes back. No camera looks at "
        "printer_1, so the first line offers to add one above it.",
        shown=_words(status(page).inner_text()),
        blank=CHANGING,
    )

    # 3. Three cameras added above it, each a row asking for its device.
    add.click()
    said(page, "above printer_1, looking straight down: choose its device in its row")
    rows = window.locator(".ws-camera-row")
    expect(rows).to_have_count(1)
    for more in range(2, CAMERAS + 1):
        lead.get_by_role("button", name="Add another camera").click()
        expect(rows).to_have_count(more)
    names = rows.evaluate_all("(rows) => rows.map((r) => r.dataset.camera)")
    expect(lead).to_contain_text(f"{', '.join(names)} have no device in this browser")
    for name in names:
        expect(window.locator(f".ws-choose[data-camera='{name}']")).to_be_visible()
    # Each stands beside the last, clear of it: the layout stays valid.
    expect(page.locator("#validity-indicator")).to_have_text("Layout valid")
    story.shows(
        "Add a camera above printer_1, and two more",
        f"The first line's button stands {names[0]} above printer_1, looking straight "
        "down. Add another camera stands two more, each a step beside the last, so none "
        "overlaps another and the header still says the layout is valid. Each camera is "
        "a row that says it has no device in this browser yet, with a box to choose one. "
        "On the bench, each would then be moved with its own ring's Move to where it "
        "looks: the bed, the head, the room.",
        shown=said_first.inner_text(),
        blank=CHANGING,
    )

    # 4. Each camera's device chosen in its row; a frame set kept with the next poll.
    for i, name in enumerate(names):
        window.locator(f".ws-choose[data-camera='{name}']").select_option(index=i + 1)
        said(page, f"{name} is ")
    expect(lead).to_contain_text(f"Frames from {', '.join(names)} are kept")
    for name in names:
        expect(
            window.locator(f".ws-camera-row[data-camera='{name}'] .ws-frame").first
        ).to_be_visible(timeout=FRAMES_MS)
        expect(
            window.locator(f".ws-camera-row[data-camera='{name}'] .ws-device.ws-ok")
        ).to_be_visible()
    expect(window.locator(".ws-budget")).to_contain_text(re.compile(r"\d+ frames kept"))
    story.shows(
        "Each camera's device, chosen in its row, keeps a frame with the next poll",
        "Choose one of this browser's three cameras in each row's box, and the row names "
        "it. A camera newly this browser's has a frame kept with the next poll, at least "
        "ten seconds apart, laid where it fell in the hour. The line under the rows counts "
        "the frames against their budget. The first line says when frames are kept, and "
        "offers Keep a set now.",
        shown=said_first.inner_text(),
        blank=CHANGING,
    )

    # 5. Keep a set now: a frame from each camera, with one poll.
    lead.get_by_role("button", name="Keep a set now").click()
    said(page, f"a frame from {', '.join(names)} kept with the poll at")
    kept = page.request.get(f"{url}/sites/garage/evidence").json()["frames"]
    newest = sorted(kept, key=lambda f: f["at"])[-CAMERAS:]
    assert {f["camera"] for f in newest} == set(names)
    assert len({f["poll"] for f in newest}) == 1  # one set, one poll
    story.says(
        "Keep a set now keeps one from every camera, with one poll",
        "Press the first line's Keep a set now. A frame from each camera is kept, all "
        "three with the same poll, and the status line names the next step.",
        shown=_words(status(page).inner_text()),
    )

    # 6. A frame opens beside the poll it rests on.
    window.locator(f".ws-camera-row[data-camera='{names[0]}'] .ws-frame").last.click()
    opened = window.locator(".ws-evidence")
    expect(opened.locator("img.ws-frame-large")).to_be_visible()
    link = opened.get_by_role("link", name="the poll it rests on")
    expect(link).to_have_css("color", "rgb(74, 158, 255)")  # the page's link blue
    link.click()
    expect(opened.locator("pre")).to_contain_text("ok T:")
    expect(opened.locator("pre")).to_contain_text("SD printing byte")
    story.shows(
        "A frame opens under the timeline, and the poll it rests on",
        f"Choose a frame of {names[0]}'s row. It opens large under the timeline, with "
        "a link to the poll it was kept with. The link shows that poll: every line the "
        "printer sent, its temperatures and its place in the print. A dot on a line, or "
        "a row of the table, opens its poll the same way, and × closes it.",
        shown=_words(status(page).inner_text()),
        blank=CHANGING,
    )

    # 7. The frames' budget, set in the window.
    window.locator(".ws-close").click()
    expect(opened).to_be_empty()
    window.locator(".ws-gb").fill("1")
    window.get_by_role("button", name="Set", exact=True).click()
    said(page, "printer_1's frames now live under 1 GB")
    expect(window.locator(".ws-budget")).to_contain_text("of a 1.0 GB budget")
    story.says(
        "Budget, set under the camera rows",
        "Under the camera rows, a line says how much printer_1's kept frames take of "
        "their budget, 5 GB until set. Past it, the oldest are forgotten first as the next "
        "are kept. Type 1 in its box and press Set. The line says 1.0 GB.",
        shown=_words(status(page).inner_text()),
    )

    # 8. ‹ garage: the site again, printer_1 with its cameras.
    window.get_by_role("button", name="‹ garage").click()
    said(page, "the Workspace of garage: Choose a machine")
    expect(printer).to_contain_text(f"{CAMERAS} cameras")
    expect(window.locator(".ws-subject", has_text="printer_1 › bed heater")).to_be_visible()
    story.shows(
        "‹ garage goes back to the site",
        "Press ‹ garage for the site again. printer_1's row now says it has three "
        "cameras. The subjects are named in plain words, such as printer_1 › bed heater "
        "and printer_1 › x min endstop, with each id in its row's title.",
        shown=_words(status(page).inner_text()),
        blank=CHANGING,
    )

    # 9. The other doors: printer_1's ring, and the canvas ring.
    windows.tab(page, "working").dblclick()
    on_row(page, "printer_1", "Camera", "Workspace")
    # The status line says the next step as it stood when the window opened, which is
    # the wait for the first poll when that poll has not come yet. The first line follows.
    said(page, "printer_1's hour in the Workspace: ")
    expect(lead).to_contain_text(f"Frames from {', '.join(names)} are kept", timeout=FRAMES_MS)
    expect(window.locator(".ws-title")).to_have_text("garage › printer_1")
    hour = _words(status(page).inner_text())
    on_world(page, "Panels", "Site", "Workspace")
    said(page, "the Workspace of garage: Choose a machine")
    expect(window.locator(".ws-title")).to_have_text("garage")
    story.says(
        "Camera › Workspace on printer_1's ring, and Panels › Site › Workspace",
        "A double-click on its tab puts the window back in its place. Camera › Workspace "
        "on printer_1's ring opens the same hour, its cameras still this browser's. "
        "Panels › Site › Workspace on the canvas ring opens the site. Whichever door "
        "opened the window, the status line says its next step.",
        shown=f"{hour}\n{_words(status(page).inner_text())}",
    )
    assert errors == []


def _on_printer_1(page, url) -> None:
    """The garage, and printer_1's hour opened from its ring."""
    open_garage(page, url)
    on_row(page, "printer_1", "Camera", "Workspace")
    expect(page.locator(f"{WINDOW} .ws-title")).to_have_text("garage › printer_1")


def _settled(page) -> None:
    """Whatever a timer has started is asked for before /health is."""
    with page.expect_request("**/health"):
        page.evaluate("() => fetch('/health')")


def _refreshes(page, path: str) -> list:
    """The requests for ``path`` over one REFRESH_MS, the clock paused and then moved
    on by hand: one for each timer the window holds, each firing once."""
    page.clock.pause_at(page.evaluate("Date.now()") + 1000)
    _settled(page)
    asked = []
    page.on("request", lambda r: asked.append(r.url) if r.url.endswith(path) else None)
    page.clock.fast_forward(REFRESH_MS)
    _settled(page)
    return asked


@pytest.mark.e2e
def test_closed_it_keeps_no_frame_whoever_polls_the_printer(page, url):
    """Closed by its tab's ✕, the window turns on no camera: a poll of printer_1 that
    another window asked for -- its Machine's, say -- keeps no frame set."""
    with httpx.Client(base_url=url, timeout=15.0) as http:
        if not http.get("/sites/garage/evidence/printers/printer_1").json()["cameras"]:
            http.post("/sites/garage/cameras", json={"host": "printer_1"}).raise_for_status()
    page.clock.install()
    _on_printer_1(page, url)
    window = page.locator(WINDOW)
    window.locator(".ws-choose").first.select_option(index=1)
    said(page, "kept with the poll at", timeout=FRAMES_MS)
    page.evaluate(
        """() => {
            const verbs = window.apothecaryPictureVerbs, frameOf = verbs.frameOf;
            window.framesAsked = [];
            verbs.frameOf = (name) => { window.framesAsked.push(name); return frameOf(name); };
        }"""
    )
    windows.close(page, "working")
    expect(window).to_have_count(0)
    page.clock.pause_at(page.evaluate("Date.now()") + 1000)
    page.clock.fast_forward(KEEP_APART_MS)  # past what would hold a set back
    # A poll of printer_1's port, its state changed, as boards.js sends every poll.
    page.evaluate(
        """(port) => window.dispatchEvent(new CustomEvent("apothecary:board", { detail: {
            port, what: "status", status: { state: "paused", poll: "another-windows-poll",
            polled_at: new Date().toISOString(), sd_progress: 0.5 } } }))""",
        PRINTER,
    )
    assert page.evaluate("() => window.framesAsked") == []


def _poll(page, poll: str, stage: str) -> None:
    """A poll of printer_1's port as boards.js sends it, the job at ``stage``."""
    page.evaluate(
        """([port, poll, stage]) => window.dispatchEvent(new CustomEvent("apothecary:board", {
            detail: { port, what: "status", status: { state: "printing", poll,
            polled_at: new Date().toISOString(), sd_progress: 0.42, job: { stage } } } }))""",
        [PRINTER, poll, stage],
    )


@pytest.mark.e2e
def test_each_park_for_the_camera_has_one_frame_however_close_to_the_last(page, url):
    """A poll that finds the head parked for the camera (the job's stage ``parked``) has a
    frame kept with it, inside the time that holds every other frame set back. A park has
    one frame, and the next park has its own."""
    with httpx.Client(base_url=url, timeout=15.0) as http:
        if not http.get("/sites/garage/evidence/printers/printer_1").json()["cameras"]:
            http.post("/sites/garage/cameras", json={"host": "printer_1"}).raise_for_status()
    page.clock.install()
    _on_printer_1(page, url)
    page.locator(f"{WINDOW} .ws-choose").first.select_option(index=1)
    said(page, "kept with the poll at", timeout=FRAMES_MS)
    # The clock stands still from here: no poll but this test's, and no time passes, so
    # every poll below is closer to the last frame set than KEEP_APART_MS.
    page.clock.pause_at(page.evaluate("Date.now()") + 1000)
    _settled(page)
    # A frame is counted and stood in for: the camera's own waits on the clock.
    page.evaluate(
        """() => {
            window.framesAsked = 0;
            window.apothecaryPictureVerbs.frameOf = async () => {
                window.framesAsked += 1;
                return new Blob(["a frame"], { type: "image/jpeg" });
            };
        }"""
    )
    posted = []
    page.on("request", lambda r: posted.append(r.url) if "/photos/pictures?" in r.url else None)
    asked = "() => window.framesAsked"

    def with_the_poll(poll: str):
        return page.expect_response(
            lambda r: "/photos/pictures?" in r.url and f"poll={poll}" in r.url
        )

    _poll(page, "printing-1", "printing")
    assert page.evaluate(asked) == 0, "a poll this close to the last set keeps no frame"
    with with_the_poll("park-1"):
        _poll(page, "park-1", "parked")
    assert page.evaluate(asked) == 1
    _settled(page)
    _poll(page, "park-1-still", "parked")
    assert page.evaluate(asked) == 1, "a park has one frame, however many polls find it"
    _poll(page, "printing-2", "printing")
    assert page.evaluate(asked) == 1
    with with_the_poll("park-2"):
        _poll(page, "park-2", "parked")
    assert page.evaluate(asked) == 2
    assert [re.search(r"poll=([^&]+)", u).group(1) for u in posted] == ["park-1", "park-2"]


FRAMES = "() => window.apothecaryPictures.frames()"


@pytest.mark.e2e
def test_the_hour_s_frames_stand_in_the_world_and_the_scrubber_chooses_among_them(page, url):
    """A frame kept with a poll is drawn in the world while the Workspace shows its
    printer: laid where its camera looked, in its cone from where the camera stood then.
    The scrubber under the camera rows holds the hour's frame sets, the newest at its
    right end. Dragged back, an older set stands in the world and its thumbnail is
    marked. The cone is its own layer, and closing the window takes the frames away."""
    with httpx.Client(base_url=url, timeout=15.0) as http:
        if not http.get("/sites/garage/evidence/printers/printer_1").json()["cameras"]:
            http.post("/sites/garage/cameras", json={"host": "printer_1"}).raise_for_status()
        names = [
            c["name"]
            for c in http.get("/sites/garage/evidence/printers/printer_1").json()["cameras"]
        ]
        name = names[0]
        stood = http.get(f"/sites/garage/cameras/{name}").json()
    _on_printer_1(page, url)
    window = page.locator(WINDOW)
    # Each camera that looks at it is one of this browser's, chosen now if it is not yet:
    # Keep a set now is offered once every one is.
    expect(window.locator(".ws-keep, .ws-choose").first).to_be_visible(timeout=FRAMES_MS)
    for i, each in enumerate(names):
        choose = window.locator(f".ws-choose[data-camera='{each}']")
        if choose.count():
            choose.select_option(index=i + 1)
            said(page, f"{each} is ")
    expect(window.locator(".ws-keep")).to_be_visible(timeout=FRAMES_MS)
    scrub = window.locator(".ws-scrub")
    expect(scrub).to_be_visible(timeout=FRAMES_MS)
    before = int(scrub.get_attribute("max"))
    # Another set, with the next poll.
    with page.expect_response(lambda r: "/firmware/printers/status" in r.url, timeout=FRAMES_MS):
        pass
    window.locator(".ws-keep").click()
    expect(scrub).to_have_attribute("max", str(before + 1), timeout=FRAMES_MS)
    last = before + 1
    expect(scrub).to_have_value(str(last))  # the newest, followed

    # The camera's frames, oldest first, as its row holds them.
    ids = window.locator(f".ws-camera-row[data-camera='{name}'] .ws-frame").evaluate_all(
        "(fs) => fs.map((f) => f.dataset.frame)"
    )

    def of_the_camera() -> dict:
        (frame,) = [f for f in page.evaluate(FRAMES) if f["camera"] == name]
        return frame

    drawn = of_the_camera()
    assert drawn["id"] == ids[-1]
    assert drawn["lens"] == pytest.approx(stood["position"])
    assert drawn["lands"] == pytest.approx(stood["lands"]["point"])
    assert drawn["visible"] and drawn["drawn"] == {"picture": True, "cone": True}
    marked = window.locator(f".ws-camera-row[data-camera='{name}'] .ws-frame.ws-in-world")
    expect(marked).to_have_count(1)
    expect(marked).to_have_attribute("data-frame", drawn["id"])
    expect(window.locator(".ws-scrub-at")).to_contain_text(f"{last + 1} of {last + 1} · the newest")

    # Dragged back one: the set before it, where the camera stood then, though it has moved.
    with httpx.Client(base_url=url, timeout=15.0) as http:
        away = [stood["position"][0], stood["position"][1], stood["position"][2] + 120.0]
        http.put(f"/sites/garage/cameras/{name}/pose", json={"position": away}).raise_for_status()
    page.evaluate("() => window.apothecaryPictures.refresh()")
    page.wait_for_function(
        "([n, z]) => (window.apothecaryPictures.camera(n) || {}).position?.[2] === z",
        arg=[name, away[2]],
    )
    scrub.fill(str(last - 1))
    said(page, f"in the world, {last} of {last + 1}")
    older = of_the_camera()
    assert older["id"] == ids[-2]
    assert older["lens"] == pytest.approx(stood["position"])
    expect(marked).to_have_attribute("data-frame", older["id"])
    expect(window.locator(".ws-scrub-at")).to_contain_text(f"{last} of {last + 1}")
    expect(window.locator(".ws-scrub-at")).not_to_contain_text("the newest")

    # The slider's place is in the world's history: Ctrl+Z puts it back at the newest,
    # and Ctrl+Shift+Z at the older set again.
    page.locator("#viewer-canvas").focus()
    page.keyboard.press("Control+z")
    said(page, "Undid: printer_1's frames of")
    expect(scrub).to_have_value(str(last))
    assert of_the_camera()["id"] == ids[-1]
    page.keyboard.press("Control+Shift+z")
    said(page, "Redid: printer_1's frames of")
    expect(scrub).to_have_value(str(last - 1))
    assert of_the_camera()["id"] == ids[-2]

    # The printer's ring steps the slider: Camera › Frame after, the newest again.
    on_row(page, "printer_1", "Camera", "Frame after")
    said(page, f"in the world, {last + 1} of {last + 1}: the newest")
    expect(scrub).to_have_value(str(last))
    assert of_the_camera()["id"] == ids[-1]
    on_row(page, "printer_1", "Camera", "Frame before")
    said(page, f"in the world, {last} of {last + 1}")
    assert of_the_camera()["id"] == ids[-2]

    # Its cone and its picture are the pictures' layers.
    page.evaluate("() => window.fractalViewer.pickScope.setShown('picture-cones', false)")
    assert of_the_camera()["drawn"] == {"picture": True, "cone": False}
    page.evaluate("() => window.fractalViewer.pickScope.setShown('pictures', false)")
    assert of_the_camera()["visible"] is False
    page.evaluate("() => window.fractalViewer.pickScope.reset()")
    assert of_the_camera()["drawn"] == {"picture": True, "cone": True}

    windows.close(page, "working")
    expect(window).to_have_count(0)
    assert page.evaluate(FRAMES) == []
    with httpx.Client(base_url=url, timeout=15.0) as http:
        http.put(
            f"/sites/garage/cameras/{name}/pose", json={"position": stood["position"]}
        ).raise_for_status()


# Whether printer_1's bed reading is drawn: the relief its marks lay over its bed.
RELIEF = """() => {
    let shown = null;
    window.fractalViewer.marks['printer_1'].marks.group.traverse((o) => {
        if (o.userData.layer === 'bed-mesh' && o.children.length) shown = o.visible;
    });
    return shown;
}"""
# A reading laid on printer_1's marks, as a bed reading shown in its Machine is.
A_READING = """() => window.fractalViewer.marks['printer_1'].marks.setMesh({
    id: 'a-reading', machine: 'printer', mesh: [[0, 0.05, 0.1], [0.05, 0.1, 0.15], [0.1, 0.15, 0.2]],
})"""
# printer_1's board's badge in the world: whether it is held out of the world.
BADGE_HIDDEN = """() => {
    const badge = document.querySelector(".world-badge[data-group='Machine'][data-path='printer_1']");
    return badge ? badge.hidden : null;
}"""


def _layers_row(page, layer: str):
    """A row's Shown tick in the Layers window."""
    return page.locator(
        f".panel[data-panel='layers'] input[data-layer='{layer}'][data-kind='shown']"
    )


@pytest.mark.e2e
def test_printer_1_s_bed_mesh_badge_and_job_frames_each_have_a_row_of_their_own(page, url):
    """Layers lists printer_1 under Machine buttons and Bed mesh, and its job frames under
    Pictures. Its bed mesh's row hides its relief alone, and the Bed mesh row hidden and
    shown again leaves that tick as it was. Its buttons' row holds its board's badge out
    of the world. Its job frames' row hides the frames the Workspace stands in the world,
    their cones with them."""
    with httpx.Client(base_url=url, timeout=15.0) as http:
        if not http.get("/sites/garage/evidence/printers/printer_1").json()["cameras"]:
            http.post("/sites/garage/cameras", json={"host": "printer_1"}).raise_for_status()
        names = [
            c["name"]
            for c in http.get("/sites/garage/evidence/printers/printer_1").json()["cameras"]
        ]
    _on_printer_1(page, url)
    window = page.locator(WINDOW)
    expect(window.locator(".ws-keep, .ws-choose").first).to_be_visible(timeout=FRAMES_MS)
    for i, each in enumerate(names):
        choose = window.locator(f".ws-choose[data-camera='{each}']")
        if choose.count():
            choose.select_option(index=i + 1)
            said(page, f"{each} is ")
    page.wait_for_function("() => window.apothecaryPictures.frames().length > 0", timeout=FRAMES_MS)
    assert {f["machine"] for f in page.evaluate(FRAMES)} == {"printer_1"}
    assert all(f["visible"] for f in page.evaluate(FRAMES))
    page.wait_for_function(
        "() => !!window.fractalViewer.marks['printer_1']?.marks", timeout=FRAMES_MS
    )
    page.evaluate(A_READING)
    assert page.evaluate(RELIEF) is True
    page.wait_for_function(f"() => ({BADGE_HIDDEN})() === false", timeout=FRAMES_MS)

    windows.from_the_windows_menu(page, "layers")
    listed = page.locator(".panel[data-panel='layers'] tr.layers-finer[data-row]").evaluate_all(
        "(rows) => rows.map((r) => r.dataset.row)"
    )
    for row in (
        "machine-buttons:printer_1",
        "bed-mesh:printer_1",
        "pictures:frames:printer_1",
        f"pictures:{names[0]}",
        f"picture-cones:{names[0]}",
        f"video:{names[0]}",
    ):
        assert row in listed, (row, listed)

    # printer_1's bed mesh: hidden alone, and kept hidden through its layer's tick.
    _layers_row(page, "bed-mesh:printer_1").uncheck()
    said(page, "Bed mesh › printer_1: hidden")
    assert page.evaluate(RELIEF) is False
    _layers_row(page, "bed-mesh").uncheck()
    _layers_row(page, "bed-mesh").check()
    expect(_layers_row(page, "bed-mesh:printer_1")).not_to_be_checked()
    assert page.evaluate(RELIEF) is False
    _layers_row(page, "bed-mesh:printer_1").check()
    assert page.evaluate(RELIEF) is True

    # Its badge: held out of the world by its row.
    _layers_row(page, "machine-buttons:printer_1").uncheck()
    page.wait_for_function(f"() => ({BADGE_HIDDEN})() === true", timeout=10000)
    _layers_row(page, "machine-buttons:printer_1").check()
    page.wait_for_function(f"() => ({BADGE_HIDDEN})() === false", timeout=10000)

    # Its job frames: hidden whole, cones too, and back.
    _layers_row(page, "pictures:frames:printer_1").uncheck()
    said(page, "Pictures › printer_1's job frames: hidden")
    assert not any(f["visible"] for f in page.evaluate(FRAMES))
    _layers_row(page, "pictures:frames:printer_1").check()
    assert all(
        f["visible"] and f["drawn"]["picture"] and f["drawn"]["cone"] for f in page.evaluate(FRAMES)
    )
    page.evaluate("() => window.fractalViewer.pickScope.reset()")
    windows.close(page, "working")


@pytest.mark.e2e
def test_before_its_first_read_it_says_it_is_reading_not_that_none_is_pinned(page, url):
    """Opened on the site, the window says it is reading the site's machines until it
    has read them, and never that no machine is pinned: printer_1 is pinned here. The
    site's machines are held back until the first line has been looked at."""
    open_garage(page, url)
    held: list = []
    machines = re.compile(r"/sites/garage/evidence/printers$")
    page.route(machines, lambda route: held.append(route))
    windows.from_the_windows_menu(page, "working")
    lead = page.locator(f"{WINDOW} .ws-next")
    expect(lead).to_have_text("Reading the machines pinned in garage…")
    while held:
        held.pop().continue_()
    page.unroute(machines)
    expect(lead).to_contain_text("Choose a machine to see its hour")
    expect(page.locator(f"{WINDOW} .ws-printer[data-printer='printer_1']")).to_be_visible()


@pytest.mark.e2e
def test_opened_again_from_the_windows_menu_it_is_the_site_and_read_again(page, url):
    """⊞ Windows › Workspace, after the window was closed on printer_1, opens it on
    the site, as it does the first time, and the site is read again on its timer."""
    page.clock.install()
    _on_printer_1(page, url)
    windows.close(page, "working")
    windows.from_the_windows_menu(page, "working")
    window = page.locator(WINDOW)
    expect(window.locator(".ws-title")).to_have_text("garage")
    expect(window.locator(".ws-next")).to_contain_text("Choose a machine to see its hour")
    assert len(_refreshes(page, "/sites/garage/evidence/printers")) == 1


@pytest.mark.e2e
def test_two_opens_at_once_leave_one_timer(page, url):
    """Two doors pressed at once -- a printer's hour, then the site -- leave the later:
    the site, read again once a REFRESH_MS, not once for each."""
    page.clock.install()
    open_garage(page, url)
    windows.from_the_windows_menu(page, "working")
    window = page.locator(WINDOW)
    expect(window.locator(".ws-title")).to_have_text("garage")
    page.evaluate(
        """() => { const ws = window.apothecaryWorkingSpace;
                   return Promise.all([ws.open("printer_1"), ws.open(null)]).then(() => null); }"""
    )
    expect(window.locator(".ws-title")).to_have_text("garage")
    assert len(_refreshes(page, "/sites/garage/evidence/printers")) == 1


@pytest.mark.e2e
def test_another_site_loaded_is_the_one_it_shows(page, url):
    """Open on printer_1 when another site is loaded, the window shows that site,
    whether it is in front then or brought in front after."""
    _on_printer_1(page, url)
    page.evaluate("() => window.fractalViewer.loadSite('theatre')")
    windows.show(page, "working")
    expect(page.locator(f"{WINDOW} .ws-title")).to_have_text("theatre")


@pytest.mark.e2e
def test_a_quiet_board_and_a_router_s_pins_as_the_site_reads_them(page, url, walkthrough):
    """Two values as the site's table reads them. A printer whose board has not answered
    lately is last heard, and each of its values last known, at the board's last answer,
    not at the poll that last changed the value. A value that is a list -- a router's
    pins, from its poll's `Pn:` -- reads as its items, and an empty one as none, as the
    Machine's Status card shows them. The simulated printer answers every poll and this
    server has no router, so the site's document is given a printer_1 not heard for ten
    minutes whose state last changed two hours ago, and a router's pins. Walkthrough page
    32 is what it writes."""
    story = walkthrough(
        ordinal="32",
        slug="a-quiet-board-and-a-router-s-pins",
        title="A quiet board, and a router's pins",
        intro=(
            "Two values are read here as the Workspace's table reads them from the site's "
            "evidence. A board that has not answered lately is last heard at its last "
            "answer. Each of its values is last known then, not at the poll that last "
            "changed it, because every answer says a value again. A value that is a list, "
            "such as the pins a router's poll says are on, reads as its items, or none. "
            "[Page 18](18-the-working-space.md) is the window from each of its doors. "
            "[docs/working-space.md](../docs/working-space.md#the-window) is the reference."
        ),
        runtime=(
            "It drives a real browser against a real server of its own, the same as "
            "page 18's. That server has the simulated Ender, printing and answering "
            "every poll, and no router. So the site's document, as the page reads it, "
            "is given what neither can say. In that document, printer_1's board last "
            "answered ten minutes ago and its state last changed two hours ago. "
            "cnc_router's pins are X and Z, then none. What the window makes of that "
            "document is its own. It needs no network and opens no serial port."
        ),
        does_not_show=[
            "**A board going quiet at the bench.** The simulated printer answers every poll. "
            "A board unplugged is the bench's ([governance/qm/project/bench-checklist.md](../governance/qm/project/bench-checklist.md)).",
            "**A switch held.** The pins a real router reports are its switches and its "
            "probe. Section I of [governance/qm/project/bench-checklist.md](../governance/qm/project/bench-checklist.md) "
            "presses each.",
            "**What changes on every run.** The moments and a temperature to its tenth are "
            "blanked in the pictures and left out of the words.",
        ],
        page=page,
        browser_suite_only=True,
    )
    when: dict = {}
    pins: list = ["X", "Z"]

    def given(route):
        doc = route.fetch().json()
        at = datetime.fromisoformat(doc["at"])
        when["changed"] = (at - timedelta(hours=2)).isoformat()
        when["answered"] = (at - timedelta(minutes=10)).isoformat()
        for subject in doc["subjects"]:
            for p in subject["properties"]:
                if subject["subject"] == "garage:printer_1" and p["property"] == "state":
                    p.update(current=False, at=when["changed"], heard_at=when["answered"])
        doc["subjects"].append(
            {
                "subject": "garage:cnc_router",
                "properties": [
                    {
                        "property": "pins",
                        "value": list(pins),
                        "unit": None,
                        "why": None,
                        "confidence": None,
                        "origin": {"kind": "measured", "by": {"name": "router poll: ?, $G"}},
                        "at": doc["at"],
                        "evidence": [],
                        "standing": "one kind",
                        "current": True,
                        "heard_at": doc["at"],
                        "sources": [],
                    }
                ],
            }
        )
        route.fulfill(json=doc)

    # The cameras another test here added are taken away: the page is the same whichever
    # ran before it.
    with httpx.Client(base_url=url, timeout=15.0) as http:
        for camera in http.get("/sites/garage/attached").json()["cameras"]:
            http.delete(f"/sites/garage/cameras/{camera['name']}").raise_for_status()
    page.route(re.compile(r"/sites/garage/evidence(\?.*)?$"), given)
    open_garage(page, url)
    windows.from_the_windows_menu(page, "working")
    windows.tab(page, "working").dblclick()
    window = page.locator(WINDOW)
    printer = window.locator(".ws-printer[data-printer='printer_1']")
    row = window.locator("tr.ws-property", has=page.locator("td", has_text=re.compile("^state$")))
    pins_row = window.locator(
        "tr.ws-property", has=page.locator("td", has_text=re.compile("^pins$"))
    )

    # 1. printer_1 not heard for ten minutes: last heard, and its state last known, at
    #    its board's last answer.
    expect(printer).to_contain_text("last heard")
    hhmm = "async (iso) => (await import('/static/format.js')).clock(iso)"
    answered = page.evaluate(hhmm, when["answered"])
    expect(printer).to_contain_text(f"last heard {answered}")
    expect(printer).to_contain_text("no camera")
    expect(row.locator("td").nth(3)).to_have_text(f"last known {answered}")
    story.shows(
        "printer_1 not heard for ten minutes: last heard, and its state last known, then",
        "Choose ⊞ Windows › Workspace, maximised by a double-click on its tab. printer_1's "
        "board last answered ten minutes ago, and its row says last heard then. Its "
        "state's row says last known at that same moment, not two hours ago when a poll "
        "last changed the state, because each answer says the state again. Its other "
        "rows were heard now.",
        shown=re.sub(
            r"\d+(?:\.\d)? °C", "… °C", _words(f"{printer.inner_text()}\n{row.inner_text()}")
        ),
        blank=CHANGING,
    )

    # 2. A router's pins, a list, read as their items.
    expect(pins_row.locator("td").nth(1)).to_have_text("X · Z")
    story.says(
        "A router's pins read as their items",
        "cnc_router's pins row is at the foot of the table in the picture above. The pins "
        "its poll's `Pn:` says are on, X and Z, read as their items, as its Machine's "
        "Status card reads them.",
        shown=pins_row.inner_text(),
    )

    # 3. No pin on: none, not a blank cell.
    pins.clear()
    expect(pins_row.locator("td").nth(1)).to_have_text("none", timeout=2 * REFRESH_MS)
    story.shows(
        "No pin on reads as none",
        "The window asks for the site's document again every five seconds, and the next "
        "says no pin is on. The row reads none, as the Status card does, and not a blank "
        "cell.",
        shown=pins_row.inner_text(),
        blank=CHANGING,
    )
