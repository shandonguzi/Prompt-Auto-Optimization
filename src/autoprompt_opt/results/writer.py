from __future__ import annotations

import csv
import os
import time
from typing import Iterable

from autoprompt_opt.optimize.calculator import Score
from autoprompt_opt.optimize.predictor import Prediction
from autoprompt_opt.utils.config import dump_yaml
from autoprompt_opt.utils.jsonl import write_jsonl


def init_run(output_dir: str, run_name: str | None = None) -> str:
    os.makedirs(output_dir, exist_ok=True)
    ts = time.strftime("%Y-%m-%d_%H%M%S")
    suffix = f"_{run_name}" if run_name else ""
    run_dir = os.path.join(output_dir, f"{ts}{suffix}")
    os.makedirs(run_dir, exist_ok=True)
    os.makedirs(os.path.join(run_dir, "prompts"), exist_ok=True)
    return run_dir


def write_config_snapshot(run_dir: str, config: dict) -> None:
    dump_yaml(os.path.join(run_dir, "config_snapshot.yaml"), config)


def write_prompt_version(run_dir: str, version: str, prompt_text: str) -> str:
    path = os.path.join(run_dir, "prompts", f"{version}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(prompt_text)
    return path


def write_iteration_outputs(
    run_dir: str,
    iter_idx: int,
    predictions: Iterable[Prediction],
    scores: Iterable[Score],
    low_score_cases: list[dict],
    error_summary: str,
    improved_prompt: str,
) -> str:
    iter_dir = os.path.join(run_dir, f"iter_{iter_idx:03d}")
    os.makedirs(iter_dir, exist_ok=True)

    preds_path = os.path.join(iter_dir, "predictions.jsonl")
    write_jsonl(preds_path, [p.__dict__ for p in predictions])

    scores_path = os.path.join(iter_dir, "scores.csv")
    _write_scores_csv(scores_path, scores)

    low_path = os.path.join(iter_dir, "low_score_cases.jsonl")
    write_jsonl(low_path, low_score_cases)

    with open(os.path.join(iter_dir, "error_summary.md"), "w", encoding="utf-8") as f:
        f.write(error_summary)

    with open(os.path.join(iter_dir, "improved_prompt.md"), "w", encoding="utf-8") as f:
        f.write(improved_prompt)

    return iter_dir


def _write_scores_csv(path: str, scores: Iterable[Score]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "score", "error_type", "reasons"])
        writer.writeheader()
        for s in scores:
            writer.writerow(
                {
                    "id": s.id,
                    "score": s.score,
                    "error_type": s.error_type,
                    "reasons": "|".join(s.reasons),
                }
            )
