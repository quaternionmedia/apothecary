from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Set, Tuple, Type

from pydantic import BaseModel, Field, computed_field, field_validator, model_validator

from apothecary.core import OpenSCADObject
from apothecary.models import (
    GRAY,
    BoundingBox3D,
    Color,
    PrintSettings,
)
from apothecary.models.bought import Bought
from apothecary.models.interfaces import InterfaceBase
from apothecary.motion import Motion

from .stl_renderer import find_openscad, openscad_meets, parse_openscad_version, scad_definitions


class ContestedValue(BaseModel):
    """One source's answer for a parameter that sources disagree about.

    A number two documents state differently is not a detail to be settled by
    whoever edits last. Recording the candidates with their provenance puts the
    disagreement somewhere a person can see it -- and, through the part
    dashboard, turn instead of argue about.
    """

    value: float
    source: str
    note: str = ""


class Preset(BaseModel):
    """A named set of a part's parameters, kept in its description: a size people
    meet -- a 40 mm hose, a 32 mm port -- chosen instead of typed. ``params`` are
    overrides of the part's defaults, checked as ``-p`` overrides are when the part
    loads; ``description`` says what it stands for. It is no saved variant (a SCAD
    edited and kept in git, ``saved.py``) and no render (``variants.py``): it ships
    with the part, and a person's own numbers go over it."""

    params: Dict[str, Any] = Field(default_factory=dict)
    description: str = ""
    # Its cell's words on the ring (Part › Presets), where its name is longer than a ring
    # cell's label holds (RING_LABEL); the name otherwise.
    label: str = ""


# A preset's name: what `part@preset` names at the command line and over HTTP, so
# never a dot (which names an interface) or an @.
PRESET_NAME = re.compile(r"[A-Za-z0-9_-]+")
# The longest label a ring cell holds: menu.LONGEST_LABEL (tests/test_menu.py holds
# the two the same; the parts layer does not import the ring's).
RING_LABEL = 12


def address(spec: str) -> Tuple[str, Optional[str], Optional[str]]:
    """``part[@preset][.interface]`` as (part, preset, interface), each None where not
    named: how the command line and HTTP name a part at one of its presets, and one of
    its interfaces there."""
    named, _, interface = spec.partition(".")
    part, _, preset = named.partition("@")
    return part, preset or None, interface or None


# A part is never turned after it renders: a wrapper or a part.json that says
# display_rotation is refused when the part loads, saying what to do instead.
TURN_REFUSED = (
    "display_rotation turns nothing: a part's SCAD lays it the way up it prints, which is "
    "its STL. Lay it so in the SCAD, and declare rest, the -D definitions that draw it as "
    "it stands in use, for how it rests (docs/parts-authoring.md#how-it-rests)"
)


def scad_variables(path: Path, text: Optional[str] = None) -> Set[str]:
    """Every top-level assignment in a SCAD file, or in ``text`` standing in for
    it (a draft): the names `-D` can override, a special variable such as
    ``$fn`` among them."""
    if text is None:
        text = Path(path).read_text(encoding="utf-8")
    return set(re.findall(r"^(\$?\w+)\s*=", text, re.M))


