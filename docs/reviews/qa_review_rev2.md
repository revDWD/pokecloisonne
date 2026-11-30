# Rev 2 final QA / design review

Date 2026-11-29. Reviewer had not seen the work being made. Nothing outside `qa2/` and `/tmp` was written
(tree checksums before/after: only `README.md` changed, by the lead). Scratch scripts: `qa2/probe.py`
(STL probes), `qa2/selfgap.py` (independent same-wire gap check), `qa2/draw_snail.py` (new test art).

## Verdict

The software pipeline, the Windows build path and the jig's nominal geometry are sound. No P0 found.
Four P1 items could each spoil the second physical attempt:

1. the glue ridges are taller than the wire stands proud, so glue will reach the curb tops and groove mouths;
2. kink reliefs merge the grooves of small features (the eye, the flame) into unguided pockets with unprintable islands;
3. a double line traced as one hairpin wire passes every gap check and yields two wires in one 1 mm slot;
4. comma arguments break if the user's terminal is PowerShell.

## What was run and what was only read

| Check | How | Result |
|---|---|---|
| `cmp.py doctor` | run | all PASS (OpenSCAD 2021.01) |
| `tests/test_cad.py`, `test_review.py`, `test_priority.py` | run | 6 / 15 / all pass; `tests/art` unchanged |
| `tests/regress.sh /tmp/base /tmp/qa2new` | run | ALL IDENTICAL. The baselines in `/tmp/base_*` look current-version, so this proves determinism only |
| `cmp.py demo --out qa2/demo` | run | 16/16 PASS |
| comet `make ... --all`, paths with spaces | run | rc 0, 14 of 14 STLs, all watertight |
| `cad/build.sh` from another cwd | run | ok |
| New art `qa2/art/lantern_snail.png`: no flags, `--keep/--ignore`, `--priority-mask` | run | no crash, 0 crossings; findings P1-3, P1-5 |
| Jig STL probes (trimesh ray and section) | run | table below |
| Transfer procedure | reasoning from the SCAD/STL dimensions | P1-1, P2-8, P2-9 |
| Windows (`.bat`, `cad.py`, `cli.py`, `doctor.py`) | read only; no Windows or cmd.exe here. PowerShell splitting was simulated at the argparse level | P1-4, P2-6, P2-7 |

### Jig probe results (comet_wire_set_jig.stl; all match the design intent)

| Item | Measured |
|---|---|
| Outer size | 74.4 x 99.4 x 8.65 mm, one body, 20.48 cm3 |
| Groove (frame and art, straight run) | 0.53 wide, floor z 1.65 = 0.75 deep |
| Curb | 1.20 each side, top z 2.40 |
| Relieved floor | z 1.80 = 0.60 below the curb top; narrowest relief pocket seen 1.43 mm |
| Mirroring | 126/126 segment midpoints open at x' = 63 - x; 26/126 at un-mirrored x (coincidental overlap). Front jig: 126/126 un-mirrored |
| Datum pads | faces at x = 63.00 (y 17.6, 70.4) and y = 0.00 (x 31.5), at z 3.5 and at z 7.0 on the fence; relieved wall at 63.4 / -0.4; free walls at x = -1.0, y = 89.0 |
| Band notches | walls 1.2 thinner at y 27.5-32.5 and 55.5-60.5 (free-side notch absorbs up to 33); pads are at y 13.6-21.6 and 66.4-74.4: clear. Press-block channels at the same y |
| Min solid under cuts | 1.50 mm (relief over label); 1.65 under grooves. Needs >= 1.2 |
| registration_tray | 78.4 x 103.4 x 4.4, 21.61 cm3; triangle set identical to the Rev 1 `stl/registration_tray.stl` |
| Press block vs fence | block occupies card 1..62 x 1..87, 1 mm inside the pad faces; fence is L-shaped on two sides only, top 3.0 mm above the blank's back; block back about 11 mm above the blank. No collision |

## P1: likely scrap or frustration

### P1-1 Glue ridges (0.5 mm) are taller than the wire stands proud (0.25 mm)

Reasoning, not tested.

- `glue_spreader.scad:24` `notch_a = [1.0, 0.5, 1.5]` leaves ridges 0.5 mm high (mean 0.17).
- Curb tops are 0.25 mm below the glued face. The STL section at z = 2.3 shows 2000 of 5691 mm2 of the pocket
  (35 %) at curb height, all of it within 1.2 mm of a groove.
- When the blank is hinged down the ridges hit the curbs. A 0.17 mm mean film in a 0.25 mm gap bridges about two
  thirds of the curb area (about 1300 mm2, against 322 mm2 of wire bond) and lies at every groove mouth.
- `transfer_review.md` 4.2 says "glue must never reach the groove walls" (area ratio 0.19); 4.1 only allows
  for "a film over about 0.2 mm".
- The floor relief removes contact where it never mattered, far from the wires, and keeps it where it does.
- Likely symptoms: jig stuck to the blank at 45-60 min, glue strings at the lift, wire held in the groove.

