"""A camera in the browser: a part of the site, added above a place, told which of
this browser's cameras it is, aimed by its handles, and taking pictures that lie
where it looks.

Runs against the shared test server (its picture folder is a temp folder the
fixture names) in a browser of its own, launched with Chromium's fake camera
(the `camera_page` fixture in conftest) so there is a camera to choose, to see
live and to take a picture with on every machine, and no real camera is ever
opened by a test. Camera › Add here is a place's ring's; a camera's own ring has
Device, Live or Still, Take picture, Remove and Part › Edit. Selected's Take
picture and the P key are Take picture too; tests/e2e/test_the_loop.py goes on
from a picture taken to its shapes and the pieces made from them.

Every camera, view and kept picture a test adds is taken back after it, and
garage is reset (conftest's leaves_garage_as_found). Nothing here reloads the
page between choosing a device and using it, since Chromium may hand a reloaded
page other ids for its fake devices. The gathering is a section of
Pictures.
"""

from __future__ import annotations

import re

import pytest
import rings
import windows
from garage import HANDLE_AT
from garage import drag_handle as _drag
from garage import open_garage as _open_garage
from garage import said as _said
from garage import select as _select
from garage import status as _status
from PIL import Image
from playwright.sync_api import expect
from rings import labels as _labels
from rings import open_on_row as _ring_on
from rings import press as _press

CAMERAS = "() => window.apothecaryPictures.cameraState()"
PLACES = "() => window.apothecaryPictures.state()"


@pytest.fixture
def leaves_no_trace(page, base_url: str, picture_folder):
    """The pictures already in the folder; after the test, every picture, arrangement
    and camera it added is gone, so a later test finds the server as it would alone."""
    api = page.request
    pictures = {p["path"] for p in api.get(f"{base_url}/photos/pictures").json()}
    sites = set(api.get(f"{base_url}/photos").json())
    cameras = {(c["site"], c["name"]) for c in api.get(f"{base_url}/placed").json()["cameras"]}
    yield pictures
    for picture in api.get(f"{base_url}/photos/pictures").json():
        if picture["path"] in pictures:
            continue
        if picture["kept"]:
            api.delete(f"{base_url}/photos/pictures/{picture['path']}")
        else:
            (picture_folder / picture["path"]).unlink(missing_ok=True)
    for site in set(api.get(f"{base_url}/photos").json()) - sites:
        api.delete(f"{base_url}/photos/{site}")
    for camera in api.get(f"{base_url}/placed").json()["cameras"]:
        if (camera["site"], camera["name"]) not in cameras:
            api.delete(f"{base_url}/sites/{camera['site']}/cameras/{camera['name']}")


@pytest.fixture
def page(camera_page):
    """The fake-camera page, under the name the garage fixture expects."""
    return camera_page


def _camera(page, base_url: str, name: str) -> dict:
    return page.request.get(f"{base_url}/sites/garage/cameras/{name}").json()


def _add(page, base_url: str, host: str) -> str:
    """A camera added above ``host`` by the API, before the page is opened."""
    answer = page.request.post(f"{base_url}/sites/garage/cameras", data={"host": host})
    assert answer.status == 201, answer.text()
    return answer.json()["camera"]["name"]


def _pyramid(page, name: str):
    """Whether the camera's pyramid is drawn, or None while it has none."""
    for entry in page.evaluate(CAMERAS):
        if entry["camera"] == name:
            return entry["pyramid"]["visible"] if entry["pyramid"] else None
    return None


def _cone(page, host: str):
    """The cone of the picture drawn at ``host`` (picture_marks.js): the view it is of,
    where its lens stood, and the corners of the picture across it, in the site's frame.
    None while the place's picture has none."""
    return page.evaluate(
        "(h) => { const e = window.apothecaryPictures.state().find((s) => s.host === h);"
        " return e && e.mat && e.mat.cone ? { view: e.view, ...e.mat.cone } : null; }",
        host,
    )


def _choose_device(page, name: str) -> dict:
    """Device › this browser's camera, from the camera's own ring: the one it names."""
    (mine,) = page.evaluate("() => window.apothecaryPictureVerbs.state.cameras")
    _ring_on(page, name)
    _press(page, "Device")
    # The ring writes a label short enough for its wedge.
    (label,) = _labels(page)
    _press(page, label)
    _said(page, f"{name} is {mine['label']}")
    return mine


def _views_by(page, base_url: str, name: str) -> list:
    views = page.request.get(f"{base_url}/sites/garage/attached").json()["views"]
    return [vw for vw in views if vw["camera"] == name]


