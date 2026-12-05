"""The members this server drives: joe and alfred, each from a window of its own.

A member beside the hub keeps its own settings and its own routes for them; a plugin here
knows one member's -- where its state is, what it can be told to keep, how it is started
and stopped following the hub, and where its token goes -- and answers the page in one
shape (``state``): whether the member answers, whether it follows the hub, what its state
says in words, each choice it keeps with the options it can take, its token as whether
one is set, and what can be done. The page draws every member's window from that shape
(static/widgets/member.js), so a member's window is the same window whichever member.

The member is asked from this server, never from the page: joe refuses a page from
another origin than its own, and alfred is read by no page. What this server forwards it
forwards only from a page of its own (``routes/family_plugins.py``), so a page from
another origin on this machine cannot have joe listen through it.

**The token goes from the hub to the member.** ``hand_token`` makes the member a new one
(``roster.rekey``) and gives it straight to the member, which keeps it; neither the page
nor this answer ever holds it. The one the member held stops working, as New token in
Members does. A member that does not answer is asked first, so no token is made that
cannot be handed.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import quote

import httpx

from . import beside, roster

TIMEOUT = 5.0


class Unknown(LookupError):
    """No member of that name has a window here."""


class MemberSaid(RuntimeError):
    """The member answered, and refused: ``status`` and its words."""

    def __init__(self, status: int, words: str) -> None:
        super().__init__(words)
        self.status = status


class MemberDown(RuntimeError):
    """The member did not answer at all."""


def _client(base: str) -> httpx.Client:
    """How a member is asked: a fresh client at its address. Tests put a member's app here."""
    return httpx.Client(base_url=base, timeout=TIMEOUT)


def _words(answer: httpx.Response) -> str:
    try:
        body = answer.json()
    except ValueError:
        return answer.text[:300] or answer.reason_phrase
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, str):
        return detail
    if isinstance(body, dict) and isinstance(body.get("error"), str):
        return body["error"]
    return answer.reason_phrase


def _ask(client: httpx.Client, method: str, path: str, body: Any = None) -> Any:
    """``method`` on the member's ``path``. A write says it is JSON whether or not it has
    a body: alfred refuses one that does not (415), as no page of another site can send
    that type without a preflight it never answers."""
    try:
        if body is not None:
            answer = client.request(method, path, json=body)
        elif method == "GET":
            answer = client.request(method, path)
        else:
            answer = client.request(method, path, headers={"Content-Type": "application/json"})
    except httpx.HTTPError as exc:
        base = str(client.base_url).rstrip("/")
        raise MemberDown(f"nothing answers at {base} ({type(exc).__name__})") from exc
    if answer.status_code >= 400:
        raise MemberSaid(answer.status_code, _words(answer))
    try:
        return answer.json()
    except ValueError:
        return {}


# --- each member's plugin ------------------------------------------------------------------


@dataclass(frozen=True)
class Choice:
    """One setting a member keeps, offered as options: ``key`` names an option to the
    page, ``value`` is what the member is sent for it."""

    name: str
    label: str
    value: Optional[str]  # the key of the option kept, or None
    came_from: Optional[str]
    options: List[Dict[str, Any]]

    def said(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "label": self.label,
            "value": self.value,
            "from": self.came_from,
            "options": [{"key": o["key"], "label": o["label"]} for o in self.options],
        }


@dataclass(frozen=True)
class Plugin:
    """What one member's window drives, in that member's own routes."""

    name: str
    # Its routes: its state, its settings (GET and PUT), its token (PUT and DELETE), and
    # starting and stopping its following of the hub.
    state_path: str
    settings_path: str
    token_path: str
    start_path: str
    stop_path: str
    start_label: str
    stop_label: str
    following: Callable[[Dict[str, Any]], bool]
    lines: Callable[[Dict[str, Any]], List[str]]
    choices: Callable[[httpx.Client, Dict[str, Any]], List[Choice]]
    # What it made, previewed in its window: ``{"title", "lines", "timeline"}``, the
    # timeline a job's to scrub (``_alfred_timeline``) or None.
    preview: Callable[[httpx.Client, Dict[str, Any]], Dict[str, Any]]
    # A check a person runs from its window and its label, answered in a sentence; None
    # for a member with none.
    test: Optional[Callable[[httpx.Client, Dict[str, Any]], str]] = None
    test_label: Optional[str] = None


