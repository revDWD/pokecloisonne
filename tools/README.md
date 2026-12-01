# cmp.py - Cloisonne Master Pattern

Turns black-on-white line art (or a hand-edited SVG) into the wire pattern files used by the
cloisonne card fixtures. Python 3.9+, Windows/macOS/Linux.

    pip install -r requirements.txt        (matplotlib is optional, for the nicer preview)

## Commands

    python cmp.py demo --out demo
        Draws an original lighthouse test scene (demo/demo_outline.png), traces it and runs the
        regression checks (exit code 1 if any fail).

    python cmp.py trace ART.png --out DIR [--art-box X0,Y0,X1,Y1] [--window X,Y,W,H] [--margin 0.8]
        ART.png: dark lines on a light background, lines about 2-6 px wide, ideally >= 15 px per mm
        of final size (white-on-black is detected and inverted; the file type is read from its
        content, so the extension does not matter).
        --art-box is the pixel rectangle to keep (everything outside is ignored). If you leave it out
        the tool looks for the art window itself: the largest sharp-cornered rectangular frame in the
        image that has no other such frame inside it. It prints the box it chose and draws it in
        green on preview.png. If the drawing has no frame it stops and asks for --art-box
        (use --art-box full for the whole image).
        The box is fitted, aspect preserved and centred, into the art window on the card
        (mm, Y up from the card's lower-left; default 47 x 36, centred, top edge 8 mm below the card
        top = 8.25,44.9,47,36 on the 63.5 x 88.9 card).

    python cmp.py from-svg DIR/master_pattern.svg --out DIR2
        The human-edited route. Open master_pattern.svg in Inkscape (units are mm, origin top-left),
        move / delete / draw wires in the "art" layer, save, and run this to regenerate everything.
        Rectangles in the "frame" layer become frame_rects (they win over the frame options below);
        each carries data-role="outer|middle|window" so the roles survive the round trip, and a
        frame layer without roles gets them by size. With no "art" group, all geometry outside
        the "frame" / "guide" groups is used. The dashed "guide" rectangle is the blank's edge.
        An SVG made before Rev 2.1 keeps its old 63 x 88 card and inset frames (report.txt warns):
        trace the art again instead.

    python cmp.py build [PATTERN_DIR] [--stl-dir DIR] [--only PART ...] [--all] [--openscad PATH]
        Exports the fixture STLs with OpenSCAD (found automatically; see doctor). With PATTERN_DIR the
        pattern-dependent parts are written as stl/<pattern_name>_<part>.stl. Parts come from
        cad/parts.json (--list-parts shows them). Nothing is copied into cad/. Ends with a table of
        what was built; any OpenSCAD error is shown with the command that failed. Exit code 1 if a
        part failed.

    python cmp.py make ART [NAME] [--art-box ...] [any trace option] [--no-build] [--yes] [--no-open]
        trace into the project <install>/projects/NAME (or a flat folder with --out DIR) + open
        preview.png + build the STLs into the project's stls/. This is what make_card.bat runs.

    python cmp.py projects [--projects-root DIR]
        list the projects: name, last update, wires, verdict.

    Project packages (M1): trace, from-svg, demo, make, review and build take  --project NAME
    [--projects-root DIR]  in place of --out. Output goes to <projects-root>/NAME/ (default
    <install>/projects), laid out as described under "Outputs"; re-running updates it in place.
    "build PROJECT_DIR" (or "build --project NAME") writes into PROJECT_DIR/stls and records the
    STLs in project.json; "review PROJECT_DIR" rewrites reports/ and previews/ and logs the run.
    --out DIR still writes the old flat folder, unchanged except for design.json and the ids below.

    python cmp.py doctor [--openscad PATH]
        Checks Python, the packages (prints the pip command for any that is missing), OpenSCAD and
        folder permissions, and does a two-second OpenSCAD test render. PASS / FAIL lines.

cmp.py is a thin entry point; the code is the `cloisonne` package one folder up (ARCHITECTURE.md).

## Frames (Rev 2.1)

The frame loops are defined by intent and computed from the card and the wire:

    outer   the card perimeter. Outer face of the wire flush with the blank edge, so the centre-line is the
            card outline moved in by wire_t/2 (+ --outer-inset) and its radius is card_r - wire_t/2 (- inset).
    middle  wire centre-line --middle-inset from the card EDGE on all four sides.
    window  the --window rectangle.

