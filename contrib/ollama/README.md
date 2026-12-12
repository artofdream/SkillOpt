# contrib/ollama: run SkillOpt v0.2.0 against a local Ollama

These files come from a local, offline SkillOpt trial on v0.2.0 (commit
`e4ea6a67`) with Ollama. They fix two problems found in that trial. Nothing in
`skillopt/` or `scripts/` is changed, so `main` can stay a clean mirror of
upstream.

| File | Purpose |
| --- | --- |
| `proxy.py` | OpenAI-chat to Ollama native `/api/chat` shim that sets `num_ctx` and turns thinking off |
| `conversation.py` | Helper that writes the `predictions/<id>/conversation.json` file reflection needs |
| `Dockerfile` | Generic image (python:3.12-slim, non-root) that installs SkillOpt and starts the shim |
| `entry.sh` | Container entrypoint: starts the shim, then runs `scripts/train.py` or `scripts/eval_only.py` |

No datasets, scorers or skills are included here; bring your own benchmark.

## Issue 1: Ollama's OpenAI-compatible endpoint ignores `num_ctx`

SkillOpt talks to local models through its `qwen_chat` backend, which uses the
OpenAI-compatible `/v1/chat/completions` API. Ollama serves that API, but its
`/v1` endpoint ignores the context length, so requests run with Ollama's
default context and long prompts can be silently truncated.

`proxy.py` listens on `127.0.0.1:8000` and forwards each
`/v1/chat/completions` call to Ollama's native `/api/chat`, adding
`options.num_ctx` (default 16384, `NUM_CTX`) and `"think": false`. It maps
`temperature` and `max_tokens`/`max_completion_tokens` (to `num_predict`),
passes `tools` through, and converts the reply back to the OpenAI response
shape, including usage counts. It uses only the Python standard library.

Point SkillOpt at the shim:

```yaml
model:
  backend: qwen_chat
  optimizer_backend: qwen_chat
  target_backend: qwen_chat
  optimizer: qwen3.5:9b
  target: qwen3.5:9b
  qwen_chat_base_url: http://127.0.0.1:8000/v1
```

Environment variables: `OLLAMA_URL` (default
`http://host.docker.internal:11434`), `NUM_CTX` (default `16384`),
`SHIM_HOST`/`SHIM_PORT`, and optional `PROXY_LOG` (a JSONL file with model,
token counts and timings only).

Without Docker, run `python contrib/ollama/proxy.py &` on the host and set
`OLLAMA_URL=http://127.0.0.1:11434`.

## Issue 2: custom benchmarks must write `predictions/<id>/conversation.json`

SkillOpt's shared reflection step (`EnvAdapter.reflect`, implemented in
`skillopt/gradient/reflect.py`) reads
`<rollout_dir>/predictions/<id>/conversation.json` for each rollout result and
silently skips any result whose file is missing or empty. In v0.2.0, the
"Add a New Benchmark" guide (`docs/guide/new-benchmark.md`) and
`skillopt/envs/_template/env_template.py` do not mention this file. A custom
benchmark written from those instructions therefore trains without error but
finds no trajectories, proposes no edits and keeps nothing. In the trial, the
first training run skipped every step with "0 edits" for this reason.

The fix is to write the file for every item during the rollout. The built-in
benchmarks (for example `skillopt/envs/docvqa/rollout.py`) already do this.
`conversation.py` provides a small helper:

```python
import sys
sys.path.insert(0, "contrib/ollama")
from conversation import write_conversation

def rollout_one(item, skill_content, out_root):
    prediction, _ = chat_target(system=skill_content, user=item["question"])
    hard, soft = score(item, prediction)
    write_conversation(
        out_root, item["id"],
        system=skill_content, user=item["question"], prediction=prediction,
        evaluation=f"hard={hard} soft={soft:.2f}",
    )
    return {"id": str(item["id"]), "hard": hard, "soft": soft,
            "predicted_answer": prediction, "task_description": item["question"]}
```

Keep item ids unique and safe as file names. To check, look for
`predictions/<id>/conversation.json` under the run's rollout directories after
the first step.

Upstream note: later upstream `main` documents this requirement in
`docs/guide/new-benchmark.md` (commit `f31bf8c`, "docs: sync documentation
with post-v0.2 changes"). This branch stays on v0.2.0.

## Docker

Build from the repository root:

```bash
docker build -f contrib/ollama/Dockerfile -t skillopt-ollama:0.2.0 --build-arg UID=$(id -u) .
```

Run, mounting your own benchmark code, config, data and output directory
(adjust the mounts to your layout). `host.docker.internal` lets the container
reach Ollama on the host:

```bash
docker run --rm --add-host host.docker.internal:host-gateway \
  -v "$PWD/my_bench:/bench:ro" -v "$PWD/out:/out" \
  skillopt-ollama:0.2.0 train --config /bench/config.yaml
```

The image does not include custom benchmark code. If your benchmark lives
outside `skillopt/envs`, register it the way your setup requires (the trial
used a small wrapper that added it to `_ENV_REGISTRY` in `scripts/train.py`).

The trial's original image also copied in its own benchmark and wrapper; this
version is generic and leaves those out.
