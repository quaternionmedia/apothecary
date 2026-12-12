"""Server-related CLI commands: serve, dev."""

import os
import socket
import subprocess
import sys
from typing import Optional

import click
import uvicorn

from .. import state_folder
from ..projects.parts.skeleton import ROOT
from ..stays_local import require_loopback
from ..wiring.carlos import CARLOS_ENV, loopback_url
from ..wiring.carlos import SITE_ENV as CARLOS_SITE_ENV
from .utils import safe_echo

# The viewer answers on tau, 6283: a full turn, the circles and rotations every part
# here is built from. Each server of the estate sits on a mathematical constant of
# its own, so nobody has to remember which is which; governance/qm's ci/dashboard.py
# holds the table. Not 8000, which half the Python world uses: a default that common
# is a default that collides. `--port`, or $APOTHECARY_PORT, names another, the way
# to run a second checkout's server beside the first.
DEFAULT_PORT = 6283
PORT_ENV = "APOTHECARY_PORT"


def port_option(help: str = "Port to listen on"):
    """``--port``: $APOTHECARY_PORT when set, else DEFAULT_PORT. Every command that
    starts the viewer's server, or talks to a running one, takes the same one."""
    return click.option(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        envvar=PORT_ENV,
        show_envvar=True,
        show_default=True,
        help=help,
    )


def viewer_port() -> int:
    """The port a running server is looked for on: $APOTHECARY_PORT, else DEFAULT_PORT."""
    raw = os.environ.get(PORT_ENV, "")
    try:
        return int(raw) if raw else DEFAULT_PORT
    except ValueError:
        raise click.UsageError(f"${PORT_ENV} is {raw!r}, not a port number") from None


def free_port(host: str = "127.0.0.1") -> int:
    """A port nothing holds now, for a server of a run's own: the system picks it."""
    with socket.socket() as sock:
        sock.bind((host, 0))
        return sock.getsockname()[1]


def loopback_or_die(host: str) -> str:
    """Every server this CLI starts listens on this machine only; not a choice."""
    try:
        return require_loopback(host)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from None


