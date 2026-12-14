# First layer ladder

Strips one first layer thick, side by side. Printed with the bed probed first, the
first strip is laid where the probe puts the nozzle and each strip after it 0.05 mm
lower. One print shows the first layer at every step, where a
[first layer square](../first_layer_square/README.md) shows one step a print.

| A strip shows | The nozzle is |
|---|---|
| Lines pressed flat into one smooth sheet | where it should be: this strip's step is the offset to keep |
| Lines round, standing apart, or not holding to the bed | high: look at the strips to its right |
| Lines thin or see-through, ridged, scraped, or no plastic | low: look at the strips to its left |

The strips are counted from the left: the first is *as the probe puts it*, the second
0.05 mm lower, and so on. The offset of the strip that came out right is kept for the
printer in its Print window's *first layer* row, and every slice made for the printer
after is made with it ([docs/slicer.md](../../docs/slicer.md#a-printers-first-layer-offset)).

The part is the strips alone, all at one height. OrcaSlicer slices them as it slices any
part, and `apothecary/slicer/first_layer_ladder.py` then lowers the nozzle strip by
strip in the sliced file, pushing the same plastic at each height, which is what a kept
offset does. No strip is laid under 0.04 mm over where the probe puts the bed, so a
ladder of many steps is refused past that.

The Print window's **Ladder** button, beside the first layer row, slices one for the
printer in front.
