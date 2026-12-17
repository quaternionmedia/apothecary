"""A plan read from the command line: one job of many pieces, before anything is made.

``apothecary plan example`` writes the worked example, a job of emoji ornaments, as the
JSON a plan is kept as. ``apothecary plan read FILE`` says what a plan holds and what is
wrong with it before anything is placed (``apothecary/planner``).
"""

from __future__ import annotations

import json
from pathlib import Path

import click
from pydantic import ValidationError

from ..planner import Plan, held, lines, ornaments
from .utils import safe_echo

EXAMPLES = {"ornaments": ornaments}


@click.group()
def plan():
    """One job of many pieces, planned before anything is made.

    docs/planner.md says what a plan holds.
    """


@plan.command("example", short_help="Write a worked example of a plan, as JSON.")
@click.argument("name", type=click.Choice(sorted(EXAMPLES)), default="ornaments")
def plan_example(name: str):
    """Write the worked example NAME as the JSON a plan is kept as: a dozen emoji
    ornaments, half cut from sheet and half printed. Send it to a file, change it, and
    read it back with `apothecary plan read`."""
    safe_echo(EXAMPLES[name]().model_dump_json(indent=2))


@plan.command("read", short_help="What a plan holds, and what is wrong with it.")
@click.argument("file", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--json-out/--text", default=False, help="As JSON, for a script.")
def plan_read(file: Path, json_out: bool):
    """What the plan in FILE holds: each piece as its part answers for it, the end
    mills and the sheet its cut pieces need, and what is wrong before anything is
    placed. A plan with problems is still read, so this exits 0 whatever it lists. A
    file that is no plan is refused."""
    try:
        read = Plan.model_validate_json(file.read_text(encoding="utf-8"))
    except ValidationError as refused:
        first = refused.errors()[0]
        where = ".".join(str(step) for step in first["loc"]) or "the file"
        raise click.ClickException(f"{file} is no plan: {where}: {first['msg']}") from None
    found = held(read)
    if json_out:
        click.echo(json.dumps(found.model_dump(mode="json"), indent=2, ensure_ascii=False))
        return
    for line in lines(found, read):
        safe_echo(line)
