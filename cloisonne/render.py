"""Rendering: a Pattern (and its Review) -> the human-facing files.

    master_svg(pattern)            editable pattern, layers "frame" and "art"         -> str
    template_svg(pattern)          US-Letter 1:1 print sheet, front + mirrored        -> str
    laser_svg(pattern)             cut + score file for a laser                       -> str
    write_preview(path, pattern, review, image=None)                                  -> preview.png

The three SVG functions return text (a service can send it straight back); write_*() put it in a
file.  SVG files are Y-down with the origin at the card's top-left; everything else is Y-up.
"""
from pathlib import Path

import numpy as np
import cv2

from .model import fnum, frame_summary
from .geom import is_ring, label_pos, plen, rounded_rect
from .analysis import save_png


def svg_path_d(w, H):
    closed = is_ring(w)
    pts = w[:-1] if closed else w
    d = 'M ' + ' L '.join('%s,%s' % (fnum(x), fnum(H - y)) for x, y in pts)
    return d + (' Z' if closed else '')


def svg_rect(r, H, role=None):
    """A frame rectangle (centre-line).  3 decimals: the perimeter frame's radius is card_r - wire_t/2
    (3.035).  role: written as id="frame_ROLE" data-role="ROLE" so from-svg knows which frame is which."""
    x, y, w, h, rr = r
    s = '<rect '
    if role:
        s += 'id="frame_%s" data-role="%s" ' % (role, role)
    s += 'x="%s" y="%s" width="%s" height="%s"' % (fnum(x, 3), fnum(H - y - h, 3), fnum(w, 3), fnum(h, 3))
    if rr > 0:
        s += ' rx="%s" ry="%s"' % (fnum(rr, 3), fnum(rr, 3))
    return s + '/>'


def _frame_rects_svg(pat, H, roles=False):
    seen, out = set(), []
    for r, ro in zip(pat.frames, pat.frame_roles):
        tag = ro if (roles and ro in ('outer', 'middle', 'window') and ro not in seen) else None
        seen.add(ro)
        out.append(svg_rect(r, H, tag))
    return out


CARD_EDGE = '#d0006a'      # the blank's outline wherever it is drawn over the (coincident) outer wire


SVG_HEAD = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
            'width="%smm" height="%smm" viewBox="0 0 %s %s">\n')


def master_svg(pattern):
    """master_pattern.svg: the editable pattern (layer "frame" = rects, layer "art" = one path per wire)."""
    pat, P = pattern, pattern.params
    W, H = P.card_size
    o = [SVG_HEAD % (fnum(W, 3), fnum(H, 3), fnum(W, 3), fnum(H, 3))]
    o.append('  <!-- Cloisonne Master Pattern "%s". User units = mm, origin top-left of the card, front view.\n'
             '       Edit wires in the "art" layer, frame rectangles in the "frame" layer, then run:\n'
             '       python cmp.py from-svg THIS_FILE (see tools/README.md) -->\n' % P.name)
    o.append('  <!-- Frames: %s -->\n' % ' | '.join(frame_summary(P.card, P.wire_t)))
    st = 'fill="none" stroke="%%s" stroke-width="%s" stroke-linejoin="round" stroke-linecap="round"' % fnum(P.wire_t)
    o.append('  <g id="frame" inkscape:groupmode="layer" inkscape:label="frame" %s>\n' % (st % '#806000'))
    o += ['    %s\n' % t for t in _frame_rects_svg(pat, H, roles=True)]
    o.append('  </g>\n  <g id="art" inkscape:groupmode="layer" inkscape:label="art" %s>\n' % (st % '#000000'))
    o += ['    <path id="%s" d="%s"/>\n' % (pat.wire_id(i), svg_path_d(w, H)) for i, w in enumerate(pat.wires)]
    o.append('  </g>\n')
    # the blank's outline, drawn last and dashed: the outer wire's outer face lies on it (Rev 2.1), so a
    # line underneath would be hidden.  Not read back by from-svg.
    o.append('  <g id="guide" inkscape:groupmode="layer" inkscape:label="guide" fill="none" stroke="%s" '
             'stroke-width="0.1" stroke-dasharray="1.2,0.8" pointer-events="none">\n'
             '    <rect x="0" y="0" width="%s" height="%s" rx="%s" ry="%s"/>\n  </g>\n'
             % (CARD_EDGE, fnum(W, 3), fnum(H, 3), fnum(P.card_r, 3), fnum(P.card_r, 3)))
    # >>> Rev 2 priority regions: groups "keep" / "ignore" (nothing is written when there are none)
    from .priority import svg_region_groups
    o.append(svg_region_groups(pat))
    # <<< Rev 2 priority regions
    o.append('</svg>\n')
    return ''.join(o)


