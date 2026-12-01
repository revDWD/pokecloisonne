# Architecture

The system is a Python package, `cloisonne/`, with one module per stage of the flow

    upload art -> Master Pattern -> preview -> manufacturing package -> download

`tools/cmp.py` is a 16-line entry point that calls `cloisonne.cli.main()`. There is no web
code. This document says what each module does, what data crosses the boundaries, which
functions a future service would call, and what would still have to change to host it.

## 1. Modules

```
                     tools/cmp.py   make_card.bat/.sh   cad/build.bat/.sh
                            \             |                 /
                             +---------- cli ---------------+          doctor
                                          |                              |
                                      pipeline  (one function per stage, run())
        ____________________________________|______________________________________
       |              |              |             |            |                  |
   analysis        pattern         review        render        cad             package
   image ->        raw ->          Pattern ->    Pattern ->    Pattern ->       directory,
   RawGeometry     Pattern         Review,       svg / png     pattern_data     manifest.json,
                   (+ load_svg)    report text                 .scad; OpenSCAD  json, zip
       |______________|______________|_____________|            driver -> STLs
                      |
                    geom   (polyline helpers, noded network, gap statistics, per-wire end analysis)
                      |
                    model  (dataclasses, CloisonneError; standard library only)
```

| module | lines | role | imports beyond stdlib |
|---|---|---|---|
| `model.py` | 361 | data contracts: `CardSpec`, `WireSpec`, `PatternParams`, `RawGeometry`, `Pattern`, `Review`, `CloisonneError` | none (numpy lazily in `from_dict`) |
| `geom.py` | 300 | geometry shared by generation, review and rendering: `Net`, `parallel_stats`, `analyse_wires`, `find_kinks`, `turn_angles`, ... | numpy, shapely |
| `analysis.py` | 298 | `load_image`, `analyse_image`: threshold, art-box detection, skeleton, polylines in mm | numpy, opencv, scikit-image |
| `pattern.py` | 801 | cleaning passes, wire chaining, pins, `generate_pattern`; `load_svg` | numpy, shapely, svgpathtools |
| `review.py` | 278 | `review_pattern` (measurement) and `report_text` / `cut_list_text` (rendering) | numpy, shapely |
| `render.py` | 279 | `master_svg`, `template_svg`, `laser_svg` (return text), `write_preview`, `render_all` | numpy, opencv, matplotlib (optional) |
| `cad.py` | 665 | `pattern_scad` / `write_scad`; `find_openscad`, `load_parts`, `build`, `summary_table`, `smoke_test` | none |
| `package.py` | 152 | `write_reports`, `write_manifest`, `add_build`, `make_zip`, `write_package` | none |
| `pipeline.py` | 114 | `analyse`, `load_svg`, `generate_pattern`, `review`, `render`, `cad`, `package`, `run`, `run_from_raw` | none at import |
| `cli.py` | 345 | argparse; `trace`, `from-svg`, `demo`, `build`, `make`, `doctor` | none at import |
| `interpret/` | package, 14 modules | M2 artwork interpreter: colour artwork -> wall mask -> `analysis.analyse_prepared`. One module per stage: `route` (0), `panel` (0), `ink` (1), `subject` (2), `compose` (3), `regions` (4), `walls` (5, 7), `features` (6), `budget` (8); `run` (driver), `draw` (previews), `cli_glue` (flags). See `docs/ARTWORK_INTERPRETER.md` | numpy, opencv; rembg optional |
| `doctor.py` | 114 | setup check | none |
| `demo.py` | 171 | the lighthouse test drawing and its regression expectations | numpy, opencv, shapely |

### Modules added after the first refactor (Rev 2 / 2.1)

The table above was written at the first split; line counts there are out of date. Current
modules that it does not list:

| module | role | owned by stage |
|---|---|---|
| `priority.py` | keep / ignore regions, priority classes (silhouette, feature, structure, detail, clutter), figure and clutter detection, per-class bookkeeping | pattern generation |
| `simplify.py` | region-merge of small cells, local gap resolution (including same-wire hairpins and tips), keep-region outline simplification, wire welding | pattern generation |
| `scoring.py` | per-wire metrics and difficulty, transfer risk, the four pattern scores, hotspots, verdict, bench-time estimate, calibration | manufacturing analysis |
| `heatmap.py` | `heatmap.png` and `difficulty.png` | manufacturing analysis |
| `mfgreport.py` | summary block of `report.txt`, `manufacturing_report.md`, compare table | manufacturing analysis |
| `guide.py` | per-pattern `assembly_guide.md` | package |
| `calibration.json` | bench-time constants, tunable with `cmp.py review --save-calibration` | manufacturing analysis |

### Modules added in Rev 3 / M1

| module | role | imports beyond stdlib |
|---|---|---|
| `ids.py` | stable wire ids: `read_svg_wire_ids`, `carry_ids`, `finish_ids` (geometry match of a new wire to an earlier one: overlap of at least half of the shorter wire within 0.35 mm, longest overlap first; ids never reused). Called by `pipeline.generate_pattern` after `pattern.generate_pattern`, which knows nothing about ids | numpy, shapely, svgpathtools |
| `design.py` | the design graph, derived from a Pattern: `build_design(pattern) -> Design` (cells `c001`, walls `x001`, junctions `j001`), `walls_of`, `cells_of`, `neighbours`, `would_merge`, `euler`, `to_dict` / `from_dict`. A view; the Pattern is still the source of truth | numpy, shapely |
| `project.py` | project packages: `Layout` (flat or `projects/NAME/`), `record` (writes project.json after a command), `register_artifact` (the hook for extra files), `make_zip`, `list_projects` | none |

`model.py` now also derives the three frames from the card and wire by intent
(`derive_frames`: outer on the perimeter, middle by inset, window as a rectangle) and records
each frame's role in `Pattern.frame_defs` / `pattern.json`.

### Mapping to the target services

See [docs/ROADMAP.md](docs/ROADMAP.md) for the platform direction. In short:

| Target service | Modules today |
|---|---|
| Pattern Analysis | `analysis`, `pattern`, `simplify`, `priority`, `geom` |
| Pattern Editing | none yet (hand-edit the SVG, then `from-svg`; `design` is the structure `edit.py` will work on) |
| Manufacturing Analysis | `review`, `scoring`, `heatmap`, `mfgreport`, `guide` |
| CAD Generation | `cad` + `cad/*.scad` + `cad/parts.json` |
| Package | `package`, `project`, `render` |

Rules the layout follows:

- Dependencies point downward only. `review` does not import `pattern`; both use `geom`.
- `analysis`, `pattern` and `review` do not print, do not touch the file system (apart from
  reading the input file when given a path) and do not modify their arguments.
- A problem the user can fix raises `model.CloisonneError`; nothing below `cli` calls
  `sys.exit`. The CLI prints the message and exits 1.
- `cad`, `doctor`, `cli`, `pipeline`, `package`, `model` import with the standard library
  alone, so `build` and `doctor` run before numpy and OpenCV are installed.

## 2. Data contracts (`model.py`)

Coordinates everywhere: millimetres, origin at the card's lower-left, X right, Y up, front
view. SVG files are the one exception (Y down, origin top-left).

