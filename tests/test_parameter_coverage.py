"""Every number in a SCAD file is a control, or it is a number nobody tunes.

The point of a slider board is that the design can be moved. A dimension that
lives only in the SCAD file cannot be staged, validated or iterated -- it can
only be edited, which is the loop this tooling exists to replace.
"""

from __future__ import annotations

import re
from typing import Literal, get_args, get_origin

import pytest

from apothecary.projects.parts.base import scad_variables
from apothecary.projects.parts.datum_cap import DEFAULT as CAP
from apothecary.projects.parts.datum_core import DEFAULT as CORE
from apothecary.projects.parts.skeleton import ROOT
from apothecary.projects.parts.stl_renderer import geometry_scad, scad_definitions
from apothecary.projects.registry import load_part, scan_projects

PARTS = [pytest.param(CORE, id="datum_core"), pytest.param(CAP, id="datum_cap")]


def _parts_with_params():
    found = {}
    for item in scan_projects(ROOT):
        if item.kind == "part" and item.has_part:
            part = load_part(item)
            if part.params_model is not None:
                found[item.name] = part
    return [pytest.param(part, id=name) for name, part in sorted(found.items())]


def _moved(value, choices=()):
    """A different valid value for a number, a flag, a list of numbers (each one more),
    a choice among words (another of them) or a word (one letter more); anything else
    unchanged."""
    if isinstance(value, bool):
        return not value
    if isinstance(value, (int, float)):
        return value + 1
    if (
        isinstance(value, list)
        and value
        and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)
    ):
        return [v + 1 for v in value]
    others = [c for c in choices if c != value]
    if others:
        return others[0]
    if isinstance(value, str) and value:
        return value + "x"
    return value


def _choices(part, field: str) -> tuple:
    annotation = part.params_model.model_fields[field].annotation
    return get_args(annotation) if get_origin(annotation) is Literal else ()


def scad_numerics(path) -> list[str]:
    """Top-level `name = <number>;` assignments, in file order."""
    text = path.read_text(encoding="utf-8")
    return [m.group(1) for m in re.finditer(r"^(\w+)\s*=\s*-?[\d.]+\s*;", text, re.M)]


@pytest.mark.parametrize("part", PARTS)
def test_every_scad_number_has_a_parameter(part):
    declared = set(part.params_model.model_fields)
    missing = [n for n in scad_numerics(part.source_file) if n not in declared]
    assert not missing, f"{part.name}: no control for {missing}"


def _cut(part, params):
    """How the part is cut at ``params``, for a part that says: its cuts, or the words
    it refuses them in."""
    if not part.has_cuts:
        return None
    try:
        return part.cuts(params)
    except ValueError as refused:
        return str(refused)


def _said(part, params):
    """What is said to be wrong with the part at ``params``, for a part that says."""
    return [p.model_dump() for p in part.problems(params)] if part.has_problems else None


def _reaches(part, field: str) -> bool:
    """Whether moving ``field`` changes the SCAD a part built by Python geometry
    generates, the interfaces it declares, how it is cut or what is said to be wrong
    with it (a number that sets where a problem starts draws nothing), from its defaults or from
    one of its presets, or from either with one of its choices chosen otherwise (a field
    that applies to one kind of the part, where no preset is of that kind): a move the
    part refuses there is no move, a number is tried a step either side of one, for a
    part that bounds it close, and a word is tried as each example its field gives."""
    starts = [{}, *(part.preset(name) for name in part.presets)]
    chosen = [
        {**at, name: other}
        for at in starts
        for name in part.params_model.model_fields
        if name != field
        for other in _choices(part, name)
    ]
    for at in [*starts, *chosen]:
        try:
            here = part.params_model(**at)
            before = part.validate_overrides(at)
        except ValueError:
            continue
        value = getattr(here, field)
        moves = [_moved(value, _choices(part, field))]
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            moves += [value + 0.1, value + 3]
        moves += [e for e in part.params_model.model_fields[field].examples or [] if e != value]
        for move in moves:
            try:
                moved = part.validate_overrides({**at, field: move})
            except ValueError:
                continue
            if (
                geometry_scad(part, moved),
                part.interfaces(moved or None),
                _cut(part, moved),
                _said(part, moved),
            ) != (
                geometry_scad(part, before),
                part.interfaces(before or None),
                _cut(part, before),
                _said(part, before),
            ):
                return True
    return False


@pytest.mark.parametrize("part", _parts_with_params())
def test_no_parameter_is_dead(part):
    """A parameter that reaches nothing is reported as a success while the
    slider moves and the part does not. A part built by Python geometry must
    generate different SCAD, declare different interfaces (a hose's give
    reaches every fit, and nothing it draws) or be cut differently (a badge's
    tool and the skin left under it are the router's, and nothing it draws),
    for each, from its defaults, from one of its presets, or from either with
    another of its choices chosen (an emoji's, where no preset is an emoji);
    any other must pass each as `-D` names its SCAD assigns, since OpenSCAD
    ignores the rest."""
    defaults = part.params_model()
    fields = list(part.params_model.model_fields)
    if part.geometry({}) is not None:
        dead = [f for f in fields if not _reaches(part, f)]
    else:
        variables = scad_variables(part.source_file)
        emitted = {
            f: part.scad_overrides(part.validate_overrides({f: getattr(defaults, f)}))
            for f in fields
        }
        dead = [f for f, names in emitted.items() if not names or not set(names) <= variables]
        for names in emitted.values():
            scad_definitions(names)  # each value has a -D literal, or this raises
    assert not dead, f"{part.name}: {dead} reach nothing"


def _parts_built_from_their_scad():
    return [p for p in _parts_with_params() if p.values[0].geometry({}) is None]


@pytest.mark.parametrize("part", _parts_built_from_their_scad())
def test_every_default_matches_the_scad_default(part):
    """A control that starts somewhere the file does not is lying at rest: a
    build with no overrides passes no -D, so the model has to start where the
    file does or its bounds describe another part. Compared as `-D` would
    name them, through scad_overrides."""
    text = part.source_file.read_text(encoding="utf-8")
    literals = dict(re.findall(r"^(\w+)\s*=\s*([^;]+?)\s*;", text, re.M))
    emitted = part.scad_overrides(part.validate_overrides(part.params_model().model_dump()))
    for name, value in emitted.items():
        literal = literals.get(name, "")
        if literal in ("true", "false"):
            assert value == (literal == "true"), f"{name}: model {value!r}, SCAD {literal}"
        elif re.fullmatch(r"-?[\d.]+", literal):
            assert value == pytest.approx(float(literal)), (
                f"{name}: model {value!r}, SCAD {literal}"
            )


def test_a_part_without_a_model_refuses_a_name_its_scad_does_not_declare():
    """dryerknob has no Python model; a name its SCAD does not declare
    (`-p knob_diameter=60`) is refused, because OpenSCAD ignores an unknown -D and
    would render the defaults and report success."""
    from apothecary.projects.registry import part_named

    knob = part_named("dryerknob", ROOT)

    declared = scad_variables(knob.source_file)
    with pytest.raises(ValueError, match="unknown parameter"):
        knob.validate_overrides({"knob_diameter": 60})
    if declared:
        name = sorted(declared)[0]
        assert knob.validate_overrides({name: 1}) == {name: 1}
