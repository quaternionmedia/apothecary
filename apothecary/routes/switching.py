"""A machine switched between the states a person changes it to by hand, over HTTP
(``apothecary/switching.py``).

- ``GET /sites/{s}/nodes/{path}/switches``: every thing of the machine that is switched,
  what each is now and each thing it can be switched to, what its controller last said of
  it where it says anything, why the machine is not switched now where a job runs on it,
  and its dated record. 400 for a piece built from no part.
- ``POST /sites/{s}/nodes/{path}/switch`` ``{thing, option}`` or ``{thing, value}``: that
  thing switched to one of its options by id, or to a value its keeper takes. Kept, for
  everyone, with a dated line. The answer is the machine as switched, with ``switched``
  and, where the controller is set for what was switched in by an act of its own,
  ``settle`` naming that act. 409 while a job runs on the machine; 400 in the thing's
  own words where it does not take that.

A switch records what a person did at the machine. Nothing here moves a machine or
sends a line to a board.
"""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import sites, switching

router = APIRouter()


class SwitchIn(BaseModel):
    thing: str
    option: Optional[str] = None
    value: Any = None


def _site(name: str):
    try:
        return sites.store.get(name), sites.store.programmed(name)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"no site called {name!r}") from exc


@router.get("/sites/{name}/nodes/{path}/switches")
def machine_switches(name: str, path: str):
    site, programmed = _site(name)
    try:
        return switching.describe(name, site, programmed, path)
    except switching.Refused as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/sites/{name}/nodes/{path}/switch")
def switch_machine(name: str, path: str, body: SwitchIn):
    site, programmed = _site(name)
    if switching.busy(name, path):
        raise HTTPException(status_code=409, detail=switching.busy(name, path))
    try:
        return switching.switch(name, site, programmed, path, body.thing, body.option, body.value)
    except switching.Refused as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
