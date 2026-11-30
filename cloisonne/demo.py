"""The built-in demo: an original lighthouse drawing and the regression expectations for it."""
import math

import numpy as np
import cv2
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from .model import DEFAULT_CARD, DEFAULT_CARD_R, DEFAULT_MIDDLE_INSET, DEFAULT_WINDOW
from .geom import MIN_SPACING, plen, rounded_rect


# --------------------------------------------------------------------------
# demo artwork (original generic design: lighthouse on a rock)
# --------------------------------------------------------------------------
def make_demo_image(card=DEFAULT_CARD, window=DEFAULT_WINDOW):
    Wc, Hc = card
    s = 1200.0 / Wc
    Wp, Hp = 1200, int(round(Hc * s))
    SS = 3                                               # supersample for clean anti-aliasing
    img = np.full((Hp * SS, Wp * SS), 255, np.uint8)
    wx, wy, ww, wh = window
    wtop = Hc - (wy + wh)                                # window top, mm from card top

    def P_(pts):                                         # card-top mm -> px (supersampled)
        return np.round(np.asarray(pts, float) * s * SS).astype(np.int32)

    def line(pts, closed=False, t=4):
        cv2.polylines(img, [P_(pts)], closed, 0, t * SS, cv2.LINE_AA)

    def A(pts):                                          # window-local (u right, v down) -> card-top mm
        return np.asarray(pts, float) + [wx, wtop]

    def art(pts, closed=False, t=4):
        line(A(pts), closed, t)

    def arc(c, r, a0, a1, n=40):
        a = np.radians(np.linspace(a0, a1, n))
        return np.column_stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)])

    # --- card furniture (not part of the art box) -------------------------------------------
    # Rev 2.1: the border line runs on the card edge, the middle frame 1/8 in inside it (as on a real card)
    line(rounded_rect(0.14, 0.14, Wc - 0.28, Hc - 0.28, DEFAULT_CARD_R - 0.14), True)
    mi = DEFAULT_MIDDLE_INSET
    line(rounded_rect(mi, mi, Wc - 2 * mi, Hc - 2 * mi, 0), True)
    line(rounded_rect(wx, wtop, ww, wh, 0), True)
    big = cv2.resize(img, (Wp, Hp), interpolation=cv2.INTER_AREA)   # placeholder so text is not supersampled twice
    del big

    # --- the scene, window-local mm (47 x 36) ------------------------------------------------
    rock = np.array([(7, 36), (8.2, 32), (10.5, 29), (13.5, 27), (16, 25), (24, 25), (27, 26.5), (30, 28),
                     (32.5, 31), (34, 36)], float)
    art(rock)
    rock_u = lambda v, seg: np.interp(v, *((rock[seg][::-1, 1], rock[seg][::-1, 0]) if rock[seg][0, 1] > rock[seg][-1, 1]
                                           else (rock[seg][:, 1], rock[seg][:, 0])))
    bl, br, tl, tr = np.array([16.8, 25]), np.array([23.2, 25]), np.array([18.4, 10.5]), np.array([21.6, 10.5])
    art([bl, tl])
    art([br, tr])
    for f in (1 / 3, 2 / 3):
        art([bl + (tl - bl) * f, br + (tr - br) * f])
    # signal mast with a yard arm: the arm is the lower tower band carried on through the tower wall and
    # across the mast, giving two true X junctions (wire on edge cannot cross: one line must end there)
    arm_v = (bl + (tl - bl) / 3)[1]
    art([br + (tr - br) / 3, (30.5, arm_v)])
    art([(26.5, float(np.interp(26.5, [24, 27], [25, 26.5]))), (26.5, 16.4)])
    art([(17.4, 9.0), (22.6, 9.0), (22.6, 10.5), (17.4, 10.5)], True)        # gallery
    art([(18.6, 9.0), (18.6, 5.2), (21.4, 5.2), (21.4, 9.0)])                # lantern room
    art([(17.9, 5.2), (20, 2.4), (22.1, 5.2), (17.9, 5.2)], True)            # roof
    cv2.circle(img, tuple(int(v) for v in P_(A([(20, 1.3)]))[0]), int(0.35 * s * SS), 0, -1, cv2.LINE_AA)  # finial dot
    art(np.vstack([[(19.3, 25)], arc((20, 23.8), 0.7, 180, 360), [(20.7, 25)]]))   # door (too small to fill)
    art(arc((20, 13), 0.55, 0, 360), True)                                   # port-hole (too small to fill)
    # sun with long and short rays
    sc_ = (37.5, 8.5)
    art(arc(sc_, 3.6, 0, 360, 90), True)
    for k in range(8):
        a = math.radians(22.5 + 45 * k)
        d = np.array([math.cos(a), math.sin(a)])
        art([np.array(sc_) + d * 4.8, np.array(sc_) + d * (8.4 if k % 2 == 0 else 6.4)])
    # clouds: union of circles with a flat base

    def cloud(circs, base):
        g = unary_union([Point(c[0], c[1]).buffer(c[2], 32) for c in circs])
        g = g.intersection(Polygon([(-99, -99), (99, -99), (99, base), (-99, base)]))
        art(np.array(g.exterior.coords), True)

    cloud([(5.5, 8.5, 2.0), (8.2, 7.2, 2.6), (11.2, 8.4, 2.1)], 9.6)
    cloud([(41.2, 20.6, 1.3), (43.0, 20.1, 1.7), (44.8, 20.8, 1.1)], 21.6)
    cloud([(4.0, 15.0, 0.75)], 15.4)                                          # tiny puff (too small to fill)
    # horizon: single line on the left, drawn as a DOUBLE line on the right
    art([(0, 27.5), (rock_u(27.5, slice(2, 4)), 27.5)])
    art([(rock_u(27.5, slice(6, 8)), 27.5), (47, 27.5)])
    art([(rock_u(28.05, slice(7, 9)), 28.05), (47, 28.05)])
    # waves; the left one stops 0.4 mm short of the rock (gap to be snapped shut)
    u = np.linspace(0, 8.35, 60)
    art(np.column_stack([u, 31.4 + 0.55 * np.sin(u * 1.7)]))
    u0 = rock_u(32.3, slice(8, 10))
    u = np.linspace(u0, 47, 60)
    art(np.column_stack([u, 32.3 + 0.55 * np.sin((u - u0) * 1.5)]))
    for c in ((3.5, 34.2), (40, 30.4), (42.5, 34.6), (5.5, 29.4)):            # wavelets (too short)
        art(arc(c, 1.1, 215, 325, 12))
    for c in ((26.2, 29.5), (28.0, 31.5), (12.5, 31.5), (14, 33.2)):          # grass ticks on the rock
        art([(c[0], c[1]), (c[0] + 0.5, c[1] - 1.3)])
        art([(c[0] + 0.7, c[1]), (c[0] + 0.9, c[1] - 1.0)])
    for c, r in (((26.0, 3.6), 0.5), ((28.2, 5.9), 0.45)):                     # far birds (too small)
        art(np.vstack([arc((c[0] - r, c[1]), r, 200, 350, 10), arc((c[0] + r, c[1]), r, 190, 340, 10)]))
    art(np.vstack([arc((28.6, 15.2), 1.5, 205, 345, 16), arc((31.6, 15.2), 1.5, 195, 335, 16)]))  # near bird (kept)
    # light beam drawn as an OUTLINED stroke (0.5 mm wide closed band)
    p0, p1 = np.array([17.1, 7.1]), np.array([10.1, 13.7])
    d = (p1 - p0) / np.hypot(*(p1 - p0))
    nrm = np.array([-d[1], d[0]]) * 0.25
    art([p0 + nrm, p1 + nrm, p1 - nrm, p0 - nrm], True)

    img = cv2.resize(img, (Wp, Hp), interpolation=cv2.INTER_AREA)
    # --- clutter outside the art box: text and a text box ------------------------------------
    T = lambda txt, x, y, sz, th=2: cv2.putText(img, txt, (int(x * s), int(y * s)), cv2.FONT_HERSHEY_SIMPLEX, sz, 0, th, cv2.LINE_AA)
    T('LIGHTHOUSE ROCK', wx + 0.5, 7.2, 0.8)
    T('DEMO PATTERN - original generic artwork', wx + 0.5, wtop + wh + 4.0, 0.6)
    cv2.rectangle(img, (int(wx * s), int((wtop + wh + 6) * s)), (int((wx + ww) * s), int((Hc - 8) * s)), 0, 3)
    for i, txt in enumerate(('Wire: 0.3 mm flat, set on edge', 'Cells: sky / sun / sea / rock / tower',
                             'Text and boxes outside the art box', 'must be ignored by the tracer.')):
        T(txt, wx + 1.5, wtop + wh + 11 + i * 5.0, 0.62)
    inset = 0.3
    box = (int(round((wx + inset) * s)), int(round((wtop + inset) * s)),
           int(round((wx + ww - inset) * s)), int(round((wtop + wh - inset) * s)))
    return img, box


