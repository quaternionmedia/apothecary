// The rotary coupon: a round bar with flats cut round it on the router's rotary, and a
// hole in each flat. It is the first piece cut on the rotary, and is measured across
// its flats with calipers: what that reads says whether the rotary turns as far as it
// is told and whether its zero is on its axis (docs/cnc.md, The rotary axis).
//
// The bar lies along X, as it lies in the rotary: X 0 is its tailstock end, and its
// axis is the line Y 0, Z 0. The cuts are the wrapper's (apothecary/projects/parts/
// rotary_coupon.py); this file draws what they leave.

diameter = 30;      // [10:1:60] The round stock, across (mm)
length = 80;        // [30:1:200] The stock, long (mm)
faces = 4;          // [2:1:12] How many flats round it
across = 22;        // [5:0.5:58] Across two opposite flats (mm): each flat half this from the axis
flat_x = 10;        // [0:1:100] Where the flats begin, from the tailstock end (mm)
flat_length = 50;   // [10:1:180] The flats, long (mm)
hole = 6;           // [0:0.5:10] A hole in each flat, across; 0 for none (mm)
hole_depth = 1.5;   // [0.5:0.5:5] The holes, deep (mm)

/* [Hidden] */
$fn = 72;

module rotary_coupon() {
    color("burlywood") difference() {
        rotate([0, 90, 0]) cylinder(d = diameter, h = length);
        for (k = [0 : faces - 1]) rotate([-360 * k / faces, 0, 0]) {
            // the flat: everything past across/2 from the axis, between flat_x and its end
            translate([flat_x, -diameter, across / 2]) cube([flat_length, 2 * diameter, diameter]);
            if (hole > 0)
                translate([flat_x + flat_length / 2, 0, across / 2 - hole_depth])
                    cylinder(d = hole, h = hole_depth + 1);
        }
    }
}

rotary_coupon();
