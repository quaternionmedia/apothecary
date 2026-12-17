import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

# Ensure repository root is on sys.path so `import apothecary` works
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


# Registered here rather than in tests/e2e/conftest.py. pytest loads a conftest for
# the paths named on the command line before it parses the arguments, so an option
# defined one directory further down than any named path does not exist yet when the
# parser meets it: the ordinary test command names `tests/` and `walkthrough`, and
# would refuse its own --start-server as "unrecognized arguments". Options live at
# the top; the fixtures that read them stay where they are used.
def pytest_addoption(parser):
    """Add custom pytest options for E2E tests."""
    parser.addoption(
        "--start-server",
        action="store_true",
        default=False,
        help="Automatically start the test server before E2E tests",
    )
    parser.addoption(
        "--server-port",
        action="store",
        default=None,
        help="Port for --start-server's server (default: a free one)",
    )
    parser.addoption(
        "--shard",
        action="store",
        default=None,
        metavar="K/N",
        help="Browser tests only: run the K-th of N shards, whole files balanced by "
        "tests/e2e/durations.json. CI runs the three shards on three runners.",
    )
    parser.addoption(
        "--record-durations",
        action="store_true",
        default=False,
        help="Browser tests only: write each test's time (setup, call and teardown) into "
        "tests/e2e/durations.json, which --shard balances by. A file run replaces its "
        "entries; the others are kept.",
    )
    parser.addoption(
        "--gpu",
        action="store_true",
        default=False,
        help="Browser tests only: the browser draws with this machine's GPU in place of "
        "its software renderer, which is most of a browser test's time. The quick local "
        "run: a GPU's pixels are its own, so no walkthrough picture is rewritten, and the "
        "run before a pull request is the software one, as CI's is.",
    )
    parser.addoption(
        "--step",
        action="store",
        type=int,
        default=None,
        metavar="N",
        help="A step-through browser test (tests/e2e/test_steps_*.py): run only its step N, "
        "on the running simulated server in the visible browser's tab named apothecary-walk, and leave "
        "it there.",
    )
    parser.addoption(
        "--steps",
        action="store_true",
        default=False,
        help="Browser tests only: also run the step-through tests (tests/e2e/test_steps_*.py) "
        "whole, each on a server of its own. Without it, or --step N, they skip: each walks "
        "a loop another browser test holds end to end. The steps workflow, at a version tag, passes it.",
    )
    parser.addoption(
        "--slow",
        action="store_true",
        default=False,
        help="Also run tests marked slow: full CGAL renders, accuracy benches. CI passes it.",
    )
    parser.addoption(
        "--whole-font",
        action="store_true",
        default=False,
        help="Also render a badge of every emoji of the font (tests marked whole_font): some "
        "minutes, by hand. No run passes it by itself.",
    )
    parser.addoption(
        "--generate-docs",
        action="store_true",
        default=False,
        help=(
            "Enable doc-workflow screenshot/video capture (tests marked 'docs'). "
            "Off by default so a normal test run never writes to docs/generated/. "
            "Driven by `apothecary docs generate`, not meant to be passed by hand "
            "to a full test run."
        ),
    )


# `slow` marks what --slow's help names: full CGAL renders, accuracy benches. A
# test that renders a primitive of its own with the real OpenSCAD -- a cube,
# turned or cut -- is not one of those and stays unmarked: it is as quick as
# the tests around it, and it is the default run's check that OpenSCAD takes
# what the renderer writes.
def pytest_collection_modifyitems(config, items):
    # `whole_font` marks a render of every emoji of the font: by hand, whatever --slow says.
    if not config.getoption("--whole-font"):
        by_hand = pytest.mark.skip(reason="the whole font: run with --whole-font")
        for item in items:
            if "whole_font" in item.keywords:
                item.add_marker(by_hand)
    if config.getoption("--slow"):
        return
    skip = pytest.mark.skip(reason="slow: run with --slow")
    for item in items:
        if "slow" in item.keywords and "whole_font" not in item.keywords:
            item.add_marker(skip)


# --- firmware toolchain fakes ---------------------------------------------------
#
# A stand-in `arduino-cli` executable that answers the JSON queries the seam
# makes and records every long-running invocation, so firmware tests never
# need (or touch) a real toolchain, ~/.arduino15, or a serial port. The script
# and the helpers that read its log live in firmware_helpers.py; the fixtures
# that wire it in are here.


