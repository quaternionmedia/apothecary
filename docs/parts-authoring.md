# Parts authoring

A part is a folder under `parts/` holding a SCAD file of the same name. A Python
wrapper under `apothecary/projects/parts/` describes it, or a `part.json` sidecar beside
the SCAD does. The registry finds both. `apothecary parts list` shows each part with
the module that describes it.

## Layout

```
parts/
├── my_part/
│   ├── my_part.scad      the source
│   ├── README.md         optional; the wrapper's readme_path
│   ├── my_part.stl       built by generate-stl, git-ignored
│   ├── my_part.rest.stl  as it rests, for a part that declares that; git-ignored
│   └── my_part.params.json   the overrides it was built with, git-ignored
└── boards/               a category: its subfolders are parts
    ├── board_common.scad a library its parts include, not a part
    └── arduino_uno/
        ├── arduino_uno.scad
        └── part.json     a described part: no Python
```

Names use underscores throughout. The folder, the SCAD file, the wrapper module and the
part's `name` are all `my_part`. A wrapper for a part in a category folder may be a
package mirroring the folder: `parts/rc/snowplow/` is served by
`apothecary/projects/parts/rc/snowplow/`.

## A wrapper

`apothecary/projects/parts/my_part.py`:

```python
from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

from pydantic import BaseModel, Field

from apothecary.models import BoundingBox3D, Color

from .base import BasePart
from .skeleton import ROOT


class Params(BaseModel):
    """The SCAD file's top-level variables a caller may set, with its defaults."""

    size: float = Field(20.0, gt=0, description="Edge length in mm")
    wall: float = Field(2.0, gt=0, description="Wall thickness in mm")


class MyPart(BasePart):
    def get_bounds(self, params: Optional[Dict] = None) -> BoundingBox3D:
        p = Params(**(params or {}))
        return BoundingBox3D.for_cube(p.size, center=False)


def create(root: Path) -> MyPart:
    return MyPart(
        name="my_part",
        source_file=root / "parts" / "my_part" / "my_part.scad",
        description="A hollow cube",
        params_model=Params,
        category="misc",
        tags=["example"],
        readme_path=root / "parts" / "my_part" / "README.md",
        preview_color=Color.from_hex("#3366CC"),
    )


DEFAULT = create(ROOT)
```

