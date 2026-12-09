"""Instructions to qmcp: words typed in the ring, recorded by qmcp for apothecary.

qmcp's instruction loop takes a person's words for a project and records them;
recording runs nothing. Acting on one is a second request, which qmcp answers
by asking consent on its human queue and runs only on ``approve``, once, with
the runtime named, in the project's clone (qmcp's ``docs/integrations/voice.md``,
*An instruction is recorded, not run* and *Acting on an instruction*). This
module is apothecary's side of it: Ctrl+Enter in the ring sends the query
(``POST /instructions``), and the Instructions window lists what qmcp holds for
apothecary (``GET /instructions``).

Configured, never found, as the image models are (``finders/qmcp.py``):

- ``APOTHECARY_QMCP`` names qmcp. An address is loopback or refused; its scheme,
  host and port are where qmcp's HTTP server answers. ``simulated`` is the
  in-process loop below. Unset (or ``off``), nothing is sent.
- ``APOTHECARY_QMCP_RUNTIME`` names the runtime qmcp acts with (``local``,
  ``claude-code``, ``ahp``, ``scripted``). Unset, an instruction is recorded and
  nothing is asked to act on it: qmcp defaults no runtime, and neither does this.
- ``APOTHECARY_QMCP_CLONE`` is the clone the act runs in. Unset, none is sent,
  and qmcp takes the clone apothecary's last act ran in, or says it has none.

An act is issued against one run (``BUDGET``). apothecary answers no consent:
a person answers it on qmcp's queue, where every approval is answered.
"""

from __future__ import annotations

import os
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx

from .finders.qmcp import (
    ANSWERING,
    ENV,
    NOT_ANSWERING,
    NOT_CONFIGURED,
    REFUSED_ADDRESS,
    configured,
)
from .stays_local import is_loopback

ENV_RUNTIME = "APOTHECARY_QMCP_RUNTIME"
ENV_CLONE = "APOTHECARY_QMCP_CLONE"

# What every instruction sent from here is recorded as: a page's words, for apothecary.
PROJECT = "apothecary"
SOURCE = "page"
# Runs an act may make. One: the consent a person gives is for one run.
BUDGET = 1
# Seconds qmcp has to answer one request; recording and starting an act are quick.
DEADLINE_S = 4.0
# How many of qmcp's newest instructions are read for apothecary's, and how many of the
# last act's printed lines are carried with the instruction it was started on.
LISTED = 50
LINES = 12
# Where an instruction can be, as qmcp's rows say it, and the ones that are still going.
STATUSES = (
    "recorded",
    "unresolved",
    "asking",
    "consented",
    "refused",
    "unanswered",
    "acting",
    "done",
    "failed",
)
GOING = frozenset({"asking", "consented", "acting"})
# The runtimes qmcp declares (qmcp.integrations.agents.runtime_names()), for the simulated
# loop; a real qmcp says its own.
RUNTIMES = ("ahp", "claude-code", "local", "scripted")
# A row's fields that the page reads, as qmcp names them.
FIELDS = (
    "id",
    "text",
    "project",
    "source",
    "status",
    "created_at",
    "updated_at",
    "consent_request_id",
    "runtime",
    "cwd",
    "outcome_text",
    "exit_code",
    "acted_at",
)


class Unavailable(RuntimeError):
    """qmcp is not there to send to: not configured, refused, or not answering."""

    def __init__(self, state: str, says: str):
        super().__init__(says)
        self.state = state
        self.says = says


class Refused(RuntimeError):
    """qmcp answered, and not with what was asked for: a refusal, or another shape."""


def runtime() -> Optional[str]:
    return os.environ.get(ENV_RUNTIME, "").strip() or None


def clone() -> Optional[str]:
    return os.environ.get(ENV_CLONE, "").strip() or None


def short(instruction_id: str) -> str:
    """An instruction's id as a person reads it: its first eight characters."""
    return str(instruction_id)[:8]


def view(row: Dict[str, Any]) -> Dict[str, Any]:
    """The fields of a qmcp row the page reads; a row without an id or a status is not one."""
    if not isinstance(row, dict) or not row.get("id") or row.get("status") not in STATUSES:
        raise Refused(f"qmcp answered an instruction malformed: {str(row)[:200]}")
    return {key: row.get(key) for key in FIELDS}


def _detail(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text[:200] or response.reason_phrase
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, str):
        return detail
    return str(detail if detail is not None else body)[:200]


