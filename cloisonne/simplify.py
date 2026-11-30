"""Priority-driven simplification passes (Rev 2).

    pass_merge_cells    a cell below its minimum area is MERGED into the neighbour it shares the
                        longest wall with: only that wall goes, the outline of the group survives
    pass_gaps           close approaches are resolved locally: the lower-priority wire gives way
                        (its close stretch is merged into the higher-priority wire), never the silhouette
    simplify_features   outline of keep-region features: small notches and low tips are smoothed
                        away (Visvalingam), the strongest tips stay, needle spikes become one wire

All passes work on a geom.Net and a priority.Context, log what they do, and return True when the
network changed.  Nothing here prints or touches files.
"""
import math

import numpy as np
from shapely.geometry import LineString, Point
from shapely.ops import substring
import shapely

from .geom import MIN_SPACING, SELF_SEP, end_dir, insert_vertex, is_ring, key, plen, self_distance, self_samples
from .priority import RANK, cell_walls, count_tips, note_cell_merge, region_cells, separates_cells


def _drop(log, kind, arr, why):
    arr = np.asarray(arr, float)
    c = arr.mean(axis=0) if len(arr) else np.zeros(2)
    log['dropped'].append(dict(kind=kind, pts=arr, why=why, at=(float(c[0]), float(c[1]))))


# --------------------------------------------------------------------------
# region merge
# --------------------------------------------------------------------------
def pass_merge_cells(net, ctx, log):
    """While a cell is below its minimum area, merge it into the neighbour it shares the longest
    wall with.  A wall on the figure's silhouette is never removed; inside a keep region a cell
    prefers a neighbour in the same region, so a flame of ten tiny cells becomes one flame cell."""
    changed = False
    for _ in range(800):
        faces, adj = cell_walls(net)
        if not faces:
            return changed
        ctx.update_figure(net)
        reg = [None] * len(faces)
        todo = []
        outline_only = ctx.strength == 1 and bool(ctx.keep)
        for k, f in enumerate(faces):
            if outline_only:                              # keep-strength 1: every cell of a keep region joins its
                reg[k] = ctx.region_of_face(f)            # neighbours in the region; only the outline stays
                if reg[k] >= 0:
                    todo.append((f.area, k, float('inf')))
                    continue
            if f.area < ctx.min_cell:                     # cheap pre-filter: min_cell_keep <= min_cell
                reg[k] = ctx.region_of_face(f) if reg[k] is None else reg[k]
                lim = ctx.min_cell_keep if reg[k] >= 0 else ctx.min_cell
                if f.area < lim:
                    todo.append((f.area, k, lim))
        todo.sort()
        done = True
        for area, k, lim in todo:
            f = faces[k]
            ck = (round(f.centroid.x, 1), round(f.centroid.y, 1), round(area, 1))
            if ck in log['_warned']:
                continue
            walls = {}                                    # neighbour cell (or None) -> [edge indices]
            for i, fs in enumerate(adj):
                if k in fs:
                    others = [o for o in fs if o != k]
                    walls.setdefault(others[0] if others else None, []).append(i)
            if not walls:
                log['_warned'].add(ck)
                log['warnings'].append('small cell %.2f mm2 at (%.1f, %.1f) kept: it is bounded by frame wire only'
                                       % (area, f.centroid.x, f.centroid.y))
                continue
            only_region = lim == float('inf')
            if only_region and area < ctx.min_cell_keep:
                only_region, lim = False, ctx.min_cell_keep
            best = None
            for o, E in walls.items():
                if o is None:
                    continue                              # a line standing inside the cell is not a wall
                if only_region and (reg[o] if reg[o] is not None else ctx.region_of_face(faces[o])) != reg[k]:
                    continue
                E2 = [i for i in E if not ctx.on_silhouette(net.art[i])]
                if not E2:
                    continue
                score = sum(plen(net.art[i]) for i in E2)
                if reg[k] >= 0:
                    ro = reg[o] if reg[o] is not None else ctx.region_of_face(faces[o])
                    if ro == reg[k]:
                        score *= 4.0
                if best is None or score > best[0]:
                    best = (score, o, E2)
            if best is None and only_region:
                log['_warned'].add(ck)                    # the feature's one remaining cell
                continue
            if best is None:
                log['_warned'].add(ck)
                log['warnings'].append('small cell %.2f mm2 at (%.1f, %.1f) kept: every wall is part of the figure\'s '
                                       'silhouette or a frame' % (area, f.centroid.x, f.centroid.y))
                continue
            _, o, E = best
            for i in E:
                _drop(log, 'small cell', net.art[i],
                      ('inner cell %.2f mm2 of keep region %d merged into its %.1f mm2 neighbour (keep strength 1: outline only)'
                       % (area, reg[k], faces[o].area)) if only_region else
                      'closed cell %.2f mm2 < %s %.2f mm2 (too small to fill); merged into the neighbouring %.1f mm2 cell '
                      '(shared wall removed)' % (area, 'min-cell-keep' if reg[k] >= 0 else 'min-cell', lim, faces[o].area))
            if reg[k] >= 0:
                ctx.feature_log(reg[k])['merged'] += 1
            log['merged_cells'] = log.get('merged_cells', 0) + 1
            gone = set(E)
            net.renode([a for j, a in enumerate(net.art) if j not in gone])
            changed = True
            done = False
            break
        if done:
            return changed
    return changed


