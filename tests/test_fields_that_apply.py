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


# ---- the two parts that say ---------------------------------------------------------------
#
# What a part leaves out is held to what it computes: a field that does not apply is moved
# to another value it accepts, and nothing the part computes from its numbers changes.


def _moved(field):
    """Another value the field accepts: a different choice, the other tick, a number
    part way to the end of its range it is furthest from, or other words."""
    was = field.default
    if field.options:
        return next(o.value for o in field.options if o.value != was)
    if field.type == "boolean":
        return not was
    if field.type == "number":
        far = field.max if field.max - was >= was - field.min else field.min
        moved = (was + far) / 2
        if field.integer:
            moved = round(moved) if round(moved) != was else int(far)
        assert moved != was, field.name
        return moved
    return {"emoji": "🚀", "layout": "A+ B-", "custom_stations": "A: 0:50"}.get(field.name, "OTHER")


def _fields(part):
    """Each field by its path, a nested model's as ``group.field``."""
    out = {}
    for field in params_spec(part).fields:
        out[field.name] = field
        for sub in field.fields:
            out[f"{field.name}.{sub.name}"] = sub
    return out


def _with(params, path, value):
    """``params`` with the field at ``path`` set to ``value``, a group's inside its group."""
    out = {key: (dict(v) if isinstance(v, dict) else v) for key, v in params.items()}
    group, _, name = path.rpartition(".")
    if group:
        out.setdefault(group, {})[name] = value
    else:
        out[path] = value
    return out


def _idle(part, params):
    """The fields of ``part`` that do not apply at ``params``, groups aside."""
    said = set(applying(part, params))
    fields = _fields(part)
    return [path for path in fields if path not in said and not fields[path].fields]


class TestTheBadge:
    from apothecary.projects.parts.badge import DEFAULT as BADGE

    KINDS = ("face", "emoji", "word")

    def test_each_kind_has_its_fields(self):
        by_kind = {kind: applying(self.BADGE, {"kind": kind}) for kind in self.KINDS}
        assert by_kind == {
            "face": [
                "kind",
                "face",
                "diameter",
                "thickness",
                "depth",
                "stroke",
                "tool",
                "hang_hole",
                "skin",
                "stock_margin",
                "heavy_stroke",
                "heavy_gap",
            ],
            "emoji": [
                "kind",
                "emoji",
                "diameter",
                "thickness",
                "depth",
                "tool",
                "hang_hole",
                "skin",
                "stock_margin",
            ],
            "word": [
                "kind",
                "text",
                "font",
                "width",
                "height",
                "text_size",
                "thickness",
                "depth",
                "hang_hole",
            ],
        }

    def test_every_field_applies_to_some_kind(self):
        """A field added to the model and to no kind would never be shown."""
        shown = {name for kind in self.KINDS for name in applying(self.BADGE, {"kind": kind})}
        assert shown == set(field_paths(self.BADGE.params_model))

    def test_its_spec_answers_for_a_face(self):
        assert params_spec(self.BADGE).applies == applying(self.BADGE, {"kind": "face"})

    @pytest.mark.parametrize("kind", KINDS)
    def test_a_field_that_does_not_apply_changes_nothing_computed(self, kind):
        from apothecary.projects.parts.badge import Refused

        def computed(params):
            try:
                cuts = self.BADGE.cuts(params)
            except Refused as refused:
                cuts = str(refused)
            return self.BADGE.get_bounds(params), cuts

        base = {"kind": kind}
        idle = _idle(self.BADGE, base)
        assert idle, kind
        for path in idle:
            moved = _with(base, path, _moved(_fields(self.BADGE)[path]))
            assert computed(moved) == computed(base), f"{path} changes a {kind}"

    def test_a_field_that_applies_is_seen_to_change_something(self):
        """The check above is not blind: a face's diameter moved changes what is computed."""
        wide = _with({"kind": "face"}, "diameter", 120.0)
        assert self.BADGE.get_bounds(wide) != self.BADGE.get_bounds({"kind": "face"})


