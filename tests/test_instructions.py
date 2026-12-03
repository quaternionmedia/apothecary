"""Instructions to qmcp: the ring's query, recorded by qmcp for apothecary, acted on once
behind consent on qmcp's queue, and listed back.

The simulated loop stands in for qmcp in process; a real qmcp's HTTP API is held to the
requests sent through ``httpx.MockTransport``, so no qmcp and no socket is needed.
"""

from __future__ import annotations

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from apothecary import instructions
from apothecary.finders import qmcp


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    for name in (qmcp.ENV, instructions.ENV_RUNTIME, instructions.ENV_CLONE):
        monkeypatch.delenv(name, raising=False)
    instructions.forget_simulated()
    yield
    instructions.forget_simulated()


@pytest.fixture
def client():
    from apothecary.api import app

    with TestClient(app) as c:
        yield c


def test_nothing_is_sent_without_a_qmcp(client):
    r = client.post("/instructions", json={"text": "level the bed"})
    assert r.status_code == 503
    assert r.json()["detail"] == "qmcp is not configured (APOTHECARY_QMCP): nothing was sent"
    listed = client.get("/instructions").json()
    assert (listed["state"], listed["instructions"]) == ("not configured", [])


@pytest.mark.parametrize(
    ("address", "state", "says"),
    [
        ("http://192.0.2.7:3141", "refused", "is not on this machine: nothing is sent off the device"),
        ("simulated:down", "not answering", "the simulated qmcp (down) is not answering"),
        ("simulated:slow", "not answering", "no answer within 4 s"),
        ("simulated:nope", "refused", "no simulated qmcp mode 'nope'"),
        ("ftp://127.0.0.1", "refused", "is not an address qmcp's HTTP server answers at"),
    ],
)
def test_each_way_qmcp_is_missing_sends_nothing_and_says_which(client, monkeypatch, address, state, says):
    monkeypatch.setenv(qmcp.ENV, address)
    r = client.post("/instructions", json={"text": "level the bed"})
    assert r.status_code == 503 and says in r.json()["detail"]
    listed = client.get("/instructions").json()
    assert listed["state"] == state and says in listed["says"]


def test_a_malformed_answer_is_refused_whole(client, monkeypatch):
    monkeypatch.setenv(qmcp.ENV, "simulated:broken")
    r = client.post("/instructions", json={"text": "level the bed"})
    assert r.status_code == 502
    assert r.json()["detail"].startswith("qmcp answered an instruction malformed")


def test_words_of_nothing_are_not_an_instruction(client, monkeypatch):
    monkeypatch.setenv(qmcp.ENV, "simulated")
    assert client.post("/instructions", json={"text": "   "}).status_code == 422
    assert client.post("/instructions", json={"text": "x", "project": "qmcp"}).status_code == 422


def test_with_no_runtime_it_is_recorded_and_nothing_acts_on_it(client, monkeypatch):
    monkeypatch.setenv(qmcp.ENV, "simulated")
    r = client.post("/instructions", json={"text": "  level the bed  "})
    assert r.status_code == 201, r.text
    sent = r.json()
    row = sent["instruction"]
    assert (row["text"], row["project"], row["source"], row["status"]) == ("level the bed", "apothecary", "page", "recorded")
    assert sent["acting"] is False
    assert sent["says"] == (
        f"the simulated qmcp recorded instruction {row['id'][:8]} for apothecary; nothing is acted on "
        "(APOTHECARY_QMCP_RUNTIME names no runtime)"
    )
    listed = client.get("/instructions").json()
    assert listed["state"] == "answering" and listed["runtime"] is None
    assert [r["id"] for r in listed["instructions"]] == [row["id"]]
    assert "run" not in listed["instructions"][0]


def test_with_a_runtime_it_waits_for_consent_and_runs_only_on_approve(client, monkeypatch, tmp_path):
    monkeypatch.setenv(qmcp.ENV, "simulated")
    monkeypatch.setenv(instructions.ENV_RUNTIME, "scripted")
    monkeypatch.setenv(instructions.ENV_CLONE, str(tmp_path))
    sent = client.post("/instructions", json={"text": "level the bed"}).json()
    assert sent["acting"] is True
    assert sent["says"].endswith("to be acted on once with scripted after consent on qmcp's queue")
    first = sent["instruction"]["id"]

    row = client.get("/instructions").json()["instructions"][0]
    assert (row["status"], row["consent_request_id"], row["runtime"], row["cwd"]) == (
        "asking", f"instruction-{first}", "scripted", str(tmp_path),
    )
    assert row["run"] == {
        "running": True, "exit_code": None,
        "said": f"[asking] instruction-{first}", "lines": [f"  [asking] instruction-{first}"],
    }

    # One act at a time: a second is recorded, and not acted on while the first waits.
    second = client.post("/instructions", json={"text": "and the hotend"}).json()
    assert second["acting"] is False
    assert second["says"].endswith(f"not acted on: A conversation or an act is already running, for '{first}'. One at a time.")

    instructions.answer(first, "approve")
    rows = {r["id"]: r for r in client.get("/instructions").json()["instructions"]}
    done = rows[first]
    assert (done["status"], done["exit_code"]) == ("done", 0)
    assert done["outcome_text"] == "The simulated scripted runtime ran nothing. It was asked: level the bed"
    assert rows[second["instruction"]["id"]]["status"] == "recorded"


