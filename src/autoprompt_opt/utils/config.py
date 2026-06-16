import os
from typing import Any

try:
    import yaml
except ImportError as exc:  # pragma: no cover - runtime import guard
    raise RuntimeError("pyyaml is required to load config files") from exc


def _expand_env(value: Any) -> Any:
    if isinstance(value, str):
        out = value
        for key in os.environ:
            placeholder = f"${{{key}}}"
            if placeholder in out:
                out = out.replace(placeholder, os.environ.get(key, ""))
        return out
    if isinstance(value, list):
        return [_expand_env(v) for v in value]
    if isinstance(value, dict):
        return {k: _expand_env(v) for k, v in value.items()}
    return value


def load_yaml(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return _expand_env(data)


def dump_yaml(path: str, data: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, sort_keys=False, allow_unicode=True)
