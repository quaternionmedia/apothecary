"""The page as the server answers it, through the page's own controls: Apply off up
front where this OpenSCAD cannot build a part, the server's integers, choices and groups
drawn, a saved variant renamed, duplicated, restored from its history, deleted to the
trash and back, and the trash emptied only when asked twice, in the part's Variants
window, which alone lists them and which the ring's cells and a Save open; two variants
compared, overlaid and side by side, with what differs, the part's own mesh hidden under
the comparison and under its shell's layer each on its own; a render waiting its turn said
to be queued; Download SCAD giving the edit; and Slice and the readiness checklist
following the variant drawn. A part in a submodule, edited as its overlay, is
tests/e2e/test_text_tied.py's.

The server is this module's own: the OpenSCAD every test server runs, a variant
cache of its own, the simulated printer idle and pinned to printer_1's mainboard,
and the scripted OrcaSlicer of the unit tests. What no OpenSCAD here can make --
OpenSCAD's queue holding a render back -- is said to the page by answering its own
requests (Playwright's route): the page draws what it is told.
"""

from __future__ import annotations

import json
import re
import shutil
import time

import httpx
import part_editing
import pytest
import rings
import windows
from boards import BOARD, PRINTER
from garage import status as _status
from playwright.sync_api import Page, expect
from rings import press as _press
from slicer_helpers import write_fake_orcaslicer
from viewer_ready import origin, settled

from apothecary.projects.parts.calibration_cube import DEFAULT as CUBE
from apothecary.projects.parts.stl_renderer import params_sidecar_path

PART = "calibration_cube"
TALLER = "translate([0, 0, size]) cube(size / 2);"


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    """The module's server's cache and state folder."""
    return tmp_path_factory.mktemp("part-answers")


@pytest.fixture(scope="module")
def url(start_server, every_stl_built, tmp_path_factory, folder):
    real = every_stl_built()["path"]
    if not real:
        pytest.skip("OpenSCAD not installed")
    orca = write_fake_orcaslicer(tmp_path_factory.mktemp("orca"))
    url = start_server(
        {
            "APOTHECARY_OPENSCAD": real,
            "APOTHECARY_CACHE_DIR": str(folder / "cache"),
            "APOTHECARY_STATE_DIR": str(folder / "state"),
            "APOTHECARY_SIMULATED_PRINTER": "idle",
            "APOTHECARY_ORCASLICER": str(orca),
            "FAKE_ORCA_LAYERS": "5",
            "FAKE_ORCA_DWELL": "10",
        }
    )
    with httpx.Client(base_url=url, timeout=15.0) as http:
        http.post("/firmware/devices/identify", json={"port": PRINTER}).raise_for_status()
        http.put(
            f"/sites/garage/nodes/{BOARD}/device", json={"identity": PRINTER}
        ).raise_for_status()
    return url


@pytest.fixture
def cube_as_it_was():
    stl = CUBE.get_stl_output_path()
    files = (stl, params_sidecar_path(stl))
    kept = {path: path.read_bytes() for path in files if path.exists()}
    yield
    for path in files:
        if path in kept:
            path.write_bytes(kept[path])
        else:
            path.unlink(missing_ok=True)


@pytest.fixture
def variants_cleared(url):
    """After the test, none of the part's variants saved and none in its trash: the next
    test of the module's server starts from none, as the tests before it leave it."""
    yield
    with httpx.Client(base_url=url, timeout=15.0) as http:
        for variant in http.get(f"/parts/{PART}/saved").json():
            http.delete(f"/parts/{PART}/saved/{variant['name']}").raise_for_status()
        http.delete(f"/parts/{PART}/trash", params={"confirm": "true"}).raise_for_status()


@pytest.fixture
def cabinet_cleared(url, folder):
    """After the test, nothing in the part's cabinet: no piece made of it is listed for
    the tests after it."""
    yield
    shutil.rmtree(folder / "state" / "cabinet" / PART, ignore_errors=True)


