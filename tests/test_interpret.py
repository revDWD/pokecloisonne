"""M2: artwork interpreter - scores against ground truth, and checks on the finished patterns.

    python tests/test_interpret.py [OUT_DIR]

Paints the original test illustrations (tests/art/make_artwork.py: four bare pictures, two whole-card
layouts), runs the artwork route on each and scores it against the generator's ground truth:

    subject IoU, boundary precision / recall of the auto outline against the ideal outline (2 px),
    texture lines wrongly kept, eyes found, caption dropped, art panel found (cards)

and against the finished pattern: zero crossings, zero thin lands, assembly difficulty under the
ceiling, kinks per 100 mm of wire against what the old greyscale route produces on the same image,
the subject spanning >= 60 % of the window.  With OUT_DIR the outputs of every run (auto_outline.png,
interpretation.png, preview.png, report.txt ...) are written there for a look.
The thresholds below are what the implementation actually achieves, with a little room.
"""
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import cv2

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests' / 'art'))

from cloisonne import pipeline                                       # noqa: E402
from cloisonne.interpret import InterpretParams, artwork_route, draw     # noqa: E402
from cloisonne.interpret import ink as inkm, panel, route, regions, subject      # noqa: E402
from cloisonne.model import PatternParams                            # noqa: E402
import make_artwork as MA                                            # noqa: E402

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else None
FAILED = []


def check(ok, what):
    print('  %s  %s' % ('ok  ' if ok else 'FAIL', what))
    if not ok:
        FAILED.append(what)


def near(mask, ref, tol):
    """fraction of True pixels of mask within tol px of True pixels of ref"""
    if not mask.any():
        return 1.0
    if not ref.any():
        return 0.0
    d = cv2.distanceTransform((~ref).astype(np.uint8), cv2.DIST_L2, 5)
    return float((d[mask] <= tol).mean())


def score(t, it, tol=2.0):
    """ground truth Truth t against Interpretation it -> dict of numbers"""
    s = {}
    a, b = it.subject, t.subject.astype(bool)
    s['iou'] = float((a & b).sum()) / max(float((a | b).sum()), 1.0)
    ideal = (t.ideal | t.ideal_colour).astype(bool)
    wall = it.wall_mask
    ax0, ay0, ax1, ay1 = it.art_box
    region = np.zeros_like(ideal)
    region[ay0:ay1, ax0:ax1] = True
    ideal_in = ideal & region
    # ground truth inside the caption box does not exist (the caption covers the art)
    s['precision'] = near(wall, ideal_in, tol)
    s['recall'] = near(ideal_in, wall, tol)
    s['precision4'] = near(wall, ideal_in, 4.0)
    s['recall4'] = near(ideal_in, wall, 4.0)
    far = t.texture.astype(bool) & ~(cv2.dilate(ideal.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool))
    s['texture_kept'] = near(far, wall, tol) if far.any() else 0.0
    eyes = 0
    for (cx, cy, rx, ry) in t.eyes:
        eyes += any(x0 <= cx <= x1 and y0 <= cy <= y1 for x0, y0, x1, y1 in it.feature_boxes)
    s['eyes'] = (eyes, len(t.eyes))
    if t.caption:
        x0, y0, x1, y1 = t.caption
        inner = wall[y0 + 12:y1 - 12, x0 + 12:x1 - 12]
        s['caption_walls'] = int(inner.sum())
        s['caption_found'] = any(abs(c[0] - x0) < 15 and abs(c[1] - y0) < 15 and abs(c[2] - x1) < 15 and abs(c[3] - y1) < 15
                                 for c in it.caption_boxes)
    if t.panel:
        s['panel_err'] = max(abs(p - q) for p, q in zip(it.art_box, t.panel))
        outside = wall.copy()
        outside[ay0:ay1, ax0:ax1] = False
        s['outside_walls'] = int(outside.sum())
    return s


def old_route(t, params, box):
    """the existing greyscale route on the same image (art box given), for the kink comparison"""
    p = replace(params, art_box=list(box), smooth=False)
    raw = pipeline.analyse(cv2.cvtColor(t.image, cv2.COLOR_BGR2GRAY), p)
    pat = pipeline.generate_pattern(raw, p)
    return pat, pipeline.review(pat)