Recommended:
- `glue_spreader.scad:24`: `notch_a = [1.3, 0.3, 1.5]` (ridge 0.30, mean 0.13). Keep the present edge as the
  second edge so both can be tried.
- `guide.py` step 7 and `transfer_review.md` 7.1: 0.7-0.9 g instead of 0.9-1.2 g.
- Make the transfer coupon mandatory before a real card, and add "glue on curb tops or in groove mouths, yes/no"
  to what is recorded per press (`transfer_review.md` 6.2 "Measure").
- Paste wax on the curb tops by default (4.8 has it as a remedy only).
- If the coupon still shows curb contact: `config.scad:94` `curb_w = 0.86`, and try `wire_proud = 0.40`
  (line 31) on one coupon, accepting more lean.

### P1-2 Kink reliefs merge small features into unguided pockets with unprintable islands

Measured on the comet STL.

- Eye (wire6, 5.2 mm loop, about 1.65 mm across): the groove plus eight reliefs is one pocket about 2.7 mm
  across, with a 0.44 mm2 centre post 0.75 mm tall. The post will not print on a 0.4 nozzle, so the eye
  wire has about +/-0.4 mm of float.
- Tail flame: islands of 0.20, 0.33, 0.61, 0.68 mm2 and lands under 0.30 mm; groove blobs up to about 1 mm wide,
  in which the 2.0-2.9 mm straight pieces (wire14, 16, 21, 22) can fall flat once the stack is turned over.
- Cause, by reading: `config.scad:173` `if (j != i && ...)`. The land guard skips the wire's own other
  segments and never looks at the island a group of reliefs leaves.
- `report.txt` says "minimum land between grooves: 0.53 mm"; the STL has lands under 0.30 mm.

Recommended:
- `config.scad` `kink_reliefs`: emit a relief only if both legs at the vertex are >= 1.5 mm, and also measure
  the distance to non-adjacent segments of the same wire (drop the `j != i` exclusion for those).
- Review: add a hotspot type "unprintable land / island" from the buffered groove union
  (island < 1 mm2 or neck < 0.45 mm), and let it lower the manufacturing score.
- `README`: an eye loop under about 2.5 mm across is hand-set, not jig-set.

### P1-3 Double line traced as one hairpin wire: grooves overlap, nothing reports it

Run on the snail art with no flags.

- wire12 is one 78.5 mm "bent" wire: out along y = 49.56, back along y = 50.07, so 0.51 mm apart for 38 mm.
- That is under the 0.53 groove width. The jig gets a single slot about 1.04 mm wide, and the cut list asks for a
  78 mm hairpin.
- The report says "min gap found 1.16", "wire closer than min-gap 0.0 mm", "minimum land 0.63"; the verdict is
  GO WITH CARE for other reasons.
- With `--ignore` on the corner the same line pair was collapsed correctly ("thin loop"). In the no-flag run
  the corner-clutter removal opened the right-hand end, so it was no longer a closed loop.
- Cause, by reading: `geom.py` `parallel_stats`, `if j == i: continue`, with the same exclusion in the land
  measurement. `qa2/selfgap.py` finds it.
- The same blind spot hides converging sides near spike tips: comet wire15 is 0.45 mm apart over about 2 mm, and
  the crest and crown spikes are 0.63-0.77 mm apart. These grooves merge too.
- This is the user's reported problem 4 surviving in one case.

Recommended:
- `geom.py` `parallel_stats` (and the land measure): include same-edge pairs more than about 2.5 mm apart along
  the wire.
- `pattern.py`: run the thin-loop collapse on open U shapes as well as closed loops.
- `tests/test_priority.py`: add a test with a double line open at one end.

### P1-4 PowerShell breaks the comma arguments

Simulated at the argparse level; the PowerShell behaviour is from knowledge, not run.

- Under cmd.exe `%*` forwards `--art-box 247,361,1322,1114` and `--keep "a,b,c,d;e,f,g,h"` verbatim, quoted or
  not. That part is fine.
- PowerShell is the default terminal on Windows 11. It passes an unquoted `247,361,1322,1114` to a native command
  as four arguments, and an unquoted `;` ends the command.
- `cmp.py make art.png n --art-box 80 120 1155 873` gives "argument --art-box: expected 4 comma-separated
  numbers"; `--keep 395 140 650 345` fails the same way.
- The user probably ran Rev 1 from cmd, since the art box worked, so this bites only if they switch terminals.

Recommended:
- `cli.py`: give `--art-box`, `--window`, `--keep`, `--ignore`, `--frames` `nargs='+'` and join the pieces with
  `,` before parsing. For `--keep`/`--ignore`, each use of the option then holds one rectangle or a quoted list.
- `README`: one line saying to quote values in PowerShell and to start the script as `.\make_card.bat`.

### P1-5 Three near-parallel lines all dropped: a colour boundary disappears

Run on the snail art, with and without keep regions.

- Where the shell overlaps the body, three drawn lines lie within about 1 mm of each other: the body's top
  edge, the shell arc and the inner rim.