def _made(http: httpx.Client, variant: str) -> str:
    """The cube's cached variant ``variant`` sliced for printer_1, and the piece's drawer
    opened, as filing something of a piece printed from its slice opens it: the drawer's
    id. The scripted slicer writes the same G-code whatever it slices, so a second slice
    is the same kept file, and the same drawer."""
    body = {"part": PART, "site": "garage", "printer": "printer_1", "variant": variant}
    task = http.post("/slicer/slice", json=body)
    task.raise_for_status()
    task = task.json()
    deadline = time.monotonic() + 60
    while task["status"] == "running" and time.monotonic() < deadline:
        time.sleep(0.1)
        task = http.get(f"/slicer/tasks/{task['id']}").json()
    assert task["status"] == "succeeded", task["lines"]
    file_id = task["slice"]["record"]["file_id"]
    drawer = http.post(f"/cabinet/{PART}/drawers", json={"file_id": file_id})
    drawer.raise_for_status()
    return drawer.json()["id"]


def _open(page: Page, url: str, site: str = "apothecary", part: str = PART) -> None:
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(f"{url}/viewer/sites/{site}")
    expect(page.locator("#status")).to_contain_text("Loaded", timeout=20000)
    page.wait_for_function(
        f"() => {{ const m = window.fractalViewer.meshByName['{part}'];"
        " return m && !m.userData.isPlaceholder; }",
        timeout=60000,
    )
    settled(page)


def _ring(page: Page, part: str, *labels: str) -> None:
    rings.on_row(page, part, *labels)


def _edit(page: Page, part: str = PART) -> None:
    part_editing.edit(page, part)


def _save(page: Page, url: str, name: str, scad: str | None = None, params=None) -> None:
    body = {"name": name, "params": params or {}}
    if scad is not None:
        body["scad"] = scad
    answer = page.request.post(f"{url}/parts/{PART}/saved", data=body)
    assert answer.ok, answer.text()


# The part's saved variants: the list in its Variants window, and the window.
SAVED = "#part-saved"
VARIANTS = "part-variants"


def _row(page: Page, name: str):
    return page.locator(f"{SAVED} .saved-row[data-variant='{name}']")


def _variants(page: Page) -> None:
    """The Variants window's tab pressed: its list in front of Parameters."""
    windows.show(page, VARIANTS)
    expect(page.locator(SAVED)).to_be_visible()


def _manage(page: Page, name: str):
    """The variant's row in the Variants window's list, its ⋯ unfolded."""
    row = _row(page, name)
    expect(row).to_be_visible(timeout=15000)
    if row.locator(".variant-manage").is_hidden():
        row.locator(".variant-more").click()
    return row


# --- what this OpenSCAD can build, and the server's own fields -----------------------


@pytest.mark.e2e
def test_apply_is_off_up_front_where_this_openscad_cannot_build_the_part(page: Page, url):
    """gridfinity needs a newer OpenSCAD than the one these servers run: its editor says
    so when it opens, and Apply stays off whatever is staged. Its whole numbers step by
    one, its choices are drop-downs, and its hole options are a group of their own
    described fields."""
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    _open(page, url)
    _edit(page, "gridfinity")
    note = page.locator("#part-build-note")
    expect(note).to_be_visible()
    expect(note).to_contain_text("Apply is off: needs OpenSCAD")
    gridx = page.locator("#part-params > .param[data-field='gridx']")
    assert gridx.locator(".param-slider").get_attribute("step") == "1"
    gridx.locator(".param-number").fill("4")
    expect(page.locator("#stage-summary")).to_contain_text("1 change staged, valid", timeout=10000)
    expect(page.locator("#apply-btn")).to_be_disabled()
    expect(page.locator("#apply-btn")).to_have_attribute(
        "title", re.compile(r"^Disabled: this OpenSCAD cannot build it: needs OpenSCAD")
    )
    define = page.locator("#part-params > .param[data-field='gridz_define'] select.param-choice")
    expect(define.locator("option")).to_have_count(4)
    group = page.locator("#part-params > .param[data-field='hole_options']")
    # A sub-field's caption is its line's tooltip, drawn under it while it has the focus.
    sub = group.locator(".param.sub").first
    expect(sub.locator(".caption")).to_be_hidden()
    sub.locator("input, select").first.focus()
    expect(sub.locator(".caption")).to_be_visible()
    # Part › Apply says why, rather than a refusal after a render was asked for.
    _ring(page, "gridfinity", "Part", "Apply")
    expect(_status(page)).to_contain_text("gridfinity: needs OpenSCAD", timeout=10000)
    assert errors == []


# --- saved variants, managed -----------------------------------------------------------


