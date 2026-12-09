"""Level a bed in the page: the tour's journey through printer_1's bed readings, what
its shims fit and the shims, on the Runs, Differences, Fixes and History windows
(apothecary/static/widgets/bed_shims.js, docs/bed-shims.md, "In the page").

Runs against ``apothecary serve --simulated``, started as a person starts it, with the
scripted OrcaSlicer its slicer. The readings are written into that server's state folder
under the board pinned to printer_1, as a bench's two heated probes keep them: a pair
before the shims, made up from printer_1's recorded probe of 2026-09-26 with a probe's
noise of about a hundredth; and, once the Fit stage is reached, a pair after them. Nothing
is heated, probed, armed or printed, and no real port is touched. Walkthrough page 53 is
what it writes.
"""

from __future__ import annotations

import json
import random
import re
from pathlib import Path

import httpx
import pytest
import windows
from doc_capture import MOMENT
from garage import open_garage
from playwright.sync_api import Page, expect
from rings import on_row
from simulated_process import guarded_env, start_simulated, still_folder, stop
from slicer_helpers import write_fake_orcaslicer
from viewer_ready import settled

from apothecary import bed_shims as bs
from apothecary import journeys
from apothecary.firmware import gcode
from apothecary.simulated import PRINTER

BOX = "#tour-pop"
STEP_ON = "() => window.fractalViewer.journey?.step"
VIEWER = "window.fractalViewer"
MARKS = f"{VIEWER}.marks['printer_1'].marks"
RECORDED = [
    [-0.065, -0.055, 0.017, 0.148, 0.740],
    [0.151, 0.178, 0.241, 0.381, 0.638],
    [0.166, 0.200, 0.286, 0.416, 0.698],
    [0.006, 0.033, 0.128, 0.260, 0.495],
    [-0.090, -0.082, -0.000, 0.117, 0.343],
]
SCREW, OUTER = "M3", "11.8"
CHANGING = ((BOX, MOMENT), ("#status", MOMENT), (".panel[data-panel^='machine']", MOMENT))


def _probe(rng: random.Random, grid, lift=None):
    out = []
    for j, row in enumerate(grid):
        out.append(
            [
                round(
                    v + rng.gauss(0, 0.01) + (lift(10 + i * 39.0, 10 + j * 47.5) if lift else 0.0),
                    3,
                )
                for i, v in enumerate(row)
            ]
        )
    return out


def _keep(state: Path, board: str, rid: str, at: str, grid, note: str) -> None:
    folder = state / "leveling"
    folder.mkdir(parents=True, exist_ok=True)
    record = {
        "id": rid,
        "port": PRINTER,
        "board": board,
        "machine": "printer",
        "at": at,
        "method": "probe",
        "mesh": grid,
        "stats": gcode.mesh_stats(grid),
        "bed_c": 60.1,
        "note": note,
        "probe_offset": {"x": -44.0, "y": -10.0, "z": -3.15},
    }
    (folder / f"{rid}.json").write_text(json.dumps(record), encoding="utf-8")


@pytest.fixture(scope="module")
def simulated(base_url):
    folder = still_folder("bed-simulated")
    env = guarded_env(folder)
    env["APOTHECARY_ORCASLICER"] = str(write_fake_orcaslicer(folder / "their-orcaslicer"))
    url, proc = start_simulated(folder, env)
    state = Path(env["APOTHECARY_CACHE_DIR"]) / "simulated" / "state"
    pins = json.loads((state / "firmware-state.json").read_text(encoding="utf-8"))["bindings"]
    board = next(b["identity"] for b in pins if b["path"] == "printer_1.frame_system.mainboard")
    yield {
        "url": url,
        "state": state,
        "board": board,
        "touched": Path(env["APOTHECARY_TEST_SERIAL_GUARD"]),
    }
    stop(proc)


def _taken_to(page: Page, step: str) -> None:
    expect(page.locator(BOX)).not_to_have_class(re.compile(r"\bbusy\b"), timeout=90000)
    page.wait_for_function(f"(s) => ({STEP_ON})() === s", arg=step, timeout=15000)


def _stage(page: Page, label: str, step: str) -> None:
    page.locator(f"{BOX} .tour-pop-stages button", has_text=label).click()
    _taken_to(page, step)


def _shown(page: Page, pid: str) -> None:
    page.wait_for_function(
        "(id) => window.apothecaryPanels.state(id)?.shown", arg=pid, timeout=15000
    )