class Slot(BaseModel):
    """One thing a machine is fitted with, that is changed on it: its tool, its spindle,
    its probe, its board. The part says which it has (``BasePart.slots``). What fills
    one is numbers of the part, as its size is: ``params`` names them, each by what it
    says of the slot ("diameter") and the part's parameter that holds it
    ("tool_diameter"). ``fitted`` names the parameter that says whether the machine has
    it at all, for a slot that can stand empty, which is a capability the machine has
    or has not. So a machine standing in a site keeps what it is fitted with as it
    keeps any number of its own (``apothecary/as_built.py``), and the slot says what
    those numbers are of.

    ``at`` is where in the machine the piece that fills it stands, a path under the
    machine's node, and ``part`` the part that piece is built from as shipped.
    ``feeds`` says, as the page says it, what follows from what fills the slot.
    ``needs`` is what of the page needs the slot filled: the ids the page gates by
    it. ``settle`` is the page's act that sets the machine's controller for what fills
    the slot, where a controller is set for it: an act of its own, armed and pressed
    apart, which a switch offers and never does (``apothecary/switching.py``). What the
    controller last said of it is its poll's field of the slot's id."""

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    name: str
    feeds: str
    params: Dict[str, str] = Field(default_factory=dict)
    fitted: Optional[str] = None
    at: Optional[str] = None
    part: Optional[str] = None
    needs: Tuple[str, ...] = ()
    settle: Optional[str] = None

    def names(self) -> Tuple[str, ...]:
        """The part's parameters this slot is said in."""
        return tuple([*self.params.values(), *([self.fitted] if self.fitted else [])])

    def filled(self, values: Mapping[str, Any]) -> Dict[str, Any]:
        """What fills the slot, read from the part's parameters at ``values`` (every
        one, its defaults among them): whether it is fitted, and each of its numbers."""
        out: Dict[str, Any] = {"fitted": bool(values[self.fitted]) if self.fitted else True}
        out.update({said: values[held] for said, held in self.params.items()})
        if self.part is not None:
            out["part"] = self.part
        return out


class Setup(BaseModel):
    """One way a machine is set up, that a person switches it to whole: what fills some of
    its slots, by slot (``fits``), each as the slot says it (``fitted`` among its
    numbers where it can stand empty). A slot it does not name stays as it is, and so
    does a number of a slot it names without. It ships with the part, as a preset does;
    a site keeps more of its own (``apothecary/switching.py``). ``label`` is its words
    on a ring cell where its name is longer than one holds."""

    fits: Dict[str, Dict[str, Any]]
    description: str = ""
    label: str = ""