def laser_svg(pattern):
    """laser_blank.svg: blue = score lines, red = cut outline. Front view, not mirrored."""
    pat, P = pattern, pattern.params
    W, H = P.card_size
    o = [SVG_HEAD % (fnum(W, 3), fnum(H, 3), fnum(W, 3), fnum(H, 3))]
    o.append('  <!-- Laser blank "%s": blue = score (run first), red = cut. Front view, NOT mirrored. -->\n' % P.name)
    o.append('  <g id="score" inkscape:groupmode="layer" inkscape:label="score" fill="none" stroke="#0000ff" '
             'stroke-width="0.05" stroke-linejoin="round">\n')
    o += ['    %s\n' % t for t in _frame_rects_svg(pat, H)]
    o += ['    <path d="%s"/>\n' % svg_path_d(w, H) for w in pat.wires]
    o.append('  </g>\n  <g id="cut" inkscape:groupmode="layer" inkscape:label="cut" fill="none" stroke="#ff0000" '
             'stroke-width="0.05">\n    <rect x="0" y="0" width="%s" height="%s" rx="%s" ry="%s"/>\n  </g>\n</svg>\n'
             % (fnum(W, 3), fnum(H, 3), fnum(P.card_r, 3), fnum(P.card_r, 3)))
    return ''.join(o)


