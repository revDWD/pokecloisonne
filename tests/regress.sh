#!/bin/sh
# Regression: run the nine reference commands and compare with baselines made by a known-good
# version (make them with: tests/regress.sh /tmp/base /tmp/base).
#   usage: python3 tests/test_priority.py  (writes tests/art);  tests/regress.sh [BASE_PREFIX] [NEW_PREFIX]
#   baselines live in ${BASE_PREFIX}_demo, _sailboat, ...  (default /tmp/base)
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
B="${1:-/tmp/base}"; N="${2:-/tmp/new}"
T="$ROOT/tools/cmp.py"; A="$ROOT/tests/art"
: > "${N}_stdout.txt"
run() { python3 "$T" "$@" >> "${N}_stdout.txt" 2>&1; echo "rc=$?" >> "${N}_stdout.txt"; }
run demo --out "${N}_demo"
run trace "$A/sailboat.jpg" --name sailboat --art-box 150,120,1250,960 --out "${N}_sailboat"
run trace "$A/teapot.jpg" --name teapot --art-box 60,50,700,540 --out "${N}_teapot"
run trace "$A/leafkin.png" --name leafkin --art-box 100,90,1900,1466 --out "${N}_leafkin"
run trace "$A/leafkin_inverted.png" --art-box full --out "${N}_inverted" --laser --smooth
run trace "$A/sailboat.jpg" --out "${N}_sailauto"
run from-svg "${B}_leafkin/master_pattern.svg" --out "${N}_leaf_rt" --name base_leafkin
# Rev 2 feature-priority art (tests/art is written by tests/test_priority.py)
C="$ROOT/tests/art"
run trace "$C/comet_bird_clutter.png" --name comet --art-box 80,120,1155,873 --out "${N}_comet"
run trace "$C/comet_bird_clutter.png" --name comet --art-box 80,120,1155,873 --out "${N}_cometkeep" \
    --keep "260,433,530,740;665,170,913,357;819,340,904,428" --ignore 80,120,331,317
bad=0
for d in demo sailboat teapot leafkin inverted sailauto leaf_rt comet cometkeep; do
  for f in pattern_data.scad master_pattern.svg cut_list.txt report.txt template_print.svg laser_blank.svg preview.png demo_outline.png; do
    [ -f "${B}_$d/$f" ] || continue
    if cmp -s "${B}_$d/$f" "${N}_$d/$f"; then echo "identical  $d/$f"; else echo "DIFFERENT  $d/$f"; bad=1; fi
  done
done
if cmp -s "${B}_stdout.txt" "${N}_stdout.txt"; then echo "identical  stdout of all nine commands"; else echo "DIFFERENT  stdout"; bad=1; fi
[ $bad = 0 ] && echo "REGRESSION: ALL IDENTICAL" || echo "REGRESSION: DIFFERENCES FOUND"
exit $bad
