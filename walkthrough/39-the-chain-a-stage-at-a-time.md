# 39 — The chain, a stage at a time

Written by `tests/e2e/test_the_chain.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

The [tour](34-the-tour.md) takes the page to every stage of every journey, in the order of the chain the page manages. A part is designed, then made on the printer or cut on the router. The router is calibrated by a piece it cut, measured by hand. The board a machine runs on is flashed. A deck's knobs move the machines. The site is brought up and watched. A print is watched by the family's members through a camera and a microphone at the printer. A photographed drawing is read into shapes, which stand up as parts to design. A printer's bed is levelled by shims computed from its readings. A machine is set up as it is built, its numbers kept for it, and upgraded when it changes. Its end mill or its nozzle is changed. Cut a part has a worked example, a badge composed in the badges site, saved, cut on the router and fed back. Design a part has two, shown inside it in the Tour box: a badge composed in a window, as a face, a word or an emoji, and a hose, two ends joined by an adapter the server derives between them. Each journey hands the next what it made, and the box names where a stage goes on. Under each journey is what the Tour box said the page did to stand on each stage, then what the page said of it. [docs/tour.md](../docs/tour.md) is the reference.

**Runtime-bound.** It drives a real browser against `apothecary serve --simulated`, started as the reader starts it. The server has a simulated printer, router, devkit and Stream Deck, the scripted firmware tools, and a script that answers as OrcaSlicer's command line does. Every Python process of that server refuses a real serial port.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. Design a part: its numbers, its text, what is kept of it, whether it is ready

The chain starts at a part. The footpedal is chosen among the garage's pieces. Its editor is opened as Part › Edit opens it, with its numbers as controls in Parameters. Its SCAD is opened in the editor beside the world. Variants and History hold what was saved and applied. Readiness and Problems say whether the part can be made. The picture is Numbers. This journey hands on a part a machine can make.

![Design a part: its numbers, its text, what is kept of it, whether it is ready](screenshots/39-01-design-a-part-its-numbers-its-text-what-is-kept-of.png)

```
1 Choose: footpedal chosen; footpedal framed in the world, as f does; Design a part entered, its windows laid out
    Design a part › 1 Choose (the tour): Choose the part in Site. Selected shows what it is drawn from and its footprint.
2 Numbers: footpedal's editor opened, as Part › Edit does
    Design a part › 2 Numbers (the tour): Change its numbers in Parameters. Changes are staged and checked. Apply, over them, applies them.
3 Text: footpedal's SCAD opened in its window, as Part › SCAD does
    Design a part › 3 Text (the tour): Edit its SCAD in the editor. The text is checked when typing stops and rendered once it reads.
4 Kept: nothing more to do
    Design a part › 4 Kept (the tour): Variants lists every saved variant, and History what this tab applied. A row draws its entry again.
5 Ready: nothing more to do
    Design a part › 5 Ready (the tour): Readiness says whether the part is ready to make. Layout valid and Problems are about the site's layout, not the part.
```

## 2. Print a part: the part sliced for the printer, its path drawn, the job ready

The part goes to a machine. printer_1's Machine is opened and the footpedal chosen. Slice's stage is the Machine's Print window, with the part under makes. See needs a file, so where none is kept the page slices the footpedal for printer_1 and draws its path on the bed. Print's stage is the Print window and Jobs. The picture is Print. The tour arms nothing and starts nothing.

![Print a part: the part sliced for the printer, its path drawn, the job ready](screenshots/39-02-print-a-part-the-part-sliced-for-the-printer-its-p.png)

```
1 Choose: printer_1's Machine opened; footpedal chosen; footpedal named under makes in printer_1's Print window; Print a part entered, its windows laid out
    Print a part › 1 Choose (the tour): Choose a part in Site. Parameters shows the numbers Design a part gave it.
2 Slice: footpedal chosen
    Print a part › 2 Slice (the tour): Open the machine's Print window. Choose the part under makes, then press Slice.
3 See: footpedal chosen; footpedal sliced for printer_1, as Slice does: footpedal.gcode
    Print a part › 3 See (the tour): footpedal.gcode's path is drawn on printer_1 and framed, all of it. The preview slider in printer_1's Print window steps through each layer. bed_shims, standing there, is not drawn while the path is.
4 Print: footpedal chosen
    Print a part › 4 Print (the tour): Arm control in the Machine, then press ▶ Print. The job appears in Jobs.
5 Measure: footpedal chosen; footpedal's cabinet in Part › Feedback, its newest kept file chosen, none printed or cut from here: a piece made from it elsewhere is filed under it, as Part › View › Feedback does
    Print a part › 5 Measure (the tour): Measure the printed piece in Part › Feedback. Type each feature under measured, or mark each fault under seen. Each is checked against the design and filed. Take turn carries it into the printer's next slices.
```

## 3. Cut a part: its toolpath written for the router, drawn on the table

The same path runs through another machine. cnc_router's Machine is opened in front, with printer_1's kept open beside it. The router_coupon is chosen, a part that says how it is cut. Toolpath's stage is the router's Cut window. See writes the coupon's toolpath where none is kept and draws it on the table. Needs is the router's Status, which says what the router needs before it moves. Cut is the Machine and Jobs. Measure is the coupon's cabinet in Part › Feedback, with its toolpath among its pieces and what it names to measure under measured. The picture is See.

![Cut a part: its toolpath written for the router, drawn on the table](screenshots/39-03-cut-a-part-its-toolpath-written-for-the-router-dra.png)

```
1 Choose: cnc_router's Machine opened; router_coupon chosen; router_coupon named under makes in cnc_router's Cut window; cnc_router framed in the world; Cut a part entered, its windows laid out
    Cut a part › 1 Choose (the tour): Choose a part in Site that says how it is cut.
