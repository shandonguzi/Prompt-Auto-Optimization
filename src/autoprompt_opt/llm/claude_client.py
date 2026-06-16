from __future__ import annotations

from typing import Iterable

from autoprompt_opt.llm.base import ChatModel, LLMResponse, MessageLike
from autoprompt_opt.llm.registry import register_provider


@register_provider("claude")
def _factory(config: dict) -> ChatModel:
    return ClaudeClient(config)


class ClaudeClient(ChatModel):
    def __init__(self, config: dict):
        super().__init__(config.get("model", ""))
        self.config = config

    def generate(self, messages: Iterable[MessageLike], **gen_kwargs) -> LLMResponse:
        raise NotImplementedError(
            "Claude client is not implemented yet. "
            "Provide your own adapter or use an OpenAI-compatible gateway."
        )
