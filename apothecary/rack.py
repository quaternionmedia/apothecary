"""A site's rack: the bits and nozzles a person keeps beside its machines.

A machine has one tool fitted at a time (``BasePart.slots``, ``apothecary/as_built.py``),
and a workshop has more than one: the 6 mm end mill and the 3 mm, the brass 0.4 nozzle
and the hardened 0.6. The rack is where the ones not fitted are kept, so fitting one is
choosing it and not describing it again. A tool on the rack is what fills one slot of
one part: its ``part`` and ``slot`` say which machines take it, and its ``filling`` is
the slot's numbers, checked as the part checks any. It has a name a person gave it, a
note, and optionally a photograph of it.

Fitting is not done here. The page stages a rack tool's numbers on the machine as its
Parameters are staged and **⇩ Keep here** keeps them (``as_built.keep``), so there is one
way a machine's numbers are kept and one dated record of it.

**Where it is kept**: the state folder's ``rack/<site>.json``, written whole, and each
photograph beside it as ``rack/<site>/<id>.<type>``.

Machine state: never committed.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

from . import as_built, renames
from .state_folder import private_folder, state_dir, write_whole

ID = re.compile(r"^[a-z0-9][a-z0-9_\-]{0,63}$")
NAME_MOST = 80
NOTE_MOST = 300
MOST = 200  # tools on one site's rack
# A photograph of a tool: what it may be, and how big.
PHOTO_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
PHOTO_MOST = 8 * 1024 * 1024


class Refused(ValueError):
    """A tool that is not kept on the rack, and why."""


class Tool(BaseModel):
    """One tool on the rack: what fills ``slot`` of a machine built from ``part``."""

    id: str = Field(pattern=ID.pattern)
    name: str = Field(min_length=1, max_length=NAME_MOST)
    part: str
    slot: str
    filling: Dict[str, Any]
    note: str = Field("", max_length=NOTE_MOST)
    photo: Optional[str] = None  # its photograph's media type, where it has one
    kept: datetime


def _file(site: str) -> Path:
    if not renames.SITE_NAME.match(site or ""):
        raise Refused(f"no rack is kept for a site called {site!r}")
    return state_dir() / "rack" / f"{site}.json"


def tools(site: str) -> List[Tool]:
    """Every tool on ``site``'s rack, in the order they were first kept."""
    try:
        held = json.loads(_file(site).read_text(encoding="utf-8"))
    except (OSError, ValueError, Refused):
        return []
    out = []
    for entry in held.get("tools") or [] if isinstance(held, dict) else []:
        try:
            out.append(Tool.model_validate(entry))
        except ValueError:
            continue
    return out


def _write(site: str, held: List[Tool]) -> None:
    body = {"site": site, "tools": [t.model_dump(mode="json") for t in held]}
    write_whole(_file(site), json.dumps(body, indent=2))
    # A machine's tool is switched to what the rack holds (apothecary/switching.py): a
    # page following what its machines switch reads them again.
    as_built.told(site, "")


def get(site: str, tool_id: str) -> Optional[Tool]:
    return next((t for t in tools(site) if t.id == tool_id), None)


def checked(part_ref: str, slot_id: str, filling: Dict[str, Any]) -> Dict[str, Any]:
    """``filling`` as ``slot_id`` of ``part_ref`` reads it: every number the slot is said
    in, those not given as the part ships them. Refused in the slot's own words where it
    names something the slot does not take, or the part refuses a value."""
    from .projects.parts.skeleton import ROOT
    from .projects.registry import part_named

    try:
        part = part_named(part_ref, ROOT)
    except (KeyError, ValueError, LookupError) as exc:
        raise Refused(f"no part named {part_ref!r}") from exc
    slot = next((s for s in getattr(part, "slots", ()) if s.id == slot_id), None)
    if slot is None:
        names = ", ".join(s.id for s in getattr(part, "slots", ())) or "none"
        raise Refused(f"{part_ref} has no {slot_id} to fit: it has {names}")
    if not slot.params:
        raise Refused(
            f"{slot.name} has no numbers of its own: it is fitted or not, and nothing of "
            "it is kept on a rack"
        )
    unknown = sorted(set(filling or {}) - set(slot.params))
    if unknown:
        raise Refused(
            f"{slot.name} takes {', '.join(sorted(slot.params))}, not {', '.join(unknown)}"
        )
    try:
        values = part.params_model(**{slot.params[k]: v for k, v in (filling or {}).items()})
    except ValueError as exc:
        raise Refused(str(exc)) from exc
    read = values.model_dump()
    return {said: read[held] for said, held in slot.params.items()}


