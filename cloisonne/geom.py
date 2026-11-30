"""Geometry helpers shared by pattern generation, review and rendering.

Polylines are numpy Nx2 float arrays in card millimetres (origin lower-left, Y up).
Nothing here reads or writes files.  `P` is always a model.PatternParams.
"""
import math

import numpy as np
from shapely.geometry import LineString, Point
from shapely.ops import unary_union, linemerge, polygonize
import shapely

GRID = 1e-4            # noding grid, mm
MIN_SPACING = 0.3      # spec: consecutive points >= 0.3 mm apart
SELF_SEP = 2.5         # two points of ONE wire this far apart along it are measured like two wires


# --------------------------------------------------------------------------
# small geometry helpers
# --------------------------------------------------------------------------
def plen(p):
    p = np.asarray(p, float)
    if len(p) < 2:
        return 0.0
    return float(np.hypot(*(np.diff(p, axis=0).T)).sum())


def key(pt):
    return (int(round(float(pt[0]) / GRID)), int(round(float(pt[1]) / GRID)))


def is_ring(a):
    return len(a) > 2 and key(a[0]) == key(a[-1])


def rdp(a, tol):
    if len(a) < 3 or tol <= 0:
        return np.asarray(a, float)
    out = np.array(LineString(a).simplify(tol, preserve_topology=False).coords)
    if len(out) < 2:
        out = np.array([a[0], a[-1]], float)
    if is_ring(a) and len(out) < 4:      # do not let a loop degenerate
        out = np.asarray(a, float)
    return out


def end_dir(a, end, d=0.8):
    """Unit vector pointing from the node at `end` (0=start, 1=finish) into the edge."""
    ls = LineString(a)
    L = ls.length
    d = min(d, L * 0.5) if is_ring(a) else min(d, L)
    if end == 0:
        p, q = np.array(a[0]), np.array(ls.interpolate(d).coords[0])
    else:
        p, q = np.array(a[-1]), np.array(ls.interpolate(L - d).coords[0])
    v = q - p
    n = np.hypot(*v)
    return v / n if n > 1e-9 else np.array([1.0, 0.0])


def rounded_rect(x, y, w, h, r, seg=8):
    """Closed polyline (first point repeated) of a rounded rectangle."""
    r = max(0.0, min(r, w / 2, h / 2))
    if r <= 1e-9:
        return np.array([[x, y], [x + w, y], [x + w, y + h], [x, y + h], [x, y]], float)
    pts = []
    for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                       (x + r, y + h - r, 90), (x + r, y + r, 180)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90.0 * k / seg)
            pts.append([cx + r * math.cos(a), cy + r * math.sin(a)])
    pts.append(pts[0])
    return np.array(pts, float)


def insert_vertex(a, t):
    """Insert point t (assumed on/near polyline a) as a vertex; returns new array."""
    t = np.asarray(t, float)
    if np.min(np.hypot(*(a - t).T)) < 1e-6:
        return a
    best, bi = 1e18, 0
    for i in range(len(a) - 1):
        d = LineString([a[i], a[i + 1]]).distance(Point(t))
        if d < best:
            best, bi = d, i
    return np.vstack([a[:bi + 1], t[None, :], a[bi + 1:]])


def turn_angles(w):
    """Per-vertex (turn angle rad, estimated bend radius mm). Ends = 0 unless closed."""
    w = np.asarray(w, float)
    n = len(w)
    th = np.zeros(n)
    rad = np.full(n, np.inf)
    closed = is_ring(w)
    for i in range(n):
        if i == 0 or i == n - 1:
            if not closed or i == n - 1:
                continue
            a, p, b = w[n - 2], w[0], w[1]
        else:
            a, p, b = w[i - 1], w[i], w[i + 1]
        u, v = p - a, b - p
        l1, l2 = np.hypot(*u), np.hypot(*v)
        if l1 < 1e-9 or l2 < 1e-9:
            continue
        c = float(np.clip(np.dot(u, v) / (l1 * l2), -1, 1))
        t = math.acos(c)
        th[i] = t
        if t > 1e-6:
            rad[i] = min(l1, l2) / (2 * math.sin(t / 2))
    return th, rad


