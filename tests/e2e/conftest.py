"""Playwright fixtures: the servers the browser tests run against, and the doc recorders.

pytest tests/e2e --start-server          # a scripted server for the session
pytest tests/e2e --base-url URL          # a server you started yourself
"""

import json
import math
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import Error as PlaywrightError

# tests/ itself, for helpers shared with the unit tests (firmware_helpers, views_helpers).
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import doc_capture  # noqa: E402
import garage  # noqa: E402
from browsers import launch, launched  # noqa: E402
from doc_capture import GENERATED_DOCS_ROOT, DocRecorder, Walkthrough  # noqa: E402
from firmware_helpers import write_fake_arduino_cli  # noqa: E402
from parts_built import described  # noqa: E402
from ports import refuse_a_held_port  # noqa: E402
from shards import shard_of  # noqa: E402
from views_helpers import HIGH, SHAPES, WIDE  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]

# The app under uvicorn, with the simulated boards answering at once, as the unit
# suite's do (tests/conftest.py): a real board's silences -- 1.5 s after every link
# opens, 0.6 s after a reset -- would otherwise cost each browser test that opens one.
# Its builds go to a folder of its own (argv[2]): a scripted build is not the
# checkout's, and a real flash record must never be compared with one. It ends with
# the run that started it, however the run ends: a phase's watchdog (ended_after)
# exits with no teardown, and a server would outlive it, listening. On Linux the
# kernel ends it, asked as the server's first act (prctl's PR_SET_PDEATHSIG, inside
# the child, where no thread of the run can deadlock it).
SERVE = """
import sys
if sys.platform == "linux":
    import ctypes, signal
    ctypes.CDLL(None).prctl(1, signal.SIGTERM)
import uvicorn
from pathlib import Path
from apothecary.firmware import bindings, service
from apothecary.firmware.gcode import GcodeLink
GcodeLink.time_scale = 0.02
service.BUILD_ROOT = bindings.BUILD_ROOT = Path(sys.argv[2])
uvicorn.run("apothecary.api:app", host="127.0.0.1", port=int(sys.argv[1]),
            timeout_graceful_shutdown=1)  # let go of idle keep-alive connections quickly
"""


DURATIONS = Path(__file__).with_name("durations.json")


def _keep_this_shard(config, items) -> None:
    spec = config.getoption("--shard")
    if not spec:
        return
    if config.getoption("--record-durations"):
        # A shard that ends writes the times the next one to start would be cut by: the
        # two then disagree on which files are whose, and some run in neither.
        raise pytest.UsageError(
            "--record-durations with --shard: the shards are cut by the file this writes; "
            "record in one run of the whole browser suite"
        )
    k, n = (int(part) for part in spec.split("/"))
    if not 1 <= k <= n:
        raise pytest.UsageError(f"--shard {spec}: K must be between 1 and N")
    known = json.loads(DURATIONS.read_text()) if DURATIONS.exists() else {}
    average = sum(known.values()) / len(known) if known else 1.0
    files: dict = {}
    for item in items:
        path = item.nodeid.split("::", 1)[0]
        weight = 0.0 if item.get_closest_marker("skip") else known.get(item.nodeid, average)
        files[path] = files.get(path, 0.0) + weight
    placed = shard_of(files, n)
    keep = [item for item in items if placed[item.nodeid.split("::", 1)[0]] == k - 1]
    config.hook.pytest_deselected(items=[item for item in items if item not in keep])
    items[:] = keep


# Each browser test's time this run, for --record-durations: its setup, call and
# teardown. Under xdist the reports come back to the controller, which writes the file.
_timed: dict = {}

# What the session spends once for every test, in whichever test's setup first asks for
# a server: every part's STL built (every_stl_built), minutes where SCAD changed or a
# checkout has none yet. Not that test's own time: the shards are cut by these times, and
# a minute and a half charged to one file's first test once put it in a shard of its own.
ONCE = "once for the session"
_once = {"seconds": 0.0}


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if call.when == "setup" and _once["seconds"]:
        report.user_properties.append((ONCE, _once["seconds"]))
        _once["seconds"] = 0.0


