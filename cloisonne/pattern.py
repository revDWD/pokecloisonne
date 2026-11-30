"""Master Pattern generation: raw polylines -> a clean, makeable wire pattern.

    raw     = load_svg(path)                    # hand-edited master_pattern.svg -> RawGeometry
    pattern = generate_pattern(raw, params)     # RawGeometry (from analysis or load_svg) -> Pattern

The cleaning passes work on a geom.Net and an internal `log` dict; generate_pattern() turns
both into a model.Pattern.  Nothing here prints or writes files.
"""
import math
import xml.etree.ElementTree as ET
from dataclasses import replace

import numpy as np
from shapely.geometry import LineString, Point
from shapely.ops import substring, nearest_points
import shapely

from .model import CloisonneError, DEFAULT_CARD, DEFAULT_FRAME_SNAP, Pattern, RawGeometry, frame_issues
from .geom import (GRID, MIN_SPACING, Net, analyse_wires, end_dir, faces_of, find_kinks, insert_vertex,
                   is_ring, key, parallel_stats, plen, rdp, rounded_rect, turn_angles)
from . import priority as prio
from .simplify import pass_gaps, pass_merge_cells, simplify_features


# --------------------------------------------------------------------------
# cleaning passes
# --------------------------------------------------------------------------
def drop(log, kind, arr, why):
    arr = np.asarray(arr, float)
    c = arr.mean(axis=0) if len(arr) else np.zeros(2)
    log['dropped'].append(dict(kind=kind, pts=arr, why=why, at=(float(c[0]), float(c[1]))))


def pass_spurs(net, limit, log, isolated=True, label='spur', ctx=None):
    """Remove dangling edges shorter than limit (with a priority Context: shorter than the minimum
    length of the edge's class). Returns True if anything changed."""
    changed = False
    base = limit
    while True:
        deg = net.degrees()
        keep, hit = [], False
        for a in net.art:
            if is_ring(a):
                keep.append(a)
                continue
            d0, d1 = deg[key(a[0])], deg[key(a[-1])]
            L = plen(a)
            limit = base
            if ctx is not None and (d0 == 1 or d1 == 1) and (L < max(base, ctx.min_len) or (ctx.strength == 1 and ctx.keep)):
                limit = ctx.min_len_for(a, dangling=True)
            if L < limit and ((d0 == 1) != (d1 == 1)):
                drop(log, label, a, 'open spur %.2f mm < %.2f mm' % (L, limit))
                hit = True
            elif L < limit and d0 == 1 and d1 == 1 and isolated:
                drop(log, 'short path', a, 'isolated open path %.2f mm < min-len %.2f mm' % (L, limit))
                hit = True
            else:
                keep.append(a)
        if not hit:
            return changed
        changed = True
        net.renode(keep)


def restore_tips(net, limit, log):
    """A sharp tip drawn with a pen of real width traces as a Y: the two sides merge a little before
    the point and a single stem runs on to it.  Left alone the stem is a "spur" and the tip is cut
    back; instead the two sides are carried on to the end of the stem.  Returns the number restored."""
    n = 0
    for _ in range(400):
        deg = net.degrees()
        ends = {}
        for i, a in enumerate(net.art):
            if is_ring(a):
                continue
            for e in (0, 1):
                ends.setdefault(key(a[0] if e == 0 else a[-1]), []).append((i, e))
        hit = None
        for i, a in enumerate(net.art):
            if is_ring(a) or plen(a) >= limit:
                continue
            for e in (0, 1):
                kn, kf = key(a[0] if e == 0 else a[-1]), key(a[-1] if e == 0 else a[0])
                if deg.get(kf, 0) != 1 or deg.get(kn, 0) != 3 or len(ends.get(kn, [])) != 3:
                    continue
                oth = [x for x in ends[kn] if x[0] != i]
                if len(oth) != 2 or oth[0][0] == oth[1][0]:
                    continue
                d = end_dir(a, e, 0.6)
                d1, d2 = (end_dir(net.art[j], ee, 1.0) for j, ee in oth)
                bis = d1 + d2
                nb = np.hypot(*bis)
                if nb < 1e-9 or float(np.dot(d1, d2)) < math.cos(math.radians(75)):
                    continue                              # the two sides must form a sharp V ...
                if float(np.dot(d, -bis / nb)) < math.cos(math.radians(30)):
                    continue                              # ... and the stem must point out of it
                hit = (i, e, oth)
                break
            if hit:
                break
        if hit is None:
            return n
        i, e, oth = hit
        a = net.art[i]
        tip = (a[-1] if e == 0 else a[0]).copy()
        new = []
        for j, b in enumerate(net.art):
            if j == i:
                continue
            for jj, ee in oth:
                if jj == j:
                    b = b.copy()
                    b[0 if ee == 0 else -1] = tip
            new.append(b)
        net.renode(new)
        n += 1
    return n


def pass_contract(net, P, log):
    """Collapse very short edges joining two junctions (skeleton X/T artefacts)."""
    changed = False
    for _ in range(200):
        deg = net.degrees()
        target = None
        for i, a in enumerate(net.art):
            if is_ring(a) or plen(a) >= P.snap:
                continue
            k0, k1 = key(a[0]), key(a[-1])
            if deg[k0] < 3 or deg[k1] < 3:
                continue
            f0, f1 = net.on_frame(a[0]), net.on_frame(a[-1])
            if f0 and f1:
                continue
            t = a[0] if f0 else a[-1] if f1 else (a[0] + a[-1]) / 2
            target = (i, k0, k1, np.array(t, float))
            break
        if target is None:
            return changed
        i, k0, k1, t = target
        new = []
        for j, b in enumerate(net.art):
            if j == i:
                continue
            b = b.copy()
            for e in (0, -1):
                if key(b[e]) in (k0, k1):
                    b[e] = t
            new.append(b)
        log['merged_junctions'] += 1
        net.renode(new)
        changed = True
    return changed


