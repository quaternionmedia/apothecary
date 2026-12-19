/* One page of a long list, and the ‹ › that step it (docs/viewer.md, "Pages").
 *
 * A list that can grow past what a window holds is never drawn one row for each: the
 * Site window's pieces of one part and a set's cells, the Set window's cells, and the
 * characters of a font. Each draws one page, and says which: "1–12 of 24". How many go
 * to a page is a setting (widgets/settings.js), with a default for each list.
 *
 * pageOf(count, page, size) -> { page, pages, start, end }: the page asked for, kept
 *   within the pages there are; start and end are indices, end past the last.
 * pagerHtml(at, { label }) -> the ‹ and › buttons and the words between them, each
 *   button carrying data-page with the page it goes to; "" for a list of one page.
 * pageHolding(index, size) -> the page an index is on.
 */

const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

export function pageOf(count, page, size) {
    const per = Math.max(1, Math.floor(size) || 1);
    const pages = Math.max(1, Math.ceil(count / per));
    const at = Math.min(Math.max(Math.floor(page) || 0, 0), pages - 1);
    const start = at * per;
    return { page: at, pages, start, end: Math.min(start + per, count), count };
}

export function pageHolding(index, size) {
    return Math.floor(Math.max(0, index) / Math.max(1, Math.floor(size) || 1));
}

export function pagerHtml(at, { label = "" } = {}) {
    if (at.pages <= 1) return "";
    const shown = at.count ? `${at.start + 1}–${at.end} of ${at.count}` : "none";
    return `<span class="pager" role="group" aria-label="${esc(`Pages of ${label}`)}">`
        + `<button type="button" class="pager-step" data-page="${at.page - 1}" ${at.page === 0 ? "disabled" : ""} title="${esc(`The page before: ${label}`)}">‹</button>`
        + `<span class="pager-said">${esc(shown)}</span>`
        + `<button type="button" class="pager-step" data-page="${at.page + 1}" ${at.page >= at.pages - 1 ? "disabled" : ""} title="${esc(`The page after: ${label}`)}">›</button>`
        + `</span>`;
}
