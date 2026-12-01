#!/usr/bin/env python3
"""The design graph (cloisonne/design.py): cells, walls, junctions derived from a Pattern.

Checked on the demo pattern and on two invented patterns (a floating loop; a tee with a dangling stub):
cell count equals the review's, every wall has two sides, Euler's formula holds, the cell areas add up to
the outer frame, ids are the same on a second run and after a JSON round trip, and the query helpers agree
with each other.  Run:  python3 tests/test_design.py
"""
import json
import os
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import numpy as np                                              # noqa: E402
from shapely.geometry import Polygon                            # noqa: E402
from cloisonne import design, pipeline                          # noqa: E402
from cloisonne.geom import rounded_rect                         # noqa: E402
from cloisonne.model import Pattern, PatternParams              # noqa: E402
from test_review import make, hill, ring, arc, X0, Y0, WW, WH    # noqa: E402


def demo_pattern():
    import tempfile
    from dataclasses import replace
    from cloisonne.analysis import analyse_image
    from cloisonne.demo import make_demo_image
    P = PatternParams(name='demo').resolved()
    img, box = make_demo_image(P.card_size, P.window)
    P = replace(P, art_box=list(box))
    raw = analyse_image(img, P, 'demo_outline.png')
    return pipeline.run_from_raw(raw, P, Path(tempfile.mkdtemp(prefix='cmp_design_'))).pattern


def loop_pattern():
    return make('loop', [hill(60, 3), ring(30, 70, 6, 5), ring(20, 52, 4, 3)])


def tee_pattern():
    v = np.array([[30.0, Y0], [30.0, Y0 + WH]])
    h = np.array([[X0, 62.0], [30.0, 62.0]])
    stub = np.array([[45.0, 50.0], [45.0, 56.0]])
    return make('tee', [v, h, stub])


def check(pat):
    rev = pipeline.review(pat)
    d = design.build_design(pat)
    assert len(d.cells) == len(rev.cells), (len(d.cells), len(rev.cells))
    ids = {c['id'] for c in d.cells} | {design.OUTSIDE}
    for w in d.walls:
        assert len(w['sides']) == 2 and all(s in ids for s in w['sides']), w['id']
        assert len(w['junctions']) == 2 and all(j in d._j for j in w['junctions'])
        assert (w['kind'] == 'frame') == bool(w['frames']) or not w['frames']
    e = d.euler()
    assert e['ok'], e
    outer = Polygon(rounded_rect(*pat.frames[0]))
    assert abs(sum(c['area'] for c in d.cells) - outer.area) < 0.1, 'cell areas must tile the outer frame'
    # second run, and a pattern.json round trip, give identical ids and geometry
    assert design.build_design(pat).to_dict() == d.to_dict()
    again = Pattern.from_dict(json.loads(json.dumps(pat.to_dict())))
    assert design.build_design(again).to_dict() == d.to_dict()
    # to_dict / from_dict
    back = design.Design.from_dict(json.loads(json.dumps(d.to_dict())))
    assert back.to_dict() == d.to_dict()
    # queries agree
    for c in d.cells:
        for wid in d.walls_of(c['id']):
            assert c['id'] in d.cells_of(wid)
        for n in d.neighbours(c['id']):
            assert c['id'] in d.neighbours(n)
    for w in d.walls:
        m = d.would_merge(w['id'])
        a, b = w['sides']
        if w['kind'] == 'wire' and a != b and design.OUTSIDE not in (a, b):
            assert m['possible'] and abs(m['area'] - (d.cell(a)['area'] + d.cell(b)['area'])) < 1e-3
        else:
            assert not m['possible'] and m['reason']
    return d


def test_demo():
    d = check(demo_pattern())
    assert len(d.cells) == 18 and any(w['dangling'] for w in d.walls)
    assert {w['frames'][0] for w in d.walls if w['kind'] == 'frame'} <= {'f_outer', 'f_middle', 'f_window'}
    assert any(c['frame_only'] for c in d.cells) and any(c['art'] for c in d.cells)


def test_floating_loops():
    d = check(loop_pattern())
    # the loops inside a cell give a cell with a hole; both loops are closed walls with two different sides
    assert any(len(c['polygon']) > 1 for c in d.cells)
    rings = [w for w in d.walls if w['kind'] == 'wire' and w['junctions'][0] == w['junctions'][1]]
    assert len(rings) == 2 and all(w['sides'][0] != w['sides'][1] for w in rings)
    assert d.euler()['C'] >= 3


def test_tee_and_stub():
    d = check(tee_pattern())
    stubs = [w for w in d.walls if w['dangling']]
    assert len(stubs) == 1 and stubs[0]['wires'] == ['w003']
    assert d.would_merge(stubs[0]['id'])['possible'] is False
    tee = [j for j in d.junctions if j['degree'] == 3 and j['kind'] == 'junction']
    assert tee, 'a tee junction exists'


if __name__ == '__main__':
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            print('ok ', name)
            n += 1
    print('%d tests passed' % n)
