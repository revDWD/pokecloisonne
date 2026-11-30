// press_block.scad -- UNIVERSAL (Rev 2). The block that goes on the BACK of the blank while it
// lies face down in the wire-set jig: spreads the hand press / the weight out to the card edges
// through a 2 mm craft-foam pad, and is the thing the stack is turned over ONTO.
//
//  * 61.5 x 86.9 x 10 mm at defaults (card less press_margin all round). The jig's hinge fence is
//    on TWO sides only (the datum long side and the datum short side); the block lies on the
//    blank 1.4 mm clear of those two fence walls and stands ~8 mm above them (the fence is 3 mm
//    above the blank's back). The other two sides are open.
//  * FOAM RECESS on the working face: foam_recess (0.6) deep with a foam_rim (1.5) border. Stick a
//    58.5 x 83.9 mm piece of 2 mm EVA craft foam in it (double-sided tape); it stands 1.4 mm proud.
//  * BAND CHANNELS across the back, band_w x band_d, band_off either side of the block's middle
//    (within 0.5 mm of the jig's band notches, and symmetric, so the block can go on either way round). The rubber
//    bands lie IN the channels, so the inverted stack sits flat on the block's back.
//  * FINGER GRIPS: a pocket in each long side with a lip toward the back, for lifting the block
//    off; they sit above the fence top, so the one beside the fence wall can be reached.
// PRINT: back (band channels) on the bed, foam recess up. No supports: the channels are 5 mm
// bridges, the grip pockets close with a 45-degree roof.
include <config.scad>

press_margin = 1.0;    // block is this much smaller than the card on every side
press_t      = 10;     // block thickness
foam_recess  = 0.6;    // depth of the recess for the foam pad (4 layers)
foam_rim     = 1.5;    // rim left round the recess
grip_w       = 22;     // finger grip: length along the long side
grip_d       = 2.5;    // depth into the side
grip_z0      = 2.5;    // lip thickness left at the back
grip_h       = 3.5;    // straight height of the pocket (then a 45-degree roof of grip_d)
top_chamfer  = 0.5;

bw = card_w - 2*press_margin;  bh = card_h - 2*press_margin;
assert(grip_z0 + grip_h + grip_d <= press_t - foam_recess - 0.9, "grip pocket too tall for the block");
assert(grip_z0 >= band_d + 0.9, "grip lip thinner than the band channel");
assert(card_h/2 - grip_w/2 >= band_y[0] + band_w/2 - 3, "grip pocket and band channel overlap badly");

// card coordinates: the block covers [press_margin, card - press_margin]
module block_2d(d = 0) { rr_grown_2d(press_margin, press_margin, bw, bh, max(card_r - press_margin, 0.5), d); }

module grip_cut() {   // one pocket on the x = press_margin side; mirrored for the other
    y0 = card_h/2 - grip_w/2;
    hull() {
        translate([press_margin - 1, y0, grip_z0]) cube([grip_d + 1, grip_w, grip_h]);
        translate([press_margin - 1, y0, grip_z0]) cube([1 + eps, grip_w, grip_h + grip_d]);
    }
}

module press_block() {
    difference() {
        chamfered_slab(press_t, bed_chamfer, top_chamfer) block_2d();
        // foam recess in the working face (top as printed)
        translate([0, 0, press_t - foam_recess]) linear_extrude(foam_recess + 1) block_2d(-foam_rim);
        // band channels across the back (bed face), right across the width
        for (y = [card_h/2 - band_off, card_h/2 + band_off]) translate([press_margin - 1, y - band_w/2, -1]) cube([bw + 2, band_w, band_d + 1]);
        // finger grips in both long sides
        grip_cut();
        translate([card_w, 0, 0]) mirror([1, 0, 0]) grip_cut();
    }
}

press_block();
echo(str("press_block: ", bw, " x ", bh, " x ", press_t, "  foam recess ", bw - 2*foam_rim, " x ", bh - 2*foam_rim,
         " x ", foam_recess, "  band channels at block y ", [for (y = [card_h/2 - band_off, card_h/2 + band_off]) y - press_margin]));
