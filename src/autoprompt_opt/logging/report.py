from __future__ import annotations

from typing import Iterable

from autoprompt_opt.pipeline.evaluator import Metrics


def build_markdown_report(metrics_by_iter: Iterable[tuple[int, Metrics]]) -> str:
    lines = [
        "# 运行总结",
        "",
        "| 轮次 | 平均分 | 中位数 | P10 | P90 | 通过率 |",
        "|---|---|---|---|---|---|",
    ]
    for i, m in metrics_by_iter:
        lines.append(f"| {i} | {m.avg:.2f} | {m.median:.2f} | {m.p10:.2f} | {m.p90:.2f} | {m.pass_rate:.2f} |")
    return "\n".join(lines)
