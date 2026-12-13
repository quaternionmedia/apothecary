// Badge: a face, a word or an emoji engraved in a plate. A face is drawn after its emoji from
// circles and strokes; its wrapper (apothecary/projects/parts/badge.py) places every
// eye, open mouth and stroke as this file does, as shares of the face's radius, and
// says the cuts that make a face on the router. A word is drawn in a font's outlines,
// and printed. An emoji is one of Noto Emoji's, on a face's round plate: its wrapper
// reads its shapes from the font and hands them over as points (emoji_one_way,
// emoji_other_way, emoji_layers), since text() draws no emoji where a colour emoji font is installed.
// Opened alone, with no points handed over, an emoji's plate is blank.
//
// The plate stands at the origin, its top at z = thickness: a face's centre at
// (diameter / 2, diameter / 2), a word's plate from (0, 0) to (width, height).
//
// Parameters:
//   kind          face, word or emoji
//   face          open, smile, neutral, wink, frown or grin: 😮 🙂 😐 😉 🙁 😀
//   emoji         the emoji, one character: the wrapper draws it
//   text, font    the word, and the font it is drawn in (OpenSCAD's Liberation family)
//   diameter      a face, across (mm)
//   width, height a word's plate (mm)
//   text_size     the word's letters, high (mm)
//   thickness     the plate's (mm)
//   depth         how deep the face or the word is engraved (mm)
//   stroke        a face's strokes, wide: the router cuts them its tool's width (mm)
//   stock_margin  stock beyond a face on each side: the toolpath's, not drawn
//   tool          the router's end mill, across: the toolpath's, not drawn
//   hang_hole     a hole through the plate to hang it by, across; 0 for none (mm)
//   skin          left under a face cut around: the toolpath's, not drawn

kind = "face";
face = "smile";
emoji = "🤖";
text = "HELLO";
font = "Liberation Sans:style=Bold";
diameter = 80;         // [10:1:200]
width = 120;           // [10:1:220]
height = 40;           // [6:1:120]
text_size = 16;        // [2:0.5:80]
thickness = 6;         // [0.6:0.2:40]
depth = 2;             // [0.2:0.2:20]
stroke = 6;            // [0.4:0.2:12]
stock_margin = 10;     // [0:1:50]
tool = 6;              // [0.5:0.5:12]
hang_hole = 0;         // [0:0.5:10]
skin = 0;              // [0:0.1:1]

/* [Hidden] */
$fn = 96;
// An emoji's shapes, about its plate's centre, from the wrapper. A font fills a point
// where more of its lines go one way round it than the other. emoji_one_way and
// emoji_other_way are the closed lines of each way. emoji_layers says the rule without
// counting: for each depth k, the sets of k lines one way that could all lie over a
// point, then the sets of k the other way, each line by its place in its list.
emoji_one_way = [];
emoji_other_way = [];
emoji_layers = [];
// Shares of the face's radius, as the wrapper has them: each eye out and up and its
// diameter; an open mouth down and its diameter; the smile's arc about the centre and the
// frown's below it, each in ARC_SEGMENTS chords; a line's half length and its drop.
EYE_OUT = 0.35; EYE_UP = 0.3; EYE = 0.3;
MOUTH_DOWN = 0.4; MOUTH = 0.5;
ARC = 0.55; ARC_SEGMENTS = 12; FROWN_DOWN = 0.95;
LINE_HALF = 0.3; LINE_DOWN = 0.4;
// What a word keeps clear of its plate's edge, or the share of a low plate's height.
WORD_MARGIN = 3; WORD_MARGIN_SHARE = 6;
word_margin = min(WORD_MARGIN, height / WORD_MARGIN_SHARE);
// A hanging hole: its edge this far in from the plate's at least, or its own radius.
HANG_EDGE = 1;
hang_edge = max(HANG_EDGE, hang_hole / 2);
// Where a word's letters begin along X: past the hanging hole, where there is one.
word_from = hang_hole > 0 ? 2 * hang_edge + hang_hole : 0;

