"""interpret(): the stages chained, and artwork_route(): interpret + wall mask -> RawGeometry + budget loop."""
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

import numpy as np
import cv2

from ..model import CloisonneError
from .params import InterpretParams, Interpretation
from . import ink as inkm, panel, regions as rg, subject as sj, compose, features, walls


def _px_poly(box, pad=0):
    x0, y0, x1, y1 = box
    return np.array([[x0 - pad, y0 - pad], [x1 + pad, y0 - pad], [x1 + pad, y1 + pad], [x0 - pad, y1 + pad]], float)


def load_mask_file(path, shape):
    from ..analysis import load_image
    m = load_image(path)
    if m.shape[:2] != shape[:2]:
        raise CloisonneError('error: --subject mask:%s is %d x %d px but the image is %d x %d px; make the mask the same size as the '
                             'image (white = subject)' % (path, m.shape[1], m.shape[0], shape[1], shape[0]))
    return m > 127


def interpret(img_bgr, p=None, stages=None):
    """Colour artwork (uint8 BGR) -> Interpretation.  `stages`: optional dict filled with intermediate arrays (for tests)."""
    p = p or InterpretParams()
    dec, warn = [], []
    H, W = img_bgr.shape[:2]
    # ---- stage 0: the illustration ----------------------------------------------------------------
    if p.art_box in (None, 'auto'):
        box, layout, why = panel.find_art_box(img_bgr)
        dec.append('art box: %s' % why)
    elif p.art_box == 'full':
        box, layout = (0, 0, W, H), 'bare'
        dec.append('art box: the whole image (--art-box full)')
    else:
        x0, y0, x1, y1 = [int(round(v)) for v in p.art_box]
        box = (max(0, min(x0, x1)), max(0, min(y0, y1)), min(W, max(x0, x1)), min(H, max(y0, y1)))
        layout = 'explicit'
        dec.append('art box: %d,%d,%d,%d given with --art-box' % box)
    ax0, ay0, ax1, ay1 = box
    if ax1 - ax0 < 40 or ay1 - ay0 < 40:
        raise CloisonneError('error: the art box is empty or tiny (%s)' % (box,))
    c = img_bgr[ay0:ay1, ax0:ax1]
    h, w = c.shape[:2]
    ppm_prov = 1.0 / min((p.window[2] - 2 * p.margin_mm) / w, (p.window[3] - 2 * p.margin_mm) / h)
    A1 = p.min_cell * ppm_prov ** 2                       # provisional min-cell, px^2
    # ---- stage 1: ink -------------------------------------------------------------------------------
    sm = inkm.smooth_colour(c)
    lab_sm = inkm.to_lab(sm)
    info = inkm.analyse_ink(c, p.texture_ratio)
    wb = info.wb
    tot_ink = max(info.ink.sum(), 1)
    dec.append('ink: %.1f %% of the picture; dominant bold stroke %.1f px; %.0f %% of ink is bold, %.0f %% thin, %.0f %% filled blobs'
               % (100 * info.ink.mean(), wb, 100 * info.core.sum() / tot_ink, 100 * info.thin.sum() / tot_ink, 100 * info.fat.sum() / tot_ink))
    # ---- stage 4a: first partition by bold ink --------------------------------------------------------
    close_r = max(2, int(round(0.7 * wb)))
    labels0, S0 = rg.partition(info.core, info.fat, close_r, wb=wb)
    # ---- stage 5: thin lines ----------------------------------------------------------------------------
    min_len_px = max(8, int(0.9 * 3.0 * ppm_prov))        # a wall shorter than min-len would be dropped by the pattern anyway
    sub0, _bg0, _ = sj.border_method(labels0, S0 | info.fat)
    allowed = cv2.dilate(sj.subject_pixels(labels0, sub0).astype(np.uint8), inkm.disk(int(wb))).astype(bool)
    promoted, texture, rep = rg.classify_thin(info.thin, info.ink, labels0, lab_sm, wb, max(1, int(0.35 * A1)),
                                              p.colour_delta, min_len_px, allowed)
    if rep['segments']:
        dec.append('%d thin lines treated as texture (%.0f px of line); %d promoted to walls because they separate clearly different colours, '
                   '%d because they close a cell of at least %.1f mm2' % (rep['texture'], rep['texture_len'], rep['promoted_colour'],
                                                                           rep['promoted_cell'], p.min_cell * 0.35))
    structural = info.core | promoted
    labels, S = rg.partition(structural, info.fat, close_r, wb=wb)
    nbridge = rg.partition.bridges
    # ---- captions ----------------------------------------------------------------------------------------
    caps = sj.find_captions(info.ink, wb, info.lab)
    cap_id = None
    cap_boxes = []
    if caps:
        cap_id = int(labels.max()) + 1
        for cp in caps:
            fx0, fy0, fx1, fy1 = cp['frame']
            px0, py0, px1, py1 = cp['panel']
            if p.keep_captions:
                hw = int(wb / 2)
                bx0, by0, bx1, by1 = max(px0 - hw, 0), max(py0 - hw, 0), min(px1 + hw, w), min(py1 + hw, h)
            else:
                bx0, by0, bx1, by1 = fx0, fy0, fx1, fy1
            labels[by0:by1, bx0:bx1] = cap_id
            cap_boxes.append((ax0 + fx0, ay0 + fy0, ax0 + fx1, ay0 + fy1))
            dec.append('%s caption box at %d,%d,%d,%d (light panel, dark frame, %d separate small marks = text)'
                       % ('kept the outline of the' if p.keep_captions else 'dropped', ax0 + fx0, ay0 + fy0, ax0 + fx1, ay0 + fy1, cp['marks']))
    ink_all = info.ink | S
    # ---- stage 4b: colour splits and small regions (provisional scale) -----------------------------------------
    a_split = max(30, int(0.35 * A1))
    g_t = 3.0 / max(p.detail, 0.3)
    labels, nsplit = rg.colour_split(labels, ink_all, lab_sm, a_split, p.colour_delta * 1.2, g_t)
    prot = {cap_id} if cap_id else set()
    labels, nmerged = rg.merge_small(labels, lab_sm, ink_all, max(25, int(0.25 * A1)), protected=prot)
    if cap_id:
        labels[labels == cap_id] = cap_id
    labels_r, n = rg.relabel(labels)
    if cap_id:
        cap_id = int(labels_r[labels == cap_id][0]) if (labels == cap_id).any() else None
    labels = labels_r
    prot = {cap_id} if cap_id else set()
    dec.append('regions: %d after bold ink (closed over gaps of ~%.0f px, %d longer gap(s) bridged) and %d sharp colour step(s); %d small '
               'pieces merged' % (n, 2 * close_r, nbridge, nsplit, nmerged))
    # ---- stage 2: subject ----------------------------------------------------------------------------------------
    force_bg = {cap_id} if (cap_id and not p.keep_captions) else set()
    excl = {cap_id} if (cap_id and p.keep_captions) else set()
    method = p.subject
    subj_ids, bg_ids, binfo = sj.border_method(labels, ink_all, force_bg, excl)
    sub_px = sj.subject_pixels(labels, subj_ids)
    frac = sub_px.mean()
    used = 'border'
    sdesc = 'border: the background is the %d region(s) touching the picture border and what joins them without ink' % len(binfo['seeds'])
    if method.startswith('mask:') or p.mask_image is not None:
        m = p.mask_image if p.mask_image is not None else load_mask_file(method[5:], img_bgr.shape)
        m = m[ay0:ay1, ax0:ax1] if m.shape[:2] == img_bgr.shape[:2] else m
        votes = sj.region_votes(labels, m)
        subj_ids = {int(r) for r in range(1, labels.max() + 1) if votes[r] >= 0.5 and r not in force_bg and r not in excl}
        used, sdesc = 'mask', 'a supplied mask: every region at least half inside it is subject'
    elif method not in ('auto', 'border', 'grabcut', 'rembg'):
        raise CloisonneError('error: unknown --subject %r (use auto, border, grabcut, rembg or mask:FILE)' % method)
    elif method in ('grabcut', 'rembg') or method == 'auto':
        m = None
        implausible = not (0.03 <= frac <= 0.85)
        if (method == 'rembg' or (method == 'auto' and implausible)) and sj.rembg_available():
            m = sj.rembg_mask(c)
            if m is not None:
                used, sdesc = 'rembg', 'the rembg model (local, free)'
            elif method == 'rembg':
                raise CloisonneError('error: rembg is installed but could not run (its model file is probably missing and there is no '
                                     'network); use --subject border, grabcut or mask:FILE')
        if m is None and method == 'rembg':
            raise CloisonneError('error: --subject rembg needs the optional "rembg" package (pip install rembg onnxruntime); '
                                 'use border, grabcut or mask:FILE instead')
        if m is None and method == 'auto' and implausible:
            warn.append('the border method gave an implausible subject (%.0f %% of the picture): using GrabCut' % (100 * frac))
            method = 'grabcut'
        if m is None and method == 'grabcut':
            init = sub_px if 0.03 <= frac <= 0.85 else None
            m = sj.grabcut_mask(c, init)
            used, sdesc = 'grabcut', 'GrabCut seeded from %s' % ('the border result' if init is not None else 'a centre prior')
        if m is not None:
            votes = sj.region_votes(labels, m)
            subj_ids = {int(r) for r in range(1, labels.max() + 1) if votes[r] >= 0.5 and r not in force_bg and r not in excl}
    subj_ids, _dropped = sj.keep_main_components(labels, subj_ids)
    sub_px = sj.subject_pixels(labels, subj_ids)
    dec.append('subject (%s): %.0f %% of the picture, %d regions' % (sdesc, 100 * sub_px.mean(), len(subj_ids)))
    if sub_px.mean() < 0.03 or sub_px.mean() > 0.85:
        warn.append('the subject covers %.0f %% of the picture: separation probably failed; try --subject grabcut, or --subject mask:FILE '
                    'with a hand-painted mask' % (100 * sub_px.mean()))
    # ---- stage 3: composition ------------------------------------------------------------------------------------------
    cr = compose.crop_rect(sub_px, box, p.subject_margin, p.fit)
    ppm = compose.scale(cr, p.window, p.margin_mm)
    ys, xs = np.nonzero(sub_px)
    sw, sh = (xs.max() - xs.min() + 1, ys.max() - ys.min() + 1) if len(xs) else (w, h)
    fill = compose.window_fill((sw, sh), cr, p.window, p.margin_mm)
    dec.append('composition (--fit %s): crop %d,%d,%d,%d px -> the art window at %.1f px/mm; the subject spans %.0f %% of the window in its '
               'longer dimension' % (p.fit, cr[0], cr[1], cr[2], cr[3], ppm, 100 * fill))
    if ppm < 8:
        warn.append('image too small: %.1f px/mm in the art window (need at least 8; the art window should be at least ~600 px wide). '
                    'Expect wobble and lost detail; use a larger scan' % ppm)
    # ---- stage 6: features -----------------------------------------------------------------------------------------------
    feats = features.find_features(labels, lab_sm, subj_ids, bg_ids) if p.features else []
    fbox, keep = [], []
    protect = set(prot)
    for f in feats:
        x0, y0, x1, y1 = f['box']
        m = int(round(0.06 * max(x1 - x0, y1 - y0))) + 3
        b = (ax0 + x0 - m, ay0 + y0 - m, ax0 + x1 + m, ay0 + y1 + m)
        fbox.append(b)
        fm = cv2.dilate(np.isin(labels, f['ids']).astype(np.uint8), inkm.disk(m)).astype(np.uint8)    # the shape itself, a little grown
        cnts, _h = cv2.findContours(fm, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        hull = cv2.convexHull(max(cnts, key=cv2.contourArea))
        hull = cv2.approxPolyDP(hull, 1.5, True).reshape(-1, 2).astype(float)
        keep.append(hull + np.array([ax0 + 0.5, ay0 + 0.5]) if len(hull) >= 3 else _px_poly(b))
        protect |= set(f['ids'])
        dec.append('marked a feature at %d,%d,%d,%d (%s)' % (b + (f['why'],)))
    # ---- final small-region merge at the true scale -------------------------------------------------------------------------
    a_min = max(25, int(p.min_cell * ppm * ppm))
    cls = np.zeros(int(labels.max()) + 1, np.int8)
    for r in subj_ids:
        cls[r] = 1
    if cap_id:
        cls[cap_id] = 2
    labels2, nm2 = rg.merge_small(labels, lab_sm, ink_all, a_min, protected=protect, cls=cls)
    ctx = SimpleNamespace(**{k: v for k, v in locals().items() if k not in ('s', 'stages')})
    it = finish(ctx, None)
    if stages is not None:
        stages.update(info=info, labels=labels, labels2=labels2, lab_sm=lab_sm, ink_all=ink_all, S=S, sub_px=sub_px, subj_ids=subj_ids,
                      bg_ids=bg_ids, feats=feats, ctx=ctx)
    return it


def finish(c, merges):
    """Stage 7 (smoothing, walls) from the prepared context.  `merges`: optional list of (a, b) region pairs to merge first
    (the budget loop's coarsening); returns an Interpretation."""
    p, dec, warn, labels2, subj_ids, cap_id, ppm, cr = c.p, list(c.dec), list(c.warn), c.labels2, c.subj_ids, c.cap_id, c.ppm, c.cr
    ax0, ay0, ax1, ay1, h, w, H, W = c.ax0, c.ay0, c.ax1, c.ay1, c.h, c.w, c.H, c.W
    protect, prot, S, wb, texture, promoted, rep = c.protect, c.prot, c.S, c.wb, c.texture, c.promoted, c.rep
    cap_boxes, keep, fbox, box, layout, used, fill, feats, a_min, nm2 = c.cap_boxes, c.keep, c.fbox, c.box, c.layout, c.used, c.fill, c.feats, c.a_min, c.nm2
    if merges:
        lut = np.arange(int(labels2.max()) + 1, dtype=np.int32)
        for a, b in merges:
            ra, rb = lut[a], lut[b]
            if ra != rb:
                lut[lut == rb] = ra
        labels2 = lut[labels2]
        subj_ids = {int(lut[r]) for r in subj_ids}
        protect = {int(lut[r]) for r in protect}
        dec.append('coarsened: %d wall(s) removed to meet the difficulty ceiling' % len(merges))
    # ---- stage 7: smooth, then the walls ----------------------------------------------------------------------------------------
    out_lab = np.where(np.isin(labels2, list(subj_ids)), labels2, 0).astype(np.int32)
    if cap_id and p.keep_captions:
        out_lab[labels2 == cap_id] = cap_id
    sig = p.smooth * p.min_radius * ppm
    crx0, cry0, crx1, cry1 = cr[0] - ax0, cr[1] - ay0, cr[2] - ax0, cr[3] - ay0
    pad = int(3 * sig) + 6
    wx0, wy0, wx1, wy1 = max(crx0 - pad, 0), max(cry0 - pad, 0), min(crx1 + pad, w), min(cry1 + pad, h)
    sub_lab = out_lab[wy0:wy1, wx0:wx1]
    sm_lab = walls.smooth_labels(sub_lab, sig)
    feat_ids = protect - prot
    pm = None
    if feat_ids:                                          # eyes keep their shape: the smoothing may not erase a pupil
        pm = cv2.erode(np.isin(sub_lab, list(feat_ids)).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
        sm_lab[pm] = sub_lab[pm]
    sm_lab = walls.drop_fragments(sm_lab, max(20, int(0.5 * a_min)), protect_mask=pm)
    wl = walls.thin_walls(walls.wall_pixels(sm_lab))
    wall = np.zeros((h, w), bool)
    wall[wy0:wy1, wx0:wx1] = wl
    sub_final = np.zeros((h, w), bool)
    sub_final[wy0:wy1, wx0:wx1] = (sm_lab > 0) & (sm_lab != (cap_id or -1))
    Sf = S.copy()
    for bx0, by0, bx1, by1 in cap_boxes:                  # the caption box frame is not a stroke of the picture
        Sf[max(by0 - ay0, 0):by1 - ay0, max(bx0 - ax0, 0):bx1 - ax0] = False
    fs = walls.free_strokes(Sf, wall, wb, int(2.5 * wb) + 6, cv2.dilate(sub_final.astype(np.uint8), inkm.disk(int(wb) + 2)).astype(bool))
    if fs.any():
        nfree = cv2.connectedComponents(fs.astype(np.uint8), connectivity=8)[0] - 1
        wall |= fs
        dec.append('%d bold stroke(s) that bound no cell (mouth, gill line, thin spike ...) kept as free wires' % nfree)
    if not p.keep_captions:                               # nothing of a dropped caption box survives, whatever produced it
        for bx0, by0, bx1, by1 in cap_boxes:
            wall[max(by0 - ay0 - 2, 0):by1 - ay0 + 2, max(bx0 - ax0 - 2, 0):bx1 - ax0 + 2] = False
    full_wall = np.zeros((H, W), bool)
    full_wall[ay0:ay1, ax0:ax1] = wall
    full_sub = np.zeros((H, W), bool)
    full_sub[ay0:ay1, ax0:ax1] = sub_final
    full_tex = np.zeros((H, W), bool)
    full_tex[ay0:ay1, ax0:ax1] = texture
    full_pro = np.zeros((H, W), bool)
    full_pro[ay0:ay1, ax0:ax1] = promoted
    dec.append('smoothed the region shapes (sigma %.1f px = %.2f x the %.1f mm minimum bend radius), %d small pieces merged at the true '
               'scale; %d wall pixels' % (sig, p.smooth, p.min_radius, nm2, int(wall.sum())))
    it = Interpretation(wall_mask=full_wall, subject=full_sub, crop=cr, art_box=box, keep=keep, ignore=[],
                        decisions=dec, warnings=warn, px_per_mm=ppm, labels=sm_lab, dropped_texture=full_tex, promoted=full_pro,
                        caption_boxes=cap_boxes, feature_boxes=fbox,
                        info=dict(layout=layout, subject_method=used, wb=wb, fill=fill, regions=int(len(np.unique(sm_lab))),
                                  n_texture=rep['texture'], n_promoted=rep['promoted_colour'] + rep['promoted_cell'],
                                  n_features=len(feats), cap_id=cap_id, ppm=ppm, label_img=out_lab, sigma=sig))
    if cap_boxes and not p.keep_captions:
        for b in cap_boxes:
            it.ignore.append(_px_poly(b))
    return it


@dataclass
class ArtworkResult:
    interp: Interpretation
    raw: Any
    notes: list


def artwork_route(img_bgr, params, ip=None, name='image', max_difficulty=75.0, max_wires=None, grey=None):
    """The whole artwork route up to a RawGeometry: interpret, build the wall mask, generate and review the pattern,
    and coarsen against the difficulty ceiling.  `params`: model.PatternParams (smoothing etc. as the caller wants it).
    Returns ArtworkResult(interp, raw, notes) with notes[...] describing the budget."""
    from .. import analysis
    from ..pattern import generate_pattern
    from ..review import review_pattern
    from . import budget
    ip = ip or InterpretParams()
    P = params.resolved()
    ip.window, ip.margin_mm, ip.min_cell, ip.min_cell_keep, ip.min_radius = tuple(P.window), P.margin, P.min_cell, P.min_cell_keep, P.min_radius
    st = {}
    it0 = interpret(img_bgr, ip, st)
    ctx = st['ctx']
    ranked = budget.rank_merges(ctx) if (max_difficulty is not None or max_wires is not None) else []
    grey = grey if grey is not None else cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)

    def regions_of(it):
        return ([dict(kind='keep', pts=k) for k in it.keep] + [dict(kind='ignore', pts=k) for k in it.ignore])

    def make_raw(it, extra=()):
        return analysis.analyse_prepared(it.wall_mask, it.crop, params, regions_of(it), name, grey,
                                         notes=['interpreter: ' + d for d in it.decisions] + list(extra), warnings=it.warnings)

    cache = {}

    def evaluate(k):
        it = it0 if k == 0 else finish(ctx, [(a, b) for a, b, _ in ranked[:k]])
        raw = make_raw(it)
        pat = generate_pattern(raw, params)
        rev = review_pattern(pat)
        sc = budget.assembly_score(rev)
        cache[k] = (it, raw)
        return sc, len(pat.wires), (it, raw, pat, rev)

    if ranked:
        k, (it, raw, pat, rev), trace = budget.fit(evaluate, ranked, max_difficulty, max_wires)
    else:
        sc, nw, (it, raw, pat, rev) = evaluate(0)
        k, trace = 0, [(0, sc, nw)]
    sc0, nw0 = trace[0][1], trace[0][2]
    sc1, nw1 = budget.assembly_score(rev), len(pat.wires)
    notes = []
    lim = ('assembly difficulty ceiling %.0f' % max_difficulty if max_difficulty is not None else '') + \
          (' and ' if max_difficulty is not None and max_wires is not None else '') + \
          ('at most %d art wires' % max_wires if max_wires is not None else '')
    over0 = (max_difficulty is not None and sc0 > max_difficulty) or (max_wires is not None and nw0 > max_wires)
    if k == 0 and over0:
        notes.append('budget: assembly difficulty %.0f (%d art wires) is over the %s, and dropping walls does not bring it down '
                     '(merged cells are harder to form): nothing dropped; the difficulty is in the shapes themselves'
                     % (sc0, nw0, lim))
    elif k == 0:
        notes.append('budget: assembly difficulty %.0f with %d art wires: within the %s; nothing dropped' % (sc0, nw0, lim or 'no limit'))
    else:
        cnt = {}
        for a, b, kk in ranked[:k]:
            cnt[kk] = cnt.get(kk, 0) + 1
        what = ', '.join('%d %s' % (n, budget.CLASS_NAME[kk]) for kk, n in sorted(cnt.items()))
        fits = (max_difficulty is None or sc1 <= max_difficulty) and (max_wires is None or nw1 <= max_wires)
        notes.append('budget: assembly difficulty %.0f (%d art wires) was over the %s; dropped %s; now %.0f (%d art wires)%s'
                     % (sc0, nw0, lim, what, sc1, nw1, '' if fits else ' - STILL OVER the limit: nothing more may be dropped '
                                                                       '(silhouette and features are never removed)'))
    # rebuild the raw with the budget note included
    raw = make_raw(it, notes)
    it.info['budget'] = dict(before=sc0, after=sc1, wires_before=nw0, wires_after=nw1, dropped=k, trace=trace, note=notes[0])
    return ArtworkResult(interp=it, raw=raw, notes=notes)
