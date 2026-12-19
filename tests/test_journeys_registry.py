"""The journeys' registry (apothecary/journeys.py) and what reads it: each journey's
view, laid out by the tour going to a stage of it, and listed neither in ⚙ View nor on
the ring's Panels › Windows, which hold the systems' views alone. That a view lays its
windows out on the page is tests/e2e/test_journeys.py's."""

from __future__ import annotations

import json
import re

from apothecary.badges_site import create_badges_site
from apothecary.example_hierarchy import create_example_site
from apothecary.journeys import JOURNEYS, PUTS, by_id, manifest
from apothecary.machine_plans import kind_of_part, kinds_that_make
from apothecary.menu import PANEL_GROUPS, VIEWS
from apothecary.projects.parts.skeleton import ROOT
from apothecary.simulated import DEVKIT
from apothecary.site_names import UNIVERSE
from apothecary.systems import FAMILY, PART, SYSTEMS
from apothecary.universe import create_universe_site
from apothecary.viewer import render_fractal_viewer_page

PAGE = ROOT / "templates" / "fractal_viewer.html.j2"
SYSTEMS_JS = ROOT / "apothecary" / "static" / "systems.js"


def _layout_windows(layout) -> set:
    if isinstance(layout, str):
        return {layout}
    if layout.get("world"):
        return {"world"}
    if "stack" in layout:
        return set(layout["stack"])
    return set().union(*(_layout_windows(child) for child in layout.get("row") or layout["column"]))


def _page_windows() -> set:
    """Every window the page has: the world's, those it registers or marks, and each
    system's, a board's Machine among them."""
    page = PAGE.read_text(encoding="utf-8")
    marked = set(re.findall(r'class="panel-section"[^>]*data-panel="([\w-]+)"', page))
    registered = set(re.findall(r"panels\.register\('([\w-]+)'", page))
    return {"world"} | marked | registered | {w for s in SYSTEMS for w in s.windows()}


def test_each_journey_is_named_once_and_apart_from_the_systems():
    ids = [j.id for j in JOURNEYS]
    assert len(ids) == len(set(ids))
    assert not set(ids) & {s.id for s in SYSTEMS}
    groups = set(PANEL_GROUPS.values()) | {s.group for s in SYSTEMS}
    for journey in JOURNEYS:
        assert re.fullmatch(r"[a-z][a-z0-9-]*", journey.id)
        assert journey.group in groups, journey.group  # a colour the palette has
        assert journey.name and journey.title, journey.id
        # One scheme: what a person does, and to one thing. The title is the verb.
        verb, article, thing = journey.name.partition(" a ")
        assert verb == journey.title and article and " " not in thing, journey.name


def test_an_id_a_journey_was_made_of_is_never_a_journey_s_own_again():
    """A word kept on a stage of a journey another was made of is shown on that one's
    stage (tour.feedback): an id kept in ``made_of`` that a journey takes again would move
    the words said on its live stages away from it, and one kept in two would split them."""
    live = {j.id for j in JOURNEYS}
    kept = [old for j in JOURNEYS for old in j.made_of]
    assert not live & set(kept), live & set(kept)
    assert len(kept) == len(set(kept)), kept


