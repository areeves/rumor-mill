"""Does the first rumor swallow the second?

One person hears the second rumor many times, with and without their own facts,
and with and without the reading they made of the first rumor. Code counts which
readings still mention the new news.
"""

import re
from collections.abc import Iterator

from . import prompts
from .llm import LLM
from .models import AbsorbSample, Person, TownScenario
from .simulation import compress, strip_address
from .town import CUT_WORDS

# Rough word matches, not judgements: "Marta opened her shop" also counts as news.
NEWS = r"\b(shop|open(s|ed|ing)?|clos(e|es|ed|ing))\b"
OLD = r"\b(mayor|basket)\b"

# Whether the listener holds (their facts, their reading of the first rumor).
CONDITIONS = {
    "facts and earlier": (True, True),  # what `town` does
    "facts only": (True, False),
    "earlier only": (False, True),
    "nothing": (False, False),
}


def absorb(
    scenario: TownScenario,
    person: Person,
    llm: LLM,
    *,
    samples: int,
    news: str = NEWS,
    old: str = OLD,
    temperature: float = 0.7,
) -> Iterator[AbsorbSample]:
    """Yield readings of the second rumor, one per condition in each sample.

    Each sample makes a fresh reading of the first rumor, so that the result
    does not hang on one wording of it. Conditions are taken in turn, so a run
    that stops early has about as many readings of each.
    """
    first, second = scenario.rumors[:2]

    def read(memory: list[str], rumor: str) -> tuple[str, str]:
        recalled = llm.complete(
            *prompts.interpret(person.name, memory, rumor), temperature=temperature
        )
        return recalled, compress(strip_address(recalled, person.name), CUT_WORDS)

    for number in range(1, samples + 1):
        earlier = read(list(person.knows), first)[1]
        for condition, (facts, remembers) in CONDITIONS.items():
            memory = (list(person.knows) if facts else []) + ([earlier] if remembers else [])
            recalled, text = read(memory, second)
            yield AbsorbSample(
                sample=number,
                condition=condition,
                earlier=earlier,
                memory=memory,
                recalled=recalled,
                text=text,
                has_news=bool(re.search(news, text, re.IGNORECASE)),
                has_old=bool(re.search(old, text, re.IGNORECASE)),
            )
