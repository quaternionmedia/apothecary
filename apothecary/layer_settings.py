"""A site's layers as they were set: each layer's colour and opacity, kept for the site
(docs/viewer.md, "Layers").

The colours of the layers are one table (``layer_colours.py``). A colour set here stands
in a layer's place in that table for this site, so the world, the Layers window and the
ring all draw the layer in it. An opacity says how much of what a layer draws is seen:
1 is all of it, and the table's own. The floor is ``OPACITY_FLOOR``, because a layer at
0 would be drawn as nothing and still be picked by a click, which is what Shown ticked
off already says better.

**A layer** is named as the pick scope names it (``static/pick_scope.js``): ``shell:N``,
``system:NAME`` for a System the facets hold, ``category:WORD``, or one of the world's
own (``layer_colours.WORLD``). A world layer may name one thing of it after a colon,
``picture-cones:camera_1`` or ``bed-mesh:printer_1``. Nothing sets such a row yet, and
the document holds one. A Kind is a heading over its categories' layers and no layer, so
it takes neither.

**Where it is kept**: the state folder's ``layers/<site>.json``, written whole under one
lock, as ``site/layers/1``. ``revision`` counts the changes kept. ``sets`` is held for
the sets of layers a later change saves, and nothing writes it yet. A file that does not
read is moved aside beside itself, and the site starts from the table's own again.
"""

from __future__ import annotations

import json
import logging
import math
import re
import threading
from contextlib import suppress
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Literal, Mapping, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .facets import CATEGORY_LAYER, KIND_LAYER, SYSTEM, SYSTEM_LAYER, named
from .layer_colours import SHELL, WORLD
from .state_folder import state_dir, write_whole

log = logging.getLogger(__name__)

SCHEMA = "site/layers/1"
FOLDER = "layers"
SITE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.\-]{0,199}$")
# The least opacity a layer is drawn at: a tenth, seen and told apart from hidden.
OPACITY_FLOOR = 0.1
COLOUR = re.compile(r"^#[0-9a-f]{6}$")
SHELL_ID = re.compile(r"^shell:(0|[1-9][0-9]{0,2})$")
# A word of a category, as a picture's or a part's: anything but a colon or a control
# character, with no space at either end.
WORD = re.compile(r"^[^:\s\x00-\x1f\x7f](?:[^:\x00-\x1f\x7f]{0,78}[^:\s\x00-\x1f\x7f])?$")
# One thing of a world layer: a camera's name, a machine's path.
THING = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.\-]{0,79}$")
SET_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_ .\-]{0,59}$")

_LOCK = threading.Lock()


class Refused(ValueError):
    """A layer's colour or opacity that is not kept, and why."""


def check_layer(layer: str) -> str:
    """``layer`` when it names a layer that takes a colour and an opacity. Refused with
    the shapes a layer is named by otherwise."""
    if not isinstance(layer, str) or not layer:
        raise Refused("a layer is named, and this names none")
    if layer in WORLD or SHELL_ID.match(layer):
        return layer
    base, _, thing = layer.partition(":")
    if base in WORLD:
        if THING.match(thing):
            return layer
        raise Refused(
            f"{layer!r}: one thing of {base} is named by a camera's name or a machine's "
            "path, letters, digits, '_', '.' and '-'"
        )
    if layer.startswith(SHELL):
        raise Refused(f"{layer!r}: a shell is shell:N, N a whole number from 0 to 999")
    if layer.startswith(SYSTEM_LAYER):
        value = named(layer)
        if value is not None and value[0] == SYSTEM:
            return layer
        raise Refused(f"{layer!r} names no System the facets hold (apothecary/facets.py)")
    if layer.startswith(KIND_LAYER):
        raise Refused(
            f"{layer!r} is a Kind, a heading over its categories' layers: set each category"
        )
    if layer.startswith(CATEGORY_LAYER):
        if WORD.match(layer[len(CATEGORY_LAYER) :]):
            return layer
        raise Refused(
            f"{layer!r}: a category's word is 1 to 80 characters, no colon, no control "
            "character and no space at either end"
        )
    raise Refused(
        f"{layer!r} names no layer: shell:N, system:NAME, category:WORD, or one of "
        f"{', '.join(WORLD)}, with one thing of it after a colon"
    )


