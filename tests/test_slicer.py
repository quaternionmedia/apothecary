"""The slicer seam: a module finds its program, says what it slices, resolves a
slice's values with where each came from, and a slice keeps its G-code where the
Print card keeps a file -- against a scripted OrcaSlicer (tests/slicer_helpers.py).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from click.testing import CliRunner
from slicer_helpers import fake_calls, write_fake_orcaslicer

from apothecary.cli.main import cli
from apothecary.firmware import devices
from apothecary.models import PrintSettings
from apothecary.slicer import service
from apothecary.slicer.models import Made
from apothecary.slicer.modules import (
    NotInstalled,
    SlicerError,
    chosen_id,
    get_module,
    modules,
)
from apothecary.slicer.modules.orcaslicer import TOOL, read_estimate, seconds_of
from apothecary.slicer.profiles import Declared, load_profile, printers

ROOT = Path(__file__).resolve().parents[1]

# A 10 mm cube, as an STL: what a part's build would hand the slicer.
CUBE_STL = b"solid cube\nendsolid cube\n"


def _target(declared: dict | None = None, name: str = "calibration_cube") -> service.Target:
    settings = PrintSettings(**declared) if declared is not None else None
    return service.Target(
        made=Made(kind="part", name=name),
        declared=Declared.of(settings, f"part {name}"),
        stl=lambda log: CUBE_STL,
    )


def _slice(target, log=None, **kw):
    lines = [] if log is None else log
    printer = service.printer_named("ender3")
    return service.slice_into(target, printer, service.Here(lines.append), **kw), lines


def _by_name(record_or_settings):
    settings = getattr(record_or_settings, "settings", record_or_settings)
    return {s.name: s for s in settings}


# --- the module: what it slices, and where its program is ----------------------------


def test_orcaslicer_is_the_one_module_and_says_what_it_slices(
    fake_orcaslicer, tmp_path, monkeypatch
):
    (module,) = modules()
    assert module.id == "orcaslicer" and module.label == "OrcaSlicer"
    here = tmp_path / "here"
    here.mkdir()
    monkeypatch.chdir(here)
    status = module.status()
    # OrcaSlicer writes a result.json wherever it runs, even for --help: not here.
    assert list(here.iterdir()) == []
    assert (status.technology, status.inputs, status.writes) == ("FFF", [".stl"], [".gcode"])
    assert status.pinned == "2.4.2" and status.install == "apothecary slicer install"
    assert status.ok and status.tool.version == "2.4.2"
    assert status.tool.found_by == "APOTHECARY_ORCASLICER"
    assert status.profiles == str(fake_orcaslicer.parent.parent / "resources" / "profiles")


def test_the_program_is_the_variable_then_the_tools_dir_then_path(tmp_path, monkeypatch):
    from apothecary.slicer import orcaslicer_installer as oi

    tools = tmp_path / "tools"
    monkeypatch.setenv("APOTHECARY_TOOLS_DIR", str(tools))
    on_path = write_fake_orcaslicer(tmp_path / "on-path")
    monkeypatch.setenv("PATH", str(on_path.parent))
    monkeypatch.delenv("APOTHECARY_ORCASLICER", raising=False)
    assert TOOL.find() == (on_path, "PATH")
    # An install in the tools dir: install.json names the program, current the release.
    release = tools / "orcaslicer" / "2.4.2"
    installed = write_fake_orcaslicer(release / "squashfs-root")
    (release / "install.json").write_text(
        json.dumps(
            {
                "executable": "squashfs-root/bin/orca-slicer",
                "resources": "squashfs-root/resources",
                "method": "appimage-extracted",
            }
        )
    )
    (tools / "orcaslicer" / "current").write_text("2.4.2\n")
    assert oi.current_executable() == installed
    assert TOOL.find() == (installed, "tools dir")
    named = write_fake_orcaslicer(tmp_path / "named")
    monkeypatch.setenv("APOTHECARY_ORCASLICER", str(named))
    assert TOOL.find() == (named, "APOTHECARY_ORCASLICER")
    # "none" means none: the browser suites' servers never find a person's own.
    monkeypatch.setenv("APOTHECARY_ORCASLICER", "none")
    assert TOOL.find() == (None, None)
    status = get_module("orcaslicer").status()
    assert not status.ok and status.problems == [
        "OrcaSlicer is not installed: apothecary slicer install"
    ]


def test_an_install_that_names_a_way_out_of_its_folder_names_nothing(tmp_path, monkeypatch):
    from apothecary.slicer import orcaslicer_installer as oi

    monkeypatch.setenv("APOTHECARY_TOOLS_DIR", str(tmp_path / "tools"))
    release = tmp_path / "tools" / "orcaslicer" / "2.4.2"
    release.mkdir(parents=True)
    for bad in ("../../bin/sh", "/bin/sh", "C:/x.exe", "a/../../b"):
        (release / "install.json").write_text(json.dumps({"executable": bad}))
        assert oi.executable_for("2.4.2") is None
    (tmp_path / "tools" / "orcaslicer" / "current").write_text("../../etc\n")
    assert oi.current_version() is None


def test_a_slicer_other_than_the_pinned_one_is_noted_not_refused(
    fake_orcaslicer, tmp_path, monkeypatch
):
    other = tmp_path / "other" / "bin" / "orca-slicer"
    write_fake_orcaslicer(tmp_path / "other")
    other.write_text(other.read_text().replace("OrcaSlicer-2.4.2", "OrcaSlicer-2.3.1"))
    monkeypatch.setenv("APOTHECARY_ORCASLICER", str(other))
    status = get_module("orcaslicer").status()
    assert status.ok and status.tool.version == "2.3.1"
    assert "not the pinned 2.4.2" in status.notes[0]


def test_the_module_used_is_named_then_the_variable_then_the_printers(monkeypatch):
    profile = load_profile("ender3")
    monkeypatch.delenv("APOTHECARY_SLICER", raising=False)
    assert chosen_id(None, profile) == "orcaslicer" == profile.slicer
    monkeypatch.setenv("APOTHECARY_SLICER", "prusaslicer")
    assert chosen_id(None, profile) == "prusaslicer"
    assert chosen_id("cura", profile) == "cura"
    with pytest.raises(SlicerError, match="no slicer 'prusaslicer'"):
        get_module(chosen_id(None, profile))


# --- the printer's profile, kept with its part ------------------------------------------


def test_the_ender3_keeps_its_profile_and_says_where_each_value_came_from():
    assert printers() == ["ender3"]
    profile = load_profile("ender3")
    assert profile.file == "parts/ender3/slicer.json"
    section = profile.section("orcaslicer")
    assert (section["vendor"], section["machine"]) == ("Creality", "Creality Ender-3 0.4 nozzle")
    held = section["set"]["machine"]
    assert held["printable_area"]["value"] == ["0x0", "220x0", "220x220", "0x220"]
    assert held["printable_height"]["value"] == "250"
    assert all(entry["source"] for entry in held.values())
    # The bench's measurements, each with its source and how a slice uses it.
    assert profile.measured["probe_offset"].value == {"x": -44.0, "y": -10.0, "z": -3.15}
    assert "M851" in profile.measured["probe_offset"].source
    assert profile.measured["build_volume"].value == [220, 220, 250]
    assert all(m.source and m.used for m in profile.measured.values())
    # The part's own figures agree with the profile's build volume.
    from apothecary.projects.parts import ender3

    assert [ender3.BUILD.x, ender3.BUILD.y, ender3.BUILD.z] == profile.measured[
        "build_volume"
    ].value


def test_the_probe_offset_is_held_and_not_added_to_the_slicers_z(fake_orcaslicer):
    """The firmware applies M851 when G28 homes Z with the probe; a slicer that added it
    too would drive the nozzle 3.15 mm into the bed."""
    resolved = get_module("orcaslicer").settings(load_profile("ender3"), Declared(by="part x"))
    z = _by_name(resolved)["z_offset"]
    assert z.value == "0" and z.origin == "printer" and "M851 Z-3.15" in z.source
    assert "apply it a second time" in z.note
    assert resolved.configs["machine"]["z_offset"] == "0"


# --- a slice's values, and where each came from -----------------------------------------


def test_a_parts_declared_settings_win_and_the_printer_fills_the_rest(fake_orcaslicer):
    resolved = get_module("orcaslicer").settings(
        load_profile("ender3"),
        Declared.of(
            PrintSettings(nozzle_diameter=0.4, layer_height=0.12, tolerance=0.1), "part cube"
        ),
    )
    shown = _by_name(resolved)
    assert shown["layer_height"].value == "0.12" and shown["layer_height"].origin == "declared"
    assert shown["layer_height"].source == "part cube"
    assert resolved.configs["process"]["layer_height"] == "0.12"
    assert shown["nozzle_diameter"].origin == "declared"
    # wall_thickness was not declared (the model's default is not a declaration).
    assert shown["wall_loops"].origin == "printer" and shown["wall_loops"].value == "2"
    assert "0.20mm Standard @Creality Ender3" in shown["wall_loops"].source
    # The tolerance is the part's geometry's; nothing is passed for it.
    assert shown["tolerance"].origin == "declared"
    assert "not passed to the slicer" in shown["tolerance"].note
    assert "tolerance" not in json.dumps(resolved.configs)
    # Each base profile, flattened along its chain, and named in the answer.
    assert shown["machine profile"].note == (
        "Creality Ender-3 0.4 nozzle < fdm_creality_common < fdm_machine_common"
    )
    assert resolved.configs["machine"]["max_layer_height"] == [
        "0.36"
    ]  # the child's over its parent's
    assert resolved.configs["machine"]["gcode_flavor"] == "marlin"  # the grandparent's


def test_a_declared_wall_thickness_is_as_many_lines_of_the_nozzle_as_reach_it(fake_orcaslicer):
    settings = get_module("orcaslicer").settings
    for thickness, loops in ((1.2, "3"), (3.0, "8"), (0.4, "1"), (1.0, "3")):
        resolved = settings(
            load_profile("ender3"),
            Declared.of(PrintSettings(wall_thickness=thickness), "part tray"),
        )
        wall = _by_name(resolved)["wall_loops"]
        assert (wall.value, wall.origin) == (loops, "declared")
        assert resolved.configs["process"]["wall_loops"] == loops


def test_a_part_asking_for_another_nozzle_or_layers_it_cannot_print_is_refused(fake_orcaslicer):
    settings = get_module("orcaslicer").settings
    with pytest.raises(SlicerError, match="declares a 0.6 mm nozzle.*cannot change a nozzle"):
        settings(load_profile("ender3"), Declared.of(PrintSettings(nozzle_diameter=0.6), "part p"))
    with pytest.raises(SlicerError, match="declares 0.5 mm layers.*prints 0.08 to 0.36 mm"):
        settings(load_profile("ender3"), Declared.of(PrintSettings(layer_height=0.5), "part p"))


def test_a_declared_brim_goes_round_each_pieces_outside_and_none_at_zero(fake_orcaslicer):
    settings = get_module("orcaslicer").settings
    resolved = settings(
        load_profile("ender3"), Declared.of(PrintSettings(brim_width=3.0), "part r")
    )
    process, shown = resolved.configs["process"], _by_name(resolved)
    assert (process["brim_type"], process["brim_width"]) == ("outer_only", "3")
    assert shown["brim_type"].origin == "declared" and "3 mm brim" in shown["brim_type"].note
    none = settings(load_profile("ender3"), Declared.of(PrintSettings(brim_width=0.0), "part r"))
    assert none.configs["process"]["brim_type"] == "no_brim"
    # Not declared, the printer's process says (the model's default is not a declaration).
    plain = settings(load_profile("ender3"), Declared.of(PrintSettings(layer_height=0.2), "part r"))
    assert (
        _by_name(plain).get("brim_type") is None
        or _by_name(plain)["brim_type"].origin != "declared"
    )


def test_a_declared_skirt_is_that_many_loops_and_none_at_zero(fake_orcaslicer):
    settings = get_module("orcaslicer").settings
    none = settings(load_profile("ender3"), Declared.of(PrintSettings(skirt_loops=0), "part r"))
    assert none.configs["process"]["skirt_loops"] == "0"
    shown = _by_name(none)["skirt_loops"]
    assert (shown.origin, shown.source, shown.note) == ("declared", "part r", "no skirt")
    one = settings(load_profile("ender3"), Declared.of(PrintSettings(skirt_loops=1), "part r"))
    assert one.configs["process"]["skirt_loops"] == "1"
    # Not declared, the printer's process says.
    plain = settings(load_profile("ender3"), Declared.of(PrintSettings(layer_height=0.2), "part r"))
    assert "skirt_loops" not in _by_name(plain)


def test_a_part_s_levelling_is_its_slices_where_the_slice_asks_none():
    """bed_shims declares a probe first: its slice probes unless the Print window's row
    asks another levelling, and a part that declares none leaves the printer's own."""
    from types import SimpleNamespace

    from apothecary.projects.parts import bed_shims
    from apothecary.slicer import compose, service

    shims = SimpleNamespace(
        declared=Declared.of(bed_shims.DEFAULT.print_settings, "part bed_shims")
    )
    asked, by = service.asked_levelling(shims, None)
    assert (asked, by) == ("probe-each-print", "part bed_shims, which declares it,")
    assert service.asked_levelling(shims, "home") == ("home", "this slice")
    plain = SimpleNamespace(declared=Declared.of(PrintSettings(layer_height=0.2), "part r"))
    assert service.asked_levelling(plain, None) == (None, "this slice")
    probed = compose.levelled(load_profile("ender3"), asked, by)
    assert probed.start.modules == ["home", "first-layer-offset", "parking", "probe-each-print"]
    assert probed.start.source.startswith(
        "part bed_shims, which declares it, asked 'probe-each-print'"
    )