| type | fields | JSON |
|---|---|---|
| `CardSpec` | `width`, `height`, `corner_r`, `window` `(x,y,w,h)`, `outer_inset`, `middle_inset`, `middle_radius`, `frames` `[[x,y,w,h,r],...]` (explicit override), `frame_defs` `[{role, rule, ..., rect}]`. `None` means "default"; `resolved(wire_t=)` fills them: frames are derived by intent (`model.derive_frames`: outer = perimeter, middle = inset, window = rect) | `to_dict` / `from_dict` |
| `WireSpec` | `thickness`, `slot_w`, `min_land`, `butt_gap` | `to_dict` / `from_dict` |
| `PatternParams` | `name`, `card`, `wire`, and every threshold: `tol`, `min_len`, `min_cell`, `snap`, `frame_snap`, `min_gap`, `parallel_frac`, `through_angle`, `max_points`, `smooth`, `min_radius`, `kink_angle`, `pin_d`, `pin_angle`, `pin_spacing`, `max_pins`, `pin_offset_cap`, `straight_dev`; raster only: `art_box`, `margin`, `threshold`, `despeckle` | `to_dict` / `from_dict` |
| `RawGeometry` | `polylines` (Nx2 arrays), `source`, `notes`, `warnings`, `dropped`, `frame_snap_hint`, `card_size` and `frames` (SVG route), `art_box`, `art_box_auto`, `mm_per_px`, `image` (crop + extent for the preview) | in memory only |
| `Pattern` | `name`, `params` (effective), `frames`, `wires`, `wires_scad`, `pins`, `dropped` `[{kind, pts, why, at}]`, `snapped`, `notes`, `warnings`, `stats`, `source` | `to_dict` / `from_dict` -> `pattern.json` |
| `Pattern` ids (M1) | `wire_ids[i]` = persistent id of `wires[i]` (`w001`...), `next_wire_id` (counter, never reused), `frame_ids` (derived from the roles: `f_outer`, `f_middle`, `f_window`). `wire_no(i)` / `wire_label(i)` give the number shown to people. Internal code still indexes wires by list position; review / scoring dicts carry `id` (position), `wire_id` and `no` | `to_dict` / `from_dict` |
| `Review` | `cells`, `min_gap`, `min_gap_at`, `lands`, `close_len`, `open_ends`, `kinks`, `crossings`, `wires` (cut list + per-wire difficulty), `difficulty`, `totals` | `to_dict` -> `report.json` |

`PatternParams` exposes flat read-only views (`P.wire_t`, `P.slot_w`, `P.window`, `P.frames`,
`P.card_size`, ...) so geometry code reads one object; values are set on `.card` / `.wire`.

`Pattern.stats` keys: `drawn_len`, `kept_len`, `kept_pct`, `tol_used`, `crossings_split`,
`self_splits`, `merged_junctions`, `collapsed`, `nudged`, `pin_cands`, `pin_skipped`.

`Pattern.from_dict(json)` is enough to regenerate `pattern_data.scad`, both SVGs, the review
and both text reports: a stored `pattern.json` is the whole design (tested in
`tests/test_cad.py`).

Fixed external interface, unchanged: `pattern_data.scad` (`pattern_name`, `pat_card_w`,
`pat_card_h`, `frame_rects`, `wires`, `pins`).

`manifest.json`:

```
{ "schema": 1, "kind": "cloisonne-manufacturing-package", "generator": "cloisonne 2.0.0",
  "name": "...", "source": "trace of x.png  art-box ...",
  "parameters": PatternParams.to_dict(),        # the effective ones
  "options": {"laser": false},
  "summary": {"wires", "art_wire_mm", "kept_pct", "dropped", "kinks", "pins", "art_cells",
              "thin_lands", "crossings", "difficulty", "warnings"},
  "artifacts": [ {"file", "in_package", "role", "media_type", "description", "bytes", "sha256"}, ... ],
  "build": {"openscad", "version", "ok", "failed": []}      # after cmp.py build
}
```

### `project.json` (schema 1, one per `projects/NAME/`, replaces manifest.json there)

```
{ "schema": 1, "kind": "cloisonne-project", "name": "...", "created": "ISO UTC", "updated": "ISO UTC",
  "generator": "cloisonne 2.0.0",
  "input": {"file": "source/art.png", "kind": "image" | "svg" | "demo"},
  "parameters": PatternParams.to_dict(),          # effective; priority_mask relative or a file name
  "frames": [{"id": "f_outer", "role": "outer", "rule": "perimeter", "rect": [x, y, w, h, r]}, ...],
  "summary": {same keys as manifest "summary"},
  "options": {"laser": false},
  "edits": [],                                    # reserved for M3 edit operations
  "history": [{"n", "at", "command", "tool", "input", "wires", "verdict", ("built", "build_ok", "note")}, ...],
  "build": {"openscad": "openscad", "version", "ok", "failed": []},      # file name only, never a path
  "files": [{"role", "path", "sha256", "bytes", "description", ("part"), ("registered": true)}, ...] }
```