def _yes_no(name: str, label: str, settings: Dict[str, Any]) -> Choice:
    kept = settings.get(name)
    return Choice(
        name,
        label,
        None if kept is None else ("yes" if kept else "no"),
        (settings.get("from") or {}).get(name),
        [
            {"key": "yes", "label": "yes", "value": True},
            {"key": "no", "label": "no", "value": False},
        ],
    )


# joe: a microphone at a machine, heard while that machine's job runs (joe's
# /api/workshop/*; joe-listen's api.py).


def _machine_key(machine: Any) -> Optional[str]:
    if not isinstance(machine, dict):
        return None
    return machine.get("path") or machine.get("identity") or machine.get("port")


def _joe_choices(client: httpx.Client, settings: Dict[str, Any]) -> List[Choice]:
    machines = (_ask(client, "GET", "/api/workshop/machines") or {}).get("machines") or []
    devices = (_ask(client, "GET", "/api/voice/devices") or {}).get("devices") or []
    machine_options = [{"key": "", "label": "every machine", "value": None}] + [
        {
            "key": _machine_key(m),
            "label": " ".join(
                filter(
                    None, [m.get("path") or m.get("identity"), m.get("port") and f"({m['port']})"]
                )
            ),
            "value": m,
        }
        for m in machines
        if isinstance(m, dict) and _machine_key(m)
    ]
    device_options = [{"key": "", "label": "the default microphone", "value": None}] + [
        {
            "key": d["name"],
            "label": d["name"] + (" (default)" if d.get("default") else ""),
            "value": {"index": d.get("index"), "name": d["name"], "hostapi": d.get("hostapi")},
        }
        for d in devices
        if isinstance(d, dict) and isinstance(d.get("name"), str)
    ]
    kept_machine = settings.get("machine")
    kept_device = settings.get("device")
    # What is kept and is not among the options now (a machine with no job yet, a
    # microphone unplugged) is still offered, as kept.
    if _machine_key(kept_machine) and not any(
        o["key"] == _machine_key(kept_machine) for o in machine_options
    ):
        machine_options.append(
            {
                "key": _machine_key(kept_machine),
                "label": f"{_machine_key(kept_machine)} (kept)",
                "value": kept_machine,
            }
        )
    device_name = kept_device.get("name") if isinstance(kept_device, dict) else None
    if device_name and not any(o["key"] == device_name for o in device_options):
        device_options.append(
            {
                "key": device_name,
                "label": f"{device_name} (kept, not found now)",
                "value": kept_device,
            }
        )
    came = settings.get("from") or {}
    return [
        Choice(
            "machine",
            "At the machine",
            _machine_key(kept_machine) or "",
            came.get("machine"),
            machine_options,
        ),
        Choice("device", "Microphone", device_name or "", came.get("device"), device_options),
        _yes_no("start", "Listens when joe starts", settings),
    ]


def _joe_lines(state: Dict[str, Any]) -> List[str]:
    following = state.get("following") or {}
    listening = state.get("listening") or {}
    counts = (state.get("posting") or {}).get("counts") or {}
    said = []
    if not state.get("started"):
        said.append("not started: it neither follows the hub nor listens")
    elif following.get("connected"):
        said.append(f"following the hub at {state.get('hub')}")
    else:
        said.append(f"not following the hub: {following.get('error') or 'connecting'}")
    said.append(
        "listening" if listening.get("on") else f"not listening: {listening.get('why') or 'off'}"
    )
    said.append(
        f"{counts.get('windows', 0)} windows heard, {counts.get('posted', 0)} posted, "
        f"{counts.get('accepted', 0)} taken, {counts.get('refused', 0)} refused, "
        f"{counts.get('failed', 0)} failed"
    )
    jobs = state.get("jobs") or []
    if jobs:
        said.append(f"{len(jobs)} jobs heard of")
    return said


def _decibels(level: Any) -> str:
    return (
        f"{20 * math.log10(level):.1f} dBFS"
        if isinstance(level, (int, float)) and level > 0
        else "silence"
    )