# --------------------------------------------------------------------------
# network: noding, degrees, frames
# --------------------------------------------------------------------------
class Net:
    def __init__(self, frame_rects):
        self.frame_rects = [list(map(float, r)) for r in frame_rects]
        self.frame = [rounded_rect(*r) for r in self.frame_rects]
        if self.frame:
            self.frame_geom = unary_union([LineString(f) for f in self.frame])
            self.frame_buf = self.frame_geom.buffer(2e-3)
        else:
            self.frame_geom = None
            self.frame_buf = None
        self.art = []

    def renode(self, art=None):
        art = self.art if art is None else art
        geoms = [LineString(a) for a in art if len(a) >= 2 and plen(a) > GRID * 2]
        geoms += [LineString(f) for f in self.frame]
        if not geoms:
            self.art = []
            return
        u = shapely.union_all(geoms, grid_size=GRID)
        m = linemerge(u) if u.geom_type == 'MultiLineString' else u
        parts = list(m.geoms) if hasattr(m, 'geoms') else [m]
        art2, fr2 = [], []
        for g in parts:
            if g.is_empty or g.geom_type != 'LineString':
                continue
            arr = np.array(g.coords, float)
            if self.frame_buf is not None and self.frame_buf.covers(g):
                fr2.append(arr)
            else:
                art2.append(arr)
        self.art, self.frame = art2, fr2

    def degrees(self):
        deg = {}
        for a in self.art + self.frame:
            for p in (a[0], a[-1]):
                k = key(p)
                deg[k] = deg.get(k, 0) + 1
        return deg

    def on_frame(self, p):
        return self.frame_geom is not None and self.frame_geom.distance(Point(p)) < 5e-3


def self_distance(xy, s, L, ring=False, sep=SELF_SEP, zone=None):
    """For sample points xy (at arc lengths s) of ONE polyline of length L: distance from each point
    to the nearest sample of the same line that is more than `sep` mm away along it, and that
    sample's index (-1: none).  A hairpin double line or the two sides of a thin spike are as close
    as two separate wires would be; an ordinary bend is not, because its two sides are near along
    the wire as well.  zone: bool per sample, True inside a junction zone at an end of the edge; a
    pair with both points in junction zones is not measured (lands there are the junctions' own)."""
    n = len(s)
    if n < 3 or L <= sep:
        return np.full(n, np.inf), np.full(n, -1, int)
    d = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1])
    ds = np.abs(s[:, None] - s[None, :])
    if ring:
        ds = np.minimum(ds, L - ds)
    d[ds <= sep] = np.inf
    if zone is not None and zone.any():
        d[zone[:, None] & zone[None, :]] = np.inf
    k = np.argmin(d, axis=1)
    m = d[np.arange(n), k]
    return m, np.where(np.isfinite(m), k, -1)


def self_samples(ls, L, ring, e0=0.0, e1=0.0, step=0.25):
    """Sample points of one edge for the same-wire measure: the whole edge (the junction zones at
    its ends matter only for a loop that returns to its own junction).  Returns (s, xy, sd, sk)."""
    lo, hi = (e0, L - e1) if ring else (0.0, L)
    if hi - lo <= SELF_SEP:
        z = np.zeros(0)
        return z, np.zeros((0, 2)), z, np.zeros(0, int)
    s = np.arange(lo, hi + 1e-9, step)
    xy = shapely.get_coordinates(shapely.line_interpolate_point(ls, s))
    zone = None if ring else ((s < e0) | (s > L - e1))
    sd, sk = self_distance(xy, s, L, ring, zone=zone)
    return s, xy, sd, sk


def _unit_tangents(ls, s, h=0.15):
    L = ls.length
    t = shapely.get_coordinates(shapely.line_interpolate_point(ls, np.minimum(s + h, L))) - \
        shapely.get_coordinates(shapely.line_interpolate_point(ls, np.maximum(s - h, 0)))
    return t / np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]