class BasePart(BaseModel):
    """Base metadata wrapper for a single SCAD part."""

    name: str
    source_file: Path
    description: Optional[str] = None
    params_model: Optional[Type[BaseModel]] = None
    category: Optional[str] = None
    # The kind of machine the part is, when it is one: "printer" or "router" (the
    # job registry's machine kinds, apothecary/jobs.py). A node drawn from it is a
    # machine of that kind, and can be planned before a board is pinned to it
    # (apothecary/machine_plans.py).
    machine: Optional[str] = None
    # A machine whose bed (or table) carries the work along Y under a tool that stands
    # still along Y: how far into its volume, along Y, the tool stands. None: the tool
    # moves along Y over a bed that stays (a gantry machine), or the part is no machine.
    bed_moves_y: Optional[float] = None
    # A machine drawn as what stands still and what moves, so a scene can move each with
    # the axes rather than render a pose: the parameter that picks a piece, the value
    # that draws all that stands still, where the axes stand when each piece is drawn
    # (the part's defaults), and for each moving piece how far it moves along each
    # axis of the part's frame per millimetre of each machine axis, e.g. a table that
    # carries Y: {"piece": "table", "follows": {"y": -1}}. None: drawn as one.
    kinematics: Optional[Dict[str, Any]] = None
    # What a machine is fitted with, that is changed on it (``Slot``): each as shipped.
    # Empty for a part that is no machine, or one that names none.
    slots: Tuple[Slot, ...] = ()
    # The ways a machine is set up that ship with it, by name (``Setup``): each what
    # fills some of its slots. Empty for most parts.
    setups: Dict[str, Setup] = Field(default_factory=dict)
    tags: List[str] = Field(default_factory=list)
    # The registered parts this one is built from, when that is not what its SCAD's
    # include/use lines and the sites that hold it say (apothecary/composition.py).
    # None: inferred. A list, an empty one included, is the answer, and wins.
    parts: Optional[List[str]] = None
    readme_path: Optional[Path] = None
    module_name: Optional[str] = None

    # Geometry metadata
    default_bounds: Optional[BoundingBox3D] = None
    preview_color: Color = Field(default_factory=lambda: GRAY)
    print_settings: Optional[PrintSettings] = None

    # How it rests, where that is not how it prints: the -D definitions that make
    # its SCAD draw it as it stands in use (the footpedal's {"print": False}). The
    # world draws that; its STL, what is sliced, stays the print pose. None: it
    # rests as it prints.
    rest: Optional[Dict[str, Any]] = None

    # Parameters whose value is genuinely in dispute, keyed by parameter name.
    # Empty for a part nobody disagrees about, which is most of them.
    contested: Dict[str, List[ContestedValue]] = Field(default_factory=dict)

    # The oldest OpenSCAD that renders the part, as `openscad --version` numbers
    # it (2021.01, or a snapshot's 2025.03.15); None when any will do.
    openscad_min_version: Optional[str] = None

    # Its presets, by name: the sizes people meet, each a set of its parameters
    # (``Preset``). Empty for most parts.
    presets: Dict[str, Preset] = Field(default_factory=dict)

    # What a part built by Python geometry is built from beside its own wrapper: files
    # and folders of the package, each from the package's own folder (``badges``,
    # ``emoji_outline.py``). Its STL is stale once any of them is newer
    # (``stl_renderer.sources_of``). Empty for most parts.
    built_from: Tuple[str, ...] = ()

    @model_validator(mode="before")
    @classmethod
    def _not_turned(cls, data: Any) -> Any:
        if isinstance(data, Mapping) and "display_rotation" in data:
            raise ValueError(TURN_REFUSED)
        return data

    @field_validator("openscad_min_version")
    @classmethod
    def _names_a_version(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and parse_openscad_version(value) is None:
            raise ValueError(f"{value!r} is not an OpenSCAD version such as 2021.01")
        return value

    @field_validator("rest")
    @classmethod
    def _definable(cls, value: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if value is not None:
            try:
                scad_definitions(value)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"rest: {exc}") from None
        return value

    @model_validator(mode="after")
    def _rests_by_its_own_names(self) -> "BasePart":
        # A -D name the SCAD does not assign draws nothing, so a rest that names one
        # would rest as it prints and say nothing: it is refused with what is assigned.
        if self.rest and self.source_file.exists():
            assigned = scad_variables(self.source_file)
            unknown = sorted(set(self.rest) - assigned)
            if unknown:
                raise ValueError(
                    f"rest: {', '.join(unknown)} is not assigned in {self.source_file.name}, "
                    "so it would draw nothing; rest names the SCAD's own variables"
                )
        return self

    @model_validator(mode="after")
    def _presets_are_its_parameters(self) -> "BasePart":
        # A preset that names a parameter the part has not got, or a value it refuses,
        # would draw something else than its name says: refused when the part loads.
        for name, preset in self.presets.items():
            if not PRESET_NAME.fullmatch(name):
                raise ValueError(
                    f"preset {name!r}: a preset's name is letters, digits, _ and -, "
                    "since part@preset.interface names one"
                )
            # Part › Presets offers each by its label, else its name: one too long for a
            # cell would leave the part's ring unbuildable.
            words = preset.label or name
            if len(words) > RING_LABEL:
                raise ValueError(
                    f"preset {name!r}: {words!r} is {len(words)} characters and a ring "
                    f"cell's label has {RING_LABEL}: give it a label that says it in "
                    f"{RING_LABEL} or fewer"
                )
            try:
                self.validate_overrides(preset.params)
            except ValueError as exc:
                raise ValueError(f"preset {name}: {exc}") from None
        return self

    @model_validator(mode="after")
    def _setups_are_its_slots(self) -> "BasePart":
        # A setup that names a slot the part has not got, a number the slot is not said
        # in, or a value the part refuses would switch a machine to something its name
        # does not say: refused when the part loads.
        slots = {slot.id: slot for slot in self.slots}
        for name, setup in self.setups.items():
            if not PRESET_NAME.fullmatch(name):
                raise ValueError(f"setup {name!r}: a setup's name is letters, digits, _ and -")
            words = setup.label or name
            if len(words) > RING_LABEL:
                raise ValueError(
                    f"setup {name!r}: {words!r} is {len(words)} characters and a ring "
                    f"cell's label has {RING_LABEL}: give it a label that says it in "
                    f"{RING_LABEL} or fewer"
                )
            if not setup.fits:
                raise ValueError(f"setup {name}: it fits nothing")
            for slot_id, filling in setup.fits.items():
                slot = slots.get(slot_id)
                if slot is None:
                    raise ValueError(
                        f"setup {name}: {self.name} has no slot {slot_id!r}; its slots: "
                        f"{', '.join(slots) or 'none'}"
                    )
                takes = {**slot.params, **({"fitted": slot.fitted} if slot.fitted else {})}
                unknown = sorted(set(filling) - set(takes))
                if unknown or not filling:
                    raise ValueError(
                        f"setup {name}: {slot.name} takes {', '.join(sorted(takes))}"
                        + (f", not {', '.join(unknown)}" if unknown else ", and is given nothing")
                    )
                try:
                    self.validate_overrides({takes[k]: v for k, v in filling.items()})
                except ValueError as exc:
                    raise ValueError(f"setup {name}: {slot.name}: {exc}") from None
        return self

    def preset(self, name: str) -> Dict[str, Any]:
        """The parameters the preset ``name`` sets, as its model coerces them;
        KeyError naming the part's presets when it has no such one."""
        if name not in self.presets:
            names = ", ".join(self.presets) or "none"
            raise KeyError(f"{self.name} has no preset {name!r}; its presets: {names}")
        return self.validate_overrides(self.presets[name].params)

    @property
    def exists(self) -> bool:
        return self.source_file.exists()

    @property
    def part_dir(self) -> Path:
        """Get the part's directory (parent of source file)."""
        return self.source_file.parent

    @computed_field
    @property
    def stl_file(self) -> Optional[Path]:
        """Get the STL file path if it exists."""
        stl_path = self.get_stl_output_path()
        return stl_path if stl_path.exists() else None

    def get_stl_output_path(self) -> Path:
        """
        Get the path where STL should be written.

        Override in subclasses for custom STL locations (e.g., submodule parts).
        Default is same directory as source file with .stl extension.
        """
        return self.source_file.with_suffix(".stl")

    @computed_field
    @property
    def jscad_file(self) -> Optional[Path]:
        """Get the JSCAD file path if it exists."""
        jscad_path = self.source_file.with_suffix(".jscad")
        return jscad_path if jscad_path.exists() else None

    def can_generate_stl(self, openscad: Optional[Path] = None) -> Tuple[bool, str]:
        """Whether this part's STL can be built on this machine, and if not,
        why: with ``openscad`` when the caller names one, else with the first
        install that meets ``openscad_min_version``. A part with checks of its
        own overrides this and ends with ``super().can_generate_stl(openscad)``."""
        if self.openscad_min_version is None:
            return True, ""
        if openscad is not None:
            return openscad_meets(openscad, self.openscad_min_version)
        found, reason = find_openscad(self.openscad_min_version)
        return found is not None, reason

    def get_openscad_path(self) -> Optional[Path]:
        """The OpenSCAD this part needs, or None for whichever is installed."""
        if self.openscad_min_version is None:
            return None
        return find_openscad(self.openscad_min_version)[0]

    def validate_overrides(
        self, params: Optional[Mapping[str, Any]], scad_text: Optional[str] = None
    ) -> Dict[str, Any]:
        """Parameter overrides checked against ``params_model``, as it coerced them.

        OpenSCAD accepts any ``-D`` name, defined or not, so a misspelled one
        would render the defaults and look like success. Raises ValueError
        (a pydantic ValidationError for a bad value). Without a model the
        names are checked against the SCAD's top-level variables: its file's,
        or ``scad_text``'s when a draft of it is what renders.
        """
        if not params:
            return {}
        resting = sorted(set(params) & set(self.rest or {}))
        if resting:
            raise ValueError(
                f"{', '.join(resting)} says how {self.name} rests, in its rest, and is no "
                "parameter: set by hand, it would turn what a slice reads"
            )
        if self.params_model is None:
            # No Python model: the SCAD's own top-level variables are what -D reaches.
            if scad_text is not None:
                declared = scad_variables(self.source_file, text=scad_text)
            elif self.source_file.exists():
                declared = scad_variables(self.source_file)
            else:
                declared = set()
            unknown = sorted(set(params) - declared)
            if unknown:
                raise ValueError(
                    f"unknown parameter(s): {', '.join(unknown)}. {self.name} declares "
                    f"{', '.join(sorted(declared)) or 'no top-level variables'} in its SCAD"
                )
            return dict(params)
        known = set(self.params_model.model_fields)
        unknown = sorted(set(params) - known)
        if unknown:
            raise ValueError(
                f"unknown parameter(s): {', '.join(unknown)}. "
                f"{self.name} declares: {', '.join(sorted(known))}"
            )
        validated = self.params_model(**params)
        return {name: getattr(validated, name) for name in params}

    def scad_overrides(self, params: Mapping[str, Any]) -> Dict[str, Any]:
        """What ``-D`` receives for already-validated ``params``: by default the
        params themselves. A part whose model names things differently from its
        SCAD translates here; the params sidecar still records ``params``."""
        return dict(params)

    def cuts(self, params: Optional[Mapping[str, Any]] = None):
        """The cuts that make this part from its stock, for a part cut on the router
        (``apothecary.cam.models.Cuts``, from ``params`` as ``Params`` reads them);
        None for a part that is printed, bought or only drawn."""
        return None

    @property
    def has_cuts(self) -> bool:
        """Whether this part says how it is cut: its wrapper defines ``cuts``."""
        return type(self).cuts is not BasePart.cuts

    def applies(self, params: Optional[Mapping[str, Any]] = None) -> Optional[Set[str]]:
        """The fields that apply at ``params`` (as ``Params`` reads them): what a
        control surface shows of the part, the rest doing nothing at these numbers. A
        nested model's field is named ``group.field``. None where every field applies,
        which is a part whose wrapper does not say. ``params.applying`` is this answer
        checked against the model, and what the routes give."""
        return None

    def composing(self, params: Optional[Mapping[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """What a part composed in the page can be, for a surface that holds no table of
        its own: its ``kinds``, each with the ``fields`` that apply to it, and what else
        is chosen from a few (a badge's faces, sizes and fonts). None for a part that is
        composed nowhere but in Parameters, which is most of them."""
        return None

    def set_of(self, params: Optional[Mapping[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """A part that is a set of items says so, at already-validated ``params``: the
        ``field`` its list is, what one ``item`` is called, each of the ``items`` with
        its label, its own ``at`` and ``turn`` and the box it stands in (the part's
        frame, mm), the set's ``box``, the ``pairs`` joined, the item ``new`` adds, the
        ``most`` it holds, the part's own fields that lay it out (``layout``), an item's
        ``fields`` as controls and what an item can be (``composing``). None for a part
        that is no set, which is most of them."""
        return None

    @property
    def is_a_set(self) -> bool:
        """Whether this part is a set of items: its wrapper defines ``set_of``."""
        return type(self).set_of is not BasePart.set_of

    def for_nozzle(self, bore: float, layer: Optional[float] = None):
        """This part as it is drawn and sliced for a nozzle of ``bore`` mm laying a first
        layer ``layer`` mm high: the numbers it is built at and the print settings it
        declares for that nozzle, as ``(params, PrintSettings)``. None for a part that is
        one thing whatever nozzle prints it, which is most of them: such a part that
        declares a nozzle is sliced only where that is the one fitted. A part made to
        show what a nozzle lays, as the first-layer square is, follows the nozzle."""
        return None

    def measures(self, params: Optional[Mapping[str, Any]] = None):
        """What a person reads of this part printed, for ``params`` as ``Params`` reads
        them (``apothecary.models.measures.MeasurePlan``): a part made to be measured
        names each feature, its jaws and where they close. None for a part that names
        none, which is most of them; the print tuning loop then reads its box."""
        return None

    def interfaces(self, params: Optional[Mapping[str, Any]] = None) -> List[InterfaceBase]:
        """The places where another part meets this one, for already-validated
        ``params`` (``apothecary.models.interfaces``): each named, in the part's own
        frame, the frame its SCAD draws it in. Empty for a part nothing meets, which
        is most of them; a described part reads them from its ``part.json``.
        docs/connections.md says how two meet."""
        return []

    @property
    def has_interfaces(self) -> bool:
        """Whether this part says where another meets it."""
        return bool(self.interfaces())

    def interface(self, name: str, params: Optional[Mapping[str, Any]] = None) -> InterfaceBase:
        """The interface called ``name``; KeyError naming the part's own when it has none."""
        found = self.interfaces(params)
        for i in found:
            if i.name == name:
                return i
        names = ", ".join(i.name for i in found) or "none"
        raise KeyError(f"{self.name} has no interface {name!r}; its interfaces: {names}")

    def bought(self, params: Optional[Mapping[str, Any]] = None) -> List[Bought]:
        """What the part needs and does not print, for already-validated ``params``
        (``apothecary.models.bought``): each kind with its count, its size and the
        interfaces it goes in. Never part of its STL. Empty for a part that is all
        printed, or whose wrapper does not say."""
        return []

    def motion(self, params: Optional[Mapping[str, Any]] = None) -> Optional[Motion]:
        """How the part's pieces move against one another as one of its parameters
        goes, for already-validated ``params`` (``apothecary.motion``): the parameter
        and its range, the piece that stands still and those that move, each drawn by
        the SCAD alone in its own frame, and the wrapper's own pose function, which
        ``GET /parts/{name}/motion`` samples into the table the page plays. None for a
        part drawn as one, which is most of them; a machine whose pieces ride its axes
        says so in ``kinematics`` instead."""
        return None

    def machine_at(self, params: Optional[Mapping[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """Where a machine's work happens with the part at already-validated ``params``:
        its working ``volume`` and the ``origin`` that volume starts at in the part's
        frame (each a ``Vector3D``), its ``kinematics`` and its ``bed_moves_y``. A piece
        of a site built with other numbers than the part's own -- a longer table, more
        travel -- stands at these (``apothecary/as_built.py``). None for a part that is
        no machine, or whose working volume none of its parameters change: the site's
        own figures stand."""
        return None

    @property
    def has_motion(self) -> bool:
        """Whether this part says how its pieces move: its wrapper defines ``motion``."""
        return type(self).motion is not BasePart.motion

    def geometry(self, params: Mapping[str, Any]) -> Optional[OpenSCADObject]:
        """The part built in Python for already-validated ``params``, or None:
        the SCAD file is the source. A part that returns an object is rendered
        from that object's SCAD, and its SCAD file is only what a reader sees."""
        return None

    def problems(
        self,
        params: Optional[Mapping[str, Any]] = None,
        nozzle: Optional[float] = None,
        mesh: Any = None,
        bed: Optional[Tuple[float, float]] = None,
    ) -> List[Any]:
        """What is wrong with the part as drawn at already-validated ``params``: each a
        model with a ``kind``, what is wrong in words (``says``), the part's own
        ``fields`` that would change it and ``where`` on the part it is
        (``apothecary.badges.Problem``). ``nozzle`` is the bore of the nozzle that prints
        it, the part's own where none is named; ``mesh`` the triangles it rendered to,
        where they are to be read too; ``bed`` how wide and how deep the bed or the stock
        it is made on is, where a part larger than it is to be said. A part with problems is still drawn and still
        made: nothing here refuses. Empty for a part that says none, which is most of
        them."""
        return []

    @property
    def has_problems(self) -> bool:
        """Whether this part says what is wrong with it as drawn: its wrapper defines
        ``problems``."""
        return type(self).problems is not BasePart.problems

    def get_bounds(self, params: Optional[Dict] = None) -> Optional[BoundingBox3D]:
        """
        Calculate bounding box for the part with given parameters.

        Override in subclasses for accurate bounds calculation.
        Falls back to default_bounds if not overridden.
        """
        return self.default_bounds

    def to_geometry_dict(self, params: Optional[Dict] = None) -> Dict:
        """Export geometry metadata for API/viewer."""
        bounds = self.get_bounds(params)
        return {
            "bounds": (
                {
                    "min": bounds.min_point.to_list() if bounds else None,
                    "max": bounds.max_point.to_list() if bounds else None,
                    "size": bounds.size.to_list() if bounds else None,
                    "center": bounds.center.to_list() if bounds else None,
                }
                if bounds
                else None
            ),
            "color": self.preview_color.to_openscad(),
            "color_hex": self.preview_color.to_hex(),
        }
