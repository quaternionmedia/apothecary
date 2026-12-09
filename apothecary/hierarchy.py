"""Fractal Site/Structure/Substructure/Feature hierarchy.

A prototype under a draft record,
``governance/qm/adr/DRAFT-site-structure-substructure-feature-hierarchy.md``:
this module lets that design be evaluated against real geometry before the
record is ratified. ``Scene`` and the primitives, booleans and transforms do
not depend on it. The API (``apothecary/api.py``) and the universe, the site
of the ``parts/`` registry and of every other site (``apothecary/universe.py``),
build on it, feeding the fractal zoom viewer, and are prototypes too, evaluating
this shape rather than treating it as ratified.

The model is one generic, self-similar recursive node, :class:`Assembly` —
not four separate classes. A build is a tree of ``Assembly`` nodes of
unbounded depth; ``role`` is a free-form label ("site", "structure",
"substructure", "feature", or anything a project invents) used only for
render comments and human legibility, not a type distinction. This is the
fractal reading of the ADR's vocabulary: "one coherent build made of parts,
each potentially decomposable the same way" recurs at every level, so hard-
coding exactly four levels would just be an arbitrary depth limit waiting to
be hit by the first project that needs a fifth.

``Site``, ``Structure``, ``Substructure``, and ``Feature`` are the vocabulary
— the ADR's named levels are this project's *worked example* of configuring
the fractal model. ``Site``/``Structure``/
``Substructure`` are thin factory functions that build a role-tagged
``Assembly``; ``Feature`` is a small namespace of constructors for common
leaf geometry (``clearance_hole``, ``boss``). Every one of them returns a
plain ``Assembly`` — there is exactly one class walking the tree, one
``to_scad_object()``, and one recursive overlap-check, reachable at any
depth including a single ``Feature``.
"""

from __future__ import annotations

import itertools
from typing import Any, Dict, Iterable, List, Optional, Tuple

from pydantic import BaseModel, Field, field_validator

from .booleans import Difference, Union
from .core import OpenSCADObject
from .models.bounds import BoundingBox3D
from .models.units import PrintSettings
from .models.vectors import Vector3D
from .objects import SceneObject
from .orbitals import turned
from .primitives import Cylinder, Import
from .scene import Scene
from .transforms import Rotate, Scale, Translate


def part_stl_path(part_ref: str) -> Optional[str]:
    """A registered part's built STL, where the part says it goes, or None.

    Relative to the repository root when it is inside it, since generated SCAD
    is shown to people and an absolute path would carry the local layout.
    Imported lazily: the registry reaches back into this package, and a
    top-level import would close the loop.
    """
    from .projects.parts.skeleton import ROOT
    from .projects.registry import scan_projects, stl_output_for

    for entry in scan_projects(ROOT):
        if entry.kind == "part" and entry.name == part_ref:
            stl = stl_output_for(entry)
            if not stl.exists():
                return None
            return (stl.relative_to(ROOT) if stl.is_relative_to(ROOT) else stl).as_posix()
    return None


class Connection(BaseModel):
    """Two of a node's children meeting, an interface of each: ``a`` and ``b`` are
    ``child.interface``, the child by its name among its siblings and the interface
    by its name on the child's part. A connection is no composition -- neither part
    is built from the other -- and it moves nothing by itself: ``connections.place``
    puts the parts where their interfaces meet, ``connections.check`` says whether
    they do and how they fit (docs/connections.md)."""

    a: str
    b: str

    @field_validator("a", "b")
    @classmethod
    def _child_dot_interface(cls, value: str) -> str:
        node, _, interface = value.rpartition(".")
        if not node or not interface:
            raise ValueError(f"{value!r} is not child.interface")
        return value

    def ends(self) -> Tuple[Tuple[str, str], Tuple[str, str]]:
        """((child, interface), (child, interface))."""
        a, b = self.a.rpartition("."), self.b.rpartition(".")
        return (a[0], a[2]), (b[0], b[2])

    def __str__(self) -> str:
        return f"{self.a} ↔ {self.b}"