At the defaults (card 63.5 x 88.9 r 3.175, wire 0.28) pattern_data.scad gets

    frame_rects = [ [0.14,0.14,63.22,88.62,3.035], [3.861,3.861,55.778,81.178,0], [8.25,44.9,47,36,0] ];

always in the order outer, middle, window. pattern.json has "frame_defs": one entry per frame with
role, rule (perimeter | inset | rect | explicit | svg), the parameters and the rectangle. report.txt
has the same in words; cut_list.txt gives each loop's formed length, its OUTSIDE size in mm and inches
(the outer loop reads 63.50 x 88.90 mm / 2.500 x 3.500 in), the mandrel (inside) size and where to put
the butt joint. In preview.png, master_pattern.svg and template_print.svg the blank's edge is a thin
coloured (dashed) line drawn over the outer wire, because the two now coincide.
Regression test: python3 tests/test_frames.py

## Outputs

With `--project NAME` the files are sorted into folders, with `project.json` at the top (flat
`--out` mode keeps them all in one folder, with `manifest.json` instead of `project.json`):

| folder | files |
|---|---|
| `project.json` | schema 1: name, created / updated, tool version, input (file in `source/`, kind), the parameters used, frame ids and definitions, summary scores, `edits` (empty; reserved for edit operations), `history` (one entry per run: trace, from-svg, review, build ...), `files` (role, path relative to the project, sha256, bytes, for every artifact including built STLs). No absolute paths |
| `source/` | the input artwork, any priority mask, any reference outline |
| `svg/` | `master_pattern.svg`, `template_print.svg`, `laser_blank.svg` (with `--laser`) |
| `previews/` | `preview.png`, `heatmap.png`, `difficulty.png` |
| `reports/` | `report.txt`, `report.json`, `pattern.json`, `design.json`, `manufacturing_report.md` |
| `manufacturing/` | `cut_list.txt`, `assembly_guide.md`, `pattern_data.scad` |
| `stls/` | fixtures built for this project, and the universal parts |

Ids: every wire has a permanent id `w001`, `w002`, ... (pattern.json `wire_ids`, `<path id="w001">` in
master_pattern.svg); the number shown in preview.png, the cut list and the reports is the id's number
(`w016` = wire 16). `from-svg` gives an edited drawing's wires the ids of the wires they lie on (SVG
path ids first, then the stored pattern.json), so deleting one wire does not renumber the rest;
ids are never reused. Frames are `f_outer`, `f_middle`, `f_window`. `design.json` is the cell /
wall / junction graph derived from the pattern (ids `c001`, `x001`, `j001`; each wall names its two
sides and its wire / frame ids); it is not read back yet.

File meanings:

| file | what |
|---|---|
| master_pattern.svg | the editable pattern: layer "frame" (rects) and layer "art" (one path per wire) |
| template_print.svg | US-Letter 1:1 sheet: front view + mirrored view + 50 mm calibration bar. Print at 100 % |
| pattern_data.scad | interface file for the OpenSCAD fixtures (frame_rects, wires, pins). Wire ends that butt a frame or another wire stop --butt-gap (0.25 mm) short, so the groove is a length stop |
| preview.png | wires at true width with their ID numbers, kinks (orange), forming pins (green), dropped geometry (faint red), "kept N %" headline |
| report.txt | "kept N % of drawn line length", counts, smallest cell, min gap and minimum land between grooves, crossings, kinks, cut-list summary, wires that will lean, everything dropped and why, difficulty |
| cut_list.txt | every wire by ID: straight / bent / closed loop, formed length, CUT length, what each end butts against, and the loading order |
| laser_blank.svg | only with --laser: red cut outline + blue score lines |
| pattern.json | the whole pattern as data (wires, frames, frame_defs = role and rule of each frame, pins, dropped items, parameters) |
| report.json | the review as data (cells, gaps, lands, kinks, cut list, difficulty) |
| design.json | cells, walls and junctions derived from the pattern (a view; not read back) |
| manifest.json | flat mode only (a project has project.json): every file in the folder with its role, size and checksum, plus the parameters used; built STLs are added by `build` |
| NAME_package.zip | only with --zip: everything listed in manifest.json (project.json in a project) |

## Design rules for the drawing (the card is small)

- a cell must be at least 3 mm^2 (about 2 mm across) or it cannot be filled: it is merged into the
  neighbouring cell (1.2 mm^2 inside a keep region, see below)
