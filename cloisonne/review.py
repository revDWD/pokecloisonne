"""Manufacturability review: everything that *measures* a Pattern.

    rev  = review_pattern(pattern)          # -> model.Review (numbers only, JSON via to_dict())
    text = report_text(pattern, rev)        # report.txt
    text = cut_list_text(pattern, rev)      # cut_list.txt

review_pattern() also runs the manufacturability analysis engine (scoring.analyse) and stores its
result in Review.manufacturability: per-wire metrics and difficulty, the four pattern scores, the
ranked hotspots and the go / fix-first verdict.  The formulas are in the docstring of scoring.py.
Texts for it: mfgreport.summary_lines (top of report.txt), mfgreport.report_md, guide.assembly_guide_md.

Measurement (review_pattern and the helpers above it) and text rendering (the two *_text
functions) are separate on purpose: a service returns Review.to_dict(), the CLI prints text.
"""
import math

import numpy as np
from shapely.geometry import LineString, Point
from shapely.ops import unary_union
import shapely

from .model import MM_PER_IN, Review, fnum, frame_edge_insets, frame_inside, frame_outside, frame_summary
from . import mfgreport, scoring
from .geom import (Net, analyse_wires, faces_of, find_kinks, is_ring, key, parallel_stats, plen,
                   rounded_rect, turn_angles)


# --------------------------------------------------------------------------
# measurement
# --------------------------------------------------------------------------
def count_crossings(wires):
    """Places where two output wires cross other than by one ending on the other, plus wires that
    touch themselves. Must be zero: wire standing on edge cannot cross."""
    L = [LineString(w) for w in wires]
    bad = []
    if not L:
        return bad
    tree = shapely.STRtree(L)
    for i, a in enumerate(L):
        if not a.is_simple:
            bad.append((i, i, tuple(wires[i].mean(axis=0))))
        for j in tree.query(a):
            j = int(j)
            if j <= i or not a.intersects(L[j]):
                continue
            x = a.intersection(L[j])
            for q in getattr(x, 'geoms', [x]):
                c = q.representative_point()
                ei = min(c.distance(Point(wires[i][0])), c.distance(Point(wires[i][-1])))
                ej = min(c.distance(Point(wires[j][0])), c.distance(Point(wires[j][-1])))
                if q.geom_type != 'Point' or (ei > 0.3 and ej > 0.3):
                    bad.append((i, j, (c.x, c.y)))
    return bad


def wire_difficulty(w, P):
    th, _ = turn_angles(w)
    bends = np.nonzero(th > math.radians(P.pin_angle))[0]
    kinks = len(find_kinks([w], P))
    legs = np.hypot(*(np.diff(w[bends], axis=0).T)) if len(bends) > 1 else np.array([])
    short = int((legs < 1.5).sum())
    score = len(bends) + 2 * kinks + 2 * short + (1 if is_ring(w) else 0) + plen(w) / 40
    return score, len(bends), kinks, short


def difficulty_class(score):
    return 'easy' if score < 4 else 'moderate' if score < 9 else 'hard'


def frame_loop_table(pattern, frame_lens=None):
    """One dict per frame loop for the cut list (Rev 2.1): id, role, rule, formed length (centre-line),
    outside = [w, h, corner_r] over the outer faces of the wire, inside = the opening = the mandrel,
    edge_gap = card edge -> outer face on the [left, bottom, right, top] sides, joint = suggested butt joint."""
    P = pattern.params
    W, H = P.card_size
    t = P.wire_t
    out = []
    for n, (r, d) in enumerate(zip(pattern.frames, pattern.frame_defs)):
        role = d['role']
        # joints: on a straight run, staggered between loops, clear of the bottom-edge datum pad (centre) and
        # of the corners; the window loop's joint goes on its top edge (art butts its sides and bottom)
        if role == 'window':
            joint, where = (r[0] + r[2] / 2.0, r[1] + r[3]), 'top edge, mid-span'
        elif role == 'middle':
            joint, where = (r[0] + 0.25 * r[2], r[1]), 'bottom edge, a quarter of the way from the left'
        else:
            joint, where = (r[0] + 0.75 * r[2], r[1]), 'bottom edge, three quarters of the way from the left'
        out.append(dict(
            id=n, role=role, rule=d['rule'],
            length=float(frame_lens[n] if frame_lens is not None else plen(rounded_rect(*r, seg=24))),
            centre=[float(r[2]), float(r[3]), float(r[4])],
            outside=[float(v) for v in frame_outside(r, t)], inside=[float(v) for v in frame_inside(r, t)],
            edge_gap=[float(v) for v in frame_edge_insets(r, W, H, t, face=True)],
            joint=[float(joint[0]), float(joint[1])], joint_where=where))
    return out