def test_the_page_is_taken_to_a_stage_by_verbs_it_has_on_pieces_the_simulated_server_s_site_has():
    """What the tour does to stand on a stage is from the page's own short list, and its
    subjects are pieces of the site each journey or stage names -- the garage, the
    universe, where every part stands, or badges -- each the simulated server's, so the tour opens it from
    any other. What a machine makes, its file and its cabinet may name a part no piece
    stands for, where the machine the journey is staged on is of a kind that makes it:
    the router's 😮, chosen under makes as a person chooses it."""
    garage = create_example_site()  # the simulated server's garage
    universe = create_universe_site()  # every part, and every other site, one piece each
    # The badges site's one set, where a stage of Cut a badge stands (Step.site).
    sites = {garage.name.lower(): garage, UNIVERSE: universe, "badges": create_badges_site()}
    for journey in JOURNEYS:
        assert journey.site in sites, journey.id
        staged = [(journey.site, put) for put in journey.staged_on]
        each = [(s.site or journey.site, put) for s in journey.steps for put in s.puts]
        for site, (verb, subject) in [*staged, *each]:
            assert site in sites, (journey.id, site)
            pieces = {child.name for child in sites[site].children}
            # The machines the journey is staged on, or that this stage's own puts open.
            machines = [m for at, (v, m) in [*staged, *each] if v == "machine" and at == site]
            kinds = {kind_of_part(_part_of(sites[site], m)) for m in machines}
            assert verb in PUTS, (journey.id, verb)
            piece, _, what = subject.partition(":")
            if verb == "pin":
                assert what == DEVKIT  # the simulated server's devkit, which stands unpinned
            made = verb in ("makes", "file", "tiles", "feedback") and bool(
                kinds & set(kinds_that_make(piece))
            )
            assert piece in pieces or made or (verb == "working" and not piece), (
                journey.id,
                subject,
            )
    page = PAGE.read_text(encoding="utf-8")
    for verb in PUTS:
        assert f"verb === '{verb}'" in page, verb


def _part_of(site, piece: str) -> str:
    """The part a piece of the site is built from, by its name."""
    node = next(child for child in site.children if child.name == piece)
    return node.part_ref


def test_every_window_a_journeys_view_lays_out_is_one_the_page_has():
    known = _page_windows()
    for journey in JOURNEYS:
        named = _layout_windows(journey.view)
        assert named <= known, (journey.id, named - known)
        assert "world" in named and journey.requires in named, journey.id


def test_the_make_view_holds_the_window_set_a_part_is_made_through():
    """The part chosen in Site, its numbers in Parameters, the machine's window, its
    Print window and the part's Feedback together at the column's foot, Print in front:
    the windows its stages name, and no other."""
    named = _layout_windows(by_id("make").view)
    assert {"site", "selected", "part-parameters", "machine", "machine-print"} <= named
    column = by_id("make").view["row"][1]["column"]
    assert column[-1]["stack"] == ["machine", "machine-print", "part-feedback"]
    assert column[-1]["active"] == "machine-print"
    stages = {w for s in by_id("make").steps for w in (*s.forward, *s.owns)}
    assert named - {"world"} <= stages


def test_a_journey_through_one_system_lays_out_that_system_s_view():
    """⚙ View's views and the journeys agree on what windows go together: Design a part
    and Join a hose lay out the Part view, and Run a site the Family view, whose windows
    are those its stages name."""
    assert by_id("design").view == by_id("join").view == PART.view
    assert by_id("run").view == FAMILY.view
    stages = {w for s in by_id("run").steps for w in (*s.forward, *s.owns)}
    assert _layout_windows(FAMILY.view) - {"world"} == stages


def test_the_procedure_stands_alone_beside_the_world_in_the_family_view():
    """A window the page opens while the Family view is laid out -- a step's door opening
    a Machine, whose home is with the tabbed windows (panels.js), the Workspace among them
    -- must not open over the Procedure: its stack beside the world holds it alone."""
    beside_the_world = [c for c in FAMILY.view["row"] if "stack" in c]
    assert beside_the_world == [{"stack": ["procedure"], "size": 30}]


def test_a_journey_s_view_is_laid_out_by_the_tour_and_listed_nowhere_else():
    """A journey is chosen in the Tour box and nowhere else, so its view is neither an
    entry of ⚙ View nor a cell of the ring's Panels › Windows: those are the systems'
    views alone, and the page defines each journey's view unlisted."""
    assert VIEWS == tuple((s.id, s.cell) for s in SYSTEMS if s.cell_in is None)
    assert not {j.id for j in JOURNEYS} & {vid for vid, _ in VIEWS}
    assert "listed: false" in SYSTEMS_JS.read_text(encoding="utf-8")
    assert all("cell" not in entry for entry in manifest())


