"""News read against what each person knows.

Everyone starts with their own few facts. Hearing something, they say what they
take it to mean, and that reading joins their memory, so it can colour the next
thing they hear. Either everyone hears the original rumor, or it is passed on in
the order the people are listed, each person telling the next one or few.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass

from . import interest as scoring
from . import prompts
from .llm import LLM
from .models import Reading, TownScenario
from .simulation import compress, strip_address

# Readings are cut well above the limit asked for, so a reply that runs a word or
# two over is not chopped (run 022).
CUT_WORDS = 40

WHY = re.compile(r"\bwhy\s*:", re.IGNORECASE)
NEWS = re.compile(r"^\s*news\s*:", re.IGNORECASE)


def split_reading(reply: str, name: str) -> tuple[str, str]:
    """Divide a two-part reply into the news and the reason.

    A reply without a "WHY:" is all news, with no reason.
    """
    parts = WHY.split(reply.replace("*", ""), maxsplit=1)
    claim = NEWS.sub("", parts[0]).strip()
    why = parts[1].strip() if len(parts) > 1 else ""
    claim = compress(strip_address(claim, name), prompts.PART_WORDS)
    return claim, compress(why, prompts.PART_WORDS)


@dataclass
class Interest:
    """Let each person's interest decide how many people they tell."""

    embed: scoring.Embed
    quiet_below: float = scoring.QUIET_BELOW
    loud_above: float = scoring.LOUD_ABOVE


def spread(
    scenario: TownScenario,
    llm: LLM,
    *,
    tell: int = 0,
    firsthand: int = 1,
    interest: Interest | None = None,
    background: bool = True,
    separate: bool = False,
    reasons_only: bool = False,
    one_fact: scoring.Stakes | None = None,
    temperature: float = 0.7,
) -> Iterator[Reading]:
    """Yield each reading as it is made, one rumor at a time.

    With `tell` 0 everyone hears the original rumor. Otherwise each person tells
    the next `tell` people, so 1 is a chain. The first person hears the rumor;
    the others hear their tellers one at a time, and pass on their last reading.

    `firsthand` is how many people, spread evenly down the list, hear each rumor
    after the first as it really is, in place of what their tellers say. The
    first rumor is left alone, so it can be compared with earlier runs.

    With `interest`, `tell` is ignored and each person tells as many of the next
    people as their score allows (see interest.py). Someone nobody tells says
    nothing, so a rumor can die. Whoever hears it firsthand tells at least one.

    With `separate`, each reading is made in two parts, the news and the reason
    for it, and both are remembered and passed on under their own labels. With
    `reasons_only`, each reading is just what they think is behind what they
    heard, so every telling builds on the last guess.

    With `one_fact`, each reading is made from only the fact closest to what was
    heard, with earlier readings listed as rumors and not as knowledge. It does
    not combine with `separate` or `reasons_only`.
    """
    if one_fact and (separate or reasons_only):
        raise ValueError("one_fact does not combine with separate or reasons_only")
    memories = {p.name: list(p.knows) if background else [] for p in scenario.people}
    stakes = scoring.Stakes(interest.embed) if interest else None
    number = 0
    for rumor_number, rumor in enumerate(scenario.rumors, start=1):
        # (position, name, last reading, how many of the next people they tell)
        passed_on: list[tuple[int, str, str, int]] = []
        count = firsthand if rumor_number > 1 else 1
        witnesses = {i * len(scenario.people) // count for i in range(count)}
        if stakes:
            reference = [stakes.stake([rumor], p.knows) for p in scenario.people]
        for position, person in enumerate(scenario.people):
            witness = position in witnesses or not (tell or interest)
            tellers = (
                []
                if witness
                else [(name, text) for at, name, text, n in passed_on if at + n >= position]
            )
            if not (witness or tellers):
                continue  # nobody told them
            versions = tellers or [(None, rumor)]

            scores: dict = {}
            tells = tell
            if stakes:
                heard_versions = [heard for _, heard in versions]
                stake = stakes.stake(heard_versions, person.knows)
                agreement, replies = scoring.compare(llm, heard_versions)
                stake_rank = scoring.rank(stake, reference)
                ambiguity = scoring.AMBIGUITY.get(agreement, scoring.ONE_VERSION)
                tells = scoring.reach(
                    stake_rank * ambiguity, interest.quiet_below, interest.loud_above
                )
                if witness:
                    tells = max(tells, 1)  # or the rumor would never start
                scores = {
                    "stake": stake,
                    "stake_rank": stake_rank,
                    "agreement": agreement,
                    "judgements": replies,
                    "tells": tells,
                }

            for source, heard in versions:
                memory = list(memories[person.name])
                ask = prompts.interpret
                if separate:
                    ask = prompts.interpret_separately
                elif reasons_only:
                    ask = prompts.interpret_reason
                earlier = None
                if one_fact:
                    known = len(person.knows) if background else 0
                    facts, earlier = memory[:known], memory[known:]
                    if facts:
                        facts = [max(facts, key=lambda f: one_fact.stake([heard], [f]))]
                    memory = facts + earlier  # record only what the model is shown
                    prompt = prompts.interpret(person.name, facts, heard, rumors=earlier)
                else:
                    prompt = ask(person.name, memory, heard)
                recalled = llm.complete(*prompt, temperature=temperature)
                claim = why = None
                if separate:
                    claim, why = split_reading(recalled, person.name)
                    text = f"What happened: {claim} Possible reason: {why}" if why else claim
                else:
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
                    claim=claim,
                    why=why,
                    **scores,
                )
            passed_on.append((position, person.name, text, tells))
