"""A board's circuit: what is on it, how it is joined, how it is checked and how it fails.

A **circuit** is one board's: its **nets** (a conductor by name, with the voltage it
should carry and the side of the board it is on), its **connectors** (pins in order, each
on a net), its **components** (what a part is and the nets it joins) and its **test
points** (a place a probe goes). Where one is known, each has a place on the board in
millimetres from its lower-left corner, X to the right and Y up.

Every fact says where it came from (``From``): the board's own silkscreen, the maker's
document, a community page, a reading, or an inference. An inference is said as one
wherever the fact is shown.

A **check** is one thing a person does at the board and what it may show: continuity,
resistance or voltage between two places, a look, or an act (a page opened, a cable
plugged in). It names the power the board is in when it is taken, and its **outcomes**,
each a word and, for a number, the range that reads as it. A check may **need** others to
have shown something first: a cable is not plugged in before the rail it would meet has
read good.

A **mode** is one way the board fails, written by a person: what happened, what it
affects, the outcomes it allows of each check it says anything about, and the fix. A
check a mode does not name says nothing of it.

A **place** is named as a test point's name, or a connector's and a pin of it:
``A-CLM.4`` or ``A-CLM.GND``.
"""

from __future__ import annotations

from typing import Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field, model_validator

# What a name here may be: a board's own label, as printed.
NAME = r"^[A-Za-z0-9][A-Za-z0-9 _+./-]{0,39}$"
# A check's, an outcome's and a mode's name: typed at a command line.
WORD = r"^[a-z0-9][a-z0-9-]{0,39}$"

How = Literal["silkscreen", "maker", "community", "measured", "inferred"]
Side = Literal["motor", "logic", "mains", "unknown"]
Kind = Literal["continuity", "resistance", "voltage", "look", "act"]
Power = Literal["off", "on", "cabled"]

# The order checks are taken in: nothing powered, then powered with no cable to
# another machine, then a cable plugged in.
POWER_ORDER: Tuple[str, ...] = ("off", "on", "cabled")
# What a number of each kind is in.
UNITS: Dict[str, str] = {"resistance": "Ω", "voltage": "V"}


class From(BaseModel):
    """Where a fact came from, and what that source says."""

    how: How
    said: str = Field(..., min_length=1)

    def words(self) -> str:
        return f"{self.how}: {self.said}"


class At(BaseModel):
    """A place on the board, millimetres from its lower-left corner."""

    x: float
    y: float


class Landmark(BaseModel):
    """Something on the board a person finds their way by, and nothing more is said of:
    a socket the record leaves out, a relay, a card slot. Its place is its middle."""

    name: str = Field(..., pattern=NAME)
    at: At
    wide: float = Field(..., gt=0)
    deep: float = Field(..., gt=0)


Edge = Literal["left", "right", "top", "bottom"]


class Board(BaseModel):
    """The board itself: what it is marked, how large, and what a person turns it by:
    a word for an edge, and the landmarks. ``placed`` says where the places of
    everything on it came from, which is one source for the whole board."""

    name: str = Field(..., pattern=NAME)
    words: str = ""
    wide: Optional[float] = Field(None, gt=0)
    deep: Optional[float] = Field(None, gt=0)
    source: From
    placed: Optional[From] = None
    edges: Dict[Edge, str] = Field(default_factory=dict)
    landmarks: List[Landmark] = Field(default_factory=list)


class Net(BaseModel):
    """A conductor by name, with the voltage it should carry against the board's ground."""

    name: str = Field(..., pattern=NAME)
    volts: Optional[float] = None
    side: Side = "unknown"
    words: str = ""
    source: From


class Pin(BaseModel):
    """One pin of a connector, counted from the connector's first."""

    number: int = Field(..., ge=1)
    name: str = Field(..., pattern=NAME)
    net: Optional[str] = None
    source: From


class Connector(BaseModel):
    """A socket or header: its pins in order. ``first`` says which end pin 1 is at,
    since a count means nothing without it. ``rows`` is how many rows its pins stand
    in, for how long it is drawn."""

    name: str = Field(..., pattern=NAME)
    words: str = ""
    first: str = ""
    rows: int = Field(1, ge=1)
    pins: List[Pin] = Field(..., min_length=1)
    at: Optional[At] = None
    source: From

    def pin(self, which: str) -> Optional[Pin]:
        """The pin numbered or named ``which``."""
        for pin in self.pins:
            if which == str(pin.number) or which.lower() == pin.name.lower():
                return pin
        return None


