"""Manufacturability analysis engine: per-wire metrics, pattern scores, risk hotspots.

    mfg = analyse(pattern, review)          # plain dict, JSON-ready; stored as Review.manufacturability

Pure: no files (apart from reading calibration.json), no printing, arguments not modified.
Every number below is either MEASURED from the pattern geometry or a HEURISTIC built from
measured numbers with the fixed weights in this file.  Nothing here has been calibrated against
bench results; the one real data point is recorded in calibration.json as a comment.

PER-WIRE METRICS (wire_metrics)                                                       measured
    length, cut             formed centre-line length / cut length (from the cut list)
    bends                   vertices turning more than params.pin_angle
    total_turn_deg          sum of |turn| over all vertices
    sharpest_radius         tightest vertex bend radius (same estimate the kink finder uses)
    legs, shortest_leg      arc length between consecutive bends, and from a bend to a wire end
    short_legs              legs under SHORT_LEG_MM
    kinks                   kinks reported by the review on this wire
    kind / stands           straight | bent | closed loop;  self-standing | marginal | leans
    butt_ends, joined_by    own ends that butt something; other wires' ends that butt this wire
    min_land                narrowest wall to a neighbouring groove (centre distance - slot width),
                            junction zones excluded; None when nothing is within CLEAR_REACH mm
    close_len               mm of this wire running parallel closer than params.min_gap
    extent, handling        largest dimension; tweezers-only (< TWEEZERS_MM) | small | fingers | long

TRANSFER RISK per wire, 0-100                                                         heuristic
    Five failure modes, each 0..1, combined as independent risks:
        lean   = L * (0.55 + 0.45 * short)       L = 1 leans, 0.5 marginal, 0 self-standing
        short  = clamp((12 - length) / 9)        short pieces carry little glue line / weight
        free   = 0.15 * free ends                nothing butts the end, so nothing locates it
        grip   = sat(length, 40) * shape * c     shape = 1 closed, else sat(total turn, 180 deg);
                                                 c = 1 closed, 0.8 open (sprung in its groove)
        seat   = sat(kinks, 3)                   kinked wire does not drop to the groove floor
    risk = 100 * (1 - (1 - 0.75 lean)(1 - 0.175 short)(1 - free)(1 - 0.8 grip)(1 - 0.5 seat))
    sat(x, k) = x / (x + k): 0 at 0, 0.5 at k, never reaches 1.

FABRICATION DIFFICULTY per wire, 0-100 (higher = harder)                              heuristic
    sum of weight * factor, factor 0..1; weights sum to 100 (WIRE_WEIGHTS):
        short_legs 20   0.6 * sat(short legs, 2) + 0.4 * clamp((3 - shortest leg) / 3)   [needs a bend]
        kinks      15   sat(kinks, 2)
        transfer   14   transfer risk / 100
        handling   12   1 tweezers-only, falling linearly to 0 at 2 * TWEEZERS_MM
        bends      10   sat(bends, 6)
        fit         8   sat(length, 60) * (1 closed, else sat(total turn, 180 deg)): a long curved
                        shape has to match its groove everywhere
        turning     6   sat(total turn, 360 deg)
        clearance   6   clamp((min_land_required - min_land) / min_land_required)  (overlap = 1)
        radius      5   clamp((1.5 * min_radius - sharpest radius) / (1.5 * min_radius))
        closure     4   1 for a closed loop (the seam has to be closed by hand)
    bands: easy < 20 <= moderate < 40 <= hard < 60 <= very hard

PATTERN SCORES (pattern_scores), each 0-100 with a band A-E and its three largest reasons
    manufacturing   higher = better.   100 - sum of penalty points:
        printability of the jig (45):
            thin lands      16 * sat(sum over thin places of (0.5 + deficit), 4)   deficit = (min_land - land) / min_land
            groove overlaps  8 * sat(places with land <= 0, 3)
            sub-min-gap run  8 * sat(mm of parallel run closer than min-gap, 25)
            minimum gap      3 * clamp((min_gap - smallest gap) / min_gap)
            crossings        7 * sat(crossings, 0.5)
            tiny cells       3 * sat(art cells below min-cell, 3)
        formability (25):  25 * (0.6 * mean wire difficulty + 0.4 * mean of the 3 hardest) / 100
        transfer (30):     30 * (mean of length-weighted and plain mean transfer risk) / 100
        (transfer carries the most weight of any single term because it is the failure the first
        physical build actually showed)
    fidelity        higher = better.
        100 * (0.55 * kept^1.5 + 0.15 * silhouette + 0.15 * (1 - cells merged) + 0.15 * (1 - features))
        kept        kept / drawn line length; weighted SILHOUETTE 4, FEATURE 3, STRUCTURE 2, DETAIL 1
                    when the pattern carries priority classes, plain length otherwise (stated in `basis`)
        silhouette  kept fraction of SILHOUETTE-class length when available, else the ratio of the
                    convex-hull area of the kept wires to that of kept + dropped geometry (a proxy)
        cells merged = small cells opened / (small cells opened + art cells left)
        features    sat(weighted count of dropped / altered items, 12): small cell 1, collapsed
                    outline 0.5, short path / wire 0.5, spur over 1 mm 0.25, gap trim 0.25, other 0.5;
                    a keep region that lost cells or outline tips adds 3 * the fraction lost
    complexity      higher = more complex.
        100 * (0.30 sat(wires, 25) + 0.25 sat(art mm, 450) + 0.20 sat(bends, 60)
               + 0.15 sat(butt joints, 40) + 0.10 sat(art cells, 25))
    assembly        higher = harder.   0.40 * complexity + 0.35 * forming + 0.25 * transfer, where
                    forming and transfer are the two 0-100 aggregates used by the manufacturing score.
        bench time  nominal minutes = time_scale * (setup + frames * minutes_per_frame
                    + wires * minutes_per_wire + bends * seconds_per_bend / 60 + kinks * seconds_per_kink / 60
                    + short legs * seconds_per_short_leg / 60 + art mm * seconds_per_mm / 60
                    + tweezers-only wires * minutes_per_tweezers_wire) + hand-set rework;
                    range = [range_low * (nominal + high-risk wires * minutes_per_hand_set_wire),
                             range_high * (nominal + wires * (1 - first_press_yield) * minutes_per_hand_set_wire)]
                    All constants live in calibration.json.  UNCALIBRATED.
    bands: manufacturing and fidelity (higher = better): A >= 85, B >= 70, C >= 55, D >= 40, E below.
           complexity and assembly (higher = worse):   A < 20, B < 35, C < 50, D < 65, E above.
    A is always the good end.

HOTSPOTS (find_hotspots)
    'run' hotspots: one per stretch where a wire stays closer than min-gap to one neighbour
    (wire or frame) or the land is below min_land.   load = sum over 0.25 mm samples of
    0.25 * (0.5 + deficit) for thin-land samples, 0.25 * 0.15 for the rest, + 2 if grooves overlap.
    'spot' hotspots: kinks (1, or 1.5 above 90 deg), short legs (0.8), junctions (0.25), tiny cells
    (1 below min-cell, 0.5 below 1.5 x), tweezers-only wires (1.5), other leaners at risk (0.8), sprung
    loops (4 * grip), crossings (4), clustered greedily within HOTSPOT_R mm of the densest point.
    severity = 100 * sat(load, 5); severe >= 65, high >= 40.  Hotspots under MIN_SEVERITY are not reported.
"""
import json
import math
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, MultiPoint
import shapely

from .geom import plen, rounded_rect, turn_angles

