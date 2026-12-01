#!/usr/bin/env python3
"""Sanity checks of the manufacturability analysis engine (cloisonne/scoring.py).

The scores are heuristics, so there is no "right" value to assert.  What can be tested is that
they move the right way: a deliberately bad pattern must score worse than a clean one on the
axis it is bad on, the hotspot ranking must name the planted defect, single-factor changes must
be monotonic, and nothing may saturate at 0 or 100 for ordinary input.

All patterns here are built directly as Pattern objects from invented geometry (no artwork).
Run:  python3 tests/test_review.py            (add --write DIR to keep the packages and pictures)
"""
import json
import math
import os
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np                                             # noqa: E402
from cloisonne import heatmap, mfgreport, package, review, scoring   # noqa: E402
from cloisonne.model import Pattern, PatternParams             # noqa: E402

X0, Y0, WW, WH = 8.0, 44.0, 47.0, 36.0                         # the art window the test drawings were laid out in
# Rev 2.1: the default window is now 8.25, 44.9 (card 63.5 x 88.9); make() moves every drawing with it
SHIFT = np.array(PatternParams().resolved().window[:2]) - [X0, Y0]


def make(name, wires, dropped=None):
    """A Pattern straight from polylines (card mm). Nothing dropped unless given."""
    P = replace(PatternParams(name=name).resolved(), frame_snap=1.4)
    wires = [np.asarray(w, float) + SHIFT for w in wires]
    kept = sum(float(np.hypot(*np.diff(w, axis=0).T).sum()) for w in wires)
    dropped = [dict(d, pts=np.asarray(d['pts'], float) + SHIFT) for d in (dropped or [])]
    lost = sum(float(np.hypot(*np.diff(d['pts'], axis=0).T).sum()) for d in dropped)
    stats = dict(drawn_len=kept + lost, kept_len=kept, kept_pct=100.0 * kept / (kept + lost), tol_used=P.tol,
                 crossings_split=0, self_splits=0, merged_junctions=0, collapsed=0, nudged=0, pin_cands=0, pin_skipped=0)
    return Pattern(name=name, params=P, frames=[list(r) for r in P.frames], wires=wires, wires_scad=wires,
                   dropped=dropped, stats=stats, source='synthetic test pattern')


def arc(cx, cy, r, a0, a1, n=24):
    t = np.radians(np.linspace(a0, a1, n))
    return np.column_stack([cx + r * np.cos(t), cy + r * np.sin(t)])


def ring(cx, cy, rx, ry, n=40, wobble=0.0, lobes=0):
    t = np.linspace(0, 2 * math.pi, n + 1)
    k = 1.0 + wobble * np.sin(lobes * t)
    p = np.column_stack([cx + rx * k * np.cos(t), cy + ry * k * np.sin(t)])
    p[-1] = p[0]
    return p


def hill(y, amp, x0=X0, x1=X0 + WW, n=30):
    x = np.linspace(x0, x1, n)
    return np.column_stack([x, y + amp * np.sin((x - x0) / (x1 - x0) * math.pi)])


def clean_wires():
    """A calm landscape: three hills from frame to frame, a sun, a bush on the bottom frame, a cloud arc."""
    return [hill(50.0, 3.0), hill(58.0, 4.0), hill(66.0, 2.5), ring(44.0, 74.0, 3.5, 3.5, 28),
            arc(20.0, 44.0, 4.0, 0, 180, 20), arc(22.0, 78.0, 5.0, 200, 340, 18)]


def p_clean():
    return make('clean', clean_wires())


def p_parallel(gap=0.30):
    """The clean pattern plus two copies of hills drawn `gap` mm beside the originals."""
    w = clean_wires()
    return make('parallel', w + [w[0][4:-4] + [0.0, gap], w[2][6:-6] - [0.0, gap]])


