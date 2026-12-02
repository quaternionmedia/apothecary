"""The tour (apothecary/tour.py): the journeys in their order, each stage with its own
words and what it names to try, read back from the walkthrough's pages; and a person's
word on a stage kept, given back by the box's routes. The box that shows it is
tests/e2e/test_tour.py's."""

from __future__ import annotations

import json
import re

import pytest
from fastapi.testclient import TestClient

from apothecary import journeys, tour
from apothecary.api import app
from apothecary.cli.main import cli
from apothecary.docs_site import WALKTHROUGH_ROOT

ROUTER = "31-what-the-router-needs.md"
SLICE = "make/slice"
BY = "Ada"


@pytest.fixture
def kept(tmp_path, monkeypatch):
    """A state folder of the test's own: the feedback it keeps is its."""
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    return tmp_path / "state" / "tour" / "feedback.jsonl"


# --- the reader -------------------------------------------------------------------------


def test_every_page_a_module_writes_is_its_steps_with_the_pictures_kept_with_them():
    """Each page a module writes is read back as every numbered step it holds, in order,
    each with its words, and its picture where it has one, a file that is there."""
    written = [p for p in tour.pages() if p.written_by]
    assert written
    for page in written:
        text = (WALKTHROUGH_ROOT / page.page).read_text(encoding="utf-8")
        assert len(page.steps) == len(re.findall(r"^## \d+\. ", text, re.MULTILINE)), page.page
        assert [s.index for s in page.steps] == list(range(1, len(page.steps) + 1)), page.page
        assert page.intro and all(s.heading and s.words for s in page.steps), page.page
        pictures = [s.picture for s in page.steps if s.picture]
        assert len(pictures) == text.count("](screenshots/"), page.page
        for picture in pictures:
            assert (WALKTHROUGH_ROOT / picture).is_file(), (page.page, picture)


def test_a_step_is_its_heading_words_picture_and_what_it_showed():
    first = tour.page(ROUTER).steps[0]
    assert first.heading == "In alarm, Needs you says what clears it"
    assert first.words.startswith("cnc_router selected in Site, Open in its Device line")
    assert first.picture == "screenshots/31-01-in-alarm-needs-you-says-what-clears-it.png"
    pins = tour.page("32-a-quiet-board-and-a-router-s-pins.md").steps[1]
    assert pins.picture is None and pins.shown == "pins\tX · Z\tmeasured by its poll\tnow"


def test_a_page_written_by_hand_is_read_whole_from_its_first_words():
    part = tour.page("07-a-part.md")
    assert part.written_by is None and part.steps == ()
    assert part.intro.startswith("A part is a folder, a SCAD file named after it")
    assert tour.page("00-getting-started.md").intro.startswith("Four steps take a fresh clone")
    assert tour.page("99-nowhere.md") is None


# --- the stages -------------------------------------------------------------------------


def test_the_tour_is_the_journeys_in_the_chain_s_order_a_stage_at_a_time():
    """The document the box reads: every journey in the registry's order -- a part
    designed, made, cut, its board, hands on it, the site run, a drawing to pieces, and two ends joined by an adapter last -- each stage with its
    step's own words."""
    doc = tour.document()
    assert [j["id"] for j in doc["journeys"]] == [j.id for j in journeys.JOURNEYS]
    assert doc["journeys"][0]["id"] == "design" and doc["journeys"][-1]["id"] == "join"
    make = next(j for j in doc["journeys"] if j["id"] == "make")
    assert make["name"] == "Print a part"
    assert [(s["id"], s["stage"], s["title"], s["words"]) for s in make["stages"]] == [
        (f"make/{s.id}", s.id, s.label, s.hint) for s in journeys.MAKE.steps
    ]
    assert tour.stage_ids() == [s["id"] for j in doc["journeys"] for s in j["stages"]]
    assert doc["commit"] == tour.running()["commit"]


def test_a_stage_carries_what_it_names_to_try():
    """Design a part's Numbers: what to try on it is the steps of page 04 it names, each
    with its heading and its picture, then the pages that show it whole."""
    design = next(j for j in tour.document()["journeys"] if j["id"] == "design")
    numbers = next(s for s in design["stages"] if s["id"] == "design/numbers")
    assert numbers["words"].startswith("its numbers as controls in Parameters")
    assert [(t["page"], t["index"]) for t in numbers["tries"]][:3] == [
        ("04-designing-a-part.md", 1),
        ("04-designing-a-part.md", 2),
        ("04-designing-a-part.md", 3),
    ]
    dragged = numbers["tries"][1]
    assert dragged["heading"] == "A size dragged is checked once the slider rests"
    assert dragged["picture"].startswith("screenshots/04-02-")
    assert dragged["anchor"] == "2-a-size-dragged-is-checked-once-the-slider-rests"
    assert [t["index"] for t in numbers["tries"][3:]] == [None, None]