class Assembly(BaseModel):
    """One generic, self-similar recursive node — the fractal core.

    ``role`` is free-form metadata (used for the render comment), not a type
    constraint: nothing here
    stops a "feature"-role node from having ``children`` or a "site"-role
    node from having ``additions`` — the same shape applies uniformly at
    every depth, which is exactly the point.

    ``part_ref``, when set, names a registered ``parts/`` entry this leaf
    mirrors, letting a viewer fetch real geometry on demand (e.g. ``GET
    /parts/{part_ref}/stl``) instead of only this node's ``footprint``
    bounding box — None everywhere except leaves built from the parts
    registry (see ``universe.py``).

    ``site_ref``, when set, names a registered site this node stands for: the
    site's piece in the universe (``universe.py``), drawn in miniature. It is
    not a level of its own; a viewer that steps into it goes to the site.

    ``turn``, when set, turns the node about its own origin, in degrees, as OpenSCAD's
    ``rotate([rx, ry, rz])`` does (about x, then y, then z), before ``position``
    places it: the node's frame, and ``footprint`` in it, are what is turned, and
    ``world_bounds`` is the box that contains the turned footprint. None (the default)
    turns nothing and changes nothing. This is a node's place in a layout; it is not a
    part's pose (``display_rotation``, refused in ``parts/base.py``, which would turn
    the part itself after it renders): a part's own geometry stays as it prints. The
    reported tree (``api._assembly_tree``) follows a turn for the node itself; a node
    that holds nodes of its own and is turned is compiled correctly, but the tree's
    world frame does not carry the turn into what it holds, so a turned node is one that
    holds nothing or one whose insides are no level (a site's piece in the universe,
    whose boxes the tree gives in the piece's own frame).

    ``depth`` and ``shell``, when set, say where the universe (``universe.py``) lays the
    node: how deep its part is composed (0: built from no other registered part) and
    that depth's rank among those that occur (0 nearest the middle; the sites' pieces
    are on the rank outside every part's). ``built_from`` names the registered parts it
    is built from that the universe holds (``composition.py``), so the universe can seat
    them beside it and a viewer can draw what joins them. ``continent`` names the patch
    of the universe's sphere it stands on: ``site:<name>`` or ``kind:<Kind>``.
    ``scale`` is how many times its part's size a leaf is drawn there, about its own
    origin, its ``footprint`` being the scaled one. None everywhere else.

    ``category``, when set, names the subsystem this node belongs to (a
    viewer's domain, e.g. "wall"/"furniture"/"mechanical"/"fluid"/
    "electrical" -- a project invents its own vocabulary, same as ``role``).
    Unset on most nodes: a viewer resolves the *effective* category by
    walking up to the nearest ancestor that set one (see api.py's
    ``_assembly_tree``), so tagging a handful of top-level Structures is
    enough for every Substructure/Feature beneath them to inherit it.

    ``sketch_ref``, when set, names a sketch under ``parts/`` (see
    ``firmware.sketches.discover_sketches``) that runs on this node's board,
    for nodes that are not themselves registered parts -- a bare devkit
    sitting on the bench. A ``part_ref`` node needs no ``sketch_ref``: its
    part folder's sketch is found automatically (``firmware.bindings``).

    ``connections``, when any, pair an interface of one child with an interface of
    another (``Connection``): how two parts that stand side by side meet, which
    ``connections.place`` turns into the children's positions and turns. Children a
    connection joins are not checked for overlap with each other: one goes into the
    other by design. Empty everywhere else.

    ``params``, on a ``part_ref`` node, are the parameters its part stands at where
    they are not its defaults -- a preset's, or a person's own: a hose's end and a
    port as two nodes of one part. ``connections`` reads its interfaces and its
    bounds at them. None everywhere else; a viewer draws the part at its defaults.

    ``build_origin``, on a node with a ``build_volume``, says where that
    volume's (0, 0, 0) is in the node's own frame -- where the nozzle stands
    at home, on the bed's surface. A machine drawn as it is (an Ender 3's
    bed is 95 mm up and off-centre of a frame that carries a power supply on
    one side) needs it; without it a viewer centres the volume on the
    footprint and puts it on the floor, which is right for a block.
    """

    name: str
    role: str = "assembly"
    position: Vector3D = Field(default_factory=Vector3D)
    turn: Optional[Vector3D] = None
    depth: Optional[int] = None
    shell: Optional[int] = None
    built_from: Optional[List[str]] = None
    continent: Optional[str] = None
    scale: Optional[float] = None
    footprint: Optional[BoundingBox3D] = None
    material: Optional[str] = None
    build_volume: Optional[Vector3D] = None
    build_origin: Optional[Vector3D] = None
    status: Optional[str] = None
    base: Optional[SceneObject] = None
    additions: List["Assembly"] = Field(default_factory=list)
    subtractions: List["Assembly"] = Field(default_factory=list)
    children: List["Assembly"] = Field(default_factory=list)
    comment: Optional[str] = None
    part_ref: Optional[str] = None
    params: Optional[Dict[str, Any]] = None
    site_ref: Optional[str] = None
    category: Optional[str] = None
    sketch_ref: Optional[str] = None
    connections: List[Connection] = Field(default_factory=list)

    def world_bounds(self) -> Optional[BoundingBox3D]:
        """This node's ``footprint``, offset by ``position`` into the parent's frame.

        Returns ``None`` if no ``footprint`` was given — bounds are opt-in
        metadata, not derived from the rendered geometry. A node with a ``turn``
        reports the box that contains its turned footprint.
        """
        if self.footprint is None:
            return None
        if self.turn is not None:
            return self.turned_bounds(self.position)
        return BoundingBox3D(
            min_point=self.footprint.min_point + self.position,
            max_point=self.footprint.max_point + self.position,
        )

    def turned_bounds(self, at: Vector3D) -> Optional[BoundingBox3D]:
        """The box that contains this node's footprint after its ``turn``, with the
        node's origin at ``at``; the footprint offset by ``at`` when it has no turn."""
        if self.footprint is None:
            return None
        if self.turn is None:
            return BoundingBox3D(
                min_point=self.footprint.min_point + at, max_point=self.footprint.max_point + at
            )
        lo, hi = self.footprint.min_point, self.footprint.max_point
        corners = [
            turned((self.turn.x, self.turn.y, self.turn.z), (x, y, z))
            for x in (lo.x, hi.x)
            for y in (lo.y, hi.y)
            for z in (lo.z, hi.z)
        ]
        return BoundingBox3D.from_points(
            [Vector3D(x=x + at.x, y=y + at.y, z=z + at.z) for x, y, z in corners]
        )

    def to_scad_object(self, strict: bool = False) -> OpenSCADObject:
        """Compile this node (and everything beneath it) to one OpenSCAD object.

        One algorithm for every level: gather positives (``base``
        + rendered ``additions`` + rendered ``children``), union them into a
        fresh wrapper (always -- even for exactly one item, since ``base`` or
        an already-rendered addition/child may already carry its own comment,
        and reusing it directly would silently overwrite that inner label
        instead of nesting around it), subtract ``subtractions`` if any, tag
        the result with a ``"Role: name"`` comment, and wrap in a translate if
        ``position`` is non-zero, after scaling it by its ``scale`` and turning it by its
        ``turn``, each about its own origin, where it has one.
        """
        positives: List[OpenSCADObject] = []
        if self.base is not None:
            positives.append(self.base)
        positives.extend(addition.to_scad_object(strict) for addition in self.additions)
        positives.extend(child.to_scad_object(strict) for child in self.children)

        # A node that refers to a registered part and describes no shape of
        # its own is that part: its geometry is imported rather than
        # constructed, and whatever it holds (a board inside a printer) is
        # drawn inside it. Without this a whole site of them -- which is
        # what the universe's grid of parts is -- cannot render at all, and the viewer's
        # canvas, the Site panel's tree and its generated OpenSCAD all come up empty
        # together. A node with a ``base`` keeps it: the part is then the
        # viewer's picture of it and the base is the site render's envelope.
        if self.base is None and self.part_ref is not None:
            stl = part_stl_path(self.part_ref)
            if stl is None:
                unbuilt = (
                    f"{self.role.capitalize()} {self.name!r} refers to part "
                    f"{self.part_ref!r}, which is not registered or has no STL. "
                    f"Generate one with `apothecary parts generate-stl {self.part_ref}`."
                )
                if strict:
                    raise ValueError(unbuilt)
                # STLs are build artifacts, so a catalog routinely contains a
                # part nobody has built yet. It says so; it does not take every
                # other part on the site down with it.
                if not positives:
                    return Union(children=[], comment=unbuilt)
                positives.insert(0, Union(children=[], comment=unbuilt))
            else:
                positives.insert(0, Import(file=stl))

        if not positives:
            raise ValueError(
                f"{self.role.capitalize()} {self.name!r} has no base, additions, or children"
            )

        label = f"{self.role.capitalize()}: {self.name}" + (
            f" ({self.material})" if self.material else ""
        )
        positive: OpenSCADObject = Union(children=positives)

        body: OpenSCADObject
        if self.subtractions:
            subtraction_objs = [s.to_scad_object(strict) for s in self.subtractions]
            body = Difference(children=[positive, *subtraction_objs], comment=self.comment or label)
        else:
            positive.comment = self.comment or label
            body = positive

        if self.scale is not None and self.scale != 1.0:
            body = Scale(v=Vector3D(x=self.scale, y=self.scale, z=self.scale), children=[body])
        if self.turn is not None and self.turn != Vector3D():
            body = Rotate(a=self.turn, children=[body])
        if self.position != Vector3D():
            return Translate(v=self.position, children=[body])
        return body

    def to_scene(self) -> Scene:
        """Compile this node's ``children`` to a :class:`Scene`, treating this node as the root."""
        return Scene(name=self.name, objects=[child.to_scad_object() for child in self.children])

    def render(self) -> str:
        return self.to_scene().render()

    def render_jscad(self) -> str:
        return self.to_scene().render_jscad()

    def validate(self) -> "LayoutReport":
        """Recursive layout check: no two sibling nodes physically overlap, at any depth.

        Checks every level of the tree, not only a Site's direct Structure
        children — a
        Structure's Substructure children, a Substructure's nested
        Substructure children, and so on — for free, from one recursive
        function. Scenario-specific rules (e.g. "must rest on this other
        node's surface") are not this method's job — see, for example,
        ``example_hierarchy.validate_garage_layout``, which builds on this.
        """
        return _validate_tree(self)


