"""A part's circuit, read from beside the part: ``parts/<part>/circuit.json``, or
``parts/<category>/<part>/circuit.json`` where the part is in a category's folder
(``parts/boards/arduino_uno``, ``parts/cables/usb_a_to_b``).

The record is a person's, written by hand from what the board, its maker and readings
say. It is read whole and held to ``models.Circuit``: a pin on a net the record has not,
or a mode allowing an outcome its check cannot show, is refused with the file's name.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional

from pydantic import ValidationError

from ..projects.parts.skeleton import repo_root
from .models import Circuit

FILE = "circuit.json"


class Refused(ValueError):
    """A circuit asked for that is not there, or a record that does not hold together."""


def _why(exc: ValidationError) -> str:
    said = [str(e.get("msg", "")).removeprefix("Value error, ") for e in exc.errors()]
    return "; ".join(s for s in said if s) or str(exc)


def read(path: Path) -> Circuit:
    """The circuit in the file at ``path``."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise Refused(f"{path.name} could not be read: {exc}") from exc
    except ValueError as exc:
        raise Refused(f"{path.name} is not JSON: {exc}") from exc
    try:
        return Circuit.model_validate(data)
    except ValidationError as exc:
        raise Refused(f"{path.parent.name}/{path.name}: {_why(exc)}") from exc


def _files(root: Optional[Path]) -> List[Path]:
    """Every circuit kept: beside a part, or beside a part in a category's folder."""
    folder = (root or repo_root()) / "parts"
    if not folder.is_dir():
        return []
    return sorted([*folder.glob(f"*/{FILE}"), *folder.glob(f"*/*/{FILE}")])


def path_of(part: str, root: Optional[Path] = None) -> Path:
    """Where ``part``'s circuit is kept, or would be were it a part of no category."""
    for path in _files(root):
        if path.parent.name == part:
            return path
    return (root or repo_root()) / "parts" / part / FILE


def parts(root: Optional[Path] = None) -> List[str]:
    """Every part with a circuit kept beside it, by name."""
    return sorted(p.parent.name for p in _files(root))


def of(part: str, root: Optional[Path] = None) -> Circuit:
    """``part``'s circuit. Refused where the part has none."""
    path = path_of(part, root)
    if not path.is_file():
        have = ", ".join(parts(root)) or "no part has one"
        raise Refused(f"{part} has no circuit kept ({have})")
    found = read(path)
    if found.part != part:
        raise Refused(f"{part}/{FILE} says it is {found.part}'s")
    return found
