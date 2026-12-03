"""Instructions to qmcp over HTTP: the ring's query sent, and what qmcp holds for apothecary.

- ``POST /instructions`` ``{text}``: record the words with qmcp for apothecary and, with
  ``APOTHECARY_QMCP_RUNTIME`` set, ask qmcp to act on them once, behind consent on its
  queue. ``201`` with ``{instruction, acting, says}``; ``503`` naming why nothing was
  sent (qmcp not configured, refused, not answering); ``502`` when qmcp refused it.
- ``GET /instructions``: ``{state, says, runtime, clone, instructions}``, newest first,
  each with qmcp's status and what the act said.

Ctrl+Enter in the ring sends; the Instructions window lists. ``apothecary/instructions.py``
says what is sent and to where. Plain ``def``: the client blocks on qmcp up to its
deadline, on a worker thread, so the event loop goes on.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .. import instructions

router = APIRouter(prefix="/instructions", tags=["instructions"])


class SendBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(..., min_length=1, max_length=2000)

    @field_validator("text")
    @classmethod
    def _says_something(cls, text: str) -> str:
        if not text.strip():
            raise ValueError("an instruction has to say something")
        return text.strip()


@router.post("", status_code=201)
def send_instruction(body: SendBody):
    try:
        return instructions.send(body.text)
    except instructions.Unavailable as missing:
        raise HTTPException(status_code=503, detail=missing.says) from None
    except instructions.Refused as refused:
        raise HTTPException(status_code=502, detail=str(refused)) from None


@router.get("")
def list_instructions():
    return instructions.listed()