# --------------------------------------------------------------------------
# local gap resolution
# --------------------------------------------------------------------------
def _tangents(ls, s, h=0.15):
    L = ls.length
    t = shapely.get_coordinates(shapely.line_interpolate_point(ls, np.minimum(s + h, L))) - \
        shapely.get_coordinates(shapely.line_interpolate_point(ls, np.maximum(s - h, 0)))
    return t / np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]


def find_conflicts(net, P, margin=0.03):
    """Close approaches measured exactly as the review does (geom.parallel_stats): sample points of
    an art edge, away from its junction ends, nearer than slot + land to another line, or nearer
    than min-gap while running parallel.  Returns [(d, i, j, s_on_i, (x, y))], closest first; j may
    index a frame line (j >= len(net.art))."""
    art = net.art
    lines = [LineString(a) for a in art] + [LineString(f) for f in net.frame]
    nA = len(art)
    if nA == 0:
        return []
    deg = net.degrees()
    tree = shapely.STRtree(lines)
    excl = 1.5 * P.min_gap
    cosal = math.cos(math.radians(30))
    land_thr = P.slot_w + P.min_land + margin
    gap_thr = P.min_gap
    reach = max(gap_thr, land_thr) + 0.1
    out = []
    for i in range(nA):
        a, ls = art[i], lines[i]
        L = ls.length
        ring = is_ring(a)
        e0 = excl if (deg[key(a[0])] > (2 if ring else 1)) else 0.0
        e1 = excl if (deg[key(a[-1])] > (2 if ring else 1)) else 0.0
        if L - e0 - e1 < 0.6:
            out += _self_conflict(i, ls, L, ring, e0, e1, land_thr, gap_thr, cosal)
            continue
        s = np.arange(e0, L - e1 + 1e-9, 0.25)
        if len(s) < 3:
            out += _self_conflict(i, ls, L, ring, e0, e1, land_thr, gap_thr, cosal)
            continue
        pts = shapely.line_interpolate_point(ls, s)
        ta = None
        for j in tree.query(ls.buffer(reach)):
            j = int(j)
            if j == i:
                continue
            lj = lines[j]
            d = shapely.distance(pts, lj)
            bad = d < land_thr
            near = (d < gap_thr) & ~bad
            if near.any():
                if ta is None:
                    ta = _tangents(ls, s)
                sj = shapely.line_locate_point(lj, pts[near])
                tb = _tangents(lj, sj)
                par = np.abs((ta[near] * tb).sum(axis=1)) > cosal
                if par.sum() >= 4 or bad.any():           # a parallel run of 1 mm or more, not a passing touch
                    bad[np.nonzero(near)[0][par]] = True
            if bad.any():
                q = int(np.argmin(np.where(bad, d, np.inf)))
                xy = shapely.get_coordinates(pts[q])[0]
                out.append((float(d[q]), i, j, float(s[q]), (float(xy[0]), float(xy[1]))))
        out += _self_conflict(i, ls, L, ring, e0, e1, land_thr, gap_thr, cosal)
    out.sort(key=lambda t: t[0])
    return out


def _self_conflict(i, ls, L, ring, e0, e1, land_thr, gap_thr, cosal):
    """The edge against itself (a hairpin double line, the two sides of a thin spike), measured as
    geom.parallel_stats does.  Returns [] or [(d, i, i, s, (x, y))]."""
    ss, xy, sd, sk = self_samples(ls, L, ring, e0, e1)
    if not len(ss):
        return []
    bad = sd < land_thr
    near = np.nonzero((sd < gap_thr) & ~bad)[0]
    if len(near):
        tt = _tangents(ls, ss)
        par = np.abs((tt[near] * tt[sk[near]]).sum(axis=1)) > cosal
        if par.sum() >= 4 or bad.any():
            bad[near[par]] = True
    if not bad.any():
        return []
    q = int(np.argmin(np.where(bad, sd, np.inf)))
    return [(float(sd[q]), i, i, float(ss[q]), (float(xy[q, 0]), float(xy[q, 1])))]


