"""Data contracts of the cloisonne card system.

Everything that crosses a module boundary is one of the dataclasses below.  They are plain
data: no file access, no printing.  CardSpec / WireSpec / PatternParams / Pattern have
to_dict() / from_dict() that round-trip through JSON (see pattern.json, manifest.json).

Coordinates: millimetres, origin lower-left of the card, X right, Y up, front view.

This module imports only the standard library at import time (numpy is imported lazily when
polylines are converted), so `cmp.py build` and `cmp.py doctor` work without the tracer's
dependencies installed.
"""
import re
from dataclasses import dataclass, field, fields, replace
from typing import Any, Dict, List, Optional, Tuple, Union

SCHEMA_VERSION = 1
# Rev 2.1 (frame geometry correction): the blank is a 2.5 x 3.5 in card, and the frames are
# defined by INTENT from the card outline and the wire thickness (see derive_frames()).
DEFAULT_CARD = (63.5, 88.9)            # 2.5 x 3.5 in
DEFAULT_CARD_R = 3.175                 # 1/8 in
DEFAULT_WINDOW_SIZE = (47.0, 36.0)     # art window, centred in X ...
DEFAULT_WINDOW_TOP = 8.0               # ... with its top edge this far below the card top
DEFAULT_WINDOW = (8.25, 44.9, 47.0, 36.0)   # = default_window(*DEFAULT_CARD)
DEFAULT_MIDDLE_INSET = 3.861           # card EDGE -> middle-frame wire centre-line (0.152 in, user-measured)
DEFAULT_WIRE_T = 0.28
FRAME_ROLES = ('outer', 'middle', 'window')
MM_PER_IN = 25.4
DEFAULT_FRAME_SNAP = 1.4       # used when neither the caller nor the artwork analysis gives one


class CloisonneError(Exception):
    """A problem the user can fix (bad input file, no art box found, OpenSCAD missing ...).
    Library code raises it; the CLI prints str(e) and exits 1; a service would map it to a 4xx."""


def fnum(v, nd=2):
    """Shortest decimal text for a number, at most nd decimals ('3', '0.25', never '-0')."""
    s = ('%.*f' % (nd, float(v))).rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


def sanitize_name(name):
    """Pattern names end up in file names and in pattern_data.scad: keep letters, digits, ' _.-'."""
    return ''.join(c for c in str(name) if c.isalnum() or c in ' _.-').replace('--', '-') or 'pattern'


def _pts(a):
    """polyline (numpy Nx2 or nested sequence) -> [[x, y], ...] of plain floats"""
    return [[float(p[0]), float(p[1])] for p in a]


def _arr(a):
    import numpy as np
    return np.asarray(a, float).reshape(-1, 2)


def _xy(p):
    return [float(p[0]), float(p[1])]


