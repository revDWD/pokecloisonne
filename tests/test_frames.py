#!/usr/bin/env python3
"""Regression test of the Rev 2.1 frame geometry: frames are defined by intent.

    outer  = the card perimeter (outer face of the wire flush with the blank edge)
    middle = inset from the card EDGE to the wire centre-line
    window = a rectangle (default 47 x 36, centred in X, top 8 mm below the card top)

All geometry here is invented (a triangle, a stem and a box).   Run:  python3 tests/test_frames.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np                                             # noqa: E402

from cloisonne import cad, cli, pipeline, render, review       # noqa: E402
from cloisonne.model import (CardSpec, Pattern, PatternParams, WireSpec, frame_inside,   # noqa: E402
                             frame_issues, frame_outside)

DEFAULT_FRAMES = [[0.14, 0.14, 63.22, 88.62, 3.035], [3.861, 3.861, 55.778, 81.178, 0], [8.25, 44.9, 47, 36, 0]]
SCAD_LINE = 'frame_rects = [ [0.14,0.14,63.22,88.62,3.035], [3.861,3.861,55.778,81.178,0], [8.25,44.9,47,36,0] ];'


def close(a, b, tol=1e-9):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and bool(np.abs(a - b).max() <= tol)


def args(*argv):
    """PatternParams as the command line builds them (from-svg has no positional image check)."""
    return raw_args(*argv).resolved()


def raw_args(*argv):
    """... unresolved, as the commands hand them to the pipeline (Nones still mean "default")"""
    a = cli.build_parser().parse_args(['from-svg', 'x.svg', '--out', 'x'] + list(argv))
    return cli.params_from_args(a, 't')


def polys(P):
    """A triangle standing on the window's bottom frame, a stem and a box, placed from the window."""
    x, y, w, h = P.window
    return [np.array([[x + 4, y + 6], [x + 22, y + 26], [x + 42, y + 6]]),
            np.array([[x + 22, y + 26], [x + 22, y]]),
            np.array([[x + 12, y + 11], [x + 18, y + 11], [x + 18, y + 17], [x + 12, y + 17], [x + 12, y + 11]])]


def test_default_frames():
    P = PatternParams().resolved()
    assert P.card_size == (63.5, 88.9) and P.card_r == 3.175
    assert P.window == (8.25, 44.9, 47.0, 36.0)
    assert close(P.frames, DEFAULT_FRAMES), P.frames
    assert [d['role'] for d in P.frame_defs] == ['outer', 'middle', 'window']
    assert [d['rule'] for d in P.frame_defs] == ['perimeter', 'inset', 'rect']
    assert P.frame_defs[0]['inset'] == 0.0 and P.frame_defs[0]['wire_t'] == 0.28
    assert P.frame_defs[1]['inset'] == 3.861 and P.frame_defs[2]['top_below_card_top'] == 8.0
    assert P.frame_defs[2]['centred_x'] is True
    assert P.resolved() == P                                   # idempotent
    assert PatternParams.from_dict(json.loads(json.dumps(P.to_dict()))) == P
    assert frame_issues(P.card, P.wire) == []
    assert args().frames == P.frames and args().card.frame_defs == P.card.frame_defs   # the CLI defaults agree


def test_outer_loop_outside_is_the_card():
    P = PatternParams().resolved()
    ow, oh, orr = frame_outside(P.frames[0], P.wire_t)
    assert close([ow, oh, orr], [63.5, 88.9, 3.175]), (ow, oh, orr)
    assert close(frame_inside(P.frames[0], P.wire_t), [62.94, 88.34, 2.895])
    # ... for any card and any wire
    for w, h, r, t in ((63.5, 88.9, 3.175, 0.28), (63.0, 88.0, 3.0, 0.3), (70.0, 100.0, 4.0, 0.5), (50.8, 76.2, 2.0, 0.2)):
        Q = PatternParams(card=CardSpec(width=w, height=h, corner_r=r), wire=WireSpec(thickness=t)).resolved()
        assert close(frame_outside(Q.frames[0], t), [w, h, r]), (w, h, r, t, Q.frames[0])
        assert Q.frame_defs[0]['role'] == 'outer'


