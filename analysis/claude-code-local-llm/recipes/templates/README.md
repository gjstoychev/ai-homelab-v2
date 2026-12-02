# Chat templates for llama.cpp

Full Claude Code sends one system message after the first user turn (its environment section). The chat templates
inside these Qwen GGUFs accept a system message only at the start and refuse the whole request ("System message must
be at the beginning"), so on llama.cpp every request of the full client failed. vLLM's template for the same model
family renders such a message in place; Basalt and Strata turn it into a user turn in place.

These two files are the GGUFs' own templates with one line changed: a later system message is rendered in place as a
system turn, as vLLM's template does. Every prompt the original template accepts renders byte for byte the same
(checked with llama-server's `/apply-template` on the original, the same text as a file, and the patched file).

| File | GGUF | Changed line | Profiles |
|---|---|---|---|
| `bonsai25-27b-midsystem.jinja` | `prism-ml/Ternary-Bonsai-2.5-27B-GGUF`, Q2_0 with MTP | 106 | f1, f2, f3 |
| `flashnext-gsq-rco-midsystem.jinja` | `ISTA-DASLab` Qwen3.8-Flash-Next GSQ-RCO IQ3_XXS GGUF | 110 | f8 |

The change, in both:

```diff
-            {{- raise_exception('System message must be at the beginning.') }}
+            {{- '<|im_start|>system\n' + content + '<|im_end|>\n' }}
```

Load with `llama-server --jinja --chat-template-file <file>` (the profiles' args in `../`).