Assembly.model_rebuild()


class LayoutViolation(BaseModel):
    """One concrete way a set of sibling Assembly nodes fail to coexist in space.

    ``structures`` names the pieces involved; ``paths`` says which they are, as
    the dotted path from the site to each, one per name and in the same order.
    A name alone can be any of several pieces -- every printer has a gantry --
    and a page that marks or selects a problem's piece goes by its path."""

    kind: str
    message: str
    structures: List[str] = Field(default_factory=list)
    paths: List[str] = Field(default_factory=list)


class LayoutReport(BaseModel):
    """The result of checking a set of Assembly nodes against each other."""

    violations: List[LayoutViolation] = Field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return not self.violations


def _penetrates(a: BoundingBox3D, b: BoundingBox3D) -> bool:
    """True only for a genuine positive-volume overlap, not boundary contact.

    ``BoundingBox3D.intersects`` is inclusive of touching faces (``<=``/``>=``),
    which is the right general contract for that method (e.g. "does this
    point's box touch that one") but wrong for *this* check: a node resting
    exactly on another's surface — the normal case for anything placed on a
    Site — shares a boundary plane by design, not by defect.
    """
    return (
        a.min_point.x < b.max_point.x
        and a.max_point.x > b.min_point.x
        and a.min_point.y < b.max_point.y
        and a.max_point.y > b.min_point.y
        and a.min_point.z < b.max_point.z
        and a.max_point.z > b.min_point.z
    )


