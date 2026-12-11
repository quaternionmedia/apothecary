"""static/widgets/feedback.js says where a job stopped: a print's layer, and by its lines
a cut's, whose file marks no layers. Run under node."""

import pytest
from page_modules import HAVE_NODE, run_module

pytestmark = pytest.mark.skipif(not HAVE_NODE, reason="node is not installed")

SCRIPT = r"""
import { stoppedSaid } from '/static/widgets/feedback.js';
console.log(JSON.stringify({
  layer: stoppedSaid({ layer: 3, layers: 40, z: 0.6 }, { sent: 900, total: 9000 }),
  start: stoppedSaid({ layer: 0, layers: 40 }),
  cut: stoppedSaid(null, { sent: 120, total: 480 }),
  unknown: stoppedSaid(null, { sent: null, total: null }),
  old: stoppedSaid(null),
}));
"""


def test_a_job_that_stopped_says_its_layer_or_its_lines(tmp_path):
    assert run_module(tmp_path, SCRIPT) == {
        "layer": "on layer 3 of 40, 0.6 mm",
        "start": "in its start, before the first of 40 layers",
        "cut": "after 120 of 480 lines",
        "unknown": "where is not known",
        "old": "where is not known",
    }
