#!/usr/bin/env bash
# Claude Code against a local model behind LiteLLM (its Anthropic endpoint, /v1/messages), nothing sent to Anthropic.
# Arguments pass through to claude. Tested with Claude Code 2.1.287, LiteLLM v1.111.0, vLLM v0.30.0, llama.cpp b12359,
# Basalt v0.5.7, Strata v0.2.21.
#
# What each setting is for (all found the hard way):
# - CLAUDE_CONFIG_DIR: sessions, settings and memory apart from your own ~/.claude and its login.
# - CLAUDE_CODE_MAX_CONTEXT_TOKENS=WINDOW: Claude Code does not know a local model's window, takes it as 200K and
#   compacts at about 172K whatever --autocompact says. Given the real window, it shows and sends the plain alias,
#   counts /context against the right window, and compacts about 29K below it (13K + the output limit).
# - CLAUDE_CODE_ATTRIBUTION_HEADER=0: a per-request hash in the system prompt would defeat the backend's prefix cache
#   behind LiteLLM's translation.
# - apiKeyHelper: Claude Code reads the key from a file itself, so it is not in the environment its shell inherits.
# - The ask rules: --permission-mode acceptEdits also runs rm, mv, cp in the working directory without asking.
# - WebSearch is a server-side tool of Anthropic's API: off; use a search MCP server (e.g. for SearXNG) instead.
# - On llama.cpp: Claude Code sends a system message after the first user turn, and the chat templates inside Qwen
#   GGUFs refuse it ("System message must be at the beginning"). Start llama-server with --chat-template-file and a
#   copy of the template that renders it in place (templates/ next to this file). vLLM, Basalt and Strata accept it.
# - The status line (claude-statusline.py next to this file): the model behind the alias, the engine's decode rate,
#   the backend's effort, and a context bar that fills up to where Claude Code compacts.
set -euo pipefail
export WINDOW="${WINDOW:-262144}"                # the backend's context window
export MODEL_LABEL="${MODEL_LABEL:-}"            # optional, for the status line: the model behind the alias
export EFFORT_LABEL="${EFFORT_LABEL:-}"          # optional, for the status line: the effort the backend runs at
export METRICS_URL="${METRICS_URL:-}"            # optional, for the status line's t/s: the engine's /metrics
export LLAMA_LOG="${LLAMA_LOG:-}"                # optional, the same for llama.cpp: its server log
KEY_FILE="${KEY_FILE:-$HOME/.config/litellm/claude-key.txt}"   # a LiteLLM virtual key, the key alone, mode 600

for v in $(compgen -e); do case $v in CLAUDE*|ANTHROPIC*) unset "$v" ;; esac; done
export CLAUDE_CONFIG_DIR="${CLAUDE_CONFIG_DIR_LOCAL:-$HOME/.local/state/claude-local}"
export ANTHROPIC_BASE_URL="${LITELLM_URL:-http://127.0.0.1:4000}"   # no /v1: Claude Code appends /v1/messages
export ANTHROPIC_MODEL=auto ANTHROPIC_DEFAULT_OPUS_MODEL=auto ANTHROPIC_DEFAULT_SONNET_MODEL=auto
export CLAUDE_CODE_SUBAGENT_MODEL=auto ANTHROPIC_DEFAULT_HAIKU_MODEL=fast   # background work: a fast alias
export CLAUDE_CODE_MAX_CONTEXT_TOKENS="$WINDOW"
export CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 DISABLE_AUTOUPDATER=1
export CLAUDE_CODE_ATTRIBUTION_HEADER=0 CLAUDE_CODE_MAX_OUTPUT_TOKENS=16384
mkdir -p "$CLAUDE_CONFIG_DIR"
here=$(cd "$(dirname "$0")" && pwd)
settings=$(python3 - "$KEY_FILE" "$here/claude-settings.example.json" "$here/claude-statusline.py" <<'PY'
import json, sys
s = json.load(open(sys.argv[2]))
s["apiKeyHelper"] = f"cat {sys.argv[1]}"
s["statusLine"] = {"type": "command", "command": f"python3 {sys.argv[3]}", "padding": 0}
print(json.dumps(s))
PY
)
exec claude --settings "$settings" --autocompact "$WINDOW" "$@"