def test_scad_cut_list_and_report_text():
    P = PatternParams(name='frames').resolved()
    pat = pipeline.generate_pattern(polys(P), PatternParams(name='frames'))
    assert close(pat.frames, DEFAULT_FRAMES) and pat.frame_roles == ['outer', 'middle', 'window']
    scad = cad.pattern_scad(pat)
    assert SCAD_LINE in scad.split('\n'), scad[:400]
    assert 'pat_card_w = 63.5; pat_card_h = 88.9;' in scad
    rev = pipeline.review(pat)
    loops = rev.totals['frames']
    assert [q['role'] for q in loops] == ['outer', 'middle', 'window']
    assert close(loops[0]['outside'][:2], [63.5, 88.9]) and close(loops[0]['edge_gap'], [0, 0, 0, 0])
    cut = review.cut_list_text(pat, rev)
    outer = [l for l in cut.split('\n') if 'frame0 outer' in l]
    assert outer and 'OUTSIDE 63.50 x 88.90 mm (2.500 x 3.500 in)' in outer[0], outer
    assert 'OUTSIDE 56.06 x 81.46 mm (2.207 x 3.207 in)' in cut and 'OUTSIDE 47.28 x 36.28 mm' in cut
    assert cut.index('frame2 window') < cut.index('frame1 middle') < cut.index('wire0') < cut.index('frame0 outer')
    rep = review.report_text(pat, rev)
    assert 'frames derived from the card outline and the wire thickness' in rep
    assert 'perimeter: outer face flush with the blank edge' in rep and 'inset: wire centre-line 3.861 mm' in rep
    # pattern.json says which frame is which, and survives the round trip
    d = json.loads(json.dumps(pat.to_dict()))
    assert [(f['role'], f['rule']) for f in d['frame_defs']] == [('outer', 'perimeter'), ('middle', 'inset'), ('window', 'rect')]
    back = Pattern.from_dict(d)
    assert back.frame_defs == pat.frame_defs and cad.pattern_scad(back) == scad
    # a pre-2.1 pattern.json (no frame_defs) still loads; its frames are absolute rectangles
    old = json.loads(json.dumps(d))
    del old['frame_defs']
    old['params']['card'] = dict(width=63.0, height=88.0, corner_r=3.0, window=[8, 44, 47, 36],
                                 frames=[[2.5, 2.5, 58, 83, 2], [5, 5, 53, 78, 0], [8, 44, 47, 36, 0]])
    old['frames'] = old['params']['card']['frames']
    o = Pattern.from_dict(old)
    assert o.frame_roles == ['outer', 'middle', 'window'] and all(f['rule'] == 'explicit' for f in o.frame_defs)


def test_parameters_move_the_frames():
    base = args()
    # card size: outer follows the outline, middle keeps its inset, the window stays 47 x 36, centred, 8 below the top
    P = args('--card-w', '70', '--card-h', '100')
    assert close(P.frames, [[0.14, 0.14, 69.72, 99.72, 3.035], [3.861, 3.861, 62.278, 92.278, 0], [11.5, 56, 47, 36, 0]]), P.frames
    # wire thickness: only the perimeter loop moves (centre-line inset wire_t/2, radius card_r - wire_t/2)
    P = args('--wire-t', '0.4')
    assert close(P.frames[0], [0.2, 0.2, 63.1, 88.5, 2.975]) and P.frames[1:] == base.frames[1:]
    assert close(frame_outside(P.frames[0], 0.4), [63.5, 88.9, 3.175])
    # middle inset: only the middle frame moves
    P = args('--middle-inset', '4')
    assert close(P.frames[1], [4, 4, 55.5, 80.9, 0]) and P.frames[0] == base.frames[0] and P.frames[2] == base.frames[2]
    assert P.frame_defs[1]['inset'] == 4.0
    P = args('--middle-inset', '2.5', '--middle-radius', '1')
    assert close(P.frames[1], [2.5, 2.5, 58.5, 83.9, 1])
    P = args('--middle-inset', 'none')
    assert [d['role'] for d in P.frame_defs] == ['outer', 'window'] and len(P.frames) == 2
    # outer inset: the loop moves in from the edge, the radius shrinks with it
    P = args('--outer-inset', '0.2')
    assert close(P.frames[0], [0.34, 0.34, 62.82, 88.22, 2.835]) and P.frames[1:] == base.frames[1:]
    assert close(frame_outside(P.frames[0], 0.28)[:2], [63.1, 88.5])
    # corner radius
    assert close(args('--card-r', '2').frames[0], [0.14, 0.14, 63.22, 88.62, 1.86])
    # window: explicit rectangle, the other two frames do not move
    P = args('--window', '10,40,43,38')
    assert close(P.frames[2], [10, 40, 43, 38, 0]) and P.frames[:2] == base.frames[:2] and P.window == (10.0, 40.0, 43.0, 38.0)
    assert P.frame_defs[2]['centred_x'] is False
    # a window that leaves the middle frame is reported, not silently accepted
    P = args('--window', '2,44.9,47,36')
    assert any('window' in s for s in frame_issues(P.card, P.wire))


