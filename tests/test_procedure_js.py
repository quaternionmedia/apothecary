"""static/widgets/procedure.js asks the server for a site's procedures only once a site
is drawn, run under node over stand-in elements."""

import pytest
from page_modules import HAVE_NODE, run_module

pytestmark = pytest.mark.skipif(not HAVE_NODE, reason="node is not installed")

SCRIPT = r"""
import { mountProcedure } from '/static/widgets/procedure.js';
const el = () => new Proxy({ hidden: false, innerHTML: "", textContent: "", value: "" }, {
  get: (o, k) => (k in o ? o[k] : () => {}),
});
const held = new Map();
const root = { innerHTML: "", addEventListener() {}, querySelectorAll: () => [],
  querySelector: (sel) => held.get(sel) || held.set(sel, el()).get(sel) };
const asked = [];
globalThis.fetch = async (url) => { asked.push(String(url)); return { ok: true, json: async () => ({ procedures: [] }) }; };
let site = null;
const window_ = mountProcedure(root, { siteName: () => site });
await window_.load();
const before = [...asked];
site = "garage";
await window_.load();
console.log(JSON.stringify({ before, after: asked, none: held.get(".procedure-none").textContent }));
"""


def test_no_procedure_is_asked_for_before_a_site_is_drawn(tmp_path):
    ran = run_module(tmp_path, SCRIPT)
    assert ran["before"] == []
    assert ran["after"] == ["/sites/garage/procedures"]
    assert ran["none"] == "no procedure under garage yet"
