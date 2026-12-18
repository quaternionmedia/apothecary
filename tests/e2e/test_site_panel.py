"""Site: the site's Contents tree as its body, and its own windows, tabs beside it:
Problems, Pinned -- every site's pins, each taken back from its row -- Jobs
(tests/e2e/test_printer_ui.py prints one and opens its machine from it) and its
generated SCAD.

The problems: a piece a problem names -- by the tree path the server sends
beside its name -- is red in the tree and its ancestors say something inside is
invalid; each problem is a row that selects its piece, at its level; the
toolbar's count opens them. Pinned lists every site's pins: a camera and a view
pinned in ``garage`` are taken back from their rows while the page shows
``apothecary``, and the site on screen and the URL never change.
"""

from __future__ import annotations

import io
import re
from urllib.parse import urlparse

import pytest
import windows
from PIL import Image, ImageDraw
from playwright.sync_api import expect

CAMERA = "pinned_panel_camera"  # the device id another browser gave a camera part


def _png(offset: int) -> bytes:
    img = Image.new("L", (400, 300), 245)
    ImageDraw.Draw(img).rectangle((40 + offset, 40, 200 + offset, 160), fill=30)
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def _keep(page, base_url: str, name: str, offset: int, where: str = "") -> dict:
    kept = page.request.post(
        f"{base_url}/photos/pictures?name={name}&kept=upload{where}",
        data=_png(offset),
        headers={"Content-Type": "image/png"},
    )
    assert kept.status == 201, kept.text()
    return kept.json()


def _open(page, base_url: str, site: str = "garage") -> None:
    page.goto(f"{base_url}/viewer/sites/{site}")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)


def _row(page, path: str):
    return page.locator(f"#contents-list .contents-item[data-path='{path}']")


@pytest.fixture
def leaves_as_found(page, base_url: str):
    """After the test: the cameras, views and kept pictures it added are taken back."""
    api = page.request
    placed = api.get(f"{base_url}/placed").json()
    views = {vw["id"] for vw in placed["views"]}
    cameras = {(c["site"], c["name"]) for c in placed["cameras"]}
    pictures = {p["path"] for p in api.get(f"{base_url}/photos/pictures").json()}
    yield
    for camera in api.get(f"{base_url}/placed").json()["cameras"]:
        if (camera["site"], camera["name"]) not in cameras:
            api.delete(f"{base_url}/sites/{camera['site']}/cameras/{camera['name']}")
    for view in api.get(f"{base_url}/placed").json()["views"]:
        if view["id"] not in views:
            api.delete(f"{base_url}/sites/{view['site']}/views/{view['id']}")
    for picture in api.get(f"{base_url}/photos/pictures").json():
        if picture["path"] not in pictures and picture["kept"]:
            api.delete(f"{base_url}/photos/pictures/{picture['path']}")


