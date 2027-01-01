"""A job's recording: while a print runs, the Workspace records the printer's camera a
segment at a time, and keeps each segment with the job (static/widgets/working_space.js,
apothecary/routes/recordings.py; docs/working-space.md#a-jobs-recording).

Runs against ``apothecary serve --simulated``, started as a person starts it, with a
segment of four seconds (``APOTHECARY_RECORDING_SEGMENT_S``) so a print of about twenty
seconds rolls its recorder over several times: the simulated Ender, pinned to printer_1's
mainboard, prints a file of short moves, each followed by a dwell. The browser's camera
is Chromium's fake one. No real port is touched and nothing leaves the machine.
"""

from __future__ import annotations

import re
import time
from datetime import datetime, timedelta
from itertools import pairwise

import httpx
import pytest
import windows
from browsers import launch
from garage import open_garage, said, status
from playwright.sync_api import expect
from simulated_process import guarded_env, start_simulated, still_folder, stop

from apothecary.simulated import PRINTER

WINDOW = ".working-space"
FRAMES_MS = 30000  # a newly chosen camera's first frame waits for a poll
SEGMENT_S = 4  # the simulated server's segment, so a print rolls the recorder over


def gcode(moves: int = 100) -> str:
    """About ``moves`` / 5 seconds of printing on the simulated printer: a dwell after
    each move."""
    return (
        "M140 S60\nM104 S200\nG28\nG90\nM109 S200\n"
        + "".join(
            f"G1 X{10 + i % 5} Y{10 + i % 7} E{i * 0.01:.2f} F1200\nG4 P200\n" for i in range(moves)
        )
        + "M104 S0\nM140 S0\nM84\n"
    )


# A recorder that will not start, the ``n``th made (0: none), as a browser's MediaRecorder
# does when the camera's stream cannot be encoded. Each stream handed to one is kept, so
# the test can see the camera let go.
FLAKY_RECORDER = """
(() => {
  const Real = window.MediaRecorder;
  window.__recorded = [];
  let made = 0;
  window.MediaRecorder = class extends Real {
    constructor(stream, options) { super(stream, options); window.__recorded.push(stream); this.n = ++made; }
    start(...args) {
      if (this.n === FAIL_ON) throw new DOMException("the recorder would not start", "NotSupportedError");
      return super.start(...args);
    }
  };
  // Every line the status bar says, as it says it: a refusal is soon said over.
  window.__said = [];
  document.addEventListener("DOMContentLoaded", () => {
    const line = document.getElementById("status");
    new MutationObserver(() => window.__said.push(line.textContent))
      .observe(line, { childList: true, characterData: true, subtree: true });
  });
})();
"""


@pytest.fixture(scope="module")
def simulated(base_url):
    folder = still_folder("job-recording")
    env = guarded_env(folder)
    env["APOTHECARY_RECORDING_SEGMENT_S"] = str(SEGMENT_S)
    url, proc = start_simulated(folder, env)
    yield url
    stop(proc)


@pytest.fixture(scope="module")
def _camera_browser(browser_type):
    browser = launch(
        browser_type,
        args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"],
    )
    yield browser
    browser.close()


@pytest.fixture
def page(_camera_browser, simulated):
    context = _camera_browser.new_context(
        viewport={"width": 1280, "height": 900}, base_url=simulated
    )
    context.grant_permissions(["camera"], origin=simulated)
    yield context.new_page()
    context.close()


def _start_a_print(http: httpx.Client, moves: int = 100) -> str:
    kept = http.post(
        "/firmware/printers/prints",
        params={"name": "recorded.gcode", "machine": "printer"},
        content=gcode(moves).encode(),
    )
    assert kept.status_code == 201, kept.text
    armed = http.post("/firmware/printers/control", json={"port": PRINTER, "armed": True})
    assert armed.status_code == 200, armed.text
    started = http.post(
        "/firmware/printers/print", json={"port": PRINTER, "file_id": kept.json()["id"]}
    )
    assert started.status_code == 202, started.text
    return started.json()["job_id"]


def _finished(http: httpx.Client, job: str, within: float = 90.0) -> dict:
    deadline = time.monotonic() + within
    while time.monotonic() < deadline:
        got = http.get(f"/jobs/{job}")
        if got.status_code == 200 and got.json()["outcome"] != "running":
            return got.json()
        time.sleep(0.5)
    pytest.fail(f"job {job} still running after {within:.0f} s")


def _finished_as_the_page_runs(page, http: httpx.Client, job: str, within: float = 90.0) -> dict:
    """The job ended, waited for through the page: a route's handler answers only while
    the test is in a call to the page, so a wait outside one holds each routed request."""
    deadline = time.monotonic() + within
    while time.monotonic() < deadline:
        got = http.get(f"/jobs/{job}")
        if got.status_code == 200 and got.json()["outcome"] != "running":
            return got.json()
        page.wait_for_timeout(500)
    pytest.fail(f"job {job} still running after {within:.0f} s")