def frame_loop_lines(loops, indent='          '):
    """Cut-list text for the frame loops: formed length and OUTSIDE dimensions in mm and inches."""
    o = []
    for q in loops:
        ow, oh, orr = q['outside']
        iw, ih, ir = q['inside']
        o.append('%sframe%d %-6s formed length %.1f mm   OUTSIDE %.2f x %.2f mm (%.3f x %.3f in), outside corner r %s'
                 % (indent, q['id'], q['role'], q['length'], ow, oh, ow / MM_PER_IN, oh / MM_PER_IN, fnum(orr, 3)))
        o.append('%s              mandrel = inside of the loop %.2f x %.2f mm, corner r %s; centre-line %s x %s r %s; '
                 'butt joint: %s' % (indent, iw, ih, fnum(ir, 3), fnum(q['centre'][0], 3), fnum(q['centre'][1], 3),
                                     fnum(q['centre'][2], 3), q['joint_where']))
        if q['role'] == 'outer':
            g = q['edge_gap']
            if max(abs(v) for v in g) < 5e-3:
                o.append('%s              outside = the blank: outer face flush with the blank edge on all four sides' % indent)
            else:
                o.append('%s              outer face is L %.2f  B %.2f  R %.2f  T %.2f mm inside the blank edge'
                         % ((indent,) + tuple(g)))
    return o


LOAD_ORDER = ('window', 'middle', 'frame', 'outer')   # jig loading order of the frame loops


def frame_load_order(loops):
    """Frame loops in jig loading order: the window frame first (art butts it), the perimeter loop last."""
    return sorted(loops, key=lambda q: (LOAD_ORDER.index(q['role']) if q['role'] in LOAD_ORDER else 2, q['id']))


