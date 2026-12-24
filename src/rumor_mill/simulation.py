import random
from collections.abc import Iterable, Iterator

from . import prompts
from .llm import LLM
from .models import Character, Scenario, Version
from .noise import mishear, similarity


def simulate(
    scenario: Scenario,
    llm: LLM,
    pairs: Iterable[tuple[Character, Character]],
    *,
    rng: random.Random,
    mishear_rate: float = 0.0,
    tell_temperature: float = 0.9,
    recall_temperature: float = 0.7,
) -> Iterator[Version]:
    """Yield each new memory as it forms, starting with the witness's.

    A speaker must already hold a version; a later one replaces an earlier one.
    """
    origin = Version(id=0, parent_id=None, holder=scenario.characters[0].name, text=scenario.event)
    memories = {origin.holder: origin}
    yield origin

    for version_id, (speaker, listener) in enumerate(pairs, start=1):
        parent = memories[speaker.name]
        told = llm.complete(
            *prompts.tell(speaker, listener, parent.text), temperature=tell_temperature
        )
        heard = mishear(told, mishear_rate, rng)
        text = llm.complete(
            *prompts.recall(speaker, listener, heard), temperature=recall_temperature
        )
        version = Version(
            id=version_id,
            parent_id=parent.id,
            holder=listener.name,
            text=text,
            told=told,
            heard=heard,
            similarity=similarity(scenario.event, text),
        )
        memories[listener.name] = version
        yield version
