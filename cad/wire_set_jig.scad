// wire_set_jig.scad -- THE core fixture (flip transfer); the only required way the artwork
// reaches the blank. The pocket floor carries the MIRRORED pattern as grooves. Bent wire is
// dropped on edge into the grooves and stands proud by wire_proud.
//
// REV 2 PROCESS: glue on the blank (metered film) -> hinge the blank FACE DOWN onto the wire,
// pushed into the DATUM CORNER -> press block on its back -> two rubber bands in the BAND NOTCHES
// -> turn the whole stack over -> tap the jig so every loose wire drops onto the glue -> cure
// with the jig on top -> lift the jig off.
//
// Rev 2 features (transfer_review.md sections 4 and 7):
//  * FLOOR RELIEF (floor_relief): the pocket floor is floor_relief_d lower everywhere except a
//    curb of curb_w each side of every groove, so only narrow curbs sit near the glued face.
//    Groove depth, lean control and wire_proud (measured from the curb top) are unchanged.
//  * KINK RELIEF (kink_relief): round relief at every art-wire vertex turning more than
//    kink_relief_angle, so a hand-made bend with a real radius does not ride up the sharp inner
//    corner of the groove. Frame corners are not relieved (mandrel corners are tight). No relief
//    where a leg is shorter than kink_min_leg, on closed loops under kink_min_loop, or where it
//    would leave less than kink_min_land to any other groove (small features stay plain grooves).
//  * BAND NOTCHES: band_w x band_d slots down the outside of both long walls at card y = band_y.
//  * mirror_pattern = false: FRONT-VIEW jig (pattern and pads not mirrored) for the tape-carrier
//    fallback, where the wire is lifted out on a carrier and never turned over.
//  * frame_groove_mode: "fit" = frames located in normal grooves | "clear" = frames already glued
//    on the blank pass into wide clearance channels (second press of a two-press build) |
//    "none" = no frame grooves, support nubs instead (same as include_frames = false).
//
// REV 2.1 -- THE OUTER WIRE RUNS ON THE BLANK EDGE (outer face flush with the edge; centre line
// wire_t/2 inside). Its groove therefore runs along the pocket edge and reaches
// (slot_w - wire_t)/2 = 0.125 mm beyond the edge plane. How that is handled:
//  * The groove is cut into the floor only; its OUTER guide is the solid of the wall base all
//    the way round (a ledge at floor height, backed by the full wall -- not a free-standing
//    sliver), its INNER guide a normal curb_w curb. Thumb gaps / finger notches only cut the
//    walls down to the floor, so they do not interrupt either guide.
//  * GLUE UNDERCUT: from the floor up to pad_undercut_h above the glued face the pocket is cut
//    back -- no pads, every wall >= edge_glue_gap from the blank edge -- because squeeze-out
//    now appears exactly at the edge. Pads and free walls come back in over a 45-degree step.
//    The pads therefore touch the blank edge only over blank_t - pad_undercut_h (1.8 mm of a
//    3.0 mm blank), plus the hinge fence above the blank.
//  * outer_frame_edge_inset (config.scad) moves the perimeter loop in from the edge.
//
// REGISTRATION (see config.scad section 4): 3-2-1 datum corner, NOT a close-fitting pocket.
// Datum = the card's front-view LEFT long edge and BOTTOM short edge. The blank is face down
// here, so seen from above this jig has its two pads on the RIGHT wall and one on the BOTTOM
// wall, with the engraved arrow at the bottom-right corner. The left and top walls are free
// (set back free_clear_x / free_clear_y) with thumb gaps opposite each pad: push there.
// The pattern is positioned relative to the datum edges, so blank size error accumulates at the
// TOP and RIGHT edges of the finished card (front view).
//
// HINGE FENCE: the two datum-side walls (jig right + bottom, the ones with the pads) stand
// hinge_h higher than the free walls, pads included. Stand the glued blank on edge against the
// two long-edge pads, slide it down to the bottom pad, then hinge it flat onto the wires. That
// way the wet face never slides across the wire tops.
// Prints flat, pocket up, no supports.
include <config.scad>
include <pattern_data.scad>

include_frames = true;   // false: leave the frame-loop grooves out (art wires only); same as
                         // frame_groove_mode = "none"
frame_groove_mode = "fit";   // "fit" | "clear" | "none"  (see header)
mirror_pattern = true;   // true: face-down flip jig (default). false: front-view jig for the carrier
floor_relief   = true;   // lower the floor between the curbs by floor_relief_d
kink_relief    = true;   // round reliefs at sharp art-wire bends
clear_w        = 1.5;    // "clear" mode: channel width for frames already on the blank ...
clear_d        = 0.90;   // ... and depth (6 layers; a glued frame hangs 1.0 below the face, the art
                         // wire holds the face wire_proud up, so the frame floats 0.15 off the bottom)
