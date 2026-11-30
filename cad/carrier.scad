// carrier.scad -- UNIVERSAL (Rev 2 FALLBACK process: tape carrier). A rigid plate the size of the
// blank that lifts the wire out of the FRONT-VIEW jig (wire_set_jig with mirror_pattern = false)
// on low-tack tape and sets it down on the glued blank in the tall-fence registration tray
// (registration_tray with tray_fence_h = 7.5). It is never turned over.
//
// HOW IT IS USED (transfer_review.md 7.2):
//  * stick 2 mm EVA craft foam on the FACE (the smooth bed side), cut FLUSH with the plate edge
//    (never proud of it). Rev 2.1: the outer wire sits on the very edge of the blank, so the foam
//    has to reach the edge to press it; the jig and the tall tray are relieved at foam height, so
//    only the rigid plate edge meets the datum pads. NOTE: a wire flush with the edge still rubs
//    the pads while the carrier is lowered down the fence -- for this fallback set
//    outer_frame_edge_inset >= 0.3 in config.scad, or place the perimeter loop by hand;
//  * lay low-tack application / painter's tape over the foam, sticky side OUT, wrap it over the
//    plate edges onto the back -- but keep the three engraved PAD ZONES on the two datum edges
//    bare (tape on a pad zone shifts the registration by the tape thickness);
//  * the engraved ARROW on the back marks the DATUM CORNER: it goes to the arrow corner of the
//    front-view jig and of the tray (seen from above: left long edge + bottom short edge).
// Card-size plate, so its edges stand in for the blank's edges on the same three pads; a size
// error of the plate cancels between pick-up and set-down.
// PRINT: face down (foam side on the bed), rib up. No supports.
include <config.scad>

carrier_t   = 3.0;            // plate thickness (the tall tray fence is sized for 3)
rib         = [4, 40, 8];     // grip rib on the back: thickness (x), length (y), height
edge_chamf  = 0.3;            // chamfer on the back edges (the bed edge gets bed_chamfer)
zone_w      = 2.0;            // pad-zone mark: width ...
zone_in     = 1.6;            // ... set in from the edge so the contact edge stays whole
zone_extra  = 2.0;            // mark is pad_len + 2 x this long

check_datum();

module pad_zones_2d() {
    L = pad_len + 2*zone_extra;
    for (y = pad_y) translate([zone_in, y - L/2]) square([zone_w, L]);
    translate([pad_x - L/2, zone_in]) square([L, zone_w]);
}
// arrow-head inside the datum corner, pointing at it
module carrier_mark_2d() {
    c = card_r * 0.29 + 0.8;   // just inside the corner arc
    polygon([[c, c], [c + 3.6, c + 1.2], [c + 1.2, c + 3.6]]);
}

module carrier() {
    difference() {
        chamfered_slab(carrier_t, bed_chamfer, edge_chamf) card_2d();
        translate([0, 0, carrier_t - engrave_d]) linear_extrude(engrave_d + 1) {
            pad_zones_2d();
            carrier_mark_2d();
        }
    }
    // grip rib, centred, along the long axis
    translate([card_w/2 - rib[0]/2, card_h/2 - rib[1]/2, carrier_t - eps])
        linear_extrude(rib[2] + eps) rounded_rect_2d(rib[0], rib[1], rib[0]/2 - 0.01);
}

carrier();
echo(str("carrier: ", card_w, " x ", card_h, " x ", carrier_t, "  rib ", rib[1], " x ", rib[0], " x ", rib[2],
         "  total height ", carrier_t + rib[2]));
