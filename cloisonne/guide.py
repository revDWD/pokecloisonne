"""assembly_guide.md: the Rev 2 inverted-transfer procedure, written out for one pattern.

    text = assembly_guide_md(pattern, review)

The procedure is the primary process of transfer_review.md section 7.1 (metered glue film,
floor-relieved jig, turn the closed stack over, cure face-up).  This module adds what is specific
to the pattern: the loading order with wire IDs, which wires lean, which are tweezers-only,
which may grip their groove, and the hotspot warnings at the step where each one matters.
The procedure itself is reasoning that has not been bench-tested; the guide says so.
"""
from . import scoring
from .model import fnum

FORM_KINDS = ('kink cluster', 'short legs', 'sprung loop')
LOAD_KINDS = ('groove overlap', 'thin land', 'sub-min-gap run', 'dense junctions', 'tiny cells', 'tweezers-only wire')
LIFT_KINDS = ('leaning straight wire', 'tweezers-only wire')


def _mfg(pattern, review):
    m = getattr(review, 'manufacturability', None)
    return m if m else scoring.analyse(pattern, review)


def _ids(ws, n=30):
    ws = list(ws)
    s = ', '.join('wire%d' % w['no'] for w in ws[:n])
    return s + (' and %d more' % (len(ws) - n) if len(ws) > n else '') if ws else 'none'


def _flags(w):
    f = []
    if w['stands'] == 'leans':
        f.append('LEANS')
    elif w['stands'] == 'marginal':
        f.append('may lean')
    if w['handling'] == 'tweezers-only':
        f.append('TWEEZERS')
    if w['transfer_mode'] == 'grip' and w['transfer_risk'] >= 40:
        f.append('may GRIP')
    if w['difficulty'] >= 40:
        f.append('hard to form')
    if w['min_land'] is not None and w['min_land'] < 0.45:
        f.append('tight neighbour')
    return f


def _warn(o, hs, kinds, intro):
    sel = [h for h in hs if h['kind'] in kinds]
    if not sel:
        return
    o.append('')
    o.append('   Hotspot warnings for this step (%s):' % intro)
    for h in sel[:5]:
        o.append('   - **H%d, %s** at (%.0f, %.0f) mm, severity %.0f: %s.' % (h['id'], h['name'], h['at'][0], h['at'][1],
                                                                             h['severity'], h['cause']))
    if len(sel) > 5:
        o.append('   - and %d more, see manufacturing_report.md.' % (len(sel) - 5))


