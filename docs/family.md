# The family's hub

apothecary is the `irl` family's hub: it runs hearth's coordinator, so a member of
the family is handed its part of whatever fires and every outcome is kept.
[hearth](https://github.com/quaternionmedia/hearth) holds the contract, `family/1`,
and the coordinator, imported from `qm-hearth`, never copied.
[Walkthrough page 22](../walkthrough/22-the-irl-hub.md) runs it, and
[page 23](../walkthrough/23-a-procedure.md) a procedure through it;
[the plan](plans/irl-hub-2026-11-02.md) is what is built on it next.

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

`hearth check` judges it from outside, by these routes alone:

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
version of hearth's vector set it replayed; `tests/test_family_members.py` replays
each member's, with one real action on the simulated bench.

## Its own members

The family's own members are hosted in the hub's process, whatever the table says. An
action names what it is for by its `node`, the address the evidence log uses.

| Member | Verbs | On |
|---|---|---|
| `machine` | `home`, `run` {`file`, `part`}, `pause`, `resume` | a printer or a router pinned to a node. `{"home": true}` will do where one is pinned. `home` sends the line of the machine's own dialect |
| `board` | `flash` {`sketch`, `fqbn`}, `expect` {`hello`} | a board at a node, or on a `port` no node has yet. A node's own sketch is the one meant when none is named |

Each keeps apothecary's own bounds under the contract:

- **The latch.** Every verb of `machine` but `pause` is refused with its control
  latch down, which a person arms in the Machine window. A delivery never arms it.
- **A held port** is refused while a task writes to it.
- **A refusal changes nothing.** It is answered 422 in the member's words, and the
  audit keeps them.

The work runs after the answer, one piece at a time in the order the cues came, so a
member answers 202 and `GET /<name>/family/state` says what it is working on and how
the last piece ended: `ok`, and its `error` when it failed.

A camera's device is a browser's, so `camera` is a pull member: it stands in the table
as a page's to read.

## Its table

`family.json` in the state folder names the members beside the hub, in the shape
hearth's `from_table` reads. Each key is optional, and with no file there are none.

```json
{"members": {"carlos": "http://127.0.0.1:<its port>"}, "pull": ["a-page"], "timeout": 5}
```

- **`members`** are pushed to at `<url>/family/cue`. A member is on this machine: any
  other address is left out, and the log says so.
- **`pull`** names members with no server, a page that reads its action from the hub.
- **`timeout`** is how long a delivery waits, in seconds.
- **`services`** names what a member needs and is no member -- alfred's database, joe's
  page -- each an entry as `start`'s, ready at `/` unless named, with the member it serves
  as its `for` ([members it starts](#members-it-starts)).
- **`pages`** names a member's own page, where a person opens it, when its address is not
  one: joe's API and its page answer on two ports, and alfred, read by a page, has no
  address. Each is on this machine; any other is left out, and the log says so. hearth
  does not read it.

```json
{"pages": {"joe": "http://127.0.0.1:<its page's port>/joe", "alfred": "http://127.0.0.1:<its port>"}}
```

`serve --carlos URL` adds carlos to the members. The table is read at each use. A
changed table starts a new coordinator, whose audit starts empty, and the audit is
not kept across a restart.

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
`family-tokens.json` beside it, which holds only each token's hash. A table that does not
read is left as it is and the command says so. The members the hub hosts and the page's
camera are not in the table and are not removed. The token is what the member sends to
write to the server as itself ([a member's token](surfaces.md#a-members-token)); the
list never shows one, and names a member's page where `pages` does. The Family view's
**Members** window says the same of each member the table names, a member's name opening
its page where the table names one, and where each gets a token: joe and alfred from
their windows, which hand it straight from the hub ([a member's window](#a-members-window)),
any other from `apothecary family token NAME`. Like every route of the hub, the routes that
make one answer anything on this machine's loopback, `curl` and another account's
processes included: see [who can make a member a token](surfaces.md#a-members-token).

### Members it starts

- **`start`** names a member beside the hub by how it is started, and the hub keeps it
  running with `hearth.supervise`: it knows the member is up when `ready` answers, and
  starts it again when it stops. It is a push member at its `url`, which is on this
  machine.

```json
{"start": {"carlos": {"command": ["carlos", "serve", "--port", "<its port>"],
                      "url": "http://127.0.0.1:<its port>",
                      "cwd": "<its checkout>", "ready": "/family/state"}}}
```

```json
{"services": {"alfred-db": {"command": ["mongod", "--dbpath", "<its folder>", "--port", "<its port>"],
                            "url": "http://127.0.0.1:<its port>", "for": "alfred"}}}
```

A service is started before the members, and the members once each service answers, or a
minute on; the members stop first, then each service, asked to end and given twenty seconds
before it is stopped as a member is, as a database must be. A service is in no table of
members, is handed nothing, and is said in its member's window.

A member `pull` names too is started here and stays a pull member, never pushed to: alfred
keeps no `/family/cue` and reads the hub itself. Each member has a supervisor of its own,
so a person can stop one from its window (**Stop alfred**, `POST /family/beside/<name>/stop`)
and it stays stopped, while the others run, until it is started again there or the server
starts.

`ready` is the path that answers 200 once it is up, a redirect not counting:
`/family/identity` unless named, for a member that does not keep that route yet. A
member that does not answer it within two minutes is stopped and started again, so a
wrong `ready` restarts a healthy member. `cwd` is optional, and so is `environment`, the
variables the member is started with by name -- joe's capabilities, say,
`{"JOE_ALLOW_FAMILY": "1", "JOE_ALLOW_WORKSHOP": "1", "JOE_ALLOW_MICROPHONE": "1"}` --
so the command need not begin with `env`. A proxy variable it names, in either case, and
`VIRTUAL_ENV`, `PYTHONPATH` or `UV_PROJECT_ENVIRONMENT` are left out, and the server's
log names them; an entry whose names hold `=` or whose names or values hold a NUL, which
no process can be started with, is left out and said. No token goes there: the hub
keeps only a hash of each. `start` is read when the
server starts, each member's output is in `family-logs/` in the state folder, and every
member stops with the server. A member is its own program, as the slicer is, so
this process's guard does not reach it; it is started without the variables that would
redirect a fetch. Its own record of what it reaches is its own repository's.

## A member's window

joe and alfred each have a window in the Family system, a tab beside **Members**
(⊞ Windows › joe, ⊞ Windows › alfred), from which a person drives the member without
opening its own page. The page asks this server and this server asks the member, at the
address the table names, by the member's own routes (`apothecary/family/plugins.py` knows
each one's): joe's `/api/workshop/*`, alfred's `/workshop/*`. Each window says:

- whether the member answers, and how the hub started it -- or why it does not answer;
- what its state says: whether it follows the hub, joe whether it listens and how many
  windows it heard and posted, alfred the jobs, recordings and pictures it holds;
- whether it holds a token, and its problems with its settings;
- what the hub keeps running for it, its `services`, and how each stands;
- what it told the hub of its newest job, newest first, each in its own words with its stage
  -- joe's windows heard, alfred's report -- and that job as the hub has it now: its part,
  its stage (`parked` among them), how far it is, or how it ended. It is the hub's own record
  (the `contributed` surface), said even while the member is down. The window follows the
  hub's stream (`GET /surfaces/events?names=contributed,jobs`) and is drawn again the moment
  a word is kept or the job moves, not at its next look;
- each choice it keeps, as a drop-down of the options it offers -- joe the machine its
  microphone is at, the microphone, whether it listens when it starts; alfred whether it
  follows when it starts -- kept by the member the moment one is chosen.

Under them, a preview of what the member made: joe's last window heard of a job -- its
stage, level, peak, loudest frequency and what joe said of it -- and whether the hub took
it; alfred's latest job, what its report counts of it, and the job as a timeline to scrub:
a slider along the job's seconds, a mark at each of the hub's pictures from two minutes
before it to ten after, the job's stages under it, and the picture at or before where it
is scrubbed, with its time, stage and place in the job. Each picture is kept apart on the
hub, and a click on it opens it whole for a closer look; alfred's Earlier and Later, on
the ring, step a picture at a time.

Its acts, each also a cell of Panels › Family › joe and alfred (Token, Start, Stop, Shut
down, Start up, joe's Test, and alfred's Earlier and Later along its timeline):

- **Hand joe a token** makes the member a new token and gives it straight to the member,
  which keeps it. Neither the page nor any answer holds it, and the one it held stops
  working. A member that does not answer is asked first, so no token is made that cannot
  be handed.
- **Start listening** and **Stop listening** (alfred's **Start following** and **Stop
  following**): the member follows the hub, or stops.
- **Stop joe** and **Start joe**, for a member the hub started: the member itself.
- **Test the microphone**, joe's: a second from the microphone it keeps, found by its name
  as the inputs are now, and how loud it was; nothing is kept, and joe refuses while it
  listens to a job.

joe refuses a page of another origin than its own, so this server forwards a change only
from a page of its own: a request whose `Origin` is another page, on this machine or not,
is refused 403 before the member is asked. A request with no `Origin` -- `curl`, a member
-- is not a page's, and is answered.
[Walkthrough page 59](../walkthrough/59-members-driven-from-their-windows.md) drives both.

## A procedure

What the family fires is a step of a procedure, one file under its site in the state
folder, `procedures/<site>/<name>.json`:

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
- **`family`** is what each member is handed when the step fires. An empty one is a
  person's own step, and its GO says the person did it.
- **`waits`** is the evidence it waits for: a subject's property at a value, as the log
  last said it.

Every step waits for a person's GO, and only the step standing by fires: the one whose
predecessor has fired, once the evidence it names is in. Where the step before it put
a machine or a board to work, the work must have ended too: a home still under way, or
a cut still running, holds the next step, and work that failed holds it until its step
is fired again. A run is done when its job is, and failed when its job was cancelled or
failed. Work already queued for a machine behind work that failed for it is not run. GO is in the **Procedure**
window, which says how each step stands. It opens in the column beside the world, at its foot,
whenever the site has a procedure, without being asked for and without taking the world's
room, and closes on a site with none; a window a person closed stays
closed, and one a person opened is the person's.
It is also ⊞ Windows › Procedure, in the Family group with **Members**, each member, how it is
reached, its state where the hub started it and its door, and **Deliveries**, the hub's audit,
newest first, each delivery's step, member, status, milliseconds and the instance that took
it. Panels › Windows › Family view lays the three out with the world.
`apothecary serve --simulated` starts with one, `bring-up`, on the garage's simulated bench.

The window leads to where each step's work is. A step's node is a door: pressed, the
node's window opens, a machine's or a board's Machine or a camera's Pictures, or the
status line says why it cannot. A step fired opens the section its member works in,
where that Machine is open: a machine's step the Status, a board's flash the Flashing,
its expect the Log; a Machine not open is not opened by a fire. A refused or failed
step keeps the member's words, with the node's door right after them, so a machine's
latch is one press away. A member's name, in Members, is a door too: a member whose page
the table names to that page in a new tab, whether the Procedure window is open or not;
else a member hosted here to the window of the node its next step names, a member beside
the hub to its address in a new tab, and a pull member nowhere. GO never arms a latch.
[Walkthrough page 25](../walkthrough/25-a-procedure-through-the-window.md) pictures it.

| Status | What it means |
|---|---|
| waiting | For the step before it, or for its evidence; `why` says which |
| standing by | GO fires it |
| fired | Delivered, and not finished: a page has not read it, a member beside the hub answered 202, or a machine or a board here is still at the work. The next step may go on in the first two cases, and waits in the third |
| done | Every member took it, and a hosted member's work has ended well |
| refused | A member refused it, in the words `why` holds. It may be fired again |
| failed | A member is down, is not in the hub's table, its work or the job it started failed, or the server restarted while it ran and how it ended was never read. It may be fired again |

Each delivery's outcome is kept in the evidence log, `actions/<day>.jsonl`, each naming
its procedure, its step and its node, so a restart leaves what each step did. How work
answered 202 ended is kept there too, the first time it is read after it ends, and a
job it started is read from the job's own record. Work whose end was never read before
a restart is not known to have ended: its step is failed, to be looked at and fired
again. A page's read of its action is read live and is not kept. A board's flash is
refused for a port whose board answered as a printer or a router: a step never
replaces the firmware that runs a machine.

## What goes through it

A procedure's steps, and carlos's holds. A site's wiring sent to carlos, by the
follower, by `POST /sites/{name}/wiring/send` or by a step whose block says `{"carlos":
{"hold": {"wiring": "garage"}}}`, is a delivery through the hub, so it is in the audit.
A carlos named in the table is carlos to all three, as `serve --carlos` names one. `apothecary rig` runs outside the server, where there is no hub, and
sends to carlos directly.

Carlos and joe answer `/family/identity` and `/family/events`, so a delivery to either
is kept with the instance that took it, and `hearth check <its url>` judges each as it
judges the hub. [The review](validation/2026-11-05-family-integrations.md) and [the
family's first run](validation/2026-11-05-family-started.md) record the run before they
did.

## Not built

Everything else the plan orders: a page reading the camera's actions, the reader as a
member hosted here, a step that fires itself, and the corpus's `irl` phase.
