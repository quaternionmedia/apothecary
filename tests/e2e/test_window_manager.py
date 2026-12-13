"""The page's window manager on its own: panels.js and systems.js, tested on a page
that holds nothing else.

The page is served from ``apothecary/static`` by the browser's own routing: no server,
no world, no site, no three.js -- GoldenLayout, the two modules and windows made up for
each test. Every behaviour the viewer builds on is held here, case by case:

- where a window opens when it is not in the layout (its home), and one docked under
  the world;
- views: what they lay out, what they need, what they leave;
- what a browser remembers of the layout, and what it forgets;
- a window's life: its body filled when first shown, told when shown again and
  when closed, taken away and registered again; a loud one's tab and frame;
- what a person moves: a tab dropped on another stack or beside the world, the
  splitter beside the world, kept through a reload and undone by a reset;
- focused systems from a registry: sections closed until asked for, opened by the
  verbs that act on them, a system made for the moment attached and detached;
- a stack's + and the world alone.

The viewer's own tests then hold what the viewer does with them, not the layout.
"""

from __future__ import annotations

import json
import mimetypes
import re
from pathlib import Path
from urllib.parse import urlparse

import pytest
import windows
from browsers import CHROMIUM_MISSING
from playwright.sync_api import Page, expect

from apothecary.projects.parts.skeleton import ROOT
from apothecary.systems import Section, System, manifest

# Every test here is a browser test on a page of its own, run by `apothecary test run`.
pytestmark = pytest.mark.windows

STATIC = ROOT / "apothecary" / "static"
ORIGIN = "http://windows.test"

HARNESS = """<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="/static/vendor/golden-layout/css/goldenlayout-base.css">
<link rel="stylesheet" href="/static/vendor/golden-layout/css/goldenlayout-dark-theme.css">
<script type="importmap">{"imports": {"golden-layout": "/static/vendor/golden-layout/index.js"}}</script>
<style>html, body { margin: 0; height: 100%; } #host { position: absolute; inset: 0; }
.panel { height: 100%; display: flex; flex-direction: column; } .lm_spawn { width: 18px; }
.panel-body-slot { overflow: auto; flex: 1 1 auto; min-height: 0; }</style>
</head><body><div id="host"></div>
<script type="module">
import { mountPanels } from '/static/panels.js';
import { mountSystems, knownWindows, transientWindows, openFor } from '/static/systems.js';
const host = document.getElementById('host');
const log = [];
const H = {
    log,
    // A layout mounted afresh: the page's own root, the windows it knows of and those
    // made for the moment; the windows given registered, each with a body of its own.
    mount({ root = null, known = [], transient = [], register = [], columnStacks = null, moveOpened = true } = {}) {
        if (window.P) window.P.destroy();
        host.replaceChildren();
        const world = document.createElement('div');
        world.id = 'world';
        world.textContent = 'world';
        // A window just opened as a sliver is moved here, as a page may ask (`moveOpened`).
        const options = { host, world, storageKey: 'windows.test', known, transient, moveOpened };
        if (root) options.defaultRoot = root;
        if (columnStacks) options.columnStacks = columnStacks;
        window.P = mountPanels(options);
        for (const [id, opts] of register) H.reg(id, opts);
        return true;
    },
    body(id) { const el = document.createElement('div'); el.className = 'body'; el.dataset.of = id; el.textContent = id; return el; },
    reg(id, opts = {}) {
        const o = { title: id, body: H.body(id), ...opts };
        if (o.lazy) { delete o.lazy; o.body = (slot) => { log.push(`fill ${id}`); slot.append(H.body(id)); }; }
        if (o.told) { delete o.told; o.onOpen = () => log.push(`open ${id}`); o.onClose = () => log.push(`close ${id}`); }
        return !!P.register(id, o);
    },
    item: (id) => P.layout.findFirstComponentItemById(id),
    // Where a window stands: its stack's windows and which is in front, and its stack's
    // place among its parent's children, with the parent's kind and every child's ids.
    where(id) {
        const ci = H.item(id);
        if (!ci) return null;
        const stack = ci.parentItem, parent = stack.parent;
        const ids = (it) => (it.isStack ? it.contentItems.map((c) => c.id) : [it.type]);
        return {
            stack: stack.contentItems.map((c) => c.id),
            front: stack.getActiveComponentItem()?.id ?? null,
            parent: parent.type,
            at: parent.contentItems.indexOf(stack),
            children: parent.contentItems.map(ids),
        };
    },
    size(id) { const ci = H.item(id); return ci ? ci.parentItem.size : null; },
    // A window's body made `px` tall, and the columns sized to it at once.
    tall(id, px) { document.querySelector(`.body[data-of="${id}"]`).style.height = `${px}px`; P.fit(); return H.height(id); },
    height(id) { const ci = H.item(id); return ci ? ci.parentItem.element.getBoundingClientRect().height : null; },
    // A window's body made to hold a control `px` wide (none, with no `px`) -- or
    // words that wide, with `what` "words" -- and the layout sized to it at once; its
    // stack's width.
    wide(id, px, what = 'button') {
        const body = document.querySelector(`.body[data-of="${id}"]`);
        body.querySelector('.wide')?.remove();
        if (px) {
            const el = document.createElement(what === 'words' ? 'div' : 'button');
            el.className = 'wide';
            el.style.cssText = `display:block;box-sizing:border-box;width:${px - 8}px;height:14px;padding:0;margin:0;border:0`;
            body.append(el);
        }
        P.fit();
        return H.width(id);
    },
    width(id) { const ci = H.item(id); return ci ? ci.parentItem.element.getBoundingClientRect().width : null; },
    world() { const b = document.getElementById('world').closest('.lm_stack').getBoundingClientRect(); return [Math.round(b.width), Math.round(b.height)]; },
    // A thing `px` tall in a window's body, `above` pixels of the body over it and
    // `below` under it.
    thing(id, above, px, below = 0) {
        const body = document.querySelector(`.body[data-of="${id}"]`);
        body.style.height = '';
        body.querySelector('.things')?.remove();
        const things = document.createElement('div');
        things.className = 'things';
        things.innerHTML = `<div style="height:${above}px"></div><div class="thing" style="height:${px}px"></div><div style="height:${below}px"></div>`;
        body.append(things);
        return things.querySelector('.thing');
    },
    // How much of a window's thing can be seen in its body, pixels.
    seen(id) {
        const el = document.querySelector(`.body[data-of="${id}"] .thing`);
        const slot = el?.closest('.panel-body-slot');
        if (!el || !slot || !slot.clientHeight) return 0;
        const a = el.getBoundingClientRect(), b = slot.getBoundingClientRect();
        return Math.max(0, Math.round(Math.min(a.bottom, b.top + slot.clientHeight) - Math.max(a.top, b.top)));
    },
};
window.H = H;
window.__wm = { mountPanels, mountSystems, knownWindows, transientWindows, openFor };
window.__ready = true;
</script></body></html>"""

# The page's own layout in these tests: the world, and a column of a stack of two
# (a, b), Selected-like `sel`, and a stack of tabbed windows (t1, t2).
TAB = {"type": "component", "isClosable": True}
ROOT_LAYOUT = {
    "type": "row",
    "content": [
        {
            "type": "stack",
            "width": 70,
            "header": {"show": False},
            "content": [{**TAB, "componentType": "world", "id": "world", "isClosable": False}],
        },
        {
            "type": "column",
            "width": 30,
            "content": [
                {
                    "type": "stack",
                    "content": [
                        {**TAB, "componentType": "a", "id": "a"},
                        {**TAB, "componentType": "b", "id": "b"},
                    ],
                },
                {"type": "stack", "content": [{**TAB, "componentType": "sel", "id": "sel"}]},
                {
                    "type": "stack",
                    "content": [
                        {**TAB, "componentType": "t1", "id": "t1"},
                        {**TAB, "componentType": "t2", "id": "t2"},
                    ],
                },
            ],
        },
    ],
}
PAGE_WINDOWS = [
    ["a", {"home": "column"}],
    ["b", {"home": "a"}],
    ["sel", {"home": "column"}],
    ["t1", {"home": "tabs"}],
    ["t2", {"home": "tabs"}],
]


def _root(world: float = 70, heights: tuple = ()) -> dict:
    """The page's own layout here, the world ``world`` per cent of the row and the
    column's stacks, top first, ``heights`` per cent of it."""
    root = json.loads(json.dumps(ROOT_LAYOUT))
    root["content"][0]["width"], root["content"][1]["width"] = world, 100 - world
    for stack, height in zip(root["content"][1]["content"], heights, strict=False):
        stack["height"] = height
    return root


def _serve(route) -> None:
    path = urlparse(route.request.url).path
    if path in ("/", "/index.html"):
        route.fulfill(body=HARNESS, content_type="text/html")
        return
    file = STATIC / path.removeprefix("/static/")
    if not path.startswith("/static/") or not file.is_file():
        route.fulfill(status=404, body="")
        return
    kind = "text/javascript" if file.suffix == ".js" else mimetypes.guess_type(file.name)[0]
    route.fulfill(path=str(file), content_type=kind or "application/octet-stream")


@pytest.fixture(scope="session", autouse=True)
def _chromium_here(browser_type):
    """This page needs no server, only Chromium, so it runs wherever Playwright has
    installed Chromium -- `uv run pytest` too -- and skips where it has not, before a
    browser is launched."""
    if not Path(browser_type.executable_path).exists():
        pytest.skip(CHROMIUM_MISSING)


@pytest.fixture
def browser_context_args():
    """No server's address: this page is served from the checkout by the browser's own
    routing."""
    return {}


@pytest.fixture(scope="session")
def _verify_url():
    """pytest-base-url checks the server's address before every test, asking for one;
    this page has none to check."""


@pytest.fixture
def wm(page: Page) -> Page:
    """The harness page, a layout of the page's own windows mounted on it."""
    page.set_viewport_size({"width": 1200, "height": 800})
    page.route(f"{ORIGIN}/**", _serve)
    page.goto(f"{ORIGIN}/")
    page.wait_for_function("() => window.__ready === true", timeout=10000)
    _mount(page)
    return page


def _mount(page: Page, **extra) -> None:
    config = {"root": ROOT_LAYOUT, "register": PAGE_WINDOWS, **extra}
    page.evaluate("(c) => H.mount(c)", config)


def _js(page: Page, script: str, arg=None):
    return page.evaluate(script, arg)


def _where(page: Page, pid: str):
    return page.evaluate("(id) => H.where(id)", pid)


# --- where a window opens -------------------------------------------------------


def _beside_its_home(page):
    _js(page, "() => { H.reg('x', { home: 'a', open: false }); P.open('x'); }")
    w = _where(page, "x")
    assert w["stack"] == ["a", "x", "b"] and w["front"] == "x"


def _beside_kin_when_its_home_is_closed(page):
    _js(
        page,
        "() => { P.close('a'); H.reg('k1', { home: 'a', open: false }); H.reg('k2', { home: 'a', open: false }); }",
    )
    _js(page, "() => { P.open('b'); P.open('k1'); P.open('k2'); }")
    assert _where(page, "k2")["stack"] == _where(page, "k1")["stack"]
    assert "k2" in _where(page, "k1")["stack"]


def _among_the_tabs(page):
    _js(page, "() => H.reg('x', { home: 'tabs' })")
    w = _where(page, "x")
    # Registered, it joins the tabs behind the one in front; a person's open brings it.
    assert w["stack"] == ["t1", "t2", "x"] and w["front"] == "t1"
    _js(page, "() => P.open('x')")
    assert _where(page, "x")["front"] == "x"


def _under_the_window_it_follows(page):
    _js(page, "() => H.reg('x', { home: 'column', after: 'sel', open: false })")
    _js(page, "() => P.open('x')")
    w, sel = _where(page, "x"), _where(page, "sel")
    assert w["parent"] == "column" and w["stack"] == ["x"] and w["at"] == sel["at"] + 1