def pytest_runtest_logreport(report):
    if report.nodeid.startswith("tests/e2e/"):
        once = sum(seconds for name, seconds in report.user_properties if name == ONCE)
        _timed[report.nodeid] = _timed.get(report.nodeid, 0.0) + report.duration - once


def pytest_sessionfinish(session):
    config = session.config
    if not config.getoption("--record-durations") or hasattr(config, "workerinput"):
        return
    if not _timed:
        return
    ran = {nodeid.split("::", 1)[0] for nodeid in _timed}
    known = json.loads(DURATIONS.read_text()) if DURATIONS.exists() else {}
    kept = {k: v for k, v in known.items() if k.split("::", 1)[0] not in ran}
    kept.update({k: round(v, 2) for k, v in _timed.items()})
    DURATIONS.write_text(json.dumps(dict(sorted(kept.items())), indent=1) + "\n")


def _is_step_through(item) -> bool:
    return item.path.name.startswith("test_steps_")


def recorded_caps(items, known: dict) -> dict:
    """In CI, each browser test's own cap: twice the time this suite records for it
    (setup, call and teardown), over its call alone, so a hung wait fails that test
    and its traceback names it. A test with no record, or a cap of its own, has none
    from here; the job's cap bounds the rest."""
    return {
        item.nodeid: math.ceil(2 * known[item.nodeid])
        for item in items
        if item.nodeid in known and not item.get_closest_marker("timeout")
    }


def pytest_collection_modifyitems(config, items):
    """Tests marked docs run only with --generate-docs, the step-through tests only
    with --steps or --step N; then this shard's files are kept, what skips weighing
    nothing; in CI, each recorded test has its own cap."""
    doc_capture.GPU_RUN = config.getoption("--gpu")
    if not config.getoption("--generate-docs"):
        skip = pytest.mark.skip(reason="doc capture: runs with --generate-docs (`apothecary docs`)")
        for item in items:
            if item.get_closest_marker("docs"):
                item.add_marker(skip)
    if not config.getoption("--steps") and config.getoption("--step") is None:
        later = pytest.mark.skip(
            reason="a step-through test: runs with --steps, or one step with --step N"
        )
        for item in items:
            if _is_step_through(item):
                item.add_marker(later)
    _keep_this_shard(config, items)
    if os.environ.get("CI"):
        known = json.loads(DURATIONS.read_text()) if DURATIONS.exists() else {}
        caps = recorded_caps(items, known)
        for item in items:
            if item.nodeid in caps:
                item.add_marker(pytest.mark.timeout(caps[item.nodeid], func_only=True))


# What a browser test file leaves on the session's shared server, as the next file
# would find it: each site's pinned boards, views, cameras and made pieces, where its
# roots stand and which of its lights are lit; the pictures, print files and slices.
def _as_found(url: str) -> dict:
    with httpx.Client(base_url=url, timeout=15.0) as http:
        shown = {
            "pictures": sorted((p["path"], p["kept"]) for p in http.get("/photos/pictures").json()),
            "prints": sorted(f["id"] for f in http.get("/firmware/printers/prints").json()),
            "slices": sorted(str(r.get("file_id")) for r in http.get("/slicer/slices").json()),
        }
        for site in http.get("/sites").json():
            attached = http.get(f"/sites/{site}/attached").json()
            roots = http.get(f"/sites/{site}").json()["structures"]
            bound = http.get(f"/sites/{site}/devices").json()["bindings"]
            lit = http.get(f"/sites/{site}/lighting/state")
            shown[site] = {
                "views": sorted((v["id"], v["host"]) for v in attached["views"]),
                "cameras": sorted(c["name"] for c in attached["cameras"]),
                "made": sorted(attached["made"]),
                "roots": sorted(
                    (r["name"], json.dumps(r["position"], sort_keys=True)) for r in roots
                ),
                "pins": sorted(
                    (b["path"], str(b.get("identity")))
                    for b in bound
                    if b.get("binding_source") == "manual"
                ),
                "lit": sorted(
                    ch for ch, params in lit.json()["channels"].items() if any(params.values())
                )
                if lit.status_code == 200
                else None,
            }
    return shown