def test_a_slice_of_a_part_that_declares_a_probe_first_probes(fake_orcaslicer):
    record, _ = _slice(_target({"levelling": "probe-each-print"}, name="bed_shims"))
    start = _by_name(record)["start"]
    assert start.value == ["home", "first-layer-offset", "parking", "probe-each-print"]
    assert "part bed_shims, which declares it, asked" in start.source
    record, _ = _slice(_target({"levelling": "probe-each-print"}), levelling="home")
    assert _by_name(record)["start"].value == ["home", "first-layer-offset", "parking"]


def test_a_slices_adhesion_goes_over_what_the_part_declares(fake_orcaslicer):
    from apothecary.projects.parts import bed_shims

    settings = get_module("orcaslicer").settings
    shims = Declared.of(bed_shims.DEFAULT.print_settings, "part bed_shims")
    assert shims.adhered(None) is shims
    raft = settings(load_profile("ender3"), shims.adhered("raft"))
    process, shown = raft.configs["process"], _by_name(raft)
    assert (process["raft_layers"], process["brim_type"]) == ("3", "no_brim")
    assert shown["raft_layers"].source == "part bed_shims, this slice's adhesion 'raft'"
    assert process["layer_height"] == "0.1"  # what the part declares otherwise stands
    brim = settings(load_profile("ender3"), shims.adhered("brim")).configs["process"]
    assert (brim["brim_type"], brim["brim_width"], brim["raft_layers"]) == ("outer_only", "5", "0")
    with pytest.raises(SlicerError, match="adhesion is one of brim, raft, none"):
        shims.adhered("glue")