@pytest.mark.e2e
def test_a_camera_added_at_the_bench_takes_pictures_where_it_looks(
    page,
    base_url: str,
    picture_folder,
    leaves_garage_as_found,
):
    """From the bench's ring, Camera › Add here: a camera part stands above the bench,
    selected, in Contents, with its 📷 badge, its handles and its pyramid. Its Device
    is this browser's camera; Take picture by its ring, by Selected's button and by
    P each keeps a frame that lies on the bench, named for the camera; Selected
    shows its pictures, newest first, and one clicked is drawn where it landed;
    Remove takes the camera away and leaves its pictures. No site is switched."""
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    _open_garage(page, base_url)
    url = page.url

    _ring_on(page, "workbench")
    _press(page, "Camera", "Add here")
    _said(page, "above workbench, looking straight down")
    page.wait_for_function("() => /^camera_/.test(window.fractalViewer.selectedName || '')")
    name = page.evaluate("() => window.fractalViewer.selectedName")
    expect(page.locator(f"#contents-list .contents-item[data-path='{name}']")).to_be_visible()
    badge = page.locator(f".world-badge.camera-mark[data-camera='{name}']")
    expect(badge).to_be_visible(timeout=5000)
    assert page.evaluate(
        "(n) => { const v = window.fractalViewer; return !!v.cameraHandles"
        " && v.transformControls.object && v.transformControls.object.userData.camera === n; }",
        name,
    )
    page.wait_for_function(
        "(n) => window.apothecaryPictures.cameraState()"
        ".some((c) => c.camera === n && c.pyramid && c.pyramid.visible)",
        arg=name,
    )
    section = page.locator("#selected-body .camera-section")
    expect(section.locator("[data-facts='device']")).to_contain_text("none yet")
    expect(section.locator("[data-facts='lands']")).to_have_text("lands on workbench")
    assert _camera(page, base_url, name)["lands"]["host"] == "workbench"

    # Device: this browser's camera, from the camera's own ring.
    mine = _choose_device(page, name)
    expect(section.locator("[data-facts='device']")).to_have_text(mine["label"])
    assert _camera(page, base_url, name)["device"] == {"id": mine["id"], "label": mine["label"]}

    # Take picture, three ways: its ring's cell, Selected's button, and P.
    _ring_on(page, name)
    assert _labels(page) == [
        "Step in",
        "Move",
        "Why this",
        "Device",
        "Live",
        "Take picture",
        "Remove",
        "Part",
    ]
    _press(page, "Take picture")
    _said(page, f"{name}'s picture lies on workbench: Picture › Find shapes finds what is in it")
    expect(_status(page)).not_to_have_class(re.compile(r"\berror\b"))
    assert page.evaluate("() => window.fractalViewer.selectedName") == name
    expect(section.locator(".cam-take")).to_have_attribute("data-address", re.compile(r"\d+"))
    section.locator(".cam-take").click()
    page.wait_for_function(
        "(n) => window.apothecaryPictures.viewsBy(n).length === 2", arg=name, timeout=10000
    )
    page.locator("#viewer-canvas").focus()
    page.keyboard.press("p")
    page.wait_for_function(
        "(n) => window.apothecaryPictures.viewsBy(n).length === 3", arg=name, timeout=10000
    )
    views = _views_by(page, base_url, name)
    assert [vw["host"] for vw in views] == ["workbench"] * 3
    kept = {p["path"]: p for p in page.request.get(f"{base_url}/photos/pictures").json()}
    for vw in views:
        assert vw["picture"].startswith("captures/") and f"garage--{name}." in vw["picture"]
        assert kept[vw["picture"]]["camera"] == {"site": "garage", "name": name}
        assert (picture_folder / vw["picture"]).is_file()
    # The newest lies on the bench, its ▣ badge naming the camera that took it.
    page.wait_for_function(
        "(id) => window.apothecaryPictures.state().some((e) => e.host === 'workbench' && e.view === id)",
        arg=views[-1]["id"],
    )
    expect(page.locator(".world-badge.place-mark[data-host='workbench']")).to_contain_text(
        f"by {name}"
    )
    # And stands in its cone, from the spot it was taken at: across it and facing the
    # lens, part-way down to the bench. The camera looks straight down, so it lies level.
    cone = _cone(page, "workbench")
    assert cone and cone["view"] == views[-1]["id"]
    cam = _camera(page, base_url, name)
    assert cone["lens"] == pytest.approx(cam["position"])
    lens, top = cam["position"][2], cam["lands"]["point"][2]
    assert top < lens
    for corner in cone["corners"]:
        assert corner[2] == pytest.approx(lens - 0.4 * (lens - top), abs=0.5)
    across = [c[:2] for c in cone["corners"]]
    assert min(x for x, _ in across) < cam["position"][0] < max(x for x, _ in across)
    assert min(y for _, y in across) < cam["position"][1] < max(y for _, y in across)

    # Selected's thumbnails: newest first, the drawn one marked; the oldest clicked
    # is drawn on the bench, and the camera stays selected.
    thumbs = section.locator(".camera-thumbs .cam-thumb")
    expect(thumbs).to_have_count(3)
    assert thumbs.evaluate_all("(ts) => ts.map((t) => t.dataset.view)") == [
        vw["id"] for vw in reversed(views)
    ]
    expect(thumbs.first).to_have_class(re.compile(r"\bdrawn\b"))
    thumbs.last.click()
    page.wait_for_function(
        "(id) => window.apothecaryPictures.state().some((e) => e.host === 'workbench' && e.view === id)",
        arg=views[0]["id"],
    )
    expect(section.locator(".camera-thumbs .cam-thumb").last).to_have_class(
        re.compile(r"\bdrawn\b")
    )
    assert page.evaluate("() => window.fractalViewer.selectedName") == name
    # The cone is the picture's: of the one drawn on the bench, there when the camera
    # is not selected, as the pyramid is not, and where it was taken from when the
    # camera has moved away.
    assert _cone(page, "workbench")["view"] == views[0]["id"]
    _select(page, "workbench")
    assert _pyramid(page, name) is False
    stood = cam["position"]
    away = [stood[0] + 200.0, stood[1], stood[2] + 150.0]
    moved = page.request.put(
        f"{base_url}/sites/garage/cameras/{name}/pose", data={"position": away}
    )
    assert moved.ok and moved.json()["camera"]["position"] == away
    page.evaluate("() => window.apothecaryPictures.refresh()")
    page.wait_for_function(
        "([n, x]) => (window.apothecaryPictures.camera(n) || {}).position?.[0] === x",
        arg=[name, away[0]],
    )
    assert _cone(page, "workbench")["lens"] == pytest.approx(stood)

    # Remove: the camera goes, its pictures stay, and so does the page.
    _ring_on(page, name)
    _press(page, "Remove", "again to remove")
    _said(page, f"removed {name}; the pictures it took, and the pieces made from them, stay")
    expect(badge).to_have_count(0, timeout=5000)
    expect(page.locator(f"#contents-list .contents-item[data-path='{name}']")).to_have_count(0)
    assert page.request.get(f"{base_url}/sites/garage/cameras/{name}").status == 404
    assert len(page.request.get(f"{base_url}/sites/garage/attached").json()["views"]) >= 3
    assert page.url == url
    assert errors == []


