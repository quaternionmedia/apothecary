# Contributing

Read [AGENTS.md](AGENTS.md) first, whether person or agent. It holds the governance rules
every commit here follows, and the project's own commands.

## Set up

```bash
git clone --recurse-submodules https://github.com/quaternionmedia/apothecary.git
cd apothecary
uv sync
uv run playwright install chromium   # once per machine, for the browser tests
uv run apothecary openscad install   # an OpenSCAD with Manifold, for the renders
```

[Walkthrough page 00](walkthrough/00-getting-started.md) explains each step, and the
installs only some loops want: the slicer and each firmware toolchain. With the OpenSCAD snapshot
installed, the `--slow` suite also renders the parts that need an OpenSCAD newer than
2021.01.

## The loop

Five words recur below. A **stack** is pull requests each based on the one beneath it.
A **level** is one of them, and the **head** is the top one. **The gate** is
`apothecary test all` on the head. **The corpus** is the governance submodule,
`governance/qm`.

```bash
uv run apothecary test changed                  # while working, and before each commit: the walkthrough, the unit groups and the browser areas the change reaches, less what is unchanged since it passed
uv run apothecary test changed --even-unchanged # the same, and what is unchanged since it passed
uv run apothecary test group machines making    # one part of the package at a time: its unit files and the walkthrough (no name: the groups)
uv run apothecary test run                      # the ordinary command: unit tests and the walkthrough, whose demonstration drives Chromium
uv run apothecary test run --workers 1          # the same, the unit part in one process
uv run apothecary test all                      # the same, then every browser test: the run on a stack's head before it is pulled
uv run apothecary test all --workers 2 -k part  # both parts on two workers; further arguments narrow both parts
uv run apothecary test all --record-durations   # the same, the browser tests' times written into tests/e2e/durations.json
uv run apothecary test all --gpu                # the same, the browser drawing with this machine's GPU: quicker, no picture rewritten, and not the run before a pull
uv run apothecary test all --coverage           # the same, measured: what of the package ran, and of what the change adds or changes
uv run apothecary test coverage --markdown      # the last measured run's coverage, as a line for a pull request's body
uv run apothecary test all --steps              # the same, and the step-through tests, which every other run skips
uv run apothecary test run --slow               # the ordinary command, with full renders and accuracy benches
uv run pytest                                   # the quick inner loop: unit tests, the walkthrough and the window manager's page; other browser tests skip
uv run pytest --slow                            # also full renders and accuracy benches
uv run pytest tests/test_badge_renders.py --whole-font   # by hand: a badge of every emoji of the font, rendered (some minutes)
uv run pytest tests/e2e --start-server          # the browser tests, on a server of their own
uv run pytest tests/e2e --start-server -n auto --dist loadfile --max-worker-restart 0   # the same, a worker per core, files kept whole, a crash ending the run
uv run pytest tests/e2e --start-server --shard 2/3               # one CI shard: whole files, by tests/e2e/durations.json
uv run ruff check apothecary tests              # kept clean; format only the files you change
uv run --group preflight apothecary preflight   # the CI workflows, run here, before a push
```

**`apothecary test changed` is the loop while working and before each commit.** It runs:

- the walkthrough's pages;
- the unit files of the groups the change reaches ([tests/groups.py](tests/groups.py));
- the browser files of the areas the change reaches
  ([tests/e2e/areas.py](tests/e2e/areas.py)).

It runs every file of a part when the change touches the part's shared ground. `--list`
names the files and runs nothing. `test changed` is never the gate.

**What is unchanged since it passed is not run.** This holds for a unit file and for the
walkthrough. The run says it apart, a group to a line (`not run: unchanged since green at`
a time), and counts it apart from the groups that ran. `--even-unchanged` runs it too.
Unchanged means that every file whose change reaches it, by the groups' own rules, holds
what it held when it passed.

The record of what passed ([apothecary/cli/green.py](apothecary/cli/green.py)) is kept
under `.cache/test-changed/`. It is written only by a unit part that passed with no
argument that could narrow it. `test changed`, `test run`, `test all` and `test group`
each keep what theirs passed. The record is not trusted, and the run says why, in two
cases:

- Python, the lockfile, a conftest, `tests/groups.py`, the OpenSCAD the renders use, the
  tools folder or node is not what the record was written with;
- the record does not match its seal.

`test run`, `test all` and `test group` run everything they name.

**Workers.** `test run`, `test changed` and `test group` run the unit part on a core fewer
than the machine has, one to four workers (pytest-xdist, a file's tests on one worker).
The core left is for what shares the machine. `--workers N` names another number, and
`--workers 1` runs the unit part in one process. A browser part runs on one worker unless
`--workers` names more.

**The gate keeps one process.** `test all`, the gate, runs the unit part in one process,
whatever the cores. The whole suite in one order finds what parallel runs do not: state an
earlier test leaves in the same process, such as a module imported first or a universe
already built. The price is a unit part about twice as long as `test run`'s, once per
stack ([docs/dev-loop.md](docs/dev-loop.md#the-gate-keeps-one-process) has the measure).
`test all --workers N` gives that evidence up for time.

**The other commands.** `apothecary test group NAME` runs one group. `apothecary test run`
is the ordinary command, and runs the window manager's browser tests too. Those need no
server, only Chromium, so `uv run pytest` runs them as well wherever Playwright has
installed it. Every other browser test needs a server of its own (`--start-server`) or one
named for it (`--base-url`). With neither it skips, and it never uses a server that
happens to be listening.

**A stack is tested at its head.** The whole suite runs here before a merge, once, on the
head of the stack being pulled, merged onto its target's tip: `apothecary test all`, then
`apothecary preflight`. The head carries every level beneath it, so no level is tested
alone ([the integrated-whole record](governance/qm/adr/DRAFT-review-the-integrated-whole.md),
its second decision). A pull request on its own is its own head.
[The integration checklist](governance/qm/project/integration-checklist.md) is that run box by box, with
what it leaves to be done by hand and how the stack lands.

**CI follows the same rule.**

- A pull request into `main` runs the governance checks, lint and the walkthrough's
  hermetic pages. That pull request is a stack's bottom when it opens, and its head when
  it is retargeted there and marked ready.
- A level stacked on another runs only the stack's own checks (`one-pr-check.yml`,
  `integrates.yml`) and the walkthrough, which the corpus's walkthrough record runs on
  every pull request.
- The rest of the tests run in CI at a version tag.
- A merge skips no CI. Its push to `main` runs those checks again, and that run is the
  default branch's evidence the corpus's walkthrough record counts.

**A push is priced before it is made.** Cloud CI's runner time is spend (the corpus's
spending record). The price is the jobs the push's workflows start and their recorded
minutes, and the push is made once a person has authorised that number. The workflows run
here first (`apothecary preflight`). A run here spends nothing the record counts, and is
bounded in time.

**Coverage.** With `--coverage`, `test all` measures each part, the server the browser
tests drive included. It says what of the package's statements ran. Of the statements the
pull request adds or changes since `--since` (`origin/main`), it says how many ran and
names the lines that did not. `apothecary test coverage --markdown` puts it as a line for
the body. It informs the pull request's reader, and nothing fails on a number.

**Limits.** No limit is chosen by hand, and every test has one, in CI and here:

- Each phase of a test (its setup, its call, its teardown) ends at twice the longest test
  the suite records (`conftest.py`). The process ends with it, with every thread's stack
  written, so a hang no signal reaches still ends.
- A worker that crashes ends a parallel run, naming its test.
- In CI a browser test's cap is also twice the time recorded for it, so a hung wait fails
  that test and names it.

**The walkthrough is executable.** The pages of `walkthrough/` are doctests, or the output
of the browser test that walks them. A page's opening says which, and a written page names
its test and the command that rewrites it. Change its words in that test, not in the page,
and commit the words a run rewrites.

**A picture is committed with the page change it shows**, and a run's noise is put back.
**The docs a stack's levels each touch are read together on its head**, since levels
written apart can each be true alone and contradict one another once stacked. Both are
boxes of the integration checklist, which says how. `tests/e2e/picture_drift.py --sheets`
draws each rewritten picture beside its commit, its change marked.
[tests/e2e/README.md](tests/e2e/README.md) has the browser suite's flags and recorders, and
[walkthrough/15-preflight.md](walkthrough/15-preflight.md) says what `preflight` reproduces
and what it cannot.

### The Rust workspace

`Cargo.toml` at the root is a Cargo workspace of the crates under `crates/`. They are two
stubs, `apothecary-core` and `apothecary-service`, each with a README saying what it is
for. No Python suite builds them, and the wheel carries neither. CI checks them only at a
version tag (`rust.yml`). Check them
locally with `cargo check --workspace` after changing them. A Rust firmware sketch under
`parts/` is not a member. It is its own Cargo project, built by its own toolchain
(`apothecary firmware install --rust-esp32`).

## What CI gates

| Workflow | Fails on |
|---|---|
| `lint.yml` | On a pull request into `main` and a push to it: a finding from `ruff check`, at the version `uv.lock` pins, with nothing else installed |
| `pytest.yml` | At a `v*` tag and on demand. On Python 3.11: a finding from `ruff check apothecary tests`; the walkthrough; the unit tests with `--slow`, rendering with a pinned OpenSCAD snapshot so the tests that need one run, their coverage measured and kept as the run's artifact (no threshold); the walkthrough and the unit tests again on the newest Python (3.14); the wheel failing to install and render a scene. In three more jobs, in parallel: the browser tests, a third each by recorded time (`--shard K/3`), and a walkthrough page they rewrote |
| `reuse-lint.yml` | A file with no copyright or licence information (`reuse lint`) |
| `license-check.yml` | A third-party dependency whose licence is not on the OSI/FSF allowlist, or that has a known vulnerability (`pip-audit`) |
| `adr-lint.yml` | A record in `governance/qm/adr/`: a draft that narrates its own revisions, a numbered one not ratified, a ratified body edited outside its Amendments, or an index that disagrees with the directory |
| `signature-check.yml` | A pull request carrying a commit of its own the host does not verify as signed, from 2026-08-15 (the corpus's seed check, run out of `governance/qm/project-seed/ci/`): re-sign it, or say in the description why not |
| `submodule-check.yml` | On a pull request into `main` and a push to it: a submodule pin its own remote does not have |
| `leak-check.yml` | On a pull request into `main` and a push to it: a tracked file naming an account's home folder, a path through one person's home layout or a session's scratch space, a shared-conversation link, or a conversation archive's path (the corpus's seed check, run out of `governance/qm/project-seed/ci/`) |
| `one-pr-check.yml` | A pull request that is ready while its base is another open pull request's branch, and a pull request body that addresses its own contributor (the corpus's seed checks, run out of `governance/qm/project-seed/ci/`) |
| `integrates.yml` | A pull request whose head conflicts with the open pull requests merged before it, depth first from their base and oldest first on each, and every pull request stacked on it (`.github/ci/check_integrates.py`): it is fixed in its own branch before it merges |
| `walkthrough.yml` | On every pull request and a push to `main`: a hermetic walkthrough page failing (`pytest walkthrough`, the locked packages and nothing else installed). The pages with examples are the pages that say they are hermetic |
| `timeless-check.yml` | On a pull request into `main` and a push to it: a line it adds that sets a phrase in capitals or only narrates how the text came to be, unless the line says `timeless: allow` and why (the corpus's seed check) |
| `rust.yml` | At a `v*` tag and on demand: the Rust workspace at the root (`crates/`) failing `cargo check --workspace --all-targets --locked` |
| `tag-claims.yml` | A pushed `v*` tag that is lightweight, or whose annotation does not name the review, the manual test against the real runtime and what the automated gate did not cover (the corpus's seed check) |

Nothing else is a gate. Formatting is not checked in CI.

**Dependabot.** `.github/dependabot.yml` keeps Dependabot to security updates, each
ecosystem's in one pull request, and opens no version updates. A job a bot's push or pull
request would start is skipped until a person re-runs it (`github.triggering_actor`), so a
Dependabot pull request spends nothing until someone asks. Before merging one, re-run its
checks and run the whole suite here.

**Workflows that gate nothing.** Two run at a `v*` tag and on demand:

- `docs-generate.yml` runs `apothecary docs generate`. That runs the doc-capture tests,
  which nothing else runs, and keeps `docs/generated/` as the run's artifact.
- `steps.yml` runs the step-through tests (`tests/e2e/test_steps_*.py`), whole, under
  `--steps`. Every other run skips them, since each walks a loop another browser test
  holds end to end.

A job's cap is twice its median over the runs GitHub records for it. A job with no record
has GitHub's own. `tests/test_ci_workflows.py` holds what runs when.

## Commits and pull requests

The rules are in [AGENTS.md](AGENTS.md). In short:

- The subject is one plain sentence saying what is now true. The body says why, with
  evidence. `git log --oneline` shows the style.
- No `Co-Authored-By:` trailer, and no tool or model named as an author. A tool's part is
  disclosed in a `Tools:` line in the body.
- Work reaches `main` through a pull request from a branch.

## Numbers in prose

Prose never states a number a command computes. It names the command:

| The number | Its command |
|---|---|
| The viewer's controls | `apothecary census` ([docs/census.md](docs/census.md) says what it counts, and what a change to the page keeps) |
| What is open | `apothecary problems` |
| The tests | `uv run pytest --co -q` |

Only pages a run writes print such numbers: a walkthrough page written by its test, and
`docs/generated/`.

## Words on the page

Every verb says in the status line what it did and what comes next, with the ring address
of the cell that does it ([docs/viewer.md](docs/viewer.md#the-header)). A message that
ends a step names the next one.

## Where things go

- A part: [docs/parts-authoring.md](docs/parts-authoring.md).
- A command: a module under `apothecary/cli/`, added to `cli` in `apothecary/cli/main.py`.
  `tests/test_every_command.py` asks every command for its `--help`, and a test of its own
  runs it.
- A scene primitive: `apothecary/primitives.py`, exported from `apothecary/__init__.py`,
  tested in `tests/test_primitives_transforms.py`, its JSON in
  [docs/scene-json.md](docs/scene-json.md).
- A sketch: beside the part it belongs to, `parts/<name>/<name>.ino` with an optional
  `firmware.json`, or a Cargo project whose `firmware.json` names its toolchain
  ([docs/firmware.md](docs/firmware.md#sketches-live-with-their-parts)).
- A toolchain module (a board family or a language): a subclass of `ToolchainModule` in a
  file of its own under `apothecary/firmware/modules/`, registered in `_registry` there,
  tested in `tests/test_firmware_modules.py`. The Bench, a board's Machine, the routes and
  the CLI draw it with no change of their own.
- A slicer module: a subclass of `SlicerModule` in a file of its own under
  `apothecary/slicer/modules/`, registered in `_registry` there
  ([docs/slicer.md](docs/slicer.md#another-slicer)), tested in `tests/test_slicer.py`.
- A window of the page, or a focused system of windows (a subject with its sections):
  [docs/windows-and-systems.md](docs/windows-and-systems.md) says what to write and the
  tests that hold it.
- A decision: a `DRAFT-*.md` in `governance/qm/adr/`, following
  `governance/qm/adr/README.md`. A human ratifies it.
- A change a user would notice: one line in [CHANGELOG.md](CHANGELOG.md).
- A release: [walkthrough page 16](walkthrough/16-being-depended-on.md) says who pins
  this repository, what `apothecary release` checks, and the two acts that publish one,
  a merge to `main` and a tag.
- A plan: `governance/qm/project/plans/<topic>-<date>.md`, on this project's branch of
  the governance corpus, dated, listed under *Plans* in
  [that folder's index](governance/qm/project/README.md). When its work is built it
  moves to that page's *History*, and each decision of it that is still true is stated
  where it lives: a guide in `docs/`, a governance record, or the code's own docstring.
  What is open is [the list](governance/qm/project/todo.md) beside it. A plan, the
  list, a checklist and a dated record of what a run found are changed there, by a
  pull request to that branch, and this repository's pin follows.
