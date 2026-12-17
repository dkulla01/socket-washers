// TrackTwist washer, split into two parts so each can print in its own filament.
// Based on washerGenerator.py from the Printables model 680228; dimensions in mm.
//
// Local frame: x along the washer's width, y across the track, z up.
//   plate:  x 0..width, y 0..36.95, z 2..4
//   rails:  y -2..0 and 36.95..38.95, z 0..4 (they stand on the bed)
//   hole:   centred at (width/2, 18.475)
//   text:   z 4..4.4, on top of the plate (a separate part)
//   feet:   break-away supports under the plate, z 0..1.8 (a separate part)
//
// The plate's bottom three layers are stepped around the hole (the "hole
// trick") so every bridge lands on something solid, never on the hole's edge:
//   z 2.0-2.2: everything but the hole column (|x - cx| < r), bridged rail to
//              rail and propped up midway by the feet
//   z 2.2-2.4: everything but the square around the hole, bridged along x
//              across the column
//   z 2.4-4:   the plate minus the round hole

// Round-Anything (MIT; see vendor/round-anything/): polyRoundExtrude builds an
// extrusion with rounded top and bottom edges as a single polyhedron.
use <vendor/round-anything/polyround.scad>

PLATE_DEPTH = 36.95;
RAIL = 2;        // rail width
PLATE_THICKNESS = 2;  // the plate sits on top of the rails
TOP = 4;         // z of the top surface
SKIRT_W = 5;     // built-in brim, inboard of each rail
SKIRT_H = 0.2;   // one layer
SKIRT_END = 2;   // skirt stops this far from each end, as a deburring start point
SKIRT_OVERLAP = 1;  // skirt reaches this far under the rail so it fuses past the rounded edge

// Edge rounding, mm. The top keeps the original's r = 1. The original rounded
// the rail bottoms with r = 1 too; r = 0.5 leaves each rail standing on about
// 1 mm of its 2 mm width at z = 0, widening to about 1.8 mm by z = 0.2.
TOP_R = 1;
RAIL_R = 0.5;
// Segments per rounded edge. 15 matches the step count of the original's top
// rounding; 8 gives the smaller rail radius about the same segment length.
TOP_FN = 15;
RAIL_FN = 8;
// The rails reach this far up into the plate so the union fuses them. It must
// stay below the plate's rounded band (z TOP - TOP_R and up), or the rails'
// square tops would poke through the rounded top edge.
RAIL_FUSE = 0.5;

// Stepped underside and break-away feet. Values were tuned by a test print
// (out/spike/feet-underside-spike-2.3mf, 2026-12-16) in which these feet
// snapped off cleanly and the hole's underside came out acceptably.
LAYER = 0.2;     // print layer height, mm: each step of the hole trick is one layer
// The cuts are this much wider than the hole, mm, so their faces aren't
// tangent to the hole's cylinder (tangent faces gave a non-manifold mesh).
CUT_EPS = 0.01;
// Air gap between the feet and the plate, mm: one layer, the same gap that let
// the old support bars break off cleanly.
SUPPORT_GAP = 0.2;
// Half the feet's size across the track (y), mm: 13.2 deep, as printed in the
// test. They prop the middle of the 37 mm rail-to-rail bridges of layer 1.
FOOT_HALF_DEPTH = 6.6;
// How far the feet stop short of the hole column, mm (the old bars' xy clearance).
FOOT_HOLE_CLEARANCE = 0.4;

// rectangle footprint in Round-Anything's [x, y, corner radius] form; the
// corners stay square (radius 0): only the top and bottom edges are rounded
function rect_points(x0, y0, x1, y1) = [[x0, y0, 0], [x1, y0, 0], [x1, y1, 0], [x0, y1, 0]];

module washer_body(width, hole) {
    difference() {
        washer_body_unstepped(width, hole);
        stepped_cuts(width, hole);
    }
}

