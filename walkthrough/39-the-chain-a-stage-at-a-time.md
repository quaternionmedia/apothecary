# 39 — The chain, a stage at a time

Written by `tests/e2e/test_the_chain.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

Every journey the page has, in the order of the chain it manages, the page taken to each stage by the [tour](34-the-tour.md): a part designed, made on the printer, cut on the router; the router calibrated by a piece it cut, measured by hand; the board a machine runs on; a deck's knobs on the machines; the site brought up and watched; a print watched by the family's members, a camera and a microphone at the printer; a drawing photographed into shapes, which stand up as parts to design; a printer's bed levelled by shims computed from its readings; a badge composed in a window, a face or a word; and two ends joined by an adapter the server derives between them. Each journey hands the next what it made. Under each is what the tour's box said the page did to stand on each stage, then what the page said of it. [docs/tour.md](../docs/tour.md) is the reference.

**Runtime-bound.** It drives a real browser against `apothecary serve --simulated`, started as a person starts it: a simulated printer, router, devkit and Stream Deck, the scripted firmware tools, and a script that answers as OrcaSlicer's command line does. Every Python process of that server refuses a real serial port.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. Design a part: its numbers, its text, what is kept of it, whether it is ready

The chain starts at a part. The footpedal is chosen among the garage's pieces; its editor is opened as Part › Edit opens it, its numbers controls in Parameters; its SCAD is opened in the editor beside the world; Variants and History hold what was saved and applied; Readiness and Problems say whether it can be made. The picture is Numbers. What this journey hands on is a part a machine can make.

![Design a part: its numbers, its text, what is kept of it, whether it is ready](screenshots/39-01-design-a-part-its-numbers-its-text-what-is-kept-of.png)

```
1 Choose: footpedal chosen; footpedal framed in the world, as f does; Design a part entered, its windows laid out
    Design a part › 1 Choose (the tour): the part, among the site's pieces: what it is drawn from, and its envelope
2 Numbers: footpedal's editor opened, as Part › Edit does
    Design a part › 2 Numbers (the tour): its numbers as controls in Parameters: staged, checked, then Apply in Selected
3 Text: footpedal's SCAD opened in its window, as Part › SCAD does
    Design a part › 3 Text (the tour): its SCAD in the editor: checked as typing stops, rendered once it reads
4 Kept: nothing more to do
    Design a part › 4 Kept (the tour): every variant saved of it, in Variants, and what this tab applied, in History: each drawn again from its row
5 Ready: nothing more to do
    Design a part › 5 Ready (the tour): whether the part is ready to make, in its Readiness; the header's Layout valid and Problems speak of the site's layout, not of the part
```

## 2. Print a part: the part sliced for the printer, its path drawn, the job ready

The part goes to a machine. printer_1's Machine is opened and the footpedal chosen; Slice's stage is the Machine's Print window with the part under makes; See needs a file, so the page slices the footpedal for printer_1 where none is kept, and its path is drawn on the bed; Print's stage is the Print window and Jobs. The picture is Print: the tour arms nothing and starts nothing.

![Print a part: the part sliced for the printer, its path drawn, the job ready](screenshots/39-02-print-a-part-the-part-sliced-for-the-printer-its-p.png)

```
1 Choose: printer_1's Machine opened; footpedal chosen; footpedal named under makes in printer_1's Print window; Print a part entered, its windows laid out
    Print a part › 1 Choose (the tour): a part, among the site's pieces, at the numbers Design a part gave it in Parameters
2 Slice: footpedal chosen
    Print a part › 2 Slice (the tour): the machine's Print window: the part under makes, then Slice
3 See: footpedal chosen; footpedal sliced for printer_1, as Slice does: footpedal.gcode
    Print a part › 3 See (the tour): footpedal.gcode's path is drawn on printer_1 and framed, all of it: the preview slider in its Print goes through each layer
4 Print: footpedal chosen
    Print a part › 4 Print (the tour): control armed in the Machine, ▶ Print, the job in Jobs