def _line_lengths(net, P):
    """For every art edge, the length of the whole line it is part of (edges chained straight
    through junctions): a body outline is a long line, a rib ending on it a short one."""
    from .pattern import chain_wires
    art = net.art
    wires = chain_wires(net, P.through_angle)
    out = [plen(a) for a in art]
    if not wires:
        return out
    lw = [LineString(w) for w in wires]
    tree = shapely.STRtree(lw)
    mids = [LineString(a).interpolate(0.5, normalized=True) for a in art]
    ei, wi = tree.query(mids, predicate='dwithin', distance=1e-6)
    for e, w in zip(ei.tolist(), wi.tolist()):
        out[e] = max(out[e], lw[w].length)
    return out


def _connector(c, lsH, toward, d, other, avoid=None, angle=55.0):
    """Where on H the cut end `c` of the yielding wire should land: leaning towards the removed
    stretch (so the wire bends in gently), perpendicular if that would cross something."""
    sH = lsH.project(Point(c))
    sT = lsH.project(Point(toward))
    dx = d / math.tan(math.radians(angle))
    cands = []
    if abs(sT - sH) > 1e-6:
        cands.append(min(max(sH + math.copysign(dx, sT - sH), 0.0), lsH.length))
    cands.append(sH)
    for s in cands:
        for e in (0.0, lsH.length):                       # land on an existing junction rather than beside it
            if abs(s - e) < 0.45:
                s = e
        t = np.array(lsH.interpolate(s).coords[0])
        if avoid is not None and np.hypot(*(t - avoid)) < 1.0:
            continue                                      # that is the junction the wire is being led away from
        seg = LineString([c, t])
        if seg.length < 0.2:
            continue
        if other is None or not substring(seg, 0.05, seg.length - 0.05).intersects(other):
            return t
    return None


def pass_gaps(net, ctx, log, max_iter=250):
    """Resolve close approaches locally.  For each one the lower-priority line (L) gives way to the
    other (H): the stretch of L that is too close is removed and the cut ends are led onto H, so the
    two share one wall there.  If most of L is too close, L goes altogether.  The figure's silhouette
    only ever gives way to another silhouette stretch (an armpit too narrow to fill)."""
    P = ctx.P
    if not P.resolve_gaps:
        return False
    clear = max(P.min_gap, P.slot_w + P.min_land) + 0.12
    changed = False
    seen = log.setdefault('_gap_seen', {})
    for _ in range(max_iter):
        conf = find_conflicts(net, P)
        if not conf:
            break
        ctx.update_figure(net)
        faces, adj = cell_walls(net)
        nA = len(net.art)
        cls = {}

        def rank(i):
            if i >= nA:
                return RANK['frame']
            if i not in cls:
                cls[i] = ctx.edge_class(net.art[i], [faces[k].area for k in adj[i]])
            return RANK[cls[i][0]]

        # lowest-priority victims first: moving a detail line often dissolves a conflict between
        # two protected lines at the same junction
        cand = []
        run_len = _line_lengths(net, P)
        for d, i, j, s, at in conf:
            ck = (round(at[0] * 2), round(at[1] * 2))
            if seen.get(ck, 0) >= 3:
                continue
            if i == j:
                cand.append((rank(i), d, i, i, i, s, at, ck))
                continue
            ri, rj = rank(i), rank(j)
            # equal class: the line that carries on further through its junctions is the more important
            if ri < rj or (ri == rj and (j >= nA or run_len[i] <= run_len[j])):
                lo, hi = i, j
            else:
                lo, hi = j, i
            cand.append((rank(lo), d, lo, hi, i, s, at, ck))
        if not cand:
            break
        cand.sort(key=lambda t: (t[0], t[1]))
        hit = False
        for rl, d, lo, hi, i, s, at, ck in cand:
            seen[ck] = seen.get(ck, 0) + 1
            if lo == hi:
                # one wire too close to itself: open the tip up, or fold a double line into one
                if _open_tip(net, ctx, log, lo, at, cls.get(lo, ('detail', -1))) or \
                        _fold_hairpin(net, ctx, log, lo, at, clear, cls.get(lo, ('detail', -1))):
                    hit = True
                    break
                if seen[ck] == 1:
                    ctx.unresolved.append((d, at, 'one wire comes closer to itself than a printable land'))
                continue
            if hi < nA and rl == rank(hi) and rl >= RANK['feature']:
                # two equally protected lines: usually the two sides of one sharp tip.  Open the tip
                # up (shorten it) rather than cut either side; the silhouette itself never gives way
                if _blunt_tip(net, ctx, log, lo, hi, at, cls.get(lo, ('detail', -1))):
                    hit = True
                    break
                if rl >= RANK['silhouette']:
                    if seen[ck] == 1:
                        ctx.unresolved.append((d, at, 'two stretches of the figure outline come closer than a printable land'))
                    continue
            # a second visit to the same spot means the last connector only moved the problem: trim instead
            if _yield(net, ctx, log, lo, hi, at, clear, rank(lo), rank(hi), cls.get(lo, ('detail', -1)),
                      connect=seen[ck] < 2):
                hit = True
                break
        if not hit:
            break
        changed = True
    return changed


