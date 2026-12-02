"""The members this server drives from a window each, joe and alfred: the window's state
read from the member's own routes, choices kept by an option's key, following started and
stopped, a token handed straight to the member and never answered, and every change
refused to a page of another origin."""

from __future__ import annotations

import json
from typing import Any, Dict, List

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from member_fakes import MACHINE, MIC, a_joe, an_alfred

from apothecary.api import app
from apothecary.family import hub, plugins, tokens

JOE_URL = "http://127.0.0.1:1059"
ALFRED_URL = "http://127.0.0.1:1732"


@pytest.fixture
def family(tmp_path, monkeypatch):
    """A table naming joe and alfred, each answered by its fake; what each was sent."""
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path))
    hub.close()
    table = {
        "start": {
            "joe": {"command": ["joe"], "url": JOE_URL},
            "alfred": {"command": ["alfred"], "url": ALFRED_URL, "ready": "/healthz"},
        },
        "pull": ["alfred"],
    }
    (tmp_path / hub.TABLE).write_text(json.dumps(table), "utf-8")
    heard: Dict[str, List[Any]] = {"joe": [], "alfred": []}
    fakes = {JOE_URL: a_joe(heard["joe"]), ALFRED_URL: an_alfred(heard["alfred"])}
    monkeypatch.setattr(plugins, "_client", lambda base: TestClient(fakes[base], base_url=base))
    yield heard, fakes
    hub.close()


def _server() -> TestClient:
    return TestClient(app, client=("127.0.0.1", 50000), base_url="http://127.0.0.1")


OWN = {"Origin": "http://127.0.0.1"}


def test_joe_s_window_says_what_joe_says_and_offers_what_it_can_keep(family):
    said = _server().get("/family/plugins/joe").json()
    assert said["reachable"] is True and said["error"] is None and said["in_table"] is True
    assert said["url"] == JOE_URL and said["following"] is False
    assert said["lines"][0] == "not started: it neither follows the hub nor listens"
    by_name = {c["name"]: c for c in said["choices"]}
    assert [o["key"] for o in by_name["machine"]["options"]] == ["", MACHINE["path"]]
    assert [o["key"] for o in by_name["device"]["options"]] == ["", MIC["name"], "default"]
    assert by_name["device"]["options"][2]["label"] == "default (default)"
    assert by_name["start"]["value"] == "no"
    assert said["token"] == {"set": False, "from": None}
    assert said["actions"] == {
        "start": "Start listening",
        "stop": "Stop listening",
        "test": "Test the microphone",
    }


def test_a_choice_is_kept_by_its_option_s_key_and_joe_is_sent_what_it_keeps(family):
    heard, _ = family
    answer = _server().put(
        "/family/plugins/joe/settings",
        json={"device": MIC["name"], "machine": MACHINE["path"]},
        headers=OWN,
    )
    assert answer.status_code == 200, answer.text
    sent = dict(heard["joe"])["settings"]
    assert sent["device"] == {"index": 6, "name": MIC["name"], "hostapi": "ALSA"}
    assert sent["machine"] == MACHINE
    by_name = {c["name"]: c for c in answer.json()["choices"]}
    assert (
        by_name["device"]["value"] == MIC["name"] and by_name["machine"]["value"] == MACHINE["path"]
    )


@pytest.mark.parametrize(
    "changes, words",
    [
        ({"device": "a microphone nobody plugged in"}, "has no option"),
        ({"volume": 11}, "keeps no choice named 'volume'"),
        ({}, "an object of a choice's name"),
        (["device"], "an object of a choice's name"),
    ],
)
def test_a_choice_joe_does_not_offer_is_refused_and_nothing_is_sent(family, changes, words):
    heard, _ = family
    answer = _server().put("/family/plugins/joe/settings", json=changes, headers=OWN)
    assert answer.status_code == 422 and words in answer.json()["detail"]
    assert heard["joe"] == []


def test_joe_starts_and_stops_listening_from_its_window(family):
    server = _server()
    started = server.post("/family/plugins/joe/start", headers=OWN).json()
    assert started["following"] is True
    assert started["lines"][0] == "following the hub at http://127.0.0.1:6283"
    assert server.post("/family/plugins/joe/stop", headers=OWN).json()["following"] is False


def test_a_token_goes_from_the_hub_to_joe_and_is_never_answered(family):
    heard, _ = family
    answer = _server().post("/family/plugins/joe/token", headers=OWN)
    assert answer.status_code == 200, answer.text
    handed = dict(heard["joe"])["token"]
    assert tokens.check("joe", handed)
    assert handed not in answer.text
    assert answer.headers["cache-control"] == "no-store"
    said = answer.json()
    assert said["token"]["set"] is True and said["hub_holds_its_token"] is True


def test_a_token_joe_will_not_keep_is_said_and_the_hub_says_the_old_one_is_gone(family):
    _, fakes = family
    fakes[JOE_URL].state.held["refuse_token"] = True
    answer = _server().post("/family/plugins/joe/token", headers=OWN)
    assert answer.status_code == 502
    words = answer.json()["detail"]
    assert "did not keep its new token" in words and "no longer works: hand it one again" in words


