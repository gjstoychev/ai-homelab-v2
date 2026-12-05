#!/usr/bin/env bash
# Build Strata with Qwen4-35B-A3B support: the engine compiled for the q4_lite geometry (Strata v0.2.26 and later; the
# tag's docs/QWEN4_35B.md: an engine is compiled for one model shape and refuses another). CUDA 13.0, RTX 50 (sm_120),
# Release, Ninja, tests off, half the cores; then the terminal's Python venv (the OpenAI-compatible server).
# Writes ~/strata/<tag>-q4lite/{src,build,build-info.txt}.
#
#   strata-build-q4lite.sh [tag]      # default v0.2.28; STRATA_ROOT (default ~/strata), CUDA (default /usr/local/cuda-13.0)
set -euo pipefail
tag=${1:-v0.2.28}
root=${STRATA_ROOT:-$HOME/strata}
dir=$root/$tag-q4lite
cuda=${CUDA:-/usr/local/cuda-13.0}
url=https://github.com/Niko1221/Strata.git

[[ -x $cuda/bin/nvcc ]] || { echo "missing $cuda/bin/nvcc" >&2; exit 1; }
[[ ! -e $dir/build ]] || { echo "$dir/build exists; remove it to rebuild" >&2; exit 1; }
if [[ -d $dir/src/.git ]]; then
  [[ $(git -C "$dir/src" describe --tags --exact-match 2>/dev/null) == "$tag" ]] || { echo "$dir/src is not at $tag; remove it" >&2; exit 1; }
else
  mkdir -p "$dir"
  git clone --quiet --filter=tree:0 --branch "$tag" "$url" "$dir/src"
fi
[[ -z $(git -C "$dir/src" status --porcelain) ]] || { echo "$dir/src has local changes" >&2; exit 1; }

cmake -G Ninja -S "$dir/src/engine" -B "$dir/build" \
  -DCMAKE_BUILD_TYPE=Release \
  -DGGML_CCACHE=OFF \
  -DSTRATA_ENABLE_CUDA=ON \
  -DSTRATA_BUILD_TESTS=OFF \
  -DSTRATA_Q6K_EXPERTS=ON \
  -DSTRATA_GEOMETRY=q4_lite \
  -DCMAKE_CUDA_ARCHITECTURES=120 \
  -DCMAKE_CUDA_COMPILER="$cuda/bin/nvcc" \
  -DCUDAToolkit_ROOT="$cuda"
start=$(date +%s)
cmake --build "$dir/build" --target strata -j "$(( $(nproc) / 2 ))"
build_s=$(( $(date +%s) - start ))

venv=$dir/src/terminal/.venv
python3 -m venv "$venv"
"$venv/bin/pip" install --quiet --require-virtualenv -r "$dir/src/terminal/requirements.txt"

exe=$dir/build/strata
set +e
{
  echo "== date";      date -u
  echo "== source";    git -C "$dir/src" describe --tags; git -C "$dir/src" rev-parse HEAD
  echo "== build";     echo "${build_s} s with -j $(( $(nproc) / 2 ))"
  echo "== toolchain"; "$cuda/bin/nvcc" --version | tail -n2; cmake --version | head -n1; gcc --version | head -n1
  echo "== cmake";     grep -E '^(CMAKE_BUILD_TYPE|CMAKE_CUDA_ARCHITECTURES|STRATA_[A-Z0-9_]*):' "$dir/build/CMakeCache.txt"
  echo "== version";   "$exe" --version 2>&1
} > "$dir/build-info.txt" 2>&1
set -e
tail -12 "$dir/build-info.txt"
echo "built $dir"