# --------------------------------------------------------------------------
# regression checks
# --------------------------------------------------------------------------
def demo_checks(pattern, review, art_box, auto_box):
    """Regression expectations for the built-in lighthouse scene. Prints PASS/FAIL lines and
    returns the process exit code (1 if any check failed).
    art_box: the pixel box the demo was traced with; auto_box: what detect_art_box() found."""
    P, S = pattern.params, pattern.stats
    kinds = {}
    for it in pattern.dropped:
        kinds[it['kind']] = kinds.get(it['kind'], 0) + 1
    W = pattern.wires
    art_cells = review.art_cells
    snapped = pattern.snapped
    checks = [
        ('art cells between 14 and 20', 14 <= len(art_cells) <= 20),
        ('no art cell below min-cell', all(c['area'] >= P.min_cell for c in art_cells)),
        ('double horizon and outlined light beam collapsed to single wires',
         S['collapsed'] + kinds.get('parallel wire', 0) == 2),
        ('roof, lantern, gallery and tower bands survive (>= 6 cells above the rock on the tower axis)',
         sum(1 for c in art_cells if abs(c['at'][0] - (P.window[0] + P.window[2] * 20 / 47.0)) < 1.0) >= 6),
        ('door, port-hole and tiny cloud removed (3 small cells)', kinds.get('small cell', 0) == 3),
        ('short strokes filtered (>= 15 short paths)', kinds.get('short path', 0) >= 15),
        ('finial dot filtered', kinds.get('dot', 0) + kinds.get('short path', 0) >= 16),
        ('wave gap snapped shut and ends butted to the frame', sum(1 for s in snapped if s['to'] == 'frame') >= 6
         and sum(1 for s in snapped if s['to'] == 'wire') >= 1),
        ('point spacing >= 0.3 mm', all(np.hypot(*(np.diff(w, axis=0).T)).min() >= MIN_SPACING - 1e-6 for w in W)),
        ('point budget respected', sum(len(w) for w in W) <= P.max_points),
        ('pins within cap and >= 2.6 mm apart', len(pattern.pins) <= P.max_pins and all(
            np.hypot(*(a - b)) >= 2.6 - 0.011 for i, a in enumerate(pattern.pins) for b in pattern.pins[:i])),
        ('X junctions resolved (2) and no two wires cross except by ending on one another',
         S['crossings_split'] >= 2 and not review.crossings),
        ('no wire shorter than min-len emitted', all(plen(w) >= P.min_len - 0.02 for w in W)),
        ('butted ends stop short in pattern_data.scad, cut list covers every wire',
         len(review.wires) == len(W) and sum(plen(w) for w in pattern.wires_scad) < sum(plen(w) for w in W) - 2.0),
        ('auto-detected art box matches the given one within 4 px',
         auto_box is not None and max(abs(a - b) for a, b in zip(auto_box, art_box)) <= 4),
        ('no wire below min-gap left', review.close_len < 1.0),
    ]
    bad = 0
    print('REGRESSION CHECKS')
    for name, ok in checks:
        print('  [%s] %s' % ('PASS' if ok else 'FAIL', name))
        bad += (not ok)
    return 1 if bad else 0


