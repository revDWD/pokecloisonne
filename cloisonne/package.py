"""The manufacturing package: one directory (optionally zipped) holding everything needed to
make a card, with a manifest.json that says what each file is.

    manifest = write_package(out_dir, pattern, review, image=raw.image, laser=False, make_zip=False)

Files written (roles in brackets are the manifest's "role" field):
    master_pattern.svg  [pattern-editable]    template_print.svg [print-template]
    pattern_data.scad   [cad-interface]       preview.png        [preview]
    report.txt          [report-text]         cut_list.txt       [cut-list-text]
    report.json         [report-data]         pattern.json       [pattern-data]
    manufacturing_report.md [manufacturing-report]   assembly_guide.md [assembly-guide]
    heatmap.png         [heatmap]             difficulty.png     [difficulty-map]
    laser_blank.svg     [laser]  (only with laser=True)
    <name>_*.stl        [stl]    (added by add_build() after cad.build())
    manifest.json                <name>_package.zip (only with make_zip=True)

master_pattern.svg, template_print.svg, pattern_data.scad and cut_list.txt are byte-for-byte what
tools/cmp.py always wrote.  report.txt starts with the MANUFACTURABILITY SUMMARY (Rev 2) and
continues with the old text unchanged; report.json has the extra key "manufacturability".
"""
import hashlib
import json
import os
import zipfile
from pathlib import Path

from . import __version__
from .model import SCHEMA_VERSION

MANIFEST = 'manifest.json'

# file name -> (role, media type, description)
ROLES = {
    'master_pattern.svg': ('pattern-editable', 'image/svg+xml',
                           'the Master Pattern, editable in Inkscape (layers "frame" and "art"); feed back with from-svg'),
    'template_print.svg': ('print-template', 'image/svg+xml',
                           'US-Letter 1:1 sheet: front view, mirrored view, 50 mm calibration bar'),
    'laser_blank.svg': ('laser', 'image/svg+xml', 'laser file: red = cut outline, blue = score lines'),
    'pattern_data.scad': ('cad-interface', 'text/plain', 'wire / frame / pin data read by the OpenSCAD fixtures'),
    'preview.png': ('preview', 'image/png', 'picture of the pattern with wire IDs, kinks, pins and dropped geometry'),
    'report.txt': ('report-text', 'text/plain',
                   'manufacturability summary (scores, hardest wires, hotspots, verdict), then every measurement'),
    'manufacturing_report.md': ('manufacturing-report', 'text/markdown',
                                'manufacturability analysis: scores with reasons and formulas, hotspots with fixes, '
                                'every wire ranked by difficulty; shows heatmap.png and difficulty.png'),
    'assembly_guide.md': ('assembly-guide', 'text/markdown',
                          'the inverted-transfer procedure for this pattern: loading order, wires to watch, hotspot warnings'),
    'heatmap.png': ('heatmap', 'image/png', 'difficulty heat map of the art window with the hotspots numbered as in the report'),
    'difficulty.png': ('difficulty-map', 'image/png', 'wires coloured by fabrication difficulty, with IDs and a ranked legend'),
    'cut_list.txt': ('cut-list-text', 'text/plain', 'every wire: type, formed and cut length, ends, loading order'),
    'report.json': ('report-data', 'application/json',
                    'the review as data (Review.to_dict()); key "manufacturability" holds scores, per-wire metrics, hotspots'),
    'design.json': ('design-graph', 'application/json',
                    'cells, walls and junctions derived from the pattern (design.Design.to_dict()); not yet the source of truth'),
    'pattern.json': ('pattern-data', 'application/json', 'the pattern as data (Pattern.to_dict()); Pattern.from_dict() reloads it'),
}