@pytest.mark.e2e
def test_site_is_a_window_beside_the_world_and_the_retired_panels_are_gone(page, base_url: str):
    """Site is a window beside the world, open above Selected, with the tree as its body
    and its own windows as tabs beside it; Contents, Validation, Kept and the Camera are
    no panels of the page's."""
    _open(page, base_url)
    site = windows.panel(page, "site")
    expect(site).to_be_visible()
    expect(windows.tab(page, "site")).to_have_text("Site")
    expect(site.locator("#contents-list")).to_be_visible()
    assert windows.state(page, "site")["home"] == "column"
    assert site.bounding_box()["y"] < windows.panel(page, "selected").bounding_box()["y"]
    ids = page.evaluate("() => window.apothecaryPanels.list().map((p) => p.id)")
    assert ids == [
        "world",
        "site",
        "problems",
        "pinned",
        "jobs",
        "scad",
        "selected",
        "pictures",
        "bench",
        "settings",
        "gather",
        "models",  # the Models window, closed until asked for
        "marks",  # the Marks window, closed until asked for
        # The Part's sections, then the Airgap and its sections, each a window of its
        # own closed until asked for (apothecary/systems.py).
        *(f"part-{sid}" for sid in windows.PART_SECTIONS),
        "airgap",
        *(f"airgap-{sid}" for sid in windows.AIRGAP_SECTIONS),
        "family-members",  # the family's own, closed until asked for
        "family-deliveries",
        "family-joe",  # joe's and alfred's windows, closed until asked for
        "family-alfred",
        "tool",  # a machine's Tool and its sections, closed until asked for
        *(f"tool-{sid}" for sid in windows.TOOL_SECTIONS),
        "layers",  # the Layers window, beside the world, closed until asked for
        "loops",  # the Loops window, a machine's heater loops, closed until asked for
        "bed-runs",  # a printer's bed: Runs, Differences, Fixes, History, closed until asked for
        "bed-differences",
        "bed-fixes",
        "bed-history",
        "working",  # the Workspace, closed until asked for
        "procedure",  # the Procedure, closed until asked for
        "deck",  # the Deck, closed until asked for
        "instructions",  # the Instructions window, what qmcp holds for apothecary, closed until asked for
        "motion",  # the Motion window, a part's motion played, closed until asked for
        "badge",  # the Badge window, the badge selected composed, closed until asked for
        "set",  # the Set window, a set of items composed, closed until asked for
        "characters",  # Characters, a font's characters, closed until asked for
    ]
    assert windows.state(page, "site")["stack"] == ["site", "problems", "pinned", "jobs", "scad"]
    for gone in ("contents", "validation", "kept", "camera"):
        assert windows.state(page, gone) is None
    # The windows beside it leave the world at least half the page.
    width = page.viewport_size["width"]
    assert page.locator(windows.WORLD).bounding_box()["width"] >= width / 2 - 2


# A remembered layout with a Kept tab beside the Bench, as a page that had a Kept panel
# would have remembered it: the Bench's own record, renamed.
WITH_KEPT = """() => {
    const saved = JSON.parse(localStorage.getItem('apothecary.layout'));
    const walk = (item) => {
        const bench = (item.content || []).find((c) => c.componentType === 'bench');
        if (bench) { item.content.push({ ...bench, componentType: 'kept', id: 'kept', title: 'Kept' }); return true; }
        return (item.content || []).some(walk);
    };
    walk(saved.root);
    localStorage.setItem('apothecary.layout', JSON.stringify(saved));
}"""


@pytest.mark.e2e
def test_jobs_with_none_says_what_it_lists_and_where_one_comes_from(page, base_url: str):
    """Site's Jobs at a site whose machines have run nothing says what would be listed
    there and where a job comes from, and its tab counts none."""
    _open(page, base_url, "theatre")
    windows.from_the_windows_menu(page, "jobs")
    expect(windows.panel(page, "jobs")).to_be_visible(timeout=10000)
    expect(page.locator("#site-jobs-list li")).to_have_count(1)
    expect(page.locator("#site-jobs-list li.empty")).to_have_text(
        "No jobs yet: a print or a cut started from a Machine, or a loop's experiment, "
        "is listed here"
    )
    expect(windows.tab(page, "jobs")).to_have_text("Jobs")


@pytest.mark.e2e
def test_in_a_low_site_the_chips_leave_the_rows_in_view(page, base_url: str):
    """On a page 1100 by 700, the universe's Site: its chips, one for each of its eight
    Kinds, take two rows at most, scrolled to past those, and the tree's first rows are
    in the window under them."""
    page.set_viewport_size({"width": 1100, "height": 700})
    _open(page, base_url, "apothecary")
    site = windows.panel(page, "site").bounding_box()
    chips = page.locator("#category-filters")
    expect(chips.locator(".category-chip")).to_have_count(8, timeout=10000)
    first = page.locator("#contents-list .contents-item").first.bounding_box()
    assert first["y"] + first["height"] <= site["y"] + site["height"], (first, site)
    one = chips.locator(".category-chip").first.bounding_box()
    assert chips.bounding_box()["height"] < 3 * one["height"] + 12


