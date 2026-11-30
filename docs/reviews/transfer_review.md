# Transfer mechanics review: why half the wire stays in the jig, and how to get above 90 %

Date: 2026-11-29. Author: Transfer Mechanics agent. Scope: the glue/flip step of the wire-set jig only.

**Status of every statement here.** Nothing in this document was measured by me. Tags used throughout:

- **[S]** sourced: read on a cited web page during this review (links in section 8).
- **[P]** project fact: from REV2_BRIEF.md, README.md, config.scad, research.md or qa/review.md.
- **[C]** calculated by me from stated geometry and handbook material constants. The arithmetic is shown; the inputs are assumptions.
- **[J]** engineering judgment, no source, not tested.
- **[U]** unknown; needs a measurement or an answer from the user.

The yield figures I give for any process are expectations from reasoning, not results.

---

## 0. Short version

1. The most likely dominant cause is geometric, not chemical: a rigid blank laid on rigid wire sitting on a rigid
   groove floor touches only the highest wires. Every other wire has an air gap, and it transfers only if the wet
   glue film is thicker than its gap. My estimate of the gaps (0.05 to 0.3 mm) and of a brushed "thin" PVA film on
   raw wood (0.03 to 0.10 mm, shrinking as the wood drinks it) overlap, and that overlap predicts a yield near one
   half [C/J]. The weight cannot close the gaps: a wire on edge is stiff vertically (about 1 N to flatten 0.1 mm of
   waviness over a 20 mm span, against 4.9 N total from a 0.5 kg weight) [C].
2. Second: glue state. A thin film on unsealed wood can skin in a minute or two [J], and wet PVA holds a wire with
   roughly 0.1 mN per mm [C], which is ten times the wire's weight but far less than the friction of a slightly
   sprung wire (tens of mN per wire) [C]. "Moved easily by hand" does not rule spring grip out, because a finger
   cannot feel 20 mN.
3. Recommended primary process: keep the validated jig and registration, but (a) size the blank, (b) meter a thicker
   film (about 0.15 to 0.20 mm wet), (c) relieve the jig floor so only wire can touch glue, (d) **turn the closed
   sandwich over before the glue sets and tap it**, so each loose wire drops onto the glue under its own weight
   and the glue cures with the blank face-up and the jig holding every wire upright, (e) take the jig off after
   45 to 60 minutes. Step (d) replaces "one rigid plane must touch 1150 mm of wire" with "each wire seats itself".
4. Fallback: low-tack tape on a foam-faced rigid carrier lifts the wire out of a non-mirrored jig (repeatable until
   everything is on the tape, before any glue is committed) and sets it on the glued blank in a tall-fence tray.
5. Two things to look at on the failed card today, before printing anything (section 1.1). They split the fault
   tree in half at no cost.

---

## 1. What the observations do and do not tell us

Observations [P]: about 50 % of wire transferred on the first press; the wire left behind could be moved by hand
easily; positions of what did transfer were accurate; registration is consistent across blanks.

Not reported [U], and each one matters:

- Which wires stayed: frames or art, edge or centre of the card, straight or bent, long or short.
- Glue brand and type, how much, how it was spread, time from first glue to contact, time under weight before lifting.
- Whether the wires that stayed had glue on their top edges.
- Blank material (solid basswood, plywood, MDF) and whether the face was raw.
- Jig material actually printed (PETG or PLA).

### 1.1 Two free diagnostics on the failed card

| Look at | If you see | It means |
|---|---|---|
| Top edge of each wire that stayed in the jig | Clean, no glue | That wire never touched wet glue: gap, thin film, or skinned film (causes A, B, C below) |
| | Glue on it | It touched, and the wet glue let go at the lift: too little green strength for the grip of the groove (causes D, E) |
| The blank, where a missing wire should be | No track in the glue | No contact |
| | A track or groove in the glue film | Contact, then pulled off |
| Map of what stayed | Clustered (one end, the border, the centre) | Long-wavelength flatness: blank bow or cup, weight placement (cause B) |
| | Scattered through the art, neighbours differ | Wire-to-wire height or seating (cause A), or wire-by-wire spring (cause E) |
| | Mostly straight pieces | Lean (cause F) |
| | Mostly the hand-bent curves and kinks | Seating and spring at bends (causes A, E) |

---

## 2. First-principles numbers

Wire: aluminium, 0.28 x 1.0 mm section [P]. E = 69 GPa, density 2.7 g/cm3 (handbook values, alloy unknown).

| Quantity | Value | How |
|---|---|---|
| Bond width per wire | 0.28 mm; 0.28 mm2 per mm of wire | geometry |
| Total wire | about 1150 mm (700 frames + 450 art) [P] | brief |
| Total bond area | 322 mm2 = 5.8 % of the 5544 mm2 face | 1150 x 0.28 |
| Wire weight | 0.76 mg/mm = 0.0074 mN/mm | 0.28 mm2 x 2.7 |
| Pressure of a wire resting under its own weight | 26 Pa | 0.0074 mN / 0.28 mm2 |
| Load from 0.5 kg, if shared by all wire | 4.3 mN/mm, 15 kPa | 4.9 N / 1150 mm |
| Stiffness against sideways bending (weak axis) | EI = 126 N mm2 | I = 1.0 x 0.28^3 / 12 |
| Stiffness against vertical bending (strong axis) | EI = 1610 N mm2 | I = 0.28 x 1.0^3 / 12 |
| Force to press 0.1 mm of vertical waviness flat, 20 mm span | 0.97 N | 48 EI d / L^3 |
| Same, 40 mm span | 0.12 N | |
| Side force from a wire sprung 0.2 mm into its groove, 10 mm free length | 76 mN | 3 EI d / L^3 |
| Friction from that, at mu 0.3 [J] | about 20 mN | |
| Capillary hold of wet glue on one wire | about 0.08 mN/mm | 2 x surface tension 0.04 N/m [J] |
| Hold of gelled ("green") PVA at 0.1 to 1 MPa [J] | 28 to 280 mN/mm | x 0.28 mm2/mm |
| Extra height of a leaning wire (top corner rises) | up to +0.038 mm at 15.6 degrees | h cos a + t sin a |
| Stencil-style area ratio, bond area / groove wall area | 0.28 / (2 x 0.75) = 0.19 | see section 4.2 |