def _with_its_siblings_under_that_window(page):
    _js(
        page,
        "() => { for (const id of ['x', 'y']) H.reg(id, { home: 'column', after: 'sel', open: false }); }",
    )
    _js(page, "() => { P.open('x'); P.open('y'); }")
    assert _where(page, "y")["stack"] == ["x", "y"]
    assert _where(page, "y")["at"] == _where(page, "sel")["at"] + 1


def _beside_the_world_with_room_from_the_world(page):
    before = _js(page, "() => H.size('world')")
    _js(page, "() => { H.reg('x', { home: 'beside', open: false }); P.open('x'); }")
    w = _where(page, "x")
    assert w["parent"] == "row" and w["at"] == _where(page, "world")["at"] + 1
    after = _js(page, "() => H.size('world')")
    assert after == pytest.approx(before - min(28, before / 2), abs=0.5)
    # Closed, its room goes back to the world.
    _js(page, "() => P.close('x')")
    page.wait_for_function("(w) => Math.abs(H.size('world') - w) < 0.5", arg=before)


def _a_second_window_beside_the_world_is_a_tab_of_the_first(page):
    # A page wide enough that the world could spare a second column beside it.
    page.set_viewport_size({"width": 2000, "height": 800})
    _mount(page)
    _js(page, "() => { for (const id of ['x', 'y']) H.reg(id, { home: 'beside', open: false }); }")
    _js(page, "() => P.open('x')")
    world = _js(page, "() => H.size('world')")
    _js(page, "() => P.open('y')")
    y = _where(page, "y")
    assert y["stack"] == ["x", "y"] and y["front"] == "y" and y["parent"] == "row"
    assert _js(page, "() => H.size('world')") == pytest.approx(world, abs=0.5)
    # Both closed, the room is the world's again.
    _js(page, "() => { P.close('y'); P.close('x'); }")
    page.wait_for_function("(w) => Math.abs(H.size('world') - w) < 0.5", arg=70)


def _beside_a_world_that_cannot_spare_the_room_a_tab_next_to_it(page):
    # The world half the row, 600 pixels: less than BESIDE_LEAST to spare above
    # WORLD_LEAST, so a tab of the tallest stack next to it, Selected-like `sel`.
    _mount(page, root=_root(world=50, heights=(25, 45, 30)))
    _js(page, "() => { H.reg('x', { home: 'beside', open: false }); P.open('x'); }")
    x = _where(page, "x")
    assert x["stack"] == ["sel", "x"] and x["front"] == "x"
    assert _js(page, "() => H.size('world')") == pytest.approx(50, abs=0.5)


def _beside_the_world_it_keeps_its_least_width(page):
    # The world three fifths of the row: what a window beside it takes leaves it about
    # WORLD_LEAST (400) pixels wide, not BESIDE per cent narrower.
    _mount(page, root=_root(world=60))
    _js(page, "() => { H.reg('x', { home: 'beside', open: false }); P.open('x'); }")
    assert _where(page, "x")["parent"] == "row"
    width = _js(page, "() => document.getElementById('world').getBoundingClientRect().width")
    assert width == pytest.approx(400, abs=8)


def _opened_by_the_page_somewhere_else_for_once(page):
    _js(page, "() => { H.reg('x', { home: 'beside', open: false }); P.open('x', { at: 'tabs' }); }")
    x = _where(page, "x")
    assert x["stack"] == ["t1", "t2", "x"] and x["front"] == "x"
    assert _js(page, "() => H.size('world')") == pytest.approx(70, abs=0.5)
    # Closed and opened by a person, it is at its home again.
    _js(page, "() => { P.close('x'); P.open('x'); }")
    assert _where(page, "x")["parent"] == "row"


def _at_the_column_foot_after_nothing(page):
    _js(page, "() => { H.reg('x', { home: 'column', open: false }); P.open('x'); }")
    w = _where(page, "x")
    assert w["parent"] == "column" and w["at"] == len(w["children"]) - 1


# The column holds three stacks of the page's own; by default four at most.
def _a_tab_beside_the_window_it_follows_once_the_column_is_full(page):
    _js(page, "() => H.reg('x', { home: 'column', after: 'sel', open: false })")
    _js(page, "() => H.reg('z', { home: 'column', after: 't1', open: false })")
    _js(page, "() => { P.open('x'); P.open('z'); }")
    assert _where(page, "x")["stack"] == ["x"]  # the fourth stack
    z = _where(page, "z")
    assert z["stack"] == ["t1", "t2", "z"] and z["front"] == "z" and len(z["children"]) == 4


def _never_a_tab_over_a_window_with_a_least_height_once_the_column_is_full(page):
    # `m` (a Machine, its head to stay in view) the fourth stack; `p`, which follows it,
    # a stack of its own under it all the same, `m` still in front of its own.
    _js(page, "() => H.reg('m', { home: 'column', after: 'sel', open: false, least: 200 })")
    _js(page, "() => H.reg('p', { home: 'column', after: 'm', open: false })")
    _js(page, "() => { P.open('m'); P.open('p'); }")
    m, p = _where(page, "m"), _where(page, "p")
    assert m["stack"] == ["m"] and m["front"] == "m"
    assert p["stack"] == ["p"] and p["at"] == m["at"] + 1 and len(p["children"]) == 5


def _a_loud_window_is_in_front_wherever_it_is_placed(page):
    # Registered among the tabs, as the page registers a window, and kept open as a view
    # is laid out: in front each time, where a quiet one would stand behind.
    _mount(page, transient=["x"])
    _js(page, "() => H.reg('x', { home: 'tabs', loud: true })")
    assert _where(page, "x")["front"] == "x"
    _js(page, "() => P.applyView('default')")
    x = _where(page, "x")
    assert x["stack"] == ["t1", "t2", "x"] and x["front"] == "x"


def _a_tab_at_once_in_a_column_of_three(page):
    _mount(page, columnStacks=3)
    _js(page, "() => { H.reg('x', { home: 'column', after: 'sel', open: false }); P.open('x'); }")
    assert _where(page, "x")["stack"] == ["sel", "x"]


def _a_tab_at_the_foot_of_a_full_column_after_nothing(page):
    _mount(page, columnStacks=3)
    _js(page, "() => { H.reg('x', { home: 'column', open: false }); P.open('x'); }")
    w = _where(page, "x")
    assert w["stack"] == ["t1", "t2", "x"] and len(w["children"]) == 3


@pytest.mark.e2e
@pytest.mark.parametrize(
    "case",
    [
        _beside_its_home,
        _beside_kin_when_its_home_is_closed,
        _among_the_tabs,
        _under_the_window_it_follows,
        _with_its_siblings_under_that_window,
        _beside_the_world_with_room_from_the_world,
        _a_second_window_beside_the_world_is_a_tab_of_the_first,
        _beside_a_world_that_cannot_spare_the_room_a_tab_next_to_it,
        _beside_the_world_it_keeps_its_least_width,
        _opened_by_the_page_somewhere_else_for_once,
        _at_the_column_foot_after_nothing,
        _a_tab_beside_the_window_it_follows_once_the_column_is_full,
        _never_a_tab_over_a_window_with_a_least_height_once_the_column_is_full,
        _a_loud_window_is_in_front_wherever_it_is_placed,
        _a_tab_at_once_in_a_column_of_three,
        _a_tab_at_the_foot_of_a_full_column_after_nothing,
    ],
    ids=lambda f: f.__name__.strip("_"),
)
def test_a_window_opens_at_its_home(wm: Page, case):
    case(wm)


# --- a window with nothing to show ----------------------------------------------------


def _minimised(page: Page, pid: str) -> bool:
    return _js(page, "(id) => P.state(id).minimised", pid)


def _alone_its_stack_is_minimised_and_has_its_height_back(page):
    before = _js(page, "() => H.size('sel')")
    _js(page, "() => P.setEmpty('sel')")
    assert _js(page, "() => P.state('sel').empty") is True and _minimised(page, "sel")
    assert _js(page, "() => H.height('sel')") <= 42  # its tabs and a hidden sliver
    _js(page, "() => P.setEmpty('sel', false)")
    assert not _minimised(page, "sel")
    assert _js(page, "() => H.size('sel')") == pytest.approx(before, abs=0.5)


def _in_front_of_one_with_something_it_gives_that_one_the_front(page):
    _js(page, "() => { P.open('b'); P.setEmpty('b'); }")
    assert _where(page, "a")["front"] == "a" and not _minimised(page, "a")


def _emptied_one_by_one_it_keeps_the_window_it_had_in_front(page):
    _js(page, "() => { P.open('a'); P.setEmpty('a'); }")
    assert _where(page, "a")["front"] == "b"
    _js(page, "() => P.setEmpty('b')")
    assert _where(page, "a")["front"] == "a" and _minimised(page, "a")
    _js(page, "() => P.setEmpty('a', false)")
    assert _where(page, "a")["front"] == "a" and not _minimised(page, "a")


def _a_stack_is_minimised_once_all_of_it_is_empty(page):
    _js(page, "() => P.setEmpty('a')")
    assert not _minimised(page, "a")
    _js(page, "() => P.setEmpty('b')")
    assert _minimised(page, "a")


def _its_height_back_is_not_taken_from_the_window_in_use(page):
    _js(page, "() => { P.setEmpty('t1'); P.setEmpty('t2'); }")
    assert _minimised(page, "t1")
    page.locator(".panel[data-panel='a'] .body").click(position={"x": 5, "y": 5})
    a = _js(page, "() => H.height('a')")
    _js(page, "() => P.setEmpty('t1', false)")
    assert not _minimised(page, "t1")
    assert _js(page, "() => H.height('a')") == pytest.approx(a, abs=1)


def _opened_it_has_its_height_back(page):
    _js(page, "() => P.setEmpty('sel')")
    _js(page, "() => P.open('sel')")
    assert not _minimised(page, "sel") and _js(page, "() => H.height('sel')") > 42


def _its_tab_pressed_it_has_its_height_back(page):
    _js(page, "() => P.setEmpty('sel')")
    page.locator(".lm_tab[data-panel='sel']").click()
    assert not _minimised(page, "sel")


def _a_view_lays_it_out_minimised_again(page):
    _js(page, "() => { P.setEmpty('sel'); P.open('sel'); }")
    _js(page, "() => P.applyView('default')")
    assert _minimised(page, "sel")


def _remembered_at_the_height_it_had(page):
    before = _js(page, "() => H.size('sel')")
    _js(page, "() => P.setEmpty('sel')")
    _reload(page)
    assert not _minimised(page, "sel")
    assert _js(page, "() => H.size('sel')") == pytest.approx(before, abs=0.5)


@pytest.mark.e2e
@pytest.mark.parametrize(
    "case",
    [
        _alone_its_stack_is_minimised_and_has_its_height_back,
        _in_front_of_one_with_something_it_gives_that_one_the_front,
        _a_stack_is_minimised_once_all_of_it_is_empty,
        _emptied_one_by_one_it_keeps_the_window_it_had_in_front,
        _its_height_back_is_not_taken_from_the_window_in_use,
        _opened_it_has_its_height_back,
        _its_tab_pressed_it_has_its_height_back,
        _a_view_lays_it_out_minimised_again,
        _remembered_at_the_height_it_had,
    ],
    ids=lambda f: f.__name__.strip("_"),
)
def test_a_window_with_nothing_to_show_gives_its_room_away(wm: Page, case):
    case(wm)


def _aside(page: Page, pid: str) -> bool:
    return _js(page, "(id) => P.state(id).aside", pid)


def _every_stack_but_the_kept_one_is_minimised_to_its_tabs(page):
    before = _js(page, "() => H.height('sel')")
    assert _js(page, "() => P.setAside(['sel'])") == ["a", "b", "t1", "t2"]
    assert _aside(page, "a") and _minimised(page, "a") and _minimised(page, "t1")
    assert not _aside(page, "sel") and not _minimised(page, "sel")
    assert _js(page, "() => H.height('a')") <= 42 and _js(page, "() => H.height('t1')") <= 42
    assert _js(page, "() => H.height('sel')") > before