@pytest.mark.parametrize(("response", "status"), [("hold", "refused"), ("expire", "unanswered")])
def test_a_hold_or_an_expiry_runs_nothing(client, monkeypatch, tmp_path, response, status):
    monkeypatch.setenv(qmcp.ENV, "simulated")
    monkeypatch.setenv(instructions.ENV_RUNTIME, "local")
    monkeypatch.setenv(instructions.ENV_CLONE, str(tmp_path))
    sent = client.post("/instructions", json={"text": "level the bed"}).json()
    instructions.answer(sent["instruction"]["id"], response)
    row = client.get("/instructions").json()["instructions"][0]
    assert (row["status"], row["outcome_text"]) == (status, None)
    with pytest.raises(ValueError, match="no consent is waiting"):
        instructions.answer(sent["instruction"]["id"], "approve")


def test_with_no_clone_the_act_stops_before_it_asks_and_says_why(client, monkeypatch):
    monkeypatch.setenv(qmcp.ENV, "simulated")
    monkeypatch.setenv(instructions.ENV_RUNTIME, "scripted")
    client.post("/instructions", json={"text": "level the bed"})
    row = client.get("/instructions").json()["instructions"][0]
    assert row["status"] == "recorded"
    run = row["run"]
    assert (run["running"], run["exit_code"], run["said"]) == (False, 0, "summary: Nothing ran.")
    assert any("no clone for 'apothecary' in qmcp's record yet" in line for line in run["lines"])


def test_the_clone_of_the_last_act_is_remembered(client, monkeypatch, tmp_path):
    monkeypatch.setenv(qmcp.ENV, "simulated")
    monkeypatch.setenv(instructions.ENV_RUNTIME, "scripted")
    monkeypatch.setenv(instructions.ENV_CLONE, str(tmp_path))
    first = client.post("/instructions", json={"text": "one"}).json()["instruction"]["id"]
    instructions.answer(first, "approve")
    monkeypatch.delenv(instructions.ENV_CLONE)
    client.post("/instructions", json={"text": "two"})
    row = client.get("/instructions").json()["instructions"][0]
    assert (row["text"], row["status"], row["cwd"]) == ("two", "asking", str(tmp_path))


def test_a_runtime_qmcp_does_not_declare_is_said(client, monkeypatch, tmp_path):
    monkeypatch.setenv(qmcp.ENV, "simulated")
    monkeypatch.setenv(instructions.ENV_RUNTIME, "gpt")
    monkeypatch.setenv(instructions.ENV_CLONE, str(tmp_path))
    sent = client.post("/instructions", json={"text": "level the bed"}).json()
    assert sent["acting"] is False
    assert sent["says"].endswith("not acted on: 'gpt' is not a runtime. The names are: ahp, claude-code, local, scripted.")


class Qmcp:
    """qmcp's HTTP API as its instruction routes answer, and every request it was sent."""

    def __init__(self, act_status=202, act_detail=None):
        self.sent = []
        self.rows = {}
        self.act_status = act_status
        self.act_detail = act_detail

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else None
        self.sent.append((request.method, request.url.path, dict(request.url.params), body))
        path = request.url.path
        if request.method == "POST" and path == "/v1/instructions":
            row = {
                "id": f"id-{len(self.rows)}", "text": body["text"], "project": body.get("project"),
                "source": body["source"], "status": "recorded", "created_at": "2026-11-28T12:00:00Z",
                "updated_at": "2026-11-28T12:00:00Z", "detail": {"rule": "stated"},
                "consent_request_id": None, "runtime": None, "cwd": None, "outcome_text": None,
                "exit_code": None, "acted_at": None, "declared": None,
            }
            self.rows[row["id"]] = row
            return httpx.Response(201, json=row)
        if request.method == "POST" and path.endswith("/act"):
            if self.act_status != 202:
                return httpx.Response(self.act_status, json={"detail": self.act_detail})
            return httpx.Response(202, json={"kind": "act", "request_id": path.split("/")[3], "running": True})
        if request.method == "GET" and path == "/v1/instructions":
            other = {**next(iter(self.rows.values())), "id": "other", "project": "qmcp"} if self.rows else None
            rows = list(self.rows.values())[::-1] + ([other] if other else [])
            return httpx.Response(200, json={"instructions": rows, "count": len(rows)})
        if request.method == "GET" and path == "/v1/instructions/voice":
            return httpx.Response(200, json={"running": False, "kind": None, "request_id": None, "exit_code": None, "output": []})
        return httpx.Response(404, json={"detail": "Not Found"})


