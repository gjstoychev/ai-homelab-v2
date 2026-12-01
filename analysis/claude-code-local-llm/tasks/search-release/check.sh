# Ground truth after the run: GitHub's latest release of ggml-org/llama.cpp.
curl -fsS -m 15 https://api.github.com/repos/ggml-org/llama.cpp/releases/latest | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["tag_name"], d["published_at"], d["html_url"])'
