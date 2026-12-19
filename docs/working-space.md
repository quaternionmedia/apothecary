# The Workspace

The Workspace is a site as every kind of evidence has it: what is there, what state it
is in, how that is known, and what changed. What exists is a machine's polls, a
printer's or a router's, and the frames its cameras keep with them. The plan it builds
toward, its decisions and its open questions are
[plans/working-space-view-2026-10-30.md](../governance/qm/project/plans/working-space-view-2026-10-30.md).

## What is kept

**Observations.** Every poll of a printer whose board is pinned in a site is kept as
observations (`apothecary/evidence/`), in one format for every source,
`apothecary.observation`: a subject (`garage:printer_1`, `garage:printer_1#heater:bed`),
a property, a value with its unit or the reason there is none, its origin (`measured`,
by the poll's commands), when it held, and the evidence it rests on by reference (the
poll's id, the pin). A poll of a port no pin names is kept as a sighting, `usb:<its
identity>`.

**Only what changed is written:** a word when it changes, a number past its tolerance,
the board's `present` at least once a minute while polled, and every value at least
every few hours. The poll an observation rests on is written beside it, with every line
the printer sent.

**A value holds until a poll changes it.** It is current while its board answers. Once
the board has not answered within `HEARD_S` (`apothecary/evidence/view.py`), it is last
known at the board's last answer, which said it again, not at the poll that last changed
it.

**Frames.** A frame the Workspace keeps with a poll is kept under the picture root's
`captures/`, as any camera's frame is, and recorded beside that poll. It is not the
camera's view. A printer's kept frames live under a budget, 5 GB unless set otherwise.
Past it the oldest are forgotten first. A picture taken by hand is never counted or
forgotten.

Everything is in the state folder, `<state>/evidence/<site>/`, one folder a site,
private to the account, and is never sent anywhere:

| File | Holds |
|---|---|
| `observations/<day>.jsonl` | one observation a line |
| `polls/<day>.jsonl` | the polls observations rest on, every line each sent |
| `frames/<day>.jsonl` | the frames kept with polls, and those forgotten since |
| `budgets.json` | a printer's frame budget, where one was set |
| `recordings/<day>.jsonl` | a job's recordings, each segment's job, camera, start and length, and those forgotten since ([A job's recording](#a-jobs-recording)) |
| `recording-budgets.json` | a printer's recording budget, where one was set |

## The window

**Workspace** is a window of the viewer, closed until asked for. [Walkthrough
18](../walkthrough/18-the-working-space.md) goes through it from each of its doors,
written by the browser test that does it.

**Its first line** names the next step and carries the button that takes it, whichever
door opened the window: choose a printer, add a camera above it, choose a camera's
device or, with every camera this browser's, when frames are kept and Keep a set now.
Opened on the site, it says it is reading the site's machines until it has read them,
and only then whether any is pinned. The status line says the same.

**On the whole site** (**⊞ Windows › Workspace**, or **Panels › Site › Workspace** on
the canvas ring) the window shows:

- a row for each printer a board pinned here drives: what it is doing, whether it is
  answering, how many cameras look at it, and its hour's button;
- every subject the log has said of, named in plain words (printer_1 › bed heater), and
  each value with how it is known and when. A list, such as a router's pins, reads as
  its items, or none.

**On one printer** (**Camera › Workspace** on a machine's ring, or its row's button) the
window shows the printer's state as a strip and its heaters as lines over the last hour,
and a row for each camera that looks at it, with the frames kept at its polls. ‹ and the
site's name go back.

- **A camera row** whose device is not this browser's has a box to choose one, or Allow
  when the browser has not been asked. A printer no camera looks at has *Add a camera
  above* it, as Camera › Add here does.
- **Frame sets.** While open, the window watches the printer's board and keeps a frame
  set with its polls: a frame from each of those cameras whose device is this browser's.
  It keeps a set when the printer's state changes, at every 5 % of its progress, and
  when a camera is newly this browser's, never closer together than ten seconds. It also
  keeps one at each park for the camera (the job's stage `parked`), however close to the
  last ([a printer parked for the camera](slicer.md#a-printer-parked-for-the-camera)).
  Closed, the window keeps none, even while the printer's Machine polls it.
- **In the world.** One frame set stands in the world while the window shows its
  printer. Each frame is laid where its camera looked, in its cone from where the camera
  stood when the frame was kept ([pictures.md](pictures.md)). A frame's record carries
  that spot as `taken`. The **in the world** slider under the camera rows holds the
  hour's sets, oldest at the left. At its right end it follows the newest. Dragged
  back, it shows an older set, and the frames it shows are outlined in their rows.
  **Camera › Frame before** and **Frame after** on the printer's ring step it. The
  Pictures and Picture cones layers show or hide them, and so does the printer's job
  frames row under Pictures ([Finer rows](viewer.md#finer-rows)). A click passes through
  them. Going back to the site, or closing the window, takes them out of the world.
  [Walkthrough 60](../walkthrough/60-a-picture-in-its-cone.md) drags the slider.
- **The budget.** Under the rows is how much the kept frames take of their budget, with
  a box to set it.
- **A recording.** While a job streamed from here runs on the printer, the window
  records those same cameras too, and its first line says so ([A job's
  recording](#a-jobs-recording)).

Each dot, frame and row opens its evidence under the timeline: a frame, and the poll it
was kept with, with every line the printer sent. × closes it.

## A job's recording

While the Workspace is open on a printer and a job streamed from here runs on it, each
camera that looks at the printer and whose device is this browser's is recorded. It is recorded only then, as frames are kept. Two such windows each record it, and each
keeps its own segments.

**A segment** is video alone, with no sound, a minute long (`static/pictures.js`'s
`recordOf`).

- `APOTHECARY_RECORDING_SEGMENT_S` sets another length, 2 to 300 seconds, which the
  printer's watch document tells the page as `recording.segment_s`.
- The recorder is stopped and started again for each segment, so each is a file with its
  own header that plays without the others. Each is posted with the job's id as it ends.
- A segment's length is measured, never assumed: a browser that throttles a hidden tab's
  timers can make one run long. A segment may measure up to two minutes past its setting
  when it arrives, 420 seconds at most.

**What ends a segment.** The job's end, a camera that is no longer this browser's or
stops giving pictures, and the window closed or opened on another printer each end the
segment under way. That segment is kept too. A camera that would not open, would not
record, or stopped giving pictures is let go and asked again half a minute later.

The first line names the cameras being recorded and counts the segments kept. The status
line says when a job's recording starts, how many segments it kept when it ends, and any
segment refused.

**Hearing the job's end.** A hidden page polls no board, so it does not hear the job's
end from a poll. While it records, the Workspace also asks the job itself (`GET
/jobs/{id}`) every 15 seconds, or each segment if that is shorter.

- A job that says it is no longer running ends its recording.
- Three answers in a row that the job is not kept end it too.
- An answer that is no job, or the hub busy, is asked again next time.
- The server keeps no segment that began more than ten seconds after its job ended (409
  with `job_ended`), and a page told so ends its recording. A 409 without `job_ended`,
  such as `captures/` refused as a link, does not.

**Where it is kept.** A segment is kept under the picture root's `captures/`, beside the
camera's frames, named for the moment it started and for its camera
(`20261127T190000.000-garage--camera_1.webm`). It is recorded with the job in the
space's `recordings/` files. A recording never enters the pictures' list, so nothing
that reads a picture opens one.

**The budget.** Each printer's recordings live under their own budget, 10 GB unless set
otherwise in `recording-budgets.json`, apart from the frames' budget. So a long
recording never forgets the frames that polls rest on. Past it, the oldest segments are
forgotten first.

| Route | Does |
|---|---|
| `POST /photos/recordings?site=&camera=&job=&seconds=` | keeps one segment, WebM or MP4 by its first bytes, of the site's camera recording a job this server keeps, `seconds` long, started that long before it arrived; 415 for anything else, 404 for a camera or job not here, 422 for a job of another site, 409 with `job_ended` for a segment begun more than ten seconds after its job ended; the answer names what its budget forgot |
| `GET /photos/recordings` | what is kept, newest first; `site` and `job` narrow it |
| `GET /photos/recordings/file?path=` | one segment's bytes by the path the list gave, with byte ranges for a player's seeking; never another file. `HEAD` answers its type and length alone, as a renderer asks before it fetches (a route of its own, out of `/openapi.json`) |
| `DELETE /photos/recordings/{path}` | forgets one segment |
| `DELETE /photos/recordings` | forgets every segment |

Each entry is the same shape for any recording a job carries:

```json
{"path": "captures/20261127T190000.000-garage--camera_1.webm", "media": "video",
 "source": {"site": "garage", "kind": "camera", "name": "camera_1"},
 "job": "20261127T185955123Z-dev_ttyUSB0", "started_at": "2026-11-27T19:00:00+00:00",
 "seconds": 60.0, "size": 7340032, "type": "video/webm", "kept_by": "apothecary"}
```

`started_at` is this server's clock. The `recordings` surface lists the same entries and
says when one is kept or forgotten ([surfaces.md](surfaces.md#the-surfaces)), so a
member of the family follows a job's recording on the stream beside the job's stages.
`tests/e2e/test_job_recording.py` records a simulated print through Chromium's fake
camera and plays the segment it kept.

## Doors

| Door | What it answers |
|---|---|
| `GET /sites/{s}/evidence?at=&since=` | the `apothecary.evidence` document: every subject, each value at `at` with its sources and evidence, and the transitions, series and frames since `since` |
| `GET /sites/{s}/evidence/printers` | each printer a board pinned in the site drives, as the next door answers it |
| `GET /sites/{s}/evidence/printers/{path}` | the port a machine's board answers on, the cameras that look at it, and what its kept frames take of their budget |
| `PUT /sites/{s}/evidence/printers/{path}/budget` `{gb}` | that budget set |
| `GET /evidence/polls/{id}?space=` | one poll, every line the printer sent |
| `POST /photos/pictures?site=&camera=&poll=` | a frame kept with a poll |
| `apothecary evidence show` | every subject and its values, from the log |
| `apothecary evidence changed --since 1h` | what changed in the span |
| `apothecary evidence budget printer_1 [--gb N]` | a printer's kept frames, and its budget |
