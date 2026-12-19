"""The documentation served by the viewer's server: /docs and /walkthrough."""

import html
import json
import re
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

import pytest
from fastapi.testclient import TestClient

from apothecary import docs_site
from apothecary.api import app
from apothecary.projects.parts.skeleton import ROOT


def test_the_renderer_covers_what_the_docs_use():
    text = (
        "# A title with `code`\n\n"
        "Some *emphasis*, **strong**, a [link](other.md#control-behind-a-latch), "
        "an image ![alt](pic.png) and <b>raw html</b>.\n\n"
        "## Control, behind a latch\n\n"
        "- one\n- two\n  - nested\n- [ ] a task\n- [x] done\n\n"
        "1. first\n2. second\n\n"
        "| Route | Purpose |\n|---|---|\n| `GET /x` | the x |\n\n"
        "```bash\nuv run apothecary serve\n```\n\n"
        "> a quote\n\n---\n\nlast line  \nbroken here\n"
    )
    body, title = docs_site.render_markdown(text)
    assert title == "A title with code"
    assert '<h1 id="a-title-with-code">A title with <code>code</code></h1>' in body
    assert '<h2 id="control-behind-a-latch">' in body
    assert "<em>emphasis</em>" in body and "<strong>strong</strong>" in body
    assert '<a href="other.md#control-behind-a-latch">link</a>' in body
    assert '<img src="pic.png" alt="alt">' in body
    away, _ = docs_site.render_markdown("![a face](https://elsewhere.example/face.png)")
    assert "<img" not in away and "[picture elsewhere: a face]" in away
    # A link is a link when a person may click it: relative, http(s), mailto.
    # Any other scheme is shown as the text it was, never as something that runs.
    links, _ = docs_site.render_markdown(
        "[go](javascript:alert(1)) [d](data:text/html,x) [v](vbscript:x) "
        "[ok](https://example.org/) [mail](mailto:a@b.c) [rel](../x.md)"
    )
    assert "javascript:" not in links.replace("go (javascript:alert(1))", "")
    assert "go (javascript:alert(1))" in links and "d (data:text/html,x)" in links
    assert '<a href="https://example.org/">ok</a>' in links
    assert '<a href="mailto:a@b.c">mail</a>' in links and '<a href="../x.md">rel</a>' in links
    assert "&lt;b&gt;raw html&lt;/b&gt;" in body  # shown, not run
    assert "<ul><li>one</li><li>two<ul><li>nested</li></ul></li>" in body
    assert '<input type="checkbox" disabled> a task' in body
    assert '<input type="checkbox" disabled checked> done' in body
    assert "<ol><li>first</li><li>second</li></ol>" in body
    assert "<table><thead><tr><th>Route</th><th>Purpose</th></tr></thead>" in body
    assert "<td><code>GET /x</code></td>" in body
    assert '<pre><code class="language-bash">uv run apothecary serve</code></pre>' in body
    assert "<blockquote><p>a quote</p></blockquote>" in body
    assert "<hr>" in body and "last line<br>" in body


def test_every_page_renders_and_its_links_resolve():
    """Every Markdown page under docs/ and walkthrough/ renders, and every relative
    link between pages points at a file that exists (the URL is the path)."""
    c = TestClient(app)
    missing = []
    for url in docs_site.pages():
        r = c.get(url)
        assert r.status_code == 200, url
        assert "<main>" in r.text
        root = docs_site.DOCS_ROOT if url.startswith("/docs/") else docs_site.WALKTHROUGH_ROOT
        here = (root / url.split("/", 2)[2]).parent
        text = (root / url.split("/", 2)[2]).read_text(encoding="utf-8")
        for target in docs_site.LINK.findall(text):
            href = target[1]
            if "://" in href or href.startswith(("#", "mailto:")):
                continue
            rel = href.split("#", 1)[0]
            if not rel:
                continue
            path = (here / rel).resolve()
            if not path.exists() and "generated/" not in rel:
                missing.append(f"{url} -> {href}")
    assert not missing, "\n".join(missing)


SERVED_HREF = re.compile(r'<a href="([^"]+)"')
SERVED_ID = re.compile(r'\bid="([^"]+)"')


