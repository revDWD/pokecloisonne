# QA / design review: cloisonné card fabrication system

Reviewed 2026-11-29 against SPEC v3. Nothing outside `qa/` was modified.
Nothing here has been printed or glued: every process finding is geometry plus reasoning, not a bench result.

## Verdict

The CAD is geometrically correct: mirroring, datum edges and mandrel sizes all check out, so there is no P0.
The risk is in the process and the tracer. Straight wires are not held upright by the groove, the tracer
emits wires that cross each other, and there is no written procedure for the glue/flip step, which is the
step most likely to scrap a card.

## What was verified by measurement

| Check | Result | How |
|---|---|---|
| Mirroring of wire-set jig | Correct. Grooves match "front (x,y) -> jig (63-x, y)" with IoU 0.999, max deviation 0.024 mm | own section slice at z=2.0 of a fresh STL, compared with shapely buffer of pattern_data (`scripts/geo.py`) |
| Datum pads, jig | Pad faces at X=63.00 (y=17.6 and 70.4) and Y=0.00 (x=31.5); relieved wall at 63.40 / -0.40; free walls at X=-1.0, Y=89.0 | section at z=3.5 |
| Datum pads, registration tray | Pad faces at x=0.00 (y=17.6, 70.4) and y=0.00 (x=31.5); free walls 64.0 / 89.0. Same physical blank edges as the jig | section at z=3.5 |
| Groove section | 0.630 wide from z=1.80 to 2.30, then 0.830 wide from 2.30 to 2.40 (glue_relief) | sections at 7 heights |
| Frame mandrels | Blocks 57.72x82.72, 52.72x77.72, 46.72x35.72 = frame_rect minus wire_t (0.28) each way; correct for wire wrapped outside the block | STL section at z=3.0 |
| Render times (OpenSCAD 2021.01) | demo jig 4 s; my patterns 4-9 s; 518-point pattern 22 s; 2500-point stress 313 s | timed |
| cmp.py demo | 12/12 regression checks pass, output byte-identical to `demo/pattern_data.scad` | ran it |
| cmp.py scaling | Sailboat sun drawn 180 px at 0.0410 mm/px = 7.38 mm; traced loop 7.37 mm | measured from output |

Reasoned only, not tested: everything about glue, wire spring, lean in a real printed groove, slicer behaviour.

## P0

None found.

## P1: likely scrap or frustration

### 1. Straight wires can lean 33-43 degrees in the groove
A 0.28 x 1.0 wire in a slot is only stopped from leaning by the slot width and depth. Solving
`t*cos(a) + D*tan(a) = W`:

| Case | W | D | Max lean | Top edge off position |
|---|---|---|---|---|
| CAD nominal, no relief | 0.63 | 0.60 | 33.4 deg | 0.35 mm |
| As sliced: relief makes the top 0.15 layer 0.83 wide | 0.63 | 0.45 | 43.5 deg | 0.47 mm |
| Prints 0.10 narrow, glue_relief=0 | 0.53 | 0.60 | 24.7 deg | 0.28 mm |
| slot_clear 0.25, wire_proud 0.25, nominal | 0.53 | 0.75 | 19.5 deg | 0.20 mm |
| Same, printing 0.13 narrow | 0.40 | 0.75 | 9.4 deg | 0.10 mm |

Bent wires and closed loops stand by themselves; straight ones do not. In the demo 14 of 23 art wires
(103 of 256 mm) are straight within 0.15 mm, the shortest 3.2 mm. Pressing the blank down does not right
a leaning wire: the contact corner is outboard of the pivot, so load increases the lean. Add +/-0.175 mm of
side float on top.

Change:
- `glue_relief = 0` (config.scad:50). It is 0.10 deep, less than a layer; the slicer turns it into a whole
  0.15 layer at 0.83 wide, and with the wire 0.40 proud it protects nothing.
- `wire_proud = 0.25` (groove 0.75 = 5 layers) when using PVA/tacky glue on a PETG jig; keep 0.40 only for
  contact or CA glue.
- Expect the coupon to select `slot_clear` 0.20-0.25, not 0.35.
- cmp.py: list straight wires in report.txt as "will lean", and offer an option to add a 1.5 mm return leg
  or drop straight isolated pieces under 5 mm.
