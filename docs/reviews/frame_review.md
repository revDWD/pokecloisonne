# Frame geometry review (Rev 2.1) — manufacturing engineering

Scope: the Python package. `cad/` is being corrected by the CAD agent and was only read.
Nothing below has been tried on a bench; the numbers marked *estimate* are engineering
judgment and are exactly what the measurement sheet at the end is meant to replace.

## 1. The four questions

**Why was the outer frame generated smaller than the card?**
Because it was specified that way, not computed wrongly. `SPEC.md:34` fixes
`frame_rects = [ [2.5,2.5,58,83,2.0], [5,5,53,78,0], [8,44,47,36,0] ]` on a card that
`SPEC.md:6`, `:32` and `:44` fix at 63 x 88 mm, r 3. The tracer copied it: before this change
`cloisonne/model.py` had `DEFAULT_CARD = (63.0, 88.0)`, `corner_r = 3.0` and, in
`CardSpec.resolved()`, the fallback
`[[2.5, 2.5, w - 5, h - 5, 2.0], [5, 5, w - 10, h - 10, 0.0], window]`.
So the outer loop was 58 x 83 on the centre-line (58.28 x 83.28 over the wire) — 5.2 mm
narrower and 5.6 mm shorter than a real 63.5 x 88.9 blank — and the middle loop 53 x 78
against the 57.15 x 82.55 the prototype shows. The mandrels reproduced those numbers
faithfully.

**Are card and frame dimensions separate geometries?**
Yes, and that was the defect. The frames were three absolute rectangles with a weak link to
the card (`w - 5`, `w - 10`); nothing tied the outer loop to the outline, nothing used the
wire thickness or the corner radius (the outer radius was a literal 2.0), and nothing said
which rectangle was which. `pattern_data.scad` carried `pat_card_w/h` and `frame_rects` as
unrelated values, and `--frames` / the SVG "frame" layer could replace them with anything.

**Where was the exterior margin introduced?**
`SPEC.md:34` (the 2.5 mm), repeated in the old `CardSpec.resolved()` fallback, in the CLI
help ("default: spec border, inner frame and the art window", card defaults 63 / 88 / 3.0),
in the demo drawing (`cloisonne/demo.py`, card furniture drawn at 2.5 and 5 mm) and in the
old placeholder pattern in `cad/`. No later stage added a margin: generation, review and
rendering only consume `Pattern.frames`.

**Should the card perimeter be the outer-frame reference?**
Yes. The outer wire's OUTER FACE is the card outline, so:

- centre-line = outline inset by `wire_t/2`; radius = `card_r - wire_t/2`. At 63.5 x 88.9,
  r 3.175, wire 0.28: `[0.14, 0.14, 63.22, 88.62, 3.035]`.
- The loop's outside is the blank (63.50 x 88.90 mm = 2.500 x 3.500 in, outside r 3.175);
  its inside, which is the mandrel, is 62.94 x 88.34, r 2.895.
- The other frames are then naturally referenced to the same outline: middle = an inset from
  the card edge, window = a position on the card. Changing the card or the wire moves them
  consistently, and one obvious parameter (`--middle-inset`) carries the unconfirmed number.
- What follows physically: the wire now shares its outer boundary with everything that
  touches the blank's edge — pocket walls, datum pads, glue squeeze-out, blank size
  variation. Section 2.

Implemented in `cloisonne/model.py:87` (`derive_frames`), `:262` (`CardSpec.resolved`);
roles and rules are recorded in `pattern.json` (`frame_defs`) and stated in `report.txt`.

## 2. Manufacturing consequences of a wire ON the blank perimeter

### 2.1 Tolerance stack: nominal loop, purchased blank

Registration is by datum corner (left + bottom, front view), so position error is zero-ish
at those two edges and the whole size difference appears at the RIGHT and TOP edges:

    mismatch at right / top = (loop outside size) - (actual blank size), in full

