"""The world's history (apothecary/static/world_history.js): what was done in the world,
taken back and put again. The module has no DOM, so node runs it here.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from page_modules import HAVE_NODE, NODE

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "apothecary" / "static" / "world_history.js"

pytestmark = pytest.mark.skipif(not HAVE_NODE, reason="node is not installed")

SCRIPT = """
import { makeWorldHistory } from "%(module)s";
const out = {};
const h = makeWorldHistory({ keep: 3 });
let at = 0;
const move = (from, to) => ({ said: `moved to ${to}`, undo: async () => { at = from; }, redo: async () => { at = to; } });
out.empty = [await h.undo(), await h.redo()];
at = 1; h.record(move(0, 1));
at = 2; h.record(move(1, 2));
out.undone = [await h.undo(), at, await h.undo(), at, await h.undo(), at];
out.redone = [await h.redo(), at, h.depth()];
// A new thing done empties what could be put again.
at = 5; h.record(move(1, 5));
out.forked = [h.depth(), await h.redo(), at];
// What an act itself changes is not recorded, and a second step waits for the first.
let release;
const slow = { said: "slow", undo: () => new Promise((ok) => { release = ok; }), redo: async () => {} };
h.record(slow);
const first = h.undo();
out.during = [h.record(move(9, 9)), await h.undo()];
release();
out.after = [await first, h.depth()];
// An act that fails leaves its entry where it was.
const bad = makeWorldHistory();
bad.record({ said: "stuck", undo: async () => { throw new Error("the server said no"); }, redo: async () => {} });
out.failed = [await bad.undo(), bad.depth()];
// Only so many are kept, the oldest let go; an entry with no act is not kept.
const few = makeWorldHistory({ keep: 3 });
for (let i = 1; i <= 5; i++) few.record(move(i - 1, i));
out.kept = [few.depth(), few.record({ said: "nothing" }), few.record(null)];
few.clear();
out.cleared = few.depth();
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    folder = tmp_path_factory.mktemp("world_history")
    module = folder / "world_history.mjs"
    module.write_text(MODULE.read_text(encoding="utf-8"), encoding="utf-8")
    script = folder / "run.mjs"
    script.write_text(SCRIPT % {"module": module.as_uri()}, encoding="utf-8")
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_undo_takes_back_the_newest_and_redo_puts_it_again(result):
    assert result["empty"] == [
        {"ok": False, "said": "Nothing to undo"},
        {"ok": False, "said": "Nothing to redo"},
    ]
    assert result["undone"] == [
        {"ok": True, "said": "Undid: moved to 2"},
        1,
        {"ok": True, "said": "Undid: moved to 1"},
        0,
        {"ok": False, "said": "Nothing to undo"},
        0,
    ]
    assert result["redone"] == [
        {"ok": True, "said": "Redid: moved to 1"},
        1,
        {"undo": 1, "redo": 1},
    ]


def test_a_new_thing_done_empties_what_could_be_put_again(result):
    assert result["forked"] == [{"undo": 2, "redo": 0}, {"ok": False, "said": "Nothing to redo"}, 5]


def test_nothing_is_recorded_or_stepped_while_an_act_runs(result):
    assert result["during"] == [False, {"ok": False, "said": "Still undoing the last one"}]
    assert result["after"] == [{"ok": True, "said": "Undid: slow"}, {"undo": 2, "redo": 1}]


def test_an_act_that_fails_leaves_its_entry_and_says_why(result):
    assert result["failed"] == [
        {"ok": False, "said": 'Could not undo "stuck": the server said no'},
        {"undo": 1, "redo": 0},
    ]


def test_only_so_many_are_kept_and_an_entry_with_no_act_is_not(result):
    assert result["kept"] == [{"undo": 3, "redo": 0}, False, False]
    assert result["cleared"] == {"undo": 0, "redo": 0}
