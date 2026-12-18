# 66 — The fields and windows that apply

**Hermetic.** Nothing here opens a port or a browser. This page is run by `uv run
pytest` (the quick loop) and by `apothecary test run`, as a doctest: every value shown is
the value the run computed, and a run that computes another fails here.

A badge is a face, a word or an emoji, and its part has a field for each. A face has no
font, and a word has no stroke. A part says which of its fields apply at a set of
numbers, and Parameters shows those. In the same way the server says which of the Part's
windows apply to a piece, and the page and the rings grey the rest with one sentence
([docs/parts-authoring.md](../docs/parts-authoring.md#hooks-for-a-part-the-scad-file-does-not-fully-describe),
[docs/viewer.md](../docs/viewer.md#the-windows-that-apply)).

The sites, in a state folder of this page's own:

    >>> import os, tempfile
    >>> before = os.environ.get("APOTHECARY_STATE_DIR")
    >>> os.environ["APOTHECARY_STATE_DIR"] = tempfile.mkdtemp()
    >>> from fastapi.testclient import TestClient
    >>> from apothecary.api import app, load_part_wrapper
    >>> from apothecary.projects.parts.params import applying, field_paths
    >>> client = TestClient(app)
    >>> badge = load_part_wrapper("badge")

## A part says which of its fields apply

The badge's wrapper answers the fields of the kind chosen. A face has a stroke and no
font. A word has a font and no stroke.

    >>> face, word = applying(badge, {"kind": "face"}), applying(badge, {"kind": "word"})
    >>> "stroke" in face, "font" in face
    (True, False)
    >>> "stroke" in word, "font" in word
    (False, True)

Every kind has the plate's own fields, and every field applies to some kind. A field in
no kind's answer would never be shown.

    >>> emoji = applying(badge, {"kind": "emoji"})
    >>> sorted(set(face) & set(word) & set(emoji))
    ['depth', 'hang_hole', 'kind', 'thickness']
    >>> set(face) | set(word) | set(emoji) == set(field_paths(badge.params_model))
    True

A part that does not say answers nothing, and every field of it applies. That is every
part but the two on this page and the set of badges, `badge_set`.

    >>> applying(load_part_wrapper("datum_core")) is None
    True

## Any rule the part can compute

The answer is a function on the part, so it is not held to one field's value. The airgap
leaves out a base curve's own numbers for another curve. A nested model's field is named
after its group. At the part's own numbers the rotor's base curve is a circle, which has
no ratio:

    >>> airgap = load_part_wrapper("airgap")
    >>> "rotor.rotor_base_ratio" in applying(airgap)
    False
    >>> "rotor.rotor_base_ratio" in applying(airgap, {"rotor": {"rotor_base_form": "ellipse"}})
    True

The teeth's other numbers apply while there are teeth:

    >>> with_teeth = applying(airgap, {"stator": {"stator_teeth_n": 12}})
    >>> without = applying(airgap, {"stator": {"stator_teeth_n": 0}})
    >>> [name for name in with_teeth if name not in without]  # doctest: +NORMALIZE_WHITESPACE
    ['stator.stator_teeth_h', 'stator.stator_teeth_l', 'stator.stator_teeth_m',
     'stator.stator_teeth_rho', 'stator.stator_teeth_shape']

A field left out does nothing at those numbers. Moved, it changes nothing the part
computes. Where it applies, it does:

    >>> from apothecary.projects.parts.airgap import Params, build_surfaces
    >>> def surfaces(**rotor):
    ...     return build_surfaces(Params(rotor=rotor), nt=72, m=360)
    >>> surfaces(rotor_base_ratio=0.5) == surfaces()
    True
    >>> ellipse = {"rotor_base_form": "ellipse"}
    >>> surfaces(rotor_base_ratio=0.5, **ellipse) == surfaces(**ellipse)
    False

## The routes carry the answer

A part's parameters carry it at the part's own numbers, and each check of what is staged
carries it for the set checked. Parameters reads both.

    >>> client.get("/parts/badge/params").json()["applies"] == face
    True
    >>> checked = client.post("/parts/badge/validate", json={"params": {"kind": "word"}}).json()
    >>> checked["valid"], checked["applies"] == word
    (True, True)

A set that is not valid has no answer, and a reader keeps the one it had:

    >>> through = {"kind": "word", "depth": 9}
    >>> refused = client.post("/parts/badge/validate", json={"params": through}).json()
    >>> refused["valid"], refused["applies"]
    (False, None)

## At the command line

`apothecary parts fields` lists the fields that apply with their values, then those that
do not:

    >>> from click.testing import CliRunner
    >>> from apothecary.cli.main import cli
    >>> def fields(*args):
    ...     return CliRunner().invoke(cli, ["parts", "fields", *args]).output.strip().splitlines()
    >>> said = fields("badge", "-p", "kind=word")
    >>> said[0], said[-1].startswith("not at these numbers: ")
    ('kind: word', True)
    >>> "stroke" in said[-1], "font" in said[-1]
    (True, False)
    >>> print(fields("datum_core")[-1])
    datum_core does not say which of its fields apply: every one does

## Which windows apply to a piece

Motion, Feedback, the Badge, Circuit and Set are each for some pieces only. The server
answers for a piece, and where a window does not apply it says why:

    >>> def windows(site, path=None):
    ...     where = {"site": site, **({"path": path} if path else {})}
    ...     return client.get("/menu/windows", params=where).json()
    >>> for window, verdict in windows("apothecary", "badge").items():
    ...     print(window, "|", "applies" if verdict["ok"] else verdict["why"])
    motion | badge declares no motion: its pieces do not move against one another
    part-feedback | applies
    badge | applies
    part-circuit | badge has no circuit kept
    set | badge is no set: the Set window composes a part that is a set of items

The garage's router is a machine with a circuit kept beside its part. No piece is made
of it, so it has no cabinet:

    >>> said = windows("garage", "cnc_router")
    >>> said["part-circuit"]["ok"], said["part-feedback"]["why"]
    (True, 'cnc_router is a machine: no piece is made of it')

With nothing selected Motion and the Badge have no piece to show. Feedback and Circuit
apply still, since each lists every part's from a drop-down of its own:

    >>> nothing = windows("garage")
    >>> nothing["motion"]["why"]
    'nothing is selected: choose a piece in Site, or click one in the world'
    >>> nothing["part-feedback"]["ok"], nothing["part-circuit"]["ok"]
    (True, True)

## The rings say the same sentence

The canvas ring is told the piece selected, and Panels › Part greys the cell of a window
that does not apply to it. No cell moves:

    >>> def ring(**asked):
    ...     return client.post("/menu/resolve", json=asked).json()["options"]
    >>> def under(options, *ids):
    ...     for wanted in ids:
    ...         options = next(o for o in options if o["id"] == wanted)["children"]
    ...     return options
    >>> on_canvas = {"pointing": "canvas", "targets": []}
    >>> told = ring(context=on_canvas, site="apothecary", selected="badge")
    >>> for cell in under(told, "panels", "panels:part"):
    ...     print(cell["cell"], cell["label"], "|", cell["why"] or "can be chosen")
    8 Selected | can be chosen
    6 Motion | badge declares no motion: its pieces do not move against one another
    2 Badge | can be chosen
    4 Characters | can be chosen
    9 Set | badge is no set: the Set window composes a part that is a set of items

A piece's own ring has the four under Part › View on every part of the parts folder,
always in the same seats. A dust port is made, so it has a cabinet, and the other three
are greyed:

    >>> on_piece = {"pointing": "node", "targets": ["dust_port"]}
    >>> part = next(o for o in ring(context=on_piece, site="apothecary") if o["label"] == "Part")
    >>> for cell in under(part["children"], "part:view"):
    ...     print(cell["cell"], cell["label"], "|", "can be chosen" if cell["enabled"] else "greyed")
    8 SCAD editor | can be chosen
    6 Fullscreen | can be chosen
    2 Ghost | can be chosen
    4 Fit | can be chosen
    9 Motion | greyed
    3 Feedback | can be chosen
    1 Badge | greyed
    7 Circuit | greyed

    >>> _ = os.environ.pop("APOTHECARY_STATE_DIR") if before is None else os.environ.update(APOTHECARY_STATE_DIR=before)

## What this page does not show

- **Parameters hiding a field.** `tests/e2e/test_parameters_show_what_applies.py`
  changes the badge's kind in a browser and watches its fields change, and a hidden
  field keep its number.
- **A window greyed.** `tests/e2e/test_a_window_greyed.py` reads the entry in
  ⊞ Windows, the tab and the window's sentence against the server's answer.
- **The windows following the piece selected.**
  `tests/e2e/test_windows_follow_the_selection.py` selects pieces with Circuit and
  Feedback open, types in Feedback before selecting another, and selects with
  Feedback behind Parameters.
- **A field of the airgap's set at the command line.** `-p` takes a part's own fields,
  and a nested model's are set in the page.