- a wire must be at least 3 mm long, including a piece between two junctions (2 mm in a keep region)
- lines must be at least 1.1 mm apart (0.53 mm groove + 0.45 mm printable land, rounded up); where
  two lines come closer the less important one gives way
- wires cannot cross: at an X one line runs through and the other is cut into two pieces that end
  there, so a short stroke crossing a long one may vanish
- a straight wire will lean in its groove; a slight bow or a bend makes it stand

report.txt starts with "KEPT N % OF DRAWN LINE LENGTH" and warns above 25 % loss. If too much is
lost: simplify, draw details larger, or enlarge the art window (--window / --frames).

## What the cleaner does (same for trace and from-svg)

1. simplify (Ramer-Douglas-Peucker, --tol; default 0.15 mm for trace, 0.05 mm for from-svg)
2. merge junctions closer than --snap; remove whiskers
3. close gaps: free ends within --snap (0.6 mm) of a wire, or within --frame-snap of a frame
   rectangle, are extended onto it
4. drop open spurs / isolated strokes shorter than --min-len (3 mm)
5. collapse double lines: outlined strokes become their centre line; a wire running parallel to
   another closer than --min-gap (1.1 mm) for most of its length is dropped (the less important
   of the two)
6. merge every closed cell smaller than --min-cell (3 mm^2) into the neighbour it shares the
   longest wall with: only that wall goes. A wall on the figure's silhouette is never removed, so
   a flame drawn as ten tiny cells becomes one flame-shaped cell, not a few stubs
6a. resolve close approaches locally: where two lines are nearer than a printable land (or run
   parallel nearer than --min-gap) the less important one gives way - the close stretch is removed
   and its cut ends are led onto the other line, or the stub is trimmed. A tip sharper than
   50 degrees is shortened until its sides open to 50 degrees (so the two sides leave a printable
   land 1.25 mm from the point); a double line traced as one out-and-back wire is folded into its
   centre line; a spike too thin to be a cell and too short to be a wire is rounded off. The only
   wall between two fillable cells is never dropped (of three close lines one stays); if a colour
   boundary is lost anyway the report says where. The silhouette never
   gives way to an inner line. What could not be resolved is reported
7. join edges into wires: at each junction at most ONE pair (the straightest) runs through, every
   other wire ends there, so no two wires cross; a wire that touches itself is split; a piece
   shorter than --min-len is welded onto a neighbour as one bent wire if it can be, else dropped
   (a short piece of the figure outline is kept and flagged instead)
8. enforce >= 0.3 mm point spacing and the --max-points budget (1200; tolerance is raised
   automatically, and reported, if exceeded)
9. count kinks (bends tighter than --min-radius; legal, just harder), place forming pins (tangent
   to both legs of the bend, at least 2.6 mm apart), measure the land between grooves, build the
   cut list

Nothing is removed silently: every dropped item is listed in report.txt and drawn red in preview.png.
If the tool removed something you want, loosen the matching option or redraw it larger.
Frame snap only ever extends an end straight along its own direction, and only if that reaches the
frame within --frame-snap; it never adds a sideways jog.

Cut lengths: cut = formed length - (wire_t/2 + 0.1 mm) for each end that butts a frame or another
wire. Load the jig in the order given in cut_list.txt: window and middle frame loops, then the wires
others butt against, then the stems, and the outer (perimeter) loop last. master_pattern.svg and template_print.svg keep the full centre-line
geometry (ends touching), only pattern_data.scad is shortened.

## Options worth knowing

    --card-w 63.5 --card-h 88.9 --card-r 3.175   blank size, 2.5 x 3.5 in, corner 1/8 in (purchased blanks vary)
    --wire-t 0.28                           wire thickness (stroke width, pin offset, perimeter-frame inset)
    --outer-inset 0                         outer frame: blank edge -> OUTER FACE of the wire (0 = flush); "none" = no loop
    --middle-inset 3.861                    middle frame: card edge -> wire centre-line, all four sides; "none" = no loop
    --middle-radius 0                       middle frame corner radius
    --window X,Y,W,H                        art window (default 47 x 36, centred, top 8 mm below the card top)
    --frames "x,y,w,h,r;x,y,w,h,r;..."      explicit override: absolute centre-line rectangles instead of the three above
    --smooth                                fillet over-tight corners to --min-radius where legs allow
    --tol --min-len --min-cell --snap --frame-snap --min-gap --min-radius --kink-angle
    --slot-w 0.53 --min-land 0.45           groove width / thinnest printable wall, for the land report
                                            (0.53 = 0.28 wire + 0.25 clearance, the coupon result)
    --butt-gap 0.25                         how far butted ends stop short in pattern_data.scad (0 = touch)
    --straight-dev 0.3                      bow below which a wire counts as straight (will lean)
    --pin-d 2 --pin-angle 35 --pin-spacing 2.6 --max-pins 60 --max-points 1200
    --threshold N --despeckle N             (trace) ink threshold (default Otsu), speck size in px
    --laser                                 also write laser_blank.svg

