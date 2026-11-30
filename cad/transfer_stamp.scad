// transfer_stamp.scad -- OPTIONAL aid. Mirrored raised ridges of the pattern on a plate. Ink or
// graphite the ridges, lay the stamp on the face-up blank and slide it until its L FENCE bears
// on the blank's DATUM edges (front-view LEFT long edge + BOTTOM short edge: the same physical
// edges as the jig and tray), then press. No full skirt: blank size does not matter.
// The fence has the same three pads (>= card_r + 3 from the corners) and a relieved corner, and
// stands skirt_ext past the plate face so it engages the blank edge before the ridges touch.
// Pattern is positioned from the datum edges: size error shows at the TOP and RIGHT of the card.
// Printed ridges-UP (flat back on the bed), no supports. Because the back is the bed face it
// must stay flat: grip is by two side tabs instead of a handle rib.
include <config.scad>
include <pattern_data.scad>

ridge_w      = 0.6;
ridge_h      = 0.8;
plate_t      = 2.0;
skirt_ext    = 2.2;    // fence height past the plate face (must exceed ridge_h)
skirt_t      = 5.0;    // fence thickness (room for the datum mark)
tab_len      = 30;     // grip tabs on both long sides
tab_ext      = 6;
stamp_frames = true;
stamp_perimeter = false;   // Rev 2.1: the perimeter loop sits on the blank edge, which needs no guide
                           // line; a ridge there would run into the L fence (0.24 mm slot). Leave false.

check_pattern();
check_datum();
assert(skirt_ext > ridge_h + 0.5, "fence must engage before the ridges touch");

fo = pad_proj + skirt_t;     // card datum edge -> outside of fence

// front-view coordinates; mirrored as a whole below
module stamp_plate_2d() { translate([-fo, -fo]) rounded_rect_2d(card_w + fo, card_h + fo, card_r); }
module fence_2d() {
    difference() {
        stamp_plate_2d();
        datum_pocket_2d();   // relieved datum walls, pads, corner dog-bone; reaches past the
                             // plate on the free sides, so those stay open
    }
}

module transfer_stamp() {
    mirror_card() {
        chamfered_slab(plate_t, bed_chamfer, 0) stamp_plate_2d();
        for (x = [-fo - tab_ext, card_w - 3])
            translate([x, card_h/2 - tab_len/2, 0])
                chamfered_slab(plate_t, bed_chamfer, 0) rounded_rect_2d(tab_ext + 3, tab_len, 2);
        difference() {
            translate([0, 0, plate_t - eps]) linear_extrude(skirt_ext + eps) fence_2d();
            // lead-in on the fence + datum mark on its top
            lead_in_cut(plate_t + skirt_ext, lead_in) datum_pocket_2d();
            translate([0, 0, plate_t + skirt_ext - engrave_d]) linear_extrude(engrave_d + 1) datum_mark_2d();
        }
        translate([0, 0, plate_t - eps]) linear_extrude(ridge_h + eps)
            pattern_2d(ridge_w, frames = stamp_frames, perimeter = stamp_perimeter);
    }
}

transfer_stamp();
echo(str("transfer_stamp: outer ", card_w + fo + 2*tab_ext, " x ", card_h + fo, " x ", plate_t + skirt_ext));