def _drawn_shims(page: Page) -> dict:
    return page.evaluate(f"() => {VIEWER}.marks['printer_1']?.marks?.shims() ?? null")


@pytest.mark.e2e
def test_a_bed_levelled_through_the_tour(page: Page, simulated, walkthrough):
    url, state, board = simulated["url"], simulated["state"], simulated["board"]
    rng = random.Random(53)
    _keep(
        state,
        board,
        "20261122T120000.000-dev_ttyFAKE1",
        "2026-11-22T12:00:00Z",
        _probe(rng, RECORDED),
        "heated 60 C, soaked 10 min, 1 of 2",
    )
    _keep(
        state,
        board,
        "20261122T120400.000-dev_ttyFAKE1",
        "2026-11-22T12:04:00Z",
        _probe(rng, RECORDED),
        "heated 60 C, soaked 10 min, 2 of 2",
    )
    story = walkthrough(
        ordinal="53",
        slug="a-bed-levelled-in-the-page",
        title="A bed levelled in the page",
        intro=(
            "The tour's *Level a bed* runs on printer_1. Runs lists its bed readings. "
            "Differences shows the second of a heated pair less the first. What a shim "
            "fits is measured and kept. The shims are listed in Fixes, drawn at their "
            "screws in the world and sliced for the printer. A shim's thickness is read "
            "against its design. The pair taken after the shims is set against the pair "
            "before in Differences and History. "
            "[docs/bed-shims.md](../docs/bed-shims.md#in-the-page) is the reference."
        ),
        runtime=(
            "It drives a real browser against `apothecary serve --simulated`, started as the "
            "reader starts it. A script answers as OrcaSlicer's command line does. The "
            "readings are written into the server's state folder as a bench keeps them. A "
            "heated pair is made up from printer_1's recorded probe of 2026-09-26, plus a "
            "probe's noise of about a hundredth from a fixed seed. A pair after the shims "
            "adds the shims' lift as a rigid plate would take it. The numbers are this "
            "page's and no bed's."
        ),
        does_not_show=[
            "**Heating, probing and fitting.** They are done at the printer. The tour "
            "names them at their stages and does none.",
            "**A real bed's readings.** Every probe here is made up. The bench "
            "checklist's boxes take the real ones.",
            "**What changes on every run.** Moments are blanked in the pictures.",
        ],
        browser_suite_only=True,
    )
    box = page.locator(BOX)
    open_garage(page, url)
    page.locator("#tour-pop-open").click()
    level = next(i for i, j in enumerate(journeys.JOURNEYS) if j.id == "level")
    box.locator(".tour-pop-journeys").select_option(value=str(level))
    _taken_to(page, "heat")
    _shown(page, "machine")

    # Probe: Runs, the newest first, each heated; one chosen is drawn over the bed.
    _stage(page, "Probe", "probe")
    runs = windows.panel(page, "bed-runs")
    expect(runs.locator(".bed-run")).to_have_count(2, timeout=20000)
    expect(runs.locator(".bed-run").first).to_have_attribute("data-heated", "heated")
    runs.locator(".bed-run").nth(1).click()
    page.wait_for_function(
        f"(id) => {VIEWER}.marks['printer_1']?.marks?.mesh()?.record_id === id",
        arg="20261122T120000.000-dev_ttyFAKE1",
    )
    settled(page)
    # Probe hot above the runs, the filament's bed temperature filled in.
    expect(runs.locator("#bed-hot-c")).to_have_value("60", timeout=15000)
    runs.locator(".bed-hot").scroll_into_view_if_needed()
    story.shows(
        "Two heated runs, one drawn over the bed",
        "Runs lists printer_1's readings, newest first. Each is a small heatmap of its "
        "grid, with its bed temperature marked heated, its range and its note. The older "
        "run is chosen and drawn over the bed in the world on the Bed mesh layer. Above "
        "the runs, Probe hot holds the filament's bed temperature and a hold of 90 s.",
        blank=CHANGING,
    )

    # Compare: the second less the first, the floor; the bow against the bound.
    _stage(page, "Compare", "compare")
    diffs = windows.panel(page, "bed-differences")
    expect(diffs.locator("[data-diff='repeatability'] h4")).to_contain_text(
        "the repeatability floor"
    )
    expect(diffs.locator("[data-diff='after']")).to_contain_text("No pair after shims yet")
    expect(diffs.locator("[data-diff='bow']")).to_have_attribute("data-over", "true")
    settled(page)
    story.shows(
        "The floor, and the bow no shim fixes",
        "Differences shows the second run less the first. That is the probe's "
        "repeatability, and the least a shim must be. There is no pair after shims yet. "
        "What the plane leaves is the plate's bow. The bow is over the bound for a "
        "stored mesh, so no shim brings a reading under it.",
        blank=CHANGING,
    )

    # Measure: bed_shims in Parameters at the shims the readings call for, stood there by
    # Fixes and drawn, not the part's own defaults; the screw chosen and the mount typed,
    # kept.
    _stage(page, "Measure", "measure")
    fixes = windows.panel(page, "bed-fixes")
    expect(fixes.locator(".bed-mount .bed-default")).to_have_count(2, timeout=20000)
    called = httpx.get(f"{url}/bed/garage/printer_1", timeout=15.0).json()["shims"]["params"]
    assert called["thicknesses"] != [0.5, 0.5, 0.5], called
    page.wait_for_function(
        f"(t) => JSON.stringify({VIEWER}.partStages['part:bed_shims']?.staged?.thicknesses)"
        " === JSON.stringify(t)",
        arg=called["thicknesses"],
        timeout=30000,
    )
    assert page.evaluate(f"() => {VIEWER}.variantByPart['bed_shims']"), "drawn as its defaults"
    params = windows.panel(page, "part-parameters")
    params.locator(".param[data-field='screw'] select.param-choice").select_option(label=SCREW)
    params.locator(".param[data-field='outer_d'] .param-number").fill(OUTER)
    expect(page.locator("#stage-summary")).to_contain_text("staged, valid", timeout=15000)
    page.locator("#apply-btn").click()
    expect(page.locator("#status")).to_contain_text(
        re.compile(r"bed_shims (from the cache|regenerated)"), timeout=120000
    )
    fixes.locator("#bed-keep").click()
    expect(page.locator("#status")).to_contain_text(
        "screw hole 3.4 mm (M3), ring 11.8 mm across: kept"
    )
    expect(fixes.locator(".bed-mount .bed-default")).to_have_count(0)
    with httpx.Client(base_url=url, timeout=15.0) as http:
        assert http.get("/bed/garage/printer_1").json()["mount"]["outer_d"] == 11.8
    settled(page)
    story.shows(
        "What a shim fits, measured and kept",
        "Parameters shows bed_shims at the thicknesses the readings call for, which "
        "Fixes stood on the piece. M3 is chosen as its bed screw, which sets the hole. "
        "11.8 is typed as the ring, which is what calipers read across the mount. Keep "
        "mount in Fixes keeps both as printer_1's, in the state folder. Neither is "
        "marked a default now.",
        blank=CHANGING,
    )

    # Shims: Fixes and the world; then a reload keeps what was measured.
    _stage(page, "Shims", "shims")
    expect(fixes.locator(".bed-screw")).to_have_count(4)
    drawn = _drawn_shims(page)
    assert drawn and drawn["ring"] == 11.8, drawn
    page.reload()
    expect(page.locator("#contents-list .contents-item").first).to_be_visible(timeout=30000)
    _shown(page, "bed-fixes")
    expect(windows.panel(page, "bed-fixes").locator(".bed-mount")).to_have_attribute(
        "data-kept", "true", timeout=20000
    )
    page.wait_for_function(
        f"() => {VIEWER}.marks['printer_1']?.marks?.shims()?.ring === 11.8", timeout=20000
    )
    settled(page)
    story.shows(
        "The shims at their screws, as wide as the mount",
        "Fixes draws the bed from above. Each screw is where printer_1's profile puts "
        "it. The highest corner has no shim, a corner under a layer is skipped, and the "
        "others show their shim's thickness. In the world the shims stand at their "
        "screws, 11.8 mm across as kept, after a reload as before it.",
        blank=CHANGING,
    )
    # One stretch for the relief and the shims: a reading of another range drawn over
    # the bed stretches both alike, and the reading drawn is put back.
    drawn_id = page.evaluate(f"() => {MARKS}.mesh().record_id")
    runs = httpx.get(f"{url}/bed/garage/printer_1", timeout=15.0).json()["runs"]
    shown = next(r for r in runs if r["id"] == drawn_id)
    steeper = {**shown, "id": "steeper", "mesh": [[v * 3 for v in row] for row in shown["mesh"]]}
    stretches = page.evaluate(
        f"""(records) => {{ const m = {MARKS}, seen = [];
            for (const r of records) {{ m.setMesh(r); seen.push([m.mesh().exaggeration, m.shims().stretch]); }}
            return seen; }}""",
        [steeper, shown],
    )
    assert stretches[0][0] != stretches[1][0], stretches
    assert all(relief == shim for relief, shim in stretches), stretches

    # Print: Make these, sliced in the Print window; nothing printed.
    _stage(page, "Print", "print")
    windows.panel(page, "bed-fixes").locator("#bed-make").click()
    # Make these says what it did, and the slice's own line takes its place once the
    # file is kept; the picture waits for that line, the last the status bar changes.
    expect(page.locator("#status")).to_contain_text(
        re.compile(r"chosen in printer_1's Print window and sliced|bed_shims\.gcode is kept"),
        timeout=60000,
    )
    expect(page.locator("#status")).to_contain_text(
        "bed_shims.gcode is kept and chosen", timeout=60000
    )
    expect(windows.panel(page, "machine-print")).to_contain_text("bed_shims", timeout=60000)
    # The file is of the shims drawn: the variant the piece shows, never the part's defaults.
    drawn_variant = page.evaluate(f"() => {VIEWER}.variantByPart['bed_shims']")
    with httpx.Client(base_url=url, timeout=15.0) as http:
        made = [s for s in http.get("/slicer/slices").json() if s["made"]["name"] == "bed_shims"]
    newest = max(made, key=lambda s: s["at"])
    assert drawn_variant and newest["made"]["variant"] == drawn_variant, newest["made"]
    # Sliced to probe first, the bed not yet level, and with no brim, which would fill
    # each shim's slot and hole.
    said = {s["name"]: s for s in newest["settings"]}
    assert said["start"]["value"] == [
        "home",
        "first-layer-offset",
        "parking",
        "probe-each-print",
    ], said["start"]
    assert said["brim_type"]["value"] == "no_brim", said["brim_type"]
    level = windows.panel(page, "machine-print").locator("#print-level")
    expect(level).to_have_value("probe-each-print")
    settled(page)
    story.shows(
        "The shims sliced for the printer",
        "Make these slices bed_shims as it is drawn, at the shims' thicknesses and the "
        "mount kept. The slice is for printer_1, in its Print window, where Print a part "
        "goes on. ▶ Print, with control armed, is left to the reader.",
        blank=CHANGING,
    )

    # Fit: a shim's thickness clicked on bed_shims with Measure shown, read into its
    # Feedback and checked against its design; then the pair after, the shims' lift as a
    # rigid plate takes it.
    _stage(page, "Fit", "fit")
    record = next(
        r
        for r in httpx.get(f"{url}/slicer/slices", timeout=15.0).json()
        if r["made"]["name"] == "bed_shims"
    )
    first = record["plan"]["features"][0]
    name, designed = first["name"], first["nominal"]
    reading = f"{designed + 0.04:.2f}"
    page.wait_for_function(f"() => {VIEWER}.selectedName === 'bed_shims'", timeout=15000)
    windows.from_the_windows_menu(page, "layers")
    page.locator(
        ".panel[data-panel='layers'] input[data-layer='measure'][data-kind='shown']"
    ).check()
    # Where the label shows: the tour's box may stand over part of it in a narrow world, and
    # a person clicks what is seen of it.
    label = f"""(n) => {{
        const v = {VIEWER}, r = v.canvas.getBoundingClientRect();
        const p = v.measure.picks.find((x) => x.name === n);
        if (!p) return null;
        const y = r.top + (p.box.t + p.box.b) / 2;
        for (let k = 1; k < 10; k += 1) {{
            const x = r.left + p.box.l + ((p.box.r - p.box.l) * k) / 10;
            if (document.elementFromPoint(x, y) === v.canvas) return {{ x, y }};
        }}
        return null;
    }}"""
    page.wait_for_function(f"(n) => ({label})(n) !== null", arg=name, timeout=20000)
    at = page.evaluate(label, name)
    page.mouse.click(at["x"], at["y"])
    feedback = windows.panel(page, "part-feedback")
    expect(feedback.locator(".measure-row.picked")).to_have_attribute("data-feature", name)
    page.wait_for_function(f"() => document.activeElement?.dataset?.feature === '{name}'")
    page.keyboard.type(reading)
    page.keyboard.press("Enter")
    expect(page.locator("#status")).to_contain_text(
        "turn-1 filed in bed_shims's drawer, for printer_1", timeout=15000
    )
    check = feedback.locator(f'.measure-row[data-feature="{name}"] .measure-check')
    expect(check).to_have_text(f"{reading} {float(reading) - designed:+.2f} ✓")
    page.wait_for_function(
        f"""(n) => {VIEWER}.measure.labels.some((l) => l.userData.pick?.name === n
            && l.userData.text.includes('read'))""",
        arg=name,
        timeout=15000,
    )
    settled(page)
    story.shows(
        "A shim's thickness read against its design",
        "On Fit, Measure is shown in Layers. bed_shims is drawn as the shims were sliced "
        "and shows each shim's thickness across its ring. Click one to bring up its row "
        "in Part › Feedback, on the slice Make these kept. Type what calipers read and "
        "press Enter to keep it. The reading is checked against the designed thickness "
        "within the default ± 0.20 mm, since bed_shims' print settings state none. The "
        "shim's line and label in the world take the page's colour for within.",
        blank=CHANGING,
    )
    page.locator(
        ".panel[data-panel='layers'] input[data-layer='measure'][data-kind='shown']"
    ).uncheck()
    told = httpx.get(f"{url}/bed/garage/printer_1", timeout=15.0).json()["shims"]["shims"]
    lift = bs.fit_plane([(s["x"], s["y"], s["printed"] or 0.0) for s in told])
    _keep(
        state,
        board,
        "20261122T140000.000-dev_ttyFAKE1",
        "2026-11-22T14:00:00Z",
        _probe(rng, RECORDED, lift.at),
        "heated 60 C, soaked 10 min, shims in, 1 of 2",
    )
    _keep(
        state,
        board,
        "20261122T140400.000-dev_ttyFAKE1",
        "2026-11-22T14:04:00Z",
        _probe(rng, RECORDED, lift.at),
        "heated 60 C, soaked 10 min, shims in, 2 of 2",
    )

    _stage(page, "After", "after")
    page.evaluate("() => window.apothecaryBedShims.load()")
    history = windows.panel(page, "bed-history")
    expect(history.locator(".bed-point")).to_have_count(4, timeout=20000)
    expect(history.locator(".bed-bound")).to_have_attribute("data-bound", "0.3")
    expect(diffs.locator("[data-diff='after'] h4")).to_contain_text("After less before")
    settled(page)
    story.shows(
        "After less before, and the range over the readings",
        "Differences shows the pair after the shims less the pair before. History shows "
        "each reading's range against the bound for a stored mesh. The tilt is taken out "
        "and the bow is left.",
        blank=CHANGING,
    )

    # Nothing armed, nothing started, no real port touched.
    with httpx.Client(base_url=url, timeout=15.0) as http:
        assert http.get("/firmware/printers/armed").json() == {"armed": {}}
    touched = simulated["touched"]
    assert not touched.exists() or not touched.read_text().strip()