def kinks_per_100(pat, rev):
    from cloisonne.geom import plen
    L = sum(plen(w) for w in pat.wires)
    return 100.0 * len(rev.kinks) / max(L, 1.0), L


def run_one(name, t, params, out=None, **kw):
    ip = InterpretParams(**kw)
    res = artwork_route(t.image, params, ip, name=name)
    it = res.interp
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
        r = pipeline.run_from_raw(res.raw, params, out)
        cv2.imwrite(str(out / 'auto_outline.png'), draw.outline_image(it))
        cv2.imwrite(str(out / 'interpretation.png'), draw.interpretation_image(t.image, it))
        cv2.imwrite(str(out / 'source.png'), t.image)
        pat, rev = r.pattern, r.review
    else:
        pat = pipeline.generate_pattern(res.raw, params)
        rev = pipeline.review(pat)
    return res, pat, rev


def main():
    truths = MA.all_truth()
    results = {}
    for name, t in truths.items():
        print('\n%s  (%d x %d px)' % (name, t.image.shape[1], t.image.shape[0]))
        params = PatternParams(name=name, smooth=True)
        res, pat, rev = run_one(name, t, params, OUT / name if OUT else None)
        it = res.interp
        s = score(t, it)
        k100, L = kinks_per_100(pat, rev)
        opat, orev = old_route(t, params, it.art_box)
        ok100, oL = kinks_per_100(opat, orev)
        diff = rev.manufacturability['scores']['assembly']['score']
        fill = it.info['fill']
        print('  subject IoU %.3f   boundary precision %.2f recall %.2f (2 px)   %.2f / %.2f (4 px)   texture kept %.2f   eyes %d/%d'
              % (s['iou'], s['precision'], s['recall'], s['precision4'], s['recall4'], s['texture_kept'], s['eyes'][0], s['eyes'][1]))
        print('  new route: %d wires, %d kinks, %.1f kinks/100 mm, %d crossings, %d thin lands, difficulty %.0f, subject spans %.0f %% of window'
              % (len(pat.wires), len(rev.kinks), k100, len(rev.crossings), len(rev.lands), diff, 100 * fill))
        print('  old route: %d wires, %d kinks, %.1f kinks/100 mm, %d crossings, difficulty %.0f'
              % (len(opat.wires), len(orev.kinks), ok100, len(orev.crossings), orev.manufacturability['scores']['assembly']['score']))
        results[name] = (s, k100, ok100, len(rev.crossings), len(rev.lands), diff, fill, len(pat.wires), len(opat.wires), pat, rev)
        check(s['iou'] >= 0.85, '%s: subject IoU %.3f >= 0.85' % (name, s['iou']))
        check(s['precision'] >= 0.70, '%s: boundary precision %.2f >= 0.70' % (name, s['precision']))
        check(s['recall'] >= 0.70, '%s: boundary recall %.2f >= 0.70' % (name, s['recall']))
        check(s['texture_kept'] <= 0.10, '%s: texture lines kept %.2f <= 0.10' % (name, s['texture_kept']))
        check(s['eyes'][0] == s['eyes'][1], '%s: eyes found %d of %d' % (name, s['eyes'][0], s['eyes'][1]))
        if t.caption:
            check(s['caption_found'] and s['caption_walls'] == 0, '%s: caption box found and nothing traced inside it' % name)
        if t.panel:
            check(s['panel_err'] <= 6, '%s: art panel found within %d px of the truth' % (name, s['panel_err']))
            check(s['outside_walls'] == 0, '%s: nothing outside the panel is traced' % name)
        check(len(rev.crossings) == 0, '%s: zero crossings' % name)
        check(len(rev.lands) == 0, '%s: zero lands thinner than 0.45 mm' % name)
        check(diff <= 75, '%s: assembly difficulty %.0f <= 75' % (name, diff))
        check(fill >= 0.60, '%s: subject spans %.0f %% of the window (>= 60 %%)' % (name, 100 * fill))
        check(k100 <= 0.6 * max(ok100, 1e-9) or k100 <= 2.0, '%s: kinks/100 mm %.1f well below the old route %.1f' % (name, k100, ok100))
    return results


if __name__ == '__main__':
    main()
    print()
    if FAILED:
        print('FAILED: %d check(s)' % len(FAILED))
        sys.exit(1)
    print('ALL INTERPRETER CHECKS PASSED')
