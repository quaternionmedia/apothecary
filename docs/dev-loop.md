# The dev loop

A change goes round five steps: change, see, test, commit, integrate. Each has a
command.

- [Walkthrough page 00](../walkthrough/00-getting-started.md) is the first run from a
  fresh clone.
- [CONTRIBUTING.md](../CONTRIBUTING.md) holds the rules behind each step and what CI
  gates.
- [AGENTS.md](../AGENTS.md) holds the governance every commit follows.

## Once, on a fresh clone

```bash
git clone --recurse-submodules https://github.com/quaternionmedia/apothecary.git
cd apothecary
uv sync                              # the locked environment, the dev tools included
uv run apothecary check              # what is installed here, and the next step
uv run apothecary openscad install   # an OpenSCAD with Manifold, for the renders
uv run playwright install chromium   # the browser the tests drive
```

A clone made without `--recurse-submodules` has an empty `governance/qm`. Run
`git submodule update --init --recursive` to fill it.

## Seeing a change

```bash
uv run apothecary serve --reload     # or --simulated, for a bench with nothing real on it
```

`serve` prints where it answers: the viewer, the docs, the API, and this page.

| A change to | Shows after |
|---|---|
| `apothecary/static/`, the page's scripts and styles | A browser reload. The server serves them as they are |
| The package's Python | A restart. Under `--reload`, each saved `.py` file under `apothecary/` or `templates/` restarts the server. A file anywhere else in the checkout does not, including another worktree inside it and a cache under `.cache/` |
| A part's SCAD | Its next build. `apothecary parts generate-stl <name>` builds an STL older than its SCAD again |
| `docs/` or `walkthrough/` | A browser reload of the page under `/docs` or `/walkthrough`, rendered as it is asked for |
| `uv.lock` or `pyproject.toml` | `uv sync`, then a restart. `--reload` does not see a new package |

## Watching a bench session

```bash
uv run apothecary serve > serve.log 2>&1 &
uv run apothecary watch --log serve.log --site garage --printer printer_1 --events bench.log
```

`watch` reads a running server while its page is driven, and says one line for each
thing that changed: a slice kept, a cut, a tuning turn and what it applied, a job
started and its progress, a board's state, temperature targets, the commands sent to it
by hand, and every error on its serial link. It only reads, and polls no board.

| Option | What it does |
|---|---|
| `--log` | follows the server's output too, with the page's polling taken out: each request that is not a GET, each 4xx and 5xx, a traceback folded to one line, a restart |
| `--events` | keeps the same lines in a file |
| `--site`, `--printer` | name whose tuning is followed |

## Two loops at once

The viewer's server listens on 6283, tau. Each server of the estate sits on its own
mathematical constant, and 8000 is the port anything else grabs. A second checkout or
worktree runs its own server beside the first on another port:

```bash
uv run apothecary serve --port 6284
APOTHECARY_PORT=6284 uv run apothecary serve   # the same, for every command in that shell
```

Every command that starts the server or talks to a running one reads `APOTHECARY_PORT`:
`serve`, `photo view` and `photo gather --view`, `slicer slice` for a site's piece,
`lighting simulate` and `watch`. The tests do not use it. Each browser test starts its
own server on a free port, and so does `apothecary docs generate`. Each worktree has its
own `.venv`, so run `uv sync` in it once.

## Testing

```bash
uv run apothecary test changed       # the loop, before each commit: the walkthrough, the unit groups and browser areas the change reaches, less what is unchanged since it passed
uv run apothecary test group NAME    # one unit group (tests/groups.py); no name lists them
uv run apothecary test run           # the ordinary command: the unit tests and the walkthrough
uv run apothecary test all           # before a merge, once, on the stack's head: every browser test too
uv run ruff check apothecary tests   # kept clean; format only the files the change touches
```

**`test changed` is the loop and is never the gate.** It leaves out a unit file, or the
walkthrough, that is unchanged since a run in which it passed. It says so on separate
lines (`not run: unchanged since green at` a time). `--even-unchanged` runs them too.
[CONTRIBUTING.md](../CONTRIBUTING.md#the-loop) says what unchanged is.

**The gate is `test all`** on the head of the stack being pulled, which carries every
level beneath it ([CONTRIBUTING.md](../CONTRIBUTING.md#the-loop),
[the integration checklist](../governance/qm/project/integration-checklist.md)).

`test run`, `test changed` and `test group` run the unit part on one core fewer than
the machine has. `--workers 1` runs it in one process. Every test has a time bound,
here as in CI, so a hang ends with its stack written.

### The gate keeps one process

`test all` runs the unit part in one process, in file order. A test can pass in a
worker that never ran what leaves state behind it, and fail in the one process that
did. Examples are a module registered at the import of another, and a universe a
walkthrough page already built. The whole suite in one process is the run that finds
those.

The table measures the unit part alone (`walkthrough` and `tests`, the browser tests
left out), both ways, alternating, on a four-core machine shared with other test runs:

| Run | One process | Three workers |
|---|---|---|
| 1 | 698 s (load 5.9 to 8.1) | 350 s (load 8.1 to 13.4), 2 failed |
| 2 | 722 s (load 13.4 to 8.9) | 405 s (load 8.9 to 11.9), 2 failed |
| 3 | 634 s (load 11.9 to 9.7) | 283 s (load 9.7 to 10.5) |

Each time is the wall time, with the one-minute load when the run began and ended. The
load moved between 6 and 13 throughout, so the numbers say two to one and no more.

**A red parallel run is read before it is believed.** In two of the three runs the
workers failed two tests that passed in one process: two experiments of
`tests/test_loop_tuning.py`, then one of them and one of
`tests/test_family_procedures.py`. They are timing tests, which a loaded machine holds
to their bound.

**The evidence for the one process is thin.** On a copy of the tree with the fixes of
the two recent order faults taken out, the one process failed
`tests/test_loop_tuning.py` (one run of one), the workers failed it in one of two runs,
and neither failed `tests/test_jobs.py` for the registration order. The one process
costs about four minutes of a gate that then runs the browser suite for more than half
an hour, once per stack. `test all --workers N` runs both parts on workers when that
time is wanted more than that evidence.

## Committing

Use one branch per change, off `main`. A commit subject is one plain sentence saying
what is now true (`git log --oneline` shows the style). The body says why, with
evidence, and ends with a `Tools:` line when a tool took part. No co-author trailer
names an address nobody reads.

## Integrating

### What others pushed, into a checkout

```bash
git switch main && git pull          # on a branch instead: git fetch && git merge origin/main
uv sync                              # the lock as it is now
git submodule update --init --recursive   # governance/qm at its pin
uv run apothecary check              # a tool a new part or loop needs
uv run apothecary test run           # what moved under the change
```

Then start `serve` again. A new package or a moved pin is read only as it starts.

### A change, into main

A change reaches `main` as a pull request, or as a stack of them pulled from its head.
[The integration checklist](../governance/qm/project/integration-checklist.md) is the path, box by box.