TIP_ANGLE = 50.0        # two sides of a tip this far apart leave a printable land SELF_SEP / 2 from the point


def _blunt_tip(net, ctx, log, lo, hi, at, cl):
    """If edges lo and hi are the two sides of one sharp tip (they meet through a vertex that turns
    more than 110 degrees, on one of them or on an edge joining them), open that tip (see _open_tip)."""
    art = net.art
    ends = lambda i: {key(art[i][0]), key(art[i][-1])}
    cands = [k for k in (lo, hi) if ends(lo) & ends(hi)]
    cands += [k for k in range(len(art)) if k not in (lo, hi) and (ends(k) & ends(lo)) and (ends(k) & ends(hi))]
    for k in cands:
        if _open_tip(net, ctx, log, k, at, cl):
            return True
    return False


def _open_tip(net, ctx, log, k, at, cl, max_reach=6.0):
    """Shorten the sharp tip of edge k nearest `at` until its sides are TIP_ANGLE apart: the part of
    the tip that is narrower than a printable land plus groove is replaced by a blunter point.
    Only the point moves; junctions on the sides stay where they are.  False if there is no sharp
    vertex, or the two sides never get far enough apart (a needle or a double line)."""
    P = ctx.P
    art = net.art
    a = art[k]
    if is_ring(a) or len(a) < 3:
        return False
    best = None
    for q in range(1, len(a) - 1):
        u, v = a[q] - a[q - 1], a[q + 1] - a[q]
        t = abs(math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], float(np.dot(u, v)))))
        dq = float(np.hypot(*(a[q] - np.array(at))))
        if t > 110 and dq < 8.0 and (best is None or dq < best[0]):
            best = (dq, q)
    if best is None:
        return False
    q = best[1]
    ls = LineString(a)
    sT = ls.project(Point(a[q]))
    need = P.slot_w + P.min_land + 0.08
    r = 0.8
    K1 = K2 = None
    while True:
        r1, r2 = min(r, sT), min(r, ls.length - sT)
        K1 = np.array(ls.interpolate(sT - r1).coords[0])
        K2 = np.array(ls.interpolate(sT + r2).coords[0])
        if np.hypot(*(K2 - K1)) >= need or r >= max_reach or (r1 < r and r2 < r):
            break
        r += 0.2
    if min(r1, r2) < 0.7:
        return False                                      # a junction right at the point: nothing to move
    T = a[q]
    M = (K1 + K2) / 2
    b = float(np.hypot(*(K2 - K1)))
    h_old = float(np.hypot(*(T - M)))
    h_new = (b / 2) / math.tan(math.radians(TIP_ANGLE / 2))
    if b < 0.75 * need or h_old < 1e-6 or h_new > h_old - 0.08:
        return False                                      # a needle / double line, or blunt already
    def apex_angle(p):
        u, v = K1 - p, K2 - p
        return math.degrees(math.acos(float(np.clip(np.dot(u, v) / max(np.hypot(*u) * np.hypot(*v), 1e-12), -1, 1))))

    lo_t, hi_t = 0.0, 1.0                                 # slide the point towards the base until the sides open
    if apex_angle(M + (T - M) * 0.02) < TIP_ANGLE + 2:
        return False
    for _ in range(30):
        mid_t = (lo_t + hi_t) / 2
        if apex_angle(M + (T - M) * mid_t) >= TIP_ANGLE + 2:
            lo_t = mid_t
        else:
            hi_t = mid_t
    T2 = M + (T - M) * lo_t
    h_new = h_old * lo_t
    if h_new > h_old - 0.08:
        return False
    head = np.array(substring(ls, 0, sT - r1).coords, float) if sT - r1 > 1e-6 else K1[None, :]
    tail = np.array(substring(ls, sT + r2, ls.length).coords, float) if ls.length - sT - r2 > 1e-6 else K2[None, :]
    new = np.vstack([head, T2[None, :], tail])
    nl = LineString(new)
    for j, o in enumerate(art + net.frame):
        if j != k and nl.crosses(LineString(o)):
            return False
    _drop(log, 'tip', np.array(substring(ls, sT - r1, sT + r2).coords, float),
          'tip sharper than %d deg (its two sides would leave no printable land): shortened by %.1f mm'
          % (TIP_ANGLE, h_old - h_new) + (' in keep region %d' % cl[1] if cl[1] >= 0 else ''))
    if cl[1] >= 0:
        ft = ctx.feature_log(cl[1])
        ft['tips_blunted'] = ft.get('tips_blunted', 0) + 1
    ctx.protect.update(key(p) for p in (K1, K2, T2))      # the final simplification must not straighten this out
    net.renode([new if j == k else x for j, x in enumerate(art)])
    ctx.gap_fixes += 1
    return True