@pytest.fixture(scope="module", autouse=True)
def _the_shared_server_as_found(request):
    """A browser test file leaves the session's shared server as it found it, so which
    files share a server -- the shards decide, and --record-durations moves them --
    changes nothing a test sees. A file that leaves something changed fails here,
    named, with what it changed. Not under --step, whose walk on the simulated server changes it
    on purpose; not for a file that never asks for the shared server."""
    if request.config.getoption("--step") is not None or not any(
        "base_url" in item.fixturenames
        for item in request.session.items
        if getattr(item, "module", None) is request.module  # a page's doctest has none
    ):
        yield
        return
    try:
        url = request.getfixturevalue("base_url")
    except pytest.skip.Exception:
        yield
        return
    before = _as_found(url)
    yield
    after = _as_found(url)
    changed = {
        key: {"found": before.get(key), "left": after.get(key)}
        for key in sorted(set(before) | set(after))
        if before.get(key) != after.get(key)
    }
    assert not changed, f"{request.module.__name__} left the shared server changed: {changed}"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="session")
def every_stl_built(tmp_path_factory):
    """Call it: every part's STL built, once a session, by the OpenSCAD the servers run
    (tests/e2e/parts_built.py), before the first server starts or the first picture is
    taken; what it found -- that OpenSCAD's version and ``path``, and what a page records
    of it, ``said``. Nothing is built until it is called, so a run with no server to
    drive builds nothing."""
    said: list[dict] = []

    def _built() -> dict:
        if not said:
            began = time.monotonic()
            env = {**os.environ, "APOTHECARY_TOOLS_DIR": str(tmp_path_factory.mktemp("tools"))}
            done = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("parts_built.py"))],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
            )
            if done.returncode != 0:
                pytest.exit(f"building every part's STL failed:\n{done.stderr[-3000:]}", 1)
            found = json.loads(done.stdout.strip().splitlines()[-1])
            said.append({**found, "said": described(found)})
            _once["seconds"] += time.monotonic() - began
        return said[0]

    return _built


