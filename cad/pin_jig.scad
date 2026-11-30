// pin_jig.scad -- bending board. The pattern (NOT mirrored, front view) is engraved as a visual
// guide; forming pins sit at the `pins` positions (inside of each bend).
// Prints flat, engraving up, no supports.
include <config.scad>
include <pattern_data.scad>

pin_mode       = "holes";  // "holes": holes for press-in steel pins/brads | "printed": printed pins
pin_d          = 2.0;      // printed pin diameter
pin_h          = wire_h + 1.5;
pin_fillet     = 0.4;      // small cone at the printed pin base (keep small: it lifts the wire)
hole_d         = 1.6;      // for 1.5 mm steel pins / brads (press fit after FDM shrink)
pin_hole_depth = 0;        // 0 = through hole, else blind depth from the top
plate_t        = 4.0;
margin         = 10;
guide_frames   = true;

check_pattern();

module pin_jig() {
    difference() {
        translate([-margin, -margin, 0])
            chamfered_slab(plate_t, bed_chamfer, 0.3) rounded_rect_2d(card_w + 2*margin, card_h + 2*margin, card_r + 2);
        // engraved guide: pattern + card outline
        translate([0, 0, plate_t - engrave_d]) linear_extrude(engrave_d + 1) {
            pattern_2d(engrave_w, frames = guide_frames);
            difference() { card_2d(engrave_w/2); card_2d(-engrave_w/2); }
        }
        if (pin_mode == "holes") for (p = pins) {
            z0 = pin_hole_depth > 0 ? plate_t - pin_hole_depth : -1;
            translate([p[0], p[1], z0]) cylinder(d = hole_d, h = plate_t + 2, $fn = 16);
        }
    }
    if (pin_mode == "printed") for (p = pins) translate([p[0], p[1], plate_t - engrave_d - eps]) {
        cylinder(d = pin_d, h = pin_h + engrave_d, $fn = 20);
        translate([0, 0, engrave_d]) cylinder(d1 = pin_d + 2*pin_fillet, d2 = pin_d, h = pin_fillet, $fn = 20);
    }
}

pin_jig();
echo(str("pin_jig: ", card_w + 2*margin, " x ", card_h + 2*margin, " x ", plate_t, "  pins ", len(pins), " mode ", pin_mode));