def _path(parent: str, name: str) -> str:
    return f"{parent}.{name}" if parent else name


def check_no_overlaps(
    nodes: List["Assembly"], parent: str = "", joined: Iterable[Iterable[str]] = ()
) -> List[LayoutViolation]:
    """Pairwise overlap check between every sibling node that carries a footprint.

    A node without a ``footprint`` is skipped, not treated as
    non-overlapping by assumption — it simply isn't checked. Nodes that
    merely touch (e.g. one resting on another's surface) are not violations;
    see :func:`_penetrates`. ``parent`` is the siblings' parent's dotted path
    from the site ("" for the site's own pieces), so each violation names its
    pieces by path as well as by name. ``joined`` names pairs of siblings a
    connection joins, which overlap by design: a spigot is in its socket.
    """
    bounded = [(n, n.world_bounds()) for n in nodes]
    bounded = [(n, b) for n, b in bounded if b is not None]
    pairs = {frozenset(pair) for pair in joined}

    violations: List[LayoutViolation] = []
    for (node_a, bounds_a), (node_b, bounds_b) in itertools.combinations(bounded, 2):
        if frozenset((node_a.name, node_b.name)) in pairs:
            continue
        if _penetrates(bounds_a, bounds_b):
            violations.append(
                LayoutViolation(
                    kind="overlap",
                    message=f"{node_a.name} and {node_b.name} overlap",
                    structures=[node_a.name, node_b.name],
                    paths=[_path(parent, node_a.name), _path(parent, node_b.name)],
                )
            )
    return violations


