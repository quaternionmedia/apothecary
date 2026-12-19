# The cabinet

A part's cabinet holds a **drawer** for each piece made of the part, a print or a cut.
What is said of the piece afterwards is **filed** in its drawer. The cabinet is
`apothecary/cabinet.py`. `/cabinet` reads and files, `apothecary cabinet` reads it from
the shell, and the page's **Feedback** window shows it.

## A drawer

A drawer opens when a job begins on a kept file whose slice or cut names a part (a
listener on `apothecary.jobs`). The job's end says there how it ended.

- A kept slice or toolpath that no job here ran, printed from a card or cut before,
  gets its drawer when something is first filed of it.
- A piece filed by its file goes into the newest drawer of that file.
- The same file printed again is another piece, with another drawer.
- A piece made from a picture belongs to no part, and has no drawer.

Drawers are kept in the state folder's `cabinet/<part>/`, a JSON file per drawer
(`part/cabinet/1`), written whole under a lock.

| Field | What it holds |
|---|---|
| `id` | The moment it was opened, to the millisecond (`apothecary/stamped.py`) |
| `part` | The part's name |
| `made` | `print` or `cut` |
| `file` | The kept file's name and id, and its sha256 as the job recorded it |
| `variant`, `params`, `draft` | The variant drawn, its parameters, the sha256 of the SCAD draft it was rendered from |
| `stl_sha256` | The sha256 of the STL sliced (every slice record carries it) |
| `machine` | The printer or router: its name, site, node, port, and a printer's part |
| `filament`, `process` | The profiles a print used |
| `slice`, `cut` | The slice's record or the cut's, whole, so the piece can be measured from its drawer after its file is forgotten |
| `job` | The job that made it: its id, how it ended and why, and when. A print cancelled or failed also says where it stopped (`stopped`). `levelled` is what its start had the board say of its levelling |
| `filed` | What was said of the piece, in order |

### Filings

A **filing** is what calipers read (`measured`), what is seen by eye (`look`), or a
note. A printed piece's reading is its printer's next turn of its tuning
([print-tuning.md](print-tuning.md)), and its look is the next look. A cut piece's
reading is its router's tool allowance ([cam.md](cam.md)).

Each filing names what it made (`turn-3`, `look-2`, `tool_allowance`), and says when
that was undone. The tuning and the allowance stay their machine's.

A **measured** filing also keeps each dimension read, checked against its design
(`checked`): its name, the size it was designed at, the mean of what was read, the
deviation, the tolerance it was checked with, and whose tolerance that is.

A printed piece that the printer's last turn already reads is read again as a check
alone. The reading is filed, makes no turn, and says which turn reads the piece. Undo
turn, then Keep, reads it into a turn.

## A print that stopped

A print cancelled or failed says where it stopped (`cabinet.stopped_at`): the layer its
last line sent was in, out of its file's layers, and that layer's height. Lines are
counted as a print sends them, and layers by OrcaSlicer's `;LAYER_CHANGE`. The place is
worked out from the kept file when the job ends. For a drawer kept before, it is worked
out when the drawer is read, while its job and file are kept.

The print's end opens the drawer in Part › Feedback, as a finished print's does. A
fault seen on the piece and placed nowhere is filed on that layer.

A job that did not finish also keeps the lines sent of its file's (`sent`, `total`). A
cut's file marks no layers, so a cut that stopped is told by them: *after 120 of 480
lines*.

**Try again.** **Probe first**, **Brim** and **Raft** (Part › View › Feedback › Try
again) each slice the piece again for the printer that made it, in its Print window,
with the levelling or the adhesion chosen there ([docs/slicer.md](slicer.md)). None of
them presses ▶ Print. A try is greyed, and says why, in two cases:

- The part declares against it. Brim is greyed on a part that declares no brim
  (`bed_shims`, whose slots a brim fills).
- The piece was made with it already, so the try would slice it again as it was. That
  is Probe first on a piece that probed first (`bed_shims` declares it), Brim on a
  piece with a 5 mm brim, and Raft on a piece on a raft of 3 layers.

**The made row.** A drawer's **made** row says how the piece was made. It gives
its values, which are a variant's, those drawn, or the part's own. For a print it also
gives:

- how its start levelled: probe first, the stored mesh, or home only
- the printer's first-layer offset where it was not 0 (*the nozzle 0.05 mm lower*)
- its skirt, brim and raft
- what the board said of its levelling as the print began (`job.levelled`): levelling
  on or off, the probe's offset, the mesh's range, and where the probe said the grid
  lies. `job.levelled` keeps the mesh too, as a bed reading keeps one.

A start that probes, or turns the stored mesh on, has the board say them (`M420 S1 V`,
`M851`). The print keeps the board's answers from before its first layer
(`devices.levelled_by`). The drawer's answer also carries what the part declares of its
print (`declared`, only what it set).

