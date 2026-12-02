"""The members this server drives, each from a window of its own (``family/plugins.py``),
and the members it started, stopped and started again by a person (``family/beside.py``).

- ``GET /family/plugins``: the members with a window here.
- ``GET /family/plugins/{name}``: one member's window as it stands: whether it answers,
  whether it follows the hub, what its state says, each choice it keeps with its options,
  whether it holds a token (never the token), what can be done, the services the hub keeps
  running for it, and a preview of what it made: joe's last window heard, alfred's latest
  job with the hub's pictures along it.
- ``PUT /family/plugins/{name}/settings``: choices kept by the member, each by the key
  of one of its options (``{"device": "<a microphone's name>"}``); ``null`` takes one
  back.
- ``POST /family/plugins/{name}/start`` and ``.../stop``: the member follows the hub, or
  stops.
- ``POST /family/plugins/{name}/test``: the member's check, run: joe's a second from its
  microphone and how loud it was, kept nowhere; 404 for a member with none.
- ``POST /family/plugins/{name}/token``: a new token made for the member and handed to
  it; the answer never holds it, and the one the member held stops working.
- ``POST /family/beside/{name}/stop`` and ``.../start``: a member the hub started,
  stopped by a person and kept stopped until started again here or the server starts.

Each one that changes something answers only a page of this server's own: a request whose
``Origin`` is another page, on this machine or not, is refused before the member is asked,
since joe refuses such a page itself and these routes would otherwise ask for it. Plain
``def``: each asks a member and waits.
"""

from __future__ import annotations

from typing import Annotated, Any, Dict

from fastapi import APIRouter, Body, Depends, HTTPException, Path, Request, Response

from ..family import beside, plugins, roster

router = APIRouter(tags=["family"])


def from_its_own_page(request: Request) -> None:
    """Refuse a request a page of another origin sent: one with no ``Origin`` is not a
    page's, and passes."""
    origin = request.headers.get("origin")
    if origin is None:
        return
    own = f"{request.url.scheme}://{request.headers.get('host', '')}".lower()
    if origin.strip().rstrip("/").lower() != own:
        raise HTTPException(
            403,
            detail=f"a member is driven from this server's own page, not from {origin[:100]!r}",
        )


Member = Annotated[str, Path(pattern=roster.NAME.pattern)]
OwnPage = [Depends(from_its_own_page)]


def _answer(work, *args) -> Dict[str, Any]:
    try:
        return work(*args)
    except plugins.Unknown as exc:
        raise HTTPException(404, detail=str(exc)) from exc
    except roster.Refused as exc:
        raise HTTPException(404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc
    except plugins.MemberDown as exc:
        raise HTTPException(503, detail=str(exc)) from exc
    except plugins.MemberSaid as exc:
        status = exc.status if 400 <= exc.status < 500 else 502
        raise HTTPException(status, detail=str(exc)) from exc


@router.get("/family/plugins")
def family_plugins() -> Dict[str, Any]:
    """The members with a window here."""
    return {"plugins": list(plugins.PLUGINS)}


@router.get("/family/plugins/{name}")
def family_plugin(name: Member) -> Dict[str, Any]:
    """One member's window as it stands; a member down is said, not an error."""
    return _answer(plugins.state, name)


@router.put("/family/plugins/{name}/settings", dependencies=OwnPage)
def family_plugin_keep(name: Member, changes: Annotated[Any, Body()] = None) -> Dict[str, Any]:
    """Choices kept by the member, each by an option's key; ``null`` takes one back."""
    return _answer(plugins.keep, name, changes)


@router.post("/family/plugins/{name}/start", dependencies=OwnPage)
def family_plugin_start(name: Member) -> Dict[str, Any]:
    """The member follows the hub."""
    return _answer(plugins.follow, name, True)


@router.post("/family/plugins/{name}/stop", dependencies=OwnPage)
def family_plugin_stop(name: Member) -> Dict[str, Any]:
    """The member stops following the hub."""
    return _answer(plugins.follow, name, False)


@router.post("/family/plugins/{name}/test", dependencies=OwnPage)
def family_plugin_test(name: Member) -> Dict[str, Any]:
    """The member's check, run -- joe's: a second from its microphone, how loud -- and
    its window as it then stands, with ``said``. 404 for a member with none."""
    return _answer(plugins.check, name)


@router.post("/family/plugins/{name}/token", dependencies=OwnPage)
def family_plugin_token(name: Member, response: Response) -> Dict[str, Any]:
    """A new token handed to the member: never in this answer."""
    response.headers["Cache-Control"] = "no-store"
    return _answer(plugins.hand_token, name)


def _beside(name: str, done: bool) -> Dict[str, Any]:
    if not done:
        raise HTTPException(
            404, detail=f"the hub did not start {name}: its table's `start` names it"
        )
    return beside.status()[name]


@router.post("/family/beside/{name}/stop", dependencies=OwnPage)
def family_beside_stop(name: Member) -> Dict[str, Any]:
    """A member the hub started, stopped, and kept stopped until started again."""
    return _beside(name, beside.stop_member(name))


@router.post("/family/beside/{name}/start", dependencies=OwnPage)
def family_beside_start(name: Member) -> Dict[str, Any]:
    """A member a person stopped, started again."""
    return _beside(name, beside.start_member(name))