Three consequences [C]:

1. **Wet glue cannot pull anything.** It can carry a free wire (0.08 against 0.0074 mN/mm) but any friction beats
   it. Gelled glue beats friction by one to two orders of magnitude. So for a wire that touched glue, the outcome
   is decided by whether the glue had gelled at the lift, and for a perfectly free wire even wet glue is enough.
2. **Weight does not make contact.** 4.9 N is used up flattening the vertical waviness of five 20 mm wires by
   0.1 mm each. The stack is rigid; the blank finds three high spots and sits on them.
3. **Gravity alone presses a wire with 26 Pa.** That wets a fresh liquid film (wetting is capillary, it needs touch,
   not pressure) and does nothing against a skinned film.

### 2.1 Height and gap budget

All [J] unless marked. The user can replace most rows with a measurement in ten minutes (calipers on the wire,
a steel rule and a strip of copy paper, about 0.1 mm, under the blank on a flat surface).

| Source | Estimated size | Wavelength | Note |
|---|---|---|---|
| Wire height tolerance (slitting) | +/-0.02 to 0.05 mm | per spool | [U] measure at ten places |
| Burr at cut ends | +0.05 to 0.15 mm | local | flush cutters leave a pinch |
| Wire leaning | +0.00 to 0.04 mm | per wire | [C]; a leaner is slightly higher and touches on a corner |
| Wire not planar (twist from hand bending) | 0.05 to 0.2 mm over 20 mm | per wire | weight cannot flatten it, section 2 |
| Wire not seated: bend radius fouling the sharp inner corner of the groove, a stem riding on a through wire, a loop a few tenths too big | 0.1 to 0.5 mm | per wire | section 4.2; biggest single suspect for hand-bent art |
| Groove depth, layer rounding and Z accuracy | +/-0.05 mm; Prusa quotes +/-0.1 Z [P, research.md] | whole part | mostly a constant offset, harmless |
| Groove floor roughness | +/-0.03 to 0.05 mm | local | |
| Strings or blobs in a groove | 0.1 to 0.3 mm | local | README already says to clear with a pin |
| Jig base warp | 0.1 to 0.2 mm over 100 mm | long | partly pressed flat by the weight |
| Blank bow or cup as bought | 0.1 to 0.5 mm over 88 mm | long | [U] |
| Blank cupping from wetting one face with water-based glue | 0.1 to 0.5 mm within minutes | long | wet face swells and goes convex, so the border lifts away from the frame wires |

Weight needed to flatten a 3 mm blank bowed 0.2 mm [C, E values are typical basswood figures]: across the grain
(E about 0.5 GPa, 63 mm span) about 4 N; along the grain (E about 10 GPa, 88 mm span) about 20 N. A 0.5 kg tin
(4.9 N) set in the middle just flattens a cross-grain cup with nothing left over, and does not flatten a
lengthwise bow.

Glue film: "thin enough not to run", brushed, is probably 0.03 to 0.10 mm wet [J]. For comparison Titebond's own
minimum spread for a closed wood joint is about 6 mil, 0.15 mm [S1]. On raw wood part of that film is absorbed in
the first minute.

Typical short-wavelength gap about 0.1 mm with outliers to 0.3 mm or more; long-wavelength 0.1 to 0.4 mm; free
liquid glue 0.03 to 0.10 mm. A film about as thick as the median gap gives about half the wire in contact. The
observed 50 % is what this budget predicts. It is not proof, since other causes could produce the same number.

---

## 3. Ranked fault tree

Ranking is my probability that the cause is a major contributor to this 50 % result, given only the evidence in
section 1. "Test" names the step in section 6 that confirms or kills it.