def _sha256(path):
    h = hashlib.sha256()
    with open(str(path), 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def _entry(out_dir, path, role, media, what):
    path = Path(path)
    try:
        rel = Path(os.path.relpath(str(path), str(out_dir))).as_posix()
    except ValueError:                       # different drive on Windows
        rel = None
    inside = rel is not None and not rel.startswith('..')
    return dict(file=rel if inside else str(path), in_package=inside, role=role, media_type=media,
                description=what, bytes=path.stat().st_size, sha256=_sha256(path))


def write_json(path, data):
    Path(path).write_text(json.dumps(data, indent=1, sort_keys=True) + '\n', encoding='utf-8')


def write_review(out_dir, pattern, review, images=True, layout=None):
    """Everything that depends only on the review: report.txt, report.json, design.json,
    manufacturing_report.md, assembly_guide.md and (images=True) heatmap.png, difficulty.png.
    Returns the report text.  Used by write_reports() and by `cmp.py review`, which must not touch the
    pattern files.  layout: a project.Layout (default: everything flat in out_dir)."""
    from .review import report_text
    from . import design, guide, mfgreport, project
    L = layout or project.Layout.flat(out_dir)
    L.make_dirs()
    rep = report_text(pattern, review)
    L.path('report.txt').write_text(rep, encoding='utf-8')
    write_json(L.path('report.json'), review.to_dict())
    write_json(L.path('design.json'), design.build_design(pattern).to_dict())
    links = dict(heatmap=L.link('manufacturing_report.md', 'heatmap.png'),
                 difficulty=L.link('manufacturing_report.md', 'difficulty.png'))
    L.path('manufacturing_report.md').write_text(mfgreport.report_md(pattern, review, links=links), encoding='utf-8')
    glinks = {f: L.link('assembly_guide.md', f) for f in ('preview.png', 'difficulty.png', 'template_print.svg', 'cut_list.txt', 'heatmap.png')}
    L.path('assembly_guide.md').write_text(guide.assembly_guide_md(pattern, review, links=glinks), encoding='utf-8')
    if images:
        from . import render
        render.write_heatmap(L.path('heatmap.png'), pattern, review)
        render.write_difficulty(L.path('difficulty.png'), pattern, review)
    return rep


def write_reports(out_dir, pattern, review, images=True, layout=None):
    """report.txt, cut_list.txt, report.json, pattern.json, design.json, manufacturing_report.md,
    assembly_guide.md, heatmap.png, difficulty.png.  Returns the report text."""
    from .review import cut_list_text
    from . import project
    L = layout or project.Layout.flat(out_dir)
    rep = write_review(out_dir, pattern, review, images=images, layout=L)
    L.path('cut_list.txt').write_text(cut_list_text(pattern, review), encoding='utf-8')
    d = pattern.to_dict()
    if L.project:
        d['params'] = project.relativize_params(d['params'], L.root)
    write_json(L.path('pattern.json'), d)
    return rep


def refresh_manifest(out_dir, pattern, review):
    """After write_review() into an existing package: re-list the files (sizes, checksums) and
    renew the summary, keeping the manifest's options, STL entries and build record.
    No-op (returns None) when out_dir has no manifest."""
    out = Path(out_dir)
    old = read_manifest(out)
    if old is None:
        return None
    man = write_manifest(out, pattern, review, options=old.get('options'))
    man['artifacts'] += [a for a in old.get('artifacts', []) if a.get('role') == 'stl']
    if 'build' in old:
        man['build'] = old['build']
    write_json(out / MANIFEST, man)
    return man


def _score_summary(review):
    """The manufacturability headline numbers for manifest["summary"] (empty for an old Review)."""
    m = getattr(review, 'manufacturability', None)
    if not m:
        return {}
    s = m['scores']
    t = s['assembly']['minutes']
    return dict(manufacturing_score=round(s['manufacturing']['score'], 1), manufacturing_band=s['manufacturing']['band'],
                fidelity_score=round(s['fidelity']['score'], 1), fidelity_band=s['fidelity']['band'],
                complexity_score=round(s['complexity']['score'], 1), complexity_band=s['complexity']['band'],
                assembly_difficulty=round(s['assembly']['score'], 1), assembly_band=s['assembly']['band'],
                bench_minutes=[round(t['low']), round(t['high'])], bench_minutes_calibrated=False,
                hotspots=len(m['hotspots']), verdict=m['verdict']['decision'], verdict_reason=m['verdict']['reason'])


def summary_of(pattern, review):
    """The headline numbers of a pattern: manifest.json "summary" and project.json "summary"."""
    return dict(wires=len(pattern.wires), art_wire_mm=round(review.totals['art_len'], 1),
                kept_pct=round(pattern.stats['kept_pct'], 1), dropped=len(pattern.dropped),
                kinks=len(review.kinks), pins=len(pattern.pins), art_cells=len(review.art_cells),
                thin_lands=len(review.lands), crossings=len(review.crossings),
                difficulty=review.difficulty['overall'], warnings=len(pattern.warnings),
                **_score_summary(review))


def write_manifest(out_dir, pattern, review, options=None):
    """manifest.json for whatever known artifacts are present in out_dir.  Returns the manifest."""
    out = Path(out_dir)
    arts = [_entry(out, out / f, *ROLES[f]) for f in ROLES if (out / f).is_file()]
    man = dict(
        schema=SCHEMA_VERSION, kind='cloisonne-manufacturing-package', generator='cloisonne %s' % __version__,
        name=pattern.name, source=pattern.source,
        parameters=pattern.params.to_dict(), options=dict(options or {}),
        summary=summary_of(pattern, review),
        artifacts=arts)
    write_json(out / MANIFEST, man)
    return man


def read_manifest(out_dir):
    p = Path(out_dir) / MANIFEST
    return json.loads(p.read_text(encoding='utf-8')) if p.is_file() else None


def add_build(out_dir, build_report):
    """Record the STLs of a cad.BuildReport in out_dir/manifest.json (no-op without a manifest).
    STLs outside the package directory are listed by absolute path with in_package = false."""
    out = Path(out_dir)
    man = read_manifest(out)
    if man is None:
        return None
    parts = {r.name: r for r in build_report.results if r.ok}
    from .cad import load_parts
    what = {p.name: p.what for p in load_parts()}
    keep = [a for a in man['artifacts'] if not (a['role'] == 'stl' and a.get('part') in parts)]
    for name, r in parts.items():
        e = _entry(out, r.stl, 'stl', 'model/stl', what.get(name, ''))
        e['part'] = name
        keep.append(e)
    man['artifacts'] = keep
    man['build'] = dict(openscad=build_report.openscad, version=build_report.version, ok=build_report.ok,
                        failed=[r.name for r in build_report.results if not r.ok])
    write_json(out / MANIFEST, man)
    return man


def make_zip(out_dir, zip_path=None):
    """Zip every artifact listed in the manifest (plus the manifest).  Returns the zip path."""
    out = Path(out_dir)
    man = read_manifest(out)
    if man is None:
        raise FileNotFoundError('%s has no %s' % (out, MANIFEST))
    zip_path = Path(zip_path) if zip_path else out / ('%s_package.zip' % man['name'].replace(' ', '_'))
    with zipfile.ZipFile(str(zip_path), 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(str(out / MANIFEST), MANIFEST)
        for a in man['artifacts']:
            src = (out / a['file']) if a['in_package'] else Path(a['file'])
            if src.is_file():
                z.write(str(src), a['file'] if a['in_package'] else 'stl/' + src.name)
    return zip_path


def write_package(out_dir, pattern, review, image=None, laser=False, make_zip_file=False):
    """Write the complete package directory.  Returns (manifest, report text)."""
    from . import render, cad
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    render.render_all(out, pattern, review, image=image, laser=laser)
    cad.write_scad(out / 'pattern_data.scad', pattern)
    rep = write_reports(out, pattern, review)
    man = write_manifest(out, pattern, review, options=dict(laser=bool(laser)))
    if make_zip_file:
        make_zip(out)
    return man, rep


def load_pattern_dir(path, prefer='auto', params=None):
    """Load the pattern stored in a package folder, without re-tracing any artwork.

    path    a folder holding pattern.json and / or master_pattern.svg, or one of those files
    prefer  'json' | 'svg' | 'auto'.  auto = pattern.json, unless master_pattern.svg was saved more
            than 2 s after it (a hand edit), in which case the SVG is rebuilt in memory
    Returns (Pattern, origin) with origin 'json' or 'svg'.  Raises CloisonneError if neither exists.
    The SVG route runs pattern generation with the parameters stored in pattern.json when it is
    there (else `params`, else the from-svg defaults, tol 0.05)."""
    from dataclasses import replace
    from .model import CloisonneError, Pattern, PatternParams
    p = Path(path)
    if p.is_file():
        if p.name == 'project.json':
            return load_pattern_dir(p.parent, prefer, params)
        js = p if p.suffix.lower() == '.json' else p.parent / 'pattern.json'
        svg = p if p.suffix.lower() == '.svg' else p.parent / 'master_pattern.svg'
        if p.suffix.lower() in ('.json', '.svg') and prefer == 'auto':
            prefer = p.suffix.lower()[1:]
    elif (p / 'project.json').is_file():                       # M1 project folder
        js, svg = p / 'reports' / 'pattern.json', p / 'svg' / 'master_pattern.svg'
    else:
        js, svg = p / 'pattern.json', p / 'master_pattern.svg'
    has_js, has_svg = js.is_file(), svg.is_file()
    if not has_js and not has_svg:
        raise CloisonneError('error: %s has neither pattern.json nor master_pattern.svg.\n'
                             '       Give the folder written by "trace", "from-svg" or "make".' % p)
    if prefer == 'auto':
        prefer = 'svg' if (has_svg and (not has_js or svg.stat().st_mtime > js.stat().st_mtime + 2.0)) else 'json'
    if prefer == 'svg' and not has_svg:
        raise CloisonneError('error: %s not found' % svg)
    if prefer == 'json' and not has_js:
        raise CloisonneError('error: %s not found' % js)
    stored = None
    if has_js:
        try:
            stored = Pattern.from_dict(json.loads(js.read_text(encoding='utf-8')))
        except (ValueError, KeyError, TypeError) as e:
            if prefer == 'json':
                raise CloisonneError('error: cannot read %s (%s)' % (js, e))
    if prefer == 'json':
        return stored, 'json'
    from . import pipeline
    if params is None:
        params = (replace(stored.params, tol=0.05) if stored is not None
                  else PatternParams(name=svg.parent.name or svg.stem, tol=0.05))
    raw = pipeline.load_svg(svg)
    pat = pipeline.generate_pattern(raw, params, reference=stored)
    if stored is not None:
        carry_reference(pat, stored)
    return pat, 'svg'


def carry_reference(pattern, stored, tol=0.6):
    """Make an edited pattern answer to the ORIGINAL drawing, so its fidelity score can be compared
    with the stored one.  `pattern` was rebuilt from a hand-edited SVG; `stored` is the pattern.json
    written when the artwork was traced.  Adds to pattern.dropped everything the trace dropped plus
    every stretch (>= 1 mm) of a stored wire that is no longer within `tol` mm of a wire (kind
    'edited out'), and sets stats drawn_len to the original's.  The per-class priority table is
    removed because it described the old wires.  Modifies and returns `pattern`."""
    import numpy as np
    import shapely
    from shapely.geometry import LineString
    new = shapely.union_all([LineString(w) for w in pattern.wires]) if pattern.wires else None
    gone = []
    for w in stored.wires:
        ls = LineString(w)
        s_ = np.arange(0.0, ls.length + 1e-9, 0.25)
        pts = shapely.line_interpolate_point(ls, s_)
        miss = np.ones(len(s_), bool) if new is None else shapely.distance(pts, new) > tol
        xy = shapely.get_coordinates(pts)
        k = 0
        while k < len(s_):
            if not miss[k]:
                k += 1
                continue
            j = k
            while j + 1 < len(s_) and miss[j + 1]:
                j += 1
            if s_[j] - s_[k] >= 1.0:
                seg = xy[k:j + 1]
                gone.append(dict(kind='edited out', pts=seg, at=(float(seg[:, 0].mean()), float(seg[:, 1].mean())),
                                 why='in the stored pattern, not in the edited SVG (%.1f mm)' % (s_[j] - s_[k])))
            k = j + 1
    pattern.dropped = list(stored.dropped) + gone + [d for d in pattern.dropped]
    kept = sum(float(LineString(w).length) for w in pattern.wires)
    drawn = max(float(stored.stats.get('drawn_len', kept)), kept)
    pattern.stats = dict(pattern.stats, drawn_len=drawn, kept_len=kept, kept_pct=100.0 * kept / drawn if drawn else 100.0)
    if isinstance(getattr(pattern, 'priority', None), dict):
        pattern.priority = {k: v for k, v in pattern.priority.items() if k not in ('classes', 'features')}
    pattern.fidelity_reference = 'the original trace stored in pattern.json'
    return pattern
