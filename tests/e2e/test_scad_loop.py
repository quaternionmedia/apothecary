"""Loop 2, editing a part's SCAD, gone round in the page: the part's editor opened from
its ring (Part › Edit) and the part laid out by the Part view -- Selected, its
Parameters, its SCAD editor beside the world -- its SCAD edited there, an assertion that
fails checked once typing stops and marked on its line with nothing rendered, then a
real change rendered soon after its check passes and drawn as an applied variant, taller
than its envelope and said so; saved from the ring (Part › Save) as a variant in git and
listed in the part's Variants window, with what it changes; the editor's window
maximised (Part › View › Fullscreen, then Esc). Round two in the SCAD editor: a name typed, another change,
saved with Ctrl+S; then the first variant drawn from the ring (Part › Variants › its
name › Draw). Round three: the name box letting go of the variant once the
text moves on and taking it back on Ctrl+Z, Save asking before it replaces a variant, F5
checking and drawing at once a change that reaches under the floor; then a draft that
does not read kept over a reload and put back, and the editor's undo kept while another
part is edited. It writes walkthrough/06-editing-a-parts-scad.md and its pictures as it
goes.

The server is this module's own, with this machine's OpenSCAD and a variant cache
of its own; it saves variants into a clone of the checkout (tests/e2e/conftest.py),
never this checkout's refs, which the run checks are as they were. Opening the part
draws its own STL, which a fresh clone does not have, so ``parts/calibration_cube/``
is put back as it was found. Pictures of the editor in its window and maximised at
both widths the page is laid out for, each checked to overlap nothing it must not, are
written under pytest's temp folder (``scad-loop-shots``).
"""

from __future__ import annotations

import re
import subprocess

import pytest
import windows
from doc_capture import all_words
from garage import row, to_site
from garage import status as _status
from playwright.sync_api import Page, expect
from rings import RING_MS, on_row
from rings import press as _press
from viewer_ready import MARKED_LINE_FIRST, UNDER_THE_STAGE_BAR, by_hand, settled

from apothecary.projects.parts.calibration_cube import DEFAULT as CUBE
from apothecary.projects.parts.skeleton import ROOT
from apothecary.projects.parts.stl_renderer import params_sidecar_path


def _ring(page: Page, *labels: str) -> None:
    """The part's ring, from its row in Site, and the cells ``labels`` name."""
    on_row(page, PART, *labels)


PART = "calibration_cube"
WIDTHS = ((1280, 800), (1024, 768))
# Where this run's server keeps its variants: a folder of the run's own, which the
# server's words name and a page written from them must not -- another run, CI's among
# them, names another (tests/e2e/conftest.py's start_server).
RUN_CLONE = re.compile(r"/[^\s`'\"]*?/server\d*/variants\.git")
# What differs on every run whatever the page does, blanked in the pictures: when each
# variant was saved, a grey of one width whatever the time, and the run's own folder
# where the status line names it.
BLANK = (*all_words(".saved-when"), ("#status", RUN_CLONE.pattern), (".scad-said", RUN_CLONE.pattern))

# How long after a check that passes the page renders a SCAD edit, read from the page.
RENDER_AFTER_CHECK_MS = int(
    re.search(
        r"const SCAD_RENDER_AFTER_CHECK_MS = (\d+);",
        (ROOT / "templates" / "fractal_viewer.html.j2").read_text(encoding="utf-8"),
    ).group(1)
)

REFUSED = 'assert(size < 5, "too big to keep");'
SMALL_TOP = "translate([0, 0, size]) cube(size / 2);"
BIG_TOP = "translate([0, 0, size]) cube(size);"
UNDER = "translate([0, 0, -12]) cube(4);"


# How opaque an element is drawn: its opacity and every ancestor's, multiplied.
OPACITY_THROUGH = """(selector) => {
    let el = document.querySelector(selector), seen = 1;
    for (; el; el = el.parentElement) seen *= Number(getComputedStyle(el).opacity);
    return seen;
}"""


# The boxes the editor is checked against, in its window or maximised, in the page's
# pixels: its window's, the stack maximised, the windows' layout and the world's.
LAYOUT = """() => {
    const box = (el) => {
        if (!el || el.hidden) return null;
        const r = el.getBoundingClientRect();
        const style = getComputedStyle(el);
        if (!r.width || !r.height || style.visibility === 'hidden' || parseFloat(style.opacity) < 0.05) return null;
        return { l: r.left, t: r.top, r: r.right, b: r.bottom };
    };
    const v = window.fractalViewer;
    return {
        window: box(document.querySelector(".panel[data-panel='part-scad']")),
        editor: box(document.querySelector('.scad-editor')),
        maximised: box(document.querySelector('.lm_maximised')),
        layout: box(document.querySelector('.lm_goldenlayout')),
        buttons: ['#scad-save', '#scad-name'].map((s) => box(document.querySelector(s))),
        world: box(v.canvas),
        viewport: { r: innerWidth, b: innerHeight },
    };
}"""


