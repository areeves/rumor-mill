"""How far down a chain does the second rumor's news last?

The same short chain is run many times, each person telling the next, both after
the first rumor has gone round and with the second rumor alone.
"""

import re
from collections.abc import Iterator

from .llm import LLM
from .models import FadeReading, TownScenario
from .town import spread

# A rough word match. It cannot tell "did not open" from "opened", so read the texts.
NEWS = r"\b(shop|bakery|bak(e|es|ed|ing)|open(s|ed|ing)?|clos(e|es|ed|ing)|shut|stayed home)\b"

AFTER, ALONE = "after first rumor", "second rumor alone"


def fade(
    scenario: TownScenario,
    llm: LLM,
    *,
    chains: int,
    length: int,
    news: str = NEWS,
    temperature: float = 0.7,
) -> Iterator[FadeReading]:
    """Yield the readings of `chains` chains in each condition, taken in turn."""
    first, second = scenario.rumors[:2]
    people = scenario.people[:length]
    conditions = {AFTER: [first, second], ALONE: [second]}

    for chain in range(1, chains + 1):
        for condition, rumors in conditions.items():
            town = scenario.model_copy(update={"rumors": rumors, "people": people})
            for reading in spread(town, llm, chain=True, temperature=temperature):
                rumor = 2 if rumors[reading.rumor - 1] == second else 1
                yield FadeReading(
                    chain=chain,
                    condition=condition,
                    position=people.index(next(p for p in people if p.name == reading.holder)) + 1,
                    rumor=rumor,
                    holder=reading.holder,
                    heard=reading.heard,
                    memory=reading.memory,
                    recalled=reading.recalled,
                    text=reading.text,
                    has_news=rumor == 2 and bool(re.search(news, reading.text, re.IGNORECASE)),
                )