def _none_kept_puts_none_aside_and_each_has_its_height_back(page):
    sizes = _js(page, "() => ['a', 'sel', 't1'].map((id) => H.size(id))")
    _js(page, "() => P.setAside(['sel'])")
    assert _js(page, "() => P.setAside(null)") == []
    assert not any(_minimised(page, w) for w in ("a", "sel", "t1"))
    assert _js(page, "() => ['a', 'sel', 't1'].map((id) => H.size(id))") == pytest.approx(
        sizes, abs=0.5
    )


def _the_next_keep_brings_back_what_it_wants(page):
    _js(page, "() => P.setAside(['sel'])")
    assert _js(page, "() => P.setAside(['b'])") == ["sel", "t1", "t2"]
    assert not _minimised(page, "a") and _minimised(page, "sel")


def _a_tab_pressed_or_a_window_opened_brings_its_stack_back(page):
    _js(page, "() => P.setAside(['sel'])")
    page.locator(".lm_tab[data-panel='t1']").click()
    assert not _aside(page, "t1") and not _minimised(page, "t1")
    _js(page, "() => P.open('b')")
    assert not _aside(page, "a") and not _minimised(page, "a")


def _a_loud_window_s_stack_is_kept(page):
    _js(page, "() => H.reg('alarm', { home: 't1', loud: true })")
    assert _js(page, "() => P.setAside(['sel'])") == ["a", "b"]
    assert not _minimised(page, "t1")


def _a_column_that_keeps_none_is_narrowed_whole_and_comes_back(page):
    width = "() => H.item('sel').parentItem.parent.element.getBoundingClientRect().width"
    before, world = _js(page, width), _js(page, "() => H.item('world').parentItem.size")
    assert _js(page, "() => P.setAside(['elsewhere'])") == ["a", "b", "sel", "t1", "t2"]
    assert all(_minimised(page, w) for w in ("a", "sel", "t1"))
    assert _js(page, width) <= 165  # ASIDE_WIDE, or the layout's own least width
    assert _js(page, "() => H.item('world').parentItem.size") > world
    # A tab of it pressed: the column has its width back, its other stacks still aside.
    page.locator(".lm_tab[data-panel='sel']").click()
    assert _js(page, width) == pytest.approx(before, abs=3)
    assert not _minimised(page, "sel") and _minimised(page, "a") and _minimised(page, "t1")
    _js(page, "() => P.setAside(null)")
    assert _js(page, "() => H.item('world').parentItem.size") == pytest.approx(world, abs=0.5)


def _a_window_that_has_something_again_stays_aside(page):
    _js(page, "() => { P.setEmpty('t1'); P.setEmpty('t2'); P.setAside(['sel']); }")
    _js(page, "() => { P.setEmpty('t1', false); }")
    assert _minimised(page, "t1")


@pytest.mark.e2e
@pytest.mark.parametrize(
    "case",
    [
        _every_stack_but_the_kept_one_is_minimised_to_its_tabs,
        _none_kept_puts_none_aside_and_each_has_its_height_back,
        _the_next_keep_brings_back_what_it_wants,
        _a_tab_pressed_or_a_window_opened_brings_its_stack_back,
        _a_loud_window_s_stack_is_kept,
        _a_column_that_keeps_none_is_narrowed_whole_and_comes_back,
        _a_window_that_has_something_again_stays_aside,
    ],
    ids=lambda f: f.__name__.strip("_"),
)
def test_stacks_put_aside_leave_the_room_to_the_ones_kept(wm: Page, case):
    """setAside: every stack that holds none of the windows kept is minimised to its
    tabs, whatever it holds, until it is wanted, pressed or opened."""
    case(wm)


# --- a window follows what it holds ----------------------------------------------------


def _heights(page: Page) -> list:
    return _js(page, "() => ['a', 'sel', 't1'].map((id) => Math.round(H.height(id)))")


def _one_that_holds_more_borrows_and_gives_it_back(page):
    before = _heights(page)
    grown = _js(page, "() => H.tall('sel', 600)")
    a, sel, t1 = _heights(page)
    assert sel == round(grown) and sel > before[1] + 200
    # Each stack that gave keeps its tabs and a little: none is taken to nothing.
    assert a >= 90 and t1 >= 90
    _js(page, "() => H.tall('sel', 10)")
    assert _heights(page) == pytest.approx(before, abs=2)


def _one_that_holds_what_it_shows_is_left_alone(page):
    before = _heights(page)
    _js(page, "() => P.fit()")
    assert _heights(page) == before


def _the_window_in_use_is_served_first(page):
    _js(page, "() => { H.tall('sel', 600); H.tall('a', 600); }")
    page.locator(".panel[data-panel='a'] .body").click(position={"x": 5, "y": 5})
    _js(page, "() => P.fit()")
    a, sel, t1 = _heights(page)
    assert a > sel + 100 and t1 < a
    page.locator(".panel[data-panel='sel'] .body").click(position={"x": 5, "y": 5})
    _js(page, "() => P.fit()")
    a, sel, t1 = _heights(page)
    assert sel > a + 100


def _the_window_in_use_gives_nothing(page):
    page.locator(".panel[data-panel='a'] .body").click(position={"x": 5, "y": 5})
    before = _heights(page)
    _js(page, "() => H.tall('sel', 600)")
    a, sel, t1 = _heights(page)
    assert a == before[0] and sel > before[1] and t1 < before[2]


def _a_stack_maximised_is_left_at_the_size_of_the_page(page):
    _js(page, "() => P.maximise('sel')")
    full = _js(page, "() => H.height('sel')")
    assert full > 700
    _js(page, "() => H.tall('a', 600)")
    assert _js(page, "() => H.height('sel')") == full
    _js(page, "() => { P.maximise('sel', false); P.fit(); }")
    assert _heights(page)[0] > 300


def _a_stack_put_aside_or_minimised_takes_no_part(page):
    _js(page, "() => { P.setEmpty('t1'); P.setEmpty('t2'); }")
    low = _js(page, "() => H.height('t1')")
    _js(page, "() => H.tall('sel', 600)")
    assert _js(page, "() => H.height('t1')") == pytest.approx(low, abs=1)
    assert _minimised(page, "t1")


def _a_column_sized_by_hand_stands_until_what_it_holds_changes(page):
    _js(page, "() => H.tall('sel', 600)")
    box = page.locator(".lm_column > .lm_splitter").first.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y + 120, steps=6)
    page.mouse.up()
    page.wait_for_timeout(50)
    dragged = _heights(page)
    assert dragged[0] > 180
    _js(page, "() => P.fit()")
    assert _heights(page) == pytest.approx(dragged, abs=2)
    # What sel holds changes: the column follows it again.
    _js(page, "() => H.tall('sel', 640)")
    assert _heights(page)[1] > dragged[1] + 50


@pytest.mark.e2e
@pytest.mark.parametrize(
    "case",
    [
        _one_that_holds_more_borrows_and_gives_it_back,
        _one_that_holds_what_it_shows_is_left_alone,
        _the_window_in_use_is_served_first,
        _the_window_in_use_gives_nothing,
        _a_stack_maximised_is_left_at_the_size_of_the_page,
        _a_stack_put_aside_or_minimised_takes_no_part,
        _a_column_sized_by_hand_stands_until_what_it_holds_changes,
    ],
    ids=lambda f: f.__name__.strip("_"),
)
def test_a_window_follows_what_it_holds(wm: Page, case):
    """In a column, a stack whose front window holds more than it shows borrows height
    from those that show more than they hold, the one in use first, and gives it back."""
    case(wm)


# --- a window asks for room ------------------------------------------------------------


def _what_must_be_seen_is_given_room_and_scrolled_to(page):
    _js(page, "() => { H.thing('sel', 900, 300, 400); P.fit(); }")
    # Following what it holds, sel has what the column can give; the thing is far
    # under its fold all the same.
    assert _js(page, "() => H.seen('sel')") == 0
    assert _js(page, "() => P.ask(document.querySelector('.thing'))") is True
    _js(page, "() => P.fit()")
    assert _js(page, "() => H.seen('sel')") == 300
    assert _js(page, "() => P.state('sel').asking") is True


def _it_is_served_before_the_window_in_use(page):
    _js(page, "() => { H.tall('a', 700); H.tall('t1', 700); }")
    page.locator(".panel[data-panel='a'] .body").click(position={"x": 5, "y": 5})
    _js(page, "() => P.fit()")
    a, sel, t1 = _heights(page)
    assert sel < 300
    _js(page, "() => { P.ask(H.thing('sel', 40, 420, 40)); P.fit(); }")
    after = _heights(page)
    # The window in use gave, and each that gave keeps its tabs and a little.
    assert after[0] < a and after[1] >= 420 and min(after) >= 90
    assert _js(page, "() => H.seen('sel')") == 420


def _where_a_little_each_is_not_enough_the_others_go_down_to_their_tabs(page):
    _js(page, "() => { H.tall('a', 700); H.tall('t1', 700); P.ask(H.thing('sel', 0, 640)); P.fit(); }")
    a, sel, t1 = _heights(page)
    assert sel >= 640 and 40 <= a < 90 and 40 <= t1 < 90
    assert _js(page, "() => H.seen('sel')") == 640


def _it_ends_when_the_thing_is_hidden(page):
    _js(page, "() => { H.tall('a', 700); H.tall('t1', 700); }")
    before = _heights(page)
    _js(page, "() => { P.ask(H.thing('sel', 0, 420)); P.fit(); }")
    assert _heights(page)[1] >= 420
    _js(page, "() => { document.querySelector('.thing').hidden = true; P.fit(); }")
    assert _js(page, "() => P.state('sel').asking") is False
    assert _heights(page) == pytest.approx(before, abs=2)


def _an_element_says_it_by_an_event_and_says_when_it_is_over(page):
    _js(page, "() => { H.tall('a', 700); H.tall('t1', 700); }")
    said = "(detail) => { document.querySelector('.thing').dispatchEvent(new CustomEvent('panels:ask', { bubbles: true, detail })); P.fit(); }"
    _js(page, "() => { H.thing('sel', 600, 420, 300); }")
    _js(page, said, None)
    assert _js(page, "() => H.seen('sel')") == 420
    _js(page, said, {"over": True})
    assert _js(page, "() => P.state('sel').asking") is False
    # What it holds is followed as any window's is, three that each hold more than
    # there is: the room it had for the ask alone is given back.
    assert _heights(page) == pytest.approx([264, 264, 264], abs=6)


def _behind_a_tab_it_waits_for_its_window_to_be_in_front(page):
    _js(page, "() => { H.tall('sel', 700); H.tall('t1', 700); }")
    before = _heights(page)
    _js(page, "() => { P.ask(H.thing('b', 500, 420, 100)); P.fit(); }")
    assert _where(page, "a")["front"] == "a" and _heights(page) == before
    _js(page, "() => { P.open('b'); P.fit(); }")
    assert _js(page, "() => H.seen('b')") == 420 and _heights(page)[0] >= 420


def _the_body_is_scrolled_once_and_then_left_to_the_person(page):
    _js(page, "() => { P.ask(H.thing('sel', 900, 300, 900)); P.fit(); }")
    assert _js(page, "() => H.seen('sel')") == 300
    _js(page, "() => { document.querySelector('.panel[data-panel=sel] .panel-body-slot').scrollTop = 0; P.fit(); }")
    assert _js(page, "() => H.seen('sel')") == 0 and _heights(page)[1] >= 300


def _a_column_sized_by_hand_ends_it(page):
    _js(page, "() => { H.tall('a', 700); H.tall('t1', 700); P.ask(H.thing('sel', 0, 420)); P.fit(); }")
    box = page.locator(".lm_column > .lm_splitter").first.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y + 60, steps=4)
    page.mouse.up()
    page.wait_for_timeout(50)
    assert _js(page, "() => P.state('sel').asking") is False


def _in_a_stack_maximised_it_is_scrolled_to_and_nothing_is_sized(page):
    _js(page, "() => { H.thing('sel', 1500, 300, 900); P.maximise('sel'); }")
    full = _js(page, "() => H.height('sel')")
    _js(page, "() => { P.ask(document.querySelector('.thing')); P.fit(); }")
    assert _js(page, "() => H.seen('sel')") == 300 and _js(page, "() => H.height('sel')") == full