def _fold_hairpin(net, ctx, log, k, at, clear, cl):
    """Edge k runs out and back beside itself (a double line traced as one wire, a spike too thin to
    be a cell): replace the two legs by their centre line.  What lies beyond the close stretch on
    either side is led onto the start of the centre line."""
    P = ctx.P
    art = net.art
    a = art[k]
    ring = is_ring(a)
    if ring:
        q = int(np.argmax(np.hypot(*(a[:-1] - np.array(at)).T)))
        a = np.vstack([a[q:-1], a[:q + 1]])
    ls = LineString(a)
    L = ls.length
    n = max(3, int(math.ceil(L / 0.1)) + 1)
    if n > 2500:
        return False
    s = np.linspace(0, L, n)
    xy = shapely.get_coordinates(shapely.line_interpolate_point(ls, s))
    deg = net.degrees()
    excl = 1.5 * P.min_gap
    e0 = excl if deg.get(key(a[0]), 0) > 1 else 0.0
    e1 = excl if deg.get(key(a[-1]), 0) > 1 else 0.0
    sd, sk = self_distance(xy, s, L, False, zone=None if ring else ((s < e0) | (s > L - e1)))
    flag = sd < clear
    c = int(np.argmin(np.hypot(*(xy - np.array(at)).T)))
    if not flag[c]:
        return False
    if sk[c] < c:
        c = int(sk[c])                                    # work from the leg nearer the start
        if not flag[c]:
            return False
    i0 = i1 = c
    while i0 > 0 and flag[i0 - 1] and sk[i0 - 1] > c:
        i0 -= 1
    while i1 < n - 1 and flag[i1 + 1] and sk[i1 + 1] > i1 + 1:
        i1 += 1
    part = sk[i0:i1 + 1]
    j0, j1 = int(part.min()), int(part.max())             # the other leg: j0 near the turn, j1 far from it
    if j0 <= i1 or s[j0] - s[i1] < 0.5 * SELF_SEP - 1e-6 and s[j0] - s[i1] < 0.2:
        j0 = max(j0, i1 + 1)
    a1, b1, a2, b2 = float(s[i0]), float(s[i1]), float(s[j0]), float(s[j1])
    if b2 <= a2 or b1 <= a1 or a2 < b1:
        return False
    t = np.linspace(0, 1, max(2, int(math.ceil((b1 - a1) / 0.3)) + 1))
    p1 = shapely.get_coordinates(shapely.line_interpolate_point(ls, a1 + t * (b1 - a1)))
    leg2 = substring(ls, a2, b2)                         # pair every point of one leg with the nearest of the other
    loc = shapely.line_locate_point(leg2, shapely.points(p1))
    p2 = shapely.get_coordinates(shapely.line_interpolate_point(leg2, loc))
    mid = (p1 + p2) / 2
    okp = np.hypot(*(p1 - p2).T) < clear * 1.15          # where the two legs really are a pair
    okp &= (loc > 1e-6) & (loc < leg2.length - 1e-6)      # ... and not one leg running on past the other's end
    if okp.sum() < 2:
        return False
    first, last = int(np.argmax(okp)), int(len(okp) - 1 - np.argmax(okp[::-1]))
    mid = mid[first:last + 1]
    cap = a2 - b1
    new = []
    if cap <= 6.0:                                        # the turn itself: a pointed end is carried on to its tip
        apex = np.array(ls.interpolate((b1 + a2) / 2).coords[0])
        if cap > 1.5 and last == len(okp) - 1 and np.hypot(*(apex - mid[-1])) > 0.3:
            mid = np.vstack([mid, apex[None, :]])
    else:                                                 # a real loop on a double-line stem: keep the loop
        loop = np.array(substring(ls, b1, a2).coords, float)
        new.append(np.vstack([mid[-1][None, :], loop, mid[-1][None, :]]))
    if cap <= 6.0 and plen(mid) < ctx.min_len_for(mid) and (a1 > 0.3 or L - b2 > 0.3):
        # a spike too thin to be a cell and too short to be a wire of its own: round it off, i.e. close
        # the outline straight across its base (the feature keeps a closed outline)
        head = np.array(substring(ls, 0, a1).coords, float) if a1 > 1e-6 else np.array(ls.interpolate(0).coords, float)
        tail = np.array(substring(ls, b2, L).coords, float) if L - b2 > 1e-6 else np.array(ls.interpolate(L).coords, float)
        new_edge = np.vstack([head, tail])
        nl = LineString(new_edge)
        if not any(j != k and nl.crosses(LineString(o)) for j, o in enumerate(art + net.frame)):
            _drop(log, 'tip', np.array(substring(ls, a1, b2).coords, float),
                  'spike %.1f mm long whose sides are %.2f mm apart: too thin to be a cell, too short to be a wire; '
                  'rounded off' % (plen(mid), float(sd[i0:i1 + 1].min())) + (' in keep region %d' % cl[1] if cl[1] >= 0 else ''))
            if cl[1] >= 0:
                ctx.feature_log(cl[1])['needles'] += 1
            net.renode([x for j, x in enumerate(art) if j != k] + [new_edge])
            ctx.gap_fixes += 1
            return True
    C0 = mid[0]
    if a1 > 1.5:
        new.append(np.vstack([np.array(substring(ls, 0, a1).coords, float), C0[None, :]]))
    if L - b2 > 1.5:
        new.append(np.vstack([C0[None, :], np.array(substring(ls, b2, L).coords, float)]))
    if plen(mid) > 0.3:
        new.append(mid)
    gone = np.vstack([np.array(substring(ls, a1, b1).coords, float), np.array(substring(ls, a2, b2).coords, float)])
    _drop(log, 'thin loop', gone,
          'double line traced as one wire (its two legs %.2f mm apart for %.1f mm): collapsed to its %.1f mm centre line'
          % (float(sd[i0:i1 + 1].min()), b1 - a1, plen(mid)) + (' in keep region %d' % cl[1] if cl[1] >= 0 else ''))
    log['collapsed'] = log.get('collapsed', 0) + 1
    if cl[1] >= 0:
        ctx.feature_log(cl[1])['needles'] += 1
    net.renode([x for j, x in enumerate(art) if j != k] + new)
    ctx.gap_fixes += 1
    return True


