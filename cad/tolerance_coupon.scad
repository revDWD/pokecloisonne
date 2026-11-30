// tolerance_coupon.scad -- PRINT THIS FIRST. It chooses slot_clear and proves the glue transfer.
// Same material, layer height and slicer settings as the real jig.
//
//  * SIX TEST COLUMNS, left to right, groove width = wire_t + 0.10, 0.20, 0.30, 0.40, 0.50, 0.60
//    (1..6 V notches on the top edge above each column). Every column has, cut with the SAME
//    groove module / depth / glue_relief as the wire-set jig:
//       - a 15 mm straight groove   (straight wire is the hard case: nothing but the groove
//                                    holds it upright)
//       - a 4 mm straight groove    (short pieces)
//       - a T junction              (6 mm through wire + 4 mm stem butting it)
//       - a 5 x 5 mm L bend
//    RULE: slot_clear = the NARROWEST width where a straight 15 mm wire drops in under its own
//    weight, stands without visibly leaning, and transfers cleanly in the glue trial below.
//  * GLUE TRIAL: put wire in one column and scrap wire in the three SUPPORT grooves (two along
//    the top, one at the right; cut at the current slot_w). Lay a real blank on the coupon with a LONG edge on the bottom
//    fence and a short edge against the left fence: it then sits level on wire, exactly
//    wire_proud above the surface, like in the jig. Glue, hinge down, weight, wait, lift.
//  * L-FENCE DATUM GAUGE: the fence copies the jig's datum (pad_proj, relieved corner, free-wall
//    height). The blank must touch both bottom pads and the left pad without rocking.
//  * RIDGES on the left strip (outside the blank footprint): 0.5 / 0.7 / 0.9 wide, narrow to wide,
//    for the transfer stamp's ridge_w.
// No text anywhere. Prints flat, no supports.
include <config.scad>

groove_clear = [0.10, 0.20, 0.30, 0.40, 0.50, 0.60];
ridge_ws     = [0.5, 0.7, 0.9];
strip_w  = 9;                 // ridge strip, outside the blank footprint
fence_t  = 5.0;
gauge_h  = wire_proud + blank_t - proud_grip;   // same height as the jig's free walls
cw = 61; ch = 41;             // plate area right of / above the fence (card coordinates)
col_pitch = 9.6;
col_x0    = 3.0;
gpad_len  = 6;
gpad_bottom = [card_r + 3 + gpad_len/2, 50];    // two pads for the blank's long edge
gpad_left   = [20];                             // one pad for its short edge
// support grooves for the glue trial: two at the far end plus one at the right, so the blank's
// centre of gravity is well inside the supports whichever test column is loaded
supports    = [[[6, 36.5], [22, 36.5]], [[38, 36.5], [54, 36.5]], [[57.5, 22], [57.5, 32]]];

// one test column, local origin at its lower-left
module column_2d(w) {
    stroke_polyline_2d([[0, 8], [0, 3], [5, 3]], w);        // L bend
    stroke_polyline_2d([[0, 11.5], [6, 11.5]], w);          // T: through wire
    stroke_polyline_2d([[3, 11.5], [3, 15.5]], w);          // T: stem
    stroke_polyline_2d([[1, 18.5], [5, 18.5]], w);          // 4 mm straight
    stroke_polyline_2d([[8, 3.5], [8, 18.5]], w);           // 15 mm straight
}

module gpad_2d() { polygon([[-eps, -gpad_len/2 - pad_proj], [pad_proj, -gpad_len/2],
                            [pad_proj, gpad_len/2], [-eps, gpad_len/2 + pad_proj]]); }
module gpads_2d() {
    for (y = gpad_left)   translate([-pad_proj, y]) gpad_2d();
    for (x = gpad_bottom) translate([x, -pad_proj]) rotate(90) gpad_2d();
}

// L fence in card coordinates (datum corner of the blank at the origin)
module fence_2d() {
    difference() {
        translate([-pad_proj - fence_t, -pad_proj - fence_t]) rounded_rect_2d(cw + fence_t, ch + fence_t, 1.5);
        translate([-pad_proj, -pad_proj]) square([cw + 5, ch + 5]);
        translate([-pad_proj + 0.4, -pad_proj + 0.4]) circle(d = relief_d, $fn = 24);
    }
    gpads_2d();
}

module base_2d() {
    translate([-pad_proj - fence_t - strip_w, -pad_proj - fence_t])
        rounded_rect_2d(cw + fence_t + strip_w, ch + fence_t, 1.5);
}

module coupon() {
    top = ch - pad_proj;
    difference() {
        chamfered_slab(base_t, bed_chamfer, 0) base_2d();
        for (i = [0 : 5]) groove_cut(base_t)
            translate([col_x0 + i*col_pitch, 0]) column_2d(wire_t + groove_clear[i]);
        // support grooves for the glue trial, at the configured slot width
        groove_cut(base_t) for (s = supports) stroke_polyline_2d(s, slot_w);
        // column labels: 1..6 notches through the top edge
        translate([0, 0, -1]) linear_extrude(base_t + 2)
            for (i = [0 : 5]) translate([col_x0 + i*col_pitch + 4, top]) rotate(180) notch_row_2d(i + 1, 1.3, 1.0);
    }
    difference() {
        translate([0, 0, base_t - eps]) linear_extrude(gauge_h + eps) fence_2d();
        lead_in_cut(base_t + gauge_h, lead_in) difference() {
            translate([-pad_proj, -pad_proj]) square([cw + 5, ch + 5]);
            gpads_2d();
        }
        translate([0, 0, base_t + gauge_h - engrave_d]) linear_extrude(engrave_d + 1) datum_mark_2d();
    }
    // ridges on the side strip (outside the blank footprint)
    for (i = [0 : 2]) translate([-pad_proj - fence_t - strip_w + 2.2 + i*2.4, 8, base_t - eps])
        linear_extrude(0.8 + eps) stroke_polyline_2d([[0, 0], [0, 22]], ridge_ws[i]);
}

coupon();
echo(str("tolerance_coupon: ", cw + fence_t + strip_w, " x ", ch + fence_t, " x ", base_t + gauge_h,
         "  widths ", [for (c = groove_clear) wire_t + c], "  depth ", groove_d));
