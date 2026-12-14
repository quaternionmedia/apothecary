"""``/circuits``: a board's circuit, the readings taken on it and what they say, as the
page's Circuit window draws them (``apothecary/circuits``; docs/circuits.md).

- ``GET /circuits``: every part with a circuit kept beside it, with its board's marking,
  and every board readings are filed under, with its part.
- ``GET /circuits/{part}``: the part's circuit whole, its ``map`` (each connector,
  component and test point that has a place, with the side of the board its net is on),
  and ``unread``, the diagnosis of a board nothing has been read on.
- ``GET /circuits/{part}/sheet``: the circuit laid out as one schematic sheet
  (``circuits.schematic``): each symbol with its pins and their nets, the wires and the
  labels, which the page draws.
- ``GET /circuits/{part}/schematic.kicad_sch``: that sheet as a KiCad schematic, a file
  to save and open in KiCad.
- ``GET /circuits/{part}/boards/{board}``: the readings filed under the board that
  count, the diagnosis, and the places a reading confirmed. A board nothing is filed
  under answers the diagnosis of no readings.
- ``GET /circuits/{part}/boards/{board}/seam``: the graph document codecarto reads.

Nothing here files a reading: that is ``apothecary circuit read``, at the bench. 404 for
a part with no circuit, 409 for a board whose readings are another part's, 422 for a
record that does not hold together or a name that is no board's.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse

from ..circuits import diagnosis, kicad, readings, record, schematic, seam
from ..circuits.models import Circuit

router = APIRouter(tags=["circuits"])


def _circuit(part: str) -> Circuit:
    if part not in record.parts():
        raise HTTPException(status_code=404, detail=f"{part} has no circuit kept")
    try:
        return record.of(part)
    except record.Refused as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


def _side(circuit: Circuit, nets: List[Optional[str]]) -> str:
    """The side of the board a thing is on, by its nets: one side where they agree,
    ``both`` where it stands across the two, ``unknown`` where none says."""
    sides = {
        found.side
        for found in (circuit.net(n) for n in nets if n)
        if found is not None and found.side != "unknown"
    }
    return sides.pop() if len(sides) == 1 else ("both" if sides else "unknown")


def drawn(circuit: Circuit) -> List[Dict[str, Any]]:
    """What the map draws: each thing with a place, in the record's order, numbered
    from 1 as the map and the list under it number them. A thing's ``nets`` are those
    it is on, so a failure of a net reaches it."""
    out = _drawn(circuit)
    for number, thing in enumerate(out, start=1):
        thing["number"] = number
    return out


def _drawn(circuit: Circuit) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for socket in circuit.connectors:
        if socket.at is not None:
            out.append(
                {
                    "kind": "connector",
                    "name": socket.name,
                    "at": socket.at.model_dump(),
                    "side": _side(circuit, [p.net for p in socket.pins]),
                    "nets": sorted({p.net for p in socket.pins if p.net}),
                    "pins": len(socket.pins),
                    "rows": socket.rows,
                    "how": socket.source.how,
                }
            )
    for part in circuit.components:
        if part.at is not None:
            out.append(
                {
                    "kind": "component",
                    "name": part.name,
                    "at": part.at.model_dump(),
                    "side": _side(circuit, list(part.nets)),
                    "nets": sorted(part.nets),
                    "how": part.source.how,
                }
            )
    for point in circuit.points:
        if point.at is not None:
            out.append(
                {
                    "kind": "point",
                    "name": point.name,
                    "at": point.at.model_dump(),
                    "side": _side(circuit, [point.net]),
                    "nets": [point.net] if point.net else [],
                    "how": point.source.how,
                }
            )
    return out


@router.get("/circuits")
def circuits() -> Dict[str, Any]:
    """The parts with a circuit, and the boards readings are filed under."""
    parts = []
    for name in record.parts():
        try:
            found = record.of(name)
        except record.Refused as exc:
            parts.append({"part": name, "refused": str(exc)})
            continue
        parts.append(
            {
                "part": name,
                "board": found.board.name,
                "checks": len(found.checks),
                "modes": len(found.modes),
            }
        )
    boards = []
    for subject in readings.subjects():
        held = readings.filed(subject)
        if held is not None:
            boards.append(
                {
                    "board": subject,
                    "part": held.part,
                    "readings": len(readings.current(held.readings)),
                }
            )
    return {"parts": parts, "boards": boards}


@router.get("/circuits/{part}")
def circuit(part: str) -> Dict[str, Any]:
    """The part's circuit, and what its map draws."""
    found = _circuit(part)
    return found.model_dump(mode="json") | {
        "map": drawn(found),
        "unread": diagnosis.diagnose(found, []).model_dump(mode="json"),
    }


@router.get("/circuits/{part}/sheet")
def sheet(part: str) -> Dict[str, Any]:
    """The part's circuit as one schematic sheet."""
    return schematic.sheet_of(_circuit(part)).model_dump(mode="json")


@router.get("/circuits/{part}/schematic.kicad_sch", response_class=PlainTextResponse)
def kicad_schematic(part: str) -> PlainTextResponse:
    """The sheet as a KiCad schematic, offered as a file."""
    text = kicad.schematic_text(schematic.sheet_of(_circuit(part)))
    return PlainTextResponse(
        text,
        headers={"Content-Disposition": f'attachment; filename="{part}.kicad_sch"'},
    )


def _taken(part: str, board: str) -> List[readings.Reading]:
    try:
        held = readings.filed(board)
    except readings.Refused as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    if held is not None and held.part != part:
        raise HTTPException(
            status_code=409,
            detail=f"{board}'s readings were taken against {held.part}'s circuit, not {part}'s",
        )
    return list(held.readings) if held is not None else []


@router.get("/circuits/{part}/boards/{board}")
def board_read(part: str, board: str) -> Dict[str, Any]:
    """The board's readings that count, and what they say."""
    found = _circuit(part)
    taken = _taken(part, board)
    counted = [
        r.model_dump(mode="json") | {"said": r.said(found.check(r.check))}
        for r in readings.current(taken).values()
        if found.check(r.check) is not None
    ]
    return {
        "part": part,
        "board": board,
        "readings": counted,
        "diagnosis": diagnosis.diagnose(found, taken).model_dump(mode="json"),
    }


@router.get("/circuits/{part}/boards/{board}/seam")
def board_seam(part: str, board: str) -> Dict[str, Any]:
    """The circuit, the board's readings and the diagnosis as codecarto's seam."""
    found = _circuit(part)
    return seam.export(found, _taken(part, board), subject=board)