@pytest.mark.e2e
def test_a_saved_variant_is_renamed_duplicated_restored_deleted_and_the_trash_emptied_twice_asked(
    page: Page, url, cube_as_it_was
):
    own = CUBE.source_file.read_text()
    _save(page, url, "first", own.rstrip("\n") + "\n" + TALLER + "\n", {"size": 12})
    _save(page, url, "first", own.rstrip("\n") + "\n" + TALLER + "\n", {"size": 14})
    _open(page, url)
    _edit(page)
    expect(page.locator(".scad-editor .cm-content")).to_be_visible(timeout=20000)
    _variants(page)

    # Duplicated, then the copy renamed: each under the name typed beside it.
    row = _manage(page, "first")
    row.locator(".variant-to").fill("second")
    row.locator(".variant-duplicate").click()
    expect(_status(page)).to_contain_text("second is a copy of first", timeout=15000)
    row = _manage(page, "second")
    row.locator(".variant-to").fill("third")
    row.locator(".variant-rename").click()
    expect(_status(page)).to_contain_text("second is called third now", timeout=15000)
    expect(_row(page, "second")).to_have_count(0)
    expect(_row(page, "third")).to_be_visible()

    # first's history: its two saves, the older restored -- a new save of it.
    row = _manage(page, "first")
    row.locator(".variant-history").click()
    history = row.locator(".history-row")
    expect(history).to_have_count(2, timeout=15000)
    expect(history.first).to_have_class(re.compile(r"\bcurrent\b"))
    expect(history.nth(1).locator(".saved-numbers")).to_contain_text("size 12")
    history.nth(1).locator(".variant-restore").click()
    expect(_status(page)).to_contain_text("first is as it was at", timeout=15000)
    expect(_manage(page, "first").locator(".history-row")).to_have_count(3)
    saved = page.request.get(f"{url}/parts/{PART}/saved/first").json()
    assert saved["params"] == {"size": 12}

    # Deleted: to the trash, which Deleted lists; restored from there.
    _manage(page, "third").locator(".variant-delete").click()
    expect(_status(page)).to_contain_text("third moved to the trash", timeout=15000)
    trash = page.locator(f"{SAVED} details.variant-trash")
    expect(trash.locator("summary")).to_have_text("Deleted (1)")
    trash.locator("summary").click()
    trash.locator(".trash-row[data-variant='third'] .trash-restore").click()
    expect(_status(page)).to_contain_text("third is back among the variants", timeout=15000)
    expect(_row(page, "third")).to_be_visible()

    # Deleted for good only when asked twice; and the trash emptied the same way.
    _manage(page, "third").locator(".variant-delete").click()
    expect(_status(page)).to_contain_text("third moved to the trash", timeout=15000)
    trash = page.locator(f"{SAVED} details.variant-trash")
    forget = trash.locator(".trash-row[data-variant='third'] .trash-forget")
    forget.click()
    expect(_status(page)).to_contain_text("third would be deleted for good, which cannot be undone")
    expect(forget).to_have_text("Again to forget")
    assert [v["name"] for v in page.request.get(f"{url}/parts/{PART}/trash").json()] == ["third"]
    forget.click()
    expect(_status(page)).to_contain_text("third is deleted for good", timeout=15000)
    assert page.request.get(f"{url}/parts/{PART}/trash").json() == []
    _manage(page, "first").locator(".variant-delete").click()
    expect(_status(page)).to_contain_text("first moved to the trash", timeout=15000)
    empty = page.locator(f"{SAVED} details.variant-trash .trash-empty")
    empty.click()
    expect(_status(page)).to_contain_text("every deleted variant would be deleted for good")
    empty.click()
    expect(_status(page)).to_contain_text(
        "the trash is emptied, 1 variant deleted for good", timeout=15000
    )
    expect(page.locator(f"{SAVED} details.variant-trash summary")).to_have_text("Deleted (0)")