def _tick(page, layer: str):
    """A layer's Shown tick in the Layers window."""
    return page.locator(
        f".panel[data-panel='layers'] input[data-layer='{layer}'][data-kind='shown']"
    )


def _mat(page, host: str) -> dict:
    """The mat drawn at ``host``: whether it is drawn at all, and what of it its layers
    leave drawn."""
    mat = next(e for e in page.evaluate(PLACES) if e["host"] == host)["mat"]
    return {"mat": mat["visible"], **mat["drawn"]}


def _live(page, name: str) -> dict:
    live = next(c for c in page.evaluate(CAMERAS) if c["camera"] == name)["live"]
    return {"live": live["visible"], **live["drawn"]}


@pytest.mark.e2e
def test_a_picture_its_shapes_its_cone_and_live_video_are_each_a_layer(
    page,
    base_url: str,
    picture_folder,
    leaves_garage_as_found,
):
    """A picture laid on the bench, the shapes found in it and its cone are three of the
    Layers window's rows, and live video a fourth. Each Shown tick hides its own and
    leaves the others: the cone stands with its picture hidden, and a hidden shape is
    not picked. Live video's cone starts where the camera stands."""
    name = _add(page, base_url, "workbench")
    _open_garage(page, base_url)
    page.wait_for_function("(n) => window.apothecaryPictures.camera(n) !== null", arg=name)
    _choose_device(page, name)
    _ring_on(page, name)
    _press(page, "Take picture")
    _said(page, f"{name}'s picture lies on workbench")
    _ring_on(page, "workbench")
    _press(page, "Picture", "Find shapes")
    _said(page, "found at workbench")
    page.wait_for_function(
        "() => window.apothecaryPictures.state().some((e) => e.host === 'workbench' && e.outlines.length)",
        timeout=10000,
    )
    windows.from_the_windows_menu(page, "layers")
    whole = _mat(page, "workbench")
    found = whole["shapes"]
    assert whole == {"mat": True, "picture": True, "shapes": found, "cone": True} and found
    picks = "() => window.apothecaryPictures.pickables().length"
    assert page.evaluate(picks) > 1  # the mat, and a shape at least

    _tick(page, "picture-cones").uncheck()
    _said(page, "Picture cones: hidden")
    assert _mat(page, "workbench") == {**whole, "cone": False}
    _tick(page, "picture-shapes").uncheck()
    _said(page, "Picture shapes: hidden")
    assert _mat(page, "workbench") == {**whole, "cone": False, "shapes": 0}
    assert page.evaluate(picks) == 1  # the mat alone: a click passes through a hidden shape
    _tick(page, "pictures").uncheck()
    _said(page, "Pictures: hidden")
    assert _mat(page, "workbench") == {"mat": False, "picture": False, "shapes": 0, "cone": False}
    assert page.evaluate(picks) == 0
    # The cone alone: it stands where the picture was taken with the picture not drawn.
    _tick(page, "picture-cones").check()
    assert _mat(page, "workbench") == {"mat": True, "picture": False, "shapes": 0, "cone": True}
    _tick(page, "pictures").check()
    _tick(page, "picture-shapes").check()
    assert _mat(page, "workbench") == whole

    # Live: the video where the camera looks, in its cone from where the camera stands.
    _ring_on(page, name)
    _press(page, "Live")
    _said(page, f"{name} is live where it looks")
    page.wait_for_function(
        "(n) => window.apothecaryPictures.cameraState().some((c) => c.camera === n && c.live && c.live.visible)",
        arg=name,
        timeout=8000,
    )
    assert _live(page, name) == {"live": True, "video": True, "cone": True}
    live = next(c for c in page.evaluate(CAMERAS) if c["camera"] == name)["live"]
    assert live["cone"]["lens"] == pytest.approx(_camera(page, base_url, name)["position"])
    _tick(page, "video").uncheck()
    _said(page, "Live video: hidden")
    assert _live(page, name) == {"live": True, "video": False, "cone": True}
    _tick(page, "picture-cones").uncheck()
    assert _live(page, name) == {"live": False, "video": False, "cone": False}
    _tick(page, "video").check()
    assert _live(page, name) == {"live": True, "video": True, "cone": False}
    _tick(page, "picture-cones").check()
    _ring_on(page, name)
    _press(page, "Still")
    _said(page, f"{name}: still again")


