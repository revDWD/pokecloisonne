#!/bin/sh
# One-command new card:  ./make_card.sh ART_IMAGE [NAME] [--art-box X0,Y0,X1,Y1] [--no-build] [--yes]
# Result: projects/NAME/ (project.json, svg/, previews/, reports/, manufacturing/, stls/)
# All the work is done by tools/cmp.py (options: ./make_card.sh -h).
here="$(cd "$(dirname "$0")" && pwd)"
PY="${PYTHON:-python3}"; command -v "$PY" >/dev/null 2>&1 || PY=python
"$PY" "$here/tools/cmp.py" make "$@" && exit 0
rc=$?; echo "Something went wrong. To check the setup run:  $PY \"$here/tools/cmp.py\" doctor" >&2; exit $rc
