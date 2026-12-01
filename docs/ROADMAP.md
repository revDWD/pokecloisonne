# Roadmap

> **Direction update, 2026-11-30.** Primary effort has moved to artwork interpretation and
> user-guided editing. [DESIGN_DIRECTION.md](DESIGN_DIRECTION.md) sets the milestones and
> takes precedence over the ordering below. Track A's bench validation continues alongside;
> Track B's service boundaries and hosting evaluation still apply.

Two tracks. Track A is the current priority. Track B is direction, not a work order: **no web
application is to be built yet**, but new code should move toward it.

## Track A — make better cards (now)

In priority order, as set by the project owner:

1. Validate Rev 2.1 physically (checklist in [VALIDATION_LOG.md](VALIDATION_LOG.md)).
2. Evaluate the revised frame sizing on real blanks.
3. Evaluate the inverted transfer workflow; run the transfer coupon experiment.
4. Evaluate flame preservation on real art.
5. Check the manufacturability report against what was hard on the bench; start calibration.
6. Keep improving Master Pattern quality. This is the most important part of the system.

Known technical debt, smallest first:

- `scoring.clearance_samples` (hotspots, per-wire `min_land`) ignores same-wire proximity; the
  review's gap / land figures already include it.
- `manifest.json` stores absolute paths for built STLs; make them relative to the package.
- `cad/verify.py` probe coordinates assume the default card and frames.
- The gap resolver's cycle-breaker can still merge two cells (reported, not prevented).
- Auto-detection of signature features is off by default because it is unreliable.
- No continuous integration. A workflow that installs OpenSCAD and runs `tests/` is the next
  infrastructure step.
- No licence file. The owner needs to choose one before inviting outside contributions.
- Calibration: bench times and per-wire outcomes are needed before scores mean much.

## Track B — toward pokecloisonne.abbydavid.com

Target experience:

```
Upload artwork -> Generate Master Pattern -> Review -> Edit -> Generate fixtures -> Download package
```

### Service boundaries and where the code stands

| Target service | Responsibility | Today | Gap |
|---|---|---|---|
| Pattern Analysis | image ingestion, tracing, simplification, keep / ignore | `cloisonne/analysis.py`, `pattern.py`, `simplify.py`, `priority.py`, `geom.py`; `pipeline.analyse()` and `generate_pattern()` take bytes or arrays and return JSON-serialisable objects | Parameters are CLI-shaped in places; no job model; long traces block |
| Pattern Editing | user edits, geometry operations, validation | Only via Inkscape + `from-svg`; `Pattern` round-trips through `pattern.json` and SVG with frame roles and regions | **Does not exist as a module.** Needs an edit-operation API (below) |
| Manufacturing Analysis | scoring, risk, time, review | `review.py`, `scoring.py`, `heatmap.py`, `mfgreport.py`, `guide.py`; `cmp.py review` re-scores a stored pattern without re-tracing | Uncalibrated; images are rendered server-side PNGs, an editor wants the data (already in `report.json`) |
| CAD Generation | OpenSCAD, jigs, mandrels, STL export | `cad.py` + `cad/*.scad` + `cad/parts.json`; data-driven part list; pattern passed by include, nothing copied | Needs the OpenSCAD binary; seconds to a minute per part; sequential |
| Package | reports, cut lists, SVGs, downloadable kit | `package.py`: `manifest.json` with roles, `--zip` | Paths absolute; no storage abstraction |

The single most valuable architectural step is the **Pattern Editing module**, because the
other four already exist in recognisable form.

### Pattern editing: the missing core

The editor's unit of work should be an **edit operation applied to a `Pattern`**, returning a
new `Pattern` plus a fresh review. Operations to support, mapped to what exists:

| Editor action | Operation | Existing code to reuse |
|---|---|---|
| Add line | insert polyline, snap ends, re-run crossing / butt rules | `pattern.py` cleaning passes |
| Remove line | delete wire; if it separated two cells, they merge | cell bookkeeping in `priority.py` |
| Merge regions | remove the shared wall of two cells | region-merge in `simplify.py` |
| Split region | add a wall across a cell | add line + validation |
| Mark important / preserve flames, faces | add keep region or raise a wire's priority class | `regions`, `wire_class` |
| Mark decorative / remove clutter | add ignore region or lower class | same |
| Adjust manufacturability targets | change `PatternParams` (min cell, min gap, detail level, keep strength) and regenerate | `PatternParams` |

Design rules for that module:

1. Operations are data (`{"op": "merge_cells", "a": 4, "b": 7}`), so they can be logged,
   undone, replayed, and sent over HTTP.
2. The original trace (`RawGeometry`) is kept, so "regenerate with different targets" does not
   lose manual edits: store edits as an ordered list applied after generation.
3. Every operation returns validation results from the same review code the CLI uses. One set
   of manufacturing rules, wherever they are checked.
4. Stable IDs for wires and cells across edits (today wire IDs are list indices and change).
   This is the first refactor to do.

The preview should become a rendering of `pattern.json` + `report.json` in the browser (SVG),
not a PNG. Both files already carry what is needed: wires with class and region, frames with
roles, dropped geometry with reasons, hotspots with coordinates.

### Hosting on Cloudflare: evaluation

The owner hosts on Cloudflare. What that means for each part (verify against current Cloudflare
documentation before committing to any of it; the platform changes quickly):

- **Static front end and editor:** straightforward. Pages or Workers static assets.
- **Uploads, patterns, packages:** R2 for files, D1 or Durable Objects for job and edit state.
- **Pattern analysis (Python + OpenCV + scikit-image + shapely):** does not fit an ordinary
  Worker. Python Workers run on Pyodide (WebAssembly), where packages with native extensions
  must have WebAssembly builds; whether this exact dependency set is available needs checking
  package by package. The dependable route is **Cloudflare Containers**: a Worker routes
  requests to a container running the existing Python package unchanged.
- **CAD generation (OpenSCAD):** same answer. A container image with OpenSCAD installed, or
  OpenSCAD compiled to WebAssembly running in the user's browser. The browser option removes
  server cost and queueing for the slowest step and is worth a spike; it depends on the
  WebAssembly build handling these models in acceptable time.
- **Long jobs:** tracing takes seconds, a full fixture set tens of seconds to minutes. Use a
  queue / workflow with job status polling, not one long request.
- **Lightweight edits:** geometry operations on a pattern of a few hundred points are cheap.
  If the edit module is kept free of OpenCV (it only needs the vector geometry), it can run
  wherever is convenient, including in the browser via a small port, with the container used
  for authoritative validation.

Recommended shape, when the time comes:

```
Browser (editor, SVG preview)
   |  HTTPS
Worker (API, auth, job state in D1 / Durable Objects, files in R2, queue)
   |-- Container A: cloisonne package (analysis, editing, review, packaging)
   |-- Container B: OpenSCAD (or WebAssembly OpenSCAD in the browser)
```

### Intentional steps toward Track B that are safe to take now

Each is useful for the CLI today and removes a blocker for the service later:

1. Stable wire / cell IDs in `Pattern`.
2. `cloisonne/edit.py`: the operation API above, exercised by the CLI
   (`cmp.py edit DIR --op ...`) and by `from-svg`.
3. Relative paths and a storage interface in `package.py`.
4. A `jobs`-style wrapper in `pipeline.py`: explicit inputs, outputs, progress callback, no
   reliance on the working directory.
5. A browser-renderable preview: one SVG generated from `pattern.json` + `report.json`.
6. A Dockerfile that runs the test suite (doubles as CI and as the future container image).
7. A licence, and a policy for user-uploaded artwork (retention, rights, what may be shown
   publicly), before anything is hosted.

### Product questions for the owner

- Who are the users: the owner only, a small group, or the public? It decides auth, quotas and
  how much abuse handling uploads need.
- Uploaded art will often be third-party characters. What is stored, for how long, and is
  anything ever displayed to other users?
- Should fixtures be generated for other card sizes and blank types (copper for traditional
  cloisonné) from the start?
