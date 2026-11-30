# Modern cloisonné jig: materials and FDM research

Date: 2026-11-29. Tags: **[V]** read on the cited page, **[T]** seen only in a listing title (page blocked),
**[J]** my engineering judgment / not verified by a source. Measure your own wire with calipers before fixing dimensions.

## 1. Wire

| Spec found | Source | Tag |
|---|---|---|
| "1 x 0.3 mm thick" gold/silver cloisonné wire, 20 m, sold with straightening boards | https://vxb.com/products/dual-color-cloisonne-wire-set-20m-gold-and-silver | V |
| 0.3 x 1 mm flat aluminium, gold, 94 ft (TANZEQI) | https://www.amazon.com/Cloisonn%C3%A9-Painting-Aluminum-Bendable-Handmade/dp/B0CQ2D5R5H | T |
| 0.3 mm thick flat aluminium (WEBEEDY) | https://www.amazon.com/WEBEEDY-Aluminum-Filigree-Cloisonne-Painting/dp/B0FB3RSD3V | T |
| 0.4 mm thick flat aluminium, called "18 gauge" (BENECREAT) | https://www.amazon.com/clp/B0BG7SF74G | T |
| 0.5 x 1 mm flat aluminium, 6 colours; also "0.3 mm" and "0.5 mm" variants | https://www.walmart.com/c/kp/cloisonne-wire | V |
| Flat copper wire "0.3-0.5 mm, 0.4 mm for beginners" (given as width; almost certainly the thin dimension) | https://www.benwuzhi.com/614.html | V |
| Flat copper wire 0.3-0.8 mm | https://www.abjiao88.com/cjwt/1224.html | V |

