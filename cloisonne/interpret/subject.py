"""Stage 2: subject versus background, and caption boxes.

The subject is always expressed as a SET OF REGIONS of the label image (stage 4), whatever method
found it, so the silhouette wall lands on the ink outline's centre line and not on a rough mask edge.

    border    background = the regions that touch the picture's border, plus whatever connects to
              them without ink in between (soft blobs, colour patches, gradients).  Subject = the rest.
    grabcut   OpenCV GrabCut seeded from the border result (or a centre prior); regions vote.
    rembg     the optional `rembg` package, if importable.
    mask:FILE a supplied black/white image; regions vote.
"""
import numpy as np
import cv2

from .regions import adjacency, boundary_map, dist_to


# --------------------------------------------------------------------------
# caption boxes
# --------------------------------------------------------------------------
def find_captions(ink, wb, lab=None, min_marks=5):
    """Rectangular light panels with a dark frame and many small separate dark marks inside (text).
    -> [dict(frame=(x0,y0,x1,y1) outer box of the frame, panel=(x0,y0,x1,y1) inside, marks=n)]"""
    H, W = ink.shape
    u = ink.astype(np.uint8)
    cnts, hier = cv2.findContours(u, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    out = []
    if hier is None:
        return out
    fw = int(round(wb * 0.9)) + 2
    for i, c in enumerate(cnts):
        if hier[0][i][3] < 0:
            continue                                   # not a hole of an ink shape
        x, y, w, h = cv2.boundingRect(c)
        if w * h < 0.008 * H * W or w * h > 0.4 * H * W or w < 4 * wb or h < 3 * wb:
            continue
        if cv2.contourArea(c) / float(w * h) < 0.88:
            continue                                   # not a rectangle (an eye, a lantern pane ...)
        inner = u[y + 2:y + h - 2, x + 2:x + w - 2]
        n, _cc, st, _ = cv2.connectedComponentsWithStats(inner, connectivity=8)
        marks = [k for k in range(1, n) if 4 <= st[k, cv2.CC_STAT_AREA] <= 0.02 * H * W
                 and st[k, cv2.CC_STAT_WIDTH] < 0.5 * w and st[k, cv2.CC_STAT_HEIGHT] < 0.8 * h]
        cover = float(inner.sum()) / max(inner.size, 1)
        if lab is not None:                            # a light, nearly colourless panel (paper), not a coloured fill
            pl = lab[y + 2:y + h - 2, x + 2:x + w - 2]
            free = inner == 0
            if free.sum() < 20:
                continue
            Lm = float(np.median(pl[:, :, 0][free]))
            Cm = float(np.median(np.hypot(pl[:, :, 1], pl[:, :, 2])[free]))
            if Lm < 78 or Cm > 32:
                continue
        if len(marks) >= min_marks and 0.015 <= cover <= 0.45:
            out.append(dict(panel=(x, y, x + w, y + h), frame=(max(x - fw, 0), max(y - fw, 0), min(x + w + fw, W), min(y + h + fw, H)),
                            marks=len(marks)))
    return out


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def region_votes(labels, mask):
    """fraction of every region's pixels that lie inside mask"""
    N = int(labels.max()) + 1
    tot = np.bincount(labels.ravel(), minlength=N).astype(float)
    inn = np.bincount(labels[mask].ravel(), minlength=N).astype(float)
    return inn / np.maximum(tot, 1)


def border_contact(labels, band=2):
    H, W = labels.shape
    strip = np.zeros(labels.shape, bool)
    strip[:band, :] = strip[-band:, :] = strip[:, :band] = strip[:, -band:] = True
    N = int(labels.max()) + 1
    return np.bincount(labels[strip].ravel(), minlength=N).astype(float) / (strip.sum() / band)


def border_method(labels, ink_all, force_bg=(), exclude=()):
    """-> (set of subject region ids, set of background ids, info)"""
    N = int(labels.max()) + 1
    contact = border_contact(labels)
    for e in exclude:
        contact[e] = 0
    cmax = contact.max()
    seeds = {int(r) for r in np.nonzero(contact >= max(0.2 * cmax, 0.01))[0] if r > 0}
    seeds |= set(force_bg)
    near = dist_to(ink_all) <= 2.0
    adj = adjacency(labels, near)
    nb = {}
    for (a, b), (L, f) in adj.items():
        nb.setdefault(a, []).append((b, f, L))
        nb.setdefault(b, []).append((a, f, L))
    tot = {}
    for (a, b), (L, f) in adj.items():
        tot[a] = tot.get(a, 0) + L
        tot[b] = tot.get(b, 0) + L
    bg = set(seeds)
    stack = list(seeds)
    while stack:
        r = stack.pop()
        for q, f, L in nb.get(r, []):
            if q not in bg and q not in exclude and f < 0.35 and L >= max(6, 0.2 * min(tot[q], tot[r])):
                bg.add(q)
                stack.append(q)
    sub = {int(r) for r in np.unique(labels) if r > 0 and int(r) not in bg and int(r) not in exclude}
    return sub, bg, dict(seeds=sorted(seeds))


def subject_pixels(labels, subject_ids):
    lut = np.zeros(int(labels.max()) + 1, bool)
    for r in subject_ids:
        lut[r] = True
    return lut[labels]


def keep_main_components(labels, subject_ids, exclude=(), min_frac=0.01):
    """largest connected group of subject regions (touching regions are joined, whatever separates
    them) plus any group at least min_frac as big; the rest is dropped to background"""
    m = subject_pixels(labels, subject_ids)
    m8 = cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8))
    n, cc, st, _ = cv2.connectedComponentsWithStats(m8, connectivity=8)
    if n <= 1:
        return set(), set(subject_ids)
    areas = st[1:, cv2.CC_STAT_AREA]
    big = areas.max()
    keep = {i + 1 for i, a in enumerate(areas) if a >= max(min_frac * big, 1)}
    lut = np.zeros(n, bool)
    lut[list(keep)] = True
    inside = lut[cc] & m
    ids = {int(r) for r in np.unique(labels[inside])}
    drop = set(subject_ids) - ids
    return ids, drop


