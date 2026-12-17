"""Parts-related CLI commands: parts group and subcommands."""

import json
import os
import shutil
import tempfile
from datetime import date
from pathlib import Path

import click
from pydantic import ValidationError

from ..meshes import UNIT_SCALES, MeshError, bounds, read_mesh, transform, write_stl
from ..projects.parts.base import BasePart, address
from ..projects.parts.skeleton import ROOT
from ..projects.parts.stl_renderer import read_params_sidecar
from ..projects.registry import (
    ProjectInfo,
    load_part,
    load_parts,
    sanitize_module_name,
    scan_projects,
)
from ..templates import TemplateRenderer
from . import status
from .utils import (
    parse_param_overrides,
    part_or_die,
    safe_echo,
)


def _part_of(item: ProjectInfo) -> BasePart:
    """The part a registry entry names: its wrapper's DEFAULT, or a bare part
    for a SCAD that has no wrapper."""
    if item.has_part:
        return load_part(item)
    return BasePart(name=item.name, source_file=item.path)


def _stl_bounds(stl_path: Path):
    """An STL's (min, max) corners, or None when it is missing or unreadable."""
    try:
        return bounds(read_mesh(stl_path))
    except (OSError, MeshError):
        return None


@click.group()
def parts():
    """The parts library: list, describe, render, build, verify and import parts.

    docs/parts-authoring.md says how to add one.
    """


def _is_stub(item: ProjectInfo) -> bool:
    """A described part whose sidecar tags it ``stub``: a placeholder for a part to come."""
    from ..projects.parts.described import read_description, sidecar_for

    sidecar = sidecar_for(item.path)
    if sidecar is None:
        return False
    try:
        return "stub" in read_description(sidecar).tags
    except ValueError:
        return False


@parts.command("list")
@click.option("--json-out/--text", default=False, help="Every field of each, as JSON.")
def parts_list(json_out: bool):
    """List the registered parts, each with what describes it.

    A part is a folder under parts/ holding a SCAD named after it, at any depth
    of category folders (parts/boards/arduino_uno). Its description is a
    part.json beside the SCAD, or a Python wrapper module, or None; a part.json
    tagged stub is marked as one, and a part that does not load as one.
    """
    items = [p for p in scan_projects(ROOT) if p.kind == "part"]
    failed = {f.name: f.error for f in load_parts(ROOT).failed}
    if json_out:
        listed = [
            {**p.to_json(), "loads": p.name not in failed, "load_error": failed.get(p.name)}
            for p in items
        ]
        click.echo(json.dumps(listed, indent=2))
        return
    for p in items:
        described_by = "part.json" if p.sidecar else f"wrapper={p.wrapper}"
        marks = " -- a stub" if _is_stub(p) else ""
        if p.name in failed:
            marks += " -- does not load (apothecary problems --detail)"
        click.echo(f"{p.name} ({described_by}){marks}")


FIELD_OF_USE = ("-NC", "-ND", "NonCommercial", "NoDerivatives", "personal")


