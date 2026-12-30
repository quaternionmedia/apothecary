"""``apothecary flight``: a section's ordinates, and what a wing or a frame comes to."""

from __future__ import annotations

import click

from ..airgap_metrics import format_value
from ..projects import airfoils
from ..projects.flight_metrics import PARTS, metrics_of, render_markdown
from ..projects.parts.base import address
from .utils import parse_param_overrides, part_or_die


@click.group()
def flight():
    """Wings and frames that fly: a NACA section's ordinates, a part's figures.

    docs/flight.md says what the parts are and where the numbers come from.
    """


@flight.command("section")
@click.argument("digits")
@click.option(
    "--points",
    type=click.IntRange(4, 500),
    default=48,
    show_default=True,
    help="Along each surface, closer together at both edges.",
)
@click.option("--closed", is_flag=True, help="Bring the trailing edge to a point.")
@click.option("--chord", type=click.FloatRange(min=0, min_open=True), default=1.0, show_default=True)
def section_cmd(digits: str, points: int, closed: bool, chord: float):
    """The ordinates of a NACA four-digit section, such as 2412.

    A name, then x and y a line: over the top from the trailing edge to the leading edge and
    back underneath, the order airfoil programs read (the Selig layout).
    """
    try:
        m, p, t = airfoils.digits(digits)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from None
    corners = airfoils.outline(m, p, t, points, closed)
    if closed:
        corners.append(corners[0])  # the file ends where it began
    click.echo(airfoils.designation(m, p, t))
    for x, y in corners:
        click.echo(f"{x * chord:10.6f} {y * chord:10.6f}")


@flight.command("metrics")
@click.argument("spec", metavar="PART[@PRESET]")
@click.option(
    "--param",
    "-p",
    "param_pairs",
    multiple=True,
    metavar="NAME=VALUE",
    help="A parameter over the preset's. Repeatable.",
)
@click.option(
    "--format", "fmt", type=click.Choice(["text", "json", "md"]), default="text", show_default=True
)
def metrics_cmd(spec: str, param_pairs, fmt: str):
    """What airfoil_wing or multirotor_frame comes to at its parameters: areas, lengths, the
    largest propeller, where a tube is drilled."""
    name, preset, interface = address(spec)
    if name not in PARTS or interface:
        raise click.ClickException(f"{spec} is none of {', '.join(PARTS)}, each with or without a @PRESET")
    part = part_or_die(name)
    try:
        params = part.preset(preset) if preset else {}
    except KeyError as exc:
        raise click.ClickException(str(exc.args[0])) from None
    # A pair over a preset is judged with it, not against the defaults alone.
    given = dict(pair.split("=", 1) if "=" in pair else (pair, None) for pair in param_pairs)
    if None in given.values():
        raise click.ClickException("--param expects name=value")
    pairs = [f"{k}={v}" for k, v in {**params, **given}.items()]
    doc = metrics_of(name, parse_param_overrides(part, pairs))
    if fmt == "json":
        click.echo(doc.model_dump_json(by_alias=True, indent=2))
    elif fmt == "md":
        click.echo(render_markdown(doc).rstrip())
    else:
        for group in doc.groups:
            click.echo(group.title)
            for m in group.metrics:
                note = f"  ({m.note})" if m.note else ""
                click.echo(f"  {m.label}: {format_value(m)}{note}")