def _joe_preview(client: httpx.Client, state: Dict[str, Any]) -> Dict[str, Any]:
    """The last window joe heard of a job, and whether the hub took what it said."""
    heard, last = state.get("heard"), state.get("last_observation")
    said: List[str] = []
    if isinstance(heard, dict):
        measures = heard.get("heard") if isinstance(heard.get("heard"), dict) else {}
        stage = f", {heard['stage']}" if heard.get("stage") else ""
        said.append(
            f"window {heard.get('window')} of {heard.get('job')} at {heard.get('at')}{stage}"
        )
        if measures:
            said.append(
                f"level {measures.get('rms_db')} dB, peak {measures.get('peak_db')} dB, "
                f"loudest at {measures.get('dominant_hz')} Hz, {measures.get('onsets', 0)} onsets"
            )
        if heard.get("said"):
            said.append(f"it said: {heard['said']}")
    else:
        said.append("nothing heard yet: joe listens while a job runs on its machine")
    if isinstance(last, dict):
        if last.get("accepted"):
            said.append(f"the hub took it ({last.get('status')})")
        else:
            said.append(f"the hub did not take it: {last.get('detail') or last.get('status')}")
    return {"title": "What joe heard last", "lines": said, "timeline": None}


def _joe_test(client: httpx.Client, settings: Dict[str, Any]) -> str:
    """One second from the microphone joe keeps, found by its name and host API as the
    inputs are now -- they are renumbered as one is plugged in or out -- and how loud it
    was; nothing is kept. joe refuses while its listener holds the microphone."""
    kept = settings.get("device")
    query = "/api/voice/level?duration=1"
    if isinstance(kept, dict):
        devices = (_ask(client, "GET", "/api/voice/devices") or {}).get("devices") or []
        now = next(
            (
                d
                for d in devices
                if d.get("name") == kept.get("name") and d.get("hostapi") == kept.get("hostapi")
            ),
            None,
        )
        if now is None:
            return f"{kept.get('name')} is not among joe's inputs now: plug it in"
        query += f"&device={now['index']}"
    level = _ask(client, "POST", query)
    if level.get("silent"):
        return f"{level.get('name')} heard nothing: the wrong input, or muted"
    return f"{level.get('name')}: peak {_decibels(level.get('peak'))}, level {_decibels(level.get('rms'))}"


JOE = Plugin(
    name="joe",
    state_path="/api/workshop",
    settings_path="/api/workshop/settings",
    token_path="/api/workshop/token",
    start_path="/api/workshop/start",
    stop_path="/api/workshop/stop",
    start_label="Start listening",
    stop_label="Stop listening",
    following=lambda state: bool(state.get("started")),
    lines=_joe_lines,
    choices=_joe_choices,
    preview=_joe_preview,
    test=_joe_test,
    test_label="Test the microphone",
)


# alfred: what a camera saw of a machine's jobs, read from the hub (alfred's /workshop).


def _alfred_choices(client: httpx.Client, settings: Dict[str, Any]) -> List[Choice]:
    return [_yes_no("start", "Follows when alfred starts", settings)]


def _alfred_lines(state: Dict[str, Any]) -> List[str]:
    said = []
    if not state.get("following"):
        said.append("not following the hub")
    elif state.get("reachable"):
        said.append(f"following the hub at {state.get('hub')}")
    else:
        said.append(
            f"not reaching the hub: {state.get('last_error') or state.get('problem') or 'not yet'}"
        )
    # alfred lists each job it watched, as a record of its own; the window counts them.
    jobs = state.get("jobs")
    count = len(jobs) if isinstance(jobs, list) else 0
    said.append(
        f"{count} jobs, {state.get('recordings_known', 0)} recordings, "
        f"{state.get('pictures_known', 0)} pictures known; {state.get('faults', 0)} faults"
    )
    if state.get("problem"):
        said.append(f"its problem: {state['problem']}")
    return said


# A job's timeline, as alfred's window scrubs it: the hub's pictures from a little before
# the job to a while after it, at most so many (taken evenly, the first and last kept),
# drawn at the size the timeline shows, each also whole (``full``) for a closer look.
TIMELINE_BEFORE_S = 120.0
TIMELINE_AFTER_S = 600.0
TIMELINE_MOST = 240
TIMELINE_PX = 480


