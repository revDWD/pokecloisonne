"""Artwork analysis: raster line art -> raw polyline graph in card millimetres.

    img = load_image(path_or_bytes)            # any OpenCV-readable type, extension ignored
    raw = analyse_image(img, params)           # -> model.RawGeometry

analyse_image() is a pure function of (pixels, params): it does not print, touch files or
change `params`.  Problems the user can fix raise model.CloisonneError.
"""
import math
from pathlib import Path

import numpy as np
import cv2

from .model import CloisonneError, RawGeometry


# --------------------------------------------------------------------------
# image I/O
# --------------------------------------------------------------------------
def decode_image(data):
    """Encoded image bytes (or a uint8 buffer) -> uint8 greyscale array, or None if unreadable.
    Transparency is flattened onto white; 16-bit images are normalised."""
    try:
        data = np.frombuffer(data, dtype=np.uint8) if isinstance(data, (bytes, bytearray, memoryview)) else data
        img = cv2.imdecode(data, cv2.IMREAD_UNCHANGED) if data.size else None
    except Exception:
        img = None
    if img is None:
        return None
    if img.ndim == 3 and img.shape[2] == 4:
        al = img[:, :, 3:4].astype(np.float32) / 255.0
        img = (img[:, :, :3] * al + 255 * (1 - al)).astype(np.uint8)
    if img.ndim == 3:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if img.dtype != np.uint8:
        img = cv2.normalize(img, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    return img


def load_image(src):
    """Path (the type is read from the content, so the extension does not matter) or encoded
    bytes -> uint8 greyscale array."""
    if isinstance(src, (bytes, bytearray, memoryview)):
        img = decode_image(src)
        if img is None:
            raise CloisonneError('error: cannot read the uploaded data as an image '
                                 '(PNG, JPEG, BMP, TIFF and WebP are supported)')
        return img
    path = Path(src)
    if not path.is_file():
        raise CloisonneError('error: input file not found: %s' % path)
    try:
        data = np.fromfile(str(path), dtype=np.uint8)   # works with non-ASCII Windows paths; type read from content
    except Exception:
        data = np.zeros(0, np.uint8)
    img = decode_image(data)
    if img is None:
        raise CloisonneError('error: cannot read %s as an image (PNG, JPEG, BMP, TIFF and WebP are supported)' % path)
    return img


def load_color(src):
    """Path or encoded bytes -> uint8 BGR array (for --priority-mask); None if unreadable."""
    try:
        data = (np.frombuffer(src, dtype=np.uint8) if isinstance(src, (bytes, bytearray, memoryview))
                else np.fromfile(str(src), dtype=np.uint8))
        img = cv2.imdecode(data, cv2.IMREAD_UNCHANGED) if data.size else None
    except Exception:
        img = None
    if img is None:
        return None
    if img.dtype != np.uint8:
        img = cv2.normalize(img, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    if img.ndim == 2:
        return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.shape[2] == 4:                                 # transparent = unpainted (white)
        al = img[:, :, 3:4].astype(np.float32) / 255.0
        img = (img[:, :, :3] * al + 255 * (1 - al)).astype(np.uint8)
    return img


def save_png(path, img):
    """Write an image as PNG (np.tofile, so non-ASCII Windows paths work)."""
    ok, buf = cv2.imencode('.png', img)
    if not ok:
        raise CloisonneError('cannot encode %s' % path)
    buf.tofile(str(path))


# --------------------------------------------------------------------------
# skeleton -> polylines, art-box detection
# --------------------------------------------------------------------------
def skeleton_polylines(mask):
    """mask: bool image of ink. Returns (polylines in px [x,y], dots in px)."""
    from skimage.morphology import skeletonize
    sk = skeletonize(mask).astype(np.uint8)
    nb = cv2.filter2D(sk, cv2.CV_16S, np.ones((3, 3), np.float32), borderType=cv2.BORDER_CONSTANT) - 1
    junc = ((sk == 1) & (nb >= 3)).astype(np.uint8)
    path = ((sk == 1) & (junc == 0)).astype(np.uint8)
    nj, jl = cv2.connectedComponents(junc, connectivity=8)
    cent = np.zeros((nj, 2))
    if nj > 1:
        ys, xs = np.nonzero(jl)
        lab = jl[ys, xs]
        cnt = np.bincount(lab, minlength=nj).astype(float)
        cent[:, 0] = np.bincount(lab, weights=xs, minlength=nj) / np.maximum(cnt, 1)
        cent[:, 1] = np.bincount(lab, weights=ys, minlength=nj) / np.maximum(cnt, 1)
    jlp = np.pad(jl, 1)
    npth, pl = cv2.connectedComponents(path, connectivity=8)
    ys, xs = np.nonzero(pl)
    lab = pl[ys, xs]
    order = np.argsort(lab, kind='stable')
    ys, xs, lab = ys[order], xs[order], lab[order]
    bounds = np.concatenate([[0], np.nonzero(np.diff(lab))[0] + 1, [len(lab)]])
    N8 = ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1))

    def adj_clusters(p):
        w = jlp[p[0]:p[0] + 3, p[1]:p[1] + 3]
        return sorted(set(int(v) for v in w.ravel() if v > 0))

    polys, dots = [], []
    for s, e in zip(bounds[:-1], bounds[1:]):
        pix = list(zip(ys[s:e].tolist(), xs[s:e].tolist()))
        S = set(pix)

        def nbrs(p):
            return [(p[0] + dy, p[1] + dx) for dy, dx in N8 if (p[0] + dy, p[1] + dx) in S]

        if len(pix) == 1:
            ordered = pix
        else:
            ends = [p for p in pix if len(nbrs(p)) <= 1]
            start = ends[0] if ends else next((p for p in pix if adj_clusters(p)), pix[0])
            ordered = [start]
            seen = {start}
            cur = start
            while True:
                nx = next((q for q in nbrs(cur) if q not in seen), None)
                if nx is None:
                    break
                ordered.append(nx)
                seen.add(nx)
                cur = nx
        c0, c1 = adj_clusters(ordered[0]), adj_clusters(ordered[-1])
        if len(ordered) == 1:
            a = c0
            c0, c1 = a[:1], a[1:2]
        pts = [[float(x), float(y)] for y, x in ordered]
        if c0:
            pts.insert(0, cent[c0[0]].tolist())
        if c1:
            pts.append(cent[c1[0]].tolist())
        if not c0 and not c1:
            if len(ordered) <= 2:
                dots.append(pts[0])
                continue
            y0, x0 = ordered[0]
            y1, x1 = ordered[-1]
            if len(ordered) > 5 and abs(y0 - y1) <= 1 and abs(x0 - x1) <= 1:
                pts.append(pts[0])              # isolated closed loop
        if c0 and c1 and c0[0] == c1[0] and len(ordered) < 6:
            continue                            # pixel-triangle artefact on a junction
        if len(pts) >= 2:
            polys.append(np.array(pts, float))
    return polys, dots