@parts.command("import")
@click.argument("file", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--name", "name", default=None, help="The part's name (default: the file's stem)")
@click.option(
    "--units",
    type=click.Choice(sorted(UNIT_SCALES)),
    default="mm",
    show_default=True,
    help="The units the file is in; it is stored in millimetres.",
)
@click.option(
    "--up",
    type=click.Choice(["z", "y"]),
    default="z",
    show_default=True,
    help="Which axis is up in the file; it is stored Z-up.",
)
@click.option("--title", default=None, help="What the thing is called where it came from")
@click.option("--author", default=None, help="Who made it")
@click.option("--url", default=None, help="Where it came from (recorded, never fetched)")
@click.option("--license", "license_id", default=None, help="Its licence, as an SPDX id")
@click.option("--note", default=None, help="Anything else worth recording")
@click.option("--category", default="imported", show_default=True)
@click.option("--tag", "tags", multiple=True, help="A tag (repeatable)")
@click.option("--force", is_flag=True, help="Replace a part of the same name")
def parts_import(
    file: Path,
    name: str | None,
    units: str,
    up: str,
    title: str | None,
    author: str | None,
    url: str | None,
    license_id: str | None,
    note: str | None,
    category: str,
    tags: tuple[str, ...],
    force: bool,
):
    """Bring a mesh made elsewhere (STL or OBJ) into parts/ as a part.

    The file is read, turned into millimetres and Z-up, and written beside a
    one-line SCAD that imports it and a part.json that records where it came
    from -- so the part lists, renders, sits in a site by its measured
    bounds, and is drawn in the world like any other. Nothing is fetched:
    the file is one the person already has.
    """
    from ..projects.parts.described import SIDECAR

    part_name = sanitize_module_name(name or file.stem)
    folder = ROOT / "parts" / part_name
    if folder.exists() and not force:
        raise click.ClickException(f"{folder} exists; --force replaces it")
    if license_id and any(mark.lower() in license_id.lower() for mark in FIELD_OF_USE):
        # The open-license record takes no field-of-use restriction. The file
        # stays on this machine either way (STLs are ignored by git); it is
        # the repository it cannot join.
        safe_echo(
            f"! {license_id}: a licence with a field-of-use restriction cannot be committed "
            "to this repository (the open-license record, §1). Kept here for your own use.",
            fg="yellow",
        )
    try:
        triangles = read_mesh(file)
    except MeshError as exc:
        raise click.ClickException(str(exc)) from None
    placed = transform(triangles, scale=UNIT_SCALES[units], up=up)
    lo, hi = bounds(placed)
    folder.mkdir(parents=True, exist_ok=True)
    kept = folder / f"{part_name}.mesh.stl"
    write_stl(placed, kept, name=part_name)
    # The STL a part serves is its render; for a mesh in millimetres and Z-up
    # that is the file itself, so the viewer needs no OpenSCAD to draw it.
    shutil.copyfile(kept, folder / f"{part_name}.stl")
    (folder / f"{part_name}.scad").write_text(
        f"// {part_name}: a mesh made elsewhere, brought in with `apothecary parts import`.\n"
        f"// Source: {title or file.name}"
        + (f" by {author}" if author else "")
        + (f" ({license_id})" if license_id else "")
        + "\n"
        + (f"// {url}\n" if url else "")
        + f"// The mesh is stored in millimetres, Z-up (it was {units}, {up}-up).\n"
        f'import("{kept.name}", convexity=10);\n',
        encoding="utf-8",
    )
    sidecar = {
        "name": part_name,
        "description": title or f"{file.name}, brought in from elsewhere",
        "category": category,
        "tags": list(tags) or ["imported", "mesh"],
        "bounds": {"min": [round(v, 3) for v in lo], "max": [round(v, 3) for v in hi]},
        "source": {
            "title": title,
            "author": author,
            "url": url,
            "license": license_id,
            "obtained": date.today().isoformat(),
            "note": note,
            "file": file.name,
            "units": units,
            "up": up,
        },
    }
    (folder / SIDECAR).write_text(json.dumps(sidecar, indent=2) + "\n", encoding="utf-8")
    # REUSE reads a .license file beside a file that cannot carry a header.
    # (The tag names are spelled in halves so that REUSE, which reads a tag
    # anywhere in a file as that file's own declaration, does not read this
    # module as licensed under whatever the person typed.)
    if license_id or author:
        (folder / f"{kept.name}.license").write_text(
            (f"SPDX-FileCopyright{'Text'}: {author}\n" if author else "")
            + (f"SPDX-License-{'Identifier'}: {license_id}\n" if license_id else ""),
            encoding="utf-8",
        )
    size = [round(hi[i] - lo[i], 1) for i in range(3)]
    safe_echo(
        f"✓ {part_name}: {len(placed)} triangles, {size[0]} x {size[1]} x {size[2]} mm", fg="green"
    )
    click.echo(f"  {folder.relative_to(ROOT)}/: {kept.name}, {part_name}.scad, {SIDECAR}")
    click.echo(
        "  STL files are ignored by git (.gitignore: *.stl); to share this one, un-ignore it"
    )
    click.echo("  and give it a licence the open-license record accepts.")
    click.echo(
        f"  Place it: Assembly(name=..., part_ref={part_name!r}, "
        f"footprint=BoundingBox3D(min_point=Vector3D(x={lo[0]:.1f}, y={lo[1]:.1f}, z={lo[2]:.1f}), "
        f"max_point=Vector3D(x={hi[0]:.1f}, y={hi[1]:.1f}, z={hi[2]:.1f})))"
    )


@parts.command("info", short_help="Everything about one part: its files, parameters and bounds.")
@click.argument("name")
@click.option("--json-out/--text", default=False, help="As JSON, for a script.")
def parts_info(name: str, json_out: bool):
    """Everything about one part: its SCAD, category, tags, description, README,
    parameters, the bounds it declares at its defaults, and the parameters its
    STL on disk was built with."""
    part = part_or_die(name)
    # A consumer sizing an assembly around this part needs the envelope, not
    # just the file path. Parts that neither override get_bounds nor set
    # default_bounds report null rather than a guess.
    bounds = part.get_bounds()
    data = {
        "name": part.name,
        "source_file": str(part.source_file),
        "exists": part.exists,
        "category": part.category,
        "tags": part.tags,
        "description": part.description,
        "readme": str(part.readme_path) if part.readme_path and part.readme_path.exists() else None,
        "params_model": list(part.params_model.model_fields.keys()) if part.params_model else [],
        "bounds": bounds.model_dump(mode="json") if bounds else None,
        "stl_params": read_params_sidecar(part.get_stl_output_path()),
        "presets": {n: p.model_dump(mode="json") for n, p in part.presets.items()},
    }
    if json_out:
        click.echo(json.dumps(data, indent=2))
    else:
        for k, v in data.items():
            click.echo(f"{k}: {v}")


