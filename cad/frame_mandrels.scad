// frame_mandrels.scad -- one forming block per frame_rect. Wrap the wire around the block
// (wire standing on edge on the flange); the two ends meet at the notch in the middle of one
// long side, where flush cutters can reach in and cut both overlapping ends at once (butt joint).
// Rev 2.1: block = loop CENTRE LINE inset by wire_t/2 per side (the wire's inner face lies on the
// block). The perimeter loop's block is therefore the card outline inset by wire_t
// (62.94 x 88.34, r 2.895) and the finished loop measures the card size outside (2.500 x 3.500 in).
// The expected OUTSIDE size of every loop is echoed in mm and inches: check with calipers.
// The flange is under the wire only; the loop slides off the top of the block (block_h above the
// flange, nothing above it).
// Prints flat, flange down, no supports.
include <config.scad>
include <pattern_data.scad>

mandrel_select  = -1;    // -1 = all mandrels side by side on one plate, else index into frame_rects
block_h         = wire_h + 2;   // block height above the flange
flange_t        = 1.6;
flange_ext      = 4;     // flange extends this far beyond the block
notch_w         = 6;     // joint notch width along the side
notch_d         = 2.5;   // joint notch depth into the block
hollow_wall     = 6;     // blocks are hollowed to a ring of this wall (0 = solid)
plate_gap       = 5;     // gap between mandrels on the plate
min_block_r     = 0.2;   // smallest block corner radius (sharp frame corners)
// corner_overbend (degrees, default 0): hard-temper wire springs back a few degrees after a
// 90-degree bend. A value > 0 hollows each side of the block into a shallow V so every corner is
// (90 - 2*corner_overbend) degrees; press the wire into the V with a fingernail/burnisher at each
// side's middle to over-bend, and it relaxes to ~90. Soft (annealed) copper/brass wire: leave 0.
// Note: with overbend > 0 the corner radius is applied by rounding the over-bent outline.
corner_overbend = 0;

check_pattern();
frs = frames_eff(frame_rects);     // perimeter loop moved in by outer_frame_edge_inset, if set

function blk(fr) = [fr[0] + wire_t/2, fr[1] + wire_t/2, fr[2] - wire_t, fr[3] - wire_t,
                    max(fr[4] - wire_t/2, min_block_r)];   // centre-line offset INWARD by wire_t/2

// block outline, lower-left at origin
module block_2d(w, h, r) {
    if (corner_overbend <= 0) rounded_rect_2d(w, h, r);
    else {
        dx = tan(corner_overbend) * h/2;  dy = tan(corner_overbend) * w/2;
        offset(r = r, $fn = arc_fn) offset(delta = -r)
            polygon([[0,0], [w/2,dy], [w,0], [w-dx,h/2], [w,h], [w/2,h-dy], [0,h], [dx,h/2]]);
    }
}

module mandrel(fr) {
    b = blk(fr); w = b[2]; h = b[3]; r = b[4];
    hollow = hollow_wall > 0 && w > 2*hollow_wall + 10 && h > 2*hollow_wall + 10;
    long_is_y = h >= w;
    difference() {
        union() {
            translate([-flange_ext, -flange_ext, 0])
                chamfered_slab(flange_t, bed_chamfer, 0) rounded_rect_2d(w + 2*flange_ext, h + 2*flange_ext, r + flange_ext);
            translate([0, 0, flange_t - eps]) linear_extrude(block_h + eps) block_2d(w, h, r);
        }
        // joint notch: through block AND flange, open to the outside, middle of one long side
        translate([0, 0, -1]) linear_extrude(flange_t + block_h + 2)
            if (long_is_y) translate([-flange_ext - 1, h/2 - notch_w/2]) square([flange_ext + 1 + notch_d, notch_w]);
            else           translate([w/2 - notch_w/2, -flange_ext - 1]) square([notch_w, flange_ext + 1 + notch_d]);
        // lightening / finger hole
        if (hollow) translate([hollow_wall, hollow_wall, -1]) linear_extrude(flange_t + block_h + 2)
            rounded_rect_2d(w - 2*hollow_wall, h - 2*hollow_wall, 2);
    }
}

// x position of mandrel i on the plate
function plate_x(i) = i <= 0 ? flange_ext
    : plate_x(i - 1) + blk(frs[i - 1])[2] + 2*flange_ext + plate_gap;

module id_notches(i, fr) {   // index marks: i+1 V notches on the bottom flange edge
    b = blk(fr);
    translate([b[2]/4, -flange_ext, -1]) linear_extrude(flange_t + 2) notch_row_2d(i + 1, 2.4, 1.6);   // off-centre: clear of the joint notch
}

if (mandrel_select >= 0) {
    difference() { mandrel(frs[mandrel_select]); id_notches(mandrel_select, frs[mandrel_select]); }
} else {
    for (i = [0 : len(frs) - 1]) translate([plate_x(i), flange_ext, 0])
        difference() { mandrel(frs[i]); id_notches(i, frs[i]); }
    n = len(frs);
    plate_w = plate_x(n - 1) + blk(frs[n - 1])[2] + flange_ext;
    plate_h = max([for (fr = frs) blk(fr)[3]]) + 2*flange_ext;
    echo(str("frame_mandrels plate ", plate_w, " x ", plate_h, " (bed ", bed_w, " x ", bed_h, ")"));
    assert(plate_w <= bed_w && plate_h <= bed_h,
           "the mandrels do not fit the bed side by side: export them one at a time with mandrel_select = 0, 1, 2");
}
function r3(v) = round(v * 1000) / 1000;
function f3(v) = let(n = round(v * 1000), i = floor(n / 1000), f = n - i * 1000) str(i, ".", f < 10 ? "00" : f < 100 ? "0" : "", f);
for (i = [0 : len(frs) - 1]) { b = blk(frs[i]); o = loop_outside(frs[i]);
    echo(str("mandrel ", i, is_perimeter(frame_rects[i]) ? " (PERIMETER loop)" : "", ": block ", b[2], " x ", b[3], " r", b[4], " h", block_h,
             "  | finished loop OUTSIDE ", r3(o[0]), " x ", r3(o[1]), " mm = ", f3(o[0] / 25.4), " x ", f3(o[1] / 25.4),
             " in  | wire length ", round(2*(frs[i][2] + frs[i][3]) - (8 - 2*PI) * frs[i][4]), " mm"));
}