def template_svg(pattern):
    """US-Letter 1:1 paper template: front view + mirrored view + 50 mm calibration bar."""
    pat, P = pattern, pattern.params
    PW, PH = 215.9, 279.4
    W, H = P.card_size
    gap = (PW - 2 * W) / 3.0
    side = gap > 4
    if side:
        pos = [(gap, 38.0), (2 * gap + W, 38.0)]
    else:                                   # blank too wide for two across: stack them
        pos = [((PW - W) / 2, 30.0), ((PW - W) / 2, 30.0 + H + 16.0)]
    o = [SVG_HEAD % (fnum(PW), fnum(PH), fnum(PW), fnum(PH))]
    o.append('  <!-- Paper template "%s" - print at 100%% / actual size (no "fit to page") on US Letter. -->\n' % P.name)
    o.append('  <rect x="0" y="0" width="%s" height="%s" fill="#ffffff" stroke="none"/>\n' % (fnum(PW), fnum(PH)))
    txt = '  <text x="%s" y="%s" font-family="Arial, Helvetica, sans-serif" font-size="%s" text-anchor="%s" fill="#000000">%s</text>\n'
    o.append(txt % (fnum(PW / 2), '14', '5', 'middle', 'Cloisonne Master Pattern "%s" - 1:1 template' % P.name))
    o.append(txt % (fnum(PW / 2), '20', '3', 'middle',
                    'Print at 100%% (actual size). Check the 50 mm bar with a ruler before using. '
                    'Card %s x %s mm, wire %s mm.' % (fnum(W, 3), fnum(H, 3), fnum(P.wire_t))))
    if 'outer' in pat.frame_roles:
        r0 = pat.frames[pat.frame_roles.index('outer')]
        o.append(txt.replace('#000000', CARD_EDGE)
                 % (fnum(PW / 2), fnum(max(q[1] for q in pos) + H + 16.5), '2.4', 'middle',
                    'thin coloured line + corner ticks = edge of the blank; the outer wire is %s x %s mm over its outside faces'
                    % (fnum(r0[2] + P.wire_t), fnum(r0[3] + P.wire_t))))
    bx = (PW - 50) / 2
    o.append('  <g id="calibration" fill="none" stroke="#000000" stroke-width="0.2">\n'
             '    <path d="M %s,26 L %s,26 M %s,24 L %s,28 M %s,24 L %s,28 M %s,25 L %s,27"/>\n  </g>\n'
             % (fnum(bx), fnum(bx + 50), fnum(bx), fnum(bx), fnum(bx + 50), fnum(bx + 50), fnum(bx + 25), fnum(bx + 25)))
    o.append(txt % (fnum(bx + 25), '31', '2.6', 'middle', '50 mm'))
    labels = ['FRONT VIEW (finished face) - check size, pre-bend wire over this',
              'MIRRORED VIEW - as the wire sits in the wire-set jig / for face-down transfer']
    for n, (ox, oy) in enumerate(pos):
        mir = (n == 1)
        tf = 'translate(%s,%s)' % (fnum(ox), fnum(oy))
        if mir:
            tf = 'translate(%s,%s) scale(-1,1)' % (fnum(ox + W), fnum(oy))
        o.append('  <g id="%s" transform="%s" fill="none" stroke-linejoin="round" stroke-linecap="round">\n'
                 % ('mirrored' if mir else 'front', tf))
        o.append('    <g stroke="#000000" stroke-width="%s">\n' % fnum(P.wire_t))
        o += ['      %s\n' % t for t in _frame_rects_svg(pat, H)]
        o += ['      <path d="%s"/>\n' % svg_path_d(w, H) for w in pat.wires]
        o.append('    </g>\n')
        # blank outline over the wires, thin and coloured: the outer wire's outer face lies on it
        o.append('    <rect x="0" y="0" width="%s" height="%s" rx="%s" ry="%s" stroke="%s" stroke-width="0.08"/>\n'
                 % (fnum(W, 3), fnum(H, 3), fnum(P.card_r, 3), fnum(P.card_r, 3), CARD_EDGE))
        for cx, cy, dx, dy in ((0, 0, -1, -1), (W, 0, 1, -1), (0, H, -1, 1), (W, H, 1, 1)):   # corner ticks outside the blank
            o.append('    <path d="M %s,%s L %s,%s M %s,%s L %s,%s" stroke="%s" stroke-width="0.1"/>\n'
                     % (fnum(cx + dx * 1.0, 3), fnum(cy, 3), fnum(cx + dx * 4.0, 3), fnum(cy, 3),
                        fnum(cx, 3), fnum(cy + dy * 1.0, 3), fnum(cx, 3), fnum(cy + dy * 4.0, 3), CARD_EDGE))
        o.append('  </g>\n')
        for i, w in enumerate(pat.wires):
            lp = label_pos(w, 0.9)
            lx = (W - lp[0]) if mir else lp[0]
            o.append('  <text x="%s" y="%s" font-family="Arial, Helvetica, sans-serif" font-size="1.4" text-anchor="middle" '
                     'fill="#0044cc">%d</text>\n' % (fnum(ox + lx), fnum(oy + H - lp[1] + 0.5), pat.wire_no(i)))
        words = labels[n].split(' - ')
        o.append(txt % (fnum(ox + W / 2), fnum(oy + H + 6), '3', 'middle', words[0]))
        o.append(txt % (fnum(ox + W / 2), fnum(oy + H + 10.5), '2.4', 'middle', words[1]))
        o.append(txt % (fnum(ox + W / 2), fnum(oy - 2.5), '2.4', 'middle',
                        'datum edges: %s + bottom' % ('RIGHT' if mir else 'LEFT')))
    o.append('</svg>\n')
    return ''.join(o)