| Rank | Cause | For | Against | Test |
|---|---|---|---|---|
| A | **Wire-top height variation larger than the wet film** (rigid three-point contact) | Budget in 2.1 predicts about half. Positions accurate and wire loose in the groove are both expected. Weight cannot help [C] | None in the observations. Would be killed by glue on the tops of the wires that stayed | Stage 0 witness print; factors A and C |
| B | **Blank flatness and weight distribution**: bow as bought, cupping from one wet face, 0.5 kg in the middle | 4.9 N is marginal to short of the flattening force [C]. Raw wood plus water-based glue cups | Registration "excellent across several blanks" says edges are fine, says nothing about the face. If the map of stayed wires is scattered rather than clustered, this is minor | Stage 0 with two weights; map |
| C | **Glue skinned or soaked in before contact** (thin film, raw wood, 55 cm2 to spread, then seat and hinge) | Titebond open assembly time is only 4 to 6 minutes at a 6 mil film at 21 C, 50 % RH [S1]; a film a third as thick on thirsty wood has proportionally less [J]. README step 4 even invites waiting for tack | Timing unknown [U]. If the user was quick and the glue was a thick tacky type, less likely | factors A, B; record seconds to contact |
| D | **Too little green strength at the lift** | Wet PVA holds 0.08 mN/mm [C]. README says 20 to 30 minutes; whether that was followed is [U]. The aluminium side is non-porous, so the bead under a wire loses water only into the wood and at its edges; the maker of Tacky Glue says non-porous surfaces "like glass or hard plastic" need a different formula [S3] | If the wires that stayed have clean tops this is not the cause for those wires | factor D; glue-on-top check |
| E | **Spring grip of the wire in the groove** | Tens of mN from a few tenths of misfit [C]; hand-bent art and mandrel loops that spring open both do it. Acts only together with C or D | "Moved by hand easily" [P] shows nothing is jammed, but cannot exclude 20 mN | drop-out test in section 6.1 |
| F | **Leaning wires, corner contact only** | QA table: up to 19.5 degrees at nominal 0.53 x 0.75, 9.4 degrees if the groove prints 0.13 narrow [P]. Load increases lean [P] | A leaner is 0.00 to 0.04 mm higher, so it touches glue first. Corner contact in liquid glue still makes a fillet. Predicts straight wires failing specifically [U] | map by wire type |
| G | **Glue wicked into the groove and bonded wire to jig** | Area ratio 0.19 means that if glue gets in, the groove wins (section 4.2) | Wires were loose; film was thin; PVA bonds PETG poorly [P] | inspect grooves |
| H | **Lift direction, peel** | Lifting one side first tilts the blank | Wire clears the groove after 0.75 mm of lift; over a 63 mm card that is under 1 degree of tilt, far below the 9 to 19 degree jam angle [C] | none needed |
| I | **End-grain soak** | Only if the blank is MDF or the face is end grain | A card face is face grain. General absorption is already in C | factor B |

A and C produce the same symptom (clean wire tops) and the same remedies help both, which is why the primary
process attacks them together. D and E also pair up: one is the pull available, the other is the pull needed.

---

## 4. Levers: recommendation, numbers, trade-off

### 4.1 Groove depth and wire proud

Options are layer multiples at 0.15 mm: depth 0.75 / proud 0.25 (now), 0.60 / 0.40, 0.90 / 0.10.

- **Keep 0.75 / 0.25.** Depth is the only thing holding straight wire upright; 0.60 raises the lean limit from 19.5
  to 24.7 degrees at 0.53 width [P, QA table].
- The reason to want more proud is room for a thicker glue film without the blank's glue touching the jig. Get
  that room with **floor relief** instead: lower the pocket floor by 0.60 mm (4 layers) everywhere except a
  1.2 mm wide curb each side of every groove. Groove depth, lean control and wire proud (measured from the curb
  top) are unchanged; glue on the face is now 0.85 mm from the floor and 0.25 mm from the narrow curb tops.
- Trade-off: slightly longer print; curb tops are still only 0.25 mm below the face, so a film over about
  0.2 mm can touch them (small area, PETG, releases).

### 4.2 Groove wall draft, top chamfer, corner relief

- Draft and chamfer are release aids for material that adheres to the walls. In solder-paste stencils the rule is
  bond area over wall area of at least 0.66 for the deposit to leave the aperture, helped by a few degrees of
  taper and polished or coated walls [S5]. Here the same ratio is 0.19. No draft angle gets that to 0.66, so the
  only workable rule is that **glue must never reach the groove walls**, after which the ratio does not matter.
- A top chamfer under one layer becomes a full layer of wider groove and costs lean control; that is why
  `glue_relief` was set to 0 [P]. **Leave it at 0.**
- What does need relief is the **inside of sharp bends**. The groove is a stroked polyline: its outer corner is
  rounded but its inner corner is sharp, 0.375 mm (0.265 x 1.414) from the centre-line vertex. A wire bent with
  centre-line radius r cuts inside the vertex by 0.414 r, and its inner face is another 0.14 mm in. It fouls the
  inner corner when 0.414 r + 0.14 > 0.375, that is **r > 0.57 mm at a 90 degree bend** [C]. Mandrel corners
  (block radius 0.2 mm [P], so r about 0.34) clear. Hand-made kinks, typically 0.5 to 1 mm radius [J], do not:
  the wire rides up the corner or is sprung in. The user's pattern has 67 kinks [P].
  Recommendation: add a circular relief, diameter `slot_w + 0.5` (1.03 mm at defaults), at every polyline vertex
  whose direction change exceeds 30 degrees. Trade-off: no sideways guidance within 0.5 mm of the vertex, which
  a bend does not need.

### 4.3 Glue type

| Type | Use | Why |
|---|---|---|
| Thick "tacky" PVA craft glue | **Primary** | Thick formula with high initial grab [S3]; holds a 0.15 to 0.20 mm film without running; water-based so it will not bond PETG well [P] |
| Ordinary white or yellow PVA | Acceptable on a sized blank | Thinner (Titebond Original 3200 cps, 46 % solids [S1]); levels to a thinner film; shorter open time on raw wood |
| Contact-type (B-7000, shoe glue, "wire glue") | Not in the flip jig | Contact adhesives want both surfaces coated, a wait to touch-dry of about 2 minutes, then firm even pressure [S4]. Firm even pressure on every wire is exactly what this stack cannot deliver. Release from PETG is unverified [P] |
| Cyanoacrylate | Never in the jig [P] | Wicks, bonds PETG at about 13 MPa [P] |
| Pressure-sensitive film on the blank | Not recommended | Instant tack, but needs pressure like a contact glue, and leaves the cell floors sticky for the fill |

