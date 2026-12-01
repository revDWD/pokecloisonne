"""Original colour test illustrations for the artwork interpreter (M2), with ground truth.

Everything here is invented for this project: four small illustrations (a lamp snail, a kettle
bird, a cactus cat, a comet fish) painted with OpenCV primitives, and two whole-card layouts that
frame one of them.  The marks that look like writing are random strokes, not letters.

    python tests/art/make_artwork.py [OUT_DIR]       writes artwork_*.jpg (default: this folder)

    from make_artwork import make_bare, make_card, NAMES
    t = make_bare('lampsnail')        # -> Truth
    t.image                           # BGR uint8 as the tool will see it (JPEG-decoded)
    t.subject, t.ideal, t.ideal_colour, t.texture    # uint8 0/1 masks, same size as the image
    t.eyes                            # [(cx, cy, rx, ry)]   caption  (x0, y0, x1, y1) or None
    t.panel                           # (x0, y0, x1, y1) of a card's art panel, or None

Ground truth: `ideal` = centre lines of every ink outline that is visible in the finished
picture (the structural boundaries that were drawn), `ideal_colour` = boundaries between flat
colour areas that have no ink, `texture` = centre lines of the thin decorative strokes.
Deterministic: seeded generators only.
"""
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import cv2

SS = 3                                   # supersampling of every drawing operation
NAMES = ('lampsnail', 'kettlebird', 'cactuscat', 'cometfish')
CARDS = ('card_kettlebird', 'card_cactuscat')


# --------------------------------------------------------------------------------------------
# curves
# --------------------------------------------------------------------------------------------
def catmull(pts, closed=True, per=20):
    P = np.asarray(pts, float)
    n = len(P)
    out = []
    for i in range(n if closed else n - 1):
        p1, p2 = P[i], P[(i + 1) % n]
        p0 = P[(i - 1) % n] if (closed or i > 0) else P[0]
        p3 = P[(i + 2) % n] if (closed or i + 2 < n) else P[-1]
        t = np.linspace(0, 1, per, endpoint=False)[:, None]
        out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    if not closed:
        out.append(P[-1:])
    return np.vstack(out)


def bezp(verts, bulge=0.12, per=14, closed=True):
    """Polygon through the vertices (corners kept sharp) whose edges bow sideways by `bulge` x length."""
    V = np.asarray(verts, float)
    n = len(V)
    b = bulge if hasattr(bulge, '__len__') else [bulge] * n
    out = []
    for i in range(n if closed else n - 1):
        a, c = V[i], V[(i + 1) % n]
        d = c - a
        nrm = np.array([-d[1], d[0]])
        m = (a + c) / 2 + nrm * b[i]
        t = np.linspace(0, 1, per, endpoint=False)[:, None]
        out.append((1 - t) ** 2 * a + 2 * (1 - t) * t * m + t ** 2 * c)
    if not closed:
        out.append(V[-1:])
    return np.vstack(out)


def ell(cx, cy, rx, ry, rot=0.0, n=96):
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    x, y = rx * np.cos(a), ry * np.sin(a)
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    return np.column_stack([cx + c * x - s * y, cy + s * x + c * y])


def arc(cx, cy, r, a0, a1, n=40):
    a = np.radians(np.linspace(a0, a1, n))
    return np.column_stack([cx + r * np.cos(a), cy + r * np.sin(a)])


def crescent(c, r_out, r_in, off, a0, a1):
    o = arc(c[0], c[1], r_out, a0, a1)
    i = arc(c[0] + off[0], c[1] + off[1], r_in, a1, a0)
    return np.vstack([o, i])


def spiral(cx, cy, r0, r1, turns, a0=0.0, n=160):
    t = np.linspace(0, 1, n)
    a = a0 + t * turns * 2 * math.pi
    r = r0 + (r1 - r0) * t
    return np.column_stack([cx + r * np.cos(a), cy + r * np.sin(a)])


# --------------------------------------------------------------------------------------------
# fills
# --------------------------------------------------------------------------------------------
class Flat:
    def __init__(self, c):
        self.c = np.array(c, np.uint8)

    def __call__(self, art, bbox):
        x0, y0, x1, y1 = bbox
        return np.broadcast_to(self.c, (y1 - y0, x1 - x0, 3))


class Lin:
    def __init__(self, c0, c1, p0, p1):
        self.c0, self.c1, self.p0, self.p1 = np.array(c0, float), np.array(c1, float), np.array(p0, float), np.array(p1, float)

    def __call__(self, art, bbox):
        x0, y0, x1, y1 = bbox
        p0, p1 = art.T(self.p0), art.T(self.p1)
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        d = p1 - p0
        t = np.clip(((xx - p0[0]) * d[0] + (yy - p0[1]) * d[1]) / (d @ d), 0, 1)[..., None]
        return (self.c0 * (1 - t) + self.c1 * t).astype(np.uint8)


