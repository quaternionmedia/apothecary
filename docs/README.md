# Apothecary documentation

`apothecary serve` serves this folder at `/docs` and the walkthrough at `/walkthrough`.
Links between pages work because the URL is the path. The root [README](../README.md),
with the map of what the browser suite walks, is served at `/README.md`, and every
page's bar links it. The HTTP API is described at `/openapi.json`, and the commands by
`apothecary --help`.

> [!CAUTION]
> The pages on boards, printers and the router drive real machines. Heaters, motors and a router's bit are real. Stay at the machine, with a hand
> near its own power switch. [The README's caution](../README.md) says the rest, and
> that the code comes with no warranty and no liability.

## The walkthrough

`walkthrough/` is the path through this repository. Start at page 00. Each page's
opening says what runs it:

- a page *Written by* a browser test is that test's output;
- a **Hermetic** page is doctests, run by `pytest walkthrough`.

The table links every page in the folder, and `tests/test_docs_site.py` holds it to
that. Served, `/walkthrough` lists the pages in order.

| Page | |
|---|---|
| [00 — Getting started](../walkthrough/00-getting-started.md) | Installing, checking and serving, the five loops and what each needs, the optional installs, and a scene from Python |
| [01 — Photographs into pieces](../walkthrough/01-photographs-into-pieces.md) | A photograph becomes named, placed pieces in the viewer |
| [02 — The bench as it is](../walkthrough/02-the-bench-as-it-is.md) | Geometry from elsewhere, the printer and boards drawn as they are, and a camera added above the bench |
| [03 — A picture to a print](../walkthrough/03-a-picture-to-a-print.md) | A camera's picture becomes shapes, a piece, a slice and a print job on printer_1, twice round through the page |
| [04 — Designing a part](../walkthrough/04-designing-a-part.md) | A part's size changed, checked, applied and drawn in its tab, and OpenSCAD's refusal shown by line |
| [05 — Firmware](../walkthrough/05-firmware.md) | A sketch chosen, built, flashed to the ESP32 devkit and heard in the board's Machine, in Arduino and then in Rust |
| [06 — Editing a part's SCAD](../walkthrough/06-editing-a-parts-scad.md) | A part's SCAD edited in its SCAD editor, a failing line marked, and a change saved as a variant in git |
| [07 — The parts registry](../walkthrough/07-a-part.md) | What a part is, and how its envelope is checked |
| [08 — Which numbers are whose](../walkthrough/08-fitting.md) | The seam, and driving it with overrides |
| [09 — Navigating a sub-assembly](../walkthrough/09-an-assembly.md) | datum_core as an addressable tree |
| [10 — Serving it](../walkthrough/10-serving-it.md) | The API and the viewer |
| [11 — Contested numbers](../walkthrough/11-contested-numbers.md) | Numbers the sources disagree about, and turning them in the viewer |
| [12 — Ready to build](../walkthrough/12-ready-to-build.md) | Whether a part can be printed and checked against a real one |
| [13 — Status and progress](../walkthrough/13-status-and-progress.md) | One vocabulary for how the CLI reports state |
| [14 — Problems and solutions](../walkthrough/14-problems-and-solutions.md) | What is unresolved, who can close it, and what exists to close it with |
| [15 — Running the checks before pushing](../walkthrough/15-preflight.md) | `apothecary preflight`: each CI workflow, run here before a push |
| [16 — Being depended on](../walkthrough/16-being-depended-on.md) | What a consumer pinning this repository is entitled to |
| [17 — A part that computes itself](../walkthrough/17-a-part-that-computes-itself.md) | The airgap, a part whose SCAD computes its surfaces, with the Python mirror that declares its envelope and its metrics document |
| [18 — The workspace](../walkthrough/18-the-working-space.md) | A site as its evidence has it: three cameras added above printer_1, a frame set kept with a poll, and the budget set |
| [19 — The router](../walkthrough/19-the-router.md) | The garage's AnoleX 4060-Evo Ultra 2: its working area, GRBL's dialect, and the simulated controller polled, driven, stopped and probed |
| [20 — A part through the router](../walkthrough/20-a-part-through-the-router.md) | The subtractive loop on one part: the coupon's cuts, its toolpath, the cut measured against the design, and the design changed and cut again |
| [21 — A toolpath, previewed](../walkthrough/21-a-toolpath-previewed.md) | A print's layers and a cut's passes read through one core, and a design change seen in the moves |
| [22 — The irl family's hub](../walkthrough/22-the-irl-hub.md) | apothecary as the family's hub on hearth's contract: what it says it is, its table, a fire and what is kept |
| [23 — A procedure](../walkthrough/23-a-procedure.md) | The steps that bring a site's blueprint into working order, each waiting for GO and the evidence it names, and what the log keeps |
| [24 — A cut from the card](../walkthrough/24-a-cut-from-the-card.md) | The router's Cut card: the coupon chosen, its toolpath kept as the plan, and the cut streamed, held, resumed and cancelled |
| [25 — A procedure through the window](../walkthrough/25-a-procedure-through-the-window.md) | A site's procedure in the Procedure window: GO on a step, a refused step armed and fired again, and the Family view's Members and Deliveries |
| [26 — The Stream Deck +](../walkthrough/26-the-stream-deck.md) | A Stream Deck + at the garage's bench: its Deck window, its keys and strip drawn, and a simulated deck pressed, turned and tapped |
| [27 — The deck jogging the machines](../walkthrough/27-the-deck-jogging-the-machines.md) | The deck's knobs jog the router through the control latch, with arming from the deck, DISARM, the stop key and UNLOCK |
| [28 — A whiteboard to a model](../walkthrough/28-a-whiteboard-to-a-model.md) | A drawing in marker read by the `outline` finder, beside what the `plain` finder makes of the same picture |
| [29 — A whiteboard, round twice](../walkthrough/29-a-whiteboard-round-twice.md) | The whiteboard loop by its commands: a photograph squared, its marks sorted, a plate made, and the changed drawing read again |
| [30 — A whiteboard, round twice through the page](../walkthrough/30-a-whiteboard-round-twice-through-the-page.md) | The whiteboard loop through the page: a photograph pinned and squared, its shapes made, a second photograph, and the whiteboard's history |
| [31 — What the router needs](../walkthrough/31-what-the-router-needs.md) | What stops work at the router, said in its Machine: an alarm, a jog that did not go, a home not proved, and Unlock |
| [32 — A quiet board, and a router's pins](../walkthrough/32-a-quiet-board-and-a-router-s-pins.md) | Two values in the Workspace's table: a printer not heard for ten minutes, and a router's pins |
| [33 — Windows kept over a reload](../walkthrough/33-windows-kept-over-a-reload.md) | Models, Marks, the Workspace and the Deck opened from ⊞ Windows, and open again after a reload |
| [34 — The tour](../walkthrough/34-the-tour.md) | The Tour box: a journey chosen, the page taken to its stage, ✓ Works and ✗ Off kept, the ring's cells and a reload |
| [35 — The Models window](../walkthrough/35-the-models-window.md) | Image models through the simulated qmcp: a shape asked about, a person's word over the model's, and a model switched off |
| [36 — The Models window, narrow and wide](../walkthrough/36-the-models-window-narrow-and-wide.md) | The Models table on a narrow page and on a wide one |
| [37 — Marks worn in the world](../walkthrough/37-marks-worn-in-the-world.md) | A whiteboard's marks sorted in the Marks window and worn over its picture in the world |
| [38 — A whiteboard's corners](../walkthrough/38-a-whiteboard-s-corners.md) | A whiteboard's corners found on a photograph, one nudged with the arrow keys, and the whiteboard squared again |
| [39 — The chain, a stage at a time](../walkthrough/39-the-chain-a-stage-at-a-time.md) | Every journey in the chain's order, the page taken to each stage by the tour on simulated machines, with nothing armed, started or made |
| [40 — Layers and depth](../walkthrough/40-layers-and-depth.md) | A click selects the piece in front, then the piece behind once the layer in front is made not selectable in the Layers window |
| [41 — The deck while a print streams](../walkthrough/41-the-deck-while-a-print-streams.md) | The Stream Deck +'s six screens while a print streams on the simulated printer |
| [42 — Measuring in the world](../walkthrough/42-measuring-in-the-world.md) | Measure in the Layers window: the calibration cube's size along its own axes, and the distance between two clicked corners |
| [43 — Parts that meet](../walkthrough/43-parts-that-meet.md) | A dust hose adapter's interfaces, how each fits the hose and two ports, the three placed where they meet, and what is still a stub |
| [44 — A gap that travels](../walkthrough/44-a-gap-that-travels.md) | A gap that is not one number: an eccentric, the airgap's cam, the rolling rotor and the flexure rotor |
| [45 — A heater's loop](../walkthrough/45-a-heater-s-loop.md) | A made-up heater identified from a step, a controller designed for it, a relay autotune, and the loop kept as a document |
| [46 — A printer tuned from its prints](../walkthrough/46-a-printer-tuned-from-its-prints.md) | A made-up printer's coupon measured, its errors solved, half of each taken out, and the turn kept as a document |
| [48 — A heater's loop in the page](../walkthrough/48-a-heater-s-loop-in-the-page.md) | The Loops window beside a simulated printer's Machine: a kept step, the designed gains set and read back, and a step run |
| [49 — A disc on its pins](../walkthrough/49-a-disc-on-its-pins.md) | The cycloidal disc: its flank, each pin's clearance through a turn of the crank, its ratio, and the motion table the viewer plays |
| [50 — A printer tuned from what its prints show](../walkthrough/50-a-printer-tuned-from-what-it-shows.md) | The faults seen in a print and the settings that govern each, with a cube's stringing tuned one change at a time |
| [51 — A part's cabinet](../walkthrough/51-a-part-s-cabinet.md) | A print opening its drawer in the part's cabinet, what is kept and filed there, and `apothecary cabinet` |
| [52 — Shims that level a bed](../walkthrough/52-shims-that-level-a-bed.md) | printer_1's probe at its four screws, the shims that lift the low corners, the bow no shim fixes, and `apothecary bed` |
| [53 — A bed levelled in the page](../walkthrough/53-a-bed-levelled-in-the-page.md) | The tour's Level a bed on a simulated printer_1: two heated runs, the shims computed and sliced, and the pair after them against the pair before |
| [54 — A print that stopped](../walkthrough/54-a-print-that-stopped.md) | A print of bed_shims cancelled on its first layer: its drawer in Part › Feedback, a fault filed, and the piece sliced again on a raft |
| [55 — A printed piece checked against its design](../walkthrough/55-a-printed-piece-checked-against-its-design.md) | The footpedal sliced and measured: a dimension clicked into Part › Feedback, and a reading kept and checked against its tolerance |
| [56 — A router calibrated by a face](../walkthrough/56-a-router-calibrated-by-a-face.md) | The router's 😮 from makes to the allowance kept, as *Calibrate a router* goes |
| [57 — A badge composed](../walkthrough/57-a-badge-composed.md) | parts/badge at the command line: its presets, a face cut, a word printed, and what the router refuses |
| [58 — A ring searched by typing](../walkthrough/58-a-ring-searched-by-typing.md) | The garage's canvas ring searched by typing: each result's path and keys, Tab and Enter, and `POST /menu/search` |
| [59 — Members driven from their windows](../walkthrough/59-members-driven-from-their-windows.md) | joe and alfred driven from their windows: a microphone and a machine kept, a token handed by the hub, and alfred shut down and started up |
| [60 — A picture in its cone](../walkthrough/60-a-picture-in-its-cone.md) | A camera's picture standing in its cone over the bench, the cone left where the picture was taken, its layers, and printer_1's kept frames chosen by the Workspace's slider |
| [61 — A query sent to qmcp](../walkthrough/61-a-query-sent-to-qmcp.md) | What Ctrl+Enter in the ring sends: nothing without a qmcp; with one, the words recorded for apothecary as a page's; with a runtime and a clone, acted on once after consent on qmcp's queue, waiting there, approved and done, or held; against the simulated qmcp |
| [62 — The universe from its middle](../walkthrough/62-the-universe-from-its-middle.md) | The universe as it opens, facing the garage's continent; a part chosen coming to the viewer; the part let go; the sphere pulled round by a drag; and a chosen part's line drawn bright |
| [63 — A piece against the one before it](../walkthrough/63-a-piece-against-the-one-before.md) | Two kept files set against each other with their comments left out: the same, or what differs by kind; and what a start's order holds hot while it waits |
| [64 — A tool changed](../walkthrough/64-a-tool-changed.md) | The garage's router has its 6 mm end mill changed for a 3 mm: the Tool window, what would follow, the rack and a photograph, Stage, Keep here and the Record |
| [65 — A machine switched](../walkthrough/65-a-machine-switched.md) | The garage's router switched to a bit from the rack and to its rotary axis, a setup of both kept and switched back to in one act, the ring's cells for it, and a file refused on a machine fitted with another bit |
| [66 — The fields and windows that apply](../walkthrough/66-the-fields-and-windows-that-apply.md) | A part's answer for which of its fields apply at a set of numbers, held to what the part computes, in the routes and at the command line; which of the Part's windows apply to a piece, and the rings' cells greyed with the same sentence |
| [67 — Several badges as one part](../walkthrough/67-several-badges-as-one-part.md) | parts/badge_set at the command line: a batch arranged by the part, badges moved and turned by hand, the four joins, what is wrong with a set, and its cuts for the router |
| [68 — A job of many pieces, read](../walkthrough/68-a-job-of-many-pieces-read.md) | A job of a dozen emoji ornaments read as a plan: each piece as the badge answers for it, the end mills and sheet they need, and what is wrong when a sheet is taken away or too many are asked for |
| [69 — A pawn's profile, read](../walkthrough/69-a-pawns-profile-read.md) | The pawn of scad-chess cut through its axis by OpenSCAD, and its radius along the axis read from the cut: what a turned cut on the router's rotary follows |
| [70 — A pawn, turned](../walkthrough/70-a-pawn-turned.md) | The pawn of scad-chess turned from a bar on the router's rotary: its bar and its end mill, the file that follows its profile, what a 1 mm end mill leaves proud, and the file drawn on the bar. Nothing is cut |

## The checklists

These are ticked by hand before a stack is pulled and before a tag is cut. The suites
hold everything else.

| Checklist | |
|---|---|
| [The integration checklist](integration-checklist.md) | A stack, before it is pulled: the tree that will land, the suite, the pictures, the docs, preflight, the pull requests and the landing |
| [The bench checklist](bench-checklist.md) | The Ender 3, an ESP32 and the router confirmed on the real machines, section by section |
| [The models checklist](models-checklist.md) | Image models through qmcp walked by hand against the simulated qmcp, with each way qmcp can be missing |

## Guides

| Page | |
|---|---|
| [The dev loop](dev-loop.md) | Change, see, test, commit, integrate, with a command for each step |
| [The viewer](viewer.md) | The page's own controls: the header and ⚙ View, the world, the ring, the windows, the editors and the keys |
| [The Stream Deck +](stream-deck.md) | Setting up an Elgato Stream Deck +, what is found, drawn and heard, its routes and the simulated deck |
| [Windows and focused systems](windows-and-systems.md) | For an author: a window of the page, a focused system's registry entry and widget hook, and the tests that hold each |
| [The family's hub](family.md) | apothecary as the `irl` family's hub on hearth's contract: its routes, its table and how `hearth check` judges it |
| [Lighting](lighting.md) | A site's lighting rig, the theatre site that uses it, another console's exports, and a console's levels by sACN or OSC |
| [OpenSCAD](openscad.md) | Installing a snapshot with Manifold, which OpenSCAD a render uses, what 2021.01 cannot do, and how many run at once |
| [Scene JSON format](scene-json.md) | Scenes, primitives, booleans and transforms as JSON |
| [Parts authoring](parts-authoring.md) | How to add a part, override its parameters, and check it |
| [Fitting a part](fitting-a-part.md) | The seam between a consumer and this repository: a part's parameters and the validator, the pin, and who owns each open problem |
| [Connections](connections.md) | How one part meets another: the interfaces a part declares, the fit two make, and parts placed where their interfaces meet |
| [Borders and handoffs](boundaries.md) | Where apothecary ends and another repository begins, the package's layers, and what crosses at each handoff of the loops |
| [Geometry models](models.md) | Vectors, bounds, colors, shapes and units |
| [Geometry made elsewhere](geometry-from-elsewhere.md) | An STL or OBJ as a part (`apothecary parts import`), and a part described by a sidecar |
| [The tour](tour.md) | The page's journeys, one stage at a time, in the Tour box. The tour takes the page to a stage, says what the stage needs when it is missing, and keeps one verdict on each stage |
| [Voice](voice.md) | How the page, the tour and the docs speak: the sentence, one word for each thing, and one way of writing a window, a button and a path |
| [The Workspace](working-space.md) | A site as its evidence has it: a printer's polls, its cameras' frames under a budget, a job's recording, and the window that shows them |
| [Pictures, cameras and pieces](pictures.md) | Where pictures live, a camera as a part of the site, a picture pinned as a view, its shapes made into pieces, and the `photo` commands |
| [The census](census.md) | What `apothecary census` counts of the viewer, and the ceiling and floor a change to the page keeps |
| [Configuration](configuration.md) | Every `APOTHECARY_*` variable and tool variable, with its default and the page that explains it |
| [Firmware](firmware.md) | Programming boards from sketches kept with their parts, in Arduino and Rust, and monitoring a G-code printer from its scene node |
| [The router](cnc.md) | The garage's CNC router: the part, its Grbl_ESP32 controller, GRBL's dialect of the machine seam, the simulated controller, and what is not built |
| [The projector](projector.md) | A projector aimed at a machine's bed: its page for a second display, its calibration, what it draws there, and the routes |
| [Surfaces](surfaces.md) | What the server keeps of each thing a page shows: one read and one stream of changes, with no poller |
| [The toolpath preview](toolpath-preview.md) | Where a file's tool goes, drawn in the world before anything is sent, for a print and for a cut |
| [The toolpath](cam.md) | The router's toolpath, written from the cuts a part declares, and the cut measured as cut |
| [The slicer](slicer.md) | OrcaSlicer installed and pinned, the printer's profile kept with its part, and a part sliced for the pinned printer |
| [The tool](tool.md) | A machine's bit or nozzle: the site's rack of those not fitted, what a toolpath or a slice takes from the one fitted, and the Tool's windows |
| [Switching a machine](switching.md) | What a machine is switched between by hand, its setups, the one act that keeps a switch, who reads it, the Switch window, the ring's cells and `apothecary machine` |
| [A plan](planner.md) | One job of many pieces read before anything is made: what a plan names, what reading it says of each piece, each thing wrong with a plan, and `apothecary plan` |
| [The Airgap](airgap.md) | The `airgap` part, a rotor and stator pair computed in its SCAD, and the Airgap window that models it |
| [The cabinet](cabinet.md) | A part's cabinet, with a drawer for each piece made of it: the Feedback window, `/cabinet` and `apothecary cabinet` |
| [Circuits](circuits.md) | A board's circuit kept beside its part with where each fact came from, the readings taken on it, the diagnosis that says what they rule out and which check is next, `apothecary circuit`, and the graph document written for codecarto |
| [Bed shims](bed-shims.md) | A bed levelled on its solid mounts: the heated pair probed, the least shims computed, the bow no shim fixes, and `apothecary bed` |
| [Print tuning](print-tuning.md) | A printer tuned from what its prints measure: the error model, the OrcaSlicer settings each term moves, and the `print/tuning/1` document |
| [Control loops](control-loops.md) | A heater's loop: identification, the named tuning rules, the `control/loop/1` document, and the experiments run on a printer |

## The Rust workspace

`crates/` is a Cargo workspace of two stubs. No suite builds them, and CI checks them only at a
version tag. [CONTRIBUTING.md](../CONTRIBUTING.md#the-rust-workspace) says how to check
them here. Each README says what the crate is for:

| Crate | |
|---|---|
| `crates/apothecary-core/README.md` | A Rust core inside Python, by PyO3 and maturin, for the hot paths a profile names |
| `crates/apothecary-service/README.md` | A Rust service beside `apothecary serve`: the serial and printer daemon, or a renderer without OpenSCAD |

`apothecary kernel-reference` renders the kernel corpus with OpenSCAD's Manifold and
prints what it measures, case by case. That is the reference a Rust geometry kernel is
compared with (`tests/test_kernel_comparison.py`). The 2026-10-09
[survey](plans/rust-geometry-kernels-2026-10-09.md) says which kernel to try first.

## Plans

Each open plan says what is decided and what is not built. They are grouped by how far
each has come. What a finished plan left is in [todo.md](../todo.md).

### Being built

Some of each is in the tree, and the row says what is left.

| Page | What is left |
|---|---|
| [A job of many pieces, planned before it is made](plans/job-planner-2026-12-17.md) | A plan of many pieces is read and its cut pieces nested onto sheets ([planner.md](planner.md)). Left: the order of cuts, files grouped by end mill and setup, printed pieces on plates, stock kept for a site, and the Plan window |
| [Chess on the rotary](plans/chess-on-the-rotary-2026-12-17.md) | The six pieces are parts, a pawn's profile is read from OpenSCAD's cut of it, and a turned cut writes the pawn's toolpath from a bar ([cam.md](cam.md#on-the-rotary)). Left: the other pieces, bars of round stock in a plan, a piece parted from its bar, and the bench |
| [A grid of badges and a chess board, each a site](plans/badge-and-chess-sites-2026-12-18.md) | A set of badges defined as a grid, the sites badges and chess, lists that group a site's pieces and page them, the Characters window as a palette, and a ring of two words are built. Left: a variant as a site, the cap of 24, a board that can be cut, paths and relief for a batch |
| [Windows that make room](plans/reactive-windows-2026-12-12.md) | A window keeps its room while what it holds grows, and a stack is put aside for a stage. Left: a layout of their own for the Machine, Print and Feedback windows, and which window gives way |
| [A board's circuit, and what is wrong with it](plans/circuits-2026-12-14.md) | A board's circuit, its readings and a diagnosis are built ([circuits.md](circuits.md)). Left: a walkthrough page, a KiCad board file, and a circuit read in from KiCad |
| [The viewer as a way to explore](plans/viewer-review-2026-11-19.md) | The groupings are built through their fourth slice, and the selection is said once as an event. Left: the level said the same way, the fifth slice, and the rest of the order |
| [Each machine keeps its own](plans/machine-identity-2026-11-07.md) | One answer to which board is on a port and what kind of machine it is. Left: its sixth slice |
| [A part through the subtractive loop](plans/subtractive-loop-2026-11-04.md) | Declared cuts, the app's own toolpath and Cut from here are built. Left: the bench, and a cut watched |
| [An irl hub of ShowRunner's class](plans/irl-hub-2026-11-02.md) | The hub, its members and a procedure delivered over `family/1` are built ([family.md](family.md)). Left: the later steps of its order |
| [A workspace, seen from every kind of evidence at once](plans/working-space-view-2026-10-30.md) | The first two steps of its first slice are built ([working-space.md](working-space.md)). Left: the rest |
| [Image models through qmcp](plans/image-models-through-qmcp-2026-10-30.md) | A prototype of its first slice and the journeys are built. Left: the rest |
| [A synth rig photographed through a concert, held in carlos](plans/carlos-concert-rig-2026-10-29.md) | A rig's controls read off a picture and held in carlos: slices 1 and 2. Left: slices 5 and 6 |
| [The bench as a rig carlos can draw](plans/qm-family-carlos-2026-10-29.md) | Carlos holds and draws the bench: slices 1 and 4. Left: slices 2 and 3 |
| [Focused systems](plans/focused-systems-2026-10-22.md) | The Airgap as the standard, one registry and the first systems are built. Left: the next systems |
| [Iterating on a part, tightened](plans/part-iteration-2026-10-12.md) | The part and SCAD loops are tightened. Left: its next phase |

### Decided or proposed, and not started

| Page | |
|---|---|
| [A piece larger than the table, cut in parts](plans/split-cuts-2026-12-13.md) | A piece longer than the router's travel cut as several files with the stock moved between: what there is to build on, how it could go, what it costs, what was decided, and the slices. Tiles, which are built, are the other thing |
| [A job that outlives the host, and a page that finds its work again](plans/jobs-that-outlive-the-host-2026-12-18.md) | What a stop of the page, the server or the host takes, where a job can be held so that a stop does not end it (the machine's card, a second computer), what the page keeps over a reload, and the slices. Nothing is decided |
| [Pictures in the world: what is open](plans/pictures-the-rest-2026-10-13.md) | The two phases of the pictures plan that are not built: gathering as an extra, and the old photo routes closed |
| [The shape finder, with a model behind it](plans/photo-finders-local-models-2026-09-21.md) | Optional local models behind the photo finder: the seam, the plugin shape, what reach is lawful, the phases |
| [A review cycle at ten times the requests](plans/review-cycle-2026-10-24.md) | How requests are reviewed and landed, measured, and a proposed cycle that holds at ten times as many |

### Reviews and sweeps being worked off

| Page | |
|---|---|
| [Governance, brought up to the corpus](plans/governance-2026-10-13.md) | The audit of apothecary's governance documents against the corpus, and what is decided |
| [Reviewed: the systems, the tests and the docs](plans/review-2026-10-24.md) | The systems, the tests and the docs read once for gaps, each gap with its evidence and a next step |
| [The documentation, swept](plans/timeless-docs-2026-10-12.md) | Every durable text brought under the governance record on durable text, with its notes on each area in [its folder](plans/timeless-docs-2026-10-12/) |
| [One page for every effort](plans/ui-coordination-2026-10-31.md) | The viewer's windows, doors and words across the efforts in flight: where they collide, and the order the collisions are settled in |

### How the open plans stand to one another

- **Several pieces on one stock** are placed three ways. Tiles lay one part's cuts in a
  grid for the router ([cam.md](cam.md#tiles)). A set of badges lays itself out as a
  batch, for a printer or the router ([parts/badge_set](../parts/badge_set/README.md)).
  The job planner nests pieces of several parts onto sheets ([planner.md](planner.md)).
  How a nested sheet holds its pieces is the same question as a joined set's hold.
- **Chess on the rotary waits on the job planner** for bars of round stock and for files
  grouped by end mill and setup. Its turned cut is written and has cut nothing yet.
- **The job planner's grouping by setup stands on switching**
  ([switching.md](switching.md)): the Rotary and Flat table setups are what a plan would
  ask a person to change between files.
- **A piece larger than the table** is split cuts' alone, and the job planner and a set of
  badges both leave it there.
- **The level said once as an event**, the viewer review's, would finish what the
  selection's event began for the windows that follow a piece.

## History

Plans and research that are finished, newest first. Each is a dated record of what was
decided and why. What is still true of it is stated in the guides above, the governance
records, or the code it describes. A plan whose work is done leaves the table above for
this list.

- 2026-12-17, [Badges: marks on plates, shown with what is wrong](plans/badges-2026-12-17.md): a badge built in Python from marks and ink, several badges as one part, what is wrong with a badge drawn on it, fields and windows that apply to the part selected, and renders tested by rendering. Its four slices are built ([parts/badge](../parts/badge/README.md), [parts/badge_set](../parts/badge_set/README.md), [viewer.md](viewer.md#windows-of-the-part-group)). What it left is in [todo.md](../todo.md).
- 2026-11-11, [Journeys: window sets and a rail of steps](plans/journeys-2026-11-11.md): a path through the page held as one, its windows laid out as a view. Its slices are built, and [tour.md](tour.md) says how a journey is stepped now.
- 2026-11-09, [A whiteboard to a model, and round again](plans/whiteboard-loop-2026-11-09.md): a drawing in marker as a way in, the fifth loop. Every slice is built ([walkthrough 30](../walkthrough/30-a-whiteboard-round-twice-through-the-page.md)). What it left is in [todo.md](../todo.md).
- 2026-11-07, [The family's journeys through the viewer](plans/family-journeys-2026-11-07.md): the page shaped round the paths through the family's work, in four slices, all built ([family.md](family.md)).
- 2026-11-07, [The Stream Deck + at the bench](plans/stream-deck-2026-11-07.md): a part on the workbench, a device programmed from here, and a controller whose knobs jog a machine. It is built, and [stream-deck.md](stream-deck.md) says how it is now: the fourth knob has since become the router's rotary axis.
- 2026-11-07, [Integrating the local stacks](plans/integration-2026-11-07.md): every local stack cut from `main` at 1e12ec58 merged into one tree, tested once as a whole, and landed.
- 2026-11-07, [One way of doing each thing](plans/standardization-2026-11-07.md): what the package did two ways, and the one standard each folded into, in ten slices, all built.
- 2026-11-04, [One page for two machines](plans/ui-refresh-2026-11-04.md): the kinds' words in one module, one badge grammar and one palette. What it left is in [todo.md](../todo.md).
- 2026-10-20, [Landing the stack on main](plans/landing-the-stack-2026-10-20.md): every open pull request reviewed once as a whole and merged into `main` bottom first. What is still open of its *After* is in [todo.md](../todo.md).
- 2026-10-10, [A managed slicer](plans/slicer-2026-10-10.md): OrcaSlicer behind a slicer interface, installed like OpenSCAD, with the printer's profile kept with its part.
- 2026-10-09, [A Rust geometry kernel](plans/rust-geometry-kernels-2026-10-09.md): a survey of which Rust kernel could render scenes to STL without OpenSCAD, by licence, build, coverage and maturity. Manifold's bindings come first.
- 2026-10-08, [The loops through the page](plans/ui-flows-2026-10-08.md): designing a part, editing its SCAD, firmware, and a picture to a print, each held end to end by a browser test.
- 2026-10-08, [Rust](plans/rust-2026-10-08.md): firmware in Rust for the ESP32 behind modular toolchains, a Rust geometry kernel compared by numbers, and a Rust service and core stubbed.
- 2026-10-04, [Cameras and clutter](plans/cameras-and-clutter-2026-10-04.md): a camera as a part of the site, pictures sized and taken from it, and less on the screen.
- 2026-10-03, [Consolidation](plans/consolidation-2026-10-03.md): one page and one place per thing.
- 2026-09-27, [Designing a part from the browser](plans/part-editing-in-the-browser-2026-09-27.md): a spike measuring the part loop, OpenSCAD 2021.01 against a Manifold snapshot, and what other tools do.
- 2026-09-26, [Pictures in the world](plans/pictures-in-the-world-2026-09-26.md): a picture pinned at a place as a view, and its shapes made into pieces standing there (Phases 0 and 2 to 4; Phases 1 and 7 continue in [what is open](plans/pictures-the-rest-2026-10-13.md)).
- 2026-09-20, [One screen](plans/one-screen-2026-09-20.md): the world as the one page, and the census as the meter.

### Records from the bench

- 2026-11-07, [The garage's two machines, read from what is recorded](validation/2026-11-07-machine-setup.md): where the relief over the router comes from, the Ender's stored mesh against its probes, the router's settings, and the boxes the bench needs.
- 2026-11-05, [The family started through the hub](validation/2026-11-05-family-started.md): one procedure with a step for every member, carlos and joe real and started by the hub.
- 2026-11-05, [Family integrations](validation/2026-11-05-family-integrations.md): how each family member's seam with apothecary stands, each checked against the member itself.
- 2026-11-03, [The router walked in the demo](validation/2026-11-03-router-walk.md): the router's Machine, pad, cut and stop against the simulated controller, step by step.
- 2026-10-12, [OpenSCAD runs at once](validation/2026-10-12-openscad-runs-at-once.md): the timing behind the queue's default of two.
- 2026-10-11, [Walkthrough picture drift](validation/2026-10-11-walkthrough-picture-drift.md): how far two runs' pictures differ, behind CI's tolerance.
- 2026-10-10, [What the installs reach](validation/2026-10-10-what-the-installs-reach.md): the hosts the Rust and slicer installs reached under strace, and that a build and a slice reach none.
- 2026-09-21, [Local integration run-through](validation/2026-09-21-local-integration.md): a checklist for the review branch, section by section.
- 2026-09-20, [Ender bench](validation/2026-09-20-ender-bench.md): the printer seam against a real Marlin board, and what the bed measured.
- 2026-08-28, [Gathering thresholds](validation/2026-08-28-gathering-thresholds.md): what the gathering's and the finder's thresholds were measured at.

## Generated

`apothecary docs generate` writes these pages into `docs/generated/`, which is not
committed. It writes them from the browser tests marked `docs`,
`test_docs_fractal_viewer.py` and `test_docs_printer_monitor.py`. Each `docs.step(...)`
in them is an assertion and a paragraph. Those tests run only under `--generate-docs`,
which the command passes, and an ordinary browser run skips them.
`apothecary serve --refresh-docs` does the same in the background, and
`apothecary docs clean` removes the folder. Walkthrough pages 01 and 02 come from the two
other `test_docs_*.py` files, which are marked `walkthrough` and write `walkthrough/`,
not `docs/generated/`.

The folder does not exist until the pages are generated. Once generated, each page is at
its path under `/docs/`, and says under its title the day it was made and the commit it
was made from:

| Page | Written to |
|---|---|
| Fractal zoom viewer | `docs/generated/fractal-viewer/fractal-viewer.md` |
| Boards and printers: a board's Machine, the Bench | `docs/generated/printer-monitor/printer-monitor.md` |
| Which pictures went together: the gathering map, light and dark | `docs/generated/gathering/which-pictures-went-together.png` and `-dark.png`, written by every browser run of `tests/e2e/test_gathering_map_in_a_browser.py`, not by `docs generate` |
