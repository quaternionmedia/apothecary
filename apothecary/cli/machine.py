"""Switch a machine between what a person changes on it by hand, from the command line.

Each command asks a running server, as the page does (``apothecary/switching.py``, its
routes in ``apothecary/routes/switching.py``): what a machine is fitted with is stood in
the server's site, so a switch made anywhere else would not be read until it started
again. A switch records what was done at the machine. Nothing is sent to a board.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional, Tuple

import click

from .server import DEFAULT_PORT, PORT_ENV, viewer_port


def _call(base: str, method: str, path: str, body: Optional[dict] = None) -> dict:
    """One request to this machine's server, with no proxy in the way; its JSON."""
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        base + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"} if data is not None else {},
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=30) as response:  # noqa: S310 - this machine's own
            return json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        try:
            detail = json.loads(exc.read().decode("utf-8")).get("detail")
        except ValueError:
            detail = None
        raise click.ClickException(f"{detail or exc.reason} ({exc.code})") from None
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise click.ClickException(
            f"no server at {base} ({getattr(exc, 'reason', exc)}); start one with "
            "`apothecary serve`"
        ) from None


def _where(site: str, machine: str) -> str:
    quote = urllib.parse.quote
    return f"/sites/{quote(site, safe='')}/nodes/{quote(machine, safe='')}"


def _common(command):
    command = click.option(
        "--url",
        default=lambda: f"http://127.0.0.1:{viewer_port()}",
        help=f"The running server.  [default: http://127.0.0.1:{DEFAULT_PORT}, or the port "
        f"${PORT_ENV} names]",
    )(command)
    return click.option(
        "--site", default="garage", show_default=True, help="The site the machine stands in."
    )(command)


def _show(said: dict) -> None:
    click.secho(f"{said['name']} ({said['part']}) in {said['site']}", bold=True)
    if said.get("busy"):
        click.secho(f"  not switched now: {said['busy']}", fg="yellow")
    for thing in said["things"]:
        click.echo(f"  {thing['id']}: {thing['name']}, now {thing['now']}")
        for option in thing["options"]:
            mark = "*" if option["now"] else " "
            words = f"  ({option['words']})" if option.get("words") else ""
            click.echo(f"    {mark} {option['id']}: {option['label']}{words}")
        gap = (thing.get("controller") or {}).get("gap")
        if gap:
            click.secho(f"    ! {gap}", fg="yellow")
    if said.get("setups"):
        click.echo("  setups:")
        for setup in said["setups"]:
            mark = "*" if setup["now"] else " "
            source = "the part's" if setup["from"] == "part" else "kept here"
            click.echo(f"    {mark} {setup['id']}: {setup['name']} ({source}): {setup['words']}")


def _changed(said: dict) -> None:
    lines = said.get("switched") or []
    lines = [lines] if isinstance(lines, dict) else lines
    if not lines:
        click.echo("nothing changed: the machine was so already")
    for line in lines:
        click.secho(f"{line['name']}: {line['was']} -> {line['now']}", fg="green")
    settle = said.get("settle") or []
    for act in [settle] if isinstance(settle, str) else settle:
        click.secho(
            f"its controller is set for this by an act of its own, {act}: arm its control and "
            "press it in its Machine. Nothing was sent to the board.",
            fg="yellow",
        )


@click.group("machine")
def machine() -> None:
    """A machine switched between what is changed on it by hand: its bit or nozzle, an
    axis fitted or not, a filament, a plate, and setups of several at once."""


@machine.command("show")
@click.argument("name")
@_common
@click.option("--json", "as_json", is_flag=True, help="The server's answer as JSON.")
def show(name: str, site: str, url: str, as_json: bool) -> None:
    """What NAME switches: each thing, what it is now (*) and its options, and its setups."""
    said = _call(url.rstrip("/"), "GET", _where(site, name) + "/switches")
    click.echo(json.dumps(said, indent=2)) if as_json else _show(said)


@machine.command("switch")
@click.argument("name")
@click.argument("thing")
@click.argument("option")
@_common
def switch(name: str, thing: str, option: str, site: str, url: str) -> None:
    """Switch THING of NAME to OPTION, one of the ids `machine show` lists.

    \b
      apothecary machine switch cnc_router rotary on
      apothecary machine switch printer_1 nozzle rack:point-six
    """
    body = {"thing": thing, "option": option}
    _changed(_call(url.rstrip("/"), "POST", _where(site, name) + "/switch", body))


@machine.command("setup")
@click.argument("name")
@click.argument("setup")
@_common
def setup(name: str, setup: str, site: str, url: str) -> None:
    """Switch NAME to SETUP, every thing it sets or none.

    \b
      apothecary machine setup cnc_router rotary
    """
    _changed(_call(url.rstrip("/"), "POST", _where(site, name) + "/setup", {"setup": setup}))


@machine.command("keep-setup")
@click.argument("name")
@click.argument("setup_id")
@click.argument("words")
@click.option(
    "--only", multiple=True, help="A thing the setup sets; repeat. Every thing otherwise."
)
@_common
def keep_setup(
    name: str, setup_id: str, words: str, only: Tuple[str, ...], site: str, url: str
) -> None:
    """Keep NAME as it is now as a setup of this site's, SETUP_ID, named WORDS.

    \b
      apothecary machine keep-setup cnc_router rotary-3mm "Rotary, 3 mm bit" --only rotary --only tool
    """
    body = {"name": words, "only": list(only) or None}
    path = _where(site, name) + f"/setups/{urllib.parse.quote(setup_id, safe='')}"
    said = _call(url.rstrip("/"), "PUT", path, body)
    kept = next(s for s in said["setups"] if s["id"] == setup_id)
    click.secho(f"{kept['name']} kept: {kept['words']}", fg="green")


@machine.command("forget-setup")
@click.argument("name")
@click.argument("setup_id")
@_common
def forget_setup(name: str, setup_id: str, site: str, url: str) -> None:
    """Let go of a setup this site keeps for NAME."""
    path = _where(site, name) + f"/setups/{urllib.parse.quote(setup_id, safe='')}"
    _call(url.rstrip("/"), "DELETE", path)
    click.echo(f"{setup_id} let go")
