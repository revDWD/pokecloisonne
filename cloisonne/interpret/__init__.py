"""Artwork interpreter (M2): colour artwork -> a clean wall mask, as if a person had drawn the outline.

    from cloisonne.interpret import interpret, InterpretParams
    it = interpret(image_bgr, InterpretParams())        # -> Interpretation (all coordinates: source image px)
    it.wall_mask      bool HxW   thin centre lines of the walls that should become wire
    it.subject        bool HxW
    it.crop           (x0, y0, x1, y1) composition rectangle (what is mapped into the card's art window)
    it.keep / it.ignore   polygons (Nx2 px) for the priority system (features, captions)
    it.decisions      human-readable list of what was decided and why

The wall mask is then fed through the existing skeleton -> graph -> generate_pattern pipeline
(analysis.analyse_prepared) exactly as a hand-made outline would be.  Stages, each in its own
module and individually testable:

    route.py     0  outline or artwork?
    panel.py     0  where is the illustration (whole card / framed picture / bare picture)
    ink.py       1  ink mask, stroke widths, bold (structural) vs thin (texture) ink
    subject.py   2  subject / background (border, grabcut, rembg, supplied mask), caption boxes
    compose.py   3  fit the subject to the card's art window, px per mm
    regions.py   4,5  partition by structural ink, colour splits, thin-line decisions
    features.py  6  eyes and other small high-contrast shapes -> keep regions
    walls.py     7  smoothing and the wall mask
    budget.py    8  coarsening against the assembly-difficulty ceiling
    draw.py         auto_outline.png and interpretation.png
    run.py          interpret() and the artwork route used by the command line

This package imports numpy and OpenCV (and scikit-image / shapely lazily); nothing here prints.
"""
from .params import InterpretParams, Interpretation
from .run import interpret, artwork_route, ArtworkResult

__all__ = ['InterpretParams', 'Interpretation', 'interpret', 'ArtworkResult']
