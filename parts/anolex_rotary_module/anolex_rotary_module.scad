// AnoleX 4th Axis Rotary Module, the rotary axis sold for the 4030/4060-Evo Ultra 2,
// as a workshop model.
//
// Built from the figures of the maker's manual for it ("User Manual, CNC 4th Axis
// Rotary Module kit for 4030/4060-Evo Ultra2", its Dimension page, 03; manual.json beside
// this file), not from anyone's mesh: a machined base plate, a motor housing holding a
// 50:1 harmonic reducer with a four-jaw chuck on its output, and a tailstock with a
// centre on an ejector pin, standing in one of five holes along the plate.
//
// The origin is the base plate's left-front bottom corner. The axis it turns about runs
// along X, axis_height over the plate's underside, across the plate's middle; the chuck
// faces -X, toward the tailstock. Mounted on the router it lies across the table, its
// axis along the router's X (the manual's installation picture, page 04), and the
// router turns it as its A axis.
//
// Which figure is the maker's and which is chosen to look right is said at each.

// Customizer parameters
a = 0;                   // [0:1:360] How far the chuck stands turned, in degrees
tailstock_gap = 120;     // [20:1:195] From the chuck's jaws to the tailstock centre's point (mm)
stock_diameter = 0;      // [0:0.5:67] A round stock held between them, across; 0 for none (mm)

/* [Hidden] */
$fn = 48;
eps = 0.5;

// --- the maker's figures (the manual's Dimension page, 03) ---
base = [410, 125];          // the base plate, long and wide
overall = 446;              // with the tailstock's knob past the plate's left end
housing_w = 105;            // the motor housing, wide
housing_h = 100;            // the motor housing's top, over the plate's underside
axis_height = 60;           // the centre line, over the plate's underside
holes = [135, 45, 135];     // the spacing of the bolt holes along the plate's edge
chuck_most = 37;            // the most the chuck's jaws hold, mounted forward
tailstock_step = 20;        // the tailstock's holes, five of them, 20 apart

// --- chosen to look right: the manual gives no figure ---
plate = 10;                 // the base plate's thickness
housing_l = 120;            // the motor housing, long
chuck_d = 80;               // the chuck's body, across
chuck_l = 30;               // the chuck's body, long
jaw = [16, 10, 12];         // a jaw: along the axis, across, how far it stands out
tail = [40, 50];            // the tailstock's block: along X, across
hole_d = 6;

function chuck_face() = base[0] - housing_l - chuck_l;   // where the jaws' faces stand, along X
function axis_y() = base[1] / 2;
function tail_x() = chuck_face() - $gap;        // where the tailstock centre's point stands

// Where the chuck's jaws and the axis stand in the module's frame, for a file that places it.
function rotary_chuck_face() = chuck_face();
function rotary_axis_y() = axis_y();
function rotary_axis_height() = axis_height;

module rotary_base() {
    color("silver") difference() {
        cube([base[0], base[1], plate]);
        // the bolt holes along both long edges, the maker's spacing, centred on the plate
        x0 = (base[0] - (holes[0] + holes[1] + holes[2])) / 2;
        for (x = [x0, x0 + holes[0], x0 + holes[0] + holes[1], x0 + holes[0] + holes[1] + holes[2]])
            for (y = [10, base[1] - 10]) translate([x, y, -1]) cylinder(d = hole_d, h = plate + 2);
    }
}

module rotary_housing() {
    color("black") translate([base[0] - housing_l, (base[1] - housing_w) / 2, plate - eps])
        cube([housing_l, housing_w, housing_h - plate + eps]);
}

module rotary_chuck() {
    // the chuck and its four jaws, turned a degrees about the axis
    translate([chuck_face(), axis_y(), axis_height]) rotate([$turn, 0, 0]) {
        color("gainsboro") translate([chuck_l, 0, 0]) rotate([0, -90, 0]) cylinder(d = chuck_d, h = chuck_l + eps);
        color("dimgray") for (k = [0 : 3]) rotate([k * 90, 0, 0])
            translate([-eps, -jaw[1] / 2, max($stock, 6) / 2]) cube([jaw[0], jaw[1], chuck_d / 2 - max($stock, 6) / 2 + jaw[2]]);
    }
}

module rotary_tailstock() {
    // the block standing in its hole, its ejector pin along the axis, and the centre's
    // point at tail_x(); its knob stands out past the pin's far end
    tx = tail_x();
    color("dimgray") translate([tx - 30 - tail[0], axis_y() - tail[1] / 2, plate - eps])
        cube([tail[0], tail[1], axis_height - plate + 15]);
    color("silver") translate([tx - 30 - tail[0] - 20, axis_y(), axis_height]) rotate([0, 90, 0]) cylinder(d = 12, h = tail[0] + 20 + 30 - 10);
    color("silver") translate([tx - 10, axis_y(), axis_height]) rotate([0, 90, 0]) cylinder(d1 = 12, d2 = 0.5, h = 10);
    color("silver") translate([tx - 30 - tail[0] - 20, axis_y(), axis_height]) rotate([0, -90, 0]) cylinder(d = 30, h = 12);
}

module rotary_stock() {
    if ($stock > 0)
        color("burlywood") translate([tail_x(), axis_y(), axis_height]) rotate([$turn, 0, 0]) rotate([0, 90, 0])
            cylinder(d = $stock, h = $gap + jaw[0] / 2);
}

// Drawn with the chuck turned `turn` degrees, the tailstock `gap` from the jaws and a stock
// `stock` across between them: a file that uses this one passes its own.
module anolex_rotary_module(turn = a, gap = tailstock_gap, stock = stock_diameter) {
    $turn = turn; $gap = gap; $stock = stock;
    rotary_base();
    rotary_housing();
    rotary_chuck();
    rotary_tailstock();
    rotary_stock();
}

anolex_rotary_module();
