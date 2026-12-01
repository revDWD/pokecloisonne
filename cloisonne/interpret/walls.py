"""Stage 7: smooth the region shapes, then take the walls from the region boundaries.

Smoothing is done on the label image: every region's mask is blurred with a Gaussian of about the
minimum wire bend radius and the pixel goes to the strongest region (argmax), so corners round
off, brush-edge noise disappears, and regions thinner than the blur vanish.  This is the main
lever on the kink count."""
import numpy as np
import cv2

from .regions import boundary_map, relabel


def smooth_labels(labels, sigma, pad=None):
    """argmax of Gaussian-blurred one-hot masks (labels need not be consecutive)."""
    if sigma <= 0.3:
        return labels.copy()
    ids = np.unique(labels)
    if len(ids) == 1:
        return labels.copy()
    best = np.full(labels.shape, -1.0, np.float32)
    out = labels.copy()
    pad = pad or int(4 * sigma + 2)
    H, W = labels.shape
    for r in ids:
        m = (labels == r)
        ys, xs = np.nonzero(m)
        y0, y1 = max(ys.min() - pad, 0), min(ys.max() + 1 + pad, H)
        x0, x1 = max(xs.min() - pad, 0), min(xs.max() + 1 + pad, W)
        sub = cv2.GaussianBlur(m[y0:y1, x0:x1].astype(np.float32), (0, 0), sigma, borderType=cv2.BORDER_REPLICATE)
        win = sub > best[y0:y1, x0:x1]
        best[y0:y1, x0:x1][win] = sub[win]
        out[y0:y1, x0:x1][win] = r
    return out


def drop_fragments(labels, min_area, protect_mask=None):
    """connected pieces of a label smaller than min_area px join the neighbouring label they touch most"""
    out = labels.copy()
    k3 = np.ones((3, 3), np.uint8)
    for r in np.unique(labels):
        n, cc, st, _ = cv2.connectedComponentsWithStats((out == r).astype(np.uint8), connectivity=4)
        for k in range(1, n):
            if st[k, cv2.CC_STAT_AREA] >= min_area:
                continue
            if protect_mask is not None and protect_mask[cc == k].any():
                continue
            x, y, w, h = st[k, :4]
            y0, y1, x0, x1 = max(y - 2, 0), min(y + h + 2, out.shape[0]), max(x - 2, 0), min(x + w + 2, out.shape[1])
            comp = (cc[y0:y1, x0:x1] == k).astype(np.uint8)
            ring = cv2.dilate(comp, k3, iterations=2).astype(bool) & ~comp.astype(bool)
            around = out[y0:y1, x0:x1][ring]
            around = around[around != r]
            if len(around):
                out[y0:y1, x0:x1][comp.astype(bool)] = np.bincount(around).argmax()
    return out


def wall_pixels(labels):
    """1 px wide boundaries between different labels (8-connected lines)"""
    b = np.zeros(labels.shape, bool)
    d = labels[:, :-1] != labels[:, 1:]
    b[:, 1:] |= d
    d = labels[:-1, :] != labels[1:, :]
    b[1:, :] |= d
    return b


def thin_walls(b):
    from skimage.morphology import skeletonize
    return skeletonize(cv2.dilate(b.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool))


def free_strokes(structural_closed, wall, wb, min_len, subject):
    """Bold ink that bounds no cell: a mouth, a gill line, and the TIPS of spikes (a spike narrower than two strokes is solid
    ink, so the region boundary stops short of its point; the ink's centre line carries on).  The centre line of structural ink
    that is not within about half a stroke width of a region boundary; pieces that start at a wall may be short (tips),
    free-standing ones must be min_len long.  Returns a bool mask of skeleton pixels."""
    from skimage.morphology import skeletonize
    sk = skeletonize(structural_closed & subject)
    near = cv2.dilate(wall.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(0.7 * wb) | 1,) * 2)).astype(bool)
    free = sk & ~near
    n, cc, st, _ = cv2.connectedComponentsWithStats(free.astype(np.uint8), connectivity=8)
    touch = cv2.dilate(near.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    out = np.zeros_like(free)
    for k in range(1, n):
        a = st[k, cv2.CC_STAT_AREA]
        attached = touch[cc == k].any()
        if a >= (max(0.9 * wb, 6) if attached else min_len):
            out |= cc == k
    return out