MESH = (
    "(n) => { const m = window.fractalViewer.meshByName[n];"
    " return m ? { visible: m.visible, inScene: !!m.parent } : null; }"
)


@pytest.mark.e2e
def test_a_camera_removed_from_sites_pinned_leaves_the_tree_and_the_world(
    page,
    base_url: str,
    leaves_garage_as_found,
):
    """Site's Pinned takes a camera back as its own ring's Remove does: at once, and
    without the site loaded again, its row leaves Site's tree, its body and its badge
    leave the world, and it is no longer selected; its pictures stay. The ring's
    Remove is held to the same by the test above."""
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    name = _add(page, base_url, "workbench")
    _open_garage(page, base_url)
    _select(page, name)
    row = page.locator(f"#contents-list .contents-item[data-path='{name}']")
    badge = page.locator(f".world-badge.camera-mark[data-camera='{name}']")
    expect(badge).to_be_visible(timeout=5000)
    assert page.evaluate(MESH, name) == {"visible": True, "inScene": True}
    url = page.url
    loads = []
    page.on(
        "request",
        lambda r: loads.append(r.url) if r.url.split("?")[0].endswith("/sites/garage") else None,
    )

    pinned = windows.panel(page, "pinned")
    windows.show(page, "pinned")
    camera_row = pinned.locator(".pin-row.camera", has_text=f"garage › {name}")
    expect(camera_row).to_have_count(1, timeout=5000)
    camera_row.locator(".pinned-camera-remove").click()
    _said(page, f"garage › {name} removed; the pictures it took stay")

    expect(row).to_have_count(0, timeout=5000)
    expect(badge).to_have_count(0, timeout=5000)
    assert page.evaluate(MESH, name) is None
    assert page.evaluate("() => window.fractalViewer.selectedName") is None
    expect(page.locator("#selected-body")).to_contain_text("Click a piece to select it")
    expect(pinned.locator("#pinned-list")).to_contain_text("none pinned")
    assert page.request.get(f"{base_url}/sites/garage/cameras/{name}").status == 404
    assert page.url == url and loads == [], loads
    assert errors == []


