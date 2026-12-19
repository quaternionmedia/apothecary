# Getting started

**Hermetic.** The checks on this page run in-process. The commands it names are run by
hand, in order, from a fresh clone.

Four steps take a fresh clone to a viewer with a bench to drive and no hardware plugged
in: install, see what this machine has, put a fast OpenSCAD in place, and serve with
simulated machines. The five loops follow, each with what it needs, and then the
installs only some loops want. [Page 07](07-a-part.md) onward is the library's tour.

## 1. Install

Install needs Python 3.11 or newer, and [uv](https://docs.astral.sh/uv/).

```bash
git clone --recurse-submodules https://github.com/quaternionmedia/apothecary.git
cd apothecary
uv sync
```

A clone made without `--recurse-submodules` has no gridfinity library and an empty
`governance/qm`. `git submodule update --init --recursive` fills both. Every command
below runs through `uv run`, or without it when `.venv` is activated.

## 2. What this machine has

```bash
uv run apothecary check
```

The command reports Python and the packages the server needs, the viewer's three.js,
OpenSCAD and the one each part renders with, the slicer, each firmware toolchain, and
the parts. three.js is checked in, so there is nothing to fetch. A missing package is
the only failure. The command then exits 1 and names `uv sync`. Everything else is
optional and says how to install it. The last line is the next step:

```
next: apothecary openscad install, then apothecary serve --simulated (walkthrough/00-getting-started.md)
```

## 3. An OpenSCAD with Manifold, before the first serve

```bash
uv run apothecary openscad install
```

Only rendering a part's STL needs OpenSCAD, and `serve` builds every missing STL in the
background as it starts. The OpenSCAD most package managers carry is 2021.01. It renders
slowly with CGAL and is too old for the gridfinity bins, which are skipped until a newer
one is there. The install puts a development snapshot with Manifold under the tools
folder, checked against its published checksum, and every render uses it from then on.
Installed before the first `serve`, it builds the first STLs.

    >>> from click.testing import CliRunner
    >>> from apothecary.cli import cli
    >>> said = CliRunner().invoke(cli, ["openscad", "install", "--help"]).output
    >>> "files.openscad.org" in said and "with Manifold" in said
    True

`apothecary openscad status` says what is installed and which one renders use.
[OpenSCAD](../docs/openscad.md) says what the install does on each platform. STLs an
older OpenSCAD built are kept. `apothecary parts generate-stl --all --force` builds them
again.

## 4. The viewer, with a bench to drive

```bash
uv run apothecary serve --simulated
```

Open `http://127.0.0.1:6283/viewer`. `serve` prints the caution first, then that
address, and where the docs, the API, this page and the dev loop are. It keeps its terminal until Ctrl+C, so run
anything else in another one. The port is 6283 unless `--port` or `APOTHECARY_PORT`
names another, so a second checkout's server runs beside it.

`--simulated` serves the viewer on a state folder of its own, with a bench that needs no
hardware: an idle simulated Ender pinned to printer_1's mainboard, a simulated ESP32
devkit, and scripted firmware tools. It slices with the real OrcaSlicer when one is
installed, and says how to install it when not. A print goes to the simulated printer,
and no real board is touched. A banner on the page says the machines are simulated. The
state is `.cache/simulated` in the checkout, kept between runs. Deleting it starts
afresh. Without `--simulated`, `serve` is the same viewer on this machine's own state
and the boards plugged into it.

> [!CAUTION]
> Without `--simulated`, the page drives the machines plugged into this computer. Heaters, motors and a router's bit are real. Stay at the machine, with a hand
> near its own power switch. [The README's caution](../README.md) says the rest, and that
> the code comes with no warranty and no liability.

The page opens on the garage. It shows the world, with its windows beside it. The ring
opens with `m` or Ctrl+right-click. It holds every verb of what it opens on, and the
digits pressed to reach a verb are that verb's address. A right-click alone is the
camera's. [The viewer](../docs/viewer.md) describes each control.

**Tour**, in the header, takes the page's journeys a stage at a time in a box over the
page. It takes the page to each stage to explore, says what a stage needs when that is
missing, and keeps a verdict on whether the stage works. [The tour](../docs/tour.md)
describes the box.

## 5. The five loops

Each loop is a path through the page that goes round twice. Each has a page written by
the browser test that walks it.

| Loop | Page | Needs | Under `serve --simulated` |
|---|---|---|---|
| Designing a part: a size moved, checked, applied and drawn | [04](04-designing-a-part.md) | nothing but OpenSCAD | the same |
| Editing a part's SCAD, kept as a variant in git | [06](06-editing-a-parts-scad.md) | nothing but OpenSCAD | the same |
| A picture to a print: a camera's picture, a piece made from it, sliced and printed | [03](03-a-picture-to-a-print.md) | a printer pinned to printer_1's mainboard, OrcaSlicer, and a camera or a picture | the simulated Ender, OrcaSlicer if installed |
| Firmware: a sketch built, flashed and heard saying hello | [05](05-firmware.md) | an ESP32 devkit and a toolchain | the simulated devkit and the scripted tools |
| A whiteboard to a model: a drawing photographed, its marks sorted and refined, pieces made, and round again as the drawing changes | [30](30-a-whiteboard-round-twice-through-the-page.md), by its commands [29](29-a-whiteboard-round-twice.md) | a photograph of a drawing | `whiteboard.png`, a drawn one, among its pictures |

    >>> from apothecary.projects.parts.skeleton import ROOT
    >>> loops = sorted((ROOT / "walkthrough").glob("0[3-6]-*.md")) + sorted((ROOT / "walkthrough").glob("30-*.md"))
    >>> [page.name for page in loops]
    ['03-a-picture-to-a-print.md', '04-designing-a-part.md', '05-firmware.md', '06-editing-a-parts-scad.md', '30-a-whiteboard-round-twice-through-the-page.md']
    >>> all("rewritten by every run of the browser suite" in page.read_text(encoding="utf-8")
    ...     for page in loops)
    True

Where each starts:

- **Designing a part** and **editing its SCAD** start in the universe,
  `/viewer/sites/apothecary`, where every part is. Choose Part › Edit on a part's ring.
  Its parameters open in Parameters, a window under Selected. Panels › Windows › Part
  view lays out its SCAD editor beside them.
- **A picture to a print** starts at the bench in the garage. Choose Camera › Add here
  on its ring, then the camera's Device. With no camera, the bench's Picture › Add pins
  a picture from disk instead. `examples/pictures/shapes.png` is three shapes the finder
  reads. Each step's message names the next one.
- **Firmware** starts at the Bench, a tab beside Pictures, or the canvas ring's Panels ›
  Tools › Bench › Bench. It lists the sketches under `parts/`, each named with its
  toolchain.
- **A whiteboard to a model** starts at the garage's whiteboard, on its south wall
  beside the door. Its ring's Picture › Folder pins a photograph of it, squared and laid
  in front of it. Then choose Picture › Find shapes › outline, and ⊞ Windows › Marks for
  what each mark is and the whiteboard's history. From the command line, run `apothecary
  photo marks` on a photograph.

One made thing goes round the first four. The footpedal on the garage's bench is a part with a
sketch of its own. Its ring's Part › Edit opens its sizes and its SCAD. Part › Save
follows, then its ring's Slice for printer_1 and the Print card in printer_1's Machine.
Each loop's last message names the next loop:

- A save names Slice.
- A print of it, done, names its board.
- Selected's Flash its sketch opens the Bench on `footpedal@arduino` and the Uno it is
  for.
- The upload names its ring's Device › Query.
- The hello heard names Part › Edit, round again.

Under `serve --simulated` the scripted arduino-cli builds and flashes it.

## 6. The installs only some loops want

```bash
uv run apothecary slicer install                  # OrcaSlicer, the pinned release: Slice and Print
uv run apothecary firmware install --esp32        # arduino-cli and the ESP32 core: parts/esp32_blink
uv run apothecary firmware install --avr          # the core for an Arduino Uno, Nano or Mega
uv run apothecary firmware install --rust-esp32   # Rust for the ESP32: rustup, Xtensa Rust, espflash
uv run playwright install chromium                # the browser the tests drive
```

Each tool goes under the tools folder, `~/.apothecary/tools` unless
`APOTHECARY_TOOLS_DIR` names another. It is fetched from its publisher and checked
against what the publisher says it is, and `apothecary check` reports it after. Those
fetches are the only connections the process makes (`apothecary/stays_local.py`).

    >>> for argv in (["slicer", "install"], ["firmware", "install"]):
    ...     assert CliRunner().invoke(cli, [*argv, "--help"]).exit_code == 0, argv
    >>> flags = CliRunner().invoke(cli, ["firmware", "install", "--help"]).output
    >>> all(flag in flags for flag in ("--esp32", "--avr", "--rust-esp32"))
    True

`uv run apothecary test run` is the ordinary test command. It runs the unit tests and
this walkthrough, whose demonstration drives Chromium. [The dev
loop](../docs/dev-loop.md) is the rest: seeing a change, testing it, committing it, and
integrating it. Integrating covers what others pushed into a checkout, and a change into
`main`.

## 7. Where next

[Page 01](01-photographs-into-pieces.md) and [page 02](02-the-bench-as-it-is.md) are
written by their runs: a photograph made into pieces, and the bench drawn as it is with
a camera above it. Each loop above links its own pages. [Page 07](07-a-part.md) onward
is the library's tour, starting at what a part is and how its envelope is checked. [The
documentation's index](../docs/README.md#the-walkthrough) says what every page in this
folder shows, and `/walkthrough` on the server lists them in order.
[`docs/`](../docs/README.md) holds the guides, and
[`governance/qm/project/`](../governance/qm/project/README.md) the plans and the records. `apothecary
--help` is the command reference. After its commands it lists steps 2 to 4 above, then
the dev loop:

    >>> shown = CliRunner().invoke(cli, ["--help"]).output
    >>> print(shown[shown.index("Start here:"):].strip())  # doctest: +NORMALIZE_WHITESPACE
    Start here:
      1. apothecary check              what is installed here, and what is missing
      2. apothecary openscad install   an OpenSCAD with Manifold: fast renders, and the
                                       parts OpenSCAD 2021.01 is too old to build
      3. apothecary serve --simulated  the viewer at http://127.0.0.1:6283/viewer,
                                       with a simulated printer and board
    walkthrough/00-getting-started.md says each step, then the five loops.
    <BLANKLINE>
    The dev loop, once it runs:
      apothecary serve --reload        a saved .py file restarts the server
      apothecary test changed          the loop, before each commit: the tests the change reaches
      apothecary test run              the ordinary command: the unit tests and the walkthrough
      apothecary test all              before a merge, once, on the stack's head merged onto main
      git pull && uv sync && git submodule update --init --recursive
                                       others' commits in, with their packages and pin
    docs/dev-loop.md says each step, and how a change is integrated.

### A scene from Python

The library needs neither the server nor OpenSCAD to write a scene. Pydantic models
render to OpenSCAD's own text, for `openscad` to build. The same scene as a file is
[scene JSON](../docs/scene-json.md), which `apothecary render --scene-file` reads.

    >>> from apothecary import Cube, Scene, Sphere, Translate, Union, Vector3D
    >>> base = Cube(size=Vector3D(x=20, y=20, z=5))
    >>> dome = Translate(v=Vector3D(x=10, y=10, z=5), children=[Sphere(r=8)])
    >>> print(Scene(name="example", objects=[Union(children=[base, dome])]).render())  # doctest: +ELLIPSIS
    // Generated by Apothecary v...
    // Scene: example
    <BLANKLINE>
    union() {
      cube([20.0, 20.0, 5.0], center=false);
      translate([10.0, 10.0, 5.0]) {
      sphere(r=8.0);
    }
    }
    <BLANKLINE>

## Recipes

| | |
|---|---|
| What is installed | `apothecary check` |
| The OpenSCAD renders use | `apothecary openscad status` |
| The viewer, no hardware | `apothecary serve --simulated` |
| The viewer, this machine's boards | `apothecary serve` |
| The real printer and board, checked at the bench | [the bench checklist](../governance/qm/project/bench-checklist.md) |
| The ordinary tests | `apothecary test run` |
| A second server beside the first | `apothecary serve --port 6284`, or `APOTHECARY_PORT` |
| The dev loop, from a change to `main` | [docs/dev-loop.md](../docs/dev-loop.md) |
| Every command | `apothecary --help` |