# --------------------------------------------------------------------------
# GrabCut, rembg, supplied mask
# --------------------------------------------------------------------------
def grabcut_mask(bgr, init_subject=None, iters=4, maxdim=420):
    """bool subject mask from OpenCV GrabCut.  init_subject: a rough bool mask (the border result) or None (centre prior)."""
    H, W = bgr.shape[:2]
    f = min(1.0, maxdim / float(max(H, W)))
    small = cv2.resize(bgr, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f < 1 else bgr
    h, w = small.shape[:2]
    gc = np.full((h, w), cv2.GC_PR_BGD, np.uint8)
    if init_subject is not None and init_subject.any():
        ms = cv2.resize(init_subject.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST) > 0
        gc[ms] = cv2.GC_PR_FGD
        k = max(3, int(0.03 * max(h, w)))
        er = cv2.erode(ms.astype(np.uint8), np.ones((k, k), np.uint8)) > 0
        gc[er] = cv2.GC_FGD
        di = cv2.dilate(ms.astype(np.uint8), np.ones((3 * k, 3 * k), np.uint8)) > 0
        gc[~di] = cv2.GC_BGD
    else:
        m = int(0.1 * min(h, w))
        gc[:] = cv2.GC_BGD
        gc[m:h - m, m:w - m] = cv2.GC_PR_FGD
        gc[int(0.3 * h):int(0.7 * h), int(0.3 * w):int(0.7 * w)] = cv2.GC_FGD
    bg_m, fg_m = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(small, gc, None, bg_m, fg_m, iters, cv2.GC_INIT_WITH_MASK)
    res = (gc == cv2.GC_FGD) | (gc == cv2.GC_PR_FGD)
    if f < 1:
        res = cv2.resize(res.astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST) > 0
    return res


_REMBG_SESSION = {}


def rembg_mask(bgr):
    """bool mask from the optional `rembg` package (local, free; the small u2netp model, ~5 MB downloaded once; set
    CLOISONNE_REMBG_MODEL to use another), or None when it is not installed / cannot run (no model file, no network ...)"""
    try:
        import os
        from rembg import new_session, remove          # optional; never a hard dependency
        name = os.environ.get('CLOISONNE_REMBG_MODEL', 'u2netp')
        if name not in _REMBG_SESSION:
            _REMBG_SESSION[name] = new_session(name)
        rgba = remove(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), session=_REMBG_SESSION[name])
        return np.asarray(rgba)[:, :, 3] > 128
    except Exception:
        return None


def rembg_available():
    try:
        import importlib.util
        return importlib.util.find_spec('rembg') is not None
    except Exception:
        return False
