# Design direction: from jig generator to cloisonné design platform

Status: **proposal, adopted as direction on 2026-11-30.** Nothing in this document is built
yet unless it says so. It supersedes the ordering of priorities in earlier documents.

## 1. What changed

Two pattern tests were run with Rev 2.1.

| Test | Input | Result |
|---|---|---|
| Card character | A hand-made, already simplified **outline** (the original card scans were supplied but never used by the tool) | Good: silhouette, wings, both flames kept as closed outlines; 77 % of line kept (89 % weighted); one pinch point left to fix |
| Slug illustration | A normal piece of **colour artwork**: bold ink outlines, gradient fills, fine interior swirls, textured paper, a caption box | Poor: 50 % of line kept, 143 spurs, 73 kinks, eyes lost, the caption box traced as a 46 mm "silhouette" loop, the subject small in the window |

The first test succeeded because a person had already done the hard part. The tool has been
solving

> convert line art into manufacturable geometry

while the goal is

> convert artwork into a cloisonné design.

A cloisonné artist does not trace every line. They decide which boundaries become wire, which
details become colour, and which disappear. The system has to start assisting that decision,
and the user has to be able to overrule it. **Artwork interpretation and user-guided editing
are now the primary development effort.** Fixtures and manufacturing analysis continue, but
they are downstream.

## 2. Why the current tool fails on artwork

Observed on the slug test, with the cause in the code:

| Symptom | Cause |
|---|---|
| Fine interior swirls traced, then shredded into 143 spurs | `analysis.py` converts to grey, thresholds, and skeletonises every dark pixel. **Ink is assumed to be wire.** Line weight is ignored, although in this drawing thick lines are structure and thin lines are texture |
| Colour never used | The image is read as greyscale. The red body, orange shell and yellow flames are separate cells to an artist and invisible to the tool |
| Jagged outline, 120 bends, 73 kinks | The skeleton of a brush stroke follows its ragged edge; there is no curve fitting, only polyline simplification |
| Caption box classed as silhouette and fully kept | Priority is inferred from geometry (`priority.py`: the figure is "the largest union of closed cells"). There is no notion of subject versus background |
| Eyes lost | Small cells are merged by area. Nothing recognises that a small, high-contrast, concentric shape is a face feature |
| Subject occupies a third of the window | A square image is mapped whole into a 47 x 36 window. There is no composition step that fits the subject to the window |
| "Kept 50 % of drawn line" | The fidelity measure counts ink length. For artwork the right question is whether the finished, filled card would look like the picture |
| No colour information in any output | A pattern is wires only. A cloisonné design is wires **and a colour for each cell** |

None of these is a tuning problem. The front of the pipeline answers the wrong question.

## 3. What carries over unchanged

Everything after a pattern exists is input-agnostic and stays:

- `Pattern`, frames by intent, `pattern_data.scad` interface
- manufacturability review, scoring, hotspots, cut list, assembly guide
- the physical rules (minimum cell, gap, land, no crossings, tip angle) and the passes that
  enforce them in `simplify.py`
- OpenSCAD fixtures and the build driver
- packaging

The line-art tracer also stays, as one of several interpreters: when the input really is a
clean outline, it is the right tool.

## 4. The proposed model: a design is cells and walls

Make the central object a **design graph**:

- **Cells**: closed regions of the card. Each has a fill colour, an optional label ("eye",
  "flame", "background"), and an importance.
- **Walls**: the boundary between two cells. Each has evidence (how strongly the art supports
  it: ink weight, colour difference), an importance, and geometry.
- **Junctions**: where walls meet.

Wires are derived from walls by chaining, as today. Three things follow:

1. **Editing becomes natural.** Merge cells = delete a wall. Split a cell = add a wall. Mark a
   feature important or decorative = set importance on its cells and walls. Remove texture =
   delete low-evidence walls in a region. Every editor action in the vision is a small
   operation on this graph.
2. **Stable identities.** Cells and walls have IDs that survive edits and regeneration, which
   the roadmap already identified as the first refactor needed.
3. **Colour is first-class.** The preview can show the *filled* design, which is what a person
   needs to judge it, and the package gains a colour plan.

## 5. Artwork interpretation pipeline

Stages are separate modules with inspectable outputs, so the editor can show and override
each one.

| # | Stage | What it decides | First implementation |
|---|---|---|---|
| 0 | Ingest | What kind of input is this: outline, flat colour with ink lines, painterly, photo? Route accordingly | Simple statistics: colour count, ink coverage, line-weight distribution |
| 1 | Composition | Where is the subject, and how should it sit in the art window? | Figure / ground separation, subject bounding box fitted to the window; user can adjust |
| 2 | Region proposal | Over-segment into a **merge hierarchy**: small coherent regions that combine into larger ones | Edge-preserving smoothing, superpixels, region adjacency graph merged by colour difference; ink lines act as hard boundaries, weighted by line thickness |
| 3 | Feature classification | How much does each cell and wall matter? Silhouette, face, signature feature, colour boundary, texture | Rules first: outer boundary of the subject; small high-contrast enclosed shapes near the head; strong colour steps; thin dense lines inside one colour = texture. Model-backed classifier later (section 7) |
| 4 | Selection | Which walls become wire? | Choose a cut of the merge hierarchy that maximises kept importance subject to the physical limits and a **complexity budget** (target wire count / bench time). The "manufacturability target" control is this budget |
| 5 | Geometry | Turn kept walls into formable curves | Fit smooth curves with a minimum radius; then the existing gap / tip / land passes |
| 6 | Colour plan | (Dropped by owner decision: wires only. Colour is used internally for segmentation.) | Not built |

