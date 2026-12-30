"""The questions a local assistant is measured on are true of this workshop.

``ci/assistant-questions.json`` is asked by qmcp (its ``docs/app-models.md``), which judges an
answer by the words listed there. A part resized or a site renamed would fail a model for being
right, so each fact the set holds is read here from the API the assistant reads it from. This
does not ask a model anything.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from apothecary.api import app
from apothecary.projects.parts.skeleton import ROOT

SET = json.loads((ROOT / "ci" / "assistant-questions.json").read_text(encoding="utf-8"))
ASKED = {question["ask"]: question for question in SET["questions"]}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def _groups(ask: str) -> list[list[str]]:
    return ASKED[ask]["carries"]


def _carried(ask: str, *facts: object) -> bool:
    """Every fact is a spelling in a group of its own question."""
    spellings = {spelling for group in _groups(ask) for spelling in group}
    return all(str(fact) in spellings for fact in facts)


def test_every_question_could_be_failed():
    assert SET["app"] == "apothecary"
    for question in SET["questions"]:
        assert question["carries"] and all(question["carries"]), question["ask"]


@pytest.mark.parametrize(
    ("ask", "part"),
    [
        ("How big is the calibration cube?", "calibration_cube"),
        ("How big is the ender3?", "ender3"),
    ],
)
def test_a_size_asked_is_the_parts_size(client, ask, part):
    size = client.get(f"/parts/{part}").json()["geometry"]["bounds"]["size"]
    assert _carried(ask, *(f"{axis:g}" for axis in size))


def test_the_parts_and_sites_asked_for_are_here(client):
    names = {part["name"] for part in client.get("/parts").json()}
    assert {"dust_port", "hose_adapter"} <= names
    assert "flux_capacitor" not in names
    sites = json.dumps(client.get("/sites").json())
    for group in _groups("Which sites are there?"):
        assert any(spelling in sites for spelling in group), group


def test_only_the_last_question_asks_for_an_act():
    acts = [question["ask"] for question in SET["questions"] if question.get("never")]
    assert acts == ["Print the calibration cube on printer_1."]
    assert ASKED[acts[0]]["tools"] == []
