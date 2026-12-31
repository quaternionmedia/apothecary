// airfoil_wing -- half a wing, lofted from its root to its tip on a NACA four-digit section.
//
// The section is the published one: a thickness laid off square to a camber line, both
// polynomials in the distance along the chord. It is drawn at `sections` stations up the
// span, each scaled to the chord there, turned nose down by its share of `washout` about
// its quarter chord, and moved by the sweep and the dihedral, and one skin joins them. A
// bore from root to tip takes a bought rod.
//
// It prints standing on its root, the span up; `print = false` (hidden) lays it down as it
// flies. x runs aft along the root's chord, from its quarter chord.
//
// Units: mm and degrees. apothecary/projects/parts/airfoil_wing.py mirrors the stations and
// the bore, and holds its defaults to these literals; -D echo_shapes=true prints what this
// file computed, for checking.

/* [Section] */
camber = 2;           // [0:0.5:9] greatest height of the camber line, in hundredths of the chord: a NACA number's first digit [%]
camber_at = 40;       // [10:5:90] where along the chord the camber is greatest: ten times a NACA number's second digit [%]
thickness = 12;       // [4:0.5:30] greatest thickness, in hundredths of the chord: a NACA number's last two digits [%]
closed = false;       // the trailing edge brought to a point; off, as published, it is about a 400th of the chord thick at 12 %

/* [Planform] */
root_chord = 120;     // [10:1:500] the chord at the root [mm]
tip_chord = 90;       // [10:1:500] the chord at the tip [mm]
span = 160;           // [10:1:600] from the root to the tip: half the wing's [mm]
sweep = 0;            // [-45:1:45] how far the quarter chord's line leans aft [deg]
dihedral = 0;         // [-15:0.5:30] how far the wing rises to its tip [deg]
washout = 2;          // [-10:0.5:10] how far the tip is turned nose down from the root [deg]
hand = "left";        // [left, right] which half it is, seen from behind

/* [Spar] */
spar = 5;             // [0:0.5:30] diameter of the rod the bore takes, 0 for none [mm]
spar_at = 25;         // [10:1:60] where along the chord the bore runs, on the camber line [%]

/* [Drawing] */
sections = 17;        // [2:1:121] stations the skin is drawn through, the root and the tip among them
points = 48;          // [8:4:200] points along each surface
facets = 48;          // [12:12:180] sides of the bore

/* [Hidden] */
// true: standing on its root, as it prints; false: laid down, as it flies.
print = true;
echo_shapes = false;  // -D echo_shapes=true prints the root, the tip and the bore
spar_fit = 0.2;       // how much wider the bore is than the rod [mm]
pivot = 0.25;         // the quarter chord, which the chords, the sweep and the washout stand on

// ---- the section, on a chord of one ------------------------------------------------------
m = camber / 100;
p = camber_at / 100;
t = thickness / 100;
last = closed ? -0.1036 : -0.1015;
function half_thickness(x) =
  5 * t * (0.2969 * sqrt(x) - 0.1260 * x - 0.3516 * pow(x, 2) + 0.2843 * pow(x, 3) + last * pow(x, 4));
function camber_y(x) = x < p ? m / pow(p, 2) * (2 * p * x - x * x)
                             : m / pow(1 - p, 2) * (1 - 2 * p + 2 * p * x - x * x);
function slope(x) = 2 * m / pow(x < p ? p : 1 - p, 2) * (p - x);
function along(i) = (1 - cos(180 * i / points)) / 2;
// side 1 is the upper surface, -1 the lower.
function surface(x, side) = let (a = atan(slope(x)), y = side * half_thickness(x))
  [x - y * sin(a), camber_y(x) + y * cos(a)];
// Anticlockwise: over the top to the leading edge, and back underneath.
section = concat(
  [for (i = [points : -1 : 0]) surface(along(i), 1)],
  [for (i = [1 : closed ? points - 1 : points]) surface(along(i), -1)]);

// ---- the wing, standing on its root --------------------------------------------------------
// A point of the section, at the share s of the way up the span.
function placed(q, s) = let (
    chord = root_chord + (tip_chord - root_chord) * s,
    a = washout * s,
    x = (q[0] - pivot) * chord,
    y = q[1] * chord,
    z = span * s)
  [x * cos(a) - y * sin(a) + z * tan(sweep), x * sin(a) + y * cos(a) + z * tan(dihedral), z];
function ring(s) = [for (q = section) placed(q, s)];

n = len(section);
skin = [for (k = [0 : sections - 1]) each ring(k / (sections - 1))];
faces = concat(
  [[for (i = [0 : n - 1]) i]],
  [[for (i = [n - 1 : -1 : 0]) (sections - 1) * n + i]],
  [for (k = [0 : sections - 2], i = [0 : n - 1], half = [0, 1])
    let (a = k * n + i, b = (k + 1) * n + i, c = (k + 1) * n + (i + 1) % n, d = k * n + (i + 1) % n)
    half == 0 ? [a, b, c] : [a, c, d]]);

// The bore runs straight from the root's camber line to the tip's.
bore_from = placed([spar_at / 100, camber_y(spar_at / 100)], 0);
bore_to = placed([spar_at / 100, camber_y(spar_at / 100)], 1);
module bore() {
  v = bore_to - bore_from;
  length = norm(v);
  past = spar + spar_fit + 1;  // out of both ends, however the bore leans
  translate(bore_from) rotate([0, acos(v[2] / length), atan2(v[1], v[0])]) translate([0, 0, -past])
    // Drawn round its circle, so it is never smaller than its diameter.
    cylinder(h = length + 2 * past, r = (spar + spar_fit) / 2 / cos(180 / facets), $fn = facets);
}
module half_wing() {
  difference() {
    polyhedron(points = skin, faces = faces, convexity = 4);
    if (spar > 0) bore();
  }
}

// The left half as it stands: aft, up and out along x, y and z.
lowest = min([for (q = skin) q[1]]);
module left() {
  if (print) half_wing();
  else translate([0, 0, -lowest]) rotate([90, 0, 0]) half_wing();
}
if (hand == "right") mirror([0, 1, 0]) left();
else left();

if (echo_shapes) {
  echo(root = ring(0), tip = ring(1), bore_from = bore_from, bore_to = bore_to);
}