def port_in_use(host: str, port: int) -> bool:
    """Whether something already listens on ``host:port``, asked as uvicorn binds: a
    port left in TIME_WAIT by a server that just stopped is free."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror:
        return False
    for family, kind, proto, _name, address in infos:
        with socket.socket(family, kind, proto) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(address)
            except OSError:
                return True
    return False


def port_free_or_die(host: str, port: int) -> None:
    """Refuse, before anything is printed or built, a port another server holds --
    `apothecary serve` and `photo view` both default to DEFAULT_PORT."""
    if port_in_use(host, port):
        raise click.ClickException(
            f"{host}:{port}: port in use (is apothecary serve running?) -- pass --port"
        )


def run_server(
    target: object,
    host: str,
    port: int,
    reload: bool = False,
    log_level: str = "info",
    factory: bool = False,
) -> None:
    """Run uvicorn on this machine only. `target` is an app, or an import string for
    reload; with ``factory``, the import string names a function that builds the app.

    An SSE response such as /firmware/devices/stream ends only when the browser
    leaves; without the shutdown timeout, Ctrl-C or a reload waits on it forever.
    """
    uvicorn.run(
        target,
        host=loopback_or_die(host),
        port=port,
        reload=reload,
        # What a reload watches: the package and the templates; nothing else in the
        # checkout is the server. The reloader's fallback without watchfiles honours
        # the folders alone, not an exclude.
        reload_dirs=[str(ROOT / "apothecary"), str(ROOT / "templates")] if reload else None,
        log_level=log_level,
        timeout_graceful_shutdown=3,
        factory=factory,
    )


def _simulated_keeps_its_own_state(asked: bool) -> None:
    """Refuse simulated machines on a person's own state folder. ``--simulated`` has a
    folder of its own and a banner that says what it is; the simulated serial engine
    named by hand has neither, so the jobs and readings of machines that do not exist
    would be kept among the real ones, on a page that looks like the real one."""
    engine = os.environ.get("APOTHECARY_SERIAL_ENGINE", "").strip().lower() == "simulated"
    if engine and not asked and not state_folder.named():
        raise click.ClickException(
            "APOTHECARY_SERIAL_ENGINE=simulated would keep simulated machines' jobs and "
            "readings in your own state folder, on a page that does not say they are "
            "simulated: run `apothecary serve --simulated`, or name a state folder of its own "
            "in APOTHECARY_STATE_DIR"
        )


SIMULATED_HELP = (
    "Serve with simulated machines: every loop of the page with nothing real. printer_1's mainboard "
    "is pinned to a simulated Ender, idle; a simulated ESP32 devkit says the hello of "
    "what is flashed to it; arduino-cli, cargo and espflash are scripted. It slices "
    "with your OrcaSlicer when one is installed (else Slice says how to install it) "
    "and prints to the simulated printer. A simulated console sweeps the theatre's "
    "lighting rig. No real serial port is opened. Its state is "
    "a folder of its own, .cache/simulated in the checkout (under $APOTHECARY_CACHE_DIR when "
    "set), never ~/.apothecary or your pins; it is kept between runs, and deleting it "
    "starts them afresh. Serve without --simulated for the real ones."
)


@click.command()
@click.option(
    "--host",
    default="127.0.0.1",
    show_default=True,
    help="Address to listen on: this machine only (127.0.0.1, localhost, ::1)",
)
@port_option()
@click.option(
    "--reload/--no-reload",
    default=False,
    help="Restart the server when a .py file under the folder it started in is saved; "
    "apothecary/static/ is served as it is, so a browser reload shows a change there "
    "without it.",
)
# `--viewer-path` and `--no-viewer` are accepted and ignored, hidden, for one
# release, so scripts that pass them keep working: no route serves a JSCAD
# viewer.
@click.option("--viewer-path", hidden=True, expose_value=False)
@click.option("--no-viewer", is_flag=True, hidden=True, expose_value=False)
@click.option(
    "--refresh-docs/--no-refresh-docs",
    default=False,
    help="Also regenerate docs/generated/ in the background (a headless browser run, "
    "a minute or two). Off by default: starting a server is not a test run.",
)
@click.option("--simulated", is_flag=True, help=SIMULATED_HELP)
@click.option(
    "--console-sacn",
    is_flag=True,
    help="Listen on UDP 5568 for a lighting console's sACN (E1.31) and show its levels on "
    "a site with a lighting rig. Receive only: the guard still lets nothing leave this machine.",
)
@click.option(
    "--console-osc",
    is_flag=True,
    help="Listen on UDP 8001 for an Eos console's OSC output and show its status (command line, "
    "active channels) beside the lighting. Set the console's OSC TX to this machine's address, "
    "UDP, port 8001. Receive only.",
)
@click.option(
    "--carlos",
    metavar="URL",
    help="Send the garage's wiring to carlos at URL (on this machine, e.g. "
    "http://127.0.0.1:4186), at the start and whenever it changes; carlos holds it and "
    f"draws it. ${CARLOS_SITE_ENV} names another site.",
)
def serve(
    host: str,
    port: int,
    reload: bool,
    refresh_docs: bool,
    simulated: bool,
    console_sacn: bool,
    console_osc: bool,
    carlos: Optional[str],
):
    """Run the viewer's server: the viewer at /viewer, the docs at /docs, the API at
    /openapi.json. It listens on this machine only (see apothecary/stays_local.py).

    With --simulated, every loop goes round with a simulated printer and devkit and
    scripted firmware tools, on a state folder of its own.

    \b
    Examples:
      apothecary serve --simulated           the first time: nothing real is touched
      apothecary serve --reload              while changing the package's Python
      apothecary serve --port 6284           a second checkout's server beside the first
      APOTHECARY_PORT=6284 apothecary serve  the same, for every command in that shell

    docs/dev-loop.md is the loop: change, see, test, commit, integrate."""
    host = loopback_or_die(host)
    port_free_or_die(host, port)
    _simulated_keeps_its_own_state(simulated)
    if console_sacn:
        os.environ["APOTHECARY_CONSOLE_SACN"] = "1"
    if console_osc:
        os.environ["APOTHECARY_CONSOLE_OSC"] = "1"
    if carlos:
        try:
            os.environ[CARLOS_ENV] = loopback_url(carlos)
        except ValueError as exc:
            raise click.BadParameter(str(exc), param_hint="--carlos") from None
    if refresh_docs:  # before the simulated machines' environment is this process's
        refresh_docs_in_background()
    target, factory = "apothecary.api:app", False
    if simulated:
        target, factory = "apothecary.simulated:create_app", True
        _start_simulated()
    _say_the_caution(simulated)
    _say_where(host, port, reload)
    run_server(target, host, port, reload=reload, factory=factory)


def _say_the_caution(simulated: bool) -> None:
    """The caution before the server's own lines: in full, in red, when the boards
    plugged into this machine can be driven; one line when the machines are simulated."""
    from .. import caution

    if simulated:
        safe_echo(caution.SIMULATED, fg="yellow")
        return
    safe_echo(caution.HEAD, fg="red", bold=True)
    for line in caution.LINES:
        safe_echo(f"  {line}", fg="red")


def _say_where(host: str, port: int, reload: bool) -> None:
    """Where the server answers, what is there, and where a newcomer starts."""
    url = f"http://{host}:{port}"
    click.echo(f"Starting server on {url} (this machine only)")
    click.echo(f"  Viewer:   {url}/viewer")
    click.echo(f"  Docs:     {url}/docs")
    click.echo(f"  API:      {url}/openapi.json")
    click.echo(f"  New here: {url}/walkthrough/00-getting-started.md")
    click.echo(f"  Dev loop: {url}/docs/dev-loop.md")
    if reload:
        click.echo("  Reload:   on -- a saved .py file restarts the server")
    else:
        click.echo("  Reload:   off -- serve --reload restarts it on each saved .py file")
    click.echo(f"Ctrl+C stops it. A second server beside it: --port, or ${PORT_ENV}.")


def _start_simulated() -> None:
    """The simulated machines' folder made or found, its environment this process's (and a
    reload's), and what it is said in a few lines."""
    from ..simulated import BOARD, DEVKIT, PRINTER, prepare, shown

    made = prepare()
    os.environ.update(made.env)
    slicer = (
        f"OrcaSlicer at {made.orcaslicer}"
        if made.orcaslicer
        else "no OrcaSlicer installed: Slice says how (apothecary slicer install)"
    )
    safe_echo("Simulated machines: nothing real is touched.", fg="cyan")
    click.echo(f"  State:    {shown(made.root)} (kept between runs; delete it to start afresh)")
    click.echo(f"  Printer:  {BOARD} pinned to a simulated Ender on {PRINTER}, idle")
    click.echo(f"  Devkit:   a simulated ESP32 on {DEVKIT}; arduino-cli, cargo, espflash scripted")
    click.echo(f"  Slicer:   {slicer}")
    click.echo("  Console:  a simulated console sweeps the theatre's lighting rig")
    click.echo("  The real ones: stop it, and run apothecary serve")


def refresh_docs_in_background() -> subprocess.Popen | None:
    """Regenerate docs/generated/ while the server runs, so /docs is current after a restart.

    `apothecary docs generate` runs the doc-workflow browser tests against a
    scripted server of its own, on a free port, and takes a minute or two; the
    pages it rewrites are served as they land, and the bar on every docs
    page says whether the run is still going or how it ended. Its output goes
    to docs/generated/refresh.log. A missing browser or a failing test is
    reported there and in the bar, never here.
    """
    from ..docs_site import GENERATED_ROOT, note_refresh

    GENERATED_ROOT.mkdir(parents=True, exist_ok=True)
    log = GENERATED_ROOT / "refresh.log"
    try:
        handle = log.open("w", encoding="utf-8")
        proc = subprocess.Popen(
            [
                sys.executable,
                "-c",
                "from apothecary.cli.main import main; main()",
                "docs",
                "generate",
            ],
            cwd=ROOT,
            stdout=handle,
            stderr=subprocess.STDOUT,
        )
    except OSError as exc:
        note_refresh(finished=None, ok=False, error=f"could not start docs generate: {exc}")
        safe_echo(f"  (docs refresh not started: {exc})", fg="yellow")
        return None
    safe_echo(f"  Docs refresh running in the background (log: {log.relative_to(ROOT)})")
    return proc