@pytest.mark.e2e
def test_a_layout_remembered_with_a_retired_panel_is_harmless(page, base_url: str):
    """A layout remembered while the retired Kept panel was a tab beside the Bench --
    Pictures closed, Site's window dragged to the world's left -- opens the page with
    no error and no Kept anywhere; the rest of what was remembered still holds, and the
    next thing remembered forgets Kept."""
    _open(page, base_url)
    page.evaluate("() => window.apothecaryPanels.close('pictures')")
    world = page.locator(windows.WORLD).bounding_box()
    windows.drag(
        page, windows.tab(page, "site"), (world["x"] + 30, world["y"] + world["height"] / 2)
    )
    page.wait_for_function(
        "() => document.querySelector(\".panel[data-panel='site']\").getBoundingClientRect().x < 2"
    )
    windows.remembered(page)
    page.evaluate(WITH_KEPT)
    assert "kept" in page.evaluate("() => localStorage.getItem('apothecary.layout')")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.reload()
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    assert windows.state(page, "kept") is None
    expect(page.locator("[data-panel='kept']")).to_have_count(0)
    assert windows.state(page, "pictures")["open"] is False
    assert windows.panel(page, "site").bounding_box()["x"] < 2  # still on the world's left
    assert windows.state(page, "bench")["stack"] == ["bench", "settings"]
    # Pictures, opened from the ring's Panels as a person would, is a tab beside the Bench.
    page.evaluate("() => window.apothecaryPanels.open('pictures')")
    expect(windows.panel(page, "pictures")).to_be_visible()
    windows.remembered(page)
    remembered = page.evaluate("() => localStorage.getItem('apothecary.layout')")
    assert "kept" not in remembered and "pictures" in remembered
    assert errors == []


@pytest.mark.e2e
def test_the_layout_chip_is_reached_and_pressed_from_the_keyboard(page, base_url: str):
    """The Layout valid chip takes the focus, and Enter or Space brings Problems in front
    as a click does."""
    _open(page, base_url)
    chip = page.locator("#validity-indicator")
    expect(chip).to_have_attribute("role", "button")
    expect(windows.panel(page, "problems")).to_be_hidden()
    chip.focus()
    expect(chip).to_be_focused()
    page.keyboard.press("Enter")
    expect(windows.panel(page, "problems")).to_be_visible(timeout=5000)


@pytest.mark.e2e
def test_a_problem_marks_its_pieces_and_its_row_selects_one_at_its_level(page, base_url: str):
    """printer_1 moved onto the footpedal: both rows red, saying why on hover; Problems'
    tab, beside Site, counts it, and in front, the problem selects printer_1 from a
    level below, stepping out to it."""
    _open(page, base_url)
    status = page.locator("#status")
    problems = windows.panel(page, "problems")
    expect(problems).to_be_hidden()  # a tab behind Site
    expect(windows.tab(page, "problems")).to_have_text("Problems")
    _row(page, "printer_1").click()
    x = page.locator("#pos-x")
    expect(x).to_be_visible()
    x.fill("1160")
    x.press("Tab")
    expect(page.locator("#validity-indicator")).to_contain_text("violation", timeout=5000)
    rows = page.locator("#problem-list li")
    expect(rows).to_have_count(1)
    expect(rows.first).to_have_text("printer_1 and footpedal overlap")
    expect(windows.tab(page, "problems")).to_have_text("Problems · 1")
    expect(windows.tab(page, "problems")).to_have_class(re.compile(r"\bhas-problems\b"))
    expect(rows.first).to_be_hidden()  # behind Site until asked for
    windows.show(page, "problems")
    expect(rows.first).to_be_visible()
    for name in ("printer_1", "footpedal"):
        expect(_row(page, name)).to_have_class(re.compile(r"\binvalid\b"))
        expect(_row(page, name)).to_have_attribute(
            "title", re.compile("printer_1 and footpedal overlap")
        )
    expect(_row(page, "esp32_blink")).not_to_have_class(re.compile(r"\binvalid"))

    # From inside the bench, the row steps back out to the root and selects printer_1.
    page.evaluate("() => window.fractalViewer.zoomIn('workbench')")
    expect(page.locator("#breadcrumb")).to_contain_text("workbench")
    rows.first.click()
    expect(page.locator("#breadcrumb")).not_to_contain_text("workbench")
    assert page.evaluate("() => window.fractalViewer.focusPath") == []
    assert page.evaluate("() => window.fractalViewer.selectedName") == "printer_1"
    expect(_row(page, "printer_1")).to_have_class(re.compile(r"\bselected\b"))

    # Moved back: no problem, no mark.
    x = page.locator("#pos-x")
    x.fill("100")
    x.press("Tab")
    expect(page.locator("#validity-indicator")).to_have_text("Layout valid", timeout=5000)
    expect(page.locator("#site-problems-none")).to_be_visible()
    expect(windows.tab(page, "problems")).to_have_text("Problems")
    expect(_row(page, "printer_1")).not_to_have_class(re.compile(r"\binvalid"))
    expect(status).not_to_have_class(re.compile(r"\berror\b"))


