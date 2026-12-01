# Contributing

For people and AI agents. Start with [AGENTS.md](AGENTS.md) for the map and the rules.

## Setup

Requirements: Python 3.9 or newer, OpenSCAD 2021.01 or newer.

```
pip install -r tools/requirements.txt
python tools/cmp.py doctor
```

Windows: use `py -3` in place of `python`. Linux: `apt-get install openscad xvfb` (PNG renders
need `xvfb-run -a openscad ...`).

## Layout

```
cloisonne/   the package (analysis -> pattern -> review -> render -> cad -> package)
tools/       cmp.py entry point, CLI reference, requirements
cad/         OpenSCAD fixtures, config.scad, parts.json, verify.py
tests/       unit tests, regress.sh, original test art
projects/    demo/ is tracked (outputs and STLs in stls/); everything else is yours and ignored
docs/        context, roadmap, validation log, design history, reviews, research
```

## Tests

```
python tests/test_frames.py      # frame derivation and outputs
python tests/test_priority.py    # priority classes, keep/ignore, region merge, gaps
python tests/test_review.py      # scoring direction and bounds
python tests/test_cad.py         # OpenSCAD discovery, wrapper generation, parts.json
python tests/test_design.py      # design graph: cells, walls, Euler, ids
python tests/test_ids.py         # stable wire / frame ids
python tests/test_project.py     # projects/NAME/ layout, project.json, build into stls/
python tools/cmp.py demo --out /tmp/demo       # 16 regression checks, exit code 0
```

Byte-identical regression of the nine reference traces:

```
tests/regress.sh /tmp/base /tmp/base     # on a known-good commit: create baselines
tests/regress.sh /tmp/base /tmp/new      # on your change: compare
```

If outputs change by design, look at every changed `preview.png` before refreshing baselines,
and say in the commit what changed (wire counts, kept %, lands).

CAD:

```
python tools/cmp.py build --project demo --all       # every part into projects/demo/stls, summary table
cd cad && python verify.py demo                      # probes the built STLs (finds ../projects/demo)
```

All parts must be watertight, print flat without supports, and compile with OpenSCAD 2021.01.

## Changing things

**Pattern generation** (`analysis`, `pattern`, `simplify`, `priority`, `geom`): add an original
test drawing that shows the problem, add a check, fix, then compare previews by eye. Wire on
edge cannot cross; lands, cells and wire lengths have physical minimums (README section 3).

**Review and scores** (`review`, `scoring`, `heatmap`, `mfgreport`, `guide`): measurements must
stay separate from heuristics; document every formula; add a monotonicity test.

**Fixtures** (`cad/`): parameters live in `config.scad`. New part = new `.scad` + an entry in
`parts.json`. Do not change the registration tray's pocket or pads, or `slot_clear`, without a
bench result (see `docs/VALIDATION_LOG.md`).

**Frames and card size:** derived in `model.derive_frames`. Do not hard-code rectangles.

**Windows:** no shell quoting tricks; `subprocess` with lists; ASCII output; test in a path
with spaces.

**Test art:** original drawings only. No franchise characters or third-party card art anywhere
in the repository.

## Commits and pull requests

- Branch from `main`; one concern per commit; open a pull request.
- Message: what changed, why, and its evidence level: *bench-validated*, *software-checked*,
  or *reasoned only*.
- Update `CHANGELOG.md` for user-visible changes, `docs/VALIDATION_LOG.md` for bench results,
  and section 6 of `AGENTS.md` when the project state changes.
- Regenerate `projects/demo/` (`cmp.py demo --project demo`, then `build --project demo --all`) only in a
  commit of their own, so reviewers can skip generated files.
- Never commit your own `projects/<name>/` unless the source art is yours to publish.

## Milestones

Revisions follow physical validation rounds: build, the owner prints and tests, results go in
the validation log, the next revision answers them. Keep that loop visible in the history.