# Where the head of each of the six move arrows of the selected camera is on the page: half
# a handle's unit from the lens, along each of the scene's axes.
ARROW_HEADS = """() => {
    const v = window.fractalViewer, g = v.cameraHandles, rect = v.canvas.getBoundingClientRect();
    const tips = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]];
    return tips.map(([x, y, z]) => {
        const at = g.position.clone();
        at.x += x * 0.5 * g.scale.x; at.y += y * 0.5 * g.scale.x; at.z += z * 0.5 * g.scale.x;
        at.project(v.camera);
        return [rect.left + (at.x + 1) / 2 * rect.width, rect.top + (1 - at.y) / 2 * rect.height];
    });
}"""
# What a press where the pointer was last moved takes: "move", "turn", "tilt" or null.
TAKES = "([x, y]) => window.fractalViewer.handleUnder({ clientX: x, clientY: y })"


def _over_each_arrow(page) -> list:
    """What a press takes at the head of each move arrow, the pointer brought there."""
    taken = []
    for at in page.evaluate(ARROW_HEADS):
        page.mouse.move(*at, steps=2)
        taken.append(page.evaluate(TAKES, at))
    return taken


@pytest.mark.e2e
def test_a_cameras_ring_and_arc_stand_clear_of_its_move_arrows(
    page,
    base_url: str,
    leaves_garage_as_found,
):
    """A selected camera wears its move arrows, its turn ring and its tilt arc at once.
    The ring and the arc stand outside the arrows' reach, and where one passes in front
    of an arrow on the screen the arrow has the press. So a press on an arrow's head
    moves the camera and is never a turn or a tilt: looking straight down as it is
    added, and turned and tilted. The ring and the arc are still pressed elsewhere."""
    name = _add(page, base_url, "workbench")
    _open_garage(page, base_url)
    _select(page, name)
    page.wait_for_function(
        "(n) => window.fractalViewer.cameraHandles?.userData.camera === n", arg=name
    )
    radii = page.evaluate(
        "() => { const u = window.fractalViewer.cameraHandles.userData;"
        " return [u.turnRadius, u.tiltRadius, u.arrowReach]; }"
    )
    assert radii[0] > radii[2] and radii[1] > radii[2], radii
    assert _over_each_arrow(page) == ["move"] * 6
    for pose in ({"turn": 90.0, "tilt": 90.0}, {"turn": 45.0, "tilt": 30.0}):
        assert page.request.put(f"{base_url}/sites/garage/cameras/{name}/pose", data=pose).ok
        page.evaluate("() => window.apothecaryPictures.refresh()")
        page.wait_for_function(
            "([n, t]) => (window.apothecaryPictures.camera(n) || {}).tilt === t",
            arg=[name, pose["tilt"]],
        )
        _select(page, "workbench")
        _select(page, name)
        page.wait_for_function(
            "(n) => window.fractalViewer.cameraHandles?.userData.camera === n", arg=name
        )
        assert _over_each_arrow(page) == ["move"] * 6, pose
    # The ring and the arc, away from the arrows: a quarter of the way round each.
    for kind, at in (("turn", 135), ("tilt", 60)):
        point = page.evaluate(HANDLE_AT, [kind, at])
        page.mouse.move(*point, steps=2)
        assert page.evaluate(TAKES, point) == kind


DEPTH = "() => window.apothecaryWorldHistory.depth()"