# --------------------------------------------------------------------------
# Rev 2 test art: the comet-bird (original design; exercises feature-priority simplification)
# --------------------------------------------------------------------------
COMET_BOX = (80, 120, 1155, 873)          # art box in the comet-bird image, px (1075 x 753)
COMET_S = 1075 / 45.4                     # px per design mm (the art box is 45.4 x 31.8 design mm)


def comet_px(pts):
    """design mm (u right, v down, origin = art-box top-left) -> image px"""
    return np.asarray(pts, float) * COMET_S + [COMET_BOX[0], COMET_BOX[1]]


def _bez(p, q, bulge=0.0, n=10):
    """p -> q with a sideways bulge (fraction of the chord): a slightly bowed stroke"""
    p, q = np.asarray(p, float), np.asarray(q, float)
    d = q - p
    c = (p + q) / 2 + np.array([-d[1], d[0]]) * bulge
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * p + 2 * t * (1 - t) * c + t ** 2 * q


def _bowed(pts, bulge=0.06, closed=False):
    pts = [np.asarray(p, float) for p in pts]
    if closed:
        pts = pts + [pts[0]]
    out = [pts[0][None, :]]
    for i, (a, b) in enumerate(zip(pts[:-1], pts[1:])):
        out.append(_bez(a, b, bulge if i % 2 == 0 else -bulge)[1:])
    return np.vstack(out)


