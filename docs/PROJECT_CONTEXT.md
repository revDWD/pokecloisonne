# Project context

What this project is for, the thinking behind it, and the decisions that should not be
re-litigated without new evidence. Read with [VALIDATION_LOG.md](VALIDATION_LOG.md).

## What it is

A system that turns artwork into a buildable **modern cloisonné** card: flat wire standing on
edge, glued to a card-sized blank to form cells, which are then filled with coloured material.
The first subject is a trading-card layout: three nested rectangular wire frames (outer on the
card perimeter, a middle border, an art window) with character line art inside the window.

The hard part of the craft was forming the wire artwork accurately and placing it. The system
removes most of that by generating a **Cloisonné Master Pattern** from the art and printing
fixtures from it.

## The goal, restated (2026-11-30)

Convert **artwork** into a cloisonné design, not line art into geometry. The first pattern
test succeeded because its input was a hand-made outline that had already made the artistic
decisions; a test on ordinary colour artwork did not. Deciding which boundaries become wire,
which details become colour and which disappear is the hard problem, and the user must be able
to guide it. See [DESIGN_DIRECTION.md](DESIGN_DIRECTION.md).

## Philosophy

1. **The Master Pattern is the product.** Fixtures and STLs are downstream of a good pattern.
   When choosing what to work on, pattern quality comes first.
2. **Interpretation, not reproduction.** The pattern is a manufacturing interpretation of the
   art. It keeps what makes the subject recognisable (silhouette, face, signature features,
   colour boundaries) and removes what wire cannot do (texture, gradients, tiny detail).
3. **Not all lines are equal.** Simplification is feature-priority-driven. The user can say
   what matters (keep) and what does not (ignore).
4. **Manufacturing engineer, not hobbyist.** Repeatable, measured, parametric. Every number
   has a parameter; every claim says whether it was measured, calculated or assumed.
5. **Bench results outrank reasoning.** Something validated on the bench is not changed
   without a bench reason. Something only reasoned about is labelled as such.
6. **Platform direction.** The code is being shaped toward a hosted service with an
   interactive pattern editor ([ROADMAP.md](ROADMAP.md)). Do not build the website yet; do
   keep modules cleanly separated with data contracts.

## The process in one paragraph

Art image -> `cmp.py trace` (or `make`) -> Master Pattern (`master_pattern.svg`,
`pattern.json`, `pattern_data.scad`) + review (scores, hotspots, cut list, assembly guide) ->
OpenSCAD fixtures -> print -> form frame loops on mandrels, form art wires into the wire-set
jig's grooves -> glue the blank, hinge it face-down onto the wires, invert, tap, wait, lift the
jig -> set the outer loop by hand -> fill in the registration tray.

## Decisions and why

| Decision | Reason | Status |
|---|---|---|
| Groove fixture with flip transfer is the core, not a stamp or pins | It forms and positions in one fixture; no artwork is transferred to the blank | Geometry validated on the bench; transfer yield 50 % in Rev 1 |
| Datum-corner registration (3 pads) instead of a full pocket | Bought blanks vary in cut size | Validated: "excellent fit" |
| Pocket stays 64.0 x 89.0 mm | That is what was printed and validated; real play is 0.5 / 0.1 mm | Preserved exactly through the card-size correction |
| `slot_clear = 0.25` | Tolerance coupon result | Validated |
| Outer wire on the card perimeter, flush | Matches the user's prototype; the user will adjust on the mandrel | Rev 2.1, unvalidated |
| Middle frame 0.152 in from the edge | Caliper measurement on the prototype | Rev 2.1, unvalidated |
| Outer loop set by hand after the press | Blank size error lands on it; keeps edge glue out of the press | User's choice for now; its groove stays in the jig |
| Frames derived from card + wire by intent | Rev 1 hard-coded unrelated rectangles and got them wrong | Rev 2.1 |
| Inverted transfer (band, flip, tap) | Rigid blank on rigid wires touches only the highest; gravity closes the gap | Reasoned, unvalidated |
| Relieved jig floor with curbs; bend reliefs | Less plastic near the glue; hand-bent corners have a radius | Reasoned, unvalidated |
| Small cells merge into neighbours | Deleting walls dismantled flames into stubs | Tested on original art only |
| Scores are heuristic and say so | One bench result cannot calibrate a model | Calibration hook exists |
| Build driven from Python, not batch files | Windows quoting and paths failed in Rev 1 | Untested on Windows |
| No laser steps | The user has no laser | `--laser` output remains optional |

## Constraints that shape the design

- FDM, 0.4 mm nozzle, 0.15 mm layers: narrowest reliable groove about 0.5 mm; a land between
  grooves needs about 0.45 mm; ridges under about 0.9 mm are fragile.
- Wire on edge cannot cross another wire, and a straight piece does not stand unaided.
- Printed fixtures are for cold steps only.
- OpenSCAD 2021.01 compatibility (the version people have installed).
- Runs on Windows without manual edits; paths may contain spaces.

## Intellectual property stance

The tool processes whatever line art the user supplies. The repository itself contains only
original test art (a lighthouse, a comet-bird, a snail, a sailboat, a teapot, a leaf creature).
Patterns made from third-party artwork are the user's own business and are git-ignored by
default (`patterns/*`). AI assistants working on this project have declined to draw or trace
franchise characters themselves and have developed against original art with the same failure
modes; keep doing that for anything committed here.

## Open questions

- Does inverted transfer raise first-pass yield, and which factor dominates (film thickness,
  sealed blank, inversion, wait time)?
- Does the flush outer loop fit real blanks, or is an inset needed?
- How blunt do flame tips look in wire? Tips are opened to about 50 degrees so both sides of a
  spike can have their own groove.
- How well do difficulty scores predict what was hard on the bench?
- Middle-frame inset: 0.152 in was measured edge to wire; centre-line or outer face?
- Future: traditional cloisonné on copper blanks (thinner blank, different wire, kiln). The
  forming and registration ideas carry over; the glue-transfer step would need rethinking.
