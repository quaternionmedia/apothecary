# Configuration

Apothecary takes its configuration from environment variables. None is needed, since
each has a default.

## APOTHECARY_* variables

| Variable | What it names | Default | More |
|---|---|---|---|
| `APOTHECARY_PORT` | The port `serve`, `photo view` and `photo gather` listen on, and the one `slicer slice`, `lighting simulate` and `watch` find a running server on. `--port` names another for one command | `6283` | [dev-loop.md](dev-loop.md#two-loops-at-once) |
| `APOTHECARY_TOOLS_DIR` | The folder OpenSCAD snapshots, OrcaSlicer and the firmware toolchains are installed in | `~/.apothecary/tools` | [firmware.md](firmware.md#setup), [openscad.md](openscad.md#installing-a-snapshot) |
| `APOTHECARY_STATE_DIR` | The state folder, this account's alone. It holds pinned boards, flash records, cached probes, bed readings and what a printer's bed shims fit ([bed-shims.md](bed-shims.md#what-a-shim-fits)), kept prints and slices, jobs, cameras, the colour and opacity set for a site's layers and its sets of layers ([viewer.md](viewer.md#a-layers-colour-and-opacity)), the family's table, a site's procedures ([family.md](family.md)) and the verdicts on the tour's stages ([tour.md](tour.md)) | `~/.apothecary` | [firmware.md](firmware.md#setup) |
| `APOTHECARY_CACHE_DIR` | The render cache (a node's STLs, a part's variants) and the simulated machines' state folder | `.cache` in the checkout | [parts-authoring.md](parts-authoring.md) |
| `APOTHECARY_PICTURE_ROOT` | The one folder pictures are read from. It is never a home folder or anything above one, or the state folder | The folder `serve` was started in | [pictures.md](pictures.md#where-pictures-live) |
| `APOTHECARY_RECORDING_SEGMENT_S` | How long the Workspace records a camera during a job before it starts the next segment, in whole seconds, 2 to 300. Any other value is the default | `60` | [working-space.md](working-space.md#a-jobs-recording) |
| `APOTHECARY_MARKS_TABLE` | A fitted table of the thresholds that sort a whiteboard's marks, as `apothecary photo fit --out` writes one | The packaged thresholds | [pictures.md](pictures.md#a-whiteboards-marks) |
| `APOTHECARY_LOOKSATWORDS` | Where `apothecary photo notes --send` sends a whiteboard's words. It is refused unless it is on this machine | looksatwords' own port on this machine | [pictures.md](pictures.md#a-whiteboards-notes) |
| `APOTHECARY_OPENSCAD` | The OpenSCAD every render uses, and the only one tried | The search order | [openscad.md](openscad.md#which-openscad-a-render-uses) |
| `APOTHECARY_OPENSCAD_RUNS` | How many OpenSCAD runs go at once | Two, or one on a single core | [openscad.md](openscad.md#how-many-run-at-once) |
| `APOTHECARY_SKIP_STL_GENERATION` | With `1`, `true` or `yes`, `serve` builds no missing STL as it starts | Unset. `serve` builds them in the background | [README](../README.md) |
| `APOTHECARY_VARIANTS_REPO` | Another repository a saved variant is committed to, a clone of the checkout | The repository that tracks the part | [parts-authoring.md](parts-authoring.md#editing-a-parts-scad-drafts-and-saves-as-variants-in-git) |
| `APOTHECARY_ORCASLICER` | The OrcaSlicer a slice runs. `none` means none | The installed release, else `orca-slicer` on `PATH` | [slicer.md](slicer.md#installing-it) |
| `APOTHECARY_KICAD_CLI` | KiCad's command line, which reads a circuit's schematic back. `none` means none | `kicad-cli` on `PATH`, else the Flatpak `org.kicad.KiCad` | [circuits.md](circuits.md#as-a-schematic-and-in-kicad) |
| `APOTHECARY_SLICER` | The slicer module a slice uses, when the command or route names none | The printer profile's `slicer` line | [slicer.md](slicer.md#another-slicer) |
| `APOTHECARY_CAUTION` | `read` takes [the caution](firmware.md#the-caution-before-a-machines-first-arming) as read for every machine, so no Machine asks before its first arming. The browser tests' servers set it, where every machine is scripted. `serve --simulated` does not | unset | [firmware.md](firmware.md#the-caution-before-a-machines-first-arming) |
| `APOTHECARY_SERIAL_ENGINE` | The byte transport under the printer seam and the Rust module's ports: `pyserial` or `simulated` | `pyserial` | [firmware.md](firmware.md#serial-engines) |
| `APOTHECARY_SIMULATED_PRINTER` | With the simulated engine, `printing` starts the simulated printer part way through a print | Idle | [firmware.md](firmware.md) |
| `APOTHECARY_SIMULATED_PROGRESS` | With the simulated engine, holds a print at this fraction, 0 to 1, so pictures of it are the same on every run | The print goes round | `tests/e2e/README.md` |
| `APOTHECARY_SIMULATED_SPEED` | Multiplies the simulated printer's every dwell (`G4`). 1 is real time, and 0 skips them | 1 | |
| `APOTHECARY_SIMULATED_HEATERS` | With the simulated engine, `model` makes the simulated printer's heaters follow a thermal model with a PID round each, answering `M303`. Otherwise a heater sits at its target | A heater sits at its target | [firmware.md](firmware.md#heater-loops) |
| `APOTHECARY_SIMULATED_HEATER_SPEED` | The modelled heaters' simulated seconds to a real second | 1 | [firmware.md](firmware.md#heater-loops) |
| `APOTHECARY_SIMULATED_DEVKIT` | With the simulated engine, the ports the Rust module finds, each a pretend devkit (comma-separated) | None | [firmware.md](firmware.md#setup) |
| `APOTHECARY_SIMULATED_DECK` | With the simulated engine, the Stream Deck + decks found, each a pretend deck that keeps the images it is sent and hears the events it is given (comma-separated) | None | [stream-deck.md](stream-deck.md#simulated) |
| `APOTHECARY_DECK_CONTROL` | With `1`, `true`, `yes` or `on`, the server starts the Stream Deck + layout (its knobs jog the machines) on every deck found at start. That opens a real deck, which takes it from any other program. Unset, a layout is started by `POST /firmware/decks/{id}/control` alone. `serve --simulated` sets it | Unset | [stream-deck.md](stream-deck.md#the-controller) |
| `APOTHECARY_SIMULATED_ROUTER` | With the simulated engine, the ports that answer as the simulated GRBL router rather than the simulated printer (comma-separated) | None | [cnc.md](cnc.md#simulated) |
| `APOTHECARY_SIMULATED_ROUTER_STATE` | `alarm` starts the simulated router in alarm until homed, as a real one powers up with homing enabled | Idle, the tool over the middle of the table | [cnc.md](cnc.md#simulated) |
| `APOTHECARY_SIMULATED_ROUTER_UNPROVED` | Set, the simulated router's homes are held to the homing proof as a real one's are: each axis's switch seen and the axis jogged the way it homes | Unset. A simulated router has no switch for a hand to press, and its homes go | [cnc.md](cnc.md#a-home-is-proved-first) |
| `APOTHECARY_THEATRE_RIG` | The folder of a console's two exports (`patches.csv`, `fixture-parameters.csv`) the theatre site's rig is read from | `examples/theatre-rig/`, a made-up rig | [lighting.md](lighting.md#the-rig-and-another-in-its-place) |
| `APOTHECARY_CONSOLE_SACN`, `APOTHECARY_CONSOLE_OSC` | Set by `apothecary serve --console-sacn` and `--console-osc` in the server's environment. The server listens for a console's levels on the local network, UDP 5568 and 8001, receive only. Not set by hand | Unset | [lighting.md](lighting.md#getting-levels-in) |
| `APOTHECARY_CARLOS` | Carlos's address on this machine. `apothecary serve --carlos URL` sets it in the server's environment, and the server sends a site's wiring there to be held and drawn. With no `--carlos` given, `apothecary rig` asks it for a rig and holds a concert's frames there | Unset. Nothing is sent | [the bench plan](../governance/qm/project/plans/qm-family-carlos-2026-10-29.md#the-demo), [the concert plan](../governance/qm/project/plans/carlos-concert-rig-2026-10-29.md#the-demo) |
| `APOTHECARY_CARLOS_SITE` | The site whose wiring `serve --carlos` sends | `garage` | [the plan](../governance/qm/project/plans/qm-family-carlos-2026-10-29.md#the-demo) |
| `APOTHECARY_QMCP` | qmcp, through which image models are asked about the shape chosen on a mat, and only when asked (Models, and `apothecary vision`). Ctrl+Enter in the ring sends its query there as an instruction. It is an address on this machine, reached over MCP for the models and over its HTTP API for instructions, at the address's scheme, host and port. Or it is `simulated`, a qmcp in process (`simulated:slow`, `:empty`, `:broken`, `:down` for each way it can fail). `off` is the same as unset. `apothecary serve --simulated` sets `simulated` unless another is named | Unset. Nothing is asked or sent, and the plain reader still reads a colour | [the plan](../governance/qm/project/plans/image-models-through-qmcp-2026-10-30.md), [the checklist](../governance/qm/project/models-checklist.md) |
| `APOTHECARY_QMCP_RUNTIME` | The runtime qmcp acts on an instruction sent from the ring with, by the name qmcp declares: `local`, `claude-code`, `ahp`, `scripted`. Each instruction is acted on once, behind consent on qmcp's queue. `apothecary serve --simulated` sets `scripted`, which runs nothing, unless another is named | Unset. An instruction is recorded, and nothing is asked to act on it | [the ring](viewer.md#the-ring), `apothecary/instructions.py` |
| `APOTHECARY_QMCP_CLONE` | The clone qmcp acts in, sent with each act. `apothecary serve --simulated` sets the checkout it serves from | Unset. None is sent, and qmcp takes the clone apothecary's last act ran in, or stops and says it has none | [the ring](viewer.md#the-ring) |
| `APOTHECARY_SIMULATED` | The simulated machines' folder, set by `apothecary serve --simulated` in the server's environment. The page's banner reads it. Not set by hand | Unset | [viewer.md](viewer.md#the-header) |
| `APOTHECARY_GREEN_RECORD` | The file `apothecary test` keeps what passed in, which `apothecary test changed` leaves out while it is unchanged. The test session sets its own, so a test's run of the command keeps nothing for the checkout | `.cache/test-changed/green.json` in the checkout | [dev-loop.md](dev-loop.md#testing) |

## Other variables Apothecary reads

| Variable | What it names | Default |
|---|---|---|
| `ARDUINO_CLI` | The arduino-cli the Arduino module runs, checked first. `none` means none | The tools dir, then `PATH` |
| `ESPTOOL` | The esptool the Arduino module runs. `none` means none | `PATH`, the `esp32:esp32` core's, or the Python module |
| `CARGO`, `ESPFLASH` | The cargo and espflash a Rust sketch is built and flashed with. `none` means none | The tools dir, then `PATH` |
| `FAKE_DEVKIT`, `FAKE_ROUTER`, `FAKE_MONITOR` | Read by the scripted arduino-cli that `serve --simulated` and the tests run (`apothecary/firmware/scripted.py`), never by a real one. They name a devkit in its board list, the router's controller in it, and a monitor that sends far more than a serial line carries | Unset |
| `OPENSCADPATH` | OpenSCAD's own library path, read for the files a SCAD includes | Unset |

[firmware.md](firmware.md#setup) says how each toolchain finds its tools. The browser
tests' servers set most of these variables themselves
([tests/e2e/README.md](../tests/e2e/README.md)), and `apothecary serve --simulated`
sets those its bench needs.
