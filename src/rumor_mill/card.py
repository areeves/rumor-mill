"""Does a rumor kept in slots distort in a way worth reading?

The model only sorts what was heard into a card and puts a card back into words.
How bad it is stays with the code, carried from card to card: left to the model,
it was rated afresh each time and any sharpening was lost. The code makes the distortion: one change to one card per person, named after
what Allport and Postman saw happen to rumors.

- level: a detail drops out
- sharpen: it gets worse
- assimilate: something the listener knows becomes a reason, alongside the one
  already there
"""

import json
import random
import re
from collections.abc import Iterator

from . import prompts
from .fade import NEWS
from .llm import LLM
from .models import Card, CardReading, TownScenario
from .simulation import compress
from .town import CUT_WORDS

# Filling in a card is meant to be faithful, so it is kept cool.
CARD_TEMPERATURE = 0.2

# How bad every chain starts out. Only sharpening raises it.
START_HOW_BAD = 1

# Most reasons a card holds; a newer one pushes out the oldest. Two still fit in
# the words a teller is allowed.
MAX_REASONS = 2

# The slots that may drop out. Who did what never does.
LEVELLED = ("to_whom", "where", "why")

LABELS = {
    "who": "Who",
    "did_what": "Did what",
    "to_whom": "To whom",
    "where": "Where",
    "why": "Why",
}

SCHEMA = {
    "type": "object",
    "properties": {
        "who": {"type": "string", "minLength": 1, "maxLength": 80},
        "did_what": {"type": "string", "minLength": 1, "maxLength": 120},
        "to_whom": {"type": "string", "maxLength": 80},
        "where": {"type": "string", "maxLength": 80},
        "why": {
            "type": "array",
            "items": {"type": "string", "maxLength": 160},
            "maxItems": MAX_REASONS,
        },
    },
    "required": ["who", "did_what", "to_whom", "where", "why"],
    "additionalProperties": False,
}


def fill(llm: LLM, heard: str, how_bad: int, *, temperature: float) -> Card:
    for _ in range(3):
        reply = llm.complete(*prompts.fill_card(heard), temperature=temperature, schema=SCHEMA)
        try:
            filled = Card.model_validate({**json.loads(reply), "how_bad": how_bad})
        except (ValueError, TypeError):  # not JSON, not an object, or slots wrong
            continue
        said = [reason for reason in filled.why if reason.strip()]
        return filled.model_copy(update={"why": said[-MAX_REASONS:]})
    raise RuntimeError(f"three replies were not a card; the last was: {reply}")


# The ways a fact speaks of its owner, with the longer ones first.
FIRST_PERSON = (
    (r"\bI am\b|\bI'm\b", "{name} is"),
    (r"\bI have\b|\bI've\b", "{name} has"),
    (r"\b(my|mine|My|Mine)\b", "{name}'s"),
    (r"\b(I|me|myself|Me)\b", "{name}"),
)


def named(fact: str, name: str) -> str:
    """Put the owner's name where their fact says I, me or my.

    A fact passed on as it stands would leave "me" with nobody it means. A present
    tense other than "am" or "have" would be left disagreeing with the name.
    """
    for pattern, replacement in FIRST_PERSON:
        fact = re.sub(pattern, replacement.format(name=name), fact)
    return fact


def distort(card: Card, facts: list[str], rng: random.Random) -> tuple[Card, str]:
    """Make one change, chosen from those that would do something to this card."""
    filled = [slot for slot in LEVELLED if getattr(card, slot)]
    new = [fact for fact in facts if fact not in card.why]
    kinds = []
    if filled:
        kinds.append("level")
    if card.how_bad < 5:
        kinds.append("sharpen")
    if new:
        kinds.append("assimilate")
    if not kinds:
        return card, "none"

    kind = rng.choice(kinds)
    if kind == "level":
        slot = rng.choice(filled)
        if slot == "why":  # one reason drops out, not all of them
            left = list(card.why)
            left.pop(rng.randrange(len(left)))
            return card.model_copy(update={"why": left}), "level why"
        return card.model_copy(update={slot: ""}), f"level {slot}"
    if kind == "sharpen":
        return card.model_copy(update={"how_bad": card.how_bad + 1}), "sharpen"
    why = [*card.why, rng.choice(new)][-MAX_REASONS:]
    return card.model_copy(update={"why": why}), "assimilate"


def notes(card: Card) -> dict[str, str]:
    """The card's filled slots by label, as the teller is given them."""
    slots = {}
    for slot, label in LABELS.items():
        value = getattr(card, slot)
        if slot == "why":
            value = "; and ".join(reason.rstrip(".") for reason in value)
        if value.strip():
            slots[label] = value
    return slots


def card(
    scenario: TownScenario,
    llm: LLM,
    *,
    chains: int,
    length: int,
    rng: random.Random,
    news: str = NEWS,
    temperature: float = 0.7,
    card_temperature: float = CARD_TEMPERATURE,
    memory_words: int = prompts.MEMORY_WORDS,
) -> Iterator[CardReading]:
    """Yield each person's turn in `chains` chains passing on the second rumor."""
    for chain in range(1, chains + 1):
        heard, how_bad = scenario.rumors[1], START_HOW_BAD
        for position, person in enumerate(scenario.people[:length], start=1):
            filled = fill(llm, heard, how_bad, temperature=card_temperature)
            changed, change = distort(filled, [named(f, person.name) for f in person.knows], rng)
            recalled = llm.complete(
                *prompts.tell_card(
                    person.name,
                    notes(changed),
                    changed.how_bad,
                    memory_words,
                    both=len(changed.why) > 1,
                ),
                temperature=temperature,
            )
            text = compress(recalled, CUT_WORDS)
            yield CardReading(
                chain=chain,
                position=position,
                holder=person.name,
                heard=heard,
                filled=filled,
                change=change,
                card=changed,
                recalled=recalled,
                text=text,
                has_news=bool(re.search(news, text, re.IGNORECASE)),
            )
            heard, how_bad = text, changed.how_bad
