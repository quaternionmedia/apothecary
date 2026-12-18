"""A plan read from the command line: one job of many pieces, before anything is made.

``apothecary plan example`` writes the worked example, a job of emoji ornaments, as the
JSON a plan is kept as. ``apothecary plan read FILE`` says what a plan holds and what is
wrong with it before anything is placed, and ``apothecary plan nest FILE`` lays its cut
pieces on its sheets, and ``apothecary plan files FILE`` writes a toolpath for each sheet
and end mill (``apothecary/planner``).
"""

from __future__ import annotations

import json
from pathlib import Path

import click
from pydantic import ValidationError

from ..planner import Plan, held, lines, nesting, ornaments
from ..planner import files as sheet_files
from ..planner.drawing import svg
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


def _plan_in(file: Path) -> Plan:
    """The plan in ``file``, or the command stopped saying which field is no plan's."""
    try:
        return Plan.model_validate_json(file.read_text(encoding="utf-8"))
    except ValidationError as refused:
        first = refused.errors()[0]
        where = ".".join(str(step) for step in first["loc"]) or "the file"
        raise click.ClickException(f"{file} is no plan: {where}: {first['msg']}") from None


@plan.command("read", short_help="What a plan holds, and what is wrong with it.")
@click.argument("file", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--json-out/--text", default=False, help="As JSON, for a script.")
def plan_read(file: Path, json_out: bool):
    """What the plan in FILE holds: each piece as its part answers for it, the end
    mills and the sheet its cut pieces need, and what is wrong before anything is
    placed. A plan with problems is still read, so this exits 0 whatever it lists. A
    file that is no plan is refused."""
    read = _plan_in(file)
    found = held(read)
    if json_out:
        click.echo(json.dumps(found.model_dump(mode="json"), indent=2, ensure_ascii=False))
        return
    for line in lines(found, read):
        safe_echo(line)


@plan.command("nest", short_help="A plan's cut pieces laid on its sheets.")
@click.argument("file", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--json-out/--text", default=False, help="As JSON, for a script.")
@click.option(
    "--svg",
    "drawn",
    type=click.Path(dir_okay=False, path_type=Path),
    default=None,
    help="Also draw the sheets with their pieces to this file.",
)
def plan_nest(file: Path, json_out: bool, drawn: Path | None):
    """Lay the cut pieces of the plan in FILE on its sheets, outline against outline:
    each sheet with its pieces and where each lies from the sheet's front-left corner,
    the share of the sheet they cover, and the offcuts left. Pieces no sheet has room
    for are said, and this exits 0 whatever it lists. Nothing is cut."""
    read = _plan_in(file)
    nested = nesting.nest(read)
    if drawn is not None:
        drawn.write_text(svg(nested), encoding="utf-8")
    if json_out:
        click.echo(json.dumps(nested.model_dump(mode="json"), indent=2, ensure_ascii=False))
        return
    for line in nesting.lines(nested):
        safe_echo(line)


@plan.command("files", short_help="A toolpath for each of a plan's sheets and end mills.")
@click.argument("file", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option(
    "--out",
    type=click.Path(file_okay=False, path_type=Path),
    default=None,
    help="Write each toolpath into this folder, as NAME.gcode.",
)
@click.option(
    "--hold",
    type=click.Choice(["skin", "tabs", "drawn"]),
    default=None,
    help="What holds a piece cut round. Default: the plan's own.",
)
@click.option("--json-out/--text", default=False, help="As JSON, for a script.")
def plan_files(file: Path, out: Path | None, hold: str | None, json_out: bool):
    """Nest the plan in FILE and say the toolpath for each sheet and end mill: its
    pieces, how far it cuts, how long it takes, and the travel between its cuts as
    ordered and as laid. With --out each is written. A piece is held in its sheet as
    the plan's `lay.hold` says, or --hold: a skin left under it, tabs left round it, or
    as its part draws it. Nothing is sent to a router."""
    read = _plan_in(file)
    if hold is not None:
        read.lay.hold = hold
    found = sheet_files.files(read)
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
        for one in found.files:
            (out / f"{one.name}.gcode").write_text(sheet_files.text(one), encoding="utf-8")
    if json_out:
        click.echo(json.dumps(found.model_dump(mode="json"), indent=2, ensure_ascii=False))
        return
    for line in sheet_files.lines(found):
        safe_echo(line)