class Rad:
    def __init__(self, c0, c1, c, r):
        self.c0, self.c1, self.c, self.r = np.array(c0, float), np.array(c1, float), np.array(c, float), r

    def __call__(self, art, bbox):
        x0, y0, x1, y1 = bbox
        c = art.T(self.c)
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        t = np.clip(np.hypot(xx - c[0], yy - c[1]) / (self.r * art.k * SS), 0, 1)[..., None]
        return (self.c0 * (1 - t) + self.c1 * t).astype(np.uint8)


# --------------------------------------------------------------------------------------------
# the canvas
# --------------------------------------------------------------------------------------------
class Art:
    """Draws in a design space DWxDH, scaled uniformly (and centred) onto a W x H canvas."""

    def __init__(self, W, H, DW, DH, seed, ink):
        self.W, self.H = W, H
        self.k = min(W / DW, H / DH)
        self.off = ((W - DW * self.k) / 2, (H - DH * self.k) / 2)
        self.w, self.h = W * SS, H * SS
        self.img = np.zeros((self.h, self.w, 3), np.uint8)
        self.owner = np.full((self.h, self.w), -1, np.int16)
        self.subject = np.zeros((self.h, self.w), np.uint8)
        self.rng = np.random.RandomState(seed)
        self.ink = np.array(ink, np.uint8)
        self.parts = []                  # dict(line, kind, mask)
        self.tex = []                    # (pid or -1, line mask)
        self.eyes = []
        self.noise_seed = seed

    # coordinates ------------------------------------------------------------------------------
    def T(self, pts):
        p = np.asarray(pts, float)
        return (p * self.k + np.array(self.off)) * SS

    def _poly(self, pts):
        return np.round(self.T(pts)).astype(np.int32)

    # background --------------------------------------------------------------------------------
    def background(self, style, c0, c1, accent, angle=90.0, extra=None):
        h, w = self.h, self.w
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        a = math.radians(angle)
        t = ((xx / w) * math.cos(a) + (yy / h) * math.sin(a))
        t = (t - t.min()) / (t.max() - t.min())
        img = (np.array(c0, np.float32) * (1 - t[..., None]) + np.array(c1, np.float32) * t[..., None])
        rng = self.rng
        k = self.k * SS
        if style in ('busy', 'painted'):
            n = 38 if style == 'busy' else 22
            for _ in range(n):                                   # soft low-contrast blobs
                cx, cy = rng.rand() * w, rng.rand() * h
                r = (30 + rng.rand() * 110) * k
                col = np.array(accent, np.float32) * (0.5 + rng.rand() * 0.5) + img[int(cy) % h, int(cx) % w] * 0.4
                m = np.zeros((h, w), np.float32)
                cv2.ellipse(m, (int(cx), int(cy)), (int(r), int(r * (0.5 + rng.rand() * 0.7))), rng.rand() * 180, 0, 360, 1, -1,
                            cv2.LINE_AA)
                if style == 'busy':
                    m = cv2.GaussianBlur(m, (0, 0), 6 * k)
                    alpha = 0.22
                else:
                    m = cv2.GaussianBlur(m, (0, 0), 1.2 * k)       # sharp-edged painted shapes
                    alpha = 0.55
                img = img * (1 - m[..., None] * alpha) + col * (m[..., None] * alpha)
            if style == 'painted':                                # brush strokes of mid contrast
                for _ in range(90):
                    x, y = rng.rand() * w, rng.rand() * h
                    ang = rng.rand() * math.pi
                    L = (25 + rng.rand() * 60) * k
                    col = np.array(accent, np.float32) * (0.7 + rng.rand() * 0.6)
                    col = np.clip(col * 0.6 + img[int(y) % h, int(x) % w] * 0.4, 0, 255)
                    p0 = (int(x), int(y))
                    p1 = (int(x + L * math.cos(ang)), int(y + L * math.sin(ang)))
                    tmp = np.zeros((h, w), np.uint8)
                    cv2.line(tmp, p0, p1, 1, int((5 + rng.rand() * 8) * k), cv2.LINE_AA)
                    img[tmp > 0] = img[tmp > 0] * 0.45 + col * 0.55
            dots = np.zeros((h, w), np.float32)                   # faint dot grid
            step = int(46 * k)
            for gy in range(int(20 * k), h, step):
                for gx in range(int(20 * k) + (gy // step % 2) * step // 2, w, step):
                    cv2.circle(dots, (gx, gy), int(4 * k), 1, -1, cv2.LINE_AA)
            img = img * (1 - dots[..., None] * 0.2) + np.array(accent, np.float32) * (dots[..., None] * 0.2) \
                + 14 * dots[..., None] * 0.5
        if extra:
            img = extra(self, img)
        self.img = np.clip(img, 0, 255).astype(np.uint8)

    # parts -------------------------------------------------------------------------------------
    def part(self, pts, fill, ink=None, subject=True, closed=True, gaps=(), kind=None, wobble=0.35):
        """kind: 'ink' (visible outline, ideal), 'colour' (no ink, colour-only boundary), 'skip' (not scored)."""
        P = self._poly(pts)
        pid = len(self.parts)
        x0, y0 = np.maximum(P.min(axis=0) - 2, 0)
        x1, y1 = np.minimum(P.max(axis=0) + 3, [self.w, self.h])
        m = np.zeros((self.h, self.w), np.uint8)
        if closed:
            cv2.fillPoly(m, [P], 1)
            fi = fill(self, (x0, y0, x1, y1))
            sel = m[y0:y1, x0:x1] > 0
            self.img[y0:y1, x0:x1][sel] = fi[sel]
            self.owner[m > 0] = pid
            if subject:
                self.subject |= m
        line = np.zeros((self.h, self.w), np.uint8)
        cv2.polylines(line, [P], closed, 1, 1)
        if ink is not None:
            self.stroke(P, ink * self.k * SS, pid, closed, gaps, wobble)
        if kind is None:
            kind = 'ink' if ink is not None else 'colour'
        self.parts.append(dict(line=line, kind=kind, mask=m))
        return pid

    def stroke(self, P, base, pid, closed, gaps=(), wobble=0.35):
        pts = np.vstack([P, P[:1]]) if closed else P
        seg = np.hypot(*np.diff(pts, axis=0).T)
        s = np.concatenate([[0], np.cumsum(seg)])
        L = s[-1]
        n = max(int(L / 0.7), 2)
        ss = np.linspace(0, L, n)
        xs, ys = np.interp(ss, s, pts[:, 0]), np.interp(ss, s, pts[:, 1])
        ph1, ph2 = self.rng.rand() * 6.3, self.rng.rand() * 6.3
        lam1, lam2 = 160 * self.k * SS, 53 * self.k * SS
        w = base * (1 + wobble * np.sin(2 * math.pi * ss / lam1 + ph1) + 0.5 * wobble * np.sin(2 * math.pi * ss / lam2 + ph2))
        w = np.maximum(w, base * 0.45)
        fp = np.zeros((self.h, self.w), np.uint8)
        col = tuple(int(v) for v in self.ink)
        for i in range(n):
            f = ss[i] / L
            if any(a <= f <= b for a, b in gaps):
                continue
            c = (int(round(xs[i])), int(round(ys[i])))
            r = max(int(round(w[i] / 2)), 1)
            cv2.circle(self.img, c, r, col, -1, cv2.LINE_8)
            cv2.circle(fp, c, r, 1, -1, cv2.LINE_8)
        self.owner[fp > 0] = pid

    def line(self, pts, ink, closed=False, gaps=(), kind='ink', wobble=0.3):
        """An open (or closed) ink line that bounds nothing by itself (a mouth, a bar)."""
        P = self._poly(pts)
        pid = len(self.parts)
        self.stroke(P, ink * self.k * SS, pid, closed, gaps, wobble)
        ln = np.zeros((self.h, self.w), np.uint8)
        cv2.polylines(ln, [P], closed, 1, 1)
        self.parts.append(dict(line=ln, kind=kind, mask=np.zeros((self.h, self.w), np.uint8)))
        return pid

    def texture(self, lines, w=2.3, pid=None, clip=True):
        """Thin decorative strokes in ink colour; clipped to part `pid` (if given)."""
        lay = np.zeros((self.h, self.w), np.uint8)
        ln = np.zeros((self.h, self.w), np.uint8)
        col = tuple(int(v) for v in self.ink)
        for pts in lines:
            P = self._poly(pts)
            cv2.polylines(lay, [P], False, 1, max(int(w * self.k * SS), 1), cv2.LINE_8)
            cv2.polylines(ln, [P], False, 1, 1)
        if pid is not None and clip:
            m = cv2.erode(self.parts[pid]['mask'], np.ones((int(5 * self.k * SS) | 1,) * 2, np.uint8))
            lay &= m
            ln &= m
        self.img[lay > 0] = col
        self.tex.append((pid if pid is not None else -1, ln))

    def eye(self, cx, cy, rx, ry, px, py, pr, rot=0.0, white=(240, 245, 245), ink=5, gaps=()):
        self.part(ell(cx, cy, rx, ry, rot), Flat(white), ink=ink, gaps=gaps)
        self.part(ell(px, py, pr, pr * 1.05), Flat(self.ink), kind='ink')
        self.part(ell(px + pr * 0.35, py - pr * 0.4, pr * 0.28, pr * 0.28), Flat((250, 250, 250)), kind='skip')
        c = self.T([cx, cy])[0] if False else self.T(np.array([[cx, cy]]))[0]
        self.eyes.append((c[0] / SS, c[1] / SS, rx * self.k, ry * self.k))

    # finishing ----------------------------------------------------------------------------------
    def finish(self, noise=3.0):
        img = cv2.resize(self.img, (self.W, self.H), interpolation=cv2.INTER_AREA).astype(np.float32)
        rng = np.random.RandomState(self.noise_seed + 1)
        low = cv2.resize(rng.randn(self.H // 8 + 1, self.W // 8 + 1).astype(np.float32), (self.W, self.H),
                         interpolation=cv2.INTER_CUBIC)
        fib = cv2.GaussianBlur(rng.randn(self.H, self.W).astype(np.float32), (0, 0), 0.8)
        img += (low * 3.0 + fib * noise)[..., None]
        img = np.clip(img, 0, 255).astype(np.uint8)
        t = Truth()
        t.image = img
        vis = lambda m: cv2.resize(m.astype(np.float32), (self.W, self.H), interpolation=cv2.INTER_AREA) > 0.12
        ideal = np.zeros((self.H, self.W), bool)
        colour = np.zeros_like(ideal)
        for pid, p in enumerate(self.parts):
            vl = (p['line'] > 0) & (self.owner == pid)
            vl = cv2.dilate(vl.astype(np.uint8), np.ones((2, 2), np.uint8))
            if p['kind'] == 'ink':
                ideal |= vis(vl)
            elif p['kind'] == 'colour':
                colour |= vis(vl)
        tex = np.zeros_like(ideal)
        for pid, ln in self.tex:
            vl = ln.astype(bool) if pid < 0 else (ln > 0) & (self.owner == pid)
            tex |= vis(cv2.dilate(vl.astype(np.uint8), np.ones((2, 2), np.uint8)))
        t.ideal, t.ideal_colour, t.texture = ideal.astype(np.uint8), colour.astype(np.uint8), tex.astype(np.uint8)
        t.subject = (cv2.resize(self.subject.astype(np.float32), (self.W, self.H), interpolation=cv2.INTER_AREA) > 0.5).astype(np.uint8)
        t.eyes = list(self.eyes)
        return t


@dataclass
class Truth:
    image: np.ndarray = None
    subject: np.ndarray = None
    ideal: np.ndarray = None
    ideal_colour: np.ndarray = None
    texture: np.ndarray = None
    eyes: list = field(default_factory=list)
    caption: tuple = None
    panel: tuple = None
    name: str = ''


# --------------------------------------------------------------------------------------------
# the four illustrations   (design space coordinates; ink colour is a dark hue, never pure black)
# --------------------------------------------------------------------------------------------
def tuft(a, x, y, h, spread, col, ink=5):
    for dx, hh in ((-spread, 0.7), (0, 1.0), (spread, 0.75)):
        a.part(bezp([(x + dx - 16, y), (x + dx * 1.4, y - h * hh), (x + dx + 16, y)], 0.10), Flat(col), ink=ink)


def lampsnail(W=800, H=700, bg='busy', seed=11):
    a = Art(W, H, 800, 700, seed, ink=(48, 30, 52))
    a.background(bg, (120, 150, 40), (75, 95, 20), (200, 190, 80), angle=80)
    tuft(a, 120, 650, 130, 38, (70, 160, 70))
    tuft(a, 690, 655, 110, 34, (60, 150, 85))
    body_pts = [(90, 560), (150, 500), (260, 470), (400, 450), (500, 420), (560, 360), (600, 330), (655, 345), (680, 395),
                (665, 445), (610, 480), (560, 520), (450, 560), (300, 580), (170, 590)]
    stalk = lambda p: a.part(catmull(p), Lin((105, 195, 130), (80, 160, 100), (600, 340), (700, 160)), ink=6)
    stalk([(578, 345), (590, 270), (612, 200), (628, 150), (655, 150), (650, 205), (636, 275), (625, 350)])
    stalk([(630, 340), (660, 280), (700, 215), (722, 150), (746, 152), (735, 230), (700, 300), (665, 345)])
    body = a.part(catmull(body_pts), Lin((120, 205, 150), (65, 140, 85), (100, 450), (600, 560)), ink=9, gaps=[(0.30, 0.325)])
    a.part(catmull([(190, 548), (310, 540), (440, 515), (530, 488), (590, 462), (560, 498), (500, 525), (430, 545), (310, 562), (200, 568)]),
           Flat((185, 235, 200)))
    a.part(ell(625, 405, 22, 22), Flat((170, 160, 245)))
    a.line([(610, 432), (640, 452), (672, 436)], 5)
    # shell
    shell = a.part(ell(330, 320, 178, 172), Lin((40, 160, 252), (35, 50, 195), (200, 170), (460, 480)), ink=9)
    a.part(crescent((330, 320), 130, 108, (0, 28), 195, 345), Flat((70, 225, 250)), ink=5)
    a.part(ell(330, 322, 60, 58), Flat((30, 105, 225)), ink=5)
    a.texture([spiral(330, 322, 8, 52, 2.0, 0.5)], w=2.3, pid=shell)
    a.texture([spiral(330, 322, 70, 160, 2.5, 3.0, n=300)], w=2.2, pid=shell)
    a.texture([[(330 + 150 * math.cos(t), 322 + 150 * math.sin(t)), (330 + 163 * math.cos(t), 322 + 163 * math.sin(t))]
               for t in np.radians(np.arange(0, 360, 14))], w=2.2, pid=shell)
    # lantern
    a.part(sp_([(696, 96), (730, 58), (764, 96)]), Flat((95, 110, 60)), ink=6)
    glass = a.part(catmull([(700, 142), (702, 96), (730, 78), (758, 96), (760, 142), (730, 158)]),
                   Rad((90, 245, 255), (35, 150, 250), (730, 118), 50), ink=6)
    a.line([(716, 86), (714, 150)], 5)
    a.line([(744, 86), (746, 150)], 5)
    a.part(bezp([(730, 146), (714, 128), (722, 104), (730, 114), (738, 92), (744, 126)], 0.10), Flat((40, 80, 245)), ink=4)
    a.eye(642, 140, 34, 30, 651, 143, 14)
    a.eye(700, 395, 0.1, 0.1, 700, 395, 0.1) if False else None
    # texture on the body: hatching and swirls and freckles
    a.texture([[(190 + 14 * i, 520 + 4 * (i % 3)), (200 + 14 * i, 552 + 4 * (i % 3))] for i in range(12)], w=2.2, pid=body)
    a.texture([spiral(250, 535, 3, 18, 2.2)], w=2.2, pid=body)
    a.texture([spiral(520, 470, 3, 16, 2.2, 1.0)], w=2.2, pid=body)
    a.texture([ell(x, y, 7, 7) for x, y in ((420, 505), (455, 495), (395, 530))], w=2.0, pid=body)
    return finish_with_bg_texture(a, [spiral(80, 160, 5, 60, 2.6), spiral(700, 560, 4, 45, 2.4)])


def sp_(pts):
    return np.asarray(pts, float)


def finish_with_bg_texture(a, bg_lines, w=2.4):
    a.texture(bg_lines, w=w, pid=None)
    return a.finish()


def kettlebird(W=720, H=800, bg='busy', seed=12):
    a = Art(W, H, 720, 800, seed, ink=(52, 36, 30))
    a.background(bg, (205, 232, 246), (165, 200, 232), (120, 180, 230), angle=75)
    for fx in (245, 395):
        a.part(bezp([(fx - 30, 700), (fx - 48, 748), (fx - 30, 742), (fx - 18, 756), (fx - 4, 742), (fx + 14, 748), (fx + 18, 700)], 0.06),
               Flat((50, 160, 245)), ink=7)
    outer = catmull([(450, 350), (600, 400), (665, 500), (600, 600), (450, 650)], False)
    inner = catmull([(450, 580), (560, 555), (600, 500), (560, 445), (450, 420)], False)
    a.part(np.vstack([outer, inner]), Lin((60, 110, 200), (40, 70, 150), (520, 330), (520, 670)), ink=8)
    body = a.part(ell(330, 500, 200, 205), Lin((215, 175, 115), (130, 85, 50), (200, 330), (500, 700)), ink=9)
    a.part(crescent((330, 500), 175, 150, (22, 24), 195, 275), Flat((238, 218, 175)))
    a.part(bezp([(175, 380), (95, 330), (60, 335), (55, 360), (110, 430), (165, 470)], 0.05), Lin((70, 175, 250), (40, 110, 225), (60, 340), (170, 450)), ink=8)
    a.line([(70, 355), (112, 402)], 5)
    a.part(bezp([(235, 300), (255, 262), (305, 232), (360, 226), (415, 236), (465, 266), (485, 304), (410, 322), (300, 322)], 0.0, closed=True),
           Lin((70, 150, 235), (35, 95, 195), (240, 240), (480, 320)), ink=9)
    a.part(bezp([(325, 236), (306, 170), (338, 204), (358, 140), (380, 204), (410, 168), (395, 236)], 0.06),
           Lin((50, 120, 245), (50, 215, 255), (360, 240), (360, 140)), ink=8)
    wing = a.part(bezp([(262, 470), (340, 438), (430, 452), (478, 498), (436, 496), (446, 542), (398, 524), (392, 572), (352, 536), (300, 546),
                        (312, 506)], 0.05), Lin((160, 175, 60), (95, 215, 235), (270, 450), (470, 560)), ink=8)
    a.eye(262, 372, 40, 34, 252, 375, 17)
    a.part(ell(222, 425, 28, 24), Flat((175, 165, 245)))
    a.texture([[(330 + 20 * i - 60, 640), (350 + 20 * i - 60, 690)] for i in range(10)], w=2.2, pid=body)
    a.texture([spiral(400, 280, 3, 20, 2.3)], w=2.2)
    a.texture([ell(x, y, 6, 6) for x, y in ((190, 520), (215, 590), (300, 650), (440, 640))], w=2.0, pid=body)
    return finish_with_bg_texture(a, [catmull([(340 + 20 * math.sin(i), 190 - 18 * i) for i in range(0, 5)], False),
                                      catmull([(420 + 18 * math.sin(i + 1), 205 - 20 * i) for i in range(0, 5)], False),
                                      catmull([(250 + 16 * math.sin(i + 2), 200 - 20 * i) for i in range(0, 4)], False)])


def cactuscat(W=640, H=760, bg='busy', seed=13):
    a = Art(W, H, 640, 760, seed, ink=(40, 45, 30))
    a.background(bg, (215, 190, 205), (175, 215, 170), (150, 200, 120), angle=100)
    a.part(bezp([(215, 700), (92, 636), (142, 730)], 0.10), Flat((70, 170, 90)), ink=6)
    a.part(bezp([(425, 700), (548, 640), (500, 730)], -0.10), Flat((75, 160, 95)), ink=6)
    g = lambda: Lin((125, 205, 125), (60, 135, 70), (200, 300), (450, 520))
    a.part(catmull([(225, 430), (150, 430), (120, 390), (125, 320), (165, 320), (170, 380), (225, 375)]), g(), ink=8)
    a.part(catmull([(415, 450), (490, 450), (520, 410), (515, 330), (475, 330), (472, 395), (415, 395)]), g(), ink=8)
    for sgn in (-1, 1):
        cx = 320
        a.part(bezp([(cx + sgn * 80, 215), (cx + sgn * 105, 120), (cx + sgn * 15, 175)], 0.0 + 0.0), g(), ink=8)
        a.part(bezp([(cx + sgn * 72, 195), (cx + sgn * 88, 150), (cx + sgn * 42, 178)], 0.0), Flat((165, 150, 245)), ink=4)
    body = a.part(catmull([(235, 590), (215, 420), (230, 260), (285, 170), (355, 160), (410, 260), (425, 420), (405, 590)]), g(), ink=9,
                  gaps=[(0.55, 0.575)])
    a.part(catmull([(190, 560), (450, 560), (450, 615), (190, 615)]), Flat((90, 140, 228)), ink=8)
    pot = a.part(bezp([(210, 612), (430, 612), (405, 745), (232, 745)], 0.0), Flat((70, 110, 205)), ink=8)
    a.eye(280, 300, 38, 44, 288, 306, 18)
    a.eye(372, 300, 38, 44, 364, 306, 18)
    a.part(ell(326, 368, 52, 30), Flat((190, 232, 242)), ink=5)
    a.part(bezp([(314, 352), (338, 352), (326, 368)], 0.0), Flat((150, 140, 242)), ink=4)
    a.line([(326, 368), (326, 392)], 5)
    a.line([(296, 398), (326, 392), (356, 398)], 5)
    ticks = [[(x, y), (x + 5, y + 12), (x + 10, y)] for x, y in ((250, 460), (290, 480), (340, 470), (385, 500), (260, 520), (330, 535),
                                                                  (370, 440), (245, 395), (395, 400), (300, 440))]
    a.texture(ticks, w=2.2, pid=body)
    a.texture([[(236 + 22 * i, 640), (252 + 22 * i, 735)] for i in range(8)], w=2.2, pid=pot)
    wh = []
    for sgn in (-1, 1):
        for dy in (-10, 6, 22):
            wh.append([(326 + sgn * 52, 368 + dy * 0.3), (326 + sgn * 120, 360 + dy * 2), (326 + sgn * 190, 360 + dy * 3)])
    a.texture(wh, w=2.4, pid=None)
    return finish_with_bg_texture(a, [spiral(70, 130, 4, 40, 2.4), spiral(590, 90, 4, 30, 2.2)])


def cometfish(W=900, H=640, bg='busy', seed=14):
    a = Art(W, H, 900, 640, seed, ink=(40, 25, 20))
    a.background(bg, (160, 105, 45), (115, 70, 25), (190, 150, 80), angle=15)
    tail = [(350, 290), (180, 170), (250, 265), (60, 230), (190, 325), (40, 350), (200, 375), (90, 470), (250, 395), (200, 520), (350, 370)]
    a.part(bezp(tail, 0.05), Lin((30, 90, 240), (60, 225, 255), (345, 330), (60, 330)), ink=8)
    c0 = np.array([350, 330.0])
    a.part(bezp(c0 + (np.array(tail) - c0) * 0.55, 0.05), Flat((140, 240, 255)), ink=5)
    a.part(bezp([(450, 220), (470, 120), (520, 190), (550, 100), (590, 195), (640, 125), (660, 225)], 0.05),
           Lin((185, 200, 50), (120, 150, 30), (550, 100), (550, 230)), ink=8)
    body = a.part(catmull([(330, 330), (390, 230), (520, 190), (660, 215), (760, 300), (770, 350), (700, 430), (560, 470), (420, 440)]),
                  Lin((190, 85, 165), (110, 35, 90), (350, 200), (700, 460)), ink=9, gaps=[(0.12, 0.14)])
    a.part(crescent((560, 330), 118, 100, (0, -36), 25, 150), Flat((200, 160, 240)))
    a.part(bezp([(600, 330), (520, 385), (470, 470), (560, 440), (620, 395)], 0.06), Lin((200, 210, 60), (140, 160, 40), (600, 330), (470, 460)), ink=6)
    a.line(catmull([(655, 245), (680, 315), (655, 400)], False), 6)
    a.line([(772, 336), (745, 352), (716, 346)], 5)
    a.eye(708, 290, 40, 38, 718, 293, 18)
    arcs = []
    for r in range(3):
        for c in range(5):
            x, y = 400 + c * 44 + (r % 2) * 22, 270 + r * 36
            arcs.append(arc(x, y, 20, 20, 160, 12))
    a.texture(arcs, w=2.2, pid=body)
    stars = []
    for x, y in ((90, 80), (260, 70), (420, 110), (800, 90), (830, 520), (610, 560), (120, 580), (300, 600)):
        stars += [[(x - 9, y), (x + 9, y)], [(x, y - 9), (x, y + 9)]]
    a.texture(stars, w=2.2, pid=None)
    return a.finish()


ILLUSTRATIONS = dict(lampsnail=lampsnail, kettlebird=kettlebird, cactuscat=cactuscat, cometfish=cometfish)


# --------------------------------------------------------------------------------------------
# captions, frames, whole cards
# --------------------------------------------------------------------------------------------
def scribbles(img, box, rng, ink, rows=2, size=18, seg=(2, 4), gap=7, small=False):
    """Glyph-like marks (random short polylines and arcs) in rows inside a box."""
    x0, y0, x1, y1 = box
    ch = ink
    n = 0
    y = y0 + (y1 - y0 - rows * size * 1.5) / 2 + size
    for _ in range(rows):
        x = x0 + 14
        while x < x1 - 14 - size:
            k = rng.randint(*seg)
            pts = [(x + rng.rand() * size * 0.8, y - rng.rand() * size) for _ in range(k)]
            if rng.rand() < 0.5:
                cv2.ellipse(img, (int(x + size * 0.4), int(y - size * 0.5)), (int(size * 0.35), int(size * 0.45)),
                            0, rng.randint(0, 90), rng.randint(200, 360), ch, 2, cv2.LINE_AA)
            cv2.polylines(img, [np.round(np.array(pts)).astype(np.int32)], False, ch, 2 if not small else 1, cv2.LINE_AA)
            x += size * 0.9 + (gap * 2.2 if rng.rand() < 0.16 else gap * 0.5)
            n += 1
        y += size * 1.6


def add_frame(img, thick, ink, inner=None):
    h, w = img.shape[:2]
    cv2.rectangle(img, (0, 0), (w - 1, h - 1), ink, thick * 2)
    if inner:
        cv2.rectangle(img, (thick + 5, thick + 5), (w - 1 - thick - 5, h - 1 - thick - 5), inner, 2)


def jpeg(img, q):
    ok, buf = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, q])
    return cv2.imdecode(buf, cv2.IMREAD_COLOR), buf.tobytes()


def make_bare(name, seed_shift=0):
    t = ILLUSTRATIONS[name]()
    img = t.image.copy()
    H, W = img.shape[:2]
    rng = np.random.RandomState(100 + len(name))
    ink = (45, 32, 38)
    # caption box: light panel with a dark frame, bottom-left, full of invented marks
    bw, bh = int(W * 0.42), int(H * 0.10)
    bx0, by1 = 28, (H - 30 if name not in ('cactuscat', 'kettlebird') else 28 + bh + 8)
    box = (bx0, by1 - bh, bx0 + bw, by1)
    cv2.rectangle(img, (box[0], box[1]), (box[2], box[3]), (222, 238, 244), -1)
    scribbles(img, box, rng, ink, rows=2, size=int(bh * 0.28))
    cv2.rectangle(img, (box[0], box[1]), (box[2], box[3]), ink, 5)
    t.subject[box[1] - 6:box[3] + 6, box[0] - 6:box[2] + 6] = 0
    for m in (t.ideal, t.ideal_colour, t.texture):
        m[box[1] - 8:box[3] + 8, box[0] - 8:box[2] + 8] = 0
    add_frame(img, 9, (28, 20, 24), (60, 52, 70))
    t.image, _ = jpeg(img, 72)
    t.caption = (box[0] - 3, box[1] - 3, box[2] + 3, box[3] + 3)
    t.name = name
    return t


def make_card(name, which, w=900, h=1260):
    """A whole trading-card layout of my own: coloured border, title strip, framed art panel with
    `name` inside, type strip, rules box and small print (all invented marks)."""
    rng = np.random.RandomState(7 + which)
    pal = [((70, 150, 205), (200, 238, 250)), ((120, 150, 80), (225, 238, 230))][which]
    edge, face = pal
    ink = (40, 30, 34)
    card = np.zeros((h, w, 3), np.uint8)
    card[:] = edge
    cv2.rectangle(card, (30, 30), (w - 31, h - 31), face, -1)
    cv2.rectangle(card, (30, 30), (w - 31, h - 31), ink, 3)
    # title strip
    cv2.rectangle(card, (56, 52), (w - 57, 118), (235, 245, 248), -1)
    scribbles(card, (56, 52, w - 190, 118), rng, ink, rows=1, size=26, seg=(2, 4))
    cv2.circle(card, (w - 100, 85), 22, (60, 90, 220), -1)
    cv2.rectangle(card, (56, 52), (w - 57, 118), ink, 4)
    # art panel
    px0, py0, px1, py1 = 60, 138, w - 61, 138 + 590
    cv2.rectangle(card, (px0 - 8, py0 - 8), (px1 + 8, py1 + 8), ink, 8)
    fn = ILLUSTRATIONS[name]
    art = fn(W=px1 - px0, H=py1 - py0, bg='plain' if which == 0 else 'painted')
    card[py0:py1, px0:px1] = art.image
    T = Truth()
    T.panel = (px0, py0, px1, py1)
    pad = lambda m: np.pad(m, ((py0, h - py1), (px0, w - px1)))
    T.subject, T.ideal, T.ideal_colour, T.texture = (pad(m) for m in (art.subject, art.ideal, art.ideal_colour, art.texture))
    T.eyes = [(e[0] + px0, e[1] + py0, e[2], e[3]) for e in art.eyes]
    # type strip, rules box, small print
    cv2.rectangle(card, (60, 748), (w - 61, 792), (232, 244, 246), -1)
    scribbles(card, (60, 748, w - 300, 792), rng, ink, rows=1, size=20)
    cv2.rectangle(card, (60, 748), (w - 61, 792), ink, 3)
    cv2.rectangle(card, (60, 812), (w - 61, 1130), (236, 246, 248), -1)
    scribbles(card, (60, 826, w - 61, 1060), rng, ink, rows=5, size=22, small=True)
    cv2.line(card, (90, 1075), (w - 90, 1075), ink, 2)
    scribbles(card, (60, 1080, w - 61, 1128), rng, ink, rows=1, size=16, small=True)
    cv2.rectangle(card, (60, 812), (w - 61, 1130), ink, 4)
    scribbles(card, (60, 1150, w - 200, 1196), rng, ink, rows=1, size=14, small=True)
    T.image, _ = jpeg(card, 75)
    T.name = 'card_%s' % name
    # nothing may be traced outside the panel: record it
    return T


def all_truth():
    out = {n: make_bare(n) for n in NAMES}
    out['card_kettlebird'] = make_card('kettlebird', 0)
    out['card_cactuscat'] = make_card('cactuscat', 1)
    return out


if __name__ == '__main__':
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    out.mkdir(parents=True, exist_ok=True)
    for n, t in all_truth().items():
        _, data = jpeg(t.image, 95)
        (out / ('artwork_%s.jpg' % n)).write_bytes(data)
        print(n, t.image.shape)
