"""Rev 2 regression: feature-priority simplification on the comet-bird test drawings.

    python tests/test_priority.py [OUT_DIR]

Generates the two original test drawings (plain, and with the art-box border + a card decoration
over one corner) and a painted priority mask into tests/art/, traces them several ways and checks:
border rectangle removed, corner clutter removed (automatically and with --ignore), each flame one
closed outline with >= 3 tips when kept, the eye kept, no thin lands, no crossings, silhouette kept
>= 95 %, the three ways of marking regions agree, and regions survive the SVG round trip.
With OUT_DIR the full output of every run (preview.png ...) is written there for a look.
"""
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cloisonne import pipeline, priority                                          # noqa: E402
from cloisonne.analysis import save_png                                           # noqa: E402
from cloisonne.demo import (COMET_BOX, comet_checks, comet_marks_mm, make_cometbird_image,      # noqa: E402
                            make_cometbird_mask)
from cloisonne.model import PatternParams                                         # noqa: E402
from cloisonne.render import master_svg                                           # noqa: E402

ART = ROOT / 'tests' / 'art'
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else None
FAILED = []


def make_art():
    ART.mkdir(parents=True, exist_ok=True)
    marks = None
    for clutter, name in ((False, 'comet_bird.png'), (True, 'comet_bird_clutter.png')):
        img, box, marks = make_cometbird_image(clutter)
        save_png(ART / name, img)
    save_png(ART / 'comet_bird_mask.png', make_cometbird_mask(True))
    return marks


def rects(marks, names, unit='px'):
    return [r for n in names for r in priority.parse_rects(','.join(str(v) for v in marks[n]))]


def run(tag, image, params, svg=False):
    if OUT is not None:
        res = pipeline.run(image, params, OUT / tag, svg=svg)
        return res.pattern, res.review
    raw = pipeline.load_svg(image) if svg else pipeline.analyse(image, params)
    pat = pipeline.generate_pattern(raw, params)
    return pat, pipeline.review(pat)


def report(tag, pat, rev, checks):
    cl = pat.priority.get('classes', {})
    print('%-22s %2d wires %6.1f mm  kept %3.0f %%  cells %2d  lands %d  close %.1f mm  kinks %2d  crossings %d  silhouette %.0f %%'
          % (tag, len(pat.wires), pat.stats['kept_len'], pat.kept_pct, len(rev.art_cells), len(rev.lands), rev.close_len,
             len(rev.kinks), len(rev.crossings), cl.get('silhouette', {}).get('kept_pct', 0)))
    for name, ok, detail in checks:
        print('   [%s] %s%s' % ('PASS' if ok else 'FAIL', name, ('  (%s)' % detail) if detail else ''))
        if not ok:
            FAILED.append('%s: %s' % (tag, name))


def check(tag, name, ok, detail=''):
    print('   [%s] %s%s' % ('PASS' if ok else 'FAIL', name, ('  (%s)' % detail) if detail else ''))
    if not ok:
        FAILED.append('%s: %s' % (tag, name))


def keep_strength_checks(marks, mm, base, plain):
    """--keep-strength 1 / 2 / 3 on the comet-bird: outline only / inner pieces >= min-len / everything."""
    from shapely.geometry import LineString, box as sbox
    feats = ('tail_flame', 'crest_flame', 'eye')
    cells = {}
    for st in (1, 2, 3):
        p = replace(base, keep_regions=rects(marks, feats), keep_strength=st)
        pat, rev = run('strength%d' % st, plain, p)
        cks = comet_checks(pat, rev, mm, keep=True)
        report('plain, --keep, strength %d' % st, pat, rev, cks)
        tail = next(c for c in cks if c[0].startswith('tail flame'))
        cells[st] = int(tail[2].split()[0])
        b = sbox(*mm['tail_flame'])
        inner_short = [i for i, (w, c) in enumerate(zip(pat.wires, pat.wire_class))
                       if c != 'silhouette' and b.contains(LineString(w)) and LineString(w).length < pat.params.min_len - 0.02
                       and not (abs(w[0] - w[-1]).max() < 1e-6)]
        if st <= 2:
            check('strength%d' % st, 'no inner piece shorter than min-len in the tail flame', not inner_short,
                  'wires %s' % inner_short)
    check('strength', 'strength 1 leaves one tail-flame cell, higher strengths keep more inside',
          cells[1] == 1 and cells[1] < cells[2] <= cells[3], str(cells))