@pytest.fixture(scope="session")
def start_server(tmp_path_factory, every_stl_built):
    """Factory: ``start_server(env_overrides=None, port=None) -> url``.

    Each server runs the scripted arduino-cli (the Uno on /dev/ttyFAKE0, /dev/ttyFAKE1
    unmatched) and the simulated printer mid-print, keeps its firmware state, pictures
    and render cache in temp folders of its own, and listens on a free port unless one
    is named. So no
    test opens a real serial port, reads ``~/.apothecary``, or sees a real board. All of
    them stop when the session ends.

    A server takes about 3 s to start, most of it the app's imports. One asked for with
    nothing named -- the commonest -- starts the next such server as it is handed out,
    so that one is up by the time a later module asks: a spare, of its own temp folders,
    which nothing has touched until it is handed out, and stopped unused at the end.
    """
    started: list[subprocess.Popen] = []
    spare: list[tuple[subprocess.Popen, str]] = []

    def _start(env_overrides: dict | None = None, port: int | str | None = None) -> str:
        plain = not env_overrides and port is None
        proc, url = spare.pop() if plain and spare else _launch(env_overrides, port)
        url = _answering(proc, url)
        if plain:
            spare.append(_launch(None, None))
        return url

    def _launch(env_overrides: dict | None, port: int | str | None):
        tmp = tmp_path_factory.mktemp("server")
        (tmp / "pictures").mkdir()
        # A variant saved from the page is a ref in git (projects/parts/saved.py):
        # each server saves into a clone of this checkout of its own, sharing its
        # objects and never writing its refs (tests/conftest.py checks the refs).
        variants = tmp / "variants.git"
        cloned = subprocess.run(
            ["git", "clone", "-q", "--bare", "--shared", str(ROOT), str(variants)],
            capture_output=True,
        )
        if cloned.returncode != 0:
            # A checkout git will not clone (a shallow one, say): an empty repository,
            # whose first save has no parent.
            subprocess.run(["git", "init", "-q", "--bare", str(variants)], check=True)
        # Its own identity, so a save is made whoever runs the suite (CI has none),
        # and nothing of the person's configuration signs or hooks it.
        for key, value in (
            ("user.name", "Apothecary browser test"),
            ("user.email", "browser-test@apothecary.invalid"),
            ("commit.gpgsign", "false"),
        ):
            subprocess.run(["git", "config", key, value], cwd=variants, check=True)
        env = os.environ.copy()
        env.update(
            {
                "ARDUINO_CLI": str(write_fake_arduino_cli(tmp / "arduino-cli")),
                "ESPTOOL": "none",
                # No slicer of the person's own: the page's Slice step brings a fake.
                "APOTHECARY_ORCASLICER": "none",
                # Rust's tools: none, unless a test names the scripted ones (the
                # firmware loop); never a person's own on PATH.
                "CARGO": "none",
                "ESPFLASH": "none",
                "APOTHECARY_TOOLS_DIR": str(tmp / "tools"),
                "APOTHECARY_STATE_DIR": str(tmp / "state"),
                # Node renders and part variants in a cache of the server's own,
                # never the checkout's, and none left from an earlier run.
                "APOTHECARY_CACHE_DIR": str(tmp / "cache"),
                "APOTHECARY_PICTURE_ROOT": str(tmp / "pictures"),
                "APOTHECARY_SERIAL_ENGINE": "simulated",
                # Every machine here is scripted, and a test arms control in a line: the
                # caution is taken as read. The test that reads it starts a server without.
                "APOTHECARY_CAUTION": "read",
                "APOTHECARY_SIMULATED_PRINTER": "printing",
                "APOTHECARY_VARIANTS_REPO": str(variants),
                **(env_overrides or {}),
            }
        )
        if port is None:
            port = _free_port()
        elif os.environ.get("PYTEST_XDIST_WORKER"):
            # Under -n every worker starts its own server: one named port cannot hold them all.
            pytest.exit(
                "--server-port names one port; with -n, leave it out so each worker takes a free one",
                1,
            )
        else:
            refuse_a_held_port(port)
        url = f"http://127.0.0.1:{port}"
        every_stl_built()  # none to build in the background while pictures are taken
        proc = subprocess.Popen(
            [sys.executable, "-c", SERVE, str(port), str(tmp / "builds")],
            cwd=ROOT,
            env=env,
            # DEVNULL: an unread PIPE fills and blocks the server mid-run.
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        started.append(proc)
        return proc, url

    def _answering(proc: subprocess.Popen, url: str) -> str:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                pytest.exit(f"the test server for {url} exited at start: is the port held?", 1)
            try:
                if httpx.get(f"{url}/health", timeout=1.0).status_code == 200:
                    return url
            except httpx.TransportError:
                pass
            time.sleep(0.2)
        pytest.exit(f"the test server for {url} did not answer within 20 s", 1)

    yield _start
    for proc in started:
        proc.terminate()
    for proc in started:
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


@pytest.fixture(scope="session")
def _picture_folder_if_known(request, tmp_path_factory):
    """The picture folder, or None if nobody said which one.

    Separate from `picture_folder` because the server must not depend on a fixture
    that can skip: every browser test is downstream of it.
    """
    already = os.environ.get("APOTHECARY_PICTURE_ROOT")
    if already:
        folder = Path(already)
        folder.mkdir(parents=True, exist_ok=True)
        return folder
    if request.config.getoption("--start-server"):
        return tmp_path_factory.mktemp("pictures")
    return None


@pytest.fixture(scope="session")
def picture_folder(_picture_folder_if_known):
    """The one folder the test server reads pictures from; skips if nobody said which."""
    if _picture_folder_if_known is None:
        pytest.skip(
            "This test asks the server to look at a picture, and the server reads "
            "pictures from one folder only. Nothing said which folder. Either run "
            "with --start-server, or start the server yourself with "
            "APOTHECARY_PICTURE_ROOT set to a folder and set the same value here."
        )
    return _picture_folder_if_known


@pytest.fixture(scope="session")
def test_server(request, start_server, _picture_folder_if_known):
    """The session's scripted server under --start-server (its url), else None."""
    if not request.config.getoption("--start-server"):
        return None
    return start_server(
        {"APOTHECARY_PICTURE_ROOT": str(_picture_folder_if_known)},
        port=request.config.getoption("--server-port"),
    )


@pytest.fixture(scope="session")
def base_url(request, test_server):
    """Base URL for the test server."""
    # pytest-playwright provides --base-url option automatically
    url = request.config.getoption("--base-url", default=None)
    if not url and test_server:
        return test_server
    if not url:
        # A plain `pytest` is the unit run. A server that happens to be listening is
        # never taken: the browser tests reset sites, add and remove cameras and
        # forget pictures, and a person's own server holds their state and their
        # pinned boards. Only a scripted server, or one named on purpose, is used.
        pytest.skip(
            "browser tests need a server of their own: pass --start-server, "
            "or --base-url URL for a server you started for them"
        )
    try:
        response = httpx.get(f"{url}/health", timeout=2.0)
    except (httpx.ConnectError, httpx.TimeoutException):
        pytest.exit(f"--base-url {url} does not answer /health", returncode=1)
    if response.status_code != 200:
        pytest.exit(f"Server at {url} returned status {response.status_code}.", returncode=1)
    return url


@pytest.fixture(scope="session")
def docs_enabled(request) -> bool:
    return request.config.getoption("--generate-docs")


# With --gpu: Chromium's GL through this machine's driver. Its headless shell draws in
# software unless told otherwise, and every frame of the world is drawn there.
GPU = ["--enable-gpu", "--use-angle=gl", "--ignore-gpu-blocklist"]

# WebGL without multisampling: drawn in software, a frame of the world costs about half
# what it does antialiased, and a page load about a fifth less. Only a picture's edges
# differ, and no test but a recorded picture looks at them, so the browser a test's
# page opens in draws so, unless the test records pictures (`walkthrough`,
# `doc_recorder`): those are drawn as a person's browser draws them, antialiased, in a
# browser of their own.
NO_MSAA = ["--webgl-antialiasing-mode=none"]


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args, request):
    args = [*browser_type_launch_args.get("args", []), *NO_MSAA]
    if request.config.getoption("--gpu"):
        args += GPU
    return {**browser_type_launch_args, "args": args}