def pass_snap(net, P, log):
    """Pull dangling ends onto nearby wire / frame so cells close."""
    changed = False
    for _ in range(4):
        deg = net.degrees()
        art = net.art
        nA = len(art)
        lines = art + net.frame
        any_hit = False
        for i in range(nA):
            for end in (0, 1):
                a = lines[i]
                if is_ring(a):
                    break
                p = a[0] if end == 0 else a[-1]
                if deg.get(key(p), 0) != 1:
                    continue
                other_node = key(a[-1] if end == 0 else a[0])
                La = plen(a)
                if La < P.min_len and deg.get(other_node, 0) == 1:
                    continue              # isolated short stroke: will be dropped, never a snap source
                v = -end_dir(a, end, 1.0)
                best = None
                for j, b in enumerate(lines):
                    isf = j >= nA
                    lim = P.frame_snap if isf else P.snap
                    if j == i:
                        if La <= 4 * P.snap:
                            continue
                        ls = LineString(a)
                        g = substring(ls, 3 * P.snap, La) if end == 0 else substring(ls, 0, La - 3 * P.snap)
                    else:
                        if not isf and La < 4 * P.snap and other_node in (key(b[0]), key(b[-1])):
                            continue      # would only make a sliver next to its own junction
                        g = LineString(b)
                    d = g.distance(Point(p))
                    if d > lim:
                        continue
                    t = None
                    reach = lim if isf else (2 * d + 0.3)
                    inter = LineString([p, p + v * reach]).intersection(g)
                    if not inter.is_empty:
                        t = np.array(nearest_points(inter, Point(p))[0].coords[0])
                        d = float(np.hypot(*(t - p)))
                    elif isf:
                        continue          # frames: only a straight extension, never a sideways jog
                    else:
                        t = np.array(nearest_points(g, Point(p))[0].coords[0])
                    if best is None or d < best[0]:
                        best = (d, j, g, isf, t)
                if best is None:
                    continue
                d, j, g, isf, t = best
                if not isf and j != i:
                    for e in (0, -1):
                        if np.hypot(*(lines[j][e] - t)) < 0.5 * P.snap:
                            t = lines[j][e].copy()
                lines[j] = insert_vertex(lines[j], t)
                a = lines[i]
                if np.hypot(*(t - p)) < MIN_SPACING and len(a) > 2:
                    if end == 0:
                        a = np.vstack([t[None, :], a[1:]])
                    else:
                        a = np.vstack([a[:-1], t[None, :]])
                elif end == 0:
                    a = np.vstack([t[None, :], a])
                else:
                    a = np.vstack([a, t[None, :]])
                lines[i] = a
                deg[key(p)] = 0
                log['snapped'].append(dict(at=(float(p[0]), float(p[1])), d=float(np.hypot(*(t - p))),
                                           to='frame' if isf else 'wire'))
                any_hit = True
        if not any_hit:
            break
        net.frame = lines[nA:]
        net.renode(lines[:nA])
        changed = True
    return changed


def pass_parallel(net, P, log, ctx=None):
    """Drop a wire that runs parallel, closer than min-gap, to another line for most of its length.
    With a priority Context the less important of the two goes (a wire that is more important than
    its partner is left for the local gap pass, which makes the partner give way)."""
    changed = False
    for _ in range(300):
        st = parallel_stats(net, P)
        cand = [(plen(net.art[i]), i) for i, s in enumerate(st) if s['n'] >= 3 and s['frac'] > P.parallel_frac]
        if ctx is not None and cand:
            faces, adj = prio.cell_walls(net)
            cls = [ctx.edge_class(a, [faces[k].area for k in adj[q]]) for q, a in enumerate(net.art)]
            nA = len(net.art)
            # never drop the only wall between two real cells: of a bundle of close lines the last
            # one standing stays as the boundary (the strips between them are not cells)
            cand = [(L, i) for L, i in cand if prio.separates_cells(i, faces, adj, ctx) is None]
            rk = lambda j: prio.RANK['frame'] if (j is None or j >= nA) else prio.RANK[cls[j][0]]
            # the less important of the two goes; between equals, the shorter
            cand = [(L, i) for L, i in cand if rk(i) < rk(st[i]['partner']) or (
                rk(i) == rk(st[i]['partner']) and L <= plen(net.art[st[i]['partner']]) + 1e-9)]
        if not cand:
            return changed
        _, i = min(cand)
        s = st[i]
        tgt = 'the frame' if (s['partner'] is not None and s['partner'] >= len(net.art)) else 'another wire'
        drop(log, 'parallel wire', net.art[i],
             'runs parallel to %s closer than min-gap %.2f mm for %d%% of its length (double line collapsed)'
             % (tgt, P.min_gap, round(100 * s['frac'])))
        net.renode([a for j, a in enumerate(net.art) if j != i])
        changed = True
    return changed


def thin_midline(ring):
    """Centre line of a long thin closed outline: average of its two long sides."""
    r = ring[:-1]
    n = len(r)
    c = r.mean(axis=0)
    j = int(np.argmax(np.hypot(*(r - c).T)))
    i = int(np.argmax(np.hypot(*(r - r[j]).T)))
    j = int(np.argmax(np.hypot(*(r - r[i]).T)))
    r = np.roll(r, -i, axis=0)
    j = (j - i) % n
    h1 = LineString(r[:j + 1])
    h2 = LineString(np.vstack([r[j:], r[:1]])[::-1])
    m = max(3, int(math.ceil(max(h1.length, h2.length) / 0.3)))
    t = np.linspace(0, 1, m)
    p1 = shapely.get_coordinates(shapely.line_interpolate_point(h1, t, normalized=True))
    p2 = shapely.get_coordinates(shapely.line_interpolate_point(h2, t, normalized=True))
    mid = (p1 + p2) / 2
    # the tips are picked on a corner of the outline, so re-aim the last bit along the body
    ls = LineString(mid)
    cut = min(1.0, ls.length / 4)
    if ls.length > 4 * MIN_SPACING and cut > 0.2:
        body = np.array(substring(ls, cut, ls.length - cut).coords, float)
        d0, d1 = end_dir(body, 0, 1.0), end_dir(body, 1, 1.0)
        mid = np.vstack([body[0] - d0 * cut, body, body[-1] - d1 * cut])
    return mid