function arc(cy, r, a0, a1) =
    [for (k = [0:ARC_SEGMENTS]) let (a = a0 + (a1 - a0) * k / ARC_SEGMENTS) [r * cos(a), cy + r * sin(a)]];

// A stroke the width of `stroke` along a line's points: what a tool that wide leaves
// when its centre runs along them.
module stroke_along(points) {
    for (i = [0:len(points) - 2])
        hull() {
            translate(points[i]) circle(d = stroke);
            translate(points[i + 1]) circle(d = stroke);
        }
}

module face_marks(r) {
    // The eyes: both, or the left alone where the right winks.
    for (side = face == "wink" ? [-1] : [-1, 1])
        translate([side * EYE_OUT * r, EYE_UP * r]) circle(d = EYE * r);
    if (face == "open") translate([0, -MOUTH_DOWN * r]) circle(d = MOUTH * r);
    if (face == "smile" || face == "wink") stroke_along(arc(0, ARC * r, 215, 325));
    if (face == "grin") let (a = arc(0, ARC * r, 200, 340)) stroke_along(concat(a, [a[0]]));
    if (face == "frown") stroke_along(arc(-FROWN_DOWN * r, ARC * r, 55, 125));
    if (face == "neutral") stroke_along([[-LINE_HALF * r, -LINE_DOWN * r], [LINE_HALF * r, -LINE_DOWN * r]]);
    if (face == "wink") stroke_along([[(EYE_OUT - EYE / 2) * r, EYE_UP * r], [(EYE_OUT + EYE / 2) * r, EYE_UP * r]]);
}

module face_badge() {
    r = diameter / 2;
    translate([r, r, 0])
        difference() {
            cylinder(r = r, h = thickness);
            translate([0, 0, thickness - depth]) linear_extrude(depth + 1) face_marks(r);
            if (hang_hole > 0)
                translate([0, r - hang_edge - hang_hole / 2, -1]) cylinder(d = hang_hole, h = thickness + 2);
        }
}

// Where every line of `set` lies over a point.
module emoji_meet(lines, set, i = 0) {
    if (i == len(set) - 1) polygon(lines[set[i]]);
    else intersection() { polygon(lines[set[i]]); emoji_meet(lines, set, i + 1); }
}

// Where k lines of one way lie over a point, for the layer's sets of k.
module emoji_deep(lines, sets) { for (set = sets) emoji_meet(lines, set); }

// Ink: at any depth, where one way's lines lie that deep and the other way's do not.
module emoji_marks() {
    for (layer = emoji_layers) {
        difference() { emoji_deep(emoji_one_way, layer[0]); emoji_deep(emoji_other_way, layer[1]); }
        difference() { emoji_deep(emoji_other_way, layer[1]); emoji_deep(emoji_one_way, layer[0]); }
    }
}

module emoji_badge() {
    r = diameter / 2;
    translate([r, r, 0])
        difference() {
            cylinder(r = r, h = thickness);
            translate([0, 0, thickness - depth]) linear_extrude(depth + 1) emoji_marks();
            if (hang_hole > 0)
                translate([0, r - hang_edge - hang_hole / 2, -1]) cylinder(d = hang_hole, h = thickness + 2);
        }
}

module plate() {
    c = min(height / 4, 6);
    translate([c, c]) offset(r = c) square([width - 2 * c, height - 2 * c]);
}

module word_badge() {
    difference() {
        linear_extrude(thickness) plate();
        translate([0, 0, thickness - depth])
            linear_extrude(depth + 1)
                intersection() {
                    offset(delta = -word_margin) plate();
                    translate([word_from, 0]) square([width - word_from, height]);
                    translate([(word_from + width) / 2, height / 2])
                        text(text, size = text_size, font = font, halign = "center", valign = "center");
                }
        if (hang_hole > 0)
            translate([hang_edge + hang_hole / 2, height / 2, -1]) cylinder(d = hang_hole, h = thickness + 2);
    }
}

if (kind == "word") word_badge(); else if (kind == "emoji") emoji_badge(); else face_badge();
