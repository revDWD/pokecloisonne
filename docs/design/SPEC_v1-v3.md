> **Historical document.** Kept as written. Its card size (63 x 88) and frame rectangles were wrong and are superseded by Rev 2.1; see `../../CHANGELOG.md` and `../VALIDATION_LOG.md`.

# Cloisonné Card Fabrication System — shared engineering spec (v1)

Lead engineer's decisions. All agents build to this. Project root: <project root>

## Product
Wooden card blank (default 63 x 88 mm, corner radius 3 mm, thickness 3 mm, laser cut).
Flat cloisonné wire stands ON EDGE, glued to the blank, forming cells that are then filled.
Reference build: outer border loop, an inner frame, an "art window" rectangle in the upper half,
and character line art inside the window.

## Chosen architecture (hybrid)
1. LASER SCORE (transfer): the Master Pattern is scored onto the blank in the same job that cuts
   it. Zero registration error, replaces manual artwork transfer. -> needs a laser SVG.
2. WIRE-SET JIG (groove fixture, flip transfer): a printed tray whose floor carries the MIRRORED
   pattern as shallow grooves. Wire is bent and dropped on edge into the grooves, standing proud
   by `wire_proud`. Glue goes on the blank; the blank is pressed FACE DOWN into the tray pocket
   (pocket walls register it), then lifted with all wire attached at once.
3. FRAME MANDRELS: the rectangular loops (border, inner frame, art window) are identical on every
   card; they are wrapped around printed mandrel blocks instead of hand-bent.
4. REGISTRATION TRAY: holds the blank face up for filling/curing stages.
5. Optional: TRANSFER STAMP (mirrored raised ridges, self-registering cap over the blank) for
   people without a laser; PIN JIG for repeated bends; TOLERANCE COUPON to calibrate slot width.

## Coordinates and units
Millimetres. Origin = lower-left corner of the card bounding box, X right, Y up, viewed from the
FRONT (finished face). Fixtures that touch the face (wire-set jig, stamp) mirror in X about the
card centre: x' = card_w - x.

## Interface file: pattern_data.scad (written by the tracer, `include`d by the CAD)
```
pattern_name = "demo";
pat_card_w = 63; pat_card_h = 88;          // must equal card_w/card_h in config.scad
// rectangular frame loops, centre-line geometry: [x, y, w, h, corner_r]
frame_rects = [ [2.5,2.5,58,83,2.0], [5,5,53,78,0], [8,44,47,36,0] ];
// art wires: centre-line polylines, mm, front view. Closed loops repeat the first point.
wires = [ [[x,y],[x,y],...], ... ];
// suggested forming-pin centres for the pin jig (already offset to the inside of each bend)
pins = [ [x,y], ... ];
```
Every wires entry has >= 2 points; consecutive points are >= 0.3 mm apart; total points across
all wires should stay under ~2500 so OpenSCAD 2021.01 renders in reasonable time.

## config.scad (shared parameters, defaults — may be revised after research)
card_w=63; card_h=88; card_r=3; blank_t=3.0;
wire_t=0.28 (thickness, user-measured), wire_h=1.0 (height on edge);
slot_clear=0.35 (added to wire_t for groove width), wire_proud=0.35, blank_clear=0.20 (per side),
nozzle=0.4, layer_h=0.15.

## Constraints
- Target printer: Prusa MK3/MK4 class FDM, 0.4 mm nozzle default, PETG or PLA.
- OpenSCAD 2021.01 must compile every file from the CLI (`openscad -o x.stl x.scad`) —
  no features newer than 2021.01. Do booleans in 2D and extrude wherever possible; keep $fn modest.
- Character artwork: do NOT draw, trace or reproduce any existing franchise character or card art.
  All test/demo patterns must be original generic designs (e.g. a lighthouse scene).

## Revision v2 (user input)
- User has NO laser (blanks are bought). Laser scoring is dropped from the main process;
  laser_blank.svg stays only as an optional output. The wire-set jig (flip transfer) is now the
  primary and only required way artwork reaches the blank. Transfer stamp = optional aid.
- Measured wire: 0.28 mm thick x 1.0 mm tall. Default wire_t = 0.28.
- Blank is purchased: dimensions vary by seller, so blank_clear and card_w/h/r/blank_t must be
  easy to change and the tolerance coupon's corner gauges matter more.

## Revision v3 (user input)
Blank cut size varies. Registration is by DATUM CORNER (3-2-1): two pads on the front-view LEFT
long edge, one pad on the BOTTOM short edge; other two sides free (free_clear 1.0 mm). Same
physical edges in every fixture, so the face-down wire-set jig has its pads on its right and
bottom walls. Pattern position is referenced to the datum edges.
