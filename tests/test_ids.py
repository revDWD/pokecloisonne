#!/usr/bin/env python3
"""Stable wire / frame identities (M1): ids survive an SVG round trip and the removal of an unrelated wire.
Run:  python3 tests/test_ids.py"""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cloisonne import pipeline                                  # noqa: E402
from cloisonne.demo import make_demo_image                       # noqa: E402
from cloisonne.model import Pattern, PatternParams               # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix='cmp_ids_'))


def demo_run():
    import cv2
    from dataclasses import replace
    from cloisonne.analysis import analyse_image
    P = PatternParams(name='demo').resolved()
    img, box = make_demo_image(P.card_size, P.window)
    P = replace(P, art_box=list(box))
    raw = analyse_image(img, P, 'demo_outline.png')
    return pipeline.run_from_raw(raw, P, TMP / 'demo')


def test_fresh_ids_and_frame_ids():
    res = demo_run()
    pat = res.pattern
    assert pat.wire_ids == ['w%03d' % (i + 1) for i in range(len(pat.wires))]
    assert pat.frame_ids == ['f_outer', 'f_middle', 'f_window']
    d = json.loads((TMP / 'demo' / 'pattern.json').read_text())
    assert d['wire_ids'] == pat.wire_ids and d['frame_ids'] == pat.frame_ids
    assert Pattern.from_dict(d).wire_ids == pat.wire_ids
    svg = (TMP / 'demo' / 'master_pattern.svg').read_text()
    assert re.findall(r'<path id="(w\d+)"', svg) == pat.wire_ids


def test_round_trip_and_removal_keep_ids():
    pat = demo_run().pattern
    svg = (TMP / 'demo' / 'master_pattern.svg').read_text()
    P = PatternParams(name='demo', tol=0.05)
    again = pipeline.generate_pattern(pipeline.load_svg((TMP / 'demo' / 'master_pattern.svg')), P)
    assert again.wire_ids == pat.wire_ids
    victim = pat.wire_ids[4]
    edited = re.sub(r'\s*<path id="%s"[^>]*/>' % victim, '', svg)
    assert edited != svg
    (TMP / 'edit.svg').write_text(edited)
    new = pipeline.generate_pattern(pipeline.load_svg(TMP / 'edit.svg'), P)
    assert new.wire_ids == [i for i in pat.wire_ids if i != victim]
    # the display number of an untouched wire does not move
    assert new.wire_no(new.wire_ids.index('w010')) == 10
    # ids are carried from the stored pattern too, when the SVG has lost them
    plain = re.sub(r'<path id="w\d+"', '<path', edited)
    (TMP / 'plain.svg').write_text(plain)
    new2 = pipeline.generate_pattern(pipeline.load_svg(TMP / 'plain.svg'), P, reference=pat)
    assert new2.wire_ids == new.wire_ids
    # a wire drawn later gets a number that was never used, not the freed one
    assert new2.next_wire_id > len(pat.wires)


if __name__ == '__main__':
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            print('ok ', name)
            n += 1
    print('%d tests passed' % n)
