#!/usr/bin/env bash
# Build Strata's image reader for Qwen4 (docs/QWEN4_35B.md section 10 of the tag: strata-vision, run on the CPU and kept
# resident by the server; the older reader fails on Qwen4's tokenizer). After strata-build-q4lite.sh; writes
# ~/strata/<tag>-q4lite/build-vision/bin/strata-vision.
#
#   strata-build-vision.sh [tag]      # default v0.2.28; STRATA_ROOT (default ~/strata)
set -euo pipefail
dir=${STRATA_ROOT:-$HOME/strata}/${1:-v0.2.28}-q4lite
[[ -d $dir/src/terminal/tools/vision ]] || { echo "no $dir/src: run strata-build-q4lite.sh first" >&2; exit 1; }
[[ ! -e $dir/build-vision ]] || { echo "$dir/build-vision exists; remove it to rebuild" >&2; exit 1; }
cmake -S "$dir/src/terminal/tools/vision" -B "$dir/build-vision" -G Ninja -DCMAKE_BUILD_TYPE=Release -DSTRATA_PORTABLE=OFF
cmake --build "$dir/build-vision" --target strata-vision -j "$(( $(nproc) / 2 ))"
ls -l "$dir/build-vision/bin/strata-vision"