def _overlaps(a, b) -> bool:
    return a["l"] < b["r"] and b["l"] < a["r"] and a["t"] < b["b"] and b["t"] < a["b"]


def _inside(a, b, slack: float = 0.5) -> bool:
    return (
        a["l"] >= b["l"] - slack
        and a["t"] >= b["t"] - slack
        and a["r"] <= b["r"] + slack
        and a["b"] <= b["b"] + slack
    )


@pytest.fixture(scope="module")
def scad_url(start_server, every_stl_built, tmp_path_factory):
    """A server of this module's own, rendering with the OpenSCAD every server runs."""
    real = every_stl_built()["path"]
    if not real:
        pytest.skip("OpenSCAD not installed")
    folder = tmp_path_factory.mktemp("scad-loop")
    return start_server(
        {
            "APOTHECARY_OPENSCAD": real,
            "APOTHECARY_CACHE_DIR": str(folder / "cache"),
        }
    )


@pytest.fixture(scope="module")
def shots(tmp_path_factory):
    folder = tmp_path_factory.getbasetemp() / "scad-loop-shots"
    folder.mkdir(exist_ok=True)
    return folder


@pytest.fixture
def cube_as_it_was():
    """Opening the part draws its own STL, built if a fresh clone lacks it; put back."""
    stl = CUBE.get_stl_output_path()
    files = (stl, params_sidecar_path(stl))
    kept = {path: path.read_bytes() for path in files if path.exists()}
    yield
    for path in files:
        if path in kept:
            path.write_bytes(kept[path])
        else:
            path.unlink(missing_ok=True)