class Component(BaseModel):
    """A part on the board: what it is, what is printed on it, the nets it joins."""

    name: str = Field(..., pattern=NAME)
    what: str = Field(..., min_length=1)
    marking: Optional[str] = None
    nets: List[str] = Field(default_factory=list)
    at: Optional[At] = None
    words: str = ""
    source: From


class Point(BaseModel):
    """A place a probe goes that is no connector's pin: a regulator's tab, a terminal."""

    name: str = Field(..., pattern=NAME)
    net: Optional[str] = None
    at: Optional[At] = None
    words: str = ""
    source: From


class Outcome(BaseModel):
    """One thing a check may show. A number reads as it from ``least`` up to, and not
    reaching, ``most``; either left out is open that way."""

    name: str = Field(..., pattern=WORD)
    words: str = Field(..., min_length=1)
    least: Optional[float] = None
    most: Optional[float] = None

    def holds(self, value: float) -> bool:
        if self.least is not None and value < self.least:
            return False
        return self.most is None or value < self.most

    def numbered(self) -> bool:
        return self.least is not None or self.most is not None


class Confirms(BaseModel):
    """What an outcome of a check settles about the record: the places it shows to be
    as the record has them, their source then a reading."""

    outcome: str = Field(..., pattern=WORD)
    places: List[str] = Field(..., min_length=1)


class Check(BaseModel):
    """One thing done at the board, and what it may show."""

    name: str = Field(..., pattern=WORD)
    kind: Kind
    power: Power
    between: List[str] = Field(default_factory=list, max_length=2)
    words: str = Field(..., min_length=1)
    outcomes: List[Outcome] = Field(..., min_length=2)
    needs: Dict[str, List[str]] = Field(default_factory=dict)
    confirms: Optional[Confirms] = None

    def outcome(self, name: str) -> Optional[Outcome]:
        return next((o for o in self.outcomes if o.name == name), None)

    @property
    def unit(self) -> str:
        return UNITS.get(self.kind, "")


class Mode(BaseModel):
    """One way the board fails: what happened, what it affects, what it allows each
    check it speaks of to show, and the fix."""

    name: str = Field(..., pattern=WORD)
    title: str = Field(..., min_length=1)
    words: str = Field(..., min_length=1)
    affects: List[str] = Field(default_factory=list)
    allows: Dict[str, List[str]] = Field(default_factory=dict)
    fix: str = Field(..., min_length=1)


