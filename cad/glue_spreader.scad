// glue_spreader.scad -- UNIVERSAL (Rev 2). Hand spreader that METERS the glue film on the blank,
// so the amount is the same every time (a brushed "thin film" was ~0.03-0.10 mm).
//
// WHY THE RIDGES ARE LOW: the wire stands only wire_proud = 0.25 mm out of the jig and the curb
// tops are 0.25 mm below the glued face. Glue ridges must be only a little taller than that gap:
// tall enough for a low wire to reach glue, but with so little volume that the film cannot bridge
// to the curbs and groove mouths once the ridges level. (The first version, 0.5 mm ridges and a
// 0.17 mm mean film, would have bridged.)
//
//  * EDGE A (marked 0.13): V notches 1.3 wide x 0.3 deep at 1.5 mm pitch -> ridges 0.30 mm high,
//    mean wet film 0.195 mm2 / 1.5 mm = 0.13 mm with the blade held upright. PRIMARY process.
//    TARGET GLUE MASS 0.7-0.9 g PER CARD (0.13 mm x 55.4 cm2 = 0.72 cm3, ~0.8 g of tacky PVA):
//    a 3 mm bead about 100 mm long. Weigh the first few cards to learn the amount.
//  * EDGE B (marked 0.11): V notches 0.8 wide x 0.4 deep at 1.5 mm pitch -> 0.11 mm. For the
//    tape-carrier fallback (wire is off the jig there, so ridge height does not matter).
//    second_edge = false leaves it plain.
//  Draw the bead out diagonally. Leaning the blade over thins the film; hold it near upright.
//
// PRINT: FLAT (as modelled), 0.15 mm layers. The tooth profile is then drawn by the nozzle in XY,
// where the printer is most accurate, and is identical through the whole 1.2 mm blade. (On its
// side the teeth would be 2 stair-stepped layers, and on edge the blade would be a 1.2 mm wall
// 36 mm tall.) The tips between edge A notches are 0.2 mm wide (edge B: 0.7): far thinner than
// min_wall on purpose; the slicer rounds them, which only lowers the ridge a little.
// The bed-side edge has a 0.3 mm stepped chamfer so elephant's foot cannot close the notches.
include <config.scad>

spreader_w   = 60;      // edge length
spreader_h   = 36;      // edge A to edge B
blade_t      = 1.2;     // blade thickness (8 layers)
spine_t      = 3.0;     // thickness of the stiffening / grip spine across the middle
spine_w      = 12;      // spine width at its top (ramps at 45 degrees down to the blade)
notch_a      = [1.3, 0.3, 1.5];   // edge A: [width, depth, pitch] -> 0.13 mm mean film, 0.30 ridges
notch_b      = [0.8, 0.4, 1.5];   // edge B
second_edge  = true;
end_margin   = 3.0;     // plain length at each end of an edge
corner_r     = 2.0;
foot_chamfer = 0.3;     // bed-side chamfer (2 layers)
mark_size    = 4;       // text height of the film-thickness marks
mark_depth   = 0.3;

function film(nt) = nt[0] * nt[1] / 2 / nt[2];        // mean wet film, blade upright
function mark(nt) = str(round(film(nt) * 100) / 100);

module notches_2d(nt) {   // along +X from x = end_margin, cutting up from y = 0
    n = floor((spreader_w - 2*end_margin) / nt[2] + 1e-6);
    x0 = (spreader_w - n * nt[2]) / 2;
    for (i = [0 : n]) translate([x0 + i * nt[2], 0])
        polygon([[-nt[0]/2, -1], [-nt[0]/2, 0], [0, nt[1]], [nt[0]/2, 0], [nt[0]/2, -1]]);
}
module profile_2d() {
    difference() {
        rounded_rect_2d(spreader_w, spreader_h, corner_r);
        notches_2d(notch_a);
        if (second_edge) translate([spreader_w, spreader_h]) rotate(180) notches_2d(notch_b);
    }
}

module glue_spreader() {
    n = max(1, round(foot_chamfer / layer_h));
    st = foot_chamfer / n;
    difference() {
        union() {
            for (i = [0 : n - 1]) translate([0, 0, i * st])
                linear_extrude(st + eps) offset(delta = -(n - i) * st) profile_2d();
            translate([0, 0, foot_chamfer]) linear_extrude(blade_t - foot_chamfer) profile_2d();
            // spine with 45-degree ramps
            hull() {
                r = spine_t - blade_t;
                translate([corner_r, spreader_h/2 - spine_w/2 - r, blade_t - eps]) cube([spreader_w - 2*corner_r, spine_w + 2*r, eps]);
                translate([corner_r + r, spreader_h/2 - spine_w/2, spine_t - eps]) cube([spreader_w - 2*corner_r - 2*r, spine_w, eps]);
            }
        }
        // film-thickness marks beside each edge (read from the top)
        translate([spreader_w/2, 5.2, blade_t - mark_depth]) linear_extrude(mark_depth + 1)
            text(mark(notch_a), size = mark_size, halign = "center", valign = "center");
        if (second_edge) translate([spreader_w/2, spreader_h - 5.2, blade_t - mark_depth]) linear_extrude(mark_depth + 1)
            rotate(180) text(mark(notch_b), size = mark_size, halign = "center", valign = "center");
    }
}

glue_spreader();
echo(str("glue_spreader: ", spreader_w, " x ", spreader_h, " x ", spine_t, "  edge A film ", film(notch_a),
         " mm", second_edge ? str("  edge B film ", film(notch_b), " mm") : ""));
