"""Manufacturability pictures: heatmap.png and difficulty.png.

    write_heatmap(path, pattern, review)      smooth difficulty heat map + numbered hotspots
    write_difficulty(path, pattern, review)   wires coloured by difficulty + ranked legend table

Both use matplotlib when it is installed and a plainer OpenCV drawing otherwise (use_cv=True
forces the fallback).  One sequential ramp (pale cream -> orange -> dark brown) is used for
both: a single hue whose lightness falls steadily, so it reads the same for colour-blind
viewers and in a greyscale print.  Difficulty is also carried by line width and by the printed
numbers, never by colour alone.

The heat map uses a FIXED scale (scoring.HEAT_FULL_SCALE), so two patterns - or one pattern
before and after an edit - can be compared by eye.
"""
import textwrap

import numpy as np

from . import scoring
from .geom import label_pos, rounded_rect

# sequential ramp, light -> dark, one hue family; (position, R, G, B)
RAMP = [(0.00, 255, 250, 235), (0.20, 254, 227, 160), (0.40, 253, 190, 92), (0.60, 240, 132, 32),
        (0.80, 190, 72, 8), (1.00, 92, 28, 4)]
DIFF_FULL_SCALE = 80.0       # wire difficulty drawn as the darkest colour (the scale is 0-100)
MAX_HOTSPOTS = 12            # numbered on the heat map; the report lists all of them
MAX_ROWS = 22                # rows of the ranked legend on difficulty.png
INK = '#1a1a1a'
FRAME = '#8c8c8c'


def ramp_rgb(t):
    """Ramp colour(s) for t in 0..1 -> uint8 array (..., 3) RGB."""
    t = np.clip(np.asarray(t, float), 0.0, 1.0)
    pos = [r[0] for r in RAMP]
    return np.stack([np.interp(t, pos, [r[k] for r in RAMP]) for k in (1, 2, 3)], axis=-1).round().astype(np.uint8)


def ramp_luminance(t):
    """Greyscale value (Rec. 601) of the ramp at t: falls monotonically from 0 to 1."""
    c = ramp_rgb(t).astype(float)
    return 0.299 * c[..., 0] + 0.587 * c[..., 1] + 0.114 * c[..., 2]


def _wire_t(d):
    """Difficulty 0-100 -> ramp position for a LINE (starts at 0.22 so easy wires stay visible)."""
    return 0.22 + 0.78 * min(max(d / DIFF_FULL_SCALE, 0.0), 1.0)


def _mfg(pattern, review):
    m = getattr(review, 'manufacturability', None)
    return m if m else scoring.analyse(pattern, review)


def _extent(pattern, pad=2.0):
    P = pattern.params
    x0, y0, w, h = P.window
    xs, ys = [x0, x0 + w], [y0, y0 + h]
    for a in pattern.wires:
        xs += [float(a[:, 0].min()), float(a[:, 0].max())]
        ys += [float(a[:, 1].min()), float(a[:, 1].max())]
    W, H = P.card_size
    return (max(min(xs) - pad, -1.0), min(max(xs) + pad, W + 1.0), max(min(ys) - pad, -1.0), min(max(ys) + pad, H + 1.0))


def heat_data(pattern, review, px_per_mm=8.0):
    """(grid 0..1 rows top-down, extent (x0, x1, y0, y1) mm) of the difficulty heat map."""
    mfg = _mfg(pattern, review)
    samples = scoring.clearance_samples(pattern, review.wires)
    xy, wt = scoring.heat_points(pattern, review, mfg['wires'], samples)
    ext = _extent(pattern)
    return scoring.heat_grid(xy, wt, ext, px_per_mm), ext


def _ring_r(h):
    """Radius (mm) of the ring drawn round a hotspot: 2 mm at the worst point of a long run,
    else just outside the clustered problem points."""
    if 'run_mm' in h:
        return 2.0
    b = h['bbox']
    return max(1.6, min(scoring.HOTSPOT_R, 0.5 * max(b[2] - b[0], b[3] - b[1]) + 1.0))