Coordinates in pattern_data.scad: mm, origin lower-left of the card, Y up, front view.

## Telling the tracer what matters (Rev 2: feature priority)

Simplification is driven by priority, not only by size. Every line gets a class:

| class | what | treatment |
|---|---|---|
| silhouette | outer boundary of the main figure (the largest closed group of cells), found automatically | never dropped for size, never moved for an inner line |
| feature | inside a **keep** region | cells down to --min-cell-keep (1.2 mm^2), strokes down to 2 mm, outline tips preserved |
| structure | wall between two large cells (a colour boundary) | normal thresholds |
| detail | everything else | normal thresholds, scaled by --detail-level; first to give way |
| clutter | inside an **ignore** region; the art box's own border line; a cluster of strokes cut off in a corner of the art box | removed before cleaning |

Mark keep / ignore regions in any of three ways (they can be mixed):

1. **Rectangles or polygons on the command line.** Read the pixel corners off any image editor,
   exactly as for --art-box:

       python cmp.py trace art.png --art-box 80,120,1155,873 --out patterns/bird \
           --keep "260,433,530,740;665,170,913,357" --keep 819,340,904,428 --ignore 80,120,331,317

   Several rectangles are separated by `;` or given with repeated options. Prefix a rectangle
   with `mm:` to give it in card millimetres (Y up from the lower-left corner, like --window):
   `--keep mm:16.5,51.7,27.9,64.7`. Free shapes: `--keep-poly "x,y x,y x,y ..."`, `--ignore-poly`.
2. **A painted mask.** Open a copy of the art image in any paint program, circle or paint over
   what must survive in green and what is not art in red, save it under another name (same pixel
   size), and pass `--priority-mask copy.png`. A closed outline counts as everything inside it.
3. **Layers in the SVG.** master_pattern.svg carries the regions in two layers, "keep" (green) and
   "ignore" (grey). Move, reshape, delete or add shapes there in Inkscape (any rectangle, polygon
   or path in a layer / group whose id or label is `keep` or `ignore`) and run `from-svg`.
   With from-svg, command-line rectangles must use the `mm:` form.

    --keep / --ignore / --keep-poly / --ignore-poly / --priority-mask     the regions (above)
    --min-cell-keep 1.2       smallest cell inside a keep region, mm^2
    --detail-level 1..5       1 = boldest, 3 = default, 5 = finest. Scales --min-cell and --min-len by
                              1.8 / 1.35 / 1 / 0.8 / 0.6 for detail and structure only; the silhouette
                              and keep regions are not scaled
    --tip-width 1.0 --notch-depth 0.8   keep-region outlines: a tooth smaller than this (half their
                              product, as triangle area) is smoothed away, but never below three tips;
                              a needle sharper than about 15 degrees becomes one wire
    --no-auto-clutter         keep the art box border line and edge clusters (they are removed by default)
    --auto-features           experimental: treat a compact cluster of five or more tiny cells on the
                              figure outline as a keep region
    --keep-strength 1..3      how much of a keep region survives: 1 = its outline only (inner cells merged,
                              tips kept), 2 = also inner pieces of at least --min-len (default), 3 = everything
                              down to 2 mm pieces and 1.2 mm^2 cells (many tweezers-only wires)
    --no-resolve-gaps         Rev 1 behaviour: only report lines closer than --min-gap

What you get back: preview.png outlines keep regions in green and hatches ignore regions; wires in
keep regions are drawn dark green and detail wires slate, clutter is red like everything dropped.
report.txt notes, per class, how many mm of drawn line still have a wire within 0.6 mm, and for
every keep region what happened to it (cells before -> after, outline tips before -> after, cells
merged, tips shortened, pieces dropped). pattern.json has `wire_class`, `wire_region`, `regions`
and `priority` (`classes`, `features`, `figure`, `unresolved`).

