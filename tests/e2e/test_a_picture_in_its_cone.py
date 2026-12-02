"""A camera's picture in its cone, and a printer's frames in the world: walkthrough page
60, written by the test here as the browser suite runs it, and not by the quicker
`apothecary test run`.

A camera added above the bench takes a picture. The picture lies on the bench and stands
in its cone from the spot it was taken at (static/picture_marks.js), and the cone stays
there when the camera is moved. The Layers window's Picture cones and Pictures rows each
hide their own. A camera added above printer_1 from the Workspace keeps a frame set with
the printer's polls, and the set the Workspace's slider chooses stands in the world the
same way, from where the camera stood when it was kept. printer_1's ring steps the
slider.

Its server is the module's own: the simulated Ender printing, its progress held still,
pinned to printer_1's mainboard as the bench's real board is. Its browser's one camera is
Chromium's fake one playing garage.py's drawing of three shapes (conftest's
drawing_camera_browser), so every picture and frame is that drawing, the same on every
run.
"""

from __future__ import annotations

import re

import httpx
import pytest
import windows
from boards import BOARD, PRINTER
from doc_capture import MOMENT, TEMPERATURE, moments
from garage import attached, drag_handle, open_garage, said, select, status
from playwright.sync_api import expect
from rings import labels, on_row, open_on_row, press
from viewer_ready import FREE_SPOT, by_hand, settled

HELD = "0.42"  # the simulated print held at 42 %, so what it shows is the same each run
WORKSPACE = ".working-space"
FRAMES_MS = 30000  # a newly chosen camera's first frame waits for a poll
PLACES = "() => window.apothecaryPictures.state()"
FRAMES = "() => window.apothecaryPictures.frames()"
CAMERAS = "() => window.apothecaryPictures.cameraState()"

