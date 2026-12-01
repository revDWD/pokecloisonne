# AGENTS.md — orientation for AI agents and new contributors

Read this first. It is a map: what the project is, where everything lives, the rules that
matter, and how to work without breaking what has been proven on the bench.

## 1. What this is, in five lines

- **pokecloisonne** turns line art into a buildable *modern cloisonné* card: flat wire on edge,
  glued to a 2.5 x 3.5 in blank, cells filled with colour.
- The tool traces art into a **Cloisonné Master Pattern**, reviews how buildable it is, and
  generates 3D-printable fixtures (OpenSCAD -> STL) that form and place the wire.
- The owner builds real cards with it and reports physical results; development follows those.
- **The Master Pattern is the product.** Fixtures are downstream of a good pattern.
- **The goal is "artwork into a cloisonné design", not "line art into geometry".** Artwork
  interpretation and user-guided editing are the primary effort from Rev 3 on. Read
  [docs/DESIGN_DIRECTION.md](docs/DESIGN_DIRECTION.md) before planning any work.
- Long-term it becomes a hosted service with an interactive pattern editor. **Do not build the
  website yet**; do keep modules separable.

## 2. Resource map

| You need | Go to |
|---|---|
| How a card is made, fixtures, print settings | [README.md](README.md) |
| Why things are the way they are; decisions; open questions | [docs/PROJECT_CONTEXT.md](docs/PROJECT_CONTEXT.md) |
| What has been physically tested, and the next test checklist | [docs/VALIDATION_LOG.md](docs/VALIDATION_LOG.md) |
| **Current direction: artwork interpretation, design graph, editing, project packages, milestones** | [docs/DESIGN_DIRECTION.md](docs/DESIGN_DIRECTION.md) |
| Technical debt, service boundaries, hosting evaluation | [docs/ROADMAP.md](docs/ROADMAP.md) |
| Modules, data contracts, CAD build mechanism | [ARCHITECTURE.md](ARCHITECTURE.md) |
| Every command-line flag | [tools/README.md](tools/README.md) |
| What changed in each revision | [CHANGELOG.md](CHANGELOG.md) |
| How to set up, test, commit | [CONTRIBUTING.md](CONTRIBUTING.md) |
| Index of all documents, including historical ones | [docs/README.md](docs/README.md) |
| Transfer mechanics (why wire stays behind, experiment plan) | [docs/reviews/transfer_review.md](docs/reviews/transfer_review.md) |
| Frame geometry and the measurement sheet | [docs/reviews/frame_review.md](docs/reviews/frame_review.md) |
| Known failure modes found by independent review | [docs/reviews/qa_review_rev1.md](docs/reviews/qa_review_rev1.md), [docs/reviews/qa_review_rev2.md](docs/reviews/qa_review_rev2.md) |
| Sourced numbers for wire, glue, FDM limits | [docs/research/wire_glue_printer_research.md](docs/research/wire_glue_printer_research.md) |
| A complete example of every output file | [projects/demo/](projects/demo/) (project.json lists them; STLs in `stls/`) |

Code:

| Area | Files |
|---|---|
| Command line | [tools/cmp.py](tools/cmp.py) (shim) -> [cloisonne/cli.py](cloisonne/cli.py) |
| Image -> raw geometry | [cloisonne/analysis.py](cloisonne/analysis.py) |
| Raw -> Master Pattern | [cloisonne/pattern.py](cloisonne/pattern.py), [simplify.py](cloisonne/simplify.py), [priority.py](cloisonne/priority.py), [geom.py](cloisonne/geom.py) |
| Data contracts, frame derivation | [cloisonne/model.py](cloisonne/model.py) |
| Stable ids, design graph, project packages (M1) | [cloisonne/ids.py](cloisonne/ids.py), [design.py](cloisonne/design.py), [project.py](cloisonne/project.py) |
| Review and scoring | [cloisonne/review.py](cloisonne/review.py), [scoring.py](cloisonne/scoring.py), [heatmap.py](cloisonne/heatmap.py), [mfgreport.py](cloisonne/mfgreport.py), [guide.py](cloisonne/guide.py) |
| Outputs | [cloisonne/render.py](cloisonne/render.py), [package.py](cloisonne/package.py) |
| OpenSCAD driver | [cloisonne/cad.py](cloisonne/cad.py), part list in [cad/parts.json](cad/parts.json) |
| Fixture geometry | [cad/config.scad](cad/config.scad) (all parameters), [cad/wire_set_jig.scad](cad/wire_set_jig.scad), other `cad/*.scad` |
| Geometry checks on built STLs | [cad/verify.py](cad/verify.py) |
| Tests and original test art | [tests/](tests/) |

External references:

- OpenSCAD language (target version 2021.01): https://openscad.org/documentation.html
- PrusaSlicer / Prusa knowledge base: https://help.prusa3d.com/
- Cloudflare Containers (candidate host for the Python and OpenSCAD stages): https://developers.cloudflare.com/containers/
- Cloudflare Python Workers and their package limits: https://developers.cloudflare.com/workers/languages/python/
- Repository: https://github.com/revDWD/pokecloisonne

## 3. Quick start

```
pip install -r tools/requirements.txt        # numpy, opencv-python, scikit-image, shapely, svgpathtools, matplotlib
python tools/cmp.py doctor                    # checks Python, packages, OpenSCAD
python tools/cmp.py demo --out /tmp/demo      # traces the original demo art, runs 16 checks
python tools/cmp.py demo --project demo       # writes projects/demo/ (the tracked demo project)
python tools/cmp.py build --project demo      # exports STLs into projects/demo/stls with OpenSCAD
python tests/test_frames.py && python tests/test_priority.py && python tests/test_review.py && python tests/test_cad.py
python tests/test_design.py && python tests/test_ids.py && python tests/test_project.py
```

