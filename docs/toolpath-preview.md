# The toolpath preview

The preview draws where a file's tool goes, in what order, and what each move does. It
is drawn in the world, on the file's machine, before anything is sent. One core serves
a print and a cut. [Walkthrough page 21](../walkthrough/21-a-toolpath-previewed.md)
runs it. [docs/cam.md](cam.md) is what writes a router's file, and
[docs/slicer.md](slicer.md) a printer's.

## The core and its two instantiations

`apothecary/preview` is three modules, and only the last knows a machine exists.

| Module | What it does |
|---|---|
| `moves.py` | The modal interpreter: where the tool is, through absolute and relative moves (`G90`, `G91`), absolute and relative extrusion (`M82`, `M83`), `G92`, inches (`G20`), a motion word carried over, words with no space (`G1X10`) and arcs (`G2`, `G3`, as chords). |
| `core.py` | A file as one shape: every piece of travel in order, its kind, the groups the slider steps through, and what the moves add up to by kind. The same for every machine. |
| `process.py` | What a move means. A `Process` is a machine's kinds of move, how they group, what a pause's words mean and how fast a rapid goes. |

The instantiations:

| | `ADDITIVE`, on a printer | `SUBTRACTIVE`, on a router |
|---|---|---|
| A move is | `extrude` if it pushes filament, else `travel` | `rapid` (`G0`), `plunge` (a feed straight down), else `cut` |
| Moves group into | layers, by the slicer's marks (`;LAYER_CHANGE`, `;LAYER:n`), else each higher Z that lays material | passes, by the toolpath's own names (`(op i/n pass p/m: ...)`), else each new depth a CAM post's file plunges to |
| A pause's `P` is | milliseconds | seconds |
| A rapid goes at | the file's feed | the machine's rapid |

A new way of making something is one more `Process`, registered by the kind of machine
that works that way (`BY_MACHINE`, which `tests/test_preview.py` holds to
`apothecary/jobs.py`'s kinds). Nothing else changes.

What the file cannot place is not drawn. Homing (`G28`, `$H`), a probe (`G38.x`) and a
move in machine coordinates (`G53`) end where the file does not say.

## Who else reads through it

The core also says what a file does elsewhere:

- The slicer's bounds (`slicer.service.gcode_bounds`, on a slice's record) are the
  core's reach of a printer's extruding moves.
- A job names its operation by the same comment grammar, and counts lines the same way.
  `moves.split_comments` is held to `gcode.strip_gcode` on every line of both kinds of
  file.
- The toolpath's writer counts its lengths and time as it writes. The interpreter reads
  them back from the text and must agree (`tests/test_preview.py`).

## A long file

The page is given `core.MAX_SEGMENTS` segments at most. In a longer file, consecutive
short moves of one kind in one group are drawn as one, to within a distance that
doubles until the file fits. The preview says the distance. The totals are read before
that, so the lengths, bounds and time are always the file's own.

## A file that turns the rotary

A router's file may turn its rotary, A, in degrees ([docs/cnc.md](cnc.md#the-rotary-axis)).
The interpreter keeps A as it keeps X, Y and Z, absolute or relative, set by `G92`, and
never scaled by inches; each move carries where A stood at its start and its end
(`Move.turn`). What a move is, the pass it is in, where it reaches and the moves it adds
up to are read from the file's own coordinates, as the controller counts them. Its time
counts degrees as millimetres, as Grbl's planner does.

It is drawn wrapped (`core.drawn`): each point is turned back by the A it is cut at, about
the X axis through the file's Y 0, Z 0, which is where the rotary's work zero stands when
it is set on the tailstock centre's point. So the path is drawn on the stock as the stock
stands at A 0, and a move that turns is drawn as chords of five degrees at most. A cut at
Z 9 turning once round is a circle of radius 9 round the rotary's axis. A file that turns
nothing is drawn as before.

## The route