def p_confetti(n=40):
    """40 straight pieces of 3.2 mm scattered on a grid, touching nothing."""
    out = []
    for k in range(n):
        cx = X0 + 4.0 + (k % 8) * 5.5
        cy = Y0 + 4.0 + (k // 8) * 6.5
        a = math.radians(37.0 * k)
        d = 1.6 * np.array([math.cos(a), math.sin(a)])
        out.append(np.array([[cx, cy] - d, [cx, cy] + d]))
    return make('confetti', out)


def p_bigloop():
    """The clean hills plus one wobbly closed loop of about 110 mm around the middle of the window."""
    w = clean_wires()[:1]
    return make('bigloop', w + [ring(31.5, 66.0, 19.0, 10.0, 96, wobble=0.035, lobes=9)])


def zigzag(n_teeth, pitch, amp, x0=14.0, y=60.0):
    pts = [[x0 - 4.0, y]]
    for k in range(n_teeth):
        pts += [[x0 + k * pitch, y], [x0 + (k + 0.5) * pitch, y + amp]]
    pts += [[x0 + n_teeth * pitch, y], [x0 + n_teeth * pitch + 4.0, y]]
    return np.array(pts, float)


def analyse(pat):
    rev = review.review_pattern(pat)
    return rev, rev.manufacturability


def score(m, key):
    return m['scores'][key]['score']


ALL = {}


def everything():
    if not ALL:
        for fn in (p_clean, p_parallel, p_confetti, p_bigloop):
            p = fn()
            ALL[p.name] = (p,) + analyse(p)
    return ALL


# --------------------------------------------------------------------------
def test_clean_pattern_is_go_and_scores_best():
    A = everything()
    c = A['clean'][2]
    assert c['verdict']['decision'] == 'GO', c['verdict']
    assert score(c, 'manufacturing') >= 85 and c['scores']['manufacturing']['band'] == 'A'
    for bad in ('parallel', 'confetti', 'bigloop'):
        assert score(A[bad][2], 'manufacturing') < score(c, 'manufacturing') - 5, bad


def test_parallel_wires_hit_printability_and_top_hotspot():
    A = everything()
    c, m = A['clean'][2], A['parallel'][2]
    assert m['scores']['manufacturing']['printability'] < c['scores']['manufacturing']['printability'] - 25
    assert m['verdict']['decision'] == 'FIX FIRST' and 'overlap' in m['verdict']['reason']
    top = m['hotspots'][0]
    assert top['kind'] == 'groove overlap' and top['severity'] >= 65, top
    assert set(top['wires']) in ({0, 6}, {2, 7}), top['wires']
    assert 'merge these two wires' in top['fix'], top['fix']
    kinds = [h['kind'] for h in m['hotspots'][:2]]
    assert kinds == ['groove overlap', 'groove overlap'], kinds
    assert 'grooves overlap' in ' '.join(r['text'] for r in m['scores']['manufacturing']['reasons'])
    # the forming and fidelity axes are not what is wrong with this pattern
    assert abs(score(m, 'fidelity') - score(c, 'fidelity')) < 1e-6


def test_closer_parallel_wires_score_worse():
    prev = None
    for gap in (1.6, 1.0, 0.8, 0.5, 0.3):
        _, m = analyse(p_parallel(gap))
        s = score(m, 'manufacturing')
        assert prev is None or s <= prev + 1e-9, (gap, s, prev)
        prev = s
    _, far = analyse(p_parallel(1.6))
    _, near = analyse(p_parallel(0.3))
    assert score(far, 'manufacturing') - score(near, 'manufacturing') > 15


def test_confetti_is_a_transfer_and_handling_problem():
    A = everything()
    c, m = A['clean'][2], A['confetti'][2]
    assert m['scores']['manufacturing']['transfer'] > c['scores']['manufacturing']['transfer'] + 30
    assert all(w['handling'] == 'tweezers-only' and w['stands'] == 'leans' and w['transfer_mode'] == 'lean'
               for w in m['wires'])
    assert min(w['transfer_risk'] for w in m['wires']) > 75
    assert score(m, 'complexity') > score(c, 'complexity') + 5
    assert score(m, 'assembly') > score(c, 'assembly') + 15
    assert m['scores']['assembly']['minutes']['high'] > 2 * c['scores']['assembly']['minutes']['high']
    assert m['hotspots'] and all(h['kind'] == 'tweezers-only wire' for h in m['hotspots'])
    assert 'tweezers' in m['hotspots'][0]['fix']
    # nothing wrong with the jig itself: the grooves are far apart
    assert m['scores']['manufacturing']['printability'] > 95


def test_big_loop_is_hardest_wire_and_a_grip_hotspot():
    A = everything()
    m = A['bigloop'][2]
    loop = m['wires'][1]
    assert m['ranking'][0] == 1
    assert loop['closed'] and loop['length'] > 90 and loop['extent'] > 30
    assert loop['transfer_mode'] == 'grip' and loop['transfer_risk'] > 55, loop
    hs = [h for h in m['hotspots'] if h['kind'] == 'sprung loop']
    assert hs and hs[0]['wires'] == [1] and 'split wire2' in hs[0]['fix'], m['hotspots']
    small = analyse(make('smallloop', clean_wires()[:1] + [ring(31.5, 66.0, 4.0, 3.0, 30)]))[1]
    assert small['wires'][1]['transfer_risk'] < loop['transfer_risk'] - 20


def test_wire_difficulty_is_monotonic_in_kinks_and_short_legs():
    base = hill(52.0, 2.0)
    d = []
    for teeth in (0, 1, 3, 6):                       # more sharp teeth -> more bends and kinks
        w = zigzag(teeth, 3.0, 3.0) if teeth else np.array([[10.0, 60.0], [40.0, 60.4], [50.0, 60.0]])
        d.append(analyse(make('z%d' % teeth, [base, w]))[1]['wires'][1])
    assert [x['kinks'] for x in d] == sorted(x['kinks'] for x in d) and d[-1]['kinks'] > d[0]['kinks']
    assert all(a['difficulty'] < b['difficulty'] for a, b in zip(d, d[1:])), [x['difficulty'] for x in d]
    legs = []
    for pitch in (6.0, 3.0, 1.6, 0.9):               # same number of teeth, shorter and shorter legs
        legs.append(analyse(make('p', [base, zigzag(4, pitch, pitch)]))[1]['wires'][1])
    assert all(a['shortest_leg'] > b['shortest_leg'] for a, b in zip(legs, legs[1:]))
    pts = [dict((f['factor'], f['points']) for f in x['factors']).get('short_legs', 0.0) for x in legs]
    assert pts == sorted(pts) and pts[0] == 0.0 and pts[-1] > pts[-2] > 0.0, pts      # the short-leg term alone
    assert legs[-1]['difficulty'] > legs[0]['difficulty'] + 8, [x['difficulty'] for x in legs]
    assert legs[-1]['factors'][0]['factor'] == 'short_legs', legs[-1]['factors']
    assert legs[-1]['short_legs'] > 0 and legs[0]['short_legs'] == 0


def test_straight_short_free_piece_is_the_worst_transfer_case():
    base = hill(52.0, 2.0)
    r = lambda w: analyse(make('t', [base, np.asarray(w, float)]))[1]['wires'][1]
    short_free = r([[20, 70], [23.5, 70]])
    long_free = r([[20, 70], [40, 70]])
    bowed = r(arc(30, 60, 12, 60, 120, 12))
    butted = r([[8.0, 70.0], [55.0, 70.0]])          # frame to frame
    assert short_free['stands'] == 'leans' and bowed['stands'] == 'self-standing'
    assert short_free['transfer_risk'] > long_free['transfer_risk'] > butted['transfer_risk'] > bowed['transfer_risk']
    assert butted['butt_ends'] == 2 and butted['free_ends'] == 0 and short_free['free_ends'] == 2


def test_fidelity_falls_with_what_was_dropped():
    def drop(n_cells, n_long):
        d = [dict(kind='small cell', pts=ring(30 + 2 * k, 60, 0.6, 0.6, 8), why='test', at=(30.0, 60.0)) for k in range(n_cells)]
        d += [dict(kind='short path', pts=np.array([[12.0, 47.0 + k], [36.0, 47.0 + k]]), why='test', at=(20.0, 47.0))
              for k in range(n_long)]
        return analyse(make('f', clean_wires(), d))[1]['scores']['fidelity']
    s = [drop(0, 0), drop(2, 0), drop(6, 2), drop(12, 6)]
    assert s[0]['score'] == 100.0 and not s[0]['priority_data'] and 'no priority classes' in s[0]['basis']
    assert all(a['score'] > b['score'] for a, b in zip(s, s[1:])), [x['score'] for x in s]
    assert 0 < s[-1]['score'] < 70
    # a dropped card remnant / border is not art and must not cost fidelity
    d = [dict(kind='card border', pts=np.array([[8.5, 44.5], [54.5, 44.5]]), why='test', at=(30.0, 44.5))]
    p = make('f', clean_wires(), d)
    p.stats.pop('drawn_len')
    assert analyse(p)[1]['scores']['fidelity']['score'] == 100.0


def test_priority_classes_are_used_when_present():
    d = [dict(kind='short path', pts=np.array([[12.0, 47.0], [42.0, 47.0]]), why='test', at=(20.0, 47.0))]
    p = make('prio', clean_wires(), d)
    plain = analyse(p)[1]['scores']['fidelity']
    lens = [float(np.hypot(*np.diff(w, axis=0).T).sum()) for w in p.wires]

    def with_loss(cls):
        q = make('prio', clean_wires(), d)
        q.wire_class = ['silhouette', 'silhouette', 'structure', 'feature', 'detail', 'detail']
        kept = {}
        for c, l in zip(q.wire_class, lens):
            kept[c] = kept.get(c, 0.0) + l
        q.priority = dict(classes={c: dict(drawn=kept[c] + (30.0 if c == cls else 0.0), kept=kept[c]) for c in kept})
        return analyse(q)[1]
    lost_detail, lost_sil = with_loss('detail'), with_loss('silhouette')
    f_d, f_s = lost_detail['scores']['fidelity'], lost_sil['scores']['fidelity']
    assert f_d['priority_data'] and 'priority-weighted' in f_d['basis'] and not plain['priority_data']
    assert f_s['score'] < f_d['score'] - 3, (f_s['score'], f_d['score'])      # losing silhouette costs more than losing detail
    assert f_s['silhouette'] < 1.0 and f_d['silhouette'] == 1.0
    assert lost_detail['wires'][0]['priority'] == 'SILHOUETTE'


def test_no_score_saturates():
    for name, (p, rev, m) in everything().items():
        for key in ('manufacturing', 'complexity', 'assembly'):
            assert 1.0 < score(m, key) < 99.0, (name, key, score(m, key))
        assert 0.0 < score(m, 'fidelity') <= 100.0
        for w in m['wires']:
            assert 0.0 < w['difficulty'] < 100.0 and 0.0 <= w['transfer_risk'] < 100.0, (name, w['id'])
        for h in m['hotspots']:
            assert scoring.MIN_SEVERITY <= h['severity'] < 100.0
        t = m['scores']['assembly']['minutes']
        assert 0 < t['low'] < t['high'] and m['scores']['assembly']['calibrated'] is False
    # an extreme pattern still stays inside the scale
    _, m = analyse(make('extreme', [zigzag(40, 0.9, 0.9, x0=10.0, y=46.0 + 1.0 * k) for k in range(30)]))
    assert 0.0 < score(m, 'manufacturing') < 40 and m['verdict']['decision'] == 'FIX FIRST'
    assert max(w['difficulty'] for w in m['wires']) < 100.0


def test_calibration_hook():
    p = p_clean()
    base = review.review_pattern(p).manufacturability['scores']['assembly']['minutes']
    more = review.review_pattern(p, calibration={'minutes_per_wire': 2.5}).manufacturability['scores']['assembly']['minutes']
    assert abs((more['nominal'] - base['nominal']) - 2.0 * len(p.wires)) < 1e-6
    dbl = review.review_pattern(p, calibration={'time_scale': 2.0}).manufacturability['scores']['assembly']['minutes']
    assert abs(dbl['nominal'] - 2 * base['nominal']) < 1e-6
    try:
        scoring.load_calibration(overrides={'no_such_constant': 1})
        raise AssertionError('unknown constant accepted')
    except KeyError:
        pass
    data = json.loads(scoring.CALIBRATION_FILE.read_text(encoding='utf-8'))
    assert set(scoring.DEFAULT_CALIBRATION) <= set(data) and any('21-wire, 471 mm' in s for s in data['_comment'])
    assert scoring.load_calibration()[0] == {k: float(data[k]) for k in scoring.DEFAULT_CALIBRATION}


def test_colour_ramp_reads_in_greyscale():
    lum = heatmap.ramp_luminance(np.linspace(0, 1, 101))
    assert np.all(np.diff(lum) < 0), 'the ramp must get darker all the way'
    assert lum[0] > 240 and lum[-1] < 60
    assert heatmap.ramp_luminance(heatmap._wire_t(0)) < 232        # the easiest wire is still visible on white


def test_report_json_and_artifacts(out_dir=None):
    tmp = Path(out_dir) if out_dir else Path(tempfile.mkdtemp(prefix='cloisonne review '))    # a path with a space
    for name, (p, rev, m) in everything().items():
        d = tmp / name
        package.write_reports(d, p, rev)
        man = package.write_manifest(d, p, rev)
        roles = {a['role'] for a in man['artifacts']}
        assert {'manufacturing-report', 'assembly-guide', 'heatmap', 'difficulty-map', 'report-text', 'report-data'} <= roles
        assert man['summary']['verdict'] == m['verdict']['decision'] and man['summary']['bench_minutes_calibrated'] is False
        js = json.loads((d / 'report.json').read_text(encoding='utf-8'))
        assert js['manufacturability']['ranking'] == m['ranking']
        assert set(js['manufacturability']['scores']) == {'manufacturing', 'fidelity', 'complexity', 'assembly'}
        txt = (d / 'report.txt').read_text(encoding='utf-8')
        assert txt.startswith('MANUFACTURABILITY SUMMARY') and 'VERDICT: ' + m['verdict']['decision'] in txt
        head = txt.split('=' * 100)[0].rstrip('\n').split('\n')
        assert len(head) <= 48, 'the summary must fit on one screen (%d lines)' % len(head)
        assert txt.split('=' * 100 + '\n\n', 1)[1] == review.report_text(p, rev, summary=False)
        md = (d / 'manufacturing_report.md').read_text(encoding='utf-8')
        assert '](heatmap.png)' in md and '](difficulty.png)' in md and 'PATTERN SCORES' in md
        g = (d / 'assembly_guide.md').read_text(encoding='utf-8')
        assert 'turn the whole stack over' in g and 'Drop-out test' in g
        for w in m['wires']:
            assert 'wire%d,' % w['no'] in g                    # every wire is in the loading order
        for f in ('heatmap.png', 'difficulty.png'):
            assert (d / f).stat().st_size > 5000
        heatmap.write_heatmap(d / 'heatmap_cv.png', p, rev, use_cv=True)          # the no-matplotlib fallback
        heatmap.write_difficulty(d / 'difficulty_cv.png', p, rev, use_cv=True)
        assert (d / 'heatmap_cv.png').stat().st_size > 5000 and (d / 'difficulty_cv.png').stat().st_size > 5000
        # the stored pattern reviews to the same numbers, and `review` rewrites the same report
        p2, origin = package.load_pattern_dir(d)
        assert origin == 'json'
        assert review.report_text(p2, review.review_pattern(p2)) == txt
    g = (tmp / 'confetti' / 'assembly_guide.md').read_text(encoding='utf-8')
    assert '**Tweezers-only (under 5 mm, 40):**' in g and '[LEANS, TWEEZERS]' in g
    g = (tmp / 'parallel' / 'assembly_guide.md').read_text(encoding='utf-8')
    assert 'Fix the pattern before cutting wire' in g and 'groove overlap' in g.split('## Loading the jig')[1]


def test_edited_pattern_is_scored_against_the_original():
    stored = p_clean()
    edited = make('clean', clean_wires()[:4])                 # two wires deleted in the SVG
    assert analyse(edited)[1]['scores']['fidelity']['score'] == 100.0      # on its own it looks perfect
    package.carry_reference(edited, stored)
    f = analyse(edited)[1]['scores']['fidelity']
    assert [d['kind'] for d in edited.dropped] == ['edited out', 'edited out']
    assert f['score'] < 85 and 'original trace' in f['basis'], f
    same = package.carry_reference(make('clean', clean_wires()), stored)
    assert not same.dropped and analyse(same)[1]['scores']['fidelity']['score'] == 100.0


def test_compare_table():
    A = everything()
    t = mfgreport.compare_text('clean', A['clean'][2], 'parallel', A['parallel'][2])
    line = [l for l in t.split('\n') if l.strip().startswith('manufacturing score')][0]
    assert line.rstrip().endswith('better'), line
    t = mfgreport.compare_text('parallel', A['parallel'][2], 'clean', A['clean'][2])
    line = [l for l in t.split('\n') if l.strip().startswith('manufacturing score')][0]
    assert line.rstrip().endswith('WORSE'), line
    assert 'FIX FIRST' in t and 'GO' in t


if __name__ == '__main__':
    keep = sys.argv[sys.argv.index('--write') + 1] if '--write' in sys.argv else None
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            if name == 'test_report_json_and_artifacts':
                fn(keep)
            else:
                fn()
            n += 1
            print('ok  ' + name)
    print('%d tests passed' % n)
