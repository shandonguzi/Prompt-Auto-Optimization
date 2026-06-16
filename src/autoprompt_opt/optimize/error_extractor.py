from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from autoprompt_opt.llm.base import ChatMessage, ChatModel
from autoprompt_opt.prompt.schema import PromptTemplate


@dataclass
class ErrorSummary:
    content: str


def _build_messages(prompt: PromptTemplate, low_score_cases: str) -> list[ChatMessage]:
    system = prompt.render(low_score_cases=low_score_cases)
    return [
        ChatMessage(role="system", content=system),
        ChatMessage(role="user", content="请总结失败模式，尽量使用中文。"),
    ]


class ErrorExtractor:
    def __init__(self, model: ChatModel):
        self.model = model

    def run(self, prompt: PromptTemplate, low_score_cases: str) -> ErrorSummary:
        resp = self.model.generate(_build_messages(prompt, low_score_cases))
        return ErrorSummary(content=resp.content)
