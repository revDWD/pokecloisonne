# Artwork interpreter (M2)

Goal: take COLOUR ARTWORK (a bare illustration, or a photo / scan of a whole trading card) and produce the
simplified outline a person would draw by hand, as black walls on white. That outline goes through the existing
skeleton -> graph -> `generate_pattern` pipeline unchanged. Output is wires only: no colour plan, no filled preview.

Everything is local, free and rule-based. No hosted API is used anywhere. The optional `rembg` package (local model,
see below) is auto-detected and never required.

## Using it

```
python tools/cmp.py trace card.jpg --name mycard --out out/       # route is picked automatically
python tools/cmp.py trace art.png --interpret artwork --subject mask:mask.png --fit image
```

`--interpret auto` classifies the picture: near two-level, low-saturation dark lines on a light ground (or the
inverse) is an outline and takes the old path untouched; anything else is artwork. Force with `outline` / `artwork`.
Outputs, next to the usual files: `auto_outline.png` (black walls on white, the size of the crop) and
`interpretation.png` (the source with the art box, crop, walls, dropped texture, dropped captions and features drawn
on it). In project mode they are registered as previews with roles `auto-outline` and `interpretation`.

## Stages (one module each, `cloisonne/interpret/`)

| # | module | what it does |
|---|---|---|
| 0 | `route`, `panel` | outline vs artwork; finds the illustration panel of a whole card (closed rectangles of long dark axis-aligned lines, leaf-most, largest, >= 12 % of the picture) and crops to its inside. `--art-box` always wins. A bare picture is used whole; a plain dark border strip is stripped |
| 1 | `ink` | finds the ink, measures the dominant bold stroke width, classes ink as bold / thin / fat (pupils) |
| 2 | `subject` | subject vs background as a set of regions; caption boxes (light panel + dark frame + many small marks) found and dropped (`--keep-captions` keeps the box outline only) |
| 3 | `compose` | `--fit subject` (default): subject + `--subject-margin` (0.06) fills the art window; `--fit image`: whole picture. Warns below 8 px/mm |
| 4 | `regions` | partition from bold ink (gaps bridged), colour splits from sharp Lab steps only (smooth gradients stay one region), small pieces merged |
| 5 | `regions`, `walls` | thin line: wall if the colours either side differ (delta E >= 14) or it closes a real cell, else texture and dropped |
| 6 | `features` | compact cells holding a nested dark blob = eyes; protected from smoothing, own tight keep region |
| 7 | `walls` | argmax of blurred one-hot labels (radius from `--min-radius`), fragments dropped, 1 px centre lines, free strokes (crest, spike) kept |
| 8 | `budget` | `--max-difficulty N` (default 75), `--max-wires N` (no default) |

## Subject methods

`border` (rule-based default): the background is the regions that touch the picture border plus whatever joins them
without ink. `grabcut`: OpenCV GrabCut seeded from the border result (so it mostly agrees with it). `rembg`:
local u2netp model (`pip install rembg onnxruntime`; the ~5 MB model downloads once; `CLOISONNE_REMBG_MODEL` picks
another; the large default model is deliberately not used). `mask:FILE`: your own mask, white = subject, same size
as the picture. `auto` = border; if that gives a subject under 3 % or over 85 % of the picture it tries rembg when
installed, then GrabCut.

Measured on the six test images (subject IoU): border and GrabCut 0.96 / 0.94 / 0.95 / 0.81 / 0.94 / 0.96; rembg
0.52 / 0.93 / 0.88 / 0.97 / 0.95 / 0.89. rembg wins on the comet fish (flame tail merges with the background by
colour) and loses on the lantern snail and cactus cat, so it is a fallback, not the default.

## The difficulty ceiling

The budget is an assembly-difficulty ceiling (the `assembly` score from `scoring.py`), not a wire count. If the
score is over `--max-difficulty`, walls are merged cheapest first: colour-only walls, then promoted thin lines, then
structural walls smallest cell first. The silhouette and features are never removed. The search is a bisection, so
a pattern already under the ceiling costs one evaluation. The report says the score before and after and what was
dropped. If dropping walls does not lower the score (merged cells can be harder to form) nothing is dropped and the
note says so. Do not set the ceiling low for its own sake: real hand-made patterns scored 42 and 47.

## What it gets wrong

- Spike, flame and ear tips are shortened or rounded by smoothing; free strokes recover most but not all.
- A subject that is the same colour as the background (comet fish tail) loses part of its boundary under `border`;
  use `--subject rembg` or a `mask:`.
- Flame-like clusters of thin lines can leave small spurs.
- Eyes are found as compact cells with a nested dark blob; a pupil without an iris, or a non-round eye, may be missed.
- Captions are found by shape (light box, dark frame, many small marks), not by reading them.
- Whole-card handling assumes an upright, axis-aligned card. Perspective and rotation are NOT corrected: straighten
  the photo first, or give `--art-box`.

## Correcting it

Look at `interpretation.png`. Wrong crop: `--art-box X0,Y0,X1,Y1`. Wrong subject: `--subject mask:FILE` (paint it in any
editor). Too much detail: raise `--min-cell` or lower `--max-difficulty`; too little: lower `--min-cell`. Then use
the existing `--keep` / `--ignore` regions, or edit the SVG and `from-svg`.

## Tests

`python tests/test_interpret.py [OUT_DIR]` paints the original test art (`tests/art/make_artwork.py`, with ground
truth: subject, ideal outline, texture, eyes, caption, panel), scores every image, prints the old greyscale route's
numbers beside the new route's, and runs stage-level unit tests. Thresholds are in the file's docstring.