2 Toolpath: router_coupon chosen
    Cut a part › 2 Toolpath (the tour): Open the router's Cut window. Choose the part under makes, then press Toolpath.
3 See: router_coupon chosen; router_coupon's toolpath written for cnc_router, as Toolpath does: router_coupon-cnc_router.nc
    Cut a part › 3 See (the tour): router_coupon-cnc_router.nc's path is drawn on cnc_router and framed, all of it. The preview slider in cnc_router's Cut window steps through each pass.
4 Needs: router_coupon chosen
    Cut a part › 4 Needs (the tour): The router says what it needs before it moves. Its Machine says its state and what clears it. Status shows its pins, and each axis's home is under the pad once control is armed.
5 Cut: router_coupon chosen
    Cut a part › 5 Cut (the tour): Arm control in the Machine, zero the work, then press ▶ Cut. The job appears in Jobs.
6 Measure: router_coupon chosen; router_coupon's cabinet in Part › Feedback, its newest kept file chosen, none printed or cut from here: a piece made from it elsewhere is filed under it, as Part › View › Feedback does
    Cut a part › 6 Measure (the tour): Measure the cut piece in Part › Feedback. Type each size under measured. Each is checked against the design and filed, and the tool's allowance is kept for the router's next toolpaths.
```

## 4. Calibrate a router: its 😮's toolpath, saying what to measure

The router that cut a part is trued by a piece made to be measured. cnc_router's Machine stays open, and its Cut window names router_emoji under makes, a part no piece of the garage stands for. Tiles sets the Cut window to 2 by 2. Toolpath writes the four faces where no cut is kept, draws them on the table and says what to measure: the spacing across and up between tiles, then an eye, the mouth and the face of tile a. Cut is the Machine and Jobs. Measure is the 😮's cabinet in Part › Feedback, opened by its name, with what to type under measured. Kept is the Cut window again, where the next Toolpath takes the allowance. Rotary names the 12 mm face under makes, tiled 4 by 3 for the rotary's bar; wrapped is chosen by the reader where a rotary is fitted. The picture is Toolpath. The tour does not cut or measure.

![Calibrate a router: its 😮's toolpath, saying what to measure](screenshots/39-04-calibrate-a-router-its-s-toolpath-saying-what-to-m.png)

```
1 Choose: router_emoji named under makes in cnc_router's Cut window; Calibrate a router entered, its windows laid out
    Calibrate a router › 1 Choose (the tour): Choose the 😮 under makes in the router's Cut window. Its face, eyes and mouth are circles calipers read across.
2 Tiles: tiles set to 2 by 2 in cnc_router's Cut window
    Calibrate a router › 2 Tiles (the tour): Set tiles to 2 by 2 in the Cut window. Four faces are cut in one file, a known distance apart along X and along Y. The distance between two of them says how far each axis moves, whatever the tool's width.
3 Toolpath: router_emoji's toolpath written for cnc_router, as Toolpath does: router_emoji-cnc_router.nc
    Calibrate a router › 3 Toolpath (the tour): router_emoji-cnc_router.nc's path is drawn on cnc_router and framed, all of it. The preview slider in cnc_router's Cut window steps through each pass. router_coupon, standing there, is not drawn while the path is.
4 Cut: nothing more to do
    Calibrate a router › 4 Cut (the tour): Arm control in the Machine, zero the work, then press ▶ Cut. The job appears in Jobs. When it ends, the piece's drawer opens in Part › Feedback.
5 Measure: router_emoji's cabinet in Part › Feedback, its newest kept file chosen, none printed or cut from here: a piece made from it elsewhere is filed under it, as Part › View › Feedback does
    Calibrate a router › 5 Measure (the tour): Measure in Part › Feedback. Across and up are from an edge of a cut on tile a to the same edge on the tile beside it and behind it. Then tile a's eye, mouth and face. Type them under measured and press Keep.
6 Kept: nothing more to do
    Calibrate a router › 6 Kept (the tour): The tool's allowance is kept for this router and its tool, and the next Toolpath takes it. What the spacings say of X and Y is said with the controller's setting that would correct each. Nothing is sent to the controller.
7 Rotary: badge named under makes in cnc_router's Cut window; tiles set to 4 by 3, every tile diameter=12, tool=1, stroke=1, thickness=2, depth=0.6, stock_margin=5 in cnc_router's Cut window
    Calibrate a router › 7 Rotary (the tour): Where the rotary is fitted, with the 1 mm end mill: the 12 mm face is under makes, tiled 4 by 3. Choose wrapped in the rotary row and press Toolpath. It engraves twelve faces, four along the stock and three round it. Measure across along the stock, round straight across with calipers, and the stock across. Round says how far A turns.
