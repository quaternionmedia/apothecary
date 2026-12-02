# Pictures, cameras and pieces

A picture becomes named, placed pieces you can build: it is pinned at a place
in a site as a **view**, a finder finds the flat shapes in it, and a shape is
made into a **piece** standing where it was seen. A **camera** is a part of the
site that takes the picture. [Walkthrough 03](../walkthrough/03-a-picture-to-a-print.md)
goes round the loop from a camera's picture to a print, and
[walkthrough 01](../walkthrough/01-photographs-into-pieces.md) takes photographs
into pieces; the ring's cells named here are [the viewer's](viewer.md#the-ring).

## Where pictures live

Pictures are read from one folder, the picture root: `APOTHECARY_PICTURE_ROOT`,
or else the folder `apothecary serve` was started in. It is never the whole
machine, a home folder or anything above one, or the state folder: a server
started anywhere else refuses to read pictures, saying why. Nothing outside it
is listed or read by the server.

The browser fills two folders under it: a camera's frames are kept in
`captures/`, and the pictures a person adds from the browser in `uploads/`.
Each is checked to be a picture by its first bytes, not its name. Those are the
*kept* pictures: a page may forget them. The folder's own pictures are never
deleted from a page.

The Pictures tab, below Site and Selected, lists every picture under the root, the folder's
and the kept ones, newest first. A row chosen there is what the ring's
Picture › Folder pins.

## Cameras

A camera is a root structure of a site, `camera_1`, `camera_2` and so on,
drawn as the library's webcam (`parts/cameras/webcam`) standing where it is put
(`apothecary/vision/cameras.py`).

- **Camera › Add here**, on a host's ring, stands one above the host, looking
  straight down, and selects it; added where one already stands, it stands a
  step beside it, clear of it, the next few filling the place's top in rows; with
  no room left over it, it stands outside, and the line says it is not one of the
  place's cameras. A camera can also be dropped from the library.
- **Device** on the camera's ring chooses which of this browser's cameras it
  is; **Allow** asks the browser once. One device is one camera: choosing it
  for one takes it off any other. A device is one browser's, as a board is one
  machine's.
- **Its lens** starts at a typical webcam's field of view. The first width a
  person types for one of its pictures teaches it the real one, and its other
  pictures no person sized follow.
- **Its aim**: the turn ring and the tilt arc in the world, or Part › Edit for
  its numbers. Reset stands an added camera back where it was added; only
  Remove (chosen twice) takes it away.
- **Live** shows its video in the world, and **Still** stops it; its pyramid
  is drawn while it is selected or live.

A camera's record -- its pose, its lens, its device by the id and label the
browser gave it -- is kept in the state folder, the person's alone. Nothing
about the device goes into the site.

## Views

**Take picture** -- on the camera's ring, in Selected, or `P` with a camera
selected -- keeps a frame and pins it as a view where the camera looks: the
first upward-facing surface its centre ray meets, a host's top or the floor. A
picture of a wall or the sky lands nowhere: it is kept, and nothing is made
from it.

A view is a picture lying on a *place*: a host -- a root structure with a
footprint that is neither a made piece nor a camera -- or the site's floor
(the canvas ring's Pictures › Floor). A view is data attached to the place,
not a node of the tree, so SCAD, STL, validation and jobs never see it.

On a host's ring, **Picture** holds:

| Cell | Does |
|---|---|
| Add | Pins a picture from disk |
| Folder | Pins one already under the picture root: the newest, each a cell, and the one chosen in Pictures |
| Views | Each view at this place, drawn |
| Find shapes | Runs a finder on the view drawn; the other finders are offered where one can read the picture |
| Make | Stands a shape up as a piece; Make all makes every shape found that is not made yet |
| Size | Puts the cursor in Selected's width box: how wide the picture is, or one shape's side |
| Unpin | Takes the view off its place; the picture stays |
| Forget | Forgets a kept picture (chosen twice) |

Pinning finds nothing: Find shapes is a step of its own, and its finder is one of
[the finders](#finders). A view a camera took
keeps where the camera stood and how it was aimed at that moment, so moving
the camera after does not move it, and its picture lands through a pinhole. A
view no camera took is flat on its place, a width across. Pinned at a
structure, it is laid where the widest picture of its shape fits clear of what
rests on the structure's top -- on the garage's bench, between printer_1 and the
boards -- and stays there; made pieces and cameras are not counted, so a second
picture of a place lies where the first did. An unsized view has no mapping,
and nothing is made from it; it is drawn as wide as fits there. A picture
dropped on a structure, or pasted, is pinned there; on empty canvas, at the
floor.

A picture is drawn seen through at half, and hatched: an overlay on what it was
taken of, not a part. Once it has a width, a shape whose footprint lies over
something resting on the structure is flagged: its area filled in warning red,
and the place's badge, Find shapes and Size name what it lies over. Make still
makes it, and the layout check then names the piece.

## Finders

A finder reads a picture and reports flat shapes, each with its family, where it is
as fractions of the picture, how sure the finder is and which finder it was. Find
shapes is one press where one finder can read the picture, and a cell for each
where several can: `stated` where a description lies beside it, `outline` where it
holds a drawing, a closed stroke at least; `apothecary photo find --finder` takes one by name.

| Finder | Reads | For |
|---|---|---|
| `plain` | Light split from dark once for the picture, touching dark pixels gathered into blobs, a blob's family from how much of its tightest box it fills | A thing lying on a plain surface, or a shape filled in |
| `outline` | Strokes darker than the whiteboard near them; each closed stroke lying on the whiteboard is the shape of what it encloses, as wide as the stroke's middle | A drawing in marker on a whiteboard ([walkthrough 28](../walkthrough/28-a-whiteboard-to-a-model.md)) |
| `stated` | A description a person wrote beside the picture, `name.shapes.json` | A picture whose shapes somebody knows |

To `outline` the whiteboard is the ground, whatever runs round the picture's edge,
and never a shape. A shadow or a glare across it moves no stroke, and a smear is not
one. It reads the shapes of [a diagram's marks](#a-whiteboards-marks) alone: a
stroke left open, a dimension line, an arrow and writing are not shapes; a mark
filled in is the shape it covers. A closed stroke of a diagram drawn inside a
shape is a cut through it: the shape carries it (`cuts`), and the piece made of
the shape has it taken out where it was drawn, round for a circle and
square-cornered of its two sides for anything else. What is drawn inside a cut
is not read. A made piece's Selected lists each cut beside its sides: its family, its
size, and where it lies from the piece's middle. A cut keeps its place and size
as drawn when a person changes the piece's sides in Part › Edit. A gap
in a stroke a few pixels of the working picture wide is closed, a wider one leaves
the stroke open. `apothecary photo check --finder` measures a finder on drawn
pictures whose answers are known, filled in and in outline.

## A whiteboard's marks

Before a whiteboard's strokes are read as shapes they are gathered into marks and
sorted (`apothecary/vision/marks.py`). A mark is the strokes that belong together:
a closed stroke, a line, or small strokes in a row, which is how writing lies.

| Kind | Is | Becomes |
|---|---|---|
| `diagram` | A closed stroke the size of a shape, a small closed stroke alone inside one, a mark filled in, a long straight line | A shape where it closes or is filled, or a cut through the shape it lies in |
| `writing` | Small strokes in a row, or one stroke of letters run together | Nothing yet; it is never a shape |
| `unsure` | What the sorter cannot place: a small closed stroke alone, a large open one | Nothing, until a person says |
| `nothing` | A person's word alone: a smear, a magnet, a reflection | Nothing |

Each mark says why it is what it is, how sure the sorter is, the mark it lies
inside where it lies inside a closed stroke, and its colour, which is read and
kept and decides nothing. *Unsure* is an answer.

`apothecary photo marks PICTURE` lists them. `--say m3=writing` is a person's word
on one: it wins, says who decided, and is kept as an example -- where the mark is,
its features, what the sorter said, what the person said -- in the file `--answers`
names, or beside the picture as `NAME.marks.json`. A reading of a picture takes the
words that lie beside it, so the finder's shapes follow them.

`apothecary photo fit FILE...` reads examples and fits the sorter's thresholds to
them, moving as few as it can. It prints the table, or writes it where `--out`
names, and refuses a fit that sorts the drawn whiteboards worse than the table in
use. The sorter reads the table `APOTHECARY_MARKS_TABLE` names, so a fit is used
only where a person points to it, and the same picture gives the same answer.
`apothecary photo check --finder outline` scores the sorting on drawn whiteboards
with writing beside their shapes.

### The Marks window

[Walkthrough 37](../walkthrough/37-marks-worn-in-the-world.md) goes through it, written by
the browser test that does it.

In the page, ⊞ Windows › Marks (Panels › Pictures › Marks on the ring) lists the
marks of a picture pinned in the site, the one drawn at the selected place first.
Each mark has its colour, a drop-down of what it is, and why; choosing in the
drop-down is a person's word. A view the outline finder searched is read again
with it, so the shapes on the picture where it lies follow at once. A mark's
number chooses it, and the ring's cells under Marks -- Diagram, Writing, Unsure,
Nothing -- then say what the chosen mark is. Under the marks are the notes: each
with what it is about and a box for what it says, typed and said with Enter, and
the size it states for its line where it states one.

What the window reads of a picture's marks is worn over the picture where it lies
in the world, a heads-up layer on it: each mark's box in its kind's colour -- a
diagram's blue, writing violet, an unsure mark amber and dashed, a mark said to be
nothing not drawn -- and each note a ✎ badge where it is written, its card saying
its words, or that they are still to be typed. A note's ✎ pressed opens Marks with
its box in front.

The words given in the page are kept with the views, in the server's memory, and
go when it stops (`GET /sites/{site}/views/{view}/marks`, `PUT .../marks/{mark}`,
`PUT .../notes/{mark}`).

## A whiteboard's notes

A note is a mark sorted as writing, kept with what it is about: the mark it lies
inside, or the nearest diagram's mark within reach (`apothecary/vision/notes.py`).
Apothecary reads no handwriting. `apothecary photo notes PICTURE` lists the
notes, and `--say m5="120 mm"` is a person typing what one says, kept with their
words on the marks.

A note that begins with a size -- a number and `mm`, `cm`, `m`, `in` or `"` --
and lies beside a line states that line's length. The command then says how wide
the whole picture is if so, and the `photo build --width-mm` that takes it;
nothing is sized until a person runs it.

The way out is two flags (`apothecary/finders/words.py`), each over loopback and
each saying so when what it reaches is not there:

| Flag | Sends | To |
|---|---|---|
| `--send` | The whiteboard's words in reading order, a line a note, as one transcript | looksatwords on this machine, at `APOTHECARY_LOOKSATWORDS` or its own port (`LOOKSATWORDS` in `apothecary/finders/words.py`), which says what the words are about |
| `--ask --among WORD...` | The region of each note nobody has typed | qmcp ([the models checklist](models-checklist.md)), which says which of the given words it holds; its answer is kept beside a person's words and never over them |

qmcp's vision contract answers a label among words it is given, so a note is not
read freely: the words it may be are named.

## A whiteboard squared

A photograph taken from one side shows a whiteboard leaning.
`apothecary photo square PHOTOGRAPH --out PICTURE` finds its four corners, from
the outline of the surface its strokes lie on, and redraws the photograph as the
whiteboard seen square on (`apothecary/vision/whiteboard.py`). The squared
picture is as wide as the whiteboard, so the whiteboard's own width, given to
`photo build --width-mm`, sizes everything drawn on it, and `photo marks` and
`photo find` read it as any picture.

`--size-mm 1200x900` gives the whiteboard's proportions; without it they are read
from its sides in the photograph, which a far side shortens. `--corner
top-left=0.08,0.11` is a person's word on one corner, as fractions of the
photograph: it wins, and is kept beside the photograph as `NAME.corners.json`
with where the finder put the corners. A whiteboard that fills the photograph has
the photograph's corners, and says so; a photograph whose lightest surface is
under a sixth of it is refused.

### Pinned at a whiteboard

[Walkthrough 38](../walkthrough/38-a-whiteboard-s-corners.md) nudges a corner, written by the
browser test that does it.

A photograph pinned at a whiteboard of the site -- a structure that is the part
`whiteboard`, as the garage's on its south wall -- is squared to it as it is
pinned: its corners are found, the photograph redrawn square on, and kept under the
picture root in `squared/`, a folder Pictures does not list. The view's picture is
the squared one; it is as wide as the whiteboard's writing surface, with no width
typed, and lies flat on the floor in front of the whiteboard, its top towards the
wall, a step out from it. Its shapes are made there, on the floor, at full size. A
photograph with nothing light enough in it to be a whiteboard is refused.

The Marks window shows such a photograph under Corners, the whiteboard's four
corners as handles on it. A handle dragged, or nudged with the arrow keys and set
with Enter, is a person's word: the photograph is squared again with it and, where
the outline finder had searched it, searched again (`GET` and
`PUT /sites/{site}/views/{view}/corners`). Corners are fixed once a piece is made
from the picture; dropping the pieces frees them.

Above the corners, under When, is the whiteboard's history: every photograph,
word given and piece made a tick on one strip, and a slider that scrubs it. A moment
scrubbed to is the whiteboard as it stood then -- its photograph drawn in the world
in front of the whiteboard, and its marks and notes listed with the words given by
then. Under the slider, what changed since the photograph before, a row each, with
Take on every row that changes a piece or carries a note's words. Place places the
moment at the place selected in the world. On the ring, Panels › Pictures › Marks ›
Earlier and Later step the slider to the event before or after, and Place is Place.

## A whiteboard photographed again

`apothecary photo again BEFORE AFTER` reads two pictures of one whiteboard, each
squared to it, and lists what the later proposes of the earlier's shapes
(`apothecary/vision/again.py`): one that moved, one that changed size or gained
or lost a cut, one that is new, one that is gone. A shape that matches and has not
changed has no row. Each row says by how much.

Nothing changes until a row is taken: `--take 2` takes one, and what is built,
with `--width-mm`, is the earlier picture's shapes with the rows taken. A shape
whose sides a person stated is not proposed over when the drawing resizes it: its
row says the two disagree, and cannot be taken. `--answers FILE` keeps the rows
and which were taken.

## A whiteboard's history

Every photograph pinned at a whiteboard, every word a person gives on one of its
marks or notes, every piece made from one, and every such piece dropped, is an event
on one timeline, kept in
the server's memory with the views (`apothecary/vision/history.py`,
`apothecary/routes/whiteboards.py`). A moment of it is the whiteboard as it stood
then: the newest photograph pinned by then, with the words given by then.

| Route | Is |
|---|---|
| `GET /sites/{site}/whiteboards` | The site's whiteboards, each with how many photographs it holds |
| `GET /sites/{site}/whiteboards/{whiteboard}/timeline?at=` | Every event, oldest first, and the photograph the whiteboard stood as at `at` |
| `GET /sites/{site}/views/{view}/marks?as_of=` | A photograph's marks and notes with the words given up to `as_of` |
| `GET /sites/{site}/views/{later}/again?since={earlier}` | What a later photograph proposes of an earlier's shapes and notes |
| `POST /sites/{site}/views/{later}/again` `{since, take}` | The rows named taken, and nothing else |
| `POST /sites/{site}/views/{view}/place` `{host, as_of}` | A moment placed elsewhere |

Between two photographs of one whiteboard, each row says what changed and by how
much, and whether taking it changes anything. A moved or resized shape's row
rebuilds the piece made from it out of the later shape, keeping a word a person
gave; a new shape's row makes it; a gone shape's row drops its piece; a row of a
shape nothing was made from changes nothing and cannot be taken. A note whose
writing is the same carries its words when taken; writing rewritten where a note
was, rubbed out, or new, asks for its words and is not taken.

A moment placed elsewhere is its picture pinned at another place -- a structure's
top or the floor, never another whiteboard -- as wide as it was, searched by the
same finder, with the words given up to that moment: a drawing of last Tuesday laid
on the bench beside today's pieces. It is named, wherever it is listed, for the
photograph it was squared from, as a whiteboard's own photograph is.

[Walkthrough 30](../walkthrough/30-a-whiteboard-round-twice-through-the-page.md) goes
round twice through the page, a picture at each step.

## Pieces

A shape made into a piece is a root structure of the same site, standing where
the shape was seen, checked for overlap in every site. What is known about a
piece -- its picture, host, camera, the shape and its extent as made, its word
and why -- is kept outside the site, so it finds its outline after its view is
gone; a shape already made is told by that recorded extent, which Make all
skips.

A piece's ring has **Picture › Word** (what it is made as, from the
vocabulary) and **Drop** (chosen twice); **Part › Edit** adjusts its numbers;
and, with a printer pinned in the site, **Slice** and **Print**
([the slicer](slicer.md)). Its SCAD is read only, and it has no Save. Re-sizing
a view rebuilds every piece made from it whose sides no person stated.

## Taking things back

- **Unpin** never deletes a picture.
- **Forget** on a kept picture unpins its views, every site's, and leaves the
  pieces made from it marked forgotten, each still holding its outline.
- **Purge** (the canvas ring's Pictures › Purge) forgets every kept picture,
  never the folder's own.
- **Rebuild** builds the site again from its factory, and its made pieces go.

Views and made pieces are kept in the server's memory and are gone after a
restart; whether they may be kept in the state folder waits on the draft
record *Personal data stays on the device*, which counts the one machine as
the device, being ratified. Nothing
picture-shaped is stored in the browser, its HTTP cache included.

## From the command line

`apothecary photo` takes a picture's path:

| Command | |
|---|---|
| `photo find` | The flat shapes a finder sees in a picture |
| `photo build` | A picture turned into an arrangement of named pieces |
| `photo words` | The named pieces a found shape can turn into |
| `photo finders` | The shape finders available |
| `photo check` | How well a finder does, on pictures whose answers are known |
| `photo view` | A picture's pieces, in a viewer of its own |
| `photo gather`, `photo gather-check` | Several pictures taken in at once and sorted, and how well the sorting does |

`apothecary photo --help`, and `--help` on each, says the rest.
What the gathering's and the finder's thresholds were measured at is in
[validation/2026-08-28-gathering-thresholds.md](validation/2026-08-28-gathering-thresholds.md).