def comet_design():
    """The drawing as named strokes in design mm.  Returns (strokes, dots, marks):
    strokes [(name, Nx2 array)], dots [(x, y, r)], marks {name: (x0, y0, x1, y1)} design-mm boxes
    around the signature features (used for --keep in the regression tests)."""
    S, dots = [], []
    add = lambda name, pts: S.append((name, np.asarray(pts, float)))
    body = Point(24, 18.5).buffer(1.0, 48)
    from shapely import affinity
    body = affinity.scale(body, 7.5, 5.6)
    hd = np.array([-1.2, 1.1])                           # head offset (everything on the head moves with it)
    head = Point(33 + hd[0], 11.5 + hd[1]).buffer(3.9, 48)
    fig = body.union(head)
    add('silhouette', np.array(fig.exterior.coords))
    X = body.exterior.intersection(head.exterior)
    throat = max((np.array(g.coords[0]) for g in X.geoms), key=lambda q: q[0])
    # head/body crease (inside the union): the part of the head circle that lies inside the body
    crease = head.exterior.intersection(body)
    for g in getattr(crease, 'geoms', [crease]):
        if g.length > 1.0:
            add('neck crease', np.array(g.coords))
    ell_y = lambda x, sgn: 18.5 + sgn * 5.6 * math.sqrt(max(0.0, 1 - ((x - 24) / 7.5) ** 2))
    # beak, eye
    add('beak', np.array([(36.45, 9.7), (40.4, 12.0), (36.3, 13.7)]) + hd)
    add('beak line', np.array([(36.9, 11.75), (40.4, 12.0)]) + hd)
    a = np.radians(np.linspace(0, 360, 40))
    add('eye', np.column_stack([34.2 + 0.85 * np.cos(a), 10.6 + 0.85 * np.sin(a)]) + hd)
    dots.append((34.35 + hd[0], 10.6 + hd[1], 0.3))
    add('brow', np.array([(33.0, 9.0), (34.4, 8.75), (35.6, 9.3)]) + hd)
    # ---- comet tail flame: outer outline, inner flame, core, dividers, tip cross lines -----
    C = np.array([17.7, 19.4])
    outer = [(17.0, ell_y(17.0, -1)), (9.4, 15.4), (11.4, 18.0), (4.8, 17.6), (8.2, 20.2), (1.6, 23.4), (7.6, 22.6),
             (4.2, 27.6), (9.2, 24.8), (8.6, 30.0), (12.0, 25.8), (13.4, 29.4), (15.0, 24.6), (18.4, ell_y(18.4, 1))]
    O = np.array(outer)
    O[1:-1] = C + (O[1:-1] - C) * 0.56                   # a compact flame: about 9 mm long, cells 0.2 - 3 mm2
    add('tail flame', _bowed(O, 0.05))
    inner = C + (O[1:-1] - C) * 0.60
    i0 = np.array([17.05, 17.6]), np.array([17.75, 21.6])
    add('tail inner', _bowed([i0[0]] + list(inner) + [i0[1]], 0.05))
    core = C + (O[1:-1] - C) * 0.30
    add('tail core', _bowed([np.array([17.35, 18.5])] + list(core[2:-2]) + [np.array([17.45, 20.6])], 0.05))
    for k in (2, 4, 6, 8, 10, 12):                       # valleys: outer -> inner
        add('tail divider', [O[k], C + (O[k] - C) * 0.60])
    for k in (4, 6, 8):
        add('tail divider2', [C + (O[k] - C) * 0.60, C + (O[k] - C) * 0.30])
    for k, f in ((1, 0.62), (3, 0.62), (5, 0.70), (7, 0.62), (9, 0.62), (11, 0.6)):   # small tip cells
        tip, va, vb = O[k], O[k - 1], O[k + 1]
        add('tail tip line', [tip + (va - tip) * (1 - f), tip + (vb - tip) * (1 - f)])
    # a needle spike (too thin to be a cell) on the first tongue
    add('needle', [O[-2] + (O[-1] - O[-2]) * 0.45, (16.9, 24.9), O[-2] + (O[-1] - O[-2]) * 0.70])
    # ---- crest flame on the head (the second, smaller flame) ---------------------------------
    hc = lambda deg: (33 + hd[0] + 3.9 * math.cos(math.radians(deg)), 11.5 + hd[1] + 3.9 * math.sin(math.radians(deg)))
    Cc = np.array(hc(-118)) + [0.2, 0.5]
    crest = [(27.0, 6.3), (29.7, 6.9), (28.3, 2.6), (30.9, 5.5), (32.6, 1.9), (32.9, 5.6), (35.2, 4.6)]
    Kc = np.vstack([[hc(-152)], np.array(crest) + hd, [hc(-80)]])
    add('crest flame', _bowed(Kc, 0.05))
    cin = Cc + (Kc[1:-1] - Cc) * 0.55
    add('crest inner', _bowed([np.array(hc(-140))] + list(cin) + [np.array(hc(-96))], 0.05))
    for k in (2, 4, 6):
        add('crest divider', [Kc[k], Cc + (Kc[k] - Cc) * 0.55])
    for k in (1, 3, 5):
        add('crest tip line', [Kc[k] + (Kc[k - 1] - Kc[k]) * 0.36, Kc[k] + (Kc[k + 1] - Kc[k]) * 0.36])
    # ---- wing: outline, double-line ribs, echo line inside the trailing edge ------------------
    w0, w1 = (26.5, ell_y(26.5, -1)), (17.6, ell_y(17.6, -1))
    lead = np.vstack([_bez(w0, (24.6, 7.6), -0.08), _bez((24.6, 7.6), (21.2, 3.4), -0.06)[1:],
                      _bez((21.2, 3.4), (16.5, 1.6), -0.05)[1:]])
    add('wing leading edge', lead)
    trail_pts = [(16.5, 1.6), (17.7, 5.5), (13.2, 5.3), (16.0, 8.7), (11.6, 10.0), (15.5, 11.8), (13.0, 14.0), w1]
    trail = np.vstack([_bez(trail_pts[i], trail_pts[i + 1], 0.12 if i % 2 == 0 else -0.04)[1:] if i else
                       _bez(trail_pts[i], trail_pts[i + 1], 0.12) for i in range(len(trail_pts) - 1)])
    add('wing trailing edge', trail)
    hub = np.array([23.6, ell_y(23.6, -1)])
    for tip in ((13.2, 5.3), (11.6, 10.0)):
        tip = np.array(tip)
        d = (tip - hub) / np.hypot(*(tip - hub))
        nrm = np.array([-d[1], d[0]]) * 0.26
        add('wing rib', [hub + nrm * 1.6 + d * 0.5, tip + d * -0.9 + nrm])        # double-line rib
        add('wing rib', [hub - nrm * 1.6 + d * 0.5, tip + d * -0.9 - nrm])
    add('wing rib', [hub + [0.9, 0.0], (17.7, 5.5)])
    add('wing rib', [hub - [1.0, -0.15], (16.0, 8.7)])
    from shapely.geometry import LineString as _LS
    echo = np.array(_LS(trail[18:58]).parallel_offset(0.55, 'right').coords)
    add('wing echo', echo if echo[0, 1] < echo[-1, 1] else echo[::-1])
    # ---- belly line, legs, feather ticks ------------------------------------------------------
    add('belly', np.vstack([_bez((20.2, ell_y(20.2, 1)), (25.6, 20.4), 0.10), _bez((25.6, 20.4), throat, 0.08)[1:]]))
    for x in (22.2, 26.4):
        y = ell_y(x, 1)
        add('leg', [(x, y), (x - 0.5, y + 3.3)])
        for dx, dy in ((-1.3, 0.9), (0.1, 1.4), (1.2, 0.8)):
            add('toe', [(x - 0.5, y + 3.3), (x - 0.5 + dx, y + 3.3 + dy)])
    for c in ((22.5, 17.0), (25.0, 16.2), (27.3, 17.3), (21.0, 19.6), (23.6, 19.3)):
        add('feather tick', [(c[0] - 0.5, c[1] - 0.35), (c[0], c[1] + 0.35), (c[0] + 0.5, c[1] - 0.35)])
    # ---- sparks and specks, far from the figure ----------------------------------------------
    for c, r in (((3.4, 11.2), 0.75), ((6.6, 8.9), 0.55), ((2.6, 15.0), 0.45), ((41.5, 26.5), 0.6)):
        star = [(c[0] + (r if k % 2 == 0 else r * 0.38) * math.cos(math.radians(45 * k)),
                 c[1] + (r if k % 2 == 0 else r * 0.38) * math.sin(math.radians(45 * k))) for k in range(8)]
        add('spark', star + star[:1])
    for p, q in (((5.0, 13.0), (5.9, 12.2)), ((8.0, 11.6), (8.5, 10.4)), ((38.5, 28.0), (39.8, 27.6)),
                 ((42.8, 23.5), (43.3, 22.3)), ((40.0, 20.5), (41.6, 20.3))):
        add('speck stroke', [p, q])
    for p in ((4.3, 9.6), (9.6, 12.6), (43.6, 28.6)):
        dots.append((p[0], p[1], 0.22))
    marks = dict(tail_flame=(7.6, 13.2, 19.0, 26.2), crest_flame=(24.7, 2.1, 35.2, 10.0), eye=(31.2, 9.3, 34.8, 13.0),
                 corner=(0.0, 0.0, 10.6, 8.3))
    return S, dots, marks


