from dataclasses import dataclass, field
from typing import Any


@dataclass
class DataRow:
    system_prompt: str
    user_prompt: str
    answer: str
    context: list[dict[str, str]] = field(default_factory=list)
    id: str | None = None
    tags: str | None = None
    meta: dict[str, Any] | None = None
