"""A nest drawn: each sheet with its pieces where they lie, as one SVG.

A picture for a person to read before anything is cut. A millimetre is one unit, and a
sheet's front-left corner is at its lower left, as it lies on the router's table.
"""

from __future__ import annotations

from html import escape
from typing import List

from .nesting import Nest

# Between two sheets, and round the whole drawing, in millimetres.
BETWEEN = 16.0
EDGE = 8.0


def svg(nested: Nest) -> str:
    """``nested`` as an SVG: a rectangle for each sheet, each piece's outline with the
    kerf round it and its name on it, and each offcut dashed."""
    width = max((sheet.x for sheet in nested.sheets), default=0.0) + 2 * EDGE
    height = sum(sheet.y + BETWEEN for sheet in nested.sheets) + EDGE
    out: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}" '
        f'width="{width * 3:g}" height="{height * 3:g}" font-family="sans-serif">',
        f'<rect width="{width:g}" height="{height:g}" fill="#ffffff"/>',
    ]
    top = BETWEEN
    for sheet in nested.sheets:
        caption = (
            f"{sheet.thickness:g} mm {sheet.material}, {sheet.x:g} by {sheet.y:g} mm, "
            f"sheet {sheet.number}: {sheet.used:.0%} of it"
        )
        out.append(f'<text x="{EDGE:g}" y="{top - 4:g}" font-size="7">{escape(caption)}</text>')
        # Y runs up the sheet from its front edge.
        out.append(f'<g transform="translate({EDGE:g} {top + sheet.y:g}) scale(1 -1)">')
        out.append(
            f'<rect class="sheet" width="{sheet.x:g}" height="{sheet.y:g}" fill="#f3e3c3" '
            'stroke="#6b5a3a" stroke-width="0.6"/>'
        )
        for o in sheet.offcuts:
            out.append(
                f'<rect class="offcut" x="{o.x0:g}" y="{o.y0:g}" width="{o.x:g}" height="{o.y:g}" '
                'fill="none" stroke="#2f7d4f" stroke-width="0.5" stroke-dasharray="3 2"/>'
            )
        for p in sheet.placed:
            if p.round:
                out.append(
                    f'<circle class="kerf" cx="{p.x:g}" cy="{p.y:g}" r="{p.w / 2 + p.tool:g}" '
                    'fill="#c9b38a"/>'
                    f'<circle class="piece" cx="{p.x:g}" cy="{p.y:g}" r="{p.w / 2:g}" '
                    'fill="#fffaf0" stroke="#3a3a3a" stroke-width="0.3"/>'
                )
            else:
                out.append(
                    f'<rect class="kerf" x="{p.x - p.w / 2 - p.tool:g}" y="{p.y - p.h / 2 - p.tool:g}" '
                    f'width="{p.w + 2 * p.tool:g}" height="{p.h + 2 * p.tool:g}" fill="#c9b38a"/>'
                    f'<rect class="piece" x="{p.x - p.w / 2:g}" y="{p.y - p.h / 2:g}" '
                    f'width="{p.w:g}" height="{p.h:g}" fill="#fffaf0" stroke="#3a3a3a" '
                    'stroke-width="0.3"/>'
                )
        out.append("</g>")
        for p in sheet.placed:
            # The first word of a piece's name: an ornament's emoji.
            mark = p.name.split()[0]
            size = max(3.0, min(p.w, p.h) * 0.5)
            out.append(
                f'<text x="{EDGE + p.x:g}" y="{top + sheet.y - p.y + size * 0.35:g}" '
                f'font-size="{size:g}" text-anchor="middle">{escape(mark)}</text>'
            )
        top += sheet.y + BETWEEN
    out.append("</svg>")
    return "\n".join(out) + "\n"
