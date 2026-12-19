"""What each stage of the tour leaves under a fold: the measure the windows are made to
make room by (governance/qm/project/plans/reactive-windows-2026-12-12.md, slice 1).

The page is taken to every stage of every journey as a reload takes it there, so no job
is started. At each, every control of the stage's own windows -- the ones it brings
forward and the ones it owns -- is asked whether it can be seen: a control is buried when
its window is behind another tab of its stack, or its middle is outside its window or
outside something that scrolls round it. The count is held under a ceiling, as the
census holds the page's controls, and the ceiling only comes down.
"""

from __future__ import annotations

import json

import httpx
import pytest
from boards import BOARD, DWELL, LAYERS, PRINTER
from firmware_helpers import write_fake_arduino_cli
from garage import open_garage
from playwright.sync_api import Page
from slicer_helpers import write_fake_orcaslicer

from apothecary.journeys import manifest

# The controls buried across every stage, at the page's ordinary size. A change that
# buries more says so here; one that buries fewer brings the number down with it.
# The Circuit window's list of names, a button for each mark under its drawing, is under
# the fold in each of Diagnose a board's five stages: fifteen names, seventy-five in all.
# The Badge window composes three kinds and says what a badge is made on, and in Compose a
# badge's three stages its fields, Made on and its two makes are under the fold.
BURIED_CEILING = 441

PIECE_WINDOWS = ("part-device", "part-camera", "part-pictures")

MEASURE = """async ([journey, step, ids]) => {
    const v = window.fractalViewer;
    const done = await v.stageJourney(journey, step, { reload: true });
    await new Promise((r) => setTimeout(r, 400));
    const CONTROLS = 'button, select, input, textarea, a[href], summary';
    const out = [];
    for (const id of ids) {
        const state = window.apothecaryPanels.state(id);
        const el = document.querySelector(`.panel[data-panel="${id}"]`);
        if (!state || !state.open || !el) { out.push({ id, open: false, controls: 0, buried: [] }); continue; }
        const controls = [...el.querySelectorAll(CONTROLS)].filter((c) => {
            if (c.disabled && !c.title) return false;
            for (let p = c; p && p !== el; p = p.parentElement) {
                const s = getComputedStyle(p);
                if (s.display === 'none' || s.visibility === 'hidden' || p.hidden) return false;
            }
            return c.getClientRects().length > 0 || !state.shown;
        });
        const buried = [];
        for (const c of controls) {
            const name = c.id || (c.textContent || c.title || c.name || c.tagName).trim().slice(0, 40);
            if (!state.shown || state.minimised) { buried.push(name); continue; }
            const r = c.getBoundingClientRect();
            const x = r.left + r.width / 2, y = r.top + r.height / 2;
            let seen = true;
            for (let p = c.parentElement; p; p = p.parentElement) {
                const s = getComputedStyle(p);
                if (!/(auto|scroll|hidden|clip)/.test(s.overflowX + s.overflowY)) continue;
                const b = p.getBoundingClientRect();
                if (x < b.left || x > b.right || y < b.top || y > b.bottom) { seen = false; break; }
            }
            if (!seen) buried.push(name);
        }
        const body = el.querySelector(':scope > .panel-body-slot') || el;
        out.push({ id, open: true, shown: state.shown, low: state.minimised, controls: controls.length, buried,
                   holds: Math.round(body.scrollHeight), has: Math.round(body.clientHeight) });
    }
    return { refused: !!(done && done.refused), windows: out };
}"""


@pytest.fixture(scope="module")
def url(start_server, tmp_path_factory):
    kit = tmp_path_factory.mktemp("room-kit")
    state = tmp_path_factory.mktemp("room-state")
    url = start_server(
        {
            "APOTHECARY_STATE_DIR": str(state),
            "APOTHECARY_TOOLS_DIR": str(kit / "tools"),
            "APOTHECARY_CACHE_DIR": str(kit / "cache"),
            "ARDUINO_CLI": str(write_fake_arduino_cli(kit / "arduino-cli")),
            "APOTHECARY_SIMULATED_PRINTER": "idle",
            "APOTHECARY_ORCASLICER": str(write_fake_orcaslicer(kit / "orca")),
            "FAKE_ORCA_LAYERS": LAYERS,
            "FAKE_ORCA_DWELL": DWELL,
        }
    )
    with httpx.Client(base_url=url, timeout=15.0) as http:
        http.post("/firmware/devices/identify", json={"port": PRINTER}).raise_for_status()
        http.put(
            f"/sites/garage/nodes/{BOARD}/device", json={"identity": PRINTER}
        ).raise_for_status()
    return url


@pytest.mark.e2e
def test_the_controls_a_stage_leaves_under_a_fold_are_counted(page: Page, url: str, tmp_path):
    open_garage(page, url)
    rows, total, controls = [], 0, 0
    for journey in manifest():
        for step in journey["steps"]:
            ids = list(dict.fromkeys([*step["forward"], *(step.get("owns") or [])]))
            # Selected's piece has its board, its camera and its pictures in windows of
            # their own: counted with Selected wherever a stage has it, so a control
            # moved out of Selected is still asked whether it can be seen.
            if "selected" in ids:
                ids += [w for w in PIECE_WINDOWS if w not in ids]
            got = page.evaluate(MEASURE, [journey["id"], step["id"], ids])
            for w in got["windows"]:
                total += len(w["buried"])
                controls += w["controls"]
                rows.append({"stage": f"{journey['id']}/{step['id']}", **w})
    said = tmp_path / "buried.json"
    said.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    worst = sorted((r for r in rows if r["buried"]), key=lambda r: -len(r["buried"]))[:12]
    lines = [f"{r['stage']} {r['id']}: {len(r['buried'])} of {r['controls']}" for r in worst]
    print(f"\nburied {total} of {controls} controls; the list is {said}\n" + "\n".join(lines))
    assert controls > 0
    assert total <= BURIED_CEILING, lines