SHORT_LEG_MM = 1.5        # a leg between bends shorter than this cannot be gripped with pliers
TWEEZERS_MM = 5.0         # a piece whose largest dimension is below this is handled with tweezers only
CLEAR_REACH = 3.0         # neighbours further than this are not looked at for clearance, mm
SAMPLE_STEP = 0.25        # spacing of the clearance / heat samples along a wire, mm
HOTSPOT_R = 4.0           # radius of one 'spot' hotspot, mm
MIN_SEVERITY = 15.0       # hotspots below this severity are not listed
PRIORITY_WEIGHT = {'SILHOUETTE': 4.0, 'FEATURE': 3.0, 'STRUCTURE': 2.0, 'DETAIL': 1.0}
WIRE_WEIGHTS = dict(short_legs=20, kinks=15, transfer=14, handling=12, bends=10, fit=8, turning=6, clearance=6,
                    radius=5, closure=4)
CALIBRATION_FILE = Path(__file__).with_name('calibration.json')
DEFAULT_CALIBRATION = dict(
    time_scale=1.0, setup_minutes=10.0, minutes_per_frame=3.0, minutes_per_wire=0.5, seconds_per_bend=15.0,
    seconds_per_kink=30.0, seconds_per_short_leg=30.0, seconds_per_mm=1.0, minutes_per_tweezers_wire=1.0,
    minutes_per_hand_set_wire=1.5, first_press_yield=0.5, range_low=0.8, range_high=1.5)


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------
def sat(x, k):
    """Saturating map x / (x + k): 0 at 0, 0.5 at x = k, approaches but never reaches 1."""
    x = max(float(x), 0.0)
    return x / (x + float(k))


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, float(x)))


def band(score, higher_is_better=True):
    """Letter band; A is always the good end."""
    if higher_is_better:
        return 'A' if score >= 85 else 'B' if score >= 70 else 'C' if score >= 55 else 'D' if score >= 40 else 'E'
    return 'A' if score < 20 else 'B' if score < 35 else 'C' if score < 50 else 'D' if score < 65 else 'E'


def difficulty_band(score):
    return 'easy' if score < 20 else 'moderate' if score < 40 else 'hard' if score < 60 else 'very hard'