def test_every_link_a_served_page_shows_lands_on_a_page_at_the_heading_it_names():
    """Followed as a browser follows it, every link the README, the docs and the
    walkthrough show answers here -- a page, a picture, a folder's pages -- and one that
    names a heading lands on it: the anchor is the docs site's own, GitHub's. A link to
    a file of the repository the server does not serve goes to the repository, so none
    is a 404 here."""
    c = TestClient(app)
    seen: dict = {}

    def get(path: str):
        if path not in seen:
            r = c.get(path, follow_redirects=True)
            html_page = "html" in r.headers.get("content-type", "")
            seen[path] = (r.status_code, set(SERVED_ID.findall(r.text)) if html_page else None)
        return seen[path]

    bad = []
    for url in ["/README.md", "/walkthrough", *docs_site.pages()]:
        status, _ids = get(url)
        assert status == 200, url
        r = c.get(url)
        for href in SERVED_HREF.findall(r.text):
            href = html.unescape(href)
            target = urljoin(f"http://here{url}", href)
            parts = urlparse(target)
            if parts.netloc != "here" or parts.path == "/openapi.json":
                continue  # another site's page, or the API's document
            status, ids = get(unquote(parts.path))
            if status != 200:
                bad.append(f"{url} -> {href}: {status}")
            elif parts.fragment and ids is not None and parts.fragment not in ids:
                bad.append(f"{url} -> {href}: no such heading")
    assert not bad, "\n".join(bad)


ROOT_DOCS = ["README.md", "CONTRIBUTING.md", "AGENTS.md", "CHANGELOG.md"]
FENCE = re.compile(r"^```.*?^```", re.M | re.S)
REMOVED = re.compile(r"^### Removed$.*?(?=^#|\Z)", re.M | re.S)  # names what is gone
HTML_LINK = re.compile(r'\b(?:src|href)="([^"]+)"')
CODE_SPAN = re.compile(r"`([^`\n]+)`")
TOP = ["governance", "apothecary", "docs", "parts", "tests", "walkthrough", "templates", "examples"]
REPO_DIRS = tuple(f"{d}/" for d in TOP)


def _names_a_repo_path(span: str) -> bool:
    """A code span that names a file or folder here: under a top-level directory,
    or a Markdown file or folder anywhere. A placeholder or wildcard is a pattern,
    and a route, a home-relative or dot path, or docs/generated/ is not committed."""
    if any(c in span for c in " <>*{}\\") or span.startswith(("/", "~", ".", "docs/generated/")):
        return False
    return span.startswith(REPO_DIRS) or span.endswith((".md", "/"))


def test_the_root_docs_name_only_files_that_exist():
    """README, CONTRIBUTING, AGENTS and CHANGELOG link to, and name in code, only
    files and folders this checkout has."""
    governance = (ROOT / "governance" / "qm" / "README.md").exists()
    missing = []
    for name in ROOT_DOCS:
        text = (ROOT / name).read_text(encoding="utf-8")
        hrefs = [href for _, href in docs_site.LINK.findall(text)] + HTML_LINK.findall(text)
        for href in hrefs:
            rel = href.split("#", 1)[0]
            if "://" in href or href.startswith("mailto:") or not rel:
                continue
            if not (ROOT / rel).exists():
                missing.append(f"{name} -> {href}")
        for span in CODE_SPAN.findall(REMOVED.sub("", FENCE.sub("", text))):
            if not _names_a_repo_path(span):
                continue
            if span.startswith("governance/") and not governance:
                continue  # the submodule is not checked out: git submodule update --init
            if not (ROOT / span).exists():
                missing.append(f"{name} -> `{span}`")
    assert not missing, "\n".join(missing)


def _not_indexed(folder: Path, under: tuple, also: tuple = ()) -> list:
    """The pages of ``folder``, and of each folder of ``under`` in it, that its README
    does not link."""
    index = (folder / "README.md").read_text(encoding="utf-8")
    linked = {href.split("#", 1)[0] for _, href in docs_site.LINK.findall(index)}
    pages = sorted(
        str(page.relative_to(folder))
        for part in ("", *under)
        for page in (folder / part).glob("*.md")
        if page.name != "README.md"
    ) + list(also)
    assert pages
    return [page for page in pages if page not in linked]


def test_the_docs_index_links_every_guide_and_walkthrough_page():
    """docs/README.md is where a reader finds the walkthrough's pages and the guides; one
    written and not indexed is a page nobody reaches from it."""
    walkthrough = tuple(f"../walkthrough/{name}" for name, _ in docs_site.walkthrough_pages())
    assert _not_indexed(ROOT / "docs", (), walkthrough) == []
    assert not (ROOT / "docs" / "plans").exists() and not (ROOT / "docs" / "validation").exists()


def test_the_project_s_index_links_every_plan_record_and_checklist():
    """What is planned and what was found are the project's, on its branch of the
    governance corpus: governance/qm/project/README.md is where a reader finds the
    roadmap, the list, the checklists, the plans and the dated records, and one written
    and not indexed is a page nobody reaches from it."""
    project = ROOT / "governance" / "qm" / "project"
    if not (ROOT / "governance" / "qm" / "README.md").exists():
        pytest.skip("the governance submodule is not checked out: git submodule update --init")
    assert _not_indexed(project, ("plans", "validation")) == []