5 Measure: footpedal chosen; footpedal's cabinet in Part › Feedback, its newest kept file chosen, none printed or cut from here: a piece made from it elsewhere is filed under it, as Part › View › Feedback does
    Print a part › 5 Measure (the tour): the piece printed, in its part's cabinet, Part › Feedback: each feature it names typed under measured -- or its label clicked on the part, Measure shown in Layers -- and checked against its design, or each fault marked under seen, filed; Take turn takes either into the printer's next slices
```

## 3. Cut a part: its toolpath written for the router, drawn on the table

The same path through another machine. cnc_router's Machine is opened in front, printer_1's kept open beside it, and the router_coupon chosen, a part that says how it is cut; Toolpath's stage is the router's Cut window; See writes the coupon's toolpath where none is kept and draws it on the table; Needs is the router's Status, where it says what it needs before it moves; Cut is the Machine and Jobs; Measure is the coupon's cabinet in Part › Feedback, its toolpath among its pieces and what it names to measure under measured. The picture is See.

![Cut a part: its toolpath written for the router, drawn on the table](screenshots/39-03-cut-a-part-its-toolpath-written-for-the-router-dra.png)

```
1 Choose: cnc_router's Machine opened; router_coupon chosen; router_coupon named under makes in cnc_router's Cut window; Cut a part entered, its windows laid out
    Cut a part › 1 Choose (the tour): a part that says how it is cut, among the site's pieces
2 Toolpath: router_coupon chosen
    Cut a part › 2 Toolpath (the tour): the router's Cut window: the part under makes, then Toolpath
3 See: router_coupon chosen; router_coupon's toolpath written for cnc_router, as Toolpath does: router_coupon-cnc_router.nc
    Cut a part › 3 See (the tour): router_coupon-cnc_router.nc's path is drawn on cnc_router and framed, all of it: the preview slider in its Cut goes through each pass
4 Needs: router_coupon chosen
    Cut a part › 4 Needs (the tour): what the router needs before it moves: its state, its pins, each axis's home
5 Cut: router_coupon chosen
    Cut a part › 5 Cut (the tour): control armed in the Machine, the work zeroed, ▶ Cut, the job in Jobs
6 Measure: router_coupon chosen; router_coupon's cabinet in Part › Feedback, its newest kept file chosen, none printed or cut from here: a piece made from it elsewhere is filed under it, as Part › View › Feedback does
    Cut a part › 6 Measure (the tour): the piece cut, in its part's cabinet, Part › Feedback: each size it names typed under measured, checked against what was designed, filed, and the tool's allowance kept for the router's next toolpaths
```

## 4. Calibrate a router: its 😮's toolpath, saying what to measure

The router that cut a part is trued by a piece made to be measured. cnc_router's Machine stays open and its Cut window names router_emoji under makes, a part no piece of the garage stands for; Toolpath writes its cut where none is kept, draws it on the table and says what a person measures of the piece: an eye, the mouth and the face. Cut is the Machine and Jobs; Measure is the 😮's cabinet in Part › Feedback, opened by its name, under measured what to type; Kept is the Cut window again, where the next Toolpath takes the allowance. The picture is Toolpath: the cut and the calipers are the person's.

![Calibrate a router: its 😮's toolpath, saying what to measure](screenshots/39-04-calibrate-a-router-its-s-toolpath-saying-what-to-m.png)

```
1 Choose: router_emoji named under makes in cnc_router's Cut window; Calibrate a router entered, its windows laid out
    Calibrate a router › 1 Choose (the tour): the 😮 under makes in the router's Cut window: a face cut around, two eyes and a mouth bored, each a circle calipers read across
2 Toolpath: router_emoji's toolpath written for cnc_router, as Toolpath does: router_emoji-cnc_router.nc
    Calibrate a router › 2 Toolpath (the tour): router_emoji-cnc_router.nc's path is drawn on cnc_router and framed, all of it: the preview slider in its Cut goes through each pass
3 Cut: nothing more to do
    Calibrate a router › 3 Cut (the tour): control armed in the Machine, the work zeroed, ▶ Cut, the job in Jobs; at its end the piece's drawer opens in Part › Feedback
