"""``apothecary circuit``: a board's circuit, the readings taken on it, and what is wrong.

``circuit`` lists the parts with a circuit kept beside them and the boards readings are
filed under. ``circuit show PART`` is the board: its connectors pin by pin, its nets,
components and test points, each with where the fact came from, and its checks and
failure modes. ``circuit read`` files one reading of a check under a board's name, a
number or an outcome's name, and says what it changed. ``circuit undo`` marks one
undone. ``circuit diagnose`` says which failure modes remain, which are ruled out
and by what, and the check to take next. ``circuit export`` writes the circuit, its
readings and the diagnosis as one graph document, the seam codecarto reads
(``apothecary/circuits/seam.py``).

A board is a name a person gives the board on their bench; its readings are filed under
it in the state folder. Its part is named once, with ``--part``, and kept with them.
Nothing here opens a port or touches a machine.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import click

from ..circuits import diagnosis as dx
from ..circuits import readings as rd
from ..circuits import record, seam
from ..circuits.models import Circuit

POWER = {"off": "power off", "on": "power on", "cabled": "a cable plugged in"}


def _or_die(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except (record.Refused, rd.Refused) as exc:
        raise click.ClickException(str(exc)) from exc


def _circuit(board: str, part: Optional[str]) -> Circuit:
    """The circuit ``board``'s readings are read against: the part named, else the one
    its readings were filed with, else the only part that has a circuit."""
    held = _or_die(rd.filed, board)
    if part is None and held is not None:
        part = held.part
    if part is None:
        have = record.parts()
        if len(have) != 1:
            names = ", ".join(have) or "no part has a circuit"
            raise click.ClickException(
                f"{board} has no readings yet: name its part with --part ({names})"
            )
        part = have[0]
    return _or_die(record.of, part)


def _said(found: dx.Diagnosis, circuit: Circuit) -> None:
    for line in found.words:
        click.echo(line)
    if found.next is not None:
        check = circuit.check(found.next.check)
        for outcome in check.outcomes:
            out = found.next.would.get(outcome.name)
            rules = f"rules out {', '.join(out)}" if out else "rules out nothing"
            click.echo(f"  {outcome.name}: {outcome.words}; {rules}")
    for held in found.held:
        click.echo(f"held: {held.words}")


@click.group(invoke_without_command=True)
@click.pass_context
def circuit(ctx):
    """A board's circuit, the readings taken on it, and what they say is wrong:
    show, read, undo, diagnose, export."""
    if ctx.invoked_subcommand is not None:
        return
    for name in record.parts():
        found = _or_die(record.of, name)
        click.echo(
            f"{name}: {found.board.name}, {len(found.checks)} checks, "
            f"{len(found.modes)} failure modes"
        )
    for board in rd.subjects():
        held = _or_die(rd.filed, board)
        n = len(rd.current(held.readings))
        click.echo(f"board {board}: {held.part}, {n} reading{'' if n == 1 else 's'}")


@circuit.command("show")
@click.argument("part")
def show(part: str):
    """A part's board: pins, nets, components, test points, checks and failure modes,
    each fact with where it came from."""
    found = _or_die(record.of, part)
    board = found.board
    size = f", {board.wide:g} by {board.deep:g} mm" if board.wide and board.deep else ""
    click.echo(f"{part}: {board.name}{size} ({board.source.words()})")
    if found.about:
        click.echo(found.about)
    click.echo("nets:")
    for net in found.nets:
        volts = f"{net.volts:g} V" if net.volts is not None else "no voltage named"
        click.echo(f"  {net.name}: {volts}, {net.side} side ({net.source.words()})")
    for socket in found.connectors:
        first = f", pin 1 {socket.first}" if socket.first else ""
        click.echo(f"{socket.name}{first} ({socket.source.words()}):")
        for pin in socket.pins:
            click.echo(
                f"  {pin.number} {pin.name}: {pin.net or 'no net named'} ({pin.source.words()})"
            )
    click.echo("components:")
    for part_ in found.components:
        marking = f", marked {part_.marking}" if part_.marking else ""
        nets = f", across {', '.join(part_.nets)}" if part_.nets else ""
        click.echo(f"  {part_.name}: {part_.what}{marking}{nets} ({part_.source.words()})")
    click.echo("test points:")
    for point in found.points:
        click.echo(f"  {point.name}: {point.net or 'no net named'} ({point.source.words()})")
    click.echo("checks:")
    for check in found.checks:
        at = f" between {' and '.join(check.between)}" if len(check.between) == 2 else ""
        at = f" at {check.between[0]}" if len(check.between) == 1 else at
        click.echo(f"  {check.name}: {check.kind}{at}, {POWER[check.power]}. {check.words}")
        for outcome in check.outcomes:
            click.echo(f"    {outcome.name}: {outcome.words}")
    click.echo("failure modes:")
    for mode in found.modes:
        click.echo(f"  {mode.name}: {mode.title}. {mode.words} Fix: {mode.fix}")


@circuit.command("read")
@click.argument("board")
@click.argument("check")
@click.argument("value")
@click.option("--part", default=None, help="The part whose circuit the board is: once.")
@click.option("--note", default="", help="A word kept with the reading.")
def read(board: str, check: str, value: str, part: Optional[str], note: str):
    """File one reading: a number in the check's unit, or the name of an outcome."""
    found = _circuit(board, part)
    before = dx.diagnose(found, _or_die(rd.taken, board))
    reading = _or_die(rd.take, found, board, check, value, note)
    after = dx.diagnose(found, rd.taken(board))
    click.echo(f"{reading.id} {reading.said(found.check(check))}")
    for one in after.ruled:
        if one.mode in before.remain:
            click.echo(one.words)
    for place in after.confirmed:
        if place not in before.confirmed:
            click.echo(f"confirmed: {place} is as the record has it")
    _said(after, found)


