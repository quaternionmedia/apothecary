"""The Tool's words and drawing (apothecary/static/widgets/tool.js): a tool said as its
rack row says it, a rack id made from a name as the server takes one, two tools told the
same or apart, and the drawing made to a tool's numbers. Those are pure, so node runs
them here."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from page_modules import HAVE_NODE, NODE

from apothecary import rack

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "apothecary" / "static" / "widgets" / "tool.js"

pytestmark = pytest.mark.skipif(not HAVE_NODE, reason="node is not installed")

SCRIPT = """
import * as t from "%(module)s";
const mill = { diameter: 6, flutes: 2, length: 20 }, small = { diameter: 3, flutes: 1, length: 12 };
const nozzle = { diameter: 0.4, material: "brass" };
console.log(JSON.stringify({
    labels: [t.label("tool", mill), t.label("tool", small), t.label("nozzle", nozzle), t.label("tool", null)],
    slugs: ["Three, single use", "  6 mm  ", "Ø!!", "x".repeat(90)].map(t.slug),
    same: [t.same(mill, { diameter: 6.0, flutes: "2", length: 20 }), t.same(mill, small), t.same(mill, null)],
    mill: t.drawing("tool", mill),
    ghost: t.drawing("tool", small, mill),
    unchanged: t.drawing("tool", mill, mill),
    nozzle: t.drawing("nozzle", { diameter: 0.6, material: "ruby" }),
}));
"""


@pytest.fixture(scope="module")
def said() -> dict:
    script = SCRIPT % {"module": MODULE.as_posix()}
    done = subprocess.run(
        [NODE, "--input-type=module", "-e", script], capture_output=True, text=True, timeout=30
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_tool_is_said_by_its_numbers(said):
    assert said["labels"] == [
        "6 mm two-flute end mill, cuts 20 mm deep",
        "3 mm single-flute end mill, cuts 12 mm deep",
        "brass 0.4 mm nozzle",
        "",
    ]


def test_a_rack_id_made_from_a_name_is_one_the_rack_takes(said):
    assert said["slugs"][:3] == ["three-single-use", "6-mm", "tool"]
    assert all(rack.ID.match(made) for made in said["slugs"])


def test_two_tools_are_the_same_by_their_numbers_however_typed(said):
    assert said["same"] == [True, False, False]


def test_the_drawing_is_made_to_the_tools_numbers(said):
    assert 'aria-label="6 mm two-flute end mill, cuts 20 mm deep"' in said["mill"]
    assert "⌀ 6 mm" in said["mill"] and ">20 mm<" in said["mill"]
    # A tool described is drawn over a dashed outline of the one fitted; the one fitted
    # alone has no outline behind it.
    assert said["ghost"].count('class="tool-ghost"') == 1 and "⌀ 3 mm" in said["ghost"]
    assert "tool-ghost" not in said["mill"] and "tool-ghost" not in said["unchanged"]
    # Fewer flutes, fewer lines; a ruby nozzle has its stone.
    assert said["mill"].count("tool-flute") > said["ghost"].count("tool-flute")
    assert "bore 0.6 mm" in said["nozzle"] and "tool-ruby" in said["nozzle"]
