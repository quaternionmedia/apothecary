"""Pages of a list: a set's cells, and the pieces of one part, never one row for each
(apothecary/static/widgets/pages.js; docs/viewer.md, "Pages").

In the site `badges`, the set selected and its grid typed in the Set window as 4 by 6:
its row in Site says its 24 badges, and opened shows a page of 12 with ‹ and ›. A cell
chosen there is the Set window's chosen badge. The Set window draws its cells as the
grid, 4 across, a page of whole rows. The page size is a setting.

Runs against a server of its own. No real port is opened.
"""

from __future__ import annotations

import pytest
import windows
from garage import row, select
from playwright.sync_api import Page, expect

DRAWN_MS = 60000
SET = "() => window.apothecarySet && window.apothecarySet.state()"


@pytest.fixture(scope="module")
def url(base_url, start_server):
    return start_server()


def _typed(box, value: str) -> None:
    box.click()
    box.press("Control+a")
    box.press_sequentially(value, delay=40)


def _a_grid_of_24(page: Page, url: str):
    """The site `badges`, its set selected, and its grid typed as 4 by 6 in Set."""
    page.goto(f"{url}/viewer/sites/badges")
    expect(row(page, "set")).to_be_visible(timeout=20000)
    select(page, "set")
    windows.from_the_windows_menu(page, "set")
    window = windows.panel(page, "set")
    expect(window.locator(".set-head")).to_contain_text("set", timeout=20000)
    _typed(window.locator(".set-fields .param[data-field='columns'] .param-number"), "4")
    _typed(window.locator(".set-fields .param[data-field='rows'] .param-number"), "6")
    page.wait_for_function(f"() => ({SET})()?.count === 24", timeout=DRAWN_MS)
    return window


@pytest.mark.e2e
def test_a_set_s_cells_are_a_page_at_a_time_in_site_and_one_chosen_is_the_set_s(
    page: Page, url: str
):
    window = _a_grid_of_24(page, url)
    the_set = row(page, "set")
    expect(the_set.locator(".item-label")).to_have_text("set, 24 badges", timeout=DRAWN_MS)
    the_set.locator(".tree-caret").click()
    cells = page.locator("#contents-list .contents-cell")
    expect(cells).to_have_count(12)
    pager = page.locator("#contents-list .contents-pager")
    expect(pager.locator(".pager-said")).to_have_text("1–12 of 24")
    pager.locator(".pager-step").nth(1).click()
    expect(page.locator("#contents-list .contents-pager .pager-said")).to_have_text("13–24 of 24")
    expect(cells.first).to_have_attribute("data-cell", "12")
    cells.nth(7).click()
    page.wait_for_function(f"() => ({SET})().place === 19", timeout=20000)
    expect(window.locator(".set-item[aria-pressed='true'] sub")).to_have_text("20")
    # No list holds a row for each: never more cells drawn than a page.
    assert page.locator("#contents-list .contents-cell").count() == 12


@pytest.mark.e2e
def test_the_set_window_draws_its_cells_as_the_grid_a_page_of_whole_rows(page: Page, url: str):
    window = _a_grid_of_24(page, url)
    items = window.locator(".set-item")
    expect(items).to_have_count(12)
    columns = window.locator(".set-items").evaluate(
        "(el) => getComputedStyle(el).gridTemplateColumns.split(' ').length"
    )
    assert columns == 4
    expect(window.locator(".set-paging .pager-said")).to_have_text("1–12 of 24")
    done = page.evaluate("() => window.apothecarySet.act('choose:20')")
    assert done["said"].startswith("set: badge 20 chosen")
    expect(window.locator(".set-paging .pager-said")).to_have_text("13–24 of 24")
    assert page.evaluate(SET)["shown"] == list(range(12, 24))
    window.locator(".set-paging .pager-step").first.click()
    expect(window.locator(".set-paging .pager-said")).to_have_text("1–12 of 24")
    # The page size is a setting: 8 is two rows of 4.
    page.evaluate("() => window.fractalViewer.settings.set('piecesPage', 8)")
    window.locator(".set-paging .pager-step").nth(1).click()
    expect(window.locator(".set-paging .pager-said")).to_have_text("9–16 of 24")
    expect(items).to_have_count(8)