@pytest.mark.e2e
def test_ctrl_z_takes_back_an_aim_a_move_and_a_layer_and_ctrl_shift_z_puts_them_again(
    page,
    base_url: str,
    leaves_garage_as_found,
):
    """What is done in the world is one history. A camera turned by its ring, moved by a
    number typed in Selected, and a layer hidden are three things done. Ctrl+Z takes
    them back newest first, each as the server keeps it, and Ctrl+Shift+Z puts them
    again. Past the oldest, the status line says there is nothing to undo."""
    name = _add(page, base_url, "workbench")
    _open_garage(page, base_url)
    _select(page, name)
    page.wait_for_function(
        "(n) => window.fractalViewer.cameraHandles?.userData.camera === n", arg=name
    )
    start = _camera(page, base_url, name)
    assert page.evaluate(DEPTH) == {"undo": 0, "redo": 0}

    def posed(by: dict) -> None:
        """The camera, as the server keeps it, stands so."""
        for _ in range(40):
            now = _camera(page, base_url, name)
            if all(now[k] == pytest.approx(v, abs=6) for k, v in by.items()):
                return
            page.wait_for_timeout(250)
        raise AssertionError((by, now))

    # An aim: a quarter turn by the ring.
    with page.expect_response(lambda r: r.url.endswith(f"/cameras/{name}/pose")):
        _drag(page, "turn", [0, -30, -60, -90])
    posed({"turn": 270})
    # A move: 100 mm along X, typed in Selected.
    x = start["position"][0]
    box = page.locator("#selected-body #pos-x")
    expect(box).to_be_visible()
    with page.expect_response(lambda r: r.url.endswith("/sites/garage/layout")):
        box.fill(str(x + 100))
        box.press("Tab")
    posed({"position": [x + 100, start["position"][1], start["position"][2]]})
    # A layer hidden.
    page.evaluate("() => window.fractalViewer.pickScope.setShown('picture-cones', false)")
    assert page.evaluate(DEPTH) == {"undo": 3, "redo": 0}

    shown = "() => window.fractalViewer.pickScope.isShown('picture-cones')"
    canvas = page.locator("#viewer-canvas")
    canvas.focus()
    page.keyboard.press("Control+z")
    _said(page, "Undid: Picture cones: hidden")
    assert page.evaluate(shown) is True
    page.keyboard.press("Control+z")
    _said(page, f"Undid: {name} moved to")
    posed({"position": start["position"], "turn": 270})
    page.keyboard.press("Control+z")
    _said(page, f"Undid: {name} turned to")
    posed({"position": start["position"], "turn": start["turn"]})
    assert page.evaluate(DEPTH) == {"undo": 0, "redo": 3}
    page.keyboard.press("Control+z")
    _said(page, "Nothing to undo (Ctrl+Z)")

    page.keyboard.press("Control+Shift+z")
    _said(page, f"Redid: {name} turned to")
    posed({"turn": 270})
    page.keyboard.press("Control+Shift+z")
    _said(page, f"Redid: {name} moved to")
    posed({"position": [x + 100, start["position"][1], start["position"][2]], "turn": 270})
    page.keyboard.press("Control+y")
    _said(page, "Redid: Picture cones: hidden")
    assert page.evaluate(shown) is False
    assert page.evaluate(DEPTH) == {"undo": 3, "redo": 0}
    # A new thing done empties what could be put again.
    page.keyboard.press("Control+z")
    page.evaluate("() => window.fractalViewer.pickScope.setShown('pictures', false)")
    assert page.evaluate(DEPTH) == {"undo": 3, "redo": 0}
    page.evaluate("() => window.fractalViewer.pickScope.reset()")


@pytest.mark.e2e
def test_a_cameras_ring_and_arc_turn_and_tilt_it_and_its_picture_lies_as_the_server_lays_it(
    page,
    base_url: str,
    leaves_garage_as_found,
):
    """The selected camera's turn ring and tilt arc: dragged, the camera turns or tilts
    as the pointer goes, its pyramid with it, and on release the pose is the
    server's; nothing else is selected or moved. A picture taken tilted lies where
    the server lays it: the mat's corners on the page are the server's corners."""
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    name = _add(page, base_url, "workbench")
    _open_garage(page, base_url)
    _select(page, name)
    page.wait_for_function(
        "(n) => window.fractalViewer.cameraHandles?.userData.camera === n", arg=name
    )
    assert _pyramid(page, name) is True
    ends = lambda: next(c for c in page.evaluate(CAMERAS) if c["camera"] == name)["pyramid"]["ends"]  # noqa: E731
    straight_down = ends()

    # A quarter turn clockwise, seen from above: the picture's top goes from +y to +x,
    # away from the wall behind the bench.
    with page.expect_response(lambda r: r.url.endswith(f"/cameras/{name}/pose")) as posed:
        _drag(page, "turn", [0, -30, -60, -90])
    assert posed.value.ok
    turned = _camera(page, base_url, name)
    assert turned["turn"] == pytest.approx(270, abs=6), turned
    assert turned["tilt"] == 0
    _said(page, f"{name} turned to")
    assert page.evaluate("() => window.fractalViewer.selectedName") == name
    # Straight down, a turn spins the picture about its middle: the same patch, turned.
    page.wait_for_function(
        "(n) => window.fractalViewer.cameraHandles?.userData.camera === n", arg=name
    )

    # Tilted toward the picture's top, from the knob straight below the lens.
    with page.expect_response(lambda r: r.url.endswith(f"/cameras/{name}/pose")) as posed:
        _drag(page, "tilt", [0, 10, 20, 30])
    assert posed.value.ok
    tilted = _camera(page, base_url, name)
    assert tilted["tilt"] == pytest.approx(30, abs=6), tilted
    assert tilted["lands"] is not None, tilted
    assert tilted["turn"] == pytest.approx(turned["turn"])
    _said(page, f"{name} tilted")
    page.wait_for_function("(n) => window.apothecaryPictures.camera(n).tilt > 0", arg=name)
    assert ends() != straight_down
    assert _pyramid(page, name) is True

    # A picture taken tilted: the page lays its corners where the server does.
    _choose_device(page, name)
    page.locator("#selected-body .camera-section .cam-take").click()
    page.wait_for_function(
        "(n) => window.apothecaryPictures.viewsBy(n).length === 1", arg=name, timeout=10000
    )
    (view,) = _views_by(page, base_url, name)
    assert view["host"] == tilted["lands"]["host"]
    assert view["taken"]["tilt"] == pytest.approx(tilted["tilt"])
    page.wait_for_function(
        "(id) => window.apothecaryPictures.state().some((e) => e.view === id && e.mat)",
        arg=view["id"],
    )
    drawn = next(e for e in page.evaluate(PLACES) if e["view"] == view["id"])
    server = view["mat"]["corners"]
    assert all(c is not None for c in server), server
    for got, want in zip(drawn["mat"]["corners"], server, strict=True):
        assert got[:2] == pytest.approx(want[:2], abs=0.5), (drawn["mat"]["corners"], server)
    # Tilted, it is no rectangle: the far edge is the wider.
    near = abs(server[2][0] - server[3][0]) + abs(server[2][1] - server[3][1])
    far = abs(server[0][0] - server[1][0]) + abs(server[0][1] - server[1][1])
    assert far > near * 1.05, server
    assert errors == []