def review_pattern(pattern, calibration=None):
    """Measure a Pattern: cells, gaps, lands, kinks, crossings, cut list, forming difficulty, and
    the manufacturability analysis (Review.manufacturability).
    calibration: optional overrides of the bench-time constants, e.g. {'minutes_per_wire': 0.8}."""
    P = pattern.params
    final = pattern.wires
    frame_rects = pattern.frames
    net2 = Net(frame_rects)
    net2.renode(final)
    faces = faces_of(net2)
    art_union = unary_union([LineString(w) for w in final]).buffer(5e-3) if final else None
    cells = [dict(area=float(f.area), at=(float(f.centroid.x), float(f.centroid.y)),
                  art=bool(art_union is not None and f.exterior.intersects(art_union))) for f in faces]
    st = parallel_stats(net2, P)
    gaps = [s for s in st if s['n'] >= 3]
    min_gap = min(gaps, key=lambda s: s['min_d']) if gaps else None
    thin = sorted((t for s in st for t in s['thin']), key=lambda t: t[0])
    lands = []
    for d, pt in thin:                                   # one entry per place, narrowest first
        if all(np.hypot(pt[0] - q[1][0], pt[1] - q[1][1]) > 1.5 for q in lands):
            lands.append((d - P.slot_w, pt))
    deg2 = net2.degrees()
    open_ends = sum(1 for a in net2.art if not is_ring(a) for p in (a[0], a[-1]) if deg2[key(p)] == 1)
    kinks = find_kinks(final, P)
    info = analyse_wires(final, frame_rects, P)
    tally = {'easy': 0, 'moderate': 0, 'hard': 0}
    bends = kk = shorts = 0
    for q, w in zip(info, final):
        s, b, k, sh = wire_difficulty(w, P)
        q.update(score=float(s), kinks=int(k), short_legs=int(sh), difficulty=difficulty_class(s),
                 wire_id=pattern.wire_id(q['id']), no=pattern.wire_no(q['id']))
        tally[q['difficulty']] += 1
        bends += b
        kk += k
        shorts += sh
    L = sum(plen(w) for w in final)
    minutes = 0.5 * len(final) + 0.25 * bends + 0.5 * kk + 0.5 * shorts + L / 60.0
    overall = 'hard' if (tally['hard'] > max(2, len(final) // 4)) else 'moderate' if (tally['hard'] or tally['moderate'] > len(final) // 3) else 'easy'
    frame_lens = [plen(rounded_rect(*r, seg=24)) for r in frame_rects]
    frame_loops = frame_loop_table(pattern, frame_lens)
    has_gap = min_gap is not None and bool(np.isfinite(min_gap['min_d']))
    rev = Review(
        cells=cells,
        min_gap=float(min_gap['min_d']) if has_gap else None,
        min_gap_at=(float(min_gap['min_pt'][0]), float(min_gap['min_pt'][1])) if has_gap else None,
        lands=[dict(land=float(land), at=pt) for land, pt in lands],
        close_len=sum(s['close_len'] for s in st), open_ends=open_ends, kinks=kinks,
        crossings=[dict(a=a, b=b, at=(float(c[0]), float(c[1]))) for a, b, c in count_crossings(final)],
        wires=info,
        difficulty=dict(overall=overall, tally=tally, bends=int(bends), kinks=int(kk), short_legs=int(shorts),
                        minutes=float(minutes)),
        totals=dict(art_len=L, frame_len=sum(frame_lens), frame_lens=frame_lens, frames=frame_loops,
                    points=sum(len(w) for w in final), closed=sum(1 for w in final if is_ring(w))))
    rev.manufacturability = scoring.analyse(pattern, rev, calibration=calibration)
    return rev


# --------------------------------------------------------------------------
# text rendering
# --------------------------------------------------------------------------
def report_text(pattern, review, summary=True):
    """The text of report.txt for a Pattern and its Review: the one-screen MANUFACTURABILITY
    SUMMARY first (summary=False leaves it out), then the detailed measurements."""
    pat, rev = pattern, review
    P, S, T = pat.params, pat.stats, rev.totals
    nW, closed = len(rev.wires), T['closed']
    ac = rev.art_cells
    o = mfgreport.summary_lines(pattern, review) if summary else []
    o.append('Cloisonne Master Pattern report - "%s"' % P.name)
    o.append('source: %s' % pat.source)
    o.append('card %s x %s mm (%.3f x %.3f in), corner r %s, wire %s mm thick; frames: %s'
             % (fnum(P.card_size[0], 3), fnum(P.card_size[1], 3), P.card_size[0] / MM_PER_IN, P.card_size[1] / MM_PER_IN,
                fnum(P.card_r, 3), fnum(P.wire_t), '; '.join(','.join(fnum(v, 3) for v in r) for r in pat.frames)))
    by_intent = all(d['rule'] in ('perimeter', 'inset', 'rect') for d in pat.frame_defs)
    o.append('%s (centre-line rectangles x,y,w,h,r):'
             % ('frames derived from the card outline and the wire thickness' if by_intent else
                'frames read from the SVG "frame" layer, as drawn there' if all(d['rule'] == 'svg' for d in pat.frame_defs)
                else 'frames NOT derived from the card: absolute rectangles, taken as given'))
    o += ['  ' + ln for ln in frame_summary(P.card, P.wire_t)]
    o.append('settings: tol %.3f (used %.3f)  min-len %.2f  min-cell %.2f  snap %.2f  frame-snap %.2f  min-gap %.2f  '
             'min-radius %.2f  smooth %s' % (P.tol, S['tol_used'], P.min_len, P.min_cell, P.snap, P.frame_snap, P.min_gap,
                                              P.min_radius, 'on' if P.smooth else 'off'))
    o.append('')
    loss = 100.0 - S['kept_pct']
    # Rev 2.1: plain length counts clutter-like detail the same as the silhouette.  When the share kept
    # weighted by priority class is high, the plain figure is given without the heavy-loss warning.
    wk = (getattr(pat, 'priority', None) or {}).get('weighted_kept_pct')
    if wk is not None and wk >= 85.0:
        o.append('%.0f %% of line length kept (%.0f %% weighted by priority)  (%.0f of %.0f mm; %d items dropped or changed)'
                 % (S['kept_pct'], wk, S['kept_len'], S['drawn_len'], len(pat.dropped)))
        loss = 0.0
    else:
        o.append('KEPT %.0f %% OF DRAWN LINE LENGTH  (%.0f of %.0f mm; %d items dropped or changed)'
                 % (S['kept_pct'], S['kept_len'], S['drawn_len'], len(pat.dropped)))
    if loss > 25:
        o.append('  ** WARNING: more than a quarter of the drawing did not survive. This card is small: **')
        o.append('     - a cell must be at least %.1f mm2 (about %.1f mm across) to be filled' % (P.min_cell, math.sqrt(P.min_cell) * 1.15))
        o.append('     - a wire must be at least %.1f mm long to be formed and placed' % P.min_len)
        o.append('     - lines must be at least %.2f mm apart (groove %.2f + printable land %.2f)'
                 % (P.min_gap, P.slot_w, P.min_gap - P.slot_w))
        o.append('     Simplify the drawing, draw the details larger, or use a bigger art window (--window, --frames).')
        o.append('     Everything removed is listed below and drawn red in preview.png.')
    o.append('')
    o.append('COUNTS')
    o.append('  art wires                 : %d  (%d closed loops, %d open)' % (nW, closed, nW - closed))
    o.append('  total art wire length     : %.1f mm' % T['art_len'])
    o.append('  frame wire length         : %.1f mm (%d rectangles, made on mandrels)'
             % (T['frame_len'], len(pat.frames)))
    for q in T.get('frames') or frame_loop_table(pat):
        o.append('      frame%d %-6s %.1f mm, outside %.2f x %.2f mm (%.3f x %.3f in)'
                 % (q['id'], q['role'], q['length'], q['outside'][0], q['outside'][1],
                    q['outside'][0] / MM_PER_IN, q['outside'][1] / MM_PER_IN))
    o.append('  points                    : %d  (budget %d)' % (T['points'], P.max_points))
    o.append('  closed cells (art)        : %d  bounded by at least one art wire' % len(ac))
    o.append('  closed cells (all)        : %d  including frame-only bands' % len(rev.cells))
    if ac:
        s = min(ac, key=lambda c: c['area'])
        o.append('  smallest art cell         : %.2f mm2 at (%.1f, %.1f)  [min-cell %.2f]'
                 % (s['area'], s['at'][0], s['at'][1], P.min_cell))
    else:
        o.append('  smallest art cell         : n/a')
    mg = rev.min_gap
    if mg is not None:
        o.append('  min gap found             : %.2f mm at (%.1f, %.1f)  [min-gap %.2f; measured away from junctions]%s'
                 % (mg, rev.min_gap_at[0], rev.min_gap_at[1], P.min_gap,
                    '  ** below min-gap **' if mg < P.min_gap else ''))
    else:
        o.append('  min gap found             : n/a (no wire long enough to measure)')
    o.append('  wire closer than min-gap  : %.1f mm of parallel run remaining' % rev.close_len)
    lands = rev.lands
    if mg is not None:
        o.append('  minimum land between grooves: %.2f mm for slot width %.2f  [needs >= %.2f; junction zones excluded]%s'
                 % (mg - P.slot_w, P.slot_w, P.min_land, '' if not lands else '  ** %d place(s) too thin **' % len(lands)))
        for q in lands[:12]:
            o.append('      land %.2f mm at (%.1f, %.1f)' % (q['land'], q['at'][0], q['at'][1]))
    o.append('  crossings resolved        : %d junction(s) where one wire runs through and the others end; '
             '%d self-touching wire(s) split; crossings remaining: %d%s'
             % (S['crossings_split'], S['self_splits'], len(rev.crossings),
                '' if not rev.crossings else '  ** ' + '; '.join('wire%d x wire%d at (%.1f, %.1f)' % (pat.wire_no(c['a']), pat.wire_no(c['b']), c['at'][0], c['at'][1])
                                                                 for c in rev.crossings[:6]) + ' **'))
    o.append('  kinks tighter than R%.2f   : %d  (vertex bend radius < min-radius, or a single turn > %d deg)'
             % (P.min_radius, len(rev.kinks), P.kink_angle))
    o.append('  free wire ends            : %d  (ends not touching another wire or the frame)' % rev.open_ends)
    o.append('  forming pins              : %d  (%d bends > %d deg found; %d skipped: spacing < %.1f mm or cap %d; tangent offset)'
             % (len(pat.pins), S['pin_cands'], P.pin_angle, S['pin_skipped'], P.pin_spacing, P.max_pins))
    o.append('  ends snapped closed       : %d  (%d to frame, %d to wire); junctions merged: %d; '
             'outlined strokes collapsed: %d'
             % (len(pat.snapped), sum(1 for s in pat.snapped if s['to'] == 'frame'),
                sum(1 for s in pat.snapped if s['to'] == 'wire'), S['merged_junctions'], S['collapsed']))
    if S['nudged']:
        o.append('  junction vertices nudged  : %d  (< 0.3 mm from a neighbour; removed to keep point spacing)' % S['nudged'])
    o.append('')
    info = rev.wires
    lean = [q for q in info if q['kind'] == 'straight']
    allow = P.wire_t / 2 + 0.1
    o.append('CUT LIST SUMMARY (full table in cut_list.txt; wire IDs are drawn on preview.png and template_print.svg)')
    for k in ('closed loop', 'bent', 'straight'):
        qs = [q for q in info if q['kind'] == k]
        o.append('  %-11s : %2d wires, cut length %.1f mm' % (k, len(qs), sum(q['cut'] for q in qs)))
    o.append('  cut length = formed length - %.2f mm for each end that butts a frame or another wire (%d butted ends)'
             % (allow, sum(q['n_butt'] for q in info)))
    o.append('  loading order: 1) window and middle frame loops  2) wires that others butt against / free-standing  '
             '3) stems  4) the outer (perimeter) loop last')
    o.append('  straight - will lean; add a slight bow or support with tweezers: %d wires, %.1f mm total'
             % (len(lean), sum(q['length'] for q in lean)))
    if lean:
        o.append('      ' + ', '.join('wire%d (%.1f)' % (q['no'], q['length']) for q in lean))
    o.append('')
    d = pat.dropped
    o.append('DROPPED / CHANGED GEOMETRY (%d items; shown faint red in preview.png)' % len(d))
    kinds = {}
    for it in d:
        kinds[it['kind']] = kinds.get(it['kind'], 0) + 1
    o.append('  by type: ' + (', '.join('%s x%d' % kv for kv in sorted(kinds.items())) or 'none'))
    for i, it in enumerate(d, 1):
        o.append('  %2d. %-13s at (%5.1f, %5.1f)  len %5.2f mm  - %s' % (i, it['kind'], it['at'][0], it['at'][1],
                                                                       plen(it['pts']), it['why']))
    o.append('')
    if pat.notes or pat.warnings:
        o.append('NOTES')
        o += ['  - ' + n for n in pat.notes]
        o += ['  ! ' + n for n in pat.warnings]
        o.append('')
    o.append('HAND-FORMING DIFFICULTY (heuristic estimate, not a measurement)')
    D = rev.difficulty
    tally, minutes = D['tally'], D['minutes']
    o.append('  overall: %s   wires easy/moderate/hard: %d/%d/%d' % (D['overall'].upper(), tally['easy'], tally['moderate'], tally['hard']))
    o.append('  %d bends > %d deg, %d kinks, %d legs shorter than 1.5 mm between bends'
             % (D['bends'], P.pin_angle, D['kinks'], D['short_legs']))
    o.append('  rough bench time for the art wires: %.0f-%.0f min (0.5 min/wire + 15 s/bend + 30 s/kink or short leg)'
             % (minutes * 0.8, minutes * 1.5))
    o.append('  hardest wires:')
    for q in sorted(rev.wires, key=lambda q: -q['score'])[:6]:
        o.append('    wire%-3d %-8s score %4.1f  len %5.1f mm  %2d bends  %2d kinks  %d short legs  %s  near (%.1f, %.1f)'
                 % (q['no'], q['difficulty'], q['score'], q['length'], q['bends'], q['kinks'], q['short_legs'],
                    'closed' if q['closed'] else 'open', q['at'][0], q['at'][1]))
    o.append('')
    return '\n'.join(o)


def cut_list_text(pattern, review):
    """The text of cut_list.txt for a Pattern and its Review."""
    P = pattern.params
    info = review.wires
    frame_lens = review.totals['frame_lens']
    allow = P.wire_t / 2 + 0.1
    o = ['CUT LIST - "%s"   (wire %s mm thick; all lengths in mm)' % (P.name, fnum(P.wire_t)),
         'wireN is the id wNNN (stable: see pattern.json "wire_ids"); the numbers match preview.png / template_print.svg and',
         '<path id="wNNN"> in master_pattern.svg.  pattern_data.scad lists the wires in pattern.json order (0-based).',
         'formed = centre-line length.  cut = formed - %.2f (= wire_t/2 + 0.1) for every end that butts a frame or wire.' % allow,
         'Closed loops: cut to the formed length, close the seam yourself. Cut slightly long and trim to the template.',
         '']
    endtxt = lambda e: 'frame' if e[0] == 'frame' else ('free' if e[0] == 'free' else 'wire%d%s' % (pattern.wire_no(e[1]), '' if e[2] else ' (end to end)'))
    hdr = '  load   ID      type          formed     cut   bends   start -> end                    near (x, y)'
    o.append('LOADING ORDER')
    loops = review.totals.get('frames') or frame_loop_table(pattern, frame_lens)
    last = [q for q in loops if q['role'] == 'outer']
    first = [q for q in frame_load_order(loops) if q['role'] != 'outer']
    o.append('  step 1: frame loops, formed on the mandrels (formed length = centre-line; cut 2-3 mm long, trim at the joint).')
    o.append('          OUTSIDE = over the outer faces of the wire (check with calipers); the mandrel is the INSIDE.')
    o += frame_loop_lines(first)
    if last:
        o.append('          (the outer loop is formed now too, but loaded LAST: see the last step)')
    groups = {}
    for q in sorted(info, key=lambda q: q['order']):
        groups.setdefault(q['depth'], []).append(q)
    for step, dpt in enumerate(sorted(groups), 2):
        o.append('')
        o.append('  step %d: %s' % (step, 'wires that nothing else has to be in place for (through-wires, loops, free pieces)'
                                    if dpt == 0 else 'stems that butt against wires already placed (level %d)' % dpt))
        o.append(hdr)
        for q in groups[dpt]:
            ends = 'seam' if q['closed'] else '%s -> %s' % (endtxt(q['ends'][0]), endtxt(q['ends'][1]))
            note = '   LEANS: bow slightly or hold with tweezers' if q['kind'] == 'straight' else ''
            o.append('  %4d   wire%-3d %-12s %7.1f %7.1f   %3d     %-30s  (%.1f, %.1f)%s'
                     % (q['order'], q['no'], q['kind'], q['length'], q['cut'], q['bends'], ends, q['at'][0], q['at'][1], note))
    if last:
        o.append('')
        o.append('  last step: the outer (perimeter) loop. Its outer face lies on the blank edge: it has no groove wall')
        o.append('          outside it and nothing butts against it, so it goes in after everything else.')
        o += frame_loop_lines(last)
    o.append('')
    lean = [q for q in info if q['kind'] == 'straight']
    o.append('TOTALS')
    o.append('  art wire to cut : %.1f mm in %d pieces (formed length %.1f mm)'
             % (sum(q['cut'] for q in info), len(info), sum(q['length'] for q in info)))
    o.append('  frame wire      : %.1f mm in %d loops (%s)'
             % (review.totals['frame_len'], len(pattern.frames),
                ', '.join('%s %.1f' % (q['role'], q['length']) for q in loops)))
    o.append('  straight - will lean; add a slight bow or support with tweezers: %d wires, %.1f mm total'
             % (len(lean), sum(q['length'] for q in lean)))
    o.append('')
    return '\n'.join(o)