def _yield(net, ctx, log, lo, hi, at, clear, rl, rh, cl, connect=True):
    """Make art edge `lo` give way to line `hi` near the point `at`.  Returns True if the net changed."""
    P = ctx.P
    art = net.art
    nA = len(art)
    lines = art + net.frame
    a = art[lo]
    ring = is_ring(a)
    if ring:                                              # start the loop opposite the conflict
        q = int(np.argmax(np.hypot(*(a[:-1] - np.array(at)).T)))
        a = np.vstack([a[q:-1], a[:q + 1]])
    lsL, lsH = LineString(a), LineString(lines[hi])
    L = lsL.length
    n = max(3, int(math.ceil(L / 0.1)) + 1)
    s = np.linspace(0, L, n)
    pts = shapely.line_interpolate_point(lsL, s)
    d = shapely.distance(pts, lsH)
    flag = d < clear
    c = int(np.argmin(np.abs(s - lsL.project(Point(at)))))
    if not flag[c]:
        near = np.nonzero(flag)[0]
        if len(near) == 0:
            return False
        c = int(near[np.argmin(np.abs(near - c))])
    i0 = c
    while i0 > 0 and flag[i0 - 1]:
        i0 -= 1
    i1 = c
    while i1 < n - 1 and flag[i1 + 1]:
        i1 += 1
    a0, a1 = float(s[i0]), float(s[i1])
    run = a1 - a0
    deg = net.degrees()
    head = a0 if i0 > 0 else 0.0                          # length of the piece before the close stretch
    tail = L - a1 if i1 < n - 1 else 0.0
    min_piece = 0.9
    where = ' in keep region %d' % cl[1] if cl[1] >= 0 else ''
    tgt = 'a frame' if hi >= nA else 'a more important wire' if rh > rl else 'another wire'
    whole = (head < min_piece and tail < min_piece) or run > P.parallel_frac * L
    if whole:
        if rl >= RANK['silhouette']:
            ctx.unresolved.append((float(d.min()), at, 'two silhouette stretches run side by side'))
            return False
        faces, adj = cell_walls(net)
        if separates_cells(lo, faces, adj, ctx) is not None:
            # the only wall between two fillable cells: it may be led onto its neighbour at the close
            # places, but it is not removed
            if head < min_piece and tail < min_piece or not connect:
                ctx.unresolved.append((float(d.min()), at, 'the only wall between two cells runs close to another line'))
                return False
            whole = False
    if whole:
        _drop(log, 'parallel wire' if run > P.parallel_frac * L else 'gap',
              art[lo], 'runs closer than %.2f mm to %s for %d%% of its length (double line collapsed)'
              % (P.min_gap, tgt, round(100 * min(1.0, run / max(L, 1e-9)))))
        if cl[1] >= 0:
            ft = ctx.feature_log(cl[1])
            ft['dropped'] += 1
            ft['dropped_len'] += L
        net.renode([x for j, x in enumerate(art) if j != lo])
        ctx.gap_fixes += 1
        return True
    removed = np.array(substring(lsL, a0, a1).coords, float)
    mid = np.array(lsL.interpolate((a0 + a1) / 2).coords[0])
    others = [LineString(x) for j, x in enumerate(lines) if j not in (lo, hi)]
    other = shapely.union_all(others) if others else None
    new, tpts = [], []
    opened = False
    for piece_len, lo_s, hi_s, at_end in ((head, 0.0, a0, True), (tail, a1, L, False)):
        if piece_len < min_piece:
            continue
        piece = np.array(substring(lsL, lo_s, hi_s).coords, float)
        cpt = piece[-1] if at_end else piece[0]
        far = piece[0] if at_end else piece[-1]
        dc = lsH.distance(Point(cpt))
        t = _connector(cpt, lsH, mid, dc, other, avoid=(a[0] if i0 == 0 else a[-1] if i1 == n - 1 else None)) \
            if connect else None
        free_far = (not ring) and deg.get(key(far), 0) == 1
        if t is None or (free_far and piece_len < ctx.min_len_for(piece)):
            if free_far and piece_len < ctx.min_len_for(piece):
                _drop(log, 'spur', piece, 'left over beside %s, %.2f mm long (too short to form and place)' % (tgt, piece_len))
                continue
            new.append(piece)                             # cannot be led onto H: leave a clean free end
            opened = True
            continue
        piece = np.vstack([piece, t[None, :]]) if at_end else np.vstack([t[None, :], piece])
        new.append(piece)
        tpts.append(t)
    _drop(log, 'gap', removed,
          '%.1f mm of this wire ran %.2f mm from %s (needs %.2f mm): that stretch removed and the wire led onto its neighbour'
          % (run, float(d[i0:i1 + 1].min()), tgt, max(P.min_gap, P.slot_w + P.min_land)) + where)
    if opened:
        note_cell_merge(net, ctx, log, art[lo], 'a wire trimmed back from a close approach')
    if rl >= RANK['silhouette']:
        log['notes'].append('silhouette adjusted at (%.1f, %.1f): two outline stretches met at too sharp an angle to '
                            'leave a printable land; %.1f mm of the narrow wedge closed' % (at[0], at[1], run))
    if cl[1] >= 0:
        ctx.feature_log(cl[1])['gap_fixes'] += 1
    for t in tpts:
        lines[hi] = insert_vertex(lines[hi], t)
    art2 = [x for j, x in enumerate(lines[:nA]) if j != lo] + new
    net.frame = lines[nA:]
    net.renode(art2)
    ctx.gap_fixes += 1
    return True


