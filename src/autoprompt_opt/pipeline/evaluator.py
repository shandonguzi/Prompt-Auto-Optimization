from dataclasses import dataclass
import statistics
from typing import Iterable


@dataclass
class Metrics:
    avg: float
    median: float
    p10: float
    p90: float
    pass_rate: float


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    values = sorted(values)
    k = (len(values) - 1) * p
    f = int(k)
    c = min(f + 1, len(values) - 1)
    if f == c:
        return float(values[f])
    return float(values[f] + (values[c] - values[f]) * (k - f))


def compute_metrics(scores: Iterable[float], pass_score: float) -> Metrics:
    values = list(scores)
    if not values:
        return Metrics(0.0, 0.0, 0.0, 0.0, 0.0)
    avg = float(sum(values) / len(values))
    median = float(statistics.median(values))
    p10 = _percentile(values, 0.1)
    p90 = _percentile(values, 0.9)
    pass_rate = float(sum(1 for v in values if v >= pass_score) / len(values))
    return Metrics(avg=avg, median=median, p10=p10, p90=p90, pass_rate=pass_rate)
