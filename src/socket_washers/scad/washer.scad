// TrackTwist washer, split into two parts so each can print in its own filament.
// Based on washerGenerator.py from the Printables model 680228; dimensions in mm.
//
// Local frame: x along the washer's width, y across the track, z up.
//   plate:  x 0..width, y 0..36.95, z 2..4
//   rails:  y -2..0 and 36.95..38.95, z 0..4 (they stand on the bed)
//   hole:   centred at (width/2, 18.475)
//   text:   z 4..4.4, on top of the plate (a separate part)

use <fillets3d.scad>

PLATE_DEPTH = 36.95;
RAIL = 2;        // rail width
PLATE = 2;       // plate thickness; the plate sits on top of the rails
TOP = 4;         // z of the top surface
SKIRT_W = 5;     // built-in brim, inboard of each rail
SKIRT_H = 0.2;   // one layer
SKIRT_END = 2;   // skirt stops this far from each end, as a deburring start point
SKIRT_OVERLAP = 1;  // skirt reaches this far under the rail so it fuses past the rounded edge

module washer_body(width, hole) {
    difference() {
        // Top edges keep the original r = 1 rounding. Rail bottoms get only
        // r = 0.5 so they still stand on most of their 2 mm width.
        // s = number of steps in each rounded edge: 15 matches the original's
        // top rounding; 8 gives the smaller bottom radius the same step size
        bottomFillet(b = 0, r = 0.5, s = 8)
        topFillet(t = TOP, r = 1, s = 15)
        translate([0, 0, PLATE])
        union() {
            cube([width, PLATE_DEPTH, PLATE]);
            translate([0, PLATE_DEPTH, -PLATE]) cube([width, RAIL, 2 * PLATE]);
            translate([0, -RAIL, -PLATE]) cube([width, RAIL, 2 * PLATE]);
        }
        // the hole is cut after rounding, as in the original; $fn = 96 makes it
        // a smooth circle (the original's default ~17 facets made it a polygon)
        translate([width / 2, PLATE_DEPTH / 2, TOP / 2])
            cylinder(d = hole, h = TOP + 2, center = true, $fn = 96);
    }
    // skirts, added after rounding so the fillet doesn't eat them
    translate([SKIRT_END, -SKIRT_OVERLAP, 0])
        cube([width - 2 * SKIRT_END, SKIRT_W + SKIRT_OVERLAP, SKIRT_H]);
    translate([SKIRT_END, PLATE_DEPTH - SKIRT_W, 0])
        cube([width - 2 * SKIRT_END, SKIRT_W + SKIRT_OVERLAP, SKIRT_H]);
}

// Two labels: label 1 near the y = 0 rail, label 2 rotated 180 degrees near the
// other rail, so the washer reads from either side.
module washer_text(label, font, size, x1, y1, x2, y2, text_height) {
    translate([0, 0, TOP])
    linear_extrude(text_height) {
        translate([x1, y1])
            text(label, size = size, font = font, halign = "center", valign = "center");
        translate([x2, y2]) rotate(180)
            text(label, size = size, font = font, halign = "center", valign = "center");
    }
}