def write_preview(path, pattern, review, image=None):
    """preview.png: card at true wire width, art detail with wire IDs and (when `image` =
    RawGeometry.image is given) the source art with the traced wires over it."""
    pat, rev, P, ctx = pattern, review, pattern.params, image
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        from matplotlib.patches import FancyBboxPatch, Circle
    except Exception:
        return write_preview_cv(path, pattern, review)
    Wc, Hc = P.card_size
    W = pat.wires
    allp = np.vstack(W) if W else np.array([[P.window[0], P.window[1]], [P.window[0] + P.window[2], P.window[1] + P.window[3]]])
    zx0, zy0 = allp.min(axis=0) - 2.5
    zx1, zy1 = allp.max(axis=0) + 2.5
    zw, zh = zx1 - zx0, zy1 - zy0
    hin = 9.0
    w1 = hin * (Wc + 4) / (Hc + 4)
    w2 = min(16.0, hin * 0.5 * zw / zh)
    h2 = w2 * zh / zw
    npan = 3 if ctx is not None else 2
    fig = plt.figure(figsize=(w1 + w2 * (npan - 1) + 0.3 * (npan + 1), hin + 0.6), dpi=130)
    FW, FH = fig.get_size_inches()

    def panel(x_in, w_in, h_in, xl, yl, title):
        ax = fig.add_axes([x_in / FW, (FH - 0.4 - h_in) / FH, w_in / FW, h_in / FH])
        ax.set_xlim(*xl)
        ax.set_ylim(*yl)
        ax.set_aspect('equal')
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(title, fontsize=9)
        return ax, w_in * 72.0 / (xl[1] - xl[0])

    def draw(ax, k, marks=True):
        ax.add_patch(FancyBboxPatch((P.card_r, P.card_r), Wc - 2 * P.card_r, Hc - 2 * P.card_r,
                                    boxstyle='round,pad=%g,rounding_size=%g' % (P.card_r, P.card_r),
                                    fc='#f4ead8', ec='none', lw=0, zorder=0))
        # the blank's edge is drawn OVER the frames as a thin dashed line: the outer wire's outer face
        # lies on it (Rev 2.1) and would otherwise hide it
        ce = rounded_rect(0, 0, Wc, Hc, P.card_r, seg=12)
        ax.plot(ce[:, 0], ce[:, 1], color=CARD_EDGE, lw=0.6, ls=(0, (4, 3)), zorder=2.5)
        for r in pat.frames:
            f = rounded_rect(*r, seg=12)
            ax.plot(f[:, 0], f[:, 1], color='#8a6d1f', lw=max(P.wire_t * k, 0.3), solid_joinstyle='round', zorder=2)
        for it in pat.dropped:
            p = it['pts']
            if len(p) >= 2:
                ax.plot(p[:, 0], p[:, 1], color='#e02020', alpha=0.38, lw=max(P.wire_t * k, 0.5), zorder=1,
                        solid_capstyle='round')
            elif len(p) == 1:
                ax.plot(p[:, 0], p[:, 1], 'o', color='#e02020', alpha=0.38, ms=max(2.5, 0.5 * k), mew=0, zorder=1)
        for w in W:
            ax.plot(w[:, 0], w[:, 1], color='#111111', lw=max(P.wire_t * k, 0.3), solid_joinstyle='round',
                    solid_capstyle='butt', zorder=3)
        if marks:
            for c in pat.pins:
                ax.add_patch(Circle(c, P.pin_d / 2, fc='#20a04022', ec='#168a35', lw=0.7, zorder=4))
                ax.plot([c[0]], [c[1]], '+', color='#168a35', ms=3, mew=0.6, zorder=4)
            if rev.kinks:
                kp = np.array([q['pt'] for q in rev.kinks])
                ax.plot(kp[:, 0], kp[:, 1], 'o', mfc='none', mec='#ff7a00', ms=max(4, 0.9 * k), mew=1.0, zorder=5)

    x = 0.3
    ax, k = panel(x, w1, hin, (-2, Wc + 2), (-2, Hc + 2), 'card, front view (wire at true %.2f mm width)' % P.wire_t)
    draw(ax, k)
    x += w1 + 0.3
    ax, k = panel(x, w2, h2, (zx0, zx1), (zy0, zy1), 'art detail (blue numbers = wire IDs, see cut_list.txt)')
    draw(ax, k)
    # >>> Rev 2 priority overlay: keep regions green, ignore regions grey hatch, feature / detail wires tinted
    from .priority import draw_overlay
    draw_overlay(ax, pat, k)
    # <<< Rev 2 priority overlay
    for i, w in enumerate(W):
        lp = label_pos(w, 0.8)
        ax.text(lp[0], lp[1], str(pat.wire_no(i)), fontsize=5.5, color='#0044cc', ha='center', va='center', zorder=6)
    from matplotlib.lines import Line2D
    ax.legend(handles=[Line2D([], [], color='#111111', lw=1.5, label='art wire'),
                       Line2D([], [], color='#8a6d1f', lw=1.5, label='frame wire'),
                       Line2D([], [], color=CARD_EDGE, lw=0.8, ls=(0, (4, 3)), label='blank edge'),
                       Line2D([], [], color='#e02020', alpha=0.4, lw=1.5, label='dropped (see report)'),
                       Line2D([], [], marker='o', mfc='none', mec='#ff7a00', ls='', label='kink < min radius'),
                       Line2D([], [], marker='o', mfc='#20a04022', mec='#168a35', ls='', label='forming pin')],
              loc='upper center', bbox_to_anchor=(0.5, -0.02), ncol=6, columnspacing=1.0, handlelength=1.5, fontsize=7, frameon=False)
    if ctx is not None:
        x += w2 + 0.3
        ax, k = panel(x, w2, h2, (zx0, zx1), (zy0, zy1), 'source line art (grey) with traced wires (blue)')
        ax.imshow(ctx['crop'], cmap='gray', extent=ctx['extent'], vmin=-160, vmax=255, zorder=0, interpolation='bilinear')
        e = ctx['extent']
        ax.set_xlim(min(zx0, e[0] - 0.6), max(zx1, e[1] + 0.6))
        ax.set_ylim(min(zy0, e[2] - 0.6), max(zy1, e[3] + 0.6))
        for w in W:
            ax.plot(w[:, 0], w[:, 1], color='#0050ff', lw=0.9, zorder=3)
        ax.plot([e[0], e[1], e[1], e[0], e[0]], [e[2], e[2], e[3], e[3], e[2]], ls='--', lw=1.0, color='#10a030', zorder=4)
        ax.set_title('source line art (grey), traced wires (blue), %s art box %s (green)'
                     % ('AUTO-DETECTED' if ctx.get('auto') else 'given', ','.join(str(v) for v in ctx['box'])), fontsize=8)
    loss = 100 - pat.kept_pct
    # >>> Rev 2.1 headline: no heavy-loss warning when the priority-weighted share kept is high
    wk = (getattr(pat, 'priority', None) or {}).get('weighted_kept_pct')
    head = 'KEPT %.0f %% OF DRAWN LINE LENGTH%s' % (pat.kept_pct, '  - WARNING: heavy loss, see report.txt' if loss > 25 else '')
    if wk is not None and wk >= 85.0:
        head, loss = '%.0f %% of line length kept (%.0f %% weighted by priority)' % (pat.kept_pct, wk), 0.0
    # <<< Rev 2.1 headline
    fig.text(0.3 / FW, 0.12 / FH, '%s: %s   |   %d wires, %.0f mm, %d art cells, %d kinks, '
             '%d pins, %d dropped (red)'
             % (P.name, head, len(W),
                sum(plen(w) for w in W), len(rev.art_cells), len(rev.kinks), len(pat.pins), len(pat.dropped)),
             fontsize=9, color='#b00000' if loss > 25 else '#000000')
    fig.savefig(str(path), dpi=130)
    plt.close(fig)


