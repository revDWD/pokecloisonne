# Assembly guide: demo

24 art wires (272 mm) and 3 frame loops. Verdict of the review: **GO WITH CARE** (transfer risk 45/100: expect to set about 11 of 24 wires by hand after the first press). Estimated bench time 65 to 125 minutes plus 45 to 60 minutes of cure; the time is an uncalibrated estimate.

Wire numbers are the IDs on `preview.png`, `difficulty.png`, `template_print.svg` and in `cut_list.txt`. Hotspot numbers (H1, H2, ...) are the rings on `heatmap.png`. Positions are card millimetres from the lower-left corner, front view; the wire-set jig is mirrored, so left and right swap when you look into it.

This is the Rev 2 inverted-transfer process. It was derived by reasoning from the first build (about half of the wire transferred); it has not been bench-tested yet. Note what happens and adjust.

## Wires to watch on this pattern

- **Lean (straight, 14):** wire0, wire4, wire5, wire6, wire8, wire9, wire10, wire11, wire13, wire14, wire16, wire17, wire18, wire20. Give each a slight bow, or expect to right it with tweezers in step 14.
- **Tweezers-only (under 5 mm, 8):** wire0, wire4, wire5, wire8, wire11, wire13, wire17, wire18. Form these last, keep them in a dish, load with tweezers.
- **May grip the groove (long or closed, sprung, 1):** wire2. These are the ones the drop-out test in step 5 is for.
- **Hard to form (4):** wire15 (short legs between bends 15, small piece 10), wire7 (small piece 12, short legs between bends 11), wire12 (short legs between bends 14, small piece 11), wire2 (kinks 9, short legs between bends 9).
- **Most likely not to transfer on the first press (11):** wire8 (leans in its groove / may stay behind), wire11 (leans in its groove / may stay behind), wire5 (leans in its groove / may stay behind), wire18 (leans in its groove / may stay behind), wire4 (leans in its groove / may stay behind), wire17 (leans in its groove / may stay behind), wire0 (leans in its groove / may stay behind), wire13 (leans in its groove / may stay behind), wire16 (leans in its groove / may stay behind), wire6 (leans in its groove / may stay behind), wire14 (leans in its groove / may stay behind).

## Preparation, once per batch of blanks

1. Size both faces of each blank with PVA thinned 1:1 with water. Wipe off the excess, dry flat for at least 1 hour, then three or four strokes of 320 grit on the face.
2. Check each blank on a flat surface with a strip of copy paper. If the paper slides under anywhere along the face, set that blank aside or use it with 2 kg.

## Forming the wire

3. Wipe the wire through a cloth wet with isopropyl alcohol. Cut to `cut_list.txt` (cut slightly long and trim to the template). Form the hardest wires first while you are fresh: wire15, wire7, wire12, wire2.
   - wire15, closed loop, 14.9 mm: 8 bends, 2 kinks, shortest leg 0.7 mm. Legs under 1.5 mm cannot be held in pliers: bend over a pin or the pin jig.
   - wire7, closed loop, 12.7 mm: 4 bends, 4 kinks, shortest leg 1.3 mm. Legs under 1.5 mm cannot be held in pliers: bend over a pin or the pin jig.
   - wire12, bent, 6.7 mm: 5 bends, 1 kinks, shortest leg 1.0 mm. Legs under 1.5 mm cannot be held in pliers: bend over a pin or the pin jig.
   - wire2, closed loop, 24.4 mm: 5 bends, 3 kinks, shortest leg 1.3 mm. Legs under 1.5 mm cannot be held in pliers: bend over a pin or the pin jig.

   Hotspot warnings for this step (forming):
   - **H1, kink cluster, top centre of the art window** at (28, 72) mm, severity 60: 3 kinks, 2 short legs, 1 tweezers-only wire, 5 junctions within 4 mm.
   - **H2, short legs, centre of the art window** at (40, 67) mm, severity 57: 5 short legs, 1 tweezers-only wire, 1 kink within 4 mm.
   - **H3, kink cluster, top left of the art window** at (20, 72) mm, severity 46: 2 kinks, 1 long sprung loop, 1 leaning straight wire within 4 mm.
   - **H4, short legs, middle right of the art window** at (49, 61) mm, severity 46: 4 short legs, 1 kink within 4 mm.
   - **H6, kink cluster, top centre of the art window** at (29, 77) mm, severity 29: 1 kink, 1 tiny cell within 4 mm.
   - and 4 more, see manufacturing_report.md.