def keep(
    site: str,
    tool_id: str,
    name: str,
    part: str,
    slot: str,
    filling: Dict[str, Any],
    note: str = "",
) -> Tool:
    """A tool kept on ``site``'s rack under ``tool_id``, replacing the one of that id:
    its photograph stays."""
    if not ID.match(tool_id or ""):
        raise Refused(f"a rack tool's id is lower-case letters, digits, - and _, not {tool_id!r}")
    name = (name or "").strip()
    if not name or len(name) > NAME_MOST:
        raise Refused(f"a rack tool has a name of 1 to {NAME_MOST} characters")
    note = (note or "").strip()
    if len(note) > NOTE_MOST:
        raise Refused(f"a rack tool's note is at most {NOTE_MOST} characters")
    held = tools(site)
    before = next((t for t in held if t.id == tool_id), None)
    if before is None and len(held) >= MOST:
        raise Refused(f"{site}'s rack holds {MOST} tools, and takes no more")
    whole = checked(part, slot, filling)
    # A machine does not keep which tool of the rack is in it, only its numbers: two
    # alike could not be told apart once fitted, so the rack holds one of each.
    alike = next(
        (t for t in held if t.id != tool_id and (t.part, t.slot, t.filling) == (part, slot, whole)),
        None,
    )
    if alike is not None:
        raise Refused(
            f"a tool of these numbers is already on the rack as {alike.name} ({alike.id}): "
            "two alike are one tool to the machine"
        )
    tool = Tool(
        id=tool_id,
        name=name,
        part=part,
        slot=slot,
        filling=whole,
        note=note,
        photo=before.photo if before else None,
        kept=datetime.now(timezone.utc),
    )
    _write(site, [tool if t.id == tool_id else t for t in held] if before else [*held, tool])
    return tool


def _photo_file(site: str, tool: Tool) -> Optional[Path]:
    if not tool.photo or tool.photo not in PHOTO_TYPES:
        return None
    return state_dir() / "rack" / site / f"{tool.id}.{PHOTO_TYPES[tool.photo]}"


def _drop_photo(site: str, tool: Tool) -> None:
    path = _photo_file(site, tool)
    if path is not None:
        path.unlink(missing_ok=True)


def forget(site: str, tool_id: str) -> bool:
    """Take a tool off the rack, its photograph with it. Whether there was one."""
    held = tools(site)
    tool = next((t for t in held if t.id == tool_id), None)
    if tool is None:
        return False
    _drop_photo(site, tool)
    _write(site, [t for t in held if t.id != tool_id])
    return True


def photograph(site: str, tool_id: str, media_type: str, data: bytes) -> Tool:
    """``data`` kept as the photograph of the tool ``tool_id``, replacing any it had."""
    held = tools(site)
    tool = next((t for t in held if t.id == tool_id), None)
    if tool is None:
        raise Refused(f"{site}'s rack has no tool {tool_id!r}")
    if media_type not in PHOTO_TYPES:
        raise Refused(
            f"a tool's photograph is {', '.join(sorted(PHOTO_TYPES))}, not {media_type or 'untyped'}"
        )
    if not data:
        raise Refused("a tool's photograph is a picture, not nothing")
    if len(data) > PHOTO_MOST:
        raise Refused(f"a tool's photograph is at most {PHOTO_MOST // (1024 * 1024)} MB")
    _drop_photo(site, tool)
    now = tool.model_copy(update={"photo": media_type})
    path = _photo_file(site, now)
    assert path is not None
    private_folder(path.parent)
    path.write_bytes(data)
    _write(site, [now if t.id == tool_id else t for t in held])
    return now


def unphotograph(site: str, tool_id: str) -> Optional[Tool]:
    """Let go of a tool's photograph. The tool, or None where the rack has none such."""
    held = tools(site)
    tool = next((t for t in held if t.id == tool_id), None)
    if tool is None:
        return None
    _drop_photo(site, tool)
    now = tool.model_copy(update={"photo": None})
    _write(site, [now if t.id == tool_id else t for t in held])
    return now


def photo(site: str, tool_id: str) -> Optional[Tuple[bytes, str]]:
    """A tool's photograph and its media type; None where it has none."""
    tool = get(site, tool_id)
    path = _photo_file(site, tool) if tool else None
    if path is None or not path.is_file():
        return None
    return path.read_bytes(), tool.photo  # type: ignore[union-attr]


def fits(tool: Tool, part_ref: Optional[str], filled: Optional[Dict[str, Any]]) -> bool:
    """Whether ``tool`` is what fills its slot of a machine built from ``part_ref`` now."""
    if tool.part != part_ref or not filled:
        return False
    return all(filled.get(k) == v for k, v in tool.filling.items())