def _score_line(mfg):
    s = mfg['scores']
    return ('manufacturing %.0f %s   fidelity %.0f %s   complexity %.0f %s   assembly difficulty %.0f %s   verdict: %s'
            % (s['manufacturing']['score'], s['manufacturing']['band'], s['fidelity']['score'], s['fidelity']['band'],
               s['complexity']['score'], s['complexity']['band'], s['assembly']['score'], s['assembly']['band'],
               mfg['verdict']['decision']))


def _hot_rows(mfg, width=62):
    rows = []
    for h in mfg['hotspots'][:MAX_HOTSPOTS]:
        head = '%d  severity %.0f  %s  (%.0f, %.0f)' % (h['id'], h['severity'], h['kind'], h['at'][0], h['at'][1])
        body = textwrap.wrap('%s. Fix: %s' % (h['cause'], h['fix']), width)
        if len(body) > 4:
            body = body[:4]
            body[-1] = body[-1][:width - 4].rstrip() + ' ...'
        rows.append((head, body))
    return rows


def _rank_rows(mfg):
    rows = []
    for i in mfg['ranking'][:MAX_ROWS]:
        w = mfg['wires'][i]
        rows.append((w, '%2d  wire%-3d %3.0f  %-9s %5.1f mm  %s'
                     % (w['rank'], w['no'], w['difficulty'], w['difficulty_band'], w['length'], scoring.factor_words(w, 2))))
    return rows


# --------------------------------------------------------------------------
# matplotlib
# --------------------------------------------------------------------------
def _mpl():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list('cloisonne_seq', [(r[0], (r[1] / 255.0, r[2] / 255.0, r[3] / 255.0)) for r in RAMP])
    return plt, cmap


def _panel(fig, ext, left_in, top_in, map_w, map_h):
    FW, FH = fig.get_size_inches()
    ax = fig.add_axes([left_in / FW, (FH - top_in - map_h) / FH, map_w / FW, map_h / FH])
    ax.set_xlim(ext[0], ext[1])
    ax.set_ylim(ext[2], ext[3])
    ax.set_aspect('equal')
    ax.tick_params(labelsize=7, length=2)
    ax.set_xlabel('card x, mm', fontsize=7)
    ax.set_ylabel('card y, mm', fontsize=7)
    return ax


def _sizes(ext, map_h=7.0, max_w=9.5):
    zw, zh = ext[1] - ext[0], ext[3] - ext[2]
    map_w = map_h * zw / zh
    if map_w > max_w:
        map_w, map_h = max_w, max_w * zh / zw
    return map_w, map_h


def _frames(ax, pattern, lw=1.0):
    for r in pattern.frames:
        f = rounded_rect(*r, seg=12)
        ax.plot(f[:, 0], f[:, 1], color=FRAME, lw=lw, zorder=2)