# What changes on every run whatever the page does: the moments, anywhere on the page;
# in the Workspace, how many observations the hour holds, the hour's chart (where each
# poll fell in it: an SVG's lines and dots are hidden only with the chart, since a
# background does not paint over them), a temperature to its tenth, and how much the
# kept frames take.
CHANGING = (
    *moments("body"),
    f"{WORKSPACE} .ws-said",
    f"{WORKSPACE} .ws-chart",
    (WORKSPACE, r"\d+(?:\.\d)? °C"),
    (f"{WORKSPACE} pre", TEMPERATURE),
    (f"{WORKSPACE} .ws-budget", r"\d+ frames? kept, \d+(?:\.\d)? [kMG]B"),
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


@pytest.fixture
def page(drawing_camera_browser, url):
    """A page of the drawing camera's browser on this module's server, the camera allowed."""
    context = drawing_camera_browser.new_context(
        viewport={"width": 1280, "height": 900}, base_url=url
    )
    context.grant_permissions(["camera"], origin=url)
    yield context.new_page()
    context.close()


def _on_the_bench(page) -> dict:
    """The picture drawn on the bench: its view, its cone (where its lens stood and the
    corners of the picture across it, in the site's frame), and what of it its layers
    leave drawn."""
    entry = next(e for e in page.evaluate(PLACES) if e["host"] == "workbench")
    mat = entry["mat"]
    return {
        "view": entry["view"],
        "cone": mat["cone"],
        "drawn": {"mat": mat["visible"], **mat["drawn"]},
    }


def _pyramid_shown(page, name: str) -> bool:
    (camera,) = [c for c in page.evaluate(CAMERAS) if c["camera"] == name]
    return bool(camera["pyramid"] and camera["pyramid"]["visible"])


def _shown_tick(page, layer: str):
    """A layer's Shown tick in the Layers window."""
    return page.locator(
        f".panel[data-panel='layers'] input[data-layer='{layer}'][data-kind='shown']"
    )


def _let_go(page, name: str) -> None:
    """Escape, with the world in focus: the selection let go, the view where it was."""
    page.locator("#viewer-canvas").focus()
    page.keyboard.press("Escape")
    said(page, f"Let go of {name}: nothing is selected")


def _frame_of(page, name: str) -> dict:
    """The frame of camera ``name`` drawn in the world."""
    (frame,) = [f for f in page.evaluate(FRAMES) if f["camera"] == name]
    return frame


def _texture_loaded(page, frame: str) -> None:
    """The frame drawn in the world has its picture, fetched and decoded, on what it lays
    and on what stands across its cone: the next frame drawn shows it."""
    page.wait_for_function(
        """(id) => {
            const group = window.fractalViewer.scene.getObjectByName(`frame:${id}`);
            let maps = 0, ready = 0;
            group && group.traverse((o) => {
                const map = o.material && o.material.map;
                if (!map) return;
                maps += 1;
                if (map.image && (map.image.naturalWidth || map.image.width)) ready += 1;
            });
            return maps > 0 && ready === maps;
        }""",
        arg=frame,
        timeout=10000,
    )


def _framed_on_the_bench(page) -> None:
    """The bench in the middle of the world, by hand, the view raised so the camera above
    it, where it was and where it is moved to, is in view."""
    by_hand(page, "workbench", distance=2800)
    _raised(page, 130)
    _hand_away(page)


def _framed_on_printer_1(page) -> None:
    """printer_1 in the middle of the world, by hand, the view raised so the camera
    above it is in view."""
    by_hand(page, "printer_1", distance=2300)
    _raised(page, 80)


def _hand_away(page) -> None:
    """The pointer off the world, over the status line, so no piece's card stands in the
    picture for being under it."""
    page.mouse.move(640, 885)
    settled(page)


def _raised(page, by: float) -> None:
    """The view panned by hand, a Shift+drag down the world from a spot where no piece
    is, so what it frames stands ``by`` pixels lower and what is above it comes into
    view."""
    box = page.locator("#viewer-canvas").bounding_box()
    start = page.evaluate(FREE_SPOT, [box["x"] + box["width"] / 2, box["y"] + 80])
    assert start, "nowhere in the world to press that is not a piece"
    page.mouse.move(*start)
    page.keyboard.down("Shift")
    page.mouse.down()
    page.mouse.move(start[0] + 8, start[1], steps=2)
    page.mouse.move(start[0], start[1] + by, steps=16)
    page.mouse.up()
    page.keyboard.up("Shift")
    settled(page)


def _thumbnails_loaded(page) -> None:
    """Every frame's thumbnail in the Workspace fetched and drawn."""
    page.wait_for_function(
        "() => [...document.querySelectorAll('.working-space .ws-frame')]"
        ".every((i) => i.complete && i.naturalWidth > 0)",
        timeout=10000,
    )


@pytest.mark.e2e
def test_a_picture_in_its_cone(page, url, walkthrough):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    story = walkthrough(
        ordinal="60",
        slug="a-picture-in-its-cone",
        title="A picture in its cone",
        intro=(
            "A camera's picture lies on the place it looked at. It also stands in its "
            "cone, from the spot it was taken at. The cone stays there when the camera "
            "moves. Four rows of the Layers window show or hide what is drawn. A frame kept "
            "with a printer's poll stands in the world the same way while the Workspace "
            "shows that printer. A slider under the Workspace's camera rows, labelled in "
            "the world, chooses which set stands there. [docs/pictures.md](../docs/pictures.md) is the reference for a "
            "picture, and [docs/working-space.md](../docs/working-space.md#the-window) for "
            "the slider. [Page 18](18-the-working-space.md) is the Workspace from each of "
            "its doors."
        ),
        runtime=(
            "It drives a real browser against a real server of its own. The printer is "
            "the simulated one, printing with its progress held at 42 %. It is pinned to "
            "printer_1's board as the bench's real board is. The browser's one camera is "
            "Chromium's fake one, playing a still drawing of three shapes, so every "
            "picture and frame is that drawing. It needs no network and opens no serial "
            "port."
        ),
        does_not_show=[
            "**A real camera.** The browser's one camera is Chromium's fake one, playing a "
            "still drawing of three shapes, so a picture of the bench shows the drawing "
            "and not the bench.",
            "**Live video.** A camera's live video stands in a cone too, from where the "
            "camera stands, and Live video is its layer. `tests/e2e/test_camera.py` holds "
            "it. This page does not go live.",
            "**Picture shapes.** No shapes are found in the picture here, so the Picture "
            "shapes row has nothing to hide. [Page 03](03-a-picture-to-a-print.md) finds "
            "them.",
            "**A print going by.** The progress is held still, so no frame set is kept at "
            "a 5 % step or at a change of state. The sets here are kept when a camera is "
            "newly this browser's and when Keep a set now asks.",
            "**What changes on every run.** The moments, the hour's chart of the printer's "
            "state and heaters, a temperature to its tenth and how much the frames take are "
            "blanked in the pictures and left out of the words. [Page 18]"
            "(18-the-working-space.md) shows the chart.",
        ],
        page=page,
        browser_suite_only=True,
    )
    open_garage(page, url)
    page.evaluate("() => window.apothecaryPictureVerbs.ready")
    (mine,) = page.evaluate("() => window.apothecaryPictureVerbs.state.cameras")

    # 1. A camera above the bench, its device this browser's camera, and a picture taken:
    #    laid on the bench, and standing in its cone from where the camera stood.
    on_row(page, "workbench", "Camera", "Add here")
    said(page, "above workbench, looking straight down")
    page.wait_for_function("() => /^camera_/.test(window.fractalViewer.selectedName || '')")
    bench = page.evaluate("() => window.fractalViewer.selectedName")
    open_on_row(page, bench)
    press(page, "Device")
    (device,) = labels(page)
    press(page, device)
    said(page, f"{bench} is {mine['label']}")
    on_row(page, bench, "Take picture")
    said(page, f"{bench}'s picture lies on workbench")
    (view,) = [v for v in attached(page, url)["views"] if v["camera"] == bench]
    page.wait_for_function(
        "(id) => window.apothecaryPictures.state().some((e) => e.host === 'workbench'"
        " && e.view === id && e.mat && e.mat.cone && e.texture && e.texture.loaded)",
        arg=view["id"],
        timeout=10000,
    )
    stood = page.request.get(f"{url}/sites/garage/cameras/{bench}").json()
    drawn = _on_the_bench(page)
    assert drawn["drawn"] == {"mat": True, "picture": True, "shapes": 0, "cone": True}
    assert drawn["cone"]["lens"] == pytest.approx(stood["position"])
    lens, top = stood["position"][2], stood["lands"]["point"][2]
    for corner in drawn["cone"]["corners"]:
        assert top < corner[2] < lens  # across the cone, part-way down from the lens
    taken = _words(status(page).inner_text())
    _let_go(page, bench)
    assert not _pyramid_shown(page, bench)
    assert _on_the_bench(page)["drawn"]["cone"]
    _framed_on_the_bench(page)
    story.shows(
        "Take picture lays the picture on the bench, in its cone",
        "Choose Camera › Add here on the bench's ring. A camera stands above the bench, "
        "looking straight down. On the camera's own ring, choose Device, then this "
        "browser's camera. Press Take picture on the same ring. The picture lies on the "
        "bench where the camera looked. It also stands in its cone, which runs from the "
        "spot the camera stood at to the picture's corners. The picture stands across "
        "the cone, facing that spot, part-way down. Press Escape to let go of the "
        "camera, so its pyramid and handles are not drawn. The view is brought to the "
        "bench by hand.",
        shown=taken,
        blank=CHANGING,
    )

    # 2. The camera moved by Selected's Position: the cone stays where it was taken.
    select(page, bench)
    away = [stood["position"][0] + 300, stood["position"][1], stood["position"][2] + 250]
    for axis, value in (("x", away[0]), ("z", away[2])):
        with page.expect_response(lambda r: r.url.endswith("/sites/garage/layout")):
            page.locator(f"#pos-{axis}").fill(str(round(value)))
            page.locator(f"#pos-{axis}").press("Enter")
        said(page, "Layout valid")
    moved = page.request.get(f"{url}/sites/garage/cameras/{bench}").json()
    assert moved["position"] == pytest.approx([round(away[0]), away[1], round(away[2])])
    page.wait_for_function(
        "([n, x]) => (window.apothecaryPictures.camera(n) || {}).position?.[0] === x",
        arg=[bench, moved["position"][0]],
    )
    assert _on_the_bench(page)["cone"]["lens"] == pytest.approx(stood["position"])
    _let_go(page, bench)
    _framed_on_the_bench(page)
    story.shows(
        "Moved, the camera leaves the cone where the picture was taken",
        "Choose the camera's row in Site. Type a new X and a new Z in Selected's "
        "Position, and the camera moves there. Press Escape to let go of it. The cone "
        "stays where the picture was "
        "taken, because the cone is the picture's and not the camera's. The camera's "
        "body and its 📷 badge stand at its new place.",
        blank=CHANGING,
    )

    # 3. The Layers window: Picture cones hidden, then Pictures hidden and the cone shown.
    windows.from_the_windows_menu(page, "layers")
    _framed_on_the_bench(page)  # the world is narrower beside the window
    for layer in ("pictures", "picture-shapes", "picture-cones", "video"):
        expect(_shown_tick(page, layer)).to_be_checked()
    _shown_tick(page, "picture-cones").uncheck()
    said(page, "Picture cones: hidden")
    assert _on_the_bench(page)["drawn"] == {
        "mat": True,
        "picture": True,
        "shapes": 0,
        "cone": False,
    }
    story.shows(
        "Picture cones hidden in the Layers window",
        "Choose Layers in ⊞ Windows. Four of its rows are the pictures' layers: "
        "Pictures, Picture shapes, Picture cones and Live video. Clear the Shown tick of "
        "Picture cones. The cone is no longer drawn, and the picture still lies on the "
        "bench.",
        shown=_words(status(page).inner_text()),
        blank=CHANGING,
    )
    _shown_tick(page, "picture-cones").check()
    _shown_tick(page, "pictures").uncheck()
    said(page, "Pictures: hidden")
    assert _on_the_bench(page)["drawn"] == {
        "mat": True,
        "picture": False,
        "shapes": 0,
        "cone": True,
    }
    story.shows(
        "Pictures hidden, and the cone shown alone",
        "Tick Shown for Picture cones again, and clear it for Pictures. The picture no "
        "longer lies on the bench. Its cone still stands, with the picture across it, "
        "from where the camera stood. Each row hides its own layer and leaves the others.",
        shown=_words(status(page).inner_text()),
        blank=CHANGING,
    )
    _shown_tick(page, "pictures").check()
    assert _on_the_bench(page)["drawn"]["picture"]
    windows.close(page, "layers")

    # 4. The Workspace on printer_1: a camera added above it, its device chosen in its
    #    row, and the frame set kept with the next poll standing in the world.
    on_row(page, "printer_1", "Camera", "Workspace")
    said(page, "printer_1's hour in the Workspace: No camera looks at printer_1 yet")
    _let_go(page, "printer_1")  # selected by its ring
    window = page.locator(WORKSPACE)
    lead = window.locator(".ws-next")
    lead.get_by_role("button", name="Add a camera above printer_1").click()
    said(page, "above printer_1, looking straight down: choose its device in its row")
    rows = window.locator(".ws-camera-row")
    expect(rows).to_have_count(1)
    above = rows.first.get_attribute("data-camera")
    window.locator(f".ws-choose[data-camera='{above}']").select_option(index=1)
    said(page, f"{above} is ")
    frames = window.locator(f".ws-camera-row[data-camera='{above}'] .ws-frame")
    expect(frames).to_have_count(1, timeout=FRAMES_MS)
    # The browser's one camera is the newer camera's: the bench's has none now.
    assert page.request.get(f"{url}/sites/garage/cameras/{bench}").json()["device"] is None
    scrub = window.locator(".ws-scrub")
    expect(scrub).to_have_attribute("max", "0")
    first = frames.first.get_attribute("data-frame")
    page.wait_for_function(
        "(id) => window.apothecaryPictures.frames().some((f) => f.id === id)", arg=first
    )
    camera = page.request.get(f"{url}/sites/garage/cameras/{above}").json()
    drawn = _frame_of(page, above)
    assert drawn["id"] == first
    assert drawn["lens"] == pytest.approx(camera["position"])
    assert drawn["lands"] == pytest.approx(camera["lands"]["point"])
    assert drawn["visible"] and drawn["drawn"] == {"picture": True, "cone": True}
    expect(frames.first).to_have_class(re.compile(r"\bws-in-world\b"))
    # The Workspace's stack made wider and taller by the splitters beside and above it,
    # the world beside it.
    windows.drag(page, page.locator(".lm_root > .lm_row > .lm_splitter").first, (720, 450))
    column = page.locator(".lm_root > .lm_row > .lm_column > .lm_splitter")
    windows.drag(page, column.nth(1), (1000, 300))
    _texture_loaded(page, first)
    _thumbnails_loaded(page)
    _framed_on_printer_1(page)
    _hand_away(page)
    story.shows(
        "A frame kept with printer_1's poll stands in the world over it",
        "Choose Camera › Workspace on printer_1's ring. The Workspace opens on "
        "printer_1's hour. The ring selected printer_1, so press Escape to let go of it. "
        "Press Add a camera above "
        f"printer_1, then choose this browser's camera in {above}'s row. This browser "
        "has one camera, so the choice "
        f"takes it off {bench}. A frame set is kept with printer_1's next poll. While the "
        "Workspace shows printer_1, that set stands in the world over the printer, each "
        f"frame in its cone from where its camera stood. {bench}'s picture still lies "
        f"on the bench beside it, in its own cone. The frame in {above}'s row is "
        "outlined, and the slider under the rows is at its one set. Here the splitters "
        "beside and above the Workspace's stack are dragged to make it wider and taller.",
        shown=_words(status(page).inner_text()),
        blank=CHANGING,
    )

    # 5. The camera turned by its ring, and another set kept: the newest in the world.
    select(page, above)
    page.wait_for_function(
        "(n) => window.fractalViewer.cameraHandles?.userData.camera === n", arg=above
    )
    settled(page)
    with page.expect_response(lambda r: r.url.endswith(f"/cameras/{above}/pose")) as posed:
        drag_handle(page, "turn", [-45, -90, -135])
    assert posed.value.ok
    said(page, f"{above} turned to")
    turned = page.request.get(f"{url}/sites/garage/cameras/{above}").json()
    assert turned["turn"] == pytest.approx(270, abs=8), turned
    _let_go(page, above)
    # Another set, with the next poll.
    with page.expect_response(lambda r: "/firmware/printers/status" in r.url, timeout=FRAMES_MS):
        pass
    lead.get_by_role("button", name="Keep a set now").click()
    said(page, f"a frame from {above} kept with the poll at")
    expect(scrub).to_have_attribute("max", "1", timeout=FRAMES_MS)
    expect(scrub).to_have_value("1")
    expect(frames).to_have_count(2)
    ids = frames.evaluate_all("(fs) => fs.map((f) => f.dataset.frame)")
    page.wait_for_function(
        "(id) => window.apothecaryPictures.frames().some((f) => f.id === id)", arg=ids[-1]
    )
    newest = _frame_of(page, above)
    assert newest["id"] == ids[-1] and newest["drawn"] == {"picture": True, "cone": True}
    expect(window.locator(".ws-scrub-at")).to_contain_text("2 of 2 · the newest")
    # Each frame keeps how its camera stood when it was kept: the older straight on, the
    # newer turned.
    taken = {
        f["id"]: f["taken"]
        for f in page.request.get(f"{url}/sites/garage/evidence").json()["frames"]
    }
    assert taken[ids[0]]["turn"] == pytest.approx(0)
    assert taken[ids[-1]]["turn"] == pytest.approx(turned["turn"])
    _texture_loaded(page, ids[-1])
    _thumbnails_loaded(page)
    _framed_on_printer_1(page)
    _hand_away(page)
    story.shows(
        "Turned by its ring, the camera keeps another set, and the newest stands there",
        f"Choose {above}'s row in Site, and drag its turn ring a quarter turn. Press "
        "Escape to let go of it. Press Keep a set now in the Workspace. A second set is kept with the "
        "next poll, and the slider follows it to its right end. The newest set stands in "
        "the world, its frame turned with the camera.",
        shown=_words(status(page).inner_text()),
        blank=CHANGING,
    )

    # 6. The slider dragged back: the older set, from where the camera stood then.
    scrub.fill("0")
    said(page, "printer_1's frames of")
    expect(status(page)).to_contain_text("in the world, 1 of 2")
    older = _frame_of(page, above)
    assert older["id"] == ids[0]
    assert older["lens"] == pytest.approx(camera["position"])
    marked = window.locator(f".ws-camera-row[data-camera='{above}'] .ws-frame.ws-in-world")
    expect(marked).to_have_count(1)
    expect(marked).to_have_attribute("data-frame", ids[0])
    expect(window.locator(".ws-scrub-at")).not_to_contain_text("the newest")
    _texture_loaded(page, ids[0])
    _hand_away(page)
    story.shows(
        "The slider dragged back stands the older set in the world",
        "Drag the slider labelled in the world to its left end. The older set stands in the "
        "world in place of the newest, its frame as the camera stood before it was "
        f"turned. Its frame is the one outlined in {above}'s row. The status line says "
        "which of the hour's sets it is.",
        shown=_words(status(page).inner_text()),
        blank=CHANGING,
    )

    # 7. printer_1's ring steps the slider: Camera › Frame after, then Frame before.
    on_row(page, "printer_1", "Camera", "Frame after")
    said(page, "in the world, 2 of 2: the newest")
    expect(scrub).to_have_value("1")
    assert _frame_of(page, above)["id"] == ids[-1]
    after = status(page).inner_text()
    on_row(page, "printer_1", "Camera", "Frame before")
    said(page, "in the world, 1 of 2")
    expect(scrub).to_have_value("0")
    assert _frame_of(page, above)["id"] == ids[0]
    story.says(
        "Camera › Frame after and Frame before on printer_1's ring step the slider",
        "Choose Camera › Frame after on printer_1's ring. The slider moves one set later, "
        "here to the newest, and that set stands in the world. Frame before moves it one "
        "set earlier.",
        shown=_words(f"{after}\n{status(page).inner_text()}"),
    )
    assert errors == []
