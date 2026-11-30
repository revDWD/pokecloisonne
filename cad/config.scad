// config.scad -- shared parameters + helper modules for the cloisonne card fixtures.
// Units: mm. Origin = lower-left corner of the card, X right, Y up, viewed from the FRONT.
// Every fixture does:  include <config.scad>   include <pattern_data.scad>
// OpenSCAD 2021.01 compatible (no newer features).

// =====================================================================================
// 1. YOUR BLANK -- MEASURE IT AND EDIT THESE FIRST.
//    Blanks are bought, so sizes differ between sellers (and batches). Measure 3-4 blanks with
//    calipers and enter the typical width/height. Fit does not depend on them being exact:
//    all fixtures register on a DATUM CORNER (see section 4), not on a close-fitting pocket.
//    pattern_data.scad must be generated for the same card_w / card_h (asserted).
// =====================================================================================
card_w      = 63.5;   // blank width  (short side), mm   (2.500 in; Rev 2.1: was 63)
card_h      = 88.9;   // blank height (long side), mm    (3.500 in; Rev 2.1: was 88)
card_r      = 3.175;  // blank corner radius, mm (0.125 in). The OUTER wire follows this radius.
blank_t     = 3.0;    // blank thickness, mm (sets pocket depths / wall heights)
// Set-back of the two FREE pocket walls (right + top in front view). Rev 2.1: the PHYSICALLY
// VALIDATED pocket is 64.0 x 89.0 mm (it was printed as "63 x 88 card + 1.0"); with the true
// card size that is 0.5 mm of play in X and 0.1 mm in Y. Keep card_w + free_clear_x = 64.0 and
// card_h + free_clear_y = 89.0 unless you are deliberately changing the validated pocket.
// A blank more than this much oversize will not drop in; undersize never matters.
free_clear_x = 0.5;
free_clear_y = 0.1;
free_clear   = max(free_clear_x, free_clear_y);   // legacy name (old overrides / comments)
// Everything laid out ALONG the walls (pads, thumb gaps, finger notches, push-out hole, band
// notches) is placed on this "layout box" = the pocket less the 1.0 mm of the validated print,
// i.e. 63 x 88: correcting the card size therefore moves no pad and no notch.
lay_w        = card_w + free_clear_x - 1.0;
lay_h        = card_h + free_clear_y - 1.0;

// Rev 2.1 FRAMES BY INTENT. pattern_data.scad still lists the frame loops as centre-line rects
// (interface unchanged), written by the tracer as: OUTER = card perimeter inset by wire_t/2
// (outer face flush with the blank edge), MIDDLE = inset middle_frame_inset to the centre line,
// WINDOW = the art window. The CAD treats any frame whose centre line lies within
// perimeter_frame_tol of the card edge as "the perimeter loop" and gives it special handling
// (wire-set jig edge groove, stamp, mandrel report).
outer_frame_edge_inset = 0;      // EXTRA inset of the perimeter loop from the blank edge, mm
                                 // (applied in every fixture). 0 = outer face flush with the edge.
                                 // Use 0.2-0.4 if your blanks vary in size: the size error lands
                                 // on the top/right edges and an undersize blank would otherwise
                                 // leave the wire hanging off the edge there.
middle_frame_inset     = 3.175;  // (reference only: the tracer's default for the middle frame,
                                 // card edge -> wire centre line, 1/8 in)
perimeter_frame_tol    = 1.0;
blank_clear = 0.20;   // legacy v1 per-side pocket clearance. NOT used by the datum-registered
                      // fixtures (v3); kept only so older overrides do not break.

// ---------------- 2. wire ----------------
wire_t      = 0.28;   // flat wire thickness, measured (the dimension seen from the front)
wire_h      = 1.0;    // wire height when standing on edge, measured
slot_clear  = 0.25;   // added to wire_t for groove width. Rev 2 baseline: 0.25 was PHYSICALLY
                      // VALIDATED on the tolerance coupon (0.20-0.30 worked best). Re-calibrate
                      // with tolerance_coupon for another wire/printer: use the narrowest width a
                      // straight 15 mm wire drops into and transfers from.
                      // Narrow + deep grooves are what stop straight wires leaning.
