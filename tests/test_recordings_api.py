"""A camera's recordings during a job: kept beside its frames, listed, served, forgotten.

The fixture is tests/conftest.py's ``world`` (the garage, printer_1 on its bench, a
picture root and a state folder of its own), with camera_1 above the bench and a
print job kept for printer_1's port.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from views_helpers import forget_cameras

from apothecary import jobs, surfaces
from apothecary.api import app
from apothecary.evidence import frames as evidence_frames
from apothecary.evidence import log
from apothecary.evidence import recordings as evidence

pytestmark = pytest.mark.usefixtures("world")

# A segment as a browser's recorder makes one: WebM's first bytes, then its clusters.
WEBM = b"\x1a\x45\xdf\xa3" + b"\x9f\x42\x86\x81\x01" + bytes(range(256)) * 40
MP4 = b"\x00\x00\x00\x18ftypisom" + bytes(range(256)) * 40
PNG = b"\x89PNG\r\n\x1a\n" + bytes(64)


@pytest.fixture
def kept(tmp_path, monkeypatch):
    # The world's picture root and state folder are tmp_path's "pictures" and "state".
    (tmp_path / "pictures" / "bench.png").write_bytes(PNG)
    monkeypatch.setattr(jobs, "_LIVE", {})
    monkeypatch.setattr(jobs, "LISTENERS", [])
    c = TestClient(app)
    r = c.post("/sites/garage/cameras", json={"host": "workbench"})
    assert r.status_code == 201, r.text
    at = datetime.now(timezone.utc) - timedelta(minutes=3)
    job = jobs.Job(
        id=jobs.new_id(at, "/dev/ttyUSB0"),
        kind="print",
        machine=jobs.JobMachine(kind="printer", port="/dev/ttyUSB0", path="printer_1"),
        site="garage",
        input=jobs.JobInput(name="bracket.gcode", size=120, sha256="ab" * 32),
        started_at=at,
    )
    jobs.begin(job, lambda: job)
    yield c, job, tmp_path / "pictures"
    forget_cameras()


def _post(c, of, body=WEBM, **over):
    params = {"site": "garage", "camera": "camera_1", "job": of.id, "seconds": 60}
    params.update(over)
    return c.post("/photos/recordings", params=params, content=body)


def test_a_segment_is_kept_beside_the_frames_with_its_job_and_served_back(kept):
    c, job, root = kept
    before = datetime.now(timezone.utc)
    r = _post(c, job)
    assert r.status_code == 201, r.text
    got = r.json()
    assert got["path"].startswith("captures/") and got["path"].endswith("-garage--camera_1.webm")
    assert got["media"] == "video" and got["type"] == "video/webm"
    assert got["source"] == {"site": "garage", "kind": "camera", "name": "camera_1"}
    assert got["job"] == job.id and got["seconds"] == 60.0 and got["size"] == len(WEBM)
    assert got["kept_by"] == "apothecary" and got["forgotten"] == []
    # It started the length it runs before it arrived, by the server's clock.
    started = datetime.fromisoformat(got["started_at"])
    assert before - timedelta(seconds=61) <= started <= before - timedelta(seconds=59)
    assert (root / got["path"]).read_bytes() == WEBM

    listed = c.get("/photos/recordings").json()
    assert [e["path"] for e in listed] == [got["path"]]
    assert c.get("/photos/recordings", params={"job": "another"}).json() == []
    assert c.get("/photos/recordings", params={"site": "garage", "job": job.id}).json() == listed
    served = c.get("/photos/recordings/file", params={"path": got["path"]})
    assert served.status_code == 200 and served.content == WEBM
    assert served.headers["content-type"] == "video/webm"
    # A renderer asks first: the type and the length, and no body.
    asked = c.head("/photos/recordings/file", params={"path": got["path"]})
    assert asked.status_code == 200 and asked.content == b""
    assert asked.headers["content-type"] == "video/webm"
    assert asked.headers["content-length"] == str(len(WEBM))
    assert served.headers["cache-control"] == "no-store"
    # A player seeks by a range of bytes.
    part = c.get(
        "/photos/recordings/file", params={"path": got["path"]}, headers={"Range": "bytes=0-3"}
    )
    assert part.status_code == 206 and part.content == WEBM[:4]

    # Never a picture: the pictures' list and their file route leave it alone.
    assert all(not p["path"].endswith(".webm") for p in c.get("/photos/pictures").json())
    assert c.get("/photos/pictures/file", params={"path": got["path"]}).status_code == 415

    # The surface lists it as the route does.
    read = c.get("/surfaces/recordings", params={"job": job.id}).json()
    assert read["snapshot"] == {"recordings": listed}
    assert surfaces.get("recordings").tells


def test_an_mp4_segment_is_kept_too(kept):
    c, job, _root = kept
    r = _post(c, job, body=MP4, seconds=12.5)
    assert r.status_code == 201, r.text
    assert r.json()["path"].endswith(".mp4") and r.json()["type"] == "video/mp4"
    assert r.json()["seconds"] == 12.5


@pytest.mark.parametrize(
    "body, over, status, said",
    [
        (PNG, {}, 415, "not a recording"),
        (WEBM, {"camera": "camera_9"}, 404, "camera_9"),
        (WEBM, {"job": "20260101T000000000Z-nobody"}, 404, "no job"),
        (WEBM, {"seconds": 0}, 422, ""),
        (WEBM, {"seconds": evidence.LONGEST + 1}, 422, ""),
        (b"", {}, 422, "empty"),
    ],
    ids=["a-picture", "no-such-camera", "no-such-job", "no-length", "too-long", "empty"],
)
def test_what_is_not_a_job_s_recording_is_refused_and_nothing_is_kept(
    kept, body, over, status, said
):
    c, job, root = kept
    r = _post(c, job, body=body, **over)
    assert r.status_code == status, r.text
    assert said in r.text
    assert c.get("/photos/recordings").json() == []
    assert not list(root.glob("captures/*.webm"))


def test_a_job_of_another_site_is_refused(kept):
    c, job, _root = kept
    other = job.model_copy(update={"id": job.id + "-2", "site": "theatre"})
    jobs.begin(other, lambda: other)
    r = _post(c, other)
    assert r.status_code == 422 and "ran in theatre" in r.text


def test_past_their_budget_the_oldest_are_forgotten_and_the_frames_budget_is_untouched(kept):
    c, job, root = kept
    # A frame kept with a poll of the same printer, as the Workspace keeps one.
    (root / "captures").mkdir(exist_ok=True)
    frame = root / "captures" / "20261127T200000.000-garage--camera_1.png"
    frame.write_bytes(PNG)
    at = datetime.now(timezone.utc) - timedelta(minutes=5)
    log.append(
        "garage",
        log.FRAMES,
        {
            "id": "captures/" + frame.name,
            "camera": "camera_1",
            "poll": "poll-1",
            "at": at.isoformat(),
            "size": len(PNG),
            "subjects": ["garage:printer_1"],
        },
        at,
    )
    evidence.set_budget("garage", "garage:printer_1", 2 * len(WEBM))
    first = _post(c, job).json()
    second = _post(c, job).json()
    third = _post(c, job).json()
    assert first["forgotten"] == [] and second["forgotten"] == []
    assert third["forgotten"] == [first["path"]]
    assert not (root / first["path"]).exists()
    listed = [e["path"] for e in c.get("/photos/recordings").json()]
    assert sorted(listed) == sorted([second["path"], third["path"]])
    # The frames kept with polls have a budget of their own, which this did not move,
    # and the frame is kept, file and record, however many recordings went.
    assert evidence_frames.budget("garage", "garage:printer_1") == evidence_frames.DEFAULT_BUDGET
    assert frame.read_bytes() == PNG
    assert [f["id"] for f in evidence_frames.kept("garage")] == ["captures/" + frame.name]
    gone = [r for r in evidence.kept("garage") if r["id"] == first["path"]]
    assert gone == []


def test_one_is_forgotten_and_then_every_one(kept):
    c, job, root = kept
    one = _post(c, job).json()
    two = _post(c, job).json()
    r = c.delete(f"/photos/recordings/{one['path']}")
    assert r.status_code == 200 and r.json() == {"forgotten": one["path"]}
    assert not (root / one["path"]).exists()
    assert c.get("/photos/recordings/file", params={"path": one["path"]}).status_code == 404
    assert [e["path"] for e in c.get("/photos/recordings").json()] == [two["path"]]
    r = c.delete("/photos/recordings")
    assert r.json() == {"forgotten": [two["path"]]}
    assert c.get("/photos/recordings").json() == []
    assert (root / "bench.png").exists()  # the folder's own pictures are a person's


def test_only_a_kept_recording_is_served_or_forgotten(kept):
    c, job, root = kept
    for path in ("bench.png", "captures/../bench.png", "captures/nothing.webm", "../x.webm"):
        assert c.get("/photos/recordings/file", params={"path": path}).status_code == 404
        assert c.head("/photos/recordings/file", params={"path": path}).status_code == 404
    # A file someone put under captures/ by hand is not one the log keeps.
    (root / "captures").mkdir(exist_ok=True)
    (root / "captures" / "planted.webm").write_bytes(WEBM)
    assert (
        c.get("/photos/recordings/file", params={"path": "captures/planted.webm"}).status_code
        == 404
    )
    assert c.delete("/photos/recordings/captures/planted.webm").status_code == 404
    assert (root / "captures" / "planted.webm").exists()


def _ended(job, seconds_ago):
    """``job`` ended ``seconds_ago``, as its machine ends it."""
    done = job.model_copy(
        update={
            "outcome": "done",
            "finished_at": datetime.now(timezone.utc) - timedelta(seconds=seconds_ago),
        }
    )
    jobs.end(done)
    return done


def test_a_segment_begun_after_its_job_ended_is_refused_and_nothing_is_kept(kept):
    c, job, root = kept
    done = _ended(job, 120)
    # Begun 60 s ago, a minute after the job ended: a page that went on recording.
    r = _post(c, done, seconds=60)
    assert r.status_code == 409 and "before this segment began" in r.text
    assert r.json()["job_ended"] == done.finished_at.isoformat()
    assert c.get("/photos/recordings").json() == []
    assert not list(root.glob("captures/*.webm"))


def test_the_segment_under_way_at_the_job_s_end_is_kept(kept):
    c, job, _root = kept
    done = _ended(job, 5)
    # Begun 60 s ago, under way when the job ended five seconds ago.
    r = _post(c, done, seconds=60)
    assert r.status_code == 201, r.text
    # And one whose reckoned start is a little after the end, as an upload makes it.
    late = _post(c, done, seconds=1)
    assert late.status_code == 201, late.text


def test_the_page_is_told_how_long_a_segment_runs(kept, monkeypatch):
    c, _job, _root = kept
    watched = c.get("/sites/garage/evidence/printers/printer_1").json()
    assert watched["recording"] == {"segment_s": evidence.SEGMENT_S}
    monkeypatch.setenv(evidence.SEGMENT_ENV, "4")
    assert c.get("/sites/garage/evidence/printers/printer_1").json()["recording"] == {
        "segment_s": 4
    }
    for nonsense in ("1", "301", "a minute", ""):
        monkeypatch.setenv(evidence.SEGMENT_ENV, nonsense)
        assert evidence.segment_seconds() == evidence.SEGMENT_S


def test_a_full_segment_at_the_longest_setting_is_kept_however_late_its_stop(kept):
    c, job, _root = kept
    longest = evidence.SEGMENT_RANGE[1]
    # Its stop adds milliseconds; a hidden tab's timers add up to a minute or two.
    for measured in (longest + 0.012, longest + 90.0, evidence.LONGEST):
        r = _post(c, job, seconds=measured)
        assert r.status_code == 201, (measured, r.text)


def test_the_longest_segment_fits_the_size_a_segment_may_be():
    """The bounds agree: a segment as long as one may measure, at the bitrate the page
    records at, is under the bytes one may be."""
    from pathlib import Path

    from apothecary.routes import recordings as route

    page = (Path(route.__file__).parents[1] / "static" / "pictures.js").read_text()
    bits = int(re.search(r"const RECORDING_BITS = (\d+);", page).group(1))
    assert evidence.LONGEST >= evidence.SEGMENT_RANGE[1] + 60
    assert evidence.LONGEST * bits / 8 < route.RECORDING_MAX


def test_a_folder_that_refuses_is_no_word_that_the_job_ended(kept):
    """captures/ as a file is refused, 409, as the pictures' folder rule refuses it: the
    answer has no `job_ended`, so the page goes on recording a running job."""
    c, job, root = kept
    (root / "captures").write_bytes(b"not a folder")
    r = _post(c, job)
    assert r.status_code == 409 and "job_ended" not in r.json()


def test_the_file_routes_head_is_no_second_operation_in_the_schema():
    """GET and HEAD on one route share an operation id; HEAD has a route of its own,
    kept out of the schema, so the schema lists each file route's GET once."""
    import warnings

    app.openapi_schema = None
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        spec = app.openapi()
    for path in ("/photos/recordings/file", "/photos/pictures/file"):
        assert list(spec["paths"][path]) == ["get"], path
        assert not [w for w in said if path.split("/")[2] + "_file" in str(w.message)]
