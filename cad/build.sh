#!/bin/sh
# Export the fixture STLs:  ./build.sh [PATTERN_DIR] [--stl-dir DIR] [--only PART ...] [--all] [--openscad PATH]
# With PATTERN_DIR the pattern parts are named stl/NAME_wire_set_jig.stl etc; without it the placeholder is used.
# All the work is done by tools/cmp.py (options: ./build.sh -h).
here="$(cd "$(dirname "$0")" && pwd)"
PY="${PYTHON:-python3}"; command -v "$PY" >/dev/null 2>&1 || PY=python
"$PY" "$here/../tools/cmp.py" build "$@" && exit 0
rc=$?; echo "Something went wrong. To check the setup run:  $PY \"$here/../tools/cmp.py\" doctor" >&2; exit $rc