def make_cometbird_image(clutter=False, line_px=3.5):
    """The comet-bird test drawing as a card-style page (1240 x 1000 px) -> (img, art_box, marks).

    clutter=True adds what broke on real card art: the art box's own border drawn as a rectangle,
    and a card decoration (fan of short lines + small cells) overlapping the upper-left corner.
    marks: {name: [x0, y0, x1, y1]} source-image pixel rectangles around the tail flame, the crest
    flame, the eye and the corner decoration (for --keep / --ignore)."""
    SS = 3
    Wp, Hp = 1240, 1000
    img = np.full((Hp * SS, Wp * SS), 255, np.uint8)
    S, dots, marks = comet_design()
    t = max(1, int(round(line_px * SS)))

    def line(px, closed=False, tt=None):
        cv2.polylines(img, [np.round(np.asarray(px, float) * SS).astype(np.int32)], closed, 0, tt or t, cv2.LINE_AA)

    for _, pts in S:
        line(comet_px(pts))
    for x, y, r in dots:
        c = comet_px([(x, y)])[0] * SS
        cv2.circle(img, (int(c[0]), int(c[1])), int(r * COMET_S * SS), 0, -1, cv2.LINE_AA)
    x0, y0, x1, y1 = COMET_BOX
    if clutter:
        # the art box border: a rectangle whose line straddles the box edge
        line([(x0 + 2, y0 + 2), (x1 - 3, y0 + 2), (x1 - 3, y1 - 3), (x0 + 2, y1 - 3)], True)
        # card decoration centred outside the corner: three arcs and a fan of spokes
        cx, cy = -1.6, -1.8
        arc = lambda r, n=40: np.column_stack([cx + r * np.cos(np.radians(np.linspace(-20, 110, n))),
                                               cy + r * np.sin(np.radians(np.linspace(-20, 110, n)))])
        for r in (5.6, 7.6, 9.4):
            line(comet_px(arc(r)))
        for k, ang in enumerate(range(-10, 105, 10)):
            ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            r0, r1 = (5.6, 9.4) if k % 2 == 0 else (7.6, 11.2)
            line(comet_px([(cx + r0 * ca, cy + r0 * sa), (cx + r1 * ca, cy + r1 * sa)]))
        # card furniture outside the art box
        line([(x0 - 22, y0 - 22), (x1 + 22, y0 - 22), (x1 + 22, y1 + 22), (x0 - 22, y1 + 22)], True, 2 * SS)
    img = cv2.resize(img, (Wp, Hp), interpolation=cv2.INTER_AREA)
    cv2.putText(img, 'COMET-BIRD  -  original test art', (x0, y0 - 45), cv2.FONT_HERSHEY_SIMPLEX, 0.9, 0, 2, cv2.LINE_AA)
    cv2.putText(img, 'Rev 2 feature-priority test%s' % (' (with card clutter)' if clutter else ''),
                (x0, y1 + 70), cv2.FONT_HERSHEY_SIMPLEX, 0.7, 0, 2, cv2.LINE_AA)
    if clutter:                     # text and decoration must not survive outside the page area either
        pass
    px = {k: [int(round(v)) for v in (x0 + m[0] * COMET_S, y0 + m[1] * COMET_S, x0 + m[2] * COMET_S, y0 + m[3] * COMET_S)]
          for k, m in marks.items()}
    return img, COMET_BOX, px


