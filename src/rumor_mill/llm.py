import logging
import re
from typing import Protocol

from openai import OpenAI

from .config import Settings

log = logging.getLogger(__name__)

THINK_BLOCK = re.compile(r"<think>.*?(</think>|$)", re.DOTALL)
LABEL = re.compile(r"^news\s*:\s*", re.IGNORECASE)


class LLM(Protocol):
    def complete(self, system: str, user: str, *, temperature: float) -> str: ...


def clean(text: str) -> str:
    text = THINK_BLOCK.sub("", text).strip()
    if len(text) > 1 and text[0] == text[-1] == '"':
        text = text[1:-1].strip()
    return LABEL.sub("", " ".join(text.split()))


class OpenAICompatibleLLM:
    """Works with llama.cpp, Ollama, vLLM or anything else speaking this API."""

    def __init__(self, settings: Settings, *, seed: int, max_tokens: int = 160):
        self.client = OpenAI(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            timeout=settings.llm_timeout,
        )
        self.model = settings.llm_model
        self.seed = seed
        self.max_tokens = max_tokens
        self.calls = 0

    def complete(self, system: str, user: str, *, temperature: float) -> str:
        for _ in range(3):
            self.calls += 1
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=temperature,
                max_tokens=self.max_tokens,
                seed=self.seed + self.calls,
                # Turns off Qwen3's reasoning; ignored by other templates.
                extra_body={"chat_template_kwargs": {"enable_thinking": False}},
            )
            text = clean(response.choices[0].message.content or "")
            if text:
                return text
            log.warning("empty reply, finish_reason %s", response.choices[0].finish_reason)
        raise RuntimeError("model returned an empty reply three times")