@parts.command("verify")
@click.argument("name", required=False)
@click.option("--all", "verify_all", is_flag=True, help="Verify every part that declares bounds")
@click.option(
    "--param",
    "-p",
    "param_pairs",
    multiple=True,
    metavar="NAME=VALUE",
    help="Override a part parameter before measuring. Repeatable.",
)
@click.option(
    "--tolerance",
    default=0.5,
    show_default=True,
    help="Permitted difference per axis, in mm.",
)
@click.option(
    "--interface-tolerance",
    default=None,
    type=float,
    help="Permitted difference in an interface's diameter, in mm "
    "[default: fittings.INTERFACE_TOLERANCE].",
)
@click.option("--timeout", default=120, help="Timeout per part in seconds")
def parts_verify(
    name: str | None,
    verify_all: bool,
    param_pairs: tuple[str, ...],
    tolerance: float,
    interface_tolerance: float | None,
    timeout: int,
):
    """Check a part's declared bounds and interfaces against the geometry OpenSCAD produces.

    A wrapper's get_bounds is hand-written Python beside hand-written
    OpenSCAD, and the two can drift apart. Anything consuming the declared
    envelope -- catalog layout, an assembly sizing itself around the part --
    is wrong by exactly the amount they differ, which this measures.

    Each round interface (a spigot, a socket) is read across the render near
    each end, about its declared axis, and fails past --interface-tolerance:
    a fit computed from a diameter the part does not have is wrong
    (docs/connections.md).

    Each feature a part's measurement plan names is read along its jaws' line
    on the render, and fails where either face stands further than
    models.measures.MEASURE_TOLERANCE from the plan's: a turn of the print
    tuning loop measured against a size the part does not have tunes the
    printer to the plan's mistake (docs/print-tuning.md).

    Renders to a temporary file, so the STL you are iterating on is untouched.
    """
    from ..fittings import INTERFACE_TOLERANCE, readings
    from ..models.measures import MEASURE_TOLERANCE
    from ..projects.parts.stl_renderer import get_renderer, render_part

    if interface_tolerance is None:
        interface_tolerance = INTERFACE_TOLERANCE
    if not get_renderer().is_available:
        raise click.ClickException("OpenSCAD not found; cannot measure geometry.")

    if verify_all:
        names = sorted({p.name for p in scan_projects(ROOT) if p.kind == "part" and p.has_part})
    elif name:
        names = [name]
    else:
        raise click.ClickException("Specify a part name or use --all")

    drifted, checked, skipped = [], 0, []

    for part_name in status.iterate(names, "Verifying"):
        try:
            part = part_or_die(part_name)
        except click.ClickException:
            skipped.append((part_name, "no wrapper"))
            continue

        if not part.source_file.exists():
            skipped.append((part_name, "no source file"))
            continue

        params = parse_param_overrides(part, param_pairs)
        declared = part.get_bounds(params or None)
        try:
            interfaces = part.interfaces(params or None)
            plan = part.measures(params or None)
        except (ValueError, KeyError) as exc:
            skipped.append((part_name, f"its interfaces or its plan do not read: {exc}"))
            continue
        if declared is None and not interfaces and plan is None:
            skipped.append((part_name, "declares no bounds, interfaces or plan"))
            continue

        can_build, reason = part.can_generate_stl()
        if not can_build:
            skipped.append((part_name, f"cannot build here: {reason}"))
            continue

        with tempfile.TemporaryDirectory() as tmp:
            measured_stl = Path(tmp) / f"{part_name}.stl"
            result = render_part(part, measured_stl, params, timeout=timeout)
            if not result.success:
                skipped.append((part_name, f"render failed: {result.error_message}"))
                continue
            try:
                triangles = read_mesh(measured_stl)
                box = bounds(triangles)
            except (OSError, MeshError):
                triangles, box = [], None

        if box is None:
            skipped.append((part_name, "could not measure STL"))
            continue

        rows, ok = [], True
        if declared is not None:
            lo, hi = box
            actual = tuple(hi[axis] - lo[axis] for axis in range(3))
            want = (declared.size.x, declared.size.y, declared.size.z)
            deltas = [abs(a - w) for a, w in zip(actual, want, strict=False)]
            bounds_ok = all(d <= tolerance for d in deltas)
            ok = ok and bounds_ok
            rows.append(f"    {'axis':<6}{'declared':>12}{'measured':>12}{'delta':>10}")
            for axis, w, a, d in zip("xyz", want, actual, deltas, strict=False):
                flag = "" if d <= tolerance else "   <-- drift"
                rows.append(f"    {axis:<6}{w:>12.2f}{a:>12.2f}{d:>10.2f}{flag}")
        read = [r for i in interfaces for r in readings(i, triangles)]
        if read:
            rows.append(f"    {'interface':<22}{'declared':>10}{'measured':>10}{'delta':>8}")
            for r in read:
                held = r.holds(interface_tolerance)
                ok = ok and held
                got = "nothing" if r.measured is None else f"{r.measured:.3f}"
                delta = "" if r.drift is None else f"{r.drift:.3f}"
                flag = "" if held else "   <-- drift"
                where = f"{r.interface} {r.where}"
                rows.append(f"    {where:<22}{r.declared:>10.3f}{got:>10}{delta:>8}{flag}")
        if plan is not None:
            rows.append(f"    {'measured feature':<22}{'declared':>10}{'measured':>10}{'delta':>8}")
            for feature in plan.features:
                found = feature.read_on(triangles)
                drift = (
                    None
                    if found is None
                    else max(abs(a - b) for a, b in zip(found, feature.faces, strict=True))
                )
                held = drift is not None and drift <= MEASURE_TOLERANCE
                ok = ok and held
                got = "nothing" if found is None else f"{found[1] - found[0]:.3f}"
                delta = "" if drift is None else f"{drift:.3f}"
                flag = "" if held else "   <-- drift"
                rows.append(
                    f"    {feature.name:<22}{feature.nominal:>10.3f}{got:>10}{delta:>8}{flag}"
                )
        checked += 1

        if ok:
            status.line("pass", part_name, indent=0)
        else:
            drifted.append(part_name)
            status.line("fail", part_name, indent=0)

        if not ok or verify_all is False:
            for row in rows:
                click.echo(row)

    click.echo("")
    for part_name, reason in skipped:
        status.line("skip", f"{part_name}: {reason}", indent=0)
    status.verdict(
        not drifted,
        f"{checked} verified, {len(drifted)} drifted, {len(skipped)} skipped",
        warn=not drifted and bool(skipped),
    )

    if drifted:
        raise SystemExit(1)