def _unreachable(base):
    return httpx.Client(base_url="http://127.0.0.1:9", timeout=0.5)


@pytest.mark.parametrize("member", ["down", "without the routes"])
def test_no_token_is_made_for_a_member_that_cannot_keep_one(family, monkeypatch, member):
    """Asked first: the token it held still works."""
    no_routes = lambda base: TestClient(FastAPI(), base_url=base)  # noqa: E731
    monkeypatch.setattr(plugins, "_client", _unreachable if member == "down" else no_routes)
    tokens.make("joe")
    held = json.loads(tokens.tokens_file().read_text())["tokens"]["joe"]
    answer = _server().post("/family/plugins/joe/token", headers=OWN)
    assert answer.status_code == (503 if member == "down" else 404), answer.text
    assert json.loads(tokens.tokens_file().read_text())["tokens"]["joe"] == held


def test_joe_s_window_says_joe_is_down_without_failing(family, monkeypatch):
    monkeypatch.setattr(plugins, "_client", _unreachable)
    said = _server().get("/family/plugins/joe")
    assert said.status_code == 200
    assert (
        said.json()["reachable"] is False
        and said.json()["error"] == "nothing answers at http://127.0.0.1:9 (ConnectError)"
    )
    assert _server().post("/family/plugins/joe/start", headers=OWN).status_code == 503


@pytest.mark.parametrize(
    "route, method",
    [
        ("/family/plugins/joe/settings", "put"),
        ("/family/plugins/joe/start", "post"),
        ("/family/plugins/joe/stop", "post"),
        ("/family/plugins/joe/token", "post"),
        ("/family/plugins/joe/test", "post"),
        ("/family/beside/joe/stop", "post"),
        ("/family/beside/joe/start", "post"),
    ],
)
def test_a_page_of_another_origin_cannot_drive_a_member(family, route, method):
    """joe refuses such a page itself; asked here, the server would ask for it."""
    heard, _ = family
    for origin in ("http://127.0.0.1:3000", "http://127.0.0.1:6283", "https://elsewhere.example"):
        answer = getattr(_server(), method)(
            route,
            headers={"Origin": origin},
            **({"json": {"start": "yes"}} if method == "put" else {}),
        )
        assert answer.status_code == 403, (origin, answer.text)
    assert heard["joe"] == [] and tokens.has("joe") is False


def test_a_request_that_is_no_page_s_drives_a_member(family):
    """curl, or a member: no Origin, as the routes' own docs say."""
    assert _server().post("/family/plugins/joe/start").json()["following"] is True


def test_alfred_s_window_says_what_alfred_follows_and_stops_following(family):
    server = _server()
    said = server.get("/family/plugins/alfred").json()
    assert said["reachable"] and said["following"] is True
    assert said["lines"] == [
        "following the hub at http://127.0.0.1:6283",
        "14 jobs, 2 recordings, 30 pictures known; 0 faults",
    ]
    assert [c["name"] for c in said["choices"]] == ["start"]
    assert server.post("/family/plugins/alfred/stop", headers=OWN).json()["following"] is False
    heard, _ = family
    kept = server.put("/family/plugins/alfred/settings", json={"start": "no"}, headers=OWN)
    assert kept.status_code == 200 and dict(heard["alfred"])["settings"] == {"start": False}


def test_alfred_started_by_the_hub_stays_a_member_read_by_a_page(family):
    """alfred keeps no /family/cue: named in both start and pull, it is never pushed to."""
    settings = hub.settings()
    assert "alfred" not in settings["members"] and "alfred" in settings["pull"]
    assert settings["members"]["joe"] == JOE_URL


def test_a_member_with_no_window_and_one_the_table_does_not_name(family, tmp_path):
    assert _server().get("/family/plugins/carlos").status_code == 404
    (tmp_path / hub.TABLE).write_text(json.dumps({"pull": ["alfred"]}), "utf-8")
    said = _server().get("/family/plugins/joe").json()
    assert said["in_table"] is False and "names no joe" in said["error"]
    assert _server().get("/family/plugins").json() == {"plugins": ["joe", "alfred"]}


def test_joe_s_window_previews_the_last_window_it_heard_and_whether_the_hub_took_it(family):
    _, fakes = family
    said = _server().get("/family/plugins/joe").json()["preview"]
    assert said == {
        "title": "What joe heard last",
        "lines": ["nothing heard yet: joe listens while a job runs on its machine"],
        "timeline": None,
    }
    fakes[JOE_URL].state.held.update(
        heard={
            "job": "job-0",
            "window": 3,
            "at": "2026-11-29T20:01:00",
            "stage": "printing",
            "heard": {"rms_db": -31.2, "peak_db": -12.5, "dominant_hz": 440.0, "onsets": 2},
            "said": "louder than the stage's baseline by 6 dB",
        },
        last_observation={"accepted": True, "status": 201, "detail": None},
    )
    assert _server().get("/family/plugins/joe").json()["preview"]["lines"] == [
        "window 3 of job-0 at 2026-11-29T20:01:00, printing",
        "level -31.2 dB, peak -12.5 dB, loudest at 440.0 Hz, 2 onsets",
        "it said: louder than the stage's baseline by 6 dB",
        "the hub took it (201)",
    ]