```

## 5. Flash a board: its sketch on the Bench, its Flashing, what it says

A machine runs on a board, and a board runs on firmware. The simulated devkit stands on its port unpinned. The page pins it to esp32_blink, as Pin in the piece's Device section does, and opens its Machine. Pin's stage is Selected, where the site says which device is which. The Bench is opened on esp32_blink's sketch, as its ring's Device › Flash sketch opens it, and lists each build of the sketch with its toolchain. Flash's stage is the board's Flashing window. Hear's stage is its Sketch and its Log. The picture is Hear. The tour leaves Compile, upload and Listen undone.

![Flash a board: its sketch on the Bench, its Flashing, what it says](screenshots/39-05-flash-a-board-its-sketch-on-the-bench-its-flashing.png)

```
1 Pin: /dev/ttyFAKE2 pinned to esp32_blink, as Pin in its Device section does; esp32_blink's Machine opened; esp32_blink framed in the world, as f does; Flash a board entered, its windows laid out
    Flash a board › 1 Pin (the tour): Pin the board on its port to its piece, in its Device window. That says which device is which.
2 Bench: the Bench opened on esp32_blink@arduino, as esp32_blink's Device › Flash sketch does
    Flash a board › 2 Bench (the tour): Open the part's sketch on the Bench. Each build is listed with its toolchain, and Compile builds it.
3 Flash: nothing more to do
    Flash a board › 3 Flash (the tour): Open the board's Flashing window. It builds the sketch and uploads it to the port, after asking.
4 Hear: nothing more to do
    Flash a board › 4 Hear (the tour): Sketch shows what the board should run. Log shows what it was heard saying.
```

## 6. Drive a machine: the Stream Deck, and the printer beside it

Hands go on what was made to move. The stream_deck piece is chosen and the Deck window brought forward, with its keys and strip as the server draws them. Knobs opens printer_1's Machine beside it. That is the machine the deck has chosen, and its control is armed there before a knob moves anything. The picture is Knobs, with the printer disarmed.

![Drive a machine: the Stream Deck, and the printer beside it](screenshots/39-06-drive-a-machine-the-stream-deck-and-the-printer-be.png)

```
1 Deck: stream_deck chosen; stream_deck framed in the world, as f does; Drive a machine entered, its windows laid out
    Drive a machine › 1 Deck (the tour): The Stream Deck + is shown as the server draws it: its keys, its strip and what it heard.
2 Knobs: printer_1's Machine opened
    Drive a machine › 2 Knobs (the tour): Once armed, its knobs jog the machine chosen on it. The printer's Machine is open beside it.
3 Screens: stream_deck chosen
    Drive a machine › 3 Screens (the tour): Its six screens are named along its strip. Tap a name to show one, or press a knob for the next. Temps draws the printer's heaters, and Bench shows both machines.
```

## 7. Run a site: its procedure, the family's members, the hub's audit, then its Workspace

The machines become a site, brought up in order and then watched. No machine's window is in this journey, so each open one is closed. Steps is the Procedure. Each step belongs to a member of the family and is fired through the hub on GO. Members is each member and its door. Audit is the hub's deliveries. A site that is up is watched. Space is the Workspace on the garage, in front of the Procedure. Hour chooses printer_1 and opens its hour there, which shows its state poll by poll and where a camera over it would keep its frames. The picture is Steps. The tour does not press GO.

![Run a site: its procedure, the family's members, the hub's audit, then its Workspace](screenshots/39-07-run-a-site-its-procedure-the-family-s-members-the-.png)

```
1 Steps: printer_1's, cnc_router's and esp32_blink's Machines closed: Run a site has no machine in it; Run a site entered, its windows laid out
    Run a site › 1 Steps (the tour): The site's procedure lists its steps. Each step is a member's, and GO fires it through the family's hub.
2 Members: nothing more to do
    Run a site › 2 Members (the tour): Members lists each member, how it is reached and its door to where its step works. joe and alfred each have a window of their own beside it.
3 Audit: nothing more to do
    Run a site › 3 Audit (the tour): The hub's deliveries are listed newest first: each step, its member and how it answered.
4 Space: the Workspace opened: the Workspace of garage: Choose a machine to see its hour: its state, its readings, the frames its cameras keep, and what each value rests on.
    Run a site › 4 Space (the tour): The Workspace shows the site as its evidence has it: each machine's state, heard or quiet, and its pins.
5 Hour: printer_1 framed in the world, as f does; the Workspace opened: printer_1's hour in the Workspace: No camera looks at printer_1 yet: add one above it, and choose which of this browser's cameras it is.
    Run a site › 5 Hour (the tour): One machine's hour shows its state and heaters poll by poll, and the cameras over it.
```

## 8. Watch a print: the members, a camera and a microphone at printer_1, and its drawer

A site that is up is watched while it prints. printer_1's Machine is opened again. Members is where joe's token is made and shown once. The token is copied into joe's Workshop on joe's own page, where Mic chooses the microphone at the printer and the printer's node. Camera opens printer_1's hour in the Workspace. A camera over the printer is added there and its device chosen, and it records while a job streamed from here runs. Home is the Machine. Square is Print from here, a square traced with nothing heated. Print is the footpedal under makes, printed to the end. Heard is the footpedal's drawer in Part › Feedback, which holds what joe and alfred said of the job. The picture is Camera. The tour sets no microphone or camera and presses nothing.

![Watch a print: the members, a camera and a microphone at printer_1, and its drawer](screenshots/39-08-watch-a-print-the-members-a-camera-and-a-microphon.png)

```
1 Tokens: printer_1's Machine opened; Watch a print entered, its windows laid out
    Watch a print › 1 Tokens (the tour): In Family › alfred, press Hand alfred a token, then Start following. In Family › joe, press Hand joe a token. The hub shows a token nowhere. Members says both hold one.