Published timings to anchor on: PVA open time typically 10 to 20 minutes, clamp 30 to 90 minutes, 24 h cure,
keep above 10 C [S2]; Titebond Original open assembly 4 to 6 minutes, total assembly 10 to 15 minutes at 21 C and
50 % RH with a 6 mil film [S1]; white craft glue "at least overnight" to set fully [S3]; cloisonné tutorials quote
4 to 6 h for PVA on wire [P]. All are for porous-to-porous joints under clamp pressure. None is for a 0.28 mm
metal edge on wood, so the lift time must come from the coupon [U].

### 4.4 Amount, and where it goes

- **On the blank only.** 0.15 to 0.20 mm wet film. On a 63 x 88 face that is 0.83 to 1.1 cm3, about **0.9 to
  1.2 g** [C, density 1.1 assumed]. The old "thin film" was probably 0.2 to 0.5 g. Without scales: a 3 mm
  diameter bead 120 to 155 mm long (7.1 mm3 per mm of bead).
- Spread with a notched spreader, not a brush, so the amount is the same every time: V notches 0.5 mm deep,
  1.0 mm wide, at 1.5 mm pitch leave a mean film of 0.17 mm [C]. Draw it diagonally. The ridges are also taller
  than the mean film, which helps low wires reach glue before the ridges level.
- Dried, a 0.2 mm film at 46 % solids [S1] leaves about 0.09 mm on the cell floors. That is 9 % of the wire
  height; acceptable for a sand or resin fill [J], and it seals the wood for the fill.
- **Not on the wire tops while the wire is in the jig** (see concept (c), section 5).
- Trade-off of a thicker film: more squeeze-out fillet at each wire (useful, it is what holds the wire upright),
  more water into the blank (cupping, so size both faces), longer to gel, and it needs the floor relief of 4.1.

### 4.5 Open time: join wet

README step 4 says to let the glue go tacky if the label says so [P]; general craft advice is also to wait about
5 minutes so parts do not slip [S3]. That advice is for two broad surfaces pressed hard. A wire edge resting with
26 Pa cannot break a skin. **Target under 90 seconds from first glue on the blank to the blank on the wire; hard
limit 2 minutes** [J]. Lay everything out first.

### 4.6 Clamp time and weight

- Weight: **1 kg, applied through the press block with 2 mm of craft foam on its face**, so the load reaches the
  border as well as the centre. This is for the long-wavelength gaps only. Going to 2 kg flattens a lengthwise bow
  of 0.2 mm [C] and is safe for the wire (17 mN/mm, 0.06 MPa); the cost is that it drives straight leaners to
  their full lean [P]. Start at 1 kg.
- Time before separating: **45 to 60 minutes on a sized blank** [J], to be confirmed by factor D on the coupon.
  The bead is enclosed and the metal side is impermeable, so do not expect label times.
- Full cure before filling: overnight [S3].

### 4.7 Sealing the blank

- One **size coat**: PVA thinned 1:1 with water, brushed on **both faces**, wiped, dried flat (an hour or more),
  then a few strokes of 320 grit on the face.
- Why: the working film stays liquid and at its metered thickness; both faces see the same moisture so the
  blank does not cup.
- Trade-off: the wood is the only water sink under the wire, so anything that seals it also slows the gel. A size
  coat reduces suction without closing the surface. A film-forming varnish, shellac or acrylic sealer would give
  a long open time and a very long wait; do not use one for this step [J]. This is DOE factor B because the sign
  of the net effect is not certain.

### 4.8 Release aids in the groove

- Default: **none**, plus PETG [P]. The left-behind wire was already loose.
- If glue ever sticks blank to jig: hard paste wax on the floor and curb tops, applied to the **empty** jig,
  left to dry, buffed. Never spray PTFE dry lube: it transfers to wire tops and nothing sticks to them
  afterwards. Tape in a 0.53 mm groove is not practical.
- Wipe the wire through a cloth wet with isopropyl alcohol before forming. Slitting oil or finger grease on a
  0.28 mm edge is a cheap thing to rule out [J].

### 4.9 Sequencing: frames in a separate press?

- Frames are 61 % of the wire and are the plane the blank rests on. If frame loops ride high (a loop a few
  tenths too big springs against the outer groove wall and does not seat), every art wire inside them hangs in
  the air. That is a credible mechanism [J], and the witness print will show it as "frames print, art does not".
- A two-press process (frames, cure, then art) is possible: the second jig needs **clearance grooves** for the
  frames already on the blank (1.5 mm wide, 0.90 mm deep) because a glued frame will not re-enter a 0.53 mm
  groove reliably. `include_frames = false` with support nubs already exists [P], but the nubs are 0.25 mm high
  and a glued frame is 1.0 mm, so that mode cannot be used as it stands.
- Cost: doubles the cycle, and the second glue coat has to be brushed inside existing frames.
- Recommendation: **not by default.** The inversion in the primary process removes the interaction (art wires no
  longer need the frames to be at their height). Keep the two-press option as a CAD flag for patterns where the
  witness print shows frames holding the blank off.

### 4.10 Compliance: where can it physically go?

| Location | Works on | Verdict |
|---|---|---|
| The glue film (thicker, ridged) | every wire, up to the film thickness | Yes. Lever 4.4 |
| Each wire floats (sandwich inverted, wire drops on the glue) | every free wire, any gap up to about 0.5 mm | **Yes. The core of the primary process** |
| Foam between weight and blank | long-wavelength bow and cup only | Yes, cheap. Lever 4.6 |
| Thin jig on a foam mat | long-wavelength only; the 5 mm walls and hinge fence stiffen the jig | Little gain |
| Soft groove floor (TPU, silicone bead) | nothing at these loads: 17 mN/mm on 0.28 mm is 0.06 MPa, which strains a 30 MPa TPU by 0.2 % [C] | No |
| Foam behind a sticky tape (carrier) | every wire | Yes. The fallback |