@pytest.fixture(scope="session")
def session_browser(launch_browser):
    """The session's browser, drawing without multisampling: the one a test's ``page``
    opens in, and a module's ``module_page``."""
    browser = launch_browser()
    yield browser
    browser.close()


@pytest.fixture(scope="module")
def module_page(session_browser):
    """A page the tests of one module share, in a context of its own with the viewport a
    test's ``page`` has, closed after the module: for tests that only read what a page
    shows once it has loaded, or change what none of the others reads, so it is loaded
    once for them and not once each. Each test sharing it passes alone and in any order
    (tests/e2e/README.md, "What each layer holds")."""
    context = session_browser.new_context()
    yield context.new_page()
    context.close()


@pytest.fixture(scope="session")
def _antialiased_browser(launch_browser, browser_type_launch_args):
    """The browser a test that records pictures opens its page in: the session's,
    antialiased."""
    args = [arg for arg in browser_type_launch_args["args"] if arg not in NO_MSAA]
    browser = launch_browser(args=args)
    yield browser
    browser.close()


def _records_pictures(request) -> bool:
    return any(name in request.fixturenames for name in ("walkthrough", "doc_recorder"))


@pytest.fixture
def browser(session_browser, request):
    """The browser the test's ``page`` opens in: the session's, drawing without
    multisampling, or the antialiased one for a test that records pictures."""
    if _records_pictures(request):
        return request.getfixturevalue("_antialiased_browser")
    return session_browser


@pytest.fixture
def browser_context_args(browser_context_args, docs_enabled, request):
    """With --generate-docs, record each test's video into a directory named for the test."""
    if not docs_enabled:
        return browser_context_args
    video_dir = GENERATED_DOCS_ROOT / "_videos_raw" / _slugify_test_name(request.node.name)
    video_dir.mkdir(parents=True, exist_ok=True)
    return {
        **browser_context_args,
        "record_video_dir": str(video_dir),
        "record_video_size": {"width": 1280, "height": 800},
    }