Contributors (*estimates* until measured): blank cut size ±0.1 to ±0.2; mandrel print
±0.1; hand-wrapped loop coming off the mandrel 0.1 to 0.4 larger than the mandrel
(spring-back and slack, always in the "larger" direction); wire play in a 0.53 groove ±0.12.
A plausible bad case is a loop 0.3 over nominal on a blank 0.1 under: 0.4 mm of overhang on
two edges, against a wire that is 0.28 thick. With the old 2.5 mm margin a 0.4 mm shift was
invisible; at the edge the eye sees roughly 0.1 mm, because bright wire meets wood at a
corner. The validated tray fit (0.5 / 0.1 mm play in a 64.0 x 89.0 pocket, consistent
across blanks) suggests these blanks are close to nominal in Y; X is unknown.

The two directions are not equally bad:

- Wire INBOARD by e: a strip of bare wood e wide outside the wire. Cosmetic; can be sanded
  back to the wire after cure.
- Wire OVERHANGING by e: less than the full 0.28 foot is on glue (none at e >= 0.28), the
  wire snags and peels, fill runs under it and down the edge.

Recommendations:
1. Bias the stack inboard. Never let the loop come out larger than the smallest blank you
   will use. Options, in order of preference: measure the blanks and set `--card-w/--card-h`
   to the SMALLEST of the batch (not the mean); or keep nominal and set `--outer-inset` to
   about half the measured blank spread (0.10 to 0.15); then sand the blank edge flush to
   the wire with a block after cure if a flush look is wanted.
2. Check every loop with calipers against the OUTSIDE size in `cut_list.txt` before it goes
   near glue, and lay it on the blank it is meant for (the assembly guide now says so).
3. Give the outer mandrel a size-compensation parameter in the CAD (undersize by the
   measured spring-back). Until spring-back is measured, expect the first loops to be large.
4. Use one source for the inset. `cad/config.scad` now has `outer_frame_edge_inset` and the
   tracer has `--outer-inset`; set only the tracer's (previews, template and cut list then
   agree with the fixtures) and leave the CAD one at 0, or they add.

### 2.2 At the blank's edge: glue, overhang, inboard

- The film must now reach the edge (the wire's foot is the outer 0.28 mm), so squeeze-out
  goes over the edge. On the blank's edge faces it (a) glues the blank to pads and walls and
  (b) builds a bead that changes where the blank seats on the pads in every later fixture.
  Recommendation: wipe the four edge faces before the blank goes into the jig; keep pads
  clear of the glued face (the CAD agent's glue undercut does this in the wire-set jig);
  put release (packing tape or wax) on pad faces; wipe again while the glue is green after
  the lift.
- Face-down, glue can run into the perimeter groove and fix the wire to the jig rather than
  the blank. The existing flip within 20 s of contact helps; the drop-out test must include
  the outer loop.
- Overhang and inboard: as 2.1. In filling, an inboard wire leaves an unfilled wood ledge;
  an overhanging wire leaks.

### 2.3 Forming the outer loop and placing its joint

- Wrap on a mandrel whose outline is the loop's INSIDE (62.94 x 88.34, r 2.895 at
  defaults). The four r 3 corners will spring open more than the square frames' corners;
  form the corners first, then true the straights against the template.
- Joint: a butt joint on a straight run, at least 10 mm from a corner tangent, on a datum
  edge rather than a free edge (the free edges carry the size error and are the ones pushed
  on), and clear of the datum pads (left edge y 17.6 / 70.4, bottom edge x 31.5, each 8 mm
  long). That leaves the BOTTOM edge between the pad and the right corner: about 47 mm from
  the left edge, front view. `cut_list.txt` gives "bottom edge, three quarters of the way
  from the left" for the outer loop, a quarter for the middle loop (staggered so the two
  joints are not side by side) and the top edge for the window loop (art butts its sides
  and bottom). A joint that springs open pushes outward: keep it off the pads.
- Cut 2 to 3 mm long and trim at the joint on the mandrel.

### 2.4 Loading order; same press or not

- In the jig the perimeter groove has no outer wall of its own, and the loop is the
  springiest piece on the card. Load it LAST (window loop, middle loop, art, stems, outer).
  `cut_list.txt`, `report.txt` and `assembly_guide.md` now give this order.