from firmware_helpers import (  # noqa: E402
    _isolate_firmware_state,
    write_fake_arduino_cli,
    write_fake_cargo,
    write_fake_espflash,
)


@pytest.fixture(autouse=True)
def _no_background_renders(monkeypatch):
    """The app builds missing STLs in the background when it starts. A test that
    starts it (a TestClient used as a context manager, a live uvicorn) would
    render into the checkout from a worker thread that outlives the test and runs
    under the next test's environment. Off for every test; the one test of
    startup generation deletes the variable for itself. The browser suite's
    servers are started before any test and keep their own environment."""
    monkeypatch.setenv("APOTHECARY_SKIP_STL_GENERATION", "1")


@pytest.fixture(autouse=True)
def _the_default_port(monkeypatch):
    """A shell that exports APOTHECARY_PORT, to run a second server beside the first,
    moves no command a test runs: each test sees the default port, or names one."""
    monkeypatch.delenv("APOTHECARY_PORT", raising=False)


@pytest.fixture(autouse=True, scope="session")
def _cache_outside_the_checkout(tmp_path_factory):
    """Node renders go to a cache of the run's own, never the checkout's."""
    import os

    previous = os.environ.get("APOTHECARY_CACHE_DIR")
    os.environ["APOTHECARY_CACHE_DIR"] = str(tmp_path_factory.mktemp("cache"))
    yield
    if previous is None:
        os.environ.pop("APOTHECARY_CACHE_DIR", None)
    else:
        os.environ["APOTHECARY_CACHE_DIR"] = previous


_WRITES_TO_A_REPOSITORY = ("hash-object", "mktree", "commit-tree", "update-ref")


@pytest.fixture(autouse=True)
def _variants_are_never_saved_into_this_checkout(monkeypatch):
    """A saved variant is a ref in the part's repository (projects/parts/saved.py).
    A test saves into a repository of its own; git writing anything into this
    checkout's is refused before it runs."""
    from apothecary.projects.parts import saved

    real = saved._run

    def guarded(repo, args, input=None):
        if (
            args
            and args[0] in _WRITES_TO_A_REPOSITORY
            and Path(repo).resolve().is_relative_to(ROOT)
        ):
            raise AssertionError(
                f"a test ran git {args[0]} in this checkout; save into a repository of its own"
            )
        return real(repo, args, input)

    monkeypatch.setattr(saved, "_run", guarded)