def test_every_stage_names_steps_and_pages_there_are():
    for journey in journeys.JOURNEYS:
        for stage in journey.steps:
            tries = tour._tries(stage.shown_by, WALKTHROUGH_ROOT)
            assert len(tries) == len(stage.shown_by), (journey.id, stage.id)
            assert len(set(stage.shown_by)) == len(stage.shown_by), (journey.id, stage.id)


def test_a_step_to_try_lands_on_its_heading_on_the_page_served():
    """A step's link is its page at the step's own heading, as /walkthrough serves it,
    so the step's words and picture are together under the page's bar, which leads back;
    a page whole is the page, from its top."""
    c = TestClient(app)
    landed = {}
    for journey in journeys.JOURNEYS:
        for stage in journey.steps:
            for t in tour._tries(stage.shown_by, WALKTHROUGH_ROOT):
                if t["page"] not in landed:
                    r = c.get(f"/walkthrough/{t['page']}")
                    assert r.status_code == 200, t["page"]
                    landed[t["page"]] = set(re.findall(r'\bid="([^"]+)"', r.text))
                if t["index"] is None:
                    assert t["anchor"] is None, t["page"]
                    continue
                assert t["anchor"] in landed[t["page"]], (stage.id, t["page"], t["anchor"])


def test_a_page_a_stage_names_whole_is_a_link_to_the_page():
    """Cut a part's Choose names page 20, which no module writes: what to try there is
    the page itself, by its title, with no step and no picture."""
    (whole,) = tour._tries(journeys.CUT.steps[0].shown_by, WALKTHROUGH_ROOT)
    assert (whole["page"], whole["index"], whole["picture"]) == (
        "20-a-part-through-the-router.md",
        None,
        None,
    )
    assert whole["heading"].startswith("20 — ") and whole["words"]


# --- feedback ---------------------------------------------------------------------------


def test_a_word_is_kept_with_the_commit_and_the_latest_is_the_stage_s(kept):
    client = TestClient(app)
    said = client.post("/tour/feedback", json={"stage": SLICE, "verdict": "works", "by": BY})
    assert said.status_code == 201
    first = said.json()
    assert (first["stage"], first["verdict"], first["by"]) == (SLICE, "works", BY)
    assert first["commit"] == tour.running()["commit"] and first["at"]
    again = {"stage": SLICE, "verdict": "off", "note": "the slider is below the fold", "by": BY}
    assert client.post("/tour/feedback", json=again).status_code == 201
    lines = kept.read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["verdict"] for line in lines] == ["works", "off"]  # both kept
    doc = client.get("/tour").json()
    stages = {s["id"]: s for j in doc["journeys"] for s in j["stages"]}
    assert stages[SLICE]["feedback"]["verdict"] == "off"
    assert stages[SLICE]["feedback"]["note"] == "the slider is below the fold"
    assert [i for i, s in stages.items() if s["feedback"]] == [SLICE]


def test_every_word_kept_is_given_back_oldest_first(kept):
    client = TestClient(app)
    assert client.get("/tour/feedback").json() == {"feedback": []}
    tour.say(SLICE, "works", by=BY)
    tour.say("make/see", "off", "the path is drawn under the bed", by=BY)
    tour.say(SLICE, "off", "the slider is below the fold", by="  Grace  ")
    given = client.get("/tour/feedback").json()["feedback"]
    assert [(r["stage"], r["verdict"], r["note"]) for r in given] == [
        (SLICE, "works", ""),
        ("make/see", "off", "the path is drawn under the bed"),
        (SLICE, "off", "the slider is below the fold"),
    ]
    assert [r["by"] for r in given] == [BY, BY, "Grace"]
    assert all(
        set(r) == {"stage", "verdict", "note", "by", "at", "commit", "changed"} for r in given
    )


@pytest.mark.parametrize(
    "said, status, why",
    [
        ({"stage": "make/polish", "verdict": "works", "by": BY}, 404, "no journey has a stage"),
        (
            {"stage": "33-windows-kept-over-a-reload.md", "verdict": "works", "by": BY},
            404,
            "no journey",
        ),
        ({"stage": SLICE, "verdict": "fine", "by": BY}, 422, "feedback is one of"),
        ({"stage": SLICE, "verdict": "off", "note": "  ", "by": BY}, 422, "say what is off"),
        ({"stage": SLICE, "verdict": "works"}, 422, "say who is saying it"),
        ({"stage": SLICE, "verdict": "works", "by": "   "}, 422, "say who is saying it"),
    ],
)
def test_what_the_tour_does_not_keep_is_refused_saying_why(kept, said, status, why):
    answered = TestClient(app).post("/tour/feedback", json=said)
    assert answered.status_code == status
    assert why in answered.json()["detail"]
    assert not kept.exists()