wire_proud  = 0.25;   // how far the wire stands out of the wire-set jig floor (groove 0.75 deep
                      // = 5 layers at 0.15). For PVA / tacky glue. 0.40 (groove 0.60 = 4 layers)
                      // is ONLY for contact-type glue, where squeeze-out must stay off the jig;
                      // the shallower groove lets straight wires lean more.

// ---------------- printer ----------------
nozzle      = 0.4;
layer_h     = 0.15;
min_wall    = 0.86;   // 2 perimeters at 0.4 nozzle; nothing but pattern ridges may be thinner

// ---------------- derived ----------------
slot_w      = wire_t + slot_clear;      // groove width in the wire-set jig   (0.53 at defaults)
groove_d    = wire_h - wire_proud;      // groove depth in the wire-set jig   (0.75 at defaults)
// Keep groove_d a whole number of layers (0.75 = 5 x 0.15, 0.60 = 4 x 0.15), otherwise the slicer
// rounds it and the real proud height changes. The pocket floor is at base_t = 2.4 (16 layers at
// 0.15; with a 0.20 first layer the slicer still gives the same number of groove layers).

// ---------------- fixture parameters ----------------
base_t        = 2.4;   // base / floor thickness of trays and jigs (16 layers @0.15)
wall_t        = 5.0;   // pocket wall thickness (wire-set jig)
proud_grip    = 1.0;   // how far the blank protrudes above pocket walls (grip / scraping)
pocket_r      = max(card_r - 1.175, 0.5); // pocket corner radius (2.0, as validated): SMALLER than card_r so a blank
                                        // corner (any radius >= this) can never bind
finger_w      = 22;    // finger-notch width
bed_chamfer   = 0.4;   // chamfer on bed-contact outer edges (elephant-foot relief)
lead_in       = 0.45;  // lead-in chamfer on pocket mouths (3 layers @0.15)
glue_relief   = 0;     // bevel on groove tops (wire-set jig + coupon). Default OFF: anything under a
                       // layer becomes a full layer of wider groove and lets wires lean. Try 0.10-0.15
                       // only if glue squeeze-out sticks blanks to the jig.
hinge_h       = 4.0;   // wire-set jig: datum-side walls stand this much higher than the others (hinge fence)
engrave_d     = 0.4;   // depth of engraved guide lines / marks
engrave_w     = 0.6;   // width of engraved guide lines
label_enable  = true;  // deboss pattern_name on the underside of the wire-set jig
bed_w         = 250;   // printer bed limits used by assert()s
bed_h         = 210;

// =====================================================================================
// 4. DATUM-CORNER (3-2-1) REGISTRATION -- shared by wire_set_jig, registration_tray, stamp.
//    Datum edges, FRONT VIEW: the LEFT long edge (x = 0) and the BOTTOM short edge (y = 0).
//    Two pads touch the left edge, one pad touches the bottom edge; pads touch straight edge
//    only (>= card_r + 3 from any corner) and the corner itself is relieved. The right and top
//    walls are FREE (set back by free_clear_x / free_clear_y) and have thumb gaps opposite each pad for pushing
//    the blank home.
//    THE PATTERN IS POSITIONED RELATIVE TO THE DATUM EDGES. Any blank size error therefore
//    accumulates at the TOP and RIGHT edges of the card (front view): an oversize blank gets a
//    wider margin there, an undersize one a narrower margin.
//    Fixtures that hold the blank face DOWN (wire-set jig) or sit on its face (stamp) apply
//    mirror_card() to this same geometry, so the same PHYSICAL edges are the datum everywhere:
//    seen from above, the wire-set jig has its two pads on the RIGHT wall, one on the bottom.
// =====================================================================================
pad_proj       = 0.4;   // pads project this far from the relieved datum-side walls
pad_len        = 8;     // pad contact length
pad_y          = [lay_h * 0.2, lay_h * 0.8];    // the two long-edge pads (centres): 17.6, 70.4 as validated
pad_x          = lay_w * 0.5;                   // the short-edge pad (centre): 31.5 as validated
// GLUE UNDERCUT (wire-set jig, Rev 2.1). The outer wire now sits ON the blank edge, so glue
// squeezes out exactly where the pads and walls are. Near the floor the pocket is therefore cut
// back: no pads, and every wall at least edge_glue_gap from the nominal blank edge, up to
// pad_undercut_h above the glued face; a 45-degree step then brings pads and free walls back in.
pad_undercut_h = 1.2;   // pads touch the blank edge only from this far above the glued face
edge_glue_gap  = 0.4;   // minimum wall distance from the blank edge inside the undercut zone
thumb_w        = 16;    // thumb gap width in the free walls, opposite each pad
relief_d       = 3.0;   // datum-corner relief diameter
spring_finger  = false; // printed flex fingers (one per free wall) that push the blank home
spring_t       = 1.2;   // flex finger thickness
spring_preload = 0.6;   // finger tip stands this far inside the nominal card edge

