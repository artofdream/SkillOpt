"""Helper for custom SkillOpt benchmarks: persist the per-item trajectory.

SkillOpt v0.2.0's shared reflection step (EnvAdapter.reflect ->
skillopt.gradient.reflect) reads ``<out_root>/predictions/<id>/conversation.json``
for every rollout result. A result whose file is missing or empty is skipped,
so if the rollout never writes it, training finds no trajectories and keeps no
edits, without raising an error. The v0.2.0 "Add a New Benchmark" guide and
``skillopt/envs/_template`` do not mention this file.

Call ``write_conversation`` once per item inside your rollout, before returning
the result dict.
"""
from __future__ import annotations

import json
import os
from pathlib import Path


def write_conversation(
    out_root: str | os.PathLike,
    item_id: str | int,
    *,
    system: str,
    user: str,
    prediction: str,
    evaluation: str = "",
) -> Path:
    """Write predictions/<item_id>/conversation.json (plus the target prompts).

    ``evaluation`` is an optional short text summary of the score / failed
    checks; it is appended as a system message so the analyst sees why the
    answer passed or failed.
    """
    pred_dir = Path(out_root) / "predictions" / str(item_id)
    pred_dir.mkdir(parents=True, exist_ok=True)
    conversation: list[dict] = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
        {"role": "assistant", "content": prediction},
    ]
    if evaluation:
        conversation.append({"role": "system", "content": "[EVALUATION RESULT]\n" + evaluation})
    path = pred_dir / "conversation.json"
    path.write_text(json.dumps(conversation, ensure_ascii=False, indent=2), encoding="utf-8")
    (pred_dir / "target_system_prompt.txt").write_text(system, encoding="utf-8")
    (pred_dir / "target_user_prompt.txt").write_text(user, encoding="utf-8")
    return path
