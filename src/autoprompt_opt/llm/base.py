from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Iterable, Mapping


@dataclass
class ChatMessage:
    role: str
    content: str


MessageLike = ChatMessage | Mapping[str, str]


@dataclass
class LLMResponse:
    content: str
    raw: Any
    usage: dict | None
    latency_ms: float | None
    model: str | None


class ChatModel(ABC):
    def __init__(self, model: str):
        self.model = model

    @abstractmethod
    def generate(self, messages: Iterable[MessageLike], **gen_kwargs: Any) -> LLMResponse:
        raise NotImplementedError