def _slugify_test_name(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", name).strip("-")


@pytest.fixture
def doc_recorder(page, docs_enabled, request, every_stl_built):
    """Factory: doc_recorder(workflow, title, intro) -> DocRecorder.

    Every DocRecorder created through this fixture is finalized (manifest
    written) at teardown. With --generate-docs it also writes a marker naming
    the test's workflows into its video directory: the video is only written
    when the context closes, after this teardown, and `apothecary docs generate`
    matches each .webm to its workflows by that marker.
    """
    recorders = []

    def _make(workflow: str, title: str, intro: str) -> DocRecorder:
        recorder = DocRecorder(
            page=page,
            workflow=workflow,
            title=title,
            intro=intro,
            enabled=docs_enabled,
            stls=every_stl_built()["said"] if docs_enabled else None,
        )
        recorders.append(recorder)
        return recorder

    yield _make

    for recorder in recorders:
        recorder.finalize()

    if docs_enabled and recorders:
        video_dir = GENERATED_DOCS_ROOT / "_videos_raw" / _slugify_test_name(request.node.name)
        video_dir.mkdir(parents=True, exist_ok=True)
        marker = video_dir / "workflows.txt"
        marker.write_text("\n".join(r.workflow for r in recorders) + "\n", encoding="utf-8")


# Chromium's fake camera: a synthetic picture with colour bars and a moving
# mark, so there is a camera to allow, see live, capture from and place in the
# world on every machine, and no real camera is ever opened by a test.
FAKE_CAMERA = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"]


@pytest.fixture(scope="session")
def launch_browser(launch_browser):
    """pytest-playwright's, which `browser` and so `page` launch through, saying in one
    line when Chromium is not installed."""
    return lambda **options: launched(lambda: launch_browser(**options))


@pytest.fixture(scope="session")
def _camera_browser(browser_type):
    browser = launch(browser_type, args=FAKE_CAMERA)
    yield browser
    browser.close()


@pytest.fixture
def camera_page(_camera_browser, base_url):
    """A page in the fake-camera browser, in a context of its own with the camera allowed."""
    context = _camera_browser.new_context(
        viewport={"width": 1280, "height": 800}, base_url=base_url
    )
    context.grant_permissions(["camera"], origin=base_url)
    yield context.new_page()
    context.close()


# The first time: full Chromium (the `chromium` channel, which `playwright
# install chromium` puts beside the headless shell the other fixtures run) in its
# new headless mode, with the fake camera and no fake UI. The browser's own
# permission prompt stands, and headless there is nobody at it, so a page is
# refused until its context is granted the camera -- the person's yes, given as
# the address bar would give it. The headless shell has no prompt to stand.
UNASKED_CAMERA = ["--use-fake-device-for-media-stream"]


@pytest.fixture(scope="session")
def _unasked_browser(browser_type):
    try:
        browser = browser_type.launch(channel="chromium", args=UNASKED_CAMERA)
    except PlaywrightError as exc:
        pytest.skip(
            "full Chromium (Playwright's `chromium` channel) is not installed here; "
            "`uv run playwright install chromium` installs it beside the headless shell: "
            + str(exc).splitlines()[0]
        )
    yield browser
    browser.close()


@pytest.fixture
def unasked_page(_unasked_browser, base_url):
    """A page in full Chromium with a fake camera the page has no permission for yet.

    ``page.context.grant_permissions(["camera"], origin=base_url)`` is the person's yes.
    """
    context = _unasked_browser.new_context(
        viewport={"width": 1280, "height": 800}, base_url=base_url
    )
    yield context.new_page()
    context.close()


@pytest.fixture(scope="module")
def drawing_camera_browser(browser_type):
    """Chromium with its fake camera playing garage.py's drawing, from ``garage.DRAWING``.
    Written whole and moved into place, so a run beside this one never reads half."""
    garage.DRAWING.parent.mkdir(parents=True, exist_ok=True)
    fd, part = tempfile.mkstemp(dir=garage.DRAWING.parent, suffix=".y4m")
    os.close(fd)
    garage.y4m(part)
    os.replace(part, garage.DRAWING)
    browser = launch(
        browser_type,
        args=[
            "--use-fake-ui-for-media-stream",
            "--use-fake-device-for-media-stream",
            f"--use-file-for-fake-video-capture={garage.DRAWING}",
        ],
    )
    yield browser
    browser.close()


@pytest.fixture
def fixture_picture(picture_folder):
    """The stated picture (tests/views_helpers.py) in the server's picture folder, as
    garage.NAME, its shapes stated beside it; its file name. Taken away after."""
    (picture_folder / f"{garage.NAME}.png").write_bytes(garage.picture())
    (picture_folder / f"{garage.NAME}.shapes.json").write_text(
        json.dumps(
            {"name": garage.NAME, "pixel_width": WIDE, "pixel_height": HIGH, "shapes": SHAPES}
        ),
        encoding="utf-8",
    )
    yield f"{garage.NAME}.png"
    (picture_folder / f"{garage.NAME}.png").unlink(missing_ok=True)
    (picture_folder / f"{garage.NAME}.shapes.json").unlink(missing_ok=True)


@pytest.fixture
def leaves_garage_as_found(page, base_url: str):
    """After the test: garage's views, cameras and kept pictures it added are taken
    back, and its layout is the code's again. ``page`` is the test module's own,
    where it has one."""
    api = page.request
    attached = api.get(f"{base_url}/sites/garage/attached").json()
    views = {vw["id"] for vw in attached["views"]}
    cameras = {c["name"] for c in attached["cameras"]}
    pictures = {p["path"] for p in api.get(f"{base_url}/photos/pictures").json()}
    yield
    attached = api.get(f"{base_url}/sites/garage/attached").json()
    for view in attached["views"]:
        if view["id"] not in views:
            api.delete(f"{base_url}/sites/garage/views/{view['id']}")
    for camera in attached["cameras"]:
        if camera["name"] not in cameras:
            api.delete(f"{base_url}/sites/garage/cameras/{camera['name']}")
    for picture in api.get(f"{base_url}/photos/pictures").json():
        if picture["path"] not in pictures and picture["kept"]:
            api.delete(f"{base_url}/photos/pictures/{picture['path']}")
    api.post(f"{base_url}/sites/garage/reset")


@pytest.fixture
def walkthrough(page, request, every_stl_built):
    """The walkthrough's recorder, written out however the test ends.

    Not gated on --generate-docs: every run of a walkthrough test writes its page.
    A page the quick `apothecary test run` writes is the run of a test marked
    `walkthrough`; a page only the browser suite writes passes
    ``browser_suite_only=True`` and is unmarked. The two are held together here,
    since the page's header and footer say which it is.
    """
    made: list[Walkthrough] = []

    def _make(
        ordinal, slug, title, intro, runtime, does_not_show, page=page, browser_suite_only=False
    ):
        # `page` may be another browser's -- the one launched with a fake
        # camera, for the page that places one -- and its screenshots are then
        # of that browser.
        marked = request.node.get_closest_marker("walkthrough") is not None
        if marked == browser_suite_only:
            pytest.fail(
                f"walkthrough page {ordinal}: a page the quick `apothecary test run` writes "
                "is the run of a test marked `walkthrough`; a page only the browser suite "
                "writes passes browser_suite_only=True and is not marked. This run is "
                f"{'' if marked else 'not '}marked and passes "
                f"browser_suite_only={browser_suite_only}."
            )
        recorder = Walkthrough(
            page=page,
            ordinal=ordinal,
            slug=slug,
            title=title,
            intro=intro,
            runtime=runtime,
            does_not_show=does_not_show,
            browser_suite_only=browser_suite_only,
            module=request.node.path.relative_to(ROOT).as_posix(),
            stls=every_stl_built()["said"],
        )
        made.append(recorder)
        return recorder

    yield _make

    for recorder in made:
        recorder.write()