def test_frames_override():
    spec = '2.5,2.5,58.5,83.9,2;5,5,53.5,78.9;8.25,44.9,47,36'
    P = args('--frames', spec)
    assert close(P.frames, [[2.5, 2.5, 58.5, 83.9, 2], [5, 5, 53.5, 78.9, 0], [8.25, 44.9, 47, 36, 0]])
    assert [d['rule'] for d in P.frame_defs] == ['explicit'] * 3
    assert [d['role'] for d in P.frame_defs] == ['outer', 'middle', 'window']       # by size
    assert P.resolved() == P
    # the override is absolute: card size and wire thickness do not move it
    Q = args('--frames', spec, '--wire-t', '0.4', '--middle-inset', '9')
    assert Q.frames == P.frames
    # ... and the report says the outer frame is not on the perimeter
    assert any('not on the card perimeter' in s for s in frame_issues(P.card, P.wire))
    pat = pipeline.generate_pattern(polys(P), args('--frames', spec))
    assert close(pat.frames, P.frames) and 'frame_rects = [ [2.5,2.5,58.5,83.9,2], [5,5,53.5,78.9,0], [8.25,44.9,47,36,0] ];' in cad.pattern_scad(pat)
    assert any('not on the card perimeter' in w for w in pat.warnings)
    one = args('--frames', '8.25,44.9,47,36')
    assert [d['role'] for d in one.frame_defs] == ['window']


def test_from_svg_round_trip_keeps_roles():
    for extra in ((), ('--wire-t', '0.25', '--card-r', '3'), ('--middle-inset', 'none'), ('--outer-inset', '0.15')):
        P0 = args(*extra)
        pat = pipeline.generate_pattern(polys(P0), args(*extra))
        svg = render.master_svg(pat)
        assert 'id="frame_outer" data-role="outer"' in svg and 'data-role="window"' in svg
        raw = pipeline.load_svg(svg.encode('utf-8'), 'rt.svg')
        assert close(raw.card_size, (63.5, 88.9))
        assert raw.frame_roles == pat.frame_roles, (raw.frame_roles, pat.frame_roles)
        pat2 = pipeline.generate_pattern(raw, raw_args(*extra))     # the SVG's frame layer wins over the frame options
        assert close(pat2.frames, pat.frames, 1e-6), (pat2.frames, pat.frames)
        assert pat2.frame_roles == pat.frame_roles
        assert all(d['rule'] == 'svg' for d in pat2.frame_defs)
        assert close(pat2.params.window, pat.params.window, 1e-6)
        assert len(pat2.wires) == len(pat.wires)
        a, b = cad.pattern_scad(pat), cad.pattern_scad(pat2)
        line = lambda s: [l for l in s.split('\n') if l.startswith('frame_rects')][0]
        assert line(a) == line(b), (line(a), line(b))
    # through files, with the command line
    with tempfile.TemporaryDirectory(prefix='cloisonne frames ') as tmp:
        tmp = Path(tmp)
        pat = pipeline.generate_pattern(polys(args()), args())
        (tmp / 'a').mkdir()
        render.write_master_svg(tmp / 'a' / 'master_pattern.svg', pat)
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            rc = cli.main(['from-svg', str(tmp / 'a' / 'master_pattern.svg'), '--out', str(tmp / 'b'), '--name', 'rt'])
        assert rc == 0
        assert SCAD_LINE in (tmp / 'b' / 'pattern_data.scad').read_text().split('\n')
        d = json.loads((tmp / 'b' / 'pattern.json').read_text())
        assert [f['role'] for f in d['frame_defs']] == ['outer', 'middle', 'window']
    # an SVG whose frame layer has no roles (made before Rev 2.1, or redrawn by hand): roles by size
    svg = render.master_svg(pat).replace('id="frame_outer" data-role="outer" ', '').replace(
        'id="frame_middle" data-role="middle" ', '').replace('id="frame_window" data-role="window" ', '')
    raw = pipeline.load_svg(svg.encode('utf-8'), 'old.svg')
    assert raw.frame_roles == ['', '', '']
    assert pipeline.generate_pattern(raw, raw_args()).frame_roles == ['outer', 'middle', 'window']


def test_template_and_previews_show_card_and_outer_wire():
    pat = pipeline.generate_pattern(polys(args()), args())
    t = render.template_svg(pat)
    assert t.count('stroke="%s" stroke-width="0.08"' % render.CARD_EDGE) == 2          # blank outline, front + mirrored
    assert t.count('<rect x="0.14" y="0.14" width="63.22" height="88.62" rx="3.035" ry="3.035"/>') == 2
    assert t.index('<rect x="0.14"') < t.index('stroke-width="0.08"')                    # outline drawn over the wire
    assert 'Card 63.5 x 88.9 mm' in t and '63.5 x 88.9 mm over its outside faces' in t
    m = render.master_svg(pat)
    assert m.index('id="guide"') > m.index('id="art"') and 'width="63.5mm" height="88.9mm"' in m
    assert '<rect x="0" y="0" width="63.5" height="88.9" rx="3.175" ry="3.175"/>' in render.laser_svg(pat)


if __name__ == '__main__':
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            n += 1
            print('ok  %s' % name)
    print('%d tests passed' % n)