class HttpLoop:
    """qmcp's instruction loop at an address on this machine, over its HTTP API."""

    def __init__(self, address: str, transport: Optional[httpx.BaseTransport] = None):
        parsed = urlparse(address)
        self.address = address
        self.base = f"{parsed.scheme}://{parsed.netloc}"
        self.transport = transport

    def named(self) -> str:
        return f"qmcp at {self.base}"

    def _call(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        try:
            with httpx.Client(
                base_url=self.base, timeout=DEADLINE_S, trust_env=False, transport=self.transport
            ) as client:
                return client.request(method, path, **kwargs)
        except httpx.TimeoutException:
            raise Unavailable(
                NOT_ANSWERING,
                f"{self.named()} is not answering (no answer within {DEADLINE_S:g} s)",
            ) from None
        except httpx.HTTPError as down:
            raise Unavailable(NOT_ANSWERING, f"{self.named()} is not answering ({down})") from None

    def _json(self, response: httpx.Response, asked: str) -> Any:
        if response.status_code >= 400:
            raise Refused(
                f"{self.named()} refused {asked} ({response.status_code}): {_detail(response)}"
            )
        try:
            return response.json()
        except ValueError:
            raise Refused(f"{self.named()} answered {asked} with something not JSON") from None

    def record(self, text: str) -> Dict[str, Any]:
        response = self._call(
            "POST", "/v1/instructions", json={"text": text, "source": SOURCE, "project": PROJECT}
        )
        return view(self._json(response, "the instruction"))

    def act(self, instruction_id: str, runtime_name: str, cwd: Optional[str]) -> Dict[str, Any]:
        """Ask qmcp to act on one, once: ``{started, why}``. A refusal to start one -- another
        act running, a runtime it does not declare -- is said, and the instruction stays
        recorded."""
        body: Dict[str, Any] = {"runtime": runtime_name, "budget": BUDGET}
        if cwd:
            body["cwd"] = cwd
        response = self._call("POST", f"/v1/instructions/{instruction_id}/act", json=body)
        if response.status_code == 202:
            return {"started": True, "why": None}
        if response.status_code in (409, 422):
            return {"started": False, "why": _detail(response)}
        self._json(response, "acting on it")
        return {"started": False, "why": f"it answered {response.status_code}"}

    def rows(self) -> List[Dict[str, Any]]:
        response = self._call("GET", "/v1/instructions", params={"limit": LISTED})
        listed = self._json(response, "the instructions")
        rows = listed.get("instructions") if isinstance(listed, dict) else None
        if not isinstance(rows, list):
            raise Refused(f"{self.named()} answered the instructions malformed")
        return [
            view(row) for row in rows if isinstance(row, dict) and row.get("project") == PROJECT
        ]

    def run(self) -> Dict[str, Any]:
        """What qmcp's one conversation or act is doing, and how the last one ended."""
        response = self._call("GET", "/v1/instructions/voice")
        ran = self._json(response, "its run")
        if not isinstance(ran, dict):
            raise Refused(f"{self.named()} answered its run malformed")
        return ran


class SimulatedLoop:
    """qmcp's instruction loop in process, as qmcp's routes answer it.

    It records, and an act asks consent on a queue of its own that nothing on the page
    answers: ``answer`` is the person at qmcp's queue, for the tests and the walkthrough.
    Approved, its runtime runs nothing and says so. Modes are the image models' simulated
    qmcp's: ``down`` and ``slow`` do not answer, ``broken`` answers malformed, and
    ``empty`` (no vision model) records as the answering one does.
    """

    def __init__(self, mode: str = ""):
        from .finders.simulated import MODES

        if mode not in MODES:
            raise ValueError(
                f"no simulated qmcp mode {mode!r}; have {', '.join(m or '(none)' for m in MODES)}"
            )
        self.mode = mode

    def named(self) -> str:
        return f"the simulated qmcp ({self.mode})" if self.mode else "the simulated qmcp"

    def _answering(self) -> None:
        if self.mode == "down":
            raise Unavailable(
                NOT_ANSWERING, f"{self.named()} is not answering (connection refused)"
            )
        if self.mode == "slow":
            raise Unavailable(
                NOT_ANSWERING,
                f"{self.named()} is not answering (no answer within {DEADLINE_S:g} s)",
            )

    def record(self, text: str) -> Dict[str, Any]:
        self._answering()
        if self.mode == "broken":
            return view({"recorded": text})
        now = _now()
        row = {
            "id": str(uuid.uuid4()),
            "text": text.strip(),
            "project": PROJECT,
            "source": SOURCE,
            "status": "recorded",
            "created_at": now,
            "updated_at": now,
            **{
                key: None
                for key in FIELDS
                if key
                not in ("id", "text", "project", "source", "status", "created_at", "updated_at")
            },
        }
        with _LOCK:
            _ROWS[row["id"]] = row
        return view(row)

    def act(self, instruction_id: str, runtime_name: str, cwd: Optional[str]) -> Dict[str, Any]:
        self._answering()
        with _LOCK:
            row = _ROWS.get(instruction_id)
            if row is None:
                raise Refused(
                    f"{self.named()} refused acting on it (404): Instruction '{instruction_id}' not found"
                )
            if runtime_name not in RUNTIMES:
                return {
                    "started": False,
                    "why": f"{runtime_name!r} is not a runtime. The names are: {', '.join(RUNTIMES)}.",
                }
            busy = next((r for r in _ROWS.values() if r["status"] in GOING), None)
            if busy is not None:
                return {
                    "started": False,
                    "why": f"A conversation or an act is already running, for '{busy['id']}'. One at a time.",
                }
            # The clone: the one given, else the one apothecary's last act ran in, as qmcp
            # chooses it; with neither, the act stops and the row is left recorded.
            remembered = next(
                (
                    r["cwd"]
                    for r in sorted(_ROWS.values(), key=lambda r: r["acted_at"] or "", reverse=True)
                    if r["cwd"]
                ),
                None,
            )
            where = cwd or remembered
            _RUN.clear()
            _RUN.update({"kind": "act", "request_id": instruction_id, "started_at": _now()})
            if where is None:
                # As qmcp's act command ends then: its row unmoved, the reason, and its summary.
                _RUN.update(
                    {
                        "running": False,
                        "exit_code": 0,
                        "output": [
                            f"  {instruction_id}  recorded  stages: instruction > clone",
                            f"      no clone for {PROJECT!r} in qmcp's record yet; pass --cwd <path to the"
                            " project's clone>, and it is remembered for the project's later instructions.",
                            "  summary: Nothing ran.",
                        ],
                    }
                )
                return {"started": True, "why": None}
            row.update(
                {
                    "status": "asking",
                    "consent_request_id": f"instruction-{instruction_id}",
                    "runtime": runtime_name,
                    "cwd": where,
                    "updated_at": _now(),
                }
            )
            _RUN.update(
                {
                    "running": True,
                    "exit_code": None,
                    "output": [f"  [asking] instruction-{instruction_id}"],
                }
            )
        return {"started": True, "why": None}

    def rows(self) -> List[Dict[str, Any]]:
        self._answering()
        with _LOCK:
            rows = sorted(_ROWS.values(), key=lambda r: r["created_at"], reverse=True)
            return [view(row) for row in rows[:LISTED]]

    def run(self) -> Dict[str, Any]:
        self._answering()
        with _LOCK:
            if not _RUN:
                return {
                    "running": False,
                    "kind": None,
                    "request_id": None,
                    "exit_code": None,
                    "output": [],
                    "started_at": None,
                }
            return dict(_RUN, output=list(_RUN.get("output", [])))


# The simulated loop's rows and its one run, kept for the life of the process, as a qmcp
# server keeps its database for its own.
_LOCK = threading.Lock()
_ROWS: Dict[str, Dict[str, Any]] = {}
_RUN: Dict[str, Any] = {}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def answer(instruction_id: str, response: str) -> Dict[str, Any]:
    """The person at the simulated qmcp's queue: ``approve``, ``hold``, or ``expire`` (nobody
    answered in time). Approved, the simulated runtime runs nothing and says what it was
    asked. Answers a consent that is waiting, and nothing else."""
    with _LOCK:
        row = _ROWS.get(instruction_id)
        if row is None or row["status"] != "asking":
            raise ValueError(f"no consent is waiting for instruction {instruction_id!r}")
        now = _now()
        asked = list(_RUN.get("output", []))
        if response == "approve":
            said = (
                f"The simulated {row['runtime']} runtime ran nothing. It was asked: {row['text']}"
            )
            row.update(
                {
                    "status": "done",
                    "outcome_text": said,
                    "exit_code": 0,
                    "acted_at": now,
                    "updated_at": now,
                }
            )
            _RUN.update(
                {
                    "running": False,
                    "exit_code": 0,
                    "output": [*asked, f"      {said}", "  summary: Done."],
                }
            )
        elif response in ("hold", "expire"):
            why = (
                "the consent was answered 'hold'; nothing ran"
                if response == "hold"
                else "nobody answered the consent before it expired; nothing ran"
            )
            row.update(
                {
                    "status": "refused" if response == "hold" else "unanswered",
                    "acted_at": now,
                    "updated_at": now,
                }
            )
            _RUN.update(
                {
                    "running": False,
                    "exit_code": 0,
                    "output": [
                        *asked,
                        f"      {why}",
                        f"  summary: {'Held. ' if response == 'hold' else ''}Nothing ran.",
                    ],
                }
            )
        else:
            raise ValueError(f"the consent's options are approve and hold, not {response!r}")
        return view(row)


def forget_simulated() -> None:
    """The simulated loop as a fresh process has it: no rows, no run."""
    with _LOCK:
        _ROWS.clear()
        _RUN.clear()


def connect(address: Optional[str] = None, transport: Optional[httpx.BaseTransport] = None):
    """The loop configured: a ``SimulatedLoop`` or an ``HttpLoop``; ``Unavailable`` when
    there is none to send to."""
    address = configured() if address is None else address.strip()
    if address in ("", "off"):
        raise Unavailable(NOT_CONFIGURED, f"qmcp is not configured ({ENV}): nothing was sent")
    if address == "simulated" or address.startswith("simulated:"):
        try:
            return SimulatedLoop(address.partition(":")[2])
        except ValueError as unknown:
            raise Unavailable(REFUSED_ADDRESS, str(unknown)) from None
    parsed = urlparse(address)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise Unavailable(
            REFUSED_ADDRESS, f"{address!r} is not an address qmcp's HTTP server answers at"
        )
    if not is_loopback(parsed.hostname):
        raise Unavailable(
            REFUSED_ADDRESS,
            f"qmcp at {address} is not on this machine: nothing is sent off the device",
        )
    return HttpLoop(address, transport=transport)


def send(
    text: str, address: Optional[str] = None, transport: Optional[httpx.BaseTransport] = None
) -> Dict[str, Any]:
    """Record ``text`` with qmcp for apothecary and, with a runtime named, ask qmcp to act
    on it once: ``{instruction, acting, says}``. ``acting`` is whether qmcp started the act,
    which asks consent before it runs anything."""
    loop = connect(address, transport)
    row = loop.record(text)
    named = runtime()
    head = f"{loop.named()} recorded instruction {short(row['id'])} for {PROJECT}"
    if named is None:
        return {
            "instruction": row,
            "acting": False,
            "says": f"{head}; nothing is acted on ({ENV_RUNTIME} names no runtime)",
        }
    started = loop.act(row["id"], named, clone())
    if not started["started"]:
        return {
            "instruction": row,
            "acting": False,
            "says": f"{head}, not acted on: {started['why']}",
        }
    return {
        "instruction": row,
        "acting": True,
        "says": f"{head}, to be acted on once with {named} after consent on qmcp's queue",
    }


def listed(
    address: Optional[str] = None, transport: Optional[httpx.BaseTransport] = None
) -> Dict[str, Any]:
    """What qmcp holds for apothecary, newest first, and how its last act ended:
    ``{state, says, runtime, clone, instructions}``. Each instruction an act was last
    started on carries ``run``: whether it is running, its exit code, its last line (qmcp's
    summary, once it has ended) and its last ``LINES`` lines, which are the only word of an
    act that ended before it asked (no clone): its row is left as it was."""
    base = {"runtime": runtime(), "clone": clone(), "instructions": []}
    try:
        loop = connect(address, transport)
        rows = loop.rows()
        ran = loop.run()
    except Unavailable as missing:
        return {"state": missing.state, "says": missing.says, **base}
    except Refused as refused:
        return {"state": NOT_ANSWERING, "says": str(refused), **base}
    if ran.get("kind") == "act" and ran.get("request_id"):
        output = ran.get("output") or []
        for row in rows:
            if row["id"] == ran["request_id"]:
                lines = [str(line).rstrip() for line in output[-LINES:]]
                row["run"] = {
                    "running": bool(ran.get("running")),
                    "exit_code": ran.get("exit_code"),
                    "said": lines[-1].strip() if lines else None,
                    "lines": lines,
                }
    return {
        "state": ANSWERING,
        "says": f"{loop.named()} is answering",
        **base,
        "instructions": rows,
    }