- Same press: acceptable once blanks and spring-back are measured, because it is the only
  way the loop is placed without hand alignment. For the first cards I recommend pressing
  window + middle + art first and setting the outer loop by hand afterwards, for three
  reasons: first-press transfer is about 50 %, and a half-attached perimeter loop is the
  hardest piece to rescue; a jig-held loop puts the whole blank-size error on two edges,
  while a hand-set loop can be centred on the actual blank (error halved per edge); and it
  keeps edge glue out of the first press. The CAD agent's jig can do either
  (`pattern_2d(perimeter = false)` exists in `config.scad`).

### 2.5 Registration tray during filling

The tray pocket is `blank_t - proud_grip` = 2 mm deep, so the blank stands 1 mm proud and
the wire occupies 3 to 4 mm above the floor: wire and pads never share a height. An
inboard or flush wire therefore does not affect seating at all, and a modest overhang
clears the pad tops too. What does affect seating is cured glue on the edge faces lower
than 1 mm below the face, and fill that has run over the edge. Recommendations: scrape the
edge faces before the first filling stage; do not raise the tray's pads or walls into the
wire's height; if a taller fence is used for the carrier (the CAD agent's `tray_fence_h`),
treat the fence face as a glue surface (release it) and expect an overhanging loop to hold
the blank off the fence by its overhang.

## 3. Measurement sheet

Measure with calipers, 0.01 mm reading. Front view, datum corner bottom-left. Use at least
five blanks from the batch.

| # | Measure | Where | Value | Goes into |
|---|---|---|---|---|
| 1 | Blank width W | near top, middle, near bottom (3 readings per blank) | | `--card-w` and `card_w` in `cad/config.scad`: use the SMALLEST; spread -> `--outer-inset` (half the spread) |
| 2 | Blank height H | near left, middle, near right (3 readings per blank) | | `--card-h` / `card_h`, same rule; keep `card_w + free_clear_x = 64.0`, `card_h + free_clear_y = 89.0` |
| 3 | Blank thickness | 4 corners + centre | | `blank_t` |
| 4 | Corner radius | all 4 corners, radius gauge or a 1/8 in drill shank / printed gauge | | `--card-r` / `card_r` (also sets the outer loop radius) |
| 5 | Edge squareness | diagonal difference, corner to corner | | if over 0.2 mm: datum-edge choice, not a parameter |
| 6 | Wire thickness and height | 5 places along the stock | | `--wire-t` / `wire_t`, `wire_h` |
| 7 | Prototype: middle-frame inset | blank edge to the CENTRE of the middle wire on left, right, top, bottom (or to its outer face, then add wire_t/2) | L: R: T: B: | `--middle-inset` (one number if the four agree within 0.2; otherwise `--frames`) |
| 8 | Prototype: middle-frame corner | square or radiused; radius if any | | `--middle-radius` |
| 9 | Prototype: window size | outside width and height of the window loop, minus wire_t | | `--window` W, H |
| 10 | Prototype: window position | blank left edge to window left wire centre; blank top edge to window top wire centre (and right / bottom as a check) | | `--window` X = left; Y = H - top - window height |
| 11 | Prototype: outer wire | is the outer face flush with the wood on all four sides? gap or overhang per side | L: R: T: B: | `--outer-inset` |
| 12 | Printed outer mandrel | width and height over the faces | | printer XY compensation (CAD) |
| 13 | Outer loop off the mandrel | outside width and height, relaxed on the table; joint gap | | mandrel spring-back compensation (CAD); compare with `cut_list.txt` OUTSIDE 63.50 x 88.90 |
| 14 | Same for the middle and window loops | outside width and height | | compare with `cut_list.txt` (57.43 x 82.83, 47.28 x 36.28) |

## 4. Open points

- Middle inset 3.175 mm is an estimate from a photo (row 7).
- Whether "flush" is wanted to better than about 0.1 mm, or a small deliberate inset plus
  sanding is acceptable (2.1).
- Whether the outer loop goes in the same press on the first cards (2.4).
- Spring-back of the r 3 corners is unknown until row 13 is measured.
- Patterns and SVGs made before Rev 2.1 (63 x 88 card) are rebuilt as they were, with a
  warning; the art should be traced again on the corrected card.
