from __future__ import annotations

from typing import Any

from autoprompt_opt.prompt.schema import PromptTemplate
from autoprompt_opt.utils.config import load_yaml


def _parse_front_matter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---\n"):
        return {}, text
    parts = text.split("\n---\n", 1)
    if len(parts) != 2:
        return {}, text
    header = parts[0].replace("---\n", "")
    body = parts[1]
    metadata = load_yaml_from_string(header)
    return metadata, body


def load_yaml_from_string(text: str) -> dict[str, Any]:
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("pyyaml is required to parse prompt front matter") from exc
    return yaml.safe_load(text) or {}


def load_prompt(path: str) -> PromptTemplate:
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    metadata, body = _parse_front_matter(text)
    name = metadata.get("name", path)
    version = metadata.get("version", "v0")
    return PromptTemplate(name=name, version=version, content=body.strip(), metadata=metadata)