class TestTheAirgap:
    from apothecary.projects.parts.airgap import DEFAULT as AIRGAP

    # The part's own numbers, then sets that turn its other curves, features and windings on.
    SETS = [
        pytest.param({}, id="its own numbers"),
        pytest.param(
            {
                "rotor": {"rotor_base_form": "superellipse", "rotor_teeth_n": 6},
                "stator": {"stator_base_form": "polygon", "stator_teeth_n": 0},
                "windings": {"topology": "lap", "slots": 12},
            },
            id="a superellipse in a polygon, lap wound",
        ),
        pytest.param(
            {
                "rotor": {"rotor_base_form": "constwidth", "rotor_rib_k": 0, "rotor_spiral_b": 0},
                "stator": {"stator_base_form": "ellipse", "stator_rib_k": 3},
                "windings": {"topology": "sinusoidal"},
            },
            id="a constant-width rotor in an ellipse, a sinusoidal sheet",
        ),
        pytest.param(
            {"windings": {"topology": "wave", "pattern": "custom", "layout": "A+ B- C+"}},
            id="wave wound to a custom layout",
        ),
        pytest.param(
            {"windings": {"topology": "custom", "custom_stations": "A: 0:50 90:-50; B: 30:50"}},
            id="explicit stations",
        ),
    ]

    @staticmethod
    def _computed(params):
        from apothecary.projects.parts.airgap import Params, build_paths, build_surfaces

        p = Params(**params)
        surfaces = build_surfaces(p, nt=360, m=1440)
        return surfaces, build_paths(p, surfaces)

    @pytest.mark.parametrize("params", SETS)
    def test_a_field_that_does_not_apply_changes_nothing_computed(self, params):
        base = self._computed(params)
        idle = _idle(self.AIRGAP, params)
        assert idle
        for path in idle:
            moved = _with(params, path, _moved(_fields(self.AIRGAP)[path]))
            assert self._computed(moved) == base, f"{path} changes the airgap"

    def test_a_field_that_applies_is_seen_to_change_something(self):
        """The check above is not blind: the rotor's ribbon reach moved changes its surface."""
        moved = _with({}, "rotor.rotor_rib_w", 0.3)
        assert self._computed(moved) != self._computed({})

    def test_a_base_curves_ratio_is_an_ellipses_and_a_superellipses(self):
        for form, shown in (("circle", False), ("ellipse", True), ("superellipse", True)):
            said = applying(self.AIRGAP, {"rotor": {"rotor_base_form": form}})
            assert ("rotor.rotor_base_ratio" in said) is shown, form

    def test_a_feature_with_none_shows_its_count_alone(self):
        said = applying(self.AIRGAP, {"stator": {"stator_teeth_n": 0}})
        assert "stator.stator_teeth_n" in said
        assert not {"stator.stator_teeth_h", "stator.stator_teeth_shape"} & set(said)
        said = applying(self.AIRGAP, {"stator": {"stator_teeth_n": 12}})
        assert {"stator.stator_teeth_h", "stator.stator_teeth_shape"} <= set(said)

    def test_every_field_applies_at_some_numbers(self):
        """A field no set shows would never be shown."""
        shown = set()
        for forms in ("circle", "ellipse", "superellipse", "polygon", "constwidth"):
            side = {"base_form": forms, "spiral_b": 0.3, "rib_k": 3, "teeth_n": 6}
            for topology in ("tooth", "lap", "sinusoidal", "custom"):
                shown |= set(
                    applying(
                        self.AIRGAP,
                        {
                            "rotor": {f"rotor_{k}": v for k, v in side.items()},
                            "stator": {f"stator_{k}": v for k, v in side.items()},
                            "windings": {"topology": topology, "pattern": "custom"},
                        },
                    )
                )
        assert shown == set(field_paths(self.AIRGAP.params_model))


# ---- at the command line --------------------------------------------------------------


def _parts(*args):
    from click.testing import CliRunner

    from apothecary.cli.main import cli

    return CliRunner().invoke(cli, ["parts", *args])


class TestAtTheCommandLine:
    """``apothecary parts fields``: the answer for one set of numbers, with each value."""

    def test_it_lists_the_fields_that_apply_with_their_values_then_those_that_do_not(self):
        import json

        out = _parts("fields", "badge", "-p", "kind=word", "--json-out")
        assert out.exit_code == 0, out.output
        said = json.loads(out.output)
        assert (said["part"], said["says"]) == ("badge", True)
        assert said["applies"]["kind"] == "word"
        badge = load_part_named("badge")
        word = applying(badge, {"kind": "word"})
        assert list(said["applies"]) == word
        assert said["not_at_these_numbers"] == [
            p for p in field_paths(badge.params_model) if p not in word
        ]

    def test_as_text_it_ends_with_what_does_not_apply(self):
        out = _parts("fields", "badge", "-p", "kind=word")
        lines = out.output.strip().splitlines()
        assert lines[0] == "kind: word"
        assert lines[-1].startswith("not at these numbers: ")
        assert "stroke" in lines[-1] and "font" not in lines[-1]

    def test_a_preset_stands_the_part(self):
        assert (
            _parts("fields", "badge@word").output
            == _parts("fields", "badge", "-p", "kind=word").output
        )

    def test_a_group_s_fields_are_named_after_their_group(self):
        out = _parts("fields", "airgap")
        assert out.exit_code == 0, out.output
        assert "rotor.rotor_base_form: circle" in out.output.splitlines()
        assert "rotor.rotor_base_ratio" in out.output.strip().splitlines()[-1]

    def test_a_part_that_does_not_say_lists_every_field_and_says_so(self):
        out = _parts("fields", "datum_core")
        lines = out.output.strip().splitlines()
        assert len(lines) - 1 == len(field_paths(CORE.params_model))
        assert lines[-1] == "datum_core does not say which of its fields apply: every one does"

    def test_a_value_the_part_refuses_is_refused(self):
        out = _parts("fields", "badge", "-p", "kind=sticker")
        assert out.exit_code != 0 and "kind" in out.output


def load_part_named(name: str):
    from apothecary.api import load_part_wrapper

    return load_part_wrapper(name)