The tries, their tips and the made row say a levelling and an adhesion in the Print
window's words, from one module (`apothecary/static/first_layer.js`): *probe first: G29
once the bed is hot*.

## Dimensions

A piece's **dimensions** are what calipers read of it. Each is given as designed, with
its newest reading in its drawer (`cabinet.dimensions`).

| The piece | Its dimensions | `frame` |
|---|---|---|
| a print whose slice's plan names features | those features, each with the line the jaws close on, in the part's own frame | `part` |
| a print of a part that names none | the box it sliced: x and y across at the base, and its height | `box` |
| a cut | the sizes its toolpath names, with no line | `none` |

A reading in a filing that was undone is no dimension's newest. A print's answer also
says the box it sliced (`size`), the way up it prints. The world compares that with the
part as it draws it. Part › Feedback's rows and the marks of the world's Measure layer
([viewer.md](viewer.md#measure)) both read the dimensions from the one route.

**The tolerance** a reading is checked with is the first of these that exists:

| Whose | When |
|---|---|
| `part` | The part's print settings declare one (`PrintSettings.tolerance`). A slice records it as the setting `tolerance`, declared. It is what the part's design allows, so what a piece of it must hold |
| `printer` | The printer's slicer profile holds one under `measured`, `tolerance`, in mm. It is what that printer holds, as its bench measured it |
| `default` | `PrintSettings`' own, 0.2 mm, said as a default. A cut piece's is always the default |

printer_1's profile holds none.

## The routes

| Route | |
|---|---|
| `GET /cabinet` | The parts with a drawer. `?job=` gives the drawer that job's piece is in |
| `GET /cabinet/{part}` | Its drawers, the newest first, each with its `line` and without its record |
| `GET /cabinet/{part}/variants` | Its drawers by the saved variant each piece was made of (`variants`, by name) and those of none (`unsaved`). Each piece says `how` |
| `GET /cabinet/{part}/drawers/{id}` | One drawer whole, with its machine's `tuning` (a printer's, for the filament and process the piece used) or `allowance` (a router's), its `dimensions`, and what its part declares of its print (`declared`) |
| `GET /cabinet/{part}/drawers/{id}/between` | The piece against the one made before it on its machine, or the drawer `?before=` names: `part/between/1` ([below](#a-piece-against-the-one-before-it)) |
| `GET /cabinet/{part}/dimensions` | A piece's dimensions and its tolerance. `?drawer=` gives that drawer's. `?file=` gives the newest drawer of that kept file, or the file's as designed where none holds it. With neither, it gives the part's newest drawer, else its newest kept file |
| `POST /cabinet/{part}/drawers` | `{file_id}`: the drawer of a kept slice or cut of the part, opened if need be |
| `POST /cabinet/{part}/drawers/{id}/measured` | `{readings}`: a print's features in mm (repeats as a list), or a cut's sizes (null where not measured). Each is checked against its design. `turn` is null for a check alone |
| `POST /cabinet/{part}/drawers/{id}/seen` | `{seen, where, note}`: a print's faults, 0 none to 3 bad |
| `POST /cabinet/{part}/drawers/{id}/note` | `{note}` |
| `POST /cabinet/{part}/drawers/{id}/tune/apply`, `/tune/undo` | Take turn, Undo turn, for the printer that made the piece |

A filing answers with the drawer whole and says what it made (`said`). What cannot be
filed is a 422 saying why, and nothing is kept. The slicer's
`POST /slicer/slices/{id}/measured` and `/seen` and the cam's
`POST /cam/cuts/{id}/measured` file into the piece's drawer too, and say which.

## A piece against the one before it

A part is made, looked at, changed and made again. What the change was is spread over
the two slices, the two kept files, the two jobs, the meshes their starts probed and the
machine's tuning. `apothecary/between.py` reads them together, for a piece and the piece
made before it the same way on the same machine, or a drawer named:

| | |
|---|---|
| The pieces | Each one's line, how it ended, where it stopped, and what is filed about it |
| The settings | Each setting whose value differs, with where each value came from. A cut's are its record's fields |
| The files | The two kept files with their comments left out: the same, or how many commands differ and what differs by kind: temperatures, the fan, the start's other lines, layers, the first layer's feed rates, the first layer's plastic, all the plastic |
| The stages | How long each stage of each job took, from the jobs as they are kept |
| Held hot | What a start's order holds hot while it waits: the nozzle set past standby before the bed's wait or the probe, with the seconds those stages took |
| Temperatures | Where the job kept them: how cold the bed began against the piece before and what its wait ended at, what the nozzle read through the start's waits, and what the bed read through the first layer against what was set |
| The mesh | Each start's probed range, its middle, and how far the point that moved most moved |
| The tuning | What a turn or a look applied between the two slices, and a change proposed and not taken when the later piece was sliced |
| Findings | Each a sentence with what it rests on: the files, the settings, the jobs, the tuning or the drawers |
| Not kept | What cannot be said, as nothing records it: how long each layer took, the room, the spool, and the temperatures of a job that ran before jobs kept them |

The findings a person can act on lead: a change proposed and not taken, no first-layer
offset kept, nothing filed about the piece. Two files that hold the same commands in
another order say so by the lines where they first part, as a start whose nozzle heat
moved after its probe does.

It says what is so of the two pieces. It does not say which is better: nothing is
known of a piece until a look or a reading is filed about it, and a piece with nothing
filed says so. Two files that are the same say that no slice's change is between the
pieces, so a difference is the machine's, the material's or the room's.

Nothing is stored. It is computed when asked for, from the drawers, the kept files, the
jobs and the tuning's document. A piece whose file is no longer kept is compared by the
rest. `apothecary cabinet PART DRAWER --against` says it at the command line, and
`--against OTHER` against a drawer named.
[Walkthrough page 63](../walkthrough/63-a-piece-against-the-one-before.md) runs the
files' part of it.

## In the page

**Feedback** is a window of the Part, beside Parameters, Variants, History and
Readiness (`widgets/feedback.js`). It opens in three ways:

- From the ring of a part's piece, choose **Part › View › Feedback**. The other cells
  there are the window's acts: Measure, Note, Take turn, Undo turn, and Try again's
  Probe first, Brim and Raft.
- It opens by itself when a print or a cut ends, on the drawer of the piece made.
  Site's Jobs opens a job's Machine and, where the job made a part's piece, its drawer
  beside it.
- Choose ⊞ Windows › Feedback to open it on the selected piece's part. With nothing
  selected it lists every part's pieces, a group each, and one is chosen from there.

**The piece drop-down** lists the part's pieces first, then every other part's, a group
each. The part's pieces are its drawers, the newest first, then each kept slice or
toolpath of it that no drawer holds yet. Such a file says it was not printed or cut
from here, and stands for a piece made from it elsewhere. Choosing a piece of another
part shows that part's cabinet, which is how a part standing in no site is reached.

Under the piece chosen are **made**, **stopped** for a print that stopped
([above](#a-print-that-stopped)), **measured**, **seen** (each fault, none to bad) and
**note**. For a print, **measured** has a row for each dimension: its designed size, a
field, and its newest reading with how far it is from the design, within its tolerance
or outside it. The tolerance and whose it is are said after the rows. For a cut it is
one field of the cut's sizes. With Measure shown, clicking a dimension on the part in
the world marks its row and gives it the caret.

**before** sets the piece chosen against the one made before it
([above](#a-piece-against-the-one-before-it)): each finding a line, with what it rests
on after it, then what is not kept. It is asked for again when something is filed, so a
piece with nothing filed stops saying so once a look or a reading is kept.

**Keep** files whichever of measured, seen and note is typed or chosen, each as its own
filing: a turn, a look, a note. Enter in any of their fields keeps too. Take turn and
Undo turn are beside Keep. The status line names the next step after each: Take turn
once a turn or a look is filed, and a Slice in the printer's Print window once a turn
is taken.

**New variant**, beside them, keeps what is typed first, then copies the saved variant
the part is drawn as under the next free name (`ONE` to `ONE-2`), which the next Save
keeps to, and takes a journey back to its stage that composes the part (*Cut a part, a
badge* › Compose). With no saved variant drawn it says to save one first
(Part › View › Feedback › New variant).

Below are the tuning's history and what the drawer holds. An undone filing is struck
through, and a measured filing's checks are under it. Machine › Print and Cut print and
cut. They measure nothing.

**Variants** lists the pieces made of each saved variant, folded under its row, and the
pieces made of none in their own fold. Choosing a piece there opens its drawer in
Feedback.

A piece is a saved variant's when it is:

- `saved`: rendered from the variant's text as it is now
- `earlier`: rendered from one of the variant's saves before. An earlier save counts
  only for a piece whose draft is no variant's text now
- `values`: made with the values the variant's text sets now, by the part's numbers
  applied or an overlay's

A piece made of none is `own` (the part's own text), `draft` (an edit never saved),
`values` (numbers never saved), or `deleted` (of variants now in the trash).

Each piece is sorted by itself, whatever else was made. A piece is listed under each
variant it is one of, so a duplicate's pieces are its original's.

## The command line

```bash
uv run apothecary cabinet                     # the parts with a drawer
uv run apothecary cabinet footpedal           # its drawers, the newest first
uv run apothecary cabinet footpedal DRAWER    # one drawer: what made it, each filing and its checks
```