def test_a_link_into_the_governance_corpus_goes_to_its_repository_at_the_pin():
    """governance/qm is a repository of its own, pinned here: a page of it is not a file
    of this repository's on the forge, so a link to a plan or a checklist goes to the
    corpus's repository, at the commit this checkout pins."""
    there = docs_site.in_the_repository("governance/qm/project/todo.md")
    assert there.startswith(f"{docs_site.CORPUS}/blob/") and there.endswith("/project/todo.md")
    assert there.split("/")[-3] == docs_site.corpus_commit()
    assert docs_site.in_the_repository("CONTRIBUTING.md") == (
        f"{docs_site.REPOSITORY}/blob/main/CONTRIBUTING.md"
    )
    page = TestClient(app).get("/docs/README.md").text
    assert f'href="{docs_site.CORPUS}/blob/{docs_site.corpus_commit()}/project/README.md"' in page


def _walkthrough_table() -> list:
    """The docs index's walkthrough table alone: each row's link text and target."""
    index = (ROOT / "docs" / "README.md").read_text(encoding="utf-8")
    start = index.index("## The walkthrough")
    table = index[start : index.index("\n## ", start + 1)]
    return [
        docs_site.LINK.search(row).groups() for row in table.splitlines() if row.startswith("| [")
    ]


def test_the_walkthrough_table_links_each_page_once_by_its_number():
    """Read alone, the docs index's walkthrough table links each page of the folder once,
    in order, by a link whose text starts with the page's number: a row copied for a new
    page and half edited links one page twice, or names another; a link moved out of the
    table, or commented out, leaves its page without a row. No page stands in a folder
    of the walkthrough's own, where the index and `/walkthrough` would not list it."""
    rows = _walkthrough_table()
    pages = [f"../walkthrough/{name}" for name, _ in docs_site.walkthrough_pages()]
    assert [href for _, href in rows] == pages
    assert [(t, h) for t, h in rows if not t.startswith(f"{h.rpartition('/')[2][:2]} ")] == []
    assert sorted((ROOT / "walkthrough").glob("*/**/*.md")) == []


# A walkthrough page named by its number outside a link: "page 07", "pages 01 to 06",
# "03 to 06 are the loops".
BARE_PAGES = re.compile(
    r"\b[Pp]ages?\s+\d{2}\b(?:(?:,|\s+and|\s+to)\s+\d{2}\b)*"
    r"|\b\d{2}(?:,\s*\d{2})*\s+(?:to|and)\s+\d{2}\b"
)


def test_the_lists_kept_by_hand_name_a_page_only_by_its_link():
    """CONTRIBUTING.md and walkthrough page 00 listed the walkthrough's pages by number
    and fell behind the folder. Each names a page only by a link to it whose text, if
    it has a number, is that page's; a count or a range of pages is the docs index's."""
    problems = []
    for path in (ROOT / "CONTRIBUTING.md", ROOT / "walkthrough" / "00-getting-started.md"):
        text = path.read_text(encoding="utf-8")
        for label, href in docs_site.LINK.findall(text):
            page = re.search(r"(?:^|/)(\d{2})-[\w-]+\.md", href)
            numbers = re.findall(r"\b\d{2}\b", label)
            if page and numbers and numbers != [page.group(1)]:
                problems.append(f"{path.name}: [{label}]({href})")
        outside = docs_site.LINK.sub("", re.sub(r"\s+", " ", text))
        problems += [f"{path.name}: {bare}" for bare in BARE_PAGES.findall(outside)]
    assert problems == []


def test_the_configuration_page_names_every_variable_the_code_reads():
    """docs/configuration.md says it names every ``APOTHECARY_*`` variable: each one the
    package reads is in its table, and each in its table is read."""
    pattern = re.compile(r"APOTHECARY_[A-Z_]+")
    read = {
        name
        for path in (ROOT / "apothecary").rglob("*.py")
        for name in pattern.findall(path.read_text(encoding="utf-8"))
    }
    page = (ROOT / "docs" / "configuration.md").read_text(encoding="utf-8")
    table = page.split("## Other variables")[0]
    named = set(pattern.findall(table))
    assert read - named == set(), "read by the code, missing from the page"
    assert named - read == set(), "on the page, read by no code"


