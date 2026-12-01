"""Text renderings of the manufacturability analysis (Review.manufacturability).

    summary_lines(pattern, review)        the one-screen block at the top of report.txt
    report_md(pattern, review)            manufacturing_report.md
    compare_text(name_a, mfg_a, name_b, mfg_b)    before / after table of all scores

No measuring happens here: everything is read from the dict made by scoring.analyse().
"""
import textwrap

from . import scoring

SCORE_ORDER = (('manufacturing', 'manufacturing', 'higher = better'),
               ('fidelity', 'artistic fidelity', 'higher = better'),
               ('complexity', 'complexity', 'higher = more complex'),
               ('assembly', 'assembly difficulty', 'higher = harder'))


def _mfg(pattern, review):
    m = getattr(review, 'manufacturability', None)
    return m if m else scoring.analyse(pattern, review)


def _wire_line(w):
    land = 'land %.2f' % w['min_land'] if w['min_land'] is not None else 'land >%.0f' % scoring.CLEAR_REACH
    return ('wire%-3d %3.0f %-9s %-11s %5.1f mm  %2d bends  %d kinks  shortest leg %4.1f  %s  transfer %2.0f  [%s]'
            % (w['no'], w['difficulty'], w['difficulty_band'], w['kind'], w['length'], w['bends'], w['kinks'],
               w['shortest_leg'], land, w['transfer_risk'], scoring.factor_words(w)))


def summary_lines(pattern, review, width=118):
    """The MANUFACTURABILITY SUMMARY block (a list of lines, about one screen)."""
    mfg = _mfg(pattern, review)
    S = mfg['scores']
    v = mfg['verdict']
    o = ['MANUFACTURABILITY SUMMARY - "%s"   (heuristic scores, 0-100, built from the measurements below; '
         'formulas in manufacturing_report.md)' % pattern.params.name]
    o.append('  VERDICT: %s - %s' % (v['decision'], v['reason']))
    for it in v['items'][1:3]:
        o.append('           also: %s' % it)
    for key, label, direction in SCORE_ORDER:
        s = S[key]
        head = '  %-20s %3.0f  %s   (%s)' % (label, s['score'], s['band'], direction)
        if key == 'assembly':
            t = s['minutes']
            head += '   bench time %.0f-%.0f min, UNCALIBRATED estimate, cure time excluded' % (t['low'], t['high'])
        if key == 'fidelity' and not s['priority_data']:
            head += '   no priority classes: measured by line length'
        o.append(head)
        why = '; '.join(r['text'] for r in s['reasons'])
        o += textwrap.wrap(why, width, initial_indent='      because: ', subsequent_indent='               ')
    o.append('  HARDEST WIRES (fabrication difficulty 0-100; all %d ranked in manufacturing_report.md)' % len(mfg['wires']))
    for i in mfg['ranking'][:5]:
        w = mfg['wires'][i]
        o.append('    wire%-3d %3.0f %-9s %-11s %5.1f mm  %s' % (w['no'], w['difficulty'], w['difficulty_band'], w['kind'],
                                                               w['length'], scoring.factor_words(w)))
    if not mfg['ranking']:
        o.append('    none')
    hs = mfg['hotspots']
    o.append('  TOP RISK HOTSPOTS (%d found; numbers match heatmap.png; x, y in card mm)' % len(hs))
    for h in hs[:5]:
        o.append('    H%-2d severity %2.0f  %s at (%.1f, %.1f): %s' % (h['id'], h['severity'], h['name'], h['at'][0],
                                                                      h['at'][1], h['cause']))
        o += textwrap.wrap(h['fix'], width, initial_indent='        fix: ', subsequent_indent='             ')
    if not hs:
        o.append('    none above severity %.0f' % scoring.MIN_SEVERITY)
    o.append('  See heatmap.png, difficulty.png, manufacturing_report.md and assembly_guide.md.')
    o.append('')
    o.append('=' * 100)
    o.append('')
    return o


def _md_table(head, rows):
    o = ['| ' + ' | '.join(head) + ' |', '|' + '|'.join('---' for _ in head) + '|']
    o += ['| ' + ' | '.join(str(c).replace('|', '/') for c in r) + ' |' for r in rows]
    return o


