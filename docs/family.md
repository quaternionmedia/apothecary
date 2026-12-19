# The family's hub

apothecary is the `irl` family's hub. It runs hearth's coordinator, so a member of the
family is handed its part of whatever fires, and every outcome is kept.
[hearth](https://github.com/quaternionmedia/hearth) holds the contract, `family/1`, and
the coordinator, which is imported from `qm-hearth` and never copied.

[Walkthrough page 22](../walkthrough/22-the-irl-hub.md) runs the hub, and [page
23](../walkthrough/23-a-procedure.md) a procedure through it. [The
plan](../governance/qm/project/plans/irl-hub-2026-11-02.md) is what is built on it next.

## What it answers

| Route | Answer |
|---|---|
| `GET /family/identity` | What the hub is: `apothecary`, of `irl`, the contract it keeps, the conformance version it replayed, this running instance |
| `GET /family/` | Each member, how it is reached, and each recent delivery's outcome: status, error, milliseconds from the fire, the instance that took it |
| `GET /family/members/<name>` | A pull member's last cue and action |
| `GET /family/members/<name>/events` | The same, as a stream |
| `/machine/family/*`, `/board/family/*` | A hosted member's own four routes |
| `GET /surfaces/family` | The same as `GET /family/`, as a surface: it is told on [the stream](surfaces.md#the-stream) as a cue is fired and each delivery ends |
| `GET /family/beside` | What each member the hub started itself is doing now: its state, pid, instance and restarts |
| `GET /family/roster` | Every member the table names: its address, how it is reached, what it can do, whether it holds a token, and its own page where `pages` names one |
| `POST /family/roster/<name>/token` | A new token for a member the table names, shown in the answer once; the one it held stops working |
| `GET /family/plugins`, `GET /family/plugins/<name>` | The members with a window here, joe and alfred; one member's window as it stands ([a member's window](#a-members-window)) |
| `PUT /family/plugins/<name>/settings` | Choices kept by the member, each by the key of one of its options; `null` takes a yes-or-no back |
| `POST /family/plugins/<name>/start`, `.../stop` | The member follows the hub, or stops |
| `POST /family/plugins/<name>/test` | The member's check: joe's, a second from the microphone it keeps and how loud it was, kept nowhere |
| `POST /family/plugins/<name>/token` | A new token made for the member and handed to it; the answer never holds it |
| `POST /family/beside/<name>/stop`, `.../start` | A member the hub started, stopped by a person and kept stopped, or started again |
| `GET /sites/<s>/procedures` | The names of the site's procedures |
| `GET /sites/<s>/procedures/<p>` | One as it stands: each step's status, why, whether GO will fire it, and the outcome of its last fire per member |
| `PUT /sites/<s>/procedures/<p>` | One written, whole |
| `POST /sites/<s>/procedures/<p>/steps/<n>/go` | One step fired through the hub, and the procedure as it then stands; a 409 for a step not standing by |
| `POST /sites/<s>/procedures/<p>/again` | The procedure started over |

`hearth check` judges the hub from outside, by these routes alone:

```bash
uv run apothecary serve --simulated
uv run hearth check --hub http://127.0.0.1:6283
```

`hearth check` judges a hosted member the same way, under its name:

```bash
uv run hearth check http://127.0.0.1:6283/board \
  --action '{"expect": {"node": "garage:esp32_blink"}}'
```

`tests/test_family_hub.py` replays the hub's check against a real port and pins the
version of hearth's vector set it replayed. `tests/test_family_members.py` replays each
member's, with one real action on the simulated bench.

## Its own members

The family's own members are hosted in the hub's process, whatever the table says. An
action names what it is for by its `node`, the address the evidence log uses.

| Member | Verbs | On |
|---|---|---|
| `machine` | `home`, `run` {`file`, `part`}, `pause`, `resume` | a printer or a router pinned to a node. `{"home": true}` will do where one is pinned. `home` sends the line of the machine's own dialect |
| `board` | `flash` {`sketch`, `fqbn`}, `expect` {`hello`} | a board at a node, or on a `port` no node has yet. A node's own sketch is the one meant when none is named |

Each keeps apothecary's own bounds under the contract:

- **The latch.** Every verb of `machine` but `pause` is refused with its control latch
  down. The latch is armed in the Machine window, never by a delivery.
- **A held port** is refused while a task writes to it.
- **A refusal changes nothing.** It is answered 422 in the member's words, and the audit
  keeps them.

The work runs after the answer, one piece at a time in the order the cues came. A member
answers 202, and `GET /<name>/family/state` says what it is working on and how the last
piece ended: `ok`, and its `error` when it failed.

A camera's device is a browser's, so `camera` is a pull member. It stands in the table
as a page's to read.

## Its table

`family.json` in the state folder names the members beside the hub, in the shape
hearth's `from_table` reads. Each key is optional, and with no file there are none.

```json
{"members": {"carlos": "http://127.0.0.1:<its port>"}, "pull": ["a-page"], "timeout": 5}
```

- **`members`** are pushed to at `<url>/family/cue`. A member is on this machine. Any
  other address is left out, and the log says so.
- **`pull`** names members with no server, a page that reads its action from the hub.
- **`timeout`** is how long a delivery waits, in seconds.
- **`services`** names what a member needs and is no member, such as alfred's database
  or joe's page. Each is an entry as `start`'s, ready at `/` unless named, with the
  member it serves as its `for` ([members it starts](#members-it-starts)).
- **`pages`** names a member's own page, where its address is not one. joe's API and its
  page answer on two ports, and alfred, read by a page, has no address. An address may
  name a view of the page, as alfred's workshop is `/#!/workshop`. Each is on this
  machine: any other is left out, and the log says so. hearth does not read `pages`.

```json
{"pages": {"joe": "http://127.0.0.1:<its page's port>/joe", "alfred": "http://127.0.0.1:<its port>/#!/workshop"}}
```

`serve --carlos URL` adds carlos to the members. The table is read at each use. A
changed table starts a new coordinator, whose audit starts empty. The audit is not kept
across a restart.

### The members, at the command line

```text
apothecary family members              # each member: name, address, how it is reached,
                                       # what it can do, and whether it holds a token
apothecary family members --json
apothecary family add NAME URL         # names a push member at URL, on this machine, and
                                       # makes it a token, shown once
apothecary family token NAME           # a new token for a member, replacing its own
apothecary family remove NAME          # out of members, pull and start; its token revoked
```

These write the state folder's `family.json` whole, as the hub reads it, and
`family-tokens.json` beside it, which holds only each token's hash. A table that does
not read is left alone, and the command says so. The members the hub hosts and the
page's camera are not in the table and are not removed.

A member sends its token to write to the server as itself ([a member's
token](surfaces.md#a-members-token)). The list never shows one. It names a member's page
where `pages` does.

The Family view's **Members** window says the same of each member the table names, and
where each gets a token: joe and alfred from their windows, which hand it straight from
the hub ([a member's window](#a-members-window)), any other from `apothecary family
token NAME`.

Like every route of the hub, the routes that make a token answer anything on this
machine's loopback, `curl` and another account's processes included. See [who can make a
member a token](surfaces.md#a-members-token).

### Members it starts

**`start`** names a member beside the hub by how it is started. The hub keeps it running
with `hearth.supervise`: it knows the member is up when `ready` answers, and starts it
again when it stops. The member is a push member at its `url`, which is on this machine.

```json
{"start": {"carlos": {"command": ["carlos", "serve", "--port", "<its port>"],
                      "url": "http://127.0.0.1:<its port>",
                      "cwd": "<its checkout>", "ready": "/family/state"}}}
```

```json
{"services": {"alfred-db": {"command": ["mongod", "--dbpath", "<its folder>", "--port", "<its port>"],
                            "url": "http://127.0.0.1:<its port>", "for": "alfred"}}}
```

**A service** is in no table of members and is handed nothing. Its member's window says
how it stands. Services start before the members, which start once each service answers,
or a minute on. The members stop first, then each service. A service is asked to end and
given twenty seconds before it is stopped as a member is, as a database must be.

**A pull member** that `start` names is started here and stays a pull member, never
pushed to: alfred keeps no `/family/cue` and reads the hub itself.

**Each member has its own supervisor.** So one member is stopped from its window (**Stop
alfred**, `POST /family/beside/<name>/stop`) while the others run. It stays stopped
until it is started again there, or the server starts.

**An entry's keys.**

- `ready` is the path that answers 200 once the member is up. A redirect does not count.
  It is `/family/identity` unless named, as it is for a member that does not keep that
  route yet. A member that does not answer it within two minutes is stopped and started
  again, so a wrong `ready` restarts a healthy member.
- `cwd` is optional.
- `environment` is optional: the variables the member is started with, by name, so the
  command need not begin with `env`. joe's capabilities are an example:
  `{"JOE_ALLOW_FAMILY": "1", "JOE_ALLOW_WORKSHOP": "1", "JOE_ALLOW_MICROPHONE": "1"}`.
  No token goes there: the hub keeps only a hash of each.

Some of `environment` is left out, and the server's log says which: a proxy variable, in
either case, `VIRTUAL_ENV`, `PYTHONPATH` or `UV_PROJECT_ENVIRONMENT`, and an entry whose
names hold `=` or whose names or values hold a NUL, which no process can be started
with.

`start` is read when the server starts. Each member's output is in `family-logs/` in the
state folder, and every member stops with the server. A member is its own program, as
the slicer is, so this process's guard does not reach it. It is started without the
variables that would redirect a fetch. What it reaches is its own repository's record.

## A member's window

joe and alfred each have a window in the Family system, a tab beside **Members** (⊞
Windows › joe, ⊞ Windows › alfred). The window drives the member without opening the
member's own page. The page asks this server, and this server asks the member at the
address the table names, by the member's own routes (`apothecary/family/plugins.py`):
joe's `/api/workshop/*` and alfred's `/workshop/*`.

Each window says:

- whether the member answers and how the hub started it, or why it does not answer;
- its own page, where the table's `pages` names one, as a link that opens in a new tab;
- what its state says: whether it follows the hub, joe whether it listens and how many
  windows it heard and posted, alfred the jobs, recordings and pictures it holds;
- whether it holds a token, and its problems with its settings;
- its `services`, which the hub keeps running for it, and how each stands;
- what it told the hub of its newest job, and that job as the hub has it now (below);
- each choice it keeps, as a drop-down of the options it offers. The member keeps a
  choice the moment it is made. joe's are the machine its microphone is at, the
  microphone, and whether it listens when it starts. alfred's is whether it follows when
  it starts.

**What it told the hub** is listed newest first, each in the member's own words with its
stage: joe's windows heard, alfred's report. With it is the job as the hub has it now:
its part, its stage (`parked` among them), how far it is, or how it ended. It is the
hub's own record (the `contributed` surface), said even while the member is down. The window follows the hub's stream (`GET
/surfaces/events?names=contributed,jobs`) and is drawn again the moment a word is kept
or the job moves.

**A preview** of what the member made is under these:

- **joe's** is its last window heard of a job (its stage, level, peak, loudest frequency
  and what joe said of it) and whether the hub took it.
- **alfred's** is its latest job, what its report counts of it, and the job as a
  timeline to scrub: a slider along the job's seconds, a mark at each of the hub's
  pictures from two minutes before the job to ten after, and the job's stages under it.
  It shows the picture at or before where it is scrubbed, with its time, stage and place
  in the job. Each picture is kept apart on the hub. Click one to open it whole.

**Its acts** are each also a cell of Panels › Family › joe and alfred: Token, Start,
Stop, Shut down, Start up, joe's Test, and alfred's Earlier and Later, which step its
timeline a picture at a time.

- **Hand joe a token** makes the member a new token and gives it straight to the member.
  Neither the page nor any answer holds it, and the one the member held stops working. A
  member that does not answer is asked first, so no token is made that cannot be
  handed.
- **Start listening** and **Stop listening** (alfred's **Start following** and **Stop
  following**): the member follows the hub, or stops.
- **Stop joe** and **Start joe**, for a member the hub started, stop and start the
  member itself.
- **Test the microphone**, joe's, takes a second from the microphone joe keeps, found by
  its name as the inputs are now, and says how loud it was. Nothing is kept. joe refuses
  while it listens to a job.

**Origins.** joe refuses a page of another origin than its own, so this server forwards
a change only from its own page. A request whose `Origin` is another page, on this
machine or not, is refused 403 before the member is asked. A request with no `Origin`
(`curl`, a member) is answered.

[Walkthrough page 59](../walkthrough/59-members-driven-from-their-windows.md) drives both.

## A procedure

What the family fires is a step of a procedure. A procedure is one file under its site
in the state folder, `procedures/<site>/<name>.json`:

```json
{"steps": [
  {"number": "1", "name": "Fit the lead", "discipline": "electrical", "node": "garage:esp32_blink"},
  {"number": "2", "name": "Home the printer", "discipline": "mechanical",
   "node": "garage:printer_1.frame_system.mainboard",
   "notes": "Arm its control in the Machine window first.",
   "waits": {"subject": "garage:printer_1", "property": "state", "value": "idle"},
   "family": {"machine": {"home": {"node": "garage:printer_1.frame_system.mainboard"}}}}
]}
```

- **`discipline`** is what the step touches: mechanical, electrical, firmware, network,
  optical, audio or lighting.
- **`family`** is what each member is handed when the step fires. A step with an empty
  one is done by hand, and its GO says it was done.
- **`waits`** is the evidence the step waits for: a subject's property at a value, as
  the log last said it.

**What fires.** Every step waits for GO, and only the step standing by fires: the one
whose predecessor has fired, once the evidence it names is in. GO never arms a latch.

- Where the step before put a machine or a board to work, the work must have ended too.
  A home still under way, or a cut still running, holds the next step. Work that failed
  holds it until its step is fired again.
- A run is done when its job is, and failed when its job was cancelled or failed.
- Work already queued for a machine behind work that failed for it is not run.

**The windows.** GO is in the **Procedure** window, which says how each step stands. It
opens beside the world whenever the site has a procedure, taking none of the world's
room, and closes on a site with none. A window closed by hand stays closed, and one
opened by hand stays open. It is also ⊞ Windows › Procedure, in the Family group with
two more:

- **Members** lists each member, how it is reached, its state where the hub started it,
  and its door.
- **Deliveries** is the hub's audit, newest first: each delivery's step, member, status,
  milliseconds and the instance that took it. The member's name is the door it is in
  Members.

Panels › Windows › Family view lays the three out with the world.

`apothecary serve --simulated` starts with one procedure, `bring-up`, on the garage's
simulated bench.

**Doors.** The Procedure window leads to where each step's work is.

- **A step's node is a door.** Press it to open the node's window: a machine's or a
  board's Machine, or a camera's Pictures. Else the status line says why it cannot.
- **A step fired** opens the section its member works in, where that Machine is open: a
  machine's step the Status, a board's flash the Flashing, its expect the Log. A fire
  does not open a Machine that is not open.
- **A refused or failed step** keeps the member's words, with the node's door right
  after them, so a machine's latch is one press away.
- **A member's name, in Members,** is a door too. A member whose page the table names
  opens that page in a new tab, and else a member beside the hub opens its address in a
  new tab, each whether the Procedure window is open or not. A member hosted here opens
  the window of the node its next step names, which the Procedure window says, so it is
  a door while that window is open. A pull member opens nothing.

[Walkthrough page 25](../walkthrough/25-a-procedure-through-the-window.md) pictures it.

| Status | What it means |
|---|---|
| waiting | For the step before it, or for its evidence; `why` says which |
| standing by | GO fires it |
| fired | Delivered, and not finished: a page has not read it, a member beside the hub answered 202, or a machine or a board here is still at the work. The next step may go on in the first two cases, and waits in the third |
| done | Every member took it, and a hosted member's work has ended well |
| refused | A member refused it, in the words `why` holds. It may be fired again |
| failed | A member is down, is not in the hub's table, its work or the job it started failed, or the server restarted while it ran and how it ended was never read. It may be fired again |

**What is kept.** Each delivery's outcome is kept in the evidence log,
`actions/<day>.jsonl`, naming its procedure, its step and its node, so a restart leaves
what each step did.

- How work answered 202 ended is kept there too, the first time it is read after it
  ends. A job it started is read from the job's own record.
- Work whose end was never read before a restart is not known to have ended. Its step is
  failed, to be looked at and fired again.
- A page's read of its action is read live and is not kept.

A board's flash is refused for a port whose board answered as a printer or a router. A
step never replaces the firmware that runs a machine.

## What goes through it

A procedure's steps go through the hub, and so do carlos's holds. A site's wiring is
sent to carlos by the follower, by `POST /sites/{name}/wiring/send`, or by a step whose
block says `{"carlos": {"hold": {"wiring": "garage"}}}`. Each is a delivery through the
hub, and so in the audit. A carlos named in the table is carlos to all three, as
`serve --carlos` names one. `apothecary rig` runs outside the server, where there is no
hub, and sends to carlos directly.

Carlos and joe answer `/family/identity` and `/family/events`. So a delivery to either
is kept with the instance that took it, and `hearth check <its url>` judges each as it
judges the hub. [The review](../governance/qm/project/validation/2026-11-05-family-integrations.md) and [the
family's first run](../governance/qm/project/validation/2026-11-05-family-started.md) record the run before they
did.

## Not built

Everything else the plan orders: a page reading the camera's actions, the reader as a
member hosted here, a step that fires itself, and the corpus's `irl` phase.
