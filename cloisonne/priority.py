"""Feature priority: which geometry matters, and what the user said about it.

Every piece of geometry gets one of five classes

    silhouette   outer boundary of the main figure                       (never moved or dropped for size)
    feature      inside a user "keep" region (or an auto-detected one)   (finer thresholds, outline kept)
    structure    wall between two large cells = a major colour boundary
    detail       everything else
    clutter      removed: inside an "ignore" region, the art box's own border line, small groups of
                 strokes cut off by the art-box edge (card decoration)

This module holds the region inputs (rectangles / polygons / painted mask / SVG groups), the
Context that classifies edges and cells while pattern.py cleans the network, the automatic
figure / clutter / border detection, the per-class bookkeeping, and the small rendering helpers
(SVG groups "keep" / "ignore", preview overlay).  It does not print or touch files.
"""
import math

import numpy as np
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import polygonize, unary_union
from shapely.prepared import prep
import shapely

from .model import CloisonneError, fnum
from .geom import is_ring, key, plen

CLASSES = ('silhouette', 'feature', 'structure', 'detail')
RANK = {'clutter': 0, 'detail': 1, 'structure': 2, 'feature': 3, 'silhouette': 4, 'frame': 9}
LEVEL_FACTOR = {1: 1.8, 2: 1.35, 3: 1.0, 4: 0.8, 5: 0.6}      # scales min-cell / min-len of DETAIL + STRUCTURE


# --------------------------------------------------------------------------
# region inputs
# --------------------------------------------------------------------------
def _unit(s):
    s = s.strip()
    for u in ('mm', 'px'):
        if s.lower().startswith(u + ':'):
            return u, s[len(u) + 1:]
    return 'px', s


def parse_rects(text):
    """'X0,Y0,X1,Y1[;X0,Y0,X1,Y1...]', each optionally prefixed 'mm:' -> [{'unit', 'pts'}]"""
    out = []
    for part in str(text).split(';'):
        if not part.strip():
            continue
        unit, body = _unit(part)
        try:
            v = [float(x) for x in body.replace(' ', ',').split(',') if x.strip() != '']
        except ValueError:
            v = []
        if len(v) != 4:
            raise ValueError('a region rectangle is X0,Y0,X1,Y1 (source-image pixels, or mm:X0,Y0,X1,Y1 in card mm); '
                             'separate several with ";"')
        x0, x1 = sorted((v[0], v[2]))
        y0, y1 = sorted((v[1], v[3]))
        out.append(dict(unit=unit, pts=[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]))
    return out


def parse_polys(text):
    """'x,y x,y x,y ...[; ...]' (at least 3 points each, optional 'mm:' prefix) -> [{'unit', 'pts'}]"""
    out = []
    for part in str(text).split(';'):
        if not part.strip():
            continue
        unit, body = _unit(part)
        try:
            v = [float(x) for x in body.replace(',', ' ').split()]
        except ValueError:
            v = []
        if len(v) < 6 or len(v) % 2:
            raise ValueError('a region polygon is "x,y x,y x,y ..." with at least 3 points; separate several with ";"')
        out.append(dict(unit=unit, pts=[[v[i], v[i + 1]] for i in range(0, len(v), 2)]))
    return out


def regions_to_mm(specs, kind, px_to_mm=None, source='option'):
    """PatternParams.keep_regions / ignore_regions -> [{'kind', 'pts' (Nx2 card mm), 'source'}].
    px_to_mm: function mapping source-image pixel coordinates to card mm, or None on the SVG route."""
    out = []
    for r in specs or []:
        pts = np.asarray(r['pts'], float).reshape(-1, 2)
        if r.get('unit', 'px') == 'px':
            if px_to_mm is None:
                raise CloisonneError('error: --%s rectangles in pixels need a traced image; with from-svg give them '
                                     'in card millimetres (mm:X0,Y0,X1,Y1, Y up from the lower-left corner) or draw '
                                     'them in a layer named "%s"' % (kind, kind))
            pts = px_to_mm(pts)
        if len(pts) >= 3 and Polygon(pts).area > 1e-6:
            out.append(dict(kind=kind, pts=pts, source=source))
    return out