def _validate_tree(assembly: "Assembly", path: str = "") -> LayoutReport:
    """Every level's siblings checked; ``path`` is ``assembly``'s from the root
    being validated ("" for the root itself)."""
    joined = [(a[0], b[0]) for a, b in (c.ends() for c in assembly.connections)]
    violations = list(check_no_overlaps(assembly.children, path, joined))
    for child in assembly.children:
        violations.extend(_validate_tree(child, _path(path, child.name)).violations)
    return LayoutReport(violations=violations)


def find_node_by_path(site: Assembly, path: str) -> Optional[Assembly]:
    """Resolve a dotted, site-rooted path (e.g. ``printer_1.gantry_system``)
    to the Assembly node it names, walking ``children``/``additions``/
    ``subtractions`` together -- the same three-list-as-one-tree shape
    ``GET /sites/{name}``'s tree exposes to the client, so a path the viewer
    displays is always resolvable back here. Returns None if any segment
    doesn't match, rather than raising, so callers can choose their own 404
    wording.
    """
    node = site
    for segment in path.split("."):
        candidates = [*node.children, *node.additions, *node.subtractions]
        found = next((c for c in candidates if c.name == segment), None)
        if found is None:
            return None
        node = found
    return node


# ---------------------------------------------------------------------------
# Vocabulary: Site / Structure / Substructure / Feature as ergonomic
# constructors over the one generic Assembly class. These are functions (and,
# for Feature, a namespace of staticmethods), not types — the ADR's four
# names describe *roles* in this worked example, not four distinct classes.
# ---------------------------------------------------------------------------


def Site(name: str = "untitled_site", *, structures: Optional[List[Assembly]] = None) -> Assembly:
    """The root of one coherent physical build. Compiles down to a :class:`Scene`."""
    return Assembly(name=name, role="site", children=structures or [])