// The hole trick's cuts in the plate's bottom: the hole column for one layer and
// the square around the hole for two. They stay between the rails (y 0 to
// PLATE_DEPTH) and start a little below the plate so no skin is left at z = 2.
module stepped_cuts(width, hole) {
    cx = width / 2;
    cy = PLATE_DEPTH / 2;
    h = hole / 2 + CUT_EPS;
    below = 0.1;
    translate([cx - h, 0, PLATE_THICKNESS - below])
        cube([2 * h, PLATE_DEPTH, LAYER + below]);
    translate([cx - h, cy - h, PLATE_THICKNESS - below])
        cube([2 * h, 2 * h, 2 * LAYER + below]);
}

// Two break-away feet, one each side of the hole column along x, from the
// washer's ends to FOOT_HOLE_CLEARANCE short of the column, SUPPORT_GAP below
// the plate.
module washer_feet(width, hole) {
    cx = width / 2;
    cy = PLATE_DEPTH / 2;
    length = cx - hole / 2 - FOOT_HOLE_CLEARANCE;
    for (x0 = [0, width - length])
        translate([x0, cy - FOOT_HALF_DEPTH, 0])
            cube([length, 2 * FOOT_HALF_DEPTH, PLATE_THICKNESS - SUPPORT_GAP]);
}

module washer_body_unstepped(width, hole) {
    difference() {
        union() {
            // the plate spans the rails' footprint too, so its rounded top
            // edges run along the outside of the rails and across both ends
            translate([0, 0, PLATE_THICKNESS])
                polyRoundExtrude(rect_points(0, -RAIL, width, PLATE_DEPTH + RAIL),
                                 PLATE_THICKNESS, r1 = TOP_R, r2 = 0, fn = TOP_FN);
            // each rail is rounded on all four bottom edges
            for (y0 = [-RAIL, PLATE_DEPTH])
                polyRoundExtrude(rect_points(0, y0, width, y0 + RAIL),
                                 PLATE_THICKNESS + RAIL_FUSE, r1 = 0, r2 = RAIL_R, fn = RAIL_FN);
        }
        // The hole is cut after the plate is built, as in the original, so its
        // walls stay straight. $fn = 96 makes it a smooth circle (the
        // original's default ~17 facets made it a polygon).
        translate([width / 2, PLATE_DEPTH / 2, TOP / 2])
            cylinder(d = hole, h = TOP + 2, center = true, $fn = 96);
    }
    // skirts: flat one-layer strips, added after the rounded body so they stay square
    translate([SKIRT_END, -SKIRT_OVERLAP, 0])
        cube([width - 2 * SKIRT_END, SKIRT_W + SKIRT_OVERLAP, SKIRT_H]);
    translate([SKIRT_END, PLATE_DEPTH - SKIRT_W, 0])
        cube([width - 2 * SKIRT_END, SKIRT_W + SKIRT_OVERLAP, SKIRT_H]);
}

// The label text, twice: text 1 near the y = 0 rail, text 2 rotated 180
// degrees near the other rail, so the washer reads from either side.
module washer_text(label_text, font, size, x1, y1, x2, y2, text_height) {
    translate([0, 0, TOP])
    linear_extrude(text_height) {
        translate([x1, y1])
            text(label_text, size = size, font = font, halign = "center", valign = "center");
        translate([x2, y2]) rotate(180)
            text(label_text, size = size, font = font, halign = "center", valign = "center");
    }
}

// Command-line entry point: openscad.py renders one part by setting these with
// -D, e.g. openscad -D 'part="body"' -D width=32.4 -D hole=11.2 -o body.stl washer.scad
// The defaults render a plain 3/8" washer body. `use <washer.scad>` skips all of this.
part = "body";       // "body", "text" or "feet"
width = 23.88;       // washer width
hole = 11.2;         // centre hole diameter
label_text = "10";   // text printed on the washer
font = "";           // OpenSCAD font name, e.g. "Arial Rounded MT Bold:style=Regular"
text_size = 6;       // OpenSCAD text size
x1 = 0; y1 = 0;      // centre of text 1
x2 = 0; y2 = 0;      // centre of text 2 (rotated 180 degrees)
text_height = 0.4;   // how far the text is raised

if (part == "body") washer_body(width, hole);
else if (part == "text") washer_text(label_text, font, text_size, x1, y1, x2, y2, text_height);
else if (part == "feet") washer_feet(width, hole);
else assert(false, str("part must be \"body\", \"text\" or \"feet\", not ", part));