def pass_thin_loops(net, P, log, ctx=None):
    """Outlined strokes: a long thin cell whose two long sides are ONE wire (a closed loop, or a
    hairpin standing on another wire) is replaced by its centre line."""
    changed = False
    for _ in range(200):
        hit = None
        for f in faces_of(net):
            A, Pm = f.area, f.exterior.length
            if not (A > 1e-9 and (2 * A / Pm) < P.min_gap and Pm * Pm > 36 * A):
                continue
            ring = f.exterior.buffer(2e-3)
            E = [i for i, a in enumerate(net.art) if plen(a) > 0.6 * Pm and ring.covers(LineString(a))]
            if E and ctx is not None and ctx.on_silhouette(net.art[E[0]]):
                continue        # a thin tongue of the figure itself: its tip is opened up by the gap pass instead
            if E:
                hit = (f, E[0])
                break
        if hit is None:
            return changed
        f, i = hit
        A, Pm = f.area, f.exterior.length
        mid = rdp(thin_midline(np.array(f.exterior.coords, float)), P.tol)
        new = [a for j, a in enumerate(net.art) if j != i]
        if plen(mid) >= P.min_len:
            drop(log, 'thin loop', net.art[i],
                 'outlined stroke (mean width %.2f mm < min-gap %.2f mm) collapsed to its %.1f mm centre line'
                 % (2 * A / Pm, P.min_gap, plen(mid)))
            log['collapsed'] += 1
            new.append(mid)
        else:
            drop(log, 'thin loop', net.art[i], 'thin closed sliver (%.2f mm2, centre line shorter than min-len)' % A)
        net.renode(new)
        changed = True
    return changed


def chain_wires(net, through_deg, stats=None, min_len=0.0, weld=None):
    """Join edges into wires. Wire on edge cannot cross, so at every junction at most ONE pair of
    edges (the straightest; ties go to the longer) runs through; every other edge ends there."""
    art = net.art
    stats = stats if stats is not None else {}
    stats['crossings'] = 0
    stats['self_splits'] = 0
    ends = {}
    for i, a in enumerate(art):
        for e in (0, 1):
            ends.setdefault(key(a[0] if e == 0 else a[-1]), []).append((i, e))
    partner = {}
    for k, lst in ends.items():
        if len(lst) < 2:
            continue
        if net.on_frame(np.array(k, float) * GRID):
            continue                                    # nothing runs through a frame contact
        dirs = {ie: end_dir(art[ie[0]], ie[1]) for ie in lst}
        pairs = []
        for x in range(len(lst)):
            for y in range(x + 1, len(lst)):
                if lst[x][0] == lst[y][0]:
                    continue                            # the two ends of one loop edge
                c = float(np.clip(np.dot(dirs[lst[x]], -dirs[lst[y]]), -1, 1))
                dev = math.degrees(math.acos(c))
                if dev < through_deg:
                    # would ending the OTHER edges here leave a piece too short to make? then prefer not to
                    stub = any(plen(art[o[0]]) < min_len for o in lst if o not in (lst[x], lst[y]))
                    pairs.append((round(dev / 12.0), stub, -(plen(art[lst[x][0]]) + plen(art[lst[y][0]])), lst[x], lst[y]))
        if not pairs:
            continue
        pairs.sort(key=lambda t: t[:3])
        _, _, _, x, y = pairs[0]
        partner[x] = y
        partner[y] = x
        if any(q[3] not in (x, y) and q[4] not in (x, y) for q in pairs[1:]):
            stats['crossings'] += 1                     # a second line wanted to run through here
    def run():
        used = set()
        wires, terms = [], []

        def walk(i, e_in):
            pts = None
            first = (i, e_in)
            while True:
                used.add(i)
                a = art[i] if e_in == 0 else art[i][::-1]
                pts = a.copy() if pts is None else np.vstack([pts, a[1:]])
                nxt = partner.get((i, 1 - e_in))
                if nxt is None or nxt[0] in used:
                    terms.append((first, (i, 1 - e_in)))
                    return pts
                i, e_in = nxt

        for i in range(len(art)):
            for e in (0, 1):
                if i not in used and (i, e) not in partner:
                    wires.append(walk(i, e))
        for i in range(len(art)):
            if i not in used:
                wires.append(walk(i, 0))
        return wires, terms

    wires, terms = run()
    if weld is not None:
        # Rev 2: a piece too short to be a wire of its own (a flame leg between two dividers) is not
        # thrown away if it can be one bent wire with a neighbour: weld it on at the gentlest corner
        stats['welded'] = 0
        for _ in range(300):
            best = None
            for w, (t0, t1) in zip(wires, terms):
                if is_ring(w) or plen(w) >= weld(w):
                    continue
                for (i, e) in (t0, t1):
                    if (i, e) in partner:
                        continue
                    k = key(art[i][0] if e == 0 else art[i][-1])
                    if net.on_frame(np.array(k, float) * GRID):
                        continue
                    if any(x in partner for x in ends.get(k, [])):
                        continue                          # a wire already runs through here: a second would cross it
                    d = end_dir(art[i], e)
                    for (j, e2) in ends.get(k, []):
                        if j == i or (j, e2) in partner:
                            continue
                        c = float(np.clip(np.dot(d, -end_dir(art[j], e2)), -1, 1))
                        dev = math.degrees(math.acos(c))
                        if dev < 150 and (best is None or dev < best[0]):
                            best = (dev, (i, e), (j, e2))
            if best is None:
                break
            _, x, y = best
            partner[x] = y
            partner[y] = x
            stats['welded'] += 1
            wires, terms = run()

    def split_self(w):
        """A wire may not touch itself (except a loop closing on its own start)."""
        seen = {}
        n = len(w)
        for j in range(n):
            k = key(w[j])
            if k in seen and not (seen[k] == 0 and j == n - 1):
                i = seen[k]
                stats['self_splits'] += 1
                parts = [w[:i + 1], w[i:j + 1], w[j:]]
                out = []
                for q in parts:
                    if len(q) >= 2 and plen(q) > GRID * 2:
                        out += split_self(q)
                return out
            seen[k] = j
        return [w]

    out = []
    for w in wires:
        out += split_self(w)
    return out