@pytest.mark.e2e
def test_the_variants_window_alone_lists_the_saved_variants(
    page: Page, url, cube_as_it_was, variants_cleared
):
    """A part's saved variants are listed in its Variants window and nowhere else: the
    SCAD editor holds the editor, its name box and Save. Closed, the Variants
    window opens for a ring's cell and for a Save; a variant is renamed there from its
    ring, deleted from its ⋯ and restored from the Deleted fold."""
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    own = CUBE.source_file.read_text()
    _save(page, url, "one", own.rstrip("\n") + "\n" + TALLER + "\n", {"size": 12})
    _open(page, url)
    _edit(page)
    scad = windows.panel(page, "part-scad")
    expect(scad.locator(".scad-editor .cm-content")).to_be_visible(timeout=20000)
    for control in ("#scad-name", "#scad-save"):
        expect(scad.locator(control)).to_be_visible()
    for listed in (".scad-saved", ".saved-row", ".saved-variant", ".variant-trash"):
        expect(scad.locator(listed)).to_have_count(0)
    expect(_row(page, "one")).to_have_count(1, timeout=15000)

    # Closed, it opens for the ring's Rename, the row's box readied; Enter renames.
    windows.close(page, VARIANTS)
    assert not windows.state(page, VARIANTS)["open"]
    _ring(page, PART, "Part", "Variants", "one", "Rename")
    expect(_row(page, "one").locator(".variant-to")).to_be_focused(timeout=15000)
    assert windows.state(page, VARIANTS)["shown"]
    page.keyboard.type("two")
    page.keyboard.press("Enter")
    expect(_status(page)).to_contain_text("one is called two now", timeout=15000)
    expect(_row(page, "two")).to_be_visible()
    expect(_row(page, "one")).to_have_count(0)

    # Deleted from its ⋯, to the trash; restored from the Deleted fold under the list.
    _manage(page, "two").locator(".variant-delete").click()
    expect(_status(page)).to_contain_text("two moved to the trash", timeout=15000)
    expect(_row(page, "two")).to_have_count(0)
    trash = windows.panel(page, VARIANTS).locator("details.variant-trash")
    expect(trash.locator("summary")).to_have_text("Deleted (1)")
    trash.locator("summary").click()
    trash.locator(".trash-row[data-variant='two'] .trash-restore").click()
    expect(_status(page)).to_contain_text("two is back among the variants", timeout=15000)
    expect(_row(page, "two")).to_be_visible()
    expect(trash.locator("summary")).to_have_text("Deleted (0)")

    # Closed again, a Save opens it, the variant saved listed and marked chosen.
    windows.close(page, VARIANTS)
    page.locator("#scad-name").fill("three")
    page.locator("#scad-save").click()
    expect(_status(page)).to_contain_text(f"{PART} saved as the variant three", timeout=60000)
    expect(_row(page, "three")).to_be_visible()
    expect(_row(page, "three")).to_have_class(re.compile(r"\bchosen\b"))
    assert windows.state(page, VARIANTS)["shown"]
    expect(scad.locator(".saved-row")).to_have_count(0)
    assert errors == []


@pytest.mark.e2e
def test_the_pieces_made_of_a_part_are_listed_under_the_variant_each_was_made_of(
    page: Page, url, cube_as_it_was, variants_cleared, cabinet_cleared
):
    """What was made of the part is in its Variants window: a piece printed of a saved
    variant's text is folded under that variant's row, of this save. The variant deleted,
    the piece is in the fold of pieces made of no saved variant, above Deleted, of the
    variant deleted. A piece chosen opens its drawer in Part › Feedback."""
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    _save(page, url, "wide", params={"size": 30})
    with httpx.Client(base_url=url, timeout=90.0) as http:
        text = http.get(f"/parts/{PART}/saved/wide").json()["scad"]
        drawn = http.post(f"/parts/{PART}/draft/render", json={"scad": text})
        drawn.raise_for_status()
        piece_id = _made(http, drawn.json()["variant"])
        made = http.get(f"/cabinet/{PART}/variants").json()
    assert [(p["id"], p["how"]) for p in made["variants"]["wide"]] == [(piece_id, "saved")]
    assert made["unsaved"] == []
    _open(page, url)
    _edit(page)
    _variants(page)
    made = _row(page, "wide").locator(".variant-made")
    expect(made.locator("summary")).to_have_text("made: 1 printed", timeout=15000)
    made.locator("summary").click()
    piece = made.locator(f".made-row[data-drawer='{piece_id}']")
    expect(piece.locator(".made-how")).to_have_text("of this save")
    expect(piece.locator(".made-piece")).to_contain_text("print on printer_1")
    apart = windows.panel(page, VARIANTS).locator("details.made-apart")
    expect(apart).to_have_count(0)

    # Deleted, the variant's piece is one of no saved variant's.
    _manage(page, "wide").locator(".variant-delete").click()
    expect(_status(page)).to_contain_text("wide moved to the trash", timeout=15000)
    expect(apart.locator("summary")).to_have_text("Made of no saved variant (1)")
    apart.locator("summary").click()
    piece = apart.locator(f".made-row[data-drawer='{piece_id}']")
    expect(piece.locator(".made-how")).to_have_text("of wide, deleted")

    piece.locator(".made-piece").click()
    expect(_status(page)).to_contain_text(
        f"{PART}'s cabinet in Part › Feedback, a drawer chosen", timeout=15000
    )
    feedback = windows.panel(page, "part-feedback")
    expect(feedback.locator("#feedback-piece")).to_have_value(f"drawer:{piece_id}")
    assert errors == []