## Loading the jig

4. Load in this order. Each piece must drop to the bottom of its groove and lift out again with tweezers with no resistance.
   - Frame loops first: frame2, the window frame (outside 47.28 x 36.28 mm; joint on the top edge, mid-span); frame1, the middle frame (outside 56.06 x 81.46 mm; joint on the bottom edge, a quarter of the way from the left).
   - Then the wires nothing else has to be in place for (through-wires, loops, free pieces):
      1. wire2, closed loop, 24.4 mm, seam, near (17, 74)  **[may GRIP, hard to form]**
      2. wire3, closed loop, 22.0 mm, seam, near (45, 72)
      3. wire15, closed loop, 14.9 mm, seam, near (51, 61)  **[hard to form]**
      4. wire7, closed loop, 12.7 mm, seam, near (28, 71)  **[hard to form]**
      5. wire19, bent, 46.6 mm, frame to frame, near (30, 53)
      6. wire6, straight, 9.4 mm, free end to free end, near (22, 70)  **[LEANS]**
      7. wire12, bent, 6.7 mm, free end to free end, near (38, 67)  **[hard to form]**
      8. wire0, straight, 4.8 mm, frame to free end, near (48, 79)  **[LEANS, TWEEZERS]**
      9. wire5, straight, 3.6 mm, free end to free end, near (39, 75)  **[LEANS, TWEEZERS]**
     10. wire11, straight, 3.5 mm, free end to free end, near (43, 66)  **[LEANS, TWEEZERS]**
     11. wire8, straight, 3.5 mm, free end to free end, near (51, 70)  **[LEANS, TWEEZERS]**
   - Then the stems that butt against wires already placed (level 1):
     12. wire9, straight, 14.1 mm, wire19 to wire7, near (26, 63)  **[LEANS]**
     13. wire10, straight, 14.1 mm, wire7 to wire19, near (31, 63)  **[LEANS]**
     14. wire1, bent, 13.7 mm, wire7 to wire7, near (28, 74)
     15. wire20, straight, 12.7 mm, frame to wire19, near (15, 54)  **[LEANS]**
     16. wire22, bent, 10.1 mm, frame to wire19, near (12, 50)
     17. wire21, bent, 9.6 mm, wire19 to frame, near (40, 49)
     18. wire14, straight, 9.4 mm, wire19 to free end, near (35, 60)  **[LEANS]**
   - Then the stems that butt against wires already placed (level 2):
     19. wire23, bent, 16.1 mm, wire21 to frame, near (48, 49)
     20. wire16, straight, 5.1 mm, wire9 to wire10, near (28, 61)  **[LEANS]**
     21. wire13, straight, 4.0 mm, wire9 to wire10, near (28, 66)  **[LEANS, TWEEZERS]**
     22. wire18, straight, 3.9 mm, wire14 to free end, near (37, 61)  **[LEANS, TWEEZERS]**
     23. wire17, straight, 3.7 mm, wire10 to wire14, near (33, 61)  **[LEANS, TWEEZERS]**
     24. wire4, straight, 3.2 mm, wire1 to wire1, near (28, 75)  **[LEANS, TWEEZERS]**
   - **Last, the outer loop:** frame0, the outer frame (outside 63.50 x 88.90 mm; joint on the bottom edge, three quarters of the way from the left). Its outside is the blank outline (63.50 x 88.90 mm = 2.500 x 3.500 in): the outer face of the wire is flush with the blank edge. Its groove is at the very edge of the pocket floor, so seat it after everything else and check that it lies down all the way round, the joint closed. Before gluing, lay the loop on the blank you are about to use: on the two free edges (front-view right and top) it must not hang over the wood. If it does, that blank is undersized for the loop: use another blank or leave the loop out of the press and set it by hand afterwards.

   Hotspot warnings for this step (loading; where two grooves are close, seat one wire fully before the next):
   - **H5, tweezers-only wire, centre of the art window** at (34, 61) mm, severity 43: 2 tweezers-only wires, 1 leaning straight wire within 4 mm.
   - **H9, tweezers-only wire, centre of the art window** at (28, 66) mm, severity 23: 1 tweezers-only wire within 4 mm.
   - **H10, tweezers-only wire, top centre of the art window** at (39, 75) mm, severity 23: 1 tweezers-only wire within 4 mm.
   - **H11, tweezers-only wire, top right of the art window** at (48, 79) mm, severity 23: 1 tweezers-only wire within 4 mm.
   - **H12, tweezers-only wire, top right of the art window** at (51, 70) mm, severity 23: 1 tweezers-only wire within 4 mm.