def Structure(
    name: str,
    *,
    position: Optional[Vector3D] = None,
    footprint: Optional[BoundingBox3D] = None,
    material: Optional[str] = None,
    build_volume: Optional[Vector3D] = None,
    build_origin: Optional[Vector3D] = None,
    status: Optional[str] = None,
    category: Optional[str] = None,
    part_ref: Optional[str] = None,
    substructures: Optional[List[Assembly]] = None,
) -> Assembly:
    """An independently-manufactured or independently-sourced rigid grouping within a Site.

    ``part_ref`` names the registered part the structure is -- a machine
    drawn as itself, with its substructures inside it.
    """
    return Assembly(
        name=name,
        role="structure",
        position=position or Vector3D(),
        footprint=footprint,
        material=material,
        build_volume=build_volume,
        build_origin=build_origin,
        status=status,
        category=category,
        part_ref=part_ref,
        children=substructures or [],
    )


def Substructure(
    name: str,
    *,
    position: Optional[Vector3D] = None,
    footprint: Optional[BoundingBox3D] = None,
    base: Optional[OpenSCADObject] = None,
    additions: Optional[List[Assembly]] = None,
    subtractions: Optional[List[Assembly]] = None,
    children: Optional[List[Assembly]] = None,
    part_ref: Optional[str] = None,
    comment: Optional[str] = None,
) -> Assembly:
    """A named system within a Structure (mounting, cable-routing, ...).

    Composes a ``base`` (optional existing geometry), ``additions`` (bosses,
    ribs — unioned in), ``subtractions`` (holes, slots — differenced out),
    and nested child Substructures, into one addressable, named node. A
    ``part_ref`` in place of a base makes the node that registered part (a
    board in its box).
    """
    return Assembly(
        name=name,
        role="substructure",
        position=position or Vector3D(),
        footprint=footprint,
        base=base,
        additions=additions or [],
        subtractions=subtractions or [],
        children=children or [],
        part_ref=part_ref,
        comment=comment,
    )


class Feature:
    """Constructors for common leaf geometry: a single named, parameterized
    local modification, addressable and reusable rather than an anonymous
    boolean/primitive combination.

    Not a Pydantic model — a plain namespace, directly constructible as
    ``Feature(name=..., geometry=...)`` for arbitrary geometry (via
    ``__new__``, so this returns an ``Assembly`` rather than a ``Feature``
    instance) as well as via the named constructors below. Every constructor
    here returns an ``Assembly(role="feature", base=...)``, the same class as
    every other level, so a Feature can itself carry ``children`` (a sub-feature, a
    relief cut on a boss) the same way a Substructure always could.
    """

    def __new__(cls, name: str, *, geometry: OpenSCADObject) -> Assembly:
        return Assembly(name=name, role="feature", base=geometry)

    @staticmethod
    def clearance_hole(
        name: str,
        *,
        position: Vector3D,
        nominal_diameter: float,
        depth: float,
        print_settings: Optional[PrintSettings] = None,
    ) -> Assembly:
        """A through-hole sized for clearance around a given hardware diameter.

        Uses :meth:`PrintSettings.clearance_hole` so the tolerance math lives
        in one place instead of being hand-coded at each use site.
        """
        ps = print_settings or PrintSettings()
        radius = ps.clearance_hole(nominal_diameter) / 2
        geometry = Translate(v=position, children=[Cylinder(h=depth, r=radius, center=False)])
        return Assembly(name=name, role="feature", base=geometry)

    @staticmethod
    def boss(
        name: str,
        *,
        position: Vector3D,
        diameter: float,
        height: float,
    ) -> Assembly:
        """A cylindrical boss (a positive standoff, e.g. for a self-tapping screw)."""
        geometry = Translate(
            v=position, children=[Cylinder(h=height, r=diameter / 2, center=False)]
        )
        return Assembly(name=name, role="feature", base=geometry)


__all__ = [
    "Assembly",
    "Connection",
    "LayoutViolation",
    "LayoutReport",
    "check_no_overlaps",
    "Site",
    "Structure",
    "Substructure",
    "Feature",
]