def test_the_parts_authoring_wrapper_builds_a_part():
    """The wrapper docs/parts-authoring.md gives, run as a module of the parts
    package, builds a part whose bounds follow its parameters."""
    text = (ROOT / "docs" / "parts-authoring.md").read_text(encoding="utf-8")
    source = re.search(r"^## A wrapper$.*?^```python\n(.*?)^```", text, re.M | re.S).group(1)
    module = {
        "__name__": "apothecary.projects.parts.my_part",
        "__package__": "apothecary.projects.parts",
    }
    exec(compile(source, "docs/parts-authoring.md", "exec"), module)
    part = module["DEFAULT"]
    assert part.name == "my_part"
    assert part.source_file == ROOT / "parts" / "my_part" / "my_part.scad"
    assert part.get_bounds({"size": 30}).size.x == 30
    with pytest.raises(ValueError, match="unknown parameter"):
        part.validate_overrides({"sizee": 30})


def test_docs_routes_serve_pages_and_files_and_refuse_the_rest(tmp_path, monkeypatch):
    c = TestClient(app)
    assert c.get("/docs", follow_redirects=False).status_code in (302, 307)
    r = c.get("/docs/README.md")
    assert r.status_code == 200 and "Apothecary" in r.text and 'href="/openapi.json"' in r.text
    r = c.get("/docs/firmware.md")
    assert 'id="control-behind-a-latch"' in r.text
    r = c.get("/walkthrough/screenshots/31-01-in-alarm-needs-you-says-what-clears-it.png")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert c.get("/docs/../pyproject.toml").status_code in (404, 422)
    assert c.get("/docs/no-such-page.md").status_code == 404
    assert c.get("/walkthrough/07-a-part.md").status_code == 200
    # The API is described by /openapi.json; FastAPI's Swagger and ReDoc pages are off,
    # since each would load its script from a public CDN.
    assert c.get("/openapi.json").status_code == 200
    assert c.get("/api/docs").status_code == 404 and c.get("/docs/../api/docs").status_code in (
        404,
        422,
    )


def test_the_bar_says_what_the_last_refresh_did(tmp_path, monkeypatch):
    monkeypatch.setattr(docs_site, "GENERATED_ROOT", tmp_path)
    monkeypatch.setattr(docs_site, "REFRESH_STATE", tmp_path / ".refresh.json")
    assert docs_site.refresh_note()[1] == "generated docs: not refreshed yet"
    docs_site.note_refresh(started="2026-09-20T13:00:00+00:00", finished=None, ok=None)
    cls, text, _ = docs_site.refresh_note()
    assert cls == "running" and text.startswith("generated docs: refreshing since")
    docs_site.note_refresh(finished="2026-09-20T13:02:00+00:00", ok=False, error="no browser")
    cls, text, tip = docs_site.refresh_note()
    assert cls == "failed" and "failed" in text and tip == "no browser"
    docs_site.note_refresh(finished="2026-09-20T13:03:00+00:00", ok=True, error=None)
    cls, text, _ = docs_site.refresh_note()
    assert cls == "" and text.startswith("generated docs: refreshed")
    assert json.loads((tmp_path / ".refresh.json").read_text())["ok"] is True
    c = TestClient(app)
    assert "generated docs: refreshed" in c.get("/docs/README.md").text


def test_a_link_whose_words_are_code_is_a_link():
    """docs/README.md's Generated table names each page as code and links it: the
    code span inside the link's words is not taken for the end of the link."""
    body, _ = docs_site.render_markdown(
        "| a | [`generated/x/x.md`](generated/x/x.md) |\n|---|---|\n\n"
        "and [`one`](a.md) then `[not](a link)` and [plain](b.md)"
    )
    assert '<a href="generated/x/x.md"><code>generated/x/x.md</code></a>' in body
    assert '<a href="a.md"><code>one</code></a>' in body
    assert "<code>[not](a link)</code>" in body and '<a href="b.md">plain</a>' in body
    assert "](" not in body.replace("<code>[not](a link)</code>", "")


def test_a_generated_page_not_made_yet_says_how_to_make_it(tmp_path, monkeypatch):
    """docs/generated/ is not committed: on a fresh clone the Generated table's links
    say the pages are not made here yet and what makes them, and the page itself
    answers the same."""
    monkeypatch.setattr(docs_site, "GENERATED_ROOT", tmp_path / "generated")
    page = tmp_path / "README.md"
    page.write_text("[`generated/w/w.md`](generated/w/w.md) and [there](README.md)\n")
    monkeypatch.setattr(docs_site, "DOCS_ROOT", tmp_path)
    body = TestClient(app).get("/docs/README.md").text
    assert (
        '<a href="generated/w/w.md"><code>generated/w/w.md</code></a> <span class="absent">' in body
    )
    assert "<code>apothecary docs generate</code> makes it" in body
    assert body.count('class="absent"') == 1  # a page that is there is not marked
    missing = TestClient(app).get("/docs/generated/w/w.md")
    assert missing.status_code == 404 and "apothecary docs generate makes it" in missing.text
    (tmp_path / "generated" / "w").mkdir(parents=True)
    (tmp_path / "generated" / "w" / "w.md").write_text("# made\n")
    assert 'class="absent"' not in TestClient(app).get("/docs/README.md").text


