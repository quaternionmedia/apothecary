# Windows and focused systems, for an author

This page says how a window, or a focused system of windows, is added: what to write,
where, and the tests that hold it. What the reader sees of the page's windows is
[viewer.md](viewer.md#the-windows).

The window manager is `apothecary/static/panels.js`, on GoldenLayout. A focused system
is an entry of `apothecary/systems.py`, which `apothecary/static/systems.js` turns into
windows on the page. Each file's header says the rest.

## A window

The page registers a window in `templates/fractal_viewer.html.j2`:

```js
this.panels.register('gather', {
    title: 'Gather', group: 'Pictures',
    hint: 'Which of the ticked pictures are of one thing, and what the machine would ask a person',
    body: gatherEl, home: 'pictures', open: false,
    onOpen: () => this.pictureList(),
});
```

| Option | What it is |
|---|---|
| `title`, `tab` | `title` is its tab. `tab` is a shorter tab, and the title is then its tooltip |
| `hint` | the tooltip where the window is listed |
| `group` | its heading in ⊞ Windows and a stack's +, and its colour |
| `body` | an element the window adopts, or a function given the slot the first time the window is in front |
| `home` | where it opens when it is not in the layout (below) |
| `open` | whether it opens as it is registered |
| `loud` | its tab and frame say it must be seen (an armed printer's pad). It is the front tab of its stack wherever it is placed: opened, registered, or kept open as a view is laid out |
| `least` | the least height of its stack, in pixels, where it stands in a column. The stack is given it as the window opens and as a view lays it out, from the stacks beside it. The Machine has one, so its head and ⏹ E-STOP are never cut |
| `onOpen`, `onClose` | `onOpen` is told when its filled body is in front again, `onClose` when it is closed |

**A window that is for some subjects only** says so through the window manager.
`panels.setApplies(id, why)` greys its tab and its entry in ⊞ Windows and a stack's +,
and writes the sentence `why` in the window in place of its content. With
`{ keep: true }` the content stays under it. `panels.setApplies(id, null)` puts the
window back. A widget writes no line of its own for a subject it has nothing to say
about. For the Part's windows the sentence is the server's
(`apothecary.menu.part_windows`), so a ring's cell says the same
([viewer.md](viewer.md#the-windows-that-apply)).

**A window that shows the piece selected** listens for `apothecary:selected` on
`window`, which the page says once, at the moment the selection changes. Its detail is
the site, the piece's path (`key`, null with nothing selected) and the part it is drawn
as. A window does not watch Selected to learn the selection.

**A group's colour** is one variable of `apothecary/static/tokens.css`,
`--group-<name>`. The rule beside it gives the colour to whatever carries `data-group`:
a window's tab, the window, and its row in each list. A new group gets both lines
there. `tests/test_group_colours.py` fails while a registered group has none. A window
with a cell under Panels names its group in `PANEL_GROUPS` (`apothecary/menu.py`),
which the same test holds to the page. A ring's `Option` takes `group`, and a badge of
the world takes `group` in `anchors.badge`'s options.

**`home`** is one of these:

- `"column"`, the one column beside the world. The window goes right under the window
  named by `after`, sharing a stack with the others that follow it. It gets its own
  stack while the column has fewer than `columnStacks` (four). Otherwise it is a tab
  beside the window it follows, or at the column's foot. It is never a tab over a
  window with a least height, which it would hide. Under such a window it gets its own
  stack whatever the count, so a printer's Print stands under its Machine and the
  Machine's head stays in view.
- `"tabs"`, the stack of the other tabbed windows.
- `"beside"`, next to the world, where there is one stack. The window is a tab of the
  stack in the world's row that holds a `"beside"` window already. With none there it
  is its own stack, with room taken from the world's, never so much that the world is
  narrower than `WORLD_LEAST` pixels (`apothecary/static/panels.js`). Where the world
  cannot spare `BESIDE_LEAST` pixels, it is a tab of the tallest stack next to the
  world that holds no window with a least height.
- another window's id, for a tab beside that window.

`this.panels.open(id, { at })` opens a window at another home for once. The page opens
the Procedure in the column, and ⊞ Windows opens it beside the world.

**Remembering.** A window a browser may remember is named in `known`. A window made for
the moment, never remembered, is named in `transient`. Both are in the page's call to
`mountPanels`.

**Emptiness.** `this.panels.setEmpty(id, empty)` says the window has nothing to show,
or has again. Its stack gives its room away while every window in it is empty.

**Room for what must be seen.** A widget says an element of its window must be seen
with `el.dispatchEvent(new CustomEvent("panels:ask", { bubbles: true }))`: the window's
stack makes room for the element and its body is scrolled to it
([viewer.md](viewer.md#the-windows)). A detail of `{ over: true }` takes the ask back.
A widget names no window and imports nothing for it.

**A view** is windows laid out together: `defineView(id, { title, layout, requires,
hint })`, with its layout written in window ids. A focused system's view is defined
from the registry, so a page defines none by hand. Choosing a view in ⚙ View is the
same as choosing the ring's cell. The page gives `fillViews` its own way with a view
(`views`: what its entry says, and its press), which is `openView`.

**Tests.** `tests/e2e/test_window_manager.py` holds where a window opens, what a view
lays out, what a browser remembers, a window's life, what the reader moves, and the
column's limit. It runs on its own page with no server, and a new case is a parameter
there. A feature's test opens a window through `tests/e2e/windows.py` and asserts what
the feature does, not where the window stands (`tests/e2e/README.md`).

## A focused system

A focused system is one subject (a part, a board, a rotor and stator) with a main
window for it and its verbs, and sections. Each section is its own window, closed until
asked for. A system is one entry of `SYSTEMS` in `apothecary/systems.py`.

`System(id, title, group, main, sections, view, cell, opened_by, transient=False)`:

| Field | What it is |
|---|---|
| `main` | the main window's id |
| `view` | lays the main window, every section and the world out, in window ids |
| `cell` | the view's label under Panels › Windows on the ring (`apothecary/menu.py` reads it) |
| `opened_by` | how the subject is opened, said when the view is asked for without it |
| `transient` | the system's windows live only while its subject is open (a board's Machine) and are never remembered |

`Section(id, title, holds, home=None, verbs=(), titles={}, kind=None, on_link=False)`.
Its window is `<system>-<section>`.

| Field | What it is |
|---|---|
| `holds` | said where the section is listed |
| `home` | as a window's, and its main window by default |
| `verbs` | the ring's actions that act on it and open it: an action, or a prefix ending in `:` |
| `titles` | its window's title for a kind of subject where it differs (a router's Print is its Cut) |
| `kind` | the kind or kinds of subject it is for (a printer, a devkit) |
| `on_link` | a link to the subject opens it |

**The widget.** The page gives the system its widget as a hook in its call to
`mountSystems(this.panels, SYSTEMS, { ... })`: `{ mount(slot, sections) -> handle,
main?, shown? }`. `mount` moves each section's content into `sections[id]`, the element
its window holds. With `main`, `systems.js` registers the main window, with `slot` as
its body. The handle the page keeps for the system has:

- `showSection(id)`, to open a section
- `setEmpty(id, empty)`, for a section with nothing to show
- `attach({ kind, without })` and `detach()`, for a transient system, as its subject
  opens, turns out to be of a kind, and closes
- `openLinked()`, where the page follows a link to the subject

A verb carried from the ring opens the sections it acts on by itself (`openFor`, after
the verb is carried).

**Tests.** `tests/test_systems.py` holds the registry: each window named once, a cell a
ring label, a view's windows the page's, the verbs the ring's.
`tests/e2e/test_focused_systems.py` holds every system and section in the viewer,
parameterized over the registry, from its tables: `OPENING` (how the subject opens, for
each kind), `SHOWS` (what each section's window shows), `VERB` (a verb that opens one),
`LINK` (a link to the subject) and `EMPTY` (how its sections come to have nothing to
show). A system or a section added to the registry without its lines there fails
`test_every_system_and_section_has_a_line_here`.