@pytest.mark.e2e
def test_a_device_is_one_cameras_at_a_time(
    page,
    base_url: str,
    leaves_garage_as_found,
):
    """Device › this browser's camera, chosen for a second camera, is taken off the
    first: the status says so, the first says it has no device, in Selected and on
    its badge."""
    first = _add(page, base_url, "workbench")
    second = _add(page, base_url, "printer_1")
    _open_garage(page, base_url)
    _choose_device(page, first)
    mine = _choose_device(page, second)
    expect(_status(page)).to_contain_text(f", taken off {first}")
    assert _camera(page, base_url, first)["device"] is None
    assert _camera(page, base_url, second)["device"]["id"] == mine["id"]
    expect(page.locator(f".world-badge.camera-mark[data-camera='{first}']")).to_contain_text(
        "no device yet"
    )
    _select(page, first)
    expect(page.locator("#selected-body .camera-section [data-facts='device']")).to_contain_text(
        "none yet"
    )


@pytest.mark.e2e
def test_a_cameras_pyramid_shows_while_it_is_selected_or_live(
    page,
    base_url: str,
    leaves_garage_as_found,
):
    """Unselected, a camera is its body and its latest picture; selected, or live, its
    pyramid shows from its lens to where it looks. Live, Selected shows its video."""
    name = _add(page, base_url, "workbench")
    _open_garage(page, base_url)
    page.wait_for_function("(n) => window.apothecaryPictures.camera(n) !== null", arg=name)
    assert _pyramid(page, name) is False
    _select(page, name)
    assert _pyramid(page, name) is True
    _select(page, "workbench")
    assert _pyramid(page, name) is False

    _choose_device(page, name)
    _ring_on(page, name)
    _press(page, "Live")
    _said(page, f"{name} is live where it looks")
    page.wait_for_function(
        "(n) => window.apothecaryPictures.cameraState().some((c) => c.camera === n && c.live && c.live.visible)",
        arg=name,
        timeout=8000,
    )
    expect(page.locator("#selected-body .camera-section video.camera-preview")).to_be_visible()
    _select(page, "workbench")
    assert _pyramid(page, name) is True  # live, so shown
    _ring_on(page, name)
    _press(page, "Still")
    _said(page, f"{name}: still again")
    _select(page, "workbench")
    assert _pyramid(page, name) is False


@pytest.mark.e2e
def test_part_edit_on_a_camera_opens_its_numbers_in_selected(
    page,
    base_url: str,
    leaves_garage_as_found,
):
    """Part › Edit on a camera: its position, turn, tilt and field of view in
    Selected's editor, under its camera section; a tilt staged and applied is the
    camera's, and its pyramid follows."""
    name = _add(page, base_url, "workbench")
    _open_garage(page, base_url)
    _ring_on(page, name)
    _press(page, "Part", "Edit")
    _said(page, f"Editing {name}: its numbers are in Parameters, Apply and Revert in Selected")
    params = page.locator("#part-params")
    expect(params.locator(".param")).to_have_count(6, timeout=10000)
    fields = params.locator(".param").evaluate_all("(ps) => ps.map((p) => p.dataset.field)")
    assert sorted(fields) == ["fov", "tilt", "turn", "x", "y", "z"]
    expect(page.locator("#part-scad")).to_have_count(0)
    section = page.locator("#selected-body .camera-section")
    assert section.evaluate(
        "(el) => !!(el.compareDocumentPosition(document.getElementById('part-params')) & Node.DOCUMENT_POSITION_FOLLOWING)"
    )
    tilt = params.locator(".param[data-field='tilt'] input[type=range]").evaluate(
        "(el) => { el.value = 25; el.dispatchEvent(new Event('input')); return Number(el.value); }"
    )
    expect(page.locator("#stage-summary")).to_contain_text("1 change staged, valid", timeout=10000)
    page.locator("#apply-btn").click()
    _said(page, f"{name} set: its next picture lands on")
    assert _camera(page, base_url, name)["tilt"] == pytest.approx(tilt)
    page.wait_for_function("(n) => window.apothecaryPictures.camera(n).tilt > 0", arg=name)
    # The editor reads the camera as it is now: nothing staged.
    expect(page.locator("#stage-summary")).to_have_text("No staged changes", timeout=10000)