All paths are relative to the project folder, with forward slashes; no absolute path is ever stored.
`files` is rebuilt after every command by scanning the layout (roles as for manifest artifacts, STLs
with their `part`), keeping files added with `project.register_artifact(root, src, subdir, role,
description)`; `source/` files are always listed. Folder of each generated file: `project.SUBDIR`.
Everything that writes a file asks a `project.Layout` (flat for `--out`, project for `--project`).

Roles: `pattern-editable`, `print-template`, `laser`, `cad-interface`, `preview`,
`report-text`, `cut-list-text`, `report-data`, `pattern-data`, `design-graph`, `stl` (with `part`). An STL
written outside the package folder (the default `stl/`; in a project `stls/` is inside) is listed by absolute path with
`in_package: false`; `make_zip` puts it under `stl/` in the archive.

## 3. CAD build

`cad/parts.json` is the part list. Each entry:

```
{"name": "pin_jig_printed_pins", "scad": "pin_jig.scad", "pattern_dependent": true,
 "defines": {"pin_mode": "printed"}, "default": true, "group": "optional", "what": "..."}
```

`name` is the STL base name and the `--only` name. `default: false` parts are built only with
`--all` or `--only`. `defines` values are JSON (string, number, bool, list) and are converted
to OpenSCAD literals by `cad.scad_literal`.

For each part `cad.build` writes a wrapper into `<stl-dir>/_build/` and runs
`[openscad, "-o", ABS_STL, ABS_WRAPPER]` as an argument list:

```
include <ABS/cad/pin_jig.scad>                       // fixture: includes config.scad and cad/pattern_data.scad itself
include <ABS/projects/NAME/manufacturing/pattern_data.scad>   // only for pattern_dependent parts
pin_mode = "printed";                                // defines
echo(str("cmp-build pattern=", pattern_name));       // proof the pattern was read
```

OpenSCAD lets a later assignment replace an earlier one in the same scope and applies it from
the point of the first assignment, so the pattern's values and the defines are in force before
any geometry is evaluated. This has the same effect as `-D`, without any value passing through
a command line. Paths are absolute with forward slashes.

Conventions a fixture file must keep:

1. `include <config.scad>` and, if it uses the pattern, `include <pattern_data.scad>` with
   bare relative names. That is what makes the file open directly in the OpenSCAD GUI
   (it then shows `cad/pattern_data.scad`). No fixture file was changed for the driver.
2. Anything a `defines` entry or the pattern replaces must be a plain top-level assignment in
   the fixture, `config.scad` or `pattern_data.scad`.
3. One part = the top-level geometry of one fixture file (plus defines).

A part counts as built only if OpenSCAD exits 0, prints no `ERROR` / "Can't open include
file", the STL exists and is not empty, and (pattern parts) the echo line names the pattern.
The old STL is deleted first so a stale file cannot pass.

## 4. What a service would call

| step | call | notes |
|---|---|---|
| upload | `analysis.load_image(bytes)` then `pipeline.analyse(img, params)` | `params = PatternParams.from_dict(request_json)`; `CloisonneError` = bad input |
| upload (SVG) | `pipeline.load_svg(bytes)` | same `RawGeometry` type |
| pattern | `pipeline.generate_pattern(raw, params)` | pure; store `pattern.to_dict()` |
| review | `pipeline.review(pattern)` | pure; return `review.to_dict()` |
| preview | `render.master_svg(pattern)` (text, fast) or `pipeline.render(pattern, review, dir, image=raw.image)` | `preview.png` is the slow one (matplotlib) |
| edit / re-run | `Pattern.from_dict(stored)` -> `review` -> `render`; or new params -> `generate_pattern(raw, params)` | analysis need not be repeated if `raw` is kept |
| package | `pipeline.cad(pattern, dir, build=True, stl_dir=dir/'stl')`, then `pipeline.package(pattern, review, dir, build_report=..., make_zip=True)` | an STL takes from a second to minutes (point count); run as a background job |
| download | serve `<dir>/<name>_package.zip`, or single files by `manifest["artifacts"]` | `sha256` and `bytes` are in the manifest |
| all at once | `pipeline.run(src, params, dir, build_stl=True, make_zip=True)` | returns `PipelineResult` |

