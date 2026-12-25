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


# A period after one of these does not end a sentence.
TITLES = ("Mr", "Mrs", "Ms", "Dr", "St")
NOT_TITLE = "".join(rf"(?<!\b{title}\.)" for title in TITLES)


def compress(text: str, max_words: int) -> str:
    """Cut `text` to at most `max_words`, ending as cleanly as possible.

    Keeps whole sentences. If even the first is too long, cuts it at its last
    comma or semicolon within the limit, or failing that between words.
    """
    if len(text.split()) <= max_words:
        return text
    kept: list[str] = []
    # A "..." is a gap from mishearing, not the end of a sentence.
    ends = rf"(?:(?<=[!?])|(?<=(?<!\.\.)\.){NOT_TITLE}|(?<=[.!?]\"))\s+"
    for sentence in re.split(ends, text):
        if len(" ".join([*kept, sentence]).split()) > max_words:
            break
        kept.append(sentence)
    if kept:
        return " ".join(kept)
    words = text.split()[:max_words]
    # Do not end on a title whose name was cut off.
    while len(words) > 1 and words[-1].removesuffix(".") in TITLES:
        words.pop()
    head = " ".join(words)
    clause = re.match(r".*[,;]", head)
    return (clause.group() if clause else head).rstrip(",;:") + "."


def simulate(
    scenario: Scenario,
    llm: LLM,
    pairs: Iterable[tuple[Character, Character]],
    *,
    rng: random.Random,
    mishear_rate: float = 0.0,
    tell_temperature: float = 0.9,
    recall_temperature: float = 0.7,
    memory_words: int = prompts.MEMORY_WORDS,
) -> Iterator[Version]:
    """Yield each new memory as it forms, starting with the witness's.

    A speaker must already hold a version; a later one replaces an earlier one.
    Each listener keeps at most `memory_words` words. The witness's memory is the
    event itself and is not cut.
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
        text = compress(recalled, memory_words)
        version = Version(
            id=version_id,
            parent_id=parent.id,
            holder=listener.name,
            text=text,
            told=told,
            heard=heard,
            recalled=recalled,
            similarity=similarity(scenario.event, text),
        )
        memories[listener.name] = version
        yield version
