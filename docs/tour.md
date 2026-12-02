# The tour

The page's journeys, a stage at a time, in a box over the page, or docked as a window
under the world: the way a person finds their way through the app, and the way they say
how each part of it is. The box is the one place a journey is chosen and stepped.
[Walkthrough 34](../walkthrough/34-the-tour.md) goes through the box, and
[walkthrough 39](../walkthrough/39-the-chain-a-stage-at-a-time.md) through every stage
it takes the page to.

## What it takes, and in what order

The tour is [the viewer's journeys](viewer.md#journeys), in their order, which is the
order of the chain the page manages: a part designed; made on the printer, or cut on
the router; the router trued by a piece it cut, measured by hand; the board a machine
runs on; a deck's knobs on the machines; the site
brought up, and watched; a print watched by the family's members, a camera and a
microphone at the printer; photographs, a drawing read into shapes that stand up as
parts to design; a printer's bed levelled, the shims computed from its readings a
part to print; a badge composed, a face or a word, to print or cut; and last two ends
joined by the adapter the server derives between them, a part to print. Each journey
hands the next what it made.

The box has no words of its own. A stage's line is its step's in
`apothecary/journeys.py`.
Under it is what there is to try on the stage: the steps of the walkthrough that go
through it, each a link to the step on its page -- its words and its picture together,
under the bar that leads back to the docs and the viewer -- and the pages that show the
same thing whole, at the command line (`shown_by`, in `apothecary/journeys.py`).

## Opening it

**Tour**, in the header, or the canvas ring's **Panels › Windows › Tour › Tour**. The box
opens above the windows, so a view or a journey laid out moves them and not it. It is
small, since it stands over the world: its head names the stage and how many have a
word on them, on any build, with how many of those were said of an earlier build and
so wait for a word again. It is dragged by its head, folded to its head by a double-click there,
and closed by its ✕ or by Tour again. Closed, the journey it was on is left: the
windows stay where they are, the address forgets the journey and its stage, and the
status line says so, and where to go next: Tour takes the journey up again, ⚙ View ›
Reset layout puts the page's own layout back. A journey that opened another site (Join a hose, in the universe)
is left on the site the page was on before the tour, opened again; a site a person
has opened since is where the page stays. Folded, it leaves nothing. What a stage frames is framed in the
room of the world the box leaves, the largest beside it or above or below it, and
framed again once the box shows what the stage said; a path a stage would draw and
cannot leaves the world on the machine it is for. A journey entered with a world so
narrow that the box leaves less than half of it folds the box to its head, and says so
among what the page did. Where it stands, whether it is open and the stage
it shows are this browser's (`apothecary.tour` in its local storage), so a reload opens
it where it was: the page is then taken to that stage as ↻ does, so the box is not left
over a page it is not true of. No one pressed anything then, so nothing is started on
the way: where the stage needs a slice, a toolpath or shapes found and none is kept,
the box says so and that ↻ makes it.

An address that names a journey and a stage (`?journey=make&step=slice`, which the
page keeps while the box is on one) opens the box on that stage the same way: the
page taken there, the windows as this browser remembers them and the stage's brought
forward, and nothing started.

Opened in a browser that has not taken it before, it starts at the first stage with no
word on the build the server runs.

## Docked

**⇲** in the box's head, or the ring's **Panels › Windows › Dock tour**, docks it: the
box is a window of the page's layout, **Tour**, under the world and as wide as it, its
room a quarter of the world's height at most, so it covers nothing of the world. Wide,
it lays the journey and its stages on the left and the stage's words and buttons on the
right. Its tab is dragged, split beside another window or maximised as any window's is.
It is made for the moment, so a view or a journey laid out keeps it open under the world
rather than closing it, and the layout this browser remembers leaves it out; that it is
docked is the box's own, kept with where it stands (`apothecary.tour`), so a reload
docks it again. Docked, it is not folded, and a stage frames the world's whole window.
Its window's ✕ is the box's: the tour closes and the journey is left. **⇱**, where ⇲
was, or Dock tour again, floats it over the page again where it was left, and the world
has its height back.

## A stage, and the page taken there

Going to a stage -- a journey chosen in the drop-down, a stage's number, ›, ‹, or a
word said on the one before -- takes the page there, and ↻ beside the stage's words
takes it there again. **its page**, beside ↻, is the walkthrough page the stage names
first, in a tab, at the step it names. The page then does what a person would do to get there, each
thing only where it is not so already:

- the site the journey stands in opened, where another is, as the banner's ▾ opens
  it (`Journey.site`): the garage, whose pieces and machines every journey but two
  names, or the universe, where *Compose a badge*'s badge and *Join a hose*'s port
  part and adapter stand; so a
  stage is the same whichever site the tour was opened in. What a machine makes may be
  a part no piece of the garage stands for: *Calibrate a router*'s 😮, named under
  makes, its file made and its cabinet opened by its name;
- what the journey is staged on, then what the stage itself needs (`staged_on` and a
  stage's `puts`, in `apothecary/journeys.py`), from a short list of things the page
  already does:

  | Put | What the page does | As |
  |---|---|---|
  | `pin` | a board on a port pinned to a piece, where that port is listed | Pin, in the piece's Device section |
  | `machine` | a piece chosen, and its Machine opened, in place of another's, where it is not open already; not connected, as the site plans it | its badge, or Device › Open |
  | `part` | a piece chosen | its row in Site |
  | `fit` | a piece chosen and framed in the world | `f` |
  | `makes` | the piece named under makes in the open Machine's Print window (a router's Cut), and the file kept made from it chosen, where one is kept: nothing is sliced | the card's makes, and its files |
  | `file` | the open Machine's file made from a part: the one chosen, else the newest kept chosen, else one made (on a reload, not made: ↻ makes it); another part's file chosen before is not the stage's | the card's file, Slice, or a router's Toolpath |
  | `feedback` | a piece chosen, and its part's cabinet in the Feedback window, where another part's or none is shown; a part the open Machine makes that no piece stands for, its cabinet by its name | Part › View › Feedback, or the window's pieces |
  | `edit` | a part's editor opened | Part › Edit |
  | `scad` | a part's SCAD in its window | Part › View › SCAD editor |
  | `bench` | the Bench opened on a piece's sketch | Device › Flash sketch |
  | `working` | the Workspace opened on the site, or on a machine | ⊞ Windows › Workspace, Camera › Workspace |
  | `picture` | a picture of the folder pinned at a piece, and framed where it lies | Picture › Folder |
  | `shapes` | the shapes of the picture drawn at a piece found (on a reload, not found: ↻ finds them) | Picture › Find shapes |

- a Machine that is open is closed where the journey has no machine in it;
- the journey is entered at the stage, its windows laid out; one the page is on
  already keeps its windows where they are, and the stage's come forward.

So a stage that needs the work of the one before it has it done first: See draws a
file's path, so with no file of its piece kept the piece is sliced for the machine; Marks needs a
photograph pinned and its shapes found.

The box keeps what the page did, then what the page said of the stage, folded under
one line with what there is to try. The stage is there to explore.

**It is the same on every server.** The page does the same things whether the
machines are real or simulated, and each acts on what is there.

**A machine whose board is not connected is taken as the site plans it.** Its Machine
opens as its badge opens it then: what it makes, its slice or its toolpath and the
path drawn are planned there, and ▶ is its board's once it is connected
([the viewer](viewer.md)).

**What is a person's to bring is not stood in for.** Which board is a piece's, a
photograph taken: where a stage needs one that is not there, the page leaves the
rest and enters the stage all the same, so a person stands where it is done, and the
box opens on what the stage needs, in the page's own words for it -- *esp32_blink's
board is pinned to a board, but not connected: connect it, or ⟳ Rescan in its Device
section*. With that done, ↻ takes the page the rest of the way. A stage that stands
without what its journey is staged on is not stopped by it: Flash a board's Bench
builds a sketch while not connected, so it opens on the sketch whatever the board.
A picture that is not there is named inside the pictures folder, as a person names
it, never by where the server keeps that folder.

Design a part's Ready is the part's Readiness. The header's **Layout valid** and the
Problems window speak of the site's layout -- pieces that overlap, a wall a door
cannot pass -- and say nothing of whether a part is ready to make, so a part can be
not ready while the layout is valid; the stage says which is which.

**Nothing is armed, started, sent or made.** Print's stage brings the Print window, where ▶ Print is, and Jobs
forward, Flash's the board's Flashing window, Steps' the Procedure, Pieces' the shapes
found: arming control, ▶ Print and ▶ Cut, an upload, GO, a knob turned and Picture ›
Make are a person's. So are Level a bed's heating, probing, measuring and fitting: Heat
brings the Machine forward, Probe its Runs, Measure bed_shims' Parameters, where the bed
screw and the mount's outer diameter are typed and kept, Shims the Fixes, where ⌖ Here
keeps where each screw is, and Fit opens bed_shims'
cabinet in Part › Feedback, where each shim's thickness clicked on the part with Measure
shown is read, and names what to do.

A window chosen in the page that another stage of the journey owns -- its tab, ⊞
Windows or a stack's + -- moves the box to that stage, and takes the page nowhere. One chosen while the page is
on its way to a stage is kept until it arrives: the window is put in front again, over
the stage's own, and the box moved then.

## Saying how a stage is

- **✓ Works**: the stage does what it says.
- **✗ Off**: something is not right, with what is off typed in the field beside the
  buttons; Enter in the field is ✗ Off. Off with the field empty is refused, the box
  saying so and staying on the stage.

Either is kept on the server, and the box goes to the next stage. A stage with a word
on it wears it among the journey's stages, and the box says what was said, by whom and
when.

**A word is kept under a name.** The field above the buttons holds it: asked once,
where a word is given with none, and kept by this browser. The server refuses a word
with no name.

**A word is of the build it was said of.** Once the server runs another commit, what
was said is still shown, dimmed among the stages and marked as said of an earlier
build, and the stage waits for a word again: the box's count is of words on this
build, and it opens on the first stage without one.

A word is a line of `tour/feedback.jsonl` under the state folder
(`APOTHECARY_STATE_DIR`, [configuration](configuration.md#apothecary_-variables)): the
stage (`make/slice`), `works` or `off`, what is off, who said it, the moment, and the
commit the server ran, with whether its tree had changes beside it. A line is never
rewritten; the latest for a stage is its feedback. A word on a stage no journey has
is kept as it is and given back by `GET /tour/feedback` with the rest. Where its
journey went into another that kept the stage's id (Start a site's and Watch a site's
into Run a site, `Journey.made_of`), it is shown on that stage; otherwise on none.

## The routes

- `GET /tour`: the journeys in their order, each stage with its words, what to try on
  it and its latest feedback, with whether that is `current` (said of the commit now
  running), and the commit the server runs. The box reads this.
- `POST /tour/feedback`: one word, `{stage, verdict, note, by}`. A stage no journey
  has is refused (404), and so is a verdict that is neither, Off with nothing said,
  or a word with no name (422).
- `GET /tour/feedback`: every word kept, oldest first.

What the project plans, and what was found of each thing it claims, are not kept in
this repository or read by it. The roadmap is the project's own, `project/ROADMAP.md`
on apothecary's branch of the governance corpus, and `qmcp tour` reads it beside the
two `GET` routes above: each claim, the journey or pages that show it, and what was
said of each stage.

## The ring

Panels › Windows › Tour is the box, then its buttons: Tour (open or closed), Back,
Works, Off (with what the box's field says), Next, Its page (the walkthrough page the
stage names first, at its step, in a tab), Take me here, and Who, the field for the name. It is
seated after the views, the systems' alone: a journey's view is laid out by the box, and
has no cell. Panels › Windows › Dock tour, after it, is the box's ⇲ and ⇱: docked under
the world, or floating over the page again; closed, it opens the box where it says.

## What it does not do

- It takes the page to a journey's stage, and to nothing else. What no journey holds
  is in the walkthrough: a fresh clone installed and served, the checks before a push,
  being depended on, an assembly stepped into, and a camera's picture, which needs the
  browser's camera.
- It does not bring about a state only a fault brings: a router in alarm, a board not
  heard for ten minutes. Those are at their stage as steps to read.
- It does not arm, start, send or make anything.
- Floating, the box stands over the world: what a stage frames is kept clear of it, and
  the rest of the world under it is seen once the box is dragged, folded or docked.
- Nothing leaves the machine: the feedback is under the state folder, and the server
  answers this machine only.