def mask_regions(mask_bgr, shape):
    """A painted copy of the art -> (keep polygons, ignore polygons) in pixel coordinates.
    Green-ish pixels mark keep regions, red-ish pixels ignore regions.  A closed outline counts as
    its whole interior, so circling a feature is enough."""
    import cv2
    if mask_bgr is None or mask_bgr.ndim != 3:
        raise CloisonneError('error: --priority-mask must be a colour image (paint green = keep, red = ignore)')
    if tuple(mask_bgr.shape[:2]) != tuple(shape[:2]):
        raise CloisonneError('error: --priority-mask is %d x %d px but the art image is %d x %d px; paint over a '
                             'copy of the art image so the sizes match'
                             % (mask_bgr.shape[1], mask_bgr.shape[0], shape[1], shape[0]))
    b, g, r = (mask_bgr[:, :, i].astype(np.int16) for i in range(3))
    out = []
    for m in ((g - np.maximum(r, b) > 40), (r - np.maximum(g, b) > 40)):
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        polys = []
        for c in cs:
            if cv2.contourArea(c) < 60:
                continue
            c = cv2.approxPolyDP(c, 1.5, True).reshape(-1, 2).astype(float)
            if len(c) >= 3:
                polys.append(c + 0.5)
        out.append(polys)
    return out[0], out[1]


