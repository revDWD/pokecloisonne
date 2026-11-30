// transfer_coupon.scad -- EXPERIMENT (Rev 2). The one-evening glue-transfer experiment of
// transfer_review.md section 6.2. Print TWO, same material / layer height / slicer settings as
// the wire-set jig.
//
// WHAT IT IS: a plate 69.5 x 94.9 x 2.4 mm (63.5 x 88.9 card) with NO pocket walls and an L DATUM FENCE on two sides
// (same three pads, relieved corner and wall height as the jig's free walls, 2.25 mm), built
// mirrored like the jig: seen from above the fence is on the RIGHT and BOTTOM, arrow at the
// bottom-right corner. A whole scrap blank lies FACE DOWN on the wire, 1.0 mm proud of the fence,
// so the stack can be turned over onto the blank / press block. Glue only ONE END of the blank
// per press: one blank face gives two presses. Wire in the unglued field stays in as the support
// plane and is not scored.
//
//  FIELD A (card y 6..40, the end nearest the datum corner; "A" on the fence, 1 notch in the
//           free long edge): FLAT floor. Grooves from the shared groove_cut module.
//  FIELD B (card y 48..82; "B" on the fence, 2 notches): identical grooves, floor RELIEVED by
//           floor_relief_d outside curbs of curb_w, built exactly like the jig's relief. The
//           relief covers the whole glued end (card y >= relief_y0) and runs out to the free edge.
//
//  Each field holds the SAME 9 pieces, ~235 mm of wire (cut lengths are echoed):
//    1    closed rectangle 30 x 20 mm, sharp corners (100 mm) -- form it on the MINI MANDREL
//         printed beside the coupon (block 29.72 x 19.72 x 3 on a 1.6 flange)
//    2,3  straight 15 mm, at right angles to each other; no. 2 is the THROUGH wire of a T
//    4    straight 5 mm, the STEM of that T (stops 0.25 mm short of the through wire's centre
//         line, the tracer's butt convention)
//    5    straight 5 mm, on its own
//    6    L 8 + 8 mm, hand bent, PLAIN vertex (sharp inner corner)
//    7    L 8 + 8 mm, hand bent, vertex RELIEVED (round relief, d = kink_relief_d = 1.03)
//    8,9  S curves ~25 mm: two 120-degree arcs of 6 mm centre-line radius, hand bent to the groove
//  Land between any two grooves >= 1.1 mm, except at the T junction, which touches by design.
//  (Choice where the review and the brief differ: the review lists no T, the brief asks for one;
//   making one 15 mm + one 5 mm straight into a T keeps the review's 9 pieces and lengths.)
//
// BAND NOTCHES in both long edges at the jig's positions, so the press block + two rubber bands
// hold the stack for the "inverted" runs (factor C).
// PRINT: flat, grooves up, no supports. Two bodies in the STL when with_mandrel = true.
include <config.scad>

fence_t       = 5.0;                                // fence thickness (as the jig's walls)
plate_margin  = 0.6;                                // plate beyond the card on the two free sides
gauge_h       = wire_proud + blank_t - proud_grip;  // fence height = jig free-wall height (2.25)
field_x0      = 3;                                  // card x of both fields' local origin
field_y0      = [6, 48];                            // card y of field A / field B local origin
field_size    = [57, 34];
relief_y0     = 45;                                 // field B floor relief starts at this card y
loop_wh       = [30, 20];                           // the closed rectangle
s_r           = 6;                                  // S-curve arc radius ...
s_sweep       = 120;                                // ... and sweep per arc (2 x 12.57 = 25.1 mm)
s_steps       = 8;                                  // segments per arc (15 degrees each)
butt_gap      = 0.25;                               // T stem stops this short of the through centre line
with_mandrel  = true;
field_labels  = true;                               // debossed A / B on the fence top
// mini mandrel (same construction as frame_mandrels.scad)
m_block_h = 3; m_flange_t = 1.6; m_flange_ext = 4; m_notch_w = 6; m_notch_d = 2.5; m_min_r = 0.2;

check_datum();
assert(base_t - max(groove_d, floor_relief_d) >= 1.2 - 1e-6, "floor under the cuts must be >= 1.2 mm: raise base_t");

// ---------------- the test shapes, field-local coordinates ----------------
function arc_pts(c, r, a0, a1, n) = [for (i = [0 : n]) c + r * [cos(a0 + (a1 - a0) * i / n), sin(a0 + (a1 - a0) * i / n)]];
// S curve from p0, generally along +X: first arc bulges up, second down; ends 2*sqrt(3)*r further on
function s_curve(p0) =
    let(h = (180 - s_sweep) / 2,                    // 30: start heading is 90 - h above +X
        c1 = p0 + s_r * [cos(-h), sin(-h)],
        p1 = c1 + s_r * [cos(h), sin(h)],
        c2 = p1 + s_r * [cos(h), sin(h)])
    concat(arc_pts(c1, s_r, 180 - h, h, s_steps),
           [for (i = [1 : s_steps]) arc_pts(c2, s_r, 180 + h, 360 - h, s_steps)[i]]);

loop_xy   = [2, 12];
L_plain   = [[6, 28], [6, 20], [14, 20]];
L_relief  = [[18, 28], [18, 20], [26, 20]];
t_through = [[36, 30], [51, 30]];
t_stem    = [[43.5, 30 - butt_gap], [43.5, 30 - butt_gap - 5]];
st15      = [[55, 17], [55, 32]];
st5       = [[38, 17], [43, 17]];
s1        = s_curve([2, 5]);
s2        = s_curve([27, 5]);
open_wires = [L_plain, L_relief, t_through, t_stem, st15, st5, s1, s2];