def test_the_parts_that_declare_print_settings_declare_only_what_they_set():
    from apothecary.projects.parts import calibration_cube, datum_core

    cube = Declared.of(calibration_cube.DEFAULT.print_settings, "part calibration_cube")
    assert cube.values == {"nozzle_diameter": 0.4, "layer_height": 0.2, "tolerance": 0.1}
    tray = Declared.of(datum_core.DEFAULT.print_settings, "part datum_core")
    assert tray.values["wall_thickness"] == 3.0
    from apothecary.projects.parts import bed_shims

    shims = Declared.of(bed_shims.DEFAULT.print_settings, "part bed_shims")
    assert shims.values == {
        "nozzle_diameter": 0.4,
        "layer_height": 0.1,
        "brim_width": 0.0,
        "skirt_loops": 0,
        "levelling": "probe-each-print",
    }
    assert Declared.of(None, "piece box").values == {}


def test_a_profile_that_names_no_section_for_the_slicer_or_no_source_is_refused(tmp_path):
    from apothecary.slicer.profiles import read_profile

    path = tmp_path / "slicer.json"
    path.write_text(json.dumps({"slicer": "orcaslicer"}))
    with pytest.raises(SlicerError, match="no 'orcaslicer' section"):
        read_profile("p", path).section("orcaslicer")
    path.write_text("{not json")
    with pytest.raises(SlicerError, match="not a slicer profile"):
        read_profile("p", path)


def test_a_vendor_index_that_points_out_of_its_folder_names_no_profile(tmp_path):
    from slicer_helpers import write_profiles

    from apothecary.slicer.modules.orcaslicer import flatten, vendor_index

    profiles = write_profiles(tmp_path / "resources")
    index = json.loads((profiles / "Creality.json").read_text())
    index["machine_list"].append({"name": "Escape", "sub_path": "../../../etc/passwd"})
    (profiles / "Creality.json").write_text(json.dumps(index))
    found = vendor_index(tmp_path / "resources", "Creality")
    assert "Escape" not in found and "Creality Ender-3 0.4 nozzle" in found
    with pytest.raises(SlicerError, match="no machine profile 'Escape'"):
        flatten(found, "Escape", "machine")
    with pytest.raises(SlicerError, match="not an OrcaSlicer vendor profile name"):
        vendor_index(tmp_path / "resources", "../Creality")


# --- a slice: the G-code kept where the Print card keeps a file --------------------------


def test_a_slice_keeps_its_gcode_in_the_print_cards_file_box_with_its_record(fake_orcaslicer):
    record, lines = _slice(_target({"nozzle_diameter": 0.4, "layer_height": 0.2, "tolerance": 0.1}))
    kept = devices.print_file(record.file_id)
    assert kept is not None and kept.name == "calibration_cube.gcode"
    assert [f.id for f in devices.print_files()] == [record.file_id]
    assert kept.problems == [] and kept.lines == record.lines > 0
    assert record.slicer == "orcaslicer" and record.slicer_version == "2.4.2"
    assert (record.made.kind, record.made.name) == ("part", "calibration_cube")
    assert (record.printer.part, record.printer.name) == ("ender3", "ender3")
    # OrcaSlicer's own estimate, as it wrote it into the G-code.
    e = record.estimate
    assert (e.time, e.seconds, e.first_layer) == ("1h 2m 3s", 3723, "48s")
    assert (e.filament_mm, e.filament_cm3, e.filament_g, e.layers) == (263.81, 0.63, 0.79, 3)
    # Where the extruding moves reach: the square, at the declared layer height.
    assert record.bounds.min == [105.0, 105.0, 0.2] and record.bounds.max == [115.0, 115.0, 0.6]
    assert record.messages == []
    # The record is kept beside the file, and is read back as written.
    assert service.get_record(record.file_id) == record
    assert service.records() == [record]
    # The slicer was handed the three profiles, as user profiles of OrcaSlicer's own.
    (argv,) = [a for a in fake_calls(fake_orcaslicer) if "--slice" in a]
    machine, process = argv[argv.index("--load-settings") + 1].split(";")
    assert argv[argv.index("--arrange") + 1] == "1" and argv[argv.index("--orient") + 1] == "0"
    assert "--ensure-on-bed" in argv and argv[-1].endswith("model.stl")
    assert "Slicing part calibration_cube for ender3" in lines[0]


