"""The members beside the hub, kept running while it runs, by ``hearth.supervise``.

A member served alone is named in the table's ``start`` by how it is started, and the
hub starts it, knows it is up, and starts it again when it stops::

    {"start": {"carlos": {"command": ["carlos", "serve", "--port", "<its port>"],
                          "url": "http://127.0.0.1:<its port>",
                          "cwd": "<its checkout>", "ready": "/family/state"}}}

``url`` is where it answers, on this machine, and it is a push member at that address --
unless the table's ``pull`` names it too, for a member that keeps no ``/family/cue`` and
reads the hub itself, as alfred does: it is started here and stays a pull member.
Each member has a supervisor of its own, so a person can stop one (``stop_member``,
``POST /family/beside/<name>/stop``) and start it again (``start_member``) while the
others run; one stopped stays stopped until then, or until the server starts again.
``ready`` is the path that answers 200 once it is up, a redirect not counting:
``/family/identity`` unless named, for a member that does not keep that route yet. The
supervisor starts again a member that does not answer it in time, so a wrong ``ready``
restarts a healthy member. ``cwd`` is optional, and so is ``environment``: variables the
member is started with, by name, such as the capabilities joe serves
(``{"JOE_ALLOW_WORKSHOP": "1"}``), so a command need not begin with ``env`` to set them;
a proxy or a ``NOT_INHERITED`` name among them is left out, and said.
They are in the table, which is this account's alone; a member's secret is not among
them, as the hub keeps only a hash of each token. An entry that will not read is left out
and said. It is read when the server starts, and every member stops with the server.

What a member needs that is no member -- alfred's database, joe's page -- is the table's
``services``, each an entry as ``start``'s with the member it serves as its ``for``,
ready at ``/`` unless named::

    {"services": {"alfred-db": {"command": ["mongod", "--port", "<its port>"],
                                "url": "http://127.0.0.1:<its port>", "for": "alfred"}}}

The hub starts the services first and the members once each service answers, or
``SERVICES_WITHIN`` seconds on; it stops the members first, then each service, asked to
end (SIGTERM) and given ``GRACE`` seconds before it is stopped as a member is, as a
database must be. A service is not a member of the family: it is handed nothing and is
not in the hub's table of members.

A member is its own program, as the slicer is: this process's guard does not reach it,
and it is started without the variables that would redirect a fetch.
"""

from __future__ import annotations

import contextlib
import logging
import os
import signal
import subprocess
import threading
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from hearth.supervise import Spec, Supervisor

from ..state_folder import state_dir
from ..stays_local import PROXY_VARIABLES
from ..wiring.carlos import loopback_url

log = logging.getLogger(__name__)

# What a member is started without: this process's environment, which would point uv
# at this project's, and its proxies.
NOT_INHERITED = ("VIRTUAL_ENV", "PYTHONPATH", "UV_PROJECT_ENVIRONMENT")

# How long a service has to end once asked, before it is stopped as a member is; and
# how long the members wait for their services to answer before they are started anyway.
GRACE = 20.0
SERVICES_WITHIN = 60.0

_lock = threading.Lock()
# Each member and service the server started: its entry, its supervisor while it runs,
# whether a person stopped it, a service's member, and the members still waiting for the
# services; a generation, so a wait that outlives a stop starts nothing.
_specs: Dict[str, Spec] = {}
_supervisors: Dict[str, Supervisor] = {}
_held: Set[str] = set()
_serves: Dict[str, Optional[str]] = {}
_waiting: Set[str] = set()
_generation = 0
_started = False
_said: Set[str] = set()


def say_once(words: str) -> None:
    """A table's problem, said once: the table is read at every look at the family."""
    if words not in _said:
        _said.add(words)
        log.warning("%s", words)


def _spec(
    name: str, entry: Any, table: str, key: str = "start", ready: str = "/family/identity"
) -> Optional[Spec]:
    """One entry as hearth's supervisor takes it; None, and said, when it will not read."""
    try:
        command, url = entry["command"], loopback_url(entry["url"])
        if not (isinstance(command, list) and command and all(isinstance(c, str) for c in command)):
            raise TypeError("command is a list of words")
        environment = entry.get("environment") or {}
        if not (
            isinstance(environment, dict)
            and all(isinstance(k, str) and k and isinstance(v, str) for k, v in environment.items())
        ):
            raise TypeError("environment names variables and their values, all words")
        # What no process can be started with, refused here: in the supervisor's thread it
        # would end the thread, and the member would read "starting" with nothing said.
        unstartable = sorted(
            repr(k) for k, v in environment.items() if "=" in k or "\0" in k or "\0" in v
        )
        if unstartable:
            raise ValueError(
                f"environment {', '.join(unstartable)} cannot be set: a name holds no '=', "
                "and neither a name nor a value a NUL"
            )
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        say_once(f"family: {table}.{key} {name} is left out: {exc}")
        return None
    # A member is started without this process's proxies and project, whatever its entry
    # says: a proxy named in either case, or a NOT_INHERITED name, is left out and said
    # (the names alone, as a value may be a secret).
    left_out = sorted(k for k in environment if k.lower() in PROXY_VARIABLES or k in NOT_INHERITED)
    if left_out:
        say_once(
            f"family: {table}.{key} {name}'s environment sets {', '.join(left_out)}, which a "
            "member is started without: left out"
        )
    unset = {key: None for key in os.environ if key.lower() in PROXY_VARIABLES}
    unset.update(dict.fromkeys(NOT_INHERITED))
    named = {k: v for k, v in environment.items() if k not in left_out}
    return Spec(
        name,
        command,
        url,
        cwd=entry.get("cwd"),
        env={**unset, **named},
        ready=entry.get("ready", ready),
    )