- **Most likely default: 0.3 mm thick x 1.0 mm high, soft anodised/coloured aluminium, gold.** Thickness range 0.3-0.5 mm.
- Height: every listing I could read gives 1 mm. Taller 1.5 / 2 mm variants are **not verified** [J]; treat height as a parameter.
- Sand is filled to roughly half the wire height (https://www.sohu.com/a/459253011_120061248) [V], consistent with ~1 mm wire.
- Wire is pre-straightened on a "wire straightening board" (夹丝板) before bending (same sohu source; vxb kit includes two) [V].
- **Self-adhesive backing: not found on any source.** All tutorials and patents glue the wire down. A 0.3 mm edge has
  no room for a useful adhesive strip; assume plain wire [J].
- "Gauge" labels in listings are unreliable (0.3 mm and 0.4 mm both called 18 ga or 29 ga); use the mm value.
- Amazon/eBay/Zhihu pages were blocked to the fetcher, so their numbers come from titles only.

## 2. Glue

What is used for the wire:
- White PVA glue (白乳胶) or dedicated wire glue (粘丝胶); dry time quoted 4-6 h: https://www.benwuzhi.com/614.html [V]
- Wire glue applied along the line, **wait ~20 s so it gets tackier**, then press wire on: https://www.sohu.com/a/459253011_120061248 [V]
- B-7000 / T-7000 clear contact glue or yellow shoe-repair contact glue: https://patents.google.com/patent/CN112158022A/zh , https://ipiq.io/patents/7065462 [V]
- "502" cyanoacrylate: https://patents.google.com/patent/CN108995467A/zh ; CA also used for copper wire on resin pieces
  ("liquid enough to seep under wire"): https://artresin.com/blogs/artresin/how-to-make-cloisonne-art-with-resin [V]
- UV glue (about 10 s under lamp) or fast epoxy: https://www.abjiao88.com/cjwt/1224.html [V]
- Sealing afterwards: sand-fixing glue, or AB epoxy "crystal glue" (dust-free ~24 h at 25 C, full cure 72 h): same abjiao88 page [V]

Grab time summary: contact/wire glue tacky in ~20 s and holds the wire in a minute or so [V/J]; PVA needs hours [V];
regular CA "sets almost instantly", full strength 8-24 h (https://blog.prusa3d.com/the-ultimate-guide-to-gluing-and-joining-3d-prints_44908/) [V].

Release from the printed jig:
- **CA bonds both plastics strongly** (best CA: PLA ~10 MPa, PETG ~13 MPa), so never let CA reach the jig. Same Prusa blog [V].
- PETG is inert to hobby solvent cements (one solvent cement scored 0 MPa on PETG). Same Prusa blog [V].
- **Wood glue (PVA) came last** in a PETG adhesive comparison; UHU general adhesive also poor:
  https://hackaday.com/2025/01/30/comparing-adhesives-for-gluing-petg-prints [V]. Prusa: PVA "probably not strong enough for most plastics" [V].
- Hot glue is weak on PETG: https://all3dp.com/2/best-petg-glue/ [V]
- Conclusion [J]: PETG jig + PVA/white glue or water-based wire glue releases cleanly. With CA or B-7000 the jig needs a
  physical gap between glue line and plastic (groove shallower than wire height, see section 4) or a wax/PTFE-tape release.
  I found no direct test of B-7000 on PETG/PLA: **unverified**.

## 3. FDM limits, Prusa MK3S+/MK4

- 0.4 mm nozzle wall widths: 1 perimeter ~0.45 mm, 2 perimeters ~0.9 mm, 3 ~1.35 mm; walls thinner than one perimeter are not
  printable and between one and two are listed as problematic: https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135 [V]
- Accuracy: "accurate to at least 0.2 mm"; moving parts start at 0.3 mm clearance. Same page [V]
- Measured MK3.9, 30 samples: 30 mm features within ~0.13 mm, 60 mm within ~0.28 mm average (Y axis worst); Prusa stated
  tolerance quoted there as +/-0.3 mm XY, +/-0.1 mm Z: https://terrapinworks.umd.edu/sites/terrapinworks.umd.edu/files/Mk3.9%20Evaluation%20Report%202024.pdf [V]
- Clearances that work on MK4/XL: sliding 0.15-0.20 mm, loose 0.20-0.25 mm, separate assembled parts 0.30-0.40 mm:
  https://makerspace.uflib.ufl.edu/services/3dprocess/recommended-software-for-3d-printing/designing-for-3d-printing-tolerances-on-the-mk4-and-xl/ [V]
- Forum: default extrusion width 0.45 mm is the "basic unit of accuracy"; practical floor ~0.1 mm; mating parts ~0.2 mm:
  https://forum.prusa3d.com/forum/prusa-core-one-hardware-firmware-and-software-help/what-are-the-minimum-reliable-printing-distances [V]
- Fine strokes: under ~0.5 mm with a 0.4 nozzle "is asking for trouble"; fine-text layer height 0.08-0.12 mm:
  https://www.sovol3d.com/blogs/news/3d-printing-text-and-logos-how-to-emboss-engrave-and-print-clean-details [V]
- 0.25 mm nozzle: better XY resolution, thin lines and small text benefit most; cost is much longer prints and more clog risk:
  https://blog.prusa3d.com/everything-about-nozzles-with-a-different-diameter_8344/ [V]. Extrusion width ~0.27-0.3 mm is from memory [J].

Derived limits [J] (no source gives slot/pin minimums directly; confirm with the gap test below):

| Feature | 0.4 mm nozzle | 0.25 mm nozzle |
|---|---|---|
| Narrowest reliable open-top slot | 0.5 mm design (prints ~0.35-0.45); 0.6 mm safe | 0.35-0.4 mm |
| Minimum ridge between grooves | 0.9 mm (2 perimeters); 0.45-0.5 mm absolute, fragile | 0.55-0.6 mm |
| Minimum pin (<= 3 mm tall) | 2.0 mm survives; 3.0 mm for anything handled | 1.5 mm |
| Slip-fit pocket clearance | 0.2 mm per side | 0.15 mm per side |

- Slots print narrower than drawn by roughly 0.05-0.15 mm (perimeter squish, corner bulge) [J].
- Test piece: gap gauge 0.15-0.8 mm in 0.05 steps, 21.6 x 5 x 1 mm: https://www.printables.com/model/226482-gap-precision-test-015-08-mm-for-printer-and-slice [V]
  Prusa tolerance test: https://printables.com/model/32321-tolerance-test-prusa-performance-level/files (not read in detail).

## 4. PrusaSlicer settings for 0.5-0.8 mm x 0.6 mm grooves

- Layer height 0.15 mm (4 layers = 0.60 mm) or 0.10 mm (6 layers); make groove depth an exact layer multiple [J].
- Perimeter generator: Arachne is default and varies extrusion width; **Classic is suggested for functional parts where accurate
  concave corners matter**, which fits groove walls. "Detect thin walls" only applies in Classic (auto-off under Arachne) and
  cannot rescue walls under one extrusion width: https://help.prusa3d.com/article/layers-and-perimeters_1748 [V]
- "External perimeters first" improves dimensional accuracy at slight surface cost. Same page [V]. Use it.
- Perimeters: 2-3, so each groove is bounded by full perimeter loops rather than infill ends [J].
- Ironing: off on the grooved face. The ironing pass can smear plastic into narrow slots [J]; users also report PETG clogging with
  ironing (comments on https://help.prusa3d.com/article/ironing_177488; article body did not load, **unverified**).
- Elephant-foot compensation: Prusa profiles enable it, ~0.2 mm for a 0.4 nozzle: https://help.prusa3d.com/article/elephant-foot-compensation_114487 [V].
  It only touches layer 1, so grooves printed in the **top** surface are unaffected; keep the default. Do not print grooves face-down.
- Arc fitting: found no Prusa documentation of an accuracy benefit; leave off for sub-mm geometry [J], **unverified**.
- Export STL/3MF with fine tessellation so curved grooves are not faceted [J].
- Material: PLA for the sharpest grooves and stiffness; PETG strings more and rounds small features but releases PVA better
  and tolerates heat [J]. Recommend PLA for prototypes, PETG for the working jig if glue contact is possible.
- Outer-wall speed about half for the detail layers (sovol3d page above) [V].

Recommended jig numbers (0.3 x 1.0 mm wire, 0.4 nozzle) [J]:
- Groove width 0.6 mm (wire + 0.3; use 0.8 mm for 0.5 mm wire; 0.45 mm with a 0.25 nozzle).
- Groove depth 0.6 mm, leaving 0.4 mm of wire proud so the glue line never touches plastic.
- Card pocket 63.4 x 88.4 mm (0.2 mm per side), with corner reliefs; laser-cut cards run ~0.1-0.2 mm undersize from kerf.

## 5. Laser kerf and scoring

- Diode spot/kerf: 5 W ~0.06-0.08 mm, 10 W ~0.08 x 0.06 mm advertised (~0.1 mm real); higher-power modules measure nearly
  twice the advertised spot: https://forum.lightburnsoftware.com/t/kerf-vs-wattage/102033 [V]
- CO2 through-cut kerf: ~0.2 mm in 3 mm sheet, ~0.25 mm in 6 mm plywood: https://bdml.stanford.edu/pmwiki/pmwiki.php/Main/AddingOffsetForKerf [V]
- General wood/plastic kerf 0.25-0.51 mm; kerf is about spot size and widens with depth and power: https://www.xtool.com/blogs/xtool-academy/laser-cutting-kerf [V]
- Scoring is Line mode run fast or at low power, one pass; raising focus (Z offset) widens the line; kerf offset does not apply
  to open paths: https://docs.lightburnsoftware.com/1.7/Reference/CutSettingsEditor/LineMode/ [V]
- For wider lines defocus slightly or convert to filled rectangles: https://forum.lightburnsoftware.com/t/lines-burning-too-thin/126349 [V]

Approach [J]: put guide lines on their own layer, vector Line mode, single pass, in focus, run **before** the outline cut so
the card cannot shift. Start points: 10 W diode about 3000-6000 mm/min at 10-20 %; 40-60 W CO2 about 150-300 mm/s at
minimum firing power (8-12 %). These numbers are starting guesses, **unverified**; run a speed/power grid on the actual wood.
Aim for a line ~0.1-0.2 mm wide and under 0.1 mm deep: it is a visual guide narrower than the 0.3 mm wire, so the wire hides it.
A scored line will not seat the wire; if a seat is wanted, defocus to ~0.3-0.4 mm and test. Basswood scores more evenly than
birch ply (glue layers and grain vary) [J]. Mask with paper tape if smoke staining shows next to pale sand.