2 Mic: nothing more to do
    Watch a print › 2 Mic (the tour): In joe's window, set At the machine to printer_1.frame_system.mainboard and choose the microphone at the printer. Test the microphone says how loud it hears the printer. Set Listens when joe starts to yes, then press Start listening.
3 Camera: printer_1 framed in the world, as f does; the Workspace opened: printer_1's hour in the Workspace: No camera looks at printer_1 yet: add one above it, and choose which of this browser's cameras it is.
    Watch a print › 3 Camera (the tour): Open printer_1's hour in the Workspace. Press Add a camera above printer_1 and choose camera_1's device. Keep the window open: it records while a job streamed from here runs.
4 Home: nothing more to do
    Watch a print › 4 Home (the tour): Arm control in printer_1's Machine, then press Home all. A restarted server forgets that the printer was homed.
5 Square: nothing more to do
    Watch a print › 5 Square (the tour): This stage heats nothing. Under Print from here, choose docs/validation/dry-run-square.gcode, then press ▶ Print. The head traces a square 10 mm over the bed. joe's window counts the job, and the Workspace says it is recording.
6 Print: footpedal named under makes in printer_1's Print window
    Watch a print › 6 Print (the tour): Choose a part under makes, press Slice, then ▶ Print. The Machine names each stage: homing, heating, first layer, printing, parked for the camera every 10 layers, done. The Print window's camera row sets the parking.
7 Heard: footpedal's cabinet in Part › Feedback, its newest kept file chosen, none printed or cut from here: a piece made from it elsewhere is filed under it, as Part › View › Feedback does
    Watch a print › 7 Heard (the tour): When the job ends, open the piece's drawer in Part › Feedback. It lists what the members said of the job: what joe heard at each stage, and what alfred's camera_1 recorded and missed.
```

## 9. Read a drawing: the whiteboard photographed, squared, read

Last, what is seen becomes parts, and the chain closes. The whiteboard is chosen on the garage's wall. Picture pins the folder's photograph of it there, as its ring's Picture › Folder does, squared and laid in front. Shapes finds its closed strokes. Marks sorts each mark. Models is where an image model is asked and never trusted. Pieces is where Picture › Make stands each shape up, which the tour does not do. A piece made is a part to design. The picture is Marks.

![Read a drawing: the whiteboard photographed, squared, read](screenshots/39-09-read-a-drawing-the-whiteboard-photographed-squared.png)

```
1 Board: printer_1's Machine closed: Read a drawing has no machine in it; whiteboard chosen; whiteboard framed in the world, as f does; Read a drawing entered, its windows laid out
    Read a drawing › 1 Board (the tour): The whiteboard on the garage's wall is a place a picture can lie.
2 Picture: whiteboard.png pinned at whiteboard, as its Picture › Folder does
    Read a drawing › 2 Picture (the tour): A photograph of the whiteboard is pinned there: squared to it, sized by it and laid in front.
3 Shapes: 3 shapes found at whiteboard, as its Picture › Find shapes › outline does
    Read a drawing › 3 Shapes (the tour): Each closed stroke is outlined as a shape, with a word for it and how sure that word is.
4 Marks: nothing more to do
    Read a drawing › 4 Marks (the tour): Each mark is sorted as a diagram's or as writing. The corners the picture was squared from are shown.
5 Models: nothing more to do
    Read a drawing › 5 Models (the tour): Choose a shape on the picture and ask an image model about it. Its answer is shown and never trusted.
6 Pieces: nothing more to do
    Read a drawing › 6 Pieces (the tour): Picture › Make stands each shape up as a piece: a part to design and to make.
```

## 10. Feed a printer: what it feeds of what it is asked, and what its retractions lose

A printer is checked before a part is printed on it. printer_1's Machine is opened. Heat is left to the reader: the nozzle at the filament's temperature, with control armed. Mark is a pen on the filament, 120 mm above the extruder. Feed is Extrude 100 mm in the Print window's extrusion row, which the tour does not press. Measure is what is left to the mark, typed and kept: the row says what was fed of what was asked. Return is Retract and return, and what the nozzle showed after. The picture is Measure. The tour heats nothing and feeds nothing.

![Feed a printer: what it feeds of what it is asked, and what its retractions lose](screenshots/39-10-feed-a-printer-what-it-feeds-of-what-it-is-asked-a.png)

```
1 Heat: printer_1's Machine opened; Feed a printer entered, its windows laid out
    Feed a printer › 1 Heat (the tour): Arm control in the Machine and set the hotend to the filament's temperature in its pad, under Heaters. The check feeds plastic through a hot nozzle, and is refused through a cold one.
2 Mark: nothing more to do
    Feed a printer › 2 Mark (the tour): Mark the filament 120 mm above where it enters the extruder, with a pen or a piece of tape. What is left to the mark after the feed says what was fed.