class Circuit(BaseModel):
    """One board's circuit, its checks and its failure modes."""

    part: str = Field(..., pattern=r"^[a-z0-9_]+$")
    about: str = ""
    board: Board
    nets: List[Net] = Field(default_factory=list)
    connectors: List[Connector] = Field(default_factory=list)
    components: List[Component] = Field(default_factory=list)
    points: List[Point] = Field(default_factory=list)
    checks: List[Check] = Field(default_factory=list)
    modes: List[Mode] = Field(default_factory=list)

    # --- looked up ---------------------------------------------------------

    def net(self, name: str) -> Optional[Net]:
        return next((n for n in self.nets if n.name == name), None)

    def connector(self, name: str) -> Optional[Connector]:
        return next((c for c in self.connectors if c.name == name), None)

    def component(self, name: str) -> Optional[Component]:
        return next((c for c in self.components if c.name == name), None)

    def point(self, name: str) -> Optional[Point]:
        return next((p for p in self.points if p.name == name), None)

    def check(self, name: str) -> Optional[Check]:
        return next((c for c in self.checks if c.name == name), None)

    def mode(self, name: str) -> Optional[Mode]:
        return next((m for m in self.modes if m.name == name), None)

    def place(self, ref: str) -> Optional[Tuple[str, Optional[str]]]:
        """A place by its name: what it is called in full, and the net it is on. None
        where nothing on the board is called ``ref``."""
        found = self.point(ref)
        if found is not None:
            return found.name, found.net
        name, dot, which = ref.rpartition(".")
        socket = self.connector(name) if dot else None
        pin = socket.pin(which) if socket is not None else None
        if socket is None or pin is None:
            return None
        return f"{socket.name}.{pin.number}", pin.net

    def thing(self, name: str) -> Optional[str]:
        """What kind of thing on the board ``name`` is: a mode affects these."""
        for kind, held in (
            ("component", self.components),
            ("connector", self.connectors),
            ("net", self.nets),
            ("point", self.points),
        ):
            if any(t.name == name for t in held):
                return kind
        return "pin" if self.place(name) is not None else None

    # --- held together -----------------------------------------------------

    @model_validator(mode="after")
    def _whole(self) -> "Circuit":
        """Every name is one thing's, every reference is to something here, and a
        check's numbers read as one outcome each."""
        for what, held in (
            ("net", self.nets),
            ("connector", self.connectors),
            ("component", self.components),
            ("test point", self.points),
            ("check", self.checks),
            ("mode", self.modes),
        ):
            seen: set = set()
            for thing in held:
                if thing.name in seen:
                    raise ValueError(f"two {what}s are called {thing.name}")
                seen.add(thing.name)
        nets = {n.name for n in self.nets}

        def on(net: Optional[str], whose: str) -> None:
            if net is not None and net not in nets:
                raise ValueError(f"{whose} is on {net}, which is no net here")

        for socket in self.connectors:
            numbers = [p.number for p in socket.pins]
            if numbers != list(range(1, len(numbers) + 1)):
                raise ValueError(f"{socket.name}'s pins are not numbered 1 to {len(numbers)}")
            for pin in socket.pins:
                on(pin.net, f"{socket.name}.{pin.number}")
        for part in self.components:
            for net in part.nets:
                on(net, part.name)
        for point in self.points:
            on(point.net, point.name)
            if self.connector(point.name) is not None:
                raise ValueError(f"{point.name} is a connector and a test point")
        for check in self.checks:
            self._check_whole(check)
        for check in self.checks:
            for needed, outcomes in check.needs.items():
                self._names(f"{check.name} needs", needed, outcomes)
                if needed == check.name:
                    raise ValueError(f"{check.name} needs itself")
        for mode in self.modes:
            for name in mode.affects:
                if self.thing(name) is None:
                    raise ValueError(f"{mode.name} affects {name}, which is nothing here")
            for name, outcomes in mode.allows.items():
                self._names(f"{mode.name} allows", name, outcomes)
                if not outcomes:
                    raise ValueError(f"{mode.name} allows no outcome of {name}")
        return self

    def _names(self, whose: str, check: str, outcomes: List[str]) -> None:
        found = self.check(check)
        if found is None:
            raise ValueError(f"{whose} {check}, which is no check here")
        for name in outcomes:
            if found.outcome(name) is None:
                raise ValueError(f"{whose} {check} to show {name}, which it cannot")

    def _check_whole(self, check: Check) -> None:
        names = [o.name for o in check.outcomes]
        if len(set(names)) != len(names):
            raise ValueError(f"{check.name} has two outcomes of one name")
        for ref in check.between:
            if self.place(ref) is None:
                raise ValueError(f"{check.name} is taken at {ref}, which is no place here")
        measured = check.kind in ("continuity", "resistance", "voltage")
        if measured and len(check.between) != 2:
            raise ValueError(f"{check.name} is a {check.kind} and is taken between two places")
        numbered = [o for o in check.outcomes if o.numbered()]
        if numbered and check.kind not in UNITS:
            raise ValueError(f"{check.name} is a {check.kind}, which reads as no number")
        if check.kind in UNITS and len(numbered) != len(check.outcomes):
            raise ValueError(f"{check.name} is a {check.kind}: each outcome needs its range")
        for one in numbered:
            if one.least is not None and one.most is not None and one.least >= one.most:
                raise ValueError(f"{check.name}'s {one.name} has no range")
            for other in numbered:
                if other is one:
                    continue
                low = max(
                    one.least if one.least is not None else float("-inf"),
                    other.least if other.least is not None else float("-inf"),
                )
                high = min(
                    one.most if one.most is not None else float("inf"),
                    other.most if other.most is not None else float("inf"),
                )
                if low < high:
                    raise ValueError(
                        f"{check.name}'s {one.name} and {other.name} both cover {low:g}"
                    )
        if check.confirms is not None:
            if check.outcome(check.confirms.outcome) is None:
                raise ValueError(f"{check.name} confirms by an outcome it has not")
            for ref in check.confirms.places:
                if self.place(ref) is None:
                    raise ValueError(f"{check.name} confirms {ref}, which is no place here")