4 Measure: router_emoji's cabinet in Part › Feedback, its newest kept file chosen, none printed or cut from here: a piece made from it elsewhere is filed under it, as Part › View › Feedback does
    Calibrate a router › 4 Measure (the tour): the 😮 cut, in its cabinet, Part › Feedback: an eye, the mouth and the face across, typed under measured, Keep: each checked against what was designed, filed
5 Kept: nothing more to do
    Calibrate a router › 5 Kept (the tour): the tool's allowance kept for this router and its tool: Toolpath again takes it, tool_allowance measured, the face's path a little further out
```

## 5. Flash a board: its sketch on the Bench, its Flashing, what it says

A machine runs on a board, and a board on firmware. The simulated devkit stands on its port unpinned, so the page pins it to esp32_blink, as Pin in the piece's Device section does, and opens its Machine: Pin's stage is Selected, where the site says which device is which. The Bench is opened on esp32_blink's sketch, as its ring's Device › Flash sketch does: each build of it with its toolchain. Flash's stage is the board's Flashing window, Hear's its Sketch and its Log. The picture is Hear. Compile, upload and Listen are left to the person.

![Flash a board: its sketch on the Bench, its Flashing, what it says](screenshots/39-05-flash-a-board-its-sketch-on-the-bench-its-flashing.png)

```
1 Pin: /dev/ttyFAKE2 pinned to esp32_blink, as Pin in its Device section does; esp32_blink's Machine opened; esp32_blink framed in the world, as f does; Flash a board entered, its windows laid out
    Flash a board › 1 Pin (the tour): the board on its port pinned to its piece, in Selected: which device is which
2 Bench: the Bench opened on esp32_blink@arduino, as esp32_blink's Device › Flash sketch does
    Flash a board › 2 Bench (the tour): the part's sketch on the Bench: each build of it with its toolchain, and Compile
3 Flash: nothing more to do
    Flash a board › 3 Flash (the tour): the board's Flashing window: the sketch built and uploaded to its port, after asking
4 Hear: nothing more to do
    Flash a board › 4 Hear (the tour): its Sketch and its Log: what it should run, and what it was heard saying
```

## 6. Drive a machine: the Stream Deck, and the printer beside it

Hands on what was made to move. The stream_deck piece is chosen and the Deck window brought forward: its keys and strip as the server draws them. Knobs opens printer_1's Machine beside it, the machine the deck has chosen, where its control is armed before a knob moves anything. The picture is Knobs, the printer disarmed.

![Drive a machine: the Stream Deck, and the printer beside it](screenshots/39-06-drive-a-machine-the-stream-deck-and-the-printer-be.png)

```
1 Deck: stream_deck chosen; stream_deck framed in the world, as f does; Drive a machine entered, its windows laid out
    Drive a machine › 1 Deck (the tour): the Stream Deck + as the server draws it: its keys, its strip, and what it heard
2 Knobs: printer_1's Machine opened
    Drive a machine › 2 Knobs (the tour): its knobs jog the machine chosen on it, once armed: the printer's Machine beside it
3 Screens: stream_deck chosen
    Drive a machine › 3 Screens (the tour): its six screens, named along its strip: a tap on a name shows one, a knob pressed the next; Temps draws the printer's heaters, the Bench both machines
```

## 7. Run a site: its procedure, the family's members, the hub's audit, then its Workspace

The machines one at a time become a site brought up in order, then watched. No machine's window is in this journey, so each one open is closed. Steps is the Procedure, each step a member's of the family and fired through the hub on GO; Members is each member and its door; Audit is the hub's deliveries. A site that is up is watched: Space is the Workspace on the garage, in front of the Procedure; Hour chooses printer_1 and opens its hour there: its state poll by poll, and where a camera over it would keep its frames. The picture is Steps: GO is a person's.

![Run a site: its procedure, the family's members, the hub's audit, then its Workspace](screenshots/39-07-run-a-site-its-procedure-the-family-s-members-the-.png)

```
1 Steps: printer_1's, cnc_router's and esp32_blink's Machines closed: Run a site has no machine in it; Run a site entered, its windows laid out
    Run a site › 1 Steps (the tour): the site's procedure: each step a member's, fired through the family's hub on GO
