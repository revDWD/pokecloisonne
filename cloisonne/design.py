"""The design graph: a Pattern seen as cells, walls and junctions (M1: a DERIVED view).

    design = build_design(pattern)         # planar cell complex of the frames and wires
    design.to_dict() / Design.from_dict(d) # reports/design.json
    design.walls_of('c004'), design.cells_of('x010'), design.neighbours('c004'), design.would_merge('x010')

The Pattern is still the source of truth; nothing is read back from design.json yet.  This module
exists so the editor (M3) has the structure it will edit: "merge two cells" is "delete a wall",
and the question "what would that give, and is it still fillable?" is would_merge().

Definitions (all coordinates card mm, Y up, centre-lines):
  cell       a bounded face of the planar graph of frame loops and art wires: the same faces the
             review counts (Review.cells).  id "c001"...  frame_only = bounded by frame wire only.
  wall       a maximal stretch of wire or frame between two junctions (a graph edge).  It has two
             sides, each a cell id or "outside" (beyond the outer frame).  A free end of a wire sticks
             into one cell, so both sides are that cell and the wall is marked dangling.  id "x001"...
  junction   a point where walls meet or end: degree 1 (free end), 2 (joint, or the seam of a loop),
             3 or more (tee / cross).  id "j001"...

Ids are assigned in a fixed order from the geometry (cells by centroid, walls by midpoint,
junctions by position), so the same Pattern always gives the same ids.  Wall -> wire / frame
references use the Pattern's persistent ids ("w001", "f_outer").

Euler's formula holds for the result: V - E + F = 1 + C, with F = cells + 1 (the outside) and C =
connected components of the graph (design.euler()).
"""
import numpy as np

SCHEMA = 1
OUTSIDE = 'outside'
CLASS_RANK = ('silhouette', 'feature', 'structure', 'detail', 'clutter')
EPS = 0.02          # mm: how far from a wall to look for the cell on each side


class Cell(dict):
    """id, polygon [[exterior], [hole], ...] (lists of [x, y]), area, centroid, art, frame_only,
    keep_region (-1 none), ignore_region, priority, fillable, label"""


class Wall(dict):
    """id, kind 'wire'|'frame', pts, length, sides [left, right], wires [ids], frames [ids], priority,
    dangling, junctions [start, end]"""


class Junction(dict):
    """id, pt, degree, kind 'end'|'joint'|'junction', walls [ids]"""


def _r(v, n=4):
    return round(float(v), n)


def _pts(a):
    return [[_r(x), _r(y)] for x, y in np.asarray(a, float)]


class Design:
    def __init__(self, name='', cells=None, walls=None, junctions=None, wire_ids=None, frame_ids=None,
                 limits=None):
        self.name = name
        self.cells = list(cells or [])
        self.walls = list(walls or [])
        self.junctions = list(junctions or [])
        self.wire_ids = list(wire_ids or [])
        self.frame_ids = list(frame_ids or [])
        self.limits = dict(limits or {})            # min_cell, min_cell_keep: the fillable thresholds
        self._index()

    def _index(self):
        self._c = {c['id']: c for c in self.cells}
        self._w = {w['id']: w for w in self.walls}
        self._j = {j['id']: j for j in self.junctions}

    # ---- lookups -------------------------------------------------------------------------
    def cell(self, cid):
        return self._c[cid]

    def wall(self, wid):
        return self._w[wid]

    def walls_of(self, cell_id):
        """Wall ids on the boundary of a cell (a dangling wall is listed once)."""
        return [w['id'] for w in self.walls if cell_id in w['sides']]

    def cells_of(self, wall_id):
        """The two sides of a wall: [left, right], each a cell id or 'outside'."""
        return list(self._w[wall_id]['sides'])

    def neighbours(self, cell_id):
        """Cell ids that share a wall with this cell (not itself, not 'outside')."""
        out = set()
        for w in self.walls:
            if cell_id in w['sides']:
                out.update(s for s in w['sides'] if s != cell_id and s != OUTSIDE)
        return sorted(out)

    def _fillable(self, cell):
        return bool(cell['fillable'])

    def would_merge(self, wall_id):
        """What deleting this wall would do: {possible, reason, cells, area, both_fillable,
        merged_fillable, shared_walls}.  area = the merged cell's area (centre-line polygons tile
        exactly, so it is the sum).  Merging is not possible across a frame wall, towards the outside,
        or for a dangling wall (both sides are the same cell: deleting it changes no cell)."""
        w = self._w[wall_id]
        a, b = w['sides']
        res = dict(wall=wall_id, possible=False, reason='', cells=[a, b], area=None, both_fillable=None,
                   merged_fillable=None, shared_walls=0)
        if w['kind'] == 'frame':
            res['reason'] = 'frame wall: the frames define the card and stay'
            return res
        if a == b:
            res['reason'] = 'dangling wall: both sides are the same cell, deleting it merges nothing'
            return res
        if OUTSIDE in (a, b):
            res['reason'] = 'wall on the outside of the card'
            return res
        ca, cb = self._c[a], self._c[b]
        area = ca['area'] + cb['area']
        keep = ca['keep_region'] >= 0 or cb['keep_region'] >= 0
        need = self.limits.get('min_cell_keep' if keep else 'min_cell', 0.0)
        res.update(possible=True, area=_r(area), both_fillable=bool(ca['fillable'] and cb['fillable']),
                   merged_fillable=bool(area >= need),
                   shared_walls=sum(1 for x in self.walls if set(x['sides']) == {a, b}))
        return res

    def euler(self):
        """V - E + F = 1 + C with F = cells + 1: returns the four counts and whether it holds."""
        parent = {j['id']: j['id'] for j in self.junctions}

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for w in self.walls:
            s, e = w['junctions']
            parent[find(s)] = find(e)
        C = len({find(j) for j in parent})
        V, E, F = len(self.junctions), len(self.walls), len(self.cells) + 1
        return dict(V=V, E=E, F=F, C=C, ok=(V - E + F == 1 + C))

    # ---- JSON ----------------------------------------------------------------------------
    def to_dict(self):
        return dict(schema=SCHEMA, kind='cloisonne-design-graph', derived=True, name=self.name,
                    note='derived from pattern.json; the Pattern is still the source of truth (M1)',
                    wire_ids=list(self.wire_ids), frame_ids=list(self.frame_ids), limits=dict(self.limits),
                    euler=self.euler(),
                    cells=[dict(c) for c in self.cells], walls=[dict(w) for w in self.walls],
                    junctions=[dict(j) for j in self.junctions])

    @classmethod
    def from_dict(cls, d):
        return cls(name=d.get('name', ''), cells=[Cell(c) for c in d['cells']], walls=[Wall(w) for w in d['walls']],
                   junctions=[Junction(j) for j in d['junctions']], wire_ids=d.get('wire_ids'),
                   frame_ids=d.get('frame_ids'), limits=d.get('limits'))