OpenSCAD must be installed for `build` (Linux: `apt-get install openscad`; PNG previews need
`xvfb-run -a`). On Windows use `py -3` and `make_card.bat`.

## 4. Rules that matter

1. **Bench-validated things are frozen** unless the owner reports a bench reason:
   the registration tray pocket (64.0 x 89.0 mm) and its three datum pads; `slot_clear = 0.25`;
   datum-corner registration on the blank's front-view left and bottom edges, the same
   physical edges in every fixture (the face-down jig is mirrored). `cad/verify.py` checks the
   tray against the validated print.
2. **Say what is validated.** Label claims as bench-tested, measured in software, calculated,
   or assumed. Never present software checks as physical proof. Update
   `docs/VALIDATION_LOG.md` when the owner reports results.
3. **Frames come from the card.** Outer wire on the perimeter (outside 2.500 x 3.500 in),
   middle by inset (0.152 in), window as a rectangle; all derived in `model.derive_frames`.
   Never reintroduce absolute frame rectangles as defaults.
4. **Wire physics are constraints, not preferences:** wires on edge cannot cross; a land
   between grooves needs about 0.45 mm; a cell under about 3 mm² cannot be filled; a straight
   wire does not stand unaided; a wire under 5 mm is tweezers-only.
5. **Original test art only in the repository.** No franchise characters or third-party card
   art in `tests/`, `projects/demo/`, docs or previews. User projects are git-ignored
   (`projects/*`, and the old `patterns/*`). Develop against original drawings that reproduce the failure mode.
6. **`pattern_data.scad` is an interface.** Format and frame order `[outer, middle, window]`
   are fixed; `cad/*.scad` include it and `cad/pattern_data.scad` is only the GUI placeholder.
   New parts are added by an entry in `cad/parts.json`, not by editing build scripts.
7. **OpenSCAD 2021.01 compatibility**, 2D booleans then extrude, no supports, prints flat.
8. **Windows must work unedited:** `pathlib`, `subprocess` with argument lists, never
   `shell=True`, ASCII-only console output, paths with spaces. `.bat` files stay trivial.
9. **Dependencies point downward** (`ARCHITECTURE.md`). Library code raises
   `CloisonneError`; only `cli.py` prints and exits. No new third-party dependencies without
   a reason.
10. **Do not build the web application** until the owner asks. Prefer changes that serve the
    CLI today and the service later (`docs/ROADMAP.md`, "safe to take now").

## 5. How work is organised

- Development has been run as a lead coordinating specialist sub-agents (artwork
  simplification, CAD, manufacturing review, transfer mechanics, software architecture) with
  an **independent review agent that has not seen the work** before each delivery. The two
  review documents in `docs/reviews/` came from that and found real defects both times. Keep
  the independent review step for anything that will be printed.
- Sub-agents working in parallel need non-overlapping file ownership, stated in their brief.
- After any change to pattern generation: run the tests, **look at the preview images**, and
  compare `report.txt` numbers before and after. Pattern quality is judged by eye and by
  formability, not by code volume.
- After any CAD change: build all parts, check watertight, run `cad/verify.py`, look at a
  render of the changed area.

## 6. Current state (update this section when it changes)

Paused by the owner on 2026-11-30 with everything merged to `main`. Pick up from here.

- **Revision 3 (M1 + M2) is merged.** Software-checked on original test art only.
  - M1: outputs go to `projects/NAME/` (`make ART NAME` does it by default; `--out DIR` still
    writes the flat folder); permanent wire ids (`w001`, shown as wire 1); `design.json` is a
    derived cell / wall view, the Pattern is still the source of truth.
  - M2: the artwork route (`cloisonne/interpret/`). One card image in; it finds the
    illustration panel, separates the subject, drops texture and captions, keeps eyes, and
    writes `auto_outline.png` and `interpretation.png`. See `docs/ARTWORK_INTERPRETER.md`.
- **Never yet run on a real card scan.** The owner's sample images were too small (about
  200 px wide; the illustration needs to be about 600 px wide or more). The first real-card
  `interpretation.png` and `preview.png` are the most valuable next input. Known weak spots:
  spiky shapes, subjects close to the background colour, busy painted backgrounds, photos
  taken at an angle.
- **Bench validation round 2 is still open** (checklist in `docs/VALIDATION_LOG.md`): corrected
  mandrels, inverted transfer, flush outer loop, whether the difficulty report matches reality.
- **Windows:** pattern generation and review ran on the owner's machine at Rev 2.1. The Python
  STL build driver, project mode and the artwork route have not been reported on Windows.
- **Next milestones** (`docs/DESIGN_DIRECTION.md` section 9): M3 edit operations on the design
  graph, then M4 a browser-renderable review. No website until the owner asks.
- **Standing decisions** (`docs/DESIGN_DIRECTION.md` section 10): one card image is the only
  input; wires only, no colour plan; captions dropped; difficulty ceiling 75; free and private,
  nothing uploaded, no hosted models; optional local `rembg` only.
- The owner prefers sub-agent work to be delegated to less expensive models where possible.
- No licence chosen and no CI yet.

## 7. Commits

Small, coherent, reviewable milestones; one concern per commit; message says what changed and
why, and whether it was bench-validated or software-checked only. Work on a branch and open a
pull request against `main` for anything beyond a typo. Never commit user patterns or
third-party artwork. See [CONTRIBUTING.md](CONTRIBUTING.md).