def plain(o):
    """numpy scalars / arrays / tuples / sets -> plain JSON types, recursively."""
    if isinstance(o, dict):
        return {str(k): plain(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [plain(v) for v in o]
    if isinstance(o, np.ndarray):
        return plain(o.tolist())
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        f = float(o)
        return f if math.isfinite(f) else None
    return o


def load_calibration(path=None, overrides=None):
    """The bench-time constants: defaults, then calibration.json, then `overrides`.
    Returns (constants dict, source text).  Unknown or non-numeric keys are ignored."""
    cal = dict(DEFAULT_CALIBRATION)
    src = 'built-in defaults'
    p = Path(path) if path else CALIBRATION_FILE
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
        for k, v in data.items():
            if k in cal and isinstance(v, (int, float)) and not isinstance(v, bool):
                cal[k] = float(v)
        src = p.name
    except (OSError, ValueError):
        if path:
            raise
    for k, v in (overrides or {}).items():
        if k not in cal:
            raise KeyError('unknown calibration constant "%s" (known: %s)' % (k, ', '.join(sorted(cal))))
        cal[k] = float(v)
        src += ' + override'
    return cal, src


def save_calibration(cal, path=None):
    """Write the constants back to calibration.json, keeping its comment keys."""
    p = Path(path) if path else CALIBRATION_FILE
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        data = {}
    data.update({k: cal[k] for k in DEFAULT_CALIBRATION})
    p.write_text(json.dumps(data, indent=1) + '\n', encoding='utf-8')
    return p


def wire_priorities(pattern):
    """Per-wire priority class names (upper case) when the pattern carries them, else None.
    Rev 2 patterns have Pattern.wire_class = ['silhouette' | 'feature' | 'structure' | 'detail', ...]."""
    for attr in ('wire_class', 'wire_priority', 'wire_priorities', 'priorities', 'priority'):
        v = getattr(pattern, attr, None)
        if isinstance(v, (list, tuple)) and len(v) == len(pattern.wires) and len(v):
            out = [str(getattr(x, 'name', x)).upper() for x in v]
            return [x if x in PRIORITY_WEIGHT else 'STRUCTURE' for x in out]
    return None


def priority_classes(pattern):
    """{CLASS: {'drawn': mm, 'kept': mm}} from Pattern.priority['classes'] when present, else {}."""
    pr = getattr(pattern, 'priority', None)
    cl = pr.get('classes') if isinstance(pr, dict) else None
    out = {}
    if isinstance(cl, dict):
        for c, v in cl.items():
            c = str(c).upper()
            if c in PRIORITY_WEIGHT and isinstance(v, dict) and 'drawn' in v and 'kept' in v:
                try:
                    out[c] = dict(drawn=float(v['drawn']), kept=float(v['kept']))
                except (TypeError, ValueError):
                    pass
    return out


def keep_regions(pattern):
    """Keep regions of the pattern as shapely polygons in card mm (empty list when there are none).
    Rev 2 patterns have Pattern.regions = [{'kind': 'keep' | 'ignore', 'pts': Nx2 mm, ...}]."""
    from shapely.geometry import Polygon, box
    out = []
    for r in (getattr(pattern, 'regions', None) or []):
        try:
            if isinstance(r, dict):
                if str(r.get('kind', 'keep')).lower() != 'keep':
                    continue
                r = r.get('pts', r.get('box'))
            a = np.asarray(r, float)
            if a.ndim == 2 and len(a) >= 3:
                g = Polygon(a).buffer(0)
            elif a.size == 4:                                    # x, y, w, h
                a = a.ravel()
                g = box(a[0], a[1], a[0] + a[2], a[1] + a[3])
            else:
                continue
            if not g.is_empty:
                out.append(g)
        except Exception:
            continue
    return out


def _in_keep(pt, regions):
    from shapely.geometry import Point
    q = Point(float(pt[0]), float(pt[1]))
    return any(g.covers(q) for g in regions)


def region_name(pt, P):
    """Where on the card a point is, in words."""
    x0, y0, w, h = P.window
    if not (x0 - 1.0 <= pt[0] <= x0 + w + 1.0 and y0 - 1.0 <= pt[1] <= y0 + h + 1.0):
        return 'outside the art window'
    cx = 'left' if pt[0] < x0 + w / 3.0 else 'right' if pt[0] > x0 + 2 * w / 3.0 else 'centre'
    cy = 'bottom' if pt[1] < y0 + h / 3.0 else 'top' if pt[1] > y0 + 2 * h / 3.0 else 'middle'
    if cx == 'centre' and cy == 'middle':
        return 'centre of the art window'
    return '%s %s of the art window' % (cy, cx)


# --------------------------------------------------------------------------
# clearance samples (measured)
# --------------------------------------------------------------------------
def clearance_samples(pattern, info):
    """For every wire, points every SAMPLE_STEP mm with the distance to the nearest other wire or
    frame.  Returns a list (one per wire) of dicts:
        xy (n, 2), s (n,), d (n,) centre distance (inf = nothing within CLEAR_REACH),
        partner (n,) index of the nearest neighbour (>= number of wires: frame; -1: none),
        par (n,) runs parallel (within 30 deg) and closer than min_gap,
        ok (n,) not inside a junction zone (1.5 * min_gap around a butt joint).
    The method follows geom.parallel_stats (same step, same junction exclusion, same 30 degree
    test) but works on the output wires, so each sample belongs to a wire ID."""
    P = pattern.params
    wires = pattern.wires
    frames = [rounded_rect(*r, seg=24) for r in pattern.frames]
    lines = [LineString(w) for w in wires] + [LineString(f) for f in frames]
    nW = len(wires)
    junc = [[] for _ in wires]
    for q in info:
        i = q['id']
        for e, end in zip((0, -1), q['ends']):
            if end[0] in ('frame', 'wire'):
                junc[i].append(wires[i][e])
                if end[0] == 'wire' and end[1] is not None:
                    junc[end[1]].append(wires[i][e])
    tree = shapely.STRtree(lines) if lines else None
    excl = 1.5 * P.min_gap
    cosal = math.cos(math.radians(30))
    out = []
    for i in range(nW):
        ls = lines[i]
        L = ls.length
        s = np.arange(0.0, L + 1e-9, SAMPLE_STEP) if L >= 2 * SAMPLE_STEP else np.array([0.0, L / 2.0, L])
        pts = shapely.line_interpolate_point(ls, s)
        xy = shapely.get_coordinates(pts)
        ta = shapely.get_coordinates(shapely.line_interpolate_point(ls, np.minimum(s + 0.15, L))) - \
            shapely.get_coordinates(shapely.line_interpolate_point(ls, np.maximum(s - 0.15, 0)))
        ta /= np.maximum(np.hypot(ta[:, 0], ta[:, 1]), 1e-9)[:, None]
        d = np.full(len(s), np.inf)
        partner = np.full(len(s), -1, int)
        par = np.zeros(len(s), bool)
        for j in tree.query(ls.buffer(CLEAR_REACH)):
            j = int(j)
            if j == i:
                continue
            lj = lines[j]
            dj = shapely.distance(pts, lj)
            nearer = dj < d
            d[nearer] = dj[nearer]
            partner[nearer] = j
            close = dj < P.min_gap
            if close.any():
                sj = shapely.line_locate_point(lj, pts[close])
                tb = shapely.get_coordinates(shapely.line_interpolate_point(lj, np.minimum(sj + 0.15, lj.length))) - \
                    shapely.get_coordinates(shapely.line_interpolate_point(lj, np.maximum(sj - 0.15, 0)))
                tb /= np.maximum(np.hypot(tb[:, 0], tb[:, 1]), 1e-9)[:, None]
                idx = np.nonzero(close)[0][np.abs((ta[close] * tb).sum(axis=1)) > cosal]
                par[idx] = True
        d[d > CLEAR_REACH] = np.inf
        partner[~np.isfinite(d)] = -1
        ok = np.ones(len(s), bool)
        for jp in junc[i]:
            ok &= np.hypot(xy[:, 0] - jp[0], xy[:, 1] - jp[1]) > excl
        out.append(dict(xy=xy, s=s, d=d, partner=partner, par=par, ok=ok))
    return out


# --------------------------------------------------------------------------
# per-wire metrics
# --------------------------------------------------------------------------
def _legs(w, bend_idx, closed):
    """Arc lengths between consecutive bend vertices; for an open wire also end -> first bend
    and last bend -> end."""
    seg = np.hypot(*(np.diff(w, axis=0).T))
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    L = float(cum[-1])
    pos = [float(cum[i]) for i in bend_idx]
    if not pos:
        return [L]
    if closed:
        legs = [pos[k + 1] - pos[k] for k in range(len(pos) - 1)]
        legs.append(L - pos[-1] + pos[0])
        return legs
    return [pos[0]] + [pos[k + 1] - pos[k] for k in range(len(pos) - 1)] + [L - pos[-1]]


def _extent(w):
    """Largest dimension of a wire: the diameter of its point set."""
    try:
        h = MultiPoint([tuple(p) for p in w]).convex_hull
        c = np.array(h.exterior.coords if h.geom_type == 'Polygon' else h.coords, float)
    except Exception:
        c = np.asarray(w, float)
    if len(c) < 2:
        return 0.0
    dx = c[:, None, 0] - c[None, :, 0]
    dy = c[:, None, 1] - c[None, :, 1]
    return float(np.hypot(dx, dy).max())


def transfer_risk(length, stands, closed, free_ends, total_turn_deg, kinks):
    """(risk 0-100, dominant mode, components).  See the module docstring for the formula."""
    lean_f = {'leans': 1.0, 'marginal': 0.5}.get(stands, 0.0)
    short = clamp((12.0 - length) / 9.0)
    comp = dict(lean=lean_f * (0.55 + 0.45 * short), short=short, free=0.15 * free_ends,
                grip=sat(length, 40.0) * (1.0 if closed else 0.8 * sat(total_turn_deg, 180.0)),
                seat=sat(kinks, 3.0))
    eff = dict(lean=0.75 * comp['lean'], short=0.175 * comp['short'], free=comp['free'], grip=0.8 * comp['grip'],
               seat=0.5 * comp['seat'])
    keep = 1.0
    for v in eff.values():
        keep *= 1.0 - v
    mode = max(eff, key=eff.get)
    return 100.0 * (1.0 - keep), mode, comp


TRANSFER_MODE_TEXT = dict(
    lean='leans in its groove / may stay behind',
    short='short piece, little glue line',
    free='free ends, nothing locates it',
    grip='sprung shape may grip its groove',
    seat='kinks may stop it seating')


def wire_metrics(pattern, review, samples=None):
    """One dict of metrics per wire (index = wire ID), including 'difficulty' 0-100 and the
    'factors' behind it, largest first."""
    P = pattern.params
    info = review.wires
    if samples is None:
        samples = clearance_samples(pattern, info)
    prio = wire_priorities(pattern)
    wreg = getattr(pattern, 'wire_region', None) or []
    kink_n = {}
    for k in review.kinks:
        kink_n[int(k['wire'])] = kink_n.get(int(k['wire']), 0) + 1
    joined = [0] * len(info)
    for q in info:
        for e in q['ends']:
            if e[0] == 'wire' and e[1] is not None:
                joined[e[1]] += 1
    land_req = P.min_land
    out = []
    for q, w, sm in zip(info, pattern.wires, samples):
        i = q['id']
        closed = bool(q['closed'])
        th, rad = turn_angles(w)
        bend_idx = [int(v) for v in np.nonzero(th > math.radians(P.pin_angle))[0]]
        legs = _legs(w, bend_idx, closed)
        nb = len(bend_idx)
        shortest = float(min(legs))
        n_short = int(sum(1 for v in legs if v < SHORT_LEG_MM)) if nb else 0
        sharp = [float(rad[k]) for k in range(len(w)) if th[k] >= math.radians(20)]
        sharpest = min(sharp) if sharp else None
        total_turn = float(np.degrees(th.sum()))
        length = float(q['length'])
        kind = q['kind']
        if closed:
            stands = 'self-standing'
        elif kind == 'straight':
            stands = 'leans'
        else:
            stands = 'marginal' if q['dev'] < max(2 * P.straight_dev, 0.03 * length) else 'self-standing'
        free_ends = 0 if closed else sum(1 for e in q['ends'] if e[0] == 'free')
        kinks = kink_n.get(i, 0)
        okd = sm['d'][sm['ok']]
        dmin = float(okd.min()) if len(okd) and np.isfinite(okd.min()) else None
        min_land = None if dmin is None else dmin - P.slot_w
        close_len = float((sm['par'] & sm['ok']).sum() * SAMPLE_STEP)
        extent = _extent(w)
        handling = ('tweezers-only' if extent < TWEEZERS_MM else 'small' if extent < 12 else
                    'fingers' if extent < 40 else 'long')
        risk, mode, comp = transfer_risk(length, stands, closed, free_ends, total_turn, kinks)
        rmin = 1.5 * P.min_radius
        f = dict(
            short_legs=(0.6 * sat(n_short, 2) + 0.4 * clamp((3.0 - shortest) / 3.0)) if nb else 0.0,
            kinks=sat(kinks, 2), bends=sat(nb, 6),
            handling=clamp((2 * TWEEZERS_MM - extent) / TWEEZERS_MM),
            transfer=risk / 100.0, turning=sat(total_turn, 360.0),
            radius=clamp((rmin - sharpest) / rmin) if sharpest is not None else 0.0,
            clearance=0.0 if min_land is None else clamp((land_req - min_land) / land_req),
            fit=sat(length, 60.0) * (1.0 if closed else sat(total_turn, 180.0)), closure=1.0 if closed else 0.0)
        pts = {k: WIRE_WEIGHTS[k] * f[k] for k in WIRE_WEIGHTS}
        diff = float(sum(pts.values()))
        factors = [dict(factor=k, points=round(v, 1)) for k, v in sorted(pts.items(), key=lambda kv: -kv[1])
                   if v >= 0.5]
        m = dict(
            id=i, wire_id=pattern.wire_id(i), no=pattern.wire_no(i), kind=kind, closed=closed, length=length, cut=float(q['cut']), bends=nb,
            total_turn_deg=total_turn, sharpest_radius=sharpest, legs=[float(v) for v in legs],
            shortest_leg=shortest, short_legs=n_short, kinks=kinks, stands=stands,
            butt_ends=int(q['n_butt']), free_ends=int(free_ends), joined_by=int(joined[i]),
            min_land=min_land, close_len=close_len, extent=extent, handling=handling,
            transfer_risk=float(risk), transfer_mode=mode, transfer_components=comp,
            difficulty=diff, difficulty_band=difficulty_band(diff), factors=factors,
            at=[float(q['at'][0]), float(q['at'][1])], order=int(q.get('order', i + 1)), depth=int(q.get('depth', 0)))
        if prio is not None:
            m['priority'] = prio[i]
        if len(wreg) == len(info):
            m['in_keep_region'] = bool(wreg[i] is not None and int(wreg[i]) >= 0)
        out.append(m)
    return out


FACTOR_TEXT = dict(short_legs='short legs between bends', kinks='kinks', bends='many bends', handling='small piece',
                   transfer='transfer risk', turning='lots of turning', radius='tight radius',
                   clearance='tight neighbour clearance', fit='long shape to match', closure='closed loop seam')


def factor_words(m, n=3):
    """The largest contributing factors of one wire as short text."""
    return ', '.join('%s %.0f' % (FACTOR_TEXT[f['factor']], f['points']) for f in m['factors'][:n]) or 'nothing notable'


# --------------------------------------------------------------------------
# hotspots
# --------------------------------------------------------------------------
def _single_link(xy, eps):
    """Labels of single-link clusters (points closer than eps are joined)."""
    n = len(xy)
    lab = np.arange(n)
    if n < 2:
        return lab
    d = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1]) < eps
    for _ in range(n):
        new = np.where(d, lab[None, :], n).min(axis=1)
        new = np.minimum(new, lab)
        if (new == lab).all():
            break
        lab = new
    return lab


