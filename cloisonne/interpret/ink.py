"""Stage 1: ink and line weight.

Ink = dark pixels that stand out from their surroundings (black-hat on Lab lightness, so a dark
gradient background or a dark fill is not ink) or are absolutely dark, optionally limited to
low-chroma-ish colours.  The stroke width of every ink pixel comes from the distance transform;
the image's dominant bold stroke width `wb` is the 80th percentile of the skeleton widths.

    bold ('core')   ink that survives an opening of about 0.55 x wb   -> structural candidates
    fat             ink that survives an opening of about 1.5 x wb    -> filled dark shapes (pupils)
    thin            the rest                                           -> texture candidates (stage 5 decides)
"""
from dataclasses import dataclass

import numpy as np
import cv2


def to_lab(bgr):
    """uint8 BGR -> float32 Lab (L 0..100)."""
    return cv2.cvtColor(bgr.astype(np.float32) / 255.0, cv2.COLOR_BGR2LAB)


def smooth_colour(bgr):
    """Edge-preserving smoothing before any colour decision (two bilateral passes)."""
    s = cv2.bilateralFilter(bgr, 7, 28, 5)
    return cv2.bilateralFilter(s, 7, 28, 5)


def disk(r):
    r = int(max(r, 1))
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


@dataclass
class InkInfo:
    ink: np.ndarray            # bool
    core: np.ndarray           # bool, bold ink without fat blobs
    fat: np.ndarray            # bool
    thin: np.ndarray           # bool
    wb: float                  # dominant bold stroke width, px
    t_abs: float
    dt: np.ndarray             # distance transform of ink
    lab: np.ndarray            # Lab of the (lightly blurred) source


def find_ink(bgr, max_chroma=60.0, kernel=None):
    H, W = bgr.shape[:2]
    lab = to_lab(cv2.GaussianBlur(bgr, (0, 0), 0.8))
    L = lab[:, :, 0]
    chroma = np.hypot(lab[:, :, 1], lab[:, :, 2])
    k = kernel or int(max(21, round(0.045 * max(H, W)))) | 1
    closed = cv2.morphologyEx(L, cv2.MORPH_CLOSE, disk(k // 2))
    bh = closed - L
    p3 = float(np.percentile(L, 3))
    t_abs = float(np.clip(p3 + 14, 20, 36))
    ink = ((bh > 18) & (L < 62)) | (L < t_abs)
    ink &= chroma < max_chroma
    ink = ink.astype(np.uint8)
    n, lab_cc, st, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    small = np.nonzero(st[1:, cv2.CC_STAT_AREA] < 10)[0] + 1
    if len(small):
        ink[np.isin(lab_cc, small)] = 0
    return ink.astype(bool), lab, t_abs


def stroke_widths(ink):
    """(dt, widths of the skeleton pixels)"""
    from skimage.morphology import skeletonize
    dt = cv2.distanceTransform(ink.astype(np.uint8), cv2.DIST_L2, 5)
    sk = skeletonize(ink)
    return dt, 2.0 * dt[sk], sk


def analyse_ink(bgr, ratio=0.55):
    ink, lab, t_abs = find_ink(bgr)
    dt, w, sk = stroke_widths(ink)
    wb = float(np.percentile(w, 80)) if len(w) else 4.0
    wb = max(wb, 3.0)
    r_t = max(1, int(round(ratio * wb / 2)))
    u = ink.astype(np.uint8)
    core = cv2.morphologyEx(u, cv2.MORPH_OPEN, disk(r_t)).astype(bool)
    R = max(r_t + 2, int(round(0.85 * wb)))
    fat = cv2.morphologyEx(u, cv2.MORPH_OPEN, disk(R)).astype(bool)
    fat = cv2.dilate(fat.astype(np.uint8), disk(3)).astype(bool) & ink       # the rim the opening leaves belongs to the blob
    core &= ~fat
    n, lc, st, _ = cv2.connectedComponentsWithStats(core.astype(np.uint8), connectivity=8)
    tiny = np.nonzero(st[1:, cv2.CC_STAT_AREA] < 2.5 * wb * wb)[0] + 1     # bits of a texture stroke that happen to be wide
    if len(tiny):
        core &= ~np.isin(lc, tiny)
    near_core = cv2.dilate((core | fat).astype(np.uint8), disk(1)).astype(bool)
    thin = ink & ~near_core
    return InkInfo(ink=ink, core=core, fat=fat, thin=thin, wb=wb, t_abs=t_abs, dt=dt, lab=lab)