5. Drop-out test: hold a sheet of card over the loaded jig, turn it over, tap twice, turn it back. Every wire that did not fall onto the card is gripped by its groove. Re-form it until it drops, then reload. Check first: wire2.

## Glue, press, turn over

6. Lay out: blank, glue, notched spreader, press block with its 2 mm foam face, two rubber bands, a 0.5 kg weight.
7. Start a timer. Put 0.9 to 1.2 g of tacky PVA on the blank face (a 3 mm bead about 130 mm long, for a 63.5 x 88.9 mm blank) and draw it out diagonally with the notched spreader to an even ridged film, right to the edges: the outer wire sits on the edge and needs glue under it. Wipe any glue off the four edge faces of the blank with a fingertip before it goes into the jig (glue there sticks the blank to the pads and changes where it registers). Target 30 seconds.
8. Stand the blank against the two long-edge pads, slide to the short-edge pad, hinge it down onto the wire. **Contact by 90 seconds.**
9. Put the press block on the back of the blank, foam down. Press with about 1 kg of hand force for 5 seconds.
10. Slip the two rubber bands round block and jig at the band notches. Keeping thumbs in the thumb gaps so the blank stays on its pads, **turn the whole stack over** onto the press block, within 20 seconds of contact.
11. Tap the back of the jig 10 to 20 times with a screwdriver handle, moving over the whole area. Tap longest over H1 (28, 72), H3 (20, 72), H5 (34, 61), H6 (29, 77), H7 (13, 71), where short, leaning or sprung pieces have to drop onto the glue.
12. Put the 0.5 kg weight on the back of the jig. Leave 45 to 60 minutes.

## Lifting the jig

13. Remove weight and bands. Hold the blank down through the two finger notches and lift the jig straight up.
14. While the glue is green: right any leaning wire with tweezers (wire0, wire4, wire5, wire6, wire8, wire9, wire10, wire11, wire13, wire14, wire16, wire17, wire18, wire20). Any wire still in the jig: put a dot of glue on the blank at its place and set it by hand using its neighbours as guides, or put the jig back on for 30 minutes. Expect between 11 and 12 of the 24 wires to need this; look first at wire8, wire11, wire5, wire18, wire4, wire17, wire0, wire13, wire16, wire6, wire14.

   Hotspot warnings for this step (checking after the lift):
   - **H5, tweezers-only wire, centre of the art window** at (34, 61) mm, severity 43: 2 tweezers-only wires, 1 leaning straight wire within 4 mm.
   - **H9, tweezers-only wire, centre of the art window** at (28, 66) mm, severity 23: 1 tweezers-only wire within 4 mm.
   - **H10, tweezers-only wire, top centre of the art window** at (39, 75) mm, severity 23: 1 tweezers-only wire within 4 mm.
   - **H11, tweezers-only wire, top right of the art window** at (48, 79) mm, severity 23: 1 tweezers-only wire within 4 mm.
   - **H12, tweezers-only wire, top right of the art window** at (51, 70) mm, severity 23: 1 tweezers-only wire within 4 mm.
15. Leave face-up overnight before filling.

Filling note: 1 cell(s) are under 4.5 mm2 and will be fiddly to fill: 4.4 mm2 at (28, 76).

## After the build

Write down which wires stayed in the jig, whether their top edges had glue on them, and how long the build took. Those three facts are what the transfer-risk estimate and the bench-time constants (`cloisonne/calibration.json`) need; `python tools/cmp.py review PATTERN_DIR --timed-minutes N` turns the time into a calibration.