function plen(p, i = 0) = i >= len(p) - 1 ? 0 : norm(p[i + 1] - p[i]) + plen(p, i + 1);

module field_grooves_2d() {
    frame_rect_stroke_2d([loop_xy[0], loop_xy[1], loop_wh[0], loop_wh[1], 0], slot_w);
    for (w = open_wires) stroke_polyline_2d(w, slot_w);
    translate(L_relief[1]) circle(d = kink_relief_d, $fn = kink_fn);     // the one relieved vertex
}
module field(i) { translate([field_x0, field_y0[i]]) children(); }

// ---------------- plate + fence, FRONT-VIEW card coordinates (mirrored as a whole) ----------------
module plate_2d() {
    translate([-pad_proj - fence_t, -pad_proj - fence_t])
        rounded_rect_2d(card_w + pad_proj + fence_t + plate_margin, card_h + pad_proj + fence_t + plate_margin, card_r);
}
// the datum pocket outline with the two FREE sides opened right out past the plate (this coupon has
// no free walls; Rev 2.1: the pocket's free walls are only 0.5 / 0.1 mm from the blank, which is
// inside the plate edge and would otherwise leave a thin rim there)
module open_pocket_2d() {
    datum_pocket_2d();
    translate([card_w/2, -pad_proj]) square([card_w, card_h + 10]);
    translate([-pad_proj, card_h/2]) square([card_w + 10, card_h]);
}
module bands_2d() { band_notches_2d(-pad_proj - fence_t, card_w + plate_margin, false); }
module fence_2d() {
    difference() {
        plate_2d();
        open_pocket_2d();       // relieved datum walls, the three pads, corner dog-bone; reaches
                                // past the plate on the free sides, so those stay open
        bands_2d();
    }
}
// field B relief: the glued end of the blank, minus the curbs, opened so there are no slivers
module relief_2d() {
    offset(delta = relief_open) offset(delta = -relief_open) difference() {
        intersection() {
            open_pocket_2d();
            translate([-pad_proj - 1, relief_y0]) square([card_w + pad_proj + plate_margin + 2, card_h + plate_margin + 2 - relief_y0]);
        }
        offset(delta = curb_w) field(1) field_grooves_2d();
    }
}
module label_2d(t, y) {     // on the long fence top; mirrored so it reads right after mirror_card()
    translate([-pad_proj - fence_t/2 - 0.2, y]) mirror([1, 0]) rotate(90)
        text(t, size = 2.4, halign = "center", valign = "center");
}

module coupon() {
    mirror_card() {
        difference() {
            chamfered_slab(base_t, bed_chamfer, 0) plate_2d();
            for (i = [0, 1]) groove_cut(base_t) field(i) field_grooves_2d();
            translate([0, 0, base_t - floor_relief_d]) linear_extrude(floor_relief_d + eps) relief_2d();
            translate([0, 0, -1]) linear_extrude(base_t + 2) {
                bands_2d();
                // field marks in the free long edge: 1 notch = A (flat), 2 notches = B (relieved)
                for (i = [0, 1]) translate([card_w + plate_margin, field_y0[i] + 9]) rotate(90) notch_row_2d(i + 1, 2.4, 1.6);
            }
        }
        difference() {
            translate([0, 0, base_t - eps]) linear_extrude(gauge_h + eps) fence_2d();
            lead_in_cut(base_t + gauge_h, lead_in) open_pocket_2d();
            translate([0, 0, base_t + gauge_h - engrave_d]) linear_extrude(engrave_d + 1) {
                datum_mark_2d();
                if (field_labels) { label_2d("A", field_y0[0] + 17); label_2d("B", field_y0[1] + 17); }
            }
        }
    }
}

// ---------------- mini mandrel for the closed rectangle ----------------
module mini_mandrel() {
    w = loop_wh[0] - wire_t; h = loop_wh[1] - wire_t;     // centre line offset inward by wire_t/2
    difference() {
        union() {
            translate([-m_flange_ext, -m_flange_ext, 0])
                chamfered_slab(m_flange_t, bed_chamfer, 0) rounded_rect_2d(w + 2*m_flange_ext, h + 2*m_flange_ext, m_min_r + m_flange_ext);
            translate([0, 0, m_flange_t - eps]) linear_extrude(m_block_h + eps) rounded_rect_2d(w, h, m_min_r);
        }
        // joint notch through block and flange, middle of one long side: cut both wire ends here
        translate([w/2 - m_notch_w/2, -m_flange_ext - 1, -1]) cube([m_notch_w, m_flange_ext + 1 + m_notch_d, m_flange_t + m_block_h + 2]);
    }
}

coupon();
if (with_mandrel)
    translate([card_w + pad_proj + fence_t + 5 + m_flange_ext, -pad_proj - fence_t + m_flange_ext, 0]) mini_mandrel();

echo(str("transfer_coupon: plate ", card_w + pad_proj + fence_t + plate_margin, " x ", card_h + pad_proj + fence_t + plate_margin,
         " x ", base_t, "  fence +", gauge_h, "  groove ", slot_w, " x ", groove_d, "  field B relief ", floor_relief_d,
         " outside ", curb_w, " curbs  relieved vertex d", kink_relief_d));
echo(str("transfer_coupon cut lengths per field (mm): loop ", 2*(loop_wh[0] + loop_wh[1]),
         "  straights 15, 15, 5, 5  L ", plen(L_plain), " x2  S ", round(plen(s1)*10)/10, " x2  total ",
         round((2*(loop_wh[0] + loop_wh[1]) + 40 + 2*plen(L_plain) + 2*plen(s1))*10)/10));