# --------------------------------------------------------------------------
# the art box's own border line (raster)
# --------------------------------------------------------------------------
def remove_border_lines(mask, band_px, min_frac=0.5):
    """Clear a long straight ink line lying within band_px of an edge of the art-box crop (the art
    box's own border, drawn on the card) together with everything outside it.
    Returns (mask, [(side, offset_px)]); the mask is edited in place."""
    import cv2
    H, W = mask.shape
    band_px = int(max(3, min(band_px, H // 6, W // 6)))
    found = []
    for side in ('top', 'bottom', 'left', 'right'):
        horizontal = side in ('top', 'bottom')
        m = mask if horizontal else mask.T
        strip = m[:band_px] if side in ('top', 'left') else m[::-1][:band_px]
        thick = cv2.dilate(np.ascontiguousarray(strip), np.ones((3, 1), np.uint8))   # tolerate a little skew
        cover = thick.sum(axis=1) / float(strip.shape[1])
        rows = np.nonzero(cover >= min_frac)[0]
        if len(rows) == 0:
            continue
        r = int(rows.max()) + 2
        if strip[:min(r + 1, band_px)].sum() >= strip.shape[1] * min_frac:            # a real line, not dilation
            strip[:min(r + 1, band_px)] = 0
            found.append((side, r))
    return mask, found


# --------------------------------------------------------------------------
# the context used while cleaning
# --------------------------------------------------------------------------
class Context:
    """What pattern.py asks while it cleans: classes, per-class thresholds, the figure."""

    def __init__(self, P, regions=(), art_rect=None):
        self.P = P
        self.level = int(min(5, max(1, P.detail_level)))
        self.f = LEVEL_FACTOR[self.level]
        self.regions = [dict(kind=r['kind'], pts=np.asarray(r['pts'], float), source=r.get('source', ''))
                        for r in regions]
        self.keep = []                                    # (index into regions, polygon, prepared)
        self.ignore = []
        for n, r in enumerate(self.regions):
            g = Polygon(r['pts']).buffer(0)
            if g.is_empty:
                continue
            (self.keep if r['kind'] == 'keep' else self.ignore).append((n, g, prep(g)))
        self.art_rect = art_rect
        self.figure = None                                # MultiPolygon / Polygon of the main figure(s)
        self.fig_prep = None
        self.sil = None                                   # thin buffer round the figure's outer boundary
        self.sil_prep = None
        self.min_len = P.min_len * max(self.f, 0.67)      # open strokes outside keep regions
        self.min_len_keep = min(P.min_len, max(2.0, 0.67 * P.min_len))
        self.strength = int(min(3, max(1, getattr(P, 'keep_strength', 2))))
        self.min_cell = max(P.min_cell * self.f, min(P.min_cell_keep, P.min_cell))
        self.min_cell_keep = min(P.min_cell_keep, P.min_cell)
        self.features = {}                                # region index -> log dict
        self.unresolved = []                              # gap conflicts left alone: (d, (x, y), why)
        self.cell_merges = []                             # real cells merged by a dropped boundary
        self.protect = set()                              # vertex keys the final simplification must keep
        self.gap_fixes = 0

    # ---- regions ---------------------------------------------------------------------------
    def add_region(self, r):
        r = dict(kind=r['kind'], pts=np.asarray(r['pts'], float), source=r.get('source', ''))
        g = Polygon(r['pts']).buffer(0)
        if g.is_empty:
            return
        self.regions.append(r)
        (self.keep if r['kind'] == 'keep' else self.ignore).append((len(self.regions) - 1, g, prep(g)))

    def region_of(self, geom):
        """index (into self.regions) of the keep region holding most of `geom`, or -1"""
        if not self.keep:
            return -1
        if geom.geom_type == 'Point':
            for n, g, pg in self.keep:
                if pg.contains(geom):
                    return n
            return -1
        L = geom.length
        for n, g, pg in self.keep:
            if pg.contains(geom) or (pg.intersects(geom) and L > 0 and g.intersection(geom).length > 0.5 * L):
                return n
        return -1

    def region_of_face(self, f):
        if not self.keep:
            return -1
        for n, g, pg in self.keep:
            if pg.contains(f) or (pg.intersects(f) and g.intersection(f).area > 0.5 * f.area):
                return n
        return -1

    def feature_log(self, n):
        return self.features.setdefault(n, dict(region=n, merged=0, cells_before=None, cells_after=None,
                                                tips_before=None, tips_after=None, vertices_removed=0, needles=0,
                                                gap_fixes=0, dropped=0, dropped_len=0.0, events=[]))

    # ---- the figure --------------------------------------------------------------------------
    def update_figure(self, net):
        """Main figure = the largest union of closed art cells (cells closed only by a frame do not
        count), plus any other closed group at least a quarter of its size."""
        faces = list(polygonize([LineString(a) for a in net.art])) if net.art else []
        self.figure = self.fig_prep = self.sil = self.sil_prep = None
        if not faces:
            return
        u = unary_union([f.buffer(1e-4) for f in faces])
        polys = [Polygon(g.exterior) for g in getattr(u, 'geoms', [u]) if g.geom_type == 'Polygon']
        if not polys:
            return
        big = max(p.area for p in polys)
        if big < 4 * self.P.min_cell:
            return
        fig = unary_union([p for p in polys if p.area >= 0.25 * big])
        self.figure = fig
        self.fig_prep = prep(fig.buffer(2e-3))
        self.sil = fig.boundary.buffer(4e-3)
        self.sil_prep = prep(self.sil)

    def in_figure(self, f):
        return self.fig_prep is not None and self.fig_prep.contains(f.representative_point())

    def on_silhouette(self, a):
        if self.sil_prep is None:
            return False
        ls = LineString(a)
        if self.sil_prep.covers(ls):
            return True
        return self.sil_prep.intersects(ls) and self.sil.intersection(ls).length > 0.6 * ls.length

    # ---- classes ---------------------------------------------------------------------------
    def edge_class(self, a, cells=None):
        """(class, keep-region index).  cells: areas of the cells on either side, when known."""
        ls = LineString(a)
        n = self.region_of(ls)
        if self.on_silhouette(a):
            return 'silhouette', n                        # a feature's own outline is silhouette too
        if n >= 0:
            return 'feature', n
        if cells is not None and len(cells) == 2 and min(cells) >= 3 * self.P.min_cell:
            return 'structure', -1
        return 'detail', -1

    def rank(self, a, cells=None):
        return RANK[self.edge_class(a, cells)[0]]

    def min_len_for(self, a, dangling=False):
        """Shortest wire / open stroke allowed for this piece.  In a keep region: the feature's own
        outline may be as short as min_len_keep; inner pieces too at keep-strength 3, min-len at
        strength 2, and at strength 1 (outline only) an inner stroke with a free end always goes."""
        if self.region_of(LineString(a)) >= 0:
            if self.strength >= 3 or is_ring(a) or self.on_silhouette(a):
                return self.min_len_keep
            if self.strength == 1 and dangling:
                return 1e9
            return self.P.min_len
        if self.f > 1.0 and self.on_silhouette(a):
            return self.P.min_len                         # a bolder detail level does not thin out the outline
        return self.min_len

    def min_cell_for(self, f):
        return self.min_cell_keep if self.region_of_face(f) >= 0 else self.min_cell


# --------------------------------------------------------------------------
# cells and their walls
# --------------------------------------------------------------------------
def cell_walls(net):
    """(faces, adj): the planar cells of art + frame, and for every art edge the indices of the
    cells it bounds (two for a wall, one for a line standing inside a cell)."""
    faces = list(polygonize([LineString(a) for a in net.art + net.frame]))
    adj = [[] for _ in net.art]
    if not faces or not net.art:
        return faces, adj
    mids = []
    for a in net.art:
        ls = LineString(a)
        mids.append(ls.interpolate(0.5, normalized=True) if not is_ring(a) else ls.interpolate(0.37, normalized=True))
    tree = shapely.STRtree([f.boundary for f in faces])
    ei, fi = tree.query(mids, predicate='dwithin', distance=2e-3)
    for e, f in zip(ei.tolist(), fi.tolist()):
        adj[e].append(f)
    return faces, adj


def real_cell(f, ctx):
    """A cell that can be filled: at least min-cell in area, and at least half of it survives being
    opened with a disc of diameter min-gap.  The strip between the two lines of a double line, or the
    ring between a flame's outline and its inner line, is not one even where it widens a little."""
    if f.area < ctx.min_cell:
        return False
    r = 0.5 * ctx.P.min_gap                               # a strip narrower than min-gap vanishes entirely
    core = f.buffer(-r)
    return (not core.is_empty) and core.buffer(r).area >= 0.5 * f.area


def separates_cells(i, faces, adj, ctx):
    """The two real cells that art edge i is the wall between, or None."""
    fs = adj[i]
    if len(fs) == 2 and fs[0] != fs[1] and real_cell(faces[fs[0]], ctx) and real_cell(faces[fs[1]], ctx):
        return faces[fs[0]], faces[fs[1]]
    return None


def note_cell_merge(net, ctx, log, edge, why):
    """Call before removing a wall for a reason other than a too-small cell: if it is the only wall
    between two real cells, say so (the report lists it, the fidelity score can use it)."""
    faces, adj = cell_walls(net)
    ls = LineString(edge)
    for i, a in enumerate(net.art):
        if plen(a) > 0.5 and ls.buffer(2e-3).covers(LineString(a)):
            pair = separates_cells(i, faces, adj, ctx)
            if pair:
                c = ls.interpolate(0.5, normalized=True)
                ctx.cell_merges.append(dict(at=[float(c.x), float(c.y)], areas=[float(pair[0].area), float(pair[1].area)],
                                            len=float(ls.length), why=why))
                return True
    return False


def edge_classes(net, ctx):
    """[(class, region)] for every art edge of the network, using the current cells."""
    faces, adj = cell_walls(net)
    return [ctx.edge_class(a, [faces[k].area for k in adj[i]]) for i, a in enumerate(net.art)]


# --------------------------------------------------------------------------
# clutter: ignore regions, a vector duplicate of the art-box border, edge-hugging groups
# --------------------------------------------------------------------------
def clip_ignored(polys, ctx):
    """Cut every polyline at the ignore regions.  Returns (kept polylines, removed pieces)."""
    if not ctx.ignore:
        return polys, []
    ign = unary_union([g for _, g, _ in ctx.ignore])
    pign = prep(ign)
    kept, gone = [], []
    for p in polys:
        if len(p) < 2:
            continue
        ls = LineString(p)
        if not pign.intersects(ls):
            kept.append(p)
            continue
        ring = is_ring(p)
        for geom, dst in ((ls.difference(ign), kept), (ls.intersection(ign), gone)):
            parts = [g for g in getattr(geom, 'geoms', [geom]) if g.geom_type == 'LineString' and g.length > 1e-6]
            if ring and dst is kept and len(parts) > 1:
                m = shapely.line_merge(shapely.MultiLineString(parts))
                parts = [g for g in getattr(m, 'geoms', [m]) if g.geom_type == 'LineString']
            dst += [np.array(g.coords, float) for g in parts]
    return kept, gone


def _rect_sides(rect):
    x0, y0, x1, y1 = rect
    return [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]


def remove_border_duplicate(polys, rects, P, keep_prep=None):
    """Vector twin of remove_border_lines(): stretches of line art running straight and parallel
    within P.border_dup of a side of one of `rects` (the art box, the window frame), which together
    cover at least half of that side at one offset, are the box's own border, not art.
    Returns (polylines, removed pieces, [text])."""
    notes, gone = [], []
    lim = P.border_dup
    for rect in rects:
        if rect is None:
            continue
        for (p0, p1) in _rect_sides(rect):
            p0, p1 = np.array(p0, float), np.array(p1, float)
            side_len = float(np.hypot(*(p1 - p0)))
            if side_len < 1.0:
                continue
            u = (p1 - p0) / side_len
            nrm = np.array([-u[1], u[0]])
            marks = []                                    # (poly index, i0, i1, t0, t1, offset)
            dense = []
            for pi, p in enumerate(polys):
                ls = LineString(p)
                n = max(2, int(math.ceil(ls.length / 0.2)) + 1)
                q = shapely.get_coordinates(shapely.line_interpolate_point(ls, np.linspace(0, ls.length, n)))
                dense.append(q)
                t = (q - p0) @ u
                off = (q - p0) @ nrm
                tang = np.gradient(q, axis=0)
                tang /= np.maximum(np.hypot(tang[:, 0], tang[:, 1]), 1e-9)[:, None]
                ok = (np.abs(off) < lim) & (np.abs(tang @ u) > math.cos(math.radians(10))) & (t > -lim) & (t < side_len + lim)
                i = 0
                while i < n:
                    if not ok[i]:
                        i += 1
                        continue
                    j = i
                    while j + 1 < n and ok[j + 1]:
                        j += 1
                    if abs(t[j] - t[i]) >= 2.0 and np.ptp(off[i:j + 1]) < 0.35:
                        marks.append((pi, i, j, min(t[i], t[j]), max(t[i], t[j]), float(np.median(off[i:j + 1]))))
                    i = j + 1
            if not marks:
                continue
            offs = np.array([m[5] for m in marks])
            best = None
            for o in offs:                                # the offset shared by the most length
                sel = [m for m in marks if abs(m[5] - o) < 0.3]
                cov = _covered([(m[3], m[4]) for m in sel])
                if best is None or cov > best[0]:
                    best = (cov, sel, o)
            cov, sel, o = best
            if cov < 0.5 * side_len:
                continue
            cut = {}
            for m in sel:
                cut.setdefault(m[0], []).append((m[1], m[2]))
            new = []
            for pi, p in enumerate(polys):
                if pi not in cut:
                    new.append(p)
                    continue
                q = dense[pi]
                if keep_prep is not None and keep_prep.intersects(LineString(q)):
                    new.append(p)
                    continue
                dead = np.zeros(len(q), bool)
                for i, j in cut[pi]:
                    dead[i:j + 1] = True
                i = 0
                while i < len(q):
                    j = i
                    while j + 1 < len(q) and dead[j + 1] == dead[i]:
                        j += 1
                    seg = q[max(i - 1, 0):j + 1] if not dead[i] else q[i:j + 1]
                    if len(seg) >= 2:
                        (gone if dead[i] else new).append(np.array(seg, float))
                    i = j + 1
            polys = new
            notes.append('a straight line %.0f mm long, %.2f mm from the %s edge of the art box, is the art box\'s own '
                         'border, not art: removed' % (cov, abs(o), _side_name(u)))
    return polys, gone, notes


def _side_name(u):
    return {(1, 0): 'bottom', (0, 1): 'right', (-1, 0): 'top', (0, -1): 'left'}.get((int(round(u[0])), int(round(u[1]))), 'an')


def _covered(iv):
    iv = sorted(iv)
    tot, end = 0.0, -1e18
    for a, b in iv:
        if b > end:
            tot += b - max(a, end)
            end = b
    return tot


def find_clutter(net, ctx, touch=1.2):
    """Indices of art edges that form small groups of strokes cut off by the art-box edge (a card
    decoration overlapping a corner of the art box).  Needs a dominant main figure to compare with."""
    P = ctx.P
    rect = ctx.art_rect if ctx.art_rect is not None else None
    if rect is None or ctx.figure is None or not net.art:
        return [], []
    box_area = (rect[2] - rect[0]) * (rect[3] - rect[1])
    fig = ctx.figure
    if fig.area < 0.08 * box_area:
        return [], []
    fx0, fy0, fx1, fy1 = fig.bounds
    fig_diag = math.hypot(fx1 - fx0, fy1 - fy0)
    art = net.art
    # connected components (frame nodes do not connect)
    parent = list(range(len(art)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    nodes = {}
    for i, a in enumerate(art):
        for p in (a[0], a[-1]):
            if net.on_frame(p):
                continue
            k = key(p)
            if k in nodes:
                parent[find(i)] = find(nodes[k])
            else:
                nodes[k] = i
    comps = {}
    for i in range(len(art)):
        comps.setdefault(find(i), []).append(i)
    edge = box(*rect).exterior
    figb = fig.buffer(0.05)
    info = []
    for c in comps.values():
        g = unary_union([LineString(art[i]) for i in c])
        x0, y0, x1, y1 = g.bounds
        small = math.hypot(x1 - x0, y1 - y0) < 0.5 * fig_diag and (x1 - x0) * (y1 - y0) < 0.12 * box_area \
            and g.length < 0.6 * fig.boundary.length
        if not small or g.distance(edge) > touch or g.intersects(figb):
            continue
        if any(pg.intersects(g) for _, _, pg in ctx.keep):
            continue
        info.append((c, g))
    if not info:
        return [], []
    # group neighbours (the strokes of one decoration are separate once the border line is gone)
    gp = list(range(len(info)))

    def gfind(x):
        while gp[x] != x:
            gp[x] = gp[gp[x]]
            x = gp[x]
        return x

    for i in range(len(info)):
        for j in range(i):
            if info[i][1].distance(info[j][1]) < 1.6:
                gp[gfind(i)] = gfind(j)
    groups = {}
    for i in range(len(info)):
        groups.setdefault(gfind(i), []).append(i)
    out, notes = [], []
    x0, y0, x1, y1 = rect
    for members in groups.values():
        g = unary_union([info[i][1] for i in members])
        gx0, gy0, gx1, gy1 = g.bounds
        if math.hypot(gx1 - gx0, gy1 - gy0) > 0.5 * fig_diag or (gx1 - gx0) * (gy1 - gy0) > 0.12 * box_area:
            continue
        sides = [gx0 - x0 < touch, y1 - gy1 < touch, x1 - gx1 < touch, gy0 - y0 < touch]     # left, top, right, bottom
        corner = any(sides[k] and sides[(k + 1) % 4] for k in range(4))
        near = g.intersection(edge.buffer(touch))
        touches = len(getattr(near, 'geoms', [near])) if not near.is_empty else 0
        hug = g.intersection(edge.buffer(P.border_dup)).length / max(g.length, 1e-9)
        idx = [e for i in members for e in info[i][0]]
        # one or two strokes ending at the edge are ordinary art (a ray, a wave); a decoration cut
        # off by the box is a cluster of strokes
        if len(idx) < 3 or not (corner or touches >= 3 or hug > 0.5):
            continue
        out += idx
        c = g.centroid
        notes.append('%d stroke(s), %.0f mm, at (%.1f, %.1f) %s the art-box edge and are small beside the main figure: '
                     'treated as card clutter and removed (use --keep to keep them, --no-auto-clutter to switch this off)'
                     % (len(idx), g.length, c.x, c.y,
                        'sit in a corner of' if corner else 'touch' if touches >= 3 else 'run along'))
    return sorted(set(out)), notes


# --------------------------------------------------------------------------
# automatic feature regions (optional)
# --------------------------------------------------------------------------
def auto_feature_regions(net, ctx, min_cells=5):
    """Compact clusters of at least `min_cells` cells smaller than min-cell that touch one another and
    sit on the figure's outline (flames, hands, crests).  Returns region dicts (kind 'keep', source 'auto')."""
    faces, _ = cell_walls(net)
    P = ctx.P
    small = [f for f in faces if f.area < P.min_cell and ctx.in_figure(f) and ctx.region_of_face(f) < 0]
    if len(small) < min_cells or ctx.sil is None:
        return []
    u = unary_union([f.buffer(0.02) for f in small])
    out = []
    for g in getattr(u, 'geoms', [u]):
        n = sum(1 for f in small if g.contains(f.representative_point()))
        if n < min_cells or not g.intersects(ctx.sil):
            continue
        hull = g.convex_hull
        if g.area < 0.35 * hull.area:                     # stringy, not a compact feature
            continue
        out.append(dict(kind='keep', pts=np.array(g.buffer(0.5).simplify(0.3).exterior.coords)[:-1], source='auto'))
    return out


# --------------------------------------------------------------------------
# bookkeeping: drawn / kept per class, tips of a feature
# --------------------------------------------------------------------------
def coverage(edges, wires, reach=0.6):
    """mm of `edges` that still have an output wire within `reach` mm."""
    if not edges:
        return 0.0, 0.0
    tot = sum(plen(a) for a in edges)
    if not wires:
        return tot, 0.0
    w = unary_union([LineString(x) for x in wires])
    kept = 0.0
    for a in edges:
        ls = LineString(a)
        n = max(2, int(math.ceil(ls.length / 0.25)) + 1)
        pts = shapely.line_interpolate_point(ls, np.linspace(0, ls.length, n))
        kept += ls.length * float((shapely.distance(pts, w) <= reach).mean())
    return tot, kept


def count_tips(poly, min_turn=50.0, min_leg=0.5):
    """Sharp outward corners of a polygon outline (flame tongues, claws)."""
    if poly is None or poly.is_empty:
        return 0
    if poly.geom_type != 'Polygon':
        return sum(count_tips(g, min_turn, min_leg) for g in poly.geoms if g.geom_type == 'Polygon')
    c = np.array(shapely.geometry.polygon.orient(poly, 1.0).exterior.coords)[:-1]
    n = len(c)
    if n < 3:
        return 0
    tips = 0
    for i in range(n):
        a, p, b = c[i - 1], c[i], c[(i + 1) % n]
        u, v = p - a, b - p
        l1, l2 = np.hypot(*u), np.hypot(*v)
        if l1 < min_leg or l2 < min_leg:
            continue
        cr = u[0] * v[1] - u[1] * v[0]
        ang = math.degrees(math.atan2(abs(cr), float(np.dot(u, v))))
        if cr > 0 and ang >= min_turn:                    # left turn on a CCW ring = convex corner
            tips += 1
    return tips


def region_cells(net, ctx, n):
    """(cells whose larger part lies in keep region n, their union)"""
    faces, _ = cell_walls(net)
    g = next(gg for k, gg, _ in ctx.keep if k == n)
    cells = [f for f in faces if f.representative_point().within(g) and f.area < 0.6 * g.area + 1e-9
             and g.intersection(f).area > 0.5 * f.area]
    return cells, (unary_union(cells).buffer(0.01, join_style=2).buffer(-0.01, join_style=2) if cells else None)


def classify_wires(wires, frame_rects, ctx):
    """Final wires -> (wire_class, wire_region)."""
    from .geom import Net
    net = Net(frame_rects)
    net.renode(list(wires))
    ctx.update_figure(net)
    faces, adj = cell_walls(net)
    ecls = [ctx.edge_class(a, [faces[k].area for k in adj[i]]) for i, a in enumerate(net.art)]
    elines = [LineString(a) for a in net.art]
    tree = shapely.STRtree(elines) if elines else None
    wc, wr = [], []
    for w in wires:
        ls = LineString(w)
        tally, reg = {}, {}
        if tree is not None:
            for j in tree.query(ls.buffer(0.02)):
                j = int(j)
                L = elines[j].intersection(ls.buffer(0.02)).length
                if L <= 1e-6:
                    continue
                c, r = ecls[j]
                tally[c] = tally.get(c, 0.0) + L
                if r >= 0:
                    reg[r] = reg.get(r, 0.0) + L
        if not tally:
            c, r = ctx.edge_class(w)
            wc.append(c)
            wr.append(r)
            continue
        # a wire is as important as its most important substantial part
        tot = sum(tally.values())
        best = max((c for c in tally if tally[c] >= 0.3 * tot), key=lambda c: RANK[c])
        wc.append(best)
        wr.append(max(reg, key=reg.get) if reg and max(reg.values()) >= 0.3 * tot else -1)
    return wc, wr


CLASS_WEIGHT = {'silhouette': 4.0, 'feature': 3.0, 'structure': 2.0, 'detail': 1.0}


def weighted_kept_pct(classes):
    """Share of the drawn line still present, weighted by priority class (4 / 3 / 2 / 1)."""
    num = sum(CLASS_WEIGHT[c] * classes[c]['kept'] for c in CLASSES if c in classes)
    den = sum(CLASS_WEIGHT[c] * classes[c]['drawn'] for c in CLASSES if c in classes)
    return 100.0 * num / den if den > 0 else 100.0


def class_stats(snapshot, clutter_len, wires, wire_class):
    """snapshot: [(class, edge)] of the drawing before simplification -> {class: {...}}"""
    out = {}
    for c in CLASSES:
        edges = [a for cc, a in snapshot if cc == c]
        tot, kept = coverage(edges, wires)
        ww = [w for w, cc in zip(wires, wire_class) if cc == c]
        out[c] = dict(drawn=round(tot, 2), kept=round(kept, 2), kept_pct=round(100.0 * kept / tot, 1) if tot > 0 else 100.0,
                      wires=len(ww), wire_len=round(sum(plen(w) for w in ww), 2))
    out['clutter'] = dict(drawn=round(clutter_len, 2), kept=0.0, kept_pct=0.0, wires=0, wire_len=0.0)
    return out


def priority_notes(pattern_priority, regions):
    """The per-class table and the per-feature history as report lines."""
    o = []
    cl = pattern_priority.get('classes', {})
    if cl:
        parts = ['%s %.0f of %.0f mm (%.0f %%)' % (c, cl[c]['kept'], cl[c]['drawn'], cl[c]['kept_pct'])
                 for c in CLASSES if cl[c]['drawn'] > 0]
        if cl.get('clutter', {}).get('drawn', 0) > 0:
            parts.append('clutter removed %.0f mm' % cl['clutter']['drawn'])
        o.append('priority (detail level %d, keep strength %d): drawn line still present within 0.6 mm, by class: %s'
                 % (pattern_priority.get('level', 3), pattern_priority.get('keep_strength', 2), '; '.join(parts)))
    for ft in pattern_priority.get('features', []):
        r = regions[ft['region']] if ft['region'] < len(regions) else None
        c = np.asarray(r['pts'], float).mean(axis=0) if r is not None else (0, 0)
        what = []
        if ft.get('cells_before') is not None:
            what.append('cells %d -> %d' % (ft['cells_before'], ft['cells_after']))
        if ft.get('tips_before') is not None:
            what.append('outline tips %d -> %d' % (ft['tips_before'], ft['tips_after']))
        if ft.get('merged'):
            what.append('%d small cell(s) merged into a neighbour' % ft['merged'])
        if ft.get('vertices_removed'):
            what.append('%d outline point(s) smoothed away' % ft['vertices_removed'])
        if ft.get('tips_blunted'):
            what.append('%d tip(s) shortened to open them to 50 deg' % ft['tips_blunted'])
        if ft.get('needles'):
            what.append('%d needle spike(s) turned into a single wire or rounded off' % ft['needles'])
        if ft.get('gap_fixes'):
            what.append('%d close approach(es) resolved' % ft['gap_fixes'])
        if ft.get('dropped'):
            what.append('%d piece(s), %.1f mm, dropped' % (ft['dropped'], ft['dropped_len']))
        o.append('keep region %d%s at (%.1f, %.1f): %s' % (ft['region'], ' (auto)' if r is not None and r.get('source') == 'auto' else '',
                                                           c[0], c[1], '; '.join(what) if what else 'unchanged'))
    return o


# --------------------------------------------------------------------------
# rendering helpers (called from render.py)
# --------------------------------------------------------------------------
def svg_region_groups(pattern):
    """The keep / ignore regions as SVG groups (card mm, Y down), so master_pattern.svg round-trips
    them through from-svg and they can be edited in Inkscape.  '' when there are none."""
    regs = getattr(pattern, 'regions', None) or []
    if not regs:
        return ''
    H = pattern.params.card_size[1]
    o = []
    for kind, col in (('keep', '#18a038'), ('ignore', '#909090')):
        rr = [r for r in regs if r['kind'] == kind and r.get('source') != 'auto']
        if not rr:
            continue
        o.append('  <g id="%s" inkscape:groupmode="layer" inkscape:label="%s" fill="%s" fill-opacity="0.12" stroke="%s" '
                 'stroke-width="0.15"%s>\n' % (kind, kind, col, col, ' stroke-dasharray="0.6,0.4"' if kind == 'ignore' else ''))
        for r in rr:
            o.append('    <polygon points="%s"/>\n' % ' '.join('%s,%s' % (fnum(x), fnum(H - y)) for x, y in np.asarray(r['pts'], float)))
        o.append('  </g>\n')
    return ''.join(o)


CLASS_COLOURS = {'silhouette': '#111111', 'feature': '#0a6a2c', 'structure': '#111111', 'detail': '#4a5568'}


def draw_overlay(ax, pattern, k=1.0, wires=True):
    """Preview overlay: keep regions (green outline), ignore regions (grey hatch), and the wires of
    the feature / detail classes re-drawn in a slightly different ink."""
    regs = getattr(pattern, 'regions', None) or []
    for r in regs:
        p = np.asarray(r['pts'], float)
        p = np.vstack([p, p[:1]])
        if r['kind'] == 'keep':
            ax.plot(p[:, 0], p[:, 1], color='#18a038', lw=1.1, ls='--' if r.get('source') == 'auto' else '-', zorder=7, alpha=0.9)
        else:
            ax.fill(p[:, 0], p[:, 1], fc='none', ec='#8a8a8a', hatch='////', lw=0.9, zorder=7, alpha=0.8)
    wc = getattr(pattern, 'wire_class', None) or []
    if wires and len(wc) == len(pattern.wires):
        P = pattern.params
        for w, c in zip(pattern.wires, wc):
            if c in ('feature', 'detail'):
                ax.plot(w[:, 0], w[:, 1], color=CLASS_COLOURS[c], lw=max(P.wire_t * k, 0.3), solid_joinstyle='round',
                        solid_capstyle='butt', zorder=3.5)