def _a_camera_above_printer_1(page, simulated) -> str:
    """The Workspace open on printer_1, with a camera above it whose device is this
    browser's fake one (added by the module's first test, chosen again by each, as a
    new browser's device has a new id); its name, once its first frame is kept."""
    window = page.locator(WINDOW)
    lead = window.locator(".ws-next")
    open_garage(page, simulated)
    windows.from_the_windows_menu(page, "working")
    window.locator(".ws-printer[data-printer='printer_1']").get_by_role(
        "button", name="printer_1's hour ›"
    ).click()
    add = lead.get_by_role("button", name="Add a camera above printer_1")
    rows = window.locator(".ws-camera-row")
    expect(add.or_(rows.first)).to_be_visible(timeout=FRAMES_MS)
    if add.is_visible():
        add.click()
        said(page, "above printer_1, looking straight down: choose its device in its row")
    name = rows.first.get_attribute("data-camera")
    window.locator(f".ws-choose[data-camera='{name}']").select_option(index=1)
    expect(lead).to_contain_text(f"Frames from {name} are kept", timeout=FRAMES_MS)
    return name


def _hide(page) -> None:
    """The page hidden, as a background tab is: boards.js schedules no poll then."""
    page.evaluate(
        """() => {
            Object.defineProperty(document, "hidden", { configurable: true, get: () => true });
            Object.defineProperty(document, "visibilityState", { configurable: true, get: () => "hidden" });
            document.dispatchEvent(new Event("visibilitychange"));
        }"""
    )


def _plays(page, path: str) -> dict:
    """The segment at ``path`` played alone in this page: its picture's size."""
    return page.evaluate(
        """async (path) => {
            const video = document.createElement("video");
            video.muted = true;
            video.src = `/photos/recordings/file?path=${encodeURIComponent(path)}`;
            await new Promise((resolve, reject) => {
                video.addEventListener("loadedmetadata", resolve, { once: true });
                video.addEventListener("error", () => reject(new Error(String(video.error && video.error.code))), { once: true });
            });
            return { width: video.videoWidth, height: video.videoHeight };
        }""",
        path,
    )


def _of(http: httpx.Client, job: str) -> list:
    """The job's segments, oldest first."""
    kept = http.get("/photos/recordings", params={"job": job}).json()
    return sorted(kept, key=lambda e: e["started_at"])


@pytest.mark.e2e
def test_a_print_is_recorded_while_the_workspace_is_open_on_its_printer(page, simulated):
    lead = page.locator(WINDOW).locator(".ws-next")
    name = _a_camera_above_printer_1(page, simulated)

    with httpx.Client(base_url=simulated, timeout=15.0) as http:
        before = {e["path"] for e in http.get("/photos/recordings").json()}
        job = _start_a_print(http)
        # The next poll says the job runs: the camera is recorded, and the first line says so.
        expect(lead).to_contain_text(
            f"Recording {name} while job {job} runs, a segment every {SEGMENT_S} s",
            timeout=FRAMES_MS,
        )
        ended = _finished(http, job)
        assert ended["outcome"] == "done", ended
        # Its end ends the segment under way, which is kept with the job.
        expect(status(page)).to_contain_text(
            re.compile(rf"job {job}: \d+ segments of its recording kept"), timeout=FRAMES_MS
        )
        kept = _of(http, job)
        assert not {e["path"] for e in kept} & before

    # Every few seconds the recorder was stopped and started again: one segment after
    # another, each beginning where the one before it ended.
    assert len(kept) >= 3, kept
    for segment in kept:
        assert segment["source"] == {"site": "garage", "kind": "camera", "name": name}
        assert segment["media"] == "video" and segment["type"] in ("video/webm", "video/mp4")
        assert segment["size"] > 0 and segment["job"] == job
    for one, after in pairwise(kept):
        assert one["seconds"] == pytest.approx(SEGMENT_S, abs=1.5), one
        ends = datetime.fromisoformat(one["started_at"]) + timedelta(seconds=one["seconds"])
        gap = (datetime.fromisoformat(after["started_at"]) - ends).total_seconds()
        assert abs(gap) < 1.5, (one, after)
    expect(lead).not_to_contain_text("Recording")

    # Each segment plays alone in this page: its header is its own.
    for segment in kept:
        played = _plays(page, segment["path"])
        assert played["width"] > 0 and played["height"] > 0, (segment, played)


