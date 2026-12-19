# Browser tests

Playwright tests of the viewer -- the Bench, a board's Machine, the camera and
the pictures -- and the walkthrough pages they write. Chromium once per machine:

```bash
uv run playwright install chromium
```

That installs the headless shell most tests run in and, beside it, full
Chromium: `test_first_camera.py` runs in that one (Playwright's `chromium`
channel), where the browser's own camera prompt stands, and skips, saying so,
when it is missing.

## Running them

```bash
uv run pytest tests/e2e --start-server          # the browser suite
uv run pytest tests/e2e/test_viewer.py --start-server -k minimap
uv run pytest tests/e2e/test_window_manager.py --start-server   # the window manager alone: no server is started
uv run apothecary test all                       # unit, walkthrough and browser tests together
uv run apothecary test all --workers 2 -k part   # the browser part on two workers, both parts narrowed to `part`
```

A browser test runs only against a server of its own (`--start-server`) or one
named on purpose (`--base-url`). With neither, `pytest` skips the browser tests,
saying which to pass: a server that happens to be listening -- a person's own
`apothecary serve`, holding their state and their pinned boards -- is never
used, and there is no port the suite falls back to. A `--base-url` that does
not answer `/health` stops the run.

| Flag | What it does |
|---|---|
| `--start-server` | Starts one server for the session, on `--server-port` if given, else on a free port. It runs the scripted `arduino-cli` from `tests/firmware_helpers.py` and the simulated printer mid-print, and none of the person's own tools: `ESPTOOL`, `CARGO`, `ESPFLASH` and `APOTHECARY_ORCASLICER` are `none` unless a module names scripted ones. Its tools dir, firmware state and render cache (`APOTHECARY_CACHE_DIR`, so a part's variants too) are temp folders of its own, and so are its pictures unless `APOTHECARY_PICTURE_ROOT` names a folder; a variant it saves goes to a bare clone of this checkout (`APOTHECARY_VARIANTS_REPO`), never the checkout's own refs. No test opens a real serial port, reads `~/.apothecary`, or sees a real board. |
| `--base-url URL` | Uses a server you started yourself for the tests instead. Tests that show the server a picture skip unless `APOTHECARY_PICTURE_ROOT` names the folder that server reads. The Bench's and the Machines' tests expect the scripted toolchain, so they fail against a real one. |
| `--generate-docs` | Runs the tests marked `docs`, which skip without it, and turns on their `doc_recorder` screenshots (below). Pass it through `apothecary docs generate`, not by hand. |
| `--step N` | With `--base-url` naming the simulated server (`apothecary serve --simulated`): a step-through test (`test_steps_*.py`) runs only its step N, on the simulated server, in the visible Chromium answering DevTools at 127.0.0.1:9222 (or the address `APOTHECARY_WALK_DEVTOOLS` names), in its tab named `apothecary-walk`, and leaves the tab there, its picture in `.cache/walk/<loop>-step-N.png`. Each step first checks that the tab is where the step before leaves it, and does nothing otherwise. What they share is `stepping.py`. |
| `--steps` | The step-through tests (`test_steps_*.py`) run whole, every step in order on a server of their own. With neither this nor `--step N` they skip: each walks a loop another browser test holds end to end (a picture to a print, firmware, one machine). The `steps.yml` workflow, at a version tag, passes it, and so can `apothecary test all --steps`. |
| `--headed`, `--slowmo 500`, `--tracing on` | pytest-playwright's own flags, for debugging. Open a trace with `uv run playwright show-trace test-results/<test>/trace.zip`. |