def test_a_real_qmcp_is_sent_the_words_for_apothecary_and_one_run(monkeypatch, tmp_path):
    monkeypatch.setenv(instructions.ENV_RUNTIME, "claude-code")
    monkeypatch.setenv(instructions.ENV_CLONE, str(tmp_path))
    served = Qmcp()
    sent = instructions.send("level the bed", "http://127.0.0.1:3141/mcp", httpx.MockTransport(served))
    assert sent["acting"] is True
    assert sent["says"] == (
        "qmcp at http://127.0.0.1:3141 recorded instruction id-0 for apothecary, "
        "to be acted on once with claude-code after consent on qmcp's queue"
    )
    assert served.sent == [
        ("POST", "/v1/instructions", {}, {"text": "level the bed", "source": "page", "project": "apothecary"}),
        ("POST", "/v1/instructions/id-0/act", {}, {"runtime": "claude-code", "budget": 1, "cwd": str(tmp_path)}),
    ]
    listed = instructions.listed("http://127.0.0.1:3141", httpx.MockTransport(served))
    assert listed["state"] == "answering" and listed["says"] == "qmcp at http://127.0.0.1:3141 is answering"
    # Only apothecary's, and only the fields the page reads.
    assert [r["id"] for r in listed["instructions"]] == ["id-0"]
    assert set(listed["instructions"][0]) == set(instructions.FIELDS)


def test_with_no_clone_set_none_is_sent_and_qmcp_chooses(monkeypatch):
    monkeypatch.setenv(instructions.ENV_RUNTIME, "local")
    served = Qmcp()
    instructions.send("level the bed", "http://localhost:3141", httpx.MockTransport(served))
    assert served.sent[1][3] == {"runtime": "local", "budget": 1}


def test_a_busy_qmcp_leaves_it_recorded_and_says_so(monkeypatch):
    monkeypatch.setenv(instructions.ENV_RUNTIME, "local")
    served = Qmcp(409, "A conversation or an act is already running, for 'abc'. One at a time.")
    sent = instructions.send("level the bed", "http://127.0.0.1:3141", httpx.MockTransport(served))
    assert sent["acting"] is False
    assert sent["says"].endswith("not acted on: A conversation or an act is already running, for 'abc'. One at a time.")


def test_a_qmcp_that_refuses_the_record_is_said(monkeypatch):
    def refuse(request):
        return httpx.Response(404, json={"detail": "Not Found"})

    with pytest.raises(instructions.Refused, match=r"refused the instruction \(404\): Not Found"):
        instructions.send("level the bed", "http://127.0.0.1:3141", httpx.MockTransport(refuse))


def test_a_qmcp_that_does_not_answer_is_said(monkeypatch):
    def down(request):
        raise httpx.ConnectError("[Errno 111] Connection refused", request=request)

    with pytest.raises(instructions.Unavailable) as missing:
        instructions.send("level the bed", "http://127.0.0.1:3141", httpx.MockTransport(down))
    assert missing.value.state == "not answering"
    assert missing.value.says == "qmcp at http://127.0.0.1:3141 is not answering ([Errno 111] Connection refused)"
    listed = instructions.listed("http://127.0.0.1:3141", httpx.MockTransport(down))
    assert (listed["state"], listed["instructions"]) == ("not answering", [])


def test_the_page_carries_the_window_and_the_key():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    page = (root / "templates" / "fractal_viewer.html.j2").read_text(encoding="utf-8")
    ring = (root / "apothecary" / "static" / "ring.js").read_text(encoding="utf-8")
    assert "this.panels.register('instructions'" in page and "onAsk: async ({ text })" in page
    assert "post('/instructions', { text })" in page
    # Read before the query, so rad's typeQuery keeps its vectors.
    assert ring.index('e.key === "Enter" && (e.ctrlKey || e.metaKey)') < ring.index("this.readQuery(held")