2 Members: nothing more to do
    Run a site › 2 Members (the tour): each member of the family: how it is reached, and its door to where its step works; joe and alfred each a window of its own beside it, driven from here
3 Audit: nothing more to do
    Run a site › 3 Audit (the tour): the hub's deliveries, newest first: each step, its member, and how it answered
4 Space: the Workspace opened: the Workspace of garage: Choose a machine to see its hour: its state, its readings, the frames its cameras keep, and what each value rests on.
    Run a site › 4 Space (the tour): the site as its evidence has it: each machine's state, heard or quiet, and its pins
5 Hour: printer_1 framed in the world, as f does; the Workspace opened: printer_1's hour in the Workspace: No camera looks at printer_1 yet: add one above it, and choose which of this browser's cameras it is.
    Run a site › 5 Hour (the tour): one machine's hour: its state and heaters poll by poll, and the cameras over it
```

## 8. Watch a print: the members, a camera and a microphone at printer_1, and its drawer

A site that is up is watched while it prints. printer_1's Machine is opened again. Members is where joe's token is made, shown once, to copy into joe's Workshop on joe's own page, where Mic chooses the microphone at the printer and the printer's node; Camera opens printer_1's hour in the Workspace, where a camera over it is added and its device chosen, recorded while a job streamed from here runs; Home is the Machine; Square is Print from here, a square traced with nothing heated; Print is the footpedal under makes, printed to the end; Heard is its drawer in Part › Feedback, where what joe and alfred said of the job is. The picture is Camera: the microphone, the camera and every press are the person's.

![Watch a print: the members, a camera and a microphone at printer_1, and its drawer](screenshots/39-08-watch-a-print-the-members-a-camera-and-a-microphon.png)

```
1 Tokens: printer_1's Machine opened; Watch a print entered, its windows laid out
    Watch a print › 1 Tokens (the tour): the members watching, each in a window of its own beside Members: Hand alfred a token in Family › alfred, then Start following, and Hand joe a token in Family › joe -- the hub gives each its own, shown nowhere -- and Members says both hold one
2 Mic: nothing more to do
    Watch a print › 2 Mic (the tour): joe's window: At the machine printer_1.frame_system.mainboard, the microphone at the printer chosen by its name, not the camera's own, and Test the microphone saying how loud it hears the printer; Listens when joe starts yes, then Start listening, and the preview under it says what joe heard last
3 Camera: printer_1 framed in the world, as f does; the Workspace opened: printer_1's hour in the Workspace: No camera looks at printer_1 yet: add one above it, and choose which of this browser's cameras it is.
    Watch a print › 3 Camera (the tour): printer_1's hour in the Workspace: Add a camera above printer_1, and camera_1's device chosen in its row; kept open, the window records it while a job streamed from here runs
4 Home: nothing more to do
    Watch a print › 4 Home (the tour): control armed in printer_1's Machine, then Home all: the server started again forgets that it was homed
5 Square: nothing more to do
    Watch a print › 5 Square (the tour): nothing heated: Print from here › Choose File › docs/validation/dry-run-square.gcode, then ▶ Print, and the head traces a square 10 mm over the bed; joe's window counts the job heard of, the Workspace says it records
6 Print: footpedal named under makes in printer_1's Print window
    Watch a print › 6 Print (the tour): a part under makes, Slice, then ▶ Print, to the end: the Machine says each stage as it comes -- homing, heating, first layer, printing, parked for the camera every 10 layers as the Print window's camera row keeps it, done -- and the job is in Jobs
7 Heard: footpedal's cabinet in Part › Feedback, its newest kept file chosen, none printed or cut from here: a piece made from it elsewhere is filed under it, as Part › View › Feedback does
    Watch a print › 7 Heard (the tour): the piece's drawer in Part › Feedback, once its job ends: under how it was made, what the members said of the job, joe what it heard of each stage, alfred what camera_1 recorded of each and what it missed
