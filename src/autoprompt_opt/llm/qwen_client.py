from autoprompt_opt.llm.openai_client import (
    OpenAICompatibleClient,
    build_openai_compat_config,
)
from autoprompt_opt.llm.registry import register_provider


@register_provider("qwen")
def _factory(config: dict):
    return OpenAICompatibleClient(build_openai_compat_config(config))
