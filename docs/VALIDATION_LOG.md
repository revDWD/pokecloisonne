# Physical validation log

The single source of truth for what has been tried on a real printer, with real wire, glue and
blanks. Add an entry after every bench session. Anything not listed here is unvalidated, even
if its tests pass.

Equipment: Prusa FDM printer (0.4 mm nozzle), purchased wooden card blanks (2.5 x 3.5 in,
corner radius 0.125 in, about 3 mm thick; cut size varies between blanks), flat aluminium wire
0.28 mm thick x 1.0 mm tall. No laser cutter.

## Round 1 — Rev 1 fixtures (2026-11-29)

| Item | Result | Consequence |
|---|---|---|
| Tolerance coupon | Groove clearance 0.20 to 0.30 mm worked best; 0.25 chosen | `slot_clear = 0.25` (groove 0.53 mm) is the baseline |
| Registration tray (datum corner: 2 pads on a long edge, 1 on a short edge) | Excellent fit across several blanks, very little play, easy in and out | **Validated. Do not change pocket (64.0 x 89.0 mm) or pad layout.** |
| Wire-set jig, flip transfer | Wire shapes and positions accurate. About 50 % of wire transferred on the first press; the rest moved by hand easily | Core concept confirmed. Transfer became the bottleneck: Rev 2 inverted transfer |
| Master Pattern on real card art | Silhouette, head, wings, proportions good. Two flames over-simplified; corner clutter traced | Rev 2 feature-priority simplification, keep / ignore regions |
| Windows | Pattern generation worked after changing `python` to `py -3`; STL build failed (path issue, error not captured) | Rev 2 Python build driver, `doctor` |
| Frame mandrels | Outer and middle loops too small | Rev 2.1 frame correction (see below) |

Frame finding in detail: the prototype's outermost wire follows the card perimeter. Rev 1
assumed a 2.5 mm margin outside the outer wire and a 63 x 88 mm card. Measured on the
prototype: middle frame about 0.152 in (3.86 mm) in from the card edge. The inner art-window
frame was close to correct.

## Round 2 — Rev 2.1 (planned, not yet run)

To check and record:

- [ ] `py -3 tools\cmp.py doctor` on Windows: all PASS?
- [ ] `make_card.bat` end to end on Windows from a path containing a space
- [ ] Mandrel loops, outside dimensions: outer 2.500 x 3.500 in, middle 2.207 x 3.207 in, window 1.861 x 1.428 in
- [ ] Outer loop against real blanks: flush, overhang or inboard, per edge
- [ ] Transfer coupon trials (plan in `reviews/transfer_review.md`): which factor dominates
- [ ] Inverted transfer on a full card: first-pass yield; tops of any wires left behind (clean or glued)
- [ ] Relieved jig floor and bend reliefs: any glue on curbs, any wire binding
- [ ] Flame preservation on the real pattern with `--keep`
- [ ] Is the manufacturability report right about which wires were hard? Bench time for calibration

## Pattern tests with Rev 2.1 (2026-11-30, software only)

| Test | Input | Outcome |
|---|---|---|
| Card character, re-run with keep / ignore regions | Hand-made outline | 27 wires, 319 mm; 77 % of line kept (89 % weighted); both flames kept as closed outlines; corner clutter and art-box border removed; thin lands down from 55 to 2. Verdict FIX FIRST: one pinch in the mouth flame where two stretches of outline touch |
| Slug illustration | Ordinary colour artwork, art box auto-detected | 17 wires, 208 mm; 50 % of line kept; 143 spurs, 73 kinks; eyes lost; caption box traced as the largest closed loop; subject small in the window |

Conclusion drawn by the owner: the system is tuned to curated outlines; artwork
interpretation is the real problem. Recorded in `DESIGN_DIRECTION.md`.

Windows note: both runs completed on the owner's machine, so pattern generation and review
work there. Whether the STL build ran is not yet reported.

## Rev 3 (2026-11-30, software only)

Artwork route tested on six original synthetic illustrations (four bare, two whole-card).
Not yet run on a real card scan. To check on the first real card:

- [ ] Illustration panel found on a whole-card image
- [ ] Subject separated from a painted background (try `--subject rembg` if not)
- [ ] Texture dropped, eyes and signature features kept
- [ ] Pattern acceptable without editing `auto_outline.png`? If not, what had to change

## How to add an entry

Date, revision, what was printed (STL names), settings that differ from the README, what
happened, numbers where possible (counts of wires transferred, caliper readings), photos if
any, and the decision taken. Then update the CHANGELOG if a default changed.