@pytest.mark.e2e
def test_every_action_on_a_saved_variant_is_a_cell_of_part_variants(
    page: Page, url, cube_as_it_was
):
    """Part › Variants › a name is a ring -- Draw, Rename, Duplicate, History, Compare,
    Delete -- and Part › Variants › Deleted holds the trash, each deleted variant
    Restore and Forget, and Empty; what destroys is chosen twice. A name no cell types:
    Rename and Duplicate put the cursor in the variant's box, and Enter does it."""
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    own = CUBE.source_file.read_text()
    _save(page, url, "one", own.rstrip("\n") + "\n" + TALLER + "\n", {"size": 12})
    _open(page, url)
    _edit(page)
    expect(page.locator(".scad-editor .cm-content")).to_be_visible(timeout=20000)

    _ring(page, PART, "Part", "Variants", "one", "Draw")
    expect(_status(page)).to_contain_text("one", timeout=60000)
    expect(_row(page, "one")).to_have_class(re.compile(r"\bchosen\b"), timeout=15000)
    # Its cell brought the Variants window in front of Parameters, where Part › Edit left it.
    assert windows.state(page, VARIANTS)["shown"]

    _ring(page, PART, "Part", "Variants", "one", "Duplicate")
    box = _row(page, "one").locator(".variant-to")
    expect(box).to_be_focused(timeout=15000)
    expect(_status(page)).to_contain_text("type the name to copy one to")
    page.keyboard.type("two")
    page.keyboard.press("Enter")
    expect(_status(page)).to_contain_text("two is a copy of one", timeout=15000)

    _ring(page, PART, "Part", "Variants", "two", "Rename")
    expect(_row(page, "two").locator(".variant-to")).to_be_focused(timeout=15000)
    page.keyboard.type("three")
    page.keyboard.press("Enter")
    expect(_status(page)).to_contain_text("two is called three now", timeout=15000)
    expect(_row(page, "three")).to_be_visible()

    _ring(page, PART, "Part", "Variants", "one", "Saves")
    expect(_status(page)).to_contain_text("one's 1 save", timeout=15000)
    expect(_row(page, "one").locator(".history-row")).to_have_count(1)

    _ring(page, PART, "Part", "Variants", "three", "Delete")
    expect(_status(page)).to_contain_text("three moved to the trash", timeout=15000)
    # The trash's cells bring the Variants window in front too, its Deleted fold open.
    windows.show(page, "part-parameters")
    assert not windows.state(page, VARIANTS)["shown"]
    _ring(page, PART, "Part", "Variants", "Deleted", "three", "Restore")
    expect(_status(page)).to_contain_text("three is back among the variants", timeout=15000)
    assert windows.state(page, VARIANTS)["shown"]
    expect(page.locator(f"{SAVED} details.variant-trash")).to_have_attribute("open", "")

    # Forget and Empty cannot be undone: chosen once, the wedge itself asks "again to
    # forget" and the ring waits; chosen again, it is done.
    _ring(page, PART, "Part", "Variants", "three", "Delete")
    expect(_status(page)).to_contain_text("three moved to the trash", timeout=15000)
    _ring(page, PART, "Part", "Variants", "Deleted", "three", "Forget")
    expect(page.locator("#ring-overlay .wedge[aria-label='again to forget']")).to_have_count(1)
    assert [v["name"] for v in page.request.get(f"{url}/parts/{PART}/trash").json()] == ["three"]
    _press(page, "again to forget")
    expect(_status(page)).to_contain_text("three is deleted for good", timeout=15000)
    _ring(page, PART, "Part", "Variants", "one", "Delete")
    expect(_status(page)).to_contain_text("one moved to the trash", timeout=15000)
    _ring(page, PART, "Part", "Variants", "Deleted", "Empty")
    expect(page.locator("#ring-overlay .wedge[aria-label='again to empty']")).to_have_count(1)
    _press(page, "again to empty")
    expect(_status(page)).to_contain_text("the trash is emptied, 1 variant", timeout=15000)
    assert page.request.get(f"{url}/parts/{PART}/trash").json() == []
    assert errors == []


