from __future__ import annotations

from typing import Callable

from autoprompt_opt.llm.base import ChatModel

_PROVIDER_REGISTRY: dict[str, Callable[[dict], ChatModel]] = {}


def register_provider(name: str):
    def _decorator(factory: Callable[[dict], ChatModel]) -> Callable[[dict], ChatModel]:
        _PROVIDER_REGISTRY[name] = factory
        return factory

    return _decorator


def create_model(provider_name: str, config: dict) -> ChatModel:
    if provider_name not in _PROVIDER_REGISTRY:
        available = ", ".join(sorted(_PROVIDER_REGISTRY))
        raise ValueError(f"Unknown provider '{provider_name}'. Available: {available}")
    return _PROVIDER_REGISTRY[provider_name](config)