def _an_element_outside_every_window_asks_nothing(page):
    assert _js(page, "() => P.ask(document.getElementById('world'))") is False
    assert _js(page, "() => P.ask(null)") is False


@pytest.mark.e2e
@pytest.mark.parametrize(
    "case",
    [
        _what_must_be_seen_is_given_room_and_scrolled_to,
        _it_is_served_before_the_window_in_use,
        _where_a_little_each_is_not_enough_the_others_go_down_to_their_tabs,
        _it_ends_when_the_thing_is_hidden,
        _an_element_says_it_by_an_event_and_says_when_it_is_over,
        _behind_a_tab_it_waits_for_its_window_to_be_in_front,
        _the_body_is_scrolled_once_and_then_left_to_the_person,
        _a_column_sized_by_hand_ends_it,
        _in_a_stack_maximised_it_is_scrolled_to_and_nothing_is_sized,
        _an_element_outside_every_window_asks_nothing,
    ],
    ids=lambda f: f.__name__.strip("_"),
)
def test_a_window_asks_for_room(wm: Page, case):
    """ask: what a window says must be seen is given room before any other window of
    its column is served, and its body is scrolled to it, once."""
    case(wm)


# --- room from the world --------------------------------------------------------------


def _a_window_under_the_world_takes_height_from_it_and_gives_it_back(page):
    _js(page, "() => { H.reg('u', { home: 'under', open: false }); P.open('u'); P.fit(); }")
    world, under = _js(page, "() => H.world()")[1], _js(page, "() => H.height('u')")
    grown = _js(page, "() => H.tall('u', 300)")
    assert grown > under + 80 and grown >= 300
    assert _js(page, "() => H.world()")[1] == pytest.approx(world - (grown - under), abs=3)
    _js(page, "() => H.tall('u', 10)")
    assert _js(page, "() => H.world()")[1] == pytest.approx(world, abs=2)


def _the_world_keeps_its_least_height(page):
    _js(page, "() => { H.reg('u', { home: 'under', open: false }); P.open('u'); H.tall('u', 2000); }")
    assert _js(page, "() => H.world()")[1] == pytest.approx(400, abs=3)
    # Nor does a window's ask take it lower.
    _js(page, "() => { P.ask(H.thing('u', 0, 700)); P.fit(); }")
    assert _js(page, "() => H.world()")[1] == pytest.approx(400, abs=3)


def _a_column_beside_the_world_takes_width_from_it_and_gives_it_back(page):
    world, column = _js(page, "() => H.world()")[0], _js(page, "() => H.width('sel')")
    grown = _js(page, "() => H.wide('sel', 520)")
    assert grown >= 520 and grown < 560
    assert _js(page, "() => H.world()")[0] == pytest.approx(world - (grown - column), abs=3)
    # Every stack of the column is as wide: the column borrowed, not the stack.
    assert _js(page, "() => H.width('a')") == grown
    _js(page, "() => H.wide('sel')")
    assert _js(page, "() => [H.world()[0], H.width('sel')]") == pytest.approx([world, column], abs=2)


def _the_world_keeps_its_least_width(page):
    _js(page, "() => H.wide('sel', 3000)")
    assert _js(page, "() => H.world()")[0] == pytest.approx(400, abs=3)


def _words_wider_than_the_window_borrow_nothing(page):
    world = _js(page, "() => H.world()")
    _js(page, "() => H.wide('sel', 900, 'words')")
    assert _js(page, "() => H.world()") == world


def _a_few_pixels_beyond_the_width_borrow_nothing(page):
    world = _js(page, "() => H.world()")
    column = _js(page, "() => H.width('sel')")
    _js(page, "(px) => H.wide('sel', px)", column - 10)
    assert _js(page, "() => H.world()") == world


def _a_row_sized_by_hand_stands_until_what_it_holds_changes(page):
    _js(page, "() => H.wide('sel', 520)")
    box = page.locator(".lm_row > .lm_splitter").first.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 100, y, steps=6)
    page.mouse.up()
    page.wait_for_timeout(50)
    dragged = _js(page, "() => H.world()")[0]
    _js(page, "() => P.fit()")
    assert _js(page, "() => H.world()")[0] == pytest.approx(dragged, abs=2)
    _js(page, "() => H.wide('sel', 600)")
    assert _js(page, "() => H.width('sel')") >= 600


def _a_window_kept_while_a_column_is_put_aside_takes_from_the_world_too(page):
    _js(page, "() => { H.reg('x', { home: 'beside', open: false }); P.open('x'); P.setAside(['x']); P.fit(); }")
    world, has = _js(page, "() => H.world()")[0], _js(page, "() => H.width('x')")
    grown = _js(page, "(px) => H.wide('x', px)", has + 80)
    assert grown >= has + 80
    assert _js(page, "() => H.world()")[0] == pytest.approx(world - (grown - has), abs=3)
    # The column comes back at the width it had, and the window keeps what it holds.
    _js(page, "() => { P.setAside(null); P.fit(); }")
    assert _js(page, "() => H.width('sel')") == pytest.approx(360, abs=6)
    assert _js(page, "() => H.width('x')") >= min(grown, 1200 - 360 - 400 - 20)


def _a_window_closed_gives_the_world_its_width_back(page):
    _js(page, "() => { H.reg('x', { home: 'beside', open: false }); P.open('x'); P.fit(); }")
    world = _js(page, "() => H.world()")[0]
    opened = _js(page, "() => H.width('x')")
    assert _js(page, "() => H.wide('x', 400)") >= 400 > opened
    _js(page, "() => P.close('x')")
    page.wait_for_timeout(50)
    _js(page, "() => P.fit()")
    assert _js(page, "() => H.world()")[0] == pytest.approx(world + opened, abs=8)


@pytest.mark.e2e
@pytest.mark.parametrize(
    "case",
    [
        _a_window_under_the_world_takes_height_from_it_and_gives_it_back,
        _the_world_keeps_its_least_height,
        _a_column_beside_the_world_takes_width_from_it_and_gives_it_back,
        _the_world_keeps_its_least_width,
        _words_wider_than_the_window_borrow_nothing,
        _a_few_pixels_beyond_the_width_borrow_nothing,
        _a_row_sized_by_hand_stands_until_what_it_holds_changes,
        _a_window_kept_while_a_column_is_put_aside_takes_from_the_world_too,
        _a_window_closed_gives_the_world_its_width_back,
    ],
    ids=lambda f: f.__name__.strip("_"),
)
def test_windows_take_room_from_the_world_down_to_its_floor(wm: Page, case):
    """Height under the world and width beside it are borrowed from the world while it
    keeps 400 pixels each way, and given back."""
    case(wm)


# --- a window moved where there is room -----------------------------------------------


def _moved(page: Page, pid: str):
    return _js(page, "(id) => P.state(id).moved", pid)


COLUMN = [["a", "b"], ["sel"], ["t1", "t2"]]


def _one_whose_ask_its_column_cannot_meet_goes_beside_the_world_and_comes_back(page):
    _js(page, "() => { P.ask(H.thing('sel', 0, 700)); P.fit(); }")
    assert _moved(page, "sel") == "beside"
    assert _where(page, "sel")["parent"] == "row" and _where(page, "sel")["stack"] == ["sel"]
    assert _js(page, "() => H.seen('sel')") == 700
    # It asks no more: it is a stack of its own where it stood in its column.
    _js(page, "() => { document.querySelector('.thing').hidden = true; P.fit(); }")
    assert _moved(page, "sel") is None
    assert _where(page, "sel")["children"] == COLUMN and _where(page, "sel")["at"] == 1


def _one_just_opened_as_a_sliver_goes_and_comes_back_to_its_tabs(page):
    # The others of the column hold all they can and are held: a's stack has a sliver.
    _js(page, "() => { H.tall('sel', 420); H.tall('t1', 420); P.hold('sel'); P.hold('t1'); }")
    assert _heights(page)[0] < 200
    _js(page, "() => { H.reg('c', { home: 'a', open: false }); P.open('c'); P.open('b'); H.tall('b', 740); }")
    # c opened beside its home, a, so b stood last of the three.
    assert _where(page, "a")["stack"] == ["a", "c"]
    assert _moved(page, "b") == "beside" and _where(page, "b")["front"] == "b"
    assert _js(page, "() => H.height('b')") >= 740
    # It holds less: back in the stack it left, where it stood among its tabs, in front.
    _js(page, "() => H.tall('b', 40)")
    assert _moved(page, "b") is None
    assert _where(page, "b")["stack"] == ["a", "c", "b"] and _where(page, "b")["front"] == "b"


def _one_just_opened_stays_where_the_page_has_not_asked_for_it_to_be_moved(page):
    _mount(page, moveOpened=False)
    _js(page, "() => { H.tall('sel', 420); H.tall('t1', 420); P.hold('sel'); P.hold('t1'); }")
    _js(page, "() => { P.open('b'); H.tall('b', 740); }")
    assert _heights(page)[0] < 200 and _moved(page, "b") is None
    assert _where(page, "b")["stack"] == ["a", "b"]
    # One that asks is moved all the same.
    _js(page, "() => { P.ask(H.thing('b', 0, 700)); P.fit(); }")
    assert _moved(page, "b") == "beside"


def _one_just_opened_with_room_to_work_in_stays_and_scrolls(page):
    _js(page, "() => { P.open('b'); H.tall('b', 740); }")
    assert _moved(page, "b") is None and _where(page, "b")["stack"] == ["a", "b"]
    assert 200 <= _js(page, "() => H.height('b')") < 740


def _the_room_a_column_has_for_one_more_is_what_its_stacks_show_beyond_what_they_hold(page):
    # Each of the three shows far more than it holds, keeping the least a giver keeps.
    roomy = _js(page, "() => P.roomUnder('sel')")
    assert roomy > 300
    # sel holds all it has, and is in use: it gives nothing, nor do the others now.
    _js(page, "() => { H.tall('a', 700); H.tall('t1', 700); H.tall('sel', 700); }")
    assert _js(page, "() => P.roomUnder('sel')") == 0
    assert _js(page, "() => P.roomUnder('world')") == 0


def _one_neither_asking_nor_just_opened_stays(page):
    _js(page, "() => H.tall('sel', 740)")
    assert _moved(page, "sel") is None and _where(page, "sel")["children"] == COLUMN


def _one_opened_in_the_wake_of_a_press_in_another_window_stays(page):
    _js(page, "() => P.close('sel')")
    page.locator(".panel[data-panel='a'] .body").click(position={"x": 5, "y": 5})
    _js(page, "() => { P.open('sel'); H.tall('sel', 740); }")
    assert _moved(page, "sel") is None and _where(page, "sel")["parent"] == "column"


def _it_goes_only_where_what_it_needs_is_met_whole(page):
    _js(page, "() => { P.ask(H.thing('sel', 0, 1200)); P.fit(); }")
    assert _moved(page, "sel") is None and _where(page, "sel")["children"] == COLUMN


def _with_no_room_beside_the_world_it_goes_under_it(page):
    # The stack beside the world is held, and so are the others of the column.
    _js(page, "() => { H.reg('x', { home: 'beside', open: false }); P.open('x'); P.hold('x'); P.hold('a'); P.hold('t1'); P.fit(); }")
    _js(page, "() => { P.ask(H.thing('sel', 0, 330)); P.fit(); }")
    assert _moved(page, "sel") == "under"
    assert _where(page, "sel")["parent"] == "column" and ["world"] in _where(page, "sel")["children"]
    assert _js(page, "() => H.seen('sel')") == 330 and _js(page, "() => H.world()")[1] >= 400
    assert _where(page, "x")["front"] == "x"


def _never_over_a_window_that_was_moved_there_itself(page):
    _js(page, "() => { H.reg('x', { home: 'column', open: false }); P.open('x'); P.hold('a'); P.hold('sel'); P.hold('t1'); H.tall('x', 700); }")
    assert _moved(page, "x") == "beside"
    _js(page, "() => { P.hold('t1', false); P.ask(H.thing('t1', 0, 720)); P.fit(); }")
    assert _moved(page, "t1") is None and _where(page, "x")["stack"] == ["x"]