def _nb_name(j, nW, wires_m):
    return 'wire%d' % wires_m[j]['no'] if j < nW else 'frame%d' % (j - nW)


def _run_hotspots(pattern, samples, wires_m, regions):
    P = pattern.params
    nW = len(pattern.wires)
    land_thr = P.slot_w + P.min_land
    pairs = {}
    for i, sm in enumerate(samples):
        bad = sm['ok'] & (sm['partner'] >= 0) & ((sm['d'] < land_thr) | (sm['par'] & (sm['d'] < P.min_gap)))
        for k in np.nonzero(bad)[0]:
            j = int(sm['partner'][k])
            key = (min(i, j), max(i, j))
            pairs.setdefault(key, []).append((sm['xy'][k, 0], sm['xy'][k, 1], sm['d'][k], i))
    out = []
    for (a, b), rows in sorted(pairs.items()):
        arr = np.array(rows, float)
        lab = _single_link(arr[:, :2], 1.5)
        for g in np.unique(lab):
            r = arr[lab == g]
            per_wire = max(int((r[:, 3] == a).sum()), int((r[:, 3] == b).sum()))
            run_len = per_wire * SAMPLE_STEP
            deficit = np.clip((land_thr - r[:, 2]) / P.min_land, 0.0, 2.0)
            thin = r[:, 2] < land_thr
            # both wires of a pair sample the same stretch: scale so the load is per mm of run
            scale = per_wire / float(len(r))
            load = float((np.where(thin, 0.5 + deficit, 0.15) * SAMPLE_STEP).sum() * scale)
            k = int(np.argmin(r[:, 2]))
            land = float(r[k, 2] - P.slot_w)
            overlap = land <= 0
            if overlap:
                load += 2.0
            at = [float(r[k, 0]), float(r[k, 1])]
            na, nb = _nb_name(a, nW, wires_m), _nb_name(b, nW, wires_m)
            n_thin = int(thin.sum() * scale)
            if overlap:
                cause = 'grooves overlap: %s and %s are %.2f mm apart (centres) over %.1f mm' % (na, nb, land + P.slot_w, run_len)
                kind = 'groove overlap'
            elif n_thin:
                cause = 'thin land %.2f mm (needs %.2f) between %s and %s over %.1f mm' % (land, P.min_land, na, nb, run_len)
                kind = 'thin land'
            else:
                cause = '%s runs parallel to %s closer than min-gap %.2f for %.1f mm (land %.2f mm)' % (na, nb, P.min_gap, run_len, land)
                kind = 'sub-min-gap run'
            if b >= nW:
                wl = float(wires_m[a]['length'])
                if run_len > 0.5 * wl:
                    fix = ('delete wire%d if it is the art-box border or a card remnant (it hugs %s for %.0f %% of its length); '
                           'otherwise move it at least %.2f mm from the frame' % (wires_m[a]['no'], nb, 100 * run_len / wl, P.min_gap))
                else:
                    fix = ('pull wire%d at least %.2f mm away from %s here, or end it on the frame instead of running '
                           'beside it; a larger art window (--window) also gives the room' % (wires_m[a]['no'], P.min_gap, nb))
            else:
                la, lb = wires_m[a]['length'], wires_m[b]['length']
                short_id, long_id = (a, b) if la <= lb else (b, a)
                if run_len > 0.5 * min(la, lb):
                    fix = ('merge these two wires: delete wire%d and let wire%d stand for both lines, or redraw them at '
                           'least %.2f mm apart' % (wires_m[short_id]['no'], wires_m[long_id]['no'], P.min_gap))
                else:
                    fix = ('open this pinch to at least %.2f mm between centres (move wire%d), or enlarge the art '
                           'window so the detail scales up' % (P.min_gap, wires_m[short_id]['no']))
            ws = [v for v in (a, b) if v < nW]
            if regions and _in_keep(at, regions):
                fix += '; this is inside a keep region, so prefer enlarging over deleting'
            out.append(dict(kind=kind, at=at, load=load, wires=ws, cause=cause, fix=fix, run_mm=run_len, land=land,
                            bbox=[float(r[:, 0].min()), float(r[:, 1].min()), float(r[:, 0].max()), float(r[:, 1].max())],
                            counts={kind: 1}))
    return out


SPOT_NOUN = {'kink': ('kink', 'kinks'), 'short leg': ('short leg', 'short legs'), 'junction': ('junction', 'junctions'),
             'tiny cell': ('tiny cell', 'tiny cells'), 'tweezers': ('tweezers-only wire', 'tweezers-only wires'),
             'leaner': ('leaning straight wire', 'leaning straight wires'), 'sprung': ('long sprung loop', 'long sprung loops'),
             'crossing': ('crossing', 'crossings')}
SPOT_LABEL = {'kink': 'kink cluster', 'short leg': 'short legs', 'junction': 'dense junctions', 'tiny cell': 'tiny cells',
              'tweezers': 'tweezers-only wire', 'leaner': 'leaning straight wire', 'sprung': 'sprung loop',
              'crossing': 'wires crossing'}