---

## 5. Alternative fixture concepts

Printer assumed: Prusa, 0.4 mm nozzle, extrusion width 0.45 mm, XY accuracy about +/-0.2 mm, measured averages
of 0.13 mm on 30 mm and 0.28 mm on 60 mm features [P, research.md].

### (a) Ejector / stripper: through-cut groove plate over a plate of ribs

- A rib that rises through a groove printed at 0.40 to 0.53 mm must be under about 0.3 mm thick. The thinnest
  wall a 0.4 nozzle prints is one 0.45 mm extrusion [P]. **Not printable at 0.4 mm.** At 0.25 mm it is a single
  wall 1 mm or more tall along 1150 mm of pattern, which is fragile.
- Two separately printed plates would have to agree to about 0.05 mm over 88 mm. Measured accuracy is five times
  worse [P].
- Grooves cut through the plate turn every closed loop (three frames, every closed art cell) into a loose island.
  Tabs to hold the islands must sit under the wire, which lifts it.
- The useful idea inside it, pressing every wire against the blank individually, is obtained for nothing by
  inverting the sandwich.
- Verdict: not feasible for this user. Industrial strippers are precision-ground steel for a reason.

### (b) Tape carrier from a non-mirrored jig

- Mechanism: pressure-sensitive adhesive grabs on contact, so there is no open time and no gel time at pick-up.
  Estimated tack 0.05 to 0.3 MPa gives 14 to 84 mN per mm of wire [J], above groove friction. A foam layer behind
  the tape supplies per-wire compliance. **Pick-up can be inspected and repeated before any glue exists**, which
  no other concept offers.
- Hand of the pattern: the tape holds the top edges, the carrier is lifted and set down without turning over, so
  the jig carries the front-view pattern. No flip anywhere.
- How it differs from vinyl work: application tape relies on the film's own adhesive gripping the substrate
  harder than the tape grips the film, and fails when the substrate offers too little contact area [S6]. Wet glue
  has no grip at all, so the tape **must stay on until the glue has cured**. That is also what holds the wire
  upright.
- Risks. (1) Two registrations instead of one (carrier to jig, carrier to blank), each on the same three pads
  with the same carrier edges, so carrier size error cancels; expect about +0.05 to 0.1 mm [J]. (2) Outside the
  groove nothing stops a straight wire leaning while it is pressed onto slippery glue. (3) Peeling the tape
  afterwards pulls on the top of a 1 mm lever: a peel force of 0.08 N per mm of wire puts about 1.3 MPa on a
  0.6 mm glue line, which is in the range of PVA on aluminium [C/J]. Use low-tack tape, peel back flat on itself,
  slowly, diagonally to the long wires. (4) Glue under a closed carrier dries slowly: leave overnight.
- Verdict: feasible, moderate effort. Best candidate for a fallback.

### (c) Glue on the wire tops, dry blank

- A rigid stamp plate carrying a glue film has the same three-point problem: only high wires get glue.
- A soft roller reaches every wire but with 0.25 mm proud it also touches the floor (the lower half of the card is
  an open field about 53 x 39 mm).
- Either way glue is placed 0.25 mm above a groove with 0.12 mm side clearance. Capillary action takes it down the
  wall, and with an area ratio of 0.19 the groove keeps the wire. This converts a low-yield process into one that
  can glue wire into the jig.
- Verdict: not recommended with the wire in the jig. A variant that is sound: glue on the tops of wire **held on
  the tape carrier**, away from any groove. It is not needed if the blank is glued.

### (d) Flexible TPU jig peeled off the blank

- Peeling the jig releases wall friction progressively, which addresses cause E only.
- TPU is not compliant at these loads (section 4.10), so it does nothing for contact, the top cause.
- TPU strings and prints 0.5 mm slots poorly; a flexible jig also gives up the in-plane stiffness that produced
  the accurate positions the user reported.
- Verdict: low gain, high accuracy risk. No.

### (e) Vacuum, magnets, and the realistic member of that family

- Magnets: aluminium is non-magnetic. Magnets are only useful as clamps to hold the sandwich shut during the
  turn-over; rubber bands do the same job.
- Vacuum: the pattern would need air passages under 0.5 mm grooves, which is not printable, and suction would act
  in the wrong direction anyway (holding wire in the jig). Vacuum-bagging the stack applies more uniform pressure
  to a blank that is still rigid; no gain over foam and a weight.
- **Gravity** is the body force that does act on every wire individually. Turn the closed sandwich over: each
  wire that is free in its groove drops through its gap onto the liquid glue. Travel is at most the gap, so at
  least 0.5 mm of the 0.75 mm groove still guides it and accuracy is unchanged. The jig then sits on top as a
  curing fixture. Limits: a sprung wire will not drop (a wire's weight is 0.0074 mN/mm; a bowed 83 mm frame side
  needs about 1 mN to slide [C]), so tap or vibrate, and fix seating at loading time. The film must still be
  liquid when it is turned.

### Ranking

