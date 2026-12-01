"""auto_outline.png and interpretation.png."""
import numpy as np
import cv2


def outline_image(interp):
    """black walls on white, the size of the crop; walls are drawn 3 px thick so a paint program (and the
    normal outline route) can work with them"""
    x0, y0, x1, y1 = interp.crop
    m = interp.wall_mask[y0:y1, x0:x1].astype(np.uint8)
    m = cv2.dilate(m, np.ones((3, 3), np.uint8))
    img = np.full(m.shape, 255, np.uint8)
    img[m > 0] = 0
    return img


def interpretation_image(bgr, interp):
    """the source with: the subject outline (green), kept walls (blue), dropped texture (orange), promoted thin
    lines (magenta), caption boxes hatched (grey), feature boxes (yellow), the art box and crop (thin white / black)"""
    out = bgr.copy()
    H, W = out.shape[:2]
    dim = (out.astype(np.float32) * 0.55 + 255 * 0.45).astype(np.uint8)
    out = dim
    def paint(mask, col, grow=1):
        if mask is None or not mask.any():
            return
        m = cv2.dilate(mask.astype(np.uint8), np.ones((grow * 2 + 1,) * 2, np.uint8)) if grow else mask.astype(np.uint8)
        out[m > 0] = col
    paint(interp.dropped_texture, (0, 150, 255), 0)
    paint(interp.promoted, (200, 0, 200), 1)
    sub = interp.subject.astype(np.uint8)
    if sub.any():
        er = cv2.erode(sub, np.ones((3, 3), np.uint8))
        edge = (sub > 0) & (er == 0)
        paint(edge, (0, 170, 0), 1)
    walls = cv2.dilate(interp.wall_mask.astype(np.uint8), np.ones((3, 3), np.uint8))
    out[walls > 0] = (230, 60, 0)
    for (x0, y0, x1, y1) in interp.caption_boxes:
        sub_ = out[y0:y1, x0:x1]
        for k in range(-(y1 - y0), x1 - x0, 9):
            cv2.line(sub_, (k, 0), (k + (y1 - y0), y1 - y0), (110, 110, 110), 1)
        cv2.rectangle(out, (x0, y0), (x1 - 1, y1 - 1), (110, 110, 110), 2)
    for (x0, y0, x1, y1) in interp.feature_boxes:
        cv2.rectangle(out, (x0, y0), (x1, y1), (0, 220, 255), 2)
    ax0, ay0, ax1, ay1 = interp.art_box
    cv2.rectangle(out, (ax0, ay0), (ax1 - 1, ay1 - 1), (255, 255, 255), 2)
    cx0, cy0, cx1, cy1 = interp.crop
    cv2.rectangle(out, (cx0, cy0), (cx1 - 1, cy1 - 1), (0, 0, 0), 1)
    # legend
    items = [((230, 60, 0), 'wall'), ((0, 170, 0), 'subject outline'), ((0, 150, 255), 'texture dropped'),
             ((200, 0, 200), 'thin line kept'), ((110, 110, 110), 'caption dropped'), ((0, 220, 255), 'feature'),
             ((255, 255, 255), 'art box'), ((0, 0, 0), 'crop')]
    x, y = 6, H - 6 - 14 * len(items)
    cv2.rectangle(out, (2, y - 4), (150, H - 2), (245, 245, 245), -1)
    for col, txt in items:
        cv2.rectangle(out, (x, y), (x + 14, y + 8), col, -1)
        cv2.putText(out, txt, (x + 20, y + 9), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (20, 20, 20), 1, cv2.LINE_AA)
        y += 14
    return out