def test_the_slices_own_folder_is_gone_when_it_ends(fake_orcaslicer):
    _slice(_target())
    work = service.slices_dir() / "work"
    assert work.is_dir() and list(work.iterdir()) == []


def test_a_slice_is_forgotten_with_its_file(fake_orcaslicer):
    record, _ = _slice(_target())
    assert devices.delete_print_file(record.file_id)
    assert service.get_record(record.file_id) is None
    assert not (service.slices_dir() / f"{record.file_id}.json").exists()
    assert service.records() == []
    assert service.get_record("../../etc/passwd") is None


def test_a_failed_slice_says_the_slicers_errors_by_line_and_keeps_nothing(
    fake_orcaslicer, monkeypatch
):
    monkeypatch.setenv("FAKE_ORCA", "outside")
    lines: list = []
    with pytest.raises(service.SliceFailed) as failed:
        _slice(_target(), log=lines)
    exc = failed.value
    assert "OrcaSlicer failed (exit 205)" in str(exc)
    assert "located over the boundary of the heated bed" in str(exc)
    said = [(m.level, m.line, m.text) for m in exc.messages]
    assert ("error", 1, "[error] run found error, return -51, exit...") in said
    assert ("warning", 2, "Warning: the bed is small") in said
    assert (
        "error",
        None,
        "Some objects are located over the boundary of the heated bed. (code -51)",
    ) in said
    assert _by_name(exc.settings)["layer_height"].origin == "printer"
    assert devices.print_files() == []


def test_a_slicer_that_writes_no_gcode_is_a_failure(fake_orcaslicer, monkeypatch):
    monkeypatch.setenv("FAKE_ORCA", "silent")
    with pytest.raises(SlicerError, match="OrcaSlicer wrote no G-code"):
        _slice(_target())
    assert devices.print_files() == []


def test_no_slicer_installed_is_said_before_anything_is_built(fake_orcaslicer, monkeypatch):
    monkeypatch.setenv("APOTHECARY_ORCASLICER", "none")
    built = []
    target = _target()
    target.stl = lambda log: built.append(1) or CUBE_STL
    with pytest.raises(NotInstalled, match="apothecary slicer install"):
        _slice(target)
    assert built == []


def test_a_refused_part_builds_nothing(fake_orcaslicer):
    built = []
    target = _target({"nozzle_diameter": 0.8})
    target.stl = lambda log: built.append(1) or CUBE_STL
    with pytest.raises(SlicerError, match="cannot change a nozzle"):
        _slice(target)
    assert built == [] and fake_calls(fake_orcaslicer) == [["--help"]]


def test_where_the_moves_reach_follows_absolute_and_relative_moves(tmp_path):
    path = tmp_path / "moves.gcode"
    path.write_text(
        "G90\nM82\nG92 E0\nG1 X10 Y10 Z0.2\nG1 X20 E1 ; extrudes\nG1 X30 E1 ; no: E did not grow\n"
        "G91\nG1 Y5 E0.5 ; relative now\nG90\nG1 X200 Y200 ; travel\nG92 E0\nG1 X210 E0.1\n"
    )
    bounds = service.gcode_bounds(path)
    assert bounds.min == [10.0, 10.0, 0.2] and bounds.max == [210.0, 200.0, 0.2]
    path.write_text("G28\nG1 X10 Y10\n")
    assert service.gcode_bounds(path) is None


def test_the_estimate_is_read_from_the_slicers_own_comments(tmp_path):
    path = tmp_path / "e.gcode"
    path.write_text(
        "; HEADER_BLOCK_START\n; total layer number: 50\n; HEADER_BLOCK_END\nG1 X1\n"
        "; filament used [mm] = 263.81, 10.19\n; filament used [g] = 0.79\n"
        "; estimated printing time (normal mode) = 2d 1h 0m 5s\n"
    )
    found = read_estimate(path)
    assert found == {
        "layers": 50,
        "filament_mm": 274.0,
        "filament_g": 0.79,
        "time": "2d 1h 0m 5s",
        "seconds": 176405,
    }
    assert seconds_of("8m 56s") == 536 and seconds_of("") is None


# --- the command line --------------------------------------------------------------------


def test_slicer_status_says_what_each_slicer_slices_and_where_it_is(fake_orcaslicer):
    result = CliRunner().invoke(cli, ["slicer", "status"])
    assert result.exit_code == 0, result.output
    assert "OrcaSlicer (used):" in result.output
    assert "slices .stl into .gcode for FFF printers; pinned 2.4.2" in result.output
    assert f"{fake_orcaslicer} (APOTHECARY_ORCASLICER): 2.4.2" in result.output


def test_slicer_slice_slices_a_part_and_keeps_its_gcode(fake_orcaslicer, monkeypatch):
    monkeypatch.setattr(
        service, "part_target", lambda name, site=None, path=None: _target({"layer_height": 0.12})
    )
    result = CliRunner().invoke(cli, ["slicer", "slice", "calibration_cube", "--json-out"])
    assert result.exit_code == 0, result.output
    record = json.loads(result.output)
    assert devices.print_file(record["file_id"]).name == "calibration_cube.gcode"
    assert {s["name"]: s["origin"] for s in record["settings"]}["layer_height"] == "declared"
    text = CliRunner().invoke(cli, ["slicer", "slice", "calibration_cube"])
    assert text.exit_code == 0, text.output
    assert "orcaslicer estimates 1h 2m 3s, 0.79 g (263.81 mm) of filament, 3 layers" in text.output
    assert "extrudes from (105.0, 105.0, 0.12) to (115.0, 115.0, 0.36)" in text.output