```

## 9. Read a drawing: the whiteboard photographed, squared, read

Last, what is seen becomes parts, and the chain closes. The whiteboard is chosen on the garage's wall; Picture pins the folder's photograph of it there, as its ring's Picture › Folder does, squared and laid in front; Shapes finds its closed strokes; Marks sorts each mark; Models is where an image model is asked and never trusted; Pieces is where Picture › Make stands each shape up, which is left to the person: a piece made is a part, to design. The picture is Marks.

![Read a drawing: the whiteboard photographed, squared, read](screenshots/39-09-read-a-drawing-the-whiteboard-photographed-squared.png)

```
1 Board: printer_1's Machine closed: Read a drawing has no machine in it; whiteboard chosen; whiteboard framed in the world, as f does; Read a drawing entered, its windows laid out
    Read a drawing › 1 Board (the tour): the whiteboard on the garage's wall: a place a picture can lie
2 Picture: whiteboard.png pinned at whiteboard, as its Picture › Folder does
    Read a drawing › 2 Picture (the tour): a photograph of it pinned there: squared to it, sized by it, laid in front
3 Shapes: 3 shapes found at whiteboard, as its Picture › Find shapes › outline does
    Read a drawing › 3 Shapes (the tour): each closed stroke outlined as a shape, with a word for it and how sure it is
4 Marks: nothing more to do
    Read a drawing › 4 Marks (the tour): each mark sorted, a diagram's or writing; the corners it was squared from
5 Models: nothing more to do
    Read a drawing › 5 Models (the tour): an image model asked about a shape chosen on the picture, and never trusted
6 Pieces: nothing more to do
    Read a drawing › 6 Pieces (the tour): Picture › Make stands each shape up as a piece: a part, to design and to make
```

## 10. Level a bed: its readings, what a shim fits, and the shims that level it

A printer's bed is levelled on its mounts. printer_1's Machine is opened; Heat and Probe are the person's, and Runs lists what the bench kept, the printer framed; Compare is the second run less the first, the floor a shim must clear. Measure chooses bed_shims, the piece on printer_1's bed, its numbers in Parameters: the bed screw chosen, a mount's outer diameter typed from calipers, and Keep mount in Fixes keeps both as printer_1's. Shims draws each at its screw; Print slices them for the printer, where Print a part goes on. The picture is Measure: what is measured is the person's.

![Level a bed: its readings, what a shim fits, and the shims that level it](screenshots/39-10-level-a-bed-its-readings-what-a-shim-fits-and-the-.png)

```
1 Heat: printer_1's Machine opened; Level a bed entered, its windows laid out
    Level a bed › 1 Heat (the tour): the bed on at the loaded filament's printing temperature, control armed in the Machine, then about ten minutes' soak: the plate and the probe move as they warm
2 Probe: printer_1 framed in the world, as f does
    Level a bed › 2 Probe (the tour): ▤ Probe hot in Runs: the bed heated, held and probed twice; each run in Runs, heated or cold, the one chosen drawn over the bed
3 Compare: nothing more to do
    Level a bed › 3 Compare (the tour): the second run less the first in Differences: the floor a shim must clear, and the bow, which no shim fixes
4 Measure: bed_shims chosen
    Level a bed › 4 Measure (the tour): what a shim fits, measured at the bench and typed in bed_shims' Parameters: the bed screw chosen, M3 or M4, and the hole typed over where it needs another; the mount's outer diameter where it meets the bed, read with calipers, as the ring; then ⇩ Keep mount in Fixes keeps both as printer_1's
5 Shims: printer_1 framed in the world, as f does
    Level a bed › 5 Shims (the tour): where each screw is, first: Home all in printer_1's Machine, the nozzle jogged over the screw, and ⌖ Here in Fixes keeps it; then each corner's shim in Fixes, drawn at its screw in the world as wide as the mount: the highest none, one under a layer or under the floor skipped
6 Print: nothing more to do
    Level a bed › 6 Print (the tour): Make these in Fixes: the shims rendered at their thicknesses and the mount kept, and sliced for the printer in its Print window to probe first, the bed not yet level; ▶ Print is a person's
