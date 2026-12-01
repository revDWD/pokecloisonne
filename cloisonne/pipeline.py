"""The pipeline: one function per stage, and run() that chains them.

    analyse  ->  generate_pattern  ->  review  ->  render  ->  cad  ->  package
    (image)      (RawGeometry)        (Pattern)    (files)    (scad,    (reports, json,
                                                               STLs)     manifest, zip)

Every stage can be called alone; the first three are pure (no files, no printing).  The heavy
imports happen inside the functions, so importing this module is cheap.
"""
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional


# --------------------------------------------------------------------------
# pure stages
# --------------------------------------------------------------------------
def analyse(src, params, source_name=None):
    """Raster line art -> RawGeometry.  src: path, encoded bytes, or a greyscale uint8 array."""
    from . import analysis
    return analysis.analyse(src, params, source_name)


def load_svg(src, name=None):
    """Hand-edited master_pattern.svg (path or bytes) -> RawGeometry.  The SVG counterpart of
    analyse(): follow it with generate_pattern()."""
    from . import pattern, ids
    raw = pattern.load_svg(src, name)
    raw.id_refs = ids.read_svg_wire_ids(src)          # M1: wire ids written by master_svg survive the round trip
    return raw


def generate_pattern(raw, params, reference=None):
    """RawGeometry -> Pattern (cleaning, simplification, wires, pins), with stable wire ids.

    reference  an earlier model.Pattern (e.g. the stored pattern.json): wires that lie on one of its wires
               keep its id.  Ids written in the SVG (raw.id_refs) are matched first."""
    from . import pattern, ids
    pat = pattern.generate_pattern(raw, params)
    refs = list(getattr(raw, 'id_refs', None) or [])
    seen = [i for i, _ in refs]
    ids.carry_ids(pat, refs)
    if reference is not None:
        ids.carry_ids(pat, list(zip(reference.wire_ids, reference.wires)), next_id=reference.next_wire_id)
        seen += list(reference.wire_ids)
    return ids.finish_ids(pat, seen)


def review(pattern):
    """Pattern -> Review (gaps, lands, kinks, lean, cut list, difficulty)."""
    from . import review as _review
    return _review.review_pattern(pattern)


# --------------------------------------------------------------------------
# stages that write files
# --------------------------------------------------------------------------
def render(pattern, review, out_dir, image=None, laser=False):
    """preview.png, master_pattern.svg, template_print.svg (+ laser_blank.svg) -> {name: path}."""
    from . import render as _render
    return _render.render_all(out_dir, pattern, review, image=image, laser=laser)


def cad(pattern, out_dir, build=False, stl_dir=None, only=None, openscad=None, progress=None, all_parts=False):
    """pattern_data.scad into out_dir, and with build=True the STLs through OpenSCAD.
    Returns {'scad': path, 'build': cad.BuildReport or None}."""
    from . import cad as _cad
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    scad = out / 'pattern_data.scad'
    _cad.write_scad(scad, pattern)
    rep = (_cad.build(scad, stl_dir=stl_dir, only=only, openscad=openscad, progress=progress, all_parts=all_parts)
           if build else None)
    return dict(scad=scad, build=rep)


def package(pattern, review, out_dir, build_report=None, laser=False, make_zip=False):
    """report.txt, cut_list.txt, report.json, pattern.json and manifest.json for the artifacts
    already in out_dir (run render() and cad() first), optionally a zip.  Returns the manifest."""
    from . import package as _package
    _package.write_reports(out_dir, pattern, review)
    man = _package.write_manifest(out_dir, pattern, review, options=dict(laser=bool(laser)))
    if build_report is not None:
        man = _package.add_build(out_dir, build_report)
    if make_zip:
        _package.make_zip(out_dir)
    return man


# --------------------------------------------------------------------------
# the whole chain
# --------------------------------------------------------------------------
@dataclass
class PipelineResult:
    raw: Any                      # model.RawGeometry
    pattern: Any                  # model.Pattern
    review: Any                   # model.Review
    out_dir: Path
    files: Dict[str, Path]        # renderings
    manifest: Dict[str, Any]
    build: Optional[Any] = None   # cad.BuildReport when build_stl=True


def run(src, params, out_dir, svg=False, source_name=None, laser=False, build_stl=False, stl_dir=None,
        only=None, openscad=None, make_zip=False, progress=None):
    """analyse -> generate_pattern -> review -> render -> cad -> package.

    src     the artwork: image path / bytes / array, or with svg=True a master_pattern.svg
    params  model.PatternParams
    Raises model.CloisonneError for problems the user can fix.
    """
    raw = load_svg(src, source_name) if svg else analyse(src, params, source_name)
    return run_from_raw(raw, params, out_dir, laser=laser, build_stl=build_stl, stl_dir=stl_dir, only=only,
                        openscad=openscad, make_zip=make_zip, progress=progress)


def run_from_raw(raw, params, out_dir, laser=False, build_stl=False, stl_dir=None, only=None, openscad=None,
                 make_zip=False, progress=None):
    """The chain from an existing RawGeometry (see run())."""
    out = Path(out_dir)
    pat = generate_pattern(raw, params)
    rev = review(pat)
    files = render(pat, rev, out, image=raw.image, laser=laser)
    c = cad(pat, out, build=build_stl, stl_dir=stl_dir, only=only, openscad=openscad, progress=progress)
    man = package(pat, rev, out, build_report=c['build'], laser=laser, make_zip=make_zip)
    return PipelineResult(raw=raw, pattern=pat, review=rev, out_dir=out, files=files, manifest=man, build=c['build'])