def test_slicer_slice_at_parameters_slices_the_variant_they_render(fake_orcaslicer, monkeypatch):
    """`-p`: the part rendered at those parameters into the cache of variants, as the
    page's Apply renders it, and that variant sliced -- not its own STL at its defaults,
    which a build for a slice would put back over a render made with them."""
    from apothecary.projects.parts import variants

    asked = []

    def target(name, site=None, path=None, variant=None):
        asked.append(variant)
        return _target({"layer_height": 0.12}, name)

    made = []

    def make_variant(part, params=None, **kw):
        made.append((part.name, dict(params)))
        return variants.Made(key="0123456789abcdef01234567", params=dict(params))

    monkeypatch.setattr(service, "part_target", target)
    monkeypatch.setattr(variants, "make_variant", make_variant)
    result = CliRunner().invoke(
        cli, ["slicer", "slice", "hose_adapter", "-p", "step=false", "-p", "b_d=31.6", "--json-out"]
    )
    assert result.exit_code == 0, result.output
    assert made == [("hose_adapter", {"step": False, "b_d": 31.6})]
    assert asked[-1] == "0123456789abcdef01234567"
    bad = CliRunner().invoke(cli, ["slicer", "slice", "hose_adapter", "-p", "nope=1"])
    assert bad.exit_code != 0 and "unknown parameter(s): nope" in bad.output
    node = CliRunner().invoke(cli, ["slicer", "slice", "garage/bin_1", "-p", "b_d=3"])
    assert node.exit_code != 0 and "not a site's node" in node.output


def test_slicer_slice_refuses_a_part_that_is_not_one(fake_orcaslicer):
    result = CliRunner().invoke(cli, ["slicer", "slice", "no_such_part"])
    assert result.exit_code != 0 and "no part named 'no_such_part'" in result.output
    result = CliRunner().invoke(cli, ["slicer", "slice", "calibration_cube", "--printer", "fifel"])
    assert result.exit_code != 0 and "keeps no slicer profile" in result.output


def test_a_part_target_builds_the_parts_own_stl(fake_orcaslicer, monkeypatch, tmp_path):
    from apothecary.projects.parts import stl_renderer
    from apothecary.projects.parts.stl_renderer import RenderResult

    stl = tmp_path / "cube.stl"
    stl.write_bytes(CUBE_STL)
    built = []

    def build_stl(part, params=None, **kw):
        built.append(part.name)
        return RenderResult(success=True, stl_path=stl, skipped="fresh")

    monkeypatch.setattr(stl_renderer, "build_stl", build_stl)
    target = service.part_target("calibration_cube")
    assert target.declared.by == "part calibration_cube"
    assert target.declared.values["layer_height"] == 0.2
    lines: list = []
    assert target.stl(lines.append) == CUBE_STL and built == ["calibration_cube"]
    assert lines == [f"STL: {stl} (up to date)"]


# --- what a slice is composed from: the start, the filament, a word's settings --------


def test_the_start_is_composed_from_the_pieces_the_printer_names(fake_orcaslicer):
    """printer_1's start is `home` -- its profile's own start, which homes and does no
    levelling -- and the first-layer offset kept for it; its filament the one loaded on
    it, its profile's own until one is said; the answer says each and why."""
    profile = load_profile("ender3")
    assert profile.start.modules == ["home", "first-layer-offset", "parking"]
    assert "owner" in profile.start.source
    assert profile.filament.modules == ["choose"] and "owner" in profile.filament.source
    resolved = get_module("orcaslicer").settings(profile, Declared(by="part x"))
    shown = _by_name(resolved)
    assert shown["start"].value == ["home", "first-layer-offset", "parking"]
    assert shown["start"].origin == "printer"
    assert "home: the printer's own start" in shown["start"].note
    assert "no levelling" in shown["start"].note
    assert "first-layer-offset: raise or lower the nozzle" in shown["start"].note
    assert shown["filament"].value == ["choose"]
    assert shown["filament"].note.endswith(": Creality Generic PLA")
    start = resolved.configs["machine"]["machine_start_gcode"]
    assert "G28 ; home all axis" in start and "M420" not in start and "G29" not in start


def test_the_composed_start_reaches_the_gcode(fake_orcaslicer):
    record, _ = _slice(_target())
    text = Path(devices.prints_dir() / f"{record.file_id}.gcode").read_text()
    lines = text.splitlines()
    homes = lines.index("G28 ; home all axis")
    first = next(i for i, line in enumerate(lines) if " E" in line and line.startswith("G1"))
    assert homes < first and not [line for line in lines if line.startswith(("M420", "G29"))]


@pytest.mark.parametrize(
    "kind, named, said",
    [
        ("start", ["stored-mesh", "home"], "a start begins with 'home'"),
        ("start", ["home", "probe-each-print", "probe-each-print"], "a start piece is named once"),
        ("start", [], "a start begins with 'home'"),
        ("start", ["home", "levelling"], "no start piece 'levelling'"),
        ("filament", ["choose", "printer"], "one filament piece, not 2"),
        ("filament", [], "one filament piece, not 0"),
    ],
)
def test_a_profile_that_names_a_stub_or_no_such_piece_is_refused_before_anything_is_built(
    fake_orcaslicer, kind, named, said
):
    profile = load_profile("ender3")
    setattr(profile, kind, profile.start.model_copy(update={"modules": named}))
    with pytest.raises(SlicerError, match=re.escape(said)):
        get_module("orcaslicer").settings(profile, Declared(by="part x"))
    assert fake_calls(fake_orcaslicer) == []  # not even OrcaSlicer's --help


def test_a_stub_named_is_refused_saying_what_it_will_do():
    from apothecary.slicer import compose

    profile = load_profile("ender3")
    with pytest.raises(SlicerError, match="'word-print-settings' is a stub, not built yet"):
        compose.chosen(compose.DECLARED, ["word-print-settings"], profile)
    with pytest.raises(SlicerError, match="what it will do: a word declares print settings"):
        compose.chosen(compose.DECLARED, ["word-print-settings"], profile)


def test_a_start_that_does_not_home_is_refused(fake_orcaslicer):
    from slicer_helpers import CREALITY

    common = CREALITY["machine"]["fdm_creality_common"]
    profiles = fake_orcaslicer.parent.parent / "resources" / "profiles" / "Creality" / "machine"
    without = dict(common, machine_start_gcode="M140 S60\nM104 S200")
    (profiles / "fdm_creality_common.json").write_text(json.dumps(without))
    with pytest.raises(SlicerError, match=r"does not home \(no G28\)"):
        get_module("orcaslicer").settings(load_profile("ender3"), Declared(by="part x"))


