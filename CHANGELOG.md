# Changelog

Revisions are tied to physical validation rounds (see `docs/VALIDATION_LOG.md`).

## Rev 3 in progress - M2: artwork interpreter

- New package `cloisonne/interpret/`: colour artwork (or a whole trading-card photo) is turned into the simplified
  outline a person would draw, then goes through the unchanged skeleton -> graph -> `generate_pattern` pipeline.
  Stages: routing and panel detection, ink and line weight, subject / background, composition, regions and colour
  splits, texture vs wall, features (eyes), smoothing, difficulty budget. Wires only; captions are dropped.
- `analysis.analyse_prepared` (delimited block at the end of `analysis.py`) is the entry point from a wall mask.
  The old line-art path is byte-identical (`tests/regress.sh`; the only stdout change is one added `route:` line).
- CLI (additive): `--interpret auto|outline|artwork`, `--subject auto|border|grabcut|rembg|mask:FILE`,
  `--fit subject|image`, `--subject-margin`, `--keep-captions`, `--max-difficulty N` (default 75 on the artwork
  route; assembly score from `scoring.py`), `--max-wires N`. `--art-box` always wins over panel detection.
  Outputs `auto_outline.png` and `interpretation.png`.
- Optional local `rembg` (small u2netp model) is auto-detected, never required; nothing is sent anywhere.
- Original test art with ground truth in `tests/art/make_artwork.py`; scoring in `tests/test_interpret.py`.

## Direction — 2026-11-30

- Goal restated as "artwork into a cloisonné design". Primary effort moves to artwork
  interpretation, feature classification, user-guided editing and project packages. Plan and
  milestones in `docs/DESIGN_DIRECTION.md`. No code change in this entry.

## Rev 2.1 — frame geometry correction (2026-11-29)

Found by printing the Rev 1 mandrels: the outer and middle loops were too small.

- Card is 63.5 x 88.9 mm (2.5 x 3.5 in), corner radius 3.175 mm. Rev 1 used 63 x 88, r 3.
- The outer wire follows the card perimeter (loop outside 2.500 x 3.500 in). Rev 1 put it
  2.5 mm inside the edge.
- Middle frame is an inset from the card edge, default 3.861 mm (0.152 in, measured on the
  prototype). Art window unchanged in size, re-centred on the new card.
- Frames are derived from card and wire (`derive_frames`), with roles recorded; new options
  `--outer-inset`, `--middle-inset`, `--middle-radius`; `--frames` remains an explicit override.
- Cut list reports each loop's outside size in mm and inches and its mandrel size.
- Wire-set jig: perimeter groove guided all round; datum pads undercut 1.2 mm above the glued
  face; free clearances split (0.5 / 0.1 mm) so the validated 64.0 x 89.0 pocket is unchanged.
- Registration tray is dimensionally identical to the validated Rev 1 print.
- The outer loop is set by hand after the press (its groove stays in the jig, left empty).

## Rev 2 — after the first physical test (2026-11-29)

- **Pattern:** feature-priority simplification: priority classes, keep / ignore regions
  (pixel boxes, painted mask, SVG groups), region-merge of small cells, local gap resolution
  including same-wire hairpins, automatic removal of the art-box border and edge clutter,
  `--detail-level`, `--keep-strength`. Wires never cross; a wall between two fillable cells
  is never dropped.
- **Review:** manufacturing / fidelity / complexity / assembly scores, per-wire difficulty,
  hotspots with fixes, `heatmap.png`, `difficulty.png`, `manufacturing_report.md`,
  `assembly_guide.md`, `cmp.py review` with `--compare` and calibration hooks.
- **Transfer:** inverted-transfer process; jig floor relief with curbs, bend reliefs, band
  notches; new press block, glue spreader, transfer coupon; tape-carrier fallback parts.
  `slot_clear = 0.25` from the tolerance coupon.
- **Software:** single script split into the `cloisonne/` package; JSON outputs and
  `manifest.json`; OpenSCAD driven from Python via `cad/parts.json`; `build`, `make`, `doctor`
  commands; comma arguments survive PowerShell.
- Checked in software only. Not yet run on Windows or on the bench.

## Rev 1 — first system (2026-11-29)

- Master Pattern tracer (`cmp.py`): raster or SVG to wire centre-lines, cut list, 1:1 template.
- Fixtures: registration tray (datum corner), wire-set jig (mirrored grooves, flip transfer,
  hinge fence), frame mandrels, tolerance coupon, optional transfer stamp and pin jig.
- Printed and used once: tray and groove clearance validated; about half the wire transferred;
  frames were mis-sized (fixed in Rev 2.1).
