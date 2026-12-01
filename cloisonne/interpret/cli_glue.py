"""Command-line side of the artwork route: the flags, the routing decision, and writing the two inspection images.

Kept out of cli.py so that file only needs a few clearly delimited lines (see "M2" blocks there)."""
import argparse
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any


def add_artwork_options(p):
    g = p.add_argument_group('artwork route (colour artwork -> automatic outline; see docs/ARTWORK_INTERPRETER.md)')
    g.add_argument('--interpret', choices=('auto', 'outline', 'artwork'), default='auto',
                   help='which route: "outline" = the line-art tracer (the picture is already a clean outline), "artwork" = '
                        'interpret colour artwork into an outline first, "auto" (default) = decide from the picture and say why')
    g.add_argument('--subject', default='auto', metavar='auto|border|grabcut|rembg|mask:FILE',
                   help='how the subject is separated from the background: border (ink-bounded, default), grabcut (OpenCV), rembg '
                        '(optional local package), mask:FILE (a black/white image the size of the picture, white = subject). '
                        'auto = rembg if installed, else border, falling back to grabcut if the result is implausible')
    g.add_argument('--keep-captions', action='store_true', help='keep the OUTLINE of caption boxes (never their text); default: dropped')
    g.add_argument('--fit', choices=('subject', 'image'), default='subject',
                   help='"subject" (default for artwork): fit the subject plus --subject-margin to the art window; "image": the whole '
                        'picture inside its frame, as the line-art route does')
    g.add_argument('--subject-margin', type=float, default=0.06, metavar='FRAC',
                   help='space added round the subject when fitting, as a fraction of its size (default 0.06)')
    g.add_argument('--max-difficulty', type=float, default=75.0, metavar='N',
                   help='artwork route: ceiling on the assembly-difficulty score (0-100, higher = harder; the owner\'s two real patterns '
                        'scored 42 and 47). Over it, walls are dropped (colour-only first, then thin lines, never the silhouette or '
                        'features) until it fits. 0 = no ceiling')
    g.add_argument('--max-wires', type=int, default=None, metavar='N', help='artwork route: optional extra limit on the number of art wires')
    g.add_argument('--no-smooth', action='store_true', help='artwork route smooths corners by default (as --smooth); this turns it off')
    g.add_argument('--wall-smooth', type=float, default=0.5, metavar='X',
                   help='artwork route: smoothing of region shapes as a multiple of the minimum bend radius (default 0.5; 0 = off)')
    return g


@dataclass
class ArtResult:
    params: Any            # PatternParams to use for the pattern (smooth default applied)
    raw: Any               # RawGeometry
    interp: Any            # Interpretation
    image: Any             # BGR source
    notes: list
    route_line: str


def route_line(route, why):
    return 'route: %s (%s)' % (route, why)


def choose_and_run(a, params, say=print):
    """Decide the route for `a.image`.  Returns None for the line-art route, else an ArtResult.  Prints the route taken."""
    from .. import analysis
    from ..model import CloisonneError
    from . import InterpretParams, artwork_route, route as rt
    mode = getattr(a, 'interpret', 'auto')
    if mode == 'outline':
        say(route_line('outline', '--interpret outline'))
        return None
    img = analysis.load_color(a.image)
    if img is None:
        return None                                       # let the line-art route report the unreadable file
    if mode == 'auto':
        r, why, _ = rt.classify(img)
        say(route_line(r, why))
        if r == 'outline':
            return None
    else:
        say(route_line('artwork', '--interpret artwork'))
    box = getattr(a, 'art_box', None)
    ip = InterpretParams(subject=a.subject, keep_captions=a.keep_captions, fit=a.fit, subject_margin=a.subject_margin,
                         art_box=box if box not in (None, 'auto') else None, smooth=a.wall_smooth)
    if a.subject.startswith('mask:'):
        if not Path(a.subject[5:]).is_file():
            raise CloisonneError('error: subject mask not found: %s' % a.subject[5:])
    eff = params if (a.no_smooth or params.smooth) else replace(params, smooth=True)
    if a.no_smooth:
        eff = replace(params, smooth=False)
    md = a.max_difficulty if a.max_difficulty and a.max_difficulty > 0 else None
    res = artwork_route(img, eff, ip, name=Path(a.image).name, max_difficulty=md, max_wires=a.max_wires)
    it = res.interp
    say('interpreted the artwork: art box %d,%d,%d,%d (%s), subject by %s, %d feature(s), %d caption box(es) dropped, %.1f px/mm'
        % (it.art_box + (it.info['layout'], it.info['subject_method'], it.info['n_features'], len(it.caption_boxes), it.px_per_mm)))
    for w in it.warnings:
        say('warning: ' + w)
    for n in res.notes:
        say(n)
    return ArtResult(params=eff, raw=res.raw, interp=it, image=img, notes=res.notes, route_line='')


def write_images(art, out_dir, say=print, register=None):
    """auto_outline.png and interpretation.png into out_dir.  register(path, role, description) is called for each when given."""
    from ..analysis import save_png
    from . import draw
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    items = (('auto_outline.png', draw.outline_image(art.interp), 'auto-outline',
              'the automatic outline: black walls on white, the size of the crop; edit it in a paint program and trace it again'),
             ('interpretation.png', draw.interpretation_image(art.image, art.interp), 'interpretation',
              'the source with what was decided: walls, subject outline, dropped texture, captions, features, art box'))
    for name, img, role, desc in items:
        save_png(out / name, img)
        if register:
            register(out / name, role, desc)
    say('wrote auto_outline.png and interpretation.png to %s' % out)