def assembly_guide_md(pattern, review, links=None):
    """The per-pattern assembly guide as Markdown text."""
    mfg = _mfg(pattern, review)
    P = pattern.params
    W = mfg['wires']
    hs = mfg['hotspots']
    v = mfg['verdict']
    S = mfg['scores']
    info = {q['id']: q for q in review.wires}
    lean = [w for w in W if w['stands'] == 'leans']
    marginal = [w for w in W if w['stands'] == 'marginal']
    tweez = [w for w in W if w['handling'] == 'tweezers-only']
    grip = sorted((w for w in W if w['transfer_mode'] == 'grip' and w['transfer_risk'] >= 40), key=lambda w: -w['transfer_risk'])
    risky = sorted((w for w in W if w['transfer_risk'] >= 50), key=lambda w: -w['transfer_risk'])
    hard = [W[i] for i in mfg['ranking'] if W[i]['difficulty'] >= 40]
    t = S['assembly']['minutes']
    o = ['# Assembly guide: %s' % P.name, '']
    o.append('%d art wires (%.0f mm) and %d frame loops. Verdict of the review: **%s** (%s). Estimated bench time '
             '%.0f to %.0f minutes plus 45 to 60 minutes of cure; the time is an uncalibrated estimate.'
             % (len(W), review.totals.get('art_len', 0.0), len(pattern.frames), v['decision'], v['reason'], t['low'], t['high']))
    o.append('')
    n = lambda f: (links or {}).get(f, f)           # project layout: files live in other folders
    o.append('Wire numbers are the IDs (w001 = wire1) on `%s`, `%s`, `%s` and in `%s`. '
             'Hotspot numbers (H1, H2, ...) are the rings on `%s`. Positions are card millimetres from the '
             'lower-left corner, front view; the wire-set jig is mirrored, so left and right swap when you look into it.'
             % (n('preview.png'), n('difficulty.png'), n('template_print.svg'), n('cut_list.txt'), n('heatmap.png')))
    o.append('')
    o.append('This is the Rev 2 inverted-transfer process. It was derived by reasoning from the first build '
             '(about half of the wire transferred); it has not been bench-tested yet. Note what happens and adjust.')
    if v['decision'] == 'FIX FIRST':
        o += ['', '> **Fix the pattern before cutting wire.** ' + ' '.join('%s.' % it[0].upper() + it[1:] for it in v['items'])
              + ' The fixes are in manufacturing_report.md.']
    o += ['', '## Wires to watch on this pattern', '']
    o.append('- **Lean (straight, %d):** %s. Give each a slight bow, or expect to right it with tweezers in step 14.'
             % (len(lean), _ids(lean)))
    if marginal:
        o.append('- **Nearly straight, may lean (%d):** %s.' % (len(marginal), _ids(marginal)))
    o.append('- **Tweezers-only (under %.0f mm, %d):** %s. Form these last, keep them in a dish, load with tweezers.'
             % (scoring.TWEEZERS_MM, len(tweez), _ids(tweez)))
    o.append('- **May grip the groove (long or closed, sprung, %d):** %s. These are the ones the drop-out test in step 5 '
             'is for.' % (len(grip), _ids(grip)))
    o.append('- **Hard to form (%d):** %s.' % (len(hard), ', '.join('wire%d (%s)' % (w['no'], scoring.factor_words(w, 2))
                                                                  for w in hard[:12]) or 'none'))
    o.append('- **Most likely not to transfer on the first press (%d):** %s.'
             % (len(risky), ', '.join('wire%d (%s)' % (w['no'], scoring.TRANSFER_MODE_TEXT[w['transfer_mode']])
                                      for w in risky[:12]) or 'none')
             + (' and %d more.' % (len(risky) - 12) if len(risky) > 12 else ''))
    o += ['', '## Preparation, once per batch of blanks', '']
    o.append('1. Size both faces of each blank with PVA thinned 1:1 with water. Wipe off the excess, dry flat for at '
             'least 1 hour, then three or four strokes of 320 grit on the face.')
    o.append('2. Check each blank on a flat surface with a strip of copy paper. If the paper slides under anywhere '
             'along the face, set that blank aside or use it with 2 kg.')
    o += ['', '## Forming the wire', '']
    o.append('3. Wipe the wire through a cloth wet with isopropyl alcohol. Cut to `%s` (cut slightly long '
             'and trim to the template). Form the hardest wires first while you are fresh: %s.'
             % (n('cut_list.txt'), ', '.join('wire%d' % w['no'] for w in hard[:8]) or 'none of the wires on this pattern is hard'))
    for w in hard[:6]:
        o.append('   - wire%d, %s, %.1f mm: %d bends, %d kinks, shortest leg %.1f mm%s.'
                 % (w['no'], w['kind'], w['length'], w['bends'], w['kinks'], w['shortest_leg'],
                    '. Legs under %.1f mm cannot be held in pliers: bend over a pin or the pin jig' % scoring.SHORT_LEG_MM
                    if w['short_legs'] else ''))
    _warn(o, hs, FORM_KINDS, 'forming')
    o += ['', '## Loading the jig', '']
    o.append('4. Load in this order. Each piece must drop to the bottom of its groove and lift out again with '
             'tweezers with no resistance.')
    from .review import frame_load_order, frame_loop_table
    loops = review.totals.get('frames') or frame_loop_table(pattern)
    outer = [q for q in loops if q['role'] == 'outer']
    inner = [q for q in frame_load_order(loops) if q['role'] != 'outer']
    ftxt = lambda q: 'frame%d, the %s frame (outside %.2f x %.2f mm; joint on the %s)' % (
        q['id'], q['role'], q['outside'][0], q['outside'][1], q['joint_where'])
    if inner:
        o.append('   - Frame loops first: %s.' % '; '.join(ftxt(q) for q in inner))
    groups = {}
    for w in sorted(W, key=lambda w: w['order']):
        groups.setdefault(w['depth'], []).append(w)
    for dpt in sorted(groups):
        o.append('   - %s:' % ('Then the wires nothing else has to be in place for (through-wires, loops, free pieces)' if dpt == 0
                               else 'Then the stems that butt against wires already placed (level %d)' % dpt))
        for w in groups[dpt]:
            q = info[w['id']]
            ends = 'seam' if w['closed'] else ' to '.join(
                'frame' if e[0] == 'frame' else 'free end' if e[0] == 'free' else 'wire%d' % pattern.wire_no(e[1]) for e in q['ends'])
            fl = _flags(w)
            o.append('     %2d. wire%d, %s, %.1f mm, %s, near (%.0f, %.0f)%s'
                     % (w['order'], w['no'], w['kind'], w['length'], ends, w['at'][0], w['at'][1],
                        '  **[%s]**' % ', '.join(fl) if fl else ''))
    for q in outer:
        flush = max(abs(v) for v in q['edge_gap']) < 5e-3
        o.append('   - **Last, the outer loop:** %s. %s Its groove is at the very edge of the pocket floor, so seat it '
                 'after everything else and check that it lies down all the way round, the joint closed. Before gluing, '
                 'lay the loop on the blank you are about to use: on the two free edges (front-view right and top) it '
                 'must not hang over the wood. If it does, that blank is undersized for the loop: use another blank or '
                 'leave the loop out of the press and set it by hand afterwards.'
                 % (ftxt(q), 'Its outside is the blank outline (%.2f x %.2f mm = %.3f x %.3f in): the outer face of the '
                             'wire is flush with the blank edge.' % (q['outside'][0], q['outside'][1],
                                                                    q['outside'][0] / 25.4, q['outside'][1] / 25.4)
                    if flush else 'Its outer face is %.2f mm inside the blank edge.' % q['edge_gap'][0]))
    _warn(o, hs, LOAD_KINDS, 'loading; where two grooves are close, seat one wire fully before the next')
    o.append('5. Drop-out test: hold a sheet of card over the loaded jig, turn it over, tap twice, turn it back. Every '
             'wire that did not fall onto the card is gripped by its groove. Re-form it until it drops, then reload. '
             'Check first: %s.' % _ids(grip, 12))
    o += ['', '## Glue, press, turn over', '']
    o.append('6. Lay out: blank, glue, notched spreader, press block with its 2 mm foam face, two rubber bands, a 0.5 kg weight.')
    o.append('7. Start a timer. Put 0.9 to 1.2 g of tacky PVA on the blank face (a 3 mm bead about 130 mm long, for a '
             '%s x %s mm blank) and draw it out diagonally with the notched spreader to an even ridged film, right to '
             'the edges%s. Target 30 seconds.'
             % (fnum(P.card_size[0], 3), fnum(P.card_size[1], 3),
                ': the outer wire sits on the edge and needs glue under it. Wipe any glue off the four edge faces of '
                'the blank with a fingertip before it goes into the jig (glue there sticks the blank to the pads and '
                'changes where it registers)' if outer else ''))
    o.append('8. Stand the blank against the two long-edge pads, slide to the short-edge pad, hinge it down onto the '
             'wire. **Contact by 90 seconds.**')
    o.append('9. Put the press block on the back of the blank, foam down. Press with about 1 kg of hand force for 5 seconds.')
    o.append('10. Slip the two rubber bands round block and jig at the band notches. Keeping thumbs in the thumb gaps '
             'so the blank stays on its pads, **turn the whole stack over** onto the press block, within 20 seconds of contact.')
    tap = [h for h in hs if h['kind'] in ('tweezers-only wire', 'leaning straight wire', 'sprung loop', 'kink cluster')][:5]
    o.append('11. Tap the back of the jig 10 to 20 times with a screwdriver handle, moving over the whole area%s.'
             % ('. Tap longest over ' + ', '.join('H%d (%.0f, %.0f)' % (h['id'], h['at'][0], h['at'][1]) for h in tap)
                + ', where short, leaning or sprung pieces have to drop onto the glue' if tap else ''))
    o.append('12. Put the 0.5 kg weight on the back of the jig. Leave 45 to 60 minutes.')
    o += ['', '## Lifting the jig', '']
    o.append('13. Remove weight and bands. Hold the blank down through the two finger notches and lift the jig straight up.')
    o.append('14. While the glue is green: right any leaning wire with tweezers (%s). Any wire still in the jig: put a '
             'dot of glue on the blank at its place and set it by hand using its neighbours as guides, or put the jig '
             'back on for 30 minutes. Expect between %d and %d of the %d wires to need this; look first at %s.'
             % (_ids(lean, 20), S['assembly']['hand_set_wires']['low'], S['assembly']['hand_set_wires']['high'], len(W),
                _ids(risky, 12)))
    _warn(o, hs, LIFT_KINDS, 'checking after the lift')
    o.append('15. Leave face-up overnight before filling.')
    small = sorted((c for c in review.art_cells if c['area'] < 1.5 * P.min_cell), key=lambda c: c['area'])
    if small:
        o.append('')
        o.append('Filling note: %d cell(s) are under %.1f mm2 and will be fiddly to fill: %s.'
                 % (len(small), 1.5 * P.min_cell, ', '.join('%.1f mm2 at (%.0f, %.0f)' % (c['area'], c['at'][0], c['at'][1])
                                                            for c in small[:8])))
    o += ['', '## After the build', '']
    o.append('Write down which wires stayed in the jig, whether their top edges had glue on them, and how long the '
             'build took. Those three facts are what the transfer-risk estimate and the bench-time constants '
             '(`cloisonne/calibration.json`) need; `python tools/cmp.py review PATTERN_DIR --timed-minutes N` turns the '
             'time into a calibration.')
    o.append('')
    return '\n'.join(o)
