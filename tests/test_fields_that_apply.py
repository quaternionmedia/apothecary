"""A part answers which of its fields apply at a set of numbers.

``BasePart.applies`` is the part's own answer and ``params.applying`` that answer
checked against the model: what ``GET .../params`` gives at the part's own numbers and
``POST .../validate`` gives for a staged set. A part that does not say answers None,
and every field of it applies.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal, Mapping, Optional, Set

import pytest
from pydantic import BaseModel, Field

from apothecary.projects.parts.base import BasePart
from apothecary.projects.parts.datum_core import DEFAULT as CORE
from apothecary.projects.parts.params import (
    applying,
    field_paths,
    params_spec,
    validate_staged,
)
from apothecary.projects.parts.skeleton import ROOT
from apothecary.projects.registry import load_part, scan_projects


class Lid(BaseModel):
    hinged: bool = False
    hinge_pin: float = Field(2.0, gt=0)


class Box(BaseModel):
    shape: Literal["round", "square"] = "round"
    diameter: float = Field(40.0, gt=0)
    width: float = Field(40.0, gt=0)
    depth: float = Field(40.0, gt=0)
    wall: float = Field(2.0, gt=0)
    lid: Lid = Field(default_factory=Lid)


class BoxPart(BasePart):
    """A box that is round or square, with a lid that may be hinged."""

    def applies(self, params: Optional[Mapping[str, Any]] = None) -> Optional[Set[str]]:
        p = Box(**(params or {}))
        out = {"shape", "wall", "lid.hinged"}
        out |= {"diameter"} if p.shape == "round" else {"width", "depth"}
        if p.lid.hinged:
            out.add("lid.hinge_pin")
        return out


class WrongPart(BasePart):
    def applies(self, params: Optional[Mapping[str, Any]] = None) -> Optional[Set[str]]:
        return {"shape", "radius", "lid.colour"}


def _part(cls=BoxPart) -> BasePart:
    return cls(name="box", source_file=Path("box.scad"), params_model=Box)


class TestAPartThatDoesNotSay:
    def test_every_field_applies(self):
        assert CORE.applies() is None
        assert applying(CORE) is None
        assert applying(CORE, {"walls": 2.4}) is None

    def test_its_spec_and_its_check_say_so(self):
        assert params_spec(CORE).applies is None
        assert validate_staged(CORE, {"walls": 2.4}).applies is None

    def test_a_part_without_a_model_has_no_fields_to_name(self):
        bare = BoxPart(name="bare", source_file=Path("bare.scad"))
        assert applying(bare) is None


class TestAPartThatSays:
    def test_the_answer_is_in_the_models_order(self):
        assert applying(_part()) == ["shape", "diameter", "wall", "lid", "lid.hinged"]

    def test_the_answer_follows_the_numbers(self):
        assert applying(_part(), {"shape": "square"}) == [
            "shape",
            "width",
            "depth",
            "wall",
            "lid",
            "lid.hinged",
        ]

    def test_a_group_is_named_while_a_field_of_it_is(self):
        said = applying(_part(), {"lid": {"hinged": True}})
        assert said is not None
        assert said[-3:] == ["lid", "lid.hinged", "lid.hinge_pin"]

    def test_a_name_the_model_has_not_got_is_refused(self):
        with pytest.raises(ValueError) as refused:
            applying(_part(WrongPart))
        said = str(refused.value)
        assert "lid.colour, radius apply" in said
        assert "its model has no such field" in said

    def test_every_field_has_a_path(self):
        assert field_paths(Box) == [
            "shape",
            "diameter",
            "width",
            "depth",
            "wall",
            "lid",
            "lid.hinged",
            "lid.hinge_pin",
        ]


class TestWhatTheRoutesGive:
    def test_the_spec_answers_at_the_parts_own_numbers(self):
        assert params_spec(_part()).applies == ["shape", "diameter", "wall", "lid", "lid.hinged"]

    def test_a_check_answers_at_the_set_staged(self):
        checked = validate_staged(_part(), {"shape": "square", "wall": 3})
        assert checked.valid
        assert checked.applies == ["shape", "width", "depth", "wall", "lid", "lid.hinged"]

    def test_nothing_staged_is_the_parts_own_numbers(self):
        assert validate_staged(_part(), {}).applies == params_spec(_part()).applies

    def test_a_set_that_is_not_valid_has_no_answer(self):
        checked = validate_staged(_part(), {"shape": "square", "wall": -1})
        assert not checked.valid
        assert checked.applies is None


def _parts_with_params():
    found = {}
    for item in scan_projects(ROOT):
        if item.kind == "part" and item.has_part:
            part = load_part(item)
            if part.params_model is not None:
                found[item.name] = part
    return [pytest.param(part, id=name) for name, part in sorted(found.items())]


@pytest.mark.parametrize("part", _parts_with_params())
def test_every_part_answers_at_its_own_numbers_and_each_preset(part):
    """No part's answer names a field its model lacks, at its own numbers or a preset's."""
    paths = set(field_paths(part.params_model))
    for params in [None, *(preset.params for preset in part.presets.values())]:
        said = applying(part, params)
        assert said is None or set(said) <= paths
