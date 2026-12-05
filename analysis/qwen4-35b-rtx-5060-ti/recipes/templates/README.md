# Chat template for Qwen4-35B-A3B on llama.cpp

Qwen4 knows four thinking efforts: `xhigh`, `high` (its default), `low` and `off`. There is no `medium`, which is what
most agent clients send by default. The chat template inside Unsloth's GGUF lists the supported levels, and
llama-server answers a request with `reasoning_effort: medium` with HTTP 400 ("not supported by the chat template,
supported levels: low, high, xhigh"). The same template also raises "Conflicting thinking settings" when a request
carries `enable_thinking: false` together with an effort, which is what an alias with thinking off sends when the
client adds its effort on top.

`qwen4-35b-medium-high.jinja` is the GGUF's own template (`unsloth/Qwen4-35B-A3B-GGUF` at revision `85a51187`,
UD-Q4_K_XL, read from the file's `tokenizer.chat_template`) with two changes:

```diff
@@ line 99: medium renders as high
+{%- if reasoning_effort == 'medium' -%}
+    {%- set reasoning_effort = 'high' -%}
+{%- endif -%}
@@ old lines 110-112: enable_thinking=false wins over an effort instead of raising
-    {%- if reasoning_effort is not none and reasoning_effort != 'off' -%}
-        {{- raise_exception('Conflicting thinking settings: enable_thinking=false with reasoning_effort=' ~ reasoning_effort ~ '.') -}}
-    {%- endif -%}
```

Every other prompt renders as before. A system message later in the conversation (Claude Code sends one after the
first turn) is already rendered in place by this template; unlike the Qwen3.8 and Bonsai GGUFs, it needs no fix for
that.

Load with `llama-server --jinja --chat-template-file qwen4-35b-medium-high.jinja` (profile f9's arguments in
`../f9-single-qwen4-35b-llamacpp-262k/`). A new GGUF revision needs its template extracted again and the change redone.

vLLM and Strata do not read this file. vLLM answers `medium` with HTTP 400 too, and its Rust frontend also rejects
`off`, so profile f10 drops the effort in LiteLLM (`../litellm-drop-effort.yaml`). Strata's server maps the efforts
itself (medium → high, max → xhigh, off → thinking off), so f11 and f12 need neither.
