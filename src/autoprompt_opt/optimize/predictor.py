from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
from dataclasses import dataclass
from typing import Iterable

from autoprompt_opt.dataio.schema import DataRow
from autoprompt_opt.llm.base import ChatModel
from autoprompt_opt.prompt.schema import PromptTemplate
from autoprompt_opt.utils.progress import format_progress


@dataclass
class Prediction:
    id: str | None
    system_prompt: str
    user_prompt: str
    prediction: str
    usage: dict | None
    latency_ms: float | None


def _build_messages(
    prompt: PromptTemplate,
    row: DataRow,
    append_context: bool = False,
) -> list[dict[str, str]]:
    system_context = prompt.content.strip()
    messages: list[dict[str, str]] = [
        {"role": "system", "content": system_context},
    ]
    if append_context and row.context:
        messages.extend(row.context)
    messages.append({"role": "user", "content": row.user_prompt})
    return messages


class Predictor:
    def __init__(
        self,
        model: ChatModel,
        append_context: bool = False,
        logger: logging.Logger | None = None,
        max_concurrency: int = 4,
    ):
        self.model = model
        self.append_context = append_context
        self.logger = logger
        self.max_concurrency = max(1, int(max_concurrency))

    def _predict_one(self, row: DataRow, prompt: PromptTemplate) -> Prediction:
        messages = _build_messages(prompt, row, append_context=self.append_context)
        resp = self.model.generate(messages)
        return Prediction(
            id=row.id,
            system_prompt=messages[0]["content"],
            user_prompt=row.user_prompt,
            prediction=resp.content,
            usage=resp.usage,
            latency_ms=resp.latency_ms,
        )

    def run(self, data: Iterable[DataRow], prompt: PromptTemplate) -> list[Prediction]:
        data_list = list(data)
        total = len(data_list)
        if self.logger:
            self.logger.info("预测器：开始推理，共 %d 条样本", total)
        if total == 0:
            return []

        workers = min(self.max_concurrency, total)
        if self.logger:
            self.logger.info("预测器：并发数=%d", workers)

        outputs: list[Prediction | None] = [None] * total
        with ThreadPoolExecutor(max_workers=workers) as executor:
            future_to_meta = {
                executor.submit(self._predict_one, row, prompt): (idx, row.id)
                for idx, row in enumerate(data_list, start=1)
            }
            for done_count, future in enumerate(as_completed(future_to_meta), start=1):
                idx, row_id = future_to_meta[future]
                try:
                    outputs[idx - 1] = future.result()
                except Exception:
                    case_id = row_id or str(idx)
                    if self.logger:
                        self.logger.exception("预测器：样本推理失败 case=%s", case_id)
                    raise
                if self.logger:
                    case_id = row_id or str(idx)
                    self.logger.info("预测器：%s case=%s", format_progress(done_count, total), case_id)

        merged_outputs = [item for item in outputs if item is not None]
        if self.logger:
            self.logger.info("预测器：推理完成，共 %d 条样本", len(merged_outputs))
        return merged_outputs