# Each compared mesh as the camera sees it: its bounding box's corners projected, in the
# canvas's pixels.
ON_SCREEN = """() => {
    const v = window.fractalViewer, r = v.canvas.getBoundingClientRect();
    return v.compareMeshes.map((m) => {
        m.geometry.computeBoundingBox();
        const b = m.geometry.boundingBox, xs = [], ys = [];
        for (const x of [b.min.x, b.max.x]) for (const y of [b.min.y, b.max.y]) for (const z of [b.min.z, b.max.z]) {
            const p = m.localToWorld(new m.position.constructor(x, y, z)).project(v.camera);
            xs.push((p.x + 1) / 2 * r.width); ys.push((1 - p.y) / 2 * r.height);
        }
        return { left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...ys), bottom: Math.max(...ys),
                 width: r.width, height: r.height };
    });
}"""


def _both_in_view(page: Page) -> None:
    """Both compared meshes framed: inside the world's view, and each big enough to see."""
    settled(page)
    shown = page.evaluate(ON_SCREEN)
    assert len(shown) == 2, shown
    for box in shown:
        assert box["left"] >= 0 and box["right"] <= box["width"], box
        assert box["top"] >= 0 and box["bottom"] <= box["height"], box
        assert box["right"] - box["left"] > box["width"] / 8, box
        assert box["bottom"] - box["top"] > box["height"] / 8, box


@pytest.mark.e2e
def test_two_variants_are_compared_overlaid_and_side_by_side_with_what_differs(
    page: Page, url, cube_as_it_was
):
    own = CUBE.source_file.read_text()
    _save(page, url, "tall-top", own.rstrip("\n") + "\n" + TALLER + "\n", {"size": 16})
    _open(page, url)
    _edit(page)
    expect(page.locator(".scad-editor .cm-content")).to_be_visible(timeout=20000)
    # Compare is the variant's ⋯'s button and its ring cell; the cell here.
    _ring(page, PART, "Part", "Variants", "tall-top", "Compare")
    expect(_status(page)).to_contain_text(
        "tall-top beside the part's own, overlaid: 1 number differs, and its SCAD differs",
        timeout=90000,
    )
    view = page.locator("#part-compare")
    expect(view.locator(".compare-sizes")).to_contain_text(
        "tall-top 16.00 × 16.00 × 24.00 mm · the part's own 10.00 × 10.00 × 10.00 mm"
    )
    expect(view.locator(".compare-params")).to_contain_text("size: 16 → its default")
    # a to b: what the part's own lacks of tall-top's SCAD.
    expect(view.locator(".variant-diff pre")).to_contain_text(f"-{TALLER}")
    # Each compared mesh's own origin corner in the world: the least x, y and z of the
    # part's own frame, three.js's least x and y and greatest z.
    corners = """() => window.fractalViewer.compareMeshes.map((m) => {
        m.geometry.computeBoundingBox();
        const { min, max } = m.geometry.boundingBox;
        const at = m.localToWorld(new m.position.constructor(min.x, min.y, max.z));
        return [at.x, at.y, at.z]; })"""
    page.wait_for_function("() => window.fractalViewer.compareMeshes.length === 2", timeout=30000)
    # Overlaid: both grown from the part's own origin corner where it stands, whichever
    # way the universe's sphere turns it; their middles stand apart by the turned
    # difference of their halves.
    overlaid = page.evaluate(corners)
    assert overlaid[0] == pytest.approx(overlaid[1], abs=0.05)
    assert overlaid[0] == pytest.approx(origin(page, PART), abs=0.05)
    assert not page.evaluate("() => window.fractalViewer.meshByName['calibration_cube'].visible")
    _both_in_view(page)
    view.locator("select.compare-mode").select_option("side by side")
    page.wait_for_function(
        "() => { const [a, b] = window.fractalViewer.compareMeshes;"
        " return a && b && b.position.x - a.position.x > 15; }",
        timeout=30000,
    )
    expect(_status(page)).to_contain_text("drawn side by side")
    _both_in_view(page)
    view.locator(".compare-close").click()
    expect(view).to_be_hidden()
    assert page.evaluate("() => window.fractalViewer.compareMeshes.length") == 0
    assert page.evaluate("() => window.fractalViewer.meshByName['calibration_cube'].visible")


