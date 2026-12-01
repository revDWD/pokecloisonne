# Manufacturability report: demo

Source: trace of demo_outline.png  art-box 162,157,1038,826. Card 63.5 x 88.9 mm, wire 0.28 mm, groove 0.53 mm, minimum printable land 0.45 mm.

**Verdict: GO WITH CARE.** Transfer risk 45/100: expect to set about 11 of 24 wires by hand after the first press.
- also: 5 high-severity hotspot(s): H1 kink cluster; H2 short legs; H3 kink cluster

The scores are heuristics: fixed, documented weights applied to measured geometry. They are for ranking wires and comparing versions of a pattern. They have not been calibrated against bench results.

## Scores

| score | 0-100 | band | direction | three largest reasons |
|---|---|---|---|---|
| manufacturing | 78 | B | higher = better | transfer risk 45/100 (11 of 24 wires at 50 or more) (13.6 pts); forming effort 34/100 (hardest: wire16 54, wire8 52, wire13 45) (8.4 pts); 0.8 mm of wire runs parallel closer than min-gap 1.10 (0.2 pts) |
| artistic fidelity | 85 | A | higher = better | 25 drawn feature(s) dropped or altered (short path x19, small cell x3, thin loop x2, gap x1) (8.0 pts); 95 % of the drawn line kept, weighted by priority class (plain length: 82 %, 272 of 332 mm) (4.2 pts); 3 small cell(s) opened into their neighbours (16 art cells left) (2.4 pts) |
| complexity | 41 | C | higher = more complex | 24 art wires (14.7 pts); 272 mm of art wire (9.4 pts); 33 bends (7.1 pts) |
| assembly difficulty | 40 | C | higher = harder | complexity 41/100 (16.5 pts); forming effort 34/100 (33 bends, 12 kinks, 15 short legs) (11.7 pts); transfer risk 45/100 (11 wires likely to need setting by hand, 8 tweezers-only) (11.3 pts) |

Band A is always the good end. Manufacturing and fidelity: A >= 85, B >= 70, C >= 55, D >= 40, E below. Complexity and assembly difficulty: A < 20, B < 35, C < 50, D < 65, E above.

Manufacturing score parts: jig printability 99/100, forming effort 34/100, transfer risk 45/100.

Fidelity basis: priority-weighted length (SILHOUETTE 4, FEATURE 3, STRUCTURE 2, DETAIL 1). Silhouette: kept share of SILHOUETTE-class length.

| priority class | kept mm | lost mm |
|---|---|---|
| SILHOUETTE | 109.7 | 0.0 |
| FEATURE | 0.0 | 0.0 |
| STRUCTURE | 95.9 | 0.0 |
| DETAIL | 93.1 | 39.1 |

## Assembly estimate (uncalibrated heuristic)

Bench time **65 to 125 minutes** for forming, loading and transfer; glue cure (45-60 min under weight) and enamel filling are not included. Between 11 and 12 wires are expected to need setting by hand after the first press.

| item | minutes |
|---|---|
| setup | 10.0 |
| frames | 9.0 |
| wires | 12.0 |
| bends | 8.2 |
| kinks | 6.0 |
| short legs | 7.5 |
| length | 4.5 |
| tweezers | 8.0 |
| hand-setting allowance | 16.5 to 18.0 |
| range factors | x 0.80 to x 1.50 |

Constants come from `cloisonne/calibration.json` (calibration.json). They are guesses. After timing a real build, run `python tools/cmp.py review PATTERN_DIR --timed-minutes N --save-calibration`, or set one constant with `--calibrate-minutes-per-wire X` / `--calibrate KEY=VALUE`.

## Heat map

![difficulty heat map](../previews/heatmap.png)

Darker means more difficulty per square millimetre: hard forming, tight clearance, kinks, short legs and transfer risk, smoothed over 1.6 mm. The scale is fixed, so two patterns can be compared. Numbers are the hotspots below.

## Risk hotspots