def _variant_refs_here() -> str:
    return subprocess.run(
        ["git", "for-each-ref", "--format=%(refname) %(objectname)", "refs/apothecary/"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    ).stdout


# --- what a person does ---------------------------------------------------------


def _open(page: Page, url: str) -> None:
    page.goto(url)
    expect(page.locator("#status")).to_contain_text("Loaded", timeout=20000)
    page.evaluate("() => localStorage.removeItem('apothecary.layout')")
    settled(page)
    page.wait_for_function(
        f"() => {{ const m = window.fractalViewer.meshByName['{PART}'];"
        " return m && !m.userData.isPlaceholder; }",
        timeout=60000,
    )
    settled(page)


def _said_on_the_page(page: Page) -> str:
    """The status line, as the walkthrough shows it: the run's own folder named as such."""
    return RUN_CLONE.sub("<the test server's variants repository>", _status(page).inner_text())


def _scad_said(page: Page):
    return page.locator(".scad-said")


def _code(page: Page):
    return page.locator(".scad-editor .cm-content")


def _into_code(page: Page) -> None:
    """Into the editor, its text taking the keys that follow, the view of it left as it
    is: a click lands where the code happens to be scrolled -- its middle below what
    Selected shows of it, a line's start under its gutter or out past Selected's left
    edge, a line's middle past its right -- and scrolls it, run by run otherwise."""
    page.locator(".scad-editor .cm-content").focus()


def _text(page: Page) -> str:
    return page.evaluate("() => window.fractalViewer.scadEditor.text()")


def _height(page: Page) -> float:
    """What the part drawn measures, up: the editor's measured bounds."""
    text = page.locator("#part-envelope .measured").inner_text()
    found = re.search(r"measured ([\d.]+) × ([\d.]+) × ([\d.]+) mm", text)
    assert found, text
    return float(found.group(3))


def _replace_last_line(page: Page, text: str) -> None:
    """The cursor to the SCAD's last line, that line selected, and ``text`` put over it
    in one go, as a paste does: however loaded the machine, one pause in typing."""
    _into_code(page)
    page.keyboard.press("Control+End")
    page.keyboard.press("Shift+Home")
    page.keyboard.insert_text(text)


def _counting(page: Page):
    """Every check and render the page asks for from now, by route."""
    asked = {"check": 0, "render": 0}

    def count(request):
        if "/draft/check" in request.url:
            asked["check"] += 1
        elif "/draft/render" in request.url:
            asked["render"] += 1

    page.on("request", count)
    return asked, lambda: page.remove_listener("request", count)


def _rendered(page: Page, height: float) -> None:
    said = f"{PART} regenerated from its edited SCAD: an applied variant, not saved"
    expect(_status(page)).to_contain_text(said, timeout=60000)
    settled(page)
    assert _height(page) == pytest.approx(height, abs=0.05)
    expect(page.locator(".part-editor")).to_have_class(re.compile(r"\bdrawn-from-variant\b"))


def _settled_render(page: Page) -> None:
    """Whatever check and render the last edit brought has answered: the page says so
    of the stage (``answered``), and what it drew is the text, or the text does not read."""
    page.wait_for_function(
        "() => { const s = window.fractalViewer.scadStages['part:calibration_cube'];"
        " return !s || (s.answered !== false"
        " && (s.text === s.drawnText || (s.check && !s.check.valid))); }",
        timeout=60000,
    )
    expect(_status(page)).not_to_contain_text("Applying", timeout=60000)
    settled(page)


def _saved(page: Page, name: str) -> None:
    expect(_status(page)).to_contain_text(f"{PART} saved as the variant {name}", timeout=20000)
    # Drawn from what it saved: the amber mark over it and Selected name the variant.
    mark = page.locator(f".world-badge.variant-mark[data-part='{PART}'] .badge-words")
    expect(mark).to_have_text(f"{PART}: {name}, saved in git")
    expect(page.locator("#part-drawn")).to_have_text(f"{name}, saved in git")
    # Listed in Variants (a tab of the Part view, in front or not), not merged; the
    # SCAD editor lists nothing.
    expect(
        page.locator(f"#part-saved .saved-row[data-variant='{name}'] .not-in-head")
    ).to_be_attached()
    expect(page.locator(".scad-editor .saved-row")).to_have_count(0)


def _laid_out(page: Page, width: int, shots, how: str) -> None:
    """At ``width``, the editor ``how`` it stands -- in its window, or maximised --
    overlaps nothing it must not, its buttons in view; and a picture of it."""
    layout = page.evaluate(LAYOUT)
    view = {"l": 0, "t": 0, **layout["viewport"]}
    for button in layout["buttons"]:
        assert button and _inside(button, view), (how, width, layout["buttons"])
    if how == "window":
        window = layout["window"]
        assert window and _inside(window, view), (width, window, view)
        assert not _overlaps(window, layout["world"]), (width, window, layout["world"])
        for button in layout["buttons"]:
            assert _inside(button, window), (width, button, window)
    else:
        # Its stack maximised over the whole of the windows' layout, the editor in it.
        assert layout["maximised"], (width, layout)
        assert _inside(layout["layout"], layout["maximised"], slack=1), (width, layout)
        assert _inside(layout["editor"], layout["maximised"]), (width, layout)
        for button in layout["buttons"]:
            assert _inside(button, layout["maximised"]), (width, button, layout["maximised"])
    page.screenshot(path=str(shots / f"{how}-{width}.png"))


def _at_both_widths(page: Page, shots, how: str) -> None:
    for width, height in WIDTHS:
        page.set_viewport_size({"width": width, "height": height})
        settled(page)
        page.evaluate("() => window.fractalViewer.scadEditor.measure()")
        settled(page)
        _laid_out(page, width, shots, how)
    page.set_viewport_size({"width": WIDTHS[0][0], "height": WIDTHS[0][1]})
    settled(page)


# --- the loop ---------------------------------------------------------------------


@pytest.mark.e2e
def test_editing_a_parts_scad_twice_round(
    page: Page, scad_url: str, cube_as_it_was, shots, walkthrough
):
    """The loop, twice round, and walkthrough page 06 written from it. Marked e2e and
    not walkthrough: a loop's page is written by the browser suite only."""
    story = walkthrough(
        ordinal="06",
        slug="editing-a-parts-scad",
        title="Editing a part's SCAD",
        browser_suite_only=True,
        intro=(
            "A part's SCAD is edited in the page. The Part view lays the part out with its "
            "SCAD in a window beside the world. A failing line is checked once typing stops "
            "and marked where it is. A change is rendered soon after its check passes and "
            "drawn as an applied variant, then saved as a variant in git and listed with "
            "what it changes. A second round saves another variant and draws the first "
            "again. The last steps show the name a save keeps, OpenSCAD's own keys, a draft "
            "kept over a reload and the editor's undo kept while another part is edited. "
            "Every step uses the page's own controls."
        ),
        runtime=(
            "It drives a real browser against a real server of its own, with the OpenSCAD "
            "every test server runs and a temporary cache of variants. A variant is saved "
            "into a clone of the checkout the server was given, never into the checkout's "
            "own refs. The run checks that those refs are as it found them. It needs no "
            "network, and refuses one."
        ),
        does_not_show=[
            "**Making a variant the part's source.** That is a merge done by hand "
            "(`git merge refs/apothecary/variants/<part>/<name>`). No control in the page "
            "writes the checkout.",
            "**A part without a model.** Its controls come from what its SCAD declares, "
            "where the OpenSCAD in use lists them. calibration_cube has a model.",
            "**When a variant was saved, and where the server keeps it.** Both differ on "
            "every run. The lists' times are blanked in the pictures. The server's clone of "
            "the checkout is named as the test server's variants repository in the words, "
            "and blanked where the status line shows it.",
            "**The way back to the saved part.** Part › Defaults, then Apply, draws the "
            "part's own SCAD and numbers again, as walkthrough 04 does for its numbers.",
        ],
    )
    refs_before = _variant_refs_here()
    page.set_viewport_size({"width": WIDTHS[0][0], "height": WIDTHS[0][1]})
    site = f"{scad_url}/viewer/sites/apothecary"
    assert page.request.post(f"{scad_url}/parts/{PART}/stl/generate").ok
    _open(page, site)

    # Part › Edit, then the Part view: the SCAD in its window, beside the world.
    _ring(page, "Part", "Edit")
    windows.part_view(page)
    expect(_code(page)).to_be_visible(timeout=20000)
    expect(_scad_said(page)).to_contain_text("The part's own SCAD: edit it here")
    expect(page.locator("#part-saved")).to_contain_text("no variants saved yet")
    # The name Save keeps it under, greyed in the box until one is typed.
    expect(page.locator("#scad-name")).to_have_value("")
    expect(page.locator("#scad-name")).to_have_attribute("placeholder", "variant-1")
    own = _text(page)
    assert own == CUBE.source_file.read_text()
    story.shows(
        "Part › Edit, and the Part view lays the part out",
        f"Choose Part › Edit on {PART}'s ring, then Panels › Windows › Part view. Selected "
        "has the staged changes' bar. Parameters is under it, with Variants, History and "
        "Readiness as tabs behind. The part's SCAD is in an editor in a window of its own "
        "beside the world.",
    )

    # Round one: a line OpenSCAD refuses, checked once typing stops, marked, not rendered.
    asked, stop = _counting(page)
    _into_code(page)
    page.keyboard.press("Control+End")
    ends_a_line = own.endswith("\n")
    page.keyboard.insert_text(REFUSED if ends_a_line else "\n" + REFUSED)
    refused_line = own.count("\n") + (1 if ends_a_line else 2)
    page.wait_for_function(
        "(line) => (window.fractalViewer.scadEditor?.marked ?? [])"
        ".some((m) => m.severity === 'error' && m.line === line)",
        arg=refused_line,
        timeout=15000,
    )
    expect(_scad_said(page)).to_contain_text("Not rendered until it reads", timeout=10000)
    page.wait_for_timeout(1500)  # past when a check that passed would render: nothing
    assert asked == {"check": 1, "render": 0}, asked
    marked = page.locator(".scad-editor .cm-line:has(.cm-lintRange-error)")
    expect(marked).to_have_count(1)
    expect(marked).to_contain_text("too big to keep")
    # The error listed in the stage bar, which stays at the top of Selected; what the
    # editor says of it just under the bar; and the code below that, scrolled so the
    # marked line is its first.
    marked.evaluate(MARKED_LINE_FIRST)
    story.shows(
        "A failing line is checked once typing stops, and marked where it is",
        f"Type an assertion at the end that this part fails. The SCAD is checked once, "
        f"when typing stops. OpenSCAD evaluates the edited SCAD beside the part and "
        f"renders nothing. Its error is marked on line {refused_line}, listed under the "
        "stage bar in Selected and said above the code.",
        blank=BLANK,
    )

    # A change that reads: rendered soon after its check, drawn as an applied variant.
    asked["check"] = asked["render"] = 0
    _replace_last_line(page, SMALL_TOP)
    _rendered(page, 15)
    assert asked == {"check": 1, "render": 1}, asked
    stop()
    expect(page.locator(".cm-lintRange-error")).to_have_count(0)
    # Taller than the envelope its numbers declare: the line amber, by how much.
    envelope = page.locator("#part-envelope")
    expect(envelope).to_have_class(re.compile(r"\bdiffers\b"))
    expect(envelope).to_contain_text("measured against the envelope +0.00 × +0.00 × +5.00 mm")
    by_hand(page, PART, distance=110)
    story.shows(
        "A change that reads is rendered soon after its check",
        "Replace the line with a smaller cube on top. It is checked once typing stops, and "
        f"rendered {RENDER_AFTER_CHECK_MS} ms after the check passes, as Apply renders, "
        "from the edited SCAD written beside the part. It is drawn in this tab 15 mm tall, "
        "as an applied variant that is not saved. The part is taller than the envelope its "
        "numbers declare, so the envelope's line turns amber and says by how much. The "
        "part's own SCAD is not touched.",
        shown=_said_on_the_page(page),
        blank=BLANK,
    )

    # Saved from the ring: a variant in git, listed in Variants with what it changes.
    _ring(page, "Part", "Save")
    _saved(page, "variant-1")
    windows.show(page, "part-variants")
    diff = page.locator("#part-saved .saved-row[data-variant='variant-1'] .variant-diff")
    diff.locator("summary").click()
    expect(diff.locator("pre")).to_contain_text(f"+{SMALL_TOP}")
    story.shows(
        "Part › Save keeps it as a variant in git",
        f"Choose Part › Save on {PART}'s ring. The edited SCAD, with its values in it, is "
        f"committed to refs/apothecary/variants/{PART}/variant-1, the name the editor "
        "offered. Nothing in the checkout changes. A merge, done by hand, would bring it. "
        "Press the Variants tab to bring it in front of Parameters. Variants lists the "
        "variant with what it changes against the part's SCAD, and says that HEAD does "
        "not hold it.",
        shown=_said_on_the_page(page),
        blank=BLANK,
    )

    # In its window, at both widths, clear of the world and nothing overlapping.
    _at_both_widths(page, shots, "window")

    # Its window maximised, from the ring (Part › View › Fullscreen); Esc puts it back.
    scad = ".panel[data-panel='part-scad']"
    _ring(page, "Part", "View", "Fullscreen")
    expect(page.locator(".lm_maximised", has=page.locator(scad))).to_be_visible()
    # It covers the windows whole, and nothing of the page shows through it.
    assert page.evaluate(OPACITY_THROUGH, ".lm_maximised .scad-editor") == 1
    for width, height in WIDTHS:
        page.set_viewport_size({"width": width, "height": height})
        settled(page)
        page.evaluate("() => window.fractalViewer.scadEditor.measure()")
        settled(page)
        _laid_out(page, width, shots, "maximised")
    page.set_viewport_size({"width": WIDTHS[0][0], "height": WIDTHS[0][1]})
    settled(page)
    story.shows(
        "Fullscreen maximises the SCAD editor",
        "Choose Part › View › Fullscreen. The SCAD editor's window is maximised over the "
        "windows, as its stack's own button or a double-click on its tab would do. Esc in "
        "the editor, the window's restore or the same cell puts it back.",
        blank=BLANK,
    )
    _into_code(page)
    page.keyboard.press("Escape")
    expect(page.locator(".lm_maximised")).to_have_count(0)
    expect(windows.panel(page, "part-scad")).to_be_visible()

    # Round two, in the SCAD editor: a name typed, a bigger top, Ctrl+S in the editor.
    page.locator("#scad-name").fill("taller")
    _replace_last_line(page, BIG_TOP)
    _rendered(page, 20)
    _into_code(page)
    page.keyboard.press("Control+s")
    _saved(page, "taller")
    rows = page.locator("#part-saved .saved-variant")
    expect(rows).to_have_count(2)
    assert rows.evaluate_all("(rs) => rs.map((r) => r.dataset.variant)") == ["taller", "variant-1"]
    story.shows(
        "Round two: a name, a change and Save",
        "In the SCAD editor, type a name, taller, and make the top as big as the cube. It "
        "is rendered once it reads, 20 mm tall. Press Ctrl+S in the editor, OpenSCAD's "
        "key, which saves as the editor's Save does. Variants lists both variants, newest "
        "first, and follows each Save.",
        shown=_said_on_the_page(page),
        blank=BLANK,
    )

    # The first variant chosen from the ring, drawn again.
    _ring(page, "Part", "Variants", "variant-1", "Draw")
    expect(_status(page)).to_contain_text("the variant variant-1 is drawn", timeout=60000)
    settled(page)
    assert _height(page) == pytest.approx(15, abs=0.05)
    assert _text(page).endswith(SMALL_TOP)
    expect(page.locator("#scad-name")).to_have_value("variant-1")
    by_hand(page, PART, distance=110)
    story.shows(
        "Part › Variants draws the first again",
        f"Choose Part › Variants › variant-1 › Draw on {PART}'s ring. Its SCAD is back in "
        "the editor, with the controls on its values. It is drawn 15 mm tall again, and "
        "the name it saves under is its own.",
        blank=BLANK,
    )

    # Round three. The text moved on from variant-1: its name let go of, the next free
    # one greyed in its place; Ctrl+Z, the text back, and the name with it.
    name = page.locator("#scad-name")
    _into_code(page)
    page.keyboard.press("Control+End")
    page.keyboard.insert_text(" // round three")
    expect(name).to_have_value("")
    expect(name).to_have_attribute("placeholder", "variant-2")
    page.keyboard.press("Control+z")
    expect(name).to_have_value("variant-1")
    assert _text(page).endswith(SMALL_TOP)
    _settled_render(page)
    story.says(
        "The name box lets go of a variant once the text moves on",
        "Type a comment after variant-1's last line. The name box clears and shows "
        "variant-2 greyed, so Save would keep the edit under a name of its own and never "
        "over variant-1 unasked. Press Ctrl+Z in the editor. variant-1's text and its name "
        "are back.",
    )

    # A name already saved: Save asks first, and another name keeps both.
    name.fill("taller")
    _into_code(page)
    page.keyboard.press("Control+s")
    expect(_status(page)).to_contain_text(
        "a variant named taller is saved already. Save again to replace it", timeout=10000
    )
    expect(_scad_said(page)).to_contain_text("Save again to replace it")
    asked_first = _status(page).inner_text()
    name.fill("short-top")
    _into_code(page)
    page.keyboard.press("Control+s")
    _saved(page, "short-top")
    story.says(
        "Save asks before it replaces a variant",
        "Type taller in the name box, with the text still variant-1's, and press Ctrl+S. "
        "The name is taken, so Save asks first, and Save again would replace it. Type "
        "another name, short-top, and press Ctrl+S. It is saved beside the others.",
        shown=asked_first,
    )

    # F5: checked and drawn at once, without the quiet typing waits for. Under the floor.
    _replace_last_line(page, UNDER)
    page.keyboard.press("F5")
    expect(_status(page)).to_contain_text(f"{PART} regenerated from its edited SCAD", timeout=60000)
    settled(page)
    assert "/viewer/sites/apothecary" in page.url  # F5 reloaded nothing
    assert _height(page) == pytest.approx(22, abs=0.05)
    expect(page.locator("#part-envelope .floor")).to_have_text(" · 12.00 mm below the floor")
    expect(envelope).to_have_class(re.compile(r"\bdiffers\b"))
    page.locator("#part-envelope").evaluate("(el) => el.scrollIntoView({ block: 'center' })")
    by_hand(page, PART, distance=140)
    story.shows(
        "F5 checks and draws at once, and a part under the floor is flagged",
        "Make the last line a small cube 12 mm under the part, and press F5 in the editor, "
        "OpenSCAD's key. The SCAD is checked at once and drawn as soon as it reads, with "
        "no reload. Drawn where it stands, the part reaches under the floor. The "
        "envelope's line says by how far, beside what it measures against what it "
        "declares. F6 or Ctrl+Enter would render it as Apply does.",
        shown=_said_on_the_page(page),
        blank=BLANK,
    )

    # A draft that does not read, kept over a reload: leaving asks first, the page names
    # the part, and its editor puts the draft back as it opens.
    drawn = _text(page)
    _into_code(page)
    page.keyboard.press("Control+End")
    page.keyboard.insert_text("\n" + REFUSED)
    expect(_scad_said(page)).to_contain_text("Not rendered until it reads", timeout=15000)
    asked = []

    def leave(dialog):
        asked.append(dialog.type)
        dialog.accept()

    page.on("dialog", leave)
    page.reload()
    expect(_status(page)).to_contain_text("Loaded", timeout=20000)
    page.remove_listener("dialog", leave)
    assert asked == ["beforeunload"], asked
    expect(_status(page)).to_contain_text(f"{PART} has work kept from before the reload")
    _ring(page, "Part", "Edit")
    windows.part_view(page)
    expect(_code(page)).to_be_visible(timeout=20000)
    note = page.locator("#kept-note")
    expect(note).to_be_visible(timeout=10000)
    expect(note).to_contain_text("its SCAD edited")
    note.evaluate(UNDER_THE_STAGE_BAR)
    assert _text(page).endswith(REFUSED)
    expect(_scad_said(page)).to_contain_text("Not rendered until it reads", timeout=15000)
    # What the picture holds besides: the status line ending on the put-back, whether it
    # or Part › Edit's own line came first, and the code scrolled to the line the check
    # marked, which the editor does a moment after it says the check's words. The focus
    # is taken from wherever the editor's opening left it, the code or the first control
    # by which was built first, so no control wears a ring in one run and not the next.
    expect(_status(page)).to_contain_text("put back from before the reload: its SCAD edited", timeout=10000)
    expect(page.locator(".scad-editor .cm-line:has(.cm-lintRange-error)")).to_be_in_viewport(timeout=10000)
    page.evaluate("() => document.activeElement?.blur()")
    settled(page)
    story.shows(
        "A draft is kept over a reload, and put back",
        "Type a line that does not read at the end, then reload the page. The browser "
        "asks before leaving. The status line names the part with work kept in this tab. "
        "Part › Edit draws what the address names and puts the draft back in the editor, "
        "as the note under the bar says. Revert would let it go.",
        shown=note.inner_text(),
        blank=BLANK,
    )

    # Another part edited, and back: the editor as it was left, its undo with it.
    page.locator("#contents-list .contents-item[data-path='v_slot']").click(
        button="right", modifiers=["Control"]
    )
    expect(page.locator("#ring-overlay")).to_be_visible(timeout=RING_MS)
    _press(page, "Part", "Edit")
    expect(page.locator(".part-editor[data-target='part:v_slot']")).to_be_attached(timeout=10000)
    _ring(page, "Part", "Edit")
    windows.part_view(page)
    expect(_code(page)).to_be_visible(timeout=20000)
    assert _text(page).endswith(REFUSED)
    _into_code(page)
    page.keyboard.press("Control+z")
    assert _text(page) == drawn
    story.says(
        "The draft put back is checked, and the editor keeps its undo while another part is edited",
        "The draft put back in the editor is checked, and its refusal is marked. Open "
        "v_slot's editor, then calibration_cube's again. Its text is as it was left, and "
        "Ctrl+Z undoes putting it back, as it would have before v_slot was opened.",
    )
    _settled_render(page)

    # Every variant is a ref of the clone the server saves into; none of this checkout's.
    listed = page.request.get(f"{scad_url}/parts/{PART}/saved").json()
    assert [(v["name"], v["merged"]) for v in listed] == [
        ("short-top", False),
        ("taller", False),
        ("variant-1", False),
    ]
    assert _variant_refs_here() == refs_before
    assert CUBE.source_file.read_text() == own


@pytest.mark.e2e
def test_after_a_scad_edit_defaults_then_apply_draws_the_saved_part(
    page: Page, scad_url: str, cube_as_it_was
):
    """The way back after a SCAD edit: the text is the one draft, so the edit drawn is
    what is drawn and nothing is staged. Defaults puts the part's own SCAD back -- its
    defaults are its SCAD as saved -- and Apply, saying it draws the saved part, draws
    it, the mark and the address's variant gone: from the ring, and with the bar's own
    buttons, its Revert reading Defaults while nothing is staged."""
    quarter = "translate([0, 0, size]) cube(size / 4);"  # 12.5 mm tall, this test's own
    assert page.request.post(f"{scad_url}/parts/{PART}/stl/generate").ok
    _open(page, f"{scad_url}/viewer/sites/apothecary")
    _ring(page, "Part", "Edit")
    windows.part_view(page)
    expect(_code(page)).to_be_visible(timeout=20000)
    own = _text(page)

    for from_the_ring in (True, False):
        _into_code(page)
        page.keyboard.press("Control+End")
        page.keyboard.insert_text(quarter if own.endswith("\n") else "\n" + quarter)
        expect(_status(page)).to_contain_text(
            "from its edited SCAD: an applied variant, not saved", timeout=60000
        )
        settled(page)
        assert _height(page) == pytest.approx(12.5, abs=0.05)
        assert re.search(rf"[?&]variant={PART}", page.url), page.url
        expect(page.locator(".part-editor")).to_have_class(re.compile(r"\bdrawn-from-variant\b"))
        # The edit is what is drawn: nothing is staged, and nothing to apply.
        expect(page.locator("#stage-summary")).to_have_text("No staged changes")
        expect(page.locator("#apply-btn")).to_be_disabled()
        # And the editor's note says so: nothing in it is still to be rendered or applied.
        expect(_scad_said(page)).not_to_contain_text(re.compile("rendered next|Apply draws it"))
        if from_the_ring:
            _ring(page, "Part", "Defaults")
            expect(_status(page)).to_contain_text(
                "the part's own SCAD is back in its editor", timeout=10000
            )
        else:
            # Nothing staged: the bar's Revert reads Defaults, the next step back.
            going_back = page.locator("#revert-btn")
            expect(going_back).to_have_text("Defaults")
            going_back.click()
        # The part's own text, and still the saved part to go to.
        assert _text(page) == own
        expect(page.locator("#stage-summary")).to_contain_text("Apply draws the saved part")
        expect(page.locator("#apply-btn")).to_have_text("Apply: the saved part")
        expect(page.locator("#apply-btn")).to_be_enabled()
        if from_the_ring:
            _ring(page, "Part", "Apply")
        else:
            page.locator("#apply-btn").click()
        expect(_status(page)).to_contain_text(f"{PART} from the cache", timeout=30000)
        expect(_status(page)).to_contain_text("drawn as saved")
        settled(page)
        assert _height(page) == pytest.approx(10, abs=0.05)  # the saved cube, its own size
        assert "variant=" not in page.url, page.url
        expect(page.locator(".part-editor")).not_to_have_class(
            re.compile(r"\bdrawn-from-variant\b")
        )
        assert _text(page) == own
        expect(page.locator("#stage-summary")).to_have_text("No staged changes")
        expect(page.locator("#apply-btn")).to_be_disabled()
        expect(_scad_said(page)).not_to_contain_text(re.compile("rendered next|Apply draws it"))


@pytest.mark.e2e
def test_the_code_taken_before_the_controls_are_built_keeps_the_keys(
    page: Page, scad_url: str, cube_as_it_was
):
    """Part › Edit puts the cursor in the part's first control once its controls are
    built, and the code can be shown before them. Taken first, the code keeps the focus
    when they arrive, and the keys pressed in it are its own: not the size slider's,
    where Ctrl+End is the largest size and the text typed lands at the code's start.
    The part's parameters are held back here until the code has the focus, as a slow
    machine holds them."""
    quarter = "translate([0, 0, size]) cube(size / 4);"
    _open(page, f"{scad_url}/viewer/sites/apothecary")
    page.evaluate(
        """(part) => { const real = window.fetch;
            const held = new Promise((go) => { window.releaseParams = go; });
            window.fetch = async (url, init) => {
                if (String(url).includes(`/parts/${part}/params`)) await held;
                return real(url, init);
            }; }""",
        PART,
    )
    _ring(page, "Part", "Edit")
    windows.part_view(page)
    expect(_code(page)).to_be_visible(timeout=20000)
    size = page.locator("#part-params .param[data-field='size']")
    expect(size).to_have_count(0)
    own = _text(page)
    _code(page).focus()
    page.evaluate("() => window.releaseParams()")
    expect(size).to_be_visible(timeout=15000)
    assert page.evaluate("() => document.activeElement.classList.contains('cm-content')")
    page.keyboard.press("Control+End")
    typed = quarter if own.endswith("\n") else "\n" + quarter
    page.keyboard.insert_text(typed)
    page.wait_for_function(
        "(want) => window.fractalViewer.scadEditor.text() === want", arg=own + typed
    )
    assert page.evaluate("() => window.fractalViewer.partParams.size") == 10


@pytest.mark.e2e
def test_a_part_built_by_python_saves_its_numbers_and_draws_them_back(page: Page, scad_url: str):
    """badge_set's SCAD is what its Python geometry generates, read only, and its editor
    keeps its name box and Save. Its gap staged and applied in Parameters, Ctrl+S saves
    those numbers alone as a variant, listed in its Variants window as one of numbers.
    The part's own numbers drawn again, the variant's Draw stages its gap once more and
    draws it, named as saved."""
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{scad_url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    to_site(page, "apothecary")
    expect(row(page, "badge_set")).to_be_visible(timeout=20000)
    on_row(page, "badge_set", "Part", "Edit")
    windows.part_view(page)
    expect(_code(page)).to_be_visible(timeout=20000)
    expect(_scad_said(page)).to_contain_text("Its geometry is Python")
    expect(page.locator("#scad-save")).to_be_visible()

    gap = page.locator("#part-params .param[data-field='gap'] .param-number")
    gap.click()
    gap.press("Control+a")
    gap.press_sequentially("6", delay=30)
    page.locator("#apply-btn").click()
    expect(_status(page)).to_contain_text("an applied variant, not saved", timeout=60000)
    settled(page)
    page.locator("#scad-name").fill("wide-plate")
    page.keyboard.press("Control+s")
    expect(_status(page)).to_contain_text(
        "badge_set saved as the variant wide-plate, its numbers alone", timeout=20000
    )
    saved = page.locator("#part-saved .saved-row[data-variant='wide-plate']")
    expect(saved.locator(".saved-kind")).to_have_text("numbers")
    expect(saved.locator(".saved-numbers")).to_have_text("gap 6")
    expect(page.locator("#part-drawn")).to_have_text("wide-plate, saved in git")

    # The part's own numbers back, drawn as saved.
    going_back = page.locator("#revert-btn")
    expect(going_back).to_have_text("Defaults")
    going_back.click()
    page.locator("#apply-btn").click()
    expect(_status(page)).to_contain_text("drawn as saved", timeout=60000)
    settled(page)
    expect(gap).to_have_value("4")

    windows.show(page, "part-variants")
    saved.locator(".saved-variant").click()
    expect(_status(page)).to_contain_text(
        "the variant wide-plate is drawn, its numbers staged and applied", timeout=60000
    )
    settled(page)
    expect(gap).to_have_value("6")
    expect(page.locator("#part-drawn")).to_have_text("wide-plate, saved in git")
    assert page.evaluate("() => window.fractalViewer.variantByPart.badge_set")
    assert errors == []
