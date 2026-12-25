"""Do two stories muddle together by themselves?

Each sample is one listener who is given both events, unchanged, and asked what
they now remember. There is no retelling, mishearing or character bias, so any
muddling comes from the model.
"""

import re
from collections.abc import Iterator

from . import prompts
from .llm import LLM
from .models import MixSample, MixScenario
from .simulation import compress


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def mix(
    scenario: MixScenario,
    llm: LLM,
    *,
    samples: int,
    temperature: float = 0.7,
    memory_words: int = prompts.MEMORY_WORDS,
) -> Iterator[MixSample]:
    """Yield one merged memory per sample, alternating which story is heard first."""
    first, second = scenario.events
    # Words that appear in only one of the events, to show what survived of each.
    own = (words(first) - words(second), words(second) - words(first))
    for i in range(samples):
        order = (first, second) if i % 2 == 0 else (second, first)
        recalled = llm.complete(*prompts.mix(*order, memory_words), temperature=temperature)
        text = compress(recalled, memory_words)
        yield MixSample(
            id=i + 1,
            heard=list(order),
            recalled=recalled,
            text=text,
            kept=[len(words(text) & mine) for mine in own],
        )