`GET /firmware/printers/prints/{file_id}/preview?machine=printer|router` answers a kept
file's preview as that kind of machine would run it: `points` (six per segment),
`kind_of`, `groups`, `bounds`, `length_mm`, `time_s`, `lines`. A kept file does not
change, so the last few answers are kept. The route answers 404 for no such file and
422 for a machine with no process.

## In the page

The Print and Cut card has one slider, `preview`, once a file is chosen
([walkthrough page 24](../walkthrough/24-a-cut-from-the-card.md) pictures it on the
router). The ring's Control › Print or Cut › Preview turns it on and off. At the left
the slider is off, and nothing has been asked of the server. Moved off the left, it
draws the chosen file's path in the world on its machine, through each layer or pass,
with all of it at the right. A toolpath that Toolpath writes is drawn as it is kept,
all of it, with the slider at the right.

Moves that make the part are drawn in the page's green, amber and red, and a move
through the air in a dimmer blue. The card says each kind's length in the colour it is
drawn in. The path follows the file chosen, and goes when the Machine closes.

A piece of the site that stands in a machine's working volume stands on that machine:
the coupon on the router's table, the shims on the printer's bed. The garage
stands each where its own file's path is drawn: the coupon with its stock's corner at the
working area's, and the shims at the middle of the bed, where the slicer lays a part. A
router that is planned, with no board to say where its work zero is, draws a file's path
with its z 0 at the top of the piece the file was made from.

A piece standing on a machine rides its bed. A bed that carries Y is drawn where the tool's Y puts
it, or at the part's own axes while no position is known, and the path and the marks
ride it. A piece standing on that bed is drawn the same distance along Y, so it stays
where it lies on the bed. Its place in the site does not change.

While a path is drawn, one piece standing on the machine can be the path's own: the part the file
was made from, with most of what the path makes lying over it. It is drawn see-through
with the path in it. A file chosen from the disk names no part, so place alone decides
for it. Any other piece standing on the machine is not drawn, whether or not it is selected, because
the path is what the machine is about to make and the piece would be a second part in the
same place. That holds for the file's own part standing somewhere else on the bed, as it
does when a router's work zero is set away from the piece, or a slice is laid on a plate
of another size. The piece is drawn again once the path goes, as it does with the preview
slider at off. The machine's own pieces stay.

**Where the path stands.** A printer's file is in the bed's coordinates, so it stands
at the bed. A router's counts from its work zero, so it stands where the controller's
last poll says that is (`machine_marks.fileOrigin`), and moves when the zero does.

Where the zero is in the working volume turns on which way each axis homes. The AnoleX
homes X to its minimum, and Y and Z to their maximum. The poll says so once the
controller's settings (`$$`) have been read, and the machine's frame says so too
(`homing`). Until either has said, the path is not drawn. The card says so in place of
the lengths, and the Machine view says why on the status line, as it does for a machine
with no volume. In `apothecary serve --simulated` the router's work zero is seeded at
the coupon's stock, so the coupon's toolpath is drawn on the coupon.

**Machine view.** ⚙ View › Machine view, and the ring's Panels › Windows › Machine
view, land on the preview. They open the Machine of the machine chosen, or else
stepped into, when none is open, and lay out its windows. The file its card has chosen
is drawn, all of it, and the world is framed on the path. A slider left part way stays
there. With no file of that machine's kept, the status line says how one comes to be:
Slice or Toolpath of a part chosen under makes, or Choose File.

**Whose file.** Each kept file is kept for a printer or for a router. A card chooses
the newest of its own kind. Where every file kept is the other kind's, the card chooses
none.
Its list opens on *none kept for a router* (or *a printer*), and the status line says
whose the files are. One stays chosen only once it is chosen there by hand. The Machine
view draws the other kind's only where its preview was turned on by hand.

## Not built

- Following a running job along the path. A job's lines sent map to a segment
  (`Group.sent` says where each group starts), and the card does not use it yet.
- A check that the path fits the machine's travel, which waits on the bench: `governance/qm/project/todo.md`.
- Tool width. A cut is drawn as the tool's centre, a line, not the material it takes.
