#!/usr/bin/env bash
# Claude Code against a local model behind LiteLLM (its Anthropic endpoint, /v1/messages), nothing sent to Anthropic.
# Arguments pass through to claude. Tested with Claude Code 2.1.287, LiteLLM v1.111.0, vLLM v0.30.0.
#
# What each setting is for (all found the hard way):
# - CLAUDE_CONFIG_DIR: sessions, settings and memory apart from your own ~/.claude and its login.
# - The model name `auto[1m]`: Claude Code takes an unknown model's window as 200K and compacts at about 172K whatever
#   --autocompact says; with the 1M suffix --autocompact is the limit. LiteLLM still receives `auto`.
# - CLAUDE_CODE_ATTRIBUTION_HEADER=0: a per-request hash in the system prompt would defeat the backend's prefix cache
#   behind LiteLLM's translation to chat completions.
# - apiKeyHelper: Claude Code reads the key from a file itself, so it is not in the environment its shell inherits.
# - The ask rules: --permission-mode acceptEdits also runs rm, mv, cp in the working directory without asking.
# - WebSearch is a server-side tool of Anthropic's API: off; use a search MCP server (e.g. for SearXNG) instead.
# Not fixed here: with llama.cpp's chat templates for Qwen models, full Claude Code fails ("System message must be at
# the beginning"): its system prompt arrives as several system messages. vLLM, Basalt and Strata accept it; --bare works.
set -euo pipefail
WINDOW="${WINDOW:-262144}"                       # the backend's context window
KEY_FILE="${KEY_FILE:-$HOME/.config/litellm/claude-key.txt}"   # a LiteLLM virtual key, the key alone, mode 600

for v in $(compgen -e); do case $v in CLAUDE*|ANTHROPIC*) unset "$v" ;; esac; done
export CLAUDE_CONFIG_DIR="${CLAUDE_CONFIG_DIR_LOCAL:-$HOME/.local/state/claude-local}"
export ANTHROPIC_BASE_URL="${LITELLM_URL:-http://127.0.0.1:4000}"   # no /v1: Claude Code appends /v1/messages
export ANTHROPIC_MODEL='auto[1m]' ANTHROPIC_DEFAULT_OPUS_MODEL='auto[1m]' ANTHROPIC_DEFAULT_SONNET_MODEL='auto[1m]'
export CLAUDE_CODE_SUBAGENT_MODEL='auto[1m]' ANTHROPIC_DEFAULT_HAIKU_MODEL=fast   # background work: a fast alias
export CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 DISABLE_AUTOUPDATER=1
export CLAUDE_CODE_ATTRIBUTION_HEADER=0 CLAUDE_CODE_MAX_OUTPUT_TOKENS=16384
mkdir -p "$CLAUDE_CONFIG_DIR"
settings=$(python3 - "$KEY_FILE" "$(dirname "$0")/claude-settings.example.json" <<'PY'
import json, sys
s = json.load(open(sys.argv[2]))
s["apiKeyHelper"] = f"cat {sys.argv[1]}"
print(json.dumps(s))
PY
)
exec claude --settings "$settings" --autocompact "$WINDOW" "$@"
