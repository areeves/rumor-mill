"""News read against what each person knows.

Everyone starts with their own few facts. Hearing something, they say what they
take it to mean, and that reading joins their memory, so it can colour the next
thing they hear. Either everyone hears the original rumor, or it is passed on in
the order the people are listed, each person telling the next one or few.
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
    tell: int = 0,
    firsthand: int = 1,
    background: bool = True,
    temperature: float = 0.7,
) -> Iterator[Reading]:
    """Yield each reading as it is made, one rumor at a time.

    With `tell` 0 everyone hears the original rumor. Otherwise each person tells
    the next `tell` people, so 1 is a chain. The first person hears the rumor;
    the others hear their tellers one at a time, and pass on their last reading.

    `firsthand` is how many people, spread evenly down the list, hear each rumor
    after the first as it really is, in place of what their tellers say. The
    first rumor is left alone, so it can be compared with earlier runs.
    """
    memories = {p.name: list(p.knows) if background else [] for p in scenario.people}
    number = 0
    for rumor_number, rumor in enumerate(scenario.rumors, start=1):
        passed_on: list[tuple[str, str]] = []  # (name, last reading), in order
        count = firsthand if rumor_number > 1 else 1
        witnesses = {i * len(scenario.people) // count for i in range(count)}
        for position, person in enumerate(scenario.people):
            tellers = passed_on[-tell:] if tell and position not in witnesses else []
            for source, heard in tellers or [(None, rumor)]:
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
                    source=source,
                    heard=heard,
                    memory=memory,
                    recalled=recalled,
                    text=text,
                )
            passed_on.append((person.name, text))