def report_md(pattern, review, links=None):
    """manufacturing_report.md: the whole analysis, human readable, with both pictures."""
    mfg = _mfg(pattern, review)
    P = pattern.params
    S = mfg['scores']
    v = mfg['verdict']
    o = ['# Manufacturability report: %s' % P.name, '']
    o.append('Source: %s. Card %g x %g mm, wire %g mm, groove %g mm, minimum printable land %g mm.'
             % (pattern.source or 'n/a', P.card_size[0], P.card_size[1], P.wire_t, P.slot_w, P.min_land))
    o.append('')
    o.append('**Verdict: %s.** %s.' % (v['decision'], v['reason'][0].upper() + v['reason'][1:]))
    for it in v['items'][1:]:
        o.append('- also: %s' % it)
    o.append('')
    o.append('The scores are heuristics: fixed, documented weights applied to measured geometry. They are for ranking '
             'wires and comparing versions of a pattern. They have not been calibrated against bench results.')
    o += ['', '## Scores', '']
    rows = []
    for key, label, direction in SCORE_ORDER:
        s = S[key]
        rows.append((label, '%.0f' % s['score'], s['band'], direction, '; '.join('%s (%.1f pts)' % (r['text'], r['points'])
                                                                              for r in s['reasons'])))
    o += _md_table(('score', '0-100', 'band', 'direction', 'three largest reasons'), rows)
    o.append('')
    o.append('Band A is always the good end. Manufacturing and fidelity: A >= 85, B >= 70, C >= 55, D >= 40, E below. '
             'Complexity and assembly difficulty: A < 20, B < 35, C < 50, D < 65, E above.')
    m = S['manufacturing']
    o.append('')
    o.append('Manufacturing score parts: jig printability %.0f/100, forming effort %.0f/100, transfer risk %.0f/100.'
             % (m['printability'], m['forming'], m['transfer']))
    f = S['fidelity']
    o.append('')
    o.append('Fidelity basis: %s. Silhouette: %s.' % (f['basis'], f['silhouette_basis']))
    if f.get('by_priority'):
        o.append('')
        o += _md_table(('priority class', 'kept mm', 'lost mm'),
                       [(c, '%.1f' % d['kept'], '%.1f' % d['lost']) for c, d in f['by_priority'].items()])
    a = S['assembly']
    t = a['minutes']
    o += ['', '## Assembly estimate (uncalibrated heuristic)', '']
    o.append('Bench time **%.0f to %.0f minutes** for forming, loading and transfer; %s are not included. '
             'Between %d and %d wires are expected to need setting by hand after the first press.'
             % (t['low'], t['high'], t['excludes'], a['hand_set_wires']['low'], a['hand_set_wires']['high']))
    o.append('')
    o += _md_table(('item', 'minutes'), [(k.replace('_', ' '), '%.1f' % val) for k, val in t['breakdown'].items()]
                   + [('hand-setting allowance', '%.1f to %.1f' % (t['rework_low'], t['rework_high'])),
                      ('range factors', 'x %.2f to x %.2f' % (a['calibration']['range_low'], a['calibration']['range_high']))])
    o.append('')
    o.append('Constants come from `cloisonne/calibration.json` (%s). They are guesses. After timing a real build, run '
             '`python tools/cmp.py review PATTERN_DIR --timed-minutes N --save-calibration`, or set one constant with '
             '`--calibrate-minutes-per-wire X` / `--calibrate KEY=VALUE`.' % a['calibration_source'])
    o += ['', '## Heat map', '', '![difficulty heat map](%s)' % (links or {}).get('heatmap', 'heatmap.png'), '']
    o.append('Darker means more difficulty per square millimetre: hard forming, tight clearance, kinks, short legs '
             'and transfer risk, smoothed over %.1f mm. The scale is fixed, so two patterns can be compared. Numbers '
             'are the hotspots below.' % scoring.HEAT_SIGMA)
    o += ['', '## Risk hotspots', '']
    if mfg['hotspots']:
        o += _md_table(('#', 'severity', 'what and where', 'x, y (card mm)', 'wires', 'cause', 'suggested fix'),
                       [('H%d' % h['id'], '%.0f %s' % (h['severity'], h['level']), h['name'],
                         '%.1f, %.1f' % (h['at'][0], h['at'][1]), ', '.join(str(mfg['wires'][x]['no']) for x in h['wires']) or '-', h['cause'],
                         h['fix']) for h in mfg['hotspots']])
    else:
        o.append('None above severity %.0f.' % scoring.MIN_SEVERITY)
    o += ['', '## Wires by difficulty', '', '![wires coloured by difficulty](%s)' % (links or {}).get('difficulty', 'difficulty.png'), '']
    rows = []
    for i in mfg['ranking']:
        w = mfg['wires'][i]
        rows.append((w['rank'], 'wire%d' % w['no'], '%.0f' % w['difficulty'], w['difficulty_band'], scoring.factor_words(w),
                     w['kind'], '%.1f' % w['length'], '%.1f' % w['cut'], w['bends'], '%.0f' % w['total_turn_deg'],
                     '-' if w['sharpest_radius'] is None else '%.2f' % w['sharpest_radius'], '%.1f' % w['shortest_leg'],
                     w['kinks'], w['stands'], '%d / %d' % (w['butt_ends'], w['joined_by']),
                     '>%.0f' % scoring.CLEAR_REACH if w['min_land'] is None else '%.2f' % w['min_land'], w['handling'],
                     '%.0f (%s)' % (w['transfer_risk'], w['transfer_mode'])) + ((w.get('priority', '-'),) if mfg['priority_data'] else ()))
    head = ('rank', 'wire', 'difficulty', 'band', 'main factors (points)', 'type', 'formed mm', 'cut mm', 'bends',
            'turn deg', 'sharpest R', 'shortest leg', 'kinks', 'stands', 'butt ends / joined by', 'min land', 'handling',
            'transfer risk (mode)') + (('priority',) if mfg['priority_data'] else ())
    o += _md_table(head, rows)
    o.append('')
    o.append('Transfer modes: ' + '; '.join('%s = %s' % kv for kv in scoring.TRANSFER_MODE_TEXT.items()) + '.')
    o += ['', '## Measured and heuristic', '']
    o.append('Measured from the pattern geometry: lengths, bends, turning, radii, legs, kinks, straight / bent / loop, '
             'butt joints, lands and gaps (0.25 mm samples, junction zones excluded), cells, crossings, what was dropped.')
    o.append('')
    o.append('Heuristic: every 0-100 number, the bands, hotspot severity, the heat map weights, the transfer-risk '
             'estimate and the bench time. Only one bench observation exists (a 21-wire, 471 mm pattern: accurate wire, '
             'about half transferred on the first press); it is not enough to calibrate anything.')
    o += ['', '## Formulas', '', 'From the docstring of `cloisonne/scoring.py`:', '', '```']
    o += scoring.__doc__.strip('\n').split('\n')
    o += ['```', '']
    return '\n'.join(o)


