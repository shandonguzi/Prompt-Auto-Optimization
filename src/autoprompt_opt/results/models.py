from dataclasses import dataclass

from autoprompt_opt.pipeline.evaluator import Metrics


@dataclass
class IterationResult:
    iter_idx: int
    metrics: Metrics
    prompt_version: str


@dataclass
class RunSummary:
    best_version: str
    best_iter: int
