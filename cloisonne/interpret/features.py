"""Stage 6: features - small, high-contrast, compact enclosed shapes (candidate eyes).

Deliberately conservative: a region of 0.3 - 3 % of the subject's area, roughly round or almond,
that does not touch the silhouette, and that either holds a nested blob of strongly different
lightness (iris and pupil) or is itself such a blob inside a much larger neighbour."""
import numpy as np
import cv2

from .regions import adjacency


def find_features(labels, lab_sm, subject_ids, bg_ids, near_ink_boundary=None, min_dl=38.0):
    """-> list of dict(ids=[region ids], box=(x0,y0,x1,y1), why=str) in art-box px"""
    N = int(labels.max()) + 1
    area = np.bincount(labels.ravel(), minlength=N).astype(float)
    sub_area = sum(area[r] for r in subject_ids)
    if sub_area <= 0:
        return []
    flat = labels.ravel()
    L = np.array([np.bincount(flat, weights=lab_sm[:, :, 0].ravel(), minlength=N)[i] / max(area[i], 1) for i in range(N)]) \
        if N < 400 else None
    adj = adjacency(labels)
    nb = {}
    for (a, b), (ln, _) in adj.items():
        nb.setdefault(a, {})[b] = ln
        nb.setdefault(b, {})[a] = ln
    H, W = labels.shape
    out = []
    used = set()

    def shape_ok(ids):
        m = np.isin(labels, list(ids)).astype(np.uint8)
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        if not cs:
            return None
        c = max(cs, key=cv2.contourArea)
        a = cv2.contourArea(c)
        p = cv2.arcLength(c, True)
        if a < 20 or p < 5:
            return None
        hull = cv2.contourArea(cv2.convexHull(c))
        x, y, w, h = cv2.boundingRect(c)
        comp = 4 * np.pi * a / (p * p)
        sol = a / max(hull, 1)
        asp = max(w, h) / float(max(min(w, h), 1))
        if comp >= 0.55 and sol >= 0.9 and asp <= 2.4:
            return (x, y, x + w, y + h), comp
        return None

    for r in sorted(subject_ids, key=lambda r: area[r]):
        frac = area[r] / sub_area
        touches_bg = any(q in bg_ids for q in nb.get(r, {}))
        kids = [q for q in nb.get(r, {}) if q in subject_ids and len(nb.get(q, {})) == 1 and area[q] < area[r]]
        if 0.003 <= frac <= 0.06 and r not in used:
            for q in kids:
                if abs(L[q] - L[r]) >= min_dl:
                    ids = [r, q]
                    s = shape_ok(ids)
                    if s:
                        out.append(dict(ids=ids, box=s[0], why='compact cell of %.1f %% of the subject holding a nested blob '
                                                               'of lightness %+0.0f (iris and pupil)' % (100 * frac, L[q] - L[r])))
                        used |= set(ids)
                        break
    # a dark / light blob alone in a much larger cell
    for q in sorted(subject_ids, key=lambda r: area[r]):
        if q in used or len(nb.get(q, {})) != 1:
            continue
        r = next(iter(nb[q]))
        frac = area[q] / sub_area
        if 0.003 <= frac <= 0.06 and area[r] > 3 * area[q] and r in subject_ids and abs(L[q] - L[r]) >= min_dl + 10:
            s = shape_ok([q])
            if s:
                out.append(dict(ids=[q], box=s[0], why='compact high-contrast blob of %.1f %% of the subject (lightness %+0.0f against '
                                                       'its surroundings)' % (100 * frac, L[q] - L[r])))
                used.add(q)
    return out