def _spot_items(pattern, review, wires_m):
    P = pattern.params
    items = []                                    # (x, y, weight, kind, wire id or None)
    for k in review.kinks:
        items.append((float(k['pt'][0]), float(k['pt'][1]), 1.5 if k['turn'] > 90 else 1.0, 'kink', int(k['wire'])))
    seen = set()
    for q in review.wires:
        w = pattern.wires[q['id']]
        for e, end in zip((0, -1), q['ends']):
            if end[0] in ('frame', 'wire'):
                kk = (round(float(w[e][0]), 1), round(float(w[e][1]), 1))
                if kk not in seen:
                    seen.add(kk)
                    items.append((float(w[e][0]), float(w[e][1]), 0.25, 'junction', q['id']))
    for c in review.cells:
        if c['art'] and c['area'] < 1.5 * P.min_cell:
            items.append((float(c['at'][0]), float(c['at'][1]), 1.0 if c['area'] < P.min_cell else 0.5, 'tiny cell', None))
    for c in review.crossings:
        items.append((float(c['at'][0]), float(c['at'][1]), 4.0, 'crossing', int(c['a'])))
    for m in wires_m:
        w = pattern.wires[m['id']]
        mid = np.array(LineString(w).interpolate(0.5, normalized=True).coords[0])
        if m['handling'] == 'tweezers-only':
            items.append((float(mid[0]), float(mid[1]), 1.5, 'tweezers', m['id']))
        elif m['stands'] == 'leans' and m['transfer_risk'] >= 55:
            items.append((float(mid[0]), float(mid[1]), 0.8, 'leaner', m['id']))
        if m['transfer_mode'] == 'grip' and m['transfer_risk'] >= 45:
            items.append((float(mid[0]), float(mid[1]), 4.0 * m['transfer_components']['grip'], 'sprung', m['id']))
        if m['short_legs']:
            th, _ = turn_angles(w)
            bi = [int(v) for v in np.nonzero(th > math.radians(P.pin_angle))[0]]
            seg = np.hypot(*(np.diff(w, axis=0).T))
            cum = np.concatenate([[0.0], np.cumsum(seg)])
            ls = LineString(w)
            pos = [float(cum[i]) for i in bi]
            spans = list(zip(pos[:-1], pos[1:]))
            if not m['closed'] and pos:
                spans = [(0.0, pos[0])] + spans + [(pos[-1], float(cum[-1]))]
            for s0, s1 in spans:
                if s1 - s0 < SHORT_LEG_MM:
                    c = ls.interpolate((s0 + s1) / 2.0).coords[0]
                    items.append((float(c[0]), float(c[1]), 0.8, 'short leg', m['id']))
    return items


def _spot_fix(kind, ws, wires_m, P, kept):
    wtxt = ', '.join('wire%d' % wires_m[v]['no'] for v in ws[:4]) or 'the wires here'
    first = ws[0] if ws else None
    if kind in ('kink', 'short leg'):
        base = ('round these corners: re-run with --smooth, or redraw %s with bends of radius >= %.1f mm and legs '
                '>= %.1f mm' % (wtxt, P.min_radius, SHORT_LEG_MM))
        return base + ('; it is a kept feature, so enlarge it (bigger art window) rather than simplify' if kept else
                       '; if this is a signature feature, mark it as keep and raise its detail (draw it larger)')
    if kind == 'tiny cell':
        return ('enlarge the art window so these cells reach %.1f mm2, or merge them by deleting a shared wall (%s)'
                % (P.min_cell, wtxt))
    if kind == 'junction':
        return ('stagger these junctions at least %.1f mm apart, or let the stems end on one through-wire (%s)'
                % (P.pin_spacing, wtxt))
    if kind == 'tweezers':
        m = wires_m[first] if first is not None else None
        if m is not None and m['butt_ends']:
            return ('merge wire%d into the wire it butts (draw them as one bent wire), or drop it; if it is a signature '
                    'detail, mark as keep and raise detail so it is longer than %.0f mm' % (wires_m[first]['no'], TWEEZERS_MM))
        return 'drop wire%d or redraw it longer than %.0f mm; tweezers-only pieces rarely transfer' % (wires_m[first]['no'] if first is not None else 0, TWEEZERS_MM)
    if kind == 'leaner':
        return ('bow this straight wire (%s): give it at least %.1f mm of curve or a small dog-leg so it stands on edge'
                % (wtxt, 2 * P.straight_dev))
    if kind == 'sprung':
        return ('split %s into two shorter wires that butt, and check it with the drop-out test: a long closed shape '
                'springs against its groove' % wtxt)
    if kind == 'crossing':
        return 'wires cannot cross: split one of %s at the crossing so it ends on the other' % wtxt
    return 'simplify this area'


def _spot_hotspots(pattern, review, wires_m, regions):
    P = pattern.params
    items = _spot_items(pattern, review, wires_m)
    if not items:
        return []
    xy = np.array([[it[0], it[1]] for it in items], float)
    wt = np.array([it[2] for it in items], float)
    free = np.ones(len(items), bool)
    D = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1])
    out = []
    while free.any():
        dens = ((D < HOTSPOT_R) & free[None, :]) @ wt
        dens[~free] = -1.0
        c = int(np.argmax(dens))
        member = np.nonzero((D[c] < HOTSPOT_R) & free)[0]
        free[member] = False
        load = float(wt[member].sum())
        by = {}
        counts = {}
        for k in member:
            by[items[k][3]] = by.get(items[k][3], 0.0) + items[k][2]
            counts[items[k][3]] = counts.get(items[k][3], 0) + 1
        if counts.get('junction', 0) < 3:                 # one or two butt joints are normal, not a problem
            load -= by.pop('junction', 0.0)
            counts.pop('junction', None)
        if not by:
            continue
        kind = max(by, key=by.get)
        ws, kws = [], []                                  # all wires involved; wires of the dominant kind
        for k in sorted(member, key=lambda k: (-wt[k], k)):
            if items[k][3] in by and items[k][4] is not None:
                if items[k][4] not in ws:
                    ws.append(items[k][4])
                if items[k][3] == kind and items[k][4] not in kws:
                    kws.append(items[k][4])
        at = [float(np.average(xy[member, 0], weights=wt[member])), float(np.average(xy[member, 1], weights=wt[member]))]
        cause = ', '.join('%d %s' % (n, SPOT_NOUN[kk][0 if n == 1 else 1])
                          for kk, n in sorted(counts.items(), key=lambda kv: -by[kv[0]]))
        prio = [wires_m[v].get('priority') for v in ws]
        kept = (_in_keep(at, regions) or any(p == 'FEATURE' for p in prio)
                or any(wires_m[v].get('in_keep_region') for v in ws))
        out.append(dict(kind=SPOT_LABEL[kind], at=at, load=load, wires=ws, cause=cause + ' within %.0f mm' % HOTSPOT_R,
                        fix=_spot_fix(kind, kws or ws, wires_m, P, kept), counts=counts,
                        bbox=[float(xy[member, 0].min()), float(xy[member, 1].min()),
                              float(xy[member, 0].max()), float(xy[member, 1].max())]))
    return out


def find_hotspots(pattern, review, wires_m, samples):
    """Ranked list of named risk hotspots (worst first).  See the module docstring."""
    P = pattern.params
    regions = keep_regions(pattern)
    hs = _run_hotspots(pattern, samples, wires_m, regions) + _spot_hotspots(pattern, review, wires_m, regions)
    for h in hs:
        h['severity'] = 100.0 * sat(h['load'], 5.0)
    hs = [h for h in hs if h['severity'] >= MIN_SEVERITY]
    hs.sort(key=lambda h: (-h['severity'], h['at'][0], h['at'][1]))
    for n, h in enumerate(hs, 1):
        h['id'] = n
        h['where'] = region_name(h['at'], P)
        h['name'] = '%s, %s' % (h['kind'], h['where'])
        h['level'] = 'severe' if h['severity'] >= 65 else 'high' if h['severity'] >= 40 else 'moderate'
    return hs


# --------------------------------------------------------------------------
# pattern-level scores
# --------------------------------------------------------------------------
def _top(reasons, n=3):
    r = sorted((x for x in reasons if x['points'] >= 0.05), key=lambda x: -x['points'])[:n]
    return [dict(text=x['text'], points=round(x['points'], 1)) for x in r]