jig_wall_h     = wire_proud + blank_t - proud_grip;  // wall height above the pocket floor
label_size     = 5;      // text height of the underside label
label_depth    = 0.3;    // 2 layers
// include_frames = false removes the frame wires that normally carry the lower half of the
// blank, so three support nubs (height = wire_proud) are added there to stop it rocking.
// Front-view card coordinates; move them if your art has wires at these spots.
nub_pos        = [[card_w*0.18, card_h*0.08], [card_w*0.82, card_h*0.08], [card_w*0.5, card_h*0.40]];
nub_d          = 3.0;

check_pattern();
frs      = frames_eff(frame_rects);      // frames actually used (perimeter loop inset if asked)
z_uc     = base_t + wire_proud + pad_undercut_h;      // pads / free walls are full from here up
assert(pad_undercut_h + 0.9 <= blank_t, "pad_undercut_h leaves under 0.9 mm of blank edge on the pads");
assert(z_uc <= base_t + jig_wall_h - 0.3, "undercut reaches the top of the free walls: lower pad_undercut_h");
// the perimeter groove must stay inside the undercut pocket (its outer guide is the wall base)
assert((slot_w - wire_t)/2 - outer_frame_edge_inset < min(pad_proj, edge_glue_gap, max(free_clear_x, edge_glue_gap), max(free_clear_y, edge_glue_gap)) - 0.05,
       "perimeter groove would cut into the walls: increase outer_frame_edge_inset or reduce slot_clear");
fgm      = include_frames ? frame_groove_mode : "none";
assert(fgm == "fit" || fgm == "clear" || fgm == "none", "frame_groove_mode must be \"fit\", \"clear\" or \"none\"");
fr_d     = floor_relief ? floor_relief_d : 0;          // relief depth actually used
kr       = kink_reliefs(wires, fgm == "fit" ? frs : []);   // [point, radius] (for the echo)
max_cut  = max(groove_d, fr_d, fgm == "clear" ? clear_d : 0);
assert(base_t - max_cut - (label_enable ? label_depth : 0) >= 1.2 - 1e-6,
       "need >= 1.2 mm solid under the deepest cut (groove / relief / clear channel, less the label): raise base_t");
assert(fr_d <= 0 || curb_w >= min_wall, "curb_w thinner than min_wall will not print cleanly");
assert(jig_wall_h > lead_in + 0.6, "walls too low to guide the blank");
assert(band_d <= wall_t - 2.5, "band notches too deep for the wall");
assert(pad_y[0] + thumb_w/2 + min_wall <= band_y[0] - band_w/2 && band_y[0] + band_w/2 <= lay_h/2 - finger_w/2 + eps,
       "band notches must sit between the thumb gaps and the finger notch");

check_datum();
z_floor = base_t;                 // pocket floor (top of grooves)
z_top   = base_t + jig_wall_h;    // top of walls

// everything below is drawn in FRONT-VIEW card coordinates and mirrored as a whole
module jig_outer_2d() {
    translate([-pad_proj - wall_t, -pad_proj - wall_t])
        rounded_rect_2d(dx1 + pad_proj + 2*wall_t, dy1 + pad_proj + 2*wall_t, card_r);
}
module jig_bands_2d() { band_notches_2d(-pad_proj - wall_t, dx1 + wall_t); }

// grooves that LOCATE wire: art wires (+ kink reliefs) and, in "fit" mode, the frames
module art_groove_2d() {
    for (wi = wires) stroke_polyline_2d(wi, slot_w);
    if (kink_relief) kink_relief_2d(wires, fgm == "fit" ? frs : []);
}
module fit_groove_2d() {
    art_groove_2d();
    if (fgm == "fit") for (fr = frs) frame_rect_stroke_2d(fr, slot_w);
}
// "clear" mode: wide channels for frames that are already glued to the blank
// (clipped to the floor-level pocket outline: the perimeter loop's channel must not undercut the walls)
module clear_2d() { intersection() { union() { for (fr = frs) frame_rect_stroke_2d(fr, clear_w); } datum_pocket_2d(0); } }
module nubs_2d() { for (p = nub_pos) translate(p) circle(d = nub_d, $fn = 24); }
// floor that stays at z_floor: a curb each side of every locating groove. In "clear" mode the
// channels cut through the curbs, so curb stubs and groove walls left thinner than min_wall next
// to a channel are removed (opening); the wire is unguided on that side for that short stretch.
module curb_2d() {
    if (fgm == "clear")     // here: the curb WALLS only (groove strips are re-cut by groove_cut anyway)
        offset(delta = min_wall/2) offset(delta = -min_wall/2) difference() {
            offset(delta = curb_w) fit_groove_2d();
            clear_2d();
            fit_groove_2d();
        }
    else offset(delta = curb_w) fit_groove_2d();
}
// relieved floor: the pocket minus the curbs, opened by relief_open so no relief pocket is
// narrower than 2 x relief_open (slivers of relief are simply left solid). All 2D.
module relief_2d() {
    offset(delta = relief_open) offset(delta = -relief_open) difference() {
        datum_pocket_2d(0);         // floor-level (undercut) outline
        curb_2d();
    }
}

