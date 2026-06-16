from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import logging
from dataclasses import dataclass
from typing import Iterable

from autoprompt_opt.dataio.schema import DataRow
from autoprompt_opt.llm.base import ChatMessage, ChatModel
from autoprompt_opt.prompt.schema import PromptTemplate
from autoprompt_opt.utils.progress import format_progress


@dataclass
class Score:
    id: str | None
    score: float
    reasons: list[str]
    error_type: str
    raw: dict


def _extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("{") and text.endswith("}"):
        return json.loads(text)
    # best-effort extraction
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(text[start : end + 1])
    raise json.JSONDecodeError("No JSON found", text, 0)


def _build_messages(prompt: PromptTemplate, row: DataRow, prediction: str) -> list[ChatMessage]:
    system = prompt.render(
        system_prompt=row.system_prompt,
        context=json.dumps(row.context, ensure_ascii=False),
        user_prompt=row.user_prompt,
        answer=row.answer,
        prediction=prediction,
    )
    return [
        ChatMessage(role="system", content=system),
        ChatMessage(role="user", content="请仅返回 JSON。"),
    ]


class Calculator:
    def __init__(
        self,
        model: ChatModel,
        retry_times: int = 2,
        logger: logging.Logger | None = None,
        max_concurrency: int = 4,
    ):
        self.model = model
        self.retry_times = retry_times
        self.logger = logger
        self.max_concurrency = max(1, int(max_concurrency))

    def _score_one(self, row: DataRow, pred: str, prompt: PromptTemplate, idx: int) -> Score:
        raw = None
        attempts = self.retry_times + 1
        for attempt in range(1, attempts + 1):
            resp = self.model.generate(_build_messages(prompt, row, pred))
            try:
                raw = _extract_json(resp.content)
                break
            except json.JSONDecodeError:
                if self.logger:
                    case_id = row.id or str(idx)
                    self.logger.warning(
                        "评分器：JSON 解析失败 case=%s attempt=%d/%d",
                        case_id,
                        attempt,
                        attempts,
                    )
                raw = None
                continue

        if raw is None:
            if self.logger:
                case_id = row.id or str(idx)
                self.logger.warning("评分器：使用兜底分数 0 case=%s", case_id)
            raw = {"score": 0, "reasons": ["invalid_json"], "error_type": "format"}

        return Score(
            id=row.id,
            score=float(raw.get("score", 0)),
            reasons=list(raw.get("reasons", [])),
            error_type=str(raw.get("error_type", "unknown")),
            raw=raw,
        )

    def run(
        self,
        data: Iterable[DataRow],
        predictions: Iterable[str],
        prompt: PromptTemplate,
    ) -> list[Score]:
        data_list = list(data)
        pred_list = list(predictions)
        total = min(len(data_list), len(pred_list))

        if self.logger:
            self.logger.info("评分器：开始评分，共 %d 条样本", total)
            if len(data_list) != len(pred_list):
                self.logger.warning(
                    "评分器：数据与预测长度不一致 data=%d predictions=%d，按前 %d 对处理",
                    len(data_list),
                    len(pred_list),
                    total,
                )
        if total == 0:
            return []

        workers = min(self.max_concurrency, total)
        if self.logger:
            self.logger.info("评分器：并发数=%d", workers)

        outputs: list[Score | None] = [None] * total
        pairs = list(zip(data_list[:total], pred_list[:total]))
        with ThreadPoolExecutor(max_workers=workers) as executor:
            future_to_meta = {
                executor.submit(self._score_one, row, pred, prompt, idx): (idx, row.id)
                for idx, (row, pred) in enumerate(pairs, start=1)
            }
            for done_count, future in enumerate(as_completed(future_to_meta), start=1):
                idx, row_id = future_to_meta[future]
                try:
                    outputs[idx - 1] = future.result()
                except Exception:
                    case_id = row_id or str(idx)
                    if self.logger:
                        self.logger.exception("评分器：样本评分失败 case=%s", case_id)
                    raise
                if self.logger:
                    case_id = row_id or str(idx)
                    self.logger.info("评分器：%s case=%s", format_progress(done_count, total), case_id)

        merged_outputs = [item for item in outputs if item is not None]
        if self.logger:
            self.logger.info("评分器：评分完成，共 %d 条样本", len(merged_outputs))
        return merged_outputs
