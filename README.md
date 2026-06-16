# Prompt Auto Optimization (Python)

A framework to iteratively optimize prompts with a closed loop:
Predict -> Score -> Summarize Errors -> Improve -> Repeat.

## Quick Start

1. Prepare dataset (`csv` or `xlsx`) with required fields:
   - `Q`
   - `A`
   - optional `context` (JSON array), for multi-turn history, e.g.
     `[{"role":"user","content":"..."},{"role":"assistant","content":"..."}]`

2. Configure prompts and models in `configs/default.yaml` and `configs/providers/*.yaml`.
   - put the to-be-optimized system prompt directly in `prompts/target_prompt.md`
   - set `data.user_prompt_template` to render user input from row fields (e.g. include `{{Q}}`)
   - `data.append_context: true`: append `context` history before the current user message

3. Run:

```bash
python -m autoprompt_opt.cli --config configs/default.yaml
```

## Structure

- `src/autoprompt_opt/`: package source
- `prompts/`: prompt templates
- `configs/`: config files
- `runs/`: run outputs

## Notes

- The default LLM client is OpenAI-compatible.
- For Qwen via OpenAI-compatible gateway, set `base_url` and `model` in provider config.
- `openai_compat` supports per-model network options:
  - `proxy_url`: explicit proxy for this model only (e.g. `http://127.0.0.1:7890`)
  - `trust_env_proxy`: whether to read `HTTP_PROXY` / `HTTPS_PROXY` from env
  - `verify_ssl`: enable/disable TLS certificate verification
  - `ca_cert_path`: custom CA bundle path when `verify_ssl: true`
  - `base_url` accepts host, `/v1`, or full `/v1/chat/completions`
- For predictor no-think mode (Qwen OpenAI-compatible), you can set `no_think: true`
  in either provider config or only under `models.predictor` in run config.

Example (`configs/default.yaml`):

```yaml
models:
  predictor:
    provider: openai_compat
    config: configs/providers/qwen_local.yaml
    no_think: true
```

Provider examples:

```yaml
# local predictor: direct connect, no env proxy
base_url: http://10.10.10.10:11434
model_name: qwen2.5:7b
trust_env_proxy: false
```

```yaml
# external model: proxy + optional insecure TLS
base_url: https://api.example.com
model: gpt-5
api_key: ${OPENAI_API_KEY}
verify_ssl: false
trust_env_proxy: false
```
