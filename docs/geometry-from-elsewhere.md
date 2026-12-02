# Geometry made elsewhere

A mesh exported from CAD, downloaded or scanned can stand in a site and be drawn in the
world. The machines and boards on the garage bench are drawn the same way, as the
things they are.

## Bring a file in

```bash
apothecary parts import path/to/bracket.stl --name bracket \
    --title "Spool bracket" --author "A. Person" --license CC-BY-4.0 \
    --url https://example.org/bracket --units mm --up z
```

`parts import` reads an STL (binary or ASCII) or an OBJ and turns it into millimetres
and Z-up. `--units in` is for a file from an inch-based tool. `--up y` is for a file
from a Y-up game engine, and is a quarter turn, not a mirror. It writes a part folder:

```
parts/bracket/
  bracket.mesh.stl          the mesh as brought, converted, in mm, Z-up
  bracket.stl               the part's render (a copy: the viewer needs no OpenSCAD for it)
  bracket.scad              one line: import("bracket.mesh.stl")
  bracket.mesh.stl.license  SPDX lines for REUSE, from --author and --license
  part.json                 what the part is, and where it came from
```

The part is then listed by `apothecary parts list`, answers `apothecary parts info
bracket` with its measured bounds, and is served by the API and drawn by the viewer
like any part with a Python wrapper. There is no wrapper to write, because `part.json`
is the wrapper ([Described parts](#described-parts)).

**Nothing is fetched.** The file is one already on this machine. `--url` only records
where it came from. The program cannot reach past this machine
(`apothecary/stays_local.py`).

**What is not read:** 3MF, STEP, glTF, PLY. `parts import` names the tool that would
read each and does not guess. OpenSCAD imports 3MF directly. STEP is not a mesh, so
export an STL from the CAD tool.

## Put it in a site

A node whose `part_ref` names the part is the part, and its children live inside it:

```python
Assembly(
    name="bracket",
    part_ref="bracket",
    position=Vector3D(x=1500, y=200, z=BENCH_TOP_Z),
    footprint=BoundingBox3D(min_point=Vector3D(), max_point=Vector3D(x=80, y=40, z=25)),
)
```

`parts import` prints the `footprint=` line with the measured bounds. The footprint
places the part:

- the viewer centres the mesh in the footprint box
- the layout check uses it for overlaps
- the site's own OpenSCAD render imports the STL at the node's position

**A mesh OpenSCAD drops.** OpenSCAD 2021.01, the version most package managers carry,
drops a mesh it cannot read back into a boolean from a union, and exits 0. Its message
is "The given mesh is not closed", a CGAL assertion
([openscad.md](openscad.md#what-openscad-202101-cannot-do) lists what else it cannot
do). So a render that unions an imported mesh with anything else is checked for that,
and a node's STL is refused, not served without its body (`RenderResult.dropped`).

OpenSCAD's own exports are the usual culprit: parts that touch along an edge, pins
drawn as hexagonal prisms, a cylinder cutting a box's face. The models here overlap
their neighbours by half a millimetre for that reason, and every one of them survives a
union. A mesh from elsewhere that does not survive is still drawn by the viewer, which
draws a part by its own STL, and still renders alone. Only the union with other
geometry is refused.

**A mesh not in the scene's frame** can be moved in the model, leaving the file as it
is. `Import(file=..., scale=25.4, rotate=Vector3D(x=90), translate=Vector3D(z=10))`
renders as `translate(){rotate(){scale(){import()}}}`, and `.bounds()` reads the file
to say where the transformed mesh ends up.

## Described parts

A folder under `parts/` with a `<name>.scad` and a `part.json` is a part with no Python
module. The sidecar says what the wrapper would have said:

```json
{
  "description": "Arduino Uno R3, from the published board drawing",
  "category": "electrical",
  "tags": ["board", "arduino"],
  "preview_color": [0.0, 0.5, 0.5],
  "bounds": {"min": [-6.5, 0, 0], "max": [68.6, 53.3, 13]},
  "source": {"title": "...", "author": "...", "url": "...", "license": "MIT", "units": "mm", "up": "z"}
}
```

The registry records the sidecar on the part's entry.
`apothecary.projects.registry.load_part` builds the part from it
(`apothecary/projects/parts/described.py`), with no module to import. A folder whose
subfolders are parts is a category (`parts/boards/`). A SCAD file directly in a
category is a library its parts include, not a part.

## The bench, drawn as it is

The garage's machines and boards are each drawn in OpenSCAD from the maker's published
dimensions. Their READMEs say what each is.

| Part | What it draws |
|---|---|
| [`parts/ender3`](../parts/ender3/README.md) | The garage's printer, an Ender 3. It is a wrapper whose axes are parameters, so the model stands where the last poll said. Its `mainboard` node is the Creality board in its electronics box |
| [`parts/boards`](../parts/boards/README.md) | The boards on the bench, each described by a sidecar. `esp32_blink` is the DevKitC standing on its pins. An Uno, a Pi and a Teensy lie at the right end of the bench |
| [`parts/anolex_4060_evo_ultra_2`](../parts/anolex_4060_evo_ultra_2/README.md) | The garage's router, an AnoleX 4060-Evo Ultra 2, on its own stand beside storage. Its working area is its build volume. Its `controller` node, in the control box at the back, is the one a port is pinned to. It is drawn as the board it is assumed to be ([`parts/boards/anolex_grbl_esp32`](../parts/boards/anolex_grbl_esp32/README.md)), because the maker publishes no drawing of it |

**Where a build volume starts.** A machine drawn as it is needs one thing more than a
block does. `build_origin`, on a node with a `build_volume`, says where that volume's
(0, 0, 0) is in the node's frame: the nozzle at home, on the bed.
`GET /firmware/printers/where` carries it to the world's marks and to a printer's
Machine, whose level card sizes its corners from it. So the bed plane, the nozzle
marker and a bed reading's relief sit on the Ender 3's bed at 95 mm, not on the floor
of its footprint. Without `build_origin`, a viewer centres the volume on the footprint
and puts it on the floor, which is right for a block.

[Walkthrough page 02](../walkthrough/02-the-bench-as-it-is.md) runs all of this: a file
measured, the sidecar part, the printer and the mainboard, and the DevKitC. Its own
test writes it, with the pictures the test took.

## Licences and what gets committed

STL files are build artifacts and `.gitignore` ignores them, imported ones included. To
share an imported mesh in the repository:

1. Check that its licence is one the open-license record accepts: OSI- or
   FSF-approved, or a CC licence without NC/ND. `--license` records the SPDX id and
   writes the `.license` file REUSE reads for a binary.
2. Un-ignore the file (`!parts/<name>/<name>.mesh.stl` in `.gitignore`), and add its
   licence text under `LICENSES/` if it is not MIT.
3. Give it its own `[[annotations]]` block in `REUSE.toml` with
   `precedence = "override"`, naming the maker and the licence, as the three.js block
   does. The repository's `**` block is *aggregate*, so a `.license` file beside a mesh
   is otherwise added to the MIT claim, not substituted for it.
4. Add the combined-work note the record asks for when a copyleft mesh is bundled into
   this MIT repository. The adoption record's component audit gains a row, since it is
   extended when a component is added.

An imported mesh that is not shared stays a file on this machine, in a folder the
program reads and never sends anywhere.