# --------------------------------------------------------------------------
# feature outlines
# --------------------------------------------------------------------------
def visvalingam(a, min_area, protect=(), min_turn=40.0):
    """Remove the vertices whose triangle with their neighbours is smaller than min_area, smallest
    first (Visvalingam-Whyatt).  Ends and `protect`ed vertex keys stay.  Returns (array, n removed)."""
    pts = [np.asarray(p, float) for p in a]
    ring = is_ring(a)
    fixed = [key(p) in protect for p in pts]
    removed = 0

    def turn(i):
        if i <= 0 or i >= len(pts) - 1:
            return 0.0
        u, v = pts[i] - pts[i - 1], pts[i + 1] - pts[i]
        return math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], float(np.dot(u, v))))

    def area(i):
        # a tooth: a sharp corner next to a corner turning the other way (tip beside valley).
        # Points on a smooth curve - a circle, an arc - all turn the same way and are left alone.
        t = turn(i)
        if abs(t) < min_turn or not any(tt * t < 0 and abs(tt) > 15 for tt in (turn(i - 1), turn(i + 1))):
            return None
        p, q, r = pts[i - 1], pts[i], pts[i + 1]
        return 0.5 * abs((q[0] - p[0]) * (r[1] - p[1]) - (r[0] - p[0]) * (q[1] - p[1]))

    while len(pts) > (5 if ring else 2):
        best, bi = None, -1
        for i in range(1, len(pts) - 1):
            if fixed[i]:
                continue
            ar = area(i)
            if ar is None:
                continue
            if best is None or ar < best:
                best, bi = ar, i
        if best is None or best >= min_area:
            break
        del pts[bi]
        del fixed[bi]
        removed += 1
    return np.array(pts, float), removed