# --------------------------------------------------------------------------
# construction
# --------------------------------------------------------------------------
def _orient(arr):
    """Canonical direction of an edge: a ring runs counter-clockwise, an open edge starts at the
    lexicographically smaller end.  Returns (array, reversed?)."""
    from .geom import is_ring, key
    a = np.asarray(arr, float)
    if is_ring(a):
        area = 0.5 * float(np.sum(a[:-1, 0] * a[1:, 1] - a[1:, 0] * a[:-1, 1]))
        return (a[::-1].copy(), True) if area < 0 else (a, False)
    if key(a[0]) > key(a[-1]):
        return a[::-1].copy(), True
    return a, False


def _side_points(a):
    """Two points just left and right of the edge (at the middle of its longest segment)."""
    seg = np.diff(a, axis=0)
    ln = np.hypot(seg[:, 0], seg[:, 1])
    k = int(np.argmax(ln))
    m = (a[k] + a[k + 1]) / 2.0
    n = np.array([-seg[k, 1], seg[k, 0]]) / ln[k]
    return m + n * EPS, m - n * EPS


def _best_class(classes):
    classes = [c for c in classes if c]
    return min(classes, key=lambda c: CLASS_RANK.index(c) if c in CLASS_RANK else 99) if classes else ''


def build_design(pattern):
    """Pattern -> Design (see the module docstring).  Pure; does not modify the pattern."""
    import shapely
    from shapely.geometry import LineString, Point, Polygon
    from shapely.ops import polygonize
    from .geom import GRID, Net, is_ring, key, plen, rounded_rect
    P = pattern.params
    net = Net(pattern.frames)
    net.renode(pattern.wires)
    edges = [(a, 'wire') for a in net.art] + [(a, 'frame') for a in net.frame]
    faces = list(polygonize([LineString(a) for a, _k in edges]))
    faces.sort(key=lambda f: (round(f.centroid.y, 3), round(f.centroid.x, 3), round(f.area, 3)))
    cid = ['c%03d' % (i + 1) for i in range(len(faces))]
    tree = shapely.STRtree(faces) if faces else None

    def cell_at(p):
        if tree is None:
            return OUTSIDE
        pt = Point(p)
        for k in tree.query(pt):
            if faces[int(k)].covers(pt):
                return cid[int(k)]
        return OUTSIDE

    # edges in canonical order and direction
    items = []
    for a, kind in edges:
        o, rev = _orient(a)
        mid = shapely.line_interpolate_point(LineString(o), 0.5, normalized=True)
        items.append(dict(pts=o, kind=kind, mid=(round(mid.x, 3), round(mid.y, 3)), key0=key(o[0]), key1=key(o[-1])))
    items.sort(key=lambda it: (it['mid'][1], it['mid'][0], it['key0'], it['key1']))

    wire_lines = [LineString(w) for w in pattern.wires]
    wire_ids = [pattern.wire_id(i) for i in range(len(pattern.wires))]
    frame_lines = [LineString(rounded_rect(*r)) for r in pattern.frames]
    frame_ids = pattern.frame_ids
    wcls = list(getattr(pattern, 'wire_class', None) or [])

    walls, nodes = [], {}
    for n, it in enumerate(items):
        a = it['pts']
        left_p, right_p = _side_points(a)
        sides = [cell_at(left_p), cell_at(right_p)]
        ls = LineString(a)
        samp = shapely.line_interpolate_point(ls, np.linspace(0.1, 0.9, 5), normalized=True)
        wids, fids = [], []
        if it['kind'] == 'wire':
            for i, wl in enumerate(wire_lines):
                if (shapely.distance(samp, wl) < 0.01).sum() >= 3:
                    wids.append(wire_ids[i])
        else:
            for i, fl in enumerate(frame_lines):
                if (shapely.distance(samp, fl) < 0.01).sum() >= 3:
                    fids.append(frame_ids[i])
        wids.sort()
        cls = ('frame' if it['kind'] == 'frame' else
               _best_class([wcls[wire_ids.index(w)] if wire_ids.index(w) < len(wcls) else '' for w in wids]))
        w = Wall(id='x%03d' % (n + 1), kind=it['kind'], pts=_pts(a), length=_r(plen(a)), sides=sides,
                 wires=wids, frames=fids, priority=cls, dangling=bool(sides[0] == sides[1] and sides[0] != OUTSIDE),
                 junctions=[None, None])
        walls.append(w)
        for e, k in ((0, it['key0']), (1, it['key1'])):
            nodes.setdefault(k, dict(pt=a[0] if e == 0 else a[-1], ends=[]))['ends'].append((w['id'], e))

    jn = []
    for j, k in enumerate(sorted(nodes, key=lambda k: (k[1], k[0]))):
        nd = nodes[k]
        deg = len(nd['ends'])
        jid = 'j%03d' % (j + 1)
        jn.append(Junction(id=jid, pt=[_r(nd['pt'][0]), _r(nd['pt'][1])], degree=deg,
                           kind='end' if deg == 1 else 'joint' if deg == 2 else 'junction',
                           walls=sorted({wid for wid, _e in nd['ends']})))
        for wid, e in nd['ends']:
            walls[int(wid[1:]) - 1]['junctions'][e] = jid

    # cells
    by_cell = {}
    for w in walls:
        for s in w['sides']:
            by_cell.setdefault(s, []).append(w)
    art_union = shapely.union_all(wire_lines).buffer(5e-3) if wire_lines else None
    keeps = [Polygon(np.asarray(r['pts'], float)) for r in pattern.regions if r['kind'] == 'keep' and len(r['pts']) >= 3]
    ignores = [Polygon(np.asarray(r['pts'], float)) for r in pattern.regions if r['kind'] == 'ignore' and len(r['pts']) >= 3]
    reg_keep = [i for i, r in enumerate(pattern.regions) if r['kind'] == 'keep' and len(r['pts']) >= 3]
    reg_ign = [i for i, r in enumerate(pattern.regions) if r['kind'] == 'ignore' and len(r['pts']) >= 3]
    cells = []
    for f, c in zip(faces, cid):
        rp = f.representative_point()
        kr = next((reg_keep[k] for k, g in enumerate(keeps) if g.buffer(1e-6).covers(rp)), -1)
        ir = next((reg_ign[k] for k, g in enumerate(ignores) if g.buffer(1e-6).covers(rp)), -1)
        ws = by_cell.get(c, [])
        need = P.min_cell_keep if kr >= 0 else P.min_cell
        cells.append(Cell(
            id=c, polygon=[_pts(f.exterior.coords)] + [_pts(h.coords) for h in f.interiors],
            area=_r(f.area), centroid=[_r(f.centroid.x), _r(f.centroid.y)],
            art=bool(art_union is not None and f.exterior.intersects(art_union)),
            frame_only=bool(ws) and all(w['kind'] == 'frame' for w in ws),
            keep_region=int(kr), ignore_region=int(ir), priority=_best_class([w['priority'] for w in ws if w['kind'] == 'wire']),
            fillable=bool(f.area >= need), label=''))
    return Design(name=pattern.name, cells=cells, walls=walls, junctions=jn, wire_ids=wire_ids, frame_ids=frame_ids,
                  limits=dict(min_cell=float(P.min_cell), min_cell_keep=float(P.min_cell_keep)))
