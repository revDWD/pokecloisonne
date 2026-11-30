// registration_tray.scad -- holds blank(s) FACE UP for filling / levelling / curing.
// REGISTRATION (config.scad section 4): 3-2-1 datum corner, the SAME physical blank edges as the
// wire-set jig: two pads on the LEFT long wall, one on the BOTTOM short wall, engraved arrow at
// the bottom-left corner. Right and top walls are free (free_clear) with thumb gaps opposite
// each pad. Positions are relative to the datum edges, so blank size error accumulates at the
// TOP and RIGHT edges. The blank stands proud_grip above the walls so fill can be scraped level.
// TALL FENCE (tray_fence_h > 0, Rev 2 tape-carrier fallback): the two datum-side walls rise
// tray_fence_h above the normal wall top as a fence tray_fence_t thick, pads extended upward
// (same pads, same edges: the validated registration is extended, not changed), so the carrier
// plate can be lowered down the fence onto the glued blank. The moat is left out on those two
// sides. tray_fence_h = 0 (default) gives exactly the Rev 1 tray.
// Prints flat, pocket up, no supports.
include <config.scad>

gang         = [1, 1];  // [nx, ny] pockets on one base (3x2 is the max on a 250x210 bed)
tray_wall    = 2.5;     // wall between pocket and moat
moat_w       = 3.0;     // spill moat width
moat_d       = 1.0;     // spill moat depth
tray_lip     = 1.5;     // outer lip beyond the moat
moat_dam     = 2.0;     // solid dam between moat ends and wall openings
push_hole_d  = 16;      // push-out hole under the blank centre
tray_fence_h = 0;       // > 0: datum walls stand this far ABOVE the normal wall top (7.5 for the
                        // carrier: blank 3 + wire 1 + foam 2 + plate 3 = 9 above the pocket floor,
                        // fence top at 9.5)
tray_fence_t = 5.0;     // fence thickness
tray_fence_pad_z = 5.5; // tall fence: its pads start this far above the pocket floor (carrier plate
                        // bottom is at blank 3 + wire 1 + foam 2 = 6). Below that the fence is
                        // relieved, so the glued blank edge, the perimeter wire and the foam never
                        // touch a pad (Rev 2.1: the outer wire is flush with the blank edge).

pocket_d = blank_t - proud_grip;          // pocket depth -> blank protrudes proud_grip
rim      = tray_wall + moat_w + tray_lip;
z_floor  = base_t;
z_top    = base_t + pocket_d;
assert(pocket_d >= 1.0, "blank too thin for this tray: reduce proud_grip");
check_datum();

cell_w = dx1 + pad_proj + 2*rim;
cell_h = dy1 + pad_proj + 2*rim;
tot_w  = gang[0] * cell_w;  tot_h = gang[1] * cell_h;
assert(tot_w <= bed_w && tot_h <= bed_h, "gang does not fit the bed");
assert(tray_fence_h <= 0 || tray_fence_t <= rim, "fence thicker than the tray rim");
assert(tray_fence_h <= 0 || (tray_fence_pad_z >= pocket_d + pad_proj && tray_fence_pad_z <= pocket_d + tray_fence_h - 2),
       "tray_fence_pad_z must lie between the wall top and 2 mm below the fence top");

module pocket_rect_2d(d = 0) { rr_grown_2d(-pad_proj, -pad_proj, dx1 + pad_proj, dy1 + pad_proj, pocket_r, d); }

module moat_2d() {
    difference() {
        pocket_rect_2d(tray_wall + moat_w);
        pocket_rect_2d(tray_wall);
        // dams around every wall opening, and a solid patch at the datum corner for the mark
        offset(delta = moat_dam) datum_gaps_2d(rim + 1);
        translate([-pad_proj - rim - 1, -pad_proj - rim - 1]) square([rim + 1 + 3, rim + 1 + 3]);
        // tall fence: no moat on the two datum sides (the fence stands there)
        if (tray_fence_h > 0) translate([-pad_proj - rim - 1, -pad_proj - rim - 1]) {
            square([rim + 1, cell_h + 2]);
            square([cell_w + 2, rim + 1]);
        }
    }
}