def test_the_page_is_given_the_journeys_and_defines_their_views_from_them_alone():
    html = render_fractal_viewer_page(["garage"], "http://127.0.0.1:8000")
    given = re.search(
        r'<script type="application/json" id="apothecary-journeys">(.*?)</script>', html, re.S
    )
    assert given is not None
    assert json.loads(given.group(1)) == manifest()
    page = PAGE.read_text(encoding="utf-8")
    assert "defineJourneyViews(this.panels, JOURNEYS);" in page
    module = SYSTEMS_JS.read_text(encoding="utf-8")
    assert "export function defineJourneyViews(" in module
    assert "panels.defineView(journey.id," in module


def test_each_step_brings_forward_and_owns_windows_its_journeys_view_lays_out():
    """A step's windows are its journey's: entering it brings forward windows the view
    laid out, and a window chosen says one step at most."""
    for journey in JOURNEYS:
        named = _layout_windows(journey.view)
        ids = [s.id for s in journey.steps]
        assert journey.steps and len(ids) == len(set(ids)), journey.id
        owned = [w for s in journey.steps for w in s.owns]
        assert len(owned) == len(set(owned)), journey.id
        for step in journey.steps:
            assert re.fullmatch(r"[a-z][a-z0-9-]*", step.id)
            assert 0 < len(step.label) <= 8, step.label  # in the Tour box, after its number
            assert step.hint and step.forward, step.id
            assert set(step.forward) | set(step.owns) <= named, (journey.id, step.id)


def test_make_a_thing_goes_from_the_part_to_the_job_and_back_to_the_printer():
    make = by_id("make")
    assert make.name == "Print a part"
    assert [s.label for s in make.steps] == ["Choose", "Slice", "See", "Print", "Measure"]
    assert make.steps[0].forward[0] == "site"
    # A part's numbers are Design a part's to set (its Numbers): here they are the part's
    # as chosen, so Parameters, laid out beside Site, says a person is on Choose.
    assert {"selected", "part-parameters"} <= set(make.steps[0].owns)
    assert "Design a part" in make.steps[0].hint and "Parameters" in make.steps[0].hint
    assert make.steps[1].forward == ("machine-print",)
    assert [s.id for s in make.steps if s.draws] == ["see"]
    assert make.steps[3].owns == ("machine", "jobs")
    # Print names ▶ Print, a button of the Print window: that tab is the one in front,
    # not the Machine's beside it. The stage's part is under makes wherever it is entered.
    assert make.steps[3].forward[0] == "machine-print"
    assert ("makes", "footpedal") in make.staged_on
    # The piece made, read in its part's cabinet, Part › Feedback, as a turn of the
    # printer's tuning: a file of it kept, whose plan (or box) gives the rows to read, and
    # the cabinet opened on the part.
    assert make.steps[-1].forward == ("part-feedback",)
    assert make.steps[-1].owns == ("part-feedback",)
    assert make.steps[-1].puts == (("file", "footpedal"), ("feedback", "footpedal"))
    assert by_id("cut").steps[-1].forward == ("part-feedback",)
    # Its steps first: a dimension read against its design, and a print stopped, whose
    # drawer offers what to try; then the pages that tune the printer from either.
    assert make.steps[-1].shown_by == (
        "55-a-printed-piece-checked-against-its-design.md#1",
        "54-a-print-that-stopped.md#1",
        "46-a-printer-tuned-from-its-prints.md",
        "50-a-printer-tuned-from-what-it-shows.md",
    )