def detect_art_box(mask):
    """Find the art window in a page: the largest sharp-cornered rectangular frame, drawn as four long
    straight lines, that does not itself contain another such frame. Art may touch or cross the frame.
    Returns (x0, y0, x1, y1) of its interior, or None."""
    H, W = mask.shape
    m = cv2.dilate(mask, np.ones((5, 5), np.uint8))               # tolerate slightly skewed scans
    tol = max(8, int(0.015 * max(W, H)))
    thick = max(14, int(0.02 * min(W, H)))

    def segments(kernel, horizontal):
        op = cv2.morphologyEx(m, cv2.MORPH_OPEN, kernel)
        n, _, st, _ = cv2.connectedComponentsWithStats(op, connectivity=8)
        out = []
        for i in range(1, n):
            x, y, w, h = st[i, :4]
            if (h if horizontal else w) <= thick:
                out.append((int(x), int(y), int(x + w), int(y + h)))
        return out

    hs = segments(np.ones((1, max(20, int(0.2 * W))), np.uint8), True)
    vs = segments(np.ones((max(20, int(0.2 * H)), 1), np.uint8), False)
    cands = []
    for t in hs:
        for b in hs:
            if b[1] - t[3] < 0.2 * H:
                continue
            for l in vs:
                if not (l[1] <= t[3] + tol and l[3] >= b[1] - tol and t[0] <= l[2] + tol and b[0] <= l[2] + tol):
                    continue
                for r in vs:
                    if r[0] - l[2] < 0.2 * W:
                        continue
                    if r[1] <= t[3] + tol and r[3] >= b[1] - tol and t[2] >= r[0] - tol and b[2] >= r[0] - tol:
                        cands.append((l[2], t[3], r[0], b[1]))
    inside = lambda a, c: a[0] >= c[0] - 2 and a[1] >= c[1] - 2 and a[2] <= c[2] + 2 and a[3] <= c[3] + 2
    leaf = [c for c in cands if not any(o != c and inside(o, c) for o in cands)]
    if not leaf:
        return None
    x0, y0, x1, y1 = max(leaf, key=lambda c: (c[2] - c[0]) * (c[3] - c[1]))
    ins = max(3, int(round(0.004 * max(W, H))))                   # stay clear of the frame line itself
    return (x0 + ins - 2, y0 + ins - 2, x1 - ins + 2, y1 - ins + 2)