// ---------------- Rev 2 transfer aids (wire-set jig + transfer coupon; see transfer_review.md) ----
floor_relief_d    = 0.60;  // pocket floor is lowered by this (4 layers @0.15) everywhere except the
                           // curbs, so a metered 0.15-0.20 mm glue film can only reach wire
curb_w            = 1.2;   // un-relieved land left each side of every groove (3 perimeters)
relief_open       = 0.6;   // relief areas narrower than 2 x this are filled back in (no slivers)
kink_relief_angle = 30;    // art-wire vertices turning MORE than this get a round relief ...
kink_relief_extra = 0.5;   // ... of diameter slot_w + this (1.03 at defaults), groove depth
kink_min_land     = 0.45;  // a relief is shrunk (or dropped) rather than leave less land than this
                           // to a NEIGHBOURING groove (one extrusion width; the tracer's hotspot limit)
kink_min_leg      = 1.5;   // no relief unless BOTH legs at the vertex are at least this long: short
                           // legs are curves / tiny features, where reliefs just merge into a pocket
kink_min_loop     = 4.0;   // no reliefs at all on a closed loop smaller than this (bounding extent)
kink_fn           = 12;    // facets of a kink relief
band_w            = 5.0;   // rubber-band notches: width ...
band_d            = 1.2;   // ... and depth into the outside of both long walls
band_off          = 14;    // notch centres at card_h/2 -/+ this  (card y = 30 and 58 at defaults)
band_y            = [lay_h/2 - band_off, lay_h/2 + band_off];
kink_relief_d     = slot_w + kink_relief_extra;

stroke_fn     = 8;     // facets of the round caps used to stroke polylines (keep low!)
arc_fn        = 32;    // facets for card-corner / pocket arcs
eps           = 0.01;

// =====================================================================================
// helpers
// =====================================================================================

// Rounded rectangle, lower-left corner at the origin.
module rounded_rect_2d(w, h, r) {
    rr = min(r, w/2 - 0.001, h/2 - 0.001);
    if (rr <= 0.001) square([w, h]);
    else translate([rr, rr]) offset(r = rr, $fn = arc_fn) square([w - 2*rr, h - 2*rr]);
}

// Rounded rect given as [x0,y0,x1,y1]-style lower-left + size, grown by d on every side
// (corner radius grows with it, clamped at >= 0).
module rr_grown_2d(x, y, w, h, r, d) {
    translate([x - d, y - d]) rounded_rect_2d(w + 2*d, h + 2*d, max(r + d, 0));
}

// The card outline (front view), optionally grown by d.
module card_2d(d = 0) { rr_grown_2d(0, 0, card_w, card_h, card_r, d); }

// Stroke a centre-line polyline at width w. One hull() of two caps per segment. The caps are
// rotated to the segment direction so the stroke is exactly w wide even at stroke_fn = 8.
module stroke_polyline_2d(pts, w) {
    n = len(pts);
    if (n >= 2) for (i = [0 : n - 2]) {
        a = pts[i]; b = pts[i + 1];
        ang = atan2(b[1] - a[1], b[0] - a[0]);
        hull() {
            translate([a[0], a[1]]) rotate(ang) circle(d = w, $fn = stroke_fn);
            translate([b[0], b[1]]) rotate(ang) circle(d = w, $fn = stroke_fn);
        }
    }
}