def _with_posts_overlapping(printer: str):
    """A route answering the garage with one more problem: two posts inside
    ``printer``'s gantry, as the site's answer would carry an overlap between
    siblings -- their names, and beside them their paths."""

    def route_it(route):
        answer = route.fetch()
        body = answer.json()
        body["violations"] = [
            *body["violations"],
            {
                "kind": "overlap",
                "message": "left_post and right_post overlap",
                "structures": ["left_post", "right_post"],
                "paths": [
                    f"{printer}.gantry_system.left_post",
                    f"{printer}.gantry_system.right_post",
                ],
            },
        ]
        body["is_valid"] = False
        route.fulfill(response=answer, json=body)

    return route_it


@pytest.mark.e2e
def test_a_problem_deep_in_the_tree_marks_every_piece_above_it(page, base_url: str):
    """A problem a validator finds below the root -- here two posts inside printer_1's
    gantry -- marks the posts, and printer_1 and its gantry say something inside is
    invalid; the row zooms to the posts' level and selects the first."""
    page.route(
        lambda url: urlparse(url).path == "/sites/garage", _with_posts_overlapping("printer_1")
    )
    _open(page, base_url)
    printer = _row(page, "printer_1")
    expect(printer).to_have_class(re.compile(r"\binvalid-inside\b"))
    expect(printer).to_have_attribute("title", re.compile("something inside is invalid"))
    expect(printer.locator(".problem-mark")).to_be_visible()
    expect(_row(page, "cnc_router")).not_to_have_class(re.compile(r"\binvalid"))
    expect(page.locator("#validity-indicator")).to_have_text("1 violation")

    page.locator("#validity-indicator").click()  # brings Problems in front
    # What it brought, and what to do next.
    expect(page.locator("#status")).to_have_text(
        "Problems: 1 in garage's layout; a row selects its piece, at its level"
    )
    page.locator("#problem-list li", has_text="left_post and right_post overlap").click()
    assert page.evaluate("() => window.fractalViewer.focusPath") == ["printer_1", "gantry_system"]
    selected = "printer_1.gantry_system.left_post"
    assert page.evaluate("() => window.fractalViewer.selectedName") == selected
    for path in (selected, "printer_1.gantry_system.right_post"):
        expect(_row(page, path)).to_have_class(re.compile(r"\binvalid\b"))
    expect(_row(page, "printer_1.gantry_system.gantry_bar")).not_to_have_class(
        re.compile(r"\binvalid")
    )
    page.evaluate("() => window.fractalViewer.zoomOut()")
    expect(_row(page, "printer_1.gantry_system")).to_have_class(re.compile(r"\binvalid-inside\b"))