What the automatic part cannot know: which small shapes are the signature features. Without a keep
region an eye of 2 mm^2 is merged away like any other small cell and a flame keeps its outline but
loses its inner cells; mark them. Clutter that touches the figure, or sits away from the art-box
edge, needs an ignore region. A real line drawn along the art-box edge (closer than 1.5 mm, over
half its length) is taken for the box border: use --no-auto-clutter if that is wrong.

Tests: `python tests/test_priority.py [OUT_DIR]` draws the comet-bird test art into tests/art/ and
checks all of the above.

---

## Artwork route (M2)

Colour artwork, or a photo / scan of a whole trading card, is interpreted into an outline automatically:

```
python tools/cmp.py trace card.jpg --name mycard --out out/            # auto: card panel found, subject fitted to the window
python tools/cmp.py trace art.png --interpret artwork --fit image --max-difficulty 60
```

| option | meaning |
|---|---|
| `--interpret auto\|outline\|artwork` | auto picks by looking at the picture; `outline` is the old path, unchanged |
| `--art-box X0,Y0,X1,Y1` | always wins over panel detection; the box chosen is printed and drawn on `interpretation.png` |
| `--subject auto\|border\|grabcut\|rembg\|mask:FILE` | how subject and background are separated (rembg is an optional local add-on) |
| `--fit subject\|image`, `--subject-margin 0.06` | fit the subject (default) or the whole picture to the art window |
| `--keep-captions` | keep the outline of caption boxes (never their text); default drops them |
| `--max-difficulty N` | ceiling on the assembly-difficulty score (default 75); merges colour-only walls, then promoted thin lines, never the silhouette or eyes |
| `--max-wires N` | optional extra ceiling on art wires, no default |

Extra outputs: `auto_outline.png` and `interpretation.png`. Wires only, captions dropped. Free and private: no
hosted service is ever called. Details, limits (upright cards only) and how to correct a bad reading are in
`docs/ARTWORK_INTERPRETER.md`. Tests: `python tests/test_interpret.py [OUT_DIR]`.

---

## `review`: manufacturability analysis of an existing pattern (Rev 2)

```
python tools/cmp.py review PATTERN_DIR                       # re-run the review, rewrite the review files
python tools/cmp.py review PATTERN_DIR --compare OTHER_DIR   # before (OTHER_DIR) / after (PATTERN_DIR) table
```

No artwork is traced. The pattern is read from `pattern.json`; if `master_pattern.svg` was saved
after it (a hand edit), the SVG is rebuilt in memory and reviewed instead, scored against the
original trace, and nothing is written unless `--out DIR` is given (run `from-svg` to rebuild the
package). `--from json|svg` forces the choice.

Files written by `review`, and by `trace` / `from-svg` / `demo` / `make`:

| file | what |
|---|---|
| `report.txt` | starts with a one-screen MANUFACTURABILITY SUMMARY: verdict, four scores with reasons, five hardest wires, five worst hotspots. The earlier report follows unchanged |
| `manufacturing_report.md` | all scores with reasons and formulas, every hotspot with its fix, every wire ranked with its metrics |
| `assembly_guide.md` | the inverted-transfer procedure for this pattern: loading order, leaners, tweezers-only wires, hotspot warnings per step |
| `heatmap.png` | difficulty heat map, hotspots numbered as in the report (fixed colour scale) |
| `difficulty.png` | wires coloured by difficulty, with IDs and a ranked legend |
| `report.json` | key `manufacturability`: scores, per-wire metrics, ranking, hotspots, verdict |

Scores (0-100, band A = good end): manufacturing and artistic fidelity are better when higher;
complexity and assembly difficulty are worse when higher. They are heuristics with fixed weights,
documented in `cloisonne/scoring.py` and copied into every `manufacturing_report.md`.

Bench time is an uncalibrated estimate. Its constants are in `cloisonne/calibration.json`:

```
python tools/cmp.py review PATTERN_DIR --calibrate-minutes-per-wire 0.8      # try a value
python tools/cmp.py review PATTERN_DIR --calibrate seconds_per_bend=20       # any constant
python tools/cmp.py review PATTERN_DIR --timed-minutes 95 --save-calibration # fit time_scale to a timed build
```

Tests: `python tests/test_review.py` (add `--write DIR` to keep the packages and pictures of the
synthetic good and bad patterns).
