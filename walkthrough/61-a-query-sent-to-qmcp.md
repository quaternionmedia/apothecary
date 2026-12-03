# 61 — A query sent to qmcp

**Hermetic.** Nothing here opens a port or a browser. This page is run by `uv run
pytest` (the quick loop) and by `apothecary test run`, as a doctest: every value shown is
the value the run computed, and a run that computes another fails here.

Words typed in the open ring search it ([page 58](58-a-ring-searched-by-typing.md)).
Ctrl+Enter sends them somewhere else: to qmcp, as an instruction for apothecary
([docs/viewer.md, the ring](../docs/viewer.md#the-ring)). qmcp records it and runs
nothing. Asked to act on it, qmcp asks consent on its own queue, and only a person's
`approve` there runs it, once, with the runtime named, in apothecary's clone. The key
is apothecary's, read by the page before the query is, so rad's rules for a query are
as page 58 shows them.

This page uses the simulated qmcp, which answers in process as qmcp's instruction
routes do. `tests/test_instructions.py` holds the requests a real one is sent.

## Nothing is sent without a qmcp

The page posts what Ctrl+Enter took to `POST /instructions`. With no qmcp named, the
answer says nothing was sent, and the status line says it.

    >>> import os
    >>> from fastapi.testclient import TestClient
    >>> from apothecary.api import app
    >>> from apothecary import instructions
    >>> named = ("APOTHECARY_QMCP", "APOTHECARY_QMCP_RUNTIME", "APOTHECARY_QMCP_CLONE")
    >>> before = {name: os.environ.pop(name, None) for name in named}
    >>> instructions.forget_simulated()
    >>> client = TestClient(app)
    >>> r = client.post("/instructions", json={"text": "level the bed"})
    >>> (r.status_code, r.json()["detail"])
    (503, 'qmcp is not configured (APOTHECARY_QMCP): nothing was sent')

## Recorded, and nothing acts on it

With a qmcp and no runtime, the words are recorded for apothecary, as a page's, and that
is all: qmcp defaults no runtime, and neither does apothecary.

    >>> os.environ["APOTHECARY_QMCP"] = "simulated"
    >>> sent = client.post("/instructions", json={"text": "level the bed"}).json()
    >>> row = sent["instruction"]
    >>> (row["text"], row["project"], row["source"], row["status"], sent["acting"])
    ('level the bed', 'apothecary', 'page', 'recorded', False)
    >>> print(sent["says"].replace(row["id"][:8], "<id>"))
    the simulated qmcp recorded instruction <id> for apothecary; nothing is acted on (APOTHECARY_QMCP_RUNTIME names no runtime)

## Acted on once, after consent on qmcp's queue

With a runtime and a clone named, qmcp is asked to act on it with one run. The act asks
consent first, and the instruction waits there: the Instructions window says so.

    >>> import tempfile
    >>> clone = tempfile.mkdtemp(prefix="walkthrough-61-")
    >>> os.environ["APOTHECARY_QMCP_RUNTIME"] = "scripted"
    >>> os.environ["APOTHECARY_QMCP_CLONE"] = clone
    >>> sent = client.post("/instructions", json={"text": "home the router"}).json()
    >>> sent["acting"]
    True
    >>> print(sent["says"].replace(sent["instruction"]["id"][:8], "<id>"))
    the simulated qmcp recorded instruction <id> for apothecary, to be acted on once with scripted after consent on qmcp's queue
    >>> listed = client.get("/instructions").json()
    >>> for each in listed["instructions"]:
    ...     print(each["text"], "|", each["status"], "|", each["runtime"])
    home the router | asking | scripted
    level the bed | recorded | None
    >>> waiting = listed["instructions"][0]
    >>> waiting["consent_request_id"] == f"instruction-{waiting['id']}" and waiting["cwd"] == clone
    True

Nothing on the page answers that consent: a person does, on qmcp's queue (`qmcp human
list`, or by voice). Here the person at the simulated queue approves it, and the
simulated runtime runs nothing and says what it was asked.

    >>> _ = instructions.answer(waiting["id"], "approve")
    >>> done = client.get("/instructions").json()["instructions"][0]
    >>> (done["status"], done["exit_code"])
    ('done', 0)
    >>> print(done["outcome_text"])
    The simulated scripted runtime ran nothing. It was asked: home the router

A hold runs nothing either, and the row says it was held.

    >>> held = client.post("/instructions", json={"text": "and cut the coupon"}).json()["instruction"]
    >>> instructions.answer(held["id"], "hold")["status"]
    'refused'

    >>> instructions.forget_simulated()
    >>> for name, value in before.items():
    ...     _ = os.environ.pop(name, None) if value is None else os.environ.update({name: value})