@pytest.mark.e2e
def test_a_problem_selects_the_right_one_of_two_pieces_of_the_same_name(page, base_url: str):
    """The bench, printer_1 and the CNC router each have a frame_system. A problem
    with the router's marks the router's and its row selects the router's -- by the
    path the problem carries, not the first piece of that name, which is the bench's."""

    def route_it(route):
        answer = route.fetch()
        body = answer.json()
        body["violations"] = [
            *body["violations"],
            {
                "kind": "overlap",
                "message": "frame_system and storage_shelving overlap",
                "structures": ["frame_system", "storage_shelving"],
                "paths": ["cnc_router.frame_system", "storage_shelving"],
            },
        ]
        body["is_valid"] = False
        route.fulfill(response=answer, json=body)

    page.route(lambda url: urlparse(url).path == "/sites/garage", route_it)
    _open(page, base_url)
    expect(_row(page, "cnc_router")).to_have_class(re.compile(r"\binvalid-inside\b"))
    expect(_row(page, "workbench")).not_to_have_class(re.compile(r"\binvalid"))
    expect(page.locator("#problem-list li")).to_have_attribute(
        "data-path", "cnc_router.frame_system"
    )

    page.locator("#validity-indicator").click()  # brings Problems in front
    page.locator("#problem-list li", has_text="frame_system and storage_shelving").click()
    assert page.evaluate("() => window.fractalViewer.focusPath") == ["cnc_router"]
    selected = "cnc_router.frame_system"
    assert page.evaluate("() => window.fractalViewer.selectedName") == selected
    expect(_row(page, selected)).to_have_class(re.compile(r"\bselected\b"))
    expect(_row(page, selected)).to_have_class(re.compile(r"\binvalid\b"))
    # The bench's frame_system, of the same name, is not in it: Site in front to see.
    windows.show(page, "site")
    page.evaluate("() => { const v = window.fractalViewer; v.jumpTo(0); v.zoomIn('workbench'); }")
    expect(_row(page, "workbench.frame_system")).to_be_visible(timeout=5000)
    expect(_row(page, "workbench.frame_system")).not_to_have_class(re.compile(r"\binvalid"))


@pytest.mark.e2e
def test_the_toolbar_count_opens_sites_problems(page, base_url: str):
    """Problems closed, or the world alone: the toolbar's count opens Problems in front,
    the panels back, its list at its top."""
    _open(page, base_url)
    _row(page, "printer_1").click()
    x = page.locator("#pos-x")
    x.fill("1160")
    x.press("Tab")
    expect(page.locator("#validity-indicator")).to_contain_text("violation", timeout=5000)
    page.evaluate("() => { window.apothecaryPanels.close('problems'); }")
    expect(windows.panel(page, "problems")).to_have_count(0)
    page.locator("#validity-indicator").click()
    problems = windows.panel(page, "problems")
    expect(problems).to_be_visible()
    expect(problems).to_be_in_viewport()
    expect(page.locator("#problem-list li").first).to_be_visible()
    assert windows.state(page, "problems")["shown"] is True

    page.evaluate("() => window.apothecaryPanels.worldAlone(true)")
    expect(problems).to_be_hidden()
    page.locator("#validity-indicator").click()
    expect(problems).to_be_visible()
    assert page.evaluate("() => window.apothecaryPanels.isWorldAlone()") is False
    x = page.locator("#pos-x")
    x.fill("100")
    x.press("Tab")
    expect(page.locator("#validity-indicator")).to_have_text("Layout valid", timeout=5000)


@pytest.mark.e2e
def test_sites_scad_section_shows_the_sites_scad(page, base_url: str):
    """The site's generated OpenSCAD is SCAD, a window beside Site, behind it until its
    tab is pressed."""
    _open(page, base_url)
    code = windows.panel(page, "scad").locator("#code-content")
    expect(code).to_be_hidden()
    windows.show(page, "scad")
    expect(code).to_be_visible()
    expect(code).to_contain_text("// Structure: workbench")
    expect(code).not_to_contain_text("Load a site to see")


