"""A circuit written out as one graph document: the seam codecarto reads.

The document is a **seam**: produced here, read there, and nothing else passes between
the two. It carries a ``schema`` number, raised when a field's meaning changes, so a
reader that does not know the number declines it and guesses nothing. ``kind`` says what
document it is.

Everything in a circuit is a **node** with an ``id``, a ``kind`` and a ``label``: the
board, each net, connector, pin, component, test point, check and failure mode, and each
reading that counts. A **relation** joins two nodes and says how:

=============  =========================  ==========================================
relation       from, to                   says
=============  =========================  ==========================================
``has``        board to a thing on it;    what the board holds
               connector to its pin
``on``         pin or test point to net   the conductor it is on
``joins``      component to net           a net the part is across
``probes``     check to pin or point      where the check is taken
``needs``      check to check             what must have been read first
``affects``    mode to a thing            what the failure damages
``allows``     mode to check              the outcomes the mode allows of it
``of``         reading to check           the check a reading is of
``rules_out``  reading to mode            a mode the reading ruled out
``confirms``   reading to pin or point    a place the reading showed to be as recorded
=============  =========================  ==========================================

A fact's source rides on its node as ``source``: ``how`` and ``said``. A place a reading
confirmed says ``measured`` and keeps what it was before as ``was``. What a kind looks
like is the reader's to decide.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .diagnosis import Diagnosis, diagnose
from .models import Circuit, From
from .readings import Reading, current

SCHEMA = 1
KIND = "apothecary.circuit"


def _source(source: From, confirmed: bool = False) -> Dict[str, Any]:
    if confirmed and source.how != "measured":
        return {"how": "measured", "said": "a reading at the board", "was": source.model_dump()}
    return source.model_dump()


def _at(thing) -> Dict[str, Any]:
    return {"at": thing.at.model_dump()} if getattr(thing, "at", None) is not None else {}


def export(
    circuit: Circuit,
    readings: Optional[List[Reading]] = None,
    subject: Optional[str] = None,
    at: Optional[datetime] = None,
) -> Dict[str, Any]:
    """``circuit`` as a seam document, with ``readings`` and what they say."""
    readings = readings or []
    found: Diagnosis = diagnose(circuit, readings)
    confirmed = set(found.confirmed)
    nodes: List[Dict[str, Any]] = []
    relations: List[Dict[str, Any]] = []

    def node(node_id: str, kind: str, label: str, **more: Any) -> str:
        nodes.append({"id": node_id, "kind": kind, "label": label, **more})
        return node_id

    def relate(source: str, target: str, kind: str, **more: Any) -> None:
        relations.append({"source": source, "target": target, "kind": kind, **more})

    def place_id(ref: str) -> Optional[str]:
        placed = circuit.place(ref)
        if placed is None:
            return None
        return f"point:{placed[0]}" if circuit.point(placed[0]) else f"pin:{placed[0]}"

    board = node(
        f"board:{circuit.board.name}",
        "board",
        circuit.board.name,
        words=circuit.board.words,
        wide=circuit.board.wide,
        deep=circuit.board.deep,
        source=_source(circuit.board.source),
    )
    for net in circuit.nets:
        node(
            f"net:{net.name}",
            "net",
            net.name,
            volts=net.volts,
            side=net.side,
            words=net.words,
            source=_source(net.source),
        )
    for socket in circuit.connectors:
        sid = node(
            f"connector:{socket.name}",
            "connector",
            socket.name,
            words=socket.words,
            first=socket.first,
            source=_source(socket.source),
            **_at(socket),
        )
        relate(board, sid, "has")
        for pin in socket.pins:
            ref = f"{socket.name}.{pin.number}"
            pid = node(
                f"pin:{ref}",
                "pin",
                f"{ref} {pin.name}",
                number=pin.number,
                name=pin.name,
                source=_source(pin.source, ref in confirmed),
            )
            relate(sid, pid, "has")
            if pin.net is not None:
                relate(pid, f"net:{pin.net}", "on")
    for part in circuit.components:
        cid = node(
            f"component:{part.name}",
            "component",
            part.name,
            what=part.what,
            marking=part.marking,
            words=part.words,
            source=_source(part.source),
            **_at(part),
        )
        relate(board, cid, "has")
        for net in part.nets:
            relate(cid, f"net:{net}", "joins")
    for point in circuit.points:
        pid = node(
            f"point:{point.name}",
            "point",
            point.name,
            words=point.words,
            source=_source(point.source, point.name in confirmed),
            **_at(point),
        )
        relate(board, pid, "has")
        if point.net is not None:
            relate(pid, f"net:{point.net}", "on")
    read = current(readings)
    for check in circuit.checks:
        got = read.get(check.name)
        kid = node(
            f"check:{check.name}",
            "check",
            check.name,
            measures=check.kind,
            power=check.power,
            unit=check.unit,
            words=check.words,
            outcomes=[o.model_dump(exclude_none=True) for o in check.outcomes],
            read=got.outcome if got is not None else None,
        )
        for ref in check.between:
            target = place_id(ref)
            if target is not None:
                relate(kid, target, "probes")
        for needed, outcomes in check.needs.items():
            relate(kid, f"check:{needed}", "needs", outcomes=list(outcomes))
    ruled = {r.mode: r for r in found.ruled}
    for mode in circuit.modes:
        mid = node(
            f"mode:{mode.name}",
            "mode",
            mode.title,
            name=mode.name,
            words=mode.words,
            fix=mode.fix,
            state="ruled_out" if mode.name in ruled else "remains",
        )
        for name in mode.affects:
            kind = circuit.thing(name)
            target = place_id(name) if kind == "pin" else f"{kind}:{name}"
            if target is not None:
                relate(mid, target, "affects")
        for check, outcomes in mode.allows.items():
            relate(mid, f"check:{check}", "allows", outcomes=list(outcomes))
    for reading in read.values():
        check = circuit.check(reading.check)
        if check is None:
            continue
        rid = node(
            f"reading:{reading.id}",
            "reading",
            reading.said(check),
            outcome=reading.outcome,
            value=reading.value,
            unit=check.unit,
            note=reading.note,
            at=reading.at.isoformat(),
        )
        relate(rid, f"check:{reading.check}", "of")
        for one in found.ruled:
            if one.reading == reading.id:
                relate(rid, f"mode:{one.mode}", "rules_out")
        if check.confirms is not None and reading.outcome == check.confirms.outcome:
            for ref in check.confirms.places:
                target = place_id(ref)
                if target is not None:
                    relate(rid, target, "confirms")
    return {
        "schema": SCHEMA,
        "kind": KIND,
        "part": circuit.part,
        "board": circuit.board.name,
        "subject": subject,
        "about": circuit.about,
        "generated_at": (at or datetime.now(timezone.utc)).isoformat(),
        "nodes": nodes,
        "relations": relations,
        "diagnosis": found.model_dump(),
    }