# --------------------------------------------------------------------------
# the analysis stage
# --------------------------------------------------------------------------
def analyse_image(img, params, source_name='image', pmask=None):
    """Greyscale line art -> RawGeometry (skeleton polylines mapped into the card's art window).

    img          uint8 greyscale array (see load_image); dark lines on light, or the reverse
    params       PatternParams; uses art_box, threshold, despeckle, margin, snap, tol, frame_snap,
                 card.window, and the priority inputs keep_regions / ignore_regions / auto_clutter /
                 border_dup.  Not modified.
    source_name  file name to quote in the report's "source:" line
    pmask        optional BGR array the size of img (see load_color): green-ish = keep, red-ish = ignore
    """
    from . import priority as prio
    P = params.resolved()
    raw = RawGeometry()
    notes, warnings = raw.notes, raw.warnings
    H, W = img.shape
    thr_full = P.threshold if P.threshold is not None else cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0]
    if float((img <= thr_full).mean()) > 0.5:
        img = 255 - img
        notes.append('image is light-on-dark (%.0f %% dark pixels): inverted automatically' % (100 * (img > 255 - thr_full - 1).mean()))
        thr_full = 255 - thr_full if P.threshold is not None else cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0]
    auto = False
    if P.art_box == 'full':
        x0, y0, x1, y1 = 0, 0, W, H
    elif P.art_box in (None, 'auto'):
        m = cv2.morphologyEx((img <= thr_full).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        box = detect_art_box(m)
        if box is None:
            raise CloisonneError(
                'error: no rectangular art frame found in the image, so the art area cannot be detected '
                'automatically.\n       Pass --art-box X0,Y0,X1,Y1 (pixel corners of the artwork; any image '
                'editor shows them), or --art-box full to trace the whole image.')
        x0, y0, x1, y1 = box
        auto = True
        notes.append('art box auto-detected as the interior of the largest plain rectangular frame: %d,%d,%d,%d px'
                     % box)
    else:
        x0, y0, x1, y1 = [int(round(v)) for v in P.art_box]
        x0, x1 = sorted((max(0, x0), min(W, x1)))
        y0, y1 = sorted((max(0, y0), min(H, y1)))
    crop = img[y0:y1, x0:x1]
    if crop.size == 0:
        raise CloisonneError('error: --art-box is empty or outside the image (image is %d x %d px)' % (W, H))
    if float((crop <= thr_full).mean()) > 0.5:
        crop = 255 - crop
        notes.append('art box is light-on-dark: inverted automatically')
    if P.threshold is None:
        thr, _ = cv2.threshold(crop, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    else:
        thr = P.threshold
    mask = (crop <= thr).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    specks = 0
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] < P.despeckle:
            mask[lab == i] = 0
            specks += 1
    wx, wy, ww, wh = P.window
    bw, bh = (x1 - x0), (y1 - y0)
    sc = min((ww - 2 * P.margin) / bw, (wh - 2 * P.margin) / bh)
    border = []
    if P.auto_clutter and P.art_box != 'full':
        # the art box's own border line, drawn on the card just inside the box: not art
        mask, border = prio.remove_border_lines(mask, int(math.ceil(P.border_dup / sc)))
    ox = wx + (ww - bw * sc) / 2
    oy = wy + wh - (wh - bh * sc) / 2          # mm Y (up) of the art box top edge

    gap = max((ww - bw * sc) / 2, (wh - bh * sc) / 2)      # widest clear band between art box and window
    raw.frame_snap_hint = min(gap, 3.0) + P.snap
    if P.frame_snap is None and gap > 3.0:
        warnings.append('art box and window have different proportions (%.1f mm clear band): wire ends '
                        'will not be extended to the window frame on that side; set --frame-snap or fix '
                        'the --art-box / --window aspect' % gap)

    def to_mm(p):
        p = np.asarray(p, float).reshape(-1, 2)
        return np.column_stack([ox + (p[:, 0] + 0.5) * sc, oy - (p[:, 1] + 0.5) * sc])

    polys, dots = skeleton_polylines(mask.astype(bool))
    ink = float(mask.sum())
    skel_px = sum(len(p) for p in polys)
    lw = (ink / max(skel_px, 1)) * sc
    notes.append('trace: art box %dx%d px mapped at %.4f mm/px (%.1f px/mm); threshold %d; '
                 'mean line width %.2f mm; %d specks < %d px removed before tracing'
                 % (bw, bh, sc, 1 / sc, thr, lw, specks, P.despeckle))
    if sc * 3 > P.tol * 2:
        warnings.append('image resolution is low for this window (%.1f px/mm); expect wobble' % (1 / sc))
    for d in dots:
        m = np.asarray(to_mm(d), float)
        c = m.mean(axis=0)
        raw.dropped.append(dict(kind='dot', pts=m, why='isolated dot / blob with no centre line',
                                at=(float(c[0]), float(c[1]))))
    if lw > 1.0:
        warnings.append('mean line width is %.2f mm - this looks like filled shapes or inverted art, not line art; '
                        'only centre lines are traced' % lw)
    for side, r in border:
        a, b = {'top': ((0, r / 2), (bw, r / 2)), 'bottom': ((0, bh - r / 2), (bw, bh - r / 2)),
                'left': ((r / 2, 0), (r / 2, bh)), 'right': ((bw - r / 2, 0), (bw - r / 2, bh))}[side]
        m = to_mm([a, b])
        raw.dropped.append(dict(kind='clutter', pts=m, why='the art box\'s own border line along its %s edge '
                                '(a long straight line within %.1f mm of the box edge)' % (side, P.border_dup),
                                at=(float(m[:, 0].mean()), float(m[:, 1].mean()))))
    if border:
        notes.append('art box border line found along the %s edge%s of the art box and removed before tracing '
                     '(it is the box, not art; --no-auto-clutter keeps it)'
                     % (', '.join(sd for sd, _ in border), 's' if len(border) > 1 else ''))
    # priority regions -> card mm (pixel corners, so no half-pixel shift)
    px_mm = lambda p: np.column_stack([ox + (np.asarray(p, float).reshape(-1, 2)[:, 0] - x0) * sc,
                                       oy - (np.asarray(p, float).reshape(-1, 2)[:, 1] - y0) * sc])
    raw.regions = prio.regions_to_mm(P.keep_regions, 'keep', px_mm) + prio.regions_to_mm(P.ignore_regions, 'ignore', px_mm)
    if pmask is not None:
        kp, ig = prio.mask_regions(pmask, img.shape)
        raw.regions += prio.regions_to_mm([dict(unit='px', pts=q) for q in kp], 'keep', px_mm, 'mask')
        raw.regions += prio.regions_to_mm([dict(unit='px', pts=q) for q in ig], 'ignore', px_mm, 'mask')
        notes.append('priority mask: %d keep region(s), %d ignore region(s) painted' % (len(kp), len(ig)))
    raw.art_rect = (ox, oy - bh * sc, ox + bw * sc, oy)
    raw.polylines = [to_mm(p) for p in polys]
    raw.art_box = (x0, y0, x1, y1)
    raw.art_box_auto = auto
    raw.mm_per_px = float(sc)
    raw.image = dict(crop=crop, extent=(ox, ox + bw * sc, oy - bh * sc, oy), box=(x0, y0, x1, y1), auto=auto)
    raw.source = 'trace of %s  art-box %s%s' % (source_name, ','.join(str(int(v)) for v in raw.art_box),
                                                ' (auto-detected)' if auto else '')
    return raw


def analyse(src, params, source_name=None):
    """Convenience: load_image() + analyse_image().  src: path, bytes or an already-loaded array."""
    mask = None
    if getattr(params, 'priority_mask', None):
        if not Path(params.priority_mask).is_file():
            raise CloisonneError('error: priority mask not found: %s' % params.priority_mask)
        mask = load_color(params.priority_mask)
        if mask is None:
            raise CloisonneError('error: cannot read the priority mask %s as an image' % params.priority_mask)
    if isinstance(src, np.ndarray):
        return analyse_image(src, params, source_name or 'image', mask)
    if source_name is None and not isinstance(src, (bytes, bytearray, memoryview)):
        source_name = Path(src).name
    return analyse_image(load_image(src), params, source_name or 'image', mask)


# ==========================================================================
# M2: entry point for a PREPARED wall mask (the artwork interpreter's output)
# --------------------------------------------------------------------------
# Everything above is the line-art route and is unchanged.  The artwork interpreter
# (cloisonne/interpret/) produces the mask a person would have drawn by hand; it then takes the
# same skeleton -> polylines -> generate_pattern path as a traced outline.
# ==========================================================================
def analyse_prepared(wall_mask, crop_box, params, regions=(), source_name='image', grey=None,
                     notes=(), warnings=(), dropped=()):
    """Prepared wall mask -> RawGeometry in card mm.

    wall_mask   bool / uint8 array at source-image resolution, thin centre lines of the walls
    crop_box    (x0, y0, x1, y1) source px: the rectangle mapped into the art window (aspect preserved,
                centred, params.margin clear)
    params      PatternParams (card.window, margin, snap, frame_snap, keep_regions / ignore_regions)
    regions     [{'kind': 'keep'|'ignore', 'pts': Nx2 source px, 'source': str}] from the interpreter
    grey        optional uint8 greyscale source (for the preview's third panel)
    notes / warnings / dropped   carried into the Pattern
    """
    from . import priority as prio
    P = params.resolved()
    raw = RawGeometry()
    raw.notes += list(notes)
    raw.warnings += list(warnings)
    raw.dropped += list(dropped)
    H, W = wall_mask.shape[:2]
    x0, y0, x1, y1 = [int(round(v)) for v in crop_box]
    x0, x1 = sorted((max(0, x0), min(W, x1)))
    y0, y1 = sorted((max(0, y0), min(H, y1)))
    if x1 - x0 < 8 or y1 - y0 < 8:
        raise CloisonneError('error: the crop rectangle of the interpreted artwork is empty')
    mask = (np.asarray(wall_mask)[y0:y1, x0:x1] > 0).astype(np.uint8)
    wx, wy, ww, wh = P.window
    bw, bh = x1 - x0, y1 - y0
    sc = min((ww - 2 * P.margin) / bw, (wh - 2 * P.margin) / bh)
    ox = wx + (ww - bw * sc) / 2
    oy = wy + wh - (wh - bh * sc) / 2
    gap = max((ww - bw * sc) / 2, (wh - bh * sc) / 2)
    raw.frame_snap_hint = min(gap, 3.0) + P.snap

    def to_mm(p):
        p = np.asarray(p, float).reshape(-1, 2)
        return np.column_stack([ox + (p[:, 0] + 0.5) * sc, oy - (p[:, 1] + 0.5) * sc])

    px_mm = lambda p: np.column_stack([ox + (np.asarray(p, float).reshape(-1, 2)[:, 0] - x0) * sc,
                                       oy - (np.asarray(p, float).reshape(-1, 2)[:, 1] - y0) * sc])
    polys, dots = skeleton_polylines(mask.astype(bool))
    raw.notes.append('artwork route: interpreted wall mask %dx%d px mapped at %.4f mm/px (%.1f px/mm)' % (bw, bh, sc, 1 / sc))
    if 1 / sc < 8:
        raw.warnings.append('image too small: %.1f px/mm in the art window (at least 8 needed; the art window should be at least '
                            '~600 px wide)' % (1 / sc))
    raw.regions = prio.regions_to_mm([dict(unit='px', pts=r['pts']) for r in regions if r['kind'] == 'keep'], 'keep', px_mm, 'interpreter')
    raw.regions += prio.regions_to_mm([dict(unit='px', pts=r['pts']) for r in regions if r['kind'] == 'ignore'], 'ignore', px_mm, 'interpreter')
    raw.regions += prio.regions_to_mm(P.keep_regions, 'keep', px_mm) + prio.regions_to_mm(P.ignore_regions, 'ignore', px_mm)
    raw.art_rect = (ox, oy - bh * sc, ox + bw * sc, oy)
    raw.polylines = [to_mm(p) for p in polys]
    raw.art_box = (x0, y0, x1, y1)
    raw.mm_per_px = float(sc)
    if grey is not None:
        raw.image = dict(crop=np.asarray(grey)[y0:y1, x0:x1], extent=(ox, ox + bw * sc, oy - bh * sc, oy), box=(x0, y0, x1, y1), auto=False)
    raw.source = 'interpreted artwork %s  crop %s' % (source_name, ','.join(str(v) for v in (x0, y0, x1, y1)))
    return raw