| # | severity | what and where | x, y (card mm) | wires | cause | suggested fix |
|---|---|---|---|---|---|---|
| H1 | 60 high | kink cluster, top centre of the art window | 27.9, 72.1 | 5, 8, 2, 10, 11 | 3 kinks, 2 short legs, 1 tweezers-only wire, 5 junctions within 4 mm | round these corners: re-run with --smooth, or redraw wire8 with bends of radius >= 0.8 mm and legs >= 1.5 mm; if this is a signature feature, mark it as keep and raise its detail (draw it larger) |
| H2 | 57 high | short legs, centre of the art window | 39.6, 66.6 | 12, 13 | 5 short legs, 1 tweezers-only wire, 1 kink within 4 mm | round these corners: re-run with --smooth, or redraw wire13 with bends of radius >= 0.8 mm and legs >= 1.5 mm; if this is a signature feature, mark it as keep and raise its detail (draw it larger) |
| H3 | 46 high | kink cluster, top left of the art window | 19.8, 71.7 | 3, 7 | 2 kinks, 1 long sprung loop, 1 leaning straight wire within 4 mm | round these corners: re-run with --smooth, or redraw wire3 with bends of radius >= 0.8 mm and legs >= 1.5 mm; if this is a signature feature, mark it as keep and raise its detail (draw it larger) |
| H4 | 46 high | short legs, middle right of the art window | 48.8, 60.7 | 16 | 4 short legs, 1 kink within 4 mm | round these corners: re-run with --smooth, or redraw wire16 with bends of radius >= 0.8 mm and legs >= 1.5 mm; if this is a signature feature, mark it as keep and raise its detail (draw it larger) |
| H5 | 43 high | tweezers-only wire, centre of the art window | 34.5, 60.6 | 18, 19, 15 | 2 tweezers-only wires, 1 leaning straight wire within 4 mm | merge wire18 into the wire it butts (draw them as one bent wire), or drop it; if it is a signature detail, mark as keep and raise detail so it is longer than 5 mm |
| H6 | 29 moderate | kink cluster, top centre of the art window | 28.5, 77.4 | 2 | 1 kink, 1 tiny cell within 4 mm | round these corners: re-run with --smooth, or redraw wire2 with bends of radius >= 0.8 mm and legs >= 1.5 mm; if this is a signature feature, mark it as keep and raise its detail (draw it larger) |
| H7 | 26 moderate | kink cluster, top left of the art window | 12.6, 71.4 | 3 | 1 kink, 1 short leg within 4 mm | round these corners: re-run with --smooth, or redraw wire3 with bends of radius >= 0.8 mm and legs >= 1.5 mm; if this is a signature feature, mark it as keep and raise its detail (draw it larger) |
| H8 | 26 moderate | kink cluster, middle right of the art window | 53.3, 59.6 | 16 | 1 kink, 1 short leg within 4 mm | round these corners: re-run with --smooth, or redraw wire16 with bends of radius >= 0.8 mm and legs >= 1.5 mm; if this is a signature feature, mark it as keep and raise its detail (draw it larger) |
| H9 | 23 moderate | tweezers-only wire, centre of the art window | 28.4, 65.5 | 14 | 1 tweezers-only wire within 4 mm | merge wire14 into the wire it butts (draw them as one bent wire), or drop it; if it is a signature detail, mark as keep and raise detail so it is longer than 5 mm |
| H10 | 23 moderate | tweezers-only wire, top centre of the art window | 39.4, 74.6 | 6 | 1 tweezers-only wire within 4 mm | drop wire6 or redraw it longer than 5 mm; tweezers-only pieces rarely transfer |
| H11 | 23 moderate | tweezers-only wire, top right of the art window | 48.2, 79.0 | 1 | 1 tweezers-only wire within 4 mm | merge wire1 into the wire it butts (draw them as one bent wire), or drop it; if it is a signature detail, mark as keep and raise detail so it is longer than 5 mm |
| H12 | 23 moderate | tweezers-only wire, top right of the art window | 51.3, 69.6 | 9 | 1 tweezers-only wire within 4 mm | drop wire9 or redraw it longer than 5 mm; tweezers-only pieces rarely transfer |
| H13 | 17 moderate | kink cluster, bottom left of the art window | 9.4, 50.2 | 23 | 1 kink within 4 mm | round these corners: re-run with --smooth, or redraw wire23 with bends of radius >= 0.8 mm and legs >= 1.5 mm; if this is a signature feature, mark it as keep and raise its detail (draw it larger) |
| H14 | 17 moderate | kink cluster, top centre of the art window | 30.9, 70.2 | 8 | 1 kink within 4 mm | round these corners: re-run with --smooth, or redraw wire8 with bends of radius >= 0.8 mm and legs >= 1.5 mm; if this is a signature feature, mark it as keep and raise its detail (draw it larger) |

