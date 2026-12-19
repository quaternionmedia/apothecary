# The viewer

`apothecary serve` serves one page, the viewer. It is a three.js world that zooms
through a site's tree at any depth. Its windows stand beside the world, and a ring
holds every verb by address. This page describes the viewer's controls.

Walkthrough pages [03](../walkthrough/03-a-picture-to-a-print.md) to
[06](../walkthrough/06-editing-a-parts-scad.md) go through the loops. Boards and
printers are in [firmware.md](firmware.md), and the slicer is in
[slicer.md](slicer.md).

| Address | Opens |
|---|---|
| `/viewer` (or `/`) | the garage |
| `/viewer/sites/<name>` | a site: `garage`, `datum_core`, `theatre`, `badges`, `chess`, or `apothecary`, the universe ([below](#the-world)) |
| `/viewer/parts/<name>` | the universe, stepped into that part |
| `?focus=<path>` | stepped into that piece |
| `?panel=bench` | with the Bench in front (`/firmware` redirects here) |
| `?machine=<port>` | with the Machine of the board on that port open (`/firmware/monitor?port=` leads here) |
| `?variant=<part>:<key>` | with that applied variant of a part drawn, as Apply left it |

## The header

The header is one row. Its controls follow, left to right.

### The view banner

The banner shows where the page is, as one trail:
`🧪 Apothecary › garage ▾ › cnc_router › frame_system`.

| Crumb | Goes to |
|---|---|
| The first, the universe | From a site, the universe with the site's piece selected there. In the universe, the universe's own level |
| The site's | The site's own level, and at that level the list of sites. Its ▾ opens the same list: every site but the universe |
| A piece stepped into | Out to its level |

The first two crumbs are links. Choosing a site loads it and puts it in the address,
`/viewer/sites/<name>`. The old site's focus and Machine stay with it. Its variants do
too, except the one ⚒ Make takes with the part and those the tour takes to a journey's
site.

**What changes the site on screen.** Only these change it: the banner, Site in the
canvas ring, a step into a site's piece in the universe, a step out of a site's own
level, ⚒ Make (or the Badge window's ⚒ Print and ⚒ Cut) taking a part to a machine in
another site, the tour opening a journey's site and leaving it, a link, and Back. No
other verb switches the site as a side effect.

**While a site loads.** The address names the chosen site at once. The site on screen
stays the one before until the next has loaded, then changes all at once. A Machine
opened meanwhile closes with the site it was of. Only the site asked for last lands.

### ⚒ Make

**⚒ Make** shows when the selected piece, or else the part stepped into, is a part or a
piece made from a picture. It does not show for a board, a machine, a camera, or a
thing bought whole, whose part is tagged `bought`.

The button names the machine that makes the part. That machine is the first of
every site's machines that make the part (`GET /sites/{name}/makers`), in this order:

1. a router, for a part that says how it is cut, whatever else is plugged in;
2. a machine whose board is connected where it was pinned last;
3. a machine of this site.

Pressing ⚒ Make opens that site and the machine's Machine, chooses the part under
**makes**, and slices the part or writes its toolpath. With no journey entered it lays
out the Machine view round the machine, with the machine selected. With the Tour box
on a journey of another site, the box [goes on to the journey of that machine](tour.md#a-stage-and-the-page-taken-there).
The part is made as the variant drawn where one is applied, and the
Machine's **Slice** or **Toolpath** there makes the same variant again, not the part as
saved.

One rule says what a machine makes of a part, for ⚒ Make, the Badge window's ⚒ Print
and ⚒ Cut, and a Machine's own **Slice** and **Toolpath**. A machine makes the variant
drawn in this site. Where none is drawn here, it makes the variant this tab drew of the
part last, in any site. So a site opened from the banner, a reload or Back makes the
same as ⚒ Make. The Print or Cut window's **as** line, under **makes**, says which:
"the variant drawn in apothecary (f401fe67)", or "the part as saved" where no variant of
the part was drawn. A draw still in flight when ⚒ Make is pressed lands first, so the
change made last is the one made.

Nothing is armed, started or sent. The reader presses ▶.

| Machine | Makes |
|---|---|
| A printer | Any part but a board or a machine |
| A router | A part that says how it is cut |
| Its own site's printers | A piece made from a picture |

For another machine, open its Machine. Its **makes** offers every part.

### The other controls

| Control | Does |
|---|---|
| **⚙ View** | Lists the views ([below](#the-windows)), then how the world is drawn ([below](#how-the-world-is-drawn)) |
| **⊞ Windows** | Holds see-through's switch, then every window by its group, ● open and ○ closed ([below](#the-windows)). [Settings](#settings) is one, under Tools |
| **Tour** | Opens the Tour box, and pressed again closes it ([the tour](tour.md), and [journeys](#journeys) below) |
| **Docs** | Opens the documentation in a new tab, as the ring's Panels › Tools › Docs does. The docs' bar leads to the walkthrough's index (`/walkthrough`) and to the README, served at `/README.md` |
| **⌗ Ring** | Opens the ring for the chosen piece, as `m` does |
| **The validity count** | Reads "Layout valid" or the number of violations. Pressing it brings Problems in front. Whether a part is ready to make is its Readiness, under Part |

### Round the header

**Simulated machines.** Under `apothecary serve --simulated`, one line above the header
says the machines are simulated: a printer, a router, an ESP32 and a lighting console,
scripted firmware tools, and a state folder of their own.

**The status line** is the bar along the bottom. Every verb says there what it did, with
the address of the ring cell that does it, `(⌗98)`. A refusal
names the cell first, then why: `Y+ (⌗7728): control is not armed`. The line is
announced to a screen reader as it changes.

**Over the world** are the depth ladder, with a tick per level, and the hint bar. The
hint bar fades once its essentials have been used, and `?` shows it again.

## The world

A still click selects the piece it lands on. A click is still when the pointer travels
no more than a few pixels between press and release. A drag selects nothing.

| Pointer | Does |
|---|---|
| Click | Selects the piece under it. On empty space, lets the selection go |
| Double-click | Steps into the piece under it, as deep as it is drawn |
| Drag | Turns the view about the point it looks at |
| Right-drag, or Shift and drag | Pans |
| Middle-drag | Dollies |
| Right-click | Re-centres the view on the surface under the pointer, or on a badge's piece, keeping the camera's distance and angle. On empty space, nothing |
| Ctrl+right-click | Opens the ring at the pointer |
| Wheel | Dollies in and out. Pushed on past the limit, steps a level in or out (automatic zoom) |
| A finger: drag, two fingers, tap, a still long press | Turns, dollies and pans, selects, opens the ring |
| A drag of a selected piece's move arrow | Moves the piece, snapped to a 50 mm grid while Snap to grid is on |
| A picture dropped or pasted | Pins it on the structure under it, or at the floor on empty canvas |

The right button never selects anything, and opens the ring only with the modifier
([the ring](#the-ring)).

**Stepping.** Stepping out lands on the piece left, selected. Stepping in goes into the
piece named, which is the one double-clicked or the ring's. With none named it goes into
the selection, else into what the middle of the view shows, with walls passed through.
Inside a piece the world draws what the piece holds. A piece that holds nothing is drawn
itself.

**A machine is its part, its pieces inside it.** The router and a printer are each
drawn as a part they name, and hold pieces of their own.

- **A piece wins over the part.** A click, a double-click or a drop that meets the part
  and one of its pieces on the same ray takes the piece.
- **Stepped into, the machine is the level in view.** It has no Detail, no "⤵ Step
  into" and no move arrows. `?focus=<machine>` arrives there with the machine selected.

### Apothecary is the universe

The site `apothecary` is the inside of a sphere. The viewer stands at its middle and
never travels. Everything else turns round the viewer.

**Continents.** Every other site is a continent. Its piece stands at the continent's
middle, and every registered part the site holds stands round the piece. A part no site
holds stands on a shelf, a continent of its kind's ([facets](#layers),
`apothecary/facets.py`). A part in several sites is shown once in each. The first site
by name has the leaf named for the part, and each other site has one named
`<part>-in-<site>`. A building is left out while a site's piece stands for it: the
theatre is the theatre site's.

**Places.** A continent's place on the sphere comes from its name
(`apothecary/sphere.py`, `slots_of`). The sphere has more places than
continents, so a site added or taken off leaves the others where they were, unless it
takes the place one of them had. On a continent its nodes take the cells of a hexagonal
lattice, nearest the middle first. A part and a part it is built from take neighbouring
cells when both are on one continent.

**Evened.** Each part is drawn at the scale that makes it as far across as any other,
so a 10 mm part and a 1.2 m one take the same room. Selected says the part's own size
and the scale it is drawn at. A site's piece is its miniature and is not scaled again.

- The scale comes from the part's declared bounds. A part whose mesh is not the size
  its bounds say is evened by its mesh, so it still takes one part's room.
- A variant is drawn at its part's scale. It grows or shrinks from the saved part as
  it did, from the part's own origin.
- [Measure](#measure) reads a part's own size there, not the size it is drawn at.

**Depth is distance.** A part's shell is the rank of its composition depth. A part
built from no other registered part is on shell 0, nearest the viewer. Each shell out
stands a step farther along the same ray, and the sites' pieces stand farthest. Depth
is read from a part's SCAD `include` and `use` of another registered part, and from
sites that hold one part in another. A part's own `parts` list in `part.json` wins
([parts-authoring.md](parts-authoring.md#what-a-part-is-built-from)).

**The tree** gives each node its `continent` (`site:<name>` or `kind:<Kind>`), its
`shell`, its `depth`, its `built_from` (the parts it is built from, by name), its
`scale` (null for a site's piece) and its `turn` (`[rx, ry, rz]` degrees, OpenSCAD's
rotate order). A leaf's `footprint` is the evened one. Every node is turned to face the
middle, so the viewer looks down on it.

**The layout** is made again each time the universe is drawn, so a piece moved by hand
returns. A site added while the server runs gets its continent with no restart. The
page draws no floor grid there.

**Moving.** These work at the universe's own level:

| To | Do |
|---|---|
| Pull the sphere round | Drag in the world. What was under the pointer stays under it. There is no up, so a drag carries on over the top. |
| Bring near what is ahead | Turn the wheel up. Turning it down puts it back. Nothing comes nearer than six times, or goes farther than it stands. |
| Turn the sphere by keys | Press an arrow key while the world has the keys. |
| Bring a node to you | Click it, choose its row in Site, or choose it in the ring. The view turns to face it and its continent comes near enough to fill the view. |
| Put it back | Click empty space or press Escape. The continent goes back as far as it was. The view keeps facing where it faced. |
| Face a point of a piece | Right-click it. |

The page reaches all of this by turning the camera where it stands and narrowing its
view (`camera.zoom`). No node moves, so a node's place in the tree is its place in the
world. A system that asks for less motion gets each turn at once.

**What is drawn of its own.** At the universe's own level the page draws the
continents and the lines (`apothecary/static/sphere.js`). A site's continent has land
under it, a faint patch behind its nodes, and a shelf has an outline. None of them is a
piece. A click on land or an outline lands on nothing and lets the selection go.

**Names.** Each continent wears its name, always, hung from the top of its outline.
Each node of the continent the view faces wears a badge with its name
(`apothecary/static/anchors.js`). That is the continent the middle of the view is on,
or the nearest one that reaches the middle part of the view. So do the selected piece and the piece nearest the
pointer, wherever they are. These badges take no click.

**Colour is state.** Every piece is drawn in one neutral, and so are a site's
miniature, the land, the outlines and the lines. The chosen piece and its lines are
drawn in the one colour. A piece in a problem keeps its red.

**Lines.** A line joins a part to each part it is built from. When the other part is
shown on the same continent the line goes to that showing, and otherwise to every
showing. A line also joins a part to each other site that holds it, from each showing
to the other site's piece. Both kinds are drawn faint, and the chosen node's are drawn
bright. Each kind is a row of [Layers](#layers), **Built from** and **Stands in**, and
a line is drawn while its row is shown and both its nodes are drawn.

**A part stepped into** is drawn as it is made: upright, its own size, and seen from
outside as any level is. A step out comes back to the view that was left.

**A site's piece** is drawn in miniature from the site as it stands, with nothing
rendered. The miniature is not to scale beside the parts, so Selected says it is a
site, says how large the site really is, and offers "⤵ Step into". It has no parameters
and no move arrows.

A double-click on it, Page Down, or "⤵ Step into" opens its site as the banner's site
crumb would. The wheel steps within a site and never from one site to another.

[Walkthrough 62](../walkthrough/62-the-universe-from-its-middle.md) goes through it.

### Zoom, keys, walls and badges

**Automatic zoom** is the wheel's step. Once the camera is as near the level's pieces
as it may come, or as far out, more scrolling the same way adds up, and past the
resistance the view steps in or out. What scrolled past the limit is forgotten after a
quarter of a second without a turn of the wheel, and nothing steps for a moment after a
step. [Settings](#settings) holds whether it steps, each way, the resistance and the
limits.

**The world takes the keyboard's focus** from a press in it or Tab to it. While the
world has the focus, the arrows pan the view, Shift+arrows turn it, and Page Up and
Page Down step. At the universe's own level the arrows turn the sphere. Anywhere else
they scroll.

**Escape** does one thing a press, the first of these that applies:

1. It folds ⚙ View.
2. It puts a drag of the move arrows, or of a camera's turn ring or tilt arc, back
   where it began, with nothing saved.
3. It lets go of the selection.

The ring, the SCAD editor's window maximised and the picture chosen in Pictures take
their Escape first. A box being typed in keeps its own.

**Walls.** Anything whose category is `wall` is drawn faded, and a click passes through
it. A wall is solid while it is selected. A wall is chosen by its row in Site's tree,
or by a click once ⚙ View › Select walls is ticked. That tick is the Building System's
Selectable tick in [Layers](#layers).

**Badges** stand over things in the world. Three or more that overlap fold into one,
"×N", whose card lists them.

| Badge | Over | A click |
|---|---|---|
| ▣ | a picture lying where it was pinned | selects the host, or the floor |
| 📷 | a camera | selects the camera |
| ⚡ or 🖨 | a pinned board: a devkit's or a printer's. Armed, it is red, with the time its arm has left, however it was armed | selects the machine and opens its Machine |

A badge passes the right button to what it stands for. Ctrl+right-click on a badge
opens that piece's ring, or the canvas ring for the floor's badge and a ×N.

## How the world is drawn

⚙ View folds out the controls below, under its views ([the windows](#the-windows)).
Each has the name of its cell in the canvas ring's View. The ring's View adds **Fit**,
which frames the pieces at this level (Shift+F; `f` with nothing selected).

| ⚙ View, and the ring's View | Does |
|---|---|
| Snap to grid | Snaps a dragged piece to a 50 mm grid (on at first) |
| Detail: Full, Black box, Dot | How much of each compound piece to draw: its real geometry, its bounding box, or a marker. Leaves are always drawn in full, and so is a machine stepped into. Selected's Detail overrides it for one piece |
| Outlines | Outlines each compound piece's whole extent (on at first). A machine stepped into has none |
| Select walls | A click in the world picks a wall again, until the page is left (off at first) |
| Depth (the ring's View › Depth) | One to four levels below the level in view, drawn and reached by a click. One less and One more are the Layers window's stepper, which goes to eight |
| Layers (the ring's View › Layers) | A ring of the site's layers ([below](#layers)). Window opens the Layers window, which ⊞ Windows lists too |

None of the first four is remembered: a reload starts from the defaults. This browser
keeps the depth and the layers, as it keeps [Settings](#settings).

**The frame.** The world is the site's own frame, z up, turned onto the screen and
never mirrored.

- **A part is drawn as it rests**, where it declares that
  ([How it rests](parts-authoring.md#how-it-rests)).
- **The axes** are the site's: red x, green y, blue z.
- **The grid** lies on the floor under the level in view. A machine stepped into has
  its grid on its bed instead ([A machine's frame](#a-machines-frame)).
- **Framing.** A level is framed from its front right, above, from as near as 30 mm for
  a small part. `f` frames a piece from the side the view is on.

**Drawn on change.** The world is drawn only when something in it changes, and a view
left alone stays exactly where it is (`tests/e2e/test_render_on_demand.py`).

**Slow frames.** Where the page measures frames as slow, the frames drawn while the
view turns are drawn coarser, and the frame the view comes to rest on is drawn whole.
What moves by itself, such as a machine's tool, is drawn about one part in three of the
time
(`tests/e2e/test_the_page_keeps_up.py`).

### Layers

How deep a click reaches, which layers are drawn, and which layers a click can select
are one choice (`apothecary/static/pick_scope.js`). The choice is made in the
**Layers** window, which starts closed, or in the layers' rings.
[Walkthrough 40](../walkthrough/40-layers-and-depth.md) goes through it.

**Depth** is how many levels below the level in view are drawn and reached. At 1, the
first, a level is its own pieces. At 2, each piece that holds pieces draws them inside
it too, and gives way to a piece of it on the same ray. The pieces that a chip of
Site's opens are drawn at every depth.

A **layer** is a set of things the world draws. It has a **Shown** tick and a
**Selectable** tick, and it is selectable only while shown. Hiding a layer clears
Selectable, and showing it restores what was chosen. Ticking Selectable shows the
layer. The window's rows are the layers of what lies beneath the level in view, in the
order of their facets (`apothecary/facets.py`): Systems, then Kinds, each over its
categories, then words. Every layer's row also holds its colour and its opacity
([below](#a-layers-colour-and-opacity)). A Kind's heading holds neither, since it is no
layer.

| Layer | Is | A row holds |
|---|---|---|
| Shell N | The universe's parts of shell N, 0 the nearest the viewer and the sites the farthest | Shown, Selectable, colour, opacity |
| A System | A site's pieces in that System. The walls are the Building System's | Shown, Selectable (walls start unselectable), colour, opacity |
| A Kind | A heading over its categories' rows, and no layer itself. Its ticks set or clear all its categories' | Shown, Selectable |
| A category | The parts of that category, beneath its Kind: the universe's, and a site's parts standing loose. Also a site's piece whose word is a kind's category (datum_core's enclosure) | Shown, Selectable, colour, opacity |
| A word | The pieces of a word neither facet holds, a picture's | Shown, Selectable, colour, opacity |
| Alignment grid | The machines' build-volume boxes, and the floor grid | Shown, colour, opacity |
| Machine buttons | The badges a machine wears in the world | Shown, colour, opacity |
| Measure | Dimension lines on the selection, and a click that measures ([below](#measure)) | Shown (off at first), colour, opacity |
| Bed mesh | A machine's bed reading, the relief laid over its bed: a printer's bed mesh, a router's table map ([A machine's frame](#a-machines-frame)). While it is hidden, a reading taken or shown afterwards is hidden too | Shown, colour, opacity |
| Pictures | A camera's picture laid on the place it was taken of, with its border and hatch ([pictures.md](pictures.md)) | Shown, colour, opacity |
| Picture shapes | The shapes found in a picture and the marks read in it. Hidden, a click passes through them | Shown, colour, opacity |
| Picture cones | A picture's cone, from the spot it was taken at, the picture across it. Live video's too | Shown, colour, opacity |
| Live video | A camera's live video, laid where the camera looks | Shown, colour, opacity |
| Built from, Stands in | The lines between the universe's nodes ([Apothecary is the universe](#apothecary-is-the-universe)). Their rows are listed at the universe's own level, under **Lines**, and they have no ring | Shown, colour, opacity |

Six of the world's layers list a finer row beneath them for each thing of theirs the
site has: each camera, each machine and each place with a picture
([below](#finer-rows)).

**Each layer has one colour.** The colours are one table
(`apothecary/layer_colours.py`), which the server sends with the site (`layer_colours`,
beside `tree`). A colour chosen for a layer of the site stands in that layer's place in
the table, so the world, the Layers window and the ring all read it from there. The page
writes none of its own. A System's, a Kind's and a category's colours are the facets'
tokens. A word nobody wrote down takes a colour from its name, the same every time.

#### A layer's colour and opacity

A layer's colour and opacity are kept for the site by the server, in the state folder's
`layers/<site>.json` (`apothecary/layer_settings.py`). Every browser on the site draws
the layer alike, and a change made in one is drawn in the others as the surfaces' stream
tells it ([surfaces.md](surfaces.md)). The site's answer carries the opacities set
(`layer_opacities`) beside the colours, and the document as kept (`layer_settings`).

- **Colour.** A layer's colour box is the round swatch before its name. A colour chosen
  there is the layer's until another is. What the layer draws in its own colour is drawn in
  it: a piece with no colour of its own, the build volumes, the machine buttons' badges,
  the measurement, the bed mesh's corner posts and the lines between the universe's
  nodes. A part's piece is still drawn in the parts' green, and a machine in its state's
  colour. At the universe's own level every piece is one neutral, whatever its layers'
  colours. The picture
  layers' colours are their rows' and their rings', and the pictures keep the colours
  `static/picture_marks.js` draws them in.
- **Opacity.** The slider on the line beneath the row runs from 10 % to 100 % in fives,
  with the percent beside it. It says how much of what the layer draws is seen. A piece on two
  layers is drawn at the two multiplied, and a wall is faded first, then drawn at its
  layers' opacity. 10 % is the floor. A layer at 0 would be drawn as nothing and still be
  picked by a click, and Shown ticked off already hides it.
- **↺ Own** puts the layer's colour and opacity back to the table's own. It is greyed
  while the layer wears the table's colour and is drawn whole.

A change is done in the world. Ctrl+Z puts back what the layer had before, and
Ctrl+Shift+Z puts the change again ([Undo in the world](#undo-in-the-world)). The
window's Reset leaves the colours and opacities, which are the site's, not this
browser's. `GET /sites/{site}/layers` reads what is set, `PUT
/sites/{site}/layers/{layer}` sets one layer, and `DELETE /sites/{site}/layers` puts every
layer of the site back to the table's own.

**Each layer has a ring of its own**, under the canvas ring's View › Layers, in the
layer's colour. That ring holds:

- **Window 8**, the Layers window;
- **World 6**, the grid's, the machine buttons', the measurement's and the bed mesh's
  rings, and **Pictures 9**, a ring of the four picture layers' rings (Laid, Shapes,
  Cones, Video). Each of those but the grid's and the measurement's holds Each last, its
  finer rows ([above](#finer-rows));
- **Reset 2**, the window's Reset;
- the layers of what lies beneath the level in view, listed as the window lists them:
  Shells 4 in the universe, then its Systems, its Kinds and its words;
- **Sets**, last, the sets kept for the site ([below](#sets-of-layers)). It comes after
  the cells the ring has, so none of theirs moves: Sets 3 in the garage and the universe.

A Kind's ring holds Shown and Selectable over all its categories, then each category's
ring. A layer's ring holds what its row does, and two acts over its set. The sets are
the shells, the pieces' layers, the grid with the machine buttons and the bed mesh, and
the four picture layers. Opacity, Colour and Own come after those cells, so none of
theirs moves.

| Cell | Does |
|---|---|
| Shown, Selectable | The row's ticks. Selectable is a shell's, a System's, a category's and a word's |
| Only this | This layer shown and the others of its set hidden. What was chosen selectable is kept |
| All | Every layer of its set shown |
| Opacity | A ring of 100 %, 75 %, 50 % and 25 %, each the row's slider set there |
| Colour | The Layers window in front, the row's colour box in focus. Enter or Space opens the colour chooser |
| Own | The row's ↺ Own |
| Each | A world layer's finer rows, each a ring of its own ([Finer rows](#finer-rows)) |

The measurement's ring has no Only this or All, because Measure is a mode.

**A piece is on two layers.** One is its shell's. The other is sent with the piece
(`layer`): its System's, else its category's, which is its part's or its word's. A
piece inside a part is of that part.

- A piece is drawn only if every layer it is on is shown, and picked only if every one
  is selectable.
- A layer not selectable is drawn, and a click passes through it to what is behind.
- A row in Site's tree selects any piece whatever the layers say.

Everything starts shown and selectable, walls aside, at depth 1, and **Reset** returns
to that. This browser keeps what differs, except Select walls and Measure, which last
for the page's session.

#### Finer rows

A **finer row** is one thing of a world layer: one camera's, one machine's or one
place's. Its id is its layer's, a colon, then the thing.

| Row | Id | Listed under | Shows or hides |
|---|---|---|---|
| A camera's | `pictures:camera_1`, `picture-shapes:camera_1`, `picture-cones:camera_1`, `video:camera_1` | Pictures, Picture shapes, Picture cones, Live video | What its layer draws of that camera: its pictures laid, their shapes, their cones, its live video |
| A place's | `pictures:place:workbench`, `pictures:place:@floor` | Pictures | The pictures laid on that host, or on the floor |
| A printer's job frames | `pictures:frames:printer_1` | Pictures | The frames the Workspace stands in the world while it shows that printer, their cones with them |
| A machine's | `bed-mesh:printer_1`, `machine-buttons:printer_1` | Bed mesh, Machine buttons | Its bed reading, or its board's badge |

A camera is named by its name, a machine by its path and a place by its host's name.
The floor is `@floor`, a name no node can have. A place's row and a printer's frames' row
carry `place:` and `frames:` before their thing, so neither is taken for a camera's row
under Pictures. The grid and the measurement have no finer rows.

**A thing is drawn while its layer is shown and every finer row it is under is shown.**
A picture camera_1 laid on the bench is under `pictures:camera_1` and
`pictures:place:workbench`. Its cone is under `picture-cones:camera_1`. A job frame is
under its camera's rows and its printer's frames row, which hides the frame whole.

- A finer row has a Shown tick and no Selectable, since a click never picks what a world
  layer draws. Hiding a layer hides what its finer rows draw and leaves their ticks as
  they were.
- Only this and All act among one layer's finer rows.
- A finer row has a colour box, an opacity slider and ↺ Own, as a layer's row has. It
  wears its layer's colour until one is set for it, and its opacity multiplies with its
  layer's. A machine's bed mesh posts and its badge wear the colour set for its row.
- The rows are for what the site has now: its cameras, the places with a picture pinned,
  its machines and its printers. Each is listed under its layer, set in and smaller. The
  universe's printers and routers are parts with no board, so it lists no machine's rows.
- The ticks are this browser's, as a layer's are, and a set holds them. The colours and
  opacities are the server's for the site.

**A thing that is gone** has no row listed, and what was kept for it stays: its tick in
this browser and in any set, and its colour and opacity on the server. Nothing is drawn
by them. A thing that comes back under the same name wears them again, as a camera added
again as camera_1 or a picture pinned again on the bench does. Reset clears the ticks,
and `DELETE /sites/{site}/layers` the looks.

**A machine renamed** takes its rows with it, since its path is in their ids
([A machine renamed](firmware.md#a-machine-renamed)). The server keeps their looks and
each set's ticks of them under the new path. The page that renames it moves this
browser's ticks of them too. Another browser's ticks stay under the old path, kept and
drawing nothing.

On the ring, each of those layers' rings holds **Each** last, after Own: a ring of its
finer rows, each a ring of Shown, Only this, All, Opacity, Colour and Own. A printer's job
frames are 🎞 and its name there.

#### Sets of layers

A **set** is the ticks and the depth saved under a name: the depth, the layers hidden
and the layers a click passes through. It holds no colour and no opacity, which are the
site's. The server keeps the sets for the site with its layers' looks, in
`layers/<site>.json` (`apothecary/layer_settings.py`), so every browser on the site lists
the same sets.

The Layers window's first line holds the sets:

- **The choice** lists the sets kept for the site, by name. Choosing one applies it, and
  the status line says so. The set the ticks and depth already are is shown as chosen.
  A tick changed afterwards shows None chosen.
- **The name box and Save** keep the ticks and depth under the name typed. Enter in the
  box saves too. Saving under a name kept already saves over that set.
- **Forget** forgets the set chosen. It is greyed while none is chosen.

A set's name is 1 to 60 letters, digits, spaces, `_`, `.` and `-`. It starts with a
letter, a digit or `_` and ends with no space. A site keeps 32 sets at most, and saving
over one of them is still allowed. The server refuses a name or a scope outside that,
and the status line says why.

View › Layers › Sets is the same on the ring. **Save 8** saves under the name typed in
the window's box, and brings the box in front while it is empty. **Forget 6** forgets the
set chosen, and is greyed while the site keeps none. Each set kept is a cell after them
that applies it, and more than fit are cut into runs by name.

Applying a set, saving one and forgetting one are done in the world. Ctrl+Z takes each
back, so none of them asks twice ([Undo in the world](#undo-in-the-world)). `PUT
/sites/{site}/layers/sets/{name}` keeps a set, its body the pick scope's JSON (`{depth,
hidden, unselectable}`). `DELETE /sites/{site}/layers/sets/{name}` forgets one. `GET
/sites/{site}/layers` lists them as `layer_settings.sets`, and `DELETE
/sites/{site}/layers` leaves them.

#### Measure

Tick **Measure** (the Layers window's last row, or the ring's View › Layers › World ›
Measure › Shown) to read any dimension in the world.
[Walkthrough 42](../walkthrough/42-measuring-in-the-world.md) goes through it. A
measurement is a reading of the model and of the mesh drawn, not of the made part.
Every number says where it comes from. The readings are text in the Layers window,
under its rows.

**A click measures while the layer is shown.**

- A click and a double-click select nothing and step into nothing. A piece is selected
  from Site's rows.
- A right-click, the camera's buttons and the move arrows work as they do without
  Measure.
- The point goes where a click would pick. A layer that a click passes through is
  passed through by a measurement too.

**The selection reads its size.** The selected piece wears a dimension line along each
of its own axes, with its length in millimetres. A turned piece's world box is said
beside it. Each label and the reading name the source:

| Source | Is |
|---|---|
| *declared footprint* | The part's |
| *envelope of its pieces* | A piece with no footprint of its own |
| *the drawn mesh, as loaded* | The STL's own bounds, once it is in |
| *a stand-in box* | Nothing is declared |

Where the mesh is what is drawn, the reading gives the declared footprint as well. A
machine drawn as its pieces is measured whole, and also reads its working volume from
its frame. A site's piece in the universe reads the miniature drawn. A piece that is
not drawn here has nothing to measure.

**Any two points.** A click drops a point on the surface, and a second click drops
another. The reading is the straight distance and dx, dy and dz in the site's
millimetres. On a piece of the universe's sphere a point is given in its part's own
frame. A point snaps to the nearest vertex of the face under it within 12 pixels of the
pointer, and the reading says *vertex* or *surface*. A third click starts again from
that point, and Escape lets the points go.

**Between two pieces.** Where the two points lie on different pieces, the reading also
gives the clear distance between their declared bounds, the box that contains each
piece in the site's axes. It is *touching* when the pieces meet and *overlap* when they
share volume.

**What is under the click.** A click also reads the shape under it, from the mesh drawn
(`apothecary/static/measure_features.js`), and says what it fitted and how well. The
face under the pointer decides what is read.

- *A curved face reads a round*: a *hole* or a *boss*, its diameter across its
  vertices, the vertices and facets the circle was fitted to, its axis in the part's
  own frame, the *residual* (root mean square) and the round's wall. A round whose
  faces lean to its axis is a taper, read at each end and at its middle.
- *A flat face reads its wall*: inward to the face that closes the piece behind it, the
  wall's thickness and how far from parallel that face is, and outward across open
  space to a face of the same piece, a slot's width.
- *Two points read an edge and an angle.* Two points snapped to the two ends of one
  edge of the mesh read as that edge, with the angle its faces meet at. Two flat faces
  clicked in turn read the angle between them.
- *Beside what the part declares.* The interface a part declares
  ([connections](connections.md)) on the same axis and the same way round is read
  beside the mesh's, with how far the mesh's diameter stands from it. The interfaces
  are declared in the part's own frame at its defaults, so a part drawn as it rests
  finds none on the axis.

*It cannot tell* a steep cone, a sphere drawn as triangles or a blend, a face narrower
than two pixels, a cast that meets no face of an open mesh, a stand-in box, or a
machine drawn as its pieces. It says which, and gives no number.

**A made piece, against its design.** A selected part's piece wears its dimensions,
which are what calipers read of a piece of it, as its cabinet says them
([cabinet.md](cabinet.md#dimensions)). They are of the piece Part › Feedback has
chosen, else the part's newest. Clicking a dimension's label drops no point. It brings
Part › Feedback in front on that dimension's row, where the reading is typed and kept.
The label then carries the reading and how far it is from the design
([walkthrough 55](../walkthrough/55-a-printed-piece-checked-against-its-design.md)).

A piece is the part as it prints. So a side is marked as a dimension only where it is as
long as that dimension was designed, and a plan's lines are drawn only where the part is
drawn in the box it was sliced in. The reading names the dimensions that are read in
Part › Feedback alone.

### A machine's frame

One record, a machine's **frame**, places everything the world draws of the machine:
its working volume's wire box, its bed's plane, its tool's mark, a reading's relief
([Layers](#layers)), a file's path, and its grid.

`api.machine_frame` builds the frame, and two answers serve it: each machine node of
the site's tree (`frame`), and the printer that `GET /firmware/printers/where`
describes for a port (`printer.frame`). Its fields, in the site's millimetres:

| Field | What it says |
|---|---|
| `position` | the machine node's own origin in the site |
| `origin`, `origin_from` | where the volume's (0, 0, 0) stands in the machine's frame, a bed that carries Y standing where the work's Y under the tool is `bed_moves_y`: the node's `build_origin` (`node`), else the volume centred on its footprint on top of its base (`footprint`), else its own origin (`position`) |
| `bed_origin`, `bed_z` | the same point in the site, and its height: the bed's surface |
| `volume`, `volume_from`, `site_volume` | the working volume: the controller's travel (`$130`-`$132`) once a poll of its port has read it (`controller`), else the site's figure (`site`, always in `site_volume`) |
| `homing` | the way each axis homes, `min` or `max`, from the controller's `$23`; null until read |
| `bed_moves_y` | how far into the volume along Y the tool stands, on a machine whose bed carries Y; null where the tool moves over a bed that stays |
| `kinematics` | the part's `rest` (the axes its pieces are drawn at) and `range` |

**Which frame is drawn.** The tree's frame has no controller's word. The where answer
reads the port's last poll without asking the port anything. The world draws a pinned
machine from the where answer's frame, and any other machine from the tree's. When a
poll says another travel, the frame is asked for again.

**Where a point stands.** A point of the volume is in the work's coordinates, counted
up from the volume's low corner. It stands in the site at the machine's position plus
`origin` plus the point. On a machine whose bed carries Y, the bed and what rides it
stand further along Y by `bed_moves_y` minus the work's Y under the tool
(`apothecary/static/frames.js`). With no position known, the bed stands where the
part's `rest` puts it.

**The tool's mark** stands where a poll's `tool_position` puts it, which the server
works out from the controller's own settings. Until a router's settings are read, no
tool is drawn.

**The grid of a machine stepped into** is on its bed. It has a line every 10 mm of the
machine's own volume from the volume's low corner, and the axes at the volume's
(0, 0, 0).

**Following a machine.** The world follows each machine it draws by polls of its own,
every two seconds (`apothecary/static/boards.js`). It polls only while the server holds
the machine's link, so the world opens no port and a link released stays released. It
never polls while a Machine is open on the port.

**A projector** aimed at a machine's bed draws in the same frame, on a page of its own
for a second display. Camera › Projector on the machine's ring opens it
([The projector](projector.md)).

## The ring

The ring opens in five ways: `m`, Shift+M for the canvas ring whatever is selected,
Ctrl+right-click at the pointer, a still long press by touch, and ⌗ Ring in the header.

[Settings](#settings) gives the ring other keys, or Alt, Shift or Meta for Ctrl. The
ring opens on what it is for: the selected piece's ring, or the canvas ring with
nothing selected or with the floor selected.

**Ctrl+right-click is one rule everywhere.**

- On a piece, a badge or a tree row, it selects that piece and opens its ring.
- On empty canvas, it opens the canvas ring.
- Inside a Machine, it opens that board's device ring.

Without the modifier a right-click is the camera's in the world and the browser's
anywhere else. On macOS, Ctrl+click is a right-click, so Ctrl+click opens the ring
there.

### Cells and addresses

The ring's cells are a numeric keypad, `7 8 9 / 4 5 6 / 1 2 3`. A ring holds up to
eight options, seated in the order it lists them: 8, 6, 2 and 4 first, then 9, 3, 1 and
7. **5** is the hub. It backs out one ring, and closes the first. A label ending `›`
opens a ring of its own.

**An address** is the digits pressed through nested rings to an option: `(⌗98)` is 9,
then 8. The status line shows it after every verb, and the page writes it into the
tooltip of each of its own buttons that a cell also does (`· ⌗NN`).

**Addresses hold still.** The cells a ring always has come first and keep one address
wherever the ring is opened. The cells that come and go with where it is opened are
seated after them.

**A list longer than its ring is cut, nothing dropped** (`apothecary/menu.py`'s
`_fit`). Pieces are cut by what they are grouped by: a site's Systems, with its loose
parts under Parts by kind, or the universe's kinds (`apothecary/facets.py`). A plain
list of names is cut into runs named for their letters (`a–e`, `f–p`). A list kept in
its own order is cut into runs named for their first.

### Keys and clicks in the ring

While the ring is open it takes every key.

| Key or click | Does |
|---|---|
| A digit | Chooses that cell |
| An arrow | Moves the highlight to the nearest cell that way |
| Two arrows at right angles, pressed together | Jump to the corner between them |
| Enter or Space | Chooses the highlighted cell |
| Backspace | Backs out |
| Escape | Closes the ring |
| A click | Chooses a cell. On the hub, backs out. Far outside the ring, closes it |

**Typing in the ring searches it** (rad's *typing in an open ring finds an item*).
[Walkthrough 58](../walkthrough/58-a-ring-searched-by-typing.md) goes through it.

- **It finds** every option of the ring's tree, wherever the ring stands, whose path
  has a word beginning with each word typed (`bed o` finds Heat › Bed on). After those
  come the page's own [keys](#keys), by what they do.
- **A result shows** the keys that reach it from a closed ring: `m 2 8`.
- **Tab** completes the query to the first result, then to the next, and round.
- **Enter** presses the result the query is on, as its digits would be pressed. A
  greyed option is refused, and an option that is chosen twice asks. The status line
  then says `next time, m 2 8`.
- Space and Backspace are the query's, and Escape lets it go. A digit, an arrow or a
  click is still the ring's and lets the query go.

**Ctrl+Enter sends the query to qmcp**, and so does ⌘+Enter on macOS.
[Walkthrough 61](../walkthrough/61-a-query-sent-to-qmcp.md) goes through it.

- **It sends** the text as it is shown, typed or the path Tab is on. qmcp's instruction
  loop records it for apothecary as a page's words, and the ring closes.
- **With a runtime named** by `APOTHECARY_QMCP_RUNTIME`, qmcp is asked to act on it
  once, in the clone `APOTHECARY_QMCP_CLONE` names. qmcp acts only after the consent
  waiting on its own queue is approved (`qmcp human list`). Nothing here approves it.
- **The status line** says what qmcp did with it, and the Instructions window opens on
  it.
- **With no qmcp configured** nothing is sent, and the status line says so. With one
  there, the line under the results says what Ctrl+Enter does.
- **The key is apothecary's, not rad's.** It is read before the query is, so rad's
  rules for a query are as they were. With no query it does nothing
  ([configuration.md](configuration.md), `apothecary/instructions.py`).

### A greyed cell

A cell that cannot be chosen now is greyed, and its title says why. The reason is also
written under the ring while the wedge is lit by the pointer, an arrow or a digit.

A greyed cell chosen anyway does nothing. The ring stays where it is, and the status
line says it as a refused verb is said, `Y+ (⌗7728): <why>`.

- A machine's acts are greyed from the server's own answer for its port, the answer its
  Machine's buttons are greyed from.
- Panels › Machine › Loops and Panels › Tools › Deck are greyed from what the Loops and
  Deck windows grey theirs for
  ([firmware.md](firmware.md#what-a-command-would-be-refused-for)).
- The stop is never greyed.

A ring left open is greyed again as those answers change.

### The canvas ring

Every cell of the canvas ring is there wherever the ring opens, so none moves. A cell
with nothing to list is greyed in its place and says why.

| Cell | Lists or does |
|---|---|
| Pieces 8 | Each piece at this level. At a site's top the pieces made from pictures are one more cell, Made. In the universe it lists the parts. At a leaf it lists the leaf itself |
| Site 6 | Every site, Apothecary among them |
| View 2 | [How the world is drawn](#how-the-world-is-drawn) |
| Panels 4 | One cell per group of windows (below) |
| Pictures 9 | Add (a picture pinned at the floor), Floor (the floor's Fit, Camera and Picture), Purge and Gather |
| Rebuild 3 | Builds the site again from its factory, as it was first built. Chosen twice |
| Step out 1 | At a site's own level, goes to the universe. Greyed at the universe's own level |
| Systems 7, Kinds in the universe | Each System or kind beneath the level in view. A System opens its pieces in place, as Site's chip for it does. A kind opens the kind's ring, View › Layers › Kinds › the kind |

**Panels** is one cell per group of windows ([below](#the-windows)). Each is a ring of
its group's windows and their verbs.

| Group | Cells |
|---|---|
| Site | Site, Problems, Pinned, Jobs, SCAD, Workspace ([working-space.md](working-space.md)), Lighting (greyed on a site without a rig, [lighting.md](lighting.md)) and Layers |
| Part | Selected, Motion, Badge, Characters and Set |
| Pictures | Pictures, Models, Gather and Marks. Models is the Models window, then Ask and the reader's Colour and Material ([models-checklist.md](../governance/qm/project/models-checklist.md)). Marks is the Marks window, then the reader's word on the mark chosen in it, Earlier, Later and Place ([pictures.md](pictures.md#the-marks-window)) |
| Machine | Machine (the selected board's), Control pad, Loops, Bed, Rename, Tool and Switch. Tool is the Tool window, What follows, Rack with its verbs, Record, Tool view, Stage and Revert ([tool.md](tool.md#the-windows)). Switch is its window, Setups and a cell for each thing the machine in front switches, each with what it can be switched to ([switching.md](switching.md#on-the-page)). Control pad is the pad's ⧉ Pop out and ⇥ Put back. Loops is the Loops window, then its verbs ([control-loops.md](control-loops.md#the-loops-window)). Bed is Runs, Differences, Fixes and History, then Keep mount, Make these, Probe hot and Here ([bed-shims.md](bed-shims.md#in-the-page)). Loops and Bed act on the printer whose Machine is open |
| Windows | World alone (as `~`), Reset layout, Part view, Machine view, Airgap view, Family view, Tour (the [tour](tour.md#the-ring)'s box, then its buttons) and Dock tour |
| Tools | Bench, Settings, Deck, Docs and Instructions. Bench is Bench (to show it), Install, a cell per toolchain module, then the slicer, Compile, Upload, Raw flash, Cancel, Cores and Libraries. Deck is the Deck window, then the Stream Deck +'s knobs: On / off, Machine, Step, Here and Screen ([stream-deck.md](stream-deck.md)). Instructions is the Instructions window |
| Family | Procedure (the window, GO and Start over), Members, Deliveries, and joe and alfred. Each of the last two is the member's window, then Token, Start, Stop, Shut down and Start up, with joe's Test and alfred's Earlier and Later ([a member's window](family.md#a-members-window)) |
| Airgap | Airgap (show it), then its seven verbs ([the Airgap](airgap.md)) |

### A piece's ring

A piece's ring lists Step in 8, Move 6 and Why this 2, then Inside, which holds the
pieces the piece holds. Then come the cells for what the piece is:

| The piece is | Cells |
|---|---|
| A host: a structure that stands on its own footprint | **Camera** › Add here, and **Picture** › Add, Folder, Views, Make, Size, Unpin, Forget, Find shapes ([pictures.md](pictures.md)) |
| A camera | **Device**, Live or Still and **Take picture** (once its device is this browser's camera), and Remove (chosen twice) |
| A piece made from a picture | **Picture** › Word, Drop (chosen twice) |

**Part** follows, for a part, a camera or a made piece ([below](#the-part-editor)). It
holds:

- Edit, Defaults, Apply, Revert, Save;
- View › SCAD editor, Fullscreen, Ghost and Fit, then Motion, Feedback, Badge and
  Circuit on a part of the parts folder, each in its own seat on every part and greyed
  where its window does not apply ([below](#the-windows-that-apply));
- History › Undo and Redo;
- Variants › each saved variant, and Variants › Deleted;
- where the ring has room, Presets › each preset, and Adapter.

When a printer is pinned in the site, **Print** and **Slice** follow. Print is for a
made piece. Slice is for a made piece, or for a part that is not inside a printer and
is not a board: a devkit is flashed, never printed.

Last come **Device**, when a board is pinned to the piece, **Parent**, the piece it is
inside, and **Deck**, on the Stream Deck + piece.

**A printer's Pin**, in its Device window, pins the board inside the printer. For
printer_1 that is its mainboard. Pin asks the board once what it is (M115), and only
when nothing is known to be printing on that port: no print from here, no running job,
no poll that said so. A piece made from a picture has no Device.

A board's **Device** holds Open (its Machine), Poll, Flash, Query, Unpin, Rescan, Link
(Reconnect, Reboot, Release) and, on a printer, Control
([firmware.md](firmware.md#in-the-viewer-one-machine-per-board)).

### Asking first

Asking first goes by consequence.

| The act | The page |
|---|---|
| What the page can undo | Asks nothing |
| What it cannot undo: Rebuild, Drop, a camera's Remove, a picture's Forget, Purge, a variant's Forget and Empty, a board's Reboot, a print's Cancel and Abort | Is chosen twice. Chosen once, its wedge or its button says "again to …" |
| What heats, moves or flashes a machine: Probe the bed, Print, Compile and upload, Raw flash | Asks in a dialog |
| The control pad's own buttons | Stand behind the pad's armed latch ([firmware.md](firmware.md#control-behind-a-latch)) |
| The emergency stop | Never asks |

## The windows

The world and every other section of the page are windows of one layout. A column on
the world's right holds Site above Selected, with the tabs below them.

| To | Do |
|---|---|
| Move a window | Drag its tab into another window's tabs, or to an edge of any window to split it |
| Maximise a stack over the whole layout | Press its ☐ |
| Close a window | Press its stack's ✕, or its tab's. The ring's Panels opens it again |
| Show the world alone | Press `~`, or choose Panels › Windows › World alone. `~` again brings every window back |

This browser remembers the layout as it was left.

**See-through windows.** Press `o`, or choose the first row of ⊞ Windows, to make every
window see-through. The same again makes them solid.

- The world is drawn under the whole layout. Every other window is drawn over it, as
  opaque as Settings' Windows › Opacity says. Tabs stay solid, and so does a loud
  window.
- Nothing of the world is reached through a stack maximised over the rest.
- The slider in ⊞ Windows sets the opacity, and turns see-through on.
- With a window above or below the world's, the world's labels, the measure's rods and
  a drag's pan are sized by the layout's height ([governance/qm/project/todo.md](../governance/qm/project/todo.md)).

**Opening a window.** Every stack but the world's wears a **+** beside its ☐. It lists
every window by its group: Site, Part, Pictures, Machine, Tools, Family, Airgap. A
closed window chosen there opens as a tab of that stack. The header's **⊞ Windows**
lists the same, and a window chosen there opens at its own place.

**Each group has a colour of its own.** A window wears it, and so do the ring's cells
that lead into the group's work and the group's badges in the world.

### Where a window opens

**The column beside the world** is the one place a window opens by default. It holds
four stacks at most. While it has fewer, a window opened there is a stack of its own,
right under the window it follows. Once it has four, the window is a tab beside the
window it follows, else at the column's foot.

**Beside the world.** Layers, Loops, Models, Marks, the Deck and the armed pad open
beside the world and share one stack there. Where the world has no room to give, the
window is a tab next to the world instead, never over the Machine.

**The Tour docked** is a window under the world, in the world's own column.

**The Machine's window** keeps its head, the latch and ⏹ E-STOP, at its top as it
scrolls.

**A window with nothing to show gives its room away.** A stack of nothing but such
windows is minimised to its tabs. Given something to show, it takes its height back from
the others of its column, never from the window in use or a held stack while another
can give.

**A window follows what it holds.** In a column, a stack whose front window holds more
than it shows borrows height from the stacks that show more than they hold, and gives
it back when it holds less. A stack that gives keeps its tabs and a little under them.
Where the column cannot give all that is asked, the window in use is served first: the
one last pressed, typed in or opened. It gives nothing itself, so a list being read does
not move under the pointer. A column sized by hand stands as it was dragged
until what its windows hold changes. A window laid out to fill its stack, such as the
SCAD editor, asks for nothing. Stacks minimised or put aside take no part.

**Windows take room from the world, down to its floor.** The world keeps 400 pixels
each way and gives the rest. A window docked under the world follows what it holds as
one in any column does, and the world's height is what it borrows. Beside the world, a
stack or a column whose front windows hold a control that their width cuts off, such as
a button at the end of a row that does not wrap, borrows what shows it from the world's
width, and gives it back when they hold none. Words and pictures wider than the window
borrow nothing: a log's long line is scrolled to, and the world is not narrowed for it.
Only the world gives width, and a control a few pixels beyond the width borrows nothing. A splitter dragged beside the world stands until what the windows
there hold changes. A window kept by a stage of the tour takes from the world as any does.

**A window asks for room when a thing in it must be seen.** Its stack is given the
height of that thing before any other window of the column is served, and its body is
scrolled to it, once. The room comes from the stacks that show more than they hold, then
from every other stack, the window in use too, each keeping its tabs and a little, and
where that is still short each down to its tabs. The
ask stands while the thing is shown and the window is the front of its stack. It ends
when the thing is hidden, when the window asks for another, or when a person sizes the
column by hand. A window behind a tab waits until it is in front. Three things ask: the
Caution card at a machine's first arming, what a slice took in the Print window, and
the **before** row of Part › Feedback when it is drawn anew. An element asks by a
`panels:ask` event that bubbles, and `ask` in `panels.js` does the same.

**A window is moved where its column has no room left.** A window whose ask its column
cannot meet goes beside the world, else under it, and only where what it needs is met
whole. It is never put in front of a window that was moved there itself, that is loud,
that asks, or whose stack is held, and it is never moved while the pointer is over it.
It goes back as soon as it asks no more, where its own column has room for what it
needs: a tab of the stack it left, at the place it had among its tabs and in front.
Where that stack is gone, it is a stack of its own at the place it had in its column.
Where its column is gone it stays. Dragged elsewhere or closed, it is where a person
put it. What was moved is remembered with the layout: a reload finds it where it stood,
and it still goes back.

The window manager can also move a window just opened, by the ring, a stage of the tour
or ⊞ Windows, that its column can give less than 200 pixels while it holds more
(`moveOpened` in `panels.js`). This page does not turn that on: opening a Machine moved
its Print window beside the world, which took the room the armed pad opens in
([the plan](../governance/qm/project/plans/reactive-windows-2026-12-12.md#decided)).

**What is remembered is what a person left.** A stack is remembered at its own size,
without what it had borrowed or given for the moment, and a held stack at the size it is
held at. A column or row sized by hand is remembered as sized. Opened again, it stands
as it was dragged while its windows fill. Once they hold what they held when it was
sized, it stands until they hold something else, as one sized just now does. A person
working in one of its windows has it follow them at once.

**A stack can be held.** Every stack but the world's wears an anchor in its header,
beside its +. Pressed, the stack keeps the size it has while the others make room: it
neither borrows nor gives as windows follow what they hold, gives nothing to a window's
ask, is not minimised when its windows have nothing to show, and is not put aside by a
stage of the tour. What it had borrowed when it was held it keeps while it is held. Its
splitter still sizes it. Pressed again, it follows what its windows hold and gives back
what it holds no more. Held stacks
are remembered with the layout, and Reset layout lets every one go.

**A stage of the tour puts the other stacks aside.** Every stack that holds none of the
stage's windows is minimised to its tabs, whatever it holds. A column that holds none is
narrowed to its tabs' width, and its room goes to the world and the columns beside it.
A stack put aside comes back when its tab is pressed, a window of it is opened, or a
stage wants it. Leaving the tour brings every one back at the size it had
(`setAside` in `panels.js`). A loud window's stack is never put aside.

### Focused systems

The Part, the Machine, the Airgap and the Family are each one subject in windows of its
own: a main window, and sections, each a window. Opening a system shows its main window
alone. A section stays closed until one of these asks for it:

- a stack's +, or ⊞ Windows;
- a verb that acts on it. A piece's Print opens the Machine's Print, and Part › Edit
  opens the part's Parameters;
- a link to its subject. A part's address (`/viewer/parts/<name>`) opens its
  Parameters. A board's (`/firmware/monitor?port=`) opens its Status, or a devkit's
  Sketch, and its Log;
- the system's view.

Each system is one entry of `apothecary/systems.py`, which the page, the ring and the
tests all read.

| System | Main window | Sections |
|---|---|---|
| Part | Selected: the piece, its place and facts, its part, what it is drawn from, its envelope, and the staged changes' bar | Parameters, Variants, History, Readiness, Feedback, Circuit, and the SCAD editor; Device, Camera and Picture views, the piece's own |
| Machine | The board's head (its link verbs, the control latch, ⏹ E-STOP), what it is and its state | Status, Temperature, Print, Bed level (a printer's); Status, Cut, Table map (a router's); Sketch, Flashing (a devkit's); Log |
| Airgap | The machine drawn at its angle, its scrub and its verbs | Metrics, the field, gap map, inductance, torque, harmonics, run-up, orbit, vibration, Rig, Sweep ([airgap.md](airgap.md#the-window)) |
| Family | The Procedure: the site's steps and GO | Members and Deliveries ([family.md](family.md#a-procedure)); joe and alfred, each the member driven from here ([family.md](family.md#a-members-window)) |
| Tool | The bit or nozzle fitted to the machine in front, drawn to its numbers, with Stage, ⇩ Keep here and Revert | What follows, Rack, Record, Switch ([tool.md](tool.md#the-windows)) |

### Views

A view is windows laid out together for one kind of work. ⚙ View lists the views, each
named as its cell of the ring is. A view's cell is under Panels › Windows, but for the
Tool view's.

| View | |
|---|---|
| Reset layout | The page's own layout |
| Part view | The world, Selected, the piece's own windows, the part's sections, and Site, Problems and SCAD |
| Machine view | The world, the board's Machine and its kind's sections, Selected, and Site with Jobs and Pinned. The path of the file its Print or Cut has chosen is drawn in the world, and framed ([toolpath-preview.md](toolpath-preview.md#in-the-page)) |
| Airgap view | The Airgap and each of its sections in a window, the world among them |
| Family view | The world, the Procedure, Members with joe and alfred, Deliveries, Jobs with the Workspace and Site, and Selected: *Run a site*'s windows ([below](#journeys)) |
| Tool view | The world, the Tool with What follows and Record under it, and the Rack, with Switch behind it, over Selected and Parameters, where what is staged is seen and kept. Its cell of the ring is Panels › Machine › Tool › Tool view ([tool.md](tool.md#the-windows)) |

**A view needs its main window.** The Machine view opens the Machine of the machine
selected, or else stepped into, when none is open. With none to open, the view is
greyed, and says why. Asked for all the same, it leaves the layout as it was.

A window that a view leaves out is closed, and comes back by a + or ⊞ Windows. A
journey's windows are laid out by the [tour](tour.md), and ⚙ View lists none of them
([below](#journeys)).

### The piece's own windows

**Selected holds what a piece is**: its name, its status, its place and its facts, and
its part with the bar of what is staged. What else a piece has is in three windows of
the Part group, each closed until a piece has it:

| Window | Holds | A piece that has it |
|---|---|---|
| Device | The board that is the piece: Open, Pin from the ports that answer or by a typed identity, Query, Unpin, Rescan, and Flash for the sketch it names | A board, a printer, a piece that names a sketch, and anything a board is pinned to |
| Camera | What a camera is and sees: its device, where its picture lands, Take picture, its preview and the pictures it took | A camera |
| Picture views | The pictures the piece or the floor is seen in: a row a view, which draws it, the shape chosen on its mat, and the picture's width | A piece or the floor with a picture pinned |

A piece newly selected that has one has its window opened under Selected, where the
column has room for it: a tab beside a window of the Part's that is open under Selected
already, or a stack of its own where the column holds fewer than four and can give it
the block's height without taking any from the window in use. While its window
is open, the block is in that window and Selected holds what the piece is. While the
window is closed, with no room for it or closed by its ✕, the block stands in Selected
as it did, so what a piece has is never out of reach. A window a person closes stays
closed until another piece is selected. With a piece that has none, the window is
greyed and says so ([below](#the-windows-that-apply)), and gives its room away as any
window with nothing to show does. A stage of the tour
that keeps Selected keeps these three with it. A piece made from a picture says where it
came from in Selected itself.

### Windows of the Part group

Each opens in the column beside the world, and are closed until asked for.

**A part that moves.** The Motion window plays the selected part's motion when its
wrapper declares one. Part › View › Motion on the part's ring, or ⊞ Windows, opens it.
It has Play, Back, Step, Reset, a slider and a Bought tick
([airgap.md](airgap.md#the-motion-view)).

**A badge composed.** The Badge window composes the selected badge, `parts/badge`, in
the universe, or the chosen badge or mark of a `badge_set`. ⊞ Windows, or a stage of *Design a part*'s worked example a badge, opens
it. The window holds no table of its own: its kinds, faces and sizes, and the fields of
each kind, are the part's answer of what a badge can be (`GET /parts/badge/composing`).

- **Its kinds** are 🙂 Face, 🤖 Emoji and ✎ Word. Pressing one stages the kind in the
  badge's editor and draws it. The fields under them are the kind's own, the controls
  Parameters builds, and the rest of the kind's fields are in Parameters.
- **Its faces** are six (😮 🙂 😐 😉 🙁 😀), shown for a face. Each is a cell of the
  badge's ring, Part › View › Badge, as the word is.
- **Its sizes** are tiny, small, medium and large, shown for a face. Each sets the
  face's diameter and the end mill that cuts it. A size is the window's own button and
  no cell of the ring.
- **On the ring**, Part › View › Badge holds the six faces and the word, and in its
  first cell Open, 🤖 Emoji, ⚒ Print and ⚒ Cut. 🤖 Emoji stages the emoji's kind and
  asks Characters for one.
- **Made on** says what the badge is made on: Either, A printer or The router. It
  starts at Either, and this browser keeps the choice.
- **What is wrong with the badge as drawn** is listed under Made on, as the part says it
  for what is staged (`GET /parts/badge/problems`). A problem that is one machine's
  alone says whose it is, and is listed only for that machine or for Either. Every
  emoji starts with one of the router's. A control that a problem names is outlined.
  Nothing is refused for a problem: the badge is drawn as asked.
- **On the piece**, each problem listed has its box outlined on the piece's top and a
  ⚠ mark behind it, which opens to the problem's words. The mark stands clear of the
  piece, or of its badge in a set, so a click on the piece reaches the piece. A problem with no place of its
  own, a piece larger than its bed, is listed and not drawn.
- **⚒ Print** and **⚒ Cut** make the badge drawn on the first printer or router of any
  site that makes it, as ⚒ Make does, whatever is listed as wrong. That machine's Print
  or Cut window says what is wrong again under the slice or the toolpath: the problems
  that are that machine's, and those of either. ⚒ Cut is greyed for
  a word, which the router does not cut
  ([parts/badge](../parts/badge/README.md)).

**A set composed.** The Set window composes a part that is a set of items. `badge_set`
is the one part that says it is one (`GET /parts/{name}/set`), and the window knows no
badge: another part that says so is composed the same way.

- **Its fields** are the part's own that lay the set out, those that apply at its
  numbers: for `badge_set`, how it is made, its layout, its grid's columns, rows, emoji
  and fill, a ring's numbers, one plate's two words and whether its marks are engraved
  or raised, its gap, and for a joined piece its join and hold. The join's numbers are
  in Parameters.
- **Its items** are a button each, drawn as the grid where the set is one, its columns
  across. A page of them is shown at a time, whole rows of the grid, with ‹ and › and
  *1–12 of 24* under them ([Pages](#pages)). Choose an item by its button, or click it
  on the piece in the world. The chosen item is outlined on the piece, and the page
  holding it is shown. One plate's marks as listed have + and − to add one and remove
  the chosen one.
- **Items made for it.** A batch's or a joined piece's badges are its grid's cells, as
  many as its columns by its rows. One plate's marks from its two words are the words'
  ([parts/badge_set](../parts/badge_set/README.md#two-words)): type `LOVE` in
  **ring_word** and `HOME` in **centre_word** with the layout a ring, and HOME stands in
  the middle with L, O, V and E round it, each an item of its own. A text field spans
  the window, its name above it. An item changed here is held at its place, drawn
  dashed, and the others go on following the grid or the words.
- **at** and **turn** move and turn the chosen item: `at` in mm from where the layout
  puts it, `turn` in degrees about its own middle. Type them, or step them with the
  arrow keys.
- **The Badge window composes the chosen item.** Its head says which, as "badge 3 of
  3", and its fields are that item's. What is wrong is listed for that item in the
  Badge window and for the whole set in the Set window. One plate's mark can also be a
  **◇ Path**: its `d` is an SVG path's data, typed, or read from a file by **SVG
  file…** beside it. A plate of a batch of plates is composed as **◎ Plate**: its own
  middle word and ring, the ☺ beside the ring adding the character chosen at its end.

**A character chosen.** The Characters window is a palette of the characters a font
draws, to choose one from. ⊞ Windows or Panels › Part on the ring opens it, and so does
☺ beside a field that picks a character: a badge's emoji or its word, in the Badge
window and in Parameters.

- **Font** is the emoji font, or one of the fonts a word is drawn in.
- **Categories**, for the emoji font: All, **Recent**, the emoji taken last, **★**, the
  favourites, then faces, people, animals and plants, food, travel and places,
  activities, objects and symbols. An emoji's category is read from its Unicode name,
  or where it stands in Unicode. Recent and the favourites are kept by the server
  (`GET /characters/kept`), so a reload and another browser see them.
- **★ Mark**, while on, makes a character pressed a favourite, or takes its mark off,
  and hands it to nobody. A favourite is underlined in gold.
- **A page at a time.** The characters are shown a page at a time, with ‹ and › under
  them ([Pages](#pages)).
- **On the ring**, Panels › Part › Characters is Open, then ‹ Page, Page › and ★ Mark,
  each doing what its button does.
- **Find** lists the characters whose Unicode name has every word typed, the best
  first: `rocket` finds 🚀. An emoji pasted finds itself. The server does the finding
  (`GET /characters`), in one function that fuzzy search replaces later.
- **A character pressed** goes to the control that asked. An emoji replaces the field's
  emoji, and a letter is added at the end of the word. With no control asking, it goes
  to the badge the Badge window is on.

### Pages

A list that can grow past what a window holds is shown a page at a time, never one row
for each of many: the pieces of one part in the Site window, a set's items in the Site
and Set windows, and the characters of a font. Under the page, ‹ and › step it, and the
words between them say which, as *13–24 of 24*. How many go to a page is a setting:
**Pieces to a page** and **Characters to a page** ([Settings](#settings)).

**In the Site window**, the pieces of one part that stands more than once among the same
pieces are one row: the part and how many, as `chess_pawn ×16`. Choose the row to open
it on a page of them, and again to close it. A set selected says its items in its row,
as `set, 24 badges`, and its ▸ opens a page of them, each choosing its item as the Set
window does. A cell changed by hand says so.

### The windows that apply

**A window of the Part's that does not apply to the piece selected is greyed, and says
why.** Motion is for a part whose pieces move, the Badge for a badge, Set for a part that is a
set, Circuit for a part a circuit is kept beside, and Feedback for a piece that is made. The server answers
which apply to a piece (`GET /menu/windows?site=&path=`), and every place says its one
sentence, such as `dust_port declares no motion: its pieces do not move against one
another`.

| Place | What it does |
|---|---|
| ⊞ Windows and a stack's + | The entry is greyed, with the sentence in its tooltip. Pressed, the window opens all the same |
| The window's tab | It is greyed, with the sentence first in its tooltip |
| The window | It says the sentence in place of its own content. Feedback and Circuit keep theirs under it, since each lists every part's from a drop-down of its own |
| Panels › Part on the canvas ring | Motion's, the Badge's and Set's cells are greyed with the sentence |
| Part › View on a piece's ring | Motion, Feedback, Badge and Circuit are cells on every part of the parts folder, always in the same seats. One that does not apply is greyed with the sentence |

A greyed cell of the ring says the sentence when pressed and opens nothing, as every
greyed cell does. With nothing selected Motion, the Badge and Set are greyed. Feedback and
Circuit are not, since each opens on any part from its own list. The piece's own three
windows and the editor's are greyed the same way, by whether the piece has that block.

**The windows follow the piece selected.** The page says the selection once, as it
changes, and Motion, the Badge, Set, Feedback and Circuit follow it. Circuit shows the board
of the piece selected. Where the piece has none it lets go of the board it showed, and
says why. Feedback shows the cabinet of the piece selected, with two exceptions:

- A part asked for stays until another piece is selected. A print's end asks for one,
  and so do the window's own drop-down and its ring.
- While something typed in Feedback is not filed, it stays on its piece, and a line in
  it says which piece is selected.

With nothing selected each keeps what it shows.

Feedback and Circuit follow while in front, as the Badge does. Behind another tab, each
stays on what it shows, and is on the piece selected once it is brought forward. So a
window nobody is looking at does not come in front of its stack as pieces are selected.

### The windows of the page's own layout

**Site** has chips and the **Contents** tree. A chip, one for each System, Kind and
word beneath the level in view, opens its pieces at every depth. In the universe a
Kind's chip opens its ring. In Contents, a click selects a row, a double-click steps
in, and ⚠ marks a piece in a problem.

Site's own windows are tabs beside it, and Panels › Site reaches each too:

| Window | Shows |
|---|---|
| **Problems** | Its tab counts them. Each row selects its piece, at its level |
| **Pinned** | What is pinned in every site, each with its Remove or Unpin |
| **Jobs** | The site's jobs. A row opens its machine, and the drawer of the piece it made in Part › Feedback |
| **SCAD** | The site's SCAD, generated from the tree. It is not the part's [SCAD editor](#the-scad-editor) |

**Selected** shows the selected piece, in this order:

1. Its name, place and footprint. A field of the place is shown to two places at the
   most, and changes the place only when typed in.
2. A compound piece's Detail, and "⤵ Step into" for a piece with children.
3. Its part, with the staged changes' bar while it is edited
   ([below](#the-part-editor)).
4. Its Device line, where a board belongs: on a board, a printer, a piece that names a
   sketch, or anything a board is pinned to already.
5. What a camera or a picture's piece knows.
6. A machine's working volume and where that figure comes from. Selected calls it
   Build volume on a printer and Working area on a router. Under **Fitted** it lists
   what fills each of the machine's slots
   ([cnc.md](cnc.md#the-machines-size-and-changing-it)). Its end mill or its nozzle
   has windows of its own ([tool.md](tool.md#the-windows)).

A piece can keep numbers of its own *as built*: the numbers of that one piece in this
site, where they differ from its part's. In the part's editor, **⇩ Keep here** keeps the
staged numbers for the piece, and **The part's own** lets them go. The part's source is
not changed ([cnc.md](cnc.md#the-machines-size-and-changing-it)). A piece selected that
keeps numbers opens its editor at them, and its Set and Badge windows follow, unless this
tab has drawn the part another way.

**The tabs** below them are **Pictures**, the **Bench**, **Settings**, and the
**Machine** of the board opened.

- **One Machine is open at a time.** A printer's or a router's Machine opens with its
  **Print** or **Cut** window. While a journey is entered its stage chooses the
  windows, so the Print or Cut window does not open with the Machine.
- **Gather** (Panels › Pictures › Gather) and **the Airgap** (Panels › Airgap › Airgap,
  [airgap.md](airgap.md)) are tabs beside Pictures when asked for.
- **Lighting** is added by a site with a lighting rig ([lighting.md](lighting.md)).

**Loops**, and the bed's **Runs**, **Differences**, **Fixes** and **History**, belong
to the Machine's group and are closed until asked for, from ⊞ Windows or Panels ›
Machine ([control-loops.md](control-loops.md#the-loops-window),
[bed-shims.md](bed-shims.md#in-the-page)).

**The control pad** of an armed printer opens as a loud window of its own. Its tab
reads *🔓 Control pad*, and never the machine's name. Its ⇥ Put back, its tab's ✕, the
ring's Panels › Machine › Control pad, or disarming puts the pad back in the Machine.

**Instructions** lists what qmcp holds for apothecary, newest first. Each row shows
the instruction's words, where it came from, how far it got and what the act said. It
belongs to the Tools group and is closed until asked for, from ⊞ Windows or Panels ›
Tools › Instructions. Ctrl+Enter in the ring opens it. It asks qmcp again every two
seconds while an instruction is going, and only while the window is shown.

**What a reload keeps.** A window the page makes for the moment is left out of the
layout this browser remembers: a Machine and its sections, the pad, and the Tour docked
by its ⇲ or by Panels › Windows › Dock tour ([docked](tour.md#docked)). Every other
window is open again after a reload, where it was ([walkthrough
33](../walkthrough/33-windows-kept-over-a-reload.md)).

### Journeys

A journey is a path through the windows, a stage at a time (`apothecary/journeys.py`;
the plan is [journeys-2026-11-11.md](../governance/qm/project/plans/journeys-2026-11-11.md)). The
[Tour box](tour.md) is where a journey is chosen and stepped, and **Tour** in
the header opens it. ⚒ Make pressed on a journey of another site moves the box on. Choosing a journey lays out its view, where it can be now, and
enters the journey at its first stage.
[Walkthrough 39](../walkthrough/39-the-chain-a-stage-at-a-time.md) goes through every
stage.

The journeys are in the order of the chain the page manages.

| Journey | Its stages | What it hands on |
|---|---|---|
| **Design a part** (`design`) | 1 Choose, 2 Numbers, 3 Text, 4 Kept, 5 Ready | a part a machine can make |
| **Print a part** (`make`) | 1 Choose, 2 Slice, 3 See, 4 Print, 5 Measure | a job on the printer, and its correction |
| **Cut a part** (`cut`) | 1 Choose, 2 Toolpath, 3 See, 4 Needs, 5 Cut, 6 Measure | a job on the router, and its tool's allowance |
| **Calibrate a router** (`calibrate`) | 1 Choose, 2 Tiles, 3 Toolpath, 4 Cut, 5 Measure, 6 Kept, 7 Rotary | the router's tool allowance from its 😮 (`parts/router_emoji`) measured by hand ([cam.md](cam.md#measured-by-hand-fed-back)), and how far X, Y and the rotary's A move, from [the spacing between tiles](cam.md#the-spacing-between-tiles) |
| **Flash a board** (`board`) | 1 Pin, 2 Bench, 3 Flash, 4 Hear | a board that says what it runs |
| **Drive a machine** (`hands`) | 1 Deck, 2 Knobs, 3 Screens | a machine moved by hand |
| **Run a site** (`run`) | 1 Steps, 2 Members, 3 Audit, 4 Space, 5 Hour | a site in working order, and what each machine's hour held |
| **Watch a print** (`watching`) | 1 Tokens, 2 Mic, 3 Camera, 4 Home, 5 Square, 6 Print, 7 Heard | a print on printer_1 heard by joe and recorded by a camera, which alfred reads ([working-space.md](working-space.md#a-jobs-recording)) |
| **Read a drawing** (`drawing`) | 1 Board, 2 Picture, 3 Shapes, 4 Marks, 5 Models, 6 Pieces | shapes that stand up as pieces: parts, to design |
| **Feed a printer** (`extrusion`) | 1 Heat, 2 Mark, 3 Feed, 4 Measure, 5 Return | what printer_1 feeds of what it is asked, and what its retractions show, kept for it ([slicer.md](slicer.md#a-printers-extrusion-check)) |
| **Place a nozzle** (`first-layer`) | 1 Ladder, 2 Print, 3 Read, 4 Keep | printer_1's first-layer offset, read from a ladder of strips ([slicer.md](slicer.md#a-printers-first-layer-offset)) |
| **Level a bed** (`level`) | 1 Heat, 2 Probe, 3 Compare, 4 Measure, 5 Shims, 6 Print, 7 Fit, 8 After | the shims that level printer_1's bed on its mounts ([bed-shims.md](bed-shims.md#in-the-page)) |
| **Set up a machine** (`setup`) | 1 Stand, 2 Pin, 3 Ask, 4 Measure, 5 Keep, 6 Prove | a machine's numbers kept as it is built ([cnc.md](cnc.md#the-machines-size-and-changing-it)) |
| **Upgrade a machine** (`upgrade`) | 1 Changed, 2 Numbers, 3 Keep, 4 Stale, 5 Axis, 6 Prove | a changed machine's new numbers, what to measure on it again, and an axis fitted: the controller set for it, turned and zeroed |

*Design a part* has two worked examples, each with stages of its own
([tour.md](tour.md#what-it-takes-and-in-what-order)).

| Worked example | Its stages | What it hands on |
|---|---|---|
| **a badge** (`compose`) | 1 Pick, 2 Shape, 3 Make | a badge, a face, a word or an emoji, for Print a part or Cut a part ([above](#the-windows)) |
| **a hose** (`join`) | 1 Ends, 2 Adapter, 3 Ready | the adapter between two ends, for Print a part ([above](#presets-and-the-adapter-between-two-ends)) |

Each stage names the windows it brings forward and the windows it owns, in
`apothecary/journeys.py`. Only the tour lays out a journey's view.

- **Entering a stage** brings its windows in front of their stacks, and opens a closed
  one again. A stage is entered by its number, ‹ or ›, or ↻ for the stage the box is
  on.
- **A window of a board's Machine**, with no Machine open, opens the selected
  machine's. With none to open, the stage's other windows come forward.
- **A window chosen moves the box** to the stage that owns it, and moves nothing else.
  A window the page brings forward by itself moves nothing.
- **The address keeps the journey and its stage** (`?journey=make&step=slice`).

[The tour](tour.md#opening-it) says what a reload, an address and closing the box do.

## The part editor

Choose **Part › Edit** on a piece's ring to open its editor. Selected holds the piece
and the staged changes' bar, and the part's **Parameters** window opens under it.
[Walkthrough 04](../walkthrough/04-designing-a-part.md) goes through a change staged,
checked, applied and drawn.

The part has more windows of its own. Each is closed until asked for, and Panels ›
Windows › Part view lays them out together.

| Window | Holds |
|---|---|
| **SCAD** | The part's SCAD ([below](#the-scad-editor)) |
| **Variants** | Every saved variant, what can be done to each, the trash, and the compare |
| **History** | This tab's applies of the part |
| **Readiness** | Whether the part is ready to build |
| **Feedback** | The part's cabinet: a drawer for each piece made of the part ([cabinet.md](cabinet.md)) |
| **Circuit** | The part's board drawn from its circuit, or any circuit kept chosen from its drop-down, and what the readings filed at the bench say is wrong with it ([circuits.md](circuits.md#on-the-page)) |

### The parameters

Each parameter is a control that starts from what is drawn. A contested parameter comes
first, with its candidates as buttons.

A number has a slider and a box, kept in step, and the box takes any number typed. A
choice has a drop-down, a yes or no a tick-box, words a box, a vector a box for each of
its numbers, and a nested model a group of its own fields.

A number's step is the one the field states (a SCAD customizer's `[1:0.5:20]`), or one
for a field that says it is an integer. Otherwise it is a power of ten that crosses the
range in a hundred to a thousand steps. A field that declares a **unit** shows it.

**Parameters lays itself out for the room it has.** A field is one line: its name, its
control and its unit. Its caption is the line's tooltip, and is drawn under the field
that has the focus. It changes once a press is over, so a control under it does not move
between a press and its release. Where the window is wide the fields stand in two columns, or three.
While Parameters is the front of its stack, the preset, Apply and Revert are in its
pinned bar over the fields, and do not scroll with them. However short the window is
made, the bar keeps them whole and the fields give way under it. Behind another tab, the two
buttons are back in the bar of what is staged, in Selected.

**Parameters shows the fields that apply.** A part may say which of its fields apply at
its numbers ([parts-authoring.md](parts-authoring.md#hooks-for-a-part-the-scad-file-does-not-fully-describe)).
The badge shows a face's fields for a face and a word's for a word. Change its `kind`,
and the fields change once the check of what is staged has answered. A field that does
not apply is hidden and keeps the number it holds. That number is staged, applied and
saved with the others, and the field shows it again when it applies. Parameters says
nothing of a hidden field, so the bar can count a change that is not in view. A part
that does not say shows every field.

**The parameters and the SCAD are one draft.** A part's values are the top-level
assignments in its SCAD, read as
[parts-authoring.md](parts-authoring.md#in-the-page-the-text-is-the-truth) says.

- Moving a control rewrites its value in its line, and keeps the line's comment and
  range.
- A value typed in the text moves its control.
- A name the text does not assign yet gets its line appended.

The controls are the fields of the part's model, where it has one, then every other
parameter its text assigns.

**A computed parameter** (`wall = size * 0.1;`) shows the value the newest check gave
it. Moving it asks first. **Replace** puts the plain value in place of the expression,
and **Keep it computed** leaves it.

**A part in a submodule** (gridfinity) is edited as its overlay: the include of the
upstream file and the values set after it. Moving a parameter the overlay does not set
sets it in the overlay. **Upstream SCAD, read only** shows the upstream file.

**Some parts stay one way.** A part whose SCAD its Python generates (the snowplow) and
a made piece have controls that drive the model. The SCAD follows, read only.

**A part this OpenSCAD cannot build** (gridfinity on
[2021.01](openscad.md#what-openscad-202101-cannot-do)) says so as its editor opens, and
**Apply is off** from the start.

### The bar, staging and Apply

**The bar** of what is staged holds Apply, Revert, Undo, Redo and Ghost. It is pinned
at the top of Selected while the piece is being edited. Apply and Revert stand in
Parameters' pinned bar instead while Parameters is the front of its stack.

**Moving a control stages a value.** Its line is rewritten and nothing is drawn. Once
the controls rest, the text is checked, with its values against the part's own model.
The bar then says what is staged, whether the staged text is valid, and the envelope it
would make.

**Apply** renders the text with its values in it. When the result is not the saved
part, it is drawn in this tab only, as an applied variant: amber, not saved. The
address carries `?variant=`, so a reload or the link draws it again.

**Revert** is the one button that goes back, a step further each press:

1. While anything is staged, it puts the text drawn back.
2. Once nothing is staged, it reads **Defaults** and puts the part's own text back. A
   part's defaults are its SCAD as saved.
3. With the part's own text drawn and nothing staged, it is greyed.

Each step is an edit of the text, which Undo takes back.

**A failed render** is any error OpenSCAD says, even though it finished. It is drawn
greyed where the part stands, under a red flag that names the failing line. A failed
render is never a variant, and Save refuses it.

**Queued.** OpenSCAD runs a few renders and checks at once. One waiting its turn is
said to be **queued**, with how far back.

### Undo in the world

Ctrl+Z takes back the newest thing done in the world, and Ctrl+Shift+Z (or Ctrl+Y) puts
it again. The status line says what was taken back, or that nothing is left. The keys
act outside a box being typed in. With a part's editor open and a staged number to
step, they are the editor's Undo and Redo ([below](#undo-history-and-ghost)).

What is kept, as one list for the page (`apothecary/static/world_history.js`):

| Done | Undo does |
|---|---|
| A piece moved, by its arrows or a number typed in Selected | Puts it back where it was and keeps the layout |
| A camera turned or tilted, by its ring or its arc | Sends the aim it had before |
| A layer or a finer row shown or hidden, a depth changed, Only this, All, Reset | Puts every tick and the depth back as they were |
| A layer's colour or opacity set, or ↺ Own | Sends what the layer had before, which the server keeps for the site |
| A set of layers applied | Puts every tick and the depth back as they were |
| A set of layers saved | Forgets a new set, and keeps again the set it saved over |
| A set of layers forgotten | Keeps the set again |
| The Workspace's slider moved | Puts it at the frame set it showed before |

A new thing done empties what could be put again. Loading another site empties the
list. An act the server refuses stays in the list, and the status line says why. A
drag put back by Escape was never kept, so it is not in the list. Measure is a mode,
and showing or hiding it is not kept either.

### Undo, History and Ghost

**Undo** and **Redo** step the draft back and forward. They are the bar's buttons,
Ctrl+Z and Ctrl+Shift+Z (or Ctrl+Y) outside a box being typed in, and Part › History ›
Undo and Redo. They are the SCAD editor's own history, so the text and the controls go
back together.

- A slider dragged is one step.
- A control's moves are never one step with typing beside them.
- Revert, Defaults and a variant chosen are a step each.

**History**, a window of the part's, lists this tab's applies of the part, newest
first, a reload of the tab included. Clicking one draws it again from the cache of
variants.

**Ghost** is the tick-box beside Undo, and Part › View › Ghost. It shows what was drawn
before the newest Apply, faint behind what is drawn now.

### A variant drawn

**A variant is drawn where it stands.** It is placed at its piece by the bounds its
render measured as it rests.

- **Envelope.** Beside the envelope the part declares is what its drawn STL measures.
  When the two differ, the line turns amber and says by how much. A part drawn as it
  rests otherwise than it prints
  ([parts-authoring.md](parts-authoring.md#how-it-rests)) is never amber for the
  difference.
- **Below the floor.** A part reaching below the floor says how far. In the universe
  that is below the part's own z 0.
- **Footprint.** Selected's Footprint is what the variant drawn measures, with the
  declared one beside it.
- **Readiness and Slice.** The readiness checklist is of the variant drawn. Its fit is
  judged by what it measures the way up it prints, against the build volume of the
  printer pinned in the site. **Slice** slices it so, and its record names the variant.

### Work kept, and other editors

**Work is kept, per tab.** The tab's own storage keeps a part's SCAD as edited with its
values, and a made piece's or a camera's numbers staged and not applied.

- Each part's editor puts it back as it opens, staged, as a step of Undo.
- What the address draws stays drawn until Apply.
- **Revert** lets the work go.

Leaving the page asks first when numbers are staged and not applied, or SCAD is edited
and not rendered or not saved. Each part keeps its editor while another part is
selected: the SCAD's text, its undo and where it was scrolled.

**A made piece and a camera** have the same editor, for their own numbers: Edit, Apply,
Revert, Undo and Redo, and Fit.

### Presets, and the adapter between two ends

**Presets.** A part with [presets](parts-authoring.md#presets) whose numbers drive its
model, a part built by Python, has a **Preset** drop-down in Parameters, and Part ›
Presets › each on its ring. A part whose SCAD is the one draft offers none here yet.
Choosing a preset stages its numbers over the part's defaults, as a step of Undo.

**The adapter.** A part with one round end, a spigot or a socket (`dust_port`), has
**⇄ Adapter** in Selected, and Part › Adapter on its ring.

1. Press ⇄ Adapter. This end is kept at its numbers as staged, and **✕ Let it go** lets
   it go. The kept end is this tab's, held through a reload (sessionStorage).
2. Set the other end's numbers.
3. Press ⇄ Adapter again. The page asks the server for the adapter between the two
   ends ([connections.md](connections.md#the-adapter-between-two-ends)). The server
   derives it, or refuses and says why, and the end kept is still kept.

A derived adapter is chosen where it stands (the universe's `hose_adapter`). Its
numbers are staged in its editor and applied, and its Selected lists each end's fit.
Both ends are drawn beside it, and are not chosen by a click. Each Apply of the adapter
after that asks the server again. ⚒ Make then takes the adapter drawn to the first
printer that makes it ([Print a part](#journeys)).

The adapter made is this tab's. A reload forgets it and its two drawn ends, and the
adapter stays drawn as its variant.

## The SCAD editor

The part's SCAD is in its **SCAD editor**, a window of its own. It is the same draft as
the controls in Parameters. The part's own file is not touched.
[Walkthrough 06](../walkthrough/06-editing-a-parts-scad.md) goes through an edit, a
failing line and a save.

**Typing is checked, then drawn.**

1. Typing is checked 300 ms after it stops. A line OpenSCAD refuses is marked where it
   is, with its message. Nothing is rendered until the text reads.
2. About 300 ms after a check that passes, the edit is rendered as Apply renders, from
   the edited SCAD written beside the part.
3. The render is drawn as an applied variant.

A newer edit cancels a render that is waiting. Each render carries the editor's
version, and its answer hands the version back, so a render of older text is not taken
for the newer.

**Download SCAD** gives the SCAD as the editor has it, named as the part's own. With no
edit, it gives the draft the variant drawn was rendered from.

| Key | Does |
|---|---|
| F5 | Checks the SCAD now, and draws it as soon as it reads (in the editor) |
| F6, or Ctrl+Enter | Renders and draws: Apply (in the editor) |
| Ctrl+S | Saves a variant: Save (anywhere, while the editor is open) |

Outside the editor F5, F6 and Ctrl+Enter are the browser's.

**Opening it.** Part › View › SCAD editor opens the SCAD editor. Part › View ›
Fullscreen maximises its window over the windows. Escape in the editor, or the cell
again, gives the windows back.

### Saving a variant

**Part › Save** keeps the text as a variant in git, with its values in it. The variant
is a commit on `refs/apothecary/variants/<part>/<name>`, written without touching the
checkout, HEAD or the working tree.

**The name** is the one in the editor's *as* box. With the box empty, Save takes the
next free name. A name already saved is asked about first: Save again replaces it.

**After a save**, the Variants window lists the variant. The status line says what
making the variant the part's source takes, as the server words it:

- where the ref lives, with a fetch first when `APOTHECARY_VARIANTS_REPO` names another
  repository to keep variants in;
- that a merge brings its values with it. For a variant whose values are in a
  `.variant.json` beside its SCAD and not in its text, a merge does not apply them
  until the variant is saved again.

**A part in a submodule** (gridfinity) is saved as its **overlay**. The submodule is
never touched, and an edit of the upstream file itself is refused.

**A part built by Python geometry** (`badge_set`, the snowplow) is saved as a **numbers
variant**: its numbers alone, every value of its Parameters as staged, in
`<stem>.variant.json` on the variant's ref. Its SCAD is generated from them and is not
saved. The editor keeps its *as* box and Save, and Ctrl+S saves too. A merge of the
variant adds that file, which nothing reads: the part is still drawn at its own
defaults. Part › Save comes last in the part's ring, after Presets and Adapter, where
the ring has room for it.

### The Variants window

The part's **Variants** window lists every saved variant, newest first, each with
whether HEAD holds it. Choosing a variant's name in the list draws it, as Draw does. A
numbers variant is marked **numbers**, and its numbers are those that differ from the
part's defaults.

**Part › Variants** › a saved variant's name opens a ring of what can be done to it.
Each cell is also a button of the variant's row, under **⋯**.

| Cell | Does |
|---|---|
| **Draw** | Loads the variant: its SCAD into the editor with its values in it, checked and drawn. A variant whose values are in a `.variant.json` and not its text has them written in when it is read. A numbers variant has its numbers staged over the part's defaults and applied, and the SCAD they generate shown |
| **Rename**, **Duplicate** | Under the name typed in its row's box |
| **Saves** | Each save, newest first. An earlier save's **Restore** restores it as a new save, and the history keeps what came between |
| **Compare** | Draws the variant beside another, overlaid or side by side: what is drawn, the part's own, or another saved variant. It gives each one's measured size, every number that differs and what the SCAD changes |
| **Delete** | Moves the variant to the trash (`refs/apothecary/trash/`) |

**The trash** is Part › Variants › Deleted, and the Deleted fold under the Variants
window's list. A deleted variant's **Restore** brings it back. Its **Forget** deletes
it for good, and **Empty** deletes them all. Forget and Empty are chosen twice.

**What was made of the part** is in the same list. Under each variant are the pieces
printed or cut of it. Above Deleted is **Made of no saved variant**: the pieces of the
part's own text, of an edit or numbers never saved, or of a variant since deleted.
Choosing a piece opens its drawer in **Feedback**
([the cabinet](cabinet.md#in-the-page)).

### What has no editor

- A part built by Python geometry shows the SCAD its geometry generates, read only. Its
  Save keeps its numbers, as a numbers variant.
- A made piece shows its few lines, read only.
- A camera has none.

The routes are `/parts/{name}/draft/check`, `/draft/render` and `/saved`, in
`/openapi.json`.

## Settings

**Settings** holds every shortcut and navigation setting of the page, and how its
windows look. ⊞ Windows › Settings and the canvas ring's Panels › Tools › Settings open
it.

Each row's ↺ puts it back to its default, and **Reset all** puts every one back. A
change applies at once, with no reload.

Under the shortcuts, **Keys the page holds** lists the keys no shortcut can be given,
each with what it does: Escape, `~`, `?`, the arrows, undo and redo among them. They are
said there and not set.

| Setting | Default | What it is |
|---|---|---|
| Open the ring | `m` | Opens the ring on the selection |
| Open the canvas ring | Shift+M | Opens the canvas ring, whatever is selected |
| Ring: right-click with | Ctrl | The modifier held with a right-click to open the ring: Ctrl, Alt, Shift or Meta |
| Step in | Page Down | Steps into the selected piece, or what the middle of the view shows |
| Step out | Page Up | Steps out to the level above |
| See-through windows | `o` | Makes the windows see-through, and solid again |
| Projector: mark the bed | `c` | On the projector page ([projector](projector.md)): lays the four markers over the bed, or takes them off |
| Projector: mark a plane above | `u` | On the projector page: marks the second plane, the top of a piece of known thickness laid on the bed |
| Automatic zoom | on | Whether the wheel pushed on past the limit steps at all |
| Stepping in | on | Whether it steps in |
| Stepping out | on | Whether it steps out |
| Resistance | 500 | How much scrolling past the limit it takes before a step; a wheel's notch is about 100 |
| Nearest | 0.08 | How near the pieces of a level the camera may come, as a fraction of the level's size |
| Farthest | 8 | How far out of a level it may go, as a multiple of the distance that frames the level |
| See-through | off | Whether the windows are [see-through](#the-windows) |
| Opacity | 60 | How opaque a window is while see-through, in per cent: 10 to 90 |
| Pieces to a page | 12 | How many of one part's pieces, or of a set's items, the Site and Set windows show at once |
| Characters to a page | 96 | How many characters the Characters window shows at once |

**A shortcut's field** takes the next key pressed, with Ctrl, Alt, Shift or Meta if
they are to be held.

- A key that another shortcut holds is refused, whether the shortcut is one of these or
  one of the page's own [keys](#keys). Escape lets go of the field.
- A shortcut is matched by the key it prints and by where the key sits on a US
  keyboard.
- A letter is matched with Shift said or not, so Caps Lock changes nothing.

**Where they are kept.** The settings are kept in this browser's storage, under one key
(`apothecary.settings`), and only those that differ from their defaults. A browser that
keeps nothing starts from the defaults, and a change holds until the page is left.

## Keys

| Key | Does |
|---|---|
| `m` | Opens the ring on the selection |
| Shift+M | Opens the canvas ring |
| Page Down | Steps in, while the world has the keys |
| Page Up, or Backspace | Steps out a level, Page Up while the world has the keys |
| Arrows, Shift+arrows | Pan, and turn, the view, while the world has the keyboard's focus. At the universe's own level the arrows turn the sphere |
| `~` (or the key left of 1) | Shows the world alone, or every window back |
| `o` | Makes the windows see-through, or solid again |
| `P` | Takes a picture, with a camera selected |
| `?` | Shows or hides the hint bar |
| Escape | One thing a press, as [the world](#the-world) lists. In a Settings field it lets go of the field |
| `f` | Frames the selected piece, as drawn, Selected and its editor kept open (Part › View › Fit); with nothing selected, the level |
| Shift+F | Frames the level, whatever is selected (View › Fit) |
| Ctrl+Z, Ctrl+Shift+Z or Ctrl+Y | Undoes and redoes the part editor's staged numbers (Part › History) |
| Ctrl+S | Saves the variant, anywhere, while a part's editor is open (Part › Save) |
| In the ring: 1-9, arrows, Enter, Space, Backspace, letters, Tab | As [above](#the-ring) |
| In the SCAD editor: F5, F6, Ctrl+Enter | As [above](#the-scad-editor) |

[Settings](#settings) gives `m`, Shift+M, Page Down, Page Up and `o` other keys. One
check decides for every key:

- No key acts while typing is going into a box, a drop-down or the SCAD editor.
- No key acts that the focus takes itself. A slider keeps the arrows, Page Up and Page
  Down. A button keeps Enter and Space.
- Ctrl, Alt, Shift or Meta held rules Backspace out.

Ctrl+Z in a box, or in the SCAD editor, is that box's own undo.

## How numbers are written

Each kind of number has one form, from `apothecary/static/format.js`, in every window.

| Number | Written |
|---|---|
| A heater, actual over target | `23.1/200°` |
| A lone reading | `23.1°` |
| A time of day, 24 hours | `11:53:53` |
| A time of day with its day | `2026-11-18 11:53:53` |
| How long a time takes | `4:52`, and `1:02:09` past an hour |
| A size in millimetres | With its unit, no trailing zeros and at most three places: `101.5 mm`, `46 × 46 × 101.5 mm` |
| A position | `X0.0 Y0.0 Z0.00` |

The status line names a ring cell it was asked by as `Home all (⌗494)`, and a refusal
as `Home all (⌗494): why`. The world's badge keeps its own short reading (`210°/60°`).