def _what_was_moved_still_goes_back_after_a_reload(page):
    _js(page, "() => { P.ask(H.thing('sel', 0, 700)); P.fit(); }")
    assert _moved(page, "sel") == "beside"
    _reload(page)
    # Where it stood, and known as moved: it asks no more, and goes back.
    assert _moved(page, "sel") == "beside" and _where(page, "sel")["parent"] == "row"
    _js(page, "() => P.fit()")
    assert _moved(page, "sel") is None
    assert _where(page, "sel")["children"] == COLUMN and _where(page, "sel")["at"] == 1


def _never_while_the_pointer_is_over_it(page):
    box = page.locator(".panel[data-panel='sel']").bounding_box()
    page.mouse.move(box["x"] + 20, box["y"] + 20)
    _js(page, "() => { P.ask(H.thing('sel', 0, 700)); P.fit(); }")
    assert _moved(page, "sel") is None
    # The pointer leaves it, and it is looked at again.
    page.mouse.move(200, 300)
    page.wait_for_function("() => P.state('sel').moved === 'beside'", timeout=5000)


def _closed_or_dragged_elsewhere_it_is_where_a_person_put_it(page):
    _js(page, "() => { P.ask(H.thing('sel', 0, 700)); P.fit(); }")
    assert _moved(page, "sel") == "beside"
    _onto_the_worlds_left(page, "sel")
    _js(page, "() => { document.querySelector('.thing').hidden = true; P.fit(); }")
    assert _moved(page, "sel") is None and _where(page, "sel")["parent"] == "row"
    assert _where(page, "sel")["at"] == 0


def _a_view_laid_out_forgets_what_was_moved(page):
    _js(page, "() => { P.ask(H.thing('sel', 0, 700)); P.fit(); }")
    assert _moved(page, "sel") == "beside"
    _js(page, "() => P.reset()")
    assert _moved(page, "sel") is None and _where(page, "sel")["children"] == COLUMN
    # It asks still, so it is moved again as one that asks is.
    _js(page, "() => P.fit()")
    assert _moved(page, "sel") == "beside"


@pytest.mark.e2e
@pytest.mark.parametrize(
    "case",
    [
        _one_whose_ask_its_column_cannot_meet_goes_beside_the_world_and_comes_back,
        _one_just_opened_as_a_sliver_goes_and_comes_back_to_its_tabs,
        _one_just_opened_stays_where_the_page_has_not_asked_for_it_to_be_moved,
        _one_just_opened_with_room_to_work_in_stays_and_scrolls,
        _the_room_a_column_has_for_one_more_is_what_its_stacks_show_beyond_what_they_hold,
        _one_neither_asking_nor_just_opened_stays,
        _one_opened_in_the_wake_of_a_press_in_another_window_stays,
        _it_goes_only_where_what_it_needs_is_met_whole,
        _with_no_room_beside_the_world_it_goes_under_it,
        _never_over_a_window_that_was_moved_there_itself,
        _never_while_the_pointer_is_over_it,
        _what_was_moved_still_goes_back_after_a_reload,
        _closed_or_dragged_elsewhere_it_is_where_a_person_put_it,
        _a_view_laid_out_forgets_what_was_moved,
    ],
    ids=lambda f: f.__name__.strip("_"),
)
def test_a_window_is_moved_where_its_column_has_no_room(wm: Page, case):
    """A window whose ask cannot be met in its column, or one just opened that holds
    more than the column gives, goes beside the world or under it, and back."""
    case(wm)


# --- a stack held --------------------------------------------------------------------


def _held(page: Page, pid: str) -> bool:
    return _js(page, "(id) => P.state(id).held", pid)


def _it_keeps_its_size_while_the_others_make_room(page):
    before = _heights(page)
    assert _js(page, "() => P.hold('t1')") is True
    _js(page, "() => H.tall('sel', 600)")
    a, sel, t1 = _heights(page)
    assert t1 == before[2] and sel > before[1] + 100 and a < before[0]


def _what_it_had_borrowed_is_its_own(page):
    _js(page, "() => H.tall('sel', 500)")
    grown = _heights(page)
    assert grown[1] >= 500
    _js(page, "() => { P.hold('sel'); H.tall('sel', 10); }")
    assert _heights(page) == pytest.approx(grown, abs=2)
    # Let go, it follows what it holds again, and the others have their room back.
    assert _js(page, "() => P.hold('sel', false)") is False
    _js(page, "() => P.fit()")
    assert _heights(page)[1] < 300


def _it_gives_nothing_to_a_window_s_ask(page):
    _js(page, "() => { P.hold('a'); P.hold('t1'); }")
    before = _heights(page)
    _js(page, "() => { P.ask(H.thing('sel', 900, 200, 400)); P.fit(); }")
    assert _heights(page) == before
    # The ask's window is scrolled to the thing all the same.
    assert _js(page, "() => H.seen('sel')") == 200


def _it_is_not_minimised_for_being_empty(page):
    before = _heights(page)
    _js(page, "() => { P.hold('t1'); P.setEmpty('t1'); P.setEmpty('t2'); }")
    assert not _minimised(page, "t1") and _heights(page) == before


def _it_is_not_put_aside(page):
    _js(page, "() => P.hold('t1')")
    assert set(_js(page, "() => P.setAside(['sel'])")) == {"a", "b"}
    assert not _aside(page, "t1") and _aside(page, "a")


def _the_mark_in_its_header_holds_it_and_lets_it_go(page):
    expect(page.locator(".lm_stack:has(#world) .lm_hold")).to_have_count(0)
    mark = page.locator(".lm_stack:has(.lm_tab[data-panel='sel']) .lm_hold")
    expect(mark).to_have_attribute("aria-pressed", "false")
    mark.click()
    expect(mark).to_have_attribute("aria-pressed", "true")
    assert _held(page, "sel") and not _held(page, "a")
    expect(page.locator(".lm_stack.held")).to_have_count(1)
    mark.click()
    expect(mark).to_have_attribute("aria-pressed", "false")
    assert not _held(page, "sel")


def _it_is_remembered_with_the_layout_and_a_reset_lets_it_go(page):
    _js(page, "() => P.hold('t2')")
    page.wait_for_function("() => P.remembered()")
    _reload(page)
    assert _held(page, "t1") and _held(page, "t2") and not _held(page, "sel")
    expect(page.locator(".lm_stack:has(.lm_tab[data-panel='t1']) .lm_hold")).to_have_attribute(
        "aria-pressed", "true"
    )
    _js(page, "() => P.reset()")
    assert not _held(page, "t1")


@pytest.mark.e2e
@pytest.mark.parametrize(
    "case",
    [
        _it_keeps_its_size_while_the_others_make_room,
        _what_it_had_borrowed_is_its_own,
        _it_gives_nothing_to_a_window_s_ask,
        _it_is_not_minimised_for_being_empty,
        _it_is_not_put_aside,
        _the_mark_in_its_header_holds_it_and_lets_it_go,
        _it_is_remembered_with_the_layout_and_a_reset_lets_it_go,
    ],
    ids=lambda f: f.__name__.strip("_"),
)
def test_a_stack_held_keeps_its_size(wm: Page, case):
    """hold: a stack a person holds neither borrows nor gives while the others react,
    and is held again when the layout is opened as it was left."""
    case(wm)


@pytest.mark.e2e
@pytest.mark.parametrize("reloaded", [False, True], ids=["at-once", "after-a-reload"])
def test_with_the_world_alone_on_the_root_a_window_opens_beside_it(wm: Page, reloaded: bool):
    """Every window closed, GoldenLayout lays the world's stack on the root, where
    nothing can stand beside it: a window opened is laid out in a row with it, at once
    or once the page has remembered the world alone."""
    _js(wm, "() => { for (const id of ['a', 'b', 'sel', 't1', 't2']) P.close(id); }")
    if reloaded:
        _reload(wm)
        assert _js(wm, "() => ['a', 'b', 'sel', 't1', 't2'].some((id) => P.isOpen(id))") is False
    _js(wm, "() => P.open('sel')")
    assert _where(wm, "sel")["parent"] in ("row", "column")
    assert _where(wm, "world")["parent"] == "row"



# --- a window docked under the world ---------------------------------------------------


def _world_column(page: Page) -> dict:
    """The world's stack's parent, its kind and its size in its own parent, and the
    world's own size in it."""
    return _js(
        page,
        """() => { const ws = H.item('world').parentItem, col = ws.parent;
            return { kind: col.type, size: col.size, world: ws.size,
                     at: col.parent?.contentItems?.indexOf(col) ?? null }; }""",
    )


def _under_the_world_with_room_from_its_height(page):
    _js(page, "() => { H.reg('x', { home: 'under', open: false }); P.open('x'); }")
    x, world = _where(page, "x"), _world_column(page)
    # A stack of its own right under the world, in the world's own column, which stands
    # in the row as wide as the world did; the world's height given UNDER per cent.
    assert x["parent"] == "column" and x["stack"] == ["x"] and x["front"] == "x"
    assert x["children"] == [["world"], ["x"]] and x["at"] == 1
    assert world["kind"] == "column" and world["size"] == pytest.approx(70, abs=0.5)
    assert world["world"] == pytest.approx(74, abs=0.5)
    # Closed, the world is alone in its row again, as wide as it was.
    _js(page, "() => P.close('x')")
    page.wait_for_function("() => H.where('world').parent === 'row'")
    assert _js(page, "() => H.size('world')") == pytest.approx(70, abs=0.5)


def _a_second_window_under_the_world_is_a_tab_of_the_first(page):
    _js(page, "() => { for (const id of ['x', 'y']) H.reg(id, { home: 'under', open: false }); }")
    _js(page, "() => { P.open('x'); P.open('y'); }")
    y = _where(page, "y")
    assert y["stack"] == ["x", "y"] and y["front"] == "y" and y["children"] == [["world"], ["x", "y"]]


def _beside_the_world_beside_what_is_docked_under_it(page):
    # A window beside the world stands beside the world's column, not in it, its room
    # from the column's; closed, the column has it back.
    page.set_viewport_size({"width": 2000, "height": 800})
    _mount(page)
    _js(page, "() => { H.reg('x', { home: 'under', open: false }); P.open('x'); }")
    _js(page, "() => { H.reg('y', { home: 'beside', open: false }); P.open('y'); }")
    y, world = _where(page, "y"), _world_column(page)
    assert y["parent"] == "row" and y["at"] == world["at"] + 1
    assert world["kind"] == "column" and world["size"] == pytest.approx(42, abs=0.5)
    assert _where(page, "x")["children"] == [["world"], ["x"]]
    _js(page, "() => P.close('y')")
    page.wait_for_function("() => Math.abs(H.item('world').parentItem.parent.size - 70) < 0.5")


def _a_column_window_never_opens_under_the_world(page):
    # Every window of the column closed, a window whose home is the column opens beside
    # the world and what is docked under it, not in the world's own column.
    _js(page, "() => { for (const id of ['a', 'b', 'sel', 't1', 't2']) P.close(id); }")
    _js(page, "() => { H.reg('x', { home: 'under', open: false }); P.open('x'); }")
    _js(page, "() => { H.reg('z', { home: 'column', open: false }); P.open('z'); }")
    assert _where(page, "z")["parent"] == "row"
    assert _where(page, "x")["children"] == [["world"], ["x"]]


def _kept_under_the_world_as_a_view_is_laid_out(page):
    # Made for the moment, open as a view is laid out: under the world again.
    _mount(page, transient=["x"])
    _js(page, "() => { H.reg('x', { home: 'under', open: false }); P.open('x'); }")
    _js(page, "() => P.applyView('default')")
    x = _where(page, "x")
    assert x["children"] == [["world"], ["x"]] and x["front"] == "x"
    assert _world_column(page)["size"] == pytest.approx(70, abs=0.5)


