# The viewer

`apothecary serve` serves one page, the viewer: a three.js world that zooms
through a site's tree at any depth, with its panels as windows beside it and a
ring that holds every verb by address. This page describes the page's own
controls as they are. The loops through them are walkthrough pages
[03](../walkthrough/03-a-picture-to-a-print.md) to
[06](../walkthrough/06-editing-a-parts-scad.md); boards and printers are in
[firmware.md](firmware.md), the slicer in [slicer.md](slicer.md).

| Address | Opens |
|---|---|
| `/viewer` (or `/`) | the garage |
| `/viewer/sites/<name>` | a site: `garage`, `datum_core`, `theatre`, or `apothecary`, the universe ([below](#the-world)) |
| `/viewer/parts/<name>` | the universe, stepped into that part |
| `?focus=<path>` | stepped into that piece |
| `?panel=bench` | with the Bench in front (`/firmware` redirects here) |
| `?machine=<port>` | with the Machine of the board on that port open (`/firmware/monitor?port=` leads here) |
| `?variant=<part>:<key>` | with that applied variant of a part drawn, as Apply left it |

## The header

Left to right, one row:

- **The view banner**: where you are, as one trail,
  `🧪 Apothecary › garage ▾ › cnc_router › frame_system`.
  - **The first crumb is the universe**, and the page's heading. From a site
    it goes to the universe, the site's piece selected there, and Back
    returns; in the universe it goes up to its own level. Its tooltip says the
    page is a prototype under an unratified record. At the universe the trail
    is this crumb alone, then any part stepped into.
  - **The site's crumb** is the site in view. Its name goes up to the site's
    own level. Its ▾ lists every site but the universe, ● the one in view;
    one chosen is loaded and put in the address, `/viewer/sites/<name>`, so a
    reload or a link lands on it and Back returns to the one before; the old
    site's focus, Machine and variants stay with it. At the site's own level
    its name opens the same list.
  - **Each piece stepped into** follows. A crumb steps out to its level; Page
    Up or Backspace steps out one. The status line says what was stepped out
    of, and a crumb says where to. This part alone gives way on a narrow
    page: its start is cut, and the level in view stays.

  The first two crumbs are links, so a new tab opens from either. The banner,
  Site in the canvas ring, a step into a site's piece in the universe or out
  of a site's own level, ⚒ Make naming a machine in another site, a link and
  Back are the only ways the site on screen changes: no other verb switches it
  as a side effect. The address names the site chosen at once, so Back works
  while it loads; the site on screen -- the world, the banner, Site, its boards
  and machines -- stays the one before until the next has loaded, then changes
  all at once, and a Machine opened meanwhile closes with the site it was of.
  Only the site asked for last lands: chosen again, or Back pressed, while one
  loads, the one left answers nothing when it comes. The first crumb pressed
  while a site loads steps out of that site, the one the address names. A picture's view or a
  take-back in another site names that site and leaves the screen where it is.
- **⚒ Make**, after the banner, wherever the piece selected,
  or else the part stepped into, is a part or a piece made from a picture -- not a
  board, a machine, a camera, or a thing bought whole and drawn as it is, its part
  tagged `bought` (the Stream Deck +, the webcam) -- (on a
  narrow header it gives way before the banner does): it names the part and
  the machine it makes it on -- the first of every site's machines that make it
  (`GET /sites/{name}/makers`): for a part that says how it is cut, a router
  first, whatever else is plugged in; then one whose board is connected where it
  was pinned last, then this site's -- and that machine's site when it is
  another. Pressed, it opens that
  site, the machine's Machine with its Print or Cut window in front, chooses the
  part under **makes** (in another site, by its name) and slices it or writes its
  toolpath, as the variant drawn where one is applied. That variant goes with
  the part to the machine's site, whose address then names it, so the Machine's
  **Slice** or **Toolpath** pressed there again makes the same variant, not the
  part as saved; then it lays out the
  Machine view round the machine, framed in the world, so the Machine's head
  stands beside its Print or Cut and nothing a site opened on the way is left
  taking the world's room (in a journey, the journey's step lays out its own
  windows). Nothing is armed, started
  or sent: ▶ is a person's. A printer makes any part but a board or a machine; a
  router, a part that says how it is cut; a piece made from a picture is made on
  its own site's printers. For another machine, open it: its **makes** offers
  every part.
- **⚙ View**: how the page looks: the views, windows laid out together for one
  kind of work ([below](#the-windows)), then how the world is drawn
  ([below](#how-the-world-is-drawn)).
- **⊞ Windows**: see-through's switch, then every window by its group, ●
  open and ○ closed ([below](#the-windows)); a window chosen opens, or comes in
  front. [Settings](#settings) is one, under Tools.
- **Tour** opens the tour's box over the page, pressed again closes it and leaves its
  journey, the windows where they are ([the tour](tour.md)): the one place a journey is
  chosen and stepped, each stage's windows laid out as the page is taken there ([below](#journeys)).
  The ring's Panels › Windows › Tour holds it and its buttons.
- **Docs** opens the documentation in a new tab, the world left where it
  was: the guides, and from its bar the walkthrough's index (`/walkthrough`),
  its pages in order; the bar of every page links the README, served at `/README.md`. The ring's Panels › Tools › Docs opens the same.
- **⌗ Ring** opens the ring for the chosen piece, as `m` does; its tooltip names
  the key and the modifier Settings gives the ring.
- **The validity count**, "Layout valid" or the number of violations: a click
  brings Problems, beside Site, in front, and the status line says how many the
  layout has and that a row selects its piece -- or, with none, that whether a part
  is ready to make is its Readiness, under Part.

Under `apothecary serve --simulated`, one quiet line above the header says its
machines are simulated -- a printer, a router, an ESP32 and a lighting console, scripted
firmware tools, a state folder of their own -- and how to reach the real ones:
`apothecary serve` without `--simulated`.

The status line is the bar along the bottom: every verb says there what it
did and what comes next, with the address of the ring cell that does it,
`(⌗98)`. A refusal names the cell first, then why: `Y+ (⌗7728): control is not
armed`, whether the ring greyed the cell or the verb met the refusal. It is announced to a screen reader as it changes. Over the world, the
depth ladder has a tick per level, and the hint bar names the essentials -- a
click, stepping in and out, panning, the ring -- in one line, and fades once
they have been used (`?` shows it again); it names the keys and the modifier
Settings has. [Settings](#settings) is the reference for every binding.

## The world

A still click -- pressed and let go without the pointer travelling more than a
few pixels -- selects the piece it lands on; on empty space it lets the
selection go. A drag of any button selects nothing: it is the view's. A
double-click, Page Down, or scrolling in past the edge of what is framed steps
into a piece; Page Up, Backspace, or scrolling out past the edge steps out. A
selected piece wears move arrows: dragging one moves it, snapped to a 50 mm
grid while Snap to grid is on. A picture dropped on a structure, or pasted, is
pinned there; on empty canvas, at the floor.

**The right button is the camera's.** A right-drag pans. A still right-click
re-centres the view on the surface under the pointer: the point the view turns
about moves there, gliding, and the camera keeps its distance and its angle, so
the next turn turns about what was clicked. On a badge it re-centres on what
the badge stands for; on empty space it does nothing. Neither selects anything
or opens the ring. Ctrl+right-click opens the ring ([below](#the-ring)), heard
before the view so it never turns it.

| Pointer | Does |
|---|---|
| Click | Selects the piece under it; on empty space, lets the selection go |
| Double-click | Steps into the piece under it, as deep as it is drawn |
| Drag | Turns the view about the point it looks at |
| Right-drag, or Shift and drag | Pans |
| Middle-drag | Dollies |
| Right-click | Re-centres the view on the surface under the pointer, or on a badge's piece; on empty space, nothing |
| Ctrl+right-click | Opens the ring at the pointer (the modifier is Settings') |
| Wheel | Dollies in and out; pushed on past the limit, steps a level in or out (automatic zoom) |
| A finger: drag, two fingers, tap, a still long press | Turns; dollies and pans; selects; opens the ring |

**Stepping in** goes into the piece named -- the one double-clicked, or the
ring's -- else the selection, else what the middle of the view shows, walls
passed through as a click passes them; as deep as it is drawn. The status line
says which, and why. Stepping out lands on the piece left, selected. Inside a
piece the world draws what it holds, not the piece: stepped into the workbench,
its frame is drawn. A piece that holds nothing is drawn itself.

**A machine is its part, its pieces inside it.** A piece drawn as a part it
names, with pieces of its own inside it -- the router, a printer -- is drawn
itself too: stepped into, its part stands whole, with its working volume and
its board's badge and nothing else of the site, and the view frames it. Its
pieces are drawn inside it as any level draws its pieces -- outlined, under
View's Detail, opened by Site's chips -- and are Site's rows. A click,
a double-click or a drop that meets the part and a piece of it on the same ray
takes the piece, so a double-click on the printer's electronics box steps into
its `frame_system`, where the piece's own contents are drawn and the machine
is not; the part answers only where no piece is behind it. A click on the part
selects the machine: its part, its Device line with the pin and what the board
last said, and the pieces inside it by name. There it has no Detail and no
"⤵ Step into", wears no move arrows, which are a piece's at the site's own
level, and a double-click on it says it is already the level in view.
`?focus=<machine>` arrives there with it selected.

**Apothecary is the universe.** The site `apothecary` is a sphere of nested
shells, the orbitals of complexity. Every registered part is a leaf on the shell
its composition depth gives it: a part built from no other registered part is on
the innermost, and each shell outward holds the parts compounded from those inside
it. Depth is read from a part's SCAD `include` and `use` of another registered
part and from sites that hold one part in another, and a part's own `parts` list
in `part.json` wins ([parts-authoring.md](parts-authoring.md#what-a-part-is-built-from)).
The shells are dense, so none is empty, and each stands clear of the one inside it.
A leaf carries its part's category, and on a shell the parts of one kind -- their
category's ([facets](#layers), `apothecary/facets.py`) -- sit together, a cluster in one
piece of the shell; a part stands as nearly under the
part built from it as its shell allows, and a part several are built from stands
under the first of them by name, so its cluster gathers under theirs
(`apothecary/orbitals.py`).
A leaf faces outward, its up along the ray from the middle; the tree gives each
node its `shell`, its `depth`, its `built_from` (the parts it is built from, by
name) and its `turn` (`[rx, ry, rz]` degrees, OpenSCAD's rotate order, null for a
node not turned). Every other site is one piece, upright
on the shell outside the parts'; a site added while the server runs gets its piece
there and moves no part unless it nests one part in another, which moves that part to
the shell its new depth gives it, and taking the site away moves it back, with no restart
(the depths are read again only when what the sites nest has changed); the universe does
not hold itself. The layout is made
again each time the universe is drawn, so a piece moved by hand returns. The page
frames the whole sphere from outside, draws no floor grid there, and the camera may
travel inside it. At the universe's own level it draws the orbitals
(`apothecary/static/orbits.js`): each shell's three rings, faint, in the shell's
colour, the same three planes for every shell so the shells' rings nest; round each
kind's cluster on a shell, an outline in the kind's colour, as wide as its
largest part needs, so on a crowded shell two outlines may cross where large parts' clusters
meet; and from a part to
each part it is built from, a faint line. None of them is a piece: a click passes
through them, and they hide nothing. Each shell wears a label at its top, in its
layer's colour and in the words of this section (`Shell 0 · built from nothing`, `Shell 1 ·
built from those inside`, and `· sites` outermost), the words its row in Layers says too, and each cluster's outline a label with
its kind's name, and its shell's where the kind has clusters on more than one
(`Cameras · shell 1`); the labels are the size of the page's text at any distance, hung from
the highest point of their loop on the canvas, laid clear of one another, of the pieces drawn
and of the hint and the depth ladder as the measurement's are laid (`layLabels`,
`apothecary/static/measure.js`), and a label with no clear place is left out rather than
laid over another; they are drawn only for the side of the sphere the eye sees, and belong
to the layer they name, so hiding it hides its label. They are no piece and no hit, and a
part stepped into has none.
A piece is named at any distance: the one nearest the pointer, within a few pixels, and
the one selected each wear a small badge with the part's name (the page's badges,
`apothecary/static/anchors.js`); the badges take no click, and the selected piece's name
rises above any label of its measurement it would cover. Each shell's sphere is also drawn as
its edge, the circle the eye sees it end at (`limbOf`), faint in its layer's colour, so the
shells nest at a glance from outside; it is no filled surface, so nothing inside is tinted,
and from inside a shell its edge is not drawn. Each is drawn while the layers it is drawn for
are shown, an outline while its shell and any of its kind's categories are, a line while
both its parts are; and a still click that meets no piece and lands on a ring or an
outline opens that layer's ring ([Layers](#layers)) where it landed, an outline its
kind's, as Ctrl+right-click there does. A part stepped into is drawn as it is made, upright and not turned
as the sphere stands it, on a grid laid under it. A site's piece is drawn
in miniature: its site's top-level pieces as boxes, coloured as the site
colours them, a wall faded, scaled to fit and never larger than they
are, from the site as it stands. Nothing is rendered to draw one. It is not to
scale beside the parts, so Selected says it is a site and how large the site
really is, and offers "⤵ Step into"; it has no parameters and wears no move
arrows. A double-click on it, Page Down, or that button opens its site as the
banner's site crumb would, so Back returns. Page Up or Backspace at a site's
own level goes to the universe, as the banner's first crumb does, the site's
piece selected there. The wheel steps within
a site and never from one to another. A building is left out of the shells while a
site's piece stands for it: the theatre is the theatre site's.

**Automatic zoom** is the wheel's step: once the camera is as near the level's
pieces as it may come, or as far out, more scrolling the same way adds up, and
past the resistance the view steps in or out. A trackpad's momentum is not a
push: what scrolled past the limit is forgotten after a quarter of a second
without a turn of the wheel, and nothing steps for a moment after a step.
Whether it steps, each way, how much scrolling it takes and where the limits
sit are [Settings](#settings).

**The world takes the keyboard's focus** -- a press in it, or Tab to it, a ring
round it for the keyboard's hand. While it has it, the arrows pan the view and
Shift+arrows turn it, and Page Up and Page Down step out and in; with nothing
focused after a press in the world they step too. Anywhere else Page Up and
Page Down scroll, as the browser does.

**Escape** does one thing a press, the first that applies: folds ⚙ View; puts a
drag of the move arrows, or of a camera's turn ring or tilt arc, back where it
began, nothing saved; then lets go of the selection. The ring, the SCAD editor's
window maximised and the picture chosen in Pictures take their Escape first, and a
box being typed in keeps its own.

**Walls are drawn faded**, whatever is in front of them: anything whose
category is `wall` is see-through, and a click passes through it to what is
behind or inside. A wall is solid while it is selected. To pick one, tick
⚙ View › Select walls (the ring's View › Select walls), which is the Building
System's Selectable tick in [Layers](#layers), or click its row in Site's
tree, which works either way.

**Badges** stand over things in the world, their words shown on hover or
while their thing is selected; three or more that overlap fold into one,
"×N", whose card lists them. A board's ⚡ stands beside its machine's tool mark
(the nozzle's cone and cross, a router's tool) rather than over it, at its own
height, once the mark is drawn half as wide as the badge or more: stepped into a
printer, the head is not hidden under its board's badge; from further off the
badge keeps its own spot. The cone stands at the tool's tip, inside the drawn head
that carries it, and is drawn over the head and over what is seen through (a bed
reading's mesh), so it is seen.

| Badge | Over | A click |
|---|---|---|
| ▣ | a picture lying where it was pinned: its host or the floor, the file, its shapes | selects the host, or the floor |
| 📷 | a camera: its device, its lens, where its next picture lands | selects the camera |
| ⚡ or 🖨 | a pinned board: a devkit's state, or a printer's state and readings; armed, red, with the time its arm has left, however it was armed | selects the machine and opens its Machine |

A badge passes the right button to what it stands for: a still right-click on
it re-centres the view there, and Ctrl+right-click opens that piece's ring (the
floor's, and a ×N's, the canvas ring).

A part applied as a variant ([below](#the-part-editor)) is drawn with amber
edges and an amber dot: an applied variant, not saved.

## How the world is drawn

⚙ View folds out, under its views ([the windows](#the-windows)), the controls
below, each named as its cell of the canvas
ring's View is, which adds **Fit**: frame the pieces at this level (Shift+F;
`f` with nothing selected).

| ⚙ View, and the ring's View | Does |
|---|---|
| Snap to grid | Snaps a dragged piece to a 50 mm grid (on at first) |
| Detail: Full, Black box, Dot | How much of each compound piece to draw: its real geometry, its bounding box, or a marker. Leaves are always drawn in full, and so is a machine stepped into; Selected's Detail overrides it for one piece |
| Outlines | Outlines each compound piece's whole extent, so a subassembly reads as one thing (on at first); a machine stepped into, the level's own piece, has none |
| Select walls | A click in the world picks a wall again, until the page is left (off at first) |
| Depth (the ring's View › Depth) | One to four levels below the level in view, drawn and reached by a click, and One less and One more, the Layers window's stepper, which goes to eight |
| Layers (the ring's View › Layers) | A ring of the site's layers ([below](#layers)): Window opens the Layers window, beside the world (the menu has no item of its own for it, and ⊞ Windows lists it), then each layer's own acts |

None of the first four is remembered: a reload starts from the defaults.
The depth and the layers are kept by this browser, as [Settings](#settings) are, a
window of its own.

### Layers

How deep a click reaches, and which layers are drawn and which a click can
select, are one choice (`apothecary/static/pick_scope.js`), made in the **Layers**
window, beside the world, which opens closed and leaves Site's rows in view, and
read in two places: where a click asks what is under it, and where the world is
drawn.

**Depth** is how many levels below the level in view are drawn and reached. At 1,
the first, a level is its own pieces, each a single piece however much it holds;
at 2 each piece that holds pieces draws them inside it too, and a click on one
selects it -- the piece around them gives way to a piece of it on the same ray, as
the part of a machine stepped into does. The pieces a chip of Site's opens are drawn
at every depth, as before.

A **layer** is a set of things the world draws, with a **Shown** tick and a
**Selectable** tick, selectable always within shown: hiding a layer clears
Selectable (and showing it restores what was chosen), ticking Selectable shows it.
The window's rows are the layers of what lies beneath the level in view, the pieces'
in the order of their facets (`apothecary/facets.py`): Systems,
then Kinds, each over its categories, then words.

| Layer | Is | Ticks |
|---|---|---|
| Shell N | The parts laid on shell N of the universe's sphere, 0 the innermost and the sites outermost; a row for each shell the loaded site has, worded as the shell's label in the world (`Shell 0 · built from nothing`) | Shown, Selectable |
| A System | A site's pieces in that System, the walls the Building System's | Shown, Selectable (walls start unselectable: View › Select walls is this tick) |
| A Kind | A heading over its categories' rows, no layer itself: its ticks are set when every one of its categories' is, half set when some are, and set or clear them all | Shown, Selectable |
| A category | The parts of that category, beneath its Kind: the universe's, and a site's parts standing loose; and a site's piece whose word is a kind's category (datum_core's enclosure) | Shown, Selectable |
| A word | The pieces of a word neither facet holds, a picture's | Shown, Selectable |
| Alignment grid | The machines' build-volume boxes, drawn in the layer's colour, and the floor grid, drawn in faint greys that are no layer's colour; Shown hides both | Shown |
| Machine buttons | The badges a machine wears in the world | Shown |
| Measure | Dimension lines on the selection -- a part's piece's dimensions, each read against its design -- and a click that drops a point to measure between and reads the diameter or the wall under it, or picks a dimension by its label ([below](#measure)) | Shown (off at first) |
| Bed mesh | A machine's bed reading, the relief laid over its bed: a printer's bed mesh, a router's table map ([A machine's frame](#a-machines-frame)). Hidden, a reading taken or shown afterwards is hidden too, until the tick is on again | Shown |

**Each layer has one colour**, from one table (`apothecary/layer_colours.py`) the
server sends with the site (`layer_colours`, beside `tree`), so the page writes none of
its own: a System's or a category's pieces are drawn in it, the build volumes in the grid's (the floor grid's lines are the faint greys a floor is drawn in, and the row says so), the
measurement in its own, a bed reading's corner posts in the bed mesh's yellow (its relief
keeps the blue-to-amber of its heights), and a machine's badges wear the Machine group's,
which is the machine buttons' layer's. A System's, a Kind's and a category's are the facets' tokens,
a category a shade of its kind's. A word nobody wrote down, a picture's, takes a
colour from its name, the same every time. The Layers window's rows wear their layers'
colours, a legend, and a tick, the stepper's - and + and Reset each name in their tip
the address of the ring's cell that does the same.

**Each layer has a ring of its own**, under the canvas ring's View › Layers: Window 8
(the Layers window), World 6 (the grid's, the machine buttons', the measurement's and
the bed mesh's rings, so the bed mesh is shown or hidden by View › Layers › World › Bed
mesh › Shown), Reset 2 (the window's Reset), then the layers of what lies beneath the level in
view -- Shells 4 in the universe, then its Systems, its Kinds and its words -- listed as
the window lists them, more than eight grouped as any list is. A Kind's ring holds Shown
and Selectable over all its categories, its heading's ticks, then each category's ring.
A layer's ring wears its colour, and holds what its row does and two acts over its set
(the shells, the pieces' layers, or the grid, the machine buttons and the bed mesh):

| Cell | Does |
|---|---|
| Shown | Shows the layer, or hides it: the row's Shown tick |
| Selectable | A click picks what it draws, or passes through it: the row's Selectable tick (a shell's, a System's, a category's and a word's) |
| Only this | This layer shown and the others of its set hidden, what was chosen selectable kept |
| All | Every layer of its set shown |

The measurement's ring has Shown alone: it is a mode. The ring, the window's ticks and
the world read and write the one choice, so whichever is used, the other two follow.

A piece is on its shell's layer and on one more, sent with it (`layer`): its System's,
else its category's -- its part's, or its word's -- a piece inside a part being of that
part. The bench's boards are `electrical` parts and the wiring is the Electrical
System's: two layers. A piece is drawn only if every layer
it is on is shown and picked only if every one is selectable. A layer not shown is
neither drawn nor hit; a layer not selectable is drawn, and a click passes through
it to what is behind, which is how an inner shell is reached from outside the
sphere. A row in Site's tree selects any piece whatever the layers say. Each change
is said on the status line. Everything starts shown and selectable, walls aside, at
depth 1; **Reset** returns to that. What differs is kept by this browser, except
Select walls and Measure, which are the page's session's.

#### Measure

Ticking **Measure** (the Layers window's last row, or the ring's View › Layers › World ›
Measure › Shown) lets a person read any dimension in the world. A
measurement is a reading of the model and of the mesh drawn, not of the made part: a
printed part differs by what the printer does, and what calipers read of a made piece is
typed onto the part's dimensions ([below](#measure), *A made piece, against its design*).
Every number says where it comes from.

- **The selection reads its size.** The selected piece wears a dimension line along
  each of its own axes, a few pixels thick in the measurement's colour whatever the
  distance, and the length written past the line's far end, in millimetres, at the
  size of the page's own text, each label kept clear of the others and of every
  line's end. A turned piece is measured along its own axes, not the world's, and
  its world box is said beside it; a part on the universe's sphere stands as the
  layout turned it, so its turn there is not said as its own. The source is written on each label
  and in the reading: the part's *declared footprint*, the *envelope of its pieces*
  (a piece with no footprint of its own), *the drawn mesh, as loaded* (the STL's own
  bounds, once it is in) or *a stand-in box* where nothing is declared. The two main
  sources can differ, and where the mesh is what is drawn the reading gives the declared
  footprint as well. A machine drawn as its pieces is measured whole, its moving pieces
  with its still one, wherever its tool has them, and says so. A machine also reads its
  working volume from its frame, saying whether its controller or the site gave it. A site's piece in the universe reads
  the miniature drawn and says so, with how large the site itself is. A piece that is
  not drawn here has nothing to measure.
- **Any two points.** With Measure shown, a click in the world drops a point on the
  surface, and a second click another; the world draws the line between them and writes
  the straight distance and dx, dy and dz in the site's millimetres. On a piece of the
  universe's sphere, where the site's frame is the layout's, a point is given in its
  part's own frame, and two points on one piece their dx, dy and dz in it too. A point snaps to
  the nearest vertex of the face under it within 12 pixels of the pointer, and the
  reading says *vertex* where it did and *surface* where it did not, so a person
  knows how exact it is. A third click starts again from that point, and Escape lets
  the points go.
- **Between two pieces.** Where the two points lie on different pieces the reading also
  gives the clear distance between their declared bounds (the bounds of the box that
  contains each, in the site's axes), which is *touching* when they meet and *overlap*
  when they share volume. It answers whether one fits beside the other.
- **What is under the click.** A click also reads the shape under it, from the mesh
  drawn, which every part has (`apothecary/static/measure_features.js`), and says what it
  fitted and how well. What it reads is decided by the face under the pointer: a curved
  face reads a diameter, a flat face a wall, and the status line says in a line what was
  read and how to read the others (two points: the distance), never more than one line,
  the whole reading in the Layers window. There is no mode to choose.
  - *A curved face reads a round.* The faces around the click that turn about one axis,
    each beside the next across an edge that runs along it, are the round's facets. The
    axis is the direction every facet's normal makes one angle with: a right angle for a
    cylinder. The circle is fitted to the facets' vertices, seen along the axis. The
    reading says *hole* where the faces face the axis and *boss* where they face away;
    the diameter; how many vertices of how many facets it was fitted to, and whether they
    are the whole round or an arc of it; the axis and a point on it in the part's own
    frame; and the *residual*, how far the vertices stand from the circle, root mean
    square, 0.00 mm for a mesh drawn from a true cylinder. A faceted round's vertices lie
    on the circle and its flats inside it, so the diameter is *across its vertices*; where
    the figure across its flats, the regular polygon's inscribed circle, differs at two
    places, the reading gives that too, and a printed hole is nearer it. A round whose
    faces lean to its axis is a taper: the reading gives its diameter at each end, and the
    figure at its middle. It also reads the round's wall, from the click into what it is
    made of to the face beyond. The world draws a circle round the axis at the click and
    the line across it, labelled with its diameter.
  - *A flat face reads its wall.* From the click along the face's inward normal to the
    face that closes the piece behind it: the wall's thickness, and whether that face is
    parallel or how many degrees it is off. By the face's edge that cast can run down a
    wall that meets the face there (a hollow cube's top, by its corner, reads its side's
    height): where a step in toward the face's middle reads thinner, that is read and
    drawn beside it. Outward, across open space, to a face of the same piece that faces
    it: the gap, a slot's width. Each is drawn as a line, labelled.
  - *Two points read an edge and an angle.* Two points snapped to the two ends of one
    edge of the mesh, a line of mesh edges whose faces on either side do not lie in one
    plane, read as that edge, with the angle its faces meet at. Two flat faces clicked in
    turn read the angle between them, as a wedge's, and their normals'.
  - *Beside what the part declares.* A part that declares its interfaces
    ([connections](connections.md)), a socket's bore, a bolt hole, a spigot's outside,
    has the one on the same axis and the same way round read beside the mesh's: its name,
    type, figure and source, and how far the mesh's diameter at that place stands from it.
    The interfaces are declared in the part's own frame at its defaults: a mesh drawn from
    a variant says so, and a part drawn as it rests finds none on the axis.
  - *It cannot tell* where too few faces around the click turn about one axis (a steep
    cone, a sphere drawn as triangles, a blend), where the face under the pointer is narrower than
    two pixels at that distance, where a cast meets no face because the mesh is open, on a
    stand-in box, and on a machine drawn as its pieces where which piece was hit cannot be
    told. It says which, and gives no number.
  - *What a mesh cannot tell* is a printed part's real size: a printer closes a hole and
    swells a boss by what it does, and only the made part, measured, says by how much.
- **A made piece, against its design.** A part's piece selected wears its dimensions, what
  a person reads of a piece of it with calipers, as its cabinet says them
  ([cabinet.md](cabinet.md#dimensions)): its box's x, y and z along the selection's own
  lines, or, for a part that names a plan, each of the plan's features along the line its
  jaws close on, in the part's own frame. They are of the piece Part › Feedback has chosen,
  else the part's newest. A piece is the part as it prints, and the world may draw the part
  as it rests ([parts-authoring.md](parts-authoring.md#how-it-rests)) or as another
  variant: a side is marked as a dimension only where it is as long as that dimension was
  designed, and a plan's lines only where the part is drawn in the box it was sliced in;
  the reading names those read in Part › Feedback alone. A dimension's label clicked drops no point: Part › Feedback comes
  in front on that piece, the dimension's row is marked and given the caret, and the status
  line says what it is and its designed size. What calipers read is typed there and kept
  with Enter or Keep; the label then carries the reading and how far it is from the design,
  and the line and the label are drawn in the page's colour for within the piece's
  tolerance, or for outside it. The reading under the Layers window's rows names the
  piece, the tolerance and whose it is, and each dimension read.
- **A click measures while the layer is shown.** Measure is a mode: the layer being
  shown is the whole of the choice, because a click that sometimes selected and sometimes
  measured would be a surprise at the moment it matters, and a modifier would be a
  key to learn. While it is shown a click and a double-click select nothing and step
  into nothing; a piece is selected from Site's rows, which still work, so the
  selection can read its size beside the points. A right-click, the camera's buttons
  and the move arrows are as they were, and unticked, a click selects as before. The
  point goes where a click would pick, through the one pick path, so a layer a click
  passes through (a wall, a shell not selectable) is passed through by a measurement too.

Every line of a measurement is drawn where the eye sees it, and faint where something
drawn stands in front of it: a hole's circle seen through its part's outside, a wall's line
through the wall, read as behind. Its labels are drawn over everything.

The readings are text in the Layers window, under its rows, to read and copy, and each
change is said on the status line.

The world is the site's own frame, z up, turned onto the screen and never
mirrored: a part reads as OpenSCAD draws it, its engraved text the right way
round, and a picture lies on what it was taken of as it was taken. A part is
drawn as it rests, where it declares that: the footpedal stands on the bench
on its base, buttons up, while its STL lies on its button face, the way up it
prints ([How it rests](parts-authoring.md#how-it-rests)). The axes are
the site's -- red x, green y, blue z -- at its origin while the origin is on the
floor grid, else at the grid's middle; the grid lies on the floor under the
level in view, its lines on whole cells, where snapping puts things. A machine
stepped into has its grid on its bed instead ([A machine's frame](#a-machines-frame)).
A level is framed from its front right, above, from as near as 30 mm for a small
part, and View › Fit frames it so again; `f` frames a piece from the side the view
is on.

The world is drawn only when something in it changes -- the view turned or
easing to a stop, a piece or its colour, the handles, the window's size, a live
camera's video, a texture arriving, a printer's nozzle moving -- so a machine
drawing in software, without a GPU, idles between them and answers typing at
once. A view left alone stays exactly where it is: what the orbit's arithmetic
rounds away is no move.

Where a frame is slow to draw the page keeps up with the hand. A browser that draws
the world in software takes a tenth of a second and more for each frame, and typing
and clicks wait behind every one. The page measures what a frame costs it, and where
that is slow, the frames drawn while the view turns are drawn coarser -- fewer
pixels, stretched over the canvas -- and the frame the view comes to rest on is
drawn whole; what moves by itself, a machine's tool while it prints, is drawn whole
and about one part in three of the time; a view moved meanwhile is drawn at the
next frame, not held back with it. Where frames are quick none of this
happens. A browser draws in software when it has no use of the graphics card: its
own page for that (`chrome://gpu`, `about:support`) says which.

### A machine's frame

Everything the world draws of a machine -- the wire box of its working volume, its
bed's plane, its tool's mark, a reading's relief (shown or hidden as the Bed mesh layer,
[Layers](#layers)), a file's path, the grid of the machine stepped into -- is placed by
one record, its **frame**, which
`api.machine_frame` builds and two answers serve: each machine node of the site's
tree (`frame`), and the printer `GET /firmware/printers/where` describes for a port
(`printer.frame`). Its fields, in the site's millimetres:

| Field | What it says |
|---|---|
| `position` | the machine node's own origin in the site |
| `origin`, `origin_from` | where the volume's (0, 0, 0) stands in the machine's frame, a bed that carries Y standing where the work's Y under the tool is `bed_moves_y`: the node's `build_origin` (`node`), else the volume centred on its footprint on top of its base (`footprint`), else its own origin (`position`) |
| `bed_origin`, `bed_z` | the same point in the site, and its height: the bed's surface |
| `volume`, `volume_from`, `site_volume` | the working volume: the controller's travel (`$130`-`$132`) once a poll of its port has read it (`controller`), else the site's figure (`site`, always in `site_volume`) |
| `homing` | the way each axis homes, `min` or `max`, from the controller's `$23`; null until read |
| `bed_moves_y` | how far into the volume along Y the tool stands, on a machine whose bed carries Y; null where the tool moves over a bed that stays |
| `kinematics` | the part's `rest` (the axes its pieces are drawn at) and `range` |

The tree's frame has no controller's word: a port's poll is what carries it, and
the where answer reads the port's last poll without asking the port anything. The
world draws a pinned machine from its marks' frame, the where answer's, and any
other from the tree's; a poll that says another travel than the marks were laid
out by has the frame asked for again and the marks made again from it.

A point of the volume -- the work's coordinates, counted up from its low corner --
stands in the site at the machine's position plus `origin` plus the point, and on
a machine whose bed carries Y the bed and what rides it stand `bed_moves_y` minus
the work's Y under the tool further along Y (`apothecary/static/frames.js`). The
wire box, the bed's plane, a reading, a file's path and the grid ride the bed so;
with no position known, the bed stands where the part's `rest` puts it, as its
pieces do. The machine stands where its node stands in the tree: moved in the
layout, its marks and its box go with it at once.

The tool's mark stands where a poll's `tool_position` puts it, which the server
works out from the controller's own settings: a router's machine position is no
place in its volume until they are read (the AnoleX's X homes to its minimum, its
Y and Z to their maximum), so until then no tool is drawn. A machine stepped into
has its grid on its bed: a line every 10 mm of its own volume from the volume's
low corner, every fifth brighter, the axes at the volume's (0, 0, 0).

The world follows each machine it draws by polls of its own, every two seconds
(`apothecary/static/boards.js`), so its tool, its bed and its pieces move with no
Machine open: only while the server holds the machine's link, so the world opens
no port and a link released stays released, and never while a Machine is open on
the port, whose own polls and its head's poll choice decide there.

A projector aimed at a machine's bed draws in the same frame, on a page of its own for
a second display: Camera › Projector on the machine's ring opens it ([The
projector](projector.md)).

## The ring

`m` opens the ring at the middle of the screen, Shift+M the canvas ring
whatever is selected, Ctrl+right-click at the pointer, a still long press by
touch at the finger, and ⌗ Ring from the header; [Settings](#settings) gives
the ring other keys, or Alt, Shift or Meta for Ctrl. It opens on what it is
for: the selected piece's ring, or with nothing selected (or the floor) the
canvas ring. Ctrl+right-click is one rule everywhere: on a piece, a badge or a
tree row it selects that piece and opens its ring, on empty canvas the canvas
ring, and inside a Machine that board's device ring. Without the modifier a
right-click is the camera's in the world and the browser's anywhere else, so a
Machine's log can be copied. The press is heard before the view's controls, so
Ctrl+right-click never turns the view. On macOS, Ctrl+click is a right-click,
so Ctrl+click opens the ring there.

Its cells are a numeric keypad, `7 8 9 / 4 5 6 / 1 2 3`. A ring holds up to
eight options, seated in the order it lists them: 8, 6, 2 and 4 first, then
9, 3, 1 and 7. **5** is the hub: it backs out one ring, and closes the first.
A label ending `›` opens a ring of its own. **A list longer than its ring is cut,
nothing dropped** (`apothecary/menu.py`'s `_fit`): pieces by what they are grouped by
(a site's Systems, its loose parts under Parts by kind; the universe's kinds,
`apothecary/facets.py`), and a plain list of names into as few runs as fit, of near-equal
length, each named for its letters (`a–e`, `f–p`); a list kept in its own order, the
newest pictures first, is cut in that order, each run named for its first. The digits
pressed through nested rings are the option's **address**, shown in the hub as you go and after
every verb in the status line: `(⌗98)` is 9, then 8. The ring is drawn on a
ground of its own, so nothing it is opened over shows through a wedge, and a
ring opened near the screen's edge stands far enough in that no label is cut.
The page writes the same
address into the tooltip of each of its own buttons that a cell also does
(`· ⌗NN`), so a button teaches its digits.

While it is open the ring takes every key: a digit chooses, the arrows move
the highlight to the nearest cell that way, two arrows at right angles
pressed together jump to the corner between them, Enter or Space chooses the
highlighted cell, Backspace backs out, Escape closes. A click on a cell
chooses it, on the hub backs out, and far outside the ring closes it.

**Typing in the ring searches it** (rad's *typing in an open ring finds an item*). A
letter typed while the ring is open begins a query, written under the ring with its first
results: every option of the ring's tree, wherever the ring stands, whose path has a word
beginning with each word typed (`bed o` finds Heat › Bed on), then the page's own
[keys](#keys) by what they do. Each result shows the keys that reach it from a closed
ring: `m 2 8` is m, then 2, then 8; a page key, itself. An option whose own label holds
the query comes first, then the ones fewer keys away, then the ring's own order. Tab
completes the query to the first result, again to the next and round; Enter presses the
one it is on, from the top, as its digits would be pressed: a ring is entered and left
open, an option is chosen, a greyed one refused, one asked twice asks; a page key is
pressed once the ring has closed. The status line then says, after what was done, `next
time, m 2 8`. Once a query is begun, Space and Backspace are its own and Escape lets it
go; a digit, an arrow or a click is still the ring's and lets the query go, so a query
has no digits, and the digits a result shows can be pressed while it is shown.

**Addresses hold still.** The cells a ring always has come first and keep one
address wherever it is opened; the cells that come and go with where it is
opened are seated after them.

**A cell that cannot be chosen now is greyed, and says why.** It is greyed whole --
wedge, label and digit -- as a greyed button is, with the not-allowed cursor; its
reason is its title, and written under the ring while the wedge is lit by
the pointer, an arrow or a digit -- a title is not seen on a touch screen. Chosen
anyway, by its digit, a click or a tap, it does nothing: the ring stays where it
is, the reason under it, and the status line says it as a refused verb is said,
`Y+ (⌗7728): <why>`. A machine's acts are greyed from the server's own answer for
its port, the one its Machine's buttons are greyed from, and Panels › Machine › Loops
and Panels › Tools › Deck from what the Loops and Deck windows grey theirs for
([firmware.md](firmware.md#what-a-command-would-be-refused-for)); the stop never is. A
ring left open is greyed again as those answers change, and an answer still on its
way when a newer one has come -- the latch taken and let go again before it lands --
is dropped when it does.

**The canvas ring** lists Pieces 8 (each piece at this level; at a site's top
the pieces made from pictures are one more cell, Made; in the universe its parts, its
sites being Site's; at a leaf, the leaf itself), Site 6 (every site, Apothecary among
them), View 2, Panels 4, Pictures 9, Rebuild 3 (the site built again from its factory, as
it was first built: chosen twice), Step out 1 (at a site's own level, to the universe;
greyed at the universe's own, nothing being above it) and Systems 7, Kinds in the universe
(each System or kind beneath the level in view, in its colour: its pieces opened in place,
as Site's chip for it opens them -- in the universe, whose parts hold nothing to open, a
kind's ring instead, View › Layers › Kinds › it, as a click on its outline opens it;
greyed where there is none). Every cell is there wherever the ring opens, so
none moves: one with nothing to list is greyed in its cell, saying why -- Pieces with no
site, a target no longer in it or nothing at its level, Site with no site registered.

- **Panels** is one cell per group of windows ([below](#the-windows)), each a ring of
  its group's windows and their verbs: Site › Site, Problems, Pinned, Jobs, SCAD,
  Workspace ([working-space.md](working-space.md)), Lighting (a rig's, greyed on a site
  without one, [lighting.md](lighting.md)) and Layers; Part › Selected, Motion and Badge;
  Pictures › Pictures, Models (the Models window, then Ask and a person's Colour
  and Material, [models-checklist.md](models-checklist.md)), Gather and Marks (the Marks window, then a person's
  word on the mark chosen in it, Earlier and Later through a whiteboard's history, and
  Place, [pictures.md](pictures.md#the-marks-window)); Machine › Machine (the selected board's),
  Control pad (an armed printer's pad in a loud window of its own or back in its
  Machine, as the pad's ⧉ Pop out and ⇥ Put back) and
  Loops (the Loops window, then Read, Start, Cancel, Set gains, Loop, Experiment and
  Rule, on the printer whose Machine is open, [control-loops.md](control-loops.md#the-loops-window)) and
  Bed (Runs, Differences, Fixes and History, then Keep mount, Make these, Probe hot and
  Here, on the printer whose Machine is open, [bed-shims.md](bed-shims.md#in-the-page)); Windows › World alone (as
  `~`), Reset layout, Part view, Machine view, Airgap view, Family view, Tour (the
  [tour](tour.md#the-ring)'s box, then its buttons) and Dock tour (the box docked
  under the world, or floating again);
  Tools › Bench (Bench, to show it, Install, a cell per toolchain module, then the
  slicer, Compile, Upload, Raw flash, Cancel, Cores, Libraries), Settings, Deck (the
  Deck window, then the Stream Deck +'s knobs: On / off, Machine, Step, Here and Screen
  -- Jog, Progress, Status, Back and Next, then Bench, Home and Bed, the screen the deck shows --
  [stream-deck.md](stream-deck.md)) and Docs (the documentation in a new tab, as the
  header's Docs); Family › Procedure (the window, GO and Start over), Members,
  Deliveries, and joe and alfred (each the member's window, then Token, Start, Stop, Shut
  down and Start up, joe's Test, alfred's Earlier and Later: [a member's
  window](family.md#a-members-window)); and Airgap › Airgap (show it), Play, Sweep, To
  editor, From editor, Copy SCAD, Copy metrics, Reset ([the Airgap](airgap.md)).
- **Pictures** › Add (a picture pinned at the floor), Floor (the floor's
  Fit, Camera and Picture), Purge and Gather.

**A piece's ring** lists Step in 8, Move 6 and Why this 2, then Inside (the
pieces it holds: a digit selects one), then what the piece is:

- a structure that stands on its own footprint, a host: **Camera** › Add here,
  and **Picture** › Add, Folder, Views, Make, Size, Unpin, Forget, Find shapes
  ([pictures.md](pictures.md) says what each does); Add here selects the camera
  it added, and Make the piece it made;
- a camera: **Device**, Live or Still and **Take picture** (once its device is
  this browser's camera), and Remove (chosen twice);
- a piece made from a picture: **Picture** › Word, Drop (chosen twice);

then **Part** (a part, a camera or a made piece; [below](#the-part-editor): Edit,
Defaults, Apply, Revert, Save, View › SCAD editor, Fullscreen, Ghost and Fit, then
Motion, Feedback and Badge where the part has them,
History › Undo and Redo, and Variants › each saved variant › Draw, Rename,
Duplicate, Saves, Compare and Delete, and Variants › Deleted; after them,
where the ring has room, Presets › each preset and Adapter), and, when a printer is pinned in the site, **Print** (a made piece) and
**Slice** (a made piece, or a part not inside a printer and not a board: a
devkit is flashed, never printed). Print and Slice say whether the printer
has no board pinned or one pinned and not connected. Last come the cells that
depend on where the piece is: **Device** (when a board is pinned to it) and
**Parent** (the piece it is inside, selected); on the Stream Deck + piece, where the
ring has room, **Deck** (the Deck window, as its Open Deck in Selected opens it).

A printer's Pin, in its Device section, pins the board inside it -- printer_1's
mainboard, where its Device, its Machine and Slice look -- and asks the board
once what it is (M115), so its Machine opens as a printer's; it asks only when
nothing is known to be printing on that port (a print from here, a running job,
a poll that said so), and the status line says whether it asked, and if not,
why. The printer's Device section then shows its board's pin, with Unpin beside
it. A piece made from a picture holds no board and has no Device section. A
board's **Device** holds Open (its Machine), Poll, Flash, Query, Unpin,
Rescan, Link (Reconnect, Reboot, Release) and, on a printer, Control;
[firmware.md](firmware.md#in-the-viewer-one-machine-per-board) says what each
does.

**Asking first goes by consequence.** What the page can undo asks nothing. What
it cannot -- Rebuild, Drop, a camera's Remove, a picture's Forget, Purge, a
variant's Forget and Empty, a board's Reboot, a print's Cancel and Abort -- is
chosen twice: chosen once, its wedge (or its button) says "again to …", and
choosing it again does it. What heats, moves or flashes a machine -- Probe the
bed, Print, Compile and upload, Raw flash -- asks in a dialog; the control
pad's own buttons stand behind its armed latch, the pad in a loud window of its
own beside the world while it is armed ([firmware.md](firmware.md#control-behind-a-latch)).
The emergency stop never asks.

## The windows

The world and every panel are windows of one layout. As the page lays them out,
the world takes the left two thirds, and a column on its right holds Site above
Selected, with the tabs below them. Any window is dragged by its tab -- into
another window's tabs, or to an edge of any window to split it -- and a
splitter between two windows sets their sizes. A stack's ☐ maximises it over
the whole layout, and its ✕ (or a tab's) closes it; the ring's Panels opens a
closed one again. `~` or the ring's Panels › Windows › World alone shows the
world alone, the whole layout, and `~` again brings every window back. The
layout a person makes is remembered by this browser; Panels › Windows › Reset
layout puts every window where the page puts it.

**See-through windows.** `o`, or the first row of ⊞ Windows, makes every window
see-through, and the same again makes them solid: the world is drawn under the
whole layout, past its own window's edges, and every other window is drawn over
it as opaque as Settings' Windows › Opacity says (60% unless changed), so the
world shows through it. Its tabs stay solid, and so does a loud window, which
must be seen. The world's own window shows what it showed -- the same view, its
middle the middle of the view, its depth ladder and hint bar in its corners --
and the view follows that window wherever it is dragged or sized. Under a
stack maximised over the rest the world is drawn too, its view framed on the
whole layout, and nothing of it is reached through that stack. ⊞ Windows' slider sets the opacity as it moves, and
turns see-through on; Settings keeps both, for this browser. While it is on,
each frame of the world is drawn at the whole layout's size, not its window's;
with a window above or below the world's, its labels, the measure's rods and a
drag's pan are sized by the layout's height ([todo.md](../todo.md)).

Every stack but the world's wears a **+** beside its ☐: it lists every window
by its group -- Site, Part, Pictures, Machine, Tools, Family, Airgap, eight at most, a
ring's cells, and each a cell of the canvas ring's Panels -- and a
closed one chosen opens as a tab of that stack; an open one comes in front where
it is. The header's **⊞ Windows** (⊞ alone on a narrow page) lists the same, a window chosen there opening
at its place. The header's **⚙ View** lists the **views**, under their heading: windows laid out together for one
kind of work, each named as its cell of Panels › Windows is -- Reset layout, Part view,
Machine view, Airgap view, Family view.

Each group has a colour of its own, and a window wears its group's wherever it
is shown: its tab tinted with it and a line of it under the tab, both fainter
while another tab of its stack is in front, a line under its header, its
heading in ⊞ Windows and a stack's +, and its row there tinted, with its edge. The line over a tab still says which stack has the
focus, and a loud window stays loud. The ring's cell that leads into a group's
work is tinted with the same colour, the colour itself along its outer edge,
and brighter under the pointer: each panel's cell under Panels
and each view's under Panels › Windows, and on a piece's ring Part, Picture,
Camera, Device, Slice, Toolpath and Print. In the world a machine's badge is
tinted and underlined in the Machine's colour, and a place's and a camera's in
Pictures'.

The column beside the world is the one place a window opens by default, and it
holds four stacks at most: a window opened there while it has fewer is a stack
of its own, right under the window it follows; once it has four, a tab -- beside
the window it follows, else at the column's foot. A window that opens beside the
world (Layers, Loops, Models, Marks, the Deck, the armed pad) shares one stack
there with the others: the first takes its room from the world's, never leaving
the world too narrow to see a machine in, and the next are tabs of it; where the
world has no room to give, it is a tab next to the world instead, never over
the Machine. The Tour docked is a window under the world, in the world's own
column, its room from the world's height; the windows beside the world stand
beside that column, and the Tour closed or floated, the world is alone in its row
again. The Machine's window is never laid out lower than its head and its
state, and its head -- the latch and ⏹ E-STOP -- stays at its top as it scrolls.
A window with nothing to show
gives its room away: its tab is dimmed, a window with something to show in its
stack comes in front of it, and a stack of nothing but such windows is
minimised to its tabs. It has its height back when one of them has something to
show, is opened, or has its tab pressed, and that height is what the browser
remembers.

**Focused systems.** The Part, the Machine, the Airgap and the Family are each one subject
in windows of its own: a main window with the subject and its verbs, and
sections, each a window, grouped under the system. Opening a system shows its
main window alone; every section is closed until asked for -- from a stack's +,
from ⊞ Windows, by a verb that acts on it (a piece's Print opens the Machine's
Print, Part › Edit the part's Parameters), by a link to its subject, or by the
system's view. A link is a request: a part's address (`/viewer/parts/<name>`)
opens its Parameters, and a board's (`/firmware/monitor?port=`) its Status, or a
devkit's Sketch, and its Log. Each system is one entry of `apothecary/systems.py`,
which the page, the ring and the tests all read.

| System | Main window | Sections |
|---|---|---|
| Part | Selected: the piece, its part, what it is drawn from, its envelope, and the staged changes' bar (Apply, Revert -- Defaults once nothing is staged -- Undo, Redo, Ghost) | Parameters (under Selected, sharing a stack with Variants, History, Readiness and Feedback), the SCAD editor (beside the world, maximised by Part › View › Fullscreen) |
| Machine | The board's head -- its link verbs, the control latch, ⏹ E-STOP -- what it is and its state | Status, Temperature, Print, Bed level (a printer's); Status, Cut, Table map (a router's); Sketch, Flashing (a devkit's); Log -- those of the board's kind, in one stack under the Machine while the column has room, else tabs beside it |
| Airgap | The machine drawn at its angle, its scrub and its verbs | Metrics, the field, gap map, inductance, torque, harmonics, run-up, orbit, vibration, Rig, Sweep ([airgap.md](airgap.md#the-panel)) |
| Family | The Procedure: the site's steps and GO | Members (each member, how it is reached, its door), Deliveries (the hub's audit, newest first) -- tabs beside the Procedure ([family.md](family.md#a-procedure)); joe and alfred, each the member driven from here, tabs beside Members ([family.md](family.md#a-members-window)) |

| View | |
|---|---|
| Reset layout | The page's own layout |
| Part view | The world; Selected over Parameters, Variants, History, Readiness and Feedback; the SCAD editor over Site, Problems and SCAD |
| Machine view | The world; the board's Machine over a printer's Status and Temperature, its Print, Bed level and Log beside them -- a devkit's Sketch and Flashing, its Log beside them; Selected under the board's sections, Site with Jobs and Pinned at the other foot; the path of the file a printer or a router has chosen drawn in the world, and framed |
| Airgap view | The Airgap and each of its sections in a window, the world among them |
| Family view | The world; the Procedure tall beside it, alone, so a Machine a step's door opens does not stand over it; Members with joe and alfred behind it, Deliveries, Jobs with the Workspace and Site behind it, and Selected in the column: *Run a site*'s windows ([below](#journeys)) |

A view needs its main window. The Machine view opens the Machine
of the machine selected, or else stepped into, when none is open; with none to open
it is offered greyed, its tooltip saying why as every greyed control's does
("Disabled: <why>. ..."), and asked for, from ⚙ View or the ring, it says why and
leaves the layout as it was: a part chosen for Print, its Slice on the part's ring opens
the printer's Machine. A journey's windows are laid out by the [tour](tour.md), where a
journey is chosen, and ⚙ View lists none of them ([below](#journeys)).
Laid out, the Machine view lands on the file the machine would run: the path of the file its
Print or Cut has chosen drawn in the world, all of it, and framed, the slider
that goes through it beside it ([toolpath-preview.md](toolpath-preview.md#in-the-page));
with no file of that machine's kept, the status line says how one comes to be.
A section for another kind of board is left out of it. A window a view leaves
out is closed, and comes back by a + or ⊞ Windows; the views and the windows in
them are remembered like any layout.

**A part that moves.** The Motion window, in the Part group and the column
beside the world, closed until asked for, plays the selected part's motion
when its wrapper declares one: Part › View › Motion on the part's ring, or ⊞
Windows. It draws the part's pieces once and from then on moves them --
Play, Back, Step, Reset, a slider -- each gap the server measured drawn where
it is least and read with its unit, and what is bought drawn in a colour of
its own while Bought is ticked ([airgap.md](airgap.md#the-motion-view)).

**A badge composed.** The Badge window, in the Part group and the column beside
the world, closed until asked for (⊞ Windows, or *Compose a badge*'s stages),
composes the badge selected, `parts/badge` -- in the universe, where every part
stands. Its buttons are six faces, each drawn after its emoji (😮 🙂 😐 😉 🙁 😀),
and the word, each a cell of the badge's ring, Part › View › Badge: the face, or the
word, staged in its editor and drawn at once. Under them are the word's
text, font and size, or the face's diameter: the Parameters window's own
controls, staging there too, the badge drawn once they rest. **⚒ Print** and
**⚒ Cut** make the badge drawn on the first printer or router of any site that
makes it, as ⚒ Make does, that site opened with the variant drawn; ⚒ Cut is
greyed for a word, which the router does not cut, its tip the part's own words
([parts/badge](../parts/badge/README.md)).

### Journeys

A journey is a path a person takes through the windows, a step at a time
(`apothecary/journeys.py`; the plan is
[journeys-2026-11-11.md](plans/journeys-2026-11-11.md)). The [Tour box](tour.md)
is the one place a journey is chosen and stepped: **Tour** in the header opens it,
its drop-down holds the journeys, and under it are the chosen journey's steps,
numbered, the one a person is on marked, with ‹ and › to the one before and after.
A journey chosen there has its view laid out where it can be now, and is entered
at its first step.

The journeys are in the order of the chain the page manages, each handing the next
what it made:

| Journey | Its steps | What it hands on |
|---|---|---|
| **Design a part** (`design`) | 1 Choose, 2 Numbers, 3 Text, 4 Kept, 5 Ready | a part a machine can make |
| **Print a part** (`make`) | 1 Choose, 2 Slice, 3 See, 4 Print, 5 Measure | a job on the printer, and its correction |
| **Cut a part** (`cut`) | 1 Choose, 2 Toolpath, 3 See, 4 Needs, 5 Cut, 6 Measure | a job on the router, and its tool's allowance |
| **Calibrate a router** (`calibrate`) | 1 Choose, 2 Toolpath, 3 Cut, 4 Measure, 5 Kept | the router's tool allowance from its 😮 (`parts/router_emoji`) measured by hand, which its next toolpaths take ([cam.md](cam.md#measured-by-hand-fed-back)) |
| **Flash a board** (`board`) | 1 Pin, 2 Bench, 3 Flash, 4 Hear | a board that says what it runs |
| **Drive a machine** (`hands`) | 1 Deck, 2 Knobs, 3 Screens | a machine moved by hand |
| **Run a site** (`run`) | 1 Steps, 2 Members, 3 Audit, 4 Space, 5 Hour | a site in working order, and what each machine's hour held |
| **Watch a print** (`watching`) | 1 Tokens, 2 Mic, 3 Camera, 4 Home, 5 Square, 6 Print, 7 Heard | a print on printer_1 heard by joe through a microphone at the printer and recorded by a camera over it, which alfred reads, and what each said of it in the piece's drawer: the microphone, the camera and every press are the person's ([working-space.md](working-space.md#a-jobs-recording)) |
| **Read a drawing** (`drawing`) | 1 Board, 2 Picture, 3 Shapes, 4 Marks, 5 Models, 6 Pieces | shapes that stand up as pieces: parts, to design |
| **Level a bed** (`level`) | 1 Heat, 2 Probe, 3 Compare, 4 Measure, 5 Shims, 6 Print, 7 Fit, 8 After | the shims that level printer_1's bed on its mounts, for Print a part: heating, probing, measuring and fitting are the person's ([bed-shims.md](bed-shims.md#in-the-page)) |
| **Compose a badge** (`compose`) | 1 Pick, 2 Shape, 3 Make | a badge, a face or a word, for Print a part or Cut a part: it stands in the universe ([above](#the-windows)) |
| **Join a hose** (`join`) | 1 Ends, 2 Adapter, 3 Ready | the adapter between two ends, for Print a part: it stands in the universe, where the port part and the adapter are ([above](#presets-and-the-adapter-between-two-ends)) |

*Print a part* in full, as each is written in `apothecary/journeys.py`:

| | Step | Brings forward | Owns |
|---|---|---|---|
| 1 | **Choose** | Site, then Selected | Site, Problems, Pinned, SCAD |
| 2 | **Shape** | Parameters, then Selected | Selected, Parameters |
| 3 | **Slice** | the Machine's Print window | the Print window |
| 4 | **See** | the Print window, the chosen file's path drawn in the world and framed | -- |
| 5 | **Print** | the Print window, then Jobs | the Machine, Jobs |
| 6 | **Measure** | the part's Feedback window, its cabinet, a piece of it chosen there to measure, or a dimension clicked on the part with Measure shown | the Feedback window |

A journey's view lays its windows out when it is entered: the windows its stages
name, the first stage's in front and the next's a tab away. It is laid out by the tour
alone, which takes the page to each stage; ⚙ View and the ring's Panels › Windows list
the systems' views, and no journey's.

- **A step chosen in the box enters it** -- its number, ‹ or ›, and ↻ for the
  step already on: its windows come in front of their stacks, the one it is
  about first, and a closed one opens again.
- **A window of a board's Machine** with none open opens the selected machine's;
  with none to open, the step's other windows come forward and the status line
  says how a Machine is opened -- a machine's badge or its row in Site, or Slice
  on a part's ring.
- **A window chosen moves the box** to the step that owns it -- its tab, ⊞
  Windows or a stack's + -- and moves nothing else. A window the page brings
  forward by itself moves nothing. One chosen while the page is on its way to a
  stage is put in front again once it is there, and the box moved then.
- **The address keeps the journey and its step** (`?journey=make&step=slice`),
  so a reload or a link opens the box on that step, the windows as the browser
  remembers them and the step's brought forward. No one pressed anything then,
  so nothing is started on the way ([the tour](tour.md#opening-it)).
- **The box closed leaves the journey** -- its ✕, or Tour again: the address
  forgets it, the windows stay where they are, and the status line says so and that
  Tour takes it up again, Reset layout the page's own layout. The
  box folded to its head leaves nothing.

- **Site**: its chips, one for each System, Kind and word beneath the level in view
  in the facets' order and colours, each opening its pieces at every depth (a Kind's in
  the universe, whose parts hold nothing to open, its ring), and the
  **Contents** tree (a click selects a
  row, a double-click steps in, ⚠ marks a piece in a problem). Site's own
  windows are tabs beside it, each reached by Panels › Site too:
  **Problems** (its tab counts them, red while there are any; each row selects
  its piece, at its level), what is **Pinned** in every site (each with its
  Remove or Unpin), the site's **Jobs** (its tab counts them and the running
  ones; a row opens its machine, and the drawer of the piece it made in Part ›
  Feedback beside it) and its **SCAD**, generated from the tree.
- **Selected**: the selected piece -- its name, place (each field to two places
  at the most; the place itself is kept whole, and a field changes it only when
  typed in) and footprint, a
  compound piece's Detail, "⤵ Step into" for one with children (a site's
  piece in the universe: that it is a site, its real size, and the step into
  it) -- then its
  part, with the staged changes' bar while it is edited (the Part's main
  window, [below](#the-part-editor)), its Device line where a board belongs -- on a board, a printer,
  a piece that names a sketch, or anything a board is pinned to already (a
  pinned board's port and state, with Open and Unpin; for one with none, the
  detected ports to pin) -- and what a camera or a picture's piece knows. A
  plain printed part, a bin, a piece made from a picture has no Device line.
- **The tabs** below them, one in front at a time: **Pictures**, the
  **Bench**, **Settings**, and the **Machine** of the board opened, one at a
  time, which opens in front; its sections open in a stack under it. A printer's
  or a router's opens with its **Print** or **Cut** window, under it, so its head
  and E-STOP stay in view; opened again, the window comes back where it was closed
  (none is opened while a journey is entered, whose steps choose their windows).
  Only the tab in front wears its ✕. **Gather**, the gathering of
  several pictures, is a tab beside Pictures when asked for (the canvas ring's
  Pictures › Gather, or Panels › Pictures › Gather); so is the **Airgap**, the
  airgap part as a field, torque and dynamics model (Panels › Airgap ›
  Airgap; [airgap.md](airgap.md)); and a site with a lighting rig adds
  **Lighting** ([lighting.md](lighting.md)).
- **Loops**: a heater loop of the printer whose Machine is open -- the board's
  gains beside the design, an experiment and its progress, the newest kept
  experiment's plots and figures -- a window of the Machine's group beside the
  world, closed until asked for (⊞ Windows › Loops, or Panels › Machine › Loops;
  [control-loops.md](control-loops.md#the-loops-window)).
- **Runs**, **Differences**, **Fixes** and **History**: the bed of the printer whose
  Machine is open -- its readings, how they differ, the shims that level it and what
  they fit, its range over the readings -- four windows of the Machine's group beside
  the world, closed until asked for (⊞ Windows, or Panels › Machine › Bed;
  [bed-shims.md](bed-shims.md#in-the-page)).
- **The control pad**: an armed printer's pad opens as a window of its own
  beside the world, its tab (*🔓 Control pad*, as the ring names it, so it is
  never a second tab named for the machine) and frame red, its frame pulsing as it opens, and
  the printer framed in the world that is left. Its ⇥ Put back, its tab's ✕,
  the ring's Panels › Machine › Control pad or disarming put it back in the
  Machine, and
  the world takes its room back.
- **The Part's SCAD editor** (Part › View › SCAD editor) is a window of its
  own beside the world, the code filling it: titled apart from Site's SCAD, the
  site's generated OpenSCAD, which the Part view lays out beside it.

A window the page makes for the moment -- a Machine and its sections, the pad --
is left out of the layout this browser remembers. Every other window is kept in
it: one opened from ⊞ Windows -- Models, Marks, the Workspace, the Deck, Loops -- is
open again after a reload, where it was, and the world as wide as it was
([walkthrough 33](../walkthrough/33-windows-kept-over-a-reload.md)).

The **Tour** (Tour in the header, or Panels › Windows › Tour) is a box over the page
that takes the journeys a stage at a time, takes the page to each stage, and keeps a
person's word on it ([the tour](tour.md)). Docked (its ⇲, or Panels › Windows › Dock
tour), it is a window under the world, made for the moment: a view keeps it there, and
the remembered layout leaves it out ([docked](tour.md#docked)).

## The part editor

**Part › Edit** on a piece's ring opens its editor: Selected holds the piece
and the staged changes' bar, and the part's **Parameters** window opens under
it, the cursor in its first control. Its **SCAD**, **Variants** (every saved
variant, what can be done to each, the trash, and the compare), **History**
and **Readiness** (to build) are
windows of their own, each closed until asked for, laid out together by
Panels › Windows › Part view. **Feedback** is the part's cabinet, filled by a widget of
its own rather than the editor: a drawer for each piece made of the part, and what is
read, seen or noted of a piece filed there ([cabinet.md](cabinet.md)). Each
parameter is a control starting from what is drawn, its description as its
caption; a contested one comes first, with its candidates as buttons.

**The parameters and the SCAD are one draft.** A part's values are the
top-level assignments in its SCAD, read as
[parts-authoring.md](parts-authoring.md#in-the-page-the-text-is-the-truth)
says: moving a control rewrites its value in its line, at once, keeping the
line's comment and range, and a value typed in the text moves its control. A
name the text does not assign yet gets its line appended. The controls are
the part's model's fields, where it has a model, then every other parameter
its text assigns, each described by its line's comment and the caption above
it. **A computed one** (`wall = size * 0.1;`) shows the value the newest
check gave it, under its expression; until a check has given one it says
"computed when checked". Moving it asks first: **Replace** puts the plain value
in place of the expression, as one edit Undo takes back; **Keep it computed**
leaves it. **A part in a submodule** (gridfinity) is edited as its overlay: the
editor holds the include of the upstream file and the values set after it;
the upstream's parameters the overlay does not set are listed with
upstream's value, and moving one sets it in the overlay. The upstream file is
one step away, **Upstream SCAD, read only**, beside Download SCAD. A part whose
SCAD its Python generates (the snowplow) and a made piece stay one way: their
controls drive the model, and the SCAD follows, read only.

- **A number** is a slider and a box beside it, kept in step: the slider for
  the reach, the box for the exact value, which takes any number typed. Each
  steps on round numbers: the step the field states (a SCAD customizer's
  `[1:0.5:20]`), one for a field that says it is an integer, else a power of
  ten that crosses the range in a hundred to a thousand steps.
- **A choice** is a drop-down; **a yes or no** a tick-box; **words** a box.
- **A vector** is a box for each of its numbers, each captioned (x, y, z).
- **A nested model** is a group of its own fields, under its name.
- A field that declares a **unit** shows it beside its number; one that
  declares none shows nothing.

Where this OpenSCAD cannot build the part at all (gridfinity on
[2021.01](openscad.md#what-openscad-202101-cannot-do)), the
editor says so as it opens and **Apply is off** from the start, saying why.

The bar of what is staged -- Apply, Revert, Undo, Redo, Ghost --
is Selected's, and Selected shows the piece's name, place and facts first.
While the piece is being edited -- Part › Edit asked for its editor, or
something is staged -- the bar stands pinned at the top of Selected, above its body, in its own space: in view however far the parameters
are scrolled, and over none of them. Where Selected is squeezed short (a tab's
panel open under it), the bar scrolls in itself rather than spill over what is
below. Whatever control had the focus in Selected has it again when the panel
is drawn anew.

Moving a control **stages** a value: its line is rewritten and nothing is
drawn. Once the controls rest the text is checked, its values against the
part's own model, and the bar above them says what is staged -- what the text
says otherwise than the text drawn -- whether it is valid and the envelope it
would make. What is typed in the SCAD is drawn once it reads
([below](#the-scad-editor)).
**Apply** renders the text, its values in it, nothing passed on the side:
when the result is not the saved part, it is
drawn in this tab only as an applied variant -- amber, not saved -- and the
address carries `?variant=`, so a reload or the link draws it again. The
focus stays where it was: in the box or the slider last moved, or in the SCAD
editor. **Revert** is the one button that goes back, a step further each
press: while anything is staged it puts the text drawn back; once nothing is,
it reads **Defaults** and puts the part's own text back -- its defaults are
its SCAD as saved -- and Apply, saying "Apply: the saved part", then draws the
saved part; with the part's own drawn and nothing staged it is greyed, saying
so. Each step is an edit of the text, which Undo takes back, and each is also a
cell of Part on the ring, Part › Revert and Part › Defaults.

**A failed render** -- any error OpenSCAD says, though it finished -- is drawn
greyed where the part stands, as far as OpenSCAD built it, a red flag over it
naming the failing line; what was drawn waits hidden under it until what is
staged is put back or an Apply succeeds. It is never a variant, and Save
refuses it. A render or a check waiting its turn among OpenSCAD's runs (a
few go at once) is said to be **queued**, and how far back, until it runs.

**Undo** and **Redo** under them, Ctrl+Z and Ctrl+Shift+Z (or Ctrl+Y) outside
a box being typed in, and Part › History › Undo and Redo step the draft back
and forward: the SCAD editor's own history, so the text and the controls go
back together, whichever moved them. A slider dragged is one step, a control's
moves are never one step with typing beside them, and Revert, Defaults and a
variant chosen are a step each. **History**, a window of the part's, lists
this tab's applies of the part, newest first, a reload of the tab included;
one clicked is drawn again from the cache of variants, its numbers and its
SCAD with it.

**A variant is drawn where it stands**: placed by the bounds its render
measured as it rests, at its piece, so a part grown is drawn where it grew,
standing on what it stood on. Beside the envelope the part declares is what its
drawn STL measures; when the two differ the line turns amber and says by how
much. A part declares its envelope the way up it prints, so one drawn as it rests
otherwise ([parts-authoring.md](parts-authoring.md#how-it-rests)) is measured as it
rests, says so, and is never amber for the difference. A part reaching below the
floor says how far (in the universe, which has
no floor, below its own ground, its own z 0). Selected's Footprint is
what the variant drawn measures, the declared one beside it. The readiness
checklist is of the variant drawn, its fit judged by what it measures the way up
it prints, against the build volume of the printer pinned in the site, and
**Slice** slices it so, its record naming it.

**Ghost**, the tick-box beside Undo and Part › View › Ghost, shows what was
drawn before the newest Apply -- the saved part, or the variant before -- faint
behind what is drawn now, its edges seen through it, and the editor says how
much the size changed. **Part › View › Fit**, and `f`, frames the selected
piece as drawn, from where the view looks, and leaves Selected and its editor
open.

**Work is kept, per tab.** A part's SCAD as edited -- its values with it -- and
a made piece's or a camera's numbers staged and not applied are kept in the
tab's own storage as they change; after a reload
the status line says which parts have work kept, and each one's editor **puts it
back** as it opens: staged, its text and its controls both, a step of Undo, and
said in a note under the bar until nothing differs from what is drawn. What the
address draws stays drawn until Apply; **Revert** lets the work go. A browser that
keeps nothing for the page puts nothing back. Leaving the page with numbers staged and
not applied, or SCAD edited and not rendered or not saved, asks first. Each
part keeps its editor -- the SCAD's text, its undo and where it was scrolled --
while another part is selected.

A piece made from a picture and a camera have the same editor, for their own
numbers: Edit, Apply, Revert, Undo and Redo, and Fit. A made piece's Apply
draws the piece again and nothing else.

### Presets, and the adapter between two ends

A part with [presets](parts-authoring.md#presets) -- the sizes people meet --
whose numbers drive its model (a part built by Python; a part whose SCAD is
the one draft offers none here yet) has a **Preset** drop-down above its
controls in Parameters, and Part › Presets › each on its ring: one chosen stages its numbers over the part's
defaults, a step of Undo, and Apply draws it. What calipers read is then typed
over it; Defaults (the bar's Revert, once nothing is staged) lets the preset go.

A part with one round end, a spigot or a socket (`dust_port`), has **⇄ Adapter**
in Selected, and Part › Adapter on its ring. The first press keeps this end at
its numbers as staged; the line beside it names the end kept, and **✕ Let it go**
lets it go. The kept end is this tab's, held through a reload (sessionStorage). The other end's
numbers set -- another preset, or the caliper's reading over one -- the second
press asks the server for the adapter between the two
([connections.md](connections.md#the-adapter-between-two-ends)), which derives
it or refuses, saying why, the end kept still kept. Derived, the adapter is
chosen where it stands (the universe's `hose_adapter`), its numbers staged in its
editor and applied, and its Selected lists each end's fit. Both ends are drawn
beside it, each at its numbers and where the connections stand them (the two
fainter meshes, apart in colour), and the three are framed; they are not chosen
by a click. Each Apply of the
adapter after that -- an end lengthened, a bore opened by what a print showed --
asks the server again, and the list says which end no longer seats. ⚒ Make in
the header then takes the adapter drawn, as the variant applied, to the first
printer that makes it, and [Print a part](#journeys) goes on from there. The
adapter made is this tab's: a reload forgets it and its two drawn ends, and the
adapter stays drawn as its variant.

## The SCAD editor

The part's SCAD is in its **SCAD editor**, a window of its own: the same draft as the
controls in Parameters, its values theirs. Typing in it is
checked 300 ms after typing stops, the values in it: a line OpenSCAD
refuses is marked where it is, with its message, and nothing is rendered until
it reads. About 300 ms after a check that passes, the edit is rendered as Apply
renders, from the edited SCAD written beside the part, and drawn as an applied
variant; a newer edit cancels a render waiting, and a render that lands for
older text than the editor holds says so and is not taken for the newer (each
render carries the editor's version, and its answer hands it back). An edit
that compiles as one already rendered, a comment's, is drawn at once. The
part's own file is not touched. **Download SCAD** gives the SCAD as the editor
has it, named as the part's own; with no edit, the draft the variant drawn was
rendered from.

OpenSCAD's keys work inside the editor, and Ctrl+S anywhere on the page while
a part's editor is open:

| Key | Does |
|---|---|
| F5 | Checks the SCAD now, and draws it as soon as it reads (in the editor) |
| F6, or Ctrl+Enter | Renders and draws: Apply (in the editor) |
| Ctrl+S | Saves a variant: Save (anywhere, while the editor is open) |

Outside the editor F5, F6 and Ctrl+Enter are the browser's.

- **Part › Save** keeps the text as a variant in git, its values in it,
  under the name in the editor's *as* box -- empty, the next free name greyed
  in it: a commit on
  `refs/apothecary/variants/<part>/<name>`, written without touching the
  checkout, HEAD or the working tree. The status line says what making it the
  part's source takes, as the server words it: where the ref lives (a fetch
  first, when `APOTHECARY_VARIANTS_REPO` names another repository to keep them
  in), and that a merge brings its values with it -- or, for a variant whose
  values are in a `.variant.json` beside its SCAD and not in its text, that a
  merge does not apply them until it is saved again. The Variants window lists
  it, and opens when it is closed; the status line names the next step, the
  header's **⚒ Make**, which takes the variant drawn to the machine it names.
  After an Apply that drew a variant not saved, it names Save in the SCAD editor.
  What would be a failed render is not saved. A part in a submodule
  (gridfinity) is saved as its **overlay**: the include of the upstream file
  and the values set after it, the submodule never touched; an edit of the
  upstream file itself is refused, saying so.
- The *as* box names the variant the text came from while the text is that
  variant's, and is cleared once the text moves on from it, so Save keeps the
  edit under a name of its own. A name already saved is asked about first:
  Save again replaces it.
- The part's **Variants** window lists every saved variant, newest first: when
  it was saved, its numbers, whether HEAD holds it and, folded, what it changes
  against the part's SCAD. **Part › Variants** › a saved variant's name opens a
  ring of what can be done to it, each a button of its row in that list too (its
  **⋯** unfolds them), and each cell brings the window in front: **Draw**
  loads it -- its SCAD into the editor, its values in it and the controls on
  them, checked and drawn; a part in a submodule's variant is
  its overlay, the upstream file never put in the editor as the part's; a
  variant whose values are in a `.variant.json` and not its text has them
  written in when it is read -- **Rename** and
  **Duplicate**, under the name typed in its row's box (the cell puts the
  cursor there; Enter does it), **Saves** (each save, newest first, an
  earlier one restored by its **Restore** as a new save, the history keeping
  what came between -- named apart from the History window, this tab's applies,
  and Part › History, Undo and Redo), **Compare** and **Delete**. Choosing a variant's name in
  the list draws it, as Draw does.
- What was made of the part is in the same list: under each variant, folded,
  the pieces printed or cut of it, each with when, on what machine, how its job
  ended and what is filed of it; and above Deleted, **Made of no saved
  variant**, the pieces of the part's own text, of an edit or numbers never
  saved, or of a variant since deleted. A piece chosen opens its drawer in
  **Feedback** ([the cabinet](cabinet.md#in-the-page)); a print's or a cut's end
  puts its piece in the list.
- Delete moves a variant to the trash (`refs/apothecary/trash/`): **Part ›
  Variants › Deleted**, and the Deleted fold under the Variants window's list,
  hold it -- each deleted variant's **Restore** brings it back, its **Forget**
  deletes it for good, and **Empty** deletes them all; Forget and Empty only
  when chosen again to confirm.
- **Compare** draws the variant beside another -- what is drawn, the part's
  own, or another saved one, chosen in the comparison -- where the part stands,
  overlaid (blue and orange, seen through) or side by side, framed, with each
  one's measured size, every number that differs and what the SCAD changes.
  Close draws the part as it was.
- **Part › View › SCAD editor** opens the SCAD editor, beside the world; **Part ›
  View › Fullscreen** maximises its window over the windows, as its stack's own
  maximise and a double-click on its tab do, nothing laid over the page (Escape in
  it, or the cell again, gives the windows back).

A part built by Python geometry shows the SCAD its geometry generates, read
only, and has no Save; a made piece shows its few lines, read only; a camera
has none. The routes are `/parts/{name}/draft/check`, `/draft/render` and
`/saved`, in `/openapi.json`.

## Settings

**Settings**, a tab beside Pictures, holds every shortcut and navigation
setting of the page, and how its windows look, and is the reference for every binding. It is
a window of Tools: ⊞ Windows › Settings and the canvas ring's Panels › Tools › Settings open it. Each row says its default under its name, and its ↺ puts it back;
**Reset all**, at the foot, puts every one back. A change applies at once,
with no reload.

| Setting | Default | What it is |
|---|---|---|
| Open the ring | `m` | The key that opens the ring on the selection |
| Open the canvas ring | Shift+M | The key that opens the canvas ring, whatever is selected |
| Ring: right-click with | Ctrl | The modifier held with a right-click to open the ring at the pointer: Ctrl, Alt, Shift or Meta |
| Step in | Page Down | The key that steps into the selected piece, or what the middle of the view shows |
| Step out | Page Up | The key that steps out to the level above |
| See-through windows | `o` | The key that makes the windows see-through, and solid again |
| Projector: mark the bed | `c` | On the projector page ([projector](projector.md)): lays the four markers over the bed, and takes them off again |
| Projector: mark a plane above | `u` | On the projector page: marks the second plane, the top of a piece of known thickness laid on the bed |
| Automatic zoom | on | Whether the wheel pushed on past the limit steps at all |
| Stepping in | on | Whether it steps in |
| Stepping out | on | Whether it steps out |
| Resistance | 500 | How much scrolling past the limit it takes before a step; a wheel's notch is about 100 |
| Nearest | 0.08 | How near the pieces of a level the camera may come, as a fraction of the level's size: where stepping in starts |
| Farthest | 8 | How far out of a level it may go, as a multiple of the distance that frames the level: where stepping out starts |
| See-through | off | Whether the windows are [see-through](#the-windows): the world drawn under every one, showing through it |
| Opacity | 60 | How opaque a window is while see-through, in per cent: 10 to 90 |

**A shortcut's field** takes the next key pressed: press the field, then the
key, with Ctrl, Alt, Shift or Meta if they are to be held. A key another
shortcut holds -- one of these, or one of the page's own [keys](#keys) -- is
refused, and the field says whose it is and waits for another; Escape lets go
of it. A shortcut is matched by the key it prints and by where the key sits on
a US keyboard, so a layout that prints something else there still reaches it;
a letter is matched with Shift said or not, so Caps Lock changes nothing.

The settings are kept in this browser's storage, under one key
(`apothecary.settings`), and only those that differ from their defaults. A
browser that keeps nothing (storage refused, a private window) starts from the
defaults, and a change holds until the page is left.

## Keys

| Key | Does |
|---|---|
| `m` | Opens the ring on the selection (Settings' Open the ring) |
| Shift+M | Opens the canvas ring, whatever is selected (Settings' Open the canvas ring) |
| Page Down | Steps in: the selection, else what the middle of the view shows (Settings' Step in), while the world has the keys |
| Page Up, or Backspace | Steps out a level (Settings' Step out), Page Up while the world has the keys; from a site's own level, to the universe |
| Arrows, Shift+arrows | Pan, and turn, the view, while the world has the keyboard's focus |
| `~` (or the key left of 1) | Shows the world alone, or every window back |
| `o` | Makes the windows see-through, the world showing through them, or solid again (Settings' See-through windows) |
| `P` | Takes a picture, with a camera selected |
| `?` | Shows or hides the hint bar |
| Escape | One thing a press: folds ⚙ View; puts a drag back where it began, nothing saved; lets go of the selection. In the ring it closes the ring, in the SCAD editor's window maximised it puts the windows back, in Pictures it lets go of the picture chosen, in a Settings field it lets go of the field |
| `f` | Frames the selected piece, as drawn, Selected and its editor kept open (Part › View › Fit); with nothing selected, the level |
| Shift+F | Frames the level, whatever is selected (View › Fit) |
| Ctrl+Z, Ctrl+Shift+Z or Ctrl+Y | Undoes and redoes the part editor's staged numbers (Part › History) |
| Ctrl+S | Saves the variant, anywhere, while a part's editor is open (Part › Save) |
| In the ring: 1-9, arrows, Enter, Space, Backspace | As [above](#the-ring) |
| In the ring: letters, then Tab, Enter | A search of the ring and the page's keys, each result with its keys; Tab completes, Enter presses the result's keys, as [above](#the-ring) |
| In the SCAD editor: F5, F6, Ctrl+Enter | As [above](#the-scad-editor) |

One check decides for every key: none acts while you are typing in a box, a
drop-down or the SCAD editor, nor on a key the focus takes itself (a slider
keeps the arrows, Page Up and Page Down; a button, Enter and Space); Ctrl,
Alt, Shift or Meta held rules Backspace out. Ctrl+Z in a box, or in the SCAD
editor, is that box's own undo.

## How numbers are written

One form each, from `apothecary/static/format.js`, so the Machine's cards, the Print window,
Loops, the Deck, Selected's footprint and envelope, and every moment a window writes (Jobs,
a task, a part's history, the Workspace, Marks, a word kept on the tour) read alike: a heater `23.1/200°` (actual over target) and a lone reading
`23.1°`; a time of day `11:53:53` (24 hours) and a day with it `2026-11-18 11:53:53`; how long
a time takes `4:52` (`1:02:09` past an hour); a size in millimetres with its unit, no
trailing zeros and at most three places (`101.5 mm`, `46 × 46 × 101.5 mm`); a position
`X0.0 Y0.0 Z0.00`. A line on the status bar starts a sentence, and the status line names a
ring cell it was asked by as `Home all (⌗494)`, a refusal as `Home all (⌗494): why`. The world's badge keeps its own short
reading (`210°/60°`), a place a person reads at a glance.