| Rank | Concept | Expected first-pass yield [J] | Added cost and complexity | Risk to position accuracy |
|---|---|---|---|---|
| 1 | Existing flip jig + floor relief + metered film + **invert, tap, cure face-up** | 85 to 95 % if contact is the dominant cause; unproven | One reprint of the jig, one printed block, one spreader, a turn-over step | Lowest. Wire stays in the validated grooves until the glue has gelled |
| 2 | (b) Tape carrier with foam | Pick-up near 100 % after retries; final 90 %+ | New jig hand, tall-fence tray, carrier, foam, tape; overnight on the carrier | Medium: second registration, leaning during placement, peel |
| 3 | (c) Glue on wire tops | 60 to 90 %, with a real chance of wire glued into grooves | Low | Low for position; high for fouling the jig |
| 4 | (a) Ejector plates | High on paper | Not printable at 0.4 mm; high | Medium (islands, plate alignment) |
| 5 | (d) TPU jig | Little change | Medium | High |
| 6 | (e) Vacuum, magnets | None | High | n/a |

---

## 6. One-evening experiment

### 6.1 Stage 0: no glue, 20 minutes, on the real jig

1. **Drop-out test.** Load the jig as for a card. Hold a sheet of card over it, turn it over, tap twice, turn it
   back. Every wire that did not fall onto the card is gripped by its groove (cause E): re-form it until it does.
   Record how many pieces out of the total stayed in. Also the acceptance test for the primary process.
2. **Witness print.** Reload. Rub a soft pencil (4B or softer) along all wire tops, or lay a sheet of carbon paper
   face-up on the wires. Hinge a scrap blank down dry, put the usual 0.5 kg tin on it for 10 seconds, lift. The
   blank now shows a line wherever a wire touched. Trace the missing lines onto the preview print.
3. Repeat with a fresh face using 2 kg on a foam pad.

Reading it:

| Result | Conclusion |
|---|---|
| Under about 80 % of lines print at 0.5 kg, nearly all at 2 kg with foam | Blank flatness and weight (cause B) dominate. More weight and foam may be most of the fix |
| Lines missing at both weights, scattered | Wire height and seating (cause A). Weight will not fix it; film thickness and inversion will |
| Frames print, art does not (or the reverse) | Frame and art sit at different heights: inversion, or the two-press option of 4.9 |
| Everything prints, yet the glued card gave 50 % | Contact is not the problem. It is glue state (C, D): go straight to factors B and D |

The print shows contact under a dry load, slightly more optimistic than glue would be because carbon paper has a
little give.

### 6.2 Stage 1: eight glued presses on a coupon

**Coupon geometry (`transfer_coupon.scad`, new).** Print two, PETG, same settings as the jig, about an hour each.

- Plate 69 x 94 x 2.4 mm (`base_t`), no pocket walls.
- L datum fence on two sides, same pads and relief as the jig, height `wire_proud + blank_t - proud_grip` =
  2.25 mm so the blank stands 1.0 mm proud and the stack can rest on the blank when turned over.
- A whole scrap blank lies on it. Only one end is glued per press, so one blank face gives two presses.
- **Field A**, under one end of the blank (card y = 6 to 40): flat floor, grooves 0.53 x 0.75 from the shared
  `groove_cut` module.
- **Field B**, under the other end (y = 48 to 82): identical grooves, floor relieved 0.60 mm outside 1.2 mm curbs.
- Each field, 9 pieces, about 235 mm of wire:
  - one closed rectangle 30 x 20 mm, sharp corners (100 mm), formed on a mini mandrel printed beside the coupon
    (block 29.72 x 19.72 x 3 mm on a 1.6 mm flange);
  - two straight 15 mm, at right angles to each other;
  - two straight 5 mm;
  - two L pieces, 8 + 8 mm, hand bent; one groove with a plain vertex, one with a 1.03 mm vertex relief;
  - two S curves about 25 mm long, arcs of 6 mm radius, hand bent to the groove.
- Wire in the unglued field stays in place as the support plane and is not scored.
- Minimum land between any two grooves 1.1 mm.

**Factors and levels.** Fixed for all runs: one glue (the tacky PVA intended for production), 1 kg through the
foam-faced press block, room above 18 C, wire wiped with alcohol, contact within 90 seconds, field A.

| | Factor | Low (-) | High (+) |
|---|---|---|---|
| A | Wet film | thin, brushed out: about 0.05 mm, 0.15 g on the half blank | metered: about 0.18 mm, 0.5 g on the half blank, notched spreader |
| B | Blank face | raw | size coat both faces, dried |
| C | Orientation while curing | as now: jig below, blank on top | turned over within 20 s of closing, tapped 10 times, jig on top |
| D | Time before separating | 10 min | 30 min |

Half-fraction, D = ABC, resolution IV: main effects are clear of two-factor interactions.

| Run | A film | B sized | C inverted | D time |
|---|---|---|---|---|
| 1 | - | - | - | - |
| 2 | + | - | - | + |
| 3 | - | + | - | + |
| 4 | + | + | - | - |
| 5 | - | - | + | + |
| 6 | + | - | + | - |
| 7 | - | + | + | - |
| 8 | + | + | + | + |

Run them in random order. With two coupons, pair runs that share a time (1, 4, 6, 7 at 10 minutes; 2, 3, 5, 8 at
30 minutes): four rounds, about 2.5 hours including loading. Wire that stayed in the coupon is reused; wire that
transferred can be pushed off while the glue is green and reused if not bent.

**Measure, per press.**

- For each of the 9 pieces: transferred fully, partly (mm transferred), or not.
- **Score = transferred length / loaded length**, plus pieces transferred out of 9.
- For each piece that stayed: glue on its top edge, yes or no.
- For each piece that transferred: upright or leaning; position check by lowering the blank back onto the
  coupon (the wire should re-enter its grooves).
