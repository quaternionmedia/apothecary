# Pictures, cameras and pieces

A picture becomes named, placed pieces to build. It is pinned at a place in a site as a
**view**, a finder finds the flat shapes in it, and a shape is made into a **piece**
standing where it was seen. A **camera** is a part of the site that takes the picture.

[Walkthrough 03](../walkthrough/03-a-picture-to-a-print.md) goes round the loop from a
camera's picture to a print. [Walkthrough 01](../walkthrough/01-photographs-into-pieces.md)
takes photographs into pieces. The ring's cells named here are [the
viewer's](viewer.md#the-ring).

## Where pictures live

Pictures are read from one folder, the picture root: `APOTHECARY_PICTURE_ROOT`, or else
the folder `apothecary serve` was started in. The server lists and reads nothing outside
it. The root is never the whole machine, a home folder or anything above one, or the
state folder: a server started there refuses to read pictures and says why.

The browser fills two folders under the root. A camera's frames are kept in `captures/`,
and pictures added from the browser in `uploads/`. Each is checked to be a picture by
its first bytes, not its name. Those are the *kept* pictures, which a page may forget.
The folder's own pictures are never deleted from a page.

The **Pictures** window lists every picture under the root, the folder's and the kept
ones, newest first. The row chosen there is what the ring's Picture › Folder pins.

## Cameras

A camera is a root structure of a site, `camera_1`, `camera_2` and so on. It is drawn as
the library's webcam (`parts/cameras/webcam`), standing where it is put
(`apothecary/vision/cameras.py`).

- **Camera › Add here**, on a host's ring, stands a camera above the host, looking
  straight down, and selects it. Where one already stands, the new one stands a step
  beside it, and the next few fill the place's top in rows. With no room left, the
  camera stands outside, and the line says it is not one of the place's cameras. A
  camera can also be dropped from the library.
- **Device**, on the camera's ring, chooses which of this browser's cameras it is.
  **Allow** asks the browser once. One device is one camera: choosing it for one takes
  it off any other. A device is one browser's, as a board is one machine's.
- **Its lens** starts at a typical webcam's field of view. The first width typed for one
  of its pictures teaches it the real one, and its other pictures that nobody sized
  follow.
- **Its aim** is the turn ring and the tilt arc in the world, or Part › Edit for its
  numbers. The ring and the arc stand outside the move arrows' reach. Where one passes
  in front of an arrow on the screen, a press there is the arrow's. Reset stands an added camera back where it was added. Only Remove, chosen
  twice, takes it away.
- **Live** shows its video in the world, and **Still** stops it. Its pyramid's lines are
  drawn while it is selected or live.
- **A picture's cone** is drawn with the picture on its place. The cone runs from the
  spot the picture was taken at to the picture's corners, with see-through sides. The
  picture stands across it, facing that spot, part-way down, so it reads from any side
  as well as lying on its place. The cone is the picture's: it stays where the picture
  was taken when the camera is moved, turned or removed. `GET /sites/{s}/attached`
  gives the spot as the view's `taken.at`, in the site's frame. Live video has a cone
  too, from the camera as it stands.
- **A frame kept with a job** is drawn the same way while the Workspace shows its
  printer, chosen by the Workspace's slider ([working-space.md](working-space.md#the-window)).