`tests/test_docs_site.py` runs this block. `DEFAULT` is what the CLI, the API and the
viewer import. A part with no parameters passes no `params_model`, and states its
envelope as `default_bounds=BoundingBox3D(...)` instead of overriding `get_bounds`.
`rest` ([below](#how-it-rests)), `print_settings` and `contested` are further
`BasePart` fields. [Geometry models](models.md) describes the types.

A part's `category` is a word one of the **kinds** holds (`apothecary/facets.py`):
Electronics, Cameras, Machines, Motors, Test pieces, Shop, Housings and Things. The
universe groups a part by its kind, and a category's colour is a shade of its kind's.
Add a new word under the kind it belongs to. `tests/test_facets.py` refuses a part
whose category no kind holds.

## A sidecar instead of a wrapper

A folder whose SCAD has a `part.json` beside it and no Python module is a *described*
part. The sidecar says what the wrapper would: description, category, tags, colour,
rest pose, bounds, provenance. See
[Described parts](geometry-from-elsewhere.md#described-parts). `apothecary parts import`
writes a sidecar for a mesh made elsewhere. A described part has no `Params` model, so
its overrides are checked against the SCAD file's own top-level variables.

## What a part is built from

The universe stands a part farther from the viewer the deeper it is composed
(`apothecary/orbitals.py`, `apothecary/sphere.py`).
The registry holds no part-to-part relation, so `apothecary/composition.py` reads it
from two places:

- a SCAD's `include <...>` or `use <...>` of another registered part's file
- sites that hold one part inside another

A part that says `"parts": ["name", ...]` in its `part.json`, or `parts=[...]` in its
wrapper, is built from exactly those. An empty list means none, and the inference is
not consulted.

Say the list where the geometry draws another registered part's and the inference
cannot see it. `matboard_cutter_mount` includes the V-slot library under its upstream
file name, which is no file here, and subtracts `v_slot`'s `extrusion` profile at its
`tolerance`. Its sidecar says `"parts": ["v_slot"]`.

Being built from is not being made on or made like. Stock a part is cut on
(`router_coupon`, `router_emoji` on the router) and a part another is a variant of
(`flexure_rotor`, `rolling_rotor` beside `airgap`) draw none of it, and say nothing.

## How it rests

A part's STL is the way up it prints: its SCAD's own render, never turned, which a
slice and a download read. A part that stands otherwise in use declares its rest pose,
`rest`: the `-D` definitions that make its SCAD draw it as it rests.

- `footpedal.scad` lays the wedge on its button face unless `print` is false, so its
  wrapper says `rest={"print": False}`.
- `fifel.py` says the same of the fife, which its SCAD stands on its head.
- `solderfan`, a described part, says it in its `part.json` as
  `"rest": {"print": false}`.

Each SCAD assigns its `print` after `/* [Hidden] */`, so neither the part's controls
nor OpenSCAD's customizer offer it. A `-p` override or a variant's parameters that name
it are refused. A `rest` that names a variable its SCAD does not assign is refused when
the part loads.

A wrapper or a `part.json` that says `display_rotation` is refused when the part loads,
with what to do instead: lay the part in its SCAD the way up it prints, and declare
`rest` for how it stands in use. A refused described part:

- is left off the library's grid
- is reported broken by `apothecary problems`, whose `--detail` is those words
- has `apothecary check` say its part.json does not load
- has `GET /parts/{name}` answer 500 with the words
- is still listed, by its folder, in `apothecary parts list`

The rest pose is the same SCAD with those definitions given beside the part's
parameters, so it follows every parameter and every edit of the SCAD. It is rendered
only when asked for, into `<name>.rest.stl` beside the part's STL, with its own
freshness and params sidecar. A variant's rest pose is kept beside the variant in the
cache, under the variant's key, as long as the variant is.

The page draws a part as it rests, asking for it with `?pose=rest`. These take it:

- `GET /parts/{name}/stl` and `/parts/{name}/state`
- a variant's `/parts/{name}/variants/{key}` and its `/stl`
- `POST /parts/{name}/stl/generate` and a draft's render, whose `stl_url` and
  `measured` are then of the rest pose and whose `pose` says so

With no pose, each answers the print pose. A part that declares no rest pose rests as
it prints, and is answered with its STL either way. The bounds a part declares,
`apothecary parts verify`, the readiness checklist and the slicer stay in the print
pose.

## Presets

A part whose sizes are met as a handful of named ones keeps them as **presets**:
`presets={"port_32": Preset(params={...}, description="...")}` on its wrapper
(`apothecary.projects.parts.base.Preset`). A preset is a set of the part's parameters
over its defaults, and what it stands for in words. `dust_port` is one part for every
round end of a dust system, so its sizes are its presets (`hose_40`, `port_32`,
`port_25`, `outlet_35`) and not parts.

A preset's name is letters, digits, `_` and `-`, since `part@preset.interface` names
one. Part › Presets on the ring offers each by its name. A part is refused when it
loads if:

- a preset names a parameter the part has not got, or a value its model refuses
- a preset's name is longer than a ring cell's twelve characters and has no `label=`
  that says it in twelve or fewer. `hose_adapter`'s `stepped_40_32_25` is "40 → 32/25"
  there.

A preset is none of the variants below. A saved variant is a SCAD edited in the page
and committed to its own ref, outside the tree, and a part built by Python has none. A
cached variant is a render at some parameters, unnamed. A preset ships with the part,
in its description, and measured numbers are typed over the nearest one.

| | |
|---|---|
| `part.preset(name)` | its parameters, as the model coerces them; `KeyError` naming the presets |
| `apothecary parts info NAME` | lists them |
| `PART@PRESET` | stands a part at one, for `apothecary parts interfaces`, `fit` and `adapter` |
| `GET /parts/{name}/params` | carries them as `presets`, beside the fields |

`tests/test_parameter_coverage.py` counts a parameter of a part built by Python as live
where moving it changes the SCAD it generates or the interfaces it declares, from its
defaults or from one of its presets. A hose's give reaches every fit and nothing drawn,
and a spigot's taper is drawn only on a spigot.

## Overrides

```bash
uv run apothecary parts generate-stl datum_core -p headroom=12
uv run apothecary parts generate-stl datum_core -p board_x=60 -p headroom=20
```

`-p` is repeatable and is checked against the part's `Params` model before anything
renders. OpenSCAD itself accepts any `-D` name, so a misspelling would otherwise render
the defaults and exit 0:

```
$ uv run apothecary parts generate-stl datum_core -p headrooom=10
Error: unknown parameter(s): headrooom. datum_core declares: ...
```

Overrides imply `--force`. The STL lands at the part's own path, which the viewer
serves. A build with overrides records them in `<name>.params.json` beside it, and a
default build removes that file. `apothecary parts info NAME --json-out` shows the
record as `stl_params`, where `null` means a default render.

Over HTTP, `POST /parts/{name}/stl/generate` with `{"params": {...}}` renders into a
cache of variants instead (`apothecary/projects/parts/variants.py`). A variant is keyed
by the SCAD and every file it reads, the parameters, and the OpenSCAD and backend that
render it. Each is served at its own URL, `/parts/{name}/variants/{variant}/stl`, so
two pages applying different values never share a file, and going back to the defaults
renders nothing. From there the part's own STL is only ever left holding the defaults,
and never replaces a variant the command line put there.

- An unknown or invalid parameter is a `422` with the reason.
- A render OpenSCAD refuses is a `422` whose `detail.messages` are its errors and
  warnings by file and line.
- The response carries the bounds the part declares for those parameters and the bounds
  of what was rendered. The rendered bounds come from OpenSCAD's summary where it
  writes one, else off the STL, and `measured_from` says which. `saved` says whether
  the answer is the saved part.
- With `?page=<id>`, a newer request from the same page for the same part stops the
  older one's render, which answers `409`.

`GET /parts/{name}/state` reads the params sidecar: what the part's own STL was
rendered with, which is where a page drawing it starts.
`GET /parts/{name}/variants/{variant}` says what made a cached variant, for a page that
has only its key.

### In the page, the text is the truth

A part whose SCAD the page edits takes its values from that text, and nothing is passed
to OpenSCAD on the side. Over HTTP, values sent as `params` are written into the part's
own text (its SCAD as saved, which is its default), and that text renders, as a draft
does. A saved variant's SCAD carries its values, so merging it applies them.

The part's `Params` model still checks each value the text gives: a range, a type, a
whole number. `apothecary problems` and the part's checklist say where a model's
default and the SCAD's value disagree. A part whose SCAD is in a submodule is edited as
an overlay beside it: the include of the upstream file and the values set after it.

A value is a **top-level assignment**, read as OpenSCAD's customizer reads one: a name,
`=`, a value and `;` at the outermost level, outside every module, function, comment
and string.

- **A parameter** is an assignment before the first `module` or `function` and outside
  `/* [Hidden] */`. It gets a control.
- **Its value** is a literal (a number, a string, `true`, `false`, `undef`, a vector of
  literals) or an expression. An expression is computed: the check asks OpenSCAD for
  its value.
- **A `//` comment** after its `;` on its line may carry the customizer's range
  (`[10:100]`, `[1:0.5:20]`), options or a unit word. A comment line just above is its
  caption.

A control writes only the value's span, so the name, the spacing and the comment stay.
The full grammar, offsets and all, is the docstring of
`apothecary/projects/parts/assignments.py`, which the page follows too.

### Adding a parameter

A parameter lives in two places, kept in step:

- a top-level variable in the SCAD file, which `-p` reaches as `-D`
- a field on the wrapper's `Params`, which validates and documents it

`tests/test_parameter_coverage.py` fails on a field with no SCAD variable behind it.
`apothecary parts verify` fails when the two disagree about size. A field's unit is
declared on it, `json_schema_extra={"unit": "mm"}`, as a customizer parameter's is by
its comment's unit word. The viewer shows a unit only where one is declared.

### A part without a model: its SCAD's own parameters

A part with no `Params` model still has controls in the viewer where the OpenSCAD it
renders with can list its SCAD's parameters. A development snapshot can
(`--export-format=param`), and 2021.01 cannot. `GET /parts/{name}/params` then answers
what OpenSCAD's customizer lists (`apothecary/projects/parts/customizer.py`,
`source: "customizer"`): its parameters as
[above](#in-the-page-the-text-is-the-truth), grouped by a `/* [Size] */` above them and
each typed by its value and its comment:

| In the SCAD | Its control |
|---|---|
| `width = 34; // [10:100]` | a number with its range |
| `hollow = true;` | a tick |
| `label = "hi";` | a string |
| `shape = "round"; // [round, square]` | a choice |
| `size = [10, 20];` | a vector |

Where there is nothing to list, the `404`'s `detail` says why, with `lists: false` when
the OpenSCAD in use cannot list at all. `POST /parts/{name}/validate` and
`.../stl/generate` check a staged set against the same list: a number as a number, a
choice one of its options, a range or length the SCAD states kept to. A value the SCAD
itself assigns is no override.

### Editing a part's SCAD: drafts, and saves as variants in git

A draft is a part's SCAD as edited in the page.

**Checking.** `POST /parts/{name}/draft/check` with `{scad, params}` writes the draft to
a hidden file beside the part (`.<stem>.<random>.draft.scad`, ignored by git, never a
part), so its includes resolve. OpenSCAD evaluates the file without rendering, and the
file is removed. The answer gives:

- what OpenSCAD said, by line of the draft and naming the part's SCAD
- the fields to build controls from: the model's, or the draft's own as OpenSCAD lists
  them
- the staged parameters, checked against those fields

**Rendering.** `POST /parts/{name}/draft/render` renders the draft into the cache of
variants, answered as generate answers, with `draft` the sha256 of its text. The cache
keeps the text at `/parts/{name}/variants/{variant}/scad`. The part's own SCAD and STL
are never written.

**Saving** is a variant in git. `POST /parts/{name}/saved` with `{name, scad, params}`
commits the SCAD, with `params` written into it as its assignments, to
`refs/apothecary/variants/<part>/<name>` in the repository that tracks the part. It
uses git's plumbing alone (`apothecary/projects/parts/saved.py`), so the working tree,
the index and the checked-out branch are never touched. The commit's author is the git
identity of the checkout, and its parent is the variant's last save or `HEAD`.

- `GET /parts/{name}/saved` lists a part's variants from those refs. `?diff=true` adds
  what each changes against the part's SCAD.
- `GET /parts/{name}/saved/{variant}` reads one with its SCAD.
- Merging a variant makes it the part's source:
  `git merge refs/apothecary/variants/<part>/<name>`.
- Keeping a variant's values in the part's own description instead
  (`params_in: "part-description"`) is a stub. A save that asks for it is refused,
  saying what it would do.
- `APOTHECARY_VARIANTS_REPO` names another repository to save into, a clone of the
  checkout. The browser suite's servers save into their own.

In the viewer, the part's SCAD editor holds its SCAD.
[viewer.md](viewer.md#the-scad-editor) says how it checks, renders and saves, and its
keys. Walkthrough 06 goes round it.

A part built by Python geometry (the snowplow) has no SCAD of its own to edit.
`GET /parts/{name}/scad` answers the SCAD its geometry generates
(`X-Part-Scad: generated`), and a draft or a save of it is a `403`.

Every check and render is OpenSCAD run by the server on this machine. The page never
runs it: OpenSCAD built to WebAssembly would need `wasm-unsafe-eval`, which the page's
Content-Security-Policy (`apothecary/stays_local.py`) does not allow.

## Hooks for a part the SCAD file does not fully describe

Most parts need none of these. Each is a `BasePart` field or method a wrapper sets or
overrides. Every build path goes through them: `generate-stl`, `verify`, the viewer's
`POST /parts/{name}/stl/generate` and server startup.

**`openscad_min_version`** is the oldest OpenSCAD that renders the part, as
`openscad --version` numbers it (`"2021.08.24"`). The first OpenSCAD new enough is
used, in the order [openscad.md](openscad.md#which-openscad-a-render-uses) gives
(`stl_renderer.find_openscad`). With none, `can_generate_stl()` names the version
needed, every OpenSCAD it found, and `apothecary openscad install`:

- `generate-stl --all`, `verify` and server startup skip the part with that reason.
- `checklist` gives it.
- A build of that part alone is refused with it: `generate-stl NAME` fails, and
  `POST /parts/{name}/stl/generate` answers `503`.

`generate-stl --openscad-path` checks the OpenSCAD it names instead. Gridfinity sets
the field: `gridfinity-rebuilt-openscad` does not evaluate on OpenSCAD 2021.01.

**`scad_overrides(params)`** is what `-D` receives for validated parameters, for a part
whose model does not name things as its SCAD does. Gridfinity's `hole_options` is one
nested model in Python and six booleans in `gridfinity-rebuilt-bins.scad`, so it
translates, and only the overrides given. A default build passes no `-D`, which is why
its model's defaults are the file's own. The params sidecar records the parameters, not
the translation. `tests/test_parameter_coverage.py` fails, for every part, when a name
it emits is not a top-level variable of the file or a default is not the file's own.

**`geometry(params)`** is the part built in Python, for a part whose source is code.
When it returns an object:

- Every build renders that object's SCAD from a scratch file, with no `-D`.
- `apothecary parts render NAME -o FILE` writes that SCAD.
- The STL goes stale when the part's code changes: its wrapper's, and whatever else of
  the package the part says it is built from (`built_from`, as the badge names
  `badges`, the fonts and `emoji_outline.py`).

The SCAD file stays as the geometry at the default parameters, for a reader and the
registry. The snowplow is one. `SnowplowPart.geometry` returns `snowplow_assembly(...)`,
`apothecary parts render snowplow -o parts/rc/snowplow/snowplow.scad` rewrites the
file, and `tests/test_snowplow_part.py` fails when the two differ. A parameter of such
a part lives in `Params` and in the code. `tests/test_parameter_coverage.py` fails on
one that changes nothing: not the generated SCAD, not the interfaces, not the cuts. A
field that applies to one kind of the part is tried with that kind chosen, and a word
as each of the `examples` its field gives.

**`interfaces(params)`** is where another part meets this one. It returns a list of
`apothecary.models.interfaces` objects (a spigot, a socket, a bolt hole, a slot), each
named and given in the part's own frame by a position and a normal pointing out of the
part. A part nothing meets returns none, the default. A part built from a
`fittings.Profile` returns the profile's, so they come from the same numbers as its
solid. `hose_adapter` and `dust_port` are two. A described part lists them under
`interfaces` in its `part.json`. `apothecary parts verify` reads each round one on the
render and fails on drift, and `apothecary parts interfaces NAME` lists them.
[connections.md](connections.md) says how two fit and how parts are placed by them.

**`problems(params, nozzle, mesh)`** is what is wrong with the part as drawn, for a part
that can say. It returns a list, each a `kind`, what is wrong in words (`says`), the
part's own `fields` that would change it, and `where` on the part it is, as a box in the
part's frame. Nothing is refused for having problems: the part is drawn as asked and
still made. `GET /parts/{name}/problems` serves it for a set of values, with a cached
render's mesh read too where `variant` names one, and `apothecary parts problems
NAME[@PRESET]` says it. The badge and the set of badges say
([parts/badge](../parts/badge/README.md#what-is-wrong-with-it-as-drawn),
[parts/badge_set](../parts/badge_set/README.md)).

A text field whose value is chosen from the Characters window says so with
`json_schema_extra={"picks": ...}`. A font's name gives the field its one character, as
the badge's `emoji` has `"Noto Emoji"`. `"@font"` names the font another field holds,
and the character is added at the end, as the badge's `text` has.

**`composing(params)`** is what a part composed in the page can be, for a window that
composes it and holds no table of its own. It returns the part's `kinds`, each with the
`fields` that apply to it, and what else is chosen from a few: a badge's `faces`, its
`sizes` and its `fonts`. `GET /parts/{name}/composing` serves it. A part composed
nowhere but in Parameters returns none, the default.

**`set_of(params)`** says that the part is a set of items, and is what the Set window
reads. It returns the `field` its list is, what one `item` is called, each of the
`items` with its label, its own `at` and `turn` and the box it stands in, the set's
`box`, the `pairs` joined, the item `new` adds, the part's own fields that lay it out
(`layout`), one item's `fields` as controls, and what an item can be (`composing`).
`GET /parts/{name}/set` serves it for a set of values. A move is an item's `at` and a
turn its `turn`, so a window that moves an item stages the list again with that item
changed. `badge_set` is the one that says so far
([parts/badge_set](../parts/badge_set/README.md)).

**`bought(params)`** is what the part needs and does not print. It returns a list of
`apothecary.models.bought.Bought`, each kind with its count, its diameter and length in
mm (a bearing's bore too), and the interfaces it sits in, one in each. Nothing listed
is in the STL: the SCAD cuts the hole, and the list says what goes in it. A pocket for
a round insert is drawn `INSERT_FIT` wider than the insert. `material` is said only
where the part's geometry depends on one. An insert whose material is the owner's
choice says none. `tests/test_bought.py` holds every part's list to its interfaces:
each place named is one, and the item fits it.

**`applies(params)`** answers which of the part's fields apply at a set of numbers, for
a part whose fields do nothing at some of them. The badge has a field for a face's
stroke and one for a word's font, and no badge uses both. Its wrapper answers the names
of the fields its kind has:

```python
OF_EVERY_KIND = ("kind", "thickness", "depth", "hang_hole")
OF_KIND = {
    "face": ("face", "diameter", "stroke"),
    "word": ("text", "font", "width", "height", "text_size"),
}


class BadgePart(BasePart):
    def applies(self, params=None):
        return {*OF_EVERY_KIND, *OF_KIND[Params(**(params or {})).kind]}
```

The answer is a set of names, read at `params` as `Params` reads them. A nested model's
field is named `group.field`, and its group is shown while any field of it is. `None`
means every field applies, which is what a part that does not define `applies` answers.
Any rule the part can compute is allowed. The airgap leaves out a base curve's own
numbers for another curve, and the teeth's other numbers while there are no teeth.

| | |
|---|---|
| `params.applying(part, params)` | the answer checked: in the model's order, and a name the model lacks refused with a `ValueError` |
| `GET /parts/{name}/params` | carries it as `applies`, at the part's own numbers |
| `POST /parts/{name}/validate` | carries it as `applies`, for the set staged, where the set is valid |
| `apothecary parts fields NAME[@PRESET]` | lists the fields that apply with their values, then those that do not (`-p`, `--json-out`) |
| Parameters | shows the fields that apply ([viewer.md](viewer.md#the-part-editor)) |

Two things keep an answer honest, and `tests/test_fields_that_apply.py` holds both for
the badge and the airgap. A field left out must do nothing. The test moves it to
another value, and what the part computes is the same. Every field must also apply at
some numbers, so one added to the model and to no rule is caught.
[Page 66](../walkthrough/66-the-fields-and-windows-that-apply.md) runs it.

### A part that moves

`motion(params)` says how the part's pieces move against one another as one of its
parameters goes, for a part that is a mechanism and not one solid. It returns an
`apothecary.motion.Motion`. A machine whose pieces ride its axes with a poll keeps
`kinematics` instead. A motion names:

- **`param`, `lo`, `hi`, `step`, `unit`**: the parameter, its range, and the step the
  table is sampled at.
- **`cyclic`**: set when the end of the range is its start again (an orbit). The page
  then goes round again, and each piece's turn is carried on by what one cycle adds.
- **`piece_param` and `still`**: the SCAD's parameter that draws one piece alone, and
  the piece that stands still.
- **`moving`**: each `Piece` that moves, with its `reach` from its origin and any
  `Insert` it carries. The SCAD draws the piece alone in its own frame, its pose's
  origin where the part's is, unturned. A piece that is not `drawn` is bought and
  carries only its inserts.
- **`pose(value)`**: the wrapper's own function, saying where each moving piece stands
  as a `gap_geometry.Pose`, a turn about the part's z axis and a shift across it. A
  motion is planar.
- **`bent`**: a piece drawn from the model's outlines at each sample, extruded, for one
  that bends and does not move (a flexure's leaves).
- **`gaps`**: each `Gap` the motion follows, measured at a value as `Mark`s, the least
  first, with the point on each body in the part's frame.

`GET /parts/{name}/motion` samples it into `motion/1` (`apothecary.motion.table`), and
Part › View › Motion plays it ([airgap.md](airgap.md#the-motion-view)). The SCAD needs
the `piece` parameter, with `all` drawing the whole:

```scad
piece = "all";  // [all, stator, rotor] what to draw: both, or one alone -- the rotor in its own frame
if (piece != "rotor") stator();
if (piece != "stator") translate(piece == "rotor" ? [0, 0, base] : rotor_at) rotate(piece == "rotor" ? 0 : turn) rotor();
```

`tests/test_motion.py` holds every declared motion to four things:

- its table matches its wrapper's pose function at the samples
- the page's way between two samples is within a hundredth of a millimetre of it
- a cycle ends where it began, but for its turn
- each moving piece, rendered alone as the part rests, stands on the axis

## A piece made from a picture is a part

A shape a finder saw in a picture and made into a piece (`Picture › Make` on the ring,
`apothecary/vision/views.py`) has no file and no wrapper, and is still a part. `MadePart`
(`apothecary/vision/piece.py`) wraps its record as a `BasePart`, and the viewer edits it
as any part: its Parameters, which `Part › Edit` opens, and its SCAD editor, which
`Part › View › SCAD editor` opens.

Both rest on one parameter contract, in core (`apothecary/projects/parts/params.py`).
`params_spec(part)` reads a `ParamsSpec` off `params_model`, `contested` and
`get_bounds`: each field's type, default, range, pattern and the candidates its sources
disagree about. `validate_staged(part, params)` answers a `Validation`.

| | A part from this folder | A made piece |
|---|---|---|
| The spec | `GET /parts/{name}/params` | `GET /sites/{s}/made/{piece}/params` |
| A validation | `POST /parts/{name}/validate` | `POST /sites/{s}/made/{piece}/validate` |
| Apply | | `PUT /sites/{s}/made/{piece}` with `{params}` |

The hooks a made piece implements are the ones above:

- **`params_model`** is a `PieceParams` built for the record: the word it is made as,
  drawn from the vocabulary, and its three sides in millimetres, each defaulting to
  what the piece is now.
- **`contested`** is its provenance. The thickness always carries the guess, since a
  picture from above cannot see it. The sides the finder measured are offered whenever
  the piece no longer has them: after a size is stated by hand, or the view is
  re-scaled. Taking the found number reads the piece as found again.
- **`geometry`** is what `piece_from_shape` builds for the parameters, rendered through
  the same seam as the snowplow's.
- **`get_bounds`** is the box it occupies as built, turned as its shape was seen.
- **`validate_overrides`** is `BasePart`'s.

Re-sizing a view (`PUT /sites/{s}/views/{id}/scale`) rebuilds every piece made from it
whose sides were not stated by hand, and lays it on its shape again only if it still
stands where it was made.

## Checking a part

```bash
uv run apothecary parts list                 # found, by which module, and whether it loads
uv run apothecary parts info my_part         # metadata, bounds, readme, stl_params
uv run apothecary parts generate-stl my_part # build the STL the viewer serves
uv run apothecary parts verify my_part       # declared bounds against the rendered geometry
uv run apothecary parts checklist my_part    # ready to print and check against a real one?
uv run apothecary parts render my_part -o include.scad   # an include stub to use it from SCAD
```

`verify` renders to a temporary file, measures the real bounding box and compares it
per axis with what `get_bounds` declares. It exits non-zero on drift beyond
`--tolerance`. `--all` sweeps every part that declares bounds and reports the ones that
declare none as skipped, not passed. `checklist` adds the print settings, contested
dimensions and black boxes, and exits non-zero when anything blocks a print.

`tests/test_parts_wrappers.py` fails when a part under `parts/` has neither a wrapper
nor a sidecar.