def hairpin_checks():
    """A double line traced as ONE wire, a thin spike, and a bundle of three close lines that
    together are the only boundary between two cells (vector input, no raster needed)."""
    import numpy as np
    from shapely.geometry import LineString, Point
    from cloisonne.geom import Net, SELF_SEP, faces_of
    from cloisonne.model import RawGeometry
    from cloisonne.model import DEFAULT_WINDOW
    wx, wy = DEFAULT_WINDOW[:2]                          # the default art window's lower-left corner (8.25, 44.9)
    P_ = lambda pts: np.asarray(pts, float) + [wx, wy]
    body = [(8, 12), (38, 12), (38, 28), (26, 28), (24, 33.5), (22.9, 28), (8, 28), (8, 12)]   # box with a 20 deg spike
    bundle = [[(20 + dx, 12), (20 + dx, 28)] for dx in (0.0, 0.5, 1.0)]                        # three lines 0.5 mm apart
    hair = [(6, 6.0), (40, 6.0), (40.3, 6.25), (40, 6.5), (4, 6.5)]                            # out and back, 0.5 mm apart
    polys = [P_(body)] + [P_(b) for b in bundle] + [P_(hair)]
    raw = RawGeometry(polylines=polys, source='hairpin test')
    base = PatternParams(name='hairpin', tol=0.05, frame_snap=0.3)

    from cloisonne.geom import parallel_stats
    net0 = Net(base.resolved().frames)                    # the shared measure sees a wire against itself
    net0.renode([P_(hair)])
    st = parallel_stats(net0, base.resolved())[0]
    check('hairpin', 'parallel_stats reports the same-wire double line (min gap 0.5, thin lands, close run)',
          abs(st['min_d'] - 0.5) < 0.05 and len(st['thin']) > 50 and st['close_len'] > 60 and st['self_close'] > 60,
          'min %.2f, %d thin samples, %.0f mm close' % (st['min_d'], len(st['thin']), st['close_len']))

    from cloisonne.priority import Context
    from cloisonne.simplify import pass_gaps
    log = dict(dropped=[], warnings=[], notes=[], collapsed=0)
    pass_gaps(net0, Context(base.resolved()), log)        # the open hairpin itself (the snail's ground line)
    check('hairpin', 'the gap pass folds an open hairpin into its centre line',
          len(net0.art) == 1 and 32 < LineString(net0.art[0]).length < 37 and abs(net0.art[0][:, 1].mean() - (wy + 6.25)) < 0.1
          and log['collapsed'] == 1, '%d edge(s) %s' % (len(net0.art), ['%.1f' % LineString(a).length for a in net0.art]))

    pat = pipeline.generate_pattern(raw, base)
    rev = pipeline.review(pat)
    if OUT is not None:
        pipeline.render(pat, rev, OUT / 'hairpin')
    report('hairpin drawing', pat, rev, [('no two wires cross', not rev.crossings, ''),
                                         ('no thin land left', not rev.lands, '%d' % len(rev.lands)),
                                         ('no close parallel run left', rev.close_len < 1.0, '%.1f mm' % rev.close_len)])
    ground = [w for w in pat.wires if w[:, 1].max() < wy + 8]
    check('hairpin', 'the double line became one wire along its centre',
          len(ground) == 1 and abs(ground[0][:, 1].mean() - (wy + 6.25)) < 0.15 and 32 < LineString(ground[0]).length < 37,
          '%d wire(s), %s' % (len(ground), ['%.1f mm' % LineString(w).length for w in ground]))
    worst = 9.0
    for w in pat.wires:                                   # QA's wire-level check: same wire, > SELF_SEP apart along it
        L = LineString(w)
        ds = np.arange(0, L.length, 0.25)
        xy = np.array([L.interpolate(d).coords[0] for d in ds])
        if len(ds) > 2:
            D = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1])
            sep = np.abs(ds[:, None] - ds[None, :])
            if np.allclose(w[0], w[-1]):
                sep = np.minimum(sep, L.length - sep)
            far = sep > SELF_SEP
            if far.any():
                worst = min(worst, float(D[far].min()))
    check('hairpin', 'no wire comes within slot + land of itself (spike opened up)', worst >= 0.98, 'closest %.2f mm' % worst)
    net = Net(pat.frames)
    net.renode(list(pat.wires))
    inside = [f for f in faces_of(net) if Point(wx + 23, wy + 20).distance(f) < 16 and 60 < f.area < 400]
    left = [f for f in inside if f.contains(Point(wx + 12, wy + 20))]
    right = [f for f in inside if f.contains(Point(wx + 30, wy + 20))]
    walls = [w for w in pat.wires if abs(w[:, 0].mean() - (wx + 20.5)) < 1.0 and np.ptp(w[:, 1]) > 10]
    check('hairpin', 'of three close lines exactly one stays as the wall between the two cells',
          len(walls) == 1 and len(left) == 1 and len(right) == 1 and left[0] is not right[0],
          '%d wall(s); cells %s' % (len(walls), ['%.0f' % f.area for f in inside]))
    check('hairpin', 'the spike is still there, shorter', any(w[:, 1].max() > wy + 29.5 for w in pat.wires)
          and max(w[:, 1].max() for w in pat.wires) < wy + 33.4, 'top at %.1f' % (max(w[:, 1].max() for w in pat.wires) - wy))