def _heatmap_mpl(path, pattern, review, mfg):
    plt, cmap = _mpl()
    import matplotlib.patheffects as pe
    from matplotlib.patches import Circle
    grid, ext = heat_data(pattern, review)
    map_w, map_h = _sizes(ext)
    side = 5.6
    fig = plt.figure(figsize=(0.7 + map_w + 0.4 + side, map_h + 1.9), dpi=130)
    FW, FH = fig.get_size_inches()
    ax = _panel(fig, ext, 0.7, 0.75, map_w, map_h)
    im = ax.imshow(grid, extent=ext, cmap=cmap, vmin=0, vmax=1, origin='upper', interpolation='bilinear', zorder=0)
    _frames(ax, pattern)
    for w in pattern.wires:
        ax.plot(w[:, 0], w[:, 1], color=INK, lw=1.1, zorder=3, solid_joinstyle='round',
                path_effects=[pe.Stroke(linewidth=3.0, foreground='white'), pe.Normal()])
    span = max(ext[1] - ext[0], ext[3] - ext[2])
    for h in mfg['hotspots'][:MAX_HOTSPOTS]:
        r = _ring_r(h)
        ax.add_patch(Circle(h['at'], r, fc='none', ec='white', lw=2.6, zorder=5))
        ax.add_patch(Circle(h['at'], r, fc='none', ec=INK, lw=1.1, ls=(0, (4, 2)), zorder=6))
        dx = r * 0.75 + 0.012 * span
        tx = h['at'][0] + (dx if h['at'][0] + dx < ext[1] - 1 else -dx)
        ty = h['at'][1] + (dx if h['at'][1] + dx < ext[3] - 1 else -dx)
        ax.text(tx, ty, str(h['id']), fontsize=8.5, fontweight='bold', color=INK, ha='center', va='center', zorder=8,
                bbox=dict(boxstyle='circle,pad=0.22', fc='white', ec=INK, lw=1.0))
    ax.set_title('difficulty heat map: where the hard forming, tight clearances and transfer risks are', fontsize=9)
    cax = fig.add_axes([0.7 / FW, 0.42 / FH, map_w / FW, 0.16 / FH])
    cb = fig.colorbar(im, cax=cax, orientation='horizontal')
    cb.set_ticks([0, 0.25, 0.5, 0.75, 1.0])
    cb.set_ticklabels(['none', 'low', 'moderate', 'high', 'very high'])
    cb.ax.tick_params(labelsize=7, length=2)
    cb.set_label('difficulty density (fixed scale, comparable between patterns); black lines = wires, grey = frames, '
                 'dashed rings = hotspots', fontsize=7)
    fig.text(0.7 / FW, 1 - 0.3 / FH, '%s   -   %s' % (pattern.params.name, _score_line(mfg)), fontsize=9, color=INK,
             va='center')
    x = (0.7 + map_w + 0.4) / FW
    y = 1 - 0.75 / FH
    fig.text(x, y, 'RISK HOTSPOTS, worst first (x, y in card mm)', fontsize=9, fontweight='bold', color=INK, va='top')
    y -= 0.28 / FH
    rows = _hot_rows(mfg)
    if not rows:
        fig.text(x, y, 'none above severity %.0f' % scoring.MIN_SEVERITY, fontsize=8, color=INK, va='top')
    avail = map_h + 0.2
    per = min(0.78, avail / max(len(rows), 1))
    fs = 7.5 if per >= 0.6 else 6.5
    for head, body in rows:
        nb = min(len(body), 4 if per >= 0.7 else 3 if per >= 0.58 else 2 if per >= 0.45 else 1)
        fig.text(x, y, head, fontsize=fs + 0.5, fontweight='bold', color=INK, va='top')
        fig.text(x + 0.16 / FW, y - 0.155 / FH, '\n'.join(body[:nb]), fontsize=fs - 0.5, color='#333333', va='top',
                 linespacing=1.15)
        y -= per / FH
    n = len(mfg['hotspots'])
    if n > MAX_HOTSPOTS:
        fig.text(x, 0.3 / FH, '+ %d more hotspots in manufacturing_report.md / report.json' % (n - MAX_HOTSPOTS), fontsize=7,
                 color='#333333')
    fig.savefig(str(path), dpi=130)
    plt.close(fig)


