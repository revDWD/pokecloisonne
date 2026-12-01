"""Stages 4 and 5: regions, colour splits, and the texture-versus-wall decision for thin lines.

Everything works on integer label images (0 never occurs after `assign_nearest`):

    structural ink (closed over small gaps)  ->  free space  ->  connected components = regions
    fat ink blobs                            ->  regions of their own (pupils)
    ink pixels                               ->  the label of the nearest region (so the boundary
                                                  between two regions falls on the stroke's centre line)
    sharp colour steps inside a region       ->  split it, when both parts are big enough and differ
    thin ink                                 ->  texture unless it separates different colours or closes a cell
"""
import numpy as np
import cv2

from .ink import disk


# --------------------------------------------------------------------------
# label helpers
# --------------------------------------------------------------------------
def assign_nearest(labels):
    """Fill the zeros of a label image with the label of the nearest non-zero pixel."""
    zero = labels == 0
    if not zero.any():
        return labels
    src = zero.astype(np.uint8)
    _, lab = cv2.distanceTransformWithLabels(src, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    # zero pixels of `src` (= the seeds) carry the labels; map every label to the region of its seed
    ys, xs = np.nonzero(~zero)
    table = np.zeros(int(lab.max()) + 1, labels.dtype)
    table[lab[ys, xs]] = labels[ys, xs]
    out = table[lab]
    out[~zero] = labels[~zero]
    return out


def relabel(labels):
    """Consecutive labels 1..n; returns (labels, n)."""
    u, inv = np.unique(labels, return_inverse=True)
    inv = inv.reshape(labels.shape).astype(np.int32)
    if u[0] == 0:
        return inv, len(u) - 1
    return inv + 1, len(u)


def boundary_map(labels):
    """bool image: pixel has a 4-neighbour with another label"""
    b = np.zeros(labels.shape, bool)
    d = labels[:, :-1] != labels[:, 1:]
    b[:, :-1] |= d
    b[:, 1:] |= d
    d = labels[:-1, :] != labels[1:, :]
    b[:-1, :] |= d
    b[1:, :] |= d
    return b


def adjacency(labels, near_ink=None):
    """{(a, b): [boundary_length_px, ink_fraction]} for a < b.  near_ink: bool image, True where a
    boundary pixel counts as running along ink."""
    out = {}
    N = int(labels.max()) + 1
    for A, B, ni in ((labels[:, :-1], labels[:, 1:], None if near_ink is None else near_ink[:, :-1]),
                     (labels[:-1, :], labels[1:, :], None if near_ink is None else near_ink[:-1, :])):
        m = A != B
        if not m.any():
            continue
        a, b = A[m], B[m]
        lo, hi = np.minimum(a, b).astype(np.int64), np.maximum(a, b).astype(np.int64)
        code = lo * N + hi
        u, inv, cnt = np.unique(code, return_inverse=True, return_counts=True)
        ink = np.bincount(inv, weights=ni[m].astype(float), minlength=len(u)) if ni is not None else np.zeros(len(u))
        for c, n, k in zip(u, cnt, ink):
            key = (int(c // N), int(c % N))
            e = out.setdefault(key, [0, 0.0])
            e[0] += int(n)
            e[1] += float(k)
    for k, e in out.items():
        e[1] = e[1] / e[0] if e[0] else 0.0
    return out


# --------------------------------------------------------------------------
# partition by structural ink
# --------------------------------------------------------------------------
def bridge_gaps(S, wb, maxd_factor=4.0, cone_deg=38.0):
    """Close brush-lift gaps larger than morphological closing can: every free end of the skeleton of the
    structural ink is extended along its own direction to the nearest other ink within maxd_factor x wb,
    when that ink lies inside a cone round the direction.  Returns (S with the bridges drawn, number of bridges)."""
    from skimage.morphology import skeletonize
    from scipy.spatial import cKDTree
    sk = skeletonize(S)
    nb = cv2.filter2D(sk.astype(np.uint8), cv2.CV_16S, np.ones((3, 3), np.float32), borderType=cv2.BORDER_CONSTANT) - 1
    ends = np.argwhere(sk & (nb == 1))
    if len(ends) == 0:
        return S, 0
    pts = np.argwhere(sk)
    tree = cKDTree(pts)
    etree = cKDTree(ends)
    maxd = maxd_factor * wb
    out = S.astype(np.uint8).copy()
    n = 0
    cosc = np.cos(np.radians(cone_deg))
    for e in ends:
        near = pts[tree.query_ball_point(e, 1.6 * wb)]
        c = near.mean(axis=0)
        d = e - c
        nd = np.hypot(*d)
        if nd < 1e-6:
            continue
        d = d / nd
        cand = pts[tree.query_ball_point(e, maxd)]
        v = cand - e
        dist = np.hypot(v[:, 0], v[:, 1])
        ok = dist > 1.8 * wb
        ok &= (v @ d) / np.maximum(dist, 1e-6) >= cosc
        # not part of the stroke's own end: skip candidates close to the points used for the direction
        own = np.hypot(*(cand[:, None, :] - near[None, :, :]).transpose(2, 0, 1)).min(axis=1) < 1.3 * wb if len(near) else np.zeros(len(cand), bool)
        ok &= ~own
        if ok.any():
            # a brush lift leaves two free ends facing each other; a free end that merely points at some other stroke is
            # a deliberate dangling line (mouth, whisker) and is left alone, unless the stroke is almost touching it
            qd, qi = etree.query(cand, k=min(2, len(ends)))
            qd, qi = np.atleast_2d(qd.T).T, np.atleast_2d(qi.T).T
            me = (ends == e).all(axis=1).nonzero()[0][0]
            qd = np.where(qi == me, 1e9, qd)
            d_end = qd.min(axis=1)
            ok &= (dist <= 2.4 * wb) | (d_end <= 1.8 * wb)
        if not ok.any():
            continue
        t = cand[ok][np.argmin(dist[ok])]
        cv2.line(out, (int(e[1]), int(e[0])), (int(t[1]), int(t[0])), 1, max(2, int(round(0.7 * wb))))
        n += 1
    return out.astype(bool), n


def partition(structural, fat, close_r, exclude=None, wb=None):
    """-> (labels int32 HxW all > 0, closed structural ink mask).  `exclude`: pixels forced to label
    0-region (treated like background seeds is the caller's business)."""
    S = cv2.morphologyEx(structural.astype(np.uint8), cv2.MORPH_CLOSE, disk(close_r)).astype(bool)
    nbr = 0
    if wb:
        S, nbr = bridge_gaps(S, wb)
        S = cv2.morphologyEx(S.astype(np.uint8), cv2.MORPH_CLOSE, disk(1)).astype(bool)
    S &= ~fat
    free = ~S & ~fat
    n1, l1 = cv2.connectedComponents(free.astype(np.uint8), connectivity=4)
    nf, lf = cv2.connectedComponents(fat.astype(np.uint8), connectivity=8)
    labels = l1.astype(np.int32)
    labels[fat] = lf[fat] + (n1 - 1)
    partition.bridges = nbr
    return assign_nearest(labels), S


def dist_to(mask):
    """distance (px) from every pixel to the nearest True pixel of mask"""
    if not mask.any():
        return np.full(mask.shape, 1e6, np.float32)
    return cv2.distanceTransform((~mask).astype(np.uint8), cv2.DIST_L2, 5)


# --------------------------------------------------------------------------
# thin lines: texture or wall (stage 5)
# --------------------------------------------------------------------------
def thin_segments(thin):
    """Skeleton of the thin ink cut at junctions -> (segment label image, n, skeleton)."""
    from skimage.morphology import skeletonize
    sk = skeletonize(thin)
    nb = cv2.filter2D(sk.astype(np.uint8), cv2.CV_16S, np.ones((3, 3), np.float32), borderType=cv2.BORDER_CONSTANT) - 1
    junc = sk & (nb >= 3)
    segs = sk & ~junc
    n, lab = cv2.connectedComponents(segs.astype(np.uint8), connectivity=8)
    return lab, n - 1, sk


def side_contrast(sk, lab_img, ink_dil, d):
    """delta E between the two sides of every skeleton pixel (NaN where a side sample hits ink / the edge)."""
    H, W = sk.shape
    s = sk.astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    k = (11, 11)
    box = lambda a: cv2.boxFilter(a, -1, k, normalize=True)
    m = box(s) + 1e-6
    mx, my = box(s * xx) / m, box(s * yy) / m
    cxx = box(s * xx * xx) / m - mx * mx
    cyy = box(s * yy * yy) / m - my * my
    cxy = box(s * xx * yy) / m - mx * my
    th = 0.5 * np.arctan2(2 * cxy, cxx - cyy)
    nx, ny = -np.sin(th), np.cos(th)
    ys, xs = np.nonzero(sk)
    out = np.full(sk.shape, np.nan, np.float32)
    if len(ys) == 0:
        return out
    cols = []
    for sgn in (1, -1):
        px = xs + sgn * d * nx[ys, xs]
        py = ys + sgn * d * ny[ys, xs]
        ok = (px >= 0) & (px <= W - 1) & (py >= 0) & (py <= H - 1)
        pxi, pyi = np.clip(np.round(px).astype(int), 0, W - 1), np.clip(np.round(py).astype(int), 0, H - 1)
        ok &= ~ink_dil[pyi, pxi]
        cols.append((lab_img[pyi, pxi], ok))
    de = np.linalg.norm(cols[0][0] - cols[1][0], axis=1)
    good = cols[0][1] & cols[1][1]
    out[ys[good], xs[good]] = de[good]
    return out


def classify_thin(thin, ink_all, labels, lab_sm, wb, a_cell, t_col, min_len, allowed=None):
    """Decide for every thin segment: promoted to a wall, or texture.

    returns (promoted_mask, texture_mask, report dict)"""
    seg, n, sk = thin_segments(thin)
    rep = dict(segments=n, promoted_colour=0, promoted_cell=0, texture=0, texture_len=0.0)
    promoted = np.zeros(thin.shape, bool)
    if n == 0:
        return promoted, thin.copy(), rep
    ink_dil = cv2.dilate(ink_all.astype(np.uint8), disk(1)).astype(bool)
    d = float(max(4, round(0.65 * wb)))
    de = side_contrast(sk, lab_sm, ink_dil, d)
    idx = np.arange(n + 1)
    ys, xs = np.nonzero(seg)
    sid = seg[ys, xs]
    ln = np.bincount(sid, minlength=n + 1)
    ok = ~np.isnan(de[ys, xs])
    med = np.zeros(n + 1)
    for i in range(1, n + 1):
        v = de[ys, xs][(sid == i) & ok]
        med[i] = float(np.median(v)) if len(v) >= 4 else 0.0
    colour_wall = (med >= t_col) & (ln >= min_len)
    # closure: thin lines that, together, cut a region into >= 2 cells that are each big enough
    B = boundary_map(labels)
    thin_d = cv2.dilate(thin.astype(np.uint8), disk(1)).astype(bool)
    free = ~thin_d & ~B & ~ink_all
    nc, cc = cv2.connectedComponents(free.astype(np.uint8), connectivity=4)
    area = np.bincount(cc.ravel(), minlength=nc)
    area[0] = 0
    big = area >= a_cell
    reg_of = np.zeros(nc, np.int32)
    yy, xx = np.nonzero(free)
    reg_of[cc[yy, xx]] = labels[yy, xx]
    closes = np.zeros(n + 1, bool)
    seg_u8 = (seg > 0)
    dil = cv2.dilate(seg.astype(np.float32), disk(3))     # not used for ids: use per-segment bbox below
    from scipy import ndimage as ndi
    for i, sl in enumerate(ndi.find_objects(seg), start=1):
        if sl is None or ln[i] < min_len:
            continue
        y0, y1 = max(sl[0].start - 4, 0), min(sl[0].stop + 4, seg.shape[0])
        x0, x1 = max(sl[1].start - 4, 0), min(sl[1].stop + 4, seg.shape[1])
        m = (seg[y0:y1, x0:x1] == i).astype(np.uint8)
        m = cv2.dilate(m, disk(4)).astype(bool)
        ids = np.unique(cc[y0:y1, x0:x1][m])
        ids = ids[(ids > 0)]
        ids = ids[big[ids]]
        if len(ids) >= 2 and len(set(reg_of[ids].tolist())) < len(ids):
            # two big cells of the same region are separated by thin lines near this segment
            from collections import Counter
            c = Counter(reg_of[ids].tolist())
            if max(c.values()) >= 2:
                closes[i] = True
    keep_seg = colour_wall | closes
    if allowed is not None:                               # thin lines out in the background are never walls
        inside = np.bincount(sid, weights=allowed[ys, xs].astype(float), minlength=n + 1) / np.maximum(ln, 1)
        colour_wall &= inside >= 0.5
        closes &= inside >= 0.5
        keep_seg = colour_wall | closes
    rep['promoted_colour'] = int((colour_wall).sum())
    rep['promoted_cell'] = int((closes & ~colour_wall).sum())
    lab_keep = np.zeros(n + 1, bool)
    lab_keep[keep_seg] = True
    lab_keep[0] = False
    promoted_sk = lab_keep[seg] | (sk & ~(seg > 0) & cv2.dilate(lab_keep[seg].astype(np.uint8), disk(2)).astype(bool))
    promoted = cv2.dilate(promoted_sk.astype(np.uint8), disk(1)).astype(bool) & thin
    texture = thin & ~cv2.dilate(promoted.astype(np.uint8), disk(2)).astype(bool)
    rep['texture'] = int((~keep_seg[1:] & (ln[1:] >= 1)).sum())
    rep['texture_len'] = float(ln[1:][~keep_seg[1:]].sum())
    return promoted, texture, rep


# --------------------------------------------------------------------------
# colour splits
# --------------------------------------------------------------------------
def colour_gradient(lab_sm):
    g = np.zeros(lab_sm.shape[:2], np.float32)
    for c in range(3):
        gx = cv2.Sobel(lab_sm[:, :, c], cv2.CV_32F, 1, 0, ksize=3) / 8.0
        gy = cv2.Sobel(lab_sm[:, :, c], cv2.CV_32F, 0, 1, ksize=3) / 8.0
        g += gx * gx + gy * gy
    return np.sqrt(g)


def colour_split(labels, ink_all, lab_sm, a_min, t_delta, g_t, protect=None):
    """Split regions along sharp colour steps.  Returns (labels, number of splits)."""
    G = colour_gradient(lab_sm)
    near_ink = cv2.dilate(ink_all.astype(np.uint8), disk(3)).astype(bool)
    E = (G > g_t) & ~near_ink
    nE, lE, stE, _ = cv2.connectedComponentsWithStats(E.astype(np.uint8), connectivity=8)
    small = np.nonzero(stE[1:, cv2.CC_STAT_AREA] < 25)[0] + 1
    if len(small):
        E &= ~np.isin(lE, small)
    if not E.any():
        return labels, 0
    E = cv2.morphologyEx(E.astype(np.uint8), cv2.MORPH_CLOSE, disk(4)).astype(bool)      # cracks broken by texture lines that cross them
    Ed = cv2.dilate(E.astype(np.uint8), disk(1)).astype(bool)
    B = boundary_map(labels)
    M = ~Ed & ~B & ~ink_all
    M = cv2.erode(M.astype(np.uint8), disk(2)).astype(bool)         # a crack with a few gaps still separates the two sides
    nc, cc = cv2.connectedComponents(M.astype(np.uint8), connectivity=4)
    area = np.bincount(cc.ravel(), minlength=nc)
    area[0] = 0
    ys, xs = np.nonzero(M)
    reg_of = np.zeros(nc, np.int32)
    reg_of[cc[ys, xs]] = labels[ys, xs]
    # mean colour per component
    cnt = np.maximum(np.bincount(cc[ys, xs], minlength=nc), 1)
    mean = np.stack([np.bincount(cc[ys, xs], weights=lab_sm[ys, xs, c], minlength=nc) / cnt for c in range(3)], axis=1)
    touching = set()
    for k in (1, 2, 3, 5, 7, 9, 11):
        for A, B in ((cc[:, :-k], cc[:, k:]), (cc[:-k, :], cc[k:, :])):
            m = (A != B) & (A > 0) & (B > 0)
            if m.any():
                lo, hi = np.minimum(A[m], B[m]), np.maximum(A[m], B[m])
                touching |= set(map(tuple, np.unique(np.stack([lo, hi], axis=1), axis=0).tolist()))
    new = labels.copy()
    nxt = int(labels.max()) + 1
    splits = 0
    comp_new = np.zeros(nc, np.int32)
    by_reg = {}
    for c in np.nonzero(area >= a_min)[0]:
        by_reg.setdefault(int(reg_of[c]), []).append(int(c))
    for r, comps in by_reg.items():
        if len(comps) < 2:
            continue
        # group the big pieces by colour: pieces closer than t_delta (and touching across a crack) stay together
        parent = {c: c for c in comps}
        cs = set(comps)

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        for a, b in touching:
            if a in cs and b in cs and np.linalg.norm(mean[a] - mean[b]) < t_delta:     # only pieces that meet across a crack are one area
                parent[find(a)] = find(b)
        groups = {}
        for c in comps:
            groups.setdefault(find(c), []).append(c)
        if len(groups) < 2:
            continue
        splits += len(groups) - 1
        first = True
        for g, cs in groups.items():
            if first:
                first = False
                tag = r
            else:
                tag = nxt
                nxt += 1
            for c in cs:
                comp_new[c] = tag
    if not splits:
        return labels, 0
    # seeds: the big pieces of split regions; everything else of those regions is assigned to the nearest seed
    seeds = np.zeros(labels.shape, np.int32)
    sel = comp_new[cc] > 0
    seeds[sel] = comp_new[cc][sel]
    split_regions = np.unique(labels[sel])
    for r in split_regions:
        reg = labels == r
        # label of every split piece belonging to region r (the piece ids that were assigned)
        rr = np.where(reg, seeds, 0)
        part = reg.astype(np.uint8)
        ys, xs = np.nonzero(reg)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        sub = rr[y0:y1, x0:x1]
        filled = assign_nearest(sub)
        regsub = reg[y0:y1, x0:x1]
        new[y0:y1, x0:x1][regsub] = filled[regsub]
    return new, splits


# --------------------------------------------------------------------------
# merging small regions
# --------------------------------------------------------------------------
def region_stats(labels, lab_sm, ink_all=None):
    N = int(labels.max()) + 1
    flat = labels.ravel()
    area = np.bincount(flat, minlength=N).astype(np.int64)
    w = np.ones(flat.shape) if ink_all is None else (~ink_all).ravel().astype(float)
    cnt = np.maximum(np.bincount(flat, weights=w, minlength=N), 1)
    mean = np.stack([np.bincount(flat, weights=w * lab_sm[:, :, c].ravel(), minlength=N) / cnt for c in range(3)], axis=1)
    return area, mean


def merge_small(labels, lab_sm, ink_all, a_min, protected=(), cls=None):
    """Merge every region smaller than a_min into the neighbour it shares most boundary with
    (among similar colours first).  Returns (labels, number merged)."""
    merged = 0
    prot = set(protected)
    for _ in range(50):
        area, mean = region_stats(labels, lab_sm, ink_all)
        adj = adjacency(labels)
        nb = {}
        for (a, b), (L, _) in adj.items():
            nb.setdefault(a, []).append((b, L))
            nb.setdefault(b, []).append((a, L))
        target = {}
        for r in np.nonzero((area > 0) & (area < a_min))[0]:
            r = int(r)
            if r == 0 or r in prot or r not in nb:
                continue
            cand = nb[r]
            if cls is not None:
                cand = [t for t in cand if cls[t[0]] == cls[r] and t[0] not in prot]
                if not cand:
                    continue
            best = max(cand, key=lambda t: t[1] / (1.0 + 0.03 * np.linalg.norm(mean[r] - mean[t[0]])))
            target[r] = best[0]
        if not target:
            break
        # resolve chains
        def root(r):
            seen = 0
            while r in target and seen < 20:
                r = target[r]
                seen += 1
            return r
        lut = np.arange(int(labels.max()) + 1, dtype=np.int32)
        for r in target:
            lut[r] = root(r)
        labels = lut[labels]
        merged += len(target)
    return labels, merged