def test_joe_s_test_reads_a_second_from_the_microphone_it_keeps(family):
    heard, _ = family
    server = _server()
    assert server.get("/family/plugins/joe").json()["actions"]["test"] == "Test the microphone"
    server.put("/family/plugins/joe/settings", json={"device": MIC["name"]}, headers=OWN)
    answer = server.post("/family/plugins/joe/test", headers=OWN)
    assert answer.status_code == 200, answer.text
    assert answer.json()["said"] == f"{MIC['name']}: peak -12.0 dBFS, level -26.0 dBFS"
    # The microphone kept, found by its name and host API as the inputs are now.
    assert ("level", str(MIC["index"])) in heard["joe"]


def test_a_member_with_no_test_has_none_to_run(family):
    assert "test" not in _server().get("/family/plugins/alfred").json()["actions"]
    answer = _server().post("/family/plugins/alfred/test", headers=OWN)
    assert answer.status_code == 404 and "alfred's window has no test" in answer.json()["detail"]


def test_alfred_s_window_previews_its_latest_job_as_a_timeline_to_scrub(family):
    said = _server().get("/family/plugins/alfred").json()["preview"]
    assert said["title"] == "alfred's latest job, job-0"
    assert said["lines"] == [
        "footpedal on printer_1.frame_system.mainboard: done, 1200 s",
        "2 stages; pictures 1 during, 0 before, 1 after",
        "0 stretches with no picture",
        "recorded 1180 s from 1 camera",
    ]
    timeline = said["timeline"]
    assert timeline["seconds"] == 1200.4
    assert timeline["stages"] == [
        {"stage": "heating", "from_s": 0.0, "until_s": 60.0},
        {"stage": "printing", "from_s": 60.0, "until_s": 1200.4},
    ]
    # Every picture along it, in time order, each drawn small and also whole.
    assert [(p["offset_s"], p["position"]) for p in timeline["pictures"]] == [
        (60.0, "during"),
        (1500.0, "after"),
    ]
    first = timeline["pictures"][0]
    assert first["src"] == "/photos/pictures/file?path=captures/a.jpg&px=480"
    assert first["full"] == "/photos/pictures/file?path=captures/a.jpg"
    assert first["stage"] == "printing"


def test_a_long_job_s_timeline_keeps_its_first_and_last_pictures_and_takes_the_rest_evenly():
    many = list(range(1000))
    taken = plugins._evenly(many, plugins.TIMELINE_MOST)
    assert len(taken) == plugins.TIMELINE_MOST and taken[0] == 0 and taken[-1] == 999
    assert plugins._evenly([1, 2, 3], plugins.TIMELINE_MOST) == [1, 2, 3]


def test_a_member_s_window_says_how_each_of_its_services_stands(family, monkeypatch):
    rows = {
        "alfred": {"state": "up", "restarts": 0, "held": False},
        "alfred-db": {
            "state": "up",
            "restarts": 0,
            "held": False,
            "service": True,
            "for": "alfred",
        },
        "joe-page": {
            "state": "restarting",
            "restarts": 2,
            "held": False,
            "service": True,
            "for": "joe",
        },
    }
    monkeypatch.setattr(plugins.beside, "status", lambda: rows)
    alfred = _server().get("/family/plugins/alfred").json()
    assert alfred["services"] == [
        {"name": "alfred-db", "state": "up", "held": False, "restarts": 0}
    ]
    assert [s["name"] for s in _server().get("/family/plugins/joe").json()["services"]] == [
        "joe-page"
    ]


def test_a_member_s_window_says_what_it_told_the_hub_of_its_newest_job_newest_first(family):
    """The hub's own record of the member's words (``contributed``, of ``jobs``): the
    newest job it spoke of, its words on it newest first, each in its own words; said
    even while the member is down. A member that told the hub nothing has none."""
    from datetime import datetime, timedelta, timezone

    from apothecary import surfaces

    start = datetime(2026, 11, 29, 21, 54, tzinfo=timezone.utc)
    for n, (key, stage, said) in enumerate(
        [
            ("job-old", "printing", "an older job's word"),
            ("job-new", "heating", "level within 6 dB of the job's baseline"),
            ("job-new", "parked", None),
        ]
    ):
        body = {"stage": stage, "kind": "window"} | ({"said": said} if said else {})
        surfaces.contribute(
            surfaces.Observation(
                by="joe", at=start + timedelta(minutes=n), surface="jobs", frame="none",
                key=key, body=body,
            )
        )  # fmt: skip
    told = _server().get("/family/plugins/joe").json()["told"]
    assert told["job"]["id"] == "job-new" and told["job"]["part"] is None
    assert [(t["stage"], t["said"]) for t in told["items"]] == [
        ("parked", "said nothing in words"),
        ("heating", "level within 6 dB of the job's baseline"),
    ]
    assert _server().get("/family/plugins/alfred").json()["told"] is None
