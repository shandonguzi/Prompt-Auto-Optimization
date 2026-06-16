from dataclasses import dataclass
from typing import Any


@dataclass
class PromptTemplate:
    name: str
    version: str
    content: str
    metadata: dict[str, Any]

    def render(self, **kwargs: Any) -> str:
        text = self.content
        for key, value in kwargs.items():
            text = text.replace(f"{{{{{key}}}}}", str(value))
        return text
