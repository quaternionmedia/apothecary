"""A circuit's sheet written as a KiCad schematic, and KiCad asked what it reads there.

``schematic_text`` writes a sheet (``schematic.sheet_of``) as a ``.kicad_sch`` file in
the format KiCad 10 saves: a symbol of its own for every box, drawn here and carried in
the file, so nothing of KiCad's symbol libraries is used or needed; a wire and a label
at every pin that is on a net; a mark at every pin that is not. Every id in the file is
made from the names in it, so one circuit is one file, byte for byte.

KiCad itself is not needed to write the file. Where it is installed, ``kicad_cli``
finds its command line -- named by ``APOTHECARY_KICAD_CLI``, on ``PATH``, or the
Flatpak a person installed -- and ``netlist_of`` asks it for the nets it reads in a
file, which is how the file is checked: KiCad's nets are the sheet's, pin for pin, or
the file says something else than the circuit does. ``erc`` is KiCad's own rules check
of it and ``svg`` its drawing.

The Flatpak sees a person's home folder and not ``/tmp``, so a file given to it from
elsewhere is copied under the cache folder for the asking.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from .schematic import GRID, PIN, PITCH, Sheet, Symbol

# What KiCad 10.0 writes at the head of a schematic it saves.
VERSION = 20260306
GENERATOR = "apothecary"
LIBRARY = "apothecary"
FLATPAK = "org.kicad.KiCad"
_NAMESPACE = uuid.UUID("6f1f2d0e-8d0b-5c61-9c54-0d3c5a8e2b11")
REFERENCE = {"connector": "J", "component": "U", "point": "TP"}
SExpr = Union[str, int, float, List[Any]]


class Missing(RuntimeError):
    """KiCad's command line is not here to ask."""


class Failed(RuntimeError):
    """KiCad was asked and did not do it; its own words are the message."""


class _Raw(str):
    """A word written as it is, not quoted."""


def _atom(value: Any) -> str:
    if isinstance(value, _Raw):
        return str(value)
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return f"{value:.4f}".rstrip("0").rstrip(".") or "0"
    if isinstance(value, int):
        return str(value)
    return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _write(node: Sequence[Any], depth: int = 0) -> str:
    """An s-expression, a list a line, indented by tabs as KiCad writes them."""
    tab = "\t" * depth
    flat = all(not isinstance(item, (list, tuple)) for item in node)
    if flat:
        return f"{tab}({' '.join(_atom(i) for i in node)})"
    head = [node[0]]
    rest = list(node[1:])
    while rest and not isinstance(rest[0], (list, tuple)):
        head.append(rest.pop(0))
    lines = [f"{tab}({' '.join(_atom(i) for i in head)}"]
    lines += [_write(item, depth + 1) for item in rest]
    lines.append(f"{tab})")
    return "\n".join(lines)


def _w(word: str) -> _Raw:
    return _Raw(word)


def _id(*what: str) -> str:
    return str(uuid.uuid5(_NAMESPACE, "/".join(what)))


def _font(size: float = 1.27, *more: Any) -> List[Any]:
    return [_w("effects"), [_w("font"), [_w("size"), size, size]], *more]


def _property(name: str, value: str, x: float, y: float, hide: bool = False) -> List[Any]:
    out: List[Any] = [_w("property"), name, value, [_w("at"), x, y, 0]]
    if hide:
        out.append([_w("hide"), True])
    out += [
        [_w("show_name"), False],
        [_w("do_not_autoplace"), False],
        _font(1.27, [_w("justify"), _w("left")]),
    ]
    return out


def _lib_name(symbol: Symbol) -> str:
    safe = "".join(c if c.isalnum() else "_" for c in symbol.name)
    return f"{symbol.ref}_{safe}"


def _lib_symbol(symbol: Symbol) -> List[Any]:
    """The box and its pins as a library symbol, its corner the symbol's own origin. A
    library symbol's Y goes up, the sheet's down."""
    name = _lib_name(symbol)
    pins = []
    for row, pin in enumerate(symbol.pins, start=1):
        pins.append(
            [
                _w("pin"),
                _w("passive"),
                _w("line"),
                [_w("at"), symbol.wide + PIN, -row * PITCH, 180],
                [_w("length"), PIN],
                [_w("name"), pin.name, _font()],
                [_w("number"), pin.number, _font()],
            ]
        )
    body = [
        _w("symbol"),
        f"{name}_0_1",
        [
            _w("rectangle"),
            [_w("start"), 0, 0],
            [_w("end"), symbol.wide, -symbol.deep],
            [_w("stroke"), [_w("width"), 0.254], [_w("type"), _w("default")]],
            [_w("fill"), [_w("type"), _w("background")]],
        ],
    ]
    return [
        _w("symbol"),
        f"{LIBRARY}:{name}",
        [_w("pin_names"), [_w("offset"), 1.016]],
        [_w("exclude_from_sim"), False],
        [_w("in_bom"), True],
        [_w("on_board"), True],
        [_w("in_pos_files"), True],
        [_w("duplicate_pin_numbers_are_jumpers"), False],
        _property("Reference", REFERENCE[symbol.kind], 0, 3 * GRID),
        _property("Value", symbol.name, 0, GRID),
        _property("Footprint", "", 0, 0, hide=True),
        _property("Datasheet", "", 0, 0, hide=True),
        _property("Description", f"{symbol.kind}, {symbol.how}", 0, 0, hide=True),
        body,
        [_w("symbol"), f"{name}_1_1", *pins],
        [_w("embedded_fonts"), False],
    ]