def specs(start: Any, table: str) -> List[Spec]:
    if not isinstance(start, dict):
        return []
    made = (_spec(name, entry, table) for name, entry in start.items())
    return [spec for spec in made if spec is not None]


def service_specs(services: Any, table: str, members: Set[str]) -> List[Tuple[Spec, Optional[str]]]:
    """The table's ``services``, each with the member it serves (its ``for``): an entry
    as ``start``'s, ready at ``/`` unless named. One named as a member is, or whose
    ``for`` is not a name, is left out and said."""
    if not isinstance(services, dict):
        return []
    made: List[Tuple[Spec, Optional[str]]] = []
    for name, entry in services.items():
        serves = entry.get("for") if isinstance(entry, dict) else None
        if name in members:
            say_once(f"family: {table}.services {name} is left out: a member is named so")
            continue
        if serves is not None and not (isinstance(serves, str) and serves):
            say_once(f"family: {table}.services {name} is left out: its `for` names no member")
            continue
        spec = _spec(name, entry, table, key="services", ready="/")
        if spec is not None:
            made.append((spec, serves))
    return made


class _Gentle(Supervisor):
    """A service's supervisor: stopped as a database must be, asked first (SIGTERM to its
    process group) and given ``GRACE`` seconds to end, then stopped as a member is.
    Its stop is set before it is asked, so the end is not taken for a crash to restart."""

    def stop(self) -> None:
        self._stop.set()
        for watched in self.watched.values():
            process = watched.process
            if process is None or process.poll() is not None or os.name == "nt":
                continue
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGTERM)
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.wait(GRACE)
        super().stop()


def _supervise(spec: Spec, gentle: bool = False) -> Supervisor:
    """One member's own supervisor, started: each member has one, so one can be stopped
    and started again while the others run. A service's is ``_Gentle``."""
    kept = (_Gentle if gentle else Supervisor)(
        [spec], logs=state_dir() / "family-logs", log=lambda said: log.info("%s", said)
    )
    kept.start()
    return kept


def start(wanted: Any, table: str, services: Any = None) -> None:
    """Start what the table's ``services`` and ``start`` name, once: the services first,
    and the members once each service answers, or ``SERVICES_WITHIN`` seconds on."""
    global _started, _generation
    with _lock:
        if _started:
            return
        _generation += 1
        members = specs(wanted, table)
        first = []
        for spec, serves in service_specs(services, table, {s.name for s in members}):
            _specs[spec.name] = spec
            _serves[spec.name] = serves
            _supervisors[spec.name] = _supervise(spec, gentle=True)
            first.append(_supervisors[spec.name])
        for spec in members:
            _specs[spec.name] = spec
        _started = bool(_specs)
        if not first:
            for spec in members:
                _supervisors[spec.name] = _supervise(spec)
            return
        _waiting.update(spec.name for spec in members)
        generation = _generation
    threading.Thread(
        target=_members_after,
        args=(generation, first, members),
        daemon=True,
        name="family-members-after-services",
    ).start()


def _members_after(generation: int, services: List[Supervisor], members: List[Spec]) -> None:
    deadline = time.monotonic() + SERVICES_WITHIN
    for kept in services:
        kept.wait_up(max(0.0, deadline - time.monotonic()))
    with _lock:
        if generation != _generation:  # the server stopped meanwhile
            return
        for spec in members:
            if spec.name in _waiting:
                _supervisors[spec.name] = _supervise(spec)
                _waiting.discard(spec.name)


def stop() -> None:
    """Every member stopped, with the server, then every service: a member stops before
    what it needs does."""
    global _started, _generation
    with _lock:
        _generation += 1
        for name, kept in _supervisors.items():
            if name not in _serves:
                kept.stop()
        for name, kept in _supervisors.items():
            if name in _serves:
                kept.stop()
        _supervisors.clear()
        _specs.clear()
        _serves.clear()
        _waiting.clear()
        _held.clear()
        _started = False
        _said.clear()


def stop_member(name: str) -> bool:
    """One member stopped by a person, and kept stopped until ``start_member`` or the
    server's next start; False for a name the hub did not start."""
    with _lock:
        if name not in _specs:
            return False
        kept = _supervisors.pop(name, None)
        _waiting.discard(name)
        _held.add(name)
    if kept is not None:
        kept.stop()  # outside the lock: it waits for the member's thread to end
    return True


def start_member(name: str) -> bool:
    """One member a person stopped, started again from its entry as the server started
    it; False for a name the hub did not start. One running is left as it is."""
    with _lock:
        spec = _specs.get(name)
        if spec is None:
            return False
        if name not in _supervisors:
            _supervisors[name] = _supervise(spec, gentle=name in _serves)
        _waiting.discard(name)
        _held.discard(name)
        return True


def status() -> Dict[str, Dict[str, Any]]:
    """What each member and service beside the hub is doing now, as its supervisor says
    it: one a person stopped is ``stopped``, with ``held`` true; a member whose services
    are not up yet is ``waiting``. A service says so (``service``), with the member it
    serves (``for``)."""
    with _lock:
        said: Dict[str, Dict[str, Any]] = {}
        for name in _specs:
            kept = _supervisors.get(name)
            if kept is not None:
                row = {**kept.status()[name], "held": False}
            else:
                row = {
                    "state": "waiting" if name in _waiting else "stopped",
                    "pid": None,
                    "instance": None,
                    "restarts": 0,
                    "for_s": None,
                    "exits": [],
                    "held": name in _held,
                }
            if name in _serves:
                row.update(service=True, **{"for": _serves[name]})
            said[name] = row
        return said