def test_print_a_part_and_cut_a_part_name_the_same_act_the_same_way():
    """The two are one path through two machines: the stages that are the same act --
    Choose, See, Measure -- carry the same id and label in both, the stage that starts
    the job is named for its machine's ▶ button and brings that window and Jobs forward,
    and what is one machine's alone (Slice, Toolpath and Needs) is the rest."""
    make, cut = by_id("make"), by_id("cut")
    printed = {s.id: s for s in make.steps}
    cuts = {s.id: s for s in cut.steps}
    assert set(printed) & set(cuts) == {"choose", "see", "measure"}
    for shared in ("choose", "see", "measure"):
        assert printed[shared].label == cuts[shared].label, shared
        assert printed[shared].forward == cuts[shared].forward, shared
    assert [s.id for s in (make.steps[0], make.steps[-1])] == ["choose", "measure"]
    assert [s.id for s in (cut.steps[0], cut.steps[-1])] == ["choose", "measure"]
    for journey, starts in ((make, "print"), (cut, "cut")):
        stage = journey.steps[-2]
        assert (stage.id, stage.label) == (starts, journey.title), journey.id
        assert f"▶ {journey.title}" in stage.hint, journey.id
        assert stage.forward == ("machine-print", "jobs"), journey.id
        assert stage.owns == ("machine", "jobs"), journey.id
    # One line each in the Tour box: neither Measure is many times the other's length.
    lengths = sorted(len(j.steps[-1].hint) for j in (make, cut))
    assert lengths[1] < 1.5 * lengths[0], lengths


def test_calibrate_a_router_goes_from_the_face_chosen_to_the_allowance_kept():
    """The router's 😮, a part no piece of the garage stands for, chosen under makes in its
    Cut window as a person chooses it; laid as four tiles, so the spacing between two says
    how far X and Y move; its toolpath written and drawn, saying what to measure; cut as
    Cut a part cuts; measured in its cabinet; the allowance kept, which the next toolpath
    takes, and each axis said; then two faces round the rotary's stock, where one is
    fitted, for A. It follows Cut a part in the chain."""
    calibrate = by_id("calibrate")
    assert (calibrate.name, calibrate.title, calibrate.group) == (
        "Calibrate a router",
        "Calibrate",
        "Machine",
    )
    ids = [j.id for j in JOURNEYS]
    assert ids.index("calibrate") == ids.index("cut") + 1
    assert calibrate.staged_on == (("machine", "cnc_router"), ("makes", "router_emoji"))
    assert [(s.id, s.label) for s in calibrate.steps] == [
        ("choose", "Choose"),
        ("tiles", "Tiles"),
        ("toolpath", "Toolpath"),
        ("cut", "Cut"),
        ("measure", "Measure"),
        ("kept", "Kept"),
        ("rotary", "Rotary"),
    ]
    steps = {s.id: s for s in calibrate.steps}
    assert "😮" in steps["choose"].hint and "makes" in steps["choose"].hint
    assert [s.id for s in calibrate.steps if s.draws] == ["toolpath"]
    for named in ("an eye", "the mouth", "the face"):
        assert named in steps["toolpath"].hint, named
    # The cut is Cut a part's act, said the same way and in the same windows.
    cut = {s.id: s for s in by_id("cut").steps}["cut"]
    assert steps["cut"].hint.startswith(cut.hint)
    assert (steps["cut"].forward, steps["cut"].owns) == (cut.forward, cut.owns)
    # The tiles are set before the file is written, at every stage that needs the file,
    # so a stage entered alone has the tiled cut and not a single face's.
    tiles = ("tiles", "router_emoji:2 by 2")
    assert steps["tiles"].puts == (tiles,) and "2 by 2" in steps["tiles"].hint
    assert steps["toolpath"].puts == (tiles, ("file", "router_emoji"))
    assert steps["measure"].puts == (
        tiles,
        ("file", "router_emoji"),
        ("feedback", "router_emoji"),
    )
    assert steps["measure"].forward == ("part-feedback",)
    for named in ("the spacing across and up", "tile a"):
        assert named in steps["toolpath"].hint, named
    assert "allowance is kept" in steps["kept"].hint
    assert "Nothing is sent to the controller" in steps["kept"].hint
    # The rotary's stage names the 12 mm face and its tiles. Wrapped is the reader's to
    # choose, since the row is there only where a rotary is fitted, and so is Toolpath.
    assert steps["rotary"].puts == (
        ("makes", "badge"),
        (
            "tiles",
            "badge:4 by 3:diameter=12, tool=1, stroke=1, thickness=2, depth=0.6, stock_margin=5",
        ),
    )
    assert "4 by 3" in steps["rotary"].hint and "12 mm face" in steps["rotary"].hint
    assert "how far A turns" in steps["rotary"].hint
    # Each stage has its step of the page the browser walks it on.
    for step in calibrate.steps:
        assert f"56-a-router-calibrated-by-a-face.md#{calibrate.steps.index(step) + 1}" in (
            step.shown_by
        ), step.id


