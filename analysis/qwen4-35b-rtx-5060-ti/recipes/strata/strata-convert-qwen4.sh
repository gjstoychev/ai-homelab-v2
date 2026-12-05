#!/usr/bin/env bash
# Make the files Strata's Qwen4 engine reads from Unsloth's GGUF, with the tag's own tools (docs/QWEN4_35B.md sections
# 2, 3, 9) in the build's venv. Nothing is downloaded; each step is skipped when its output exists.
#   trunk40.gguf        the 40-block trunk view of UD-Q4_K_XL shard 1 (byte-exact slices, the in-file MTP block cut off)
#   pack/               iq_pack.py --compat-bf16 (the small projections as BF16, the tokenizer)
#   mtp/rt              the MTP sidecar (MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf from the same repository) as Strata's drafter
#   expert-profile.bin  a uniform 40 x 256 expert ranking (make_profile.py --no-base)
# The n-gram table stays in shard 2 and is read from there (--ple-gguf in the server config).
#
#   STRATA=~/strata/v0.2.28-q4lite GGUF_DIR=~/models/qwen4-35b-a3b-ud-q4kxl-85a5118 \
#   MTP_GGUF=~/models/qwen4-35b-a3b-mtp-q8_0-85a5118/mtp-Qwen4-35B-A3B-Q8_0.gguf \
#   OUT=~/models/qwen4-35b-a3b-strata-85a5118 strata-convert-qwen4.sh
set -euo pipefail
S=${STRATA:-$HOME/strata/v0.2.28-q4lite}
G=${GGUF_DIR:?the directory with Qwen4-35B-A3B-UD-Q4_K_XL-0000{1,2}-of-00002.gguf}
MTP=${MTP_GGUF:?the path of mtp-Qwen4-35B-A3B-Q8_0.gguf}
O=${OUT:?the output directory}
py=$S/src/terminal/.venv/bin/python
[[ -x $py ]] || { echo "no $py: build first (strata-build-q4lite.sh)" >&2; exit 1; }
mkdir -p "$O"
cd "$S/src/terminal"
t() { local s; s=$(date +%s); "$@"; echo "   $(( $(date +%s) - s )) s"; }
[[ -s $O/trunk40.gguf ]] || { echo "== trunk view"; t "$py" tools/qwen4_split_gguf.py --gguf "$G/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf" --out "$O/trunk40.gguf"; }
[[ -d $O/pack ]] || { echo "== pack"; t "$py" tools/iq_pack.py --gguf "$O/trunk40.gguf" --out "$O/pack" --compat-bf16; }
[[ -d $O/mtp/rt ]] || { echo "== MTP runtime"; t "$py" tools/mtp_qwen4_rt.py --gguf "$MTP" --out "$O/mtp/rt"; }
[[ -s $O/expert-profile.bin ]] || { echo "== expert profile"; t "$py" tools/make_profile.py --no-base --n-layer 40 --n-expert 256 --out "$O/expert-profile.bin"; }
du -sh "$O"/*