3 Feed: nothing more to do
    Feed a printer › 3 Feed (the tour): Press Extrude 100 mm in the Print window's extrusion row. It feeds for about a minute, in ten slow moves. The tour does not press it.
4 Measure: nothing more to do
    Feed a printer › 4 Measure (the tour): Measure from the extruder's inlet to the mark, type it under mm left and press Keep. 20 mm left is all that was asked. The row says what was fed, and what to look at where the printer fed short.
5 Return: nothing more to do
    Feed a printer › 5 Return (the tour): Press Retract and return and watch the nozzle: five retractions at a print's speeds, then a little fed. Press Came at once, or Hesitated where the plastic waited or came thin.
```

## 11. Place a nozzle: a ladder of strips, and the step that lays the first layer flat

A printer's nozzle is placed over its bed for the first layer. Ladder is the button beside the Print window's first layer row, which slices strips each laid 0.05 mm lower than the one before, as one print. Print is left to the reader. Read is the strips, from the left: the one pressed flat into one sheet. Keep is that strip's step chosen in the first layer row, which every slice after takes. The journey hands on to Level a bed and to Print a part. The picture is Ladder. The tour slices no ladder and keeps no offset.

![Place a nozzle: a ladder of strips, and the step that lays the first layer flat](screenshots/39-11-place-a-nozzle-a-ladder-of-strips-and-the-step-tha.png)

```
1 Ladder: Place a nozzle entered, its windows laid out
    Place a nozzle › 1 Ladder (the tour): Press Ladder beside the first layer row in the Print window. It slices a row of strips for this printer, the first as the probe puts the nozzle and each after it 0.05 mm lower, as one print.
2 Print: nothing more to do
    Place a nozzle › 2 Print (the tour): Arm control in the Machine and press ▶ Print. The strips are laid after the bed's wait and its probe. The tour does not press ▶ Print.
3 Read: nothing more to do
    Place a nozzle › 3 Read (the tour): Read the strips from the left. Lines pressed flat into one smooth sheet are right. Lines round and standing apart are high: look to the right. Lines thin, see-through or scraped are low: look to the left.
4 Keep: nothing more to do
    Place a nozzle › 4 Keep (the tour): Choose the right strip's step in the first layer row: the second strip is 0.05 mm lower, the third 0.10. The row keeps it for the printer, and every slice made after takes it.
```

## 12. Level a bed: its readings, what a shim fits, and the shims that level it

A printer's bed is levelled on its mounts. printer_1's Machine is opened. Heat and Probe are left to the reader. Runs lists what the bench kept, with the printer framed. Compare is the second run less the first, the floor a shim must clear. Measure chooses bed_shims, the piece on printer_1's bed, with its numbers in Parameters. The bed screw is chosen there and a mount's outer diameter typed from calipers, and Keep mount in Fixes keeps both as printer_1's. Shims draws each shim at its screw. Print slices them for the printer, where Print a part goes on. The picture is Measure. The measuring is left to the reader.

![Level a bed: its readings, what a shim fits, and the shims that level it](screenshots/39-12-level-a-bed-its-readings-what-a-shim-fits-and-the-.png)

```
1 Heat: Level a bed entered, its windows laid out
    Level a bed › 1 Heat (the tour): Arm control in the Machine. ▤ Probe hot, in the next stage, heats the bed to the loaded filament's bed temperature and holds it there for the seconds typed beside it. The bed is held because the plate and the probe move as they warm.
2 Probe: printer_1 framed in the world, as f does
    Level a bed › 2 Probe (the tour): Press ▤ Probe hot in Runs. The bed is heated, held and probed twice. Runs lists each run, and the one chosen is drawn over the bed.
3 Compare: nothing more to do
    Level a bed › 3 Compare (the tour): Differences shows the second run less the first. That gives the floor a shim must clear, and the bow, which no shim fixes.
4 Measure: bed_shims chosen
    Level a bed › 4 Measure (the tour): In bed_shims' Parameters, choose the bed screw, M3 or M4, and type the mount's outer diameter where it meets the bed as the ring. ⇩ Keep mount in Fixes keeps both as printer_1's.
5 Shims: printer_1 framed in the world, as f does
    Level a bed › 5 Shims (the tour): Press Home all in printer_1's Machine, jog the nozzle over each screw and press ⌖ Here in Fixes. Fixes lists each corner's shim, drawn at its screw. The highest corner gets none, and a shim thinner than a layer is skipped.
6 Print: bed_shims named under makes in printer_1's Print window
    Level a bed › 6 Print (the tour): Press Make these in Fixes. The shims are rendered and sliced in the printer's Print window. The slice probes first, because the bed is not yet level. The tour does not press ▶ Print.
7 Fit: bed_shims's cabinet in Part › Feedback, nothing made of it yet, as Part › View › Feedback does
    Level a bed › 7 Fit (the tour): With Measure shown in Layers, click each shim's thickness on bed_shims and type what calipers read in Part › Feedback. Fit each shim on the mount its label names, slot first, tab out. Then press ▤ Probe hot in Runs again.
8 After: nothing more to do
    Level a bed › 8 After (the tour): Differences shows after less before. History shows each reading's range against the bound for a stored mesh.