## Wires by difficulty

![wires coloured by difficulty](../previews/difficulty.png)

| rank | wire | difficulty | band | main factors (points) | type | formed mm | cut mm | bends | turn deg | sharpest R | shortest leg | kinks | stands | butt ends / joined by | min land | handling | transfer risk (mode) | priority |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | wire16 | 54 | hard | short legs between bends 15, small piece 10, kinks 8 | closed loop | 14.9 | 14.9 | 8 | 530 | 0.67 | 0.7 | 2 | self-standing | 0 / 0 | 1.22 | small | 37 (grip) | STRUCTURE |
| 2 | wire8 | 52 | hard | small piece 12, short legs between bends 11, kinks 10 | closed loop | 12.7 | 12.7 | 4 | 360 | 0.70 | 1.3 | 4 | self-standing | 0 / 4 | >3 | small | 42 (seat) | SILHOUETTE |
| 3 | wire13 | 45 | hard | short legs between bends 14, small piece 11, transfer risk 7 | bent | 6.7 | 6.7 | 5 | 247 | 1.12 | 1.0 | 1 | self-standing | 0 / 0 | 1.47 | small | 48 (free) | DETAIL |
| 4 | wire3 | 42 | hard | kinks 9, short legs between bends 9, transfer risk 7 | closed loop | 24.4 | 24.4 | 5 | 572 | 0.74 | 1.3 | 3 | self-standing | 0 / 0 | 0.57 | small | 48 (grip) | SILHOUETTE |
| 5 | wire23 | 24 | moderate | kinks 5, many bends 4, short legs between bends 3 | bent | 10.1 | 9.6 | 4 | 295 | 0.62 | 1.8 | 1 | self-standing | 2 / 0 | 1.04 | small | 22 (seat) | STRUCTURE |
| 6 | wire9 | 24 | moderate | small piece 12, transfer risk 12 | straight | 3.5 | 3.5 | 0 | 0 | - | 3.5 | 0 | leans | 0 / 0 | 0.67 | tweezers-only | 84 (lean) | DETAIL |
| 7 | wire12 | 24 | moderate | small piece 12, transfer risk 12 | straight | 3.5 | 3.5 | 0 | 0 | - | 3.5 | 0 | leans | 0 / 0 | 0.61 | tweezers-only | 84 (lean) | DETAIL |
| 8 | wire6 | 24 | moderate | small piece 12, transfer risk 12 | straight | 3.6 | 3.6 | 0 | 0 | - | 3.6 | 0 | leans | 0 / 0 | 0.77 | tweezers-only | 84 (lean) | DETAIL |
| 9 | wire19 | 23 | moderate | small piece 12, transfer risk 11 | straight | 3.9 | 3.6 | 0 | 0 | - | 3.9 | 0 | leans | 1 / 0 | 1.22 | tweezers-only | 80 (lean) | DETAIL |
| 10 | wire5 | 23 | moderate | small piece 12, transfer risk 11 | straight | 3.2 | 2.7 | 0 | 0 | - | 3.2 | 0 | leans | 2 / 0 | >3 | tweezers-only | 79 (lean) | DETAIL |
| 11 | wire18 | 23 | moderate | small piece 12, transfer risk 11 | straight | 3.7 | 3.2 | 0 | 0 | - | 3.7 | 0 | leans | 2 / 0 | 1.20 | tweezers-only | 77 (lean) | SILHOUETTE |
| 12 | wire1 | 23 | moderate | small piece 12, transfer risk 11 | straight | 4.8 | 4.6 | 0 | 0 | - | 4.8 | 0 | leans | 1 / 0 | 0.73 | tweezers-only | 77 (lean) | DETAIL |
| 13 | wire14 | 23 | moderate | small piece 12, transfer risk 11 | straight | 4.0 | 3.6 | 0 | 0 | - | 4.0 | 0 | leans | 2 / 0 | 1.21 | tweezers-only | 76 (lean) | STRUCTURE |
| 14 | wire24 | 22 | moderate | short legs between bends 9, many bends 5, lots of turning 3 | bent | 16.1 | 15.6 | 6 | 404 | 0.82 | 1.1 | 0 | self-standing | 2 / 0 | 1.19 | fingers | 13 (grip) | STRUCTURE |
| 15 | wire17 | 22 | moderate | small piece 12, transfer risk 10 | straight | 5.1 | 4.6 | 0 | 0 | - | 5.1 | 0 | leans | 2 / 0 | 1.21 | small | 71 (lean) | STRUCTURE |
| 16 | wire2 | 20 | moderate | small piece 8, kinks 5, transfer risk 3 | bent | 13.7 | 13.3 | 1 | 188 | 1.83 | 6.9 | 1 | self-standing | 2 / 2 | 0.81 | small | 20 (seat) | SILHOUETTE |
| 17 | wire4 | 20 | moderate | small piece 7, closed loop seam 4, transfer risk 4 | closed loop | 22.0 | 22.0 | 0 | 360 | 2.68 | 22.0 | 0 | self-standing | 0 / 0 | 0.61 | small | 28 (grip) | SILHOUETTE |
| 18 | wire7 | 11 | easy | transfer risk 10, small piece 2 | straight | 9.4 | 9.4 | 0 | 0 | - | 9.4 | 0 | leans | 0 / 0 | 0.53 | small | 68 (lean) | DETAIL |
| 19 | wire15 | 10 | easy | transfer risk 8, small piece 1 | straight | 9.4 | 9.2 | 0 | 0 | - | 9.4 | 0 | leans | 1 / 2 | 1.06 | small | 60 (lean) | SILHOUETTE |
| 20 | wire20 | 6 | easy | transfer risk 2, lots of turning 2, long shape to match 2 | bent | 46.6 | 46.1 | 0 | 187 | 1.73 | 46.6 | 0 | self-standing | 2 / 6 | 0.59 | long | 18 (grip) | STRUCTURE |
| 21 | wire11 | 6 | easy | transfer risk 6 | straight | 14.1 | 13.6 | 0 | 2 | - | 14.1 | 0 | leans | 2 / 3 | 1.11 | fingers | 41 (lean) | SILHOUETTE |
| 22 | wire10 | 6 | easy | transfer risk 6 | straight | 14.1 | 13.6 | 0 | 1 | - | 14.1 | 0 | leans | 2 / 2 | 1.16 | fingers | 41 (lean) | SILHOUETTE |
| 23 | wire21 | 6 | easy | transfer risk 6 | straight | 12.7 | 12.2 | 0 | 0 | - | 12.7 | 0 | leans | 2 / 0 | 0.51 | fingers | 41 (lean) | STRUCTURE |
| 24 | wire22 | 3 | easy | small piece 1, transfer risk 1 | bent | 9.6 | 9.1 | 0 | 23 | 4.48 | 9.6 | 0 | self-standing | 2 / 1 | 0.83 | small | 6 (short) | STRUCTURE |