- **Four layers** say what of this the world draws, each with a Shown tick in the
  [Layers](viewer.md#layers) window and a ring under View › Layers › World › Pictures:
  Pictures (the laid picture), Picture shapes (the shapes found in it), Picture cones, and
  Live video. Each hides its own and leaves the others, so a cone can stand with its
  picture hidden. Each camera and each place with a picture has a finer row under them,
  so one camera's cone or one place's picture is hidden alone
  ([Finer rows](viewer.md#finer-rows)).

[Walkthrough 60](../walkthrough/60-a-picture-in-its-cone.md) goes through a picture's
cone, its layers and a printer's frames in the world, written by the browser test that
does it.

A camera's record is its pose, its lens, and its device by the id and label the browser
gave it. It is kept in the state folder. Nothing about the device goes into the site.

## Views

**Take picture** keeps a frame and pins it as a view where the camera looks: the first
upward-facing surface its centre ray meets, a host's top or the floor. It is on the
camera's ring and in the camera's Camera window, and is `P` with a camera selected. A picture of a wall or
the sky lands nowhere. It is kept, and nothing is made from it.

A view is a picture lying on a *place*: a host, or the site's floor (the canvas ring's
Pictures › Floor). A host is a root structure with a footprint that is neither a made
piece nor a camera. A view is data attached to the place, not a node of the tree, so
SCAD, STL, validation and jobs never see it.

On a host's ring, **Picture** holds:

| Cell | Does |
|---|---|
| Add | Pins a picture from disk |
| Folder | Pins one already under the picture root: the newest, each a cell, and the one chosen in Pictures |
| Views | Each view at this place, drawn |
| Find shapes | Runs a finder on the view drawn; the other finders are offered where one can read the picture |
| Make | Stands a shape up as a piece; Make all makes every shape found that is not made yet |
| Size | Puts the cursor in the width box of Picture views: how wide the picture is, or one shape's side |
| Unpin | Takes the view off its place; the picture stays |
| Forget | Forgets a kept picture (chosen twice) |

Pinning finds nothing. Find shapes is a separate step, with one of [the
finders](#finders).


- A view a camera took keeps where the camera stood and how it was aimed, so moving the
  camera afterwards does not move the view. Its picture lands through a pinhole.
- A view no camera took is flat on its place, a width across. Pinned at a structure, it
  is laid where the widest picture of its shape fits clear of what rests on the
  structure's top, and stays there. On the garage's bench that is between printer_1 and
  the boards. Made pieces and cameras are not counted, so a second picture of a place
  lies where the first did.
- An unsized view has no mapping, and nothing is made from it. It is drawn as wide as
  fits there.
- A picture dropped on a structure, or pasted, is pinned there. On empty canvas it is
  pinned at the floor.

A picture is drawn seen through at half, and hatched. Once it has a width, a shape whose
footprint lies over something resting on the structure is flagged: the place's badge,
Find shapes and Size name what it lies over. Make still makes it, and the layout check
then names the piece.

## Finders

A finder reads a picture and reports flat shapes. Each shape has its family, where it is
as fractions of the picture, how sure the finder is and which finder it was.

Find shapes is one press where one finder can read the picture, and a cell for each
where several can: `stated` where a description lies beside the picture, `outline` where
the picture holds a drawing, a closed stroke at least. `apothecary photo find --finder`
takes one by name.

| Finder | Reads | For |
|---|---|---|
| `plain` | Light split from dark once for the picture, touching dark pixels gathered into blobs, a blob's family from how much of its tightest box it fills | A thing lying on a plain surface, or a shape filled in |
| `outline` | Strokes darker than the whiteboard near them; each closed stroke lying on the whiteboard is the shape of what it encloses, as wide as the stroke's middle | A drawing in marker on a whiteboard ([walkthrough 28](../walkthrough/28-a-whiteboard-to-a-model.md)) |
| `stated` | A description written beside the picture, `name.shapes.json` | A picture whose shapes somebody knows |

**What `outline` reads.**

- The whiteboard is the ground, whatever runs round the picture's edge, and never a
  shape. A shadow or a glare across it moves no stroke, and a smear is not one.
- It reads the shapes of [a diagram's marks](#a-whiteboards-marks) alone. A stroke left
  open, a dimension line, an arrow and writing are not shapes. A mark filled in is the
  shape it covers.
- A gap in a stroke a few pixels of the working picture wide is closed. A wider one
  leaves the stroke open.

**A cut.** A closed stroke of a diagram drawn inside a shape is a cut through it. The
shape carries it (`cuts`). The piece made of the shape has it taken out where it was
drawn: round for a circle, and square-cornered of its two sides for anything else. What
is drawn inside a cut is not read. A made piece's Selected lists each cut beside its
sides: its family, its size, and where it lies from the piece's middle. A cut keeps its
place and size as drawn when the piece's sides are changed in Part › Edit.

`apothecary photo check --finder` measures a finder on drawn pictures whose answers are
known, filled in and in outline.

## A whiteboard's marks

Before a whiteboard's strokes are read as shapes they are gathered into marks and sorted
(`apothecary/vision/marks.py`). A mark is the strokes that belong together: a closed
stroke, a line, or small strokes in a row, which is how writing lies.

| Kind | Is | Becomes |
|---|---|---|
| `diagram` | A closed stroke the size of a shape, a small closed stroke alone inside one, a mark filled in, a long straight line | A shape where it closes or is filled, or a cut through the shape it lies in |
| `writing` | Small strokes in a row, or one stroke of letters run together | Nothing yet; it is never a shape |
| `unsure` | What the sorter cannot place: a small closed stroke alone, a large open one | Nothing, until a person says |
| `nothing` | A person's word alone: a smear, a magnet, a reflection | Nothing |

Each mark says why it is what it is, how sure the sorter is, the mark it lies inside
where it lies inside a closed stroke, and its colour. The colour is read and kept and
decides nothing. *Unsure* is an answer.

`apothecary photo marks PICTURE` lists the marks. `--say m3=writing` gives a word on
one. The word wins, says who decided, and is kept as an example (where the mark is, its
features, what the sorter said, what the word said) in the file `--answers` names, or
beside the picture as `NAME.marks.json`. A reading of a picture
takes the words that lie beside it, so the finder's shapes follow them.

`apothecary photo fit FILE...` reads examples and fits the sorter's thresholds to them,
moving as few as it can. It prints the table, or writes it where `--out` names. It
refuses a fit that sorts the drawn whiteboards worse than the table in use. The sorter
reads the table `APOTHECARY_MARKS_TABLE` names, so a fit is used only where it is
pointed to, and the same picture gives the same answer. `apothecary photo check --finder
outline` scores the sorting on drawn whiteboards with writing beside their shapes.

### The Marks window

[Walkthrough 37](../walkthrough/37-marks-worn-in-the-world.md) goes through it, written by
the browser test that does it.

The **Marks** window (⊞ Windows › Marks, or Panels › Pictures › Marks on the ring) lists
the marks of a picture pinned in the site, the one drawn at the selected place first.

- **A mark** has its colour, a drop-down of what it is, and why. Choosing in the
  drop-down gives a word on the mark. A view the outline finder searched is read again
  with it, so the shapes on the picture follow at once.
- **A mark's number** chooses it. The ring's cells under Marks (Diagram, Writing, Unsure,
  Nothing) then say what the chosen mark is.
- **The notes** are under the marks. Each has what it is about, a box for what it says
  (type the words and press Enter), and the size it states for its line where it states
  one.

**In the world**, the picture wears what the window reads of its marks:

- Each mark's box is in its kind's colour: a diagram's blue, writing violet, an unsure
  mark amber and dashed. A mark said to be nothing is not drawn.
- Each note is a ✎ badge where it is written. Its card says its words, or that they are
  still to be typed. Click a note's ✎ to open Marks with its box in front.

The words given in the page are kept with the views, in the server's memory, and go when
it stops (`GET /sites/{site}/views/{view}/marks`, `PUT .../marks/{mark}`, `PUT
.../notes/{mark}`).

## A whiteboard's notes

A note is a mark sorted as writing, kept with what it is about: the mark it lies inside,
or the nearest diagram's mark within reach (`apothecary/vision/notes.py`). Apothecary
reads no handwriting. `apothecary photo notes PICTURE` lists the notes. `--say m5="120
mm"` types what one says, and the words are kept with the words on the marks.

A note that begins with a size (a number and `mm`, `cm`, `m`, `in` or `"`) and lies
beside a line states that line's length. The command then says how wide the whole
picture is if so, and the `photo build --width-mm` that takes it. Nothing is sized until
that is run.

The way out is two flags (`apothecary/finders/words.py`). Each goes over loopback, and
each says so when what it reaches is not there:

| Flag | Sends | To |
|---|---|---|
| `--send` | The whiteboard's words in reading order, a line a note, as one transcript | looksatwords on this machine, at `APOTHECARY_LOOKSATWORDS` or its own port (`LOOKSATWORDS` in `apothecary/finders/words.py`), which says what the words are about |
| `--ask --among WORD...` | The region of each note nobody has typed | qmcp ([the models checklist](../governance/qm/project/models-checklist.md)), which says which of the given words it holds; its answer is kept beside a person's words and never over them |

qmcp's vision contract answers a label among words it is given, so a note is not read
freely: the words it may be are named.

## A whiteboard squared

A photograph taken from one side shows a whiteboard leaning. `apothecary photo square
PHOTOGRAPH --out PICTURE` finds its four corners, from the outline of the surface its
strokes lie on, and redraws the photograph as the whiteboard seen square on
(`apothecary/vision/whiteboard.py`). The squared picture is as wide as the whiteboard.
So the whiteboard's own width, given to `photo build --width-mm`, sizes everything drawn
on it, and `photo marks` and `photo find` read it as any picture.

- `--size-mm 1200x900` gives the whiteboard's proportions. Without it they are read from
  its sides in the photograph, which a far side shortens.
- `--corner top-left=0.08,0.11` gives a word on one corner, as fractions of the
  photograph. It wins, and is kept beside the photograph as `NAME.corners.json` with
  where the finder put the corners.

A whiteboard that fills the photograph has the photograph's corners, and says so. A
photograph whose lightest surface is under a sixth of it is refused.

### Pinned at a whiteboard

[Walkthrough 38](../walkthrough/38-a-whiteboard-s-corners.md) nudges a corner, written by the
browser test that does it.

A whiteboard of the site is a structure that is the part `whiteboard`, as the garage's
on its south wall. A photograph pinned at one is squared to it as it is pinned:

- Its corners are found, and the photograph is redrawn square on. The squared picture is
  kept under the picture root in `squared/`, a folder Pictures does not list.
- The view's picture is the squared one, as wide as the whiteboard's writing surface,
  with no width typed.
- It lies flat on the floor in front of the whiteboard, its top towards the wall, a step
  out from it. Its shapes are made there, at full size.
- A photograph with nothing light enough in it to be a whiteboard is refused.

**Corners.** The Marks window shows such a photograph under Corners, with the
whiteboard's four corners as handles on it. Drag a handle, or nudge it with the arrow
keys and press Enter. That is a word on the corner: the photograph is squared again with
it and, where the outline finder had searched it, searched again (`GET` and `PUT
/sites/{site}/views/{view}/corners`). Corners are fixed once a piece is made from the
picture. Dropping the pieces frees them.

**When.** Above the corners is [the whiteboard's history](#a-whiteboards-history): every
photograph, word given and piece made is a tick on one strip, and a slider scrubs it.

- A moment scrubbed to draws its photograph in the world in front of the whiteboard,
  and lists its marks and notes with the words given by then.
- Under the slider is what changed since the photograph before, a row each. Take is on
  every row that changes a piece or carries a note's words.
- Place places the moment at the place selected in the world.
- On the ring, Panels › Pictures › Marks › Earlier and Later step the slider to the
  event before or after, and Place is Place.

## A whiteboard photographed again

`apothecary photo again BEFORE AFTER` reads two pictures of one whiteboard, each squared
to it, and lists what the later proposes of the earlier's shapes
(`apothecary/vision/again.py`): one that moved, one that changed size or gained or lost
a cut, one that is new, one that is gone. A shape that matches and has not changed has
no row. Each row says by how much.

Nothing changes until a row is taken. `--take 2` takes one. What is built, with
`--width-mm`, is the earlier picture's shapes with the rows taken. A shape whose sides
were stated by hand is not proposed over when the drawing resizes it: its row says the
two disagree, and cannot be taken. `--answers FILE` keeps the rows and which were taken.

## A whiteboard's history

A whiteboard's events are one timeline, kept in the server's memory with the views
(`apothecary/vision/history.py`, `apothecary/routes/whiteboards.py`): each photograph
pinned at it, each word given on one of its marks or notes, each piece made from one,
and each such piece dropped. A moment is the whiteboard as it stood then: the newest
photograph pinned by then, with the words given by then.

| Route | Is |
|---|---|
| `GET /sites/{site}/whiteboards` | The site's whiteboards, each with how many photographs it holds |
| `GET /sites/{site}/whiteboards/{whiteboard}/timeline?at=` | Every event, oldest first, and the photograph the whiteboard stood as at `at` |
| `GET /sites/{site}/views/{view}/marks?as_of=` | A photograph's marks and notes with the words given up to `as_of` |
| `GET /sites/{site}/views/{later}/again?since={earlier}` | What a later photograph proposes of an earlier's shapes and notes |
| `POST /sites/{site}/views/{later}/again` `{since, take}` | The rows named taken, and nothing else |
| `POST /sites/{site}/views/{view}/place` `{host, as_of}` | A moment placed elsewhere |

**Between two photographs** of one whiteboard, each row says what changed and by how
much, and whether taking it changes anything:

| Row | Taken |
|---|---|
| A moved or resized shape | Rebuilds the piece made from it out of the later shape, keeping a word given on it |
| A new shape | Makes it |
| A gone shape | Drops its piece |
| A shape nothing was made from | Changes nothing, and cannot be taken |
| A note whose writing is the same | Carries its words |
| Writing rewritten where a note was, rubbed out, or new | Asks for its words, and is not taken |

**A moment placed elsewhere** is its picture pinned at another place: a structure's top
or the floor, never another whiteboard. It is as wide as it was, searched by the same
finder, with the words given up to that moment. Wherever it is listed, it is named for
the photograph it was squared from, as a whiteboard's own photograph is.

[Walkthrough 30](../walkthrough/30-a-whiteboard-round-twice-through-the-page.md) goes
round twice through the page, a picture at each step.

## Pieces

A shape made into a piece is a root structure of the same site, standing where the shape
was seen, checked for overlap in every site. What is known about a piece is kept outside
the site: its picture, host, camera, the shape and its extent as made, its word and why.
So a piece finds its outline after its view is gone, and Make all skips a shape whose
extent is recorded.

A piece's ring has **Picture › Word** (what it is made as, from the vocabulary), **Drop**
(chosen twice), **Part › Edit** for its numbers and, with a printer pinned in the site,
**Slice** and **Print** ([the slicer](slicer.md)). Its SCAD is read only, and it has no
Save. Re-sizing a view rebuilds every piece made
from it whose sides nobody stated.

## Taking things back

- **Unpin** never deletes a picture.
- **Forget** on a kept picture unpins its views, every site's, and leaves the pieces
  made from it marked forgotten, each still holding its outline.
- **Purge** (the canvas ring's Pictures › Purge) forgets every kept picture, never the
  folder's own.
- **Rebuild** builds the site again from its factory, and its made pieces go.

Views and made pieces are kept in the server's memory and are gone after a restart.
Whether they may be kept in the state folder waits on the draft record *Personal data
stays on the device*, which counts the one machine as the device, being ratified.
Nothing picture-shaped is stored in the browser, its HTTP cache included.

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

`apothecary photo --help`, and `--help` on each, says the rest. What the gathering's and
the finder's thresholds were measured at is in
[validation/2026-08-28-gathering-thresholds.md](../governance/qm/project/validation/2026-08-28-gathering-thresholds.md).