def _placed(sheet: Sheet, symbol: Symbol, root: str) -> List[Any]:
    base = (sheet.part, symbol.ref)
    return [
        _w("symbol"),
        [_w("lib_id"), f"{LIBRARY}:{_lib_name(symbol)}"],
        [_w("at"), symbol.x, symbol.y, 0],
        [_w("unit"), 1],
        [_w("body_style"), 1],
        [_w("exclude_from_sim"), False],
        [_w("in_bom"), True],
        [_w("on_board"), True],
        [_w("in_pos_files"), True],
        [_w("dnp"), False],
        [_w("uuid"), _id(*base)],
        _property("Reference", symbol.ref, symbol.x, symbol.y - 3 * GRID),
        _property("Value", symbol.name, symbol.x, symbol.y - GRID),
        _property("Footprint", "", symbol.x, symbol.y, hide=True),
        _property("Datasheet", "", symbol.x, symbol.y, hide=True),
        _property("Description", f"{symbol.kind}, {symbol.how}", symbol.x, symbol.y, hide=True),
        *(
            [_w("pin"), pin.number, [_w("uuid"), _id(*base, "pin", pin.number)]]
            for pin in symbol.pins
        ),
        [
            _w("instances"),
            [
                _w("project"),
                "",
                [_w("path"), f"/{root}", [_w("reference"), symbol.ref], [_w("unit"), 1]],
            ],
        ],
    ]


def _text(sheet: Sheet, words: str, x: float, y: float, size: float = 1.27) -> List[Any]:
    return [
        _w("text"),
        words,
        [_w("exclude_from_sim"), False],
        [_w("at"), x, y, 0],
        _font(size, [_w("justify"), _w("left"), _w("bottom")]),
        [_w("uuid"), _id(sheet.part, "text", words)],
    ]


def schematic_text(sheet: Sheet) -> str:
    """``sheet`` as the text of a ``.kicad_sch`` file."""
    root = _id(sheet.part, "sheet")
    out: List[Any] = [
        _w("kicad_sch"),
        [_w("version"), VERSION],
        [_w("generator"), GENERATOR],
        [_w("generator_version"), "1"],
        [_w("uuid"), root],
        [_w("paper"), sheet.paper],
        [
            _w("title_block"),
            [_w("title"), f"{sheet.part}: {sheet.board}"],
            [
                _w("comment"),
                1,
                "Laid out by rule from the circuit kept beside the part; not the maker's schematic",
            ],
            [_w("comment"), 2, "A component's pins are its nets: which leg is which is not kept"],
        ],
        [_w("lib_symbols"), *(_lib_symbol(s) for s in sheet.symbols)],
    ]
    for x, title in sheet.columns:
        out.append(_text(sheet, title, x, 20 * GRID, 2.0))
    for n, (x, y) in enumerate(sheet.unjoined):
        out.append(
            [_w("no_connect"), [_w("at"), x, y], [_w("uuid"), _id(sheet.part, "nc", str(n))]]
        )
    for n, wire in enumerate(sheet.wires):
        out.append(
            [
                _w("wire"),
                [_w("pts"), [_w("xy"), wire.x1, wire.y1], [_w("xy"), wire.x2, wire.y2]],
                [_w("stroke"), [_w("width"), 0], [_w("type"), _w("default")]],
                [_w("uuid"), _id(sheet.part, "wire", str(n))],
            ]
        )
    for n, label in enumerate(sheet.labels):
        out.append(
            [
                _w("label"),
                label.net,
                [_w("at"), label.x, label.y, 0],
                _font(1.27, [_w("justify"), _w("left"), _w("bottom")]),
                [_w("uuid"), _id(sheet.part, "label", str(n))],
            ]
        )
    out += [_placed(sheet, symbol, root) for symbol in sheet.symbols]
    out.append([_w("sheet_instances"), [_w("path"), "/", [_w("page"), "1"]]])
    out.append([_w("embedded_fonts"), False])
    return _write(out) + "\n"


# --- KiCad asked ----------------------------------------------------------------