def _xyz(v) -> str:
    return "(" + ", ".join(f"{c:g}" for c in v.to_list()) + ")"


def _sizes(i) -> str:
    """An interface's sizes in words."""
    if i.type == "spigot":
        words = f"{i.d_base:g} across at its base to {i.d_tip:g} at its tip, {i.length:g} long"
        if i.lead:
            words += f"; led {i.lead:g} past its tip by up to {i.lead_d:g} across"
        return words
    if i.type == "socket":
        words = f"a {i.diameter:g} bore holding {i.depth:g} deep"
        if i.floor is not None:
            words += f", then {i.floor:g} at its narrowest"
        if i.stretch:
            words += f"; opens {i.stretch:.0%} when pushed"
        return words
    if i.type == "bolt_hole":
        return f"{i.diameter:g} across"
    return f"{i.width:g} wide, {i.length:g} long"


def _named_at(spec: str):
    """(part, its parameters, the interface named or None) for ``part[@preset][.interface]``:
    a preset's parameters, which a person's own ``-p`` go over."""
    name, preset, interface = address(spec)
    part = part_or_die(name)
    try:
        params = dict(part.preset(preset)) if preset else {}
    except KeyError as exc:
        raise click.ClickException(str(exc.args[0])) from None
    return part, params, interface


@parts.command("interfaces", short_help="Where another part meets a part: its interfaces.")
@click.argument("name", metavar="NAME[@PRESET]")
@click.option(
    "--param",
    "-p",
    "param_pairs",
    multiple=True,
    metavar="NAME=VALUE",
    help="Override a part parameter first. Repeatable.",
)
@click.option("--json-out/--text", default=False, help="As JSON, for a script.")
def parts_interfaces(name: str, param_pairs: tuple[str, ...], json_out: bool):
    """The places where another part meets this one (docs/connections.md): each
    interface's type, where it is and which way it faces in the part's own frame
    (the frame its SCAD draws it in), its sizes, where its numbers came from, and
    the interfaces of the same part it cannot be in use with. ``NAME@PRESET`` stands
    the part at one of its presets, which ``-p`` goes over."""
    part, params, _ = _named_at(name)
    params.update(parse_param_overrides(part, param_pairs))
    found = part.interfaces(params or None)
    if json_out:
        click.echo(json.dumps([i.model_dump(mode="json") for i in found], indent=2))
        return
    if not found:
        click.echo(f"{part.name} declares no interfaces")
        return
    for i in found:
        click.echo(f"{i.name}: a {i.type.replace('_', ' ')}, {i.source}")
        click.echo(f"    at {_xyz(i.position)}, facing {_xyz(i.normal)}")
        click.echo(f"    {_sizes(i)}")
        if i.excludes:
            click.echo(f"    not in use with {', '.join(i.excludes)}")
        if i.cite:
            click.echo(f"    cites {i.cite}")
        if i.notes:
            click.echo(f"    {i.notes}")


@parts.command("fields", short_help="Which of a part's fields apply at a set of numbers.")
@click.argument("name", metavar="NAME[@PRESET]")
@click.option(
    "--param",
    "-p",
    "param_pairs",
    multiple=True,
    metavar="NAME=VALUE",
    help="Override a part parameter first. Repeatable.",
)
@click.option("--json-out/--text", default=False, help="As JSON, for a script.")
def parts_fields(name: str, param_pairs: tuple[str, ...], json_out: bool):
    """The fields of a part that apply at a set of numbers, each with its value there,
    then those that do not (docs/parts-authoring.md, ``applies``): what Parameters shows
    of the part, and what it hides. A nested model's field is named ``group.field``. A
    part that does not say has every field apply. ``NAME@PRESET`` stands the part at
    one of its presets, which ``-p`` goes over."""
    from pydantic import BaseModel

    from ..projects.parts.params import applying, field_paths

    part, params, _ = _named_at(name)
    params.update(parse_param_overrides(part, param_pairs))
    if part.params_model is None:
        raise click.ClickException(f"{part.name} declares no parameters")
    try:
        at = part.params_model(**params)
        said = applying(part, params or None)
    except (ValidationError, ValueError) as exc:
        raise click.ClickException(str(exc)) from None

    def value(path: str):
        found = at
        for step in path.split("."):
            found = getattr(found, step)
        return found

    # Each field that holds a value of its own: a group's are its fields'.
    leaves = [p for p in field_paths(part.params_model) if not isinstance(value(p), BaseModel)]
    shown = [p for p in leaves if said is None or p in said]
    idle = [p for p in leaves if p not in shown]
    if json_out:
        click.echo(
            json.dumps(
                {
                    "part": part.name,
                    "says": said is not None,
                    "applies": {p: value(p) for p in shown},
                    "not_at_these_numbers": idle,
                },
                indent=2,
                default=str,
            )
        )
        return
    for path in shown:
        click.echo(f"{path}: {value(path)}")
    if said is None:
        click.echo(f"{part.name} does not say which of its fields apply: every one does")
    elif idle:
        click.echo(f"not at these numbers: {', '.join(idle)}")
    else:
        click.echo("every field applies at these numbers")