- Seconds from first glue to contact. Anything stuck to the coupon floor.

**Analysis.** Effect of a factor = mean score of its four (+) runs minus mean of its four (-) runs.
With 9 pieces per run the noise on one run is roughly 15 points, so on an effect roughly 10 points [C, binomial
approximation]. Treat an effect above about 25 points as real and anything smaller as unresolved. If A and C are
both large, contact was the problem. If B and D are large and the stayed wires carry glue, it was glue state.

**Stage 2, three presses.** Best combination, on field B (relieved floor), three times, separating at 45 to
60 minutes. Pass criterion: 26 of 27 pieces, nothing stuck to the coupon, wire re-enters the grooves.

Left out on purpose, to keep it to one evening: glue brand, weight (covered by stage 0), wax, groove width.

---

## 7. Recommended Rev 2 process

### 7.1 Primary: metered film, floor-relieved jig, invert and cure face-up

**Preparation, once per batch of blanks**

1. Size both faces of each blank with PVA thinned 1:1 with water; wipe off the excess; dry flat for at least
   1 hour; three or four strokes of 320 grit on the face.
2. Check each blank on a flat surface with a strip of copy paper. If the paper slides under anywhere along the
   face, set that blank aside or use it with 2 kg.

**Per card**

3. Wipe the wire through a cloth wet with isopropyl alcohol before forming.
4. Load the jig: frames, then through wires, then stems [P]. Each piece must drop to the bottom of its groove and
   lift out again with tweezers with no resistance.
5. Drop-out test (6.1 step 1). Re-form anything that stays in. Reload.
6. Lay out: blank, glue, spreader, press block with its 2 mm foam face, two rubber bands, a 0.5 kg weight.
7. Start a timer. Put **0.9 to 1.2 g** of tacky PVA on the blank face (a 3 mm bead about 130 mm long) and draw it
   out diagonally with the notched spreader to an even ridged film. Target 30 seconds.
8. Stand the blank against the two long-edge pads, slide to the short-edge pad, hinge it down onto the wire [P].
   **Contact by 90 seconds.**
9. Put the press block on the back of the blank, foam down. Press with about 1 kg of hand force for 5 seconds.
10. Slip the two rubber bands round block and jig at the band notches. Keeping thumbs in the thumb gaps so the
    blank stays on its pads, **turn the whole stack over** onto the press block. Do this within 20 seconds of
    contact.
11. Tap the back of the jig 10 to 20 times with a screwdriver handle, moving over the whole area.
12. Put the 0.5 kg weight on the back of the jig. Leave **45 to 60 minutes** (use the time the coupon gave).
13. Remove weight and bands. Hold the blank down through the two finger notches and lift the jig straight up.
14. Right any leaning wire with tweezers while the glue is green. Any wire still in the jig: put a dot of glue
    on the blank at its place, set it by hand using its neighbours as guides, or put the jig back on for 30 minutes.
15. Leave face-up overnight before filling.

**CAD changes**

| File | Change | Values |
|---|---|---|
| `config.scad` | new `floor_relief_d`, `curb_w` | 0.60 mm (4 layers), 1.2 mm each side of the groove; 0 disables |
| `config.scad` | new `kink_relief_d`, `kink_relief_min_angle`; applied inside `stroke_polyline_2d` when a flag is passed, so the groove cutter gets it and the stamp ridges do not | `slot_w + 0.5` (1.03 mm at defaults), 30 degrees |
| `config.scad` | `slot_clear` default | 0.25 (already the Rev 2 baseline [P]) |
| `config.scad` | `wire_proud`, `glue_relief`, `hinge_h` | unchanged: 0.25, 0, 4.0 |
| `wire_set_jig.scad` | cut the relief: pocket outline minus `offset(delta = curb_w)` of the groove pattern, opened by 0.6 mm (`offset(delta = 0.6) offset(delta = -0.6)`) to remove slivers, extruded from `z_floor - floor_relief_d` up | floor under the relief stays 1.8 mm; existing assert on 1.2 mm still passes |
| `wire_set_jig.scad` | two band notches in each long outer wall and matching underside edge | 5 mm wide, 1.2 mm deep, at card y = 30 and y = 58 (clear of the thumb gaps at 9.6 to 25.6 and 62.4 to 78.4 and the finger notch at 33 to 55) |
| `wire_set_jig.scad` | optional `frame_groove_mode = "fit" / "clear" / "none"` for a two-press build | "clear" = 1.5 mm wide, 0.90 mm deep |
| new `press_block.scad` | flat block that fits between the fence walls and stands above them | 61 x 86 x 10 mm, corner radius 3, band notches matching the jig; fence stands 3 mm above the blank back, so the block clears it by 7 mm |
| new `glue_spreader.scad` | notched blade | 70 mm edge, V notches 0.5 deep x 1.0 wide at 1.5 mm pitch, blade 1.2 mm thick, printed flat |
| new `transfer_coupon.scad` | section 6.2 | |
| README section 7 | replace steps 4 to 7 with the procedure above; delete "let it go tacky" | |

`spring_finger` stays false. It would hold the blank on the pads during the turn-over, but it is unvalidated and
the registration that was validated did not use it [P]. Enable it only if blanks are seen to shift.

**Known weak points.** The inversion is reasoning, not a tested method. It fails for wire that is gripped by its
groove, which is why the drop-out test is in the procedure. The 45 to 60 minute figure is a guess until factor D
is run. If stage 0 shows that everything already makes contact, this process fixes the wrong thing and the answer
is in sizing and time.