// --- kink relief (Rev 2) ---------------------------------------------------------------
// A stroked polyline has a SHARP inner corner 0.71 x width from the vertex; hand-bent wire has a
// real radius (r > ~0.6 mm fouls it at 90 degrees) and then rides up or springs. A round relief
// at the vertex gives the bend room. Frame loops are NOT relieved (mandrel corners are tight).
function _turn_deg(a, b, c) =          // direction change at b, 0 = straight on, 180 = hairpin
    let(u = b - a, v = c - b, lu = norm(u), lv = norm(v))
    (lu < 1e-9 || lv < 1e-9) ? 0 : acos(max(-1, min(1, (u * v) / (lu * lv))));
// vertices of one polyline that turn more than min_angle (closed loops: the closing vertex too)
function kink_points(pts, min_angle) =
    let(n = len(pts), closed = n >= 4 && norm(pts[0] - pts[n - 1]) < 1e-6)
    concat([for (i = [1 : 1 : n - 2]) if (_turn_deg(pts[i - 1], pts[i], pts[i + 1]) > min_angle) pts[i]],
           (closed && _turn_deg(pts[n - 2], pts[0], pts[1]) > min_angle) ? [pts[0]] : []);
function all_kink_points(ws, min_angle) = [for (w = ws) for (p = kink_points(w, min_angle)) p];

// Guards (Rev 2.1, after QA found reliefs merging an eye / flame into unguided pockets):
//  1. LEGS: a relief is only made where both legs at the vertex are >= kink_min_leg.
//  2. SMALL LOOPS: a closed loop whose bounding extent is under kink_min_loop gets none.
//  3. LAND: the distance from the vertex to every OTHER wire, to the frame lines and to the SAME
//     wire's non-adjacent segments is measured. Another wire / frame that already runs into this
//     groove at the vertex (a junction: centre lines closer than slot_w) is ignored; everything
//     else limits the relief radius so at least kink_min_land of land is left. A relief that
//     would end up no bigger than the groove itself is dropped.
// Result: list of [point, radius].
function _pt_seg(p, a, b) = let(d = b - a, l2 = d * d, t = l2 < 1e-12 ? 0 : max(0, min(1, ((p - a) * d) / l2))) norm(p - a - t * d);
function _pt_poly(p, w) = min([for (i = [0 : len(w) - 2]) _pt_seg(p, w[i], w[i + 1])]);
function _bbox(w) = [min([for (q = w) q[0]]), min([for (q = w) q[1]]), max([for (q = w) q[0]]), max([for (q = w) q[1]])];
function _near(p, bb, m) = p[0] > bb[0] - m && p[0] < bb[2] + m && p[1] > bb[1] - m && p[1] < bb[3] + m;
function _frame_poly(fr) = [[fr[0], fr[1]], [fr[0] + fr[2], fr[1]], [fr[0] + fr[2], fr[1] + fr[3]], [fr[0], fr[1] + fr[3]], [fr[0], fr[1]]];
function _closed(w) = len(w) >= 4 && norm(w[0] - w[len(w) - 1]) < 1e-6;
// kink candidates of one polyline: [vertex index, index of the segment before, of the segment after]
// (segment k runs from w[k] to w[k+1]); only turns > min_angle with both legs >= min_leg
function _kink_idx(w, min_angle, min_leg) =
    let(n = len(w))
    concat([for (i = [1 : 1 : n - 2]) if (_turn_deg(w[i - 1], w[i], w[i + 1]) > min_angle
                && norm(w[i] - w[i - 1]) >= min_leg && norm(w[i + 1] - w[i]) >= min_leg) [i, i - 1, i]],
           (_closed(w) && _turn_deg(w[n - 2], w[0], w[1]) > min_angle
                && norm(w[0] - w[n - 2]) >= min_leg && norm(w[1] - w[0]) >= min_leg) ? [[0, n - 2, 0]] : []);
