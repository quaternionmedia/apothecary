"""A widget asks a part's editor for its fields, and is answered whichever way the part
is built.

The Badge window composes a badge through its part's editor: it asks the page for the
part's fields and what is staged, and builds its own controls from them
(``fractalViewer.editorAnswers``). The editor reads a part one of two ways: tied to its
SCAD, where that is its draft, or from its model alone, where Python builds it. A widget
is answered the same fields either way, the server's own for the part, with the names of
those that apply where the part says.
"""

from __future__ import annotations

import httpx
import pytest
from garage import row, select, to_site
from playwright.sync_api import Page, expect

# What the page answers a widget that asks for ``key``'s editor, and how it read the part.
ANSWERS = """async (key) => {
    const viewer = window.fractalViewer;
    const target = await viewer.editorOn(key, { focus: false });
    const said = viewer.editorAnswers(target);
    if (!said) return null;
    return {
        fields: said.fields.map((f) => f.name),
        applies: said.applies,
        staged: Object.keys(said.staged),
        tied: !!viewer.partStages[target.key].tied,
    };
}"""


def _asked(page: Page, url: str, part: str) -> dict:
    """The universe, ``part`` selected, and what its editor answers a widget."""
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    to_site(page, "apothecary")
    expect(row(page, part)).to_be_visible(timeout=20000)
    select(page, part)
    said = page.evaluate(ANSWERS, part)
    assert said is not None, f"{part}'s editor did not open"
    return said


def _spec(url: str, part: str) -> dict:
    return httpx.get(f"{url}/parts/{part}/params").json()


@pytest.mark.e2e
@pytest.mark.parametrize("part", ["hose_adapter", "bed_shims"])
def test_a_part_built_by_python_answers_its_fields_to_a_widget(page: Page, base_url: str, part):
    """Its editor reads its model alone, with no text to tie its controls to, and a widget
    that asks is given every field the server names for it."""
    spec = _spec(base_url, part)
    names = [field["name"] for field in spec["fields"]]
    assert names, f"{part} has no fields to answer"
    said = _asked(page, base_url, part)
    assert not said["tied"], f"{part} is read tied to its text: it is no part built by Python"
    assert said["fields"] == names
    assert set(names) <= set(said["staged"])
    assert said["applies"] == spec["applies"]


@pytest.mark.e2e
def test_a_part_whose_scad_is_its_draft_answers_the_same_fields(page: Page, base_url: str):
    spec = _spec(base_url, "datum_core")
    said = _asked(page, base_url, "datum_core")
    assert said["tied"], "datum_core is not read tied to its text"
    assert said["fields"] == [field["name"] for field in spec["fields"]]


@pytest.mark.e2e
def test_a_part_that_says_answers_which_of_its_fields_apply(page: Page, base_url: str):
    """The badge's editor answers every field of the badge, and the names of those that
    apply at what is staged: a widget chooses among them."""
    spec = _spec(base_url, "badge")
    assert spec["applies"] and len(spec["applies"]) < len(spec["fields"])
    said = _asked(page, base_url, "badge")
    assert said["fields"] == [field["name"] for field in spec["fields"]]
    assert said["applies"] == spec["applies"]