### 7.2 Fallback: foam-backed tape carrier, non-mirrored jig, tall-fence tray

Use if the primary stays under 90 % after the coupon work, or if wire keeps being gripped by its grooves.

1. Carrier: printed plate 63 x 88 x 3 mm. Stick 2 mm EVA craft foam to its face, trimmed 1 mm inside the plate
   edge all round so only the rigid plate touches the pads.
2. Lay low-tack paper application tape (or painter's tape, strips butted, not overlapped) over the foam, sticky
   side out. Wrap it over the plate edges and stick it down on the back, **leaving the three pad zones bare**
   (long datum edge at 17.6 and 70.4 mm, short datum edge at 31.5 mm, each 8 mm long plus margin).
3. Load the **front-view** jig. Size blanks as in 7.1.
4. Stand the carrier against the pads, hinge it down onto the wire, press with about 1 kg for 10 seconds and rub
   the back.
5. Lift straight up. Check every wire is on the tape. If any stayed, lower the carrier onto the same pads and
   press again. Repeat until complete. No glue is involved yet.
6. Put the sized blank face-up in the tall-fence registration tray, pushed to its pads.
7. Spread a fresh film, 0.10 to 0.15 mm (0.6 to 0.9 g), with the spreader. Contact within 90 seconds.
8. Lower the carrier down the fence, tape side down, until the wire is in the glue. Put 300 to 500 g on it.
   Do not slide it.
9. Leave overnight.
10. Unstick the tape wrap from the back of the plate, lift plate and foam away, then peel the tape back flat on
    itself, slowly, diagonally across the long wires, holding the blank down.
11. Right any leaner; touch up with a dot of glue where a wire lifted.

**CAD changes**

| File | Change | Values |
|---|---|---|
| `wire_set_jig.scad` | new `mirror_pattern = true`; false omits `mirror_card()` so pattern and pads are in front view (pads on the left and bottom seen from above) | existing fence, 6.25 mm above the floor, already covers the carrier plate, which sits 2.25 to 5.25 mm above the floor |
| `registration_tray.scad` | new `tray_fence_h`: raise the two datum-side walls, pads included, above the present wall top; make those walls 5 mm thick by omitting the moat on the datum sides | 7.5 mm (pad faces then reach 9.5 mm above the pocket floor; the carrier plate sits at 6.0 to 9.0 mm). Same pads, same edges: the validated registration is extended upward, not changed |
| new `carrier.scad` | plate with a grip rib on the back, printed face-down so the foam side is the smooth bed face | 63 x 88 x 3 mm, radius 3, `bed_chamfer` on the bed edge, rib 40 x 4 x 8 mm |
| `tools/cmp.py`, `build` scripts | emit the front-view jig as `<name>_wire_set_jig_front.stl` alongside the mirrored one | `pattern_data.scad` interface unchanged |

**Known weak points.** Straight wires are unguided while being pressed into wet glue, so expect more leaning than
in the primary. Tape tack and peel numbers are estimates. Overnight on the carrier ties up one carrier per card.

---

## 8. Sources

Read during this review:

- [S1] Titebond Original Wood Glue, product data: open assembly time 4 to 6 min and total assembly 10 to 15 min at
  70 F / 50 % RH, minimum spread about 6 mils wet, 46 % solids, 3200 cps, minimum use temperature 50 F.
  https://www.titebond.com/print/product/d4d28015-603f-4dfc-a7d9-f684acc71207
- [S2] Lee Valley, "Working with PVA glues": open time typically 10 to 20 min, clamp 30 to 90 min, cure 24 h, above
  10 C. https://www.leevalley.com/en-us/discover/post-purchase/pva-glues/working-with-pva-glues
- [S3] Aleene's (iLoveToCreate) FAQ: Original Tacky Glue's thick formula grabs on contact; general tip to wait
  about 5 minutes for glue to tack up; white glue should dry at least overnight; non-porous surfaces such as glass
  or hard plastic need a more industrial formula. https://ilovetocreate.com/pages/faqs (first 100 000 characters
  of the page were read)
- [S4] Gorilla, "How to apply contact adhesive": coat both surfaces, about 2 minutes to tacky, firm even
  pressure, 24 h. https://uk.gorillaglue.com/pro-tips/how-to-apply-contact-adhesive
- [S5] JLCPCB, stencil aperture design: area ratio = opening area / wall area, 0.66 or above per IPC-7525B; 1 to
  3 degree taper (up to 5 to 10) and polished or nano-coated walls improve release.
  https://jlcpcb.com/blog/stencil-aperture-design-geometry-area-ratio-tips
- [S6] SignWarehouse, transfer tape and vinyl guide: tape tack is matched to the film; high-tack tape fails where
  the film's own bond to the substrate is weaker than the tape's bond to the film, as on rough or porous
  surfaces. https://signwarehouse.com/blogs/content/transfer-tape-vinyl-application-guide/

Looked for and not found: any published tack, green-strength or peel figure for PVA on a narrow aluminium edge;
tack figures for specific low-tack tapes; a usable description of stripper-plate design (the page fetched,
https://machinemfg.com/parts-and-functions-of-stamping-die, gave only plate thicknesses). The tape and green
strength numbers in sections 2 and 5 are therefore my estimates.

Project documents used: REV2_BRIEF.md, README.md, SPEC.md, cad/config.scad, cad/wire_set_jig.scad,
cad/registration_tray.scad, cad/tolerance_coupon.scad, cad/transfer_stamp.scad, cad/frame_mandrels.scad,
research.md, qa/review.md.