def check_colour(colour: str) -> str:
    """``colour`` as the table writes one, ``#rrggbb`` in lower case."""
    said = colour.lower() if isinstance(colour, str) else colour
    if not isinstance(said, str) or not COLOUR.match(said):
        raise Refused(f"{colour!r} is no colour: #rrggbb, as layer_colours.py writes one")
    return said


def check_opacity(opacity: float) -> float:
    """``opacity`` when it is from ``OPACITY_FLOOR`` to 1."""
    if isinstance(opacity, bool) or not isinstance(opacity, (int, float)):
        raise Refused(f"{opacity!r} is no opacity: a number from {OPACITY_FLOOR} to 1")
    if not math.isfinite(opacity) or not OPACITY_FLOOR <= opacity <= 1:
        raise Refused(
            f"{opacity!r} is no opacity: a number from {OPACITY_FLOOR} to 1. Below "
            f"{OPACITY_FLOOR} a layer is drawn as nothing yet picked, and Shown hides it"
        )
    return float(opacity)


class Look(BaseModel):
    """What was set for one layer. A field left out is the table's own."""

    colour: Optional[str] = None
    opacity: Optional[float] = None

    model_config = ConfigDict(extra="forbid")

    @field_validator("colour")
    @classmethod
    def _a_colour(cls, colour: Optional[str]) -> Optional[str]:
        return None if colour is None else check_colour(colour)

    @field_validator("opacity")
    @classmethod
    def _an_opacity(cls, opacity: Optional[float]) -> Optional[float]:
        return None if opacity is None else check_opacity(opacity)