- All three were dropped as "parallel wire" (report items 76, 79, 80: 3.9, 7.0, 7.2 mm at about (27, 55)).
- Polygonising `pattern.json` shows shell, body and head as one 289 mm2 cell.
- The report still says "structure 115 of 118 mm (97 %)", fidelity 81 B, and gives no warning.
- The art is partly to blame, because a hidden line is drawn through the shell. But one of the three should survive.

Recommended:
- `pattern.py` `pass_parallel` (line 236): before dropping edge i, check that its partner still exists and is not
  itself a drop candidate; and never drop an edge whose removal merges two cells that are both >= `min_cell`.
  Shift it to min-gap, or keep the longest of the group.
- Report: list "cells merged by a dropped boundary" and include it in the fidelity score.

## P2: polish

1. **Stale Rev 1 STLs in `stl/`.** `wire_set_jig.stl` and `demo_wire_set_jig.stl` (07:48 / 07:54, 22.56 cm3,
   no relief, placeholder or demo pattern) sit next to where the new files land. A user could print the wrong
   jig. Empty `stl/` before packaging.
2. **Headline contradicts the scores.** `preview.png` and `report.txt` lead with "KEPT 68 % ... WARNING: heavy
   loss" in red, while fidelity is 79 B and 92 % is kept by priority weight. Most of the loss is intended
   (clutter, doubled lines). Lead with the weighted figure, or leave clutter and collapsed doubles out of the
   plain percentage.
3. **Over-preserved keep regions.** The comet tail keeps 10 cells, five of them under 3 mm2 (1.3 mm2 is about
   0.8 mm clear inside the wire), built from 10 tweezers-only pieces of 2.0-5.8 mm. The tool says so (H1,
   severity 89), but the default is closer to unbuildable than to "recognisable". Consider
   `--min-cell-keep 2.0` and welding pieces under 3 mm inside keep regions. Stubs with a free end remain:
   wire8 (wing), wire22 (tail), and legs 23/24 with the feet removed.
4. **Drop-out test (`guide.py:138`) scatters the wires.** It tips all 28 pieces, including 16 tweezers-only
   ones, onto a card and has them reloaded. Better: close the dry stack (blank, block, bands), turn over, tap,
   lift the jig. Whatever stays in the jig is gripped. Put the jig back and turn over again, and everything is
   reseated.
5. **Step 10 timing.** Fitting two bands with thumbs in the thumb gaps within 20 s of contact is tight, and no
   band size is given anywhere. The stack girth at a notch is about 178 mm. Say "No. 32/33 band, about 75-90 mm
   flat" and "park both bands round the jig before gluing, then roll them into the notches".
6. **`cli.py:345` prints `python "..." build "..."`.** The user's machine has only `py -3`. Print the bat
   form or `sys.executable`. `tools/README.md` uses `python cmp.py` throughout.
7. **Double-clicking or dragging onto `make_card.bat`** closes the window at the end, so any error is lost.
   Add a `pause` when `%cmdcmdline%` shows a `/c` launch.
8. **OpenSCAD cannot write.** If `openscad.com` is absent (portable or scoop builds), the echo check relies
   on the GUI exe's piped stderr. If Defender "Controlled folder access" is on, OpenSCAD cannot write under
   `Pictures\`; the smoke test would fail with "did not produce an STL". Add that hint to the doctor FAIL text
   (`doctor.py`, smoke-test line).
9. **`press_block.scad` header** says the block "drops between the jig's hinge-fence walls". The fence is on two
   sides only; nothing locates the block. Harmless, but the wording suggests a fit that is not there.

## Things checked and found fine

- **Flames (comet, with keep regions):** tail and crest are closed outlines with tips (8 and 6 by the tool; the
  polygonised cells agree). The art-box border line is not traced; the corner fan and the sparkles are removed.
  Hotspots H1 (tail) and H2 (eye and crest) and the hardest-wire ranking match the pictures.
- **Snail:** corner decoration in the lower-right (a different corner from the dev art) removed with no flags;
  the automatic art box sits inside the border line; the crown keeps 5 cells and 7 tips; the eye survives only
  with a keep region, as documented.
- **Mask versus rectangles:** identical apart from one coordinate (47.11 vs 47.13 mm) at the ignore boundary.
- **Inversion:** the blank is on before anything is turned (steps 8-10), so nothing can fall out. Wire travel
  is at most the 0.25 mm proud, leaving >= 0.5 mm of groove. Wires never sit at a relief edge (the curb is
  1.2 mm each side). Glue cannot pool in the relief once inverted.
- **Batch files:** CRLF, ASCII, `%~dp0` quoted, `py -3` tried first, errorlevel kept in `RC` before the echo.
- **Python on Windows:** no non-ASCII characters in any source; stdout uses `errors='replace'`; files are
  written as UTF-8; images are read with `np.fromfile` and `imdecode`; OpenSCAD is run from an argument list;
  wrapper paths are absolute with forward slashes; `openscad.com` is preferred; `os.startfile` is guarded.
- **Printability at 0.4 mm / 0.15 mm:** all cut depths are whole layers, curbs are 1.2 mm, and relief pockets
  are >= 1.2 mm. Only the islands in P1-2 will not print.