@parts.command("problems", short_help="What is wrong with a part as drawn, at its values.")
@click.argument("name", metavar="NAME[@PRESET]")
@click.option(
    "--param",
    "-p",
    "param_pairs",
    multiple=True,
    metavar="NAME=VALUE",
    help="Override a part parameter first. Repeatable.",
)
@click.option(
    "--nozzle",
    type=click.FloatRange(min=0, min_open=True),
    default=None,
    help="The bore of the nozzle that prints it, mm. Default: the part's own.",
)
@click.option(
    "--bed",
    metavar="X,Y",
    default=None,
    help="How wide and how deep the bed or the stock it is made on is, mm: a part larger "
    "than it is said.",
)
@click.option("--json-out/--text", default=False, help="As JSON, for a script.")
def parts_problems(
    name: str,
    param_pairs: tuple[str, ...],
    nozzle: float | None,
    bed: str | None,
    json_out: bool,
):
    """What is wrong with a part as drawn, for a part that says (a badge): each
    problem in words, the parameters that would change it, and where on the part it is,
    in the part's own frame. A part with problems is still drawn and still made, so this
    exits 0 whatever it lists; `apothecary problems` is the other thing, everything open
    in the repository. ``NAME@PRESET`` stands the part at one of its presets, which
    ``-p`` goes over."""
    part, params, _ = _named_at(name)
    params.update(parse_param_overrides(part, param_pairs))
    if not part.has_problems:
        if json_out:
            click.echo("[]")
        else:
            click.echo(f"{part.name} does not say what is wrong with it as drawn")
        return
    size = None
    if bed:
        try:
            size = tuple(float(v) for v in bed.split(","))
        except ValueError:
            size = ()
        if len(size) != 2 or min(size) <= 0:
            raise click.ClickException("--bed wants X,Y: two lengths in mm")
    try:
        found = part.problems(part.validate_overrides(params), nozzle=nozzle, bed=size)
    except (ValidationError, ValueError) as exc:
        raise click.ClickException(str(exc)) from None
    if json_out:
        click.echo(json.dumps([p.model_dump(mode="json") for p in found], indent=2))
        return
    if not found:
        click.echo(f"{part.name}: nothing is wrong with it as drawn")
        return
    for problem in found:
        whose = f" ({problem.machine})" if problem.machine else ""
        click.echo(f"{problem.kind}{whose}: {problem.says}")
        if problem.fields:
            click.echo(f"    change {', '.join(problem.fields)}")
        if problem.where:
            (x0, y0), (x1, y1) = problem.where.min, problem.where.max
            click.echo(f"    at {x0:g},{y0:g} to {x1:g},{y1:g}")


def _interfaces_named(spec: str):
    """(``part[@preset]``, [interfaces]) for ``part[@preset]`` or ``part[@preset].interface``."""
    part, params, interface = _named_at(spec)
    shown = spec.partition(".")[0]
    if interface:
        try:
            return shown, [part.interface(interface, params or None)]
        except KeyError as exc:
            raise click.ClickException(str(exc.args[0])) from None
    found = part.interfaces(params or None)
    if not found:
        raise click.ClickException(f"{part.name} declares no interfaces")
    return shown, found


@parts.command("fit", short_help="How two parts' interfaces fit: whether, and how far in.")
@click.argument("a", metavar="PART[@PRESET][.INTERFACE]")
@click.argument("b", metavar="PART[@PRESET][.INTERFACE]")
@click.option("--json-out/--text", default=False, help="As JSON, for a script.")
def parts_fit(a: str, b: str, json_out: bool):
    """How an interface of one part fits an interface of another (docs/connections.md):
    it seats, is loose, will not enter, is too shallow, or its tip is blocked; how far
    the spigot goes in, how far its shoulder then stands from the mouth, and how much
    wider than the bore it is there. A part named without an interface tries each of
    its interfaces against each of the other's, those that seat first. Exits 1 when
    nothing seats. ``PART@PRESET`` stands a part at one of its presets."""
    from ..models.interfaces import fit

    part_a, ours = _interfaces_named(a)
    part_b, theirs = _interfaces_named(b)
    fits = [(f"{part_a}.{x.name}", f"{part_b}.{y.name}", fit(x, y)) for x in ours for y in theirs]
    fits.sort(key=lambda f: not f[2].seats)
    if json_out:
        click.echo(
            json.dumps(
                [{**f.model_dump(mode="json"), "a": here, "b": there} for here, there, f in fits],
                indent=2,
            )
        )
    else:
        for here, there, f in fits:
            click.echo(f"{here} ↔ {there}: {f.verdict}")
            if f.seats:
                click.echo(
                    f"    {f.seat:g} in, its shoulder {f.gap:g} from the mouth, "
                    f"{f.interference:g} wider than the bore there ({f.stretch:.1%})"
                )
            click.echo(f"    {f.reason}")
    if not any(f.seats for _, _, f in fits):
        raise SystemExit(1)


def _end_named(spec: str, pairs):
    """An end of ``part[@preset][.interface]``, a person's ``NAME=VALUE`` over its preset."""
    from ..adapters import Refused, end

    name, preset, interface = address(spec)
    part = part_or_die(name)
    overrides = parse_param_overrides(part, pairs)
    try:
        return end(part, preset, interface, overrides)
    except KeyError as exc:
        raise click.ClickException(str(exc.args[0])) from None
    except Refused as exc:
        raise click.ClickException(str(exc)) from None


def _pair(pair: str):
    if "=" not in pair:
        raise click.ClickException(f"--param expects name=value, got {pair!r}")
    name, value = pair.split("=", 1)
    return name.strip(), value.strip()