def kicad_cli() -> Optional[List[str]]:
    """The command that runs KiCad's command line here, or None where there is none:
    ``APOTHECARY_KICAD_CLI`` (``none`` for none), ``kicad-cli`` on ``PATH``, else the
    Flatpak installed for this person."""
    named = os.environ.get("APOTHECARY_KICAD_CLI", "").strip()
    if named:
        return None if named == "none" else [named]
    found = shutil.which("kicad-cli")
    if found:
        return [found]
    flatpak = shutil.which("flatpak")
    if flatpak:
        has = subprocess.run([flatpak, "info", FLATPAK], capture_output=True, text=True)
        if has.returncode == 0:
            return [flatpak, "run", "--command=kicad-cli", FLATPAK]
    return None


def version() -> Optional[str]:
    """KiCad's version as its command line says it, or None where it is not here."""
    command = kicad_cli()
    if command is None:
        return None
    done = subprocess.run([*command, "version"], capture_output=True, text=True, timeout=120)
    return done.stdout.strip() or None


def _workplace() -> Path:
    """A folder KiCad can see whichever way it is installed: under the cache folder in
    a person's home, which a Flatpak reaches and ``/tmp`` it does not."""
    root = Path(os.environ.get("XDG_CACHE_HOME", "") or Path.home() / ".cache") / "apothecary"
    root.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="kicad-", dir=root))


def _run(args: List[str], text: str, wanted: str, into_folder: bool = False) -> str:
    """KiCad's command line run on the schematic ``text``, and what it wrote as
    ``wanted``. Some of its exports take a folder to write into and name the file
    themselves, after the schematic's."""
    command = kicad_cli()
    if command is None:
        raise Missing(
            "KiCad's command line is not here: install KiCad 10, or name kicad-cli "
            "with APOTHECARY_KICAD_CLI"
        )
    work = _workplace()
    try:
        source = work / "circuit.kicad_sch"
        source.write_text(text, encoding="utf-8")
        out = work / wanted
        done = subprocess.run(
            [*command, *args, "-o", str(work if into_folder else out), str(source)],
            capture_output=True,
            text=True,
            timeout=300,
            cwd=work,
        )
        if not out.is_file():
            said = (done.stderr or done.stdout).strip()
            raise Failed(said or f"kicad-cli {' '.join(args)} wrote nothing")
        return out.read_text(encoding="utf-8")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def read_sexpr(text: str) -> List[Any]:
    """An s-expression read into nested lists of strings."""
    stack: List[List[Any]] = [[]]
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "(":
            stack.append([])
        elif c == ")":
            done = stack.pop()
            stack[-1].append(done)
        elif c == '"':
            j, out = i + 1, []
            while text[j] != '"':
                if text[j] == "\\":
                    j += 1
                out.append(text[j])
                j += 1
            stack[-1].append("".join(out))
            i = j
        elif not c.isspace():
            j = i
            while j < n and not text[j].isspace() and text[j] not in "()":
                j += 1
            stack[-1].append(text[i:j])
            i = j - 1
        i += 1
    return stack[0][0] if stack[0] else []


def _child(node: List[Any], name: str) -> Optional[List[Any]]:
    return next((c for c in node if isinstance(c, list) and c and c[0] == name), None)


def netlist_of(text: str) -> Dict[str, List[str]]:
    """The nets KiCad reads in the schematic ``text``: each by its name, with the pins
    on it as ``REF.number``, sorted. A net's name is as the labels say it, without the
    sheet's path before it. The one-pin nets KiCad makes of pins marked as left unjoined
    are not among them."""
    exported = _run(["sch", "export", "netlist", "--format", "kicadsexpr"], text, "circuit.net")
    nets = _child(read_sexpr(exported), "nets") or []
    out: Dict[str, List[str]] = {}
    for net in nets[1:]:
        name = (_child(net, "name") or ["", ""])[1].lstrip("/")
        # A pin marked as left unjoined is a net of its own to KiCad, named so.
        if name.startswith("unconnected-("):
            continue
        nodes = [
            f"{(_child(node, 'ref') or ['', ''])[1]}.{(_child(node, 'pin') or ['', ''])[1]}"
            for node in net
            if isinstance(node, list) and node and node[0] == "node"
        ]
        out[name] = sorted(nodes)
    return out


def erc(text: str) -> Dict[str, Any]:
    """KiCad's electrical rules check of the schematic ``text``, as its JSON report."""
    return json.loads(
        _run(["sch", "erc", "--format", "json", "--severity-all"], text, "circuit.rpt")
    )


def svg(text: str) -> str:
    """The schematic ``text`` as KiCad draws it."""
    return _run(
        ["sch", "export", "svg", "--no-background-color", "--exclude-drawing-sheet"],
        text,
        "circuit.svg",
        into_folder=True,
    )


def violations(report: Dict[str, Any]) -> List[Tuple[str, str]]:
    """Each thing KiCad's check found, as its severity and its words."""
    out: List[Tuple[str, str]] = []
    for sheet in report.get("sheets", []):
        for found in sheet.get("violations", []):
            out.append((found.get("severity", ""), found.get("description", "")))
    return out