def simplify_protected(w, tol, prot):
    idx = [0] + [i for i in range(1, len(w) - 1) if key(w[i]) in prot] + [len(w) - 1]
    out = [w[:1]]
    for a, b in zip(idx[:-1], idx[1:]):
        out.append(rdp(w[a:b + 1], tol)[1:])
    return np.vstack(out)


def fillet_wire(w, P, prot):
    """Replace over-tight corners by arcs of min_radius where the legs allow it."""
    th, rad = turn_angles(w)
    n = len(w)
    out = [w[0]]
    kink_t = math.radians(P.kink_angle)
    for i in range(1, n - 1):
        p = w[i]
        t = th[i]
        if key(p) in prot or t < math.radians(20) or not (rad[i] < P.min_radius or t > kink_t) or t > math.radians(170):
            out.append(p)
            continue
        a, b = w[i - 1], w[i + 1]
        u, v = (p - a), (b - p)
        l1, l2 = np.hypot(*u), np.hypot(*v)
        u, v = u / l1, v / l2
        R = P.min_radius * 1.05
        d = min(R * math.tan(t / 2), 0.45 * l1, 0.45 * l2)
        r = d / math.tan(t / 2)
        if d < 0.2 or r < P.min_radius * 0.99:      # legs too short for a legal arc: leave the kink alone
            out.append(p)
            continue
        sgn = 1.0 if (u[0] * v[1] - u[1] * v[0]) > 0 else -1.0
        t1 = p - u * d
        c = t1 + sgn * np.array([-u[1], u[0]]) * r
        ns = max(1, int(math.ceil(t / math.radians(35))))
        while ns > 1 and 2 * r * math.sin(t / (2 * ns)) < MIN_SPACING * 1.1:
            ns -= 1
        a0 = math.atan2(t1[1] - c[1], t1[0] - c[0])
        for k in range(ns + 1):
            ang = a0 + sgn * t * k / ns
            out.append(c + r * np.array([math.cos(ang), math.sin(ang)]))
    out.append(w[-1])
    return np.array(out, float)


def enforce_spacing(w, prot, log):
    w = np.round(np.asarray(w, float), 2)
    kept = [0]
    for i in range(1, len(w) - 1):
        if np.hypot(*(w[i] - w[kept[-1]])) >= MIN_SPACING - 1e-9:
            kept.append(i)
        elif key(w[i]) in prot and kept[-1] != 0 and key(w[kept[-1]]) not in prot:
            kept[-1] = i
            if len(kept) > 1 and np.hypot(*(w[i] - w[kept[-2]])) < MIN_SPACING - 1e-9:
                kept.pop()
                log['nudged'] += 1
        elif key(w[i]) in prot:
            log['nudged'] += 1
    while len(kept) > 1 and np.hypot(*(w[-1] - w[kept[-1]])) < MIN_SPACING - 1e-9:
        if key(w[kept[-1]]) in prot:
            log['nudged'] += 1
        kept.pop()
    kept.append(len(w) - 1)
    out = w[kept]
    if len(out) == 2 and np.hypot(*(out[1] - out[0])) < MIN_SPACING - 1e-9:
        return None
    return out


def find_pins(wires, P, card):
    cands = []
    off = P.pin_d / 2 + P.wire_t / 2
    for w in wires:
        th, _ = turn_angles(w)
        n = len(w)
        closed = is_ring(w)
        for i in range(n):
            if th[i] <= math.radians(P.pin_angle):
                continue
            a = w[i - 1] if i > 0 else w[n - 2]
            b = w[i + 1] if i < n - 1 else w[1]
            if (i == 0 or i == n - 1) and not closed:
                continue
            u = (w[i] - a) / np.hypot(*(w[i] - a))
            v = (b - w[i]) / np.hypot(*(b - w[i]))
            ins = v - u
            ins /= max(np.hypot(*ins), 1e-9)
            # a pin tangent to both legs sits at off / cos(turn/2) along the bisector (capped for hairpins)
            c = w[i] + ins * min(off / max(math.cos(th[i] / 2), 1e-6), P.pin_offset_cap * off)
            if P.pin_d / 2 <= c[0] <= card[0] - P.pin_d / 2 and P.pin_d / 2 <= c[1] <= card[1] - P.pin_d / 2:
                cands.append((th[i], c))
    cands.sort(key=lambda t: -t[0])
    pins = []
    skipped = 0
    for _, c in cands:
        if len(pins) >= P.max_pins:
            skipped += 1
            continue
        if all(np.hypot(*(c - q)) >= max(P.pin_spacing, 2.6) for q in pins):
            pins.append(c)
        else:
            skipped += 1
    pins.sort(key=lambda c: (-c[1], c[0]))
    return [np.round(c, 2) for c in pins], len(cands), skipped


def new_log():
    return dict(dropped=[], warnings=[], notes=[], snapped=[], merged_junctions=0, collapsed=0,
                nudged=0, _warned=set())


def clean_loop(net, P, log, ctx):
    for _ in range(50):
        ch = pass_contract(net, P, log)
        ch |= pass_spurs(net, P.min_len, log, ctx=ctx)
        ch |= pass_thin_loops(net, P, log, ctx)
        ch |= pass_parallel(net, P, log, ctx)
        ch |= pass_merge_cells(net, ctx, log)
        ch |= pass_gaps(net, ctx, log)
        if not ch:
            break
        pass_snap(net, P, log)