def parallel_stats(net, P):
    """For each art edge: fraction of its (junction-excluded) length running parallel and
    closer than min_gap to another edge, plus the smallest gap seen.

    Rev 2.1: the gap, land and close-run figures (min_d, min_pt, thin, close_len) also cover the
    edge against ITSELF, for points more than SELF_SEP apart along it (a double line traced as
    one hairpin wire, the converging sides of a spike).  `frac`, `n` and `partner` still describe
    other lines only; `self_close` is the mm of the edge running parallel to itself closer than
    min_gap and `self_min` the smallest such distance."""
    art = net.art
    lines = [LineString(a) for a in art] + [LineString(f) for f in net.frame]
    nA = len(art)
    deg = net.degrees()
    tree = shapely.STRtree(lines)
    excl = 1.5 * P.min_gap
    cosal = math.cos(math.radians(30))
    land_thr = P.slot_w + P.min_land
    reach = max(P.min_gap * 1.2, land_thr + 0.3)
    out = []
    for i in range(nA):
        a, ls = art[i], lines[i]
        L = ls.length
        ring = is_ring(a)
        e0 = excl if (deg[key(a[0])] > (2 if ring else 1)) else 0.0
        e1 = excl if (deg[key(a[-1])] > (2 if ring else 1)) else 0.0
        st = dict(frac=0.0, n=0, min_d=np.inf, min_pt=None, partner=None, close_len=0.0, thin=[],
                  self_close=0.0, self_min=np.inf)
        out.append(st)
        # the edge against itself (whole length)
        ss, sxy, sd, sk = self_samples(ls, L, ring, e0, e1)
        if len(ss) and np.isfinite(sd).any():
            k = int(np.argmin(sd))
            st['self_min'] = st['min_d'] = float(sd[k])
            st['min_pt'] = (float(sxy[k, 0]), float(sxy[k, 1]))
            st['thin'] = [(float(sd[q]), (float(sxy[q, 0]), float(sxy[q, 1]))) for q in np.nonzero(sd < land_thr)[0]]
            near = np.nonzero(sd < P.min_gap)[0]
            if len(near):
                tt = _unit_tangents(ls, ss)
                par = np.abs((tt[near] * tt[sk[near]]).sum(axis=1)) > cosal
                st['self_close'] = st['close_len'] = float(par.sum() * 0.25)
            st['n'] = len(ss)
        if L - e0 - e1 < 0.6:
            continue
        s = np.arange(e0, L - e1 + 1e-9, 0.25)
        if len(s) < 3:
            continue
        pts = shapely.line_interpolate_point(ls, s)
        ta = shapely.get_coordinates(shapely.line_interpolate_point(ls, np.minimum(s + 0.15, L))) - \
            shapely.get_coordinates(shapely.line_interpolate_point(ls, np.maximum(s - 0.15, 0)))
        ta /= np.maximum(np.hypot(ta[:, 0], ta[:, 1]), 1e-9)[:, None]
        flagged = np.zeros(len(s), bool)
        mind = np.full(len(s), np.inf)
        votes = {}
        for j in tree.query(ls.buffer(reach)):
            j = int(j)
            if j == i:
                continue
            lj = lines[j]
            d = shapely.distance(pts, lj)
            mind = np.minimum(mind, d)
            close = d < P.min_gap
            if not close.any():
                continue
            sj = shapely.line_locate_point(lj, pts[close])
            tb = shapely.get_coordinates(shapely.line_interpolate_point(lj, np.minimum(sj + 0.15, lj.length))) - \
                shapely.get_coordinates(shapely.line_interpolate_point(lj, np.maximum(sj - 0.15, 0)))
            tb /= np.maximum(np.hypot(tb[:, 0], tb[:, 1]), 1e-9)[:, None]
            al = np.abs((ta[close] * tb).sum(axis=1)) > cosal
            idx = np.nonzero(close)[0][al]
            if len(idx):
                flagged[idx] = True
                votes[j] = votes.get(j, 0) + len(idx)
        st['n'] = len(s)
        st['frac'] = float(flagged.mean())
        st['close_len'] = float(flagged.sum() * 0.25) + st['self_close']
        xy = shapely.get_coordinates(pts)
        k = int(np.argmin(mind))
        if float(mind[k]) < st['min_d']:
            st['min_d'] = float(mind[k])
            st['min_pt'] = tuple(xy[k])
        st['thin'] = st['thin'] + [(float(mind[q]), (float(xy[q, 0]), float(xy[q, 1]))) for q in np.nonzero(mind < land_thr)[0]]
        if votes:
            st['partner'] = max(votes, key=votes.get)
    return out