def test_the_bar_says_what_makes_the_generated_pages(tmp_path, monkeypatch):
    """Restarting the server does not make them (--refresh-docs is off by default):
    the tooltip names what does."""
    monkeypatch.setattr(docs_site, "REFRESH_STATE", tmp_path / ".refresh.json")
    _cls, _text, tip = docs_site.refresh_note()
    assert "apothecary docs generate" in tip and "--refresh-docs" in tip
    assert "restart" not in tip


def test_the_walkthrough_is_an_index_of_its_pages_in_order():
    """/walkthrough is an index of the walkthrough's pages, in order, page 00 (Getting
    started) first; the folder has no README.md to serve in its place."""
    c = TestClient(app)
    for url in ("/walkthrough", "/walkthrough/"):
        r = c.get(url, follow_redirects=False)
        assert r.status_code == 200, (url, r.status_code)
        assert "<h1>The walkthrough</h1>" in r.text
    pages = sorted(p.name for p in docs_site.WALKTHROUGH_ROOT.glob("*.md"))
    listed = re.findall(r'<li><a href="/walkthrough/([^"]+)">', c.get("/walkthrough").text)
    assert listed == pages and listed[0].startswith(("00-", "01-"))
    assert (
        '<a href="/walkthrough/07-a-part.md">07 — The parts registry</a>'
        in c.get("/walkthrough").text
    )
    assert 'href="/walkthrough"' in c.get("/docs/README.md").text  # the bar reaches it


def test_page_00_leads_the_index_once_it_exists(tmp_path, monkeypatch):
    for name, heading in (
        ("07-a-part.md", "# 07 — The parts registry"),
        ("00-getting-started.md", "# 00 — Getting started"),
        ("08-fitting.md", "# 08 — Which numbers are whose"),
    ):
        (tmp_path / name).write_text(heading + "\n")
    monkeypatch.setattr(docs_site, "WALKTHROUGH_ROOT", tmp_path)
    assert docs_site.walkthrough_pages() == [
        ("00-getting-started.md", "00 — Getting started"),
        ("07-a-part.md", "07 — The parts registry"),
        ("08-fitting.md", "08 — Which numbers are whose"),
    ]


def test_an_alert_quote_is_a_coloured_box_with_its_kind_as_the_title():
    body, _ = docs_site.render_markdown(
        "> [!CAUTION]\n> **Stay at the machine.**\n>\n> - one\n>   wrapped\n> - two\n\n> a quote\n"
    )
    assert "<li>one wrapped</li>" in body  # a wrapped line stays in its item
    assert '<blockquote class="alert alert-caution"><p class="alert-title">Caution</p>' in body
    assert "<strong>Stay at the machine.</strong>" in body
    assert "[!CAUTION]" not in body
    assert "<blockquote><p>a quote</p></blockquote>" in body  # a plain quote stays one
    assert ".alert-caution" in docs_site.STYLE


# The pages a reader meets before driving a real machine: the onramp, the docs' index,
# getting started, and each guide whose page heats, moves, cuts or flashes.
CAUTIONED = (
    "docs/README.md",
    "docs/firmware.md",
    "docs/cnc.md",
    "docs/control-loops.md",
    "docs/bed-shims.md",
    "walkthrough/00-getting-started.md",
)


def test_the_readme_opens_on_the_caution_and_the_machine_pages_point_at_it():
    """The caution is said once, in the README above its first section: real machines,
    caution and judgement, the licence, no warranty and no liability. Each page that
    drives a machine carries an alert linking it."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    opening = readme[: readme.index("\n## ")]
    assert "> [!CAUTION]" in opening
    for said in ("caution and good judgement", "(LICENSE)", "no\n> warranty", "no liability"):
        assert said in opening, said
    for name in CAUTIONED:
        text = (ROOT / name).read_text(encoding="utf-8")
        alert = text[text.index("> [!CAUTION]") :].split("\n\n", 1)[0]
        assert "(../README.md)" in alert, name
        assert "no warranty and no liability" in " ".join(alert.replace(">", "").split()), name