## 5. What is still CLI-shaped

- `preview.png` is only written to a path (`render.write_preview`). The matplotlib branch
  would take a file object unchanged; the OpenCV fallback would need a small edit.
- `RawGeometry` has no `to_dict`. To re-run generation with new parameters without repeating
  analysis, a service must keep the object in memory or pickle it (`image` holds the crop).
- `cad.build` is synchronous, sequential, and reports progress through a `progress(str)`
  callback. A job queue should call it once per part (`only=[name]`) to get per-part status.
- `cad.ROOT` / `CAD_DIR` / `STL_DIR` / `PATTERNS_DIR` are module constants derived from the
  install location. `build(cad_dir=..., stl_dir=..., build_dir=...)` overrides all of them, but
  `resolve_pattern_file` and `package.add_build` (part descriptions) still read the defaults.
- Error messages are written for a terminal: they begin with `error:` and name CLI options
  (`--art-box`, `--openscad`).
- `demo.demo_checks` prints. It is a regression tool, not a service function.
- `report_text` / `cut_list_text` are English plain text with fixed column widths.
- Some notes and warnings inside `Pattern` are sentences, not codes. A UI that wants to
  localise or link them needs structured codes (e.g. `{"code": "low_resolution", "px_per_mm": 9.8}`).

## 6. What multi-user hosting would need (not built)

- **Isolation of work directories.** One directory per job, never the install's `projects/`
  and `stl/`. Wrapper names in `_build/` are `<pattern>_<part>.scad`, so two jobs with the same
  pattern name must not share a `stl_dir`.
- **Untrusted input.** Limit upload size and pixel count before `load_image` (the skeleton
  pass is O(pixels) in memory and Python-loop time). Parse SVG with a hardened parser
  (`xml.etree` is not a hardened parser). `sanitize_name` already restricts names; `scad_path` refuses paths OpenSCAD
  cannot include.
- **OpenSCAD as a sandboxed worker.** It executes `.scad` code. Today the only user-derived
  content that reaches it is numbers and a sanitised name inside `pattern_data.scad`, written
  by `cad.pattern_scad`; keep it that way (never accept an uploaded `.scad`). Run it with a
  time limit (`timeout=`), a memory limit and no network.
- **Time limits on generation.** `generate_pattern` has loop caps but no wall-clock limit; it
  gets slow on dense drawings. Run it in a worker process that can be killed.
- **Concurrency.** The stages keep no global state, so processes are safe. Threads are not:
  matplotlib's pyplot interface (used in `write_preview`) is not thread-safe.
- **Storage and identity.** Job ids, ownership, retention and quotas; `manifest.json` paths
  must stay relative (`in_package: true`), so build with `stl_dir` inside the job directory.
- **Versioning.** `schema: 1` is in `pattern.json`, `report.json` and `manifest.json`;
  `from_dict` ignores unknown keys but has no migration step.
- **Determinism.** Text, SVG and SCAD outputs are byte-stable for the same input and library
  versions. OpenSCAD writes STL facets in a varying order, so STL checksums differ between
  runs of the same pattern.

## 7. Tests

- `tests/regress.sh [BASE] [NEW]` runs seven reference commands (demo, three QA images with
  their art boxes, inverted + `--laser --smooth`, auto art box, SVG round trip) and compares
  `pattern_data.scad`, `master_pattern.svg`, `cut_list.txt`, `report.txt`,
  `template_print.svg`, `laser_blank.svg`, `preview.png` and stdout byte for byte against
  baselines made with the same commands by a known-good version.
- `tests/test_cad.py` needs neither OpenSCAD nor Windows: it drives `find_openscad` through
  every Windows branch with a fake file system and a fake `winreg`, and checks wrappers,
  `parts.json` loading and the `pattern.json` round trip.
- `python tools/cmp.py demo --out DIR` runs the 16 built-in regression checks.
- `python cad/verify.py NAME [PATTERN_DIR]` probes the built STLs (needs trimesh).
