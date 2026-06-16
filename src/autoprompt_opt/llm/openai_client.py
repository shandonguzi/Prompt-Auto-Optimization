from __future__ import annotations

import json
import ssl
import socket
import time
from dataclasses import dataclass
from typing import Any, Iterable
from urllib import error, request

from autoprompt_opt.llm.base import ChatModel, LLMResponse, MessageLike
from autoprompt_opt.llm.registry import register_provider


@dataclass
class OpenAICompatConfig:
    base_url: str
    model: str
    api_key: str = ""
    no_think: bool = False
    no_think_payload: dict[str, Any] | None = None
    proxy_url: str | None = None
    verify_ssl: bool = True
    ca_cert_path: str | None = None
    trust_env_proxy: bool = False
    timeout_s: int = 60
    max_retries: int = 2
    retry_backoff_s: float = 1.5
    default_gen: dict[str, Any] | None = None


def _post_json(
    opener: Any,
    url: str,
    headers: dict[str, str],
    payload: dict,
    timeout_s: int,
) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = request.Request(url, data=data, headers=headers, method="POST")
    with opener.open(req, timeout=timeout_s) as resp:
        body = resp.read().decode("utf-8")
    return json.loads(body)


def _build_chat_completions_url(base_url: str) -> str:
    base = base_url.rstrip("/")
    if base.endswith("/v1/chat/completions"):
        return base
    if base.endswith("/v1"):
        return f"{base}/chat/completions"
    return f"{base}/v1/chat/completions"


def _build_opener(cfg: OpenAICompatConfig):
    handlers: list[Any] = []

    proxy_url = (cfg.proxy_url or "").strip()
    if proxy_url:
        handlers.append(request.ProxyHandler({"http": proxy_url, "https": proxy_url}))
    elif cfg.trust_env_proxy:
        handlers.append(request.ProxyHandler())
    else:
        handlers.append(request.ProxyHandler({}))

    context: ssl.SSLContext | None = None
    if not cfg.verify_ssl:
        context = ssl._create_unverified_context()
    elif cfg.ca_cert_path:
        context = ssl.create_default_context(cafile=cfg.ca_cert_path)

    if context is not None:
        handlers.append(request.HTTPSHandler(context=context))

    return request.build_opener(*handlers)


@register_provider("openai_compat")
def _factory(config: dict) -> ChatModel:
    return OpenAICompatibleClient(build_openai_compat_config(config))


def build_openai_compat_config(config: dict[str, Any]) -> OpenAICompatConfig:
    cfg = dict(config)
    model = str(cfg.get("model") or cfg.get("model_name") or "").strip()
    if not model:
        raise ValueError("openai_compat config requires 'model' or 'model_name'")

    cfg["model"] = model
    cfg.pop("model_name", None)

    api_key = cfg.get("api_key")
    if api_key is None:
        cfg["api_key"] = ""
    else:
        cfg["api_key"] = str(api_key)

    if cfg.get("no_think") is None:
        cfg["no_think"] = False

    if cfg.get("no_think_payload") is None:
        cfg["no_think_payload"] = {"enable_thinking": False}

    proxy_url = cfg.get("proxy_url")
    if proxy_url is not None:
        proxy_text = str(proxy_url).strip()
        cfg["proxy_url"] = proxy_text or None

    if cfg.get("verify_ssl") is None:
        cfg["verify_ssl"] = True

    ca_cert_path = cfg.get("ca_cert_path")
    if ca_cert_path is not None:
        ca_path_text = str(ca_cert_path).strip()
        cfg["ca_cert_path"] = ca_path_text or None

    if cfg.get("trust_env_proxy") is None:
        cfg["trust_env_proxy"] = False

    return OpenAICompatConfig(**cfg)


class OpenAICompatibleClient(ChatModel):
    def __init__(self, cfg: OpenAICompatConfig):
        super().__init__(cfg.model)
        self.cfg = cfg
        self.default_gen = cfg.default_gen or {}
        self.opener = _build_opener(cfg)

    def _to_openai_message(self, message: MessageLike) -> dict[str, str]:
        if isinstance(message, dict):
            role = str(message.get("role", "user"))
            text = message.get("content", "")
            return {"role": role, "content": str(text)}

        return {"role": str(message.role), "content": str(message.content)}

    def generate(self, messages: Iterable[MessageLike], **gen_kwargs: Any) -> LLMResponse:
        url = _build_chat_completions_url(self.cfg.base_url)
        headers = {
            "Content-Type": "application/json",
        }
        if self.cfg.api_key.strip():
            headers["Authorization"] = f"Bearer {self.cfg.api_key}"
        payload = {
            "model": self.cfg.model,
            "messages": [self._to_openai_message(m) for m in messages],
            **self.default_gen,
            **gen_kwargs,
        }
        if self.cfg.no_think:
            payload.update(self.cfg.no_think_payload or {"enable_thinking": False})
        start = time.time()
        attempts = self.cfg.max_retries + 1
        last_exc: Exception | None = None
        raw: dict[str, Any] | None = None
        for attempt in range(1, attempts + 1):
            try:
                raw = _post_json(self.opener, url, headers, payload, timeout_s=self.cfg.timeout_s)
                break
            except (TimeoutError, socket.timeout, error.URLError, error.HTTPError) as exc:
                last_exc = exc
                if attempt >= attempts:
                    break
                time.sleep(self.cfg.retry_backoff_s * attempt)

        if raw is None:
            raise RuntimeError(
                f"OpenAI-compatible request failed after {attempts} attempts: {last_exc}"
            ) from last_exc

        latency_ms = (time.time() - start) * 1000

        content = ""
        usage = raw.get("usage")
        if "choices" in raw and raw["choices"]:
            content = raw["choices"][0]["message"]["content"]
        elif "output_text" in raw:
            content = raw["output_text"]

        return LLMResponse(
            content=content,
            raw=raw,
            usage=usage,
            latency_ms=latency_ms,
            model=self.cfg.model,
        )