@pytest.mark.e2e
def test_a_part_hidden_by_a_comparison_and_by_its_shell_is_shown_only_when_both_let_go(
    page: Page, url, cube_as_it_was, variants_cleared
):
    """The part's own mesh is hidden while a comparison is drawn in its place, and while its
    shell is hidden in Layers; each reason is let go on its own: the shell shown again
    leaves it hidden under the comparison, and the comparison closed leaves it hidden
    under the shell, until both have let go."""
    own = CUBE.source_file.read_text()
    _save(page, url, "low-top", own.rstrip("\n") + "\n" + TALLER + "\n", {"size": 16})
    _open(page, url)
    _edit(page)
    expect(page.locator(".scad-editor .cm-content")).to_be_visible(timeout=20000)
    _ring(page, PART, "Part", "Variants", "low-top", "Compare")
    page.wait_for_function("() => window.fractalViewer.compareMeshes.length === 2", timeout=90000)
    shown = f"() => window.fractalViewer.meshByName['{PART}'].visible"
    assert page.evaluate(shown) is False
    shell = page.evaluate(f"() => window.fractalViewer.renderNodeByKey['{PART}'].shell")
    windows.from_the_windows_menu(page, "layers")
    tick = page.locator(
        f".panel[data-panel='layers'] input[data-layer='shell:{shell}'][data-kind='shown']"
    )
    tick.uncheck()
    tick.check()
    assert page.evaluate(shown) is False, "the shell shown again showed what the comparison hides"
    tick.uncheck()
    # Layers, opened beside a world with no room to spare, is a tab of the stack next to
    # it, in front of Variants: the comparison is closed from Variants, brought in front.
    windows.show(page, "part-variants")
    page.locator("#part-compare .compare-close").click()
    expect(page.locator("#part-compare")).to_be_hidden()
    assert page.evaluate(shown) is False, "the comparison closed showed what the shell hides"
    windows.show(page, "layers")
    tick.check()
    assert page.evaluate(shown) is True


# --- the queue, Download, Slice and the checklist ----------------------------------------


@pytest.mark.e2e
def test_a_render_waiting_its_turn_is_said_to_be_queued_and_the_page_stops_asking(
    page: Page, url, cube_as_it_was
):
    """While a render of this page is in flight the page asks OpenSCAD's queue about its
    own runs (GET /openscad/runs?page=), says it is queued and how far back, and stops
    asking once nothing of its own is waiting or running. The queue's answer is the
    server's shape, made to hold this page's render back."""
    asked = []
    # Held back until the page's render is sent at last.
    state = {"held": True}

    def runs(route):
        page_id = re.search(r"page=([^&]+)", route.request.url).group(1)
        asked.append(route.request.url)
        waiting = (
            [
                {
                    "id": 7,
                    "kind": "render",
                    "part": PART,
                    "page": page_id,
                    "asked": 0,
                    "position": 2,
                    "waited_seconds": 1.5,
                }
            ]
            if state["held"]
            else []
        )
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({"limit": 2, "running": [], "waiting": waiting}),
        )

    page.route("**/openscad/runs*", runs)
    _open(page, url)
    _edit(page)
    page.on("request", lambda r: state.update(held=False) if "/draft/render" in r.url else None)
    page.evaluate(
        """() => { const real = window.fetch;
            window.fetch = async (u, init) => {
                if (String(u).includes('/draft/render')) await new Promise((ok) => setTimeout(ok, 2500));
                return real(u, init);
            }; }"""
    )
    page.locator("#part-params > .param[data-field='size'] .param-number").fill("13")
    expect(page.locator("#stage-summary")).to_contain_text("1 change staged, valid", timeout=10000)
    page.locator("#apply-btn").click()
    queue = page.locator("#part-queue")
    expect(queue).to_contain_text(
        "Queued: this render of calibration_cube waits for OpenSCAD -- 1 ahead of it", timeout=10000
    )
    expect(_status(page)).to_contain_text("an applied variant, not saved", timeout=60000)
    expect(queue).to_be_hidden(timeout=10000)
    settled(page)
    page.wait_for_timeout(1500)
    before = len(asked)
    page.wait_for_timeout(2000)
    assert len(asked) == before, "the page went on asking about the queue"