def _difficulty_mpl(path, pattern, review, mfg):
    plt, cmap = _mpl()
    import matplotlib.patheffects as pe
    from matplotlib.patches import Rectangle
    ext = _extent(pattern)
    map_w, map_h = _sizes(ext)
    side = 5.9
    fig = plt.figure(figsize=(0.7 + map_w + 0.4 + side, map_h + 1.9), dpi=130)
    FW, FH = fig.get_size_inches()
    ax = _panel(fig, ext, 0.7, 0.75, map_w, map_h)
    ax.set_facecolor('#ffffff')
    _frames(ax, pattern)
    wm = mfg['wires']
    order = sorted(range(len(wm)), key=lambda i: wm[i]['difficulty'])
    for i in order:                                           # hardest drawn last = on top
        w, d = pattern.wires[i], wm[i]['difficulty']
        lw = 1.6 + 3.0 * min(d / DIFF_FULL_SCALE, 1.0)
        ax.plot(w[:, 0], w[:, 1], color=cmap(_wire_t(d)), lw=lw, zorder=3 + d / 100.0, solid_joinstyle='round',
                solid_capstyle='butt', path_effects=[pe.Stroke(linewidth=lw + 1.3, foreground=INK), pe.Normal()])
    for i, w in enumerate(pattern.wires):
        lp = label_pos(w, 1.0)
        hard = wm[i]['difficulty'] >= 40
        ax.text(lp[0], lp[1], str(pattern.wire_no(i)), fontsize=7.5 if hard else 6.5, fontweight='bold' if hard else 'normal', color=INK,
                ha='center', va='center', zorder=6,
                path_effects=[pe.Stroke(linewidth=2.2, foreground='white'), pe.Normal()])
    ax.set_title('wires by fabrication difficulty (number = wire ID; darker and thicker = harder)', fontsize=9)
    cax = fig.add_axes([0.7 / FW, 0.42 / FH, map_w / FW, 0.16 / FH])
    grad = np.linspace(0, 1, 256)[None, :]
    cax.imshow(_wire_t(0) + (1 - _wire_t(0)) * grad, extent=(0, DIFF_FULL_SCALE, 0, 1), cmap=cmap, vmin=0, vmax=1,
               aspect='auto')
    cax.set_yticks([])
    cax.set_xticks([0, 20, 40, 60, 80])
    cax.set_xticklabels(['0', '20', '40', '60', '80+'])
    for v, name in ((10, 'easy'), (30, 'moderate'), (50, 'hard'), (70, 'very hard')):
        cax.text(v, 0.5, name, fontsize=7, ha='center', va='center', color=INK if v < 45 else 'white')
    for v in (20, 40, 60):
        cax.axvline(v, color=INK, lw=0.6)
    cax.tick_params(labelsize=7, length=2)
    cax.set_xlabel('fabrication difficulty per wire, 0-100 (heuristic; see manufacturing_report.md for the formula)',
                   fontsize=7)
    fig.text(0.7 / FW, 1 - 0.3 / FH, '%s   -   %s' % (pattern.params.name, _score_line(mfg)), fontsize=9, color=INK,
             va='center')
    x = (0.7 + map_w + 0.4) / FW
    y = 1 - 0.75 / FH
    fig.text(x, y, 'WIRES RANKED, hardest first', fontsize=9, fontweight='bold', color=INK, va='top')
    y -= 0.24 / FH
    fig.text(x + 0.42 / FW, y, 'rank  wire  score band      length    main factors (points)', fontsize=6.8, color='#333333',
             va='top', family='monospace')
    y -= 0.2 / FH
    rows = _rank_rows(mfg)
    per = min(0.3, (map_h - 0.3) / max(len(rows), 1))
    for w, text in rows:
        d = w['difficulty']
        fig.patches.append(Rectangle((x, y - 0.15 / FH), 0.34 / FW, 0.14 / FH, transform=fig.transFigure,
                                     fc=cmap(_wire_t(d)), ec=INK, lw=0.7))
        fig.text(x + 0.42 / FW, y, text, fontsize=6.8, color=INK, va='top', family='monospace')
        y -= per / FH
    if len(wm) > len(rows):
        fig.text(x, 0.3 / FH, '+ %d easier wires not listed (all are in report.json)' % (len(wm) - len(rows)), fontsize=7,
                 color='#333333')
    fig.savefig(str(path), dpi=130)
    plt.close(fig)


# --------------------------------------------------------------------------
# OpenCV fallback
# --------------------------------------------------------------------------
def _save_png(path, img):
    import cv2
    ok, buf = cv2.imencode('.png', img)
    if not ok:
        raise OSError('cannot encode %s' % path)
    buf.tofile(str(path))