def write_preview_cv(path, pattern, review):
    """Fallback renderer used when matplotlib is not installed."""
    pat, rev, P = pattern, review, pattern.params
    s = 20.0
    Wc, Hc = P.card_size
    img = np.full((int((Hc + 4) * s), int((Wc + 4) * s), 3), 255, np.uint8)
    px = lambda a: np.round(np.column_stack([(np.asarray(a)[:, 0] + 2) * s, (Hc + 2 - np.asarray(a)[:, 1]) * s])).astype(np.int32)
    t = max(1, int(round(P.wire_t * s)))
    for r in pat.frames:
        cv2.polylines(img, [px(rounded_rect(*r))], True, (31, 109, 138), t, cv2.LINE_AA)
    cv2.polylines(img, [px(rounded_rect(0, 0, Wc, Hc, P.card_r))], True, (106, 0, 208), 1, cv2.LINE_AA)   # blank edge, on top
    for it in pat.dropped:
        if len(it['pts']) >= 2:
            cv2.polylines(img, [px(it['pts'])], False, (170, 170, 255), t, cv2.LINE_AA)
    for w in pat.wires:
        cv2.polylines(img, [px(w)], False, (17, 17, 17), t, cv2.LINE_AA)
    for c in pat.pins:
        cv2.circle(img, tuple(int(v) for v in px([c])[0]), int(P.pin_d / 2 * s), (53, 138, 22), 2, cv2.LINE_AA)
    for q in rev.kinks:
        cv2.circle(img, tuple(int(v) for v in px([q['pt']])[0]), 9, (0, 122, 255), 2, cv2.LINE_AA)
    save_png(path, img)