@pytest.mark.e2e
def test_download_scad_gives_the_edit(page: Page, url, cube_as_it_was):
    _open(page, url)
    _edit(page)
    code = page.locator(".scad-editor .cm-content")
    expect(code).to_be_visible(timeout=20000)
    code.click(position={"x": 24, "y": 8})  # its first line: in view in Selected's window
    page.keyboard.press("Control+End")
    page.keyboard.insert_text("\n// downloaded as edited")
    with page.expect_download(timeout=20000) as got:
        page.locator(".part-scad-download").click()
    download = got.value
    assert download.suggested_filename == "calibration_cube.scad"
    assert open(download.path(), encoding="utf-8").read().endswith("// downloaded as edited")
    expect(_status(page)).to_contain_text("downloaded, the SCAD as the editor has it")


@pytest.mark.e2e
def test_slice_and_the_checklist_follow_the_variant_drawn(page: Page, url):
    """footpedal, standing in the garage with printer_1's board pinned: its checklist is
    of the variant drawn, against printer_1's build volume, and Slice slices that
    variant, its record naming it."""
    _open(page, url, site="garage", part="footpedal")
    _edit(page, "footpedal")
    checklist = page.locator("#part-checklist .checklist-of")
    expect(checklist).to_contain_text("The saved part, against a build volume of", timeout=15000)
    first = page.locator("#part-params > .param").first
    field = first.get_attribute("data-field")
    box = first.locator(".param-number")
    value = float(box.input_value())
    box.fill(f"{value + 2:g}")
    expect(page.locator("#stage-summary")).to_contain_text("1 change staged, valid", timeout=10000)
    with page.expect_response(lambda r: "/draft/render" in r.url, timeout=90000) as answer:
        page.locator("#apply-btn").click()
    variant = answer.value.json()["variant"]
    assert variant
    expect(checklist).to_contain_text(f"The variant drawn ({variant[:8]})", timeout=30000)
    expect(checklist).to_contain_text("(printer_1")
    _ring(page, "footpedal", "Slice")
    expect(_status(page)).to_contain_text(
        "slicing footpedal as the variant drawn for printer_1", timeout=20000
    )
    # Slice acts on the Machine's Print, which it opens.
    printing = page.locator(".panel[data-panel='machine-print']")
    expect(printing.locator("#print-slice-said")).to_contain_text(
        f"footpedal (the variant {variant[:8]}) sliced for printer_1", timeout=90000
    )
    record = page.request.get(f"{url}/slicer/slices").json()[0]
    assert record["made"]["variant"] == variant
    assert record["made"]["params"][field] == pytest.approx(value + 2)


# --- Selected's Device section, where a board belongs ------------------------------------


@pytest.mark.e2e
def test_the_device_section_stands_only_where_a_board_belongs(page: Page, url):
    """Selected's Device section is on a board, a printer, a piece that names a sketch
    (footpedal) and anything a board is pinned to already, so its Unpin stays in reach;
    a plain printed part, a bin or a structure has none."""
    section = page.locator("#selected-body .device-section")

    def chosen(path: str) -> None:
        page.locator(f"#contents-list .contents-item[data-path='{path}']").click()
        expect(
            page.locator(f"#contents-list .contents-item.selected[data-path='{path}']")
        ).to_be_visible()

    _open(page, url)
    for plain in (PART, "gridfinity", "v_slot"):
        chosen(plain)
        expect(section).to_have_count(0)
    # A board of the library is one.
    chosen("esp32_devkitc")
    expect(section).to_be_visible()

    _open(page, url, site="garage", part="footpedal")
    chosen("printer_1")  # a printer, its board pinned inside it
    expect(section).to_be_visible()
    expect(section).to_contain_text(PRINTER, timeout=10000)
    chosen("footpedal")  # names a sketch
    expect(section).to_be_visible()
    chosen("workbench")  # a structure: nothing to pin
    expect(section).to_have_count(0)

    # A plain part with a board pinned to it anyway keeps its Device section, its Unpin.
    pinned = page.request.put(
        f"{url}/sites/apothecary/nodes/{PART}/device", data={"identity": "NOTHERE456"}
    )
    assert pinned.ok, pinned.text()
    try:
        _open(page, url)
        page.evaluate("() => window.fractalViewer.boards.scan()")
        page.wait_for_function(f"() => !!window.fractalViewer.bindings['{PART}']", timeout=10000)
        chosen(PART)
        expect(section).to_be_visible()
        expect(section.locator(".dev-unpin")).to_be_visible()
    finally:
        page.request.delete(f"{url}/sites/apothecary/nodes/{PART}/device")