def _needles(a, P, ctx):
    """Needle spikes inside one edge: a tip whose two legs stay closer than tip_width.  The outline
    is closed across the needle's base and the needle becomes one wire standing on it (or goes, if
    too short to place).  Returns (new edge, [single-wire tips], count)."""
    pts = [np.asarray(p, float) for p in a]
    extra, count = [], 0
    for i in range(1, len(pts) - 1):
        p, q, r = pts[i - 1], pts[i], pts[i + 1]
        l1, l2 = np.hypot(*(q - p)), np.hypot(*(r - q))
        base = np.hypot(*(r - p))
        if min(l1, l2) > 1.2 and base < P.tip_width and base < 0.26 * min(l1, l2):     # apex sharper than ~15 deg
            m = (p + r) / 2
            if np.hypot(*(q - m)) >= ctx.min_len_keep:
                extra.append(np.array([m, q], float))
            pts[i] = m
            count += 1
    return np.array(pts, float), extra, count


def simplify_features(net, ctx, log):
    """Keep-region outlines: drop notches shallower than notch_depth and tips narrower than
    tip_width (by triangle area), but never below three tips if the drawing had three; needle
    spikes become a single wire.  Records before / after for the report."""
    P = ctx.P
    if not ctx.keep:
        return False
    changed = False
    for n, g, pg in ctx.keep:
        ft = ctx.feature_log(n)
        cells, union = region_cells(net, ctx, n)
        tips0 = count_tips(union) if union is not None else 0
        if ft['tips_before'] is None:
            ft['tips_before'] = tips0
        deg = net.degrees()
        prot = {k for k, dd in deg.items() if dd >= 3}
        idx = [i for i, a in enumerate(net.art) if ctx.region_of(LineString(a)) == n]
        if not idx:
            continue
        min_area = 0.5 * P.tip_width * P.notch_depth
        others = [LineString(a) for j, a in enumerate(net.art + net.frame)]
        for attempt in range(4):
            trial, extras, nrem, nneedle = {}, [], 0, 0
            for i in idx:
                b, r = visvalingam(net.art[i], min_area, prot)
                b, ex, nn = _needles(b, P, ctx)
                lb = LineString(b)
                ok = lb.is_simple or is_ring(b)
                if ok and (r or nn):
                    for j, o in enumerate(others):         # a smoothed outline must not cut another wire
                        if j != i and lb.crosses(o):
                            ok = False
                            break
                if not ok:
                    b, r, ex, nn = net.art[i], 0, [], 0
                trial[i] = b
                extras += ex
                nrem += r
                nneedle += nn
            if nrem == 0 and nneedle == 0:
                break
            art2 = [trial.get(j, a) for j, a in enumerate(net.art)] + extras
            saved_art, saved_frame = net.art, net.frame
            net.renode(art2)
            _, union2 = region_cells(net, ctx, n)
            tips1 = count_tips(union2) if union2 is not None else 0
            if tips1 >= min(3, tips0):
                ft['vertices_removed'] += nrem
                ft['needles'] += nneedle
                changed = True
                break
            net.art, net.frame = saved_art, saved_frame   # too blunt: try again, gentler
            min_area *= 0.5
    return changed