def compare_text(name_a, mfg_a, name_b, mfg_b):
    """Before / after table of all scores: B (the other pattern) = before, A (the reviewed one) = after."""
    ra, rb = scoring.score_rows(mfg_a), scoring.score_rows(mfg_b)
    o = ['SCORE COMPARISON   before = %s   after = %s' % (name_b, name_a),
         '  %-26s %-14s %-14s %-8s %s' % ('', 'before', 'after', 'change', '')]
    for (label, ta, a, sense), (_, tb, b, _s) in zip(ra, rb):
        ch = note = ''
        if a is not None and b is not None:
            d = a - b
            ch = '%+.0f' % d
            if sense and abs(d) >= 0.5:
                note = 'better' if d * sense > 0 else 'WORSE'
            elif sense:
                note = 'same'
        o.append('  %-26s %-14s %-14s %-8s %s' % (label, tb, ta, ch, note))
    fa, fb = mfg_a['scores']['fidelity'], mfg_b['scores']['fidelity']
    if fa['basis'] != fb['basis']:
        o.append('  fidelity is measured differently in the two: use the "by plain length" row to compare them.')
        o.append('    before: %s' % fb['basis'])
        o.append('    after:  %s' % fa['basis'])
    o.append('  (manufacturing, printability, fidelity: higher is better; everything else: lower is better; '
             'bench time is an uncalibrated estimate)')
    o.append('')
    return '\n'.join(o)
