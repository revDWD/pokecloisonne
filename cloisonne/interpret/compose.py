"""Stage 3: composition - fit the subject to the card's art window."""
import numpy as np


def crop_rect(subject, art_box, margin, fit):
    """-> (x0, y0, x1, y1) in SOURCE image px.  subject: bool array of the art box; art_box in source px."""
    ax0, ay0, ax1, ay1 = art_box
    if fit == 'image' or subject is None or not subject.any():
        return tuple(int(v) for v in art_box)
    ys, xs = np.nonzero(subject)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    mx, my = margin * (x1 - x0), margin * (y1 - y0)
    m = max(mx, my)
    cx0, cx1 = max(0, x0 - m), min(subject.shape[1], x1 + m)
    cy0, cy1 = max(0, y0 - m), min(subject.shape[0], y1 + m)
    return (int(round(ax0 + cx0)), int(round(ay0 + cy0)), int(round(ax0 + cx1)), int(round(ay0 + cy1)))


def scale(crop, window, margin_mm):
    """px per mm when `crop` is mapped into the window the way analysis.analyse_prepared does"""
    wx, wy, ww, wh = window
    bw, bh = crop[2] - crop[0], crop[3] - crop[1]
    sc = min((ww - 2 * margin_mm) / bw, (wh - 2 * margin_mm) / bh)
    return 1.0 / sc


def window_fill(subject_bbox_px, crop, window, margin_mm):
    """fraction of the window the subject spans in its longer dimension"""
    wx, wy, ww, wh = window
    sc = 1.0 / scale(crop, window, margin_mm)
    w, h = subject_bbox_px
    return max(w * sc / ww, h * sc / wh)