def main():
    marks = make_art()
    base = PatternParams(name='comet', art_box=list(COMET_BOX))
    mm = comet_marks_mm(base)
    feats = ('tail_flame', 'crest_flame', 'eye')
    plain, clut = ART / 'comet_bird.png', ART / 'comet_bird_clutter.png'

    pat, rev = run('plain', plain, base)
    report('plain, no flags', pat, rev, comet_checks(pat, rev, mm))

    p = replace(base, keep_regions=rects(marks, feats))
    pat_k, rev = run('plain_keep', plain, p)
    report('plain, --keep', pat_k, rev, comet_checks(pat_k, rev, mm, keep=True))

    pat, rev = run('clutter', clut, base)
    report('clutter, no flags', pat, rev, comet_checks(pat, rev, mm, clutter=True))

    p = replace(base, keep_regions=rects(marks, feats), ignore_regions=rects(marks, ('corner',)))
    pat_ki, rev = run('clutter_keep_ignore', clut, p)
    report('clutter, --keep --ignore', pat_ki, rev, comet_checks(pat_ki, rev, mm, keep=True, clutter=True))
    check('clutter_keep_ignore', 'the clean drawing and the cluttered one give the same wires',
          len(pat_ki.wires) == len(pat_k.wires) and abs(pat_ki.stats['kept_len'] - pat_k.stats['kept_len']) < 1.0,
          '%d / %.1f mm against %d / %.1f mm' % (len(pat_ki.wires), pat_ki.stats['kept_len'], len(pat_k.wires),
                                                 pat_k.stats['kept_len']))

    p = replace(base, ignore_regions=rects(marks, ('corner',)), auto_clutter=False)
    pat, rev = run('clutter_ignore_only', clut, p)
    cks = [c for c in comet_checks(pat, rev, mm, clutter=True) if c[0].startswith('corner')]
    report('clutter, --ignore only', pat, rev, cks)

    # the same regions as card millimetres
    p = replace(base, keep_regions=[dict(unit='mm', pts=[[m[0], m[1]], [m[2], m[1]], [m[2], m[3]], [m[0], m[3]]])
                                    for m in (mm[n] for n in feats)])
    pat, rev = run('clutter_keep_mm', clut, p)
    report('clutter, --keep mm:', pat, rev, comet_checks(pat, rev, mm, keep=True, clutter=True))

    # ... and as a painted mask
    p = replace(base, priority_mask=str(ART / 'comet_bird_mask.png'))
    pat_m, rev = run('clutter_mask', clut, p)
    report('clutter, --priority-mask', pat_m, rev, comet_checks(pat_m, rev, mm, keep=True, clutter=True))
    kinds = sorted(r['kind'] for r in pat_m.regions)       # the crest and eye circles overlap: 2 or 3 keep regions
    check('clutter_mask', 'mask gives the keep regions and 1 ignore region',
          kinds.count('ignore') == 1 and kinds.count('keep') in (2, 3), ' '.join(kinds))

    # SVG round trip: regions are written to groups "keep" / "ignore" and read back
    svg = master_svg(pat_ki).encode('utf-8')
    raw = pipeline.load_svg(svg, 'master_pattern.svg')
    check('svg', 'master_pattern.svg carries the regions in groups "keep" and "ignore"',
          b'<g id="keep"' in svg and b'<g id="ignore"' in svg and
          sorted(r['kind'] for r in raw.regions) == sorted(r['kind'] for r in pat_ki.regions))
    pat_s = pipeline.generate_pattern(raw, replace(PatternParams(name='comet', tol=0.05)))
    rev_s = pipeline.review(pat_s)
    report('from-svg round trip', pat_s, rev_s, [c for c in comet_checks(pat_s, rev_s, mm, keep=True)
                                                 if not c[0].startswith('silhouette')])
    check('svg', 'round trip keeps the wire count within 2', abs(len(pat_s.wires) - len(pat_ki.wires)) <= 2,
          '%d -> %d' % (len(pat_ki.wires), len(pat_s.wires)))

    # detail level: affects detail, not the silhouette
    lens = []
    for lv in (1, 3, 5):
        pat, rev = run('level%d' % lv, plain, replace(base, detail_level=lv))
        lens.append(pat.stats['kept_len'])
        report('plain, --detail-level %d' % lv, pat, rev, [c for c in comet_checks(pat, rev, mm) if c[0].startswith(('silhouette', 'no two'))])
    check('level', 'more detail at a higher level', lens[0] <= lens[1] + 0.5 and lens[1] <= lens[2] + 0.5,
          ' / '.join('%.0f mm' % v for v in lens))

    keep_strength_checks(marks, mm, base, plain)
    hairpin_checks()

    print()
    if FAILED:
        print('%d CHECK(S) FAILED' % len(FAILED))
        for f in FAILED:
            print('  ' + f)
        return 1
    print('all priority checks passed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
