# Scene JSON format

Apothecary accepts a scene as JSON in one shape, on the CLI (`render`, `render-jscad`, `templategenerate`, `validate`) and at the FastAPI `/render` endpoint. `render` writes the scene as OpenSCAD, and `render-jscad` writes the same scene as a JSCAD module.

## Top-level `Scene`

A scene is the `apothecary.scene.Scene` model:

| Field | Type | |
|---|---|---|
| `name` | string, optional | A name for the scene. Defaults to `"untitled"` |
| `version` | string, optional | A version tag. Defaults to the library version |
| `objects` | array, required | The OpenSCAD objects, each a JSON object |

```json
{
  "name": "example",
  "objects": [
    {
      "type": "cube",
      "size": {"x": 10, "y": 10, "z": 5},
      "center": false,
      "comment": "House base"
    }
  ]
}
```

## Primitive objects

Every object says what it is with `type`, plus the fields of that type. `type` is one of `cube`, `sphere`, `cylinder`, `import`, `union`, `difference`, `intersection`, `hull`, `translate`, `rotate`, `scale`. An object with no `type`, an unknown one, or a field of the wrong kind is refused: `/render` answers 422, and the CLI exits with the validation error. A scene dumped from Python (`Scene.model_dump_json()`) carries every `type` and loads back as itself.

### Cube

```json
{
  "type": "cube",
  "size": {"x": 10, "y": 10, "z": 5},
  "center": false,
  "comment": "optional comment"
}
```

- `size`: a `{x, y, z}` vector or a scalar.
- `center`: boolean (default `false`).

### Sphere

```json
{
  "type": "sphere",
  "r": 5,
  "fn": 32,
  "comment": "optional comment"
}
```

### Cylinder

```json
{
  "type": "cylinder",
  "h": 10,
  "r": 5,
  "center": false,
  "fn": 32,
  "comment": "optional comment"
}
```

`r1` and `r2` in place of `r` give a tapered cylinder.

### Import

A mesh file, in place of a shape described here:

```json
{
  "type": "import",
  "file": "parts/calibration_cube/calibration_cube.stl",
  "convexity": 10,
  "scale": 1.0,
  "rotate": {"x": 0, "y": 0, "z": 0},
  "translate": {"x": 0, "y": 0, "z": 0},
  "comment": "optional comment"
}
```

- `file`: the mesh, as given when absolute, else under the repository.
- `convexity`: OpenSCAD's preview hint, a positive integer (default `10`).
- `scale`: a positive number turning the file's units into millimetres (`25.4` for a
  file in inches, default `1.0`).
- `rotate`, `translate`: vectors (default zero). `rotate` stands a Y-up file up
  (`{"x": 90}`), and `translate` moves its origin to where it should sit. They render
  as `translate() rotate() scale() import()`.

## Boolean operations

Boolean nodes wrap other objects in a `children` array.

### Union

```json
{
  "type": "union",
  "children": [ /* child objects */ ],
  "comment": "optional comment"
}
```

### Difference

```json
{
  "type": "difference",
  "children": [ /* first child is base, rest are subtractors */ ],
  "comment": "optional comment"
}
```

### Intersection

```json
{
  "type": "intersection",
  "children": [ /* child objects */ ],
  "comment": "optional comment"
}
```

### Hull

The convex hull of its children. Four corner cylinders hulled together are a rounded
rectangular prism.

```json
{
  "type": "hull",
  "children": [ /* child objects */ ],
  "comment": "optional comment"
}
```

## Transform nodes

Transforms also use a `children` array.

### Translate

```json
{
  "type": "translate",
  "v": {"x": 1, "y": 2, "z": 3},
  "children": [ /* child objects */ ],
  "comment": "optional comment"
}
```

### Rotate

```json
{
  "type": "rotate",
  "a": {"x": 0, "y": 0, "z": 45},
  "children": [ /* child objects */ ],
  "comment": "optional comment"
}
```

`a` may also be a scalar. `v` is optional, and may be a vector.

### Scale

```json
{
  "type": "scale",
  "v": {"x": 1, "y": 1, "z": 1},
  "children": [ /* child objects */ ],
  "comment": "optional comment"
}
```

## Error handling

On the CLI (`render`, `render-jscad`, `templategenerate`, `validate`):

- Invalid JSON gives a non-zero exit code and a message starting with `"Failed to parse scene JSON"`.
- A schema or validation error gives `"Scene validation failed: ..."`.
- `validate` requires explicit input (`--scene-file` or `--scene-json`) and exits with `"No scene input provided."` if neither is supplied.

On the API (`POST /render`), FastAPI and Pydantic reject an invalid payload with a 422 status and a validation error body. An object with no `type`, or an unknown one, is among them.