def make_cometbird_mask(clutter=True):
    """A priority mask for the comet-bird: the art image with the two flames and the eye circled in
    green and the corner decoration painted red (what a user would do in a paint program)."""
    img, box, px = make_cometbird_image(clutter)
    m = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    for k in ('tail_flame', 'crest_flame', 'eye'):
        x0, y0, x1, y1 = px[k]
        cv2.ellipse(m, ((x0 + x1) // 2, (y0 + y1) // 2), ((x1 - x0) // 2, (y1 - y0) // 2), 0, 0, 360, (40, 200, 40), 5, cv2.LINE_AA)
    x0, y0, x1, y1 = px['corner']
    cv2.rectangle(m, (x0, y0), (x1, y1), (40, 40, 230), -1)
    return m


def comet_checks(pattern, review, marks_mm=None, keep=False, clutter=False):
    """Regression expectations for the comet-bird.  Returns [(name, ok, detail)].
    marks_mm: {name: (x0, y0, x1, y1)} card-mm boxes of tail_flame / crest_flame / eye / corner
    (see comet_marks_mm); keep: the three features were given as keep regions; clutter: the drawing
    has the art-box border and the corner decoration."""
    from shapely.geometry import LineString, box as sbox
    from . import priority as prio
    from .geom import Net
    P = pattern.params
    cl = pattern.priority.get('classes', {})
    out = []
    out.append(('no two wires cross', not review.crossings, '%d crossing(s)' % len(review.crossings)))
    out.append(('no land below %.2f mm outside junction zones (slot %.2f)' % (P.min_land, P.slot_w),
                not review.lands, '%d thin land(s)' % len(review.lands)))
    sil = cl.get('silhouette', {})
    out.append(('silhouette kept >= 95 %', sil.get('drawn', 0) > 50 and sil.get('kept_pct', 0) >= 95.0,
                '%.1f %% of %.0f mm' % (sil.get('kept_pct', 0), sil.get('drawn', 0))))
    out.append(('every wire has a priority class', len(pattern.wire_class) == len(pattern.wires)
                and set(pattern.wire_class) <= set(prio.CLASSES), ''))
    lines = [LineString(w) for w in pattern.wires]
    if clutter:
        wx, wy, ww, wh = P.window
        rect = pattern.priority.get('art_rect') or (wx, wy, wx + ww, wy + wh)
        edge = sbox(*rect).exterior
        along = sum(l.intersection(edge.buffer(1.5)).length for l in lines)
        out.append(('art box border rectangle removed (no wire runs along the art-box edge)', along < 3.0,
                    '%.1f mm of wire within 1.5 mm of the art-box edge' % along))
        if marks_mm:
            c = sbox(*marks_mm['corner'])
            inside = sum(l.intersection(c).length for l in lines)
            out.append(('corner decoration removed', inside < 0.5, '%.1f mm of wire left in the corner' % inside))
    if keep and marks_mm:
        net = Net(pattern.frames)
        net.renode(list(pattern.wires))
        faces, _ = prio.cell_walls(net)
        from shapely.ops import unary_union
        for name in ('tail_flame', 'crest_flame'):
            b = sbox(*marks_mm[name])
            cells = [f for f in faces if b.contains(f.representative_point()) and f.area < 0.6 * b.area]
            u = unary_union(cells).buffer(0.01, join_style=2).buffer(-0.01, join_style=2) if cells else None
            one = u is not None and u.geom_type == 'Polygon'
            tips = prio.count_tips(u) if u is not None else 0
            out.append(('%s survives as one closed outline with >= 3 tips' % name.replace('_', ' '), one and tips >= 3,
                        '%d cell(s), %d tip(s), %.1f mm2' % (len(cells), tips, u.area if u is not None else 0)))
        b = sbox(*marks_mm['eye'])
        eye = [f for f in faces if b.contains(f.representative_point()) and f.area < 6.0]
        out.append(('eye survives as a closed cell', len(eye) >= 1, '%d cell(s)' % len(eye)))
    return out


def comet_marks_mm(params, art_box=COMET_BOX):
    """The comet-bird's mark rectangles (make_cometbird_image) in card mm, for comet_checks()."""
    P = params.resolved()
    wx, wy, ww, wh = P.window
    bw, bh = art_box[2] - art_box[0], art_box[3] - art_box[1]
    sc = min((ww - 2 * P.margin) / bw, (wh - 2 * P.margin) / bh)
    ox = wx + (ww - bw * sc) / 2
    oy = wy + wh - (wh - bh * sc) / 2
    _, _, px = make_cometbird_image(False)
    out = {}
    for k, (x0, y0, x1, y1) in px.items():
        out[k] = (ox + (x0 - art_box[0]) * sc, oy - (y1 - art_box[1]) * sc, ox + (x1 - art_box[0]) * sc, oy - (y0 - art_box[1]) * sc)
    return out