- Document: check and right every straight wire with tweezers immediately after lifting, while glue is open.

### 2. cmp.py emits wires that cross other wires, and self-crossing wires, without warning
`chain_wires` (cmp.py:522) pairs opposite edges at a 4-way junction, so both lines run through.
Wire on edge cannot cross. Found with `scripts/cross.py`:
- sailboat: 2 mid-wire crossings (mast through horizon at 31.1,56.2), 2 self-crossing wires
- leafkin: 5 crossings (eye outlines through veins, midrib), 2 self-crossing wires
- demo: 0 (the demo has no X junction, so the regression suite cannot see this)

Change: at a degree-4 junction let only the straighter/longer pair run through and end the other two there;
split self-crossing wires; report "N crossings split"; add an X junction to the demo checks.

### 3. Art-wire ends sit on the centre line of the wire they butt against
Every T (20 in the demo, e.g. wires ending at x=8.00 on the window frame) ends exactly on the other wire's
centre line. Cut to that length the stem is 0.14 mm too long per butted end, and the groove lets it poke into
the frame groove, so whichever wire goes in second rides up or is pushed sideways.
Change: in report.txt give a cut list with length = centre-line length minus (wire_t/2 + 0.1) per butted end;
state the loading order (frame loops first, then through wires, then stems). Optionally stop the stem groove
0.25 mm short of the through groove so it acts as a length stop.

### 4. No procedure for the glue and flip step, and the default one will fail
Nothing in the repo tells the user how to glue, seat, press or lift. Reasoned failure modes:
- The pocket has 1.0 mm free clearance. Dropping the blank in and then pushing it to the pads slides a wet
  glued face up to 1.4 mm across the wire tops, tipping straight wires to full lean and smearing glue.
- Wet PVA has almost no grab. Hand-formed wire that does not match its groove is sprung against the groove
  walls; lifting straight away will leave wires in the jig.
- research.md already says CA bonds PLA/PETG at 10-13 MPa; 0.175 mm side gaps beside the wire will wick it.

Change: write `PROCESS.md`. Minimum content: spread a thin film on the blank (not on the wire); tilt the
blank against the two long-edge pads, slide to the bottom pad, then hinge it down; weight it (about 0.5 kg)
and leave it in the jig until the glue has grabbed (thick tacky PVA: 20-30 min; test on the coupon); lift at
the finger notches; right leaners; never CA in the jig; print the jig in PETG. In CAD, raise the two
datum-side walls about 4 mm above the others so there is a fence to hinge against (today all walls stop
1.0 mm below the blank back).

### 5. The tolerance coupon cannot choose slot_clear for the real jig
- Its only test shape is a bent wire (10 mm leg, 90 degree bend, arc), which always stands upright, so the
  "stands upright" criterion passes at every width.
- Coupon grooves have no glue_relief; jig grooves are 0.20 wider on the top layer (tolerance_coupon.scad:56
  versus wire_set_jig.scad:55-57).
- No T junction, no short straight piece, no transfer test. A blank placed in the L-fence rests on six wires
  at one end only, so it tilts and cannot be used for a glue trial.

Change: per width add a 15 mm straight groove, a 4 mm straight groove and a T; use the same groove module as
the jig; add two 0.6 mm grooves at the far end for scrap-wire supports so a real blank sits level and a trial
transfer with the chosen glue can be done on the coupon. Selection rule: narrowest width where a straight
15 mm wire drops in under its own weight and transfers.

### 6. min-gap does not guarantee a printable land between grooves
cmp.py `--min-gap` is 0.9 mm centre to centre, but a land needs slot_w + one extrusion = 0.63 + 0.45 = 1.08.
Demo: closest non-touching wires are 1.015 apart (wire 8 end at 25.6,72.6 against wire 5), leaving a 0.385 mm
land, 0.185 mm on the relief layer. Lantern-room island is 0.88 mm wide (0.68 on the relief layer). Junction
slivers thinner than 0.45 total 1.0 mm2 in 60 spots (harmless, they just round off). (`scripts/land.py`)
Change: pass slot width to cmp.py and default `--min-gap` to slot_w + 0.45; report the minimum land.