def aggregates(wires_m):
    """(forming 0-100, transfer 0-100) aggregates over all wires."""
    if not wires_m:
        return 0.0, 0.0
    d = sorted((m['difficulty'] for m in wires_m), reverse=True)
    forming = 0.6 * float(np.mean(d)) + 0.4 * float(np.mean(d[:3]))
    L = np.array([m['length'] for m in wires_m])
    r = np.array([m['transfer_risk'] for m in wires_m])
    transfer = 0.5 * float((L * r).sum() / max(L.sum(), 1e-9)) + 0.5 * float(r.mean())
    return forming, transfer


def manufacturing_score(pattern, review, wires_m):
    P = pattern.params
    lands = review.lands
    land_sum = sum(0.5 + clamp((P.min_land - q['land']) / P.min_land, 0, 2) for q in lands)
    overlaps = sum(1 for q in lands if q['land'] <= 0)
    mg = review.min_gap
    tiny = sum(1 for c in review.art_cells if c['area'] < P.min_cell)
    forming, transfer = aggregates(wires_m)
    hardest = sorted(wires_m, key=lambda m: -m['difficulty'])[:3]
    risky = [m for m in wires_m if m['transfer_risk'] >= 50]
    pen = [
        dict(key='thin_lands', points=16 * sat(land_sum, 4),
             text='%d place(s) where the wall between grooves is under %.2f mm%s'
                  % (len(lands), P.min_land, (' (thinnest %.2f mm)' % min(q['land'] for q in lands)) if lands else '')),
        dict(key='overlaps', points=8 * sat(overlaps, 3), text='%d place(s) where two grooves overlap' % overlaps),
        dict(key='close_run', points=8 * sat(review.close_len, 25),
             text='%.1f mm of wire runs parallel closer than min-gap %.2f' % (review.close_len, P.min_gap)),
        dict(key='min_gap', points=3 * (clamp((P.min_gap - mg) / P.min_gap) if mg is not None else 0.0),
             text='smallest gap %s mm against min-gap %.2f' % ('%.2f' % mg if mg is not None else 'n/a', P.min_gap)),
        dict(key='crossings', points=7 * sat(len(review.crossings), 0.5), text='%d wire crossing(s)' % len(review.crossings)),
        dict(key='tiny_cells', points=3 * sat(tiny, 3), text='%d art cell(s) below min-cell %.1f mm2' % (tiny, P.min_cell)),
        dict(key='formability', points=25 * forming / 100.0,
             text='forming effort %.0f/100 (hardest: %s)' % (forming, ', '.join('wire%d %.0f' % (m['no'], m['difficulty'])
                                                                              for m in hardest) or 'none')),
        dict(key='transfer', points=30 * transfer / 100.0,
             text='transfer risk %.0f/100 (%d of %d wires at 50 or more)' % (transfer, len(risky), len(wires_m))),
    ]
    score = 100.0 - sum(p['points'] for p in pen)
    return dict(score=score, band=band(score), higher_is_better=True, reasons=_top(pen),
                components={p['key']: round(-p['points'], 2) for p in pen},
                printability=100.0 - sum(p['points'] for p in pen[:6]) / 0.45,
                forming=forming, transfer=transfer)


FEATURE_COST = {'edited out': 1.0, 'small cell': 1.0, 'thin loop': 0.5, 'short path': 0.5, 'short wire': 0.5, 'parallel wire': 0.5, 'gap': 0.25,
                'degenerate': 0.0}
NON_ART_WORDS = ('border', 'remnant', 'clutter', 'artefact', 'artifact', 'noise', 'speck', 'card', 'frame', 'dot')


def _hull_area(arrs):
    pts = [tuple(p) for a in arrs for p in np.asarray(a, float).reshape(-1, 2)]
    if len(pts) < 3:
        return 0.0
    return float(MultiPoint(pts).convex_hull.area)


def fidelity_score(pattern, review, use_priority=True):
    """Artistic fidelity (module docstring).  use_priority=False ignores priority classes, giving the
    plain-length figure that every pattern can be compared on."""
    S = pattern.stats or {}
    wl = [plen(w) for w in pattern.wires]
    kept_len = float(S.get('kept_len', sum(wl)))
    dropped = list(pattern.dropped or [])
    art_drop = [it for it in dropped if not any(wd in str(it.get('kind', '')).lower() for wd in NON_ART_WORDS)
                and str(it.get('priority', '')).upper() not in ('NOISE', 'CLUTTER', 'NONE_ART')]
    drawn_len = float(S.get('drawn_len', kept_len + sum(plen(it['pts']) for it in art_drop)))
    prio = wire_priorities(pattern) if use_priority else None
    drop_prio = [str(it.get('priority')).upper() for it in art_drop if it.get('priority') is not None]
    by = {}
    basis = 'length'
    if prio is not None:
        for c in PRIORITY_WEIGHT:
            by[c] = dict(kept=float(sum(l for l, p in zip(wl, prio) if p == c)), lost=0.0)
        for it in art_drop:
            c = str(it.get('priority', '')).upper()
            if c in by and it.get('kind') != 'thin loop':
                by[c]['lost'] += plen(it['pts'])
        pc = priority_classes(pattern)
        for c, v in pc.items():
            by[c] = dict(kept=v['kept'], lost=max(0.0, v['drawn'] - v['kept']))
        have_lost = bool(pc) or bool(drop_prio) or any(v['lost'] > 0 for v in by.values())
        num = sum(PRIORITY_WEIGHT[c] * v['kept'] for c, v in by.items())
        den = sum(PRIORITY_WEIGHT[c] * (v['kept'] + v['lost']) for c, v in by.items())
        if have_lost and den > 0:
            kept_frac = num / den
            basis = 'priority-weighted length (SILHOUETTE 4, FEATURE 3, STRUCTURE 2, DETAIL 1)'
        else:
            kept_frac = kept_len / drawn_len if drawn_len > 0 else 1.0
            basis = ('length (wires carry priority classes but the dropped geometry does not, so the kept share '
                     'cannot be weighted)')
    else:
        kept_frac = kept_len / drawn_len if drawn_len > 0 else 1.0
        basis = 'length (no priority classes in this pattern: every mm of line counts the same)'
    kept_frac = clamp(kept_frac)
    ref = getattr(pattern, 'fidelity_reference', None)
    if ref:
        basis += '; reference: %s' % ref
    elif 'svg' in str(getattr(pattern, 'source', '')).lower()[:12]:
        basis += '; the reference is the SVG that was given, not the artwork it was first traced from'
    sil_basis = 'convex-hull area of kept wires / kept + dropped geometry (proxy)'
    sv = by.get('SILHOUETTE')
    if sv and (sv['kept'] + sv['lost']) > 0 and (priority_classes(pattern) or drop_prio or sv['lost'] > 0):
        sil = sv['kept'] / (sv['kept'] + sv['lost'])
        sil_basis = 'kept share of SILHOUETTE-class length'
    else:
        a_all = _hull_area(list(pattern.wires) + [it['pts'] for it in art_drop])
        sil = clamp(_hull_area(pattern.wires) / a_all) if a_all > 0 else 1.0
    merged = sum(1 for it in art_drop if it.get('kind') == 'small cell')
    cells_left = len(review.art_cells)
    merged_frac = merged / float(merged + cells_left) if (merged + cells_left) else 0.0
    feat = 0.0
    n_alt = 0
    kinds = {}
    for it in art_drop:
        k = it.get('kind', '')
        if k == 'spur':
            c = 0.25 if plen(it['pts']) >= 1.0 else 0.0
        else:
            c = FEATURE_COST.get(k, 0.5)
        if c > 0:
            c *= PRIORITY_WEIGHT.get(str(it.get('priority', '')).upper(), 2.0) / 2.0
            feat += c
            n_alt += 1
            kinds[k] = kinds.get(k, 0) + 1
    keep_txt = ''
    pr = getattr(pattern, 'priority', None)
    feats = pr.get('features') if isinstance(pr, dict) else None
    if isinstance(feats, list) and feats:                 # Rev 2 keep regions: how much of each survived
        hurt = 0
        for ft in feats:
            if not isinstance(ft, dict):
                continue
            loss = 0.0
            for b, a in (('cells_before', 'cells_after'), ('tips_before', 'tips_after')):
                if ft.get(b) and ft.get(a) is not None:
                    loss = max(loss, clamp((ft[b] - ft[a]) / float(ft[b])))
            if loss > 0:
                hurt += 1
                feat += PRIORITY_WEIGHT['FEATURE'] * loss
        keep_txt = '; %d of %d keep feature(s) lost cells or outline tips' % (hurt, len(feats))
    feat_pen = sat(feat, 12.0)
    parts = [
        dict(key='kept', points=55 * (1 - kept_frac ** 1.5),
             text=('%.0f %% of the drawn line kept, weighted by priority class (plain length: %.0f %%, %.0f of %.0f mm)'
                   if basis.startswith('priority') else '%.0f %% of the drawn line length was kept (%.0f of %.0f mm)')
                  % ((100 * kept_frac,) * basis.startswith('priority')
                     + (100 * kept_len / drawn_len if drawn_len else 100, kept_len, drawn_len))),
        dict(key='silhouette', points=15 * (1 - sil), text='silhouette retention %.0f %%' % (100 * sil)),
        dict(key='cells_merged', points=15 * merged_frac,
             text='%d small cell(s) opened into their neighbours (%d art cells left)' % (merged, cells_left)),
        dict(key='features', points=15 * feat_pen,
             text='%d drawn feature(s) dropped or altered (%s)'
                  % (n_alt, ', '.join('%s x%d' % kv for kv in sorted(kinds.items(), key=lambda kv: -kv[1])) or 'none') + keep_txt),
    ]
    score = 100.0 - sum(p['points'] for p in parts)
    return dict(score=score, band=band(score), higher_is_better=True, reasons=_top(parts),
                components={p['key']: round(-p['points'], 2) for p in parts},
                basis=basis, silhouette_basis=sil_basis, priority_data=prio is not None,
                kept_fraction=kept_frac, silhouette=sil, cells_merged=merged, features_altered=n_alt,
                by_priority=by or None)


