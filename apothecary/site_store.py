"""In-memory, single-process store for Site instances (prototype).

Sites have no persistence layer: this is a process-lifetime singleton, not a
database. It exists so that edits (position moves, and a printer's status)
survive across requests instead of being rebuilt fresh each time, unlike
/render's stateless Scene handling, which fits because a Scene has no state to
keep between calls.

Limits: state is lost on a server restart -- all but the cameras a person
added and the nodes a person renamed, whose records are kept in the state folder
and stood in the site as it is built again -- and is not shared across multiple worker processes (each
Uvicorn worker would get its own store). Fine for a single-process dev server,
not for anything beyond this prototype -- a real deployment would swap this for
an actual persistence layer without changing the call sites below.
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional, Tuple

from .hierarchy import Assembly, LayoutReport, check_no_overlaps

SiteFactory = Callable[[], Assembly]
SiteValidator = Callable[[Assembly], LayoutReport]


class UnknownSiteError(KeyError):
    """Raised when a site name isn't registered. What it says is for whoever asked."""

    def __init__(self, name: str):
        super().__init__(name)
        self.name = name

    def __str__(self) -> str:
        return f"Site '{self.name}' not found"


class SiteStore:
    """Holds one live Site per registered name, built lazily on first access.

    ``universe`` names the one site that holds a piece for each of the others
    (``apothecary/universe.py``). Its pieces are drawn again from the register
    each time it is fetched, so a site added to the register has its piece, one
    taken off it has none, and a piece follows a site whose own pieces moved."""

    def __init__(
        self,
        registry: Dict[str, Tuple[SiteFactory, SiteValidator]],
        universe: Optional[str] = None,
    ):
        self._registry = registry
        self._sites: Dict[str, Assembly] = {}
        self._universe = universe

    def _entry(self, name: str) -> Tuple[SiteFactory, SiteValidator]:
        entry = self._registry.get(name)
        if entry is None:
            raise UnknownSiteError(name)
        return entry

    def names(self) -> List[str]:
        return sorted(self._registry.keys())

    def get(self, name: str) -> Assembly:
        """Return the persisted Site, building it from its factory on first access.

        A site built is given its nodes' names as a person renamed them
        (``apothecary/renames.py``), its pieces' numbers as they are built
        (``apothecary/as_built.py``) and its cameras, from their records in the state
        folder (``apothecary/vision/cameras.py``): each is kept across a restart."""
        factory, _validator = self._entry(name)
        if name not in self._sites:
            from . import as_built, renames
            from .vision.cameras import stand

            site = factory()
            renames.stand(name, site)
            as_built.stand(name, site)
            stand(name, site)
            self._sites[name] = site
        site = self._sites[name]
        if name == self._universe:
            from .universe import represent

            represent(site, self.others())
        return site

    def programmed(self, name: str) -> Assembly:
        """The site as the program builds it, at the names its nodes have now and with
        nothing else stood in it: what a piece goes back to when the numbers kept for it
        are let go (``apothecary/as_built.py``). Built afresh, and not the store's."""
        from . import renames

        factory, _validator = self._entry(name)
        site = factory()
        renames.stand(name, site)
        return site

    def others(self) -> Dict[str, Assembly]:
        """Every registered site but the universe, built, by its name: what the
        universe holds a piece for. One that cannot be built now -- forgotten, or
        its picture left the shelf, since ``names`` -- is left out."""
        found: Dict[str, Assembly] = {}
        for name in self.names():
            if name == self._universe:
                continue
            try:
                found[name] = self.get(name)
            except KeyError:
                continue
        return found

    def loaded(self) -> List[str]:
        """Sites built so far -- the only ones whose in-memory state anyone has edited."""
        return list(self._sites)

    def name_of(self, site: Assembly) -> Optional[str]:
        """The name ``site`` is registered under, when it is one this store built. A site
        built elsewhere, as a test builds one, has none."""
        return next((name for name, built in self._sites.items() if built is site), None)

    def validator(self, name: str) -> SiteValidator:
        """The site's own check, with the overlaps that name a piece made from a
        picture or a camera.

        Only garage's validator runs the generic sibling overlap check; a piece
        made from a picture and a camera stand in any site, and every caller of
        this -- the site routes, the ring's Reset, ``apothecary problems`` --
        hears about one overlapping, once per pair of structures."""
        _factory, validator = self._entry(name)

        def checked(site: Assembly) -> LayoutReport:
            report = validator(site)
            return with_made_overlaps(name, site, report)

        return checked

    def add(self, name: str, factory: SiteFactory, validator: SiteValidator) -> str:
        """Register another arrangement, replacing any of the same name.

        The register holds the arrangements written into the program. One built
        from a picture is added while the server runs, since somebody pointed at
        a photograph a moment ago, and the viewer shows only what the register
        holds.
        """
        self._registry[name] = (factory, validator)
        self._sites.pop(name, None)
        return name

    def remove(self, name: str) -> bool:
        """Take an arrangement off the register again.

        Anything added while the program is running can be taken away again.
        Without this, whatever adds one has no way to tidy up after itself, and
        a register that only grows is one that leaks between whoever is using
        it.
        """
        self._sites.pop(name, None)
        return self._registry.pop(name, None) is not None

    def reset(self, name: str) -> Assembly:
        """Discard all edits and rebuild the site fresh from its factory.

        Pieces made from pictures are layout edits and go with the rest, so
        their records go too and their shapes read as found again; the views
        stay pinned (``apothecary/vision/views.py``). A camera a person added
        stays, stood back where it was added, as every other part is stood back
        where the site's code puts it; its device and its lens stay, and so do
        the pictures it took (``apothecary/vision/cameras.py``). A node a person
        renamed keeps its name: what was kept under it moved with it
        (``apothecary/renames.py``). A piece kept at numbers of its own, and what a
        machine is fitted with, stay as kept (``apothecary/as_built.py``): they are
        how the piece is built, not where it was put."""
        factory, _validator = self._entry(name)
        from . import as_built, renames
        from .vision.cameras import stand
        from .vision.views import forget_made

        site = factory()
        renames.stand(name, site)
        as_built.stand(name, site)
        forget_made(name)
        stand(name, site, back=True)
        self._sites[name] = site
        return site


def with_made_overlaps(name: str, site: Assembly, report: LayoutReport) -> LayoutReport:
    """``report``, plus each overlap among the site's roots that names a made piece or
    a camera and that the report does not already hold (garage's validator already
    holds them)."""
    from .vision.views import added_roots

    made = added_roots(name)
    if not made:
        return report
    held = {frozenset(v.structures) for v in report.violations if v.kind == "overlap"}
    extra = []
    for violation in check_no_overlaps(site.children):
        pair = frozenset(violation.structures)
        if pair & made and pair not in held:
            held.add(pair)
            extra.append(violation)
    if not extra:
        return report
    return LayoutReport(violations=[*report.violations, *extra])