@pytest.mark.e2e
def test_probe_hot_heats_holds_probes_twice_and_turns_the_bed_off(page: Page, simulated):
    """Runs' Probe hot on a simulated printer_1: the filament's bed temperature and a hold of
    90 s filled in, the hold typed down to none, then the bed heated, probed twice -- a
    reading each, noted how and which -- and turned off after, in the Machine's own probe."""
    url = simulated["url"]
    open_garage(page, url)
    on_row(page, "printer_1", "Device", "Open")
    _shown(page, "machine")
    windows.open_window(page, "bed-runs")
    runs = windows.panel(page, "bed-runs")
    expect(runs.locator("#bed-hot-c")).to_have_value("60", timeout=20000)  # Generic PLA's bed
    expect(runs.locator("#bed-soak")).to_have_value("90")
    runs.locator("#bed-soak").fill("0")
    on_row(page, "printer_1", "Device", "Control", "Arm")
    expect(page.locator("#control")).to_be_visible(timeout=5000)
    windows.show(page, "bed-runs")  # in front again, the control pad opened beside it
    asked = []
    page.once("dialog", lambda d: (asked.append(d.message), d.accept()))
    runs.locator("#bed-probe-hot").click()
    second = runs.locator(".bed-run", has_text="heated 60 C, soaked 0 s, 2 of 2")
    expect(second).to_have_count(1, timeout=30000)
    expect(runs.locator(".bed-run", has_text="heated 60 C, soaked 0 s, 1 of 2")).to_have_count(1)
    # A heated pair: Runs names Differences and opens it, and Differences Fixes.
    runs.locator(".bed-next", has_text="Differences").click()
    _shown(page, "bed-differences")
    windows.panel(page, "bed-differences").locator(".bed-next", has_text="Fixes").click()
    _shown(page, "bed-fixes")
    expect(windows.panel(page, "bed-fixes")).to_contain_text("Where the nozzle stands")
    assert asked and "60 °C" in asked[0] and "probe it twice" in asked[0], asked
    with httpx.Client(base_url=url, timeout=15.0) as http:
        job = http.get("/firmware/printers/level", params={"port": PRINTER}).json()
        assert job["stage"] == "saved" and len(job["record_ids"]) == 2, job
        newest = http.get("/firmware/printers/leveling", params={"port": PRINTER}).json()[:2]
        assert [r["id"] for r in newest] == job["record_ids"][::-1]
        assert all(r["bed_c"] is not None for r in newest)
    with httpx.Client(base_url=url, timeout=15.0) as http:
        log = http.get("/firmware/printers/log", params={"port": PRINTER}).json()["entries"]
    sent = [e["text"] for e in log if e["kind"] == "tx"]
    assert "M190 S60" in sent and sent.index("M190 S60") < sent.index("G29 V3"), sent[-12:]
    assert any(e["text"] == "the bed heated for the reading turned off" for e in log)
    assert "M140 S0" in sent[sent.index("M190 S60") :]
    on_row(page, "printer_1", "Device", "Control", "Disarm")
    expect(page.locator("#control")).to_be_hidden(timeout=5000)
    with httpx.Client(base_url=url, timeout=15.0) as http:
        assert http.get("/firmware/printers/armed").json() == {"armed": {}}


