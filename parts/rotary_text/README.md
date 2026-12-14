# A word round a bar

A word engraved round a round bar on the router's rotary axis
([parts/anolex_rotary_module](../anolex_rotary_module/README.md)), in single strokes: each
letter the lines one end mill's centre follows (`apothecary/cam/letters.py`, an alphabet
drawn here). The word runs along the bar from `x`, its letters standing round it, centred
on the top. Each stroke is `depth` deep and `stroke` wide, the end mill it is cut with: a
part that names its tool, so it is cut only where that is the one fitted.

It is drawn in Python from the same strokes its toolpath follows (`rotary_text.py`), so
what is drawn is what is cut. `rotary_text.scad` is that drawing at the defaults, rewritten
by `uv run apothecary parts render rotary_text -o parts/rotary_text/rotary_text.scad`.
[docs/cam.md](../../docs/cam.md#on-the-rotary) says how it is cut.
