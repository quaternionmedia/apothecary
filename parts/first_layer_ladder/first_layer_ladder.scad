// A first-layer ladder: strips one first layer thick, side by side. Printed with the bed
// probed first, each strip after the first is laid lower than the one before it
// (apothecary/slicer/first_layer_ladder.py lowers the nozzle strip by strip in the
// sliced file), so one print shows the first layer at every step. The strip whose
// lines are pressed flat into one sheet names the printer's first-layer offset, kept in
// its Print window (apothecary/slicer/first_layer_offset.py).
//
// The first strip's front-left corner, on the bed, is the origin. The strips run along
// Y and stand in a row along X: the first is the leftmost.

/* [Ladder] */
steps = 4;          // [2:1:8] how many strips: the first as the probe puts the nozzle
strip_width = 16;   // [8:1:40] a strip across X, mm
strip_length = 40;  // [20:1:120] a strip along Y, mm
gap = 6;            // [4:1:20] between two strips, mm
height = 0.2;       // [0.04:0.01:0.8] one first layer: the printer's, with the nozzle that prints it

for (i = [0 : steps - 1])
    translate([i * (strip_width + gap), 0, 0])
        cube([strip_width, strip_length, height]);
