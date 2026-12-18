// The knight of scad-chess, at numbers set here. The shape is the source's own module:
// parts/chess/scad-chess/chess_knight.scad (CC BY 4.0, its README names its makers).
use <../scad-chess/chess_knight.scad>

/* [Size] */
// Scale of the piece: 1 is the source's size, for a 32 mm square
scale = 1; // [0.5:0.05:4]
// Sides of the body: 4 square, 6 hexagonal, 64 round
segments = 64; // [3:1:128]

/* [Knight] */
// The horse's width against its base, for a body of few sides
dfix = 1; // [0.8:0.01:1.2]

knight(scale, segments, dfix=dfix);
