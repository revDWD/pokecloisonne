"""Cloisonne card fabrication system: line art -> Master Pattern -> review -> fixtures.

    from cloisonne import pipeline
    from cloisonne.model import PatternParams

    result = pipeline.run('art.png', PatternParams(name='lantern'), 'out/lantern')

Modules (see ARCHITECTURE.md):
    model     data contracts (CardSpec, WireSpec, PatternParams, RawGeometry, Pattern, Review)
    analysis  raster art -> raw polylines in mm
    pattern   raw polylines / SVG -> Pattern
    review    Pattern -> Review, report.txt / cut_list.txt text
    render    preview.png, master_pattern.svg, template_print.svg, laser_blank.svg
    cad       pattern_data.scad, OpenSCAD driver
    package   the manufacturing-package directory, manifest.json, zip
    pipeline  one function per stage and run()
    cli       the command line (tools/cmp.py)

Importing this package is cheap: numpy / OpenCV / shapely load only when a stage that needs
them is imported.
"""
__version__ = '2.0.0'