def _pairs(params: dict) -> str:
    """Parameters as the ``-p`` pairs that set them."""
    shown = (
        str(v).lower() if isinstance(v, bool) else f"{v:g}" if isinstance(v, float) else v
        for v in params.values()
    )
    return " ".join(f"-p {k}={v}" for k, v in zip(params, shown, strict=True))


@parts.command(
    "adapter", short_help="The adapter between two round ends: its parameters, and each end's fit."
)
@click.argument("a", metavar="PART[@PRESET][.INTERFACE]")
@click.argument("b", metavar="PART[@PRESET][.INTERFACE]")
@click.option(
    "--a-param",
    "-a",
    "a_pairs",
    multiple=True,
    metavar="NAME=VALUE",
    help="A number of the first end's part over its preset: what was measured. Repeatable.",
)
@click.option(
    "--b-param",
    "-b",
    "b_pairs",
    multiple=True,
    metavar="NAME=VALUE",
    help="A number of the second end's part over its preset. Repeatable.",
)
@click.option(
    "--param",
    "-p",
    "param_pairs",
    multiple=True,
    metavar="NAME=VALUE",
    help="The adapter's own parameter over what is derived: it adjusted, and each end's "
    "fit checked again. Repeatable.",
)
@click.option("--json-out/--text", default=False, help="As JSON, for a script.")
def parts_adapter(a: str, b: str, a_pairs, b_pairs, param_pairs, json_out: bool):
    """The adapter between two round ends, generated from their interfaces
    (docs/connections.md): its parameters, which of its ends meets which, and how
    each fits. An end is a part at a preset, its interface named where it has more
    than one round one: dust_port@hose_40, dust_port@port_32.end, and what a person
    measured goes over the preset (-b diameter=31.6 -b measured=true). The rule
    applied is said with it; no clearance is added, so the first print settles the
    fit. Refused, saying why, for an end that is not round, two ends that meet
    already, a wall that leaves no bore, or an adapter that would not print without
    support. Exits 1 when an adjusted adapter does not seat on both ends."""
    from ..adapters import Refused, between

    x, y = _end_named(a, a_pairs), _end_named(b, b_pairs)
    try:
        made = between(x, y)
        if param_pairs:
            # Checked with what was derived, not alone against the defaults.
            adjusted = dict(_pair(pair) for pair in param_pairs)
            made = between(made.a, made.b, {**made.params, **adjusted})
    except Refused as exc:
        raise click.ClickException(str(exc)) from None
    if json_out:
        placed, _ = made.placed()
        body = made.model_dump(mode="json")
        body["a"]["label"], body["b"]["label"] = made.a.label, made.b.label
        body["placed"] = [
            {
                "name": c.name,
                "position": c.position.to_list(),
                "turn": c.turn.to_list() if c.turn else None,
            }
            for c in placed.children
        ]
        click.echo(json.dumps(body, indent=2))
    else:
        for line in made.lines():
            click.echo(line)
        click.echo(f"  its parameters: {_pairs(made.params)}")
        click.echo(f"  the rule: {made.rule}")
        click.echo(f"  slice it: apothecary slicer slice {made.part} {_pairs(made.params)}")
    if not made.seats:
        raise SystemExit(1)


@parts.command("checklist")
@click.argument("name", required=False)
@click.option("--all", "check_all", is_flag=True, help="Every part with a wrapper")
@click.option(
    "--build-volume",
    default=None,
    metavar="X,Y,Z",
    help="Printer build volume in mm, to check the part fits it.",
)
@click.option(
    "--tolerance", default=0.5, show_default=True, help="Permitted bounds difference, in mm."
)
def parts_checklist(name, check_all, build_volume, tolerance):
    """Is this part ready to print and check against a real one?

    Answers from what this repository already knows: the geometry, the bounds
    against the real mesh, the print settings, the dimensions its sources
    disagree about, and the black boxes it is fitted around.

    A question that could not be asked is reported as `????`, never as a tick.
    Exits non-zero if anything is blocked, so it can gate a build.
    """
    from ..projects.parts.readiness import PASS, assess

    volume = None
    if build_volume:
        try:
            volume = tuple(float(v) for v in build_volume.split(","))
            if len(volume) != 3:
                raise ValueError
        except ValueError:
            raise click.ClickException("--build-volume wants three numbers: X,Y,Z") from None

    if check_all:
        names = sorted({p.name for p in scan_projects(ROOT) if p.kind == "part" and p.has_part})
    elif name:
        names = [name]
    else:
        raise click.ClickException("Specify a part name or use --all")

    any_blocked = False
    reports = []

    # Assessing renders and measures, so it is slow enough to watch.
    with status.progress(names, "Assessing") as bar:
        for part_name in bar:
            part = part_or_die(part_name)
            reports.append((part_name, assess(part, build_volume=volume, tolerance=tolerance)))

    for part_name, report in reports:
        click.echo("")
        status.heading(part_name)
        for check in report.checks:
            status.line(check.state, check.name)
            if check.detail:
                status.detail(check.detail)
            if check.fix and check.state != PASS:
                status.fix(check.fix)

        if report.ready:
            status.verdict(True, "ready to build")
        else:
            any_blocked = any_blocked or bool(report.blocked)
            summary = []
            if report.blocked:
                summary.append(f"{len(report.blocked)} blocking")
            if report.unknown:
                summary.append(f"{len(report.unknown)} unanswered")
            status.verdict(False, "not ready: " + ", ".join(summary), warn=not report.blocked)

    if len(reports) > 1:
        ready = sum(1 for _, r in reports if r.ready)
        click.echo("")
        status.verdict(
            ready == len(reports),
            f"{ready} of {len(reports)} ready to build",
            warn=ready < len(reports) and not any_blocked,
        )

    click.echo("")
    if any_blocked:
        raise SystemExit(1)


