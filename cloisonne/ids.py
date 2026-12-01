"""Stable identities for wires: carry ids from an earlier pattern (or an edited SVG) to a new one.

Generation (pattern.generate_pattern) knows nothing about ids: it chains, splits and reorders
wires.  After it, `carry_ids` gives every new wire the id of the earlier wire it lies on, found by
geometry, and numbers the rest from a counter that never reuses an id.

    refs = read_svg_wire_ids(svg_path)            # [(id, Nx2 polyline mm Y-up), ...] of <path id="w001"> in "art"
    carry_ids(pattern, refs)                      # sets pattern.wire_ids / next_wire_id
    carry_ids(pattern, [(id, w) ...], next_id=n)  # same, from a stored Pattern's wires

Matching rule: a new wire and an old wire match when the part of one that lies within `tol` mm of
the other is at least half of the shorter of the two.  Pairs are taken longest overlap first, one
old wire per new wire, so when removing a junction wire merges two old wires into one new wire,
the longer old wire's id survives; when a wire is split, the longer piece keeps the id.
Wires that match nothing get new ids; ids of removed wires are never reused.
"""
import re

from .model import wire_number

ID_RE = re.compile(r'^w\d{3,}$')
TOL = 0.35          # mm: how far an edited wire may sit from the stored one and still be "the same wire"
STEP = 0.4          # mm between sample points when measuring the overlap


def _samples(w, step=STEP):
    import numpy as np
    import shapely
    from shapely.geometry import LineString
    ls = LineString(w)
    n = max(3, int(ls.length / step) + 1)
    return shapely.line_interpolate_point(ls, np.linspace(0.0, ls.length, n)), ls.length / max(n - 1, 1) * 1.0, ls


def _overlap(pts_a, step_a, line_b, tol):
    import numpy as np
    import shapely
    return float((shapely.distance(pts_a, line_b) <= tol).sum()) * step_a if len(pts_a) else 0.0


def match_wires(new_wires, ref_wires, tol=TOL):
    """-> list, one entry per new wire: the index of the matching reference wire, or None."""
    import shapely
    if not len(new_wires) or not len(ref_wires):
        return [None] * len(new_wires)
    N = [_samples(w) for w in new_wires]
    R = [_samples(w) for w in ref_wires]
    tree = shapely.STRtree([r[2] for r in R])
    cand = []
    for i, (pa, sa, la) in enumerate(N):
        if la.length <= 0:
            continue
        for j in tree.query(la.buffer(tol)):
            j = int(j)
            pb, sb, lb = R[j]
            if lb.length <= 0:
                continue
            ov = min(_overlap(pa, sa, lb, tol), _overlap(pb, sb, la, tol))
            if ov >= 0.5 * min(la.length, lb.length) and ov > 0:
                cand.append((-ov, i, j))
    cand.sort()
    out, used = [None] * len(new_wires), set()
    for _ov, i, j in cand:
        if out[i] is None and j not in used:
            out[i] = j
            used.add(j)
    return out


def carry_ids(pattern, refs, next_id=0, taken=None):
    """Give pattern's wires the ids of the matching reference wires.  refs: [(id, polyline)].
    Only wires that do not have a carried id yet are matched (so calls can be chained: SVG first,
    stored pattern second).  `taken`: ids already used (never given twice).  Modifies and returns pattern."""
    cur = list(pattern.wire_ids)
    fixed = getattr(pattern, '_carried', None)
    if fixed is None:
        fixed = [False] * len(cur)
    used = set(taken or ()) | {cur[i] for i in range(len(cur)) if fixed[i]}
    refs = [(i, w) for i, w in refs if i not in used and len(w) >= 2]
    todo = [k for k in range(len(cur)) if not fixed[k]]
    hit = match_wires([pattern.wires[k] for k in todo], [w for _i, w in refs])
    top = max([wire_number(i) for i, _ in refs] + [0])
    for k, m in zip(todo, hit):
        if m is not None:
            cur[k] = refs[m][0]
            fixed[k] = True
    pattern.wire_ids = cur
    pattern._carried = fixed
    pattern._next_hint = max(getattr(pattern, '_next_hint', 1), int(next_id or 0), top + 1)
    return pattern


def finish_ids(pattern, seen=()):
    """Number every wire that did not get a carried id from the counter (never reusing an id in
    `seen`, the ids that existed before).  Call once after the last carry_ids."""
    fixed = getattr(pattern, '_carried', None) or [False] * len(pattern.wires)
    seen = set(seen) | {pattern.wire_ids[k] for k in range(len(pattern.wires)) if fixed[k]}
    n = max(getattr(pattern, '_next_hint', 1), max([wire_number(s) for s in seen] + [0]) + 1)
    ids = list(pattern.wire_ids)
    for k in range(len(ids)):
        if not fixed[k]:
            while 'w%03d' % n in seen:
                n += 1
            ids[k] = 'w%03d' % n
            seen.add(ids[k])
            n += 1
    pattern.wire_ids = ids
    pattern.next_wire_id = n
    pattern._carried = [True] * len(ids)
    return pattern


def read_svg_wire_ids(src):
    """The wires of a master_pattern.svg that carry a wire id: [(id, Nx2 polyline in card mm, Y up)].
    Only <path id="w001"> style ids count (older files have id="wire15", a plain index: no identity).
    src: path or bytes.  Returns [] for anything unreadable; load_svg reports real problems."""
    import math
    import xml.etree.ElementTree as ET
    from pathlib import Path
    import numpy as np
    try:
        from svgpathtools.parser import parse_transform
        from .pattern import _flatten_path, _length_mm
        root = ET.fromstring(bytes(src)) if isinstance(src, (bytes, bytearray)) else ET.parse(str(Path(src))).getroot()
    except Exception:
        return []
    tag = lambda e: e.tag.split('}')[-1]
    vb = [float(v) for v in root.get('viewBox', '').replace(',', ' ').split()] if root.get('viewBox') else None
    wmm, hmm = _length_mm(root.get('width')), _length_mm(root.get('height'))
    if vb is None or len(vb) != 4:
        return []
    sx = (wmm / vb[2]) if wmm else 1.0
    sy = (hmm / vb[3]) if hmm else sx
    H = vb[3] * sy
    out = []

    def walk(el, M):
        if el.get('transform'):
            try:
                M = M @ np.array(parse_transform(el.get('transform')), float)
            except Exception:
                return
        if tag(el) in ('g', 'svg', 'a', 'switch'):
            for ch in el:
                walk(ch, M)
            return
        if tag(el) == 'path' and el.get('d') and ID_RE.match(el.get('id') or ''):
            scale = math.sqrt(abs(M[0, 0] * M[1, 1] - M[0, 1] * M[1, 0]))
            try:
                subs = _flatten_path(el.get('d'), scale)
            except Exception:
                return
            if len(subs) == 1:
                h = np.column_stack([subs[0], np.ones(len(subs[0]))]) @ M.T
                out.append((el.get('id'), np.column_stack([h[:, 0], H - h[:, 1]])))

    base = np.array([[sx, 0, -vb[0] * sx], [0, sy, -vb[1] * sy], [0, 0, 1]], float)
    walk(root, base)
    return out