def test_every_piece_says_what_it_does_and_the_stubs_are_the_ones_decided():
    from apothecary.slicer import compose

    assert [(p.kind, p.id) for p in compose.pieces() if not p.stub] == [
        ("start", "home"),
        ("start", "stored-mesh"),
        ("start", "probe-each-print"),
        ("start", "first-layer-offset"),
        ("start", "parking"),
        ("filament", "printer"),
        ("filament", "choose"),
    ]
    assert {(p.kind, p.id) for p in compose.pieces() if p.stub} == {
        ("declared", "word-print-settings"),
    }
    assert all(p.does for p in compose.pieces())


# --- the levelling pieces: the stored mesh turned on, and a probe before each print ------

PORT = "/dev/ttyFAKE1"
BOARD = "MADEUPENDER1"  # the printer's mainboard by its USB bridge's serial number


def _printer_on(port: str = PORT) -> None:
    """The record an identification of the printer's mainboard leaves on ``port``: a
    port's readings are the readings of the board on it (``devices.leveling_records``)."""
    from datetime import datetime, timezone

    from apothecary.firmware.models import DeviceInfo, PrinterInfo

    printer = PrinterInfo(
        firmware_name="Marlin TH3D UFW 2.94a",
        dialect="marlin",
        machine="printer",
        identified_at=datetime.now(timezone.utc),
    )
    devices.get_state().remember_device(
        DeviceInfo(port=port, vid="0x0403", pid="0x6001", serial_number=BOARD, printer=printer)
    )


def _reading(board: str, method: str, range_mm: float, at: str) -> str:
    """A bed reading ``board`` took on ``PORT``, kept as a reading is; its id."""
    from apothecary.firmware.models import LevelingRecord

    stamp = at[:19].replace("-", "").replace(":", "")
    record = LevelingRecord(
        id=f"{stamp}-{board}",
        port=PORT,
        at=at,
        method=method,
        mesh=[[0.0, range_mm], [0.0, 0.0]],
        stats={"range": range_mm},
        firmware="Marlin TH3D UFW 2.94a",
        board=board,
        machine="printer",
    )
    devices._save_leveling(record)
    return record.id


def _start(*modules: str):
    """printer_1's profile with its start composed from ``modules``."""
    profile = load_profile("ender3")
    profile.start = profile.start.model_copy(update={"modules": list(modules)})
    return profile


def test_the_stored_mesh_goes_on_after_homing_when_the_boards_newest_reading_is_a_probe_under_the_bound(
    fake_orcaslicer,
):
    """M420 S1 on the line after G28, which turns levelling off, only when the board's
    newest reading is a probe whose range is under the bound the profile holds: a
    reading of what the board stores (M420 V) does not say the bed is that, and a bed
    further out than the bound is trammed, not corrected."""
    _printer_on()
    _reading(BOARD, "read", 2.34, "2026-11-07T09:00:00+00:00")
    _reading(BOARD, "probe", 0.25, "2026-11-07T10:00:00+00:00")
    resolved = get_module("orcaslicer").settings(
        _start("home", "stored-mesh"), Declared(by="part x"), port=PORT
    )
    lines = resolved.configs["machine"]["machine_start_gcode"].splitlines()
    assert lines[lines.index("G28 ; home all axis") + 1].startswith("M420 S1")
    assert not [line for line in lines if line.startswith("G29")]
    shown = _by_name(resolved)
    assert shown["start"].value == ["home", "stored-mesh"] and shown["start"].origin == "printer"
    assert "stored-mesh: after G28, turn on the bed mesh the printer stored" in shown["start"].note


@pytest.mark.parametrize(
    "readings, port, bound_held, said",
    [
        ([(BOARD, "probe", 0.25)], None, True, "ender3's board is on no known port"),
        ([], PORT, True, f"no bed reading of the board on {PORT}"),
        ([("ANOTHERBOARD", "probe", 0.25)], PORT, True, f"no bed reading of the board on {PORT}"),
        (
            [(BOARD, "probe", 0.25), (BOARD, "read", 0.25)],
            PORT,
            True,
            "is a read of what the board holds (M420 V), not a probe",
        ),
        ([(BOARD, "probe", 0.83)], PORT, True, "found a range of 0.83 mm, not under the 0.3 mm"),
        ([(BOARD, "probe", 0.3)], PORT, True, "found a range of 0.3 mm, not under the 0.3 mm"),
        ([(BOARD, "probe", 0.25)], PORT, False, "holds no bound (measured.mesh_range_bound)"),
    ],
)
def test_a_stored_mesh_is_refused_unless_the_boards_newest_reading_is_a_probe_under_the_bound(
    fake_orcaslicer, readings, port, bound_held, said
):
    _printer_on()
    for hour, (board, method, range_mm) in enumerate(readings, start=9):
        _reading(board, method, range_mm, f"2026-11-07T{hour:02d}:00:00+00:00")
    profile = _start("home", "stored-mesh")
    if not bound_held:
        del profile.measured["mesh_range_bound"]
    with pytest.raises(SlicerError, match=re.escape(said)):
        get_module("orcaslicer").settings(profile, Declared(by="part x"), port=port)
    assert fake_calls(fake_orcaslicer) == []  # refused before OrcaSlicer is asked anything


def test_the_bound_a_probes_range_must_be_under_is_the_profiles_with_its_source(fake_orcaslicer):
    bound = load_profile("ender3").measured["mesh_range_bound"]
    assert bound.value == 0.3 and bound.unit == "mm"
    assert "2026-11-07-machine-setup" in bound.source and "stored-mesh" in bound.used


def test_a_slice_levels_as_it_asks_over_the_profile_and_the_profile_is_untouched(
    fake_orcaslicer,
):
    """The Print window's levelling for one slice: a probe first, none, or the
    profile's own; the profile itself keeps what it names."""
    from apothecary.slicer import compose

    profile = load_profile("ender3")
    assert profile.start.modules == ["home", "first-layer-offset", "parking"]
    probed = compose.levelled(profile, "probe-each-print")
    assert probed.start.modules == ["home", "first-layer-offset", "parking", "probe-each-print"]
    assert "this slice asked 'probe-each-print'" in probed.start.source
    assert profile.start.modules == ["home", "first-layer-offset", "parking"]  # the profile's own
    lines = (
        get_module("orcaslicer")
        .settings(probed, Declared(by="part x"))
        .configs["machine"]["machine_start_gcode"]
        .splitlines()
    )
    assert lines.index(next(ln for ln in lines if ln.startswith("M190"))) + 1 == lines.index(
        next(ln for ln in lines if ln.startswith("G29"))
    )
    assert compose.levelled(_start("home", "probe-each-print"), "home").start.modules == ["home"]
    assert compose.levelled(profile, None) is profile
    with pytest.raises(SlicerError, match="a slice levels by one of home, stored-mesh"):
        compose.levelled(profile, "G29 P1")