@parts.command("render", short_help="Write a SCAD file for one part, at given parameters.")
@click.argument("name")
@click.option("--params-json", type=str, help="JSON string of parameter overrides")
@click.option(
    "--template",
    type=click.Path(exists=True, dir_okay=False),
    help="Jinja2 template file for include",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(dir_okay=False),
    default="part.scad",
    show_default=True,
    help="The SCAD file to write; never the part's own source.",
)
def parts_render(name: str, params_json: str | None, template: str | None, output: str):
    """Write a SCAD file for one part: one that includes its source, through a
    Jinja2 template (templates/part.include.scad.j2 unless --template names
    another), or, for a part built by Python geometry, that geometry's SCAD at
    the parameters given. No STL is built: `apothecary parts generate-stl` builds
    one."""
    part = part_or_die(name)
    params_data = {}
    if params_json:
        try:
            params_data = json.loads(params_json)
        except Exception as e:
            raise click.ClickException(f"Invalid JSON for --params-json: {e}") from e
    params = None
    if part.params_model:
        try:
            params = part.params_model(**params_data)
        except ValidationError as e:
            raise click.ClickException(f"Invalid parameters for '{part.name}': {e}") from e
    params_json_out = params.model_dump_json() if params else "{}"
    output_path = Path(output)

    # A part built by Python geometry is written out as that geometry's SCAD.
    from ..projects.parts.stl_renderer import geometry_scad

    code = geometry_scad(part, params.model_dump() if params else {})
    if code is not None:
        output_path.write_text(code, encoding="utf-8")
        click.echo(f"Rendered parametric part '{part.name}' -> {output_path}")
        return

    # Otherwise, the template's include stub. The stub includes the source file, so writing it over that file would destroy the part.
    if output_path.resolve() == part.source_file.resolve():
        raise click.ClickException(
            f"Refusing to overwrite the part's own source file {part.source_file}; "
            "pass a different --output path."
        )
    if template:
        tpl_str = Path(template).read_text(encoding="utf-8")
    else:
        default_tpl = ROOT / "templates" / "part.include.scad.j2"
        tpl_str = (
            default_tpl.read_text(encoding="utf-8")
            if default_tpl.exists()
            else "// {{ part.name }}\ninclude <{{ source_posix }}>"
        )
    renderer = TemplateRenderer()
    ctx = {
        "part": part,
        "params_json": params_json_out,
        "source_posix": part.source_file.as_posix(),
    }
    code = renderer.render_template(tpl_str, ctx)
    output_path.write_text(code, encoding="utf-8")
    click.echo(f"Rendered part '{part.name}' -> {output_path}")


@parts.command("generate-stl")
@click.argument("name", required=False)
@click.option("--all", "generate_all", is_flag=True, help="Generate STL for all parts")
@click.option("--force", is_flag=True, help="Rebuild even an STL that is up to date")
@click.option(
    "--param",
    "-p",
    "param_pairs",
    multiple=True,
    metavar="NAME=VALUE",
    help="Override a part parameter. Repeatable. Implies --force.",
)
@click.option("--timeout", default=120, type=int, help="Timeout per part in seconds")
@click.option(
    "--openscad-path",
    type=click.Path(exists=True, dir_okay=False),
    default=None,
    help="Path to OpenSCAD executable",
)
def parts_generate_stl(
    name: str | None,
    generate_all: bool,
    force: bool,
    timeout: int,
    param_pairs: tuple[str, ...] = (),
    openscad_path: str | None = None,
):
    """Generate STL files from SCAD sources.

    STL files are not committed to git (they're in .gitignore); this builds
    them. An STL newer than its SCAD, what that SCAD includes, and its
    wrapper, rendered with the same parameters, is kept unless --force is given.

    \b
    Examples:
        apothecary parts generate-stl calibration_cube
        apothecary parts generate-stl --all
        apothecary parts generate-stl --all --force
    """
    from ..projects.parts.stl_renderer import OpenSCADRenderer, build_stl, get_renderer

    # Without --openscad-path each part picks its own (get_openscad_path).
    chosen = OpenSCADRenderer(openscad_path=openscad_path) if openscad_path else None
    renderer = chosen or get_renderer()
    if not renderer.is_available:
        raise click.ClickException(
            "OpenSCAD not found: `apothecary openscad install` installs one, with Manifold, "
            "or put the `openscad` CLI on PATH."
        )

    if generate_all and param_pairs:
        raise click.ClickException("--param overrides one part's parameters; name the part")
    if generate_all:
        to_build = [_part_of(item) for item in scan_projects(ROOT) if item.kind == "part"]
    elif name:
        to_build = [part_or_die(name)]
    else:
        raise click.ClickException("Specify a part name or use --all")

    click.echo(f"Using OpenSCAD: {renderer.openscad_path}")
    built = skipped = failed = 0
    for part in status.iterate(to_build, "Rendering"):
        # Validated here, before a render: OpenSCAD accepts any -D name.
        params = parse_param_overrides(part, param_pairs)
        if params:
            click.echo(f"  {part.name} parameters: {params}")
        result = build_stl(
            part, params, force=force or bool(params), timeout=timeout, renderer=chosen
        )
        if result.skipped == "fresh":
            status.line("skip", f"{part.name}: up to date (--force rebuilds it)", indent=0)
            skipped += 1
        elif result.skipped == "refused" and generate_all:
            status.line(
                "skip", f"{part.name}: cannot build here ({result.error_message})", indent=0
            )
            skipped += 1
        elif result.success:
            took = f"{result.render_time_seconds:.1f}s"
            status.line("pass", f"{part.name}: {result.stl_path.name} in {took}", indent=0)
            for line in result.dropped:
                status.line("warn", f"OpenSCAD dropped part of it: {line}", indent=1)
            built += 1
        else:
            status.line("fail", f"{part.name}: {result.error_message}", indent=0)
            failed += 1

    if generate_all:
        click.echo(f"\nResults: {built} generated, {skipped} skipped, {failed} failed")
    if failed:
        raise SystemExit(1)