@circuit.command("undo")
@click.argument("board")
@click.argument("reading")
def undo(board: str, reading: str):
    """Mark one reading undone: it is kept, and counts for nothing."""
    found = _or_die(rd.undo, board, reading)
    click.echo(f"{found.id} undone: {found.check} {found.outcome}")


@circuit.command("diagnose")
@click.argument("board")
@click.option("--part", default=None, help="The part whose circuit the board is.")
def diagnose(board: str, part: Optional[str]):
    """Which failure modes remain, which are ruled out and by what, and the check to
    take next."""
    found = _circuit(board, part)
    taken = _or_die(rd.taken, board)
    result = dx.diagnose(found, taken)
    for reading in rd.current(taken).values():
        if found.check(reading.check) is not None:
            click.echo(f"read {reading.id} {reading.said(found.check(reading.check))}")
    for one in result.ruled:
        click.echo(one.words)
    for name in result.remain:
        mode = found.mode(name)
        click.echo(f"remains: {mode.title} ({name})")
    for place in result.confirmed:
        click.echo(f"confirmed: {place}")
    _said(result, found)


@circuit.command("export")
@click.argument("board")
@click.option("--part", default=None, help="The part whose circuit the board is.")
@click.option(
    "--out",
    type=click.Path(dir_okay=False, path_type=Path),
    default=None,
    help="Write the document here; without it, to standard output.",
)
def export(board: str, part: Optional[str], out: Optional[Path]):
    """Write the circuit, its readings and the diagnosis as one graph document: the
    seam codecarto reads."""
    found = _circuit(board, part)
    document = seam.export(found, _or_die(rd.taken, board), subject=board)
    text = json.dumps(document, indent=2, ensure_ascii=False) + "\n"
    if out is None:
        click.echo(text, nl=False)
        return
    out.write_text(text, encoding="utf-8")
    click.echo(
        f"{out}: {len(document['nodes'])} nodes, {len(document['relations'])} relations, "
        f"schema {document['schema']}"
    )