@pytest.mark.e2e
def test_a_hidden_page_still_ends_the_recording_at_the_job_s_end(page, simulated):
    """A hidden page polls no board, so the job's end is not heard from a poll: the
    Workspace asks the job itself, and the server keeps no segment begun after it."""
    lead = page.locator(WINDOW).locator(".ws-next")
    page.add_init_script(FLAKY_RECORDER.replace("FAIL_ON", "0"))  # none fails: each kept
    name = _a_camera_above_printer_1(page, simulated)
    polls = []
    page.on(
        "request", lambda r: polls.append(r.url) if "/firmware/printers/status" in r.url else None
    )

    with httpx.Client(base_url=simulated, timeout=15.0) as http:
        job = _start_a_print(http)
        expect(lead).to_contain_text(f"Recording {name} while job {job} runs", timeout=FRAMES_MS)
        _hide(page)
        page.wait_for_timeout(500)  # a poll already asked for answers
        polls.clear()
        ended = _finished(http, job)
        # Ended, the recording ends: the last segment kept, and the camera let go.
        expect(status(page)).to_contain_text(
            re.compile(rf"job {job}: \d+ segments? of its recording kept"), timeout=30000
        )
        assert polls == [], "the hidden page polled the board: the case is not the hidden one"
        page.wait_for_timeout(2 * SEGMENT_S * 1000)  # what a page still recording would send
        kept = _of(http, job)

    assert kept, "nothing of the job was recorded"
    end = datetime.fromisoformat(ended["finished_at"])
    for segment in kept:
        assert datetime.fromisoformat(segment["started_at"]) < end + timedelta(seconds=10), segment
    # The page heard the end itself, by asking the job as often as a segment runs: at
    # most the one segment begun before it asked, and not one after another until the
    # server refused them.
    after = [s for s in kept if datetime.fromisoformat(s["started_at"]) > end]
    assert len(after) <= 1, after
    # No camera is left recording: every stream handed to a recorder is closed.
    assert page.evaluate("() => window.__recorded.length") >= 1
    assert page.evaluate(
        "() => window.__recorded.every(s => s.getTracks().every(t => t.readyState === 'ended'))"
    )


@pytest.mark.e2e
@pytest.mark.parametrize(
    ("fail_on", "says"),
    [
        (1, "is not recorded: the recorder would not start"),
        (2, "could not be recorded again: the recorder would not start"),
    ],
    ids=["the-first-recorder", "a-later-recorder"],
)
def test_a_recorder_that_will_not_start_lets_the_camera_go(page, simulated, fail_on, says):
    page.add_init_script(FLAKY_RECORDER.replace("FAIL_ON", str(fail_on)))
    name = _a_camera_above_printer_1(page, simulated)

    with httpx.Client(base_url=simulated, timeout=15.0) as http:
        job = _start_a_print(http, moves=60)
        page.wait_for_function(
            "(text) => window.__said.some((line) => line.includes(text))",
            arg=f"{name} {says}",
            timeout=FRAMES_MS,
        )
        # The stream handed to the recorder that failed is closed: the camera is off.
        page.wait_for_function(
            f"() => window.__recorded.length >= {fail_on} && window.__recorded[{fail_on - 1}].getTracks().every(t => t.readyState === 'ended')",
            timeout=10000,
        )
        _finished(http, job)
        # The job's end ends the recording, which does not wait on the recorder that failed.
        expect(status(page)).to_contain_text(
            re.compile(rf"job {job}: \d+ segments? of its recording kept"), timeout=FRAMES_MS
        )


@pytest.mark.e2e
def test_an_answer_that_is_no_job_or_a_404_does_not_end_the_recording(page, simulated):
    """While it records, the Workspace asks the job; an answer it cannot read, or one
    404 at a bad moment, is asked again next time, never taken for the job's end. The
    page is hidden, as it would be where this matters: no board poll would start the
    recording again."""
    lead = page.locator(WINDOW).locator(".ws-next")
    name = _a_camera_above_printer_1(page, simulated)
    asked, over = [], {"ended": False}

    def answer(route):
        if over["ended"]:
            route.continue_()  # the job's end, as the server answers it
            return
        asked.append(route.request.url)
        if len(asked) % 2:
            route.fulfill(status=200, body="not a job", content_type="text/plain")
        else:
            route.fulfill(status=404, json={"detail": "no job is kept here"})

    with httpx.Client(base_url=simulated, timeout=15.0) as http:
        job = _start_a_print(http)
        page.route(f"**/jobs/{job}", answer)
        expect(lead).to_contain_text(f"Recording {name} while job {job} runs", timeout=FRAMES_MS)
        _hide(page)
        _finished_as_the_page_runs(page, http, job)
        over["ended"] = True
        expect(status(page)).to_contain_text(
            re.compile(rf"job {job}: \d+ segments? of its recording kept"), timeout=FRAMES_MS
        )
        kept = _of(http, job)

    assert len(asked) >= 3, asked  # the job was asked after while it ran, oddly answered
    # Recorded to the end, not ended by the first odd answer.
    assert len(kept) >= 3, kept
