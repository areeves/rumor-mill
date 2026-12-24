import random
import re
from collections.abc import Iterable, Iterator

from . import prompts
from .llm import LLM
from .models import Character, Scenario, Version
from .noise import mishear, similarity


def strip_address(text: str, name: str) -> str:
    """Drop a leading "Name," so the listener does not take it as part of the story."""
    rest = re.sub(rf"^{re.escape(name)}\s*[,:!]\s*", "", text)
    if rest == text or not rest:
        return text
    return rest[0].upper() + rest[1:]


def trim_start(text: str, max_words: int) -> str:
    """Cut `text` to at most `max_words` by dropping from the front.

    The end is where new material tends to arrive, so it is what we keep: whole
    sentences if any fit, otherwise the last words of the last sentence.
    """
    if len(text.split()) <= max_words:
        return text
    # A "..." is a gap from mishearing, not the end of a sentence.
    sentences = re.split(r"(?:(?<=[!?])|(?<=(?<!\.\.)\.)|(?<=[.!?]\"))\s+", text)
    while len(sentences) > 1 and len(" ".join(sentences).split()) > max_words:
        del sentences[0]
    rest = " ".join(" ".join(sentences).split()[-max_words:])
    return rest[0].upper() + rest[1:]


def simulate(
    scenario: Scenario,
    llm: LLM,
    pairs: Iterable[tuple[Character, Character]],
    *,
    rng: random.Random,
    mishear_rate: float = 0.0,
    tell_temperature: float = 0.9,
    recall_temperature: float = 0.7,
    shorten_temperature: float = 0.3,
    memory_words: int = prompts.MEMORY_WORDS,
) -> Iterator[Version]:
    """Yield each new memory as it forms, starting with the witness's.

    A speaker must already hold a version; a later one replaces an earlier one.
    Each listener keeps at most `memory_words` words: a longer memory is summarized
    by the model, then trimmed if it is still too long. The witness's memory is the
    event itself and is not shortened.
    """
    origin = Version(id=0, parent_id=None, holder=scenario.characters[0].name, text=scenario.event)
    memories = {origin.holder: origin}
    yield origin

    for version_id, (speaker, listener) in enumerate(pairs, start=1):
        parent = memories[speaker.name]
        told = llm.complete(
            *prompts.tell(speaker, listener, parent.text), temperature=tell_temperature
        )
        heard = mishear(strip_address(told, listener.name), mishear_rate, rng)
        recalled = llm.complete(
            *prompts.recall(speaker, listener, heard, memory_words),
            temperature=recall_temperature,
        )
        summary = None
        if len(recalled.split()) > memory_words:
            summary = llm.complete(
                *prompts.shorten(recalled, memory_words), temperature=shorten_temperature
            )
        text = trim_start(summary or recalled, memory_words)
        version = Version(
            id=version_id,
            parent_id=parent.id,
            holder=listener.name,
            text=text,
            told=told,
            heard=heard,
            recalled=recalled,
            summary=summary,
            similarity=similarity(scenario.event, text),
        )
        memories[listener.name] = version
        yield version