def test_a_probe_each_print_goes_after_homing_and_the_wait_for_the_bed(fake_orcaslicer):
    """G29 after the last G28 and, when the start then waits for the bed (M190), after
    that wait, so the bed is probed at the temperature it prints at."""
    from apothecary.slicer import compose

    resolved = get_module("orcaslicer").settings(
        _start("home", "probe-each-print"), Declared(by="part x")
    )
    lines = resolved.configs["machine"]["machine_start_gcode"].splitlines()
    at = {
        code: next(i for i, line in enumerate(lines) if line.startswith(code))
        for code in ("G28", "M190", "G29", "M109")
    }
    assert at["G28"] < at["M190"] < at["G29"] < at["M109"] and at["G29"] == at["M190"] + 1
    # No stored mesh is turned on before the probe: the one M420 follows G29, turning on
    # the mesh it found and having the board say it, then the probe's offset.
    m420 = [i for i, line in enumerate(lines) if line.startswith("M420")]
    assert m420 == [at["G29"] + 1] and lines[at["G29"] + 2].startswith("M851")
    assert "probe-each-print: after G28, probe the bed" in _by_name(resolved)["start"].note
    probe = [compose.piece("start", "home"), compose.piece("start", "probe-each-print")]
    assert (
        compose.compose_start("G28\nM109 S220\n", probe)
        == compose.AS_SLICED + f"G28\n{compose.PROBE_LINE}\nM109 S220\n"
    )
    assert compose.compose_start("G28 X Y\nM190 S60\nG28 Z\nG1 Z5", probe) == (
        compose.AS_SLICED + f"G28 X Y\nM190 S60\nG28 Z\n{compose.PROBE_LINE}\nG1 Z5"
    )
    mesh = [compose.piece("start", "home"), compose.piece("start", "stored-mesh")]
    assert (
        compose.compose_start("G28\nM190 S60", mesh) == compose.AS_SLICED + f"G28\n{compose.STORED_MESH_LINE}\nM190 S60"
    )


# OrcaSlicer 2.4.2's start for the Creality Ender-3 0.4 nozzle, as its profile has it.
ENDER_START = """G90 ; use absolute coordinates
M83 ; extruder relative mode
M140 S[bed_temperature_initial_layer_single] ; set final bed temp
M104 S150 ; set temporary nozzle temp to prevent oozing during homing
G4 S10 ; allow partial nozzle warmup
G28 ; home all axis
G1 Z50 F240
G1 X2 Y10 F3000
M104 S[nozzle_temperature_initial_layer] ; set final nozzle temp
M190 S[bed_temperature_initial_layer_single] ; wait for bed temp to stabilize
M109 S[nozzle_temperature_initial_layer] ; wait for nozzle temp to stabilize
G1 Z0.28 F240
G92 E0
G1 Y140 E10 F1500 ; prime the nozzle
G1 X2.3 F5000
G92 E0
G1 Y10 E10 F1200 ; prime the nozzle
G92 E0"""


def test_a_probe_each_print_leaves_the_nozzle_standing_by_and_puts_the_head_back(
    fake_orcaslicer,
):
    """The profile's own start sets the nozzle to its temperature before it waits for the
    bed. With the bed probed first, that line is after the probe, so the nozzle stands by
    through the wait and the probe. The probe leaves the head over its last point, so the
    start's last move in the plane is made again before the prime."""
    from apothecary.slicer import compose

    probe = [compose.piece("start", "home"), compose.piece("start", "probe-each-print")]
    lines = compose.compose_start(ENDER_START, probe).splitlines()

    def at(begins: str, after: int = 0) -> int:
        return next(i for i, line in enumerate(lines) if i >= after and line.startswith(begins))

    # Between the homing and the probe the nozzle is set to nothing past standby.
    probed = at("G29")
    hot = [
        line
        for line in lines[at("G28") : probed]
        if line.startswith("M104") and not compose._stands_by(line)
    ]
    assert hot == []
    assert any(line.startswith("M104 S150") for line in lines[:probed])
    # After the probe: the head back at the prime's start, then the nozzle's own heat,
    # then the start's wait for it, then the prime.
    back = at("G1 X2 Y10", probed)
    final = at("M104", probed)
    assert probed < back < final < at("M109") < at("G1 Y140")
    assert lines[back].endswith("; back where the start had the head")
    assert not compose._stands_by(lines[final])
    # A start with no move in the plane, or no nozzle line, is left as it was but for
    # the probe; a standby line stays where it is.
    assert compose.compose_start("G28\nM104 S150\nM190 S60\nM109 S220", probe) == (
        compose.AS_SLICED + f"G28\nM104 S150\nM190 S60\n{compose.PROBE_LINE}\nM109 S220"
    )
    assert compose.compose_start("G28\nG1 X5 Y5\nM104 S215\nM190 S60\nM109 S215", probe) == (
        compose.AS_SLICED + f"G28\nG1 X5 Y5\nM190 S60\n{compose.PROBE_LINE}\n"
        "G1 X5 Y5 ; back where the start had the head\nM104 S215\nM109 S215"
    )
    # A stored mesh probes nothing, and its start is the profile's own order.
    mesh = [compose.piece("start", "home"), compose.piece("start", "stored-mesh")]
    assert "M104 S215\nM190" in compose.compose_start("G28\nM104 S215\nM190 S60", mesh)


def test_a_probe_each_print_needs_a_probe_and_a_start_levels_one_way(fake_orcaslicer):
    profile = _start("home", "probe-each-print")
    del profile.measured["probe_offset"]
    with pytest.raises(SlicerError, match=re.escape("holds no probe offset the bench measured")):
        get_module("orcaslicer").settings(profile, Declared(by="part x"))
    _printer_on()
    _reading(BOARD, "probe", 0.25, "2026-11-07T10:00:00+00:00")
    both = _start("home", "stored-mesh", "probe-each-print")
    with pytest.raises(SlicerError, match=re.escape("a start levels one way")):
        get_module("orcaslicer").settings(both, Declared(by="part x"), port=PORT)
    assert fake_calls(fake_orcaslicer) == []