class LayersDocument(BaseModel):
    """A site's layers as they were set, ``site/layers/1``."""

    schema_: Literal["site/layers/1"] = Field(SCHEMA, alias="schema")
    site: str
    revision: int = Field(0, ge=0)
    at: Optional[str] = None
    layers: Dict[str, Look] = Field(default_factory=dict)
    sets: Dict[str, Dict[str, Any]] = Field(default_factory=dict)

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    @field_validator("layers")
    @classmethod
    def _each_names_a_layer(cls, layers: Dict[str, Look]) -> Dict[str, Look]:
        for layer, look in layers.items():
            check_layer(layer)
            if look.colour is None and look.opacity is None:
                raise ValueError(f"{layer!r} holds nothing: a layer with nothing set is left out")
        return layers

    @field_validator("sets")
    @classmethod
    def _each_set_is_named(cls, sets: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        for name in sets:
            if not SET_NAME.match(name):
                raise ValueError(f"{name!r} is no name of a set of layers")
        return sets

    def answer(self) -> Dict[str, Any]:
        """The document as it is sent and kept: a field left out stays out."""
        return self.model_dump(mode="json", by_alias=True, exclude_none=True)


def _path(site: str) -> Path:
    if not isinstance(site, str) or not SITE.match(site):
        raise Refused(f"no layers can be kept for the site {site!r}")
    return state_dir() / FOLDER / f"{site}.json"


def _read(site: str) -> LayersDocument:
    """What is kept for ``site``, or nothing set. A file that does not read is moved aside
    beside itself: the site starts from the table's own, and the next change writes anew."""
    path = _path(site)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return LayersDocument(site=site)
    try:
        kept = LayersDocument.model_validate(json.loads(text))
        if kept.site != site:
            raise ValueError(f"it is {kept.site!r}'s")
        return kept
    except (ValueError, ValidationError) as exc:
        aside = path.with_name(
            f"{path.stem}.unreadable-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}.json"
        )
        with suppress(OSError):
            path.replace(aside)
        log.error("layers: %s did not read (%s): kept aside as %s", path, exc, aside.name)
        return LayersDocument(site=site)


def kept(site: Optional[str]) -> LayersDocument:
    """What is set for the site named ``site``. Nothing is set for no site, or for a name
    no layers can be kept under."""
    if not site:
        return LayersDocument(site="")
    try:
        with _LOCK:
            return _read(site)
    except Refused:
        return LayersDocument(site=site)


def _write(document: LayersDocument) -> LayersDocument:
    document.revision += 1
    document.at = datetime.now(timezone.utc).isoformat()
    write_whole(_path(document.site), json.dumps(document.answer(), indent=2))
    return document


UNSET: Any = object()


def set_look(site: str, layer: str, *, colour: Any = UNSET, opacity: Any = UNSET) -> LayersDocument:
    """One layer of ``site`` set: its colour, its opacity, or both. A field not given
    stays as it was. ``None`` puts it back to the table's own, and so does an opacity
    of 1. A layer with nothing left set is left out of the document."""
    check_layer(layer)
    if colour is UNSET and opacity is UNSET:
        raise Refused("nothing to set: name a colour, an opacity or both")
    colour = colour if colour in (UNSET, None) else check_colour(colour)
    opacity = opacity if opacity in (UNSET, None) else check_opacity(opacity)
    with _LOCK:
        document = _read(site)
        look = document.layers.get(layer, Look()).model_copy()
        if colour is not UNSET:
            look.colour = colour
        if opacity is not UNSET:
            look.opacity = None if opacity == 1 else opacity
        if look.colour is None and look.opacity is None:
            document.layers.pop(layer, None)
        else:
            document.layers[layer] = look
        return _write(document)


def clear(site: str) -> LayersDocument:
    """Every layer of ``site`` back to the table's own. Its sets stay."""
    with _LOCK:
        document = _read(site)
        document.layers = {}
        return _write(document)


def colours(site: Optional[str]) -> Dict[str, str]:
    """Each colour set for the site named ``site``, by layer."""
    return {
        layer: look.colour for layer, look in kept(site).layers.items() if look.colour is not None
    }


def opacities(site: Optional[str]) -> Dict[str, float]:
    """Each opacity set for the site named ``site``, by layer. A layer left out is drawn
    whole."""
    return {
        layer: look.opacity for layer, look in kept(site).layers.items() if look.opacity is not None
    }


def facets_coloured(facets: Mapping[str, Any], set_colours: Mapping[str, str]) -> Dict[str, Any]:
    """``facets`` as ``facets.facets_of`` sends them, each System and category wearing the
    colour set for its layer. A Kind keeps its own."""

    def worn(entry: Mapping[str, Any]) -> Dict[str, Any]:
        out = dict(entry)
        if out.get("layer") in set_colours and "colour" in out:
            out["colour"] = set_colours[out["layer"]]
        if "words" in out:
            out["words"] = [worn(word) for word in out["words"]]
        return out

    return {
        **facets,
        **{key: [worn(e) for e in facets.get(key, [])] for key in ("values", "kinds", "loose")},
    }


def looks(
    site_name: Optional[str], site, part_category: Callable[[str], Optional[str]]
) -> Dict[str, Any]:
    """What the page draws a site's layers with, read once: the table with the colours set
    for the site in their layers' places (``layer_colours``), the opacities set
    (``layer_opacities``), the facets in the same colours (``facets``), and the document
    as kept (``layer_settings``)."""
    from .facets import facets_of
    from .layer_colours import layer_colours

    document = kept(site_name)
    set_colours = {
        layer: look.colour for layer, look in document.layers.items() if look.colour is not None
    }
    return {
        "layer_colours": layer_colours(site, part_category, set_colours),
        "layer_opacities": {
            layer: look.opacity
            for layer, look in document.layers.items()
            if look.opacity is not None
        },
        "facets": facets_coloured(facets_of(site, part_category), set_colours),
        "layer_settings": document.answer(),
    }