def complexity_score(pattern, review, wires_m):
    n = len(wires_m)
    L = float(review.totals.get('art_len', sum(m['length'] for m in wires_m)))
    bends = sum(m['bends'] for m in wires_m)
    joints = sum(m['butt_ends'] for m in wires_m)
    cells = len(review.art_cells)
    parts = [
        dict(key='wires', points=30 * sat(n, 25), text='%d art wires' % n),
        dict(key='length', points=25 * sat(L, 450), text='%.0f mm of art wire' % L),
        dict(key='bends', points=20 * sat(bends, 60), text='%d bends' % bends),
        dict(key='joints', points=15 * sat(joints, 40), text='%d butt joints' % joints),
        dict(key='cells', points=10 * sat(cells, 25), text='%d art cells to fill' % cells),
    ]
    score = float(sum(p['points'] for p in parts))
    return dict(score=score, band=band(score, False), higher_is_better=False, reasons=_top(parts),
                components={p['key']: round(p['points'], 2) for p in parts},
                counts=dict(wires=n, art_mm=L, bends=bends, joints=joints, cells=cells))


def assembly_score(pattern, review, wires_m, complexity, forming, transfer, cal, cal_source):
    n = len(wires_m)
    L = float(review.totals.get('art_len', 0.0))
    bends = sum(m['bends'] for m in wires_m)
    kinks = sum(m['kinks'] for m in wires_m)
    shorts = sum(m['short_legs'] for m in wires_m)
    tweez = sum(1 for m in wires_m if m['handling'] == 'tweezers-only')
    risky = sum(1 for m in wires_m if m['transfer_risk'] >= 50)
    nf = len(pattern.frames)
    br = dict(setup=cal['setup_minutes'], frames=nf * cal['minutes_per_frame'], wires=n * cal['minutes_per_wire'],
              bends=bends * cal['seconds_per_bend'] / 60.0, kinks=kinks * cal['seconds_per_kink'] / 60.0,
              short_legs=shorts * cal['seconds_per_short_leg'] / 60.0, length=L * cal['seconds_per_mm'] / 60.0,
              tweezers=tweez * cal['minutes_per_tweezers_wire'])
    br = {k: cal['time_scale'] * v for k, v in br.items()}
    nominal = sum(br.values())
    rework_lo = risky * cal['minutes_per_hand_set_wire']
    rework_hi = max(risky, n * (1.0 - cal['first_press_yield'])) * cal['minutes_per_hand_set_wire']
    lo = cal['range_low'] * (nominal + rework_lo)
    hi = cal['range_high'] * (nominal + rework_hi)
    parts = [
        dict(key='complexity', points=0.40 * complexity, text='complexity %.0f/100' % complexity),
        dict(key='forming', points=0.35 * forming, text='forming effort %.0f/100 (%d bends, %d kinks, %d short legs)'
                                                         % (forming, bends, kinks, shorts)),
        dict(key='transfer', points=0.25 * transfer, text='transfer risk %.0f/100 (%d wires likely to need setting by hand, '
                                                           '%d tweezers-only)' % (transfer, risky, tweez)),
    ]
    score = float(sum(p['points'] for p in parts))
    return dict(score=score, band=band(score, False), higher_is_better=False, reasons=_top(parts),
                components={p['key']: round(p['points'], 2) for p in parts},
                minutes=dict(low=lo, high=hi, nominal=nominal, breakdown=br, rework_low=rework_lo, rework_high=rework_hi,
                             excludes='glue cure (45-60 min under weight) and enamel filling'),
                hand_set_wires=dict(low=risky, high=int(math.ceil(max(risky, n * (1.0 - cal['first_press_yield']))))),
                calibrated=False, calibration=dict(cal), calibration_source=cal_source,
                note='UNCALIBRATED HEURISTIC: constants in cloisonne/calibration.json are guesses; time one real '
                     'build and tune them (cmp.py review DIR --timed-minutes N).')


PRINT_KINDS = ('groove overlap', 'thin land', 'sub-min-gap run', 'wires crossing')


def verdict(pattern, review, scores, wires_m, hotspots):
    """go / go with care / fix first, with the reason and the list of things to fix."""
    P = pattern.params
    m = scores['manufacturing']
    fix = []
    overlaps = [q for q in review.lands if q['land'] <= 0]
    if review.crossings:
        fix.append('%d wire crossing(s): wire on edge cannot cross' % len(review.crossings))
    if overlaps:
        fix.append('%d place(s) where grooves overlap (land <= 0): the jig cannot hold those wires apart' % len(overlaps))
    severe = [h for h in hotspots if h['severity'] >= 65 and h['kind'] in PRINT_KINDS]
    if severe:
        fix.append('%d severe jig-printability hotspot(s): %s' % (len(severe), '; '.join('H%d %s' % (h['id'], h['kind']) for h in severe[:3])))
    risky = [w for w in wires_m if w['transfer_risk'] >= 50]
    if m['transfer'] >= 70:
        fix.append('transfer risk %.0f/100: %d of %d wires are likely to stay in the jig or lean (short, straight, '
                   'loose pieces); join or lengthen them' % (m['transfer'], len(risky), len(wires_m)))
    if m['score'] < 55:
        fix.append('manufacturing score %.0f is below 55' % m['score'])
    if fix:
        return dict(decision='FIX FIRST', reason=fix[0], items=fix)
    care = []
    if review.lands:
        care.append('%d thin land(s) under %.2f mm may not print cleanly' % (len(review.lands), P.min_land))
    vh = [w for w in wires_m if w['difficulty'] >= 60]
    if vh:
        care.append('%d very hard wire(s): %s' % (len(vh), ', '.join('wire%d' % w['no'] for w in vh[:5])))
    if m['transfer'] >= 45:
        care.append('transfer risk %.0f/100: expect to set about %d of %d wires by hand after the first press'
                    % (m['transfer'], len(risky), len(wires_m)))
    if m['score'] < 70:
        care.append('manufacturing score %.0f is below 70' % m['score'])
    high = [h for h in hotspots if h['severity'] >= 40]
    if high:
        care.append('%d high-severity hotspot(s): %s' % (len(high), '; '.join('H%d %s' % (h['id'], h['kind']) for h in high[:3])))
    if care:
        return dict(decision='GO WITH CARE', reason=care[0], items=care)
    return dict(decision='GO', reason='no crossing, no thin land, no severe hotspot; manufacturing score %.0f' % m['score'],
                items=[])


