from __future__ import annotations

from typing import Iterable

from autoprompt_opt.optimize.calculator import Score


def select_low_score_cases(
    scores: Iterable[Score],
    bottom_p: float = 0.2,
    min_score_threshold: float | None = None,
    k: int | None = None,
) -> list[Score]:
    items = sorted(scores, key=lambda s: s.score)
    if min_score_threshold is not None:
        items = [s for s in items if s.score < min_score_threshold]
    if k is not None:
        return items[:k]
    n = max(1, int(len(items) * bottom_p)) if items else 0
    return items[:n]
