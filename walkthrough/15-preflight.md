# Running the checks before pushing

**Hermetic.**

CI runs the workflows after a push. `preflight` runs them here first, before a push
costs a round trip:

```
uv run --group preflight apothecary preflight
```

Name the group on the command that runs. `uv run` re-syncs the environment and drops the
group, so an earlier `uv sync --group preflight` is undone by the next `uv run`.

## What it does

`preflight` delegates to the governance corpus's own runner, out of the submodule. A
second list of what CI runs would drift, and a paraphrase cannot say what the runner
says.

Each workflow gets its own invocation. The runner executes every job in one environment,
where CI gives each job a fresh machine. In one environment, one workflow's `uv sync
--locked` would strip the tools a later workflow needs, and that workflow would fail for
a reason that is not its own.

`preflight` runs against a scratch environment it owns, under `.preflight/`. The
workflows install their own tools, and nothing reproduces `actions/setup-python`. So
`python -m pip install ...` goes wherever `python` points, which on a developer box is
the system interpreter.

## Every workflow is classified

A gate dropped quietly from a local run makes "it passed locally" mean nothing, so every
workflow is in one of the two lists:

    >>> from apothecary.preflight import WORKFLOWS, partition
    >>> runnable, set_aside = partition()
    >>> {p.name for p in WORKFLOWS.glob("*.yml")} == set(runnable) | set(set_aside)
    True

No workflow uses a matrix, which the runner cannot evaluate, so nothing is set aside
before it runs:

    >>> set_aside
    []

## An excuse must name what covers it

`pytest.yml` installs OpenSCAD with `apt-get` when the machine has none, and Chromium's
system libraries with `--with-deps` on a runner. Both are Linux-only, so that gate
cannot run on a Windows machine. That is acceptable only because something else here
covers it:

    >>> from apothecary.preflight import LOCAL_DIFFERENCES
    >>> sorted(LOCAL_DIFFERENCES)
    ['one-pr-check.yml', 'pytest.yml', 'rust.yml']
    >>> "uv run pytest" in LOCAL_DIFFERENCES["pytest.yml"].covered_by
    True

`one-pr-check.yml` reads a pull request's body in its second step, and a local run has
none. The same script checks the body before it is posted:

    >>> "check_pr_voice.py" in LOCAL_DIFFERENCES["one-pr-check.yml"].covered_by
    True

`rust.yml` runs the runner's own stable `cargo`, which a machine with no Rust on its
PATH lacks. The same check, run at the root with any stable Rust, covers it:

    >>> "cargo check --workspace" in LOCAL_DIFFERENCES["rust.yml"].covered_by
    True

`apothecary/preflight.py` holds that rule. An excuse with no local equivalent is a gap,
so each is checked:

    >>> from apothecary.preflight import differences_are_current
    >>> differences_are_current()
    []

It also reports an excuse naming a workflow that is renamed or deleted.

## A pass here is evidence, not proof

`uses:` steps are environment, not logic, and are not reproduced. The runner image is
not this machine either. A tool, a cache or a file this machine has and a fresh runner
lacks, such as an STL rendered here or a cached package, passes a step here that fails
there.

On Windows the command can refuse to run. A runner without the corpus's `resolve_bash`
invokes steps as bare `bash`, which Windows resolves through System32, where the WSL
alias lives, before PATH is consulted. `preflight` looks for `resolve_bash` in the
pinned runner (`governance/qm`, on `project/apothecary`). When it is missing and the
bare name does not run, `preflight` refuses and names the gates to run directly. The fix
is on the corpus's `main`. Bumping the pin is a governance act: org ratifications reach
a project by merging `main` into its branch, and that merge commit is the pin bump.