@pytest.mark.e2e
def test_here_keeps_where_the_nozzle_stands_as_the_screw_chosen(page: Page, simulated):
    """Fixes' Here on a simulated printer_1: refused while X and Y are not homed -- its
    motors freed, whatever came before -- then the nozzle homed and jogged, kept as the
    screw chosen, which Fixes no longer marks the profile's; the choice moves on to the
    next screw."""
    url = simulated["url"]
    open_garage(page, url)
    on_row(page, "printer_1", "Device", "Open")
    _shown(page, "machine")
    on_row(page, "printer_1", "Device", "Control", "Arm")
    control = page.locator("#control")
    expect(control).to_be_visible(timeout=5000)
    page.on("dialog", lambda d: d.accept())
    control.locator("button[data-cmd='M84']").click()  # Motors off: no axis is homed
    windows.open_window(page, "bed-fixes")
    fixes = windows.panel(page, "bed-fixes")
    expect(fixes.locator("#bed-where-here")).to_be_visible(timeout=20000)
    fr = fixes.locator(".bed-where-screw[data-screw='FR']")
    fixes.locator("#bed-where-what").select_option("front_right")
    fixes.locator("#bed-where-here").click()
    expect(page.locator("#status")).to_contain_text("has not homed X and Y", timeout=15000)
    windows.show(page, "machine")
    control.locator("button[data-cmd='HOME']").click()
    for _ in range(3):
        control.locator("button[data-jog='X+']").click()
        page.wait_for_timeout(300)
    with httpx.Client(base_url=url, timeout=15.0) as http:
        at = http.post(
            "/firmware/printers/query", json={"port": PRINTER, "command": "M114"}
        ).json()["lines"]
    x = gcode.parse_m114(at)["x"]
    assert x > 0, at
    windows.show(page, "bed-fixes")
    fixes.locator("#bed-where-what").select_option("front_right")
    fixes.locator("#bed-where-here").click()
    expect(page.locator("#status")).to_contain_text(f"FR kept at X {x:.2f}", timeout=15000)
    expect(fr).to_have_attribute("data-kept", "1", timeout=10000)
    expect(fixes.locator("#bed-where-what")).to_have_value("back_right")
    with httpx.Client(base_url=url, timeout=15.0) as http:
        told = http.get("/bed/garage/printer_1").json()
    assert next(s for s in told["screws"] if s["label"] == "FR")["x"] == round(x, 2)
    on_row(page, "printer_1", "Device", "Control", "Disarm")