Transfer modes: lean = leans in its groove / may stay behind; short = short piece, little glue line; free = free ends, nothing locates it; grip = sprung shape may grip its groove; seat = kinks may stop it seating.

## Measured and heuristic

Measured from the pattern geometry: lengths, bends, turning, radii, legs, kinks, straight / bent / loop, butt joints, lands and gaps (0.25 mm samples, junction zones excluded), cells, crossings, what was dropped.

Heuristic: every 0-100 number, the bands, hotspot severity, the heat map weights, the transfer-risk estimate and the bench time. Only one bench observation exists (a 21-wire, 471 mm pattern: accurate wire, about half transferred on the first press); it is not enough to calibrate anything.

## Formulas

From the docstring of `cloisonne/scoring.py`:

```
Manufacturability analysis engine: per-wire metrics, pattern scores, risk hotspots.

    mfg = analyse(pattern, review)          # plain dict, JSON-ready; stored as Review.manufacturability

Pure: no files (apart from reading calibration.json), no printing, arguments not modified.
Every number below is either MEASURED from the pattern geometry or a HEURISTIC built from
measured numbers with the fixed weights in this file.  Nothing here has been calibrated against
bench results; the one real data point is recorded in calibration.json as a comment.

PER-WIRE METRICS (wire_metrics)                                                       measured
    length, cut             formed centre-line length / cut length (from the cut list)
    bends                   vertices turning more than params.pin_angle
    total_turn_deg          sum of |turn| over all vertices
    sharpest_radius         tightest vertex bend radius (same estimate the kink finder uses)
    legs, shortest_leg      arc length between consecutive bends, and from a bend to a wire end
    short_legs              legs under SHORT_LEG_MM
    kinks                   kinks reported by the review on this wire
    kind / stands           straight | bent | closed loop;  self-standing | marginal | leans
    butt_ends, joined_by    own ends that butt something; other wires' ends that butt this wire
    min_land                narrowest wall to a neighbouring groove (centre distance - slot width),
                            junction zones excluded; None when nothing is within CLEAR_REACH mm
    close_len               mm of this wire running parallel closer than params.min_gap
    extent, handling        largest dimension; tweezers-only (< TWEEZERS_MM) | small | fingers | long

TRANSFER RISK per wire, 0-100                                                         heuristic
    Five failure modes, each 0..1, combined as independent risks:
        lean   = L * (0.55 + 0.45 * short)       L = 1 leans, 0.5 marginal, 0 self-standing
        short  = clamp((12 - length) / 9)        short pieces carry little glue line / weight
        free   = 0.15 * free ends                nothing butts the end, so nothing locates it
        grip   = sat(length, 40) * shape * c     shape = 1 closed, else sat(total turn, 180 deg);
                                                 c = 1 closed, 0.8 open (sprung in its groove)
        seat   = sat(kinks, 3)                   kinked wire does not drop to the groove floor
    risk = 100 * (1 - (1 - 0.75 lean)(1 - 0.175 short)(1 - free)(1 - 0.8 grip)(1 - 0.5 seat))
    sat(x, k) = x / (x + k): 0 at 0, 0.5 at k, never reaches 1.

FABRICATION DIFFICULTY per wire, 0-100 (higher = harder)                              heuristic
    sum of weight * factor, factor 0..1; weights sum to 100 (WIRE_WEIGHTS):
        short_legs 20   0.6 * sat(short legs, 2) + 0.4 * clamp((3 - shortest leg) / 3)   [needs a bend]
        kinks      15   sat(kinks, 2)
        transfer   14   transfer risk / 100
        handling   12   1 tweezers-only, falling linearly to 0 at 2 * TWEEZERS_MM
        bends      10   sat(bends, 6)
        fit         8   sat(length, 60) * (1 closed, else sat(total turn, 180 deg)): a long curved
                        shape has to match its groove everywhere
        turning     6   sat(total turn, 360 deg)
        clearance   6   clamp((min_land_required - min_land) / min_land_required)  (overlap = 1)
        radius      5   clamp((1.5 * min_radius - sharpest radius) / (1.5 * min_radius))
        closure     4   1 for a closed loop (the seam has to be closed by hand)
    bands: easy < 20 <= moderate < 40 <= hard < 60 <= very hard

PATTERN SCORES (pattern_scores), each 0-100 with a band A-E and its three largest reasons
    manufacturing   higher = better.   100 - sum of penalty points:
        printability of the jig (45):
            thin lands      16 * sat(sum over thin places of (0.5 + deficit), 4)   deficit = (min_land - land) / min_land
            groove overlaps  8 * sat(places with land <= 0, 3)
            sub-min-gap run  8 * sat(mm of parallel run closer than min-gap, 25)
            minimum gap      3 * clamp((min_gap - smallest gap) / min_gap)
            crossings        7 * sat(crossings, 0.5)
            tiny cells       3 * sat(art cells below min-cell, 3)
        formability (25):  25 * (0.6 * mean wire difficulty + 0.4 * mean of the 3 hardest) / 100
        transfer (30):     30 * (mean of length-weighted and plain mean transfer risk) / 100
        (transfer carries the most weight of any single term because it is the failure the first
        physical build actually showed)
    fidelity        higher = better.
        100 * (0.55 * kept^1.5 + 0.15 * silhouette + 0.15 * (1 - cells merged) + 0.15 * (1 - features))
        kept        kept / drawn line length; weighted SILHOUETTE 4, FEATURE 3, STRUCTURE 2, DETAIL 1
                    when the pattern carries priority classes, plain length otherwise (stated in `basis`)
        silhouette  kept fraction of SILHOUETTE-class length when available, else the ratio of the
                    convex-hull area of the kept wires to that of kept + dropped geometry (a proxy)
        cells merged = small cells opened / (small cells opened + art cells left)
        features    sat(weighted count of dropped / altered items, 12): small cell 1, collapsed
                    outline 0.5, short path / wire 0.5, spur over 1 mm 0.25, gap trim 0.25, other 0.5;
                    a keep region that lost cells or outline tips adds 3 * the fraction lost
    complexity      higher = more complex.
        100 * (0.30 sat(wires, 25) + 0.25 sat(art mm, 450) + 0.20 sat(bends, 60)
               + 0.15 sat(butt joints, 40) + 0.10 sat(art cells, 25))
    assembly        higher = harder.   0.40 * complexity + 0.35 * forming + 0.25 * transfer, where
                    forming and transfer are the two 0-100 aggregates used by the manufacturing score.
        bench time  nominal minutes = time_scale * (setup + frames * minutes_per_frame
                    + wires * minutes_per_wire + bends * seconds_per_bend / 60 + kinks * seconds_per_kink / 60
                    + short legs * seconds_per_short_leg / 60 + art mm * seconds_per_mm / 60
                    + tweezers-only wires * minutes_per_tweezers_wire) + hand-set rework;
                    range = [range_low * (nominal + high-risk wires * minutes_per_hand_set_wire),
                             range_high * (nominal + wires * (1 - first_press_yield) * minutes_per_hand_set_wire)]
                    All constants live in calibration.json.  UNCALIBRATED.
    bands: manufacturing and fidelity (higher = better): A >= 85, B >= 70, C >= 55, D >= 40, E below.
           complexity and assembly (higher = worse):   A < 20, B < 35, C < 50, D < 65, E above.
    A is always the good end.

HOTSPOTS (find_hotspots)
    'run' hotspots: one per stretch where a wire stays closer than min-gap to one neighbour
    (wire or frame) or the land is below min_land.   load = sum over 0.25 mm samples of
    0.25 * (0.5 + deficit) for thin-land samples, 0.25 * 0.15 for the rest, + 2 if grooves overlap.
    'spot' hotspots: kinks (1, or 1.5 above 90 deg), short legs (0.8), junctions (0.25), tiny cells
    (1 below min-cell, 0.5 below 1.5 x), tweezers-only wires (1.5), other leaners at risk (0.8), sprung
    loops (4 * grip), crossings (4), clustered greedily within HOTSPOT_R mm of the densest point.
    severity = 100 * sat(load, 5); severe >= 65, high >= 40.  Hotspots under MIN_SEVERITY are not reported.
```