def shorten_end(w, end, d):
    """Trim d mm off one end of polyline w (end 0 = start, 1 = finish), keeping point spacing."""
    if end == 0:
        return shorten_end(w[::-1], 1, d)[::-1]
    ls = LineString(w)
    if ls.length < d + 2 * MIN_SPACING:
        return w
    body = np.array(substring(ls, 0, ls.length - d).coords, float)
    body = np.round(body, 2)
    while len(body) > 2 and np.hypot(*(body[-1] - body[-2])) < MIN_SPACING:
        body = np.vstack([body[:-2], body[-1:]])
    return body


# --------------------------------------------------------------------------
# the generation stage (raster and SVG routes both end up here)
# --------------------------------------------------------------------------
def generate_pattern(raw, params):
    """RawGeometry + PatternParams -> Pattern.

    raw     model.RawGeometry from analysis.analyse_image() or load_svg(); a plain list of
            polylines (Nx2, card mm) is accepted too
    params  PatternParams; not modified.  The Pattern carries the effective copy: card Nones
            filled (from the SVG page / frame layer when there is one) and frame_snap decided
            (params.frame_snap, else the analysis hint, else 1.4 mm).
    """
    if not isinstance(raw, RawGeometry):
        raw = RawGeometry(polylines=list(raw), source='polylines')
    P = params.resolved(card_size=raw.card_size, frames=raw.frames, frame_roles=raw.frame_roles)   # Rev 2.1: roles
    if P.frame_snap is None:
        P = replace(P, frame_snap=raw.frame_snap_hint if raw.frame_snap_hint is not None else DEFAULT_FRAME_SNAP)
    log = new_log()
    log['notes'] += raw.notes
    log['warnings'] += raw.warnings
    log['dropped'] += raw.dropped
    log['warnings'] += frame_issues(P.card, P.wire)       # Rev 2.1: frame set sanity
    frame_rects = P.frames
    # ---- priority inputs: keep / ignore regions, the rectangle the art was mapped into ------------
    regions = list(raw.regions)
    if raw.art_rect is None:                              # SVG / polyline route: options are card mm
        regions += prio.regions_to_mm(P.keep_regions, 'keep') + prio.regions_to_mm(P.ignore_regions, 'ignore')
    ctx = prio.Context(P, regions, raw.art_rect)
    polys = [np.asarray(p, float) for p in raw.polylines if len(p) >= 2]
    clutter_len = sum(plen(it['pts']) for it in raw.dropped if it['kind'] == 'clutter')
    polys, gone = prio.clip_ignored(polys, ctx)
    for g in gone:
        drop(log, 'clutter', g, 'inside an ignore region')
        clutter_len += plen(g)
    if P.auto_clutter:
        wx, wy, ww, wh = P.window
        keep_prep = prio.prep(prio.unary_union([g for _, g, _ in ctx.keep])) if ctx.keep else None
        polys, gone, notes = prio.remove_border_duplicate(polys, [raw.art_rect, (wx, wy, wx + ww, wy + wh)], P, keep_prep)
        for g in gone:
            drop(log, 'clutter', g, 'the art box\'s own border line (straight, along the edge of the art box)')
            clutter_len += plen(g)
        log['notes'] += notes
    net = Net(frame_rects)
    tol = P.tol
    net.renode([rdp(p, tol) for p in polys])
    drawn_len = sum(plen(a) for a in net.art)
    pass_contract(net, P, log)
    # skeleton whiskers / tiny stubs go first so they cannot be "snapped" into slivers
    tips = restore_tips(net, min(P.min_len, max(P.snap, 1.0)) * 1.5, log)
    if tips:
        log['notes'].append('%d sharp tip(s) restored (the pen width had merged the two sides just before the point)' % tips)
    pass_spurs(net, min(P.min_len, max(P.snap, 1.0)), log, isolated=False, label='spur')
    pass_snap(net, P, log)
    # ---- the main figure, card clutter, the drawing as it was (for the per-class bookkeeping) ----
    ctx.update_figure(net)
    if P.auto_clutter:
        idx, notes = prio.find_clutter(net, ctx)
        if idx:
            for i in idx:
                drop(log, 'clutter', net.art[i], 'card clutter: small group of strokes cut off by the art-box edge')
                clutter_len += plen(net.art[i])
            drawn_len -= sum(plen(net.art[i]) for i in idx)
            gone = set(idx)
            net.renode([a for j, a in enumerate(net.art) if j not in gone])
            log['notes'] += notes
            ctx.update_figure(net)
    if P.auto_features:
        for r in prio.auto_feature_regions(net, ctx):
            ctx.add_region(r)
            log['notes'].append('auto feature: a cluster of small cells on the figure at (%.1f, %.1f) is treated as a '
                                'keep region' % tuple(np.asarray(r['pts']).mean(axis=0)))
    snapshot = [(c, a) for (c, _), a in zip(prio.edge_classes(net, ctx), net.art)]
    for n, g, _ in ctx.keep:
        ft = ctx.feature_log(n)
        cells, union = prio.region_cells(net, ctx, n)
        ft['cells_before'] = len(cells)
        ft['tips_before'] = prio.count_tips(union) if union is not None else 0
    clean_loop(net, P, log, ctx)
    if simplify_features(net, ctx, log):
        clean_loop(net, P, log, ctx)
    # no wire shorter than min-len may be emitted, including pieces between two junctions
    cst = {}
    kept_short = set()
    for _ in range(400):
        wires = chain_wires(net, P.through_angle, cst, P.min_len, weld=ctx.min_len_for)
        short = [w for w in wires if plen(w) < ctx.min_len_for(w) and key(np.round(w.mean(axis=0), 1)) not in kept_short]
        if not short:
            break
        w = min(short, key=plen)
        victim = None
        if ctx.on_silhouette(w):
            # a short stretch of the figure's outline between two side lines: the outline stays whole,
            # the less important line that chopped it up goes instead
            ends_w = {key(w[0]), key(w[-1])}
            side = [x for x in wires if x is not w and not ctx.on_silhouette(x) and not is_ring(x)
                    and ({key(x[0]), key(x[-1])} & ends_w)]
            if side:
                victim = min(side, key=plen)
        if victim is None and ctx.on_silhouette(w) and plen(w) >= 1.0:
            # nothing less important to remove: a short outline wire is better than a hole in the outline
            kept_short.add(key(np.round(w.mean(axis=0), 1)))
            log['warnings'].append('wire %.1f mm long at (%.1f, %.1f) is shorter than min-len %.1f mm but is part of the '
                                   'figure outline: kept (place it with tweezers)'
                                   % (plen(w), w[:, 0].mean(), w[:, 1].mean(), ctx.min_len_for(w)))
            continue
        if victim is not None:
            drop(log, 'short wire', victim, 'ends on the figure outline %.2f mm from another junction: it would cut the '
                 'outline into a piece too short to form (%.2f mm < min-len %.2f mm)' % (plen(w), plen(w), ctx.min_len_for(w)))
            w = victim
        else:
            if plen(w) >= ctx.min_len_keep and prio.note_cell_merge(net, ctx, log, w, None):
                # the only wall between two fillable cells: a short wire is better than a lost colour boundary
                ctx.cell_merges.pop()
                kept_short.add(key(np.round(w.mean(axis=0), 1)))
                log['warnings'].append('wire %.1f mm long at (%.1f, %.1f) is shorter than min-len %.1f mm but is the only '
                                       'wall between two cells: kept (place it with tweezers)'
                                       % (plen(w), w[:, 0].mean(), w[:, 1].mean(), ctx.min_len_for(w)))
                continue
            prio.note_cell_merge(net, ctx, log, w, 'a wire piece shorter than min-len')
            drop(log, 'short wire', w, 'piece between junctions %.2f mm < min-len %.2f mm (too short to form and place)'
                 % (plen(w), ctx.min_len_for(w)))
        net.renode([x for x in wires if x is not w])
        clean_loop(net, P, log, ctx)
    net.art = [simplify_protected(a, tol, ctx.protect) for a in net.art]
    net.renode()

    deg = net.degrees()
    prot = {k for k, d in deg.items() if d >= 3} | ctx.protect
    wires = chain_wires(net, P.through_angle, cst, P.min_len, weld=ctx.min_len_for)
    wires = [simplify_protected(w, tol, prot) for w in wires]
    npts = sum(len(w) for w in wires)
    tol0 = tol
    while npts > P.max_points and tol < 2.0:
        tol *= 1.3
        wires = [simplify_protected(w, tol, prot) for w in wires]
        npts = sum(len(w) for w in wires)
    if tol != tol0:
        log['notes'].append('point budget %d exceeded: simplification tolerance raised automatically from %.3f to %.3f mm'
                            % (P.max_points, tol0, tol))
    if P.smooth:
        before = len(find_kinks(wires, P))
        wires = [fillet_wire(w, P, prot) for w in wires]
        log['notes'].append('--smooth: corners filleted towards radius %.2f mm; kinks %d -> %d'
                            % (P.min_radius, before, len(find_kinks(wires, P))))
    prot2 = {key(np.round(np.array(k) * GRID, 2)) for k in prot}
    final = []
    for w in wires:
        o = enforce_spacing(w, prot2, log)
        if o is None:
            drop(log, 'degenerate', w, 'shorter than the 0.3 mm point spacing after rounding')
        else:
            final.append(o)
    final.sort(key=lambda w: (-round(float(w[:, 1].max()), 1), float(w[:, 0].min())))
    if sum(len(w) for w in final) > P.max_points:
        log['warnings'].append('still %d points (> budget %d) - simplify the art' % (sum(len(w) for w in final), P.max_points))

    pins, pin_cands, pin_skipped = find_pins(final, P, P.card_size)
    info = analyse_wires(final, frame_rects, P)
    scad = []
    for q, w in zip(info, final):
        for e, (kind, _, _) in zip((0, 1), q['ends']):
            if kind in ('frame', 'wire') and P.butt_gap > 0:
                w = shorten_end(w, e, P.butt_gap)
        scad.append(w)
    kept = sum(plen(w) for w in final)
    stats = dict(drawn_len=drawn_len, kept_len=kept, kept_pct=(100.0 * kept / drawn_len if drawn_len > 0 else 100.0),
                 tol_used=tol, crossings_split=cst.get('crossings', 0), self_splits=cst.get('self_splits', 0),
                 merged_junctions=log['merged_junctions'], collapsed=log['collapsed'], nudged=log['nudged'],
                 pin_cands=pin_cands, pin_skipped=pin_skipped, clutter_len=clutter_len,
                 merged_cells=log.get('merged_cells', 0), gap_fixes=ctx.gap_fixes)
    # ---- priority record: class of every wire, drawn / kept per class, what happened to each feature
    wire_class, wire_region = prio.classify_wires(final, frame_rects, ctx)
    fnet = Net(frame_rects)
    fnet.renode(list(final))
    feats = []
    for n, g, _ in ctx.keep:
        ft = ctx.feature_log(n)
        cells, union = prio.region_cells(fnet, ctx, n)
        ft['cells_after'] = len(cells)
        ft['tips_after'] = prio.count_tips(union) if union is not None else 0
        ft['area_after'] = float(union.area) if union is not None else 0.0
        ft['wires'] = [i for i, r in enumerate(wire_region) if r == n]
        feats.append({k: v for k, v in ft.items() if k != 'events'})
    for it in log['dropped']:
        if it['kind'] in ('clutter', 'dot', 'gap', 'small cell') or len(it['pts']) < 2:
            continue
        n = ctx.region_of(LineString(it['pts']))
        if n >= 0:
            for ft in feats:
                if ft['region'] == n and 'runs closer' not in it['why']:
                    ft['dropped'] += 1
                    ft['dropped_len'] += plen(it['pts'])
    pri = dict(level=ctx.level, keep_strength=ctx.strength, classes=prio.class_stats(snapshot, clutter_len, final, wire_class), features=feats,
               figure=[np.round(np.array(g.exterior.coords), 2) for g in getattr(ctx.figure, 'geoms', [ctx.figure])]
               if ctx.figure is not None else [],
               unresolved=[dict(d=float(d), at=[float(at[0]), float(at[1])], why=why) for d, at, why in ctx.unresolved])
    pri['weighted_kept_pct'] = prio.weighted_kept_pct(pri['classes'])
    if raw.art_rect is not None:
        pri['art_rect'] = [float(v) for v in raw.art_rect]
    log['notes'] += prio.priority_notes(pri, ctx.regions)
    if ctx.cell_merges:
        pri['cells_merged'] = ctx.cell_merges
        log['warnings'].append('%d colour boundary(ies) lost - two fillable cells became one because their only wall was '
                               'removed: %s' % (len(ctx.cell_merges), '; '.join(
                                   '%.0f + %.0f mm2 at (%.1f, %.1f) (%s)' % (m['areas'][0], m['areas'][1], m['at'][0], m['at'][1], m['why'])
                                   for m in ctx.cell_merges[:6])))
    if ctx.unresolved:
        log['warnings'].append('%d close approach(es) between two stretches of the figure outline were left as drawn '
                               '(the silhouette is not moved): %s' % (len(ctx.unresolved), '; '.join(
                                   '%.2f mm at (%.1f, %.1f)' % (d, at[0], at[1]) for d, at, _ in ctx.unresolved[:6])))
    return Pattern(name=P.name, params=P, frames=[list(r) for r in frame_rects], wires=final, wires_scad=scad,
                   pins=pins, dropped=log['dropped'], snapped=log['snapped'], notes=log['notes'],
                   warnings=log['warnings'], stats=stats, source=raw.source, wire_class=wire_class,
                   wire_region=wire_region, regions=ctx.regions, priority=pri)