def test_a_levelling_piece_reaches_the_gcode_of_a_slice_for_the_printer_on_its_port(
    fake_orcaslicer,
):
    from apothecary.slicer.models import SlicedFor

    _printer_on()
    _reading(BOARD, "probe", 0.25, "2026-11-07T10:00:00+00:00")
    printer = service.Printer(
        at=SlicedFor(part="ender3", name="printer_1", site="garage", path="printer_1", port=PORT),
        profile=_start("home", "stored-mesh"),
    )
    lines: list = []
    record = service.slice_into(_target(), printer, service.Here(lines.append))
    text = Path(devices.prints_dir() / f"{record.file_id}.gcode").read_text().splitlines()
    homes = text.index("G28 ; home all axis")
    mesh = next(i for i, line in enumerate(text) if line.startswith("M420 S1"))
    first = next(i for i, line in enumerate(text) if " E" in line and line.startswith("G1"))
    assert homes < mesh < first
    assert any(line.startswith("  start = ['home', 'stored-mesh']") for line in lines)
    assert record.printer.port == PORT


def test_a_word_declaring_print_settings_is_a_stub_in_the_shape_a_part_declares():
    from pydantic import ValidationError

    from apothecary.vocabulary import starter_words
    from apothecary.vocabulary.word import WORD_PRINT_SETTINGS_STUB, Word

    assert Word.model_fields["print_settings"].annotation == PrintSettings | None
    words = starter_words()
    assert all(words.get(name).print_settings is None for name in words.names())
    with pytest.raises(ValidationError, match="a word's print settings are a stub"):
        Word(
            name="bin",
            describes="a box",
            build=lambda name, shape: None,
            print_settings=PrintSettings(layer_height=0.12),
        )
    assert "printer's values" in WORD_PRINT_SETTINGS_STUB


def test_a_pieces_slice_says_its_word_declares_nothing_yet(fake_orcaslicer):
    from apothecary.vocabulary.word import WORD_PRINT_SETTINGS_STUB

    target = service.Target(
        made=Made(kind="piece", name="disc_1", site="garage", path="disc_1", word="disc"),
        declared=Declared(by="piece disc_1, made as disc", note=WORD_PRINT_SETTINGS_STUB),
        stl=lambda log: CUBE_STL,
    )
    record, _ = _slice(target)
    first = record.settings[0]
    assert (first.name, first.value, first.origin) == ("print settings", "none declared", "printer")
    assert first.source == "piece disc_1, made as disc" and first.note == WORD_PRINT_SETTINGS_STUB


# --- which version a program is: --help, or a Windows program's version resource ----------


def test_the_version_resource_of_a_windows_program_is_read(tmp_path):
    from slicer_helpers import windows_program

    from apothecary.slicer.orcaslicer_installer import version_resource

    named = tmp_path / "named.exe"
    named.write_bytes(
        windows_program({"CompanyName": "SoftFever", "ProductVersion": "2.4.2.0"}, (2, 4, 2, 0))
    )
    found = version_resource(named)
    assert found.strings == {"CompanyName": "SoftFever", "ProductVersion": "2.4.2.0"}
    assert (found.fixed_file, found.fixed_product, found.named()) == ("2.4.2.0", "2.4.2.0", "2.4.2")
    # As OrcaSlicer 2.4.2's orca-slicer.exe has it: both version strings empty (its build
    # id), the fixed numbers 2.0.0.0 (SLIC3R_VERSION, never moved). Neither names it.
    orca = tmp_path / "orca-slicer.exe"
    orca.write_bytes(windows_program({"FileVersion": "", "ProductVersion": ""}, (2, 0, 0, 0)))
    found = version_resource(orca)
    assert found.strings == {"FileVersion": "", "ProductVersion": ""}
    assert found.fixed_product == "2.0.0.0" and found.named() is None
    for other in (b"#!/bin/sh\n", b"MZ" + b"\0" * 100, b"\x7fELF" + b"\0" * 60):
        (tmp_path / "other").write_bytes(other)
        assert version_resource(tmp_path / "other") is None
    assert version_resource(tmp_path / "missing") is None


def test_a_program_that_prints_nothing_through_a_pipe_is_known_by_its_resource_or_its_digest(
    tmp_path,
):
    from slicer_helpers import windows_program

    from apothecary.slicer.orcaslicer_installer import identify

    assert identify(tmp_path / "x", 0, "OrcaSlicer-2.4.2:\nUsage: ...") == ("2.4.2", "--help")
    named = tmp_path / "named.exe"
    named.write_bytes(windows_program({"ProductVersion": "2.4.2"}, (2, 4, 2, 0)))
    assert identify(named, 0, "") == ("2.4.2", "its version resource")
    orca = tmp_path / "orca-slicer.exe"
    orca.write_bytes(windows_program({"FileVersion": "", "ProductVersion": ""}))
    version, how = identify(orca, 0, "", vouched="2.4.2")
    assert version == "2.4.2" and how.startswith("the pinned asset's digest")
    assert identify(orca, 0, "")[0] is None  # nothing vouches for one found elsewhere
    assert identify(orca, 1, "", vouched="2.4.2")[0] is None  # it did not run
    assert identify(orca, 0, "Segmentation fault", vouched="2.4.2")[0] is None


def test_every_start_begins_with_the_feed_rate_and_the_flow_as_the_file_has_them():
    """Marlin keeps M220 and M221 until they are set again, so a percentage left on the
    printer's knob, or by a print before, would carry into the next print. Every composed
    start sets both to 100 first. A start that sets either itself is left as it is."""
    from apothecary.slicer import compose

    home = [compose.piece("start", "home")]
    made = compose.compose_start("G28\nM109 S220", home)
    assert made.splitlines()[:2] == [
        "M220 S100 ; the feed rate as the file has it",
        "M221 S100 ; the flow as the file has it",
    ]
    assert made.endswith("G28\nM109 S220")
    own = "M221 S95 ; this printer's flow\nG28"
    assert compose.compose_start(own, home) == own


def test_a_share_in_a_profile_is_kept_as_the_number_the_slice_came_to():
    """A profile's "35%" is a share of another speed. The slice's G-code says the speed
    it came to, and that number is what a look at the piece steps."""
    from apothecary.slicer.service import _a_share_as_sliced

    assert _a_share_as_sliced("35%", "30") == "30"
    assert _a_share_as_sliced("35%", ["30"]) == "30"
    assert _a_share_as_sliced("35%", "35%") is None, "the G-code gives a share too"
    assert _a_share_as_sliced("35%", None) is None, "the G-code does not say"
    assert _a_share_as_sliced("30", "25") is None, "the profile gave a number"
    assert _a_share_as_sliced(["220"], "220") is None
