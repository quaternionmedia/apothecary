# The tour

The tour walks the page's journeys one stage at a time. It runs in the Tour box, which
floats over the page or docks as a window under the world. It does two jobs: it shows
the way through the app, and it takes a verdict on how each stage works. A journey is
chosen and stepped in the Tour box. One thing outside it moves the box:
[⚒ Make handing a piece on](#a-stage-and-the-page-taken-there).

[Walkthrough 34](../walkthrough/34-the-tour.md) goes through the box.
[Walkthrough 39](../walkthrough/39-the-chain-a-stage-at-a-time.md) goes through every
stage the tour takes the page to.

## What it takes, and in what order

The tour is [the viewer's journeys](viewer.md#journeys), in their order. That order is
the chain the page manages, and each journey hands the next what it made.

| Journey | What it does |
|---|---|
| Design a part | A part is designed. Two worked examples are inside it: a badge, composed as a face, a word or an emoji to print or cut, and a hose, two ends joined by the adapter the server derives between them |
| Print a part | The part is made on the printer |
| Cut a part | Or it is cut on the router |
| Calibrate a router | The router is trued by pieces it cut, tiled and measured by hand: its tool's width, and how far each axis moves |
| Flash a board | The board a machine runs on is built, flashed and heard |
| Drive a machine | A deck's knobs move the machines |
| Run a site | The site is brought up, then watched |
| Watch a print | The family's members watch a print through a camera and a microphone at the printer |
| Read a drawing | A photographed drawing is read into shapes, which stand up as parts to design |
| Feed a printer | A printer is asked for 100 mm of filament and what it fed is measured, then its retractions are watched: what it feeds is checked before a part is printed |
| Place a nozzle | A ladder of strips, each laid lower than the last, is printed and read, and the step that lays the first layer flat is kept |
| Level a bed | The shims that level a printer's bed are computed from its readings, and are a part to print |
| Set up a machine | A machine standing in a site is chosen, pinned, asked and measured, and its numbers are kept for it as it is built |
| Upgrade a machine | A machine that changed has its new numbers kept in place of the old, and what was measured on it before is measured again. An axis fitted, the router's rotary, has its controller set, is turned and is zeroed on itself |
| Change a tool | A router's end mill or a printer's nozzle is described, what follows from it is read, and it is racked, staged and kept |
| Diagnose a board | A controller board that stopped answering is drawn from its circuit, and the readings taken on it at the bench rule its failures out one by one, power off before power on and a cable last |

**Worked examples.** A journey can have worked examples: the same journey on one
particular thing, with stages of its own. The box shows an example inside the journey it is
an example of, after the journey's own stages, as one button named for what it is of.
Pressed, it goes to the example's first stage. There the box shows the example's
stages, numbered from its first, and ◂ back to the journey's own. *Design a
part* has two, a badge and a hose. *Cut a part* has one, a badge, the guided job of one
badge: its marks composed in the badges site, an emoji chosen in Characters, its numbers
saved as a variant, then its toolpath written and drawn on the garage's router, the job
sent and watched, and what was measured kept in its cabinet, where **New variant** copies
the variant and goes back to Compose. An example keeps its own id in
`apothecary/journeys.py` (`compose`, `join`, `badge-cut`, with `example_of`), so a link to one of its
stages and a word kept on it are as they were.

**A stage's own site.** A stage can stand in a site other than its journey's
(`Step.site`): the page opens it, the variants the tab drew going with it, and lays the
journey's windows out again. *Cut a part, a badge* composes and saves in badges and cuts
in the garage. ⚒ Cut pressed on its Compose goes on to its own Toolpath.

**Handing on.** Journeys are kept small, and a stage says where it goes on
(`hands_to`): the box offers each by name under the stage's words, as *Goes on: Print a
part › Slice*. *Set up a machine* hands on to *Flash a board* for a board never
flashed, and to *Calibrate a router*, *Level a bed* and *Drive a machine* to prove the
machine. It repeats none of their stages.

The box has no words of its own. A stage's line is its step's `hint` in
`apothecary/journeys.py`, written as [the voice guide](voice.md#a-stage-of-the-tour)
says.

Under the line is what there is to try on the stage (`shown_by`, in the same file):

- the walkthrough steps that go through the stage. Each links to that step on its page,
  with its words and its picture, under the bar that leads back to the docs and the
  viewer;
- the walkthrough pages that show the same thing whole, at the command line.

## Opening it

Press **Tour** in the header, or choose **Panels › Windows › Tour › Tour** on the canvas
ring. The box opens above the windows, so laying out a view or a journey moves the
windows and not the box.

**The head.** The box is small, because it stands over the world. Its head names the
stage and counts the stages that have a verdict, on any build. It also counts how many
of those verdicts were given on an earlier build and so are waited for again.

**Moving and closing it.**

- Drag the head to move the box.
- Double-click the head to fold the box to its head. Folded, the box leaves nothing.
- Press ✕, or Tour again, to close it.

**Closing leaves the journey.** The windows stay where they are, and the stacks a stage
put aside have their room back. The address forgets the
journey and its stage. The status line says so and says where to go next: Tour takes the
journey up again, and ⚙ View › Reset layout puts the page's own layout back. If the
journey opened another site (Join a hose opens the universe), the page returns to the
site it was on before the tour. If the reader has opened a site since, the page stays
there.

**Framing.** A stage frames its subject in the room the box leaves in the world: the
largest space beside, above or below the box. It frames again once the box shows what
the stage said. Where a stage would draw a path and cannot, the world stays on the
machine the path is for. If the world is so narrow that the box would leave less than
half of it, the box folds to its head and says so among what the page did.

**A reload.** Where the box stands, whether it is open and the stage it shows belong to
this browser (`apothecary.tour` in its local storage), so a reload opens the box where it
was. The page is then taken to that stage as ↻ takes it, so the box never stands over a
page it is not true of. Nobody pressed anything, so nothing is started on the way. Where
the stage needs a slice, a toolpath or found shapes and none is kept, the box says so,
and says that ↻ makes it.

**An address.** An address that names a journey and a stage
(`?journey=make&step=slice`, which the page keeps while the box is on one) opens the box
on that stage the same way. The page is taken there, the windows stand as this browser
remembers them with the stage's brought forward, and nothing is started.

**A first visit.** In a browser that has not opened it before, the box starts at the
first stage with no verdict on the build the server runs.

## Docked

Press **⇲** in the box's head, or choose **Panels › Windows › Dock tour** on the ring.
The box becomes a window of the page's layout, **Tour**, under the world and as wide as
it. It takes a quarter of the world's height at most, so it covers nothing of the world.

- **Wide**, it lays the journey and its stages on the left, and the stage's words and
  buttons on the right.
- **Its tab** is dragged, split beside another window or maximised like any window's.
- **A view or a journey laid out keeps it open** under the world. The layout this
  browser remembers leaves it out.
- **That it is docked is the box's own**, kept with where it stands (`apothecary.tour`),
  so a reload docks it again.
- **Docked, it is not folded**, and a stage frames the world's whole window.
- **Its window's ✕ is the box's**: the tour closes and the journey is left.

Press **⇱**, where ⇲ was, or choose Dock tour again, to float the box over the page
where it was left. The world has its height back.

## A stage, and the page taken there

Going to a stage takes the page there. A stage is reached by choosing a journey in the
drop-down, by pressing a stage's number, › or ‹, or by giving a verdict on the stage
before. ⚒ Make, or the Badge window's ⚒ Print or ⚒ Cut, pressed while the box is on a
journey of another site, moves the box too: it goes to *Print a part* › Slice or *Cut a
part* › Toolpath, and that journey goes on with the piece. **↻**, beside the stage's
words, takes the page there again. **its page**,
beside ↻, opens the walkthrough page the stage names first, in a tab, at the step it
names.

The page then does what the reader would do to get there. It does each thing only if it
is not already done:

1. **It opens the journey's site**, if another is open, as the banner's ▾ opens it
   (`Journey.site`). The garage holds the pieces and machines every journey of the list
   names. The universe holds what *Design a part*'s two worked examples name: a
   badge's badge, and a hose's port part and adapter. So a stage is the same whichever site the tour was opened in. The
   variants the tab drew go with it: a badge composed in the universe is made in the
   garage as drawn.
2. **It sets up what the journey is staged on, then what the stage needs** (`staged_on`
   and a stage's `puts`, in `apothecary/journeys.py`). Each is one of the puts below.
   A part ⚒ Make took to the journey's machine, still under makes in its window, is
   the part the journey goes on with in place of its own: a badge ⚒ Cut took to the
   router is the part *Cut a part* previews, cuts and measures. The tab
   keeps a hand-over for each machine, so a reload, another journey or another Machine
   open between goes on with the same part. A hand-over ends when another part is
   chosen under makes in that machine's own window. The journey then stages its own
   part again.
3. **It closes an open Machine** if the journey has no machine in it.
4. **It enters the journey at the stage** and lays out its windows. If the page is
   already on the journey, the windows stay where they are and the stage's come forward.
5. **It puts the other stacks aside.** The stage's windows are the ones it brings forward
   and the ones it owns. Every stack that holds none of them is minimised to its tabs,
   and a column that holds none is narrowed to its tabs' width, so the stage's windows
   and the world have the room. A tab pressed brings its stack back. The next stage
   puts aside again what it does not use.

A machine can make a part that no piece of the garage stands for. *Calibrate a
router*'s 😮 is one: it is named under makes, and its file and its cabinet are reached by
its name.

### The puts

Each put is something the page already does for a reader.

| Put | What the page does | The same as |
|---|---|---|
| `pin` | Pins a board on a port to a piece, if that port is listed | Pin, in the piece's Device section |
| `machine` | Chooses a piece and opens its Machine in place of another's, if it is not open. With no board connected, the Machine opens as the site plans it | Its badge, or Device › Open |
| `part` | Chooses a piece | Its row in Site |
| `fit` | Chooses a piece and frames it in the world | `f` |
| `makes` | Names the piece under makes in the open Machine's Print window (a router's Cut), and chooses the kept file made from it, if one is kept. Nothing is sliced | The card's makes, and its files |
| `file` | Chooses the open Machine's file made from a part: the one already chosen, else the newest kept, else a new one. On a reload no file is made, and ↻ makes it. A file of another part, chosen earlier, is not the stage's | The card's file, Slice, or a router's Toolpath |
| `feedback` | Chooses a piece and shows its part's cabinet in the Feedback window, if another part's or none is shown. For a part the open Machine makes that no piece stands for, it shows the cabinet by the part's name | Part › View › Feedback, or the window's pieces |
| `edit` | Opens a part's editor | Part › Edit |
| `scad` | Shows a part's SCAD in its window | Part › View › SCAD editor |
| `bench` | Opens the Bench on a piece's sketch | Device › Flash sketch |
| `working` | Opens the Workspace on the site, or on a machine | ⊞ Windows › Workspace, Camera › Workspace |
| `picture` | Pins a picture of the folder at a piece, and frames it where it lies | Picture › Folder |
| `shapes` | Finds the shapes of the picture drawn at a piece. On a reload they are not found, and ↻ finds them | Picture › Find shapes |

So a stage that needs the work of the stage before it has that work done first. See
draws a file's path, so if no file of its piece is kept, the piece is sliced for the
machine. Marks needs a photograph pinned and its shapes found.

The box keeps what the page did, then what the page said of the stage, folded under one
line with what there is to try. The stage is there to explore.

### What holds on every stage

**It is the same on every server.** The page does the same things whether the machines
are real or simulated, and each acts on what is there.

**A machine whose board is not connected is taken as the site plans it.** Its Machine
opens as its badge opens it then. What it makes, its slice or toolpath and the drawn
path are planned there. ▶ belongs to its board once that is connected
([the viewer](viewer.md)).

**The tour does not stand in for what the reader brings.** Which board is a piece's, or
a photograph taken, are the reader's. Where a stage needs one that is missing, the page
leaves the rest and enters the stage all the same, so the reader stands where the work
is done. The box opens on what the stage needs, in the page's own words for it:
*esp32_blink's board is pinned to a board, but not connected: connect it, or ⟳ Rescan in
its Device section*. With that done, ↻ takes the page the rest of the way.

- A stage that stands without what its journey is staged on is not stopped by it. Flash
  a board's Bench builds a sketch with no board connected, so it opens on the sketch
  whatever the board.
- A picture that is missing is named inside the pictures folder, as the reader names it,
  never by where the server keeps that folder.

**Ready is the part's, Layout valid is the site's.** Design a part's Ready is the part's
Readiness. The header's **Layout valid** and the Problems window are about the site's
layout: pieces that overlap, a wall a door cannot pass. They say nothing of whether a
part is ready to make, so a part can be not ready while the layout is valid. The stage
says which is which.

**Nothing is armed, started, sent or made.** A stage brings forward the window where the
act is, and the reader acts.

| Stage | The tour brings forward | The reader does |
|---|---|---|
| Print, Cut | The Print or Cut window, and Jobs | Arms control, presses ▶ Print or ▶ Cut |
| Flash | The board's Flashing window | Uploads |
| Steps | The Procedure | Presses GO |
| Knobs | The deck, and the printer's Machine | Turns a knob |
| Pieces | The shapes found | Chooses Picture › Make |
| Heat (Feed a printer) | The Machine | Arms control and heats the nozzle |
| Feed | The Print window's extrusion row | Presses Extrude 100 mm |
| Measure (Feed a printer) | The extrusion row | Measures what is left to the mark, types it and keeps it |
| Return | The extrusion row | Presses Retract and return, then says what the nozzle showed |
| Ladder | The Print window's first layer row | Presses Ladder |
| Read | The Print window | Reads the strips and chooses one |
| Heat (Level a bed) | The Machine | Heats the bed |
| Probe | Runs | Probes |
| Measure | bed_shims' Parameters | Types the bed screw and the mount's outer diameter, and keeps them |
| Shims | Fixes | Presses ⌖ Here to keep where each screw is |
| Fit | bed_shims' cabinet in Part › Feedback | Clicks each shim's thickness on the part, with Measure shown, reads it and fits the shim |

**A window chosen moves the box.** Choosing a window that another stage of the journey
owns, by its tab, ⊞ Windows or a stack's +, moves the box to that stage and takes the
page nowhere. A window chosen while the page is on its way to a stage is kept until the
page arrives. The window is then put in front again, over the stage's own, and the box
moves.

## Saying how a stage is

A stage takes one of two verdicts:

- **✓ Works**: the stage does what it says.
- **✗ Off**: something is not right. Type what is off in the field beside the buttons.
  Enter in the field is ✗ Off. Off with the field empty is refused: the box says so and
  stays on the stage.

Either verdict is kept on the server, and the box goes to the next stage. A stage with a
verdict wears it among the journey's stages, and the box says what was said, by whom and
when.

**A verdict is kept under a name.** The field above the buttons holds the name. The box
asks for it once, when a verdict is given without one, and this browser keeps it. The
server refuses a verdict with no name.

**A verdict belongs to the build it was given on.** Once the server runs another commit,
the verdict is still shown, dimmed among the stages and marked as given on an earlier
build. The stage waits for a verdict again. The box's count is of verdicts on this
build, and the box opens on the first stage without one.

**Where it is kept.** A verdict is a line of `tour/feedback.jsonl` under the state
folder (`APOTHECARY_STATE_DIR`,
[configuration](configuration.md#apothecary_-variables)). The line holds:

- the stage (`make/slice`);
- `works` or `off`, and what is off;
- who said it, and the moment;
- the commit the server ran, and whether its tree had changes beside it.

A line is never rewritten. The latest line for a stage is its feedback. A verdict on a
stage no journey has is kept as it is, and `GET /tour/feedback` gives it back with the
rest. Where its journey went into another that kept the stage's id (Start a site's and
Watch a site's went into Run a site, `Journey.made_of`), the verdict is shown on that
stage. Otherwise it is shown on none.

## The routes

- `GET /tour`: the journeys in their order. Each stage has its words, what to try on it
  and its latest feedback, with whether that is `current` (given on the commit now
  running). The answer also names the commit the server runs. The box reads this route.
- `POST /tour/feedback`: one verdict, `{stage, verdict, note, by}`. A stage no journey
  has is refused (404). A verdict that is neither `works` nor `off`, Off with nothing
  said, and a verdict with no name are refused (422).
- `GET /tour/feedback`: every verdict kept, oldest first.

This repository does not keep or read what the project plans, or what was found of each
thing it claims. The roadmap is the project's own, `project/ROADMAP.md` on apothecary's
branch of the governance corpus. `qmcp tour` reads it beside the two `GET` routes above:
each claim, the journey or pages that show it, and the verdict on each stage.

## The ring

**Panels › Windows › Tour** is the box, then its buttons:

| Cell | Does |
|---|---|
| Tour | Opens or closes the box |
| Back, Next | Go to the stage before, or after |
| Works, Off | Give the verdict. Off takes what the box's field says |
| Its page | Opens the walkthrough page the stage names first, at its step, in a tab |
| Take me here | Takes the page to the stage again, as ↻ does |
| Who | The field for the name |

Tour is seated after the views. Those are the systems' alone: a journey's view is laid
out by the box and has no cell.

**Panels › Windows › Dock tour**, after it, is the box's ⇲ and ⇱: it docks the box under
the world, or floats it over the page again. With the box closed, it opens the box where
it says.

## What it does not do

- **It goes to a journey's stage and nowhere else.** What no journey holds is in the
  walkthrough: a fresh clone installed and served, the checks before a push, being
  depended on, an assembly stepped into, and a camera's picture, which needs the
  browser's camera.
- **It does not bring about a state only a fault brings**: a router in alarm, a board not
  heard for ten minutes. Those are at their stage as steps to read.
- **It does not arm, start, send or make anything.**
- **Floating, it stands over the world.** What a stage frames is kept clear of the box.
  The rest of the world under it is seen once the box is dragged, folded or docked.
- **Nothing leaves the machine.** The feedback is under the state folder, and the server
  answers this machine only.
