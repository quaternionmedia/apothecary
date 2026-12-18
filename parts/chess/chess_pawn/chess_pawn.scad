// The pawn of scad-chess, at numbers set here. The shape is the source's own module:
// parts/chess/scad-chess/chess_pawn.scad (CC BY 4.0, its README names its makers).
use <../scad-chess/chess_pawn.scad>

/* [Size] */
// Scale of the piece: 1 is the source's size, for a 32 mm square
scale = 1; // [0.5:0.05:4]
// Sides of the body: 4 square, 6 hexagonal, 64 round
segments = 64; // [3:1:128]

/* [Turned on the rotary] */
// The numbers below draw nothing: they are the bar and the cut (docs/cam.md).
// The round bar it is turned from, across
bar = 22; // [2:0.5:67]
// The end mill it is turned with, across
tool = 1; // [0.5:0.5:6]
// The end of the piece that faces the tailstock
toward_tailstock = "base"; // [base, head]
// The neck left to hold the piece to the bar, across
neck = 4; // [1:0.5:20]
// The neck, long
neck_length = 3; // [1:0.5:20]
// The bar left in the chuck past the neck
grip = 20; // [10:1:100]

pawn(scale, segments);