@pytest.mark.e2e
@pytest.mark.parametrize(
    "case",
    [
        _under_the_world_with_room_from_its_height,
        _a_second_window_under_the_world_is_a_tab_of_the_first,
        _beside_the_world_beside_what_is_docked_under_it,
        _a_column_window_never_opens_under_the_world,
        _kept_under_the_world_as_a_view_is_laid_out,
    ],
    ids=lambda f: f.__name__.strip("_"),
)
def test_a_window_docked_under_the_world(wm: Page, case):
    case(wm)


# --- views ----------------------------------------------------------------------

VIEW = {
    "row": [
        {"world": True, "size": 50},
        {
            "column": [
                {"stack": ["sel", "nowhere"], "size": 40},
                {"stack": ["t2", "t1"], "active": "t1"},
            ]
        },
    ]
}


@pytest.mark.e2e
def test_a_view_lays_out_what_it_names_and_leaves_out_what_the_page_has_not(wm: Page):
    _js(wm, "(v) => P.defineView('v', { title: 'V', layout: v })", VIEW)
    assert _js(wm, "() => P.applyView('v')") is True
    assert _where(wm, "sel")["stack"] == ["sel"]  # `nowhere` is no window of the page's
    t = _where(wm, "t1")
    assert t["stack"] == ["t2", "t1"] and t["front"] == "t1"
    assert _js(wm, "() => P.isOpen('a')") is False  # a window the view leaves out is closed
    assert _js(wm, "() => P.applyView('default')") is True
    assert _where(wm, "a")["stack"] == ["a", "b"]


@pytest.mark.e2e
def test_a_view_that_needs_a_window_the_page_has_not_says_so_and_does_nothing(wm: Page):
    _js(
        wm,
        "(v) => P.defineView('v', { title: 'V', layout: v, requires: 'm', hint: 'its ring' })",
        VIEW,
    )
    assert _js(wm, "() => P.viewMissing('v')") == {"id": "m", "title": "V", "hint": "its ring"}
    assert _js(wm, "() => P.applyView('v')") is False
    assert _where(wm, "a") is not None  # nothing moved
    button = _js(
        wm,
        """() => { const into = document.createElement('div'); P.fillViews(into);
            const b = into.querySelector("[data-view='v']");
            return [b.disabled, b.getAttribute('aria-disabled'), b.title]; }""",
    )
    # Greyed as every control the page greys is (can.js): disabled, to assistive
    # technology too, and "Disabled: <why>. <what it does>".
    assert button == [
        True,
        "true",
        "Disabled: V lays out V's windows: open V first (its ring). The windows laid out as V",
    ]
    # The views are fillViews' to draw, under their heading: the Windows menu has none.
    drawn = _js(
        wm,
        """() => { const views = document.createElement('div'), menu = document.createElement('div');
            P.fillViews(views); P.fillMenu(menu);
            return [views.firstElementChild.textContent, views.querySelectorAll('.view-item').length > 1,
                views.querySelectorAll('[data-window]').length,
                menu.querySelectorAll('.view-item, [data-view]').length,
                menu.querySelectorAll('.window-item[data-window]').length > 0]; }""",
    )
    assert drawn == ["Views", True, 0, 0, True]
    _js(wm, "() => H.reg('m', { open: false })")
    assert _js(wm, "() => P.viewMissing('v')") is None and _js(wm, "() => P.applyView('v')") is True


@pytest.mark.e2e
def test_a_page_with_its_own_way_to_a_view_is_asked_and_its_refusal_is_greyed_not_dead(wm: Page):
    """The page's own way with a view (fillViews' `views`): its entry says what the page
    says of it, greyed where the page refuses it -- disabled to assistive technology,
    "Disabled: <why>. <what it does>" -- and a press goes to the page either way, which
    may open what the view needs, or say why it cannot."""
    _js(
        wm,
        "(v) => P.defineView('v', { title: 'V', layout: v, requires: 'm', hint: 'its ring' })",
        VIEW,
    )
    drawn = _js(
        wm,
        """() => { const into = document.createElement('div'); window.pressed = []; window.menuClosed = 0;
            P.fillViews(into, { done: () => { window.menuClosed += 1; }, views: {
                offer: (id) => (id === 'v' ? { refused: 'Nothing to open', title: null } : { refused: null, title: id === 'default' ? 'The page says' : null }),
                press: (id) => window.pressed.push(id) } });
            const of = (id) => { const b = into.querySelector(`[data-view='${id}']`);
                return [b.disabled, b.getAttribute('aria-disabled'), b.title]; };
            const out = { v: of('v'), default: of('default') };
            into.querySelector("[data-view='v']").click();
            into.querySelector("[data-view='default']").click();
            return out; }""",
    )
    assert drawn["v"] == [False, "true", "Disabled: Nothing to open. The windows laid out as V"]
    assert drawn["default"] == [False, None, "The page says"]
    # Each press went to the page, the refused one too, and nothing was laid out here.
    assert _js(wm, "() => [window.pressed, window.menuClosed]") == [["v", "default"], 2]
    assert _where(wm, "a") is not None


@pytest.mark.e2e
def test_a_window_with_a_least_height_is_given_it_where_it_opens_and_in_a_view(wm: Page):
    """A window with a least height, opened in the column, is given it; a view that lays
    it out lower gives it it too, from the stacks beside it, which keep their tabs."""
    _js(wm, "() => H.reg('m', { home: 'column', after: 'sel', open: false, least: 360 })")
    _js(wm, "() => P.open('m')")
    assert _js(wm, "() => H.height('m')") >= 359
    low = {
        "row": [
            {"world": True, "size": 60},
            {
                "column": [
                    {"stack": ["a"], "size": 45},
                    {"stack": ["m"], "size": 10},
                    {"stack": ["sel"], "size": 45},
                ]
            },
        ]
    }
    _js(wm, "(v) => P.defineView('low', { title: 'Low', layout: v })", low)
    assert _js(wm, "() => P.applyView('low')") is True
    assert _js(wm, "() => H.height('m')") >= 359
    assert min(_js(wm, "() => [H.height('a'), H.height('sel')]")) >= 40
    # A window with none is laid out as the view says.
    _js(wm, "() => { P.unregister('m'); H.reg('m', { open: false }); P.applyView('low'); }")
    assert _js(wm, "() => H.height('m')") < 120


@pytest.mark.e2e
@pytest.mark.parametrize("was_open", [True, False], ids=["open-stays-open", "closed-stays-closed"])
def test_a_window_made_for_the_moment_keeps_its_state_through_a_view(wm: Page, was_open: bool):
    _mount(wm, transient=["m"])
    _js(wm, "(o) => { H.reg('m', { home: 'beside', open: o }); }", was_open)
    assert _js(wm, "() => P.isOpen('m')") is was_open
    _js(wm, "() => P.applyView('default')")
    assert _js(wm, "() => P.isOpen('m')") is was_open


# --- what a browser remembers -----------------------------------------------------


def _reload(page: Page, **extra) -> None:
    page.wait_for_function("() => P.remembered()", timeout=5000)
    page.reload()
    page.wait_for_function("() => window.__ready === true")
    _mount(page, **extra)


@pytest.mark.e2e
def test_a_layout_is_remembered_and_a_window_made_for_the_moment_is_not(wm: Page):
    _mount(wm, transient=["m"])
    _js(wm, "() => { H.reg('m', { home: 'beside' }); P.close('t2'); P.open('b'); }")
    wm.wait_for_function("() => P.remembered()", timeout=5000)
    saved = _js(wm, "() => localStorage.getItem('windows.test')")
    assert '"componentType":"b"' in saved and '"componentType":"m"' not in saved
    _reload(wm, transient=["m"])
    assert _js(wm, "() => P.isOpen('t2')") is False  # closed by a person, it stays closed
    assert _where(wm, "b")["front"] == "b"


@pytest.mark.e2e
def test_a_window_the_page_did_not_name_is_closed_by_a_reload_and_registering_it_says_so(
    wm: Page,
):
    """A window registered that the page gave neither as known nor as made for the
    moment is left out of the layout remembered, so a reload closes it: registering it
    says so on the console. One the page named as known is open again."""
    said = []
    wm.on("console", lambda m: said.append(m.text) if "a reload closes it" in m.text else None)
    mine = [["k", {"home": "beside"}], ["u", {"home": "beside"}]]
    _mount(wm, known=["k"], register=PAGE_WINDOWS + mine)
    assert any("window u " in s for s in said) and not any("window k " in s for s in said)
    _reload(wm, known=["k"], register=PAGE_WINDOWS + mine)
    assert _js(wm, "() => P.isOpen('k')") is True
    assert _js(wm, "() => P.isOpen('u')") is False


def _drag(page: Page, splitter: str, dx: int = 0, dy: int = 0) -> None:
    box = page.locator(splitter).first.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + dx, y + dy, steps=6)
    page.mouse.up()
    page.wait_for_timeout(50)


def _what_a_stack_borrowed_is_not_remembered_as_its_size(page):
    before = _heights(page)
    _js(page, "() => H.tall('sel', 600)")
    assert _heights(page)[1] > before[1] + 200
    _reload(page)
    # Its windows hold little again: every stack is at the size it had of its own.
    _js(page, "() => P.fit()")
    assert _heights(page) == pytest.approx(before, abs=2)


def _a_held_stack_is_remembered_at_the_size_it_is_held_at(page):
    _js(page, "() => { H.tall('sel', 600); P.hold('sel'); }")
    grown = _heights(page)
    _reload(page)
    _js(page, "() => P.fit()")
    assert _held(page, "sel") and _heights(page) == pytest.approx(grown, abs=3)


def _a_column_sized_by_hand_is_as_sized_after_a_reload(page):
    _js(page, "() => H.tall('sel', 600)")
    _drag(page, ".lm_column > .lm_splitter", dy=120)
    dragged = _heights(page)
    _reload(page)
    # Its windows are filling, and hold less than when it was sized: it stands.
    _js(page, "() => { H.tall('a', 500); P.fit(); }")
    assert _heights(page) == pytest.approx(dragged, abs=2)
    # They hold what they held when it was sized, and it stands as one sized just now.
    _js(page, "() => { H.tall('a', 10); H.tall('sel', 600); }")
    assert _heights(page) == pytest.approx(dragged, abs=2)
    _reload(page)
    _js(page, "() => H.tall('sel', 600)")
    assert _heights(page) == pytest.approx(dragged, abs=2)
    # Then they hold something else, and the column follows them again.
    _js(page, "() => { H.tall('sel', 10); H.tall('a', 500); }")
    assert _heights(page)[0] > dragged[0] + 50


def _a_person_working_in_it_has_it_follow_them_at_once(page):
    _js(page, "() => H.tall('sel', 600)")
    _drag(page, ".lm_column > .lm_splitter", dy=120)
    dragged = _heights(page)
    _reload(page)
    _js(page, "() => H.tall('a', 500)")
    assert _heights(page) == pytest.approx(dragged, abs=2)
    page.locator(".panel[data-panel='a'] .body").click(position={"x": 5, "y": 5})
    _js(page, "() => P.fit()")
    assert _heights(page)[0] > dragged[0] + 50


def _a_row_sized_by_hand_is_as_sized_after_a_reload(page):
    _js(page, "() => H.wide('sel', 520)")
    _drag(page, ".lm_row > .lm_splitter", dx=100)
    dragged = _js(page, "() => H.world()")[0]
    _reload(page)
    # Following what sel holds now, the world would be at its floor.
    _js(page, "() => H.wide('sel', 700)")
    assert _js(page, "() => H.world()")[0] == pytest.approx(dragged, abs=4)
    assert dragged > 600


@pytest.mark.e2e
@pytest.mark.parametrize(
    "case",
    [
        _what_a_stack_borrowed_is_not_remembered_as_its_size,
        _a_held_stack_is_remembered_at_the_size_it_is_held_at,
        _a_column_sized_by_hand_is_as_sized_after_a_reload,
        _a_person_working_in_it_has_it_follow_them_at_once,
        _a_row_sized_by_hand_is_as_sized_after_a_reload,
    ],
    ids=lambda f: f.__name__.strip("_"),
)
def test_sizes_are_remembered_as_a_person_left_them(wm: Page, case):
    """A reload opens each stack at its own size, without what it had borrowed for the
    moment, and a column or row sized by hand as it was dragged."""
    case(wm)