function _own_dist(p, w, sa, sb) = min(concat([1e9], [for (s = [0 : 1 : len(w) - 2]) if (s != sa && s != sb) _pt_seg(p, w[s], w[s + 1])]));
function kink_reliefs(ws, frs, d = kink_relief_d, min_angle = kink_relief_angle, w = slot_w, land = kink_min_land,
                      min_leg = kink_min_leg, min_loop = kink_min_loop) =
    let(bbs = [for (wi = ws) _bbox(wi)], fps = [for (fr = frs) _frame_poly(fr)], reach = d/2 + w/2 + land)
    [for (i = [0 : 1 : len(ws) - 1])
        if (!(_closed(ws[i]) && max(bbs[i][2] - bbs[i][0], bbs[i][3] - bbs[i][1]) < min_loop))
        for (k = _kink_idx(ws[i], min_angle, min_leg))
        let(p = ws[i][k[0]],
            dn = min(concat([_own_dist(p, ws[i], k[1], k[2])],
                    [for (j = [0 : 1 : len(ws) - 1]) if (j != i && _near(p, bbs[j], reach))
                        let(dj = _pt_poly(p, ws[j])) if (dj > w) dj],
                    [for (fp = fps) let(df = _pt_poly(p, fp)) if (df > w) df])),
            r = min(d/2, dn - w/2 - land))
        if (r > w/2 + 0.05) [p, r]];
module kink_relief_2d(ws, frs = []) {
    for (k = kink_reliefs(ws, frs)) translate(k[0]) circle(r = k[1], $fn = kink_fn);
}

// --- rubber-band notches (Rev 2): vertical slots in the OUTSIDE of the two long walls ----------
// x_left / x_right = outer faces of the long walls (front-view coordinates). A sliver thinner than
// min_wall between a notch and the central finger notch is removed (the notch is widened to it).
module band_notches_2d(x_left, x_right, absorb_finger = true) {
    f0 = lay_h/2 - finger_w/2; f1 = lay_h/2 + finger_w/2;
    for (y = band_y) {
        a0 = y - band_w/2; a1 = y + band_w/2;
        b0 = (absorb_finger && a0 > f1 - eps && a0 - f1 < min_wall) ? f1 - eps : a0;
        b1 = (absorb_finger && a1 < f0 + eps && f0 - a1 < min_wall) ? f0 + eps : a1;
        translate([x_left - 1, b0])       square([band_d + 1, b1 - b0]);
        translate([x_right - band_d, b0]) square([band_d + 1, b1 - b0]);
    }
}

// Outline of one frame rect [x,y,w,h,r] (centre-line geometry) stroked at width w.
module frame_rect_stroke_2d(fr, w) {
    difference() {
        rr_grown_2d(fr[0], fr[1], fr[2], fr[3], fr[4],  w/2);
        // inner edge: keep sharp when the centre-line corner is sharp
        translate([fr[0] + w/2, fr[1] + w/2])
            rounded_rect_2d(fr[2] - w, fr[3] - w, max(fr[4] - w/2, 0));
    }
}

// --- frames by intent (Rev 2.1) ---
// a frame whose centre line runs within perimeter_frame_tol of the card edge on all four sides
function is_perimeter(fr) = fr[0] < perimeter_frame_tol && fr[1] < perimeter_frame_tol
    && card_w - fr[0] - fr[2] < perimeter_frame_tol && card_h - fr[1] - fr[3] < perimeter_frame_tol;
function frame_inset(fr, d) = [fr[0] + d, fr[1] + d, fr[2] - 2*d, fr[3] - 2*d, max(fr[4] - d, 0)];
// the frame list every fixture uses: the perimeter loop moved in by outer_frame_edge_inset
function frames_eff(frs) = [for (fr = frs) (is_perimeter(fr) && outer_frame_edge_inset != 0) ? frame_inset(fr, outer_frame_edge_inset) : fr];
// outside dimensions of the finished loop (centre line + wire_t), mm
function loop_outside(fr) = [fr[2] + wire_t, fr[3] + wire_t];

// Whole pattern (front view, not mirrored) stroked at width w.
module pattern_2d(w, frames = true, art = true, perimeter = true) {
    if (frames) for (fr = frames_eff(frame_rects)) if (perimeter || !is_perimeter(fr)) frame_rect_stroke_2d(fr, w);
    if (art)    for (wi = wires) stroke_polyline_2d(wi, w);
}

// Mirror in X about the card centre: x' = card_w - x. Use for anything that touches the face.
module mirror_card() { translate([card_w, 0, 0]) mirror([1, 0, 0]) children(); }

