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
    # What it made, previewed in its window: ``{"title", "lines", "pictures"}``, each
    # picture ``{"src", "said"}`` on this server's own picture route.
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
    return {"title": "What joe heard last", "lines": said, "pictures": []}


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


# Pictures previewed of a job: the last few along it, small.
PREVIEW_PICTURES = 6
PREVIEW_PX = 240


def _alfred_preview(client: httpx.Client, state: Dict[str, Any]) -> Dict[str, Any]:
    """The newest job alfred watched -- a running one first, as alfred lists them -- what
    its report counts, and the hub's pictures along it, those during the job first."""
    jobs = [job for job in state.get("jobs") or [] if isinstance(job, dict) and job.get("id")]
    if not jobs:
        return {"title": "alfred's latest job", "lines": ["no job watched yet"], "pictures": []}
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
        f"{report.get('stages_total', 0)} stages; pictures {pictures.get('during', 0)} during, "
        f"{pictures.get('before', 0)} before, {pictures.get('after', 0)} after",
        f"{len(report.get('gaps') or [])} stretches with no picture",
        (
            f"recorded {round(recordings.get('seconds') or 0)} s from "
            f"{len(recordings.get('cameras') or {})} cameras"
            if recordings is not None
            else f"recordings not read: {report.get('recordings_unread') or 'the hub keeps none'}"
        ),
    ]
    shots = [
        entry
        for entry in timeline.get("entries") or []
        if isinstance(entry, dict)
        and entry.get("kind") == "picture"
        and entry.get("source") == "apothecary.pictures"
        and entry.get("path")
    ]
    shots.sort(key=lambda entry: entry.get("position") != "during")
    return {
        "title": f"alfred's latest job, {job['id']}",
        "lines": said,
        "pictures": [
            {
                "src": f"/photos/pictures/file?path={quote(entry['path'], safe='/')}&px={PREVIEW_PX}",
                "said": f"{entry.get('at')} · {entry.get('position')}"
                + (f" · {entry['stage']}" if entry.get("stage") else ""),
            }
            for entry in shots[:PREVIEW_PICTURES]
        ],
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
        said["error"] = f"the family's table names no {name}: `apothecary family members`"
        return said
    if url is None:
        said["error"] = (
            f"the family's table names no address for {name}: its `start` or `members` entry"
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
            preview = {"title": "its preview", "lines": [f"not shown: {exc}"], "pictures": []}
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