CHOSEN = ["gone", "y", "z", "w"]


@pytest.mark.e2e
@pytest.mark.parametrize("front", ["y", "z", "w"])
def test_a_remembered_stack_keeps_the_window_it_had_in_front(wm: Page, front: str):
    """A remembered stack loses a window the page no longer has; the one that was in
    front stays in front, wherever it now stands."""
    stack = {"type": "stack", "content": [{**TAB, "componentType": c, "id": c} for c in CHOSEN]}
    root = {**ROOT_LAYOUT, "content": [ROOT_LAYOUT["content"][0], stack]}
    _mount(wm, root=root, register=[[c, {}] for c in CHOSEN])
    _js(wm, "(id) => P.open(id)", front)
    # The page again, without `gone`: its own layout no longer names it.
    _reload(wm, known=CHOSEN[1:], register=[[c, {}] for c in CHOSEN[1:]])
    assert _js(wm, "() => P.isOpen('gone')") is False
    w = _where(wm, "y")
    assert w["stack"] == CHOSEN[1:] and w["front"] == front


@pytest.mark.e2e
def test_a_remembered_layout_the_page_cannot_read_is_ignored(wm: Page):
    wm.evaluate('() => localStorage.setItem(\'windows.test\', \'{"root": {"type": "stack"}}\')')
    wm.reload()
    wm.wait_for_function("() => window.__ready === true")
    _mount(wm)
    assert _where(wm, "a")["stack"] == ["a", "b"]


# --- a window's life ----------------------------------------------------------------


@pytest.mark.e2e
def test_a_windows_body_is_filled_when_first_shown_and_it_is_told_after(wm: Page):
    _js(wm, "() => H.reg('x', { home: 'beside', open: false, lazy: true, told: true })")
    assert _js(wm, "() => H.log.slice()") == []
    _js(wm, "() => P.open('x')")
    # Filled before open returns, so a verb sent to it next finds it.
    assert _js(wm, "() => !!document.querySelector(\".panel[data-panel='x'] .body\")") is True
    log = _js(wm, "() => H.log.slice()")
    assert log[0] == "fill x" and "close x" not in log
    _js(wm, "() => { P.close('x'); P.open('x'); }")
    log = _js(wm, "() => H.log.slice()")
    assert log.count("fill x") == 1  # filled once
    assert log.index("close x") < len(log) - 1 and log[-1] == "open x"


@pytest.mark.e2e
def test_a_window_taken_away_and_registered_again_is_the_same_body(wm: Page):
    _js(
        wm,
        "() => { window.kept = H.body('x'); P.register('x', { title: 'x', body: kept, home: 'beside' }); }",
    )
    _js(wm, "() => P.unregister('x')")
    assert _js(wm, "() => P.state('x')") is None
    _js(wm, "() => P.register('x', { title: 'x', body: kept, home: 'beside' })")
    assert (
        _js(wm, "() => document.querySelector(\".panel[data-panel='x'] .body\") === kept") is True
    )


@pytest.mark.e2e
def test_a_tab_says_something_new_and_wears_its_flag(wm: Page):
    _js(wm, "() => P.retitle('b', 'b (3)', { flag: 'bad' })")
    tab = wm.locator(".lm_tab[data-panel='b']")
    expect(tab).to_have_class(re.compile(r"\bbad\b"))
    expect(tab).to_contain_text("b (3)")
    _js(wm, "() => P.retitle('b', 'b')")
    expect(tab).not_to_have_class(re.compile(r"\bbad\b"))


@pytest.mark.e2e
def test_a_loud_window_wears_it_on_its_tab_and_its_frame(wm: Page):
    _js(wm, "() => H.reg('x', { home: 'beside', loud: true })")
    expect(wm.locator(".lm_tab[data-panel='x']")).to_have_class(re.compile(r"\bloud\b"))
    expect(
        wm.locator(".panel-window.loud", has=wm.locator(".panel[data-panel='x']"))
    ).to_have_count(1)


# --- what a person moves ----------------------------------------------------------------


def _tab(page: Page, pid: str):
    return page.locator(f".lm_tab[data-panel='{pid}']")


def _onto_the_worlds_left(page: Page, pid: str) -> None:
    """A window's tab dropped on the world's left edge: a stack of its own there."""
    world = page.locator("#world").bounding_box()
    windows.drag(page, _tab(page, pid), (world["x"] + 30, world["y"] + world["height"] / 2))
    page.wait_for_function(
        "(id) => H.where(id).stack.length === 1 && H.where(id).at < H.where('world').at", arg=pid
    )


def _onto_sels_stack(page: Page, pid: str) -> None:
    """A window's tab dropped on sel's header, just after sel's tab."""
    tab = _tab(page, "sel").bounding_box()
    windows.drag(
        page, _tab(page, pid), (tab["x"] + tab["width"] + 20, tab["y"] + tab["height"] / 2)
    )
    page.wait_for_function("(id) => H.where(id).stack.includes('sel')", arg=pid)


def _on_another_stack_it_stays_there_when_opened_again(page):
    _onto_sels_stack(page, "t2")
    _js(page, "() => P.open('t2')")
    w = _where(page, "t2")
    assert w["stack"] == ["sel", "t2"] and w["front"] == "t2"


def _on_the_worlds_left_it_is_a_window_of_its_own_with_a_tab(page):
    _onto_the_worlds_left(page, "sel")
    _js(page, "() => P.open('sel')")
    assert _where(page, "sel")["parent"] == "row"
    expect(_tab(page, "sel")).to_be_visible()
    assert page.locator("#world").bounding_box()["x"] > 100


def _on_the_worlds_right_quarter_it_is_a_window_of_its_own_with_a_tab(page):
    world = page.locator("#world").bounding_box()
    to = (world["x"] + world["width"] * 0.85, world["y"] + world["height"] / 2)
    windows.drag(page, _tab(page, "t1"), to)
    page.wait_for_function("() => H.where('t1').stack.length === 1")
    expect(_tab(page, "t1")).to_be_visible()
    # The world's own stack still shows no header.
    expect(page.locator(".lm_stack:has(#world) > .lm_header")).to_be_hidden()


def _moved_it_is_where_it_was_put_after_a_reload(page):
    _onto_the_worlds_left(page, "sel")
    _reload(page)
    w = _where(page, "sel")
    assert w["stack"] == ["sel"] and w["at"] < _where(page, "world")["at"]


def _reset_puts_every_window_back_at_its_home(page):
    before = {pid: _where(page, pid) for pid in ("sel", "t2")}
    _onto_the_worlds_left(page, "sel")
    _onto_sels_stack(page, "t2")
    _js(page, "() => P.reset()")
    assert {pid: _where(page, pid) for pid in ("sel", "t2")} == before


def _made_for_the_moment_closed_and_opened_again_it_is_at_its_home(page):
    _mount(page, transient=["m"])
    _js(page, "() => { H.reg('m', { home: 'tabs', open: false }); P.open('m'); }")
    _onto_sels_stack(page, "m")
    _js(page, "() => P.open('m')")
    assert _where(page, "m")["stack"] == ["sel", "m"]
    _js(page, "() => { P.close('m'); P.open('m'); }")
    w = _where(page, "m")
    assert w["stack"] == ["t1", "t2", "m"] and w["front"] == "m"


def _the_splitter_beside_the_world_keeps_its_width_after_a_reload(page):
    before = _js(page, "() => H.size('world')")
    splitter = page.locator(".lm_root > .lm_row > .lm_splitter").first
    box = splitter.bounding_box()
    windows.drag(page, splitter, (box["x"] - 120, box["y"] + box["height"] / 2))
    page.wait_for_function("(w) => H.size('world') < w - 5", arg=before)
    moved = _js(page, "() => H.size('world')")
    _reload(page)
    assert _js(page, "() => H.size('world')") == pytest.approx(moved, abs=0.5)


@pytest.mark.e2e
@pytest.mark.parametrize(
    "case",
    [
        _on_another_stack_it_stays_there_when_opened_again,
        _on_the_worlds_left_it_is_a_window_of_its_own_with_a_tab,
        _on_the_worlds_right_quarter_it_is_a_window_of_its_own_with_a_tab,
        _moved_it_is_where_it_was_put_after_a_reload,
        _reset_puts_every_window_back_at_its_home,
        _made_for_the_moment_closed_and_opened_again_it_is_at_its_home,
        _the_splitter_beside_the_world_keeps_its_width_after_a_reload,
    ],
    ids=lambda f: f.__name__.strip("_"),
)
def test_a_window_a_person_moves_stays_where_it_is_put(wm: Page, case):
    case(wm)


# --- focused systems ------------------------------------------------------------------


def _system(sid: str, sections, *, transient: bool = False, view=None) -> System:
    """A system of the test's own, written as the registry writes one: its main window
    the system's id, its view (unless given) the world and a stack of every window."""
    return System(
        id=sid,
        title=sid.title(),
        group=sid.title(),
        main=sid,
        sections=tuple(sections),
        view=view
        or {"row": [{"world": True}, {"stack": [sid, *(f"{sid}-{s.id}" for s in sections)]}]},
        cell=f"{sid.title()} view",
        opened_by=f"{sid.title()}'s ring",
        transient=transient,
    )


# Two systems as the page is given them (apothecary/systems.py's manifest): Alpha, which
# lasts, a section beside its main window and one in the column; Beta, made for the
# moment, its sections in the column.
SYSTEMS = manifest(
    (
        _system(
            "alpha",
            [
                Section("one", "One", "the first", home="alpha", verbs=("alpha:one",)),
                Section("two", "Two", "the second", home="column", verbs=("alpha:pre:",)),
            ],
        ),
        _system(
            "beta",
            [
                Section("x", "X", "an x", home="column", verbs=("beta:x",)),
                Section("y", "Y", "a y", home="column"),
            ],
            transient=True,
        ),
    )
)

MOUNT_SYSTEMS = """(systems) => {
    const { mountSystems } = window.__wm;
    window.mounted = 0;
    window.redrawn = 0;
    window.S = mountSystems(P, systems, {
        alpha: {
            main: { title: 'Alpha' },
            mount: (slot, sections) => {
                window.mounted += 1;
                for (const [id, el] of Object.entries(sections)) el.textContent = `drawn ${id}`;
                return { redraw: () => { window.redrawn += 1; } };
            },
        },
        beta: { mount: () => ({}) },
    });
}"""


def _systems(page: Page) -> None:
    known = page.evaluate("(s) => window.__wm.knownWindows(s)", SYSTEMS)
    transient = page.evaluate("(s) => window.__wm.transientWindows(s)", SYSTEMS)
    assert known == ["alpha", "alpha-one", "alpha-two", "beta", "beta-x", "beta-y"]
    assert transient == ["beta", "beta-x", "beta-y"]
    _mount(page, known=known, transient=transient)
    page.evaluate(MOUNT_SYSTEMS, SYSTEMS)


@pytest.mark.e2e
def test_a_systems_sections_are_windows_closed_until_asked_for(wm: Page):
    _systems(wm)
    for pid in ("alpha", "alpha-one", "alpha-two"):
        state = _js(wm, "(id) => P.state(id)", pid)
        assert state["open"] is False and state["group"] == "Alpha"
    assert _js(wm, "() => window.mounted") == 0  # nothing mounted until something is shown
    _js(wm, "() => S.alpha.showSection('one')")
    mounted, redrawn = _js(wm, "() => [window.mounted, window.redrawn]")
    assert mounted == 1 and redrawn >= 1  # a section shown mounts the widget and draws it
    _js(wm, "() => S.alpha.showSection('two')")
    assert _js(wm, "() => window.mounted") == 1  # mounted once
    assert _js(wm, "() => window.redrawn") > redrawn
    assert _js(wm, "() => P.isOpen('alpha-one')") is True
    assert _where(wm, "alpha-two")["parent"] == "column"  # its home, the column