def faces_of(net):
    return list(polygonize([LineString(a) for a in net.art + net.frame]))


def find_kinks(wires, P):
    kinks = []
    kt = math.radians(P.kink_angle)
    for wi, w in enumerate(wires):
        th, rad = turn_angles(w)
        for i in range(len(w)):
            if th[i] >= math.radians(20) and (rad[i] < P.min_radius or th[i] > kt):
                kinks.append(dict(wire=wi, pt=w[i], turn=math.degrees(th[i]), radius=float(rad[i])))
    return kinks


def analyse_wires(wires, frame_rects, P):
    """Per-wire fabrication data: end conditions, straight/bent/loop, cut length, loading order.
    Used by pattern generation (which ends butt, so which get shortened) and by the review (cut list)."""
    fg = unary_union([LineString(rounded_rect(*r, seg=24)) for r in frame_rects]) if frame_rects else None
    L = [LineString(w) for w in wires]
    tree = shapely.STRtree(L) if L else None
    allow = P.wire_t / 2 + 0.1
    info = []
    for i, w in enumerate(wires):
        closed = is_ring(w)
        ends = []
        if not closed:
            for e in (0, -1):
                pt = Point(w[e])
                if fg is not None and fg.distance(pt) < 0.05:
                    ends.append(('frame', None, False))
                    continue
                hit = None
                for j in tree.query(pt.buffer(0.06)):
                    j = int(j)
                    if j == i or L[j].distance(pt) >= 0.05:
                        continue
                    interior = is_ring(wires[j]) or min(pt.distance(Point(wires[j][0])), pt.distance(Point(wires[j][-1]))) > 0.05
                    if hit is None or (interior and not hit[2]):
                        hit = ('wire', j, interior)
                ends.append(hit if hit else ('free', None, False))
        chord = LineString([w[0], w[-1]])
        dev = 0.0 if closed else max(chord.distance(Point(q)) for q in w)
        kind = 'closed loop' if closed else ('straight' if dev < P.straight_dev else 'bent')
        nb = sum(1 for e in ends if e[0] in ('frame', 'wire'))
        th, _ = turn_angles(w)
        info.append(dict(id=i, closed=closed, ends=ends, kind=kind, dev=dev, length=plen(w), n_butt=nb,
                         cut=plen(w) - nb * allow, bends=int((th > math.radians(P.pin_angle)).sum()),
                         at=(float(w[:, 0].mean()), float(w[:, 1].mean())),
                         deps={e[1] for e in ends if e[0] == 'wire' and e[2]}))
    depth = [0] * len(wires)
    for _ in range(8):                       # longest chain of "ends on the side of"; capped so cycles stop
        for q in info:
            if q['deps']:
                depth[q['id']] = min(8, 1 + max(depth[j] for j in q['deps']))
    for q in info:
        q['depth'] = depth[q['id']]
    order = sorted(info, key=lambda q: (q['depth'], 0 if q['closed'] else 1, -q['length']))
    for n, q in enumerate(order, 1):
        q['order'] = n
    return info


def label_pos(w, off=0.9):
    """A spot just beside the middle of a wire, for its ID number."""
    ls = LineString(w)
    L = ls.length
    m = np.array(ls.interpolate(L / 2).coords[0])
    a = np.array(ls.interpolate(max(L / 2 - 0.3, 0)).coords[0])
    b = np.array(ls.interpolate(min(L / 2 + 0.3, L)).coords[0])
    t = b - a
    n = np.hypot(*t)
    nrm = np.array([-t[1], t[0]]) / n if n > 1e-9 else np.array([0.0, 1.0])
    return m + nrm * off