// datum-side walls only (front view: left strip + bottom strip), pads included
module hinge_fence_2d() {
    difference() {
        intersection() {
            jig_outer_2d();
            union() {
                translate([-pad_proj - wall_t - 1, -pad_proj - wall_t - 1]) square([pad_proj + wall_t + 1, card_h + pad_proj + wall_t + 1]);
                translate([-pad_proj - wall_t - 1, -pad_proj - wall_t - 1]) square([card_w + pad_proj + wall_t + 1, pad_proj + wall_t + 1]);
            }
        }
        datum_pocket_2d();
        datum_gaps_2d(wall_t + 1);      // the lifting notch between the pads stays open
        jig_bands_2d();                 // the band notches continue up the fence
    }
}

module maybe_mirror() { if (mirror_pattern) mirror_card() children(); else children(); }

module wire_set_jig() {
    maybe_mirror() {
        difference() {
            chamfered_slab(z_top, bed_chamfer, 0.3) jig_outer_2d();

            // datum pocket with the glue undercut near the floor (no pads, walls set back, then
            // a 45-degree step in to the validated outline at z_uc) + lead-in on the wall tops
            undercut_pocket_cut(z_floor, z_uc, z_top + 1);
            lead_in_cut(z_top, lead_in) datum_pocket_2d();

            // thumb gaps / finger notches through the walls, down to the pocket floor
            translate([0, 0, z_floor]) linear_extrude(jig_wall_h + 1) datum_gaps_2d(wall_t + 1);

            // grooves (front-view pattern; mirrored by mirror_card). Same cutter as the coupon.
            groove_cut(z_floor) fit_groove_2d();
            if (fgm == "clear")
                translate([0, 0, z_floor - clear_d]) linear_extrude(clear_d + eps) clear_2d();

            // floor relief between the curbs
            if (fr_d > 0)
                translate([0, 0, z_floor - fr_d]) linear_extrude(fr_d + eps) relief_2d();

            // rubber-band notches down the outside of both long walls
            translate([0, 0, -1]) linear_extrude(z_top + 2) jig_bands_2d();

            // datum-corner mark on the wall top (free-wall level; visible beside the fence)
            if (hinge_h <= 0)
                translate([0, 0, z_top - engrave_d]) linear_extrude(engrave_d + 1) datum_mark_2d();

            if (spring_finger) translate([0, 0, -1]) linear_extrude(z_top + 2) spring_windows_2d(wall_t + 1);
        }
        if (spring_finger) linear_extrude(z_top) spring_beams_2d();

        // hinge fence (starts inside the body so the wall-top chamfer leaves no notch)
        if (hinge_h > 0) difference() {
            translate([0, 0, z_uc]) linear_extrude(z_top + hinge_h - z_uc) hinge_fence_2d();   // from z_uc: must not refill the pad undercut
            lead_in_cut(z_top + hinge_h, 2*lead_in) datum_pocket_2d();
            translate([0, 0, z_top + hinge_h - engrave_d]) linear_extrude(engrave_d + 1) datum_mark_2d();
        }

        // support nubs when the frame wires are left out (they stand on the relieved floor)
        if (fgm == "none")
            translate([0, 0, z_floor - fr_d - eps]) linear_extrude(fr_d + wire_proud + eps) nubs_2d();
    }
    // (label is cut separately below so it is not mirrored twice)
}

difference() {
    wire_set_jig();
    // underside label, mirrored so it reads correctly when the jig is turned over
    if (label_enable)
        translate([card_w/2, 20, -eps]) linear_extrude(label_depth + eps) mirror([1, 0, 0])
            text(str(pattern_name, mirror_pattern ? "" : " FRONT"), size = label_size, halign = "center", valign = "center");
}
echo(str("wire_set_jig: outer ", dx1 + pad_proj + 2*wall_t, " x ", dy1 + pad_proj + 2*wall_t, " x ", z_top + max(hinge_h, 0),
         " (free walls ", z_top, ")",
         "  pocket ", dx1 + pad_proj, " x ", dy1 + pad_proj,
         "  wall_h ", jig_wall_h, "  groove ", slot_w, " w x ", groove_d, " d",
         "  pads touch the blank edge over ", blank_t - pad_undercut_h, " mm (undercut ", pad_undercut_h, ")",
         "  ", mirror_pattern ? "MIRRORED (flip jig)" : "FRONT VIEW (carrier jig)", "  frames: ", fgm,
         "  floor relief ", fr_d, " (curb ", curb_w, ")  kink reliefs ",
         kink_relief ? len(kr) : 0, " (", kink_relief ? len([for (k = kr) if (k[1] < kink_relief_d/2 - 1e-6) 1]) : 0,
         " reduced, ", kink_relief ? len(all_kink_points(wires, kink_relief_angle)) - len(kr) : 0,
         " not relieved: legs < ", kink_min_leg, ", loop < ", kink_min_loop, " or land < ", kink_min_land, ")  d", kink_relief_d));