def _write(path, text):
    Path(path).write_text(text, encoding='utf-8')


def write_master_svg(path, pattern):
    _write(path, master_svg(pattern))


def write_template_svg(path, pattern):
    _write(path, template_svg(pattern))


def write_laser_svg(path, pattern):
    _write(path, laser_svg(pattern))


def render_all(out_dir, pattern, review, image=None, laser=False, layout=None):
    """Write every rendering into out_dir (or where `layout`, a project.Layout, says).  Returns {file name: path}."""
    from .project import Layout
    L = layout or Layout.flat(out_dir)
    L.make_dirs()
    names = ['master_pattern.svg', 'template_print.svg'] + (['laser_blank.svg'] if laser else []) + ['preview.png']
    files = {n: L.path(n) for n in names}
    write_master_svg(files['master_pattern.svg'], pattern)
    write_template_svg(files['template_print.svg'], pattern)
    if laser:
        write_laser_svg(files['laser_blank.svg'], pattern)
    write_preview(files['preview.png'], pattern, review, image)
    return files


# --------------------------------------------------------------------------
# manufacturability pictures (Rev 2; drawn by heatmap.py, written by package.write_review)
# --------------------------------------------------------------------------
def write_heatmap(path, pattern, review, use_cv=False):
    """heatmap.png: smooth difficulty heat map of the art window, wires over it, hotspots numbered
    as in report.txt / manufacturing_report.md.  matplotlib when installed, else OpenCV."""
    from . import heatmap
    return heatmap.write_heatmap(path, pattern, review, use_cv=use_cv)


def write_difficulty(path, pattern, review, use_cv=False):
    """difficulty.png: wires coloured by per-wire fabrication difficulty, with IDs and a ranked legend."""
    from . import heatmap
    return heatmap.write_difficulty(path, pattern, review, use_cv=use_cv)