def test_a_line_that_does_not_read_is_left_out(kept):
    tour.say(SLICE, "works", by=BY)
    with kept.open("a", encoding="utf-8") as out:
        out.write("not feedback\n" + json.dumps({"stage": SLICE}) + "\n")
    assert [r["stage"] for r in tour.said()] == [SLICE]


def test_a_word_kept_on_a_stage_no_journey_has_is_given_back_and_shown_where_it_went(kept):
    """The file is never rewritten, so it can hold a word on a stage the journeys have
    not got. One on a stage of a journey Run a site was made of is shown on Run a site's
    stage of that id, as it was said; one on no such stage is shown on none. `GET
    /tour/feedback` gives each back with the rest, and no new word is taken on one."""
    tour.say(SLICE, "works", by=BY)
    gone = [
        {**tour.said()[0], "stage": "bring-up/steps", "verdict": "off", "note": "GO is greyed"},
        {**tour.said()[0], "stage": "watch/hour"},
        {**tour.said()[0], "stage": "nowhere"},
    ]
    with kept.open("a", encoding="utf-8") as out:
        out.writelines(json.dumps(record) + "\n" for record in gone)
    assert not {r["stage"] for r in gone} & set(tour.stage_ids())
    client = TestClient(app)
    answered = client.get("/tour")
    assert answered.status_code == 200
    stages = [s for j in answered.json()["journeys"] for s in j["stages"]]
    assert [s["id"] for s in stages] == tour.stage_ids()
    shown = {s["id"]: s["feedback"] for s in stages if s["feedback"]}
    assert list(shown) == [SLICE, "run/steps", "run/hour"]
    assert (shown["run/steps"]["stage"], shown["run/steps"]["note"]) == (
        "bring-up/steps",
        "GO is greyed",
    )
    assert shown["run/hour"]["stage"] == "watch/hour"
    # A word said on the stage since is the later one, and so its feedback.
    tour.say("run/steps", "works", by=BY)
    steps = next(
        s
        for j in client.get("/tour").json()["journeys"]
        for s in j["stages"]
        if s["id"] == "run/steps"
    )
    assert (steps["feedback"]["stage"], steps["feedback"]["verdict"]) == ("run/steps", "works")
    kept.write_text(
        "".join(kept.read_text(encoding="utf-8").splitlines(keepends=True)[:4]), encoding="utf-8"
    )
    given = client.get("/tour/feedback")
    assert given.status_code == 200
    assert [r["stage"] for r in given.json()["feedback"]] == [
        SLICE,
        "bring-up/steps",
        "watch/hour",
        "nowhere",
    ]
    again = {"stage": "watch/hour", "verdict": "works", "by": BY}
    assert client.post("/tour/feedback", json=again).status_code == 404
    assert len(kept.read_text(encoding="utf-8").splitlines()) == 4


def test_a_word_is_of_the_build_it_was_said_of(kept, monkeypatch):
    """A word said while the server ran another commit is still the stage's latest, and
    is not current: the stage waits for a word again. One said of this commit is. A
    server that cannot say its commit ties no word to a build, and each counts."""
    tour.say(SLICE, "works", by=BY)
    earlier = {**tour.said()[0], "stage": "make/see", "commit": "0000000"}
    with kept.open("a", encoding="utf-8") as out:
        out.write(json.dumps(earlier) + "\n")

    def latest():
        make = next(j for j in tour.document()["journeys"] if j["id"] == "make")
        return {s["stage"]: s["feedback"] for s in make["stages"]}

    assert latest()["slice"]["current"] is True
    assert latest()["see"]["current"] is False and latest()["see"]["commit"] == "0000000"
    assert latest()["choose"] is None
    assert "current" not in tour.said()[1]  # reckoned when read, never kept
    monkeypatch.setattr(tour, "running", lambda: {"commit": None, "changed": None})
    assert latest()["see"]["current"] is True


def test_what_a_roadmap_claims_is_not_read_here():
    """The app keeps journeys and feedback; the roadmap is the project's, on its branch
    of the governance corpus, and its review is `qmcp tour`, so there is no
    `apothecary tour`."""
    assert "tour" not in cli.commands
    assert not hasattr(tour, "roadmap")