// Slab of height H from a CONVEX 2D child, with true 45-degree chamfers on bottom/top edges.
module chamfered_slab(H, c_bot = 0, c_top = 0) {
    hull() {
        if (c_bot > 0) linear_extrude(eps) offset(delta = -c_bot) children();
        translate([0, 0, c_bot]) linear_extrude(H - c_bot - c_top) children();
        if (c_top > 0) translate([0, 0, H - eps]) linear_extrude(eps) offset(delta = -c_top) children();
    }
}

// Cutter that adds a lead-in chamfer of size c to the mouth of a pocket whose top is at z_top.
// Works on ANY 2D child (not only convex) by stepping one offset per layer -- which is exactly
// what the slicer would make of a true chamfer anyway.
module lead_in_cut(z_top, c) {
    n = max(1, ceil(c / layer_h - 0.001));
    st = c / n;
    for (i = [1 : n])
        translate([0, 0, z_top - c + (i - 1) * st])
            linear_extrude(st + (i == n ? 1 : eps)) offset(delta = i * st) children();
}

// Row of n small V notches cut into an edge (used as text-free labels). Points along +X,
// notch opens toward -Y; place/rotate as needed. 2D.
module notch_row_2d(n, pitch = 1.6, size = 1.0) {
    for (i = [0 : n - 1]) translate([(i - (n - 1)/2) * pitch, 0])
        polygon([[-size/2, -eps], [size/2, -eps], [0, size]]);
}

// ---------------- datum registration geometry (all FRONT VIEW, card coordinates) ----------------
dx1 = card_w + free_clear_x;   // free wall positions (64.0 / 89.0 as validated)
dy1 = card_h + free_clear_y;
module check_datum() {
    assert(pad_y[0] - pad_len/2 >= card_r + 3 && card_h - pad_y[1] - pad_len/2 >= card_r + 3
           && pad_x - pad_len/2 >= card_r + 3 && card_w - pad_x - pad_len/2 >= card_r + 3,
           "datum pads must stay >= card_r + 3 away from the card corners");
    assert(pad_y[0] + thumb_w/2 < lay_h/2 - finger_w/2 - 2, "thumb gaps and finger notch overlap");
}

// pad sticking out in +X from a wall at x = 0, centred on y = 0 (tapered ends)
module datum_pad_2d(proj = pad_proj) {
    polygon([[-eps, -pad_len/2 - proj], [proj, -pad_len/2],
             [proj, pad_len/2], [-eps, pad_len/2 + proj]]);
}

// Pocket outline: relieved datum walls at -pad_proj with three pads reaching the nominal card
// edges, free walls at +free_clear_x / +free_clear_y, datum corner relieved with a dog-bone.
// t = 1 (default): the validated outline. t = 0: the GLUE-UNDERCUT outline used near the floor of
// the wire-set jig (no pads; free walls at least edge_glue_gap from the blank edge). 0 < t < 1
// blends between them (pad projection and wall set-back scale with t) for the 45-degree step.
function uc_x1(t = 1) = dx1 + (1 - t) * max(0, edge_glue_gap - free_clear_x);
function uc_y1(t = 1) = dy1 + (1 - t) * max(0, edge_glue_gap - free_clear_y);
module datum_pocket_2d(t = 1) {
    difference() {
        union() {
            translate([-pad_proj, -pad_proj])
                rounded_rect_2d(uc_x1(t) + pad_proj, uc_y1(t) + pad_proj, pocket_r);
            translate([-pad_proj + 0.4, -pad_proj + 0.4]) circle(d = relief_d, $fn = 24);
        }
        if (t > 0) {
            for (y = pad_y) translate([-pad_proj, y]) datum_pad_2d(pad_proj * t);
            translate([pad_x, -pad_proj]) rotate(90) mirror([0, 1]) datum_pad_2d(pad_proj * t);
        }
    }
}
// Pocket cut with the glue undercut: outline t = 0 from z0 up to z_uc - step, then a stepped
// 45-degree transition (one offset per layer) to the validated outline at z_uc, which continues
// up to z1. step = the largest set-back being closed (pad_proj or the free-wall undercut).
module undercut_pocket_cut(z0, z_uc, z1) {
    step = max(pad_proj, edge_glue_gap - free_clear_x, edge_glue_gap - free_clear_y);
    n = max(1, ceil(step / layer_h - 0.001));
    st = step / n;
    translate([0, 0, z0]) linear_extrude(z_uc - step - z0 + eps) datum_pocket_2d(0);
    for (i = [1 : n - 1])
        translate([0, 0, z_uc - step + (i - 1) * st]) linear_extrude(st + eps) datum_pocket_2d(i / n);
    translate([0, 0, z_uc - st]) linear_extrude(z1 - z_uc + st) datum_pocket_2d(1);
}