def test_run_a_site_is_the_site_brought_up_through_its_procedure_then_watched():
    """One journey where Drive a machine hands on: the procedure, the family's members
    and the hub's audit, then the Workspace on the site and on one machine's hour, in a
    view that holds each half's windows -- the Procedure tall and alone beside the world,
    the Workspace in front of Jobs' stack in its own stages, so the two are seen together.
    No board's Machine is in it."""
    run = by_id("run")
    assert (run.name, run.title, run.group, run.requires) == (
        "Run a site",
        "Run",
        "Family",
        "procedure",
    )
    assert [j.id for j in JOURNEYS].index("run") == [j.id for j in JOURNEYS].index("hands") + 1
    assert [(s.id, s.label) for s in run.steps] == [
        ("steps", "Steps"),
        ("members", "Members"),
        ("audit", "Audit"),
        ("space", "Space"),
        ("hour", "Hour"),
    ]
    assert run.steps[0].forward == (run.requires,)
    named = _layout_windows(run.view)
    assert {
        "world",
        "procedure",
        "family-members",
        "family-deliveries",
        "jobs",
        "working",
        "site",
        "selected",
    } <= named
    assert not any(w == "machine" or w.startswith("machine-") for w in named)
    assert run.view["row"][1]["stack"] == ["procedure"]
    column = run.view["row"][2]["column"]
    workspace = next(s for s in column if "working" in s["stack"])
    assert workspace["stack"] == ["jobs", "working", "site"]
    assert run.steps[3].puts == (("working", ""),)
    assert run.steps[4].puts == (("fit", "printer_1"), ("working", "printer_1"))


def test_watch_a_print_is_printer_1_watched_by_the_members_from_token_to_drawer():
    """Where Run a site hands on: the members handed their tokens, the microphone and the
    camera at printer_1, printer_1 homed, a square traced with nothing heated, a part
    printed to the end, and what the members said of the job in its piece's drawer. The
    Workspace's hour is the Camera's stage, as it is Run a site's Hour; nothing the
    person brings or presses is the tour's."""
    watch = by_id("watching")
    assert (watch.name, watch.title, watch.group, watch.requires) == (
        "Watch a print",
        "Watch",
        "Family",
        "machine",
    )
    ids = [j.id for j in JOURNEYS]
    assert ids.index("watching") == ids.index("run") + 1
    assert watch.staged_on == (("machine", "printer_1"),)
    assert [(s.id, s.label) for s in watch.steps] == [
        ("tokens", "Tokens"),
        ("mic", "Mic"),
        ("camera", "Camera"),
        ("home", "Home"),
        ("square", "Square"),
        ("print", "Print"),
        ("heard", "Heard"),
    ]
    steps = {s.id: s for s in watch.steps}
    # Each member driven from its own window, its token handed by the hub, not shown.
    assert steps["tokens"].owns == ("family-alfred", "family-members")
    assert "Hand joe a token" in steps["tokens"].hint and "New token" not in steps["tokens"].hint
    assert steps["mic"].forward == steps["mic"].owns == ("family-joe",)
    assert "printer_1.frame_system.mainboard" in steps["mic"].hint
    assert steps["camera"].puts == by_id("run").steps[-1].puts
    assert "Add a camera above printer_1" in steps["camera"].hint
    assert "Home all" in steps["home"].hint and steps["home"].owns == ("machine",)
    assert "dry-run-square.gcode" in steps["square"].hint
    assert "first layer, printing, parked for the camera" in steps["print"].hint
    assert steps["print"].puts == (("makes", "footpedal"),)
    assert steps["heard"].forward == steps["heard"].owns == ("part-feedback",)
    assert steps["heard"].puts == (("feedback", "footpedal"),)
    assert all(
        verb in ("fit", "working", "makes", "feedback") for s in watch.steps for verb, _ in s.puts
    )