@pytest.fixture(autouse=True, scope="session")
def _no_variant_refs_appear_in_this_checkout():
    """However a test got there, the run ends with this checkout's variant refs as it began."""
    import subprocess

    def refs() -> str:
        done = subprocess.run(
            ["git", "for-each-ref", "--format=%(refname) %(objectname)", "refs/apothecary/"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        return done.stdout

    before = refs()
    yield
    assert refs() == before, "a test made a ref under refs/apothecary/ in this checkout"


@pytest.fixture(autouse=True)
def _scripted_boards_answer_at_once(monkeypatch):
    """Every board in the unit suite is scripted and answers at once; waiting out
    a real board's silences (1.5 s settles, 5 s timeouts) would add a minute to the
    run."""
    from apothecary.firmware import gcode

    monkeypatch.setattr(gcode.GcodeLink, "time_scale", 0.02)


# The guard on the process and the TestClient that says it is this machine are
# the repository's root conftest.py, so the walkthrough's doctests get them too.


@pytest.fixture
def fake_arduino_cli(tmp_path, monkeypatch):
    """Point the firmware seam at a scripted arduino-cli; yields the script path."""
    script = write_fake_arduino_cli(tmp_path / "arduino-cli")
    monkeypatch.setenv("ARDUINO_CLI", str(script))
    monkeypatch.setenv("APOTHECARY_TOOLS_DIR", str(tmp_path / "tools"))
    monkeypatch.setenv("PATH", str(tmp_path / "empty-bin"))
    # A person's own cargo or espflash, named in their environment, is not the test's.
    monkeypatch.setenv("CARGO", "none")
    monkeypatch.setenv("ESPFLASH", "none")
    from apothecary.firmware import toolchains

    # A host with the esp32 core installed has a bundled esptool under
    # ~/.arduino15; tests must not see it.
    monkeypatch.setattr(toolchains.Esptool, "detect", staticmethod(lambda: None))
    toolchains.reset_toolchains()
    _isolate_firmware_state(monkeypatch, tmp_path)
    yield script
    from apothecary.firmware import devices as _devices

    _devices.get_streams().stop_all()
    toolchains.reset_toolchains()


@pytest.fixture
def no_arduino_cli(tmp_path, monkeypatch):
    """The other environment: nothing installed anywhere."""
    monkeypatch.delenv("ARDUINO_CLI", raising=False)
    monkeypatch.setenv("APOTHECARY_TOOLS_DIR", str(tmp_path / "tools"))
    monkeypatch.setenv("PATH", str(tmp_path / "empty-bin"))
    monkeypatch.setenv("CARGO", "none")
    monkeypatch.setenv("ESPFLASH", "none")
    from apothecary.firmware import toolchains

    monkeypatch.setattr(toolchains.Esptool, "detect", staticmethod(lambda: None))
    toolchains.reset_toolchains()
    _isolate_firmware_state(monkeypatch, tmp_path)
    yield
    toolchains.reset_toolchains()


@pytest.fixture
def fake_rust(fake_arduino_cli, tmp_path, monkeypatch):
    """The scripted cargo and espflash beside the scripted arduino-cli, one simulated
    bench (its flashes in fake-boards.json there); yields (cargo, espflash).

    Installed, the Rust module finds ports and listens itself, through the serial
    engine: the simulated one, whose only port is a pretend devkit on
    /dev/ttyFAKE2, so no test lists or opens a real port."""
    cargo = write_fake_cargo(tmp_path / "cargo")
    espflash = write_fake_espflash(tmp_path / "espflash")
    monkeypatch.setenv("CARGO", str(cargo))
    monkeypatch.setenv("ESPFLASH", str(espflash))
    monkeypatch.setenv("APOTHECARY_SERIAL_ENGINE", "simulated")
    monkeypatch.setenv("APOTHECARY_SIMULATED_DEVKIT", "/dev/ttyFAKE2")
    yield cargo, espflash


@pytest.fixture
def fresh_task_runner(monkeypatch):
    from apothecary.firmware import tasks

    runner = tasks.TaskRunner()
    monkeypatch.setattr(tasks, "_RUNNER", runner)
    return runner


@pytest.fixture
def served():
    """The application on a port of its own, its startup's work left out."""
    import socket
    import threading
    import time

    import httpx
    import uvicorn

    from apothecary.api import app

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, lifespan="off", log_level="warning")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            httpx.get(f"{url}/family/identity", timeout=1.0).raise_for_status()
            break
        except httpx.HTTPError:
            time.sleep(0.1)
    yield url
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture
def family_bench(fake_arduino_cli, monkeypatch):
    """The simulated server's bench under the family's hub: the Ender and the router simulated and
    pinned, the devkit scripted; yields the machines' links."""
    from apothecary.family import hub
    from apothecary.firmware import devices, gcode, tasks
    from apothecary.simulated import BOARD, CONTROLLER, PRINTER, ROUTER, SITE

    monkeypatch.setenv("APOTHECARY_SERIAL_ENGINE", "simulated")
    monkeypatch.setenv("APOTHECARY_SIMULATED_ROUTER", ROUTER)
    monkeypatch.setenv("APOTHECARY_SIMULATED_SPEED", "0")
    monkeypatch.setenv("FAKE_DEVKIT", "1")
    monkeypatch.setenv("FAKE_ROUTER", "1")
    links = gcode.PrinterLinks()
    monkeypatch.setattr(gcode, "_LINKS", links)
    monkeypatch.setattr(tasks, "_RUNNER", tasks.TaskRunner())
    hub.close()
    for port, path in ((PRINTER, BOARD), (ROUTER, CONTROLLER)):
        devices.identify_printer(port)
        # Pinned as a Pin pins and the simulated server does: by the board's own identity.
        devices.get_state().set_binding(SITE, path, devices.stable_identity(port))
    yield links
    links.stop_all()
    hub.close()


# --- the slicer's fake -----------------------------------------------------------
#
# A scripted OrcaSlicer (tests/slicer_helpers.py) with its profiles beside it, named
# by APOTHECARY_ORCASLICER, and the tools and state folders the test's own: no
# test runs a person's OrcaSlicer or slices into ~/.apothecary.


@pytest.fixture
def fake_orcaslicer(tmp_path, monkeypatch):
    """Point the slicer at the scripted OrcaSlicer; yields the program's path."""
    from slicer_helpers import write_fake_orcaslicer

    program = write_fake_orcaslicer(tmp_path / "orca")
    monkeypatch.setenv("APOTHECARY_ORCASLICER", str(program))
    monkeypatch.setenv("APOTHECARY_TOOLS_DIR", str(tmp_path / "tools"))
    monkeypatch.delenv("APOTHECARY_SLICER", raising=False)
    monkeypatch.delenv("FAKE_ORCA", raising=False)
    _isolate_firmware_state(monkeypatch, tmp_path)
    from apothecary.slicer import api as slicer_api
    from apothecary.slicer import modules

    monkeypatch.setattr(slicer_api, "_RUNNER", None)
    modules.reset_modules()
    yield program
    modules.reset_modules()


# --- the views world -------------------------------------------------------------
#
# The stated picture (tests/views_helpers.py) in a picture root of the test's own,
# a state folder of its own, and fresh view, finder and site stores: what the views,
# made-part and camera-part tests pin and make in.


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A picture root with the stated picture, a state folder, and a fresh view store."""
    import json

    from views_helpers import HIGH, SHAPES, WIDE, forget_cameras, png

    from apothecary import sites
    from apothecary.firmware import devices
    from apothecary.vision import cache as cache_module
    from apothecary.vision import views as views_module

    root = tmp_path / "pictures"
    root.mkdir()
    monkeypatch.setenv("APOTHECARY_PICTURE_ROOT", str(root))
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    (root / "bench_top.png").write_bytes(png())
    (root / "bench_top.shapes.json").write_text(
        json.dumps(
            {"name": "bench_top", "pixel_width": WIDE, "pixel_height": HIGH, "shapes": SHAPES}
        ),
        encoding="utf-8",
    )
    (root / "drawn.png").write_bytes(png(shapes="ret"))
    monkeypatch.setattr(devices, "_STATE", None)  # the boards pinned in this state folder
    monkeypatch.setattr(views_module, "_store", views_module.Views())
    monkeypatch.setattr(cache_module, "_cache", cache_module.FinderCache())
    for name in sites.store.names():
        sites.store.reset(name)
    yield root
    forget_cameras()


# --- a real OpenSCAD that lists parameters --------------------------------------------
#
# A snapshot lists a SCAD's parameters (--export-format=param); 2021.01 cannot. Found
# once, the first time a test asks, among the OpenSCADs a render would use.


@pytest.fixture(scope="session")
def listing_openscad():
    """The OpenSCAD on this machine that lists a SCAD's parameters; a test that asks for
    it skips where there is none."""
    from apothecary.projects.parts import stl_renderer
    from apothecary.projects.parts.customizer import lists_parameters

    found = next((p for p in stl_renderer._openscad_candidates() if lists_parameters(p)), None)
    if found is None:
        pytest.skip("no OpenSCAD here lists parameters (`apothecary openscad install`)")
    return found


@pytest.fixture
def carlos_routes():
    """What a stand-in carlos answers to a GET, by path; a test module that reads
    from carlos overrides it."""
    return {}


@pytest.fixture
def a_carlos(carlos_routes):
    """A stand-in for carlos on loopback: its routes, what it was sent as
    (path, body), and what it answers a POST, which a test may change."""
    heard = []
    answer = {"status": 200, "body": {"ok": True}}

    class Carlos(BaseHTTPRequestHandler):
        def _answer(self, status, body):
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def do_GET(self):
            found = carlos_routes.get(self.path)
            self._answer(200 if found else 404, found or {"detail": "Not Found"})

        def do_POST(self):
            length = int(self.headers["Content-Length"])
            heard.append((self.path, json.loads(self.rfile.read(length))))
            self._answer(answer["status"], answer["body"])

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Carlos)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", heard, answer
    server.shutdown()
    server.server_close()