# --------------------------------------------------------------------------
# SVG reading (human-edited route)
# --------------------------------------------------------------------------
UNIT_MM = {'mm': 1.0, 'cm': 10.0, 'in': 25.4, 'px': 25.4 / 96, 'pt': 25.4 / 72, 'pc': 25.4 / 6, '': None}
IGNORE_IDS = {'guide', 'guides', 'card', 'cut', 'dropped', 'notes', 'pins'}
SKIP_TAGS = {'defs', 'clipPath', 'mask', 'symbol', 'marker', 'pattern', 'metadata', 'namedview', 'title', 'desc',
             'text', 'image', 'style'}
INK = '{http://www.inkscape.org/namespaces/inkscape}'


def _num(s, default=0.0):
    if s is None:
        return default
    s = s.strip()
    for u in ('mm', 'cm', 'in', 'px', 'pt', 'pc'):
        if s.endswith(u):
            s = s[:-len(u)]
            break
    try:
        return float(s)
    except ValueError:
        return default


def _length_mm(s):
    if not s:
        return None
    s = s.strip()
    for u in ('mm', 'cm', 'in', 'px', 'pt', 'pc'):
        if s.endswith(u):
            return float(s[:-len(u)]) * UNIT_MM[u]
    return None if s.endswith('%') else float(s)