```

## 13. Set up a machine: chosen, pinned, asked, measured and kept as it is built

A machine standing in a site for the first time is set up. cnc_router is chosen, and Selected says the part it is built from and where its working area's figure comes from. Pin is Pinned beside Selected, where Flash a board goes on for a board never flashed. Ask is its Machine, with what its board answered. Measure opens the router's own numbers in Parameters: its working area, its table and its base. Keep is the same window, where ⇩ Keep here keeps what is staged for this machine, in this site. Prove is its Cut window, where Calibrate a router goes on. The picture is Measure. The tour types no number and keeps none.

![Set up a machine: chosen, pinned, asked, measured and kept as it is built](screenshots/39-13-set-up-a-machine-chosen-pinned-asked-measured-and-.png)

```
1 Stand: cnc_router's Machine opened; cnc_router framed in the world, as f does; Set up a machine entered, its windows laid out
    Set up a machine › 1 Stand (the tour): Choose the machine in Site. Selected says the part it is built from, its working area and where that figure comes from.
2 Pin: nothing more to do
    Set up a machine › 2 Pin (the tour): Plug its board in and pin it to the machine in its Device window. Pinned lists every pin. A board that was never flashed is flashed first.
3 Ask: nothing more to do
    Set up a machine › 3 Ask (the tour): Its Machine says what the board answered: its firmware and its state. Selected says how far it travels. Until a board answers, the Machine opens as the site plans it.
4 Measure: cnc_router's editor opened, as Part › Edit does
    Set up a machine › 4 Measure (the tour): Measure the machine: its working area, its table or bed, its base. Type each in Parameters where it is not the part's own, and what it is fitted with: its end mill, and a tick for each thing it has. Apply draws the machine at them.
5 Keep: nothing more to do
    Set up a machine › 5 Keep (the tour): Press ⇩ Keep here. The numbers are kept for this machine, in this site. It is drawn at them for everyone, and its working volume follows. The part is not changed.
6 Prove: nothing more to do
    Set up a machine › 6 Prove (the tour): A machine set up is proved by a piece it makes. Calibrate a router cuts a face and keeps the tool's allowance. Level a bed probes a printer's bed and makes its shims. Drive a machine moves it by hand.
```

## 14. Upgrade a machine: what changed, its new numbers, and what to probe again

A machine already set up has changed. cnc_router is chosen, and Selected says what is kept for it now and what it is fitted with. Numbers opens the router's own numbers in Parameters, where a longer table or another end mill is typed and Apply draws it. Keep is the same window, where ⇩ Keep here replaces what was kept. Stale is its Machine: a table map and a tool's allowance were measured on the machine as it was. Prove is its Cut window, where Calibrate a router goes on. The picture is Numbers. The tour types no number and keeps none.

![Upgrade a machine: what changed, its new numbers, and what to probe again](screenshots/39-14-upgrade-a-machine-what-changed-its-new-numbers-and.png)

```
1 Changed: cnc_router framed in the world, as f does; Upgrade a machine entered, its windows laid out
    Upgrade a machine › 1 Changed (the tour): Choose the machine that changed. Selected says what is kept for it now and lists what it is fitted with. A change is one of its numbers: a longer table, another end mill, a probe fitted or taken off. A board swapped for another kind is not kept by the page yet.
2 Numbers: nothing more to do
    Upgrade a machine › 2 Numbers (the tour): Type the new numbers in Parameters: its size, its end mill's diameter, or a tick for what it has, its rotary among them (with_rotary, and where its chuck and axis stand). Apply draws the machine at them, and Ghost shows it as it was.
3 Keep: nothing more to do
    Upgrade a machine › 3 Keep (the tour): Press ⇩ Keep here. The numbers kept before are replaced, and the machine is drawn as it is built now for everyone. The part's own lets them go.
4 Stale: nothing more to do
    Upgrade a machine › 4 Stale (the tour): A change makes some of what was kept untrue. A table map and a bed's readings were probed on the bed as it was: probe again. A tool's allowance is kept for the tool it was measured with. A file kept for the old size is checked against the working area when it is started.
5 Axis: nothing more to do
    Upgrade a machine › 5 Axis (the tour): Where the rotary is what changed: plug it into A-Motor, arm the Machine, and press Set for the rotary in its pad's Rotary. It says when the controller is set. Turn A 90° and watch the chuck turn a quarter. Then jog the bit's tip onto the tailstock centre's point, zero X, Y, Z and A there, and X again where the stock begins. Where no axis changed, go on.
6 Prove: nothing more to do
    Upgrade a machine › 6 Prove (the tour): The machine as it is now is proved by a piece it makes. Calibrate a router cuts a face and keeps the tool's allowance. Level a bed probes a printer's bed again.
```

## 15. Change a tool: the one fitted, what follows from another, the rack and the record

A machine's tool is changed. cnc_router is chosen, and the Tool window draws the end mill fitted to it. Describe is What follows, which says what a toolpath takes from the tool fitted, and from another once its numbers are set in the Tool window. Rack holds the tools not fitted. Keep opens the router's numbers in Parameters, where a tool staged is seen, and ⇩ Keep here keeps it. Again is the Record, and hands on to Calibrate a router, since an allowance is its bit's own. The picture is Describe. The tour describes no tool and keeps none.

![Change a tool: the one fitted, what follows from another, the rack and the record](screenshots/39-15-change-a-tool-the-one-fitted-what-follows-from-ano.png)

```
1 Fitted: cnc_router's and printer_1's Machines closed: Change a tool has no machine in it; Change a tool entered, its windows laid out
    Change a tool › 1 Fitted (the tour): Choose the machine whose tool is changed. The Tool window draws the end mill or the nozzle fitted to it now, to its numbers, and says whether that is kept here or as its part ships it.