7 Fit: bed_shims's cabinet in Part › Feedback, nothing made of it yet, as Part › View › Feedback does
    Level a bed › 7 Fit (the tour): each shim's thickness clicked on bed_shims, Measure shown in Layers, what calipers read typed in its row in Part › Feedback and checked against its design; each on the mount its label names, slot first, its tab out past the mount; then the bed heated, soaked and probed twice again
8 After: nothing more to do
    Level a bed › 8 After (the tour): after less before in Differences, and each reading's range in History against the bound for a stored mesh
```

## 11. Compose a badge: a face or a word, in the Badge window

A part composed in a window of its own. The universe opens, where every part stands, and the badge's editor is opened, as Part › Edit opens it. Pick is the Badge window: six faces, each drawn after its emoji, and the word, each staged in the badge's editor and drawn; Shape is its word and font, or its face's size, there, and its other numbers in Parameters; Make is ⚒ Print or ⚒ Cut, which takes the badge drawn to the garage, where Print a part or Cut a part goes on. The picture is Pick: a face chosen is the person's.

![Compose a badge: a face or a word, in the Badge window](screenshots/39-11-compose-a-badge-a-face-or-a-word-in-the-badge-wind.png)

```
1 Pick: apothecary opened, where Compose a badge stands (garage was open); badge's editor opened, as Part › Edit does; Compose a badge entered, its windows laid out
    Compose a badge › 1 Pick (the tour): a face drawn after its emoji, or the word, in the Badge window: each a cell of the badge's ring, Part › View › Badge, staged and drawn
2 Shape: nothing more to do
    Compose a badge › 2 Shape (the tour): the word typed and its font chosen, or the face's size, in the Badge window; its depth and plate in Parameters; drawn once the controls rest
3 Make: nothing more to do
    Compose a badge › 3 Make (the tour): ⚒ Print takes the badge drawn to the first printer that makes it, ⚒ Cut a face to the router: there Print a part or Cut a part goes on
```

## 12. Join a hose: two ends, each one part at its numbers, and the adapter between them

A part can be made between two others. In the universe, where every part stands, the dust port is chosen and its editor opened, its presets above its numbers in Parameters: a hose's end, a port, a tool's stub, each typed over with what calipers read. ⇄ Adapter in Selected keeps one end; at the other end's numbers it asks the server for the adapter between them. Adapter is the adapter's editor, where each end's fit is said; Ready is whether it can be printed, and ⚒ Make takes it on. The picture is Ends: keeping an end, and the numbers measured, are the person's.

![Join a hose: two ends, each one part at its numbers, and the adapter between them](screenshots/39-12-join-a-hose-two-ends-each-one-part-at-its-numbers-.png)

```
1 Ends: dust_port's editor opened, as Part › Edit does; Join a hose entered, its windows laid out
    Join a hose › 1 Ends (the tour): each end one part at its numbers: a preset chosen in Parameters, what calipers read typed over it; ⇄ Adapter in Selected keeps the first
2 Adapter: nothing more to do
    Join a hose › 2 Adapter (the tour): ⇄ Adapter again at the other end's numbers: the adapter between them derived, drawn, and each end's fit said in Selected
3 Ready: hose_adapter's editor opened, as Part › Edit does
    Join a hose › 3 Ready (the tour): its numbers adjusted and each fit said again after Apply; whether it is ready to print; ⚒ Make takes it to a printer, where Print a part goes on
```

## What this page does not show

- **Anything armed, started, sent or made.** A stage is where a person does those: ▶ Print, ▶ Cut, Upload, GO, a knob turned, Picture › Make. Each is its own page's, named at its stage in the tour's box.
- **A machine that is not there.** Where a stage's board is not pinned or not connected the page stops short and says what the stage needs; [page 34](34-the-tour.md) shows it.
- **A camera's picture.** A browser's camera is a person's to point; pages 01 to 03 go through it.
- **What changes on every run.** Moments are blanked in the pictures and left out of the words.

Run it yourself:

```sh
uv run pytest tests/e2e/test_the_chain.py --start-server   # this page alone
uv run apothecary test all                                 # with every browser test
```