@parts.command("elephant-walk")
@click.option(
    "--output",
    "-o",
    type=click.Path(dir_okay=False, path_type=Path),
    default=None,
    help="Where to write it (default: .cache/elephant_walk.scad)",
)
@click.option("--gap", default=10, type=int, help="Gap between parts in mm")
@click.option(
    "--ensure-stl/--no-ensure-stl", default=True, help="Build missing or stale STLs first"
)
def parts_elephant_walk(output: Path | None, gap: int, ensure_stl: bool):
    """Generate an 'elephant walk' file showing all parts in a line.

    Creates an OpenSCAD file that imports STL files and arranges them
    in a single row along the X axis, using bounding boxes to prevent
    parts from overlapping.

    It imports STL files, not SCAD modules, so it renders however each part
    defines its modules.

    \b
    Examples:
        apothecary parts elephant-walk -o preview.scad
        apothecary parts elephant-walk --gap 20
    """
    # A build product: it goes in the cache, not in parts/.
    output = output or ROOT / ".cache" / "elephant_walk.scad"
    parts_in_line = [_part_of(p) for p in scan_projects(ROOT) if p.kind == "part"]
    if not parts_in_line:
        raise click.ClickException("No parts found")

    if ensure_stl:
        from ..projects.parts.stl_renderer import build_stl, get_renderer

        if get_renderer().is_available:
            for part in parts_in_line:
                result = build_stl(part)
                if result.skipped == "fresh":
                    continue
                if result.success:
                    safe_echo(f"  {part.name} ✓", fg="green")
                else:
                    safe_echo(f"  {part.name} ✗ {result.error_message}", fg="red")

    click.echo("Calculating bounding boxes...")
    part_data = []
    for part in parts_in_line:
        box = _stl_bounds(part.get_stl_output_path())
        if box:
            lo, hi = box
            width, depth, height = (hi[axis] - lo[axis] for axis in range(3))
            part_data.append(
                {
                    "part": part,
                    "width": width,
                    "depth": depth,
                    "height": height,
                    # Center offset to place part's center at origin
                    "center_x": (lo[0] + hi[0]) / 2,
                    "center_y": (lo[1] + hi[1]) / 2,
                }
            )
            click.echo(f"  {part.name}: {width:.1f} x {depth:.1f} x {height:.1f} mm")
        else:
            # Fallback for parts without valid STL
            part_data.append(
                {
                    "part": part,
                    "width": 50,
                    "depth": 50,
                    "height": 50,
                    "center_x": 0,
                    "center_y": 0,
                }
            )
            click.echo(f"  {part.name}: (using default size)")

    # Calculate cumulative X positions (no overlap)
    x_positions = []
    current_x = 0
    for i, data in enumerate(part_data):
        half_width = data["width"] / 2
        if i == 0:
            x_positions.append(half_width)
            current_x = half_width + data["width"] / 2
        else:
            # Position so left edge is gap away from previous right edge
            x_positions.append(current_x + gap + half_width)
            current_x = x_positions[-1] + half_width

    lines = [
        "// Elephant Walk - All parts laid out in a line",
        "// Auto-generated by: apothecary parts elephant-walk",
        "//",
        "// Parts are positioned using bounding boxes to prevent overlap.",
        f"// Parts: {len(parts_in_line)}, Gap: {gap}mm",
        "",
        "// Import STL files - positioned to avoid collisions",
    ]

    # Generate import statements with calculated positions
    for data, x_pos in zip(part_data, x_positions, strict=False):
        part = data["part"]
        # import() resolves against the file doing the importing.
        rel_path = Path(os.path.relpath(part.get_stl_output_path(), output.parent)).as_posix()
        # Translate to center the part at x_pos, and center Y at 0
        translate_x = x_pos - data["center_x"]
        translate_y = -data["center_y"]
        lines.append(
            f"// {part.name} ({data['width']:.1f} x {data['depth']:.1f} x {data['height']:.1f} mm)"
        )
        lines.append(f"translate([{translate_x:.2f}, {translate_y:.2f}, 0])")
        lines.append(f'    import("{rel_path}");')
        lines.append("")

    content = "\n".join(lines)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    total_width = x_positions[-1] + part_data[-1]["width"] / 2 if x_positions else 0
    click.echo(
        f"Generated elephant walk: {len(parts_in_line)} parts, "
        f"{total_width:.1f}mm total width -> {output}"
    )