class _Canvas:
    """A map area (mm -> px) on the left and a text column on the right, drawn with OpenCV."""

    def __init__(self, ext, s=16.0, side=760, top=60, bottom=90):
        import cv2
        self.cv2 = cv2
        self.ext, self.s, self.top = ext, s, top
        self.mw = int(round((ext[1] - ext[0]) * s))
        self.mh = int(round((ext[3] - ext[2]) * s))
        self.left = 20
        self.img = np.full((max(top + self.mh + bottom, 700), self.left + self.mw + 30 + side, 3), 255, np.uint8)
        self.tx = self.left + self.mw + 30

    def px(self, a):
        a = np.asarray(a, float).reshape(-1, 2)
        return np.round(np.column_stack([self.left + (a[:, 0] - self.ext[0]) * self.s,
                                         self.top + (self.ext[3] - a[:, 1]) * self.s])).astype(np.int32)

    def line(self, a, rgb, t, closed=False):
        self.cv2.polylines(self.img, [self.px(a)], closed, tuple(int(v) for v in rgb[::-1]), int(t), self.cv2.LINE_AA)

    def text(self, xy, s, scale=0.5, rgb=(26, 26, 26), bold=False):
        self.cv2.putText(self.img, s, (int(xy[0]), int(xy[1])), self.cv2.FONT_HERSHEY_SIMPLEX, scale,
                         tuple(int(v) for v in rgb[::-1]), 2 if bold else 1, self.cv2.LINE_AA)

    def halo_text(self, xy, s, scale=0.5):
        self.cv2.putText(self.img, s, (int(xy[0]), int(xy[1])), self.cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), 4,
                         self.cv2.LINE_AA)
        self.text(xy, s, scale, bold=False)

    def border(self):
        """Finish the map: blank everything drawn outside it (frames run off the map), then outline it.
        Call after the geometry and before any text."""
        keep = self.img[self.top:self.top + self.mh, self.left:self.left + self.mw].copy()
        self.img[:] = 255
        self.img[self.top:self.top + self.mh, self.left:self.left + self.mw] = keep
        self.cv2.rectangle(self.img, (self.left, self.top), (self.left + self.mw, self.top + self.mh), (26, 26, 26), 1)

    def bar(self, labels, title, t0=0.0):
        y = self.top + self.mh + 22
        w = min(self.mw, 520)
        g = ramp_rgb(t0 + (1 - t0) * np.linspace(0, 1, w))[None, :, ::-1]
        self.img[y:y + 16, self.left:self.left + w] = np.repeat(g, 16, axis=0)
        self.cv2.rectangle(self.img, (self.left, y), (self.left + w, y + 16), (26, 26, 26), 1)
        for f, s in labels:
            self.text((self.left + f * w - (0 if f == 0 else 8 * len(s) if f == 1 else 4 * len(s)), y + 34), s, 0.42)
        self.text((self.left, y + 56), title, 0.42)


def _heatmap_cv(path, pattern, review, mfg):
    import cv2
    grid, ext = heat_data(pattern, review)
    c = _Canvas(ext)
    heat = cv2.resize(grid, (c.mw, c.mh), interpolation=cv2.INTER_LINEAR)
    c.img[c.top:c.top + c.mh, c.left:c.left + c.mw] = ramp_rgb(heat)[..., ::-1]
    for r in pattern.frames:
        c.line(rounded_rect(*r, seg=12), (140, 140, 140), 2, True)
    for w in pattern.wires:
        c.line(w, (255, 255, 255), 5)
    for w in pattern.wires:
        c.line(w, (26, 26, 26), 2)
    for h in mfg['hotspots'][:MAX_HOTSPOTS]:
        p = tuple(int(v) for v in c.px([h['at']])[0])
        r = int(_ring_r(h) * c.s)
        cv2.circle(c.img, p, r, (255, 255, 255), 4, cv2.LINE_AA)
        cv2.circle(c.img, p, r, (26, 26, 26), 2, cv2.LINE_AA)
        q = (min(p[0] + int(r * 0.75) + 6, c.left + c.mw - 16), max(p[1] - int(r * 0.75) - 6, c.top + 16))
        cv2.circle(c.img, q, 13, (255, 255, 255), -1, cv2.LINE_AA)
        cv2.circle(c.img, q, 13, (26, 26, 26), 2, cv2.LINE_AA)
        s = str(h['id'])
        c.text((q[0] - 5 * len(s), q[1] + 5), s, 0.5, bold=True)
    c.border()
    c.text((c.left, 24), '%s - difficulty heat map' % pattern.params.name, 0.6, bold=True)
    c.text((c.left, 46), _score_line(mfg), 0.42)
    c.bar([(0, 'none'), (0.5, 'moderate'), (1, 'very high')],
          'difficulty density, fixed scale; black = wires, grey = frames, rings = hotspots')
    y = c.top + 14
    c.text((c.tx, y), 'RISK HOTSPOTS, worst first (x, y in card mm)', 0.5, bold=True)
    y += 28
    for head, body in _hot_rows(mfg, 84):
        c.text((c.tx, y), head, 0.45, bold=True)
        y += 17
        for ln in body[:2]:
            c.text((c.tx + 14, y), ln, 0.38, (60, 60, 60))
            y += 15
        y += 8
    _save_png(path, c.img)


