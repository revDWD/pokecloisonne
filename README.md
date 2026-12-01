# pokecloisonne — Cloisonné Card Fabrication System (Rev 2.1)

A repeatable way to get wire artwork onto card blanks: trace the art into a
**Cloisonné Master Pattern**, review how buildable it is, print a jig that holds every wire
in position, then transfer all the wire to the blank in one press.

**Status.** Rev 1 was printed and used once. Validated on the bench: the registration tray
(datum-corner fit), a 0.25 mm groove clearance, and accurate wire shape and position from
the wire-set jig. About half of the wire transferred on the first press. Rev 2 targets that
transfer step, the quality of pattern simplification, and the Windows build. **Everything
new in Rev 2 is checked in software only**: the relieved jig floor, the inverted-transfer
procedure, the scores and the Windows build path have not been tried on a bench or a
Windows machine yet.

The files in `projects/demo/stls/` named `demo_*` use an original lighthouse test drawing. Replace it
with your own art using `make_card.bat` (see "Making a new card").

## What changed in Rev 2

| Area | Change |
|------|--------|
| Frames (2.1) | The outer wire now follows the card perimeter (outside 2.500 x 3.500 in), the middle frame is an inset from the card edge (default 0.152 in = 3.861 mm, measured on the prototype), and the card is 63.5 x 88.9 mm, r 3.175. Frames are derived from the card and wire, not fixed rectangles. Mandrels from Rev 1 are the wrong size: reprint. The registration tray is unchanged. |
| Transfer | Inverted transfer: hinge the blank down, band it to the jig, turn the stack over and tap so each wire drops onto the glue. New press block, glue spreader and band notches. |
| Wire-set jig | Groove 0.53 mm (validated clearance). Floor relieved 0.6 mm except 1.2 mm curbs beside each groove. Small round reliefs at art-wire bends sharper than 30 degrees. |
| Experiment | `transfer_coupon.stl`: a flat-floor field and a relieved-floor field with nine test wires each, for an evening of trial presses on scrap blanks. See `docs/reviews/transfer_review.md` section on the experiment. |
| Master Pattern | Feature-priority simplification: silhouette is protected, small cells merge into neighbours so a spiky feature keeps its outline, close wires are resolved locally, the art-box border and corner clutter are removed, and you can mark **keep** and **ignore** regions. |
| Review | Manufacturing, fidelity, complexity and assembly scores; wires ranked by difficulty; hotspots with fixes; `heatmap.png`, `difficulty.png`, `manufacturing_report.md`, and a per-pattern `assembly_guide.md`. |
| Windows | The build is driven from Python (no batch quoting, no copying into `cad\`); OpenSCAD and Python are located automatically; `doctor` checks the setup. |
| Architecture | The tool is a package (`cloisonne/`) with separate analysis, pattern, review, render, CAD and packaging modules and JSON outputs. See `ARCHITECTURE.md`. No web code. |
| Fallback | Tape-carrier transfer parts (`--all` builds them): front-view jig, carrier plate, tall-fence tray. |

---

## 1. The process

| # | Step | Fixture | Per card or once |
|---|------|---------|------------------|
| 0 | Tolerance coupon (done: 0.25 mm clearance); transfer coupon trials | `tolerance_coupon`, `transfer_coupon` | once per printer/wire/glue |
| 1 | Art to Master Pattern, read the review, fix hotspots | `make_card.bat`, `cmp.py review` | per design |
| 2 | Print the wire-set jig for that pattern | `<name>_wire_set_jig` | per design |
| 3 | Form the three frame loops | `<name>_frame_mandrels` | once per frame layout (reused) |
| 4 | Cut and form art wires from the cut list, load the jig | wire-set jig | per card |
| 5 | Glue film on blank, hinge down, band, invert, tap, weight, wait | wire-set jig, `press_block`, `glue_spreader` | per card |
| 6 | Lift the jig off the card, right any leaning wire, cure | | per card |
| 7 | Fill and seal | `registration_tray` | per card |

Why this combination:

- **Wire-set jig (groove fixture, flip transfer)** is the core. It solves both hard
  problems at once: the groove is the bending template, and the same part positions every
  wire on the blank. No artwork is transferred to the wood at all.
- **Frame mandrels** take the three rectangles (border, inner frame, art window) out of
  hand-bending. They are the longest wires on the card and the same on every card.
- **Datum-corner registration** (two pads on one long edge, one on a short edge) instead
  of a full pocket, because purchased blanks vary in cut size. The pattern is positioned
  from the blank's front-view **left and bottom edges**; any size error lands on the top
  and right borders.
- **Transfer stamp** and **pin jig** are included but optional. A stamp only marks where
  wire goes; the jig places it. Pins only help with simple repeated bends.

### Approaches compared

| Approach | Verdict | Reason |
|----------|---------|--------|
| Registration tray | Use, for fill/cure stages | Needed, but does nothing for wire accuracy by itself |
| Transfer stamp | Optional | Printed ridges under 0.9 mm are fragile; you still place every wire by hand |
| Wire groove fixture | **Core** | Forms and positions in one fixture; one press transfers everything |
| Pin bending jig | Optional | Cannot hold a wire in position, cannot do concave runs, and springback varies |
| Hybrid | **Recommended** | Groove jig + frame mandrels + datum-corner tray |

---

## 2. Step 0: print the tolerance coupon first

Slots this narrow print 0.05 to 0.15 mm narrower than drawn and it differs by printer and
filament, so this step is not optional.

1. Print `projects/demo/stls/tolerance_coupon.stl` with the settings in section 5.
2. The six groove sets are identified by 1 to 6 notches on the edge. Widths are
   wire thickness + 0.10, 0.20, 0.30, 0.40, 0.50, 0.60 mm.
3. For each width try a **short straight** piece of your wire in the 4 mm and 15 mm
   grooves. Pick the **narrowest** set where the wire drops in with light tweezers
   pressure, stands upright without being held, and lifts out without lifting the coupon.
4. Put that value in `cad/config.scad` as `slot_clear` and rebuild. (Bench result: 0.20 to 0.30 worked, 0.25 is now the default.)
5. Trial transfer: load the two support grooves and one test groove with wire, glue a
   scrap blank, press it against the L fence, weight it, and lift after the wait time.
   This is the cheapest place to learn your glue's timing.
6. Push a real blank into the L fence to see how it seats on the pads.

Why narrow matters: a straight wire is not held upright by anything but the groove walls.
In a groove 0.35 mm wider than the wire it can lean far enough to put its top edge about
0.35 mm out of position. Bent wires and closed loops stand by themselves.

---

## 3. Master Pattern methodology

The Master Pattern is a set of wire centre-lines in millimetres on the card. It is an
interpretation of the art for wire, not a copy.

**Design rules the tool enforces (all adjustable):**

| Rule | Default | Why |
|------|---------|-----|
| Minimum cell area | 3 mm² | Smaller cells cannot be filled cleanly |
| Minimum wire length | 3 mm | Shorter pieces cannot be handled or stood up |
| Minimum gap between wires | 1.1 mm | Leaves a printable land between grooves |
| Double lines | collapsed to one wire | Outlined strokes in line art are one wire |
| Crossings | not allowed | Wire on edge cannot cross; one wire runs through, the others butt it |
| Open ends near a frame | extended to the frame | So the cell closes |
| Tight corners | counted, not removed | A kink is legal in wire; you just need to know |

**Keep:** the silhouette, the boundaries between colours, the face, and the two or three
features that identify the subject. **Remove:** texture, shading lines, gradients, text,
and anything the report lists as below the limits.

The tool's `report.txt` leads with the percentage of drawn line it kept. If it kept much
less than 75 %, the drawing is too detailed for the window: enlarge the art window,
simplify the drawing, or accept the loss. `preview.png` shows dropped lines in faint red.

**Two routes into the tool:**

- `trace`: a black-on-white line drawing (scan, export, or tracing) goes in, a first-draft
  pattern comes out.
- `from-svg`: open `master_pattern.svg` in Inkscape (it is in millimetres, wires in the
  group named `art`), move, delete or redraw wires, save, and regenerate. This is where
  the artistic decisions are made; the tracer only gets you most of the way.

Art that suits cloisonné: flat colour areas with clear outlines, large shapes, few
overlapping parts. Art that fights it: painterly backgrounds, fine linework, small text,
shapes smaller than about 2 mm.

### Feature priority (Rev 2)

Lines are no longer treated equally. Each piece of the drawing gets a class:

| Class | What it is | Treatment |
|-------|-----------|-----------|
| Silhouette | Outer boundary of the main figure, and the outline of any keep region | Never removed; other lines give way to it |
| Feature | Lines inside a region you marked **keep** | Relaxed limits (cells down to 1.2 mm², wires down to 2 mm); outline keeps at least three tips |
| Structure | Walls between large cells (colour boundaries) | Normal limits |
| Detail | Everything else | First to be simplified |
| Clutter | Ignore regions, the art-box border, small clusters hugging the box edge | Removed before tracing |

Small cells are **merged into a neighbour** instead of having a wall deleted, so a flame made
of many tiny cells becomes one flame-shaped cell with its spiky outline intact. Where two
wires run closer than the minimum gap, the lower class is cut back locally and led onto the
other wire.

Three ways to mark regions:

- `--keep X0,Y0,X1,Y1;...` and `--ignore X0,Y0,X1,Y1;...` in image pixels (left,top,right,bottom). Quote the value when it contains a semicolon.
- `--priority-mask copy.png`: paint green over what to keep and red over what to ignore on a copy of the art.
- In Inkscape: draw shapes in groups named `keep` and `ignore` in `master_pattern.svg`, then run `from-svg`.

`--detail-level 1..5` (default 3) trades detail for ease of build without touching the
silhouette or keep regions. What the tool does **not** do is guess which small things matter:
an unmarked eye is merged away like any other small cell. Mark it.

### Reading the review

`report.txt` now opens with a one-screen summary: four scores (0 to 100), the hardest wires,
the top hotspots with a suggested fix each, and a verdict (GO, GO WITH CARE, FIX FIRST).
`heatmap.png` shows where the difficulty is; `difficulty.png` colours each wire by how hard
it is. Lengths, gaps, lands and bend counts are measured from the geometry. The scores,
transfer-risk and bench-time figures are **uncalibrated heuristics**; after you time a real
build, `cmp.py review DIR --timed-minutes N --save-calibration` starts fitting them.
`cmp.py review NEW --compare OLD` prints a before/after table.

---

## 4. Making a new card (Windows)

One-time setup: install [Python 3](https://www.python.org/downloads/) (tick "Add to PATH")
and [OpenSCAD](https://openscad.org/downloads.html) with their normal installers. The folder
this system lives in may have spaces in its path. Then, in this folder:

```
py -3 -m pip install -r tools\requirements.txt
py -3 tools\cmp.py doctor
```

`doctor` prints a PASS / FAIL line for Python, every package (with the exact command that
fixes it), OpenSCAD (where it was found, its version, and a two-second test render) and
whether the folders are writable. OpenSCAD is found automatically in the usual install
places; if yours is somewhere else pass `--openscad "C:\path\to\openscad.exe"` or set the
`OPENSCAD` environment variable.

Then for each card:

```
make_card.bat "C:\path\to\outline.jpg" cardname
```

With no box given it looks for the art-window frame in the drawing and shows the box it
chose in green on the preview. To tell it exactly which pixel rectangle of the image holds the artwork
(left,top,right,bottom):

```
make_card.bat "C:\path\to\outline.jpg" cardname --art-box 247,361,1322,1114
```

Marking what matters (see section 3):

```
make_card.bat "C:\path\to\outline.jpg" cardname --art-box 247,361,1322,1114 --keep "480,799,636,956;1006,728,1116,830" --ignore 247,361,440,480
```

In PowerShell type `.\make_card.bat`, and keep the quotes round any value containing a
semicolon. Comma lists work with or without quotes in both Command Prompt and PowerShell.

It traces the art, opens the preview, waits for you to press Enter, then builds the STLs and
prints a table of what was built. Add `--no-build` to stop after the pattern, `--yes` to
skip the pause; every `cmp.py trace` option (see `tools/README.md`) also works here.
Everything for one card goes into one **project folder**, `projects\cardname\` (Rev 3, M1):

```
projects\cardname\
  project.json        what this project is: parameters, input, history of runs, index of every file
  source\             a copy of your artwork (and any mask)
  svg\                master_pattern.svg (edit in Inkscape), template_print.svg (1:1 paper template)
  previews\           preview.png (wires numbered), heatmap.png, difficulty.png
  reports\            report.txt (kept, dropped and why), manufacturing_report.md, report.json,
                      pattern.json, design.json (cells and walls of the design)
  manufacturing\      cut_list.txt (cut length per wire, loading order), assembly_guide.md, pattern_data.scad
  stls\               cardname_wire_set_jig.stl (plus frame mandrels, stamp, pin-jig variants), universal parts
```

Wires have permanent ids (`w001`, shown as "wire 1"; the frames are `f_outer`, `f_middle`,
`f_window`). Editing the SVG and running `from-svg` again keeps the ids of the wires you did
not touch, so numbers in your notes stay valid. Running the same name again updates the
project in place and adds a line to its history. `py -3 tools\cmp.py projects` lists them.
Projects are ignored by git except `projects\demo`. To write the old single flat folder
instead, pass `--out DIR` (every command still accepts it).

If you edit the SVG:

```
py -3 tools\cmp.py from-svg projects\cardname\svg\master_pattern.svg --project cardname
py -3 tools\cmp.py build --project cardname
```

`cad\build.bat` (= `cmp.py build`) takes `--only PART ...` to rebuild single parts,
`--all` for the non-default parts listed in `cad\parts.json`, and `--stl-dir DIR`. It does not
copy anything into `cad\`: the pattern is read from where it is.

The card is 63.5 x 88.9 mm (2.5 x 3.5 in), corner radius 3.175 mm (1/8 in). The three frame
loops are derived from it (Rev 2.1), not typed in as rectangles:

| Frame | Rule | Default | Option |
|---|---|---|---|
| outer | follows the card perimeter; the wire's outer face is flush with the blank edge (centre-line = edge + wire/2) | outside 63.50 x 88.90 mm | `--outer-inset MM` moves it in from the edge |
| middle | wire centre-line a fixed distance from the card edge, square corners | 3.175 mm (1/8 in) | `--middle-inset MM` (or `none`), `--middle-radius` |
| window | a rectangle, 47 x 36 mm, centred, top edge 8 mm below the card top | `8.25,44.9,47,36` | `--window X,Y,W,H` |

`report.txt` states how each frame was derived, and `cut_list.txt` gives each loop's formed
length and its outside dimensions in mm and inches (measure the loop with calipers before it
goes on a card). Patterns made before Rev 2.1 used a 63 x 88 card with a 2.5 mm margin
outside the outer wire: trace the art again rather than rebuilding those.

Different blank size: change `card_w`, `card_h`, `card_r`, `blank_t` at the top of
`cad\config.scad` and pass the same `--card-w/--card-h/--card-r` to `cmp.py`; the frames follow.

---

## 5. Print settings (Prusa, 0.4 mm nozzle, PrusaSlicer)

| Setting | Value | Note |
|---------|-------|------|
| Material | **PETG** for the wire-set jig and tray; PLA is fine for the coupon, mandrels, pin jig | White glue bonds PETG poorly, so the jig releases |
| Layer height | 0.15 mm | Groove depth 0.75 mm is exactly 5 layers |
| First layer | 0.20 mm (profile default) | Does not change groove depth |
| Perimeters | 3 | |
| Perimeter generator | Classic, with "Detect thin walls" on | More accurate concave corners than Arachne for slots |
| External perimeters first | On | Better slot width accuracy |
| Top solid layers | 7 or more | Grooves are cut into the top layers; keep them solid |
| Infill | 20 % grid or gyroid | Parts are thin; mostly solid anyway |
| Ironing | Off | It drags plastic into narrow grooves |
| Elephant foot compensation | Default (0.2 mm) | Only affects the first layer |
| Supports | None | Every part prints flat as exported |
| Orientation | As exported, grooves and pockets up | |
| Seam | Rear or aligned | Keeps the seam off the datum pads where possible |

A 0.25 mm nozzle prints narrower, cleaner grooves if you want finer wire spacing later;
re-run the coupon after any nozzle or material change. Clean stringing out of the grooves
with a pin before first use.

Approximate plastic: each fixture is 10 to 35 cm³.

---

## 6. Dimensions and tolerances (defaults in `cad/config.scad`)

| Item | Value | Parameter |
|------|-------|-----------|
| Blank | 63.5 × 88.9 × 3 mm (2.5 × 3.5 in), corner radius 3.175 (1/8 in) | `card_w card_h blank_t card_r` |
| Outer frame loop | on the card perimeter: outside 63.50 × 88.90, outside corner r 3.175; centre-line 63.22 × 88.62 at 0.14 from the edge, r 3.035; mandrel (inside) 62.94 × 88.34, r 2.895 | tracer `--outer-inset` (0) |
| Middle frame loop | centre-line 3.861 mm (0.152 in, measured) from the card edge: 55.78 × 81.18, square corners | tracer `--middle-inset` (3.861) |
| Art window loop | centre-line 47 × 36 at x 8.25, y 44.9 (top edge 8 mm below the card top) | tracer `--window` |
| Wire | 0.28 thick × 1.0 tall | `wire_t wire_h` |
| Groove width | 0.53 mm drawn (wire + 0.25, bench-validated) | `slot_clear` |
| Floor relief | 0.60 mm, leaving 1.2 mm curbs beside grooves | `floor_relief_d`, `curb_w` |
| Bend relief | 1.03 mm round at art bends over 30 degrees | `kink_relief_extra`, `kink_relief_angle` |
| Groove depth | 0.75 mm | `wire_h - wire_proud` |
| Wire proud of jig floor | 0.25 mm | `wire_proud` |
| Datum pads | 2 on the long edge, 1 on the short edge, clear of the corner radius | |
| Free-side clearance | 0.5 mm in X, 0.1 mm in Y: the validated 64.0 × 89.0 pocket round a 63.5 × 88.9 blank | `free_clear_x free_clear_y` |
| Hinge fence height | 4 mm above the other walls | `hinge_h` |
| Minimum land between grooves | about 0.45 mm (one extrusion width) | tracer `--min-gap` |
| Expected printed XY accuracy | about ±0.2 mm | check with the coupon |

Position error budget for a wire on the finished card: printer XY (±0.2) + wire play in
the groove (± half of `slot_clear` after shrinkage, roughly ±0.1) + blank seating on the
pads. Expect about ±0.3 mm relative to the datum edges, and much better than that between
neighbouring wires, which is what the eye sees.

`wire_proud = 0.25` assumes white (PVA) glue on a PETG jig. For contact-type glue use
`0.40` (groove 0.60 mm, 4 layers) to keep the glue line further from the plastic, and
expect straight wires to lean more.

---

## 7. Using each fixture

### Frame mandrels (`<name>_frame_mandrels.stl`)
Three blocks on one plate, identified by 1, 2 or 3 V-notches (border, inner frame, art
window). Start the wire at the notch in the middle of a long side, wrap it round the
block on edge, pressing into each corner, and cut where it meets the start so the ends
butt. Soft aluminium springs back slightly; if corners come out open, set
`corner_overbend` to a few degrees and reprint. Slide the loop off upwards.

### Wire-set jig (`<name>_wire_set_jig.stl`), press block and glue spreader
The pattern in the floor is **mirrored**: that is correct, the blank goes in face down.
The two tall walls are the datum fence; an arrow marks the datum corner. Each pattern's
`assembly_guide.md` has the full numbered procedure with that pattern's loading order and
warnings. In outline:

1. **Prepare blanks:** seal both faces with white glue thinned 1:1, dry an hour, light sand.
   This stops the glue film soaking into the wood.
2. **Load:** window frame, middle frame, art through-wires, then stems, cut to the lengths in
   `cut_list.txt`. Every wire must sit at the bottom of its groove. **Leave the outer
   (perimeter) groove empty**: the outer loop is formed on its mandrel (outside 2.500 x 3.500
   in) and set by hand after the press, flush with the blank edge. The empty edge groove
   stays in the jig so the loop can go into the press later if you want; meanwhile it catches
   edge squeeze-out.
3. **Drop-out test (dry):** turn the loaded jig over onto a card. Any wire that does not fall
   out is gripped by its groove; re-form it. Reload.
4. **Glue:** spread tacky white glue on the blank face with the notched spreader (edge A,
   about 0.17 mm film). Join within about 90 seconds, while it is wet.
5. **Hinge:** stand the blank against the two pads on the tall long wall, slide down to the
   pad on the short wall, hinge flat onto the wires.
6. **Band and invert:** foam-faced press block on the back, two rubber bands in the notches,
   turn the stack over within about 20 seconds, tap the jig 10 to 20 times all over so loose
   wires drop onto the glue. Put about 0.5 kg on the jig.
7. **Wait** until the glue gels (start at 45 to 60 minutes; find your time on the transfer
   coupon), then lift the **jig off the card**, straight up.
8. Right any leaning wire while the glue is green. Cure face up overnight.

With the outer wire on the edge, glue will squeeze onto the blank's edge faces: wipe them
before the blank goes into the jig and again when it comes out. The jig's pads are undercut
so they touch the edge only above the glue line.

**Never use superglue (cyanoacrylate) in the jig.** It wicks down the groove and bonds
the wire, the blank and the jig together.

This procedure comes from analysis of the first build (`docs/reviews/transfer_review.md`), not from
bench results. If wires still stay behind, check their tops: clean means they never touched
glue (more film, flatter blank, more tapping); glue on top means the bond was too weak at
lift (wait longer) or the groove gripped them (re-form).

### Transfer coupon (`transfer_coupon.stl`)
A small plate with the jig's datum fence and two fields of nine test wires: field A has a
flat floor, field B the relieved floor. Use scrap blanks to compare glue amount, sealed
versus raw wood, inverted versus not, and wait time before committing a full card. The
suggested eight-press plan is in `docs/reviews/transfer_review.md`.

### Tape-carrier fallback (built with `--all`)
If inverted transfer still leaves wire behind: `<name>_wire_set_jig_front.stl` holds the
pattern un-mirrored; low-tack tape over 2 mm foam on `carrier.stl` picks the wire up, and
`registration_tray_tall.stl` registers the carrier over a glued blank. Untested.

### Registration tray (`registration_tray.stl`)
Holds the blank face up, 1 mm proud of the walls, against the same two edges as the jig.
Use it for filling, levelling and curing. The moat catches loose sand; the hole
underneath is for pushing the blank out. `gang=[3,2]` in the file prints a six-up tray.

### Transfer stamp (optional)
Mirrored ridges and an L fence on the datum edges. Ink the ridges lightly, seat the fence
on the blank's left and bottom edges, press. Gives guide lines for hand placement.

### Pin jig (optional)
Front-view (not mirrored) engraving of the pattern with holes for 1.5 mm steel pins at
the main bends. Useful for pre-forming one shape many times before loading the jig.

---

## 8. Known risks and what to do

| Risk | Sign | Fix |
|------|------|-----|
| Groove too tight or too loose | Wire will not seat, or flops | Re-run the coupon, change `slot_clear` |
| Wires stay in the jig on lifting | Wire left behind | Clean tops: more glue film, sealed flatter blank, invert and tap. Glue on tops: wait longer, or re-form wire that fails the drop-out test |
| Glue bonds blank to jig | Blank sticks | Thinner film; PETG; wipe the jig floor with a trace of wax |
| Uneven border on top/right | Visible on finished card | Blank is off-size: measure it, set `card_w/h`, regenerate, or sort blanks |
| A feature is lost or mangled | Preview, fidelity score | Mark it with `--keep`; raise `--detail-level`; bigger art window; or edit the SVG |
| Clutter traced as art | Preview | Mark it with `--ignore` |
| Blank rocks in the jig | Some wires do not transfer | A wire is sitting high; or the blank edge is bowed: sand the two datum edges |

---

## 9. Future automation

- **CNC wire bending.** The pattern data is already ordered polylines with lengths and
  bend angles; a small two-axis bender could form the art wires from the cut list.
- **Pen or drag-knife plotter** to draw the pattern on blanks, or to cut a wire-placement
  stencil from adhesive film.
- **Laser scoring** of the pattern on the blank if you get access to one; `cmp.py --laser`
  already writes the file.
- **Colour map.** Have the tool number each cell and take a colour per cell from the
  original art to produce a fill guide.
- **Auto art-window detection across a card set**, so a batch of cards is one command.
- **Traditional cloisonné on copper.** Change `blank_t`, `wire_t`, `wire_h`, reprint the
  coupon and jig. Printed fixtures are for cold steps only and must never touch hot work.

---

## 10. Folder map

```
README.md            this document: process, fixtures, print settings, how to make a card
AGENTS.md            start here if you are an AI agent or a new contributor: map of everything
CONTRIBUTING.md      how to set up, test, and land changes
CHANGELOG.md         what changed in each revision
ARCHITECTURE.md      modules, data contracts, how a service would call them
make_card.bat/.sh    art image -> pattern -> STLs (thin wrappers round "cmp.py make")
tools/               cmp.py (command line), requirements, CLI reference
cloisonne/           the Python package behind cmp.py
cad/                 OpenSCAD sources, config.scad, parts.json, build wrappers, verify.py
tests/               unit and regression tests, original test drawings
projects/demo/       the lighthouse demo project: every output the tool writes, with its STLs in stls/
projects/<name>/     your projects (created by make_card; ignored by git by default); see section 4
patterns/            old flat folders from before Rev 3 (ignored by git; nothing is tracked there)
docs/                project context, roadmap, validation log, design history, reviews, research
```
