"""Stage 0: is this a clean outline (existing line-art route) or colour artwork?"""
import numpy as np
import cv2


def classify(img_bgr):
    """-> (route, why, stats).  route is 'outline' or 'artwork'.

    Outline: near two-level, low saturation, thin dark lines on a light ground.  Everything else,
    including a pale colour wash, is artwork."""
    if img_bgr.ndim == 2:
        img_bgr = cv2.cvtColor(img_bgr, cv2.COLOR_GRAY2BGR)
    small = img_bgr
    if max(small.shape[:2]) > 900:
        f = 900.0 / max(small.shape[:2])
        small = cv2.resize(small, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    sat = hsv[:, :, 1].astype(np.float32) / 255.0
    n = g.size
    dark = float((g < 90).sum()) / n
    light = float((g > 190).sum()) / n
    inverted = dark > light and dark > 0.5
    if inverted:                                          # light lines on a dark ground: the old route inverts it too
        g = 255 - g
        dark, light = light, dark
    mid = 1.0 - dark - light
    # saturation measured where there is something to colour: not on the (white) paper
    ink_or_fill = g < 235
    s95 = float(np.percentile(sat[ink_or_fill], 95)) if ink_or_fill.sum() > 50 else 0.0
    ncol = len(np.unique((small[::2, ::2] // 32).reshape(-1, 3), axis=0))
    stats = dict(dark=dark, light=light, mid=mid, sat95=s95, colours=ncol)
    two_level = mid < 0.12
    low_sat = s95 < 0.25
    thin_lines = dark < 0.30 and light > 0.55
    if two_level and low_sat and thin_lines:
        return 'outline', ('%snear two-level (%.0f %% mid-grey), low saturation (95th pct %.2f), %.0f %% dark lines on a '
                           '%.0f %% light ground' % ('inverted: ' if inverted else '', 100 * mid, s95, 100 * dark, 100 * light)), stats
    why = []
    if not two_level:
        why.append('%.0f %% mid-tone pixels (fills, gradients)' % (100 * mid))
    if not low_sat:
        why.append('colour (saturation 95th pct %.2f)' % s95)
    if not thin_lines:
        why.append('%.0f %% dark / %.0f %% light, not thin lines on a light ground' % (100 * dark, 100 * light))
    return 'artwork', '; '.join(why), stats
