"""Main CLI entry point that combines all command groups."""

import click

from .. import caution
from .airgap import airgap
from .bed import bed
from .cabinet import cabinet
from .census import census
from .circuit import circuit
from .docs import docs
from .evidence import evidence
from .family import family
from .firmware import firmware
from .kernels import kernel_reference
from .lighting import lighting
from .loop import loop
from .machine import machine
from .openscad import openscad
from .parts import parts
from .photo import photo
from .plan import plan
from .preflight import preflight
from .release import release
from .render import render_scene, render_scene_jscad, template_generate, validate
from .rig import rig
from .server import DEFAULT_PORT, serve
from .slicer import slicer
from .spaces import problems, solutions
from .system import check
from .testing import test
from .tuning import tuning
from .vision import vision
from .watch import watch

# Commands for working on this repository rather than with it: its tests, its CI
# run here, its generated docs and its own measures. Listed after the rest.
REPOSITORY_COMMANDS = frozenset(
    {"census", "docs", "kernel-reference", "preflight", "release", "templategenerate", "test"}
)

START = f"""\b
Start here:
  1. apothecary check              what is installed here, and what is missing
  2. apothecary openscad install   an OpenSCAD with Manifold: fast renders, and the
                                   parts OpenSCAD 2021.01 is too old to build
  3. apothecary serve --simulated  the viewer at http://127.0.0.1:{DEFAULT_PORT}/viewer,
                                   with a simulated printer and board
walkthrough/00-getting-started.md says each step, then the five loops.

\b
The dev loop, once it runs:
  apothecary serve --reload        a saved .py file restarts the server
  apothecary test changed          the loop, before each commit: the tests the change reaches
  apothecary test run              the ordinary command: the unit tests and the walkthrough
  apothecary test all              before a merge, once, on the stack's head merged onto main
  git pull && uv sync && git submodule update --init --recursive
                                   others' commits in, with their packages and pin
docs/dev-loop.md says each step, and how a change is integrated."""


class _Cli(click.Group):
    """A group whose help lists a person's commands first, then the repository's own."""

    def format_help(self, ctx: click.Context, formatter: click.HelpFormatter) -> None:
        """The help with the caution's head under its usage: the first thing it says."""
        self.format_usage(ctx, formatter)
        formatter.write_paragraph()
        formatter.write_text(caution.HELP)
        self.format_help_text(ctx, formatter)
        self.format_options(ctx, formatter)
        self.format_epilog(ctx, formatter)

    def format_commands(self, ctx: click.Context, formatter: click.HelpFormatter) -> None:
        listed = [
            (name, cmd)
            for name in self.list_commands(ctx)
            if (cmd := self.get_command(ctx, name)) is not None and not cmd.hidden
        ]
        for title, own in (("Commands", False), ("Working on Apothecary itself", True)):
            section = [(name, cmd) for name, cmd in listed if (name in REPOSITORY_COMMANDS) is own]
            if not section:
                continue
            limit = formatter.width - 6 - max(len(name) for name, _ in section)
            with formatter.section(title):
                formatter.write_dl([(name, cmd.get_short_help_str(limit)) for name, cmd in section])


@click.group(cls=_Cli, epilog=START)
def cli():
    """Apothecary: parts as OpenSCAD from Python, a viewer that zooms through them,
    and the boards, printers, slicer and pictures that make them real."""


# Register individual commands
cli.add_command(problems)
cli.add_command(solutions)
cli.add_command(check)
cli.add_command(render_scene)
cli.add_command(render_scene_jscad)
cli.add_command(template_generate)
cli.add_command(validate)
cli.add_command(serve)
cli.add_command(watch)

# Register command groups
cli.add_command(parts)
cli.add_command(plan)
cli.add_command(preflight)
cli.add_command(release)
cli.add_command(photo)
cli.add_command(vision)
cli.add_command(test)
cli.add_command(docs)
cli.add_command(census)
cli.add_command(kernel_reference)
cli.add_command(firmware)
cli.add_command(openscad)
cli.add_command(slicer)
cli.add_command(lighting)
cli.add_command(machine)
cli.add_command(airgap)
cli.add_command(loop)
cli.add_command(tuning)
cli.add_command(bed)
cli.add_command(cabinet)
cli.add_command(circuit)
cli.add_command(rig)
cli.add_command(evidence)
cli.add_command(family)


def main():  # pragma: no cover - entry point
    cli()


if __name__ == "__main__":  # pragma: no cover
    main()
