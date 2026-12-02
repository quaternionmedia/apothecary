"""A site's layers as they were set (apothecary/layer_settings.py and its routes,
apothecary/routes/layer_settings.py): each layer's colour and opacity kept for the site in
the state folder, refused with a reason where it names no layer or no value, sent with the
site in the table's place, worn by the layers' rings, and told on the surfaces' stream."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from apothecary import api, layer_settings, sites, surfaces
from apothecary.layer_colours import colour_of
from apothecary.layer_colours import layer_colours as colours_for
from apothecary.layer_settings import OPACITY_FLOOR, Refused, check_layer, set_look
from apothecary.menu import Context, Pointing, resolve

client = TestClient(api.app)


@pytest.fixture(autouse=True)
def state(tmp_path, monkeypatch):
    """A state folder of the test's own, so nothing set here is another test's."""
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path))
    return tmp_path


# --- the store ----------------------------------------------------------------------------


def test_a_layer_set_is_kept_whole_in_the_state_folder_and_read_back(state):
    set_look("garage", "system:building", colour="#FF8800")
    kept = set_look("garage", "system:building", opacity=0.5)
    assert kept.revision == 2
    written = json.loads((state / "layers" / "garage.json").read_text(encoding="utf-8"))
    assert written["schema"] == "site/layers/1" and written["site"] == "garage"
    assert written["layers"] == {"system:building": {"colour": "#ff8800", "opacity": 0.5}}
    assert written["sets"] == {} and written["revision"] == 2
    assert layer_settings.kept("garage").answer() == written
    assert layer_settings.colours("garage") == {"system:building": "#ff8800"}
    assert layer_settings.opacities("garage") == {"system:building": 0.5}
    # Another site keeps its own.
    assert layer_settings.kept("theatre").layers == {}


def test_none_puts_a_field_back_and_a_layer_with_nothing_set_is_left_out():
    set_look("garage", "grid", colour="#123456", opacity=0.25)
    assert set_look("garage", "grid", colour=None).answer()["layers"] == {"grid": {"opacity": 0.25}}
    # An opacity of 1 is drawn whole, the table's own: nothing is kept for it.
    assert set_look("garage", "grid", opacity=1).answer()["layers"] == {}
    with pytest.raises(Refused, match="nothing to set"):
        set_look("garage", "grid")


def test_clearing_puts_every_layer_back_and_keeps_the_sets(state):
    set_look("garage", "grid", opacity=0.5)
    set_look("garage", "shell:2", colour="#00ff00")
    document = json.loads((state / "layers" / "garage.json").read_text(encoding="utf-8"))
    document["sets"] = {"Bench only": {"hidden": ["system:building"]}}
    (state / "layers" / "garage.json").write_text(json.dumps(document), encoding="utf-8")
    cleared = layer_settings.clear("garage")
    assert cleared.layers == {} and cleared.revision == 3
    assert cleared.sets == {"Bench only": {"hidden": ["system:building"]}}
    # A change to one layer keeps the sets too.
    assert set_look("garage", "grid", opacity=0.5).sets == cleared.sets


@pytest.mark.parametrize(
    "layer",
    [
        "shell:0",
        "shell:12",
        "system:building",
        "category:coupon",
        "category:cookie-cutter",
        "category:hand saw",
        "grid",
        "machine-buttons",
        "measure",
        "bed-mesh",
        "pictures",
        "picture-shapes",
        "picture-cones",
        "video",
        # One thing of a world layer, as a later change names one: held, not built on.
        "picture-cones:camera_1",
        "bed-mesh:printer_1",
    ],
)
def test_a_layer_is_named_as_the_pick_scope_names_it(layer):
    assert check_layer(layer) == layer


@pytest.mark.parametrize(
    ("layer", "why"),
    [
        ("", "names none"),
        ("kind:shop", "a Kind"),
        ("system:nowhere", "no System"),
        ("shell:01", "shell:N"),
        ("shell:x", "shell:N"),
        ("shell:1000", "shell:N"),
        ("category:", "1 to 80 characters"),
        ("category: coupon", "no space at either end"),
        ("category:a:b", "no colon"),
        ("category:" + "x" * 81, "1 to 80 characters"),
        ("grid:", "one thing of grid"),
        ("picture-cones:../x", "one thing of picture-cones"),
        ("floor", "names no layer"),
    ],
)
def test_a_name_that_is_no_layer_is_refused_saying_why(layer, why):
    with pytest.raises(Refused, match=why):
        set_look("garage", layer, opacity=0.5)


@pytest.mark.parametrize("colour", ["red", "#fff", "#12345g", "#1234567", "3d7eff", 255, None])
def test_a_colour_is_written_as_the_table_writes_one(colour):
    if colour is None:
        assert set_look("garage", "grid", colour=None).layers == {}
        return
    with pytest.raises(Refused, match="no colour"):
        set_look("garage", "grid", colour=colour)


@pytest.mark.parametrize(
    "opacity", [0, 0.05, OPACITY_FLOOR - 0.001, 1.01, -1, float("nan"), True, "0.5"]
)
def test_an_opacity_runs_from_the_floor_to_one(opacity):
    with pytest.raises(Refused, match="no opacity"):
        set_look("garage", "grid", opacity=opacity)


def test_the_floor_is_kept_and_the_page_knows_the_same_floor():
    assert set_look("garage", "grid", opacity=OPACITY_FLOOR).layers["grid"].opacity == OPACITY_FLOOR
    page = (api.STATIC_ROOT / "layer_colours.js").read_text(encoding="utf-8")
    assert f"export const OPACITY_FLOOR = {OPACITY_FLOOR};" in page


def test_no_layers_are_kept_for_a_name_that_is_no_site_s():
    with pytest.raises(Refused, match="no layers can be kept"):
        set_look("../garage", "grid", opacity=0.5)
    assert layer_settings.kept("../garage").layers == {}


def test_a_file_that_does_not_read_is_set_aside_and_the_site_starts_from_the_table(state):
    folder = state / "layers"
    folder.mkdir()
    (folder / "garage.json").write_text(
        '{"schema": "site/layers/1", "site": "garage", "layers": {"kind:shop": {"colour": "#000000"}}}',
        encoding="utf-8",
    )
    assert layer_settings.kept("garage").layers == {}
    assert not (folder / "garage.json").exists()
    assert len(list(folder.glob("garage.unreadable-*.json"))) == 1
    assert set_look("garage", "grid", opacity=0.5).revision == 1


# --- the routes ---------------------------------------------------------------------------


def test_a_layer_set_from_the_page_is_answered_with_what_draws_it_and_told(monkeypatch):
    told = []
    monkeypatch.setattr(
        surfaces, "changed", lambda name, key=None, body=None: told.append((name, key, body))
    )
    answer = client.put("/sites/garage/layers/system:building", json={"colour": "#FF8800"})
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert body["site"] == "garage"
    assert body["layer_colours"]["system:building"] == "#ff8800"
    assert body["layer_settings"]["layers"] == {"system:building": {"colour": "#ff8800"}}
    building = next(v for v in body["facets"]["values"] if v["layer"] == "system:building")
    assert building["colour"] == "#ff8800"
    assert [(name, key) for name, key, _ in told] == [("layers", "garage")]
    assert told[0][2] == body

    # A field left out stays as it was; null puts one back.
    body = client.put("/sites/garage/layers/system%3Abuilding", json={"opacity": 0.5}).json()
    assert body["layer_settings"]["layers"] == {
        "system:building": {"colour": "#ff8800", "opacity": 0.5}
    }
    assert body["layer_opacities"] == {"system:building": 0.5}
    body = client.put("/sites/garage/layers/system:building", json={"colour": None}).json()
    assert body["layer_colours"]["system:building"] == colour_of("system:building")
    assert body["layer_settings"]["layers"] == {"system:building": {"opacity": 0.5}}
    assert client.get("/sites/garage/layers").json() == body


def test_a_refusal_is_a_422_saying_why_and_nothing_is_kept_or_told(monkeypatch):
    told = []
    monkeypatch.setattr(surfaces, "changed", lambda *a, **k: told.append(a))
    for layer, look, why in (
        ("kind:shop", {"colour": "#000000"}, "a Kind"),
        ("grid", {"opacity": 0.01}, "no opacity"),
        ("grid", {"colour": "blue"}, "no colour"),
        ("grid", {}, "nothing to set"),
    ):
        answer = client.put(f"/sites/garage/layers/{layer}", json=look)
        assert answer.status_code == 422 and why in answer.json()["detail"], answer.text
    # A field of another shape, or a value of another type, is the request's own refusal.
    assert client.put("/sites/garage/layers/grid", json={"shade": 0.5}).status_code == 422
    assert client.put("/sites/garage/layers/grid", json={"opacity": "0.5"}).status_code == 422
    assert client.put("/sites/nowhere/layers/grid", json={"opacity": 0.5}).status_code == 404
    assert told == [] and layer_settings.kept("garage").layers == {}


def test_clearing_a_site_puts_every_layer_back_and_is_told(monkeypatch):
    client.put("/sites/garage/layers/grid", json={"opacity": 0.5})
    told = []
    monkeypatch.setattr(surfaces, "changed", lambda name, key=None, body=None: told.append(key))
    body = client.delete("/sites/garage/layers").json()
    assert body["layer_settings"]["layers"] == {} and body["layer_opacities"] == {}
    assert told == ["garage"]


def test_the_site_is_sent_with_its_colours_in_the_tables_place_and_its_opacities():
    site = sites.store.get("garage")
    plain = client.get("/sites/garage").json()
    assert plain["layer_colours"] == colours_for(site, api.part_category)
    assert plain["layer_opacities"] == {} and plain["layer_settings"]["revision"] == 0
    client.put("/sites/garage/layers/grid", json={"colour": "#010203", "opacity": 0.75})
    client.put("/sites/garage/layers/category:coupon", json={"colour": "#040506"})
    sent = client.get("/sites/garage").json()
    assert sent["layer_colours"] == {
        **colours_for(site, api.part_category),
        "grid": "#010203",
        "category:coupon": "#040506",
    }
    assert sent["layer_opacities"] == {"grid": 0.75}
    assert sent["layer_settings"]["site"] == "garage" and sent["layer_settings"]["revision"] == 2
    coupon = [
        w for k in sent["facets"]["kinds"] for w in k["words"] if w["layer"] == "category:coupon"
    ]
    assert [w["colour"] for w in coupon] == ["#040506"]
    # Another site wears none of it.
    assert client.get("/sites/theatre").json()["layer_opacities"] == {}


def test_the_layers_are_a_surface_read_by_site():
    client.put("/sites/garage/layers/measure", json={"opacity": 0.5})
    read = client.get("/surfaces/layers", params={"site": "garage"}).json()
    assert read["frame"] == "none"
    assert read["snapshot"]["layer_opacities"] == {"measure": 0.5}
    assert client.get("/surfaces/layers").status_code == 422


# --- the ring -----------------------------------------------------------------------------


def _ring_of(ring, layer):
    found = []

    def walk(options):
        for option in options or []:
            if option.id == f"layer:{layer}":
                found.append(option)
            walk(option.children)

    walk(ring.options)
    assert len(found) == 1, layer
    return found[0]


def test_a_layers_ring_wears_the_colour_set_for_it_on_the_site():
    """Every cell of a layer's ring, its Opacity's steps among them, wears the colour set
    for the layer on the site, the colour the world draws it in; a layer with none set
    wears the table's."""
    set_look("garage", "system:machines", colour="#ab12cd")
    set_look("garage", "grid", opacity=0.5)
    ring = client.post(
        "/menu/resolve", json={"context": {"pointing": "canvas"}, "site": "garage"}
    ).json()

    def find(options, id_):
        for option in options or []:
            if option["id"] == id_:
                return option
            hit = find(option.get("children"), id_)
            if hit:
                return hit
        return None

    machines = find(ring["options"], "layer:system:machines")
    worn = {machines["colour"]}
    stack = list(machines["children"])
    while stack:
        cell = stack.pop()
        worn.add(cell["colour"])
        stack += cell.get("children") or []
    assert worn == {"#ab12cd"}
    assert find(ring["options"], "layer:grid")["colour"] == colour_of("grid")

    # The pure function takes the same colours as the route hands it.
    garage = resolve(
        Context(pointing=Pointing.CANVAS), sites.store.get("garage"), colours={"grid": "#010101"}
    )
    assert _ring_of(garage, "grid").colour == "#010101"
    assert _ring_of(garage, "system:building").colour == colour_of("system:building")


def test_a_layers_opacity_is_a_ring_of_steps_after_the_cells_it_always_had():
    universe = resolve(Context(pointing=Pointing.CANVAS), sites.store.get("apothecary"))
    shell = _ring_of(universe, "shell:1")
    opacity = next(c for c in shell.children if c.label == "Opacity")
    assert [(c.label, c.action, c.cell) for c in opacity.children] == [
        ("100 %", "layer:opacity:100:shell:1", 8),
        ("75 %", "layer:opacity:75:shell:1", 6),
        ("50 %", "layer:opacity:50:shell:1", 2),
        ("25 %", "layer:opacity:25:shell:1", 4),
    ]
    # Each step is one the server keeps.
    for cell in opacity.children:
        set_look("apothecary", "shell:1", opacity=int(cell.label.split()[0]) / 100)