"Details become colour" is stage 4 and 6 together: a wall that is not kept does not vanish
without trace, its cells merge and the fill reflects them. "Details disappear" is a wall with
low importance in a cell whose colour does not change.

Honest expectation: rule-based stages 1 to 3 should do well on flat-colour art with ink
outlines, which covers most card art and the slug. Painterly or photographic input needs
either a learned model or more user guidance. That is why the editor is part of the core, not
an extra.

## 6. Measuring progress

- **Reference pairs.** The hand-made outline that made the first test succeed is the most
  useful asset the project has: an original artwork together with an expert's cloisonné
  interpretation of it. Each such pair is a test case. Score a generated pattern against the
  reference by boundary agreement (precision / recall within a tolerance) and cell count.
  Pairs made from third-party art stay local (`projects/` is git-ignored); the repository
  carries pairs made from original art.
- **Appearance fidelity.** Render the filled design and compare it with the art after
  smoothing (per-region colour difference, silhouette overlap). This replaces "percentage of
  drawn line kept" for artwork inputs.
- **Edit distance.** How many editor operations does the owner need to get from the generated
  pattern to one they would build? This is the number the product is really trying to drive
  down, and the editor can log it.

## 7. Where learned models fit

Stages 1 and 3 are where a model helps most: a segmentation model to propose regions and the
subject mask, and a vision-language model to name parts ("eye", "flame", "caption") so
importance does not have to be guessed from geometry.

Design rule: define an **interpreter interface** (image in, design graph with evidence and
labels out). Ship a deterministic rule-based interpreter that runs anywhere and is testable.
Allow a model-backed interpreter behind the same interface for the hosted service. Nothing
downstream should know which one ran. Choosing a specific model, and where it runs, is a
decision for when the service is built; it affects cost, hosting and what happens to uploaded
images, so it is the owner's call.

## 8. Project packages

Outputs move from a flat folder to a project:

```
projects/
  <name>/
    project.json        identity, parameters, input type, edit history, versions, file index
    source/             the uploaded artwork, masks, any reference outline
    svg/                master_pattern.svg, colour_plan.svg, template_print.svg
    previews/           filled.png, preview.png, heatmap.png, difficulty.png
    reports/            report.txt, report.json, pattern.json, design.json, manufacturing_report.md
    manufacturing/      cut_list.txt, assembly_guide.md, pattern_data.scad
    stls/               fixtures for this project
```

`project.json` replaces `manifest.json`, uses paths relative to the project, and records the
ordered list of edit operations so a project can be regenerated and edits replayed. One
project is one unit for a future service to store, show and offer for download.
`projects/*` is git-ignored except an original demo project.

## 9. Milestones

Each is a reviewable pull request series that leaves the command line working.

| # | Milestone | Delivers | Why this order |
|---|---|---|---|
| M1 | Project packages and the design graph | `projects/<name>/` layout, `project.json`, stable cell / wall / wire IDs, design graph as the pattern's source of truth, filled-colour preview (fills entered by hand or sampled from the source) | Everything else stores into it; unblocks editing and colour |
| M2 | Artwork interpreter v1 | Stages 0 to 6 rule-based for flat-colour art with ink lines; input router; composition; line-weight awareness; curve fitting; colour plan; original colour test art; reference-pair scoring | The primary goal. Curve fitting and line weight also improve the outline route |
| M3 | Edit operations | `cloisonne/edit.py`: add / remove wall, merge / split cell, set importance, regional simplify, change budget; logged in `project.json`; CLI and SVG round trip; live re-review after each edit | The API the editor will call, usable from the command line first |
| M4 | Browser-renderable review | One SVG / JSON view of design + review (cells, walls, hotspots, warnings) with stable IDs | The preview becomes the interface foundation without building the site |
| M5 | Model-backed interpreter (optional) | Interpreter interface with one learned implementation; comparison against v1 on the reference pairs | Only worth doing once there is a way to measure it |
| M6 | Service skeleton | API contracts, container image, job model. No website until asked | Last, when the pieces it wraps are stable |

Manufacturing work continues alongside, driven by bench results: the round 2 validation
(mandrels, inverted transfer, flush outer loop) is still open.

## 10. Owner's decisions (2026-11-30)

| Question | Decision | Consequence |
|---|---|---|
| Go ahead with M1 then M2? | Yes | Both started |
| Input | **One image of the card, nothing else.** No hand outline; supplying one for the first test was a mistake that hid the real problem | The tool must find the illustration panel on a whole-card image itself. Reference-pair scoring (section 6) is dropped; the interpreter is scored on original test art whose ideal outline is known from its generator, then judged by the owner on previews |
| Complexity target | **Assembly difficulty score of 75 or less** (the 0-100 heuristic from the review) | Default `--max-difficulty 75` on the artwork route. The owner's first two patterns scored 42 and 47, so this rarely binds. The score is uncalibrated |
| Caption boxes and text | Dropped by default | `--keep-captions` to override |
| Colour | **Wires only** | Stage 6 (colour plan) and the filled preview are dropped from the plan. Colour is still used internally to find cell boundaries |
| Model-backed interpreter | **Free and private are essential.** Nothing is uploaded anywhere | Order: (1) rule-based interpreter; (2) optional local `rembg` for subject separation, used automatically if installed; later, the same kind of model in the visitor's browser. Hosted APIs are excluded. Options surveyed in `research/interpreter_options.md` (many details unverified) |
| Reference art found online | Not used | A silhouette from another drawing does not match the card's pose, and it is someone else's artwork. A user-supplied outline or subject mask remains an optional override |

Practical note on the supplied scans: they are about 200 x 270 pixels, which puts the art
window at roughly 3.5 pixels per millimetre. Interpretation needs about 12 px/mm or more
(an art window at least 600 pixels wide). Higher-resolution scans are required.