def _plain(v):
    """nested dict / list / numpy values -> plain JSON types (Rev 2: Pattern.priority)"""
    if isinstance(v, dict):
        return {str(k): _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if hasattr(v, 'tolist'):
        return _plain(v.tolist())
    if isinstance(v, (bool, int, str)) or v is None:
        return v
    return float(v)


# --------------------------------------------------------------------------
# frames by intent (Rev 2.1)
# --------------------------------------------------------------------------
def _r4(v):
    return round(float(v), 4) + 0.0


def default_window(w, h):
    """The default art window on a w x h card: 47 x 36 mm, centred in X, top 8 mm below the card top."""
    ww, wh = DEFAULT_WINDOW_SIZE
    return (_r4((w - ww) / 2.0), _r4(h - DEFAULT_WINDOW_TOP - wh), ww, wh)


def derive_frames(w, h, card_r, wire_t, window, outer_inset=0.0, middle_inset=DEFAULT_MIDDLE_INSET,
                  middle_radius=0.0):
    """The frame loops of a card, by intent.  Returns (frames, defs), order [outer, middle, window].

    outer   "perimeter": the wire's OUTER FACE is the card outline moved in by outer_inset (0 =
            flush with the blank edge), so the centre-line is the outline inset by
            wire_t/2 + outer_inset and its corner radius is card_r - wire_t/2 - outer_inset.
            outer_inset None = no outer loop.
    middle  "inset": a rectangle whose wire CENTRE-LINE is middle_inset from the card edge on all
            four sides, corner radius middle_radius.  middle_inset None = no middle frame.
    window  "rect": the art window (x, y, w, h), Y up from the card's lower-left corner.

    frames  [[x, y, w, h, corner_r], ...] centre-line rectangles (the pattern_data.scad format)
    defs    one dict per frame: role, rule, the parameters it was derived from, and rect
    """
    frames, defs = [], []
    if outer_inset is not None:
        o = wire_t / 2.0 + outer_inset
        r = [_r4(o), _r4(o), _r4(w - 2 * o), _r4(h - 2 * o), _r4(max(card_r - o, 0.0))]
        frames.append(r)
        defs.append(dict(role='outer', rule='perimeter', inset=float(outer_inset), wire_t=float(wire_t),
                         card=[float(w), float(h), float(card_r)], rect=list(r)))
    if middle_inset is not None:
        m = float(middle_inset)
        r = [_r4(m), _r4(m), _r4(w - 2 * m), _r4(h - 2 * m), _r4(middle_radius)]
        frames.append(r)
        defs.append(dict(role='middle', rule='inset', inset=m, radius=float(middle_radius), rect=list(r)))
    if window is not None:
        r = [_r4(v) for v in window] + [0.0]
        frames.append(r)
        defs.append(dict(role='window', rule='rect', top_below_card_top=_r4(h - r[1] - r[3]),
                         centred_x=bool(abs(w - 2 * r[0] - r[2]) < 1e-3), rect=list(r)))
    return frames, defs


def guess_frame_roles(frames):
    """Roles for frame rectangles that came without any (--frames, an old SVG or pattern.json):
    by area, the largest of two or more is 'outer', the smallest 'window', one between 'middle',
    any further ones 'frame'."""
    n = len(frames)
    order = sorted(range(n), key=lambda i: -frames[i][2] * frames[i][3])
    roles = ['frame'] * n
    if n >= 1:
        roles[order[-1]] = 'window'
    if n >= 2:
        roles[order[0]] = 'outer'
    if n >= 3:
        roles[order[1]] = 'middle'
    return roles


def describe_frames(frames, roles, rule):
    """defs for frames given as absolute rectangles (rule 'explicit' = --frames, 'svg' = the frame layer)."""
    roles = list(roles) if roles and len(roles) == len(frames) and all(roles) else guess_frame_roles(frames)
    return [dict(role=str(ro), rule=rule, rect=[float(v) for v in r]) for r, ro in zip(frames, roles)]


def frame_outside(rect, wire_t):
    """(w, h, corner_r) of a frame loop measured over the OUTSIDE of the wire."""
    return (rect[2] + wire_t, rect[3] + wire_t, rect[4] + wire_t / 2.0 if rect[4] > 0 else 0.0)


def frame_inside(rect, wire_t):
    """(w, h, corner_r) of the opening of a frame loop = the mandrel it is wrapped round."""
    return (rect[2] - wire_t, rect[3] - wire_t, max(rect[4] - wire_t / 2.0, 0.0))


def frame_edge_insets(rect, card_w, card_h, wire_t=0.0, face=False):
    """Distances card edge -> frame on the (left, bottom, right, top) sides; to the wire centre-line,
    or with face=True to the wire's outer face."""
    k = wire_t / 2.0 if face else 0.0
    return (rect[0] - k, rect[1] - k, card_w - rect[0] - rect[2] - k, card_h - rect[1] - rect[3] - k)


def frame_summary(card, wire_t):
    """One line per frame saying how it was derived (report.txt, the guide).  card: a resolved CardSpec."""
    out = []
    W, H = card.width, card.height
    for n, (r, d) in enumerate(zip(card.frames, card.frame_defs or describe_frames(card.frames, None, 'explicit'))):
        ow, oh, orr = frame_outside(r, wire_t)
        ins = frame_edge_insets(r, W, H)
        even = max(ins) - min(ins) < 5e-3
        if d['rule'] == 'perimeter':
            how = ('perimeter: outer face %s the blank edge; centre-line = card outline inset by wire_t/2%s'
                   % ('flush with' if abs(d['inset']) < 1e-9 else '%s mm inside' % fnum(d['inset'], 3),
                      '' if abs(d['inset']) < 1e-9 else ' + %s' % fnum(d['inset'], 3)))
        elif d['rule'] == 'inset':
            how = 'inset: wire centre-line %s mm from the card edge on all four sides' % fnum(d['inset'], 3)
        elif d['rule'] == 'rect':
            how = ('rect: %s x %s mm, left edge %s mm from the card\'s left edge, top edge %s mm below the card top'
                   % (fnum(r[2], 3), fnum(r[3], 3), fnum(ins[0], 3), fnum(ins[3], 3)))
        else:
            how = ('%s rectangle (%s); centre-line is %s from the card edge'
                   % ('absolute' if d['rule'] == 'explicit' else d['rule'],
                      '--frames' if d['rule'] == 'explicit' else 'the SVG "frame" layer',
                      ('%s mm on all sides' % fnum(ins[0], 3)) if even else
                      'L %s  B %s  R %s  T %s mm' % tuple(fnum(v, 3) for v in ins)))
        out.append('frame%d %-6s [%s]  %s' % (n, d['role'], ','.join(fnum(v, 3) for v in r), how))
    return out


def frame_issues(card, wire):
    """Problems with the frame set of a resolved CardSpec, as sentences ([] = none)."""
    out = []
    W, H = card.width, card.height
    defs = card.frame_defs or describe_frames(card.frames, None, 'explicit')
    rects = {}
    for r, d in zip(card.frames, defs):
        ins = frame_edge_insets(r, W, H, wire.thickness, face=True)
        if min(ins) < -5e-3:
            out.append('%s frame overhangs the card by %.2f mm: it cannot be glued there' % (d['role'], -min(ins)))
        if d['role'] == 'outer' and d['rule'] != 'perimeter' and max(abs(v) for v in ins) > 0.05:
            out.append('the outer frame is an absolute rectangle whose outer face is %s mm inside the card edge '
                       '(L/B/R/T), not on the card perimeter; %s' % ('/'.join(fnum(v) for v in ins), (
                           'this SVG carries pre-2.1 frames: trace the art again to get the perimeter loop on the '
                           '63.5 x 88.9 card' if d['rule'] == 'svg' else 'leave --frames out to get the perimeter loop')))
        rects.setdefault(d['role'], r)
    need = wire.slot_w + wire.min_land
    order = [k for k in FRAME_ROLES if k in rects]
    for a, b in zip(order, order[1:]):
        ia, ib = frame_edge_insets(rects[a], W, H), frame_edge_insets(rects[b], W, H)
        gap = min(q - p for p, q in zip(ia, ib))
        if gap < -1e-6:
            out.append('the %s frame is not inside the %s frame (%.2f mm outside it)' % (b, a, -gap))
        elif gap < need - 1e-6:
            out.append('the %s and %s frames are %.2f mm apart centre to centre; grooves need %.2f mm '
                       '(slot %.2f + land %.2f)' % (a, b, gap, need, wire.slot_w, wire.min_land))
    return out


# --------------------------------------------------------------------------
# inputs
# --------------------------------------------------------------------------
@dataclass
class CardSpec:
    """The blank and the fixed frame wires on it.

    width / height None  -> 63.5 x 88.9 (2.5 x 3.5 in), or the page size of the SVG on the from-svg route
    window None          -> 47 x 36 mm, centred in X, top edge 8 mm below the card top
    frames None          -> derived by intent (derive_frames): outer = card perimeter, middle =
                            inset from the card edge, window = the art window; on the from-svg
                            route the SVG's "frame" layer is used instead.
                            A list here is an explicit override of absolute rectangles.
    outer_inset          extra distance from the blank edge to the outer wire's outer face (0 = flush);
                         None = no outer loop
    middle_inset         card edge -> middle-frame wire centre-line; None = no middle frame
    frame_defs           filled in by resolved(): one dict per frame {role, rule, parameters, rect}
                         saying which frame is which and how it was defined.
    Call resolved() to fill the Nones in; every stage does this itself.
    """
    width: Optional[float] = None
    height: Optional[float] = None
    corner_r: float = DEFAULT_CARD_R
    frames: Optional[List[List[float]]] = None      # [[x, y, w, h, corner_r], ...]
    window: Optional[Tuple[float, float, float, float]] = None   # x, y, w, h (Y up from lower-left)
    outer_inset: Optional[float] = 0.0
    middle_inset: Optional[float] = DEFAULT_MIDDLE_INSET
    middle_radius: float = 0.0
    frame_defs: Optional[List[Dict[str, Any]]] = None

    @property
    def size(self):
        return (self.width, self.height)

    @property
    def frame_roles(self):
        return [d['role'] for d in self.frame_defs] if self.frame_defs else None

    def frame(self, role):
        """The rectangle of the first frame with this role ('outer' | 'middle' | 'window'), or None."""
        for r, d in zip(self.frames or [], self.frame_defs or []):
            if d['role'] == role:
                return r
        return None

    def resolved(self, card_size=None, frames=None, frame_roles=None, wire_t=DEFAULT_WIRE_T):
        """Copy with every None filled in.  card_size / frames / frame_roles: fallbacks read from an
        SVG; wire_t: the wire thickness the perimeter frame is derived with.  Idempotent."""
        base = tuple(card_size) if card_size else DEFAULT_CARD
        w = self.width if self.width else base[0]
        h = self.height if self.height else base[1]
        window = self.window
        fr, defs = self.frames, self.frame_defs
        if fr is not None:                               # explicit override, or already resolved
            fr = [[float(v) for v in r] for r in fr]
            if not defs or len(defs) != len(fr):
                defs = describe_frames(fr, None, 'explicit')
        elif frames:                                     # the SVG's "frame" layer
            fr = [[float(v) for v in r] for r in frames]
            defs = describe_frames(fr, frame_roles, 'svg')
            if window is None:                           # the SVG's window frame is the art window
                wf = [r for r, d in zip(fr, defs) if d['role'] == 'window']
                if wf:
                    window = tuple(wf[0][:4])
        if window is None:
            window = default_window(w, h)
        window = tuple(float(v) for v in window)
        if fr is None:
            fr, defs = derive_frames(w, h, self.corner_r, wire_t, window, self.outer_inset, self.middle_inset,
                                     self.middle_radius)
        return CardSpec(width=w, height=h, corner_r=self.corner_r, frames=fr, window=window,
                        outer_inset=self.outer_inset, middle_inset=self.middle_inset,
                        middle_radius=self.middle_radius, frame_defs=[dict(d) for d in defs])

    def to_dict(self):
        return dict(width=self.width, height=self.height, corner_r=self.corner_r,
                    frames=None if self.frames is None else [[float(v) for v in r] for r in self.frames],
                    window=None if self.window is None else [float(v) for v in self.window],
                    outer_inset=self.outer_inset, middle_inset=self.middle_inset, middle_radius=self.middle_radius,
                    frame_defs=None if self.frame_defs is None else _plain(self.frame_defs))

    @classmethod
    def from_dict(cls, d):
        d = dict(d or {})
        if d.get('window') is not None:
            d['window'] = tuple(d['window'])
        return cls(**{f.name: d[f.name] for f in fields(cls) if f.name in d})


@dataclass
class WireSpec:
    """The wire and the groove it sits in."""
    thickness: float = 0.28     # wire thickness (stroke width, pin offset, cut allowance)
    slot_w: float = 0.53        # groove width of the wire-set jig, for the land report (0.28 wire + 0.25, Rev 2)
    min_land: float = 0.45      # thinnest printable wall between two grooves
    butt_gap: float = 0.25      # butted ends stop this far short in pattern_data.scad (0 = touch)

    def to_dict(self):
        return {f.name: getattr(self, f.name) for f in fields(self)}

    @classmethod
    def from_dict(cls, d):
        d = d or {}
        return cls(**{f.name: d[f.name] for f in fields(cls) if f.name in d})


@dataclass
class PatternParams:
    """Every threshold of analysis, pattern generation and review, plus the card and the wire.

    The flat read-only properties (wire_t, slot_w, window, frames, card_size ...) exist so the
    geometry code can read one object; set the values on .card / .wire.
    """
    name: str = 'pattern'
    card: CardSpec = field(default_factory=CardSpec)
    wire: WireSpec = field(default_factory=WireSpec)
    # ---- cleaning / simplification
    tol: float = 0.15                   # Ramer-Douglas-Peucker tolerance, mm (0.05 for hand-edited SVG)
    min_len: float = 3.0                # drop open spurs / paths / pieces shorter than this, mm
    min_cell: float = 3.0               # open closed cells smaller than this, mm^2
    snap: float = 0.6                   # close gaps / merge junctions closer than this, mm
    frame_snap: Optional[float] = None  # extend free ends this close to a frame onto it; None = automatic
    min_gap: float = 1.1                # parallel wires closer than this collapse to one, mm
    parallel_frac: float = 0.6          # "most of its length" fraction for min_gap
    through_angle: float = 35.0         # max deviation to treat a junction as a through-wire, deg
    max_points: int = 1200              # total point budget
    smooth: bool = False                # fillet over-tight corners to min_radius where legs allow
    # ---- bends, kinks, pins
    min_radius: float = 0.8             # bends tighter than this are kinks, mm
    kink_angle: float = 60.0            # a single-vertex turn above this is always a kink, deg
    pin_d: float = 2.0                  # forming pin diameter, mm
    pin_angle: float = 35.0             # pins at bends sharper than this, deg
    pin_spacing: float = 2.6            # min distance between pin centres, mm (never below 2.6)
    max_pins: int = 60
    pin_offset_cap: float = 2.0         # hairpin cap on the pin offset, in units of the tangent offset
    straight_dev: float = 0.3           # bow below which a wire counts as straight (will lean), mm
    # ---- artwork analysis (raster route only)
    art_box: Union[None, str, List[float]] = None   # None/'auto' | 'full' | [x0, y0, x1, y1] px
    margin: float = 0.8                 # clear margin inside the art window, mm
    threshold: Optional[int] = None     # ink threshold 0-255; None = Otsu
    despeckle: int = 20                 # remove ink blobs smaller than this many px
    # ---- Rev 2: feature-priority simplification (see priority.py) -----------------------------
    keep_regions: List[Any] = field(default_factory=list)     # [{'unit': 'px'|'mm', 'pts': [[x, y], ...]}]
    ignore_regions: List[Any] = field(default_factory=list)   # same; px = source-image pixels, mm = card mm Y-up
    priority_mask: Optional[str] = None  # image the size of the art: green-ish = keep, red-ish = ignore
    min_cell_keep: float = 1.2          # smallest cell inside a keep region, mm^2
    detail_level: int = 3               # 1 (boldest) .. 5 (finest): scales DETAIL / STRUCTURE thresholds only
    auto_clutter: bool = True           # remove small edge-hugging groups and the art box's own border line
    auto_features: bool = False         # treat compact clusters of tiny cells on the figure as keep regions
    tip_width: float = 1.0              # feature outlines: narrowest tip that stays a cell, mm
    notch_depth: float = 0.8            # feature outlines: shallowest notch / lowest tip that is kept, mm
    border_dup: float = 1.5             # a long straight line this close to the art box edge is its border, mm
    resolve_gaps: bool = True           # local min-gap / land resolution (False = Rev 1 behaviour: report only)
    keep_strength: int = 2              # keep regions: 1 = outline only, 2 = inner pieces >= min-len, 3 = everything

    # flat views used by the geometry code -------------------------------------------------
    @property
    def wire_t(self):
        return self.wire.thickness

    @property
    def slot_w(self):
        return self.wire.slot_w

    @property
    def min_land(self):
        return self.wire.min_land

    @property
    def butt_gap(self):
        return self.wire.butt_gap

    @property
    def card_size(self):
        return (self.card.width, self.card.height)

    @property
    def card_r(self):
        return self.card.corner_r

    @property
    def window(self):
        return self.card.window

    @property
    def frames(self):
        return self.card.frames

    @property
    def frame_defs(self):
        return self.card.frame_defs

    def resolved(self, card_size=None, frames=None, frame_roles=None):
        """Copy that is ready to use: card Nones filled (frames derived from the card outline and
        the wire thickness), name sanitised, pin spacing clamped.
        Idempotent.  frame_snap stays None here; generate_pattern() decides it."""
        return replace(self, name=sanitize_name(self.name),
                       card=self.card.resolved(card_size=card_size, frames=frames, frame_roles=frame_roles,
                                               wire_t=self.wire.thickness),
                       wire=replace(self.wire), pin_spacing=max(self.pin_spacing, 2.6))

    def to_dict(self):
        d = {f.name: getattr(self, f.name) for f in fields(self) if f.name not in ('card', 'wire')}
        if d['art_box'] is not None and not isinstance(d['art_box'], str):
            d['art_box'] = [float(v) for v in d['art_box']]
        d['card'] = self.card.to_dict()
        d['wire'] = self.wire.to_dict()
        return d

    @classmethod
    def from_dict(cls, d):
        d = dict(d or {})
        kw = {f.name: d[f.name] for f in fields(cls) if f.name in d and f.name not in ('card', 'wire')}
        return cls(card=CardSpec.from_dict(d.get('card')), wire=WireSpec.from_dict(d.get('wire')), **kw)


# --------------------------------------------------------------------------
# stage outputs
# --------------------------------------------------------------------------
@dataclass
class RawGeometry:
    """Output of artwork analysis (or of the SVG loader): un-cleaned polylines in card mm.

    notes / warnings / dropped are carried into the Pattern so nothing is lost silently.
    image: only on the raster route, for the preview's third panel:
           dict(crop=uint8 array, extent=(x0, x1, y0, y1) mm, box=(x0, y0, x1, y1) px, auto=bool)
    """
    polylines: List[Any] = field(default_factory=list)       # list of Nx2 float arrays, mm
    source: str = ''                                         # one-line description for report.txt
    notes: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    dropped: List[Dict[str, Any]] = field(default_factory=list)   # same dicts as Pattern.dropped
    frame_snap_hint: Optional[float] = None   # frame_snap that fits the art-box / window geometry
    card_size: Optional[Tuple[float, float]] = None          # SVG route: page size in mm
    frames: Optional[List[List[float]]] = None               # SVG route: rects of the "frame" layer
    frame_roles: Optional[List[str]] = None                  # SVG route: role of each (data-role / id), '' = unknown
    art_box: Optional[Tuple[int, int, int, int]] = None      # raster route: pixel box actually used
    art_box_auto: bool = False                               # ... and whether it was auto-detected
    mm_per_px: Optional[float] = None
    image: Optional[Dict[str, Any]] = None
    # Rev 2: priority regions in card mm, [{'kind': 'keep'|'ignore', 'pts': Nx2, 'source': str}], and the
    # rectangle the artwork was mapped into (x0, y0, x1, y1 mm) - the art box (raster) or None (SVG)
    regions: List[Dict[str, Any]] = field(default_factory=list)
    art_rect: Optional[Tuple[float, float, float, float]] = None
    # >>> M1: [(wire id, Nx2 polyline)] read from <path id="w001"> of a master_pattern.svg (ids.read_svg_wire_ids)
    id_refs: List[Any] = field(default_factory=list)
    # <<< M1


def wire_number(wire_id):
    """'w016' -> 16: the short number people see.  Anything else falls back to 0."""
    m = re.search(r'(\d+)$', str(wire_id))
    return int(m.group(1)) if m else 0


def frame_id_list(roles):
    """Frame ids from their roles: 'f_outer', 'f_middle', 'f_window'; a repeated or unknown role gets
    f_<role>_2 / f_<n> so ids stay unique."""
    out = []
    for n, r in enumerate(roles):
        base = 'f_%s' % r if r in ('outer', 'middle', 'window') else 'f_%d' % (n + 1)
        fid, k = base, 2
        while fid in out:
            fid = '%s_%d' % (base, k)
            k += 1
        out.append(fid)
    return out


@dataclass
class Pattern:
    """A Cloisonne Master Pattern: the cleaned wire geometry and how it was arrived at.

    wires       centre-line polylines (Nx2 arrays, mm, front view), closed loops repeat point 0.
                List position is the working index; the persistent id is wire_ids[i] ("w001"), shown as wire1 / label 1
                in the preview, cut list and reports, and written as <path id="w001"> in master_pattern.svg.
    wires_scad  the same wires with butted ends shortened by wire.butt_gap: what the jig cuts.
    frames      [[x, y, w, h, corner_r], ...] frame rectangles (made on mandrels, not traced).
    frame_defs  (property) one dict per frame: role 'outer' | 'middle' | 'window', rule
                'perimeter' | 'inset' | 'rect' | 'explicit' | 'svg', its parameters, rect.
    pins        suggested forming-pin centres.
    dropped     [{kind, pts, why, at}] everything removed or changed, with the reason.
    snapped     [{at, d, to}] free ends that were pulled onto a wire / frame.
    stats       numbers recorded while generating: drawn_len, kept_len, kept_pct, tol_used,
                crossings_split, self_splits, merged_junctions, collapsed, nudged, pin_cands,
                pin_skipped.
    params      the *effective* parameters (card resolved, frame_snap decided).
    """
    name: str
    params: PatternParams
    frames: List[List[float]]
    wires: List[Any]
    wires_scad: List[Any]
    pins: List[Any] = field(default_factory=list)
    dropped: List[Dict[str, Any]] = field(default_factory=list)
    snapped: List[Dict[str, Any]] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    stats: Dict[str, Any] = field(default_factory=dict)
    source: str = ''
    # Rev 2 (feature-priority simplification).  wire_class[i] is one of 'silhouette', 'feature',
    # 'structure', 'detail'; wire_region[i] is the index into `regions` of the keep region the wire
    # belongs to, or -1.  regions: [{'kind': 'keep'|'ignore', 'pts': Nx2 (mm), 'source': str}].
    # priority: {'classes': {cls: {drawn, kept, kept_pct, wires, wire_len}}, 'features': [...],
    #            'figure': [Nx2, ...], 'level': int, 'gaps': {...}}  (see priority.py)
    wire_class: List[str] = field(default_factory=list)
    wire_region: List[int] = field(default_factory=list)
    regions: List[Dict[str, Any]] = field(default_factory=list)
    priority: Dict[str, Any] = field(default_factory=dict)
    # >>> M1 stable identities.  wire_ids[i] is the persistent id of wires[i] ("w001", ...).  The list
    # index is still what the geometry code uses; the id is what is shown to people, stored in
    # pattern.json / design.json and written into master_pattern.svg (<path id="w001">).  next_wire_id
    # is the number the next NEW wire gets; ids of removed wires are never reused.
    wire_ids: List[str] = field(default_factory=list)
    next_wire_id: int = 0
    # <<< M1 stable identities

    def __post_init__(self):
        if len(self.wire_ids) != len(self.wires):          # built without ids: number them in order
            self.wire_ids = ['w%03d' % (i + 1) for i in range(len(self.wires))]
        top = max([wire_number(w) for w in self.wire_ids] + [0])
        self.next_wire_id = max(int(self.next_wire_id or 0), top + 1)

    def wire_id(self, i):
        return self.wire_ids[i] if 0 <= i < len(self.wire_ids) else 'w%03d' % (i + 1)

    def wire_no(self, i):
        """The short number shown to people for wires[i] (preview, cut list, reports): derived from its id."""
        return wire_number(self.wire_id(i))

    def wire_label(self, i):
        return 'wire%d' % self.wire_no(i)

    @property
    def frame_ids(self):
        return frame_id_list(self.frame_roles)

    @property
    def card(self):
        return self.params.card

    @property
    def wire(self):
        return self.params.wire

    @property
    def frame_defs(self):
        d = self.params.card.frame_defs
        if d and len(d) == len(self.frames):
            return d
        return describe_frames(self.frames, None, 'explicit')

    @property
    def frame_roles(self):
        return [d['role'] for d in self.frame_defs]

    @property
    def kept_pct(self):
        return self.stats['kept_pct']

    def to_dict(self):
        return dict(
            schema=SCHEMA_VERSION, kind='cloisonne-master-pattern', name=self.name, source=self.source,
            params=self.params.to_dict(),
            frames=[[float(v) for v in r] for r in self.frames],
            frame_defs=_plain(self.frame_defs),          # Rev 2.1: which frame is which, and how it was defined
            wires=[_pts(w) for w in self.wires],
            wires_scad=[_pts(w) for w in self.wires_scad],
            pins=[_xy(p) for p in self.pins],
            dropped=[dict(kind=it['kind'], why=it['why'], at=_xy(it['at']), pts=_pts(it['pts']))
                     for it in self.dropped],
            snapped=[dict(at=_xy(s['at']), d=float(s['d']), to=s['to']) for s in self.snapped],
            notes=list(self.notes), warnings=list(self.warnings),
            stats={k: (int(v) if isinstance(v, (bool, int)) else float(v)) for k, v in self.stats.items()},
            wire_class=list(self.wire_class), wire_region=[int(v) for v in self.wire_region],
            regions=[dict(kind=r['kind'], source=r.get('source', ''), pts=_pts(r['pts'])) for r in self.regions],
            priority=_plain(self.priority),
            wire_ids=list(self.wire_ids), next_wire_id=int(self.next_wire_id), frame_ids=self.frame_ids)

    @classmethod
    def from_dict(cls, d):
        import numpy as np
        return cls(
            wire_ids=list(d.get('wire_ids', [])), next_wire_id=int(d.get('next_wire_id', 0)),
            name=d['name'], source=d.get('source', ''), params=PatternParams.from_dict(d['params']),
            frames=[list(r) for r in d['frames']],
            wires=[_arr(w) for w in d['wires']],
            wires_scad=[_arr(w) for w in d.get('wires_scad', d['wires'])],
            pins=[np.asarray(p, float) for p in d.get('pins', [])],
            dropped=[dict(kind=it['kind'], why=it['why'], at=tuple(it['at']), pts=_arr(it['pts']))
                     for it in d.get('dropped', [])],
            snapped=[dict(at=tuple(s['at']), d=s['d'], to=s['to']) for s in d.get('snapped', [])],
            notes=list(d.get('notes', [])), warnings=list(d.get('warnings', [])),
            stats=dict(d.get('stats', {})),
            wire_class=list(d.get('wire_class', [])), wire_region=list(d.get('wire_region', [])),
            regions=[dict(kind=r['kind'], source=r.get('source', ''), pts=_arr(r['pts'])) for r in d.get('regions', [])],
            priority=dict(d.get('priority', {})))


@dataclass
class Review:
    """Manufacturability review of one Pattern: measurements only, no text.

    cells        [{area, at, art}] every closed cell; art = bounded by at least one art wire
    min_gap      smallest centre-to-centre distance found away from junctions (None = n/a)
    lands        [{land, at}] places where the wall between two grooves is below wire.min_land
    close_len    mm of wire still running parallel closer than min_gap
    open_ends    wire ends touching nothing
    kinks        [{wire, pt, turn, radius}]
    crossings    [{a, b, at}] wires that still cross (must be empty)
    wires        cut list, one dict per wire ID: kind ('straight' | 'bent' | 'closed loop'),
                 length, cut, bends, ends [(what, wire id, mid-wire?)], depth, order (loading), at,
                 score / kinks / short_legs / difficulty ('easy' | 'moderate' | 'hard')
    difficulty   {overall, tally, bends, kinks, short_legs, minutes}
    totals       {art_len, frame_len, points, closed, frame_lens}
    manufacturability   scoring.analyse(): {scores, wires, ranking, hotspots, verdict} (JSON-ready)
    """
    cells: List[Dict[str, Any]] = field(default_factory=list)
    min_gap: Optional[float] = None
    min_gap_at: Optional[Tuple[float, float]] = None
    lands: List[Dict[str, Any]] = field(default_factory=list)
    close_len: float = 0.0
    open_ends: int = 0
    kinks: List[Dict[str, Any]] = field(default_factory=list)
    crossings: List[Dict[str, Any]] = field(default_factory=list)
    wires: List[Dict[str, Any]] = field(default_factory=list)
    difficulty: Dict[str, Any] = field(default_factory=dict)
    totals: Dict[str, Any] = field(default_factory=dict)
    manufacturability: Dict[str, Any] = field(default_factory=dict)   # scoring.analyse(): scores, wires, hotspots

    @property
    def art_cells(self):
        return [c for c in self.cells if c['art']]

    def to_dict(self):
        def wire(q):
            d = dict(q)
            d['ends'] = [dict(to=e[0], wire=e[1], mid_wire=bool(e[2])) for e in q['ends']]
            d['deps'] = sorted(int(j) for j in q['deps'])
            d['at'] = _xy(q['at'])
            for k in ('dev', 'length', 'cut', 'score'):
                d[k] = float(d[k])
            return d
        return dict(
            schema=SCHEMA_VERSION, kind='cloisonne-review',
            cells=[dict(area=float(c['area']), at=_xy(c['at']), art=bool(c['art'])) for c in self.cells],
            min_gap=self.min_gap, min_gap_at=None if self.min_gap_at is None else _xy(self.min_gap_at),
            lands=[dict(land=float(q['land']), at=_xy(q['at'])) for q in self.lands],
            close_len=float(self.close_len), open_ends=int(self.open_ends),
            kinks=[dict(wire=int(k['wire']), at=_xy(k['pt']), turn=float(k['turn']), radius=float(k['radius']))
                   for k in self.kinks],
            crossings=[dict(a=int(c['a']), b=int(c['b']), at=_xy(c['at'])) for c in self.crossings],
            wires=[wire(q) for q in self.wires],
            difficulty=dict(self.difficulty), totals=dict(self.totals),
            manufacturability=dict(self.manufacturability))
