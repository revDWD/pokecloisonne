> **Historical document.** The working brief written after the first physical test, with the frame correction appended. Paths in it refer to the development workspace.

# Rev 2 brief — after first physical validation (lead engineer's notes, binding)

Read SPEC.md (v1-v3), README.md and qa/review.md for background. Project root <project root>.

## Physical results reported by the user (real prints, real wire, real glue)
- Tolerance coupon: slot clearance 0.20-0.30 worked best; **0.25 is the new baseline** (groove 0.53 for 0.28 wire).
- Registration tray (3-pad datum corner, 1.0 mm free clearance): excellent, consistent across several
  blanks. **Validated — do not change the registration approach.**
- Wire-set jig, flip transfer: wire shapes and positions came out accurate. **About 50 % of wires
  transferred on the first press; the rest were moved by hand easily.** So wire is not jammed in
  the grooves; a lot of wire simply did not come away with the blank.
- Windows: pattern generation worked (user had to change `python` to `py -3`). STL generation
  failed with a "path issue"; no <name>_*.stl files were produced. Exact error not captured. The
  install lives in a folder whose path contains a space ("...\Pictures\charizard card\cloisonne-system").
- Master Pattern on the user's real card art (a creature with wings, an open-mouth flame and a
  tail flame, drawn as fine line art, 23.7 px/mm, mean line width 0.14 mm): silhouette, head,
  wings, body proportions good. Problems:
  1. Mouth flame and tail flame "simplified too aggressively" — these are small spiky shapes made
     of many tiny cells (0.2-2.9 mm2); the small-cell rule removed their walls one by one and
     what was left is a few disconnected stubs.
  2. Upper-left corner clutter: a card decoration that overlaps the corner of the art box was
     traced as art (fan of short lines + small cells).
  3. The art box's own border line was traced as a big rectangular art wire running parallel to
     the art-window frame only ~0.3-1 mm away.
  4. The report shows 55 places where the land between grooves is below 0.45 mm (min -0.30 mm =
     grooves overlapping) and 93 mm of wire still closer than --min-gap: min-gap is only enforced
     by dropping a wire that is parallel for most of its length, never by local resolution.
  5. 67 kinks, 36 pins; 26 spurs and 32 small cells dropped; KEPT 77 %.

## User's direction for Rev 2
- Simplification must become **feature-priority-driven**, not purely geometry-driven. High
  priority: silhouette, eyes, signature features (flames), major colour boundaries. Low priority:
  card remnants, border clutter, trace artefacts, texture, noise/spurs.
- Expand the manufacturing report into a **manufacturability analysis engine**: overall
  manufacturing score, artistic fidelity score, complexity score, assembly difficulty, risk
  hotspots, heat map of difficult regions, wires ranked by difficulty.
- Improve **first-pass transfer** without losing geometric accuracy.
- **Windows must work without manual edits.**
- Refactor toward a **service architecture** (upload art -> master pattern -> preview ->
  manufacturing package -> download). Do NOT build a website. Make analysis, pattern generation,
  manufacturability review, CAD generation and packaging separate modules with clean interfaces.

## Standing rules
- All test/demo art must be ORIGINAL (no franchise characters or existing card art; do not open
  anything under /mnt/user-data). To exercise the flame problem use an invented creature or object
  with small spiky multi-cell features (e.g. a candle-lantern creature, a comet, a torch).
- OpenSCAD 2021.01 CLI compatibility. Python must run on Windows (pathlib, no shell-isms,
  subprocess with argument lists, never shell=True, paths with spaces everywhere).
- Keep outputs backward compatible unless told otherwise (pattern_data.scad interface is fixed).

## Rev 2.1 — FRAME GEOMETRY CORRECTION (user's physical finding, binding, overrides earlier specs)
The user printed the frame mandrels: outer and middle loops are too small. Root cause is the
lead's original assumption, not a code bug: SPEC v1 hard-coded frame_rects
[2.5,2.5,58,83,2], [5,5,53,78,0], [8,44,47,36,0] (a 2.5 mm margin outside the outer wire) and a
63 x 88 mm card. Reality, from the user and the prototype photo:
- Card/blank is 2.5 x 3.5 in = **63.5 x 88.9 mm**, corner radius 0.125 in = **3.175 mm**.
- **The OUTERMOST wire follows the card perimeter**: its outer face is flush with the blank edge.
  Centre-line = perimeter inset by wire_t/2 (0.14): rect [0.14, 0.14, 63.22, 88.62], r = 3.035.
- Middle frame: a rectangle inset from the card edge by roughly 3.2 mm (lead's estimate from the
  photo; default **3.175 mm = 1/8 in** to the wire centre-line, square corners) — to be confirmed
  by the user, so it must be one obvious parameter.
- Inner art-window frame: "close to correct" already. Keep 47 x 36 mm, centred in X, top edge
  8 mm below the card top: [8.25, 44.9, 47, 36] on the new card size.
Frames must be defined by INTENT (outer = perimeter; middle = inset; window = rect), derived
from card size and wire thickness, not as unrelated absolute rectangles.
The registration tray is validated ("excellent fit, very little play") and was printed with
card 63 x 88 and free_clear 1.0, i.e. a 64.0 x 89.0 pocket holding real 63.5 x 88.9 blanks with
pads on the left/bottom edges. That pocket size and pad arrangement must be preserved when the
card dimensions are corrected (real play is 0.5 mm in X, 0.1 mm in Y).
