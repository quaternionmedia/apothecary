"""joe's and alfred's windows, as a person drives each from the page: walkthrough page 59,
written by the test here.

The hub starts a joe and an alfred of the tests' own (tests/member_fakes.py, answering as
each does), and the Family system has a window for each, beside Members. joe's says it
answers, offers the machines and microphones joe offers, keeps the one chosen, takes a
token the hub hands it and starts listening from the ring; Members then says it holds a
token and where it came from. alfred's stops following, and alfred itself is shut down and
started up again by the hub. A page of another origin is refused before a member is asked.
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import httpx
import pytest
import rings
import windows
from carlos_app import free_port
from doc_capture import moments
from garage import open_garage
from PIL import Image
from playwright.sync_api import Page, expect

ROOT = Path(__file__).resolve().parents[2]
JOE = ".panel[data-panel='family-joe']"
ALFRED = ".panel[data-panel='family-alfred']"
MIC = "UHD 4K Camera: USB Audio (hw:2,0)"
MACHINE = "printer_1.frame_system.mainboard"
WITHIN = 15_000
# A member's address is on a free port each run: blanked in the pictures, and written as
# <port> in what the page says.
ADDRESS = r"127\.0\.0\.1:\d+"
CHANGING = ((".member-ui", ADDRESS), *moments("#status"))


def _without_ports(text: str) -> str:
    return re.sub(ADDRESS, "127.0.0.1:<port>", text)


@pytest.fixture(scope="module")
def url(start_server, tmp_path_factory):
    """A server whose table starts the tests' joe and alfred beside it, alfred read as a
    pull member, with a service the hub keeps for alfred; two pictures of camera_1 in
    its picture folder, which alfred lists along its latest job; and all of them up."""
    made = tmp_path_factory.mktemp("member-windows")
    state, pictures = made / "state", made / "pictures"
    state.mkdir()
    (pictures / "captures").mkdir(parents=True)
    shots = ["captures/a.jpg", "captures/b.jpg", "captures/after.jpg"]
    for n, shot in enumerate(shots):
        Image.new("RGB", (320, 240), (60 + 60 * n, 110, 160 - 40 * n)).save(pictures / shot)
    port = free_port()
    served = f"http://127.0.0.1:{port}"

    def started(app: str, ready: str) -> dict:
        at = free_port()
        return {
            "command": [sys.executable, "-m", "uvicorn", f"member_fakes:{app}", "--app-dir",
                        str(ROOT / "tests"), "--host", "127.0.0.1", "--port", str(at),
                        "--log-level", "warning"],
            "url": f"http://127.0.0.1:{at}",
            "ready": ready,
            "environment": {"MEMBER_FAKES_HUB": served,
                            "MEMBER_FAKES_PICTURES": ",".join(shots[:2])},
        }  # fmt: skip

    db = free_port()
    table = {
        "start": {
            "joe": started("joe", "/api/workshop/settings"),
            "alfred": started("alfred", "/healthz"),
        },
        "pull": ["alfred"],
        # joe's own page, which its window links to; alfred is named none.
        "pages": {"joe": f"http://127.0.0.1:{free_port()}/joe"},
        # What alfred needs and is no member: a stand-in for its database, kept by the hub.
        "services": {
            "alfred-db": {
                "command": [sys.executable, "-m", "http.server", str(db), "--bind", "127.0.0.1",
                            "--directory", str(made)],
                "url": f"http://127.0.0.1:{db}",
                "for": "alfred",
            }
        },
    }  # fmt: skip
    (state / "family.json").write_text(json.dumps(table), encoding="utf-8")
    url = start_server(
        {
            "APOTHECARY_STATE_DIR": str(state),
            "APOTHECARY_PICTURE_ROOT": str(pictures),
            "APOTHECARY_SIMULATED_PRINTER": "idle",
        },
        port=port,
    )
    _both_up(url)
    return url


def _both_up(url: str, within: float = 60.0) -> None:
    deadline = time.monotonic() + within
    while time.monotonic() < deadline:
        beside = httpx.get(f"{url}/family/beside", timeout=5).json()
        if all((beside.get(n) or {}).get("state") == "up" for n in ("joe", "alfred", "alfred-db")):
            return
        time.sleep(0.25)
    raise AssertionError(f"joe and alfred were not both up within {within}s: {beside}")


def _whole(page: Page, pid: str) -> None:
    """The stack a window is in, maximised by its □: the window the whole of the layout."""
    page.locator(".lm_stack", has=windows.panel(page, pid)).locator(".lm_maximise").click()
    expect(page.locator(".lm_maximised", has=windows.panel(page, pid))).to_be_visible()


def _restored(page: Page) -> None:
    page.locator(".lm_maximised .lm_maximise").click()
    expect(page.locator(".lm_maximised")).to_have_count(0)


@pytest.mark.e2e
def test_members_driven_from_their_windows(page: Page, url: str, walkthrough):
    """Walkthrough page 59: joe and alfred, each driven from its window."""
    story = walkthrough(
        ordinal="59",
        slug="members-driven-from-their-windows",
        title="Members driven from their windows",
        intro=(
            "joe and alfred are the family's members that watch a job. Each is driven "
            "from a window of its own beside Members. The window shows what the member "
            "says and the choices it keeps. It hands the member a token from the hub, "
            "which is never shown. It starts and stops the member's following, and has "
            "the hub shut the member down and start it up. It shows what the hub keeps "
            "running for the member, and a preview of what the member made. The page "
            "asks this server, which asks the member. "
            "[docs/family.md](../docs/family.md#a-members-window) is the reference, and "
            "[page 22](22-the-irl-hub.md) runs the hub itself."
        ),
        runtime=(
            "It drives a real browser against a real server of its own. The server's table "
            "starts a joe and an alfred of the tests' own beside it, from "
            "`tests/member_fakes.py`. Each answers at its routes as the real one does, and "
            "keeps what it is sent while it runs. Nothing opens a microphone, a camera or "
            "a serial port."
        ),
        does_not_show=[
            "**The real joe and alfred.** What they do with what they are told is for "
            "their own repositories to show: joe listening at a microphone while a job "
            "runs, alfred lining a job up against the camera's recordings. These "
            "stand-ins answer as each does and do nothing else.",
            "**A member's own page, opened.** Its window links to it where the table "
            "names one, and its name in Members opens it in a new tab, as page 25 shows.",
            "**A real database, or a real job heard.** alfred's service here is a plain "
            "server standing in for its database. joe's level and alfred's job are the "
            "stand-ins' own, since no microphone is opened and no job runs.",
            "**A token.** None is ever on the page. The hub makes it and hands it to the "
            "member, and the answer says only that the member holds one.",
            "**What changes on every run.** The members' addresses, on free ports, are "
            "blanked in the pictures and written `<port>` in what the page says.",
        ],
        browser_suite_only=True,
    )
    errors: list = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    open_garage(page, url)

    # 1. joe's window, opened from ⊞ Windows: it answers, as the hub started it.
    windows.from_the_windows_menu(page, "family-joe")
    joe = page.locator(JOE)
    expect(joe.locator(".member-said")).to_contain_text(
        "answers; started by the hub: up, restarted 0 times", timeout=WITHIN
    )
    expect(joe.locator(".member-lines")).to_contain_text(
        "not started: it neither follows the hub nor listens"
    )
    expect(joe.locator(".member-lines")).to_contain_text(
        "holds no token: the hub refuses what it says"
    )
    # Its own page, as the table names it, is a link to a new tab.
    own = httpx.get(f"{url}/family/roster", timeout=10).json()["members"]
    own = next(m["page"] for m in own if m["name"] == "joe")
    link = joe.locator(".member-page a")
    expect(link).to_have_attribute("href", own)
    expect(link).to_have_attribute("target", "_blank")
    _whole(page, "family-joe")
    devices = joe.locator("select.member-choice[data-choice='device'] option")
    expect(devices).to_have_text(["the default microphone", MIC, "default (default)"])
    story.shows(
        "joe's window, beside Members",
        "⊞ Windows › joe opens joe's window, a tab beside Members, here maximised by its "
        "□. joe answers where the hub started it. It says it neither follows the hub nor "
        "listens yet, and holds no token. Its choices are what joe offers: the machines "
        "the hub has run jobs on, every microphone joe can open, and whether it listens "
        "when it starts.",
        blank=CHANGING,
    )

    # 2. The microphone and the machine chosen, each kept by joe as soon as it is chosen.
    joe.locator("select.member-choice[data-choice='device']").select_option(MIC)
    expect(joe.locator(".member-status")).to_have_text("joe keeps it: Microphone", timeout=WITHIN)
    joe.locator("select.member-choice[data-choice='machine']").select_option(MACHINE)
    expect(joe.locator(".member-status")).to_have_text(
        "joe keeps it: At the machine", timeout=WITHIN
    )
    expect(joe.locator("select.member-choice[data-choice='device']")).to_have_value(MIC)
    expect(joe.locator("select.member-choice[data-choice='machine']")).to_have_value(MACHINE)
    for chosen in ("At the machine", "Microphone"):
        row = joe.locator(".member-choice-row", has_text=chosen)
        expect(row.locator(".from")).to_have_text("page", timeout=WITHIN)
    expect(joe.locator(".member-preview-title")).to_have_text("What joe heard last")
    expect(joe.locator(".member-preview-lines")).to_have_text(
        "nothing heard yet: joe listens while a job runs on its machine"
    )
    story.shows(
        "The microphone at the printer, and its machine, kept by joe",
        "joe keeps a choice the moment it is made. Here those are the microphone at the "
        "printer, by its name, and the machine it is at. Asked again, joe says each came "
        "from a page. Under its acts is what joe heard last, which is nothing yet, since "
        "no job has run on its machine.",
        blank=CHANGING,
    )

    _restored(page)

    # 2b. Test the microphone: a second from the one joe keeps, and how loud it was.
    joe.locator("button.member-act[data-act='test']").click()
    tested = f"{MIC}: peak -12.0 dBFS, level -26.0 dBFS"
    expect(joe.locator(".member-status")).to_have_text(tested, timeout=WITHIN)
    story.says(
        "The microphone tested from joe's window",
        "Test the microphone has joe record a second from the microphone it keeps, found "
        "by its name among the inputs as they are now, and say how loud it was. Nothing "
        "is kept.",
        shown=tested,
    )

    # 3. A token handed to joe by the hub: never on the page.
    with page.expect_response(re.compile(r".*/family/plugins/joe/token$")) as handed:
        joe.locator("button.member-act[data-act='token']").click()
    answer = handed.value.json()
    assert answer["token"] == {"set": True, "from": "page"}, answer
    expect(joe.locator(".member-status")).to_have_text(
        "joe keeps its new token; the hub keeps only its hash", timeout=WITHIN
    )
    expect(joe.locator("button.member-act[data-act='token']")).to_have_text("Hand joe a new token")
    windows.from_the_windows_menu(page, "family-members")
    row = page.locator(".family-token-row[data-testid='family-token-joe']")
    expect(row).to_have_text(
        "joe holds a token; its window, Family › joe, hands it one", timeout=WITHIN
    )
    story.says(
        "A token handed to joe, shown nowhere",
        "Hand joe a token makes joe a new token and gives it straight to joe, which "
        "keeps it. The answer the page reads says only that joe holds one. Members says "
        "so too.",
        shown=row.inner_text(),
    )

    # 4. Start, from the ring: Panels › Family › joe › Start.
    rings.on_world(page, "Panels", "Family", "joe", "Start")
    expect(page.locator("#status")).to_contain_text("joe follows the hub", timeout=WITHIN)
    expect(joe.locator(".member-lines")).to_contain_text(
        f"following the hub at {url}", timeout=WITHIN
    )
    expect(joe.locator("button.member-act[data-act='stop']")).to_have_text("Stop listening")
    story.says(
        "Start listening, from the ring",
        "Each act of the window is a cell of Panels › Family › joe. Start there opens "
        "joe's window and does what its Start listening does. joe follows the hub now.",
        shown=_without_ports(joe.locator(".member-lines li").first.inner_text()),
    )

    # 4b. What joe tells the hub, in its window as it is told: the hub keeps joe's word on
    # a job and its stream says so, and the window is drawn again at once.
    ui = joe.locator(".member-ui")
    before = ui.get_attribute("data-pushed")
    made = httpx.post(f"{url}/family/roster/joe/token", timeout=10).json()["token"]
    word = {
        "by": "joe",
        "at": "2026-11-29T20:30:00+00:00",
        "surface": "jobs",
        "frame": "none",
        "key": "20261129T203000.000-dev_ttyFAKE1",
        "body": {
            "kind": "window",
            "stage": "printing",
            "said": "level within 6 dB of the job's baseline",
        },
    }
    kept = httpx.post(
        f"{url}/surfaces/contributed",
        json=word,
        headers={"Authorization": f"Bearer {made}"},
        timeout=10,
    )
    assert kept.status_code == 201, kept.text
    page.wait_for_function(
        "(was) => (document.querySelector('.member-ui[data-member=joe]').dataset.pushed ?? '')"
        " !== (was ?? '')",
        arg=before,
        timeout=WITHIN,
    )
    told = joe.locator(".member-told-items li").first
    expect(told).to_contain_text("printing level within 6 dB of the job's baseline", timeout=WITHIN)
    expect(joe.locator(".member-told-title")).to_have_text("What joe told the hub")
    story.says(
        "What joe tells the hub, as it is told",
        "What joe says of a job is kept by the hub. It is in joe's window the moment the "
        "hub's stream says it was kept, newest first, with the job it is about and its "
        "stage. The window does not ask for it again on a timer.",
        shown=told.inner_text().split(" ", 1)[1],
    )

    # 5. alfred: its latest job and the hub's pictures along it, and its service up.
    windows.from_the_windows_menu(page, "family-alfred")
    alfred = page.locator(ALFRED)
    expect(alfred.locator(".member-lines")).to_contain_text(
        "14 jobs, 2 recordings, 30 pictures known; 0 faults", timeout=WITHIN
    )
    expect(alfred.locator(".member-lines")).to_contain_text("its alfred-db: up")
    expect(alfred.locator(".member-page")).to_be_hidden()  # the table names it no page
    expect(alfred.locator(".member-preview-title")).to_have_text("alfred's latest job, job-0")
    # The job as a timeline: scrubbed to its last picture, the one after it ended.
    said = alfred.locator(".member-timeline-said")
    expect(said).to_contain_text("25:00 into the job · after", timeout=WITHIN)
    expect(alfred.locator(".member-timeline-marks span")).to_have_count(3)
    expect(alfred.locator(".member-timeline-stages span")).to_have_text(["heating", "printing"])
    picture = alfred.locator(".member-timeline-picture")
    page.wait_for_function(
        "() => { const img = document.querySelector('.member-ui[data-member=alfred] "
        ".member-timeline-picture'); return img && img.complete && img.naturalWidth > 0; }",
        timeout=WITHIN,
    )
    _whole(page, "family-alfred")
    story.shows(
        "alfred's window: its latest job as a timeline",
        "alfred's window has the same shape as joe's, with alfred's own words. alfred "
        "follows the hub, and the stand-in for its database, a service the hub keeps for "
        "it, is up. Its preview is its latest job, with what alfred's report counts of "
        "it and the job as a timeline. The timeline is a slider along the job, with a "
        "mark at each of the hub's pictures and the job's stages under it. It shows the "
        "picture at or before where it is scrubbed. Here that is the last picture, taken "
        "after the job ended.",
        blank=CHANGING + ((".member-timeline-said", r"^[^·]+"),),
    )
    _restored(page)

    # 5a. Scrubbed: Earlier, from the ring, then the slider to its start.
    rings.on_world(page, "Panels", "Family", "alfred", "Earlier")
    expect(said).to_contain_text("2:00 into the job · printing · during", timeout=WITHIN)
    alfred.locator(".member-timeline-at").focus()
    page.keyboard.press("Home")
    expect(said).to_contain_text("1:00 into the job · printing · during", timeout=WITHIN)
    expect(picture).to_have_attribute(
        "data-full", re.compile(r"/photos/pictures/file\?path=captures/a\.jpg$")
    )
    story.says(
        "Scrubbed along the job",
        "Earlier, a cell of Panels › Family › alfred, steps to the picture before. "
        "Moving the slider to the job's start shows its first picture. Each is a picture "
        "the hub keeps apart. A click on it opens it whole for a closer look.",
        shown=said.inner_text().split(" · ", 1)[1],
    )

    # 5b. Following stopped, then alfred shut down and started up by the hub.
    alfred.locator("button.member-act[data-act='stop']").click()
    expect(alfred.locator(".member-lines")).to_contain_text("not following the hub", timeout=WITHIN)
    alfred.locator("button.member-act[data-act='process-stop']").click()
    expect(alfred.locator(".member-said")).to_contain_text(
        "stopped here, by a person", timeout=WITHIN
    )
    expect(alfred.locator(".member-said")).to_contain_text("alfred: nothing answers at")
    _whole(page, "family-alfred")
    story.shows(
        "alfred, stopped following, then shut down",
        "Press Stop following, then Stop alfred. The hub stops alfred and keeps it "
        "stopped. The window says nothing answers at alfred's address, and that a person "
        "stopped it.",
        blank=CHANGING,
    )
    _restored(page)
    alfred.locator("button.member-act[data-act='process-start']").click()
    expect(alfred.locator(".member-said")).to_contain_text(
        "answers; started by the hub: up", timeout=60_000
    )
    expect(alfred.locator(".member-lines")).to_contain_text(f"following the hub at {url}")
    story.says(
        "alfred started up again",
        "Start alfred has the hub start it as the server did. alfred answers again. "
        "Started afresh, it follows the hub as it does when it starts.",
        shown=_without_ports(alfred.locator(".member-said").inner_text()),
    )

    # 6. A page of another origin is refused before a member is asked.
    refused = httpx.post(
        f"{url}/family/plugins/joe/stop", headers={"Origin": "http://localhost:6283"}, timeout=10
    )
    assert refused.status_code == 403, refused.text
    expect(joe.locator("button.member-act[data-act='stop']")).to_have_count(1)
    story.says(
        "A page of another origin cannot drive a member",
        "joe takes no request from a page other than its own, so this server forwards "
        "one only from a page of its own. A page elsewhere on this machine is refused "
        "before joe is asked, and joe goes on listening.",
        shown=refused.json()["detail"],
    )
    assert errors == []