2 Describe: nothing more to do
    Change a tool › 2 Describe (the tour): Set the numbers of the tool going on: an end mill's width, flutes and cutting length, or a nozzle's bore and what it is made of. What follows says what a toolpath or a slice would take from it, and what it would refuse, before anything is kept.
3 Rack: nothing more to do
    Change a tool › 3 Rack (the tour): The Rack holds the tools not fitted. To rack keeps the one described under a name, and Use on a row puts that tool in the controls. A photograph of the tool coming off or going on may be chosen in the Tool window, or from a row's Photo. It is optional.
4 Keep: nothing more to do
    Change a tool › 4 Keep (the tour): Press Stage in the Tool window. The numbers are staged on the machine, as Parameters shows. ⇩ Keep here keeps them, in the Tool window or in Selected, and the machine has the new tool for everyone. The part's own lets it go.
5 Again: nothing more to do
    Change a tool › 5 Again (the tour): The Record has the change, dated. What was found with the old tool is not the new one's. A router's allowance is kept for the width it was measured with: Calibrate a router cuts a face with the new one. A printer's first-layer offset is kept for each bore: print a one-layer square and keep what it shows.
```

## 16. Diagnose a board: its circuit drawn, and what the readings taken on it rule out

A controller that stopped answering is diagnosed. cnc_router is chosen, and Part › Circuit draws its board from the circuit kept beside its part: each socket, part and test point by the side of the board it is on, the board's outline dashed where its places were worked out and not read. Off, On and Cable are the order the checks are taken in: every one with the power off, then those with it on, and a cable last, held back until the rails it would meet have read good. A reading is filed at the command line, and Read again reads it. Fix is the failure left. The picture is Board. The tour files no reading and touches no machine.

![Diagnose a board: its circuit drawn, and what the readings taken on it rule out](screenshots/39-16-diagnose-a-board-its-circuit-drawn-and-what-the-re.png)

```
1 Board: anolex_4060_evo_ultra_2's board in Part › Circuit, as Part › View › Circuit does; Diagnose a board entered, its windows laid out
    Diagnose a board › 1 Board (the tour): The router's controller board, drawn from its circuit. Each thing is coloured by the side of the board it is on, and the board's outline is dashed where its places were worked out and not read. Click one to see what it is and where that came from.
2 Off: nothing more to do
    Diagnose a board › 2 Off (the tour): Unplug the supply and every cable. Take the check the window names next with a meter, and file what it reads with the command under it. Press Read again. Each reading rules out the failures that do not fit it.
3 On: nothing more to do
    Diagnose a board › 3 On (the tour): When no check with the power off is left, the window names one with it on. Plug the supply in with the motor and the USB cable still out, and read the rails it asks for.
4 Cable: nothing more to do
    Diagnose a board › 4 Cable (the tour): A cable goes in last. The window holds that check back until both rails and the socket itself have read good, and says what it waits for.
5 Fix: nothing more to do
    Diagnose a board › 5 Fix (the tour): One failure left says its fix. Where none is left, what is wrong is nothing written for this board. apothecary circuit export writes the board, its readings and what they say as a graph for codecarto.
```

## 17. Cut a part, a badge: one badge composed, saved, and its toolpath drawn on the table

A badge is taken from its marks to its cabinet. The badges site opens on its set, and the set's editor opens at the numbers the set was kept with. Compose is the Badge window, with the Set window to choose a mark and Characters to choose an emoji. Save is the set's Variants, where its numbers are saved under a name. Then the garage opens, with the variants the tab drew. Toolpath is the router's Cut window, with badge_set under makes as it was drawn. See writes its toolpath and draws it on the table. Send is the Machine and Jobs, and Watch is Jobs and Status. Feedback is badge_set's cabinet, where New variant copies the saved variant and goes back to Compose. The picture is See. The tour arms nothing and starts nothing.

![Cut a part, a badge: one badge composed, saved, and its toolpath drawn on the table](screenshots/39-17-cut-a-part-a-badge-one-badge-composed-saved-and-it.png)

```
1 Compose: badges opened, where Cut a part, a badge › Compose stands (garage was open); set's editor opened, as Part › Edit does; Cut a part, a badge entered, its windows laid out
    Cut a part, a badge › 1 Compose (the tour): Choose a mark in the Set window and change it in the Badge window. Press ☺ to choose an emoji in Characters, or type the word. The plate is drawn once the controls rest.
2 Save: set's SCAD opened in its window, as Part › SCAD does
    Cut a part, a badge › 2 Save (the tour): Type the variant's name in the SCAD window and press Save there, or Ctrl+S. Its numbers are saved in git and listed in Variants, and what is cut of it is filed under it.
3 Toolpath: garage opened, where Cut a part, a badge › Toolpath stands (badges was open); cnc_router's Machine opened; badge_set named under makes in cnc_router's Cut window; Cut a part, a badge entered, its windows laid out
    Cut a part, a badge › 3 Toolpath (the tour): The router's Cut window has the badge under makes, as it was drawn. Set the stock, the depth and the tool, then press Toolpath.