def test_compose_a_badge_stands_in_the_universe_on_the_badge_window_and_ends_at_make():
    """A face, the word or an emoji picked in the Badge window, shaped there and in Parameters, then
    made: the badge's editor opened in the universe, where every part stands, and the last
    stage the window's ⚒ Print and ⚒ Cut, where Print a part and Cut a part go on. It comes
    just before Join a hose, the last."""
    compose = by_id("compose")
    assert (compose.name, compose.title, compose.group, compose.site) == (
        "Compose a badge",
        "Compose",
        "Part",
        UNIVERSE,
    )
    assert [j.id for j in JOURNEYS][-2:] == ["compose", "join"]
    assert compose.staged_on == (("edit", "badge"),)
    assert [(s.id, s.label) for s in compose.steps] == [
        ("pick", "Pick"),
        ("shape", "Shape"),
        ("make", "Make"),
    ]
    assert all(s.forward[0] == "badge" for s in compose.steps)
    assert compose.steps[0].owns[0] == "badge"
    assert "⚒ Print" in compose.steps[-1].hint and "⚒ Cut" in compose.steps[-1].hint
    assert "Print a part or Cut a part" in compose.steps[-1].hint


def test_join_a_hose_stands_in_the_universe_on_the_port_and_the_adapter():
    """Two ends, then the adapter between them, then whether it is ready: the port part
    and the adapter are the universe's leaves, which is where the tour opens it."""
    join = by_id("join")
    assert (join.name, join.site) == ("Join a hose", UNIVERSE)
    assert [s.label for s in join.steps] == ["Ends", "Adapter", "Ready"]
    assert join.steps[0].puts == (("edit", "dust_port"),)
    # The Adapter stage's words are "⇄ Adapter again at the other end's numbers": ⇄ Adapter
    # is a port's button (the adapter has no round end of its own), so the port stays chosen;
    # the adapter is chosen by pressing it, and is what Ready is about.
    assert join.steps[1].puts == (("edit", "dust_port"),)
    assert join.steps[2].puts == (("edit", "hose_adapter"),)
    assert JOURNEYS[-1] is join  # last in the chain: no other journey's place moves


def test_design_s_ready_says_readiness_is_the_part_s_and_layout_valid_the_site_s():
    """The header's Layout valid and Problems are the site's layout; Ready's words say
    so, so a part not ready beside a valid layout reads as two things."""
    ready = next(s for s in by_id("design").steps if s.id == "ready")
    assert "Readiness" in ready.hint and "Layout valid" in ready.hint, ready.hint
    assert ready.forward[0] == "part-readiness"


def test_only_flash_a_board_s_bench_stands_without_its_journey_s_staging():
    """A board missing stops Pin, Flash and Hear, which need it, and not the Bench,
    which builds a sketch with none."""
    alone = [(j.id, s.id) for j in JOURNEYS for s in j.steps if s.stands_alone]
    assert alone == [("board", "bench")]
    assert all("stands_alone" in s for j in manifest() for s in j["steps"])


def test_upgrade_a_machine_takes_a_person_through_fitting_an_axis_in_every_upgrade():
    """The rotary is fitted as any number is, and is more than its numbers: Axis, between
    Stale and Prove, opens the router's Machine, where the controller is set for it,
    turned and zeroed. It is in every upgrade, and says to go on where no axis changed."""
    upgrade = by_id("upgrade")
    assert [step.id for step in upgrade.steps] == [
        "changed",
        "numbers",
        "keep",
        "stale",
        "axis",
        "prove",
    ]
    axis = next(step for step in upgrade.steps if step.id == "axis")
    assert axis.label == "Axis" and axis.forward == ("machine",)
    assert axis.puts == (("machine", "cnc_router"),)
    for said in ("A-Motor", "Set for the rotary", "Turn A", "tailstock", "zero X, Y, Z and A"):
        assert said in axis.hint
    assert axis.hint.endswith("Where no axis changed, go on.")
    numbers = next(step for step in upgrade.steps if step.id == "numbers")
    assert "with_rotary" in numbers.hint
