// TrackTwist washer, split into two parts so each can print in its own filament.
// Based on washerGenerator.py from the Printables model 680228; dimensions in mm.
//
// Local frame: x along the washer's width, y across the track, z up.
//   plate:  x 0..width, y 0..36.95, z 2..4
//   rails:  y -2..0 and 36.95..38.95, z 0..4 (they stand on the bed)
//   hole:   centred at (width/2, 18.475)
//   text:   z 4..4.4, on top of the plate (a separate part)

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

// rectangle footprint in Round-Anything's [x, y, corner radius] form; the
// corners stay square (radius 0): only the top and bottom edges are rounded
function rect_points(x0, y0, x1, y1) = [[x0, y0, 0], [x1, y0, 0], [x1, y1, 0], [x0, y1, 0]];

module washer_body(width, hole) {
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
part = "body";       // "body" or "text"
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
else assert(false, str("part must be \"body\" or \"text\", not ", part));
