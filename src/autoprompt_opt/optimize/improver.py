from __future__ import annotations

from dataclasses import dataclass

from autoprompt_opt.llm.base import ChatMessage, ChatModel
from autoprompt_opt.prompt.schema import PromptTemplate


@dataclass
class ImprovedPrompt:
    content: str
    extracted_prompt: str


def _build_messages(prompt: PromptTemplate, current_prompt: str, error_summary: str) -> list[ChatMessage]:
    system = prompt.render(current_prompt=current_prompt, error_summary=error_summary)
    return [
        ChatMessage(role="system", content=system),
        ChatMessage(role="user", content="请返回优化后的 Prompt，尽量使用中文。"),
    ]


def _extract_improved_prompt(text: str) -> str:
    markers = ("Improved Prompt", "改进后的 Prompt", "改进后 Prompt", "优化后 Prompt")
    for marker in markers:
        if marker in text:
            after = text.split(marker, 1)[1]
            # Drop leading punctuation and newlines
            return after.lstrip("#\n :：").strip()
    return text.strip()


class Improver:
    def __init__(self, model: ChatModel):
        self.model = model

    def run(self, prompt: PromptTemplate, current_prompt: str, error_summary: str) -> ImprovedPrompt:
        resp = self.model.generate(_build_messages(prompt, current_prompt, error_summary))
        extracted = _extract_improved_prompt(resp.content)
        return ImprovedPrompt(content=resp.content, extracted_prompt=extracted)