### 7. Detailed art is gutted, and the report does not say so loudly
Leafkin (about 3x the demo detail, 40 px/mm): 128 items dropped (61 spurs, 44 small cells, 12 short paths).
Pupils, smile, toes, sun rays and all grass are gone and one eye outline is distorted; see
`out_leafkin/preview.png`. It also kept two cells of 1.56 and 1.67 mm2 (below min-cell, noted with "!") and
emitted wires 1.04 and 2.38 mm long, below min-len. Teapot: the whole belly flower (10 cells) and the lid
knob were removed.
This is the 45 x 34 mm window meeting 3 mm2 / 3 mm limits, not a bug, but a user will not expect it.
Change: print a headline such as "kept 62 % of drawn line length" and warn above 25 % loss; state design
rules up front (cells >= 3 mm2 means about 2 mm across; strokes >= 3 mm; lines >= 1.1 mm apart); apply
min-len to between-junction fragments too.

## P2: polish

8. Inverted art (white on black) produces garbage silently: 97 wires, "mean line width 1.76 mm", exit 0.
   Warn or auto-invert when ink exceeds about 40 % of the box or mean line width exceeds 1 mm.
9. Missing input file gives a raw Python traceback (cmp.py:765). Catch and print one line.
10. Without `--art-box` the page border and caption text are traced as art (sailboat_nobox: 94 items
    dropped, border kept as wires). The user must find pixel coordinates in an image editor. Add auto-crop
    to the largest connected ink group, or `--art-box auto`.
11. Card size is entered twice (cmp.py `--card-w/--card-h` and config.scad); mismatch is caught by an assert
    whose message does not say what to do. Let config.scad default `card_w = pat_card_w`.
12. Stale comments: config.scad:36-39 says groove 0.65 and "set wire_proud=0.40", which is already the value.
13. Layer arithmetic assumes a 0.15 first layer; PrusaSlicer's 0.15 mm profiles use 0.20. By my arithmetic
    the groove still comes out 4 layers deep (1.85 to 2.45), but say so, or tell the user to set first layer
    0.15.
14. `--max-points 2500` allows a 5-minute OpenSCAD render (313 s measured). Real patterns were 82-518 points.
    Default 1200.
15. Coupon ridge 0.4 mm wide is below one 0.45 extrusion; it may not print with the Classic generator that
    research.md recommends.
16. Datum-corner registration puts all blank size error on the top and right margins. A blank 0.5 mm narrow
    gives 2.5 mm border on the left and 2.0 on the right. Documented in config.scad; tell the user to measure
    and regenerate rather than rely on free_clear.
17. `include_frames=false` leaves the blank supported only by wires in the top half; it will rock. Add
    0.40 mm support bumps or warn.
18. Frame-snap can add an artificial jog: teapot steam line was extended to the frame with a horizontal kink
    at top right (`out_teapot/preview.png`).

## Usability for a Windows hobbyist

Path today: install Python and five packages, find art-box pixels by hand, run cmp.py, copy
`pattern_data.scad` into `cad/` by hand (README does not say this), install OpenSCAD, run build.bat, open
STLs, then find slicer settings in research.md section 4. No top-level README, no process sheet.

Missing, in order of value:
1. Top-level README with the ten-step path and a photo-free process sheet (item 4).
2. `make_card.bat ART.jpg` that runs trace, opens preview.png, copies pattern_data.scad and runs build.bat.
3. A PrusaSlicer settings block (0.15 mm, Classic perimeters, external perimeters first, no ironing, PETG)
   in that README, or a .3mf project.
4. "Print the coupon first" as step one, with the pass rule from item 5.

Things that worked: paths with spaces and parentheses, JPEG noise, grey and vignetted backgrounds
(Otsu chose 118-125), 2 px and 9 px lines, transparent-background PNG, non-default card size, from-svg
round trip (identical counts), all patterns compiled watertight in wire_set_jig.scad.

## Files

- `qa/scripts/geo.py`, `land.py`, `cross.py`, `mkart.py`: the probes and the test-art generator
- `qa/art/`: sailboat.jpg, teapot.jpg, leafkin.png and variants (all original)
- `qa/out_*/`: cmp.py outputs with preview.png and report.txt
- `qa/stl/`: fresh STLs used for the probes