def _difficulty_cv(path, pattern, review, mfg):
    import cv2
    ext = _extent(pattern)
    c = _Canvas(ext)
    for r in pattern.frames:
        c.line(rounded_rect(*r, seg=12), (140, 140, 140), 2, True)
    wm = mfg['wires']
    for i in sorted(range(len(wm)), key=lambda i: wm[i]['difficulty']):
        d = wm[i]['difficulty']
        t = int(round(4 + 6 * min(d / DIFF_FULL_SCALE, 1.0)))
        c.line(pattern.wires[i], (26, 26, 26), t + 3)
        c.line(pattern.wires[i], ramp_rgb(_wire_t(d)), t)
    for i, w in enumerate(pattern.wires):
        p = c.px([label_pos(w, 1.0)])[0]
        c.halo_text((p[0] - 5 * len(str(pattern.wire_no(i))), p[1] + 5), str(pattern.wire_no(i)), 0.45)
    c.border()
    c.text((c.left, 24), '%s - wires by fabrication difficulty (number = wire ID; darker, thicker = harder)'
           % pattern.params.name, 0.6, bold=True)
    c.text((c.left, 46), _score_line(mfg), 0.42)
    c.bar([(0, '0 easy'), (0.5, '40 hard'), (1, '80+ very hard')], 'fabrication difficulty per wire, 0-100 (heuristic)',
          t0=_wire_t(0))
    y = c.top + 14
    c.text((c.tx, y), 'WIRES RANKED, hardest first: rank, wire, score, band, length, main factors', 0.45, bold=True)
    y += 26
    for w, text in _rank_rows(mfg):
        col = tuple(int(v) for v in ramp_rgb(_wire_t(w['difficulty']))[::-1])
        cv2.rectangle(c.img, (c.tx, y - 11), (c.tx + 30, y + 2), col, -1)
        cv2.rectangle(c.img, (c.tx, y - 11), (c.tx + 30, y + 2), (26, 26, 26), 1)
        c.text((c.tx + 38, y), ' '.join(text.split()), 0.4)
        y += 22
    _save_png(path, c.img)


# --------------------------------------------------------------------------
# entry points
# --------------------------------------------------------------------------
def _have_mpl():
    try:
        import matplotlib  # noqa: F401
        return True
    except Exception:
        return False


def write_heatmap(path, pattern, review, use_cv=False):
    """heatmap.png: smooth difficulty heat map over the art window, wires on top, hotspots
    numbered as in the report."""
    mfg = _mfg(pattern, review)
    if use_cv or not _have_mpl():
        return _heatmap_cv(path, pattern, review, mfg)
    return _heatmap_mpl(path, pattern, review, mfg)


def write_difficulty(path, pattern, review, use_cv=False):
    """difficulty.png: every wire coloured (and thickened) by its difficulty, with IDs and a
    ranked legend table."""
    mfg = _mfg(pattern, review)
    if use_cv or not _have_mpl():
        return _difficulty_cv(path, pattern, review, mfg)
    return _difficulty_mpl(path, pattern, review, mfg)
