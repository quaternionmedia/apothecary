"""Parameters shows the fields that apply to a part at its numbers.

A part may answer which of its fields apply at a set of numbers (``BasePart.applies``),
and the server gives the answer with the part's parameters and with each check of what
is staged. In the universe, where every part stands: the badge's Parameters shows a
face's fields; its kind changed to a word, a word's; a field hidden keeps the number
staged in it, and shows it again when the kind is put back. The airgap's rotor shows an
ellipse's ratio once its base curve is one. A part that does not say shows every field.

What is shown is held to the server's own answer for the same numbers, asked here over
HTTP, and not to a list written in this file. Only the part's own fields are judged: a
part whose SCAD is its draft has controls for what its text assigns and its model does
not name, and those are always shown.
"""

from __future__ import annotations

import httpx
import pytest
from garage import row, select, to_site
from part_editing import PARAMETERS, edit, param
from playwright.sync_api import Page, expect

ANSWER_MS = 10000
# The fields Parameters shows, each by its path: a group's own after the group's name.
SHOWN = """() => {
    const host = document.querySelector('#part-params');
    const path = (el) => { const out = []; for (let p = el; p && p !== host; p = p.parentElement.closest('.param[data-field]')) out.unshift(p.dataset.field); return out.join('.'); };
    return [...host.querySelectorAll('.param[data-field]')].filter((el) => !el.closest('.param[hidden]')).map(path);
}"""
BUILT = "() => document.querySelectorAll('#part-params .param[data-field]').length"
HIDDEN = "() => document.querySelectorAll('#part-params .param[hidden]').length"
STAGED = "(name) => window.fractalViewer.partParams[name]"


def _universe(page: Page, url: str, part: str) -> None:
    """The universe, ``part`` selected and its Parameters open."""
    page.goto(f"{url}/viewer/sites/garage")
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=20000)
    to_site(page, "apothecary")
    expect(row(page, part)).to_be_visible(timeout=20000)
    select(page, part)
    edit(page, part, view=False)


def _applies(url: str, part: str, params: dict | None = None) -> list | None:
    """The server's answer: at the part's own numbers, or for ``params`` staged."""
    if params is None:
        return httpx.get(f"{url}/parts/{part}/params").json()["applies"]
    body = httpx.post(f"{url}/parts/{part}/validate", json={"params": params}).json()
    assert body["valid"], body
    return body["applies"]


def _fields(url: str, part: str) -> list:
    """Every field of the part's model by its path, a group's own as ``group.field``."""
    out = []
    for field in httpx.get(f"{url}/parts/{part}/params").json()["fields"]:
        out.append(field["name"])
        out.extend(f"{field['name']}.{sub['name']}" for sub in field["fields"])
    return out


def _shows(page: Page, names: list, of: list) -> None:
    """Of the part's own fields ``of``, Parameters shows exactly ``names``, once the
    check has answered."""
    shown = f"(of) => ({SHOWN})().filter((path) => of.includes(path)).sort()"
    try:
        page.wait_for_function(
            f"([names, of]) => JSON.stringify(({shown})(of)) === JSON.stringify([...names].sort())",
            arg=[names, of],
            timeout=ANSWER_MS,
        )
    except Exception:
        pytest.fail(f"Parameters shows {page.evaluate(shown, of)}, not {sorted(names)}")


@pytest.mark.e2e
def test_the_badges_fields_follow_its_kind_and_a_hidden_one_keeps_its_number(
    page: Page, base_url: str
):
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    _universe(page, base_url, "badge")

    own = _fields(base_url, "badge")
    face = _applies(base_url, "badge")
    word = _applies(base_url, "badge", {"kind": "word"})
    # The server's answers are two different sets, or nothing below is being tested.
    assert face and word and "stroke" in face and "stroke" not in word
    assert "font" in word and "font" not in face

    built = page.evaluate(BUILT)
    _shows(page, face, own)
    expect(param(page, "stroke")).to_be_visible()
    expect(param(page, "font")).to_be_hidden()

    # A face's stroke staged, then the kind changed: the stroke is hidden, and kept.
    param(page, "stroke").locator(".param-number").fill("3")
    page.wait_for_function(f"() => ({STAGED})('stroke') === 3")
    param(page, "kind").locator("select").select_option(label="word")
    _shows(page, word, own)
    expect(param(page, "font")).to_be_visible()
    expect(param(page, "stroke")).to_be_hidden()
    assert page.evaluate(STAGED, "stroke") == 3
    # Every control is still built: hidden, not taken away.
    assert page.evaluate(BUILT) == built

    # The kind put back: a face's fields again, the stroke with the number it held.
    param(page, "kind").locator("select").select_option(label="face")
    _shows(page, face, own)
    expect(param(page, "stroke").locator(".param-number")).to_have_value("3")
    assert errors == []


@pytest.mark.e2e
def test_the_airgaps_rotor_shows_an_ellipses_ratio_once_its_base_is_one(page: Page, base_url: str):
    errors: list = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    _universe(page, base_url, "airgap")

    fields = _fields(base_url, "airgap")
    own = _applies(base_url, "airgap")
    ellipse = _applies(base_url, "airgap", {"rotor": {"rotor_base_form": "ellipse"}})
    assert own and "rotor.rotor_base_ratio" not in own and "rotor.rotor_base_ratio" in ellipse

    rotor = page.locator(f"{PARAMETERS} #part-params > .param[data-field='rotor']")
    ratio = rotor.locator(".param[data-field='rotor_base_ratio']")
    _shows(page, own, fields)
    expect(ratio).to_be_hidden()
    rotor.locator(".param[data-field='rotor_base_form'] select").select_option(label="ellipse")
    _shows(page, ellipse, fields)
    expect(ratio).to_be_visible()
    assert errors == []


@pytest.mark.e2e
def test_a_part_that_does_not_say_shows_every_field(page: Page, base_url: str):
    assert _applies(base_url, "datum_core") is None
    _universe(page, base_url, "datum_core")
    assert page.evaluate(BUILT) > 0
    assert page.evaluate(HIDDEN) == 0
