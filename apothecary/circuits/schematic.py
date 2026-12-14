"""A circuit laid out as one schematic sheet: symbols, their pins, and each pin's net.

A circuit kept here is no drawn schematic. It says what is on which net, and a sheet is
laid out from that by rule, the same each time:

- A **symbol** is a box with its pins down its right side. A connector's pins are its
  own, in order. A component has a pin for each net it is across, named for the net,
  since which of its legs is which is not kept. A test point has one.
- Symbols stand in three **columns** by the side of the board they are on: the motor
  side, what is across both or on neither, and the logic side. In a column they stand
  in the record's order.
- A pin is joined to its net by a short **wire** and the net's name as a **label**.
  Pins that share a label are one net, as a schematic reads. A pin on no net carries a
  mark that it is left unjoined.

Everything is in millimetres on the sheet, X to the right and Y down, on the 1.27 mm
grid schematics are drawn on. A symbol's **reference** is its letter and a number: J
for a connector, U for a component, TP for a test point, numbered in the record's order.

The sheet is what ``kicad`` writes out as a KiCad schematic and what the page draws.
One layout is behind both, so the picture in the page is the file KiCad opens.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

from .models import Circuit

GRID = 1.27
PITCH = 2 * GRID  # between a symbol's pins
PIN = 2 * GRID  # a pin's length
STUB = 2 * GRID  # the wire from a pin to its label
# The sheet's paper, as KiCad names it, and its size.
PAPER = "A4"
PAPER_SIZE = (297.0, 210.0)
# Where each column's symbols have their left edge, and where the first stands.
COLUMNS: Tuple[float, ...] = (20 * GRID, 58 * GRID, 96 * GRID)
TOP = 28 * GRID
GAP = 8 * GRID  # between one symbol and the next below it: room for a name and a reference
LETTER = {"connector": "J", "component": "U", "point": "TP"}
COLUMN_OF = {"motor": 0, "mains": 0, "both": 1, "unknown": 1, "logic": 2}
COLUMN_TITLES = ("motor side", "both, or not known", "logic side")


def on_grid(value: float) -> float:
    return round(round(value / GRID) * GRID, 4)


class SheetPin(BaseModel):
    """One pin of a symbol: where a wire meets it, on the sheet."""

    number: str
    name: str
    net: Optional[str] = None
    x: float
    y: float


class Symbol(BaseModel):
    """One box on the sheet: a connector, a component or a test point."""

    ref: str
    name: str
    kind: str
    side: str
    how: str
    # The box's left edge and top, and its size.
    x: float
    y: float
    wide: float
    deep: float
    pins: List[SheetPin] = Field(default_factory=list)


class Wire(BaseModel):
    x1: float
    y1: float
    x2: float
    y2: float


class Label(BaseModel):
    """A net's name where a wire ends: every label of one name is one net."""

    net: str
    x: float
    y: float


class Sheet(BaseModel):
    """A circuit as one sheet."""

    part: str
    board: str
    paper: str = PAPER
    wide: float = PAPER_SIZE[0]
    deep: float = PAPER_SIZE[1]
    symbols: List[Symbol] = Field(default_factory=list)
    wires: List[Wire] = Field(default_factory=list)
    labels: List[Label] = Field(default_factory=list)
    unjoined: List[Tuple[float, float]] = Field(default_factory=list)
    columns: List[Tuple[float, str]] = Field(default_factory=list)

    def nets(self) -> Dict[str, List[str]]:
        """Each net with the pins on it, as ``REF.number``, in the sheet's order: what a
        reader of the sheet takes it to say, and what a netlist of it must say too."""
        out: Dict[str, List[str]] = {}
        for symbol in self.symbols:
            for pin in symbol.pins:
                if pin.net is not None:
                    out.setdefault(pin.net, []).append(f"{symbol.ref}.{pin.number}")
        return out


def _side(circuit: Circuit, nets: List[Optional[str]]) -> str:
    sides = {
        found.side
        for found in (circuit.net(n) for n in nets if n)
        if found is not None and found.side != "unknown"
    }
    return sides.pop() if len(sides) == 1 else ("both" if sides else "unknown")


def _width(name: str, pins: List[Tuple[str, str, Optional[str]]]) -> float:
    """A box wide enough for its name and its longest pin's, in whole grid steps."""
    longest = max([len(name)] + [len(p[1]) + 3 for p in pins])
    return on_grid(max(8, longest * 0.8 + 3) * GRID)


def sheet_of(circuit: Circuit) -> Sheet:
    """``circuit`` laid out as one sheet."""
    things: List[Tuple[str, str, str, str, List[Tuple[str, str, Optional[str]]]]] = []
    for socket in circuit.connectors:
        pins = [(str(p.number), p.name, p.net) for p in socket.pins]
        side = _side(circuit, [p.net for p in socket.pins])
        things.append(("connector", socket.name, side, socket.source.how, pins))
    for part in circuit.components:
        pins = [(str(n), net, net) for n, net in enumerate(part.nets, start=1)]
        things.append(
            ("component", part.name, _side(circuit, list(part.nets)), part.source.how, pins)
        )
    for point in circuit.points:
        pins = [("1", point.net or "TP", point.net)]
        things.append(("point", point.name, _side(circuit, [point.net]), point.source.how, pins))

    sheet = Sheet(
        part=circuit.part,
        board=circuit.board.name,
        columns=[(x, title) for x, title in zip(COLUMNS, COLUMN_TITLES, strict=True)],
    )
    counts: Dict[str, int] = {}
    below = [TOP, TOP, TOP]
    for kind, name, side, how, pins in things:
        counts[kind] = counts.get(kind, 0) + 1
        column = COLUMN_OF[side]
        wide = _width(name, pins)
        deep = on_grid((max(len(pins), 1) + 1) * PITCH)
        x, y = COLUMNS[column], below[column]
        symbol = Symbol(
            ref=f"{LETTER[kind]}{counts[kind]}",
            name=name,
            kind=kind,
            side=side,
            how=how,
            x=x,
            y=y,
            wide=wide,
            deep=deep,
        )
        for row, (number, pin_name, net) in enumerate(pins, start=1):
            px, py = on_grid(x + wide + PIN), on_grid(y + row * PITCH)
            symbol.pins.append(SheetPin(number=number, name=pin_name, net=net, x=px, y=py))
            if net is None:
                sheet.unjoined.append((px, py))
                continue
            sheet.wires.append(Wire(x1=px, y1=py, x2=on_grid(px + STUB), y2=py))
            sheet.labels.append(Label(net=net, x=on_grid(px + STUB), y=py))
        sheet.symbols.append(symbol)
        below[column] = on_grid(y + deep + GAP)
    sheet.deep = max(PAPER_SIZE[1], on_grid(max(below) + 10 * GRID))
    return sheet
