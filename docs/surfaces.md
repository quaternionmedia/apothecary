# Surfaces

A surface is something the server keeps and a page shows: a machine's last poll, the
jobs, a projector's picture, a site's lighting levels, the pictures, a whiteboard's
marks, what carlos was last asked to hold. The module that owns a surface declares it
beside the code that keeps it (`apothecary/surfaces.py`'s `register`): its name, the
frame its coordinates are in, how it is read now, and whether its owner says when it
changes. Every surface has the same read, the same stream of changes and the same door
for what the family's members found (`apothecary/routes/surfaces.py`).

## Frames

| Frame | Coordinates |
|---|---|
| `site_mm` | a site's millimetres, z up |
| `bed_mm` | a machine's bed's millimetres: its working volume as a file counts it, X and Y from the volume's low corner ([The projector](projector.md)) |
| `picture_fractions` | fractions of a picture, across and down from its top left |
| `none` | no coordinates |

## The surfaces

| Surface | Frame | Owner | Read with | Said changed when |
|---|---|---|---|---|
| `machine_status` | `bed_mm` | `apothecary/firmware/devices.py` | `port` | a poll is kept, whoever made it (`notify_status`): the poll, its raw lines left out |
| `jobs` | `none` | `apothecary/jobs.py` | `site`, `port` | a job begins and ends, and while it runs when its stage changes or its progress passes a whole percent (below) |
| `projector` | `bed_mm` | `apothecary/routes/projector.py` | `site` and `path`, both needed | a poll of the machine's board, a job of it begun or ended, a calibration kept or forgotten: its picture's `key` and what moves |
| `lighting` | `none` | `apothecary/routes/lighting.py` | `site`, needed | levels or slots are put, and as a console's own feeds (sACN, OSC) set levels or status: at most every 0.1 s, the last change of a burst told at the receiver's next idle look |
| `pictures` | `none` | `apothecary/routes/pictures.py` | | a picture is kept or forgotten here, and a pile is gathered |
| `recordings` | `none` | `apothecary/routes/recordings.py` | `site`, `job` | a segment of a job's recording is kept or forgotten ([A job's recording](working-space.md#a-jobs-recording)) |
| `whiteboard_marks` | `picture_fractions` | `apothecary/routes/marks.py` | `site` and `view`, both needed | a person's word on a mark or a note |
| `layers` | `none` | `apothecary/routes/layer_settings.py` | `site`, needed | a layer's colour or opacity is set or put back, or every layer of the site is, or a set of layers is saved or forgotten: what the page draws the site's layers with and the sets kept, as `GET /sites/{site}/layers` answers, keyed by the site ([viewer.md](viewer.md#a-layers-colour-and-opacity)) |
| `switches` | `none` | `apothecary/switching.py` | `site` and `path`, both needed | anything of a machine is kept: what it is fitted with (`as_built.keep`, so a switch, a setup and Selected's ⇩ Keep here alike), a filament loaded, a plate or a screw kept, and a tool put on the site's rack or taken off it (its `path` then empty). The event is `{site, path}`, keyed by the site, and a page reads the machine again ([Switching a machine](switching.md#who-reads-a-switch)) |
| `carlos_holds` | `none` | `apothecary/routes/wiring.py` | `site` | a hold is sent to carlos through the hub, with what carlos answered or why it did not; kept in the state folder's `carlos-holds.json`, read back at start |
| `family` | `none` | `apothecary/family/hub.py` | | a cue is fired, a delivery ends, a pull member reads its action: the hub's members and each recent delivery's outcome, as `GET /family/` answers, keyed `apothecary` |
| `tune` | `none` | `apothecary/firmware/loops.py` | `port` | a heater experiment's stage or whole percent changes, or every 5 s of its own clock: the experiment as `GET /firmware/printers/loops/job` has it (its reading, target, power, result), keyed by the port; and once more as it ends |
| `control_loop` | `none` | `apothecary/firmware/loops.py` | `experiment`, `port` | an experiment is kept: its `control/loop/1` document, `{"experiment", "document", "error"}`, keyed by the experiment's id; read with `experiment` for one, else the kept experiments (of a `port`) without their samples |
| `contributed` | `none` | `apothecary/surfaces.py` | `surface`, `by` | a member's observation is kept (below); each observation names its own frame |

## Reading

`GET /surfaces` lists the frames and every surface as the table does: `name`, `frame`,
`about`, `takes`, `needs`, `tells`, `owner`. `GET /surfaces/{name}` reads one now, with
the words of its query:

```json
{"surface": "projector", "frame": "bed_mm",
 "words": {"site": "garage", "path": "printer_1"},
 "snapshot": {"format": "apothecary.projected/1", "...": "the projector's answer"}}
```

A word the surface does not take, or one it needs and was not given, is 422 saying
which. A name no owner declared is 404. A read asks no port anything: a machine's
surfaces are its polls as kept.

## The stream

`GET /surfaces/events` is server-sent events of every change an owner says. `names`
names the surfaces to follow, with commas between, and without it every surface is
followed. `seconds` ends the stream after that long. Each opening begins with the
surfaces it follows:

```text
event: surfaces
data: {"following": ["projector"]}

id: 42
event: change
data: {"format": "apothecary.surface-change/1", "seq": 42, "surface": "projector",
       "frame": "bed_mm", "key": "garage/printer_1", "at": "2026-11-16T20:15:02+00:00",
       "body": {"key": "3f9c0a1b2c3d4e5f", "moving": {"tool": [60.0, 0.0], "...": "..."}}}
```

`data` is one line on the wire.

- **`key`** says which of the surface changed: a port, a job's id, a site, `site/path`
  of a machine, `site/view` of a view, or the surface a contribution is about.
- **`body`** is what it is now, as its owner made it.
- **A reader that falls behind** by more than 256 changes is sent `event: missed` with
  how many were let go, and should read the surfaces again.
- **A comment line** keeps a quiet stream open every 15 seconds.

**The stream does not replay.** A change carries an `id`, but a reader that reconnects
is not sent what it missed: a `Last-Event-ID` it sends is not read. On every opening,
read the surfaces once and follow from there.

**The stream relays and asks nothing.** It has no poller, which would contend for a
machine's serial link while it prints. A surface no owner says has changed is silent
however long a reader follows it. A machine's polls are relayed only
as someone makes them: its Machine, the world, the projector's page.
`tests/test_surfaces.py` holds that a reader following every surface, with a link held
and nobody polling, writes not a byte to the port, makes no poll and opens no port.

## A job's stages

A job on the stream is a change of `jobs` keyed by the job's id. Its `body` is the job as
`GET /jobs/{id}` has it, less its `log`. One is told:

- when the job begins (`outcome` `running`, `detail.stage` `starting`);
- when its stage changes;
- when its `progress` passes another whole percent;
- when it ends (`outcome` `done`, `cancelled` or `failed`, `detail.stage` the same).

Between those the stream is silent: not on every line, and on no timer. The job's own
thread says a change as it sends.

**A print's stage** is the stage of the line in flight (`PRINT_PHASES` in
`apothecary/firmware/devices.py`):

| Stage | The line in flight |
|---|---|
| `homing` | a G28 |
| `heating` | an M109 or M190 |
| `probing` | a G29 |
| `first layer` | a line of the first layer the slicer marks (`;LAYER_CHANGE`) |
| `printing` | any other line after the first layer |
| `parked` | a line between `;CAMERA_PARKED` and `;CAMERA_PARK_END`, while the head stands clear for the camera ([slicer.md](slicer.md#a-printer-parked-for-the-camera)) |

A line marks a layer when it begins `;LAYER_CHANGE`, the slicer's way. A file marks its
layers when one of its lines does. A file that marks none is `printing` from its first
line.

Before a marked file's first layer, a line that is none of these keeps the stage the job
is in. That is `starting` until the start's first heating, homing or probing. So a
slice's start reads `homing`, `heating`, `probing`, `heating`, then `first layer`, with
no `printing` between for setting a temperature, levelling on or the purge. A pause
holds the job in `starting`, as in any stage it runs in.

**The other stages** are `paused`, then the stage the job paused in again, `finishing`
and `cancelling`. A router's cut says `running` throughout, and so does a tune.

**`detail.stages`** keeps every stage the job has been in with when it began (`{stage,
from}`, the first being the job's start). So a reader that joins late, or a record read
afterwards, has the times without following.

A reader that follows from the start hears the stages in order:

```text
event: change
data: {"format": "apothecary.surface-change/1", "seq": 43, "surface": "jobs", "frame": "none",
       "key": "20261118T101500123Z-dev_ttyUSB0", "at": "2026-11-18T10:15:03+00:00",
       "body": {"id": "20261118T101500123Z-dev_ttyUSB0", "kind": "print", "outcome": "running",
                "progress": 0.31, "detail": {"stage": "paused", "sent": 1240, "total": 4000}}}
```

What is told is what the job's thread already holds. No job's state is built while no
reader follows the jobs.

**A tune's** stage and progress are also on `jobs`, and `tune` adds what the experiment
reads. `control_loop` builds the document with the design's defaults (`simc`, `pi`) from
the kept experiment alone, and never reads the board's gains (`read_board`). An
experiment with too little to identify a plant, or whose heater's power stood still
while its targets moved, is told with `document` null and an `error`. The Loops window
follows both ([control-loops.md](control-loops.md#the-loops-window)).

## What the family surface rests on

`family` is told by wrapping four methods of the hub's coordinator, the hearth library's
`Coordinator`: `fire`, which queues a cue's deliveries, `read`, which hands a pull
member its action, and `_push` and `_call`, which end a delivery to a member over HTTP
and to one hosted here. The last two are private to hearth, which is a pinned
dependency. A hearth update that
renames one would leave the surface reading as ever and its stream silent for that
change. So the hub checks them:

- At the app's start, and again when the coordinator is made, a method of the four that
  `Coordinator` lacks is an error in the server's log. The error names it and says the
  stream will not tell it (`apothecary/family/hub.py`, `_TOLD_BY`).
- The surface's snapshot carries `told`: `by` the methods that tell it and `missing`
  those that are not there, with a `warning` saying why when any is. A coordinator that
  has all four says `{"by": [...], "missing": []}`.
- The methods that are there are still wrapped. The hub does not stop for one gone.

Each telling follows the write it tells of. The wrapper runs after the method returns,
with the outcome kept under the coordinator's lock, and tellings are made one at a time.
So a stream's snapshots are never older than the one it offered before. The order in
which two deliveries tell is theirs, from their own threads, and a reader takes the
stream's last snapshot and not the first. `tests/test_surfaces.py` holds each of these,
with a stand-in coordinator lacking each method in turn.

## Contributed

A member of the family's hub may say what it found about a surface: alfred watching a
camera's frames, joe a performance. Each reads the surfaces and the stream and drives
nothing. An observation is posted to `POST /surfaces/contributed`, with the member's own
token ([A member's token](#a-members-token)):

```json
{
  "by": "alfred",
  "at": "2026-11-16T20:15:00+00:00",
  "surface": "projector",
  "frame": "bed_mm",
  "key": "garage/printer_1",
  "body": {"saw": "the first layer lifting at the front left", "where": [12.0, 8.5]}
}
```

| Field | |
|---|---|
| `by` | the member's name, as the hub's table names it (`family.json`: `members`, `pull`, `start`); a name it does not hold is 403, and the token must be that member's: 401 |
| `at` | when what it says held, ISO 8601 |
| `surface` | the surface it is about, a declared one; another is 404 |
| `frame` | the frame of the body's coordinates, one of the four; another is 422 |
| `key` | which of the surface, as its changes key it; optional |
| `body` | a JSON object of the member's own, at most 16 KB |

The post answers 201 with the observation as kept, with `format`
`apothecary.contributed/1` and the server's `recorded_at` added. It is relayed on the
stream as a change of `contributed`, keyed by the surface it is about.

**What is kept** is in the state folder's `surfaces/contributed.json` (`KEPT`,
`WHOLE_KEYS` and `KEY_FLOOR` in `apothecary/surfaces.py`). The newest 200 each member
said of each surface are kept, so one member that says much cannot push out what another
said once. Past them:

1. The two newest jobs keep all theirs: the print running and the one just ended.
2. An older job gives up its oldest down to its newest two, joe's summary of it and its
   last stage, the oldest job first.
3. Only then does an older job's last go, the oldest first.

A member that tells twenty of each print keeps the last two prints whole and the
summaries of some eighty before them.

The observations are written whole under one lock, and read back by `GET
/surfaces/contributed?surface=&by=&key=`, newest first. `key` is a job's id, of `jobs`:
what the members said of that job.

**A file that does not read whole** is never read as fewer. A read of it answers 503 and
leaves it. A post moves it aside as `surfaces/contributed.unreadable-<time>.json`,
answers 503 naming that file, and keeps nothing. The next post starts a new file.

The route is under the app's guard as every route is (`apothecary/stays_local.py`). It
answers this machine alone, and no page of another origin may post to it.

### A member's token

`by` is a claim. The token proves it against a name written into `by`, not against this
machine (below).

The hub makes each member a secret when the member is added (`apothecary family add NAME
URL`, or `apothecary family token NAME` for a member already in the table). It shows the
secret once, and keeps only its SHA-256 in `family-tokens.json` in the state folder,
readable by this account alone. The member sends it on every post, in the one header:

```text
Authorization: Bearer <the member's token>
```

| Answer | When |
|---|---|
| 201 | the token is `by`'s own |
| 401, `WWW-Authenticate: Bearer` | no `Authorization` header, a scheme other than `Bearer`, a token that is not `by`'s (another member's included), or a `by` the hub holds no token for |
| 403 | `by` is no member the table names |

A 401 never carries a token. None is logged or returned by any route but the one that
makes it. The list of members (`apothecary family members`) says only whether a member
holds one.

**Who can make a member a token.**

- `apothecary family token NAME`, run as this account, which writes the state folder.
- `POST /family/roster/{name}/token`, which answers the new token once.
- A member's window, joe's or alfred's (**Hand joe a token**, `POST
  /family/plugins/{name}/token`), which hands it straight to the member and answers
  none.

The hub answers those routes as it answers a print or a move: to anything on this
machine's loopback that no other origin's page sent. That is the browser on this
machine, `curl`, or a process of another account on it. So whatever reaches the hub here
can make a member a new token, and with the roster's route, which answers the token,
post as that member. Making one revokes
the one the member held. The member is then locked out, with each post refused 401,
which it says, until it is handed the new token.

**A member in the table with no token is refused.** A table may name members that hold
none. They are refused until the owner makes them one:

```text
apothecary family token alfred     # shown once: give it to alfred
apothecary family token joe
```

### The simulated server's members

`apothecary serve --simulated` keeps its own state folder (`.cache/simulated/state`).
Its table names `alfred` and `joe` and holds these tokens, so a sibling can be tried
against it. They are published here because that folder is the simulated server's alone.
A real hub makes its own and shows each once.

| Member | Token |
|---|---|
| `alfred` | `simulated-alfred-token` |
| `joe` | `simulated-joe-token` |

```text
curl -X POST http://127.0.0.1:6283/surfaces/contributed \
     -H 'Authorization: Bearer simulated-joe-token' -H 'Content-Type: application/json' \
     -d '{"by": "joe", "at": "2026-11-18T10:00:00+00:00", "surface": "jobs", "frame": "none",
          "body": {"saw": "a performance"}}'
```

A table or a token already in that folder is kept.

## What would move to the stream

The world page polls what the stream could carry. None of it is moved yet. Each would
move once its owner says its change:

| What polls | How often | What the stream has |
|---|---|---|
| `apothecary/static/lighting.js`, for a site's levels | 200 ms | `lighting` says each put and each console feed's change |
| `apothecary/static/boards.js`, for which ports are armed | 2 s | nothing: the control latch is no surface yet |
| A board's poller in `boards.js` | | the poller is the poll itself and stays one; a page whose board another client already polls could take that client's polls from `machine_status` and poll less |
| `apothecary/static/widgets/working_space.js`, for the evidence document | 5 s | a kept poll is said on `machine_status`, which could ask for it instead |
| `apothecary/static/widgets/family.js` and `procedure.js`, for the hub | 2 s | `family` says each delivery, and hearth's `/family/members/<name>/events` streams a pull member's own |
| `apothecary/static/widgets/tasks.js`, for a firmware task, and the page's render queue | 0.5 s and 700 ms | nothing: neither is a surface |