# --------------------------------------------------------------------------
# heat points
# --------------------------------------------------------------------------
HEAT_FULL_SCALE = 0.55     # difficulty density (weight per mm2 after smoothing) drawn as the darkest colour
HEAT_SIGMA = 1.6           # smoothing radius of the heat map, mm


def heat_points(pattern, review, wires_m, samples):
    """Weighted points for the difficulty heat map: (xy (n, 2), weight (n,)).
    Every 0.25 mm wire sample carries 0.25 * (0.6 * difficulty/100 + 0.4 * transfer risk/100
    + 0.6 * land deficit + 0.15 if in a sub-min-gap run); kinks add 1.0, short legs 0.8,
    tiny cells 1.0 / 0.5, crossings 4 at their own position."""
    P = pattern.params
    land_thr = P.slot_w + P.min_land
    xs, ws = [], []
    for m, sm in zip(wires_m, samples):
        base = 0.6 * m['difficulty'] / 100.0 + 0.4 * m['transfer_risk'] / 100.0
        d = np.where(np.isfinite(sm['d']), sm['d'], 99.0)
        deficit = np.where(sm['ok'], np.clip((land_thr - d) / P.min_land, 0.0, 2.0), 0.0)
        w = SAMPLE_STEP * (base + 0.6 * deficit + 0.15 * (sm['par'] & sm['ok']))
        xs.append(sm['xy'])
        ws.append(w)
    for it in _spot_items(pattern, review, wires_m):
        if it[3] in ('kink', 'short leg', 'tiny cell', 'crossing'):
            xs.append(np.array([[it[0], it[1]]]))
            ws.append(np.array([it[2]]))
    if not xs:
        return np.zeros((0, 2)), np.zeros(0)
    return np.vstack(xs), np.concatenate(ws)


def heat_grid(xy, wt, extent, px_per_mm=8.0, sigma=HEAT_SIGMA):
    """Kernel density of the heat points on a raster: (grid rows top-down, 0..1 after dividing by
    HEAT_FULL_SCALE and clipping).  extent = (x0, x1, y0, y1) in card mm."""
    import cv2
    x0, x1, y0, y1 = extent
    nx = max(2, int(round((x1 - x0) * px_per_mm)))
    ny = max(2, int(round((y1 - y0) * px_per_mm)))
    g = np.zeros((ny, nx), np.float64)
    if len(xy):
        ix = np.floor((xy[:, 0] - x0) * px_per_mm).astype(int)
        iy = np.floor((y1 - xy[:, 1]) * px_per_mm).astype(int)
        okm = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
        np.add.at(g, (iy[okm], ix[okm]), wt[okm] * px_per_mm * px_per_mm)      # weight per mm2
        g = cv2.GaussianBlur(g, (0, 0), sigma * px_per_mm, borderType=cv2.BORDER_CONSTANT)
    return np.clip(g / HEAT_FULL_SCALE, 0.0, 1.0)


# --------------------------------------------------------------------------
# the whole analysis
# --------------------------------------------------------------------------
def analyse(pattern, review, calibration=None, calibration_path=None):
    """Pattern + Review -> the manufacturability dict (JSON-ready):
        scores {manufacturing, fidelity, complexity, assembly}, wires [...], ranking [ids, hardest
        first], hotspots [...], verdict {decision, reason, items}.
    calibration: overrides for the bench-time constants, e.g. {'minutes_per_wire': 0.8}."""
    cal, cal_src = load_calibration(calibration_path, calibration)
    samples = clearance_samples(pattern, review.wires)
    wires_m = wire_metrics(pattern, review, samples)
    hotspots = find_hotspots(pattern, review, wires_m, samples)
    man = manufacturing_score(pattern, review, wires_m)
    fid = fidelity_score(pattern, review)
    fid['length_basis_score'] = (fidelity_score(pattern, review, use_priority=False)['score']
                                 if fid['basis'].startswith('priority') else fid['score'])
    cpx = complexity_score(pattern, review, wires_m)
    asm = assembly_score(pattern, review, wires_m, cpx['score'], man['forming'], man['transfer'], cal, cal_src)
    scores = dict(manufacturing=man, fidelity=fid, complexity=cpx, assembly=asm)
    for sc in scores.values():                 # band of the number as printed, so 84.8 reads '85 A'
        sc['band'] = band(round(sc['score']), sc['higher_is_better'])
    ranking = [m['id'] for m in sorted(wires_m, key=lambda m: (-m['difficulty'], m['id']))]
    for rank, i in enumerate(ranking, 1):
        wires_m[i]['rank'] = rank
    return plain(dict(
        schema=1,
        note='Scores are heuristics built from measured geometry with fixed, documented weights '
             '(cloisonne/scoring.py). They rank and compare patterns; they are not calibrated to bench results.',
        scores=scores, wires=wires_m, ranking=ranking, hotspots=hotspots,
        verdict=verdict(pattern, review, scores, wires_m, hotspots),
        priority_data=wire_priorities(pattern) is not None))


def score_rows(mfg):
    """[(label, text, number or None, sense)] for the before/after table; sense +1 = higher is
    better, -1 = lower is better, 0 = not comparable."""
    s = mfg['scores']
    t = s['assembly']['minutes']
    hs = mfg['hotspots']
    top = mfg['wires'][mfg['ranking'][0]] if mfg['ranking'] else None
    m, f, c, a = s['manufacturing'], s['fidelity'], s['complexity'], s['assembly']
    return [('manufacturing score', '%.0f %s' % (m['score'], m['band']), m['score'], 1),
            ('  jig printability', '%.0f' % m['printability'], m['printability'], 1),
            ('  forming effort', '%.0f' % m['forming'], m['forming'], -1),
            ('  transfer risk', '%.0f' % m['transfer'], m['transfer'], -1),
            ('artistic fidelity', '%.0f %s' % (f['score'], f['band']), f['score'], 1),
            ('  by plain length', '%.0f' % f['length_basis_score'], f['length_basis_score'], 1),
            ('complexity', '%.0f %s' % (c['score'], c['band']), c['score'], -1),
            ('assembly difficulty', '%.0f %s' % (a['score'], a['band']), a['score'], -1),
            ('bench time, min (uncal.)', '%.0f-%.0f' % (t['low'], t['high']), 0.5 * (t['low'] + t['high']), -1),
            ('art wires', '%d' % len(mfg['wires']), len(mfg['wires']), 0),
            ('hotspots', '%d' % len(hs), len(hs), -1),
            ('worst hotspot severity', '%.0f' % (hs[0]['severity'] if hs else 0), hs[0]['severity'] if hs else 0.0, -1),
            ('hardest wire', 'wire%d %.0f' % (top['no'], top['difficulty']) if top else 'n/a',
             top['difficulty'] if top else None, -1),
            ('verdict', mfg['verdict']['decision'], None, 0)]