def _flatten_path(d, scale):
    from svgpathtools import parse_path, Line
    out = []
    path = parse_path(d)
    for sub in path.continuous_subpaths():
        pts = [sub[0].start]
        for seg in sub:
            if isinstance(seg, Line):
                pts.append(seg.end)
            else:
                try:
                    L = seg.length(error=1e-3)
                except Exception:
                    L = abs(seg.end - seg.start) * 1.5
                n = int(min(400, max(6, math.ceil(L * scale / 0.1))))
                pts.extend(seg.point(k / n) for k in range(1, n + 1))
        arr = np.array([[p.real, p.imag] for p in pts], float)
        if sub.isclosed() or (len(arr) > 2 and np.hypot(*(arr[0] - arr[-1])) < 1e-9):
            arr[-1] = arr[0]
        out.append(arr)
    return out


def load_svg(src, name=None):
    """A (hand-edited) master_pattern.svg -> RawGeometry.

    src: path, or the SVG text as bytes.  Paths / shapes in the "art" layer (or, with no such
    layer, everything outside the "frame" / guide layers) become polylines; rectangles in the
    "frame" layer become RawGeometry.frames; the page size becomes RawGeometry.card_size.
    """
    from pathlib import Path
    from svgpathtools.parser import parse_transform
    log = dict(notes=[], warnings=[])
    try:
        if isinstance(src, (bytes, bytearray)):
            path = name or 'uploaded SVG'
            root = ET.fromstring(bytes(src))
        else:
            path = Path(src)
            if not path.is_file():
                raise CloisonneError('error: input file not found: %s' % path)
            name = name or path.name
            root = ET.parse(str(path)).getroot()
    except ET.ParseError as e:
        raise CloisonneError('error: %s is not a readable SVG file (%s)' % (path, e))
    tag = lambda e: e.tag.split('}')[-1]
    if tag(root) != 'svg':
        raise CloisonneError('%s is not an SVG file' % path)
    vb = [float(v) for v in root.get('viewBox', '').replace(',', ' ').split()] if root.get('viewBox') else None
    wmm, hmm = _length_mm(root.get('width')), _length_mm(root.get('height'))
    if vb is None:
        vb = [0, 0, wmm or DEFAULT_CARD[0], hmm or DEFAULT_CARD[1]]
    sx = (wmm / vb[2]) if wmm else 1.0
    sy = (hmm / vb[3]) if hmm else sx
    if abs(sx - 1) > 1e-6 or abs(sy - 1) > 1e-6:
        log['notes'].append('SVG user units scaled by %.5f x %.5f to millimetres' % (sx, sy))
    card = (vb[2] * sx, vb[3] * sy)
    base = np.array([[sx, 0, -vb[0] * sx], [0, sy, -vb[1] * sy], [0, 0, 1]], float)
    items = []          # (role, kind, polyline(s) in svg-mm, rect info)

    def emit(role, arr, M, rect=None):
        h = np.column_stack([arr, np.ones(len(arr))]) @ M.T
        items.append((role, h[:, :2], rect))

    def walk(el, M, role):
        t = tag(el)
        if t in SKIP_TAGS:
            return
        if el.get('transform'):
            M = M @ np.array(parse_transform(el.get('transform')), float)
        if 'display:none' in (el.get('style') or '').replace(' ', '') or el.get('display') == 'none':
            return
        if t in ('g', 'svg', 'a', 'switch'):
            names = {(el.get('id') or '').lower(), (el.get(INK + 'label') or '').lower()}
            r = role
            if 'art' in names:
                r = 'art'
            elif 'frame' in names:
                r = 'frame'
            elif 'keep' in names:
                r = 'region-keep'
            elif 'ignore' in names:
                r = 'region-ignore'
            elif names & IGNORE_IDS:
                r = 'ignore'
            for ch in el:
                walk(ch, M, r)
            return
        scale = math.sqrt(abs(M[0, 0] * M[1, 1] - M[0, 1] * M[1, 0]))
        if t == 'path' and el.get('d'):
            for arr in _flatten_path(el.get('d'), scale):
                emit(role, arr, M)
        elif t == 'line':
            emit(role, np.array([[_num(el.get('x1')), _num(el.get('y1'))], [_num(el.get('x2')), _num(el.get('y2'))]]), M)
        elif t in ('polyline', 'polygon'):
            v = [float(q) for q in (el.get('points') or '').replace(',', ' ').split()]
            arr = np.array(v[:len(v) // 2 * 2], float).reshape(-1, 2)
            if len(arr) >= 2:
                if t == 'polygon':
                    arr = np.vstack([arr, arr[:1]])
                emit(role, arr, M)
        elif t == 'rect':
            x, y, w, h = (_num(el.get(k)) for k in ('x', 'y', 'width', 'height'))
            rx = el.get('rx') or el.get('ry')
            rx = _num(rx) if rx else 0.0
            if w > 0 and h > 0:
                fr_role = (el.get('data-role') or (el.get('id') or '').lower().replace('frame_', '').replace('frame-', ''))
                emit(role, rounded_rect(x, y, w, h, rx), M,
                     rect=(x, y, w, h, rx * scale, fr_role if fr_role in ('outer', 'middle', 'window') else ''))
        elif t in ('circle', 'ellipse'):
            cx, cy = _num(el.get('cx')), _num(el.get('cy'))
            rx = _num(el.get('r')) if t == 'circle' else _num(el.get('rx'))
            ry = rx if t == 'circle' else _num(el.get('ry'))
            if rx > 0 and ry > 0:
                n = int(min(360, max(16, math.ceil(2 * math.pi * max(rx, ry) * scale / 0.1))))
                a = np.linspace(0, 2 * math.pi, n + 1)
                arr = np.column_stack([cx + rx * np.cos(a), cy + ry * np.sin(a)])
                arr[-1] = arr[0]
                emit(role, arr, M)

    walk(root, base, None)
    flip = lambda a: np.column_stack([a[:, 0], card[1] - a[:, 1]])
    has_art = any(r == 'art' for r, _, _ in items)
    polys = [flip(a) for r, a, _ in items if (r == 'art' if has_art else r is None)]
    if not has_art:
        log['notes'].append('no group/layer with id "art" found: using all geometry outside "frame"/guide groups')
    frames = []
    for r, a, rect in items:
        if r != 'frame':
            continue
        a = flip(a)
        x0, y0 = a.min(axis=0)
        x1, y1 = a.max(axis=0)
        w, h = x1 - x0, y1 - y0
        if w < 1e-6 or h < 1e-6 or not is_ring(a):
            polys.append(a)
            log['warnings'].append('open/degenerate shape in the "frame" group treated as art')
            continue
        dist = np.minimum.reduce([a[:, 0] - x0, x1 - a[:, 0], a[:, 1] - y0, y1 - a[:, 1]])
        rr = float(dist.max() / (1 - 1 / math.sqrt(2)))
        rr = 0.0 if rr < 0.05 else round(rr, 2)
        if rect is not None and abs(rect[4] - rr) < 0.1:   # Rev 2.1: a <rect>'s own rx is exact (3.035 must survive)
            rr = round(float(rect[4]), 4)
        ref = LineString(rounded_rect(x0, y0, w, h, rr, seg=24))
        if max(ref.distance(Point(p)) for p in a) > 0.06:
            polys.append(a)
            log['warnings'].append('non-rectangular shape in the "frame" group treated as art')
            continue
        frames.append([round(float(x0), 3), round(float(y0), 3), round(float(w), 3), round(float(h), 3), rr,
                       rect[5] if rect is not None else ''])
    frames.sort(key=lambda f: -f[2] * f[3])
    frame_roles = [f[5] for f in frames]                   # Rev 2.1: roles written by master_svg (data-role)
    frames = [f[:5] for f in frames]
    regions = []
    for r, a, _ in items:                                  # groups "keep" / "ignore": priority regions
        if r in ('region-keep', 'region-ignore') and len(a) >= 3:
            a = flip(a)
            regions.append(dict(kind=r.split('-')[1], pts=a[:-1] if is_ring(a) else a, source='svg'))
    return RawGeometry(polylines=polys, source='SVG %s' % (name or 'upload'), notes=log['notes'],
                       warnings=log['warnings'], frames=frames, frame_roles=frame_roles, card_size=card, regions=regions)