@pytest.mark.e2e
def test_pinned_takes_back_another_sites_pins_without_switching(
    page, base_url: str, leaves_as_found
):
    """Pinned, beside Site, lists every site's cameras and pins, each naming its site; another
    site's camera is removed and its view unpinned from their rows on this site's
    page."""
    api = page.request
    added = api.post(f"{base_url}/sites/garage/cameras", data={"host": "workbench"})
    assert added.status == 201, added.text()
    name = added.json()["camera"]["name"]
    told = api.put(
        f"{base_url}/sites/garage/cameras/{name}/device",
        data={"id": CAMERA, "label": "pinned test camera"},
    )
    assert told.ok, told.text()
    pinned = _keep(page, base_url, "pinned_view.png", 0, "&site=garage&host=workbench")
    view = pinned["view"]
    assert view, pinned

    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    _open(page, base_url, "apothecary")
    url = page.url
    status = page.locator("#status")

    section = windows.panel(page, "pinned")
    expect(section.locator(".pin-row")).to_have_count(0)  # behind Site: not fetched yet
    windows.show(page, "pinned")

    # Each row names its site; garage's are not this page's.
    camera = section.locator(".pin-row.camera", has_text="pinned test camera")
    expect(camera).to_contain_text(f"garage › {name}", timeout=5000)
    expect(camera).not_to_have_class(re.compile(r"\bhere\b"))
    row = section.locator(f".pin-row.view:has(.pinned-view-unpin[data-id='{view['id']}'])")
    expect(row).to_contain_text("garage › workbench")

    # The camera, removed from its row.
    camera.locator(".pinned-camera-remove").click()
    expect(camera).to_have_count(0, timeout=5000)
    assert api.get(f"{base_url}/sites/garage/cameras/{name}").status == 404
    expect(status).to_contain_text(f"garage › {name} removed; the pictures it took stay")

    # The view, unpinned from its row; its picture stays kept.
    row.locator(".pinned-view-unpin").click()
    expect(row).to_have_count(0, timeout=5000)
    views = api.get(f"{base_url}/sites/garage/attached").json()["views"]
    assert view["id"] not in {vw["id"] for vw in views}
    assert pinned["path"] in {p["path"] for p in api.get(f"{base_url}/photos/pictures").json()}

    # A pin made elsewhere shows when Pinned is in front again.
    again = _keep(page, base_url, "pinned_again.png", 30, "&site=garage&host=workbench")
    windows.show(page, "site")
    windows.show(page, "pinned")
    expect(section.locator(f".pinned-view-unpin[data-id='{again['view']['id']}']")).to_be_visible(
        timeout=5000
    )

    # Nothing switched the site.
    assert page.url == url
    assert page.evaluate("() => window.fractalViewer.siteName") == "apothecary"
    expect(page.locator("#site-crumb")).to_be_hidden()
    expect(status).not_to_have_class(re.compile(r"\berror\b"))
    assert errors == []


@pytest.mark.e2e
def test_a_piece_chosen_while_selected_is_closed_is_there_when_it_opens(page, base_url: str):
    """Selected closed, a piece chosen from its row -- as a tour's stage chooses one --
    throws nothing, and Selected opened again shows it, its position boxes bound."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    _open(page, base_url)
    windows.close(page, "selected")
    _row(page, "footpedal").click()
    page.wait_for_function("() => window.fractalViewer.selectedName === 'footpedal'")
    assert errors == []
    windows.open_window(page, "selected")
    body = page.locator("#selected-body")
    expect(body).to_contain_text("footpedal")
    expect(body.locator("#pos-x")).to_have_value(
        str(page.evaluate("() => window.fractalViewer.nodeByPath('footpedal').position.x"))
    )
    assert errors == []