def _plural(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def _seconds_between(start: Any, at: Any) -> Optional[float]:
    try:
        return (
            datetime.fromisoformat(str(at)) - datetime.fromisoformat(str(start))
        ).total_seconds()
    except (TypeError, ValueError):
        return None


def _evenly(items: List[Any], most: int) -> List[Any]:
    if len(items) <= most:
        return items
    step = (len(items) - 1) / (most - 1)
    return [items[round(n * step)] for n in range(most)]


def _alfred_timeline(
    job: Dict[str, Any], report: Dict[str, Any], timeline: Dict[str, Any]
) -> Dict[str, Any]:
    """The job as a timeline, by its seconds from the start: its stages as alfred's
    report has them, and the hub's pictures along it, each with its stage and where it
    falls (before, during, after)."""
    start = job.get("started_at")
    length = job.get("seconds") if isinstance(job.get("seconds"), (int, float)) else None
    stages = []
    for stage in report.get("stages") or []:
        if not isinstance(stage, dict):
            continue
        since, until = (
            _seconds_between(start, stage.get("from")),
            _seconds_between(start, stage.get("until")),
        )
        if since is not None:
            stages.append({"stage": stage.get("stage"), "from_s": since, "until_s": until})
    shots = []
    for entry in timeline.get("entries") or []:
        if not (
            isinstance(entry, dict)
            and entry.get("kind") == "picture"
            and entry.get("source") == "apothecary.pictures"
            and entry.get("path")
        ):
            continue
        offset = entry.get("offset_seconds")
        if not isinstance(offset, (int, float)):
            offset = _seconds_between(start, entry.get("at"))
        if offset is None or offset < -TIMELINE_BEFORE_S:
            continue
        if length is not None and offset > length + TIMELINE_AFTER_S:
            continue
        path = quote(entry["path"], safe="/")
        shots.append(
            {
                "src": f"/photos/pictures/file?path={path}&px={TIMELINE_PX}",
                "full": f"/photos/pictures/file?path={path}",
                "at": entry.get("at"),
                "offset_s": round(float(offset), 1),
                "position": entry.get("position"),
                "stage": entry.get("stage"),
            }
        )
    shots.sort(key=lambda shot: shot["offset_s"])
    return {
        "started_at": start,
        "seconds": length,
        "stages": stages,
        "pictures": _evenly(shots, TIMELINE_MOST),
    }


def _alfred_preview(client: httpx.Client, state: Dict[str, Any]) -> Dict[str, Any]:
    """The newest job alfred watched -- a running one first, as alfred lists them -- what
    its report counts, and the job as a timeline of the hub's pictures to scrub."""
    jobs = [job for job in state.get("jobs") or [] if isinstance(job, dict) and job.get("id")]
    if not jobs:
        return {"title": "alfred's latest job", "lines": ["no job watched yet"], "timeline": None}
    job = jobs[0]
    where = quote(str(job["id"]), safe="")
    report = _ask(client, "GET", f"/workshop/jobs/{where}/report")
    timeline = _ask(client, "GET", f"/workshop/jobs/{where}/timeline")
    outcome = "running" if job.get("running") else (job.get("outcome") or "ended")
    seconds = job.get("seconds")
    took = f", {round(seconds)} s" if isinstance(seconds, (int, float)) else ""
    pictures = report.get("pictures") if isinstance(report.get("pictures"), dict) else {}
    recordings = report.get("recordings") if isinstance(report.get("recordings"), dict) else None
    said = [
        f"{job.get('part') or job.get('kind')} on {job.get('machine')}: {outcome}{took}",
        f"{_plural(report.get('stages_total', 0), 'stage', 'stages')}; pictures "
        f"{pictures.get('during', 0)} during, {pictures.get('before', 0)} before, "
        f"{pictures.get('after', 0)} after",
        f"{_plural(len(report.get('gaps') or []), 'stretch', 'stretches')} with no picture",
        (
            f"recorded {round(recordings.get('seconds') or 0)} s from "
            f"{_plural(len(recordings.get('cameras') or {}), 'camera', 'cameras')}"
            if recordings is not None
            else f"recordings not read: {report.get('recordings_unread') or 'the hub keeps none'}"
        ),
    ]
    return {
        "title": f"alfred's latest job, {job['id']}",
        "lines": said,
        "timeline": _alfred_timeline(job, report, timeline),
    }


ALFRED = Plugin(
    name="alfred",
    state_path="/workshop",
    settings_path="/workshop/settings",
    token_path="/workshop/token",
    start_path="/workshop/start",
    stop_path="/workshop/stop",
    start_label="Start following",
    stop_label="Stop following",
    following=lambda state: bool(state.get("following")),
    lines=_alfred_lines,
    choices=_alfred_choices,
    preview=_alfred_preview,
)


PLUGINS: Dict[str, Plugin] = {plugin.name: plugin for plugin in (JOE, ALFRED)}


# --- what the routes answer ----------------------------------------------------------------


def _plugin(name: str) -> Plugin:
    plugin = PLUGINS.get(name)
    if plugin is None:
        raise Unknown(f"no member's window is named {name}: {', '.join(PLUGINS)}")
    return plugin


def _row(name: str) -> Optional[Dict[str, Any]]:
    try:
        return next((row for row in roster.listing() if row["name"] == name), None)
    except roster.Refused:
        return None


def _address(row: Optional[Dict[str, Any]]) -> Optional[str]:
    address = (row or {}).get("address")
    return address if isinstance(address, str) and address.startswith("http") else None


# What a member told the hub of a job, as its window shows it: the newest so many.
TOLD_MOST = 8


def told(name: str) -> Optional[Dict[str, Any]]:
    """What the member told the hub of the newest job it spoke of (its observations of
    the ``jobs`` surface, ``surfaces.contributed``), newest first, each in its own words
    (``said``), and that job as the hub has it now: its part, its stage -- ``parked``
    among them -- how far it is, running or how it ended. None for a member that told
    the hub nothing. The hub's own record: said even while the member is down."""
    from .. import jobs as kept_jobs
    from .. import surfaces

    found = surfaces.contributed({"surface": "jobs", "by": name}).get("observations") or []
    if not found:
        return None
    key = found[0].get("key")
    job = kept_jobs.get(key) if key else None
    detail = (job.detail or {}) if job is not None else {}
    items = []
    for seen in [o for o in found if o.get("key") == key][:TOLD_MOST]:
        body = seen.get("body") if isinstance(seen.get("body"), dict) else {}
        items.append(
            {
                "at": seen.get("at"),
                "stage": body.get("stage"),
                "kind": body.get("kind") or body.get("format"),
                "said": body.get("said") or body.get("summary") or "said nothing in words",
            }
        )
    return {
        "job": {
            "id": key,
            "part": job.part.path if job is not None and job.part is not None else None,
            "running": bool(job.running) if job is not None else None,
            "stage": detail.get("stage"),
            "progress": job.progress if job is not None else None,
            "outcome": job.outcome if job is not None else None,
        },
        "items": items,
    }


def state(name: str) -> Dict[str, Any]:
    """The member's window as it stands: never raises for a member down, says it."""
    plugin = _plugin(name)
    row = _row(name)
    url = _address(row)
    said: Dict[str, Any] = {
        "name": name,
        "url": url,
        "page": (row or {}).get("page"),
        "in_table": row is not None,
        "hub_holds_its_token": bool((row or {}).get("token")),
        "process": beside.status().get(name),
        "services": _services_of(name),
        "told": told(name),
        "preview": None,
        "reachable": False,
        "error": None,
        "following": False,
        "lines": [],
        "choices": [],
        "token": {"set": False, "from": None},
        "problems": [],
        "actions": {
            "start": plugin.start_label,
            "stop": plugin.stop_label,
            **({"test": plugin.test_label} if plugin.test else {}),
        },
    }
    if row is None:
        said["error"] = (
            f"the family's table names no {name}. {name} is a program of its own, which this "
            f"server reaches by the table, family.json in its state folder: `apothecary family "
            f"add {name} URL` names one that is running, and docs/family.md has the table"
        )
        return said
    if url is None:
        said["error"] = (
            f"the family's table names no address for {name}. {name} is a program of its own, "
            "and its `start` or `members` entry in family.json, in this server's state folder, "
            "gives its address: docs/family.md has the table"
        )
        return said
    with _client(url) as client:
        try:
            member_state = _ask(client, "GET", plugin.state_path)
            settings = _ask(client, "GET", plugin.settings_path)
            choices = plugin.choices(client, settings)
        except (MemberDown, MemberSaid) as exc:
            said["error"] = str(exc) if isinstance(exc, MemberDown) else f"it refused: {exc}"
            return said
        # Its preview is what it made: a member that answers but cannot show it says why.
        try:
            preview = plugin.preview(client, member_state)
        except (MemberDown, MemberSaid) as exc:
            preview = {"title": "its preview", "lines": [f"not shown: {exc}"], "timeline": None}
    token = settings.get("token") if isinstance(settings.get("token"), dict) else {}
    said.update(
        reachable=True,
        following=plugin.following(member_state),
        lines=plugin.lines(member_state),
        choices=[choice.said() for choice in choices],
        token={"set": bool(token.get("set")), "from": token.get("from")},
        problems=[p for p in settings.get("problems") or [] if isinstance(p, str)],
        preview=preview,
    )
    return said


def _services_of(name: str) -> List[Dict[str, Any]]:
    """What the hub keeps running for the member (the table's ``services`` whose ``for``
    names it), each with how it stands."""
    return [
        {
            "name": service,
            "state": row.get("state"),
            "held": row.get("held"),
            "restarts": row.get("restarts"),
        }
        for service, row in beside.status().items()
        if row.get("service") and row.get("for") == name
    ]


def check(name: str) -> Dict[str, Any]:
    """The member's check, run: its window as it then stands, with ``said``."""
    plugin, url = _reached(name)
    if plugin.test is None:
        raise Unknown(f"{name}'s window has no test")
    with _client(url) as client:
        said = plugin.test(client, _ask(client, "GET", plugin.settings_path))
    return {**state(name), "said": said}


def _reached(name: str) -> tuple[Plugin, str]:
    plugin = _plugin(name)
    url = _address(_row(name))
    if url is None:
        raise MemberDown(f"the family's table names no address for {name}")
    return plugin, url


def keep(name: str, changes: Dict[str, Any]) -> Dict[str, Any]:
    """Each choice named kept by the member, by the key of one of its options; ``None``
    takes a yes-or-no back to the member's own default. ``ValueError`` for a choice or a
    key the member does not offer: nothing is sent then."""
    plugin, url = _reached(name)
    if not isinstance(changes, dict) or not changes:
        raise ValueError("the choices to keep are an object of a choice's name and an option's key")
    with _client(url) as client:
        settings = _ask(client, "GET", plugin.settings_path)
        offered = {choice.name: choice for choice in plugin.choices(client, settings)}
        sent: Dict[str, Any] = {}
        for choice, key in changes.items():
            if choice not in offered:
                raise ValueError(f"{name} keeps no choice named {choice!r}: {', '.join(offered)}")
            if key is None:
                sent[choice] = None
                continue
            option = next((o for o in offered[choice].options if o["key"] == key), None)
            if option is None:
                raise ValueError(f"{name}'s {offered[choice].label} has no option {key!r}")
            sent[choice] = option["value"]
        _ask(client, "PUT", plugin.settings_path, sent)
    return state(name)


def follow(name: str, on: bool) -> Dict[str, Any]:
    """The member started or stopped following the hub."""
    plugin, url = _reached(name)
    with _client(url) as client:
        _ask(client, "POST", plugin.start_path if on else plugin.stop_path)
    return state(name)


def hand_token(name: str) -> Dict[str, Any]:
    """A new token made for the member and handed to it, never answered."""
    plugin, url = _reached(name)
    with _client(url) as client:
        _ask(client, "GET", plugin.settings_path)  # it answers, so the token can be handed
        try:
            _ask(client, "PUT", plugin.token_path, {"token": roster.rekey(name)})
        except (MemberDown, MemberSaid) as exc:
            raise MemberSaid(
                502,
                f"{name} did not keep its new token ({exc}); the one it held no longer "
                "works: hand it one again",
            ) from exc
    return state(name)
