"""A site's layers as they were set (apothecary/layer_settings.py and its routes,
apothecary/routes/layer_settings.py): each layer's colour and opacity kept for the site in
the state folder, refused with a reason where it names no layer or no value, sent with the
site in the table's place, worn by the layers' rings, and told on the surfaces' stream.
The sets of layers kept for the site likewise: saved, saved over and forgotten, refused
with a reason, sent with the site, and each a cell of View › Layers › Sets."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from apothecary import api, layer_settings, sites, surfaces
from apothecary.layer_colours import colour_of
from apothecary.layer_colours import layer_colours as colours_for
from apothecary.layer_settings import (
    OPACITY_FLOOR,
    SET_LAYERS_MOST,
    SETS_MOST,
    Missing,
    Refused,
    check_layer,
    forget_set,
    save_set,
    set_look,
)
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
    bench = {"Bench only": {"depth": 1, "hidden": ["system:building"], "unselectable": []}}
    assert cleared.answer()["sets"] == bench
    # A change to one layer keeps the sets too.
    assert set_look("garage", "grid", opacity=0.5).answer()["sets"] == bench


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
        # A finer row: one thing of a world layer, a camera's, a machine's, a place's or a
        # printer's job frames'.
        "picture-cones:camera_1",
        "pictures:camera_1",
        "picture-shapes:camera_12",
        "video:camera_1",
        "bed-mesh:printer_1",
        "machine-buttons:garage_bench.router_1",
        "pictures:place:workbench",
        "pictures:place:@floor",
        "pictures:frames:printer_1",
        "pictures:frames:garage_bench.printer_2",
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
        ("grid:x", "grid has none"),
        ("measure:x", "measure has none"),
        ("picture-cones:../x", "one thing of picture-cones"),
        ("picture-cones:", "a camera's name"),
        ("bed-mesh:a b", "a machine's path"),
        ("picture-cones:place:workbench", "a camera's name"),
        ("pictures:place:", "a place"),
        ("pictures:place:a.b", "a place"),
        ("pictures:place:@ceiling", "a place"),
        ("pictures:frames:", "job frames"),
        ("pictures:frames:a/b", "job frames"),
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


# --- the sets -----------------------------------------------------------------------------

BENCH = {"depth": 2, "hidden": ["system:furniture", "grid"], "unselectable": ["shell:1"]}


def test_a_set_is_kept_by_name_in_order_and_read_back(state):
    kept = save_set("garage", "Bench only", BENCH)
    assert kept.revision == 1
    written = json.loads((state / "layers" / "garage.json").read_text(encoding="utf-8"))
    # Each list in order, as the pick scope writes it.
    assert written["sets"] == {
        "Bench only": {
            "depth": 2,
            "hidden": ["grid", "system:furniture"],
            "unselectable": ["shell:1"],
        }
    }
    # A field left out is the pick scope's default. The sets are kept by name.
    save_set("garage", "all", {})
    save_set("garage", "Zed", {"depth": 3})
    assert list(layer_settings.kept("garage").sets) == ["all", "Bench only", "Zed"]
    assert layer_settings.kept("garage").answer()["sets"]["all"] == {
        "depth": 1,
        "hidden": [],
        "unselectable": [],
    }
    # Saved over: the one name, its new scope.
    save_set("garage", "Bench only", {"depth": 1, "hidden": ["shell:0"]})
    assert layer_settings.kept("garage").answer()["sets"]["Bench only"]["hidden"] == ["shell:0"]
    assert len(layer_settings.kept("garage").sets) == 3
    # Forgotten, and the rest stay. The site's looks are untouched throughout.
    assert list(forget_set("garage", "all").sets) == ["Bench only", "Zed"]
    assert layer_settings.kept("garage").layers == {}
    with pytest.raises(Missing, match="keeps no set called 'all'"):
        forget_set("garage", "all")
    # Another site keeps its own.
    assert layer_settings.kept("theatre").sets == {}


@pytest.mark.parametrize(
    "name", ["", " lead", "trail ", ".dot", "-dash", "a/b", "a:b", "x" * 61, "tab\there", 7]
)
def test_a_set_s_name_is_refused_saying_why(name):
    with pytest.raises(Refused, match="no name of a set"):
        save_set("garage", name, {})


@pytest.mark.parametrize("name", ["a", "Bench only", "v1.2", "x" * 60, "_kept", "Two  spaces"])
def test_a_set_s_name_is_letters_digits_spaces_and_a_few_marks(name):
    assert name in save_set("garage", name, {}).sets


@pytest.mark.parametrize(
    ("scope", "why"),
    [
        ([], "the pick scope's JSON"),
        ({"shade": 1}, "shade is none of them"),
        ({"depth": 0}, "no depth"),
        ({"depth": 9}, "no depth"),
        ({"depth": 2.0}, "no depth"),
        ({"depth": True}, "no depth"),
        ({"hidden": "grid"}, "a list of layers"),
        ({"hidden": ["grid", "grid"]}, "names a layer twice"),
        ({"hidden": ["kind:shop"]}, "a Kind"),
        ({"hidden": ["floor"]}, "names no layer"),
        ({"hidden": [3]}, "names none"),
        ({"hidden": ["measure"]}, "measure is a mode"),
        ({"unselectable": ["grid"]}, "a click never picks what grid draws"),
        ({"unselectable": ["picture-cones:camera_1"]}, "never picks"),
        ({"unselectable": ["system:building"]}, "passes through system:building at first"),
        ({"hidden": [f"shell:{n}" for n in range(SET_LAYERS_MOST + 1)]}, "at most"),
    ],
)
def test_a_scope_that_is_no_pick_scope_s_is_refused_saying_why(scope, why):
    with pytest.raises(Refused, match=why):
        save_set("garage", "x", scope)
    assert layer_settings.kept("garage").sets == {}


def test_a_site_keeps_so_many_sets_and_a_set_kept_is_still_saved_over():
    for n in range(SETS_MOST):
        save_set("garage", f"set {n:02}", {})
    with pytest.raises(Refused, match=f"keeps {SETS_MOST} sets"):
        save_set("garage", "one more", {})
    assert save_set("garage", "set 00", {"depth": 2}).answer()["sets"]["set 00"]["depth"] == 2


def test_a_file_whose_set_does_not_read_is_set_aside(state):
    folder = state / "layers"
    folder.mkdir()
    (folder / "garage.json").write_text(
        json.dumps(
            {"schema": "site/layers/1", "site": "garage", "sets": {"x": {"hidden": ["measure"]}}}
        ),
        encoding="utf-8",
    )
    assert layer_settings.kept("garage").sets == {}
    assert len(list(folder.glob("garage.unreadable-*.json"))) == 1


def test_a_set_is_kept_from_the_page_answered_and_told_and_forgotten(monkeypatch):
    told = []
    monkeypatch.setattr(
        surfaces, "changed", lambda name, key=None, body=None: told.append((name, key, body))
    )
    answer = client.put("/sites/garage/layers/sets/Bench only", json=BENCH)
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert body["layer_settings"]["sets"]["Bench only"]["hidden"] == ["grid", "system:furniture"]
    assert [(name, key) for name, key, _ in told] == [("layers", "garage")]
    assert told[0][2] == body
    # The site's own answer carries them, and so does the read of its layers.
    assert (
        client.get("/sites/garage").json()["layer_settings"]["sets"]
        == body["layer_settings"]["sets"]
    )
    assert client.get("/sites/garage/layers").json() == body

    forgotten = client.delete("/sites/garage/layers/sets/Bench%20only")
    assert forgotten.status_code == 200 and forgotten.json()["layer_settings"]["sets"] == {}
    assert len(told) == 2


def test_a_set_refused_is_a_422_or_a_404_saying_why_and_nothing_is_kept_or_told(monkeypatch):
    told = []
    monkeypatch.setattr(surfaces, "changed", lambda *a, **k: told.append(a))
    for name, scope, why in (
        ("x", {"hidden": ["measure"]}, "a mode"),
        ("x", {"depth": 12}, "no depth"),
        (" x", {}, "no name of a set"),
    ):
        answer = client.put(f"/sites/garage/layers/sets/{name}", json=scope)
        assert answer.status_code == 422 and why in answer.json()["detail"], answer.text
    # A body that is no object is the request's own refusal.
    assert client.put("/sites/garage/layers/sets/x", json=["grid"]).status_code == 422
    missing = client.delete("/sites/garage/layers/sets/nothing")
    assert (
        missing.status_code == 404 and "keeps no set called 'nothing'" in missing.json()["detail"]
    )
    assert client.put("/sites/nowhere/layers/sets/x", json={}).status_code == 404
    assert told == [] and layer_settings.kept("garage").sets == {}


def test_clearing_the_looks_leaves_the_sets():
    client.put("/sites/garage/layers/sets/kept", json={"depth": 2})
    body = client.delete("/sites/garage/layers").json()
    assert list(body["layer_settings"]["sets"]) == ["kept"]


def _sets_of(ring):
    found = []

    def walk(options):
        for option in options or []:
            if option.id == "layers:sets":
                found.append(option)
            walk(option.children)

    walk(ring.options)
    assert len(found) == 1
    return found[0]


def test_view_layers_sets_holds_save_forget_and_each_set_kept():
    """Sets is the last cell of View › Layers, after the ones it has. Save 8 and Forget 6
    first, then each set kept a cell that applies it; Forget is greyed with none kept."""
    empty = _sets_of(resolve(Context(pointing=Pointing.CANVAS), sites.store.get("garage")))
    assert [(c.label, c.action, c.cell, c.enabled) for c in empty.children] == [
        ("Save", "layer:set:save", 8, True),
        ("Forget", "layer:set:forget", 6, False),
    ]
    assert empty.children[1].why == "no set is kept for this site"

    save_set("garage", "Bench only", BENCH)
    save_set("garage", "Save", {})
    ring = client.post(
        "/menu/resolve", json={"context": {"pointing": "canvas"}, "site": "garage"}
    ).json()
    view = next(o for o in ring["options"] if o["label"] == "View")
    layers = next(o for o in view["children"] if o["label"] == "Layers")
    sets = layers["children"][-1]
    assert (sets["label"], sets["id"]) == ("Sets", "layers:sets")
    # A set named as a cell is named apart from it.
    assert [(c["label"], c["action"], c["cell"]) for c in sets["children"]] == [
        ("Save", "layer:set:save", 8),
        ("Forget", "layer:set:forget", 6),
        ("Bench only", "layer:set:apply:Bench only", 2),
        ("Save 2", "layer:set:apply:Save", 4),
    ]
    assert sets["children"][1]["enabled"] is True


def test_more_sets_than_fit_are_cut_into_runs_and_none_is_lost():
    names = [f"set {n:02}" for n in range(SETS_MOST)]
    sets = _sets_of(
        resolve(Context(pointing=Pointing.CANVAS), sites.store.get("garage"), sets=names)
    )
    assert [c.label for c in sets.children[:2]] == ["Save", "Forget"]
    assert len(sets.children) <= 8
    applied = [leaf.action for run in sets.children[2:] for leaf in run.children]
    assert applied == [f"layer:set:apply:{name}" for name in names]


# --- the finer rows -----------------------------------------------------------------------


def test_a_finer_row_keeps_a_look_of_its_own_and_wears_its_layers_colour_until_then():
    from apothecary.layer_colours import WORLD

    kept = set_look("garage", "picture-cones:camera_1", opacity=0.5)
    assert kept.answer()["layers"] == {"picture-cones:camera_1": {"opacity": 0.5}}
    assert colour_of("picture-cones:camera_1") == WORLD["picture-cones"]
    assert colour_of("pictures:place:@floor") == WORLD["pictures"]
    assert colour_of("bed-mesh:printer_1") == WORLD["bed-mesh"]
    set_look("garage", "bed-mesh:printer_1", colour="#123456")
    sent = client.get("/sites/garage").json()
    assert sent["layer_colours"]["bed-mesh:printer_1"] == "#123456"
    assert sent["layer_opacities"]["picture-cones:camera_1"] == 0.5
    # A set holds a finer row's tick as it holds a layer's.
    held = save_set("garage", "no cone", {"hidden": ["picture-cones:camera_1"]}).answer()
    assert held["sets"]["no cone"]["hidden"] == ["picture-cones:camera_1"]


def _each(ring, layer):
    return next(c for c in _ring_of(ring, layer).children if c.label == "Each")


def test_a_world_layers_ring_holds_its_finer_rows_last():
    """Each, the last cell of a world layer's ring, after Own, holds a ring for each thing
    the site has now: a camera's under the picture layers, a place's and a printer's job
    frames' under Pictures, a machine's under the bed mesh and the machine buttons. Each
    is a layer's ring without Selectable. With nothing of its kind, a layer has no Each."""
    from apothecary.menu import LayerThings

    things = LayerThings(
        cameras=["camera_2", "camera_1"],
        places=["workbench", ""],
        machines=["printer_1", "router_1"],
        printers=["printer_1"],
    )
    garage = resolve(Context(pointing=Pointing.CANVAS), sites.store.get("garage"), things=things)
    for layer in ("pictures", "picture-shapes", "picture-cones", "video"):
        ring = _ring_of(garage, layer)
        assert [(c.label, c.cell) for c in ring.children][-2:] == [("Own", 3), ("Each", 1)]
    assert [(c.label, c.id) for c in _each(garage, "pictures").children] == [
        ("camera_1", "layer:pictures:camera_1"),
        ("camera_2", "layer:pictures:camera_2"),
        ("floor", "layer:pictures:place:@floor"),
        ("workbench", "layer:pictures:place:workbench"),
        ("🎞 printer_1", "layer:pictures:frames:printer_1"),
    ]
    assert [c.label for c in _each(garage, "picture-cones").children] == ["camera_1", "camera_2"]
    for layer in ("bed-mesh", "machine-buttons"):
        assert [(c.label, c.id) for c in _each(garage, layer).children] == [
            ("printer_1", f"layer:{layer}:printer_1"),
            ("router_1", f"layer:{layer}:router_1"),
        ]
        assert [(c.label, c.cell) for c in _ring_of(garage, layer).children][-1] == ("Each", 1)
    # A finer row's ring: what its row does, and Only this and All among its layer's rows.
    cone = _ring_of(garage, "picture-cones:camera_1")
    assert [(c.label, c.action, c.cell) for c in cone.children] == [
        ("Shown", "layer:shown:picture-cones:camera_1", 8),
        ("Only this", "layer:only:picture-cones:camera_1", 6),
        ("All", "layer:all:picture-cones:camera_1", 2),
        ("Opacity", None, 4),
        ("Colour", "layer:colour:picture-cones:camera_1", 9),
        ("Own", "layer:own:picture-cones:camera_1", 3),
    ]
    assert cone.colour == colour_of("picture-cones")
    # Nothing of a kind: no Each, and the grid and the measurement never have one.
    bare = resolve(
        Context(pointing=Pointing.CANVAS),
        sites.store.get("garage"),
        things=LayerThings(machines=["printer_1"]),
    )
    assert "Each" not in [c.label for c in _ring_of(bare, "pictures").children]
    assert [c.label for c in _each(bare, "bed-mesh").children] == ["printer_1"]
    for layer in ("grid", "measure"):
        assert "Each" not in [c.label for c in _ring_of(garage, layer).children]


def test_the_ring_lists_the_finer_rows_of_what_the_site_has_now(state):
    """The route fills in the site's cameras, the places with a picture pinned and its
    machines, so a camera added and a picture it took are each a row."""
    from apothecary.routes.menu import _layer_things

    # The garage as this state folder builds it, whatever a test before renamed in it.
    sites.store.reset("garage")
    before = _layer_things("garage")
    assert before.cameras == [] and before.places == []
    assert "printer_1" in before.machines and before.printers == ["printer_1"]
    camera = client.post("/sites/garage/cameras", json={"host": "workbench"})
    assert camera.status_code == 201, camera.text
    name = camera.json()["camera"]["name"]
    try:
        after = _layer_things("garage")
        assert after.cameras == [name]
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

        assert find(ring["options"], f"layer:picture-cones:{name}") is not None
        assert find(ring["options"], "layer:bed-mesh:printer_1") is not None
    finally:
        client.delete(f"/sites/garage/cameras/{name}")
    assert _layer_things(None) is None and _layer_things("nowhere") is None
    # The universe's printers and routers are parts with no board: no machine's rows.
    assert _layer_things("apothecary").machines == []