// datum-side walls only (left strip + bottom strip), pads included, up to the card's far edges
module tray_fence_2d() {
    difference() {
        intersection() {
            pocket_rect_2d(tray_fence_t);
            translate([-pad_proj - tray_fence_t - 1, -pad_proj - tray_fence_t - 1]) union() {
                square([pad_proj + tray_fence_t + 1, card_h + pad_proj + tray_fence_t + 1]);
                square([card_w + pad_proj + tray_fence_t + 1, pad_proj + tray_fence_t + 1]);
            }
        }
        datum_gaps_2d(rim + 1);      // the lifting notch between the pads stays open
    }
}
module tray_fence() {
    difference() {
        // starts inside the body so the union is a clean volume overlap
        translate([0, 0, 1]) linear_extrude(z_top + tray_fence_h - 1) tray_fence_2d();
        // relieved (no pads) up to tray_fence_pad_z above the floor, 45-degree step, pads above
        undercut_pocket_cut(0.5, z_floor + tray_fence_pad_z, z_top + tray_fence_h + 1);
        lead_in_cut(z_top + tray_fence_h, 2*lead_in) datum_pocket_2d();
        translate([0, 0, z_top + tray_fence_h - engrave_d]) linear_extrude(engrave_d + 1) datum_mark_2d();
    }
}

module cell_cuts() {
    translate([0, 0, z_floor]) linear_extrude(pocket_d + 1) datum_pocket_2d();
    lead_in_cut(z_top, lead_in) datum_pocket_2d();
    translate([0, 0, z_floor]) linear_extrude(pocket_d + 1) datum_gaps_2d(rim + 1);
    translate([0, 0, z_top - moat_d]) linear_extrude(moat_d + 1) moat_2d();
    translate([0, 0, z_top - engrave_d]) linear_extrude(engrave_d + 1) datum_mark_2d();
    // push-out hole with a chamfered (bed-side) mouth
    translate([lay_w/2, lay_h/2, -1]) cylinder(d = push_hole_d, h = z_top + 2, $fn = 48);
    translate([lay_w/2, lay_h/2, -eps])
        cylinder(d1 = push_hole_d + 2*bed_chamfer, d2 = push_hole_d, h = bed_chamfer, $fn = 48);
    if (spring_finger) translate([0, 0, -1]) linear_extrude(z_top + 2) spring_windows_2d(rim + 1);
}

module registration_tray() {
    difference() {
        translate([-pad_proj - rim, -pad_proj - rim, 0])
            chamfered_slab(z_top, bed_chamfer, 0.3) rounded_rect_2d(tot_w, tot_h, pocket_r + 3);
        for (i = [0 : gang[0] - 1], j = [0 : gang[1] - 1])
            translate([i * cell_w, j * cell_h, 0]) cell_cuts();
    }
    if (spring_finger) for (i = [0 : gang[0] - 1], j = [0 : gang[1] - 1])
        translate([i * cell_w, j * cell_h, 0]) linear_extrude(z_top) spring_beams_2d();
    if (tray_fence_h > 0) for (i = [0 : gang[0] - 1], j = [0 : gang[1] - 1])
        translate([i * cell_w, j * cell_h, 0]) tray_fence();
}

registration_tray();
echo(str("registration_tray: outer ", tot_w, " x ", tot_h, " x ", z_top, "  pocket ",
         dx1 + pad_proj, " x ", dy1 + pad_proj, " x ", pocket_d, " deep, blank proud ", blank_t - pocket_d,
         tray_fence_h > 0 ? str("  TALL FENCE: top z ", z_top + tray_fence_h, " = ", pocket_d + tray_fence_h, " above the pocket floor") : ""));