@pytest.mark.e2e
def test_a_remembered_section_comes_back_drawn(wm: Page):
    """A section open when the layout was remembered is open after a reload with its
    body in it: the window the remembered layout names before the system is mounted is
    registered by the system all the same, and drawn."""
    _systems(wm)
    _js(wm, "() => S.alpha.showSection('one')")
    wm.wait_for_function("() => P.remembered()", timeout=5000)
    wm.reload()
    wm.wait_for_function("() => window.__ready === true")
    _systems(wm)
    assert _js(wm, "() => P.state('alpha-one')")["registered"] is True
    expect(wm.locator(".panel[data-panel='alpha-one']")).to_have_text("drawn one")


@pytest.mark.e2e
@pytest.mark.parametrize(
    "action, opened",
    [
        ("alpha:one", {"alpha-one"}),
        ("alpha:pre:anything", {"alpha-two"}),
        ("alpha:pre", set()),  # a prefix is not its own verb
        ("alpha:one:more", set()),  # a named verb is not a prefix
        ("beta:x", set()),  # Beta is not attached: its windows are not there
    ],
)
def test_a_verb_opens_the_sections_it_acts_on(wm: Page, action: str, opened: set):
    _systems(wm)
    _js(wm, "([s, a]) => window.__wm.openFor(P, s, a)", [SYSTEMS, action])
    every = ["alpha-one", "alpha-two", "beta-x", "beta-y"]
    assert {pid for pid in every if _js(wm, "(id) => P.isOpen(id)", pid)} == opened


@pytest.mark.e2e
def test_a_system_made_for_the_moment_is_attached_and_detached_with_its_subject(wm: Page):
    _systems(wm)
    assert _js(wm, "() => P.state('beta-x')") is None
    assert _js(wm, "() => P.viewMissing('beta')") == {
        "id": "beta",
        "title": "Beta",
        "hint": "Beta's ring",
    }
    _js(wm, "() => { H.reg('beta', { home: 'tabs' }); S.beta.attach(); }")
    assert _js(wm, "() => P.state('beta-x').open") is False
    _js(wm, "([s]) => window.__wm.openFor(P, s, 'beta:x')", [SYSTEMS])
    assert _js(wm, "() => P.isOpen('beta-x')") is True
    assert _js(wm, "() => P.applyView('beta')") is True
    assert _where(wm, "beta")["stack"] == ["beta", "beta-x", "beta-y"]
    _js(wm, "() => { S.beta.detach(); P.unregister('beta'); }")
    assert [_js(wm, "(id) => P.state(id)", pid) for pid in ("beta", "beta-x", "beta-y")] == [
        None
    ] * 3


# A system whose sections are for kinds of subject: one for any, one for each of two.
KINDED = manifest(
    (
        _system(
            "gamma",
            [
                Section(sid, sid, sid, home="column", kind=kind)
                for sid, kind in (("any", None), ("one", "one"), ("two", "two"))
            ],
            transient=True,
            view={"row": [{"world": True}, {"stack": ["gamma"]}]},
        ),
    )
)


@pytest.mark.e2e
@pytest.mark.parametrize(
    "steps, there",
    [
        ([{}], {"gamma-any"}),
        ([{"kind": "one"}], {"gamma-any", "gamma-one"}),
        ([{"kind": "one"}, {"kind": "two"}], {"gamma-any", "gamma-two"}),
        ([{"kind": "two", "without": ["two"]}], {"gamma-any"}),
    ],
    ids=["no-kind-yet", "one", "one-then-two", "without"],
)
def test_a_subject_has_the_sections_of_its_kind(wm: Page, steps: list, there: set):
    """A section for one kind of subject is a window only while the subject is of that
    kind: attached again as it turns out to be another, and left out where asked."""
    _mount(wm, transient=["gamma", "gamma-any", "gamma-one", "gamma-two"])
    _js(
        wm,
        "(s) => { window.G = window.__wm.mountSystems(P, s, { gamma: { mount: () => ({}) } }); }",
        KINDED,
    )
    for step in steps:
        _js(wm, "(o) => G.gamma.attach(o)", step)
    every = ["gamma-any", "gamma-one", "gamma-two"]
    assert {w for w in every if _js(wm, "(id) => P.state(id)", w) is not None} == there


# --- a stack's + and the world alone --------------------------------------------------------


@pytest.mark.e2e
def test_every_stack_but_the_worlds_has_a_plus_that_opens_a_window_there(wm: Page):
    expect(wm.locator(".lm_stack:has(#world) .lm_spawn")).to_have_count(0)
    expect(wm.locator(".lm_spawn")).to_have_count(3)
    _js(wm, "() => H.reg('x', { group: 'Mine', home: 'beside', open: false })")
    plus = wm.locator(".lm_stack:has(.lm_tab[data-panel='t1']) .lm_spawn")
    plus.click()
    menu = wm.locator(".spawn-list")
    expect(menu.locator(".spawn-group")).to_contain_text(["Panels", "Mine"])
    expect(menu.locator("[data-window='x']")).to_have_text("○ x")
    wm.keyboard.press("Escape")
    expect(menu).to_have_count(0)
    plus.click()
    menu.locator("[data-window='x']").click()
    assert _where(wm, "x")["stack"] == ["t1", "t2", "x"]  # in that stack, not at its home
    assert _where(wm, "x")["front"] == "x"


@pytest.mark.e2e
def test_the_world_alone_and_a_window_opened_brings_everything_back(wm: Page):
    assert _js(wm, "() => P.worldAlone(true)") is True
    assert _js(wm, "() => P.isShown('sel')") is False
    _js(wm, "() => P.open('sel')")
    assert _js(wm, "() => [P.isWorldAlone(), P.isShown('sel')]") == [False, True]


BOXES = """() => {
    const box = (el) => { const r = el.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; };
    const host = document.getElementById('host'), world = document.getElementById('world');
    return { host: box(host), own: box(document.querySelector('.world-window')), world: box(world),
             frame: ['left', 'top', 'right', 'bottom'].map((s) => world.style.getPropertyValue(`--frame-${s}`)),
             wears: host.classList.contains('see-through'), opacity: host.style.getPropertyValue('--window-opacity'),
             told: window.told };
}"""


def _near(a, b, by=1.0) -> bool:
    return all(abs(x - y) <= by for x, y in zip(a, b, strict=True))


def _within(inner, outer, by=1.0) -> bool:
    """A box inside another, as the harness's world -- a line of text -- is inside its
    window."""
    return (
        inner[0] >= outer[0] - by
        and inner[1] >= outer[1] - by
        and inner[0] + inner[2] <= outer[0] + outer[2] + by
        and inner[1] + inner[3] <= outer[1] + outer[3] + by
    )


@pytest.mark.e2e
def test_see_through_lays_the_world_under_the_layout_and_says_where_its_window_stands(wm: Page):
    """See-through, the world's element is the whole layout's size, under it, and the
    page is told where the world's window stands in it -- worn too, as --frame-* -- and
    told again as that window grows; off, the world is its window's size again and the
    page is told null."""
    _js(wm, "() => { window.told = []; P.onFrame((f) => window.told.push(f)); }")
    off = _js(wm, BOXES)
    assert off["told"] == [None] and not off["wears"]
    assert _within(off["world"], off["own"])

    assert _js(wm, "() => P.seeThrough(true, { opacity: 0.4 })") is True
    on = _js(wm, BOXES)
    assert on["wears"] and on["opacity"] == "0.4"
    assert _near(on["world"], on["host"]), on
    x, y, w, h = (
        on["own"][0] - on["host"][0],
        on["own"][1] - on["host"][1],
        on["own"][2],
        on["own"][3],
    )
    told = on["told"][-1]
    assert _near([told["x"], told["y"], told["width"], told["height"]], [x, y, w, h]), on
    right = on["host"][2] - x - w
    worn = [float(v.removesuffix("px")) for v in on["frame"]]
    assert _near(worn, [x, y, right, on["host"][3] - y - h]), on
    assert right > 100  # the column stands right of the world, over the world's element

    # The world alone: its window is the whole layout, and the frame follows it.
    assert _js(wm, "() => P.worldAlone(true)") is True
    wm.wait_for_function(
        "() => window.told.at(-1) && window.told.at(-1).width > 1100", timeout=5000
    )
    alone = _js(wm, BOXES)
    assert _near([alone["told"][-1][k] for k in ("x", "y")], [0, 0])
    assert _near(alone["world"], alone["host"])
    _js(wm, "() => P.worldAlone(false)")
    wm.wait_for_function("(w) => Math.abs(window.told.at(-1).width - w) <= 1", arg=w, timeout=5000)

    # Another window maximised over the world's, which GoldenLayout lays out of sight: the
    # view is framed on the whole layout, the world still laid under it.
    _js(wm, "() => H.item('sel').parentItem.toggleMaximise()")
    wm.wait_for_function(
        "() => window.told.at(-1) && window.told.at(-1).width > 1100", timeout=5000
    )
    covered = _js(wm, BOXES)
    assert _near([covered["told"][-1][k] for k in ("x", "y")], [0, 0])
    assert _near(covered["world"], covered["host"]), covered
    _js(wm, "() => H.item('sel').parentItem.toggleMaximise()")
    wm.wait_for_function("(w) => Math.abs(window.told.at(-1).width - w) <= 1", arg=w, timeout=5000)

    assert _js(wm, "() => P.seeThrough(false)") is False
    back = _js(wm, BOXES)
    assert back["told"][-1] is None and not back["wears"] and back["opacity"] == ""
    assert _near(back["world"], off["world"]) and back["frame"] == ["", "", "", ""]


@pytest.mark.e2e
def test_the_windows_menu_wears_see_through_when_the_page_gives_it(wm: Page):
    """⊞ Windows' first row, given the page's see-through: its switch says how it stands
    and turns it, and its slider, moved, sets how opaque a window is and turns it on;
    the slider keeps its arrows, the menu's Up and Down moving no focus from it."""
    _js(
        wm,
        """() => { window.said = []; const into = document.createElement('div'); into.id = 'menu';
            // Over the layout, as the page's ⊞ Windows is.
            Object.assign(into.style, { position: 'fixed', zIndex: '1000', top: '40px', left: '40px', width: '20rem', background: '#252525' });
            document.body.append(into);
            P.fillMenu(into, { seeThrough: { on: false, opacity: 0.6, min: 10, max: 90, step: 5, key: 'o',
                set: (c) => window.said.push(c) } });
            into.addEventListener('keydown', (ev) => P.stepFocus(into, ev)); }""",
    )
    menu = wm.locator("#menu")
    switch, level = menu.locator(".see-through-item"), menu.locator(".see-through-level")
    expect(menu.locator(":scope > *").first).to_have_class("see-through-row")
    expect(switch).to_have_text("○ See-through")
    expect(switch).to_have_attribute("aria-pressed", "false")
    expect(level).to_have_value("60")
    expect(menu.locator(".see-through-said")).to_have_text("60%")
    switch.click()
    expect(switch).to_have_text("◉ See-through")
    assert _js(wm, "() => window.said") == [{"on": True}]
    switch.click()
    level.focus()
    wm.keyboard.press("ArrowUp")
    assert _js(wm, "() => document.activeElement.className") == "see-through-level"
    expect(level).to_have_value("65")
    expect(switch).to_have_attribute("aria-pressed", "true")
    assert _js(wm, "() => window.said.at(-1)") == {"on": True, "opacity": 0.65}


@pytest.mark.e2e
def test_the_harness_is_the_modules_the_viewer_loads():
    """The page under test is the viewer's own modules, not copies: the viewer imports
    panels.js and systems.js from /static, as the harness does."""
    viewer = (ROOT / "templates" / "fractal_viewer.html.j2").read_text(encoding="utf-8")
    assert "from '/static/panels.js'" in viewer and "from '/static/systems.js'" in viewer
    assert json.loads(json.dumps(SYSTEMS))  # plain JSON, as manifest() gives the page
