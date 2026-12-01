"""Stage 0 (continued): where is the illustration?

Three layouts are recognised:
  * a whole trading card (a framed panel in the upper-middle, text boxes above and below): the
    inside of the panel is the picture and its frame is not art;
  * a framed picture (a thin border round the edge, possibly a caption box inside): the inside of
    the border;
  * a bare picture: the whole image.

Frames are found as closed rectangles of long dark axis-aligned lines (the card scans are assumed
upright; a mildly rotated or perspective photo is not corrected - see docs/ARTWORK_INTERPRETER.md).
An explicit --art-box always wins (the caller handles that)."""
import numpy as np
import cv2


def dark_mask(img_bgr):
    g = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    g = cv2.GaussianBlur(g, (3, 3), 0)
    lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB)
    L = lab[:, :, 0]
    t = float(np.clip(np.percentile(L, 4) + 28, 50, 95))
    return (g < t * 2.55 * 0.9).astype(np.uint8) if False else (L < t * 2.55 * 0.62 + 12).astype(np.uint8)


def frame_candidates(mask):
    """Closed rectangles made of four long straight dark lines -> [(x0, y0, x1, y1) of the INSIDE, ...]."""
    H, W = mask.shape
    m = cv2.dilate(mask, np.ones((3, 3), np.uint8))
    tol = max(8, int(0.015 * max(W, H)))
    thick = max(14, int(0.025 * min(W, H)))

    def segments(kernel, horizontal):
        op = cv2.morphologyEx(m, cv2.MORPH_OPEN, kernel)
        n, _, st, _ = cv2.connectedComponentsWithStats(op, connectivity=8)
        out = []
        for i in range(1, n):
            x, y, w, h = st[i, :4]
            if (h if horizontal else w) <= thick:
                out.append((int(x), int(y), int(x + w), int(y + h)))
        return out

    hs = segments(np.ones((1, max(20, int(0.18 * W))), np.uint8), True)
    vs = segments(np.ones((max(20, int(0.12 * H)), 1), np.uint8), False)
    if len(hs) > 60 or len(vs) > 60:
        return []
    cands = []
    for t in hs:
        for b in hs:
            if b[1] - t[3] < 0.12 * H:
                continue
            for l in vs:
                if not (l[1] <= t[3] + tol and l[3] >= b[1] - tol and t[0] <= l[2] + tol and b[0] <= l[2] + tol):
                    continue
                for r in vs:
                    if r[0] - l[2] < 0.2 * W:
                        continue
                    if r[1] <= t[3] + tol and r[3] >= b[1] - tol and t[2] >= r[0] - tol and b[2] >= r[0] - tol:
                        cands.append((l[2], t[3], r[0], b[1]))
    return list(dict.fromkeys(cands))


def strip_border(img_bgr, max_frac=0.08):
    """Fallback for pictures with a plain dark border: rows / columns along the edge that are
    (almost) entirely darker than the picture's typical tone."""
    H, W = img_bgr.shape[:2]
    L = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB)[:, :, 0].astype(np.float32)
    med = float(np.median(L[H // 5:-H // 5, W // 5:-W // 5]))
    dk = L < med - 8

    def run(frac_line, n):
        last = -1
        for i in range(int(max_frac * n)):
            if frac_line(i) >= 0.85:
                last = i
        return last + 1

    t = run(lambda i: dk[i, :].mean(), H)
    b = run(lambda i: dk[H - 1 - i, :].mean(), H)
    l = run(lambda i: dk[:, i].mean(), W)
    r = run(lambda i: dk[:, W - 1 - i].mean(), W)
    if min(t, b, l, r) == 0:
        return (0, 0, W, H)
    ins = 3
    return (l + ins, t + ins, W - r - ins, H - b - ins)


def find_art_box(img_bgr):
    """-> (box, layout, why).  box = (x0, y0, x1, y1) inside the picture; layout 'card' | 'framed' | 'bare'."""
    H, W = img_bgr.shape[:2]
    area = float(H * W)
    mask = dark_mask(img_bgr)
    cands = [c for c in frame_candidates(mask) if (c[2] - c[0]) * (c[3] - c[1]) >= 0.12 * area]
    if not cands:
        box = strip_border(img_bgr)
        if box != (0, 0, W, H):
            return box, 'framed', 'a dark border strip round the picture was removed: inside %d,%d,%d,%d' % box
        return (0, 0, W, H), 'bare', 'no frame found: the whole image is used'
    ar = lambda c: (c[2] - c[0]) * (c[3] - c[1])
    inside = lambda a, c, tol=4: a[0] >= c[0] - tol and a[1] >= c[1] - tol and a[2] <= c[2] + tol and a[3] <= c[3] + tol
    leaf = [c for c in cands if not any(o != c and inside(o, c) and ar(o) >= 0.25 * ar(c) for o in cands)]
    c = max(leaf, key=ar)
    ins = max(2, int(round(0.004 * max(W, H))))
    box = (c[0] + ins, c[1] + ins, c[2] - ins, c[3] - ins)
    frac = ar(c) / area
    if frac > 0.8:
        return box, 'framed', ('a border frame round the picture: inside %d,%d,%d,%d' % box)
    asp = H / float(W)
    above = c[1] / float(H)
    below = (H - c[3]) / float(H)
    return box, 'card', ('whole-card layout: art panel %d,%d,%d,%d (%.0f %% of the image; %.0f %% of the height above it, '
                         '%.0f %% below it, aspect %.2f)' % (box + (100 * frac, 100 * above, 100 * below, asp)))
