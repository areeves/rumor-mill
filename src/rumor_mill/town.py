"""News read against what each person knows.

Everyone starts with their own few facts. Hearing something, they say what they
take it to mean, and that reading joins their memory, so it can colour the next
thing they hear. Either everyone hears the original rumor, or it is passed down
a chain in the order the people are listed.
"""

from collections.abc import Iterator

from . import prompts
from .llm import LLM
from .models import Reading, TownScenario
from .simulation import compress, strip_address

# Readings are cut well above the limit asked for, so a reply that runs a word or
# two over is not chopped (run 022).
CUT_WORDS = 40


def spread(
    scenario: TownScenario,
    llm: LLM,
    *,
    chain: bool = False,
    background: bool = True,
    temperature: float = 0.7,
) -> Iterator[Reading]:
    """Yield each reading as it is made, one rumor at a time."""
    memories = {p.name: list(p.knows) if background else [] for p in scenario.people}
    number = 0
    for rumor_number, rumor in enumerate(scenario.rumors, start=1):
        heard = rumor
        for person in scenario.people:
            memory = list(memories[person.name])
            recalled = llm.complete(
                *prompts.interpret(person.name, memory, heard), temperature=temperature
            )
            text = compress(strip_address(recalled, person.name), CUT_WORDS)
            memories[person.name].append(text)
            number += 1
            yield Reading(
                id=number,
                rumor=rumor_number,
                holder=person.name,
                heard=heard,
                memory=memory,
                recalled=recalled,
                text=text,
            )
            if chain:
                heard = text