@pytest.mark.e2e
def test_pictures_are_grouped_by_the_camera_that_took_them(
    page,
    base_url: str,
    picture_folder,
    leaves_garage_as_found,
):
    """Pictures shows thumbnails, grouped by camera: this site's cameras first, each
    with the frames it took, and the pictures no camera took -- added, and the
    folder's own -- last."""
    Image.new("RGB", (64, 48), (200, 180, 120)).save(picture_folder / "loose_on_the_bench.png")
    try:
        name = _add(page, base_url, "workbench")
        _open_garage(page, base_url)
        _choose_device(page, name)
        _select(page, name)
        page.locator("#selected-body .camera-section .cam-take").click()
        page.wait_for_function(
            "(n) => window.apothecaryPictures.viewsBy(n).length === 1", arg=name, timeout=10000
        )
        page.evaluate("() => window.apothecaryPanels.open('pictures')")
        panel = page.locator(".panel[data-panel='pictures']")
        groups = panel.locator(".picture-group")
        expect(groups.first).to_have_attribute("data-camera", f"garage/{name}", timeout=10000)
        expect(groups.first.locator(".picture-group-title")).to_contain_text(name)
        expect(groups.first.locator(".picture-tile")).to_have_count(1)
        expect(groups.first.locator(".picture-tile img")).to_have_count(1)
        loose = groups.last
        expect(loose).to_have_attribute("data-camera", "")
        expect(loose.locator(".picture-group-title")).to_have_text(
            re.compile(r"^No camera: added by hand, or the folder's own \d+$")
        )
        expect(loose.locator(".picture-tile", has_text="loose_on_the_bench.png")).to_have_count(1)
    finally:
        (picture_folder / "loose_on_the_bench.png").unlink(missing_ok=True)


@pytest.mark.e2e
def test_gather_says_what_it_refused_and_what_it_set_aside(
    page, base_url: str, picture_folder, leaves_no_trace
):
    """Forty-one ticked pictures are refused with the server's sentence; a file that
    will not open is listed as set aside, with its reason, beside what was gathered."""
    for i in range(41):
        Image.new("L", (64, 48), 200 + i).save(picture_folder / f"pile_{i:02}.png")
    (picture_folder / "broken.png").write_bytes(b"not a picture at all")
    page.goto(f"{base_url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    # The canvas ring's Pictures › Gather opens Pictures with its gathering section
    # unfolded and gathers what is ticked: nothing yet, which it refuses.
    rings.on_world(page, "Pictures", "Gather", at=(8, 8))
    # Gather, a window beside Pictures, in front.
    panel = windows.panel(page, "gather")
    expect(panel).to_be_visible(timeout=3000)
    expect(windows.tab(page, "gather")).to_have_class(re.compile(r"\blm_active\b"))
    expect(page.locator("#status")).to_contain_text("tick at least two pictures to gather")
    expect(panel.locator("#pic-list .pic")).to_have_count(len(leaves_no_trace) + 42, timeout=5000)

    panel.locator("#pic-all").check()
    panel.locator("#pic-gather").click()
    expect(panel.locator("#gather-out .bad")).to_contain_text(
        "is too many: every pair is compared, so 40 is the most", timeout=10000
    )

    panel.locator("#pic-all").uncheck()
    for name in ("pile_00.png", "pile_01.png", "broken.png"):
        panel.locator(f"#pic-list input[value='{name}']").check()
    panel.locator("#pic-gather").click()
    # Blank, the two piles are set aside too: for too few shapes, and still opened.
    unopened = panel.locator("#gather-out .aside", has_text="broken")
    expect(unopened).to_contain_text("broken: the finder could not read it", timeout=20000)
    expect(panel.locator("#gather-out .aside")).to_have_count(3)
    expect(panel.locator("#gather-out")).to_contain_text("Groups")
