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

- ``POST /sites/{s}/nodes/{path}/setup`` ``{setup}``: the machine switched to one of its
  setups, every thing it sets or none. ``switched`` is a line for each thing that changed.
- ``PUT /sites/{s}/nodes/{path}/setups/{id}`` ``{name, only, description}``: the machine as
  it is now kept as a setup of this site's, every thing it switches or ``only`` those.
  ``DELETE`` lets one go; a setup the machine's part ships is not let go (404).

- ``PUT /sites/{s}/nodes/{path}/switches/{thing}/options/{id}`` ``{name}``: what the thing
  is now kept as an option of it under a name, by its keeper: a tool on the site's rack,
  a plate by its corners. ``DELETE`` lets one go (404 where there is none such).

A switch records what a person did at the machine. Nothing here moves a machine or
sends a line to a board.
"""

from __future__ import annotations

from typing import Any, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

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


class SetupIn(BaseModel):
    setup: str


class SetupKept(BaseModel):
    name: str = Field(min_length=1, max_length=switching.SETUP_NAME_MOST)
    only: Optional[List[str]] = None
    description: str = Field("", max_length=200)


@router.post("/sites/{name}/nodes/{path}/setup")
def set_up_machine(name: str, path: str, body: SetupIn):
    site, programmed = _site(name)
    if switching.busy(name, path):
        raise HTTPException(status_code=409, detail=switching.busy(name, path))
    try:
        return switching.set_up(name, site, programmed, path, body.setup)
    except switching.Refused as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/sites/{name}/nodes/{path}/setups/{setup}")
def keep_setup(name: str, path: str, setup: str, body: SetupKept):
    site, programmed = _site(name)
    try:
        found = switching.machine(name, site, programmed, path)
        switching.keep_setup(found, setup, body.name, body.only, body.description)
        return switching.describe(name, site, programmed, path)
    except switching.Refused as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/sites/{name}/nodes/{path}/setups/{setup}")
def forget_setup(name: str, path: str, setup: str):
    site, programmed = _site(name)
    try:
        found = switching.machine(name, site, programmed, path)
    except switching.Refused as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not switching.forget_setup(found, setup):
        raise HTTPException(
            status_code=404, detail=f"{found.name} keeps no setup {setup!r} of this site's"
        )
    return switching.describe(name, site, programmed, path)


class OptionKept(BaseModel):
    name: str = Field(min_length=1, max_length=80)


@router.put("/sites/{name}/nodes/{path}/switches/{thing}/options/{option}")
def name_option(name: str, path: str, thing: str, option: str, body: OptionKept):
    site, programmed = _site(name)
    try:
        found = switching.machine(name, site, programmed, path)
        switching.name_now(found, thing, option, body.name)
        return switching.describe(name, site, programmed, path)
    except switching.Refused as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/sites/{name}/nodes/{path}/switches/{thing}/options/{option}")
def forget_option(name: str, path: str, thing: str, option: str):
    site, programmed = _site(name)
    try:
        found = switching.machine(name, site, programmed, path)
        gone = switching.forget_option(found, thing, option)
    except switching.Refused as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not gone:
        raise HTTPException(
            status_code=404, detail=f"{thing} has no option {option!r} kept by name"
        )
    return switching.describe(name, site, programmed, path)