4 See: badge_set's toolpath written for cnc_router, as Toolpath does: badge_set-cnc_router.nc
    Cut a part, a badge › 4 See (the tour): badge_set-cnc_router.nc's path is drawn on cnc_router and framed, all of it. The preview slider in cnc_router's Cut window steps through each pass. router_coupon, standing there, is not drawn while the path is.
5 Send: nothing more to do
    Cut a part, a badge › 5 Send (the tour): Arm control in the Machine, zero the work, then press ▶ Cut. The job appears in Jobs.
6 Watch: nothing more to do
    Cut a part, a badge › 6 Watch (the tour): Jobs follows the job as it runs, and Status shows the router's state.
7 Feedback: badge_set's cabinet in Part › Feedback, its newest kept file chosen, none printed or cut from here: a piece made from it elsewhere is filed under it, as Part › View › Feedback does
    Cut a part, a badge › 7 Feedback (the tour): Type what you measured of the badge in Feedback and press Keep. New variant saves a copy of the variant under a new name and goes back to Compose.
```

## 18. Compose a badge: a face, a word or an emoji, in the Badge window

A part is composed in a window of its own. The universe opens, where every part stands, and the badge's editor is opened as Part › Edit opens it. Pick is the Badge window, which holds the badge's three kinds, a face, an emoji and a word, and for a face six faces, each drawn after its emoji. Each is staged in the badge's editor and drawn. Shape is the badge's word and font, its face's size, or its emoji chosen in Characters, with its other numbers in Parameters. What is wrong with the badge as drawn is listed there and marked on the piece. Make is ⚒ Print or ⚒ Cut, which takes the badge drawn to the garage, where Print a part or Cut a part goes on. The picture is Pick. Choosing a kind is left to the reader.

![Compose a badge: a face, a word or an emoji, in the Badge window](screenshots/39-18-compose-a-badge-a-face-a-word-or-an-emoji-in-the-b.png)

```
1 Pick: apothecary opened, where Design a part, a badge › Pick stands (garage was open); badge's editor opened, as Part › Edit does; Design a part, a badge entered, its windows laid out
    Design a part, a badge › 1 Pick (the tour): In the Badge window, choose a face, the word or an emoji. A face and the word are cells of the badge's ring, Part › View › Badge.
2 Shape: nothing more to do
    Design a part, a badge › 2 Shape (the tour): Type the word and choose its font, set the face's size, or press ☺ to choose an emoji in Characters. Set depth and plate in Parameters. The badge is drawn once the controls rest. What is wrong with it is listed, and marked on the piece.
3 Make: nothing more to do
    Design a part, a badge › 3 Make (the tour): At the foot of the Badge window, ⚒ Print takes the badge to the first printer that makes it, and ⚒ Cut takes a face or an emoji to the router. From there, Print a part or Cut a part goes on.
```

## 19. Join a hose: two ends, each one part at its numbers, and the adapter between them

A part can be made between two others. In the universe, where every part stands, the dust port is chosen and its editor opened. Its presets stand above its numbers in Parameters: a hose's end, a port, a tool's stub. Each is typed over with what calipers read. ⇄ Adapter in Selected keeps one end. At the other end's numbers it asks the server for the adapter between them. Adapter is the adapter's editor, which says each end's fit. Ready is whether the adapter can be printed, and ⚒ Make takes it on. The picture is Ends. Keeping an end and measuring the numbers are left to the reader.

![Join a hose: two ends, each one part at its numbers, and the adapter between them](screenshots/39-19-join-a-hose-two-ends-each-one-part-at-its-numbers-.png)

```
1 Ends: apothecary opened, where Design a part, a hose › Ends stands (garage was open); dust_port's editor opened, as Part › Edit does; Design a part, a hose entered, its windows laid out
    Design a part, a hose › 1 Ends (the tour): Each end is one part at its own numbers. Choose a preset in Parameters, or type what calipers read. ⇄ Adapter in Selected keeps the first end.
2 Adapter: nothing more to do
    Design a part, a hose › 2 Adapter (the tour): Set the other end's numbers and press ⇄ Adapter again. The adapter between the two is derived and drawn, and Selected says how each end fits.
3 Ready: hose_adapter's editor opened, as Part › Edit does
    Design a part, a hose › 3 Ready (the tour): Adjust the adapter's numbers. After Apply, each fit is said again, and whether it is ready to print. ⚒ Make takes it to a printer, where Print a part goes on.
```

## What this page does not show

- **Anything armed, started, sent or made.** Those are done at a stage and not by the tour: ▶ Print, ▶ Cut, Upload, GO, a knob turned, Picture › Make. Each has its own page, named at its stage in the Tour box.
- **A machine that is not there.** Where a stage's board is not pinned or not connected, the page stops short and says what the stage needs. [Page 34](34-the-tour.md) shows it.
- **A camera's picture.** The tour does not point a browser's camera. Pages 01 to 03 go through it.
- **What changes on every run.** Moments are blanked in the pictures and left out of the words.

Run it yourself:

```sh
uv run pytest tests/e2e/test_the_chain.py --start-server   # this page alone
uv run apothecary test all                                 # with every browser test
```