// Openings through the walls, `reach` = how far outward they cut:
//  free right wall: thumb gap opposite each long-edge pad + central finger notch
//  free top wall:   thumb gap opposite the short-edge pad
//  datum left wall: central finger notch (between the pads) for lifting the blank
module datum_gaps_2d(reach) {
    for (y = pad_y) translate([dx1 - eps, y - thumb_w/2]) square([reach + eps, thumb_w]);
    translate([dx1 - eps, lay_h/2 - finger_w/2]) square([reach + eps, finger_w]);
    translate([pad_x - thumb_w/2, dy1 - eps]) square([thumb_w, reach + eps]);
    translate([-pad_proj - reach, lay_h/2 - finger_w/2]) square([reach + eps, finger_w]);
}

// Arrow-head engraved outside the datum corner, pointing at it.
module datum_mark_2d() {
    p = -pad_proj;
    polygon([[p - 1.0, p - 1.0], [p - 4.2, p - 2.0], [p - 2.0, p - 4.2]]);
}

// --- optional printed flex fingers (spring_finger = true) ---
// Local frame: u along the wall, v outward from the free wall's inner face; window length L.
module _spring_window_local(L, reach, fc) {
    translate([-L/2, -(fc + spring_preload + 0.8)]) square([L, fc + spring_preload + 0.8 + reach]);
}
module _spring_beam_local(L, fc) {
    uT = L/2 - 1;                      // free tip
    translate([-L/2 - 1.5, 0.6]) square([L + 0.5, spring_t]);            // beam, rooted in the wall
    polygon([[uT - 6.5, 0.6 + eps], [uT - 3.5, -(fc + spring_preload)],
             [uT - 2.0, -(fc + spring_preload)], [uT - 0.2, 0.6 + eps]]);  // contact bump
}
// one finger in the right wall's central notch, one in the top wall's thumb gap
module spring_windows_2d(reach) {
    translate([dx1, lay_h/2]) mirror([1, 0]) rotate(90) _spring_window_local(finger_w, reach, free_clear_x);
    translate([pad_x, dy1]) _spring_window_local(thumb_w + 6, reach, free_clear_y);
}
module spring_beams_2d() {
    translate([dx1, lay_h/2]) mirror([1, 0]) rotate(90) _spring_beam_local(finger_w, free_clear_x);
    translate([pad_x, dy1]) _spring_beam_local(thumb_w + 6, free_clear_y);
}

// Groove cutter shared by the wire-set jig and the tolerance coupon, so the coupon tests exactly
// what the jig will have. Child = the 2D stroke at groove width; z_floor = surface the groove is
// cut into. Depth groove_d, plus the optional glue_relief bevel (same shape grown by glue_relief
// in the top glue_relief of depth).
module groove_cut(z_floor) {
    translate([0, 0, z_floor - groove_d]) linear_extrude(groove_d + eps) children();
    if (glue_relief > 0)
        translate([0, 0, z_floor - glue_relief]) linear_extrude(glue_relief + eps)
            offset(delta = glue_relief) children();
}

module check_pattern() {
    assert(pat_card_w == card_w && pat_card_h == card_h, str(
        "CARD SIZE MISMATCH: pattern_data.scad was made for ", pat_card_w, " x ", pat_card_h,
        " mm but config.scad says ", card_w, " x ", card_h,
        " mm. Fix: re-run cmp.py with --card-w ", card_w, " --card-h ", card_h,
        " (matching config.scad), or edit card_w / card_h in config.scad to ",
        pat_card_w, " / ", pat_card_h, "."));
}
