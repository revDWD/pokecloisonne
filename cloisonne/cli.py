"""Command line of the cloisonne card system (tools/cmp.py is a shim that calls main()).

    trace | from-svg | demo      art -> Master Pattern package          (unchanged from v1)
    build                        pattern -> STLs through OpenSCAD
    make                         trace + show the preview + build       (what make_card.bat runs)
    doctor                       check Python, packages, OpenSCAD, folders
    review                       manufacturability analysis of an existing pattern folder; --compare

Only the standard library is imported at module level, so `build` and `doctor` work (and every
command can explain what is missing) before numpy / OpenCV are installed.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROG = 'cmp.py'


# --------------------------------------------------------------------------
# argument converters
# --------------------------------------------------------------------------
def floats(n):
    def conv(s):
        v = [float(x) for x in s.replace(';', ',').split(',') if x.strip() != '']
        if n and len(v) != n:
            raise argparse.ArgumentTypeError('expected %d comma-separated numbers' % n)
        return v
    return conv


def art_box_arg(s):
    if s.strip().lower() in ('auto', 'full'):
        return s.strip().lower()
    return floats(4)(s)


def frames_arg(s):
    out = []
    for part in s.split(';'):
        if not part.strip():
            continue
        v = [float(x) for x in part.split(',')]
        if len(v) == 4:
            v.append(0.0)
        if len(v) != 5:
            raise argparse.ArgumentTypeError('each frame is x,y,w,h[,corner_r]; separate frames with ";"')
        out.append(v)
    return out


def inset_arg(s):
    """a distance in mm, or 'none' to leave that frame out"""
    if s.strip().lower() in ('none', 'off', 'no'):
        return None
    try:
        return float(s)
    except ValueError:
        raise argparse.ArgumentTypeError('expected a number of mm, or "none"')


# >>> M1 project packages
def add_project_options(p):
    g = p.add_argument_group('project package')
    g.add_argument('--project', default=None, metavar='NAME',
                   help='write / read the project folder <projects-root>/NAME (source/ svg/ previews/ reports/ '
                        'manufacturing/ stls/ and project.json) instead of one flat --out folder')
    g.add_argument('--projects-root', default=None, type=Path, metavar='DIR',
                   help='where projects live (default <install>/projects)')


def output_target(a, name, default_project=False):
    """--out DIR (flat, the old layout) or --project NAME (projects/NAME/) -> project.Layout."""
    from .model import CloisonneError
    from .project import Layout, project_dir
    if a.project and a.out:
        raise CloisonneError('error: give --project NAME or --out DIR, not both')
    if a.project:
        return Layout.for_project(project_dir(a.project, a.projects_root))
    if a.out:
        return Layout.flat(a.out)
    if default_project:
        return Layout.for_project(project_dir(name, a.projects_root))
    raise CloisonneError('error: give --project NAME (writes projects/NAME/) or --out DIR (one flat folder)')


def stored_pattern(layout):
    """The Pattern already stored in this output (to carry wire ids over), or None."""
    from .model import Pattern
    import json
    f = layout.path('pattern.json')
    try:
        return Pattern.from_dict(json.loads(f.read_text(encoding='utf-8'))) if f.is_file() else None
    except Exception:
        return None


def project_source(layout, a, src, kind, name=None):
    """Project mode: copy the input into source/ and return the project.json "input" entry."""
    from . import project
    layout.make_dirs()
    rel = project.add_source(layout.root, src, 'source-art', name=name)
    return dict(file=rel, kind=kind)
# <<< M1 project packages


def add_common(p, tol_default, make=False):
    if make:
        p.add_argument('--out', default=None, type=Path,
                       help='write one flat folder here instead of the project projects/NAME/ (the old layout)')
    else:
        p.add_argument('--out', default=None, type=Path, help='output directory (flat layout); or use --project NAME')
        p.add_argument('--name', default=None, help='pattern_name written to pattern_data.scad')
    add_project_options(p)
    p.add_argument('--zip', action='store_true', help='also write NAME_package.zip (every file listed in manifest.json)')
    p.add_argument('--card-w', type=float, default=None, help='card (blank) width mm (default 63.5 = 2.5 in, or the SVG size)')
    p.add_argument('--card-h', type=float, default=None, help='card (blank) height mm (default 88.9 = 3.5 in, or the SVG size)')
    p.add_argument('--card-r', type=float, default=3.175, help='card corner radius mm (default 3.861 = 0.152 in, measured on the prototype)')
    p.add_argument('--laser', action='store_true', help='also write laser_blank.svg (cut + score file)')
    p.add_argument('--window', type=floats(4), default=None, metavar='X,Y,W,H',
                   help='art window on the card, mm, Y-up from lower-left (default: 47 x 36, centred in X, top edge '
                        '8 mm below the card top = 8.25,44.9,47,36 on the default card)')
    p.add_argument('--outer-inset', type=inset_arg, default=0.0, metavar='MM|none',
                   help='outer frame = the card perimeter: distance from the blank edge to the OUTER FACE of the '
                        'outer wire (default 0 = flush; centre-line = edge + wire-t/2 + this). "none" omits the loop')
    p.add_argument('--middle-inset', type=inset_arg, default=3.861, metavar='MM|none',
                   help='middle frame: distance from the card EDGE to the wire centre-line on all four sides '
                        '(default 3.861 = 0.152 in, measured on the prototype). "none" omits the middle frame')
    p.add_argument('--middle-radius', type=float, default=0.0, help='corner radius of the middle frame centre-line, mm')
    p.add_argument('--frames', type=frames_arg, default=None, metavar='"x,y,w,h,r;..."',
                   help='explicit override: absolute centre-line rectangles instead of the frames derived from the '
                        'card (outer = perimeter, middle = inset, window = --window)')
    p.add_argument('--wire-t', type=float, default=0.28, help='wire thickness mm')
    p.add_argument('--tol', type=float, default=tol_default, help='Ramer-Douglas-Peucker tolerance mm')
    p.add_argument('--min-len', type=float, default=3.0, help='drop open spurs/paths shorter than this, mm')
    p.add_argument('--min-cell', type=float, default=3.0, help='drop closed cells smaller than this, mm^2')
    p.add_argument('--snap', type=float, default=0.6, help='close gaps / merge junctions closer than this, mm')
    p.add_argument('--frame-snap', type=float, default=None,
                   help='extend free ends this close to a frame rectangle onto it (default margin+snap, or 1.4)')
    p.add_argument('--min-gap', type=float, default=1.1,
                   help='parallel wires closer than this (centre to centre) collapse to one, mm (slot + printable land)')
    p.add_argument('--slot-w', type=float, default=0.53, help='groove width of the wire-set jig, for the land report, mm')
    p.add_argument('--min-land', type=float, default=0.45, help='thinnest printable wall between two grooves, mm')
    p.add_argument('--butt-gap', type=float, default=0.25,
                   help='in pattern_data.scad, stop ends that butt a frame/wire this far short of it, mm (0 = touch)')
    p.add_argument('--straight-dev', type=float, default=0.3,
                   help='a wire deviating less than this from its chord is "straight" (will lean in a groove), mm')
    p.add_argument('--parallel-frac', type=float, default=0.6, help='"most of its length" fraction for --min-gap')
    p.add_argument('--min-radius', type=float, default=0.8, help='bends tighter than this are reported as kinks, mm')
    p.add_argument('--kink-angle', type=float, default=60.0, help='a single-vertex turn above this is always a kink, deg')
    p.add_argument('--smooth', action='store_true', help='fillet over-tight corners to --min-radius where legs allow')
    p.add_argument('--through-angle', type=float, default=35.0, help='max deviation to treat a junction as a through-wire, deg')
    p.add_argument('--max-points', type=int, default=1200, help='total point budget')
    p.add_argument('--pin-d', type=float, default=2.0, help='forming pin diameter mm')
    p.add_argument('--pin-angle', type=float, default=35.0, help='place pins at bends sharper than this, deg')
    p.add_argument('--pin-spacing', type=float, default=2.6, help='minimum distance between pin centres mm (never below 2.6)')
    p.add_argument('--max-pins', type=int, default=60)
    add_priority_options(p)


def region_arg(parse):
    def conv(s):
        from . import priority
        try:
            return getattr(priority, parse)(s)
        except ValueError as e:
            raise argparse.ArgumentTypeError(str(e))
    return conv


def add_priority_options(p):
    """Rev 2: feature-priority simplification (see tools/README.md, "Telling the tracer what matters")."""
    g = p.add_argument_group('feature priority')
    g.add_argument('--keep', type=region_arg('parse_rects'), action='append', default=None, metavar='X0,Y0,X1,Y1[;...]',
                   help='rectangle(s) round a feature that must survive (flame, eye, hand): source-image pixels, '
                        'or card mm with the prefix mm: (Y up from the lower-left corner)')
    g.add_argument('--ignore', type=region_arg('parse_rects'), action='append', default=None, metavar='X0,Y0,X1,Y1[;...]',
                   help='rectangle(s) whose contents are not art (card decoration, text): same units as --keep')
    g.add_argument('--keep-poly', type=region_arg('parse_polys'), action='append', default=None, metavar='"x,y x,y x,y ...[;...]"',
                   help='keep region(s) as polygons (same units as --keep)')
    g.add_argument('--ignore-poly', type=region_arg('parse_polys'), action='append', default=None, metavar='"x,y x,y x,y ...[;...]"',
                   help='ignore region(s) as polygons')
    g.add_argument('--priority-mask', type=Path, default=None, metavar='IMAGE',
                   help='a copy of the art image painted over: green = keep, red = ignore (trace / make only)')
    g.add_argument('--min-cell-keep', type=float, default=1.2, help='smallest cell inside a keep region, mm^2')
    g.add_argument('--detail-level', type=int, default=3, choices=(1, 2, 3, 4, 5),
                   help='1 = boldest ... 5 = finest; scales --min-cell and --min-len outside keep regions (silhouette and '
                        'keep regions are not affected)')
    g.add_argument('--no-auto-clutter', action='store_true',
                   help='do not remove the art box border line or small edge-hugging groups of strokes automatically')
    g.add_argument('--auto-features', action='store_true',
                   help='treat compact clusters of tiny cells on the figure outline as keep regions (experimental)')
    g.add_argument('--tip-width', type=float, default=1.0, help='keep regions: narrowest outline tip that stays a cell, mm')
    g.add_argument('--notch-depth', type=float, default=0.8, help='keep regions: shallowest outline notch that is kept, mm')
    g.add_argument('--no-resolve-gaps', action='store_true',
                   help='only report wires closer than --min-gap instead of resolving them locally (Rev 1 behaviour)')
    g.add_argument('--keep-strength', type=int, default=2, choices=(1, 2, 3),
                   help='how much of a keep region survives: 1 = its outline only (inner cells merged, tips kept), '
                        '2 = also inner pieces of at least --min-len (default), 3 = everything down to 2 mm pieces')


def add_trace_options(p):
    p.add_argument('--art-box', type=art_box_arg, default=None, metavar='X0,Y0,X1,Y1|auto|full',
                   help='pixel rectangle holding the artwork. Default "auto": the interior of the largest plain '
                        'rectangular frame found in the image. "full": the whole image')
    p.add_argument('--margin', type=float, default=0.8, help='clear margin inside the art window, mm')
    p.add_argument('--threshold', type=int, default=None, help='ink threshold 0-255 (default: Otsu)')
    p.add_argument('--despeckle', type=int, default=20, help='remove ink blobs smaller than this many pixels')
    # ---- M2 begin: artwork route flags (additive)
    from .interpret.cli_glue import add_artwork_options
    add_artwork_options(p)
    # ---- M2 end


def add_build_options(p):
    p.add_argument('--stl-dir', type=Path, default=None, help='where the STL files go (default <install>/stl)')
    p.add_argument('--only', nargs='+', default=None, metavar='PART',
                   help='build only these parts (names from cad/parts.json; see --list-parts)')
    p.add_argument('--all', action='store_true', dest='all_parts',
                   help='build every part in cad/parts.json, not just the default ones')
    p.add_argument('--list-parts', action='store_true', help='list the parts and stop')
    p.add_argument('--openscad', default=None, metavar='PATH',
                   help='the OpenSCAD executable (default: found automatically; see "doctor")')
    p.add_argument('--timeout', type=int, default=None, metavar='SECONDS', help='give up on one part after this long')


def build_parser():
    ap = argparse.ArgumentParser(prog=PROG, description='Cloisonne Master Pattern: line art -> wire pattern files -> fixtures')
    sub = ap.add_subparsers(dest='cmd', required=True)
    t = sub.add_parser('trace', help='trace a black-on-white line-art raster')
    t.add_argument('image', type=Path)
    add_trace_options(t)
    add_common(t, 0.15)
    s = sub.add_parser('from-svg', help='rebuild all outputs from a (hand-edited) master_pattern.svg')
    s.add_argument('svg', type=Path)
    add_common(s, 0.05)
    d = sub.add_parser('demo', help='generate the original demo line art and trace it (regression test)')
    d.add_argument('--margin', type=float, default=0.8)
    d.add_argument('--threshold', type=int, default=None)
    d.add_argument('--despeckle', type=int, default=20)
    add_common(d, 0.15)
    b = sub.add_parser('build', help='export the fixture STLs with OpenSCAD',
                       description='Export the fixture STLs. With PATTERN_DIR the pattern-dependent parts are '
                                   'named <pattern_name>_<part>.stl; without it the placeholder pattern in cad/ is used.')
    b.add_argument('pattern', nargs='?', default=None, metavar='PATTERN_DIR',
                   help='a project folder, a folder holding pattern_data.scad (or that file), or a name under '
                        '<install>/projects or <install>/patterns')
    add_project_options(b)
    add_build_options(b)
    m = sub.add_parser('make', help='one command: trace ART, show the preview, build the STLs',
                       description='trace ART into the project <install>/projects/NAME (or a flat --out folder), open preview.png, '
                                   'then build the STLs into the project\'s stls/.')
    m.add_argument('image', type=Path, metavar='ART', help='line-art image (dark lines on light; extension optional)')
    m.add_argument('name', nargs='?', default=None, metavar='NAME', help='short name for the card (default: the file name)')
    m.add_argument('art_box_pos', nargs='?', default=None, type=art_box_arg, metavar='X0,Y0,X1,Y1',
                   help='same as --art-box (kept for the old make_card.bat ART NAME BOX form)')
    m.add_argument('--no-build', action='store_true', help='stop after the pattern; build later with "build"')
    m.add_argument('--yes', '-y', action='store_true', help='do not wait for Enter before building')
    m.add_argument('--no-open', action='store_true', help='do not open preview.png')
    add_trace_options(m)
    add_build_options(m)
    add_common(m, 0.15, make=True)
    pj = sub.add_parser('projects', help='list the projects: name, date, wires, verdict')
    pj.add_argument('--projects-root', default=None, type=Path, metavar='DIR', help='default <install>/projects')
    dr = sub.add_parser('doctor', help='check that Python, the packages and OpenSCAD are ready')
    dr.add_argument('--openscad', default=None, metavar='PATH')
    dr.add_argument('--stl-dir', type=Path, default=None)
    add_review_parser(sub)
    return ap


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def params_from_args(a, name):
    """argparse namespace -> model.PatternParams (unresolved: Nones mean "default")."""
    from .model import CardSpec, PatternParams, WireSpec
    return PatternParams(
        name=name,
        card=CardSpec(width=a.card_w, height=a.card_h, corner_r=a.card_r, frames=a.frames,
                      window=tuple(a.window) if a.window is not None else None,
                      outer_inset=a.outer_inset, middle_inset=a.middle_inset, middle_radius=a.middle_radius),
        wire=WireSpec(thickness=a.wire_t, slot_w=a.slot_w, min_land=a.min_land, butt_gap=a.butt_gap),
        tol=a.tol, min_len=a.min_len, min_cell=a.min_cell, snap=a.snap, frame_snap=a.frame_snap, min_gap=a.min_gap,
        parallel_frac=a.parallel_frac, through_angle=a.through_angle, max_points=a.max_points, smooth=a.smooth,
        min_radius=a.min_radius, kink_angle=a.kink_angle, pin_d=a.pin_d, pin_angle=a.pin_angle,
        pin_spacing=a.pin_spacing, max_pins=a.max_pins, straight_dev=a.straight_dev,
        art_box=getattr(a, 'art_box', None), margin=getattr(a, 'margin', 0.8),
        threshold=getattr(a, 'threshold', None), despeckle=getattr(a, 'despeckle', 20),
        # Rev 2: feature priority
        keep_regions=[r for grp in (a.keep or []) + (a.keep_poly or []) for r in grp],
        ignore_regions=[r for grp in (a.ignore or []) + (a.ignore_poly or []) for r in grp],
        priority_mask=str(a.priority_mask) if a.priority_mask else None,
        min_cell_keep=a.min_cell_keep, detail_level=a.detail_level, auto_clutter=not a.no_auto_clutter,
        auto_features=a.auto_features, tip_width=a.tip_width, notch_depth=a.notch_depth,
        resolve_gaps=not a.no_resolve_gaps, keep_strength=a.keep_strength)


def need_tracer():
    """Fail early, with the fix, if a package the tracer needs is missing."""
    from .model import CloisonneError
    from .doctor import PACKAGES, pip_command
    import importlib
    for mod, pip, required, what in PACKAGES:
        if not required:
            continue
        try:
            importlib.import_module(mod)
        except Exception as e:
            raise CloisonneError('error: the Python package "%s" is missing or broken (%s).\n'
                                 '       Install it with:   %s\n'
                                 '       Check everything:  %s doctor'
                                 % (pip.split('>')[0], e, pip_command(pip), PROG))


def open_file(path):
    """Show a file in the user's default viewer.  Best effort: returns False if it could not."""
    try:
        if sys.platform.startswith('win'):
            os.startfile(str(path))                                   # Windows only
        elif sys.platform == 'darwin':
            subprocess.Popen(['open', str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')) or not shutil.which('xdg-open'):
                return False
            subprocess.Popen(['xdg-open', str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception:
        return False


def run_build(a, pattern):
    """Shared by `build` and `make`: run the OpenSCAD driver, print progress and the summary,
    record the STLs in the pattern's manifest (flat) or project.json (project).  Returns the exit code."""
    from . import cad, package, project
    kw = {} if a.timeout is None else dict(timeout=a.timeout)
    stl_dir = a.stl_dir
    root = None
    if pattern is not None:                              # M1: a project folder builds into its own stls/
        f = cad.resolve_pattern_file(pattern)
        if f.parent.name == 'manufacturing' and project.is_project(f.parent.parent):
            root = f.parent.parent
            pattern = f
            stl_dir = stl_dir or root / 'stls'
    rep = cad.build(pattern, stl_dir=stl_dir, only=a.only, openscad=a.openscad, progress=print,
                    all_parts=a.all_parts, **kw)
    print()
    print(cad.summary_table(rep))
    if root is not None:
        project.record(root, 'build', build=rep)
        if getattr(a, 'zip', False):
            project.make_zip(root)
    elif rep.pattern_file is not None:
        pdir = Path(rep.pattern_file).parent
        if package.add_build(pdir, rep) is not None and getattr(a, 'zip', False):
            package.make_zip(pdir)
    if rep.ok:
        print('Done. STL files are in %s' % rep.stl_dir)
    return 0 if rep.ok else 1


def list_parts():
    from . import cad
    for p in cad.load_parts():
        print('%-26s %-10s %-8s %s%s' % (p.name, p.group, 'default' if p.default else '--all', p.what,
                                         '   [needs a pattern]' if p.per_pattern else ''))
    return 0


# --------------------------------------------------------------------------
# commands
# --------------------------------------------------------------------------
def cmd_trace(a, out=None, name=None, layout=None, command='trace'):
    from . import pipeline, project
    from .review import report_text
    need_tracer()
    L = layout or output_target(a, a.image.stem)
    params = params_from_args(a, name or a.name or a.project or a.image.stem)
    run, ref = None, None
    if L.project:                                        # M1: copy the inputs into source/, keep wire ids across re-traces
        run = dict(command=command, input=project_source(L, a, a.image, 'image'))
        if a.priority_mask:
            project.add_source(L.root, a.priority_mask, 'source-mask', name='mask_' + Path(a.priority_mask).name)
        ref = stored_pattern(L)
    # ---- M2 begin: artwork route (None = the line-art route below, unchanged)
    from .interpret import cli_glue
    art = cli_glue.choose_and_run(a, params)
    if art is not None:
        params = art.params
        raw = art.raw
    else:
    # ---- M2 end
        raw = pipeline.analyse(a.image, params)
    if raw.art_box_auto:
        print('auto-detected art box (px): %d,%d,%d,%d   (override with --art-box X0,Y0,X1,Y1)' % raw.art_box)
    res = pipeline.run_from_raw(raw, params, L.root, laser=a.laser, make_zip=a.zip, layout=L if L.project else None,
                                run=run, reference=ref)
    # ---- M2 begin: auto_outline.png / interpretation.png (project: previews/, registered as project files)
    if art is not None:
        if L.project:
            cli_glue.write_images(art, L.root / 'previews',
                                  register=lambda f, role, why: project.register_artifact(L.root, f, 'previews', role, why))
        else:
            cli_glue.write_images(art, L.root)
    # ---- M2 end
    print(report_text(res.pattern, res.review))
    return res


def cmd_from_svg(a):
    from . import pipeline
    from .review import report_text
    need_tracer()
    L = output_target(a, a.svg.stem)
    params = params_from_args(a, a.name or a.project or (a.svg.parent.name if not L.project else None) or a.svg.stem)
    run, ref = None, stored_pattern(L)                   # M1: wires keep their ids (SVG path ids, then pattern.json)
    if L.project:
        inside = os.path.abspath(str(a.svg)).startswith(os.path.abspath(str(L.root)) + os.sep)
        run = dict(command='from-svg', input=None if inside else project_source(L, a, a.svg, 'svg'))
    raw = pipeline.load_svg(a.svg)
    res = pipeline.run_from_raw(raw, params, L.root, laser=a.laser, make_zip=a.zip, layout=L if L.project else None,
                                run=run, reference=ref)
    print(report_text(res.pattern, res.review))
    return 0


def cmd_demo(a):
    need_tracer()
    from dataclasses import replace
    import numpy as np
    import cv2
    from . import pipeline
    from .analysis import analyse_image, detect_art_box, save_png
    from .demo import demo_checks, make_demo_image
    from .review import report_text
    L = output_target(a, 'demo')
    params = params_from_args(a, a.name or a.project or 'demo').resolved()
    L.make_dirs()
    img, box = make_demo_image(params.card_size, params.window)
    png = (L.root / 'source' if L.project else L.root) / 'demo_outline.png'
    save_png(png, img)
    run = dict(command='demo', input=dict(file='source/demo_outline.png', kind='demo')) if L.project else None
    params = replace(params, art_box=list(box))
    thr = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0]
    auto_box = detect_art_box((img <= thr).astype(np.uint8))
    raw = analyse_image(img, params, 'demo_outline.png')
    res = pipeline.run_from_raw(raw, params, L.root, laser=a.laser, make_zip=a.zip, layout=L if L.project else None,
                                run=run, reference=stored_pattern(L) if L.project else None)
    print(report_text(res.pattern, res.review))
    print('demo art box (px): %d,%d,%d,%d' % box)
    return demo_checks(res.pattern, res.review, list(box), auto_box)


def cmd_make(a):
    from .model import sanitize_name
    name = sanitize_name(a.name or a.image.stem).replace(' ', '_')
    L = output_target(a, name, default_project=True)     # M1: projects/NAME/ unless --out is given
    if a.art_box is None and a.art_box_pos is not None:
        a.art_box = a.art_box_pos
    cmd_trace(a, name=name, layout=L, command='make')
    out = Path(os.path.abspath(str(L.root)))
    print('%s "%s" written to %s' % ('Project' if L.project else 'Pattern', name, out))
    print('Look at %s (wire numbers, red = dropped) and %s before printing anything.'
          % (L.path('preview.png').relative_to(L.root).as_posix(), L.path('report.txt').relative_to(L.root).as_posix()))
    if not a.no_open:
        open_file(L.path('preview.png'))
    if a.no_build:
        print('Not building (--no-build). When the pattern is right:  "%s" "%s" build "%s"'
              % (sys.executable, Path(os.path.abspath(sys.argv[0])), out))
        return 0
    if not a.yes and sys.stdin is not None and sys.stdin.isatty():
        try:
            input('Press Enter to build the STLs for this pattern, or Ctrl+C to stop and edit first. ')
        except EOFError:
            pass
    return run_build(a, out)


def cmd_projects(a):
    from . import project
    rows = project.list_projects(a.projects_root)
    root = a.projects_root or project.default_projects_root()
    if not rows:
        print('no projects in %s  (make one with: %s make ART NAME)' % (root, PROG))
        return 0
    print('%-24s %-10s %6s  %-10s %s' % ('project', 'updated', 'wires', 'verdict', 'folder'))
    for d, doc in rows:
        s = doc.get('summary') or {}
        print('%-24s %-10s %6s  %-10s %s' % (doc.get('name', d.name)[:24], (doc.get('updated') or '')[:10],
                                             s.get('wires', '-'), s.get('verdict', '-'), d.name))
    return 0


def cmd_doctor(a):
    from . import doctor
    return 1 if doctor.run(openscad=a.openscad, stl_dir=a.stl_dir) else 0


# --------------------------------------------------------------------------
# review: manufacturability analysis of an existing pattern folder (Rev 2)
# --------------------------------------------------------------------------
def calibrate_arg(s):
    if '=' not in s:
        raise argparse.ArgumentTypeError('expected KEY=VALUE, e.g. seconds_per_bend=20')
    k, v = s.split('=', 1)
    try:
        return k.strip().replace('-', '_'), float(v)
    except ValueError:
        raise argparse.ArgumentTypeError('"%s" is not a number' % v)


def add_review_parser(sub):
    r = sub.add_parser('review', help='re-run the manufacturability review of an existing pattern folder (no tracing)',
                       description='Read pattern.json (or a hand-edited master_pattern.svg) from PATTERN_DIR, run the '
                                   'manufacturability analysis and rewrite report.txt, report.json, '
                                   'manufacturing_report.md, assembly_guide.md, heatmap.png and difficulty.png. '
                                   'The pattern files (SVG, SCAD, cut list) are not touched. '
                                   'With --compare, print a before / after table of every score instead.')
    r.add_argument('pattern', type=Path, nargs='?', default=None, metavar='PATTERN_DIR',
                   help='a project folder, or a folder written by trace / from-svg / make (or its pattern.json / '
                        'master_pattern.svg)')
    add_project_options(r)
    r.add_argument('--compare', type=Path, default=None, metavar='OTHER_DIR',
                   help='the earlier version: print OTHER_DIR (before) against PATTERN_DIR (after); writes nothing')
    r.add_argument('--from', dest='origin', choices=('auto', 'json', 'svg'), default='auto',
                   help='which file is the pattern: pattern.json, master_pattern.svg (rebuilt in memory), or auto = '
                        'the SVG only when it was saved after pattern.json')
    r.add_argument('--out', type=Path, default=None, help='write the review files here instead of into PATTERN_DIR')
    r.add_argument('--no-write', action='store_true', help='print the summary only')
    r.add_argument('--calibrate-minutes-per-wire', type=float, default=None, metavar='MIN',
                   help='bench-time constant: minutes to cut and place one wire (default from calibration.json)')
    r.add_argument('--calibrate', type=calibrate_arg, action='append', default=[], metavar='KEY=VALUE',
                   help='set any constant of cloisonne/calibration.json for this run (repeatable)')
    r.add_argument('--timed-minutes', type=float, default=None, metavar='MIN',
                   help='the bench time you measured for this pattern: prints the time_scale that makes the estimate match')
    r.add_argument('--save-calibration', action='store_true',
                   help='store the constants given above (and the time_scale from --timed-minutes) in calibration.json')
    return r


def cmd_review(a):
    need_tracer()
    from . import mfgreport, package, scoring
    from .model import CloisonneError
    from .review import review_pattern
    over = dict(a.calibrate)
    if a.calibrate_minutes_per_wire is not None:
        over['minutes_per_wire'] = a.calibrate_minutes_per_wire
    try:
        cal, _src = scoring.load_calibration(overrides=over)
    except KeyError as e:
        raise CloisonneError('error: %s' % e.args[0])
    if a.project:
        from .project import project_dir
        a.pattern = project_dir(a.project, a.projects_root)
    if a.pattern is not None and not a.pattern.exists():
        from .project import resolve
        a.pattern = resolve(str(a.pattern), a.projects_root) or a.pattern
    if a.pattern is None:
        raise CloisonneError('error: give PATTERN_DIR (a project or pattern folder) or --project NAME')
    pat, origin = package.load_pattern_dir(a.pattern, a.origin)
    rev = review_pattern(pat, calibration=over)
    mfg = rev.manufacturability
    if a.timed_minutes is not None:
        nominal = mfg['scores']['assembly']['minutes']['nominal']
        scale = cal['time_scale'] * a.timed_minutes / nominal if nominal > 0 else 1.0
        print('measured %.0f min against a nominal estimate of %.0f min: time_scale = %.2f' % (a.timed_minutes, nominal, scale))
        over['time_scale'] = cal['time_scale'] = scale
        rev = review_pattern(pat, calibration=over)
        mfg = rev.manufacturability
    if a.save_calibration:
        print('calibration saved to %s' % scoring.save_calibration(cal))
    if a.compare is not None:
        other, _o = package.load_pattern_dir(a.compare, 'auto')
        orev = review_pattern(other, calibration=over)
        print(mfgreport.compare_text(str(a.pattern), mfg, str(a.compare), orev.manufacturability))
        return 0
    print('\n'.join(mfgreport.summary_lines(pat, rev)[:-3]))
    pdir = a.pattern if a.pattern.is_dir() else a.pattern.parent
    from . import project
    if a.pattern.name == project.PROJECT_FILE:
        pdir = a.pattern.parent
    proot = pdir if project.is_project(pdir) else None
    out = a.out or pdir
    if origin == 'svg':
        print('note: reviewed master_pattern.svg (it is newer than pattern.json, or --from svg). The other files in '
              'this folder still describe the old pattern;')
        if proot is not None:
            print('      rebuild them with:  %s from-svg "%s" --project "%s"' % (PROG, proot / 'svg' / 'master_pattern.svg', proot.name))
        else:
            print('      rebuild them with:  %s from-svg "%s" --out "%s"' % (PROG, pdir / 'master_pattern.svg', pdir))
        if a.out is None:
            return 0
    if a.no_write:
        return 0
    if proot is not None and a.out is None:             # M1 project: files go to their folders, project.json is updated
        package.write_review(out, pat, rev, layout=project.Layout.for_project(proot))
        project.record(proot, 'review', pat, rev)
    else:
        package.write_review(out, pat, rev)
        package.refresh_manifest(out, pat, rev)
    print('wrote report.txt, report.json, design.json, manufacturing_report.md, assembly_guide.md, heatmap.png, '
          'difficulty.png to %s' % out)
    return 0


_COMMA_OPTS = ('--art-box', '--window', '--keep', '--ignore', '--frames')


def _rejoin_split_numbers(argv):
    """PowerShell turns  --art-box 247,361,1322,1114  into five separate arguments (it reads the
    commas as an array).  Put the numbers after these options back together so both shells work.
    For --keep / --ignore, eight or more numbers are regrouped as rectangles of four."""
    import re
    num = re.compile(r'^-?\d+(\.\d+)?$')
    out, i = [], 0
    while i < len(argv):
        tok = argv[i]
        out.append(tok)
        i += 1
        if tok in _COMMA_OPTS:
            run = []
            while i < len(argv) and num.match(argv[i]):
                run.append(argv[i])
                i += 1
            if len(run) > 1:
                if tok in ('--keep', '--ignore') and len(run) > 4 and len(run) % 4 == 0:
                    out.append(';'.join(','.join(run[k:k + 4]) for k in range(0, len(run), 4)))
                else:
                    out.append(','.join(run))
            else:
                out.extend(run)
    return out


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):                # a path the console cannot show must not crash a print
        try:
            stream.reconfigure(errors='replace')
        except Exception:
            pass
    argv = _rejoin_split_numbers(list(sys.argv[1:] if argv is None else argv))
    a = build_parser().parse_args(argv)
    from .model import CloisonneError
    try:
        if a.cmd == 'trace':
            cmd_trace(a)
            return 0
        if a.cmd == 'from-svg':
            return cmd_from_svg(a)
        if a.cmd == 'demo':
            return cmd_demo(a)
        if a.cmd == 'build':
            if a.list_parts:
                return list_parts()
            target = a.pattern
            if a.project:
                from .project import project_dir
                target = project_dir(a.project, a.projects_root)
            elif target is not None and a.projects_root is not None:
                from .project import resolve
                target = resolve(target, a.projects_root) or target
            return run_build(a, target)
        if a.cmd == 'projects':
            return cmd_projects(a)
        if a.cmd == 'make':
            return cmd_make(a)
        if a.cmd == 'doctor':
            return cmd_doctor(a)
        if a.cmd == 'review':
            return cmd_review(a)
    except CloisonneError as e:
        sys.exit(str(e))
    except KeyboardInterrupt:
        sys.exit('\nstopped.')
    return 1


if __name__ == '__main__':
    sys.exit(main())