Every server comes from one factory, the `start_server` fixture in
`conftest.py`, on a free port with state of its own. One asked for with nothing named
starts the next such server as it is handed out, so a later module's is up when it asks:
a spare nothing touches until then, stopped unused at the end of the run. A module whose tests change
what a server holds -- a pin, an armed latch, a flash, a print, a saved
variant -- or need a bench of their own asks it for servers of its own, so what
they do stays off the session's server (`grep -l start_server
tests/e2e/test_*.py` lists them); `test_docs_bench_walkthrough.py` asks for one
whose picture folder holds only what its page puts there; and each loop's
module for the bench its loop needs:
`test_picture_to_print.py` the simulated printer idle and pinned to printer_1's
mainboard with a scripted OrcaSlicer, `test_part_loop.py` an OpenSCAD that
refuses one size, `test_scad_loop.py` this machine's OpenSCAD, and
`test_the_firmware_loop.py` scripted arduino-cli, cargo and espflash around one
simulated devkit; `test_simulated_machines.py` runs `serve --simulated` itself, with a guard that
logs any serial port it touches to the file `APOTHECARY_TEST_SERIAL_GUARD` names, and
fails on any. Every other module uses the session's server, which lives
for the whole run: take back what a test pins, places or adds, or the tests
after it see it.

The two `test_carlos_*.py` files hold apothecary and carlos together. Each runs
carlos itself (`carlos_app.py`), from the checkout `CARLOS_CHECKOUT` names (its
`.venv` synced, on a branch that holds a rig and turns it in place), and skips,
saying so, without that variable, since carlos is another repository.
`test_carlos_concert.py` needs no apothecary server: it follows a drawn concert
of a synth rig into carlos, re-patched a plug at a time between the later songs,
and holds each frame's rack to the frame's truth.
`test_carlos_bench.py` starts a server of its own sending its garage to carlos,
as `serve --carlos` does, flashes a board through it, and holds carlos's open
tab to the bench as it changes:

```bash
CARLOS_CHECKOUT=../carlos uv run pytest tests/e2e/test_carlos_concert.py tests/e2e/test_carlos_bench.py
```

## Running in parallel

A file's tests run in order and on one server: the walkthroughs and the ring build
on the steps before them. So parallel runs keep files whole. `-n auto --dist
loadfile` gives each worker its own server on a free port (`--server-port` is
refused with `-n`). `--max-worker-restart 0`, which `apothecary test all --workers`
passes, makes a worker's crash end the run and name its test: a worker started in
its place leaves the loadfile scheduler waiting on the crashed file forever.
`--shard K/N` runs the K-th of N shards, files placed
heaviest first onto the lightest shard by `durations.json`; CI runs three, at a version tag. A
file missing from `durations.json` counts as the average test for each of its
tests. `--record-durations` writes a run's times into it -- each file run replaces
its entries, the rest are kept -- so when the shards drift apart, `uv run
apothecary test all --record-durations` (on as many workers as you like) brings it
up to date. It is refused with `--shard`: a shard that ends writes the times the next
one to start is cut by, the two then disagree on whose a file is, and some files run
in neither.

`--gpu` has the browser draw with this machine's GPU. The headless shell draws in
software otherwise, and that drawing, not the page's own code or a test's waits, is
most of a browser test's time. A GPU's pixels are its own, so a run with it rewrites
no walkthrough picture, and it is a quick local run and not the one before a pull
request, which is the software one, as CI's is. Its frames come sooner, so it also
finds what a slow frame hides: the level card asked for on a devkit threw on it first.

The browser a test's `page` opens in draws WebGL without multisampling
(`--webgl-antialiasing-mode=none`, the conftest's `NO_MSAA`): in software a frame of the
world costs about half, and a page load about a fifth less, and only a picture's edges
differ. A test that records pictures -- one that asks for `walkthrough` or
`doc_recorder` -- has its page in a second browser, antialiased, so every recorded
picture is drawn as a person's browser draws it.

## What a change reaches

The suite is in areas -- windows, pictures, machine, parts, lighting, the simulated server --
each with the sources a change to which reaches it and the files that hold it
(`tests/e2e/areas.py`), as the unit suite is in groups (`tests/groups.py`).
`apothecary test changed` runs the walkthrough and the unit files of the groups a
change reaches, then the browser files of the areas it touches: every file when it
touches shared ground (the page, the app, the conftests, the dependencies), a browser
file itself when it changes, none when it reaches no area. A helper -- a module here
or in `tests/` that is no test file -- reaches the browser files that import it,
directly or through another helper, and every file when a conftest imports it.
The change is what the checkout holds against `--since`, the branch's upstream
when it is not given; `--list` names the files and runs nothing. A new browser file
goes in one area, and `tests/test_areas.py` fails until it is in one. It is for
while working and is never the gate: the whole suite, `apothecary test all`, runs
before a merge, once, on the head of the stack being pulled, the tree that lands
(`CONTRIBUTING.md`, "The loop").

    uv run apothecary test changed --list --since origin/main

## What each layer holds

The suite is layered so that a change is held once, by the layer it belongs to,
and a feature's test does not break when the layout around it changes:

| Layer | What it holds | Runs in |
|---|---|---|
| Unit tests (`tests/`) | The registry of focused systems (`test_systems.py`), the ring, the census, the docs | `uv run pytest` |
| The window manager (`test_window_manager.py`, marked `windows`) | `panels.js` and `systems.js` on a page of their own, served from the checkout by the browser's routing, with windows made up for each case: where a window opens, views, what a browser remembers, a window's life, what a person moves (a tab dropped on another stack or beside the world, the splitter, a reset), systems from a registry, a stack's +. No server, no world | `apothecary test run`, `uv run pytest` wherever Chromium is installed (no server), and every browser run |
| Focused systems (`test_focused_systems.py`) | Every system the registry names, in the viewer, parameterized over the registry: it opens its main window alone, each section shows its part, a ring verb opens the section it acts on, its view lays everything out, a reload keeps or forgets it | the browser suite |
| Features and loops (the rest) | What a person does with a part, a board, a picture, end to end, and the walkthrough pages and pictures the loops write | the browser suite |

Six rules keep it so:

- **A feature's test asserts what the feature does, not where a window stands.**
  It opens what it needs through the shared helpers -- `windows.py` (a window, a
  view, ⊞ Windows, a board's Machine laid out once its kind is known),
  `rings.py` (a ring's cells, from a row or the world), `part_editing.py`
  (Part › Edit in the Part view, a parameter, the code), `garage.py` (the viewer
  on garage, a row selected, the status line, a picture pinned, the fake camera's
  drawing, Find shapes and Make), `boards.py` (the simulated boards' ports, the
  sketches, a task's end), and `../views_helpers.py` (the stated picture, shared
  with the unit tests) -- and leaves where a window opens to the window manager's
  tests. A walk, whose pictures show what a person pressed, lays a view out from
  the ring (`by_hand=True`).
- **A file leaves the shared server as it found it.** Which files share the
  session's server follows the shards, which `--record-durations` moves, so a file
  that pins a board, keeps a picture, moves a piece, lights the theatre or adds a
  view, camera, print file or slice takes it back after it. `tests/e2e/conftest.py`
  compares what the server shows before and after each file that asks for it, and
  fails the file that left something changed, naming what.
- **A test module shares nothing by being imported.** A helper or a fixture two
  files use lives in one of those modules or in a conftest, and
  `tests/test_e2e_helpers.py` refuses a test file that keeps its own copy of one,
  or imports another test file.
- **A focused system is held by the registry's test.** One added to
  `apothecary/systems.py` needs a line in each of `test_focused_systems.py`'s
  tables (how it is opened, what each section shows, a verb that opens one), and
  `test_every_system_and_section_has_a_line_here` fails until it has them.
- **A case is a parameter, not a copy.** Where a behaviour has variants -- a
  window's home, a verb and the section it opens, which window a remembered stack
  had in front -- they are one parameterized test, each case named.
- **A page is shared only by tests that read it.** A test has a `page` of its own,
  loaded for it. Where several tests of a module only read what one page shows once it
  has loaded -- or change only what none of the others reads, or put back what they
  change -- they share the conftest's `module_page`, loaded once (the universe as it
  opens in `test_the_universe.py`, the garage in `test_viewer.py`), and each passes
  alone and with the module's tests in reverse order.

## The two recorders

Both are fixtures in `conftest.py`; the recorders themselves are in `doc_capture.py`.

- `walkthrough` writes `walkthrough/01-*.md` and `walkthrough/02-*.md` and
  their screenshots on every run that includes `test_docs_photo_walkthrough.py`
  or `test_docs_bench_walkthrough.py`. Each numbered step is written as the run
  reaches it, after the assertions before it. The page's opening, its notes and
  its list of what it does not show are the test's fixed words: nothing checks
  them against the run, so they are kept true by whoever edits the test. CI, at
  a version tag, fails when a page a run rewrote differs from the committed one
  (`git diff --exit-code -- 'walkthrough/*.md'` in `pytest.yml`), so a page's words carry
  nothing that changes from run to run -- a temporary folder, a time, a count
  that varies -- and a step that would show one names it instead. A screenshot
  is rewritten only when its pixels change; commit the page's words when they
  do, and its pictures as [the integration checklist](../../governance/qm/project/integration-checklist.md#pictures-and-words)
  says: those whose change is the page's. What changes on every run whatever the page does -- a time, a
  picture's name made of one -- is blanked (`shows`'s `blank`), and the picture
  is taken once the page has drawn under its blanks, at the size they leave it
  (`doc_capture.picture`), so a picture changes only when the page does. A
  loop's page --
  `walkthrough/03-a-picture-to-a-print.md` from `test_picture_to_print.py`,
  `walkthrough/04-designing-a-part.md` from `test_part_loop.py`,
  `walkthrough/05-firmware.md` from `test_the_firmware_loop.py`,
  `walkthrough/06-editing-a-parts-scad.md` from `test_scad_loop.py` -- is written
  the same way by a test marked `e2e` and not `walkthrough`, which passes
  `browser_suite_only=True` to the fixture: the browser suite writes it,
  `apothecary test run` stays quick, and the page's header and footer say so.
  The fixture fails a run whose marker and flag disagree. A loop's test goes
  round its loop at least twice, through the page's own controls and ring
  cells, asserting what a person sees; a loop that needs hardware runs against
  the scripted tools and the simulated printer, and its real run is a step of
  [the bench checklist](../../governance/qm/project/bench-checklist.md).
- `doc_recorder` takes screenshots for `docs/generated/`. The tests that use it
  are marked `docs` and skip unless `--generate-docs` is given;
  `apothecary docs generate` runs them that way, on a scripted server of its own.

After the browser tests, CI runs `tests/e2e/picture_drift.py`: a walkthrough
picture the run rewrote that differs from the committed one in more than its
`TOLERANCE` of the pixels is named in a warning with the box its change lies
in, and it never fails the run, since a person judges a picture against its
caption. Here, `--sheets DIR` draws each named picture beside the committed one,
its changed pixels marked, which is what that person looks at.

Before a screenshot of the viewer, `viewer_ready.settled(page)` waits until the
level's geometry has loaded (`window.fractalViewer.waveDone`), the camera is at
rest, the badges' occlusion is tested where it came to rest, nothing is part
way through an animation, and the canvas has drawn it. The orbit's easing after a
turn or a pan is run to its end at once, by the same updates its frames would run,
so the view rests where they would leave it and is drawn there once, not through a
few hundred frames of software drawing. At the universe's own level the orbit is off and
the view stands at the middle: a turn to a chosen node is left to its frames, and
`settled` waits until it is over.
