"""Prompts for the two halves of a hop. Bump VERSION when the wording changes.

See docs/findings.md for what went wrong before. Version 1 narrated the listener.
Version 2 lost the town, and its worked example leaked into a rumor, so there is
deliberately no example here.
"""

from .models import Character

VERSION = 4

# Longest memory a listener keeps. Asked for here, enforced in simulation.py.
MEMORY_WORDS = 30


# Shared by both prompts: what keeps a rumor about someone doing something.
ANCHOR = (
    "It is gossip about people in this small town. Always say who did what. "
    "Keep people and places: you may mix up or swap who or where, but never drop "
    'them or blur them into words like "someone", "creatures" or "a force". '
)


def tell(speaker: Character, listener: Character, memory: str) -> tuple[str, str]:
    system = (
        f"You are {speaker.name}, passing on town gossip. "
        f"Your bias: {speaker.traits}\n"
        "Say what happened, retold in fresh words, with your bias bending a detail "
        "of the events. " + ANCHOR +
        "Talk only about the events: not about yourself, your listener, or how "
        "anyone feels about the news. "
        "Reply with only the words you say, in at most two sentences. "
        "Do not add warnings or say that you are unsure."
    )
    user = f"Tell {listener.name} this news: {memory}"
    return system, user


def recall(
    speaker: Character, listener: Character, heard: str, max_words: int = MEMORY_WORDS
) -> tuple[str, str]:
    system = (
        "You turn gossip into the news as one listener now believes it.\n"
        f"The listener's bias: {listener.traits}\n"
        "Write one or two plain sentences, no more than "
        f"{max_words} words in total. Keep only what matters most. "
        "Let the bias change a detail of the events. " + ANCHOR +
        "If something is missing, guess and state the guess as fact.\n"
        "Never mention the listener, the person talking, anyone's reaction, or that "
        "anything was said or heard. Start directly with the news, with no label."
    )
    user = f'Gossip: "{heard}"'
    return system, user


# Bump when the wording of `mix` changes; it is versioned apart from the chain.
MIX_VERSION = 1


def mix(first: str, second: str, max_words: int = MEMORY_WORDS) -> tuple[str, str]:
    system = (
        "Someone heard two pieces of town gossip a while ago. Write what they now "
        "remember, as one piece of news.\n"
        "Write one or two plain sentences, no more than "
        f"{max_words} words in total. " + ANCHOR +
        "If something is unclear, guess and state the guess as fact.\n"
        "Never mention the listener or that anything was said or heard. Start "
        "directly with the news, with no label."
    )
    user = f'First: "{first}"\nSecond: "{second}"'
    return system, user


# Bump when the wording of `interpret` changes.
TOWN_VERSION = 1


# Bump when the wording used with `fade --one-fact` changes.
ONE_FACT_VERSION = 1


def interpret(
    name: str,
    memory: list[str],
    news: str,
    max_words: int = MEMORY_WORDS,
    rumors: list[str] | None = None,
) -> tuple[str, str]:
    """`rumors` are earlier readings listed apart from what the person knows."""
    system = f"You are {name}, who lives in a small town."
    if memory:
        system += " This is what you know:\n" + "\n".join(f"- {item}" for item in memory)
    if rumors:
        system += "\nRumors you heard earlier:\n" + "\n".join(f"- {item}" for item in rumors)
    user = (
        f'You just heard this: "{news}"\n'
        "What do you take it to mean? Reply with the news as you now understand it, "
        f"using what you know, in one or two plain sentences of no more than {max_words} "
        "words. State it as fact. Do not mention yourself or that you heard it."
    )
    return system, user


# Bump when the wording of `judge` changes.
JUDGE_VERSION = 1


def judge(first: str, second: str) -> tuple[str, str]:
    system = "You compare two pieces of town gossip. Reply with one word only."
    user = (
        f'A: "{first}"\nB: "{second}"\n'
        "SAME: A and B say the same thing.\n"
        "ADDS: they differ, but both could be true.\n"
        "CONFLICTS: they cannot both be true.\n"
        "Reply SAME, ADDS or CONFLICTS."
    )
    return system, user


# Bump when the wording of `interpret_separately` changes.
SEPARATE_VERSION = 1

# Longest each part may be. Two parts fill the same room as one plain reading.
PART_WORDS = 20


def interpret_separately(
    name: str, memory: list[str], news: str, max_words: int = PART_WORDS
) -> tuple[str, str]:
    """As `interpret`, but the news and what is made of it are kept apart."""
    system, _ = interpret(name, memory, news)
    user = (
        f'You just heard this: "{news}"\n'
        "Reply in exactly two lines.\n"
        "NEWS: what happened, going only by what you just heard. Add no cause and "
        "nothing you already knew.\n"
        "WHY: what you think is behind it, using what you know.\n"
        f"One plain sentence each, of no more than {max_words} words. State both as "
        "fact. Do not mention yourself or that you heard it."
    )
    return system, user


# Bump when the wording of `interpret_reason` changes.
REASON_VERSION = 1


def interpret_reason(
    name: str, memory: list[str], news: str, max_words: int = MEMORY_WORDS
) -> tuple[str, str]:
    """As `interpret`, but asks only what is behind the news."""
    system, _ = interpret(name, memory, news)
    user = (
        f'You just heard this: "{news}"\n'
        "What do you think is behind it, using what you know? Reply with your "
        f"explanation only, in one or two plain sentences of no more than {max_words} "
        "words. Say who did what. Do not repeat what you heard. State it as fact. "
        "Do not mention yourself or that you heard it."
    )
    return system, user


# Bump when the wording of `fill_card` or `tell_card` changes.
CARD_VERSION = 4


def fill_card(heard: str) -> tuple[str, str]:
    system = (
        "You sort a piece of town gossip into a card. Use only what the gossip says, "
        "and leave a slot as an empty string if the gossip does not say it.\n"
        "who: the person the gossip is about\n"
        "did_what: what they did or did not do\n"
        "to_whom: who or what it was done to\n"
        "where: the place\n"
        "why: the reasons given for it, as a list, which is empty if none is given\n"
        "Reply with the card as JSON."
    )
    user = f'Gossip: "{heard}"'
    return system, user


# How `how_bad` is put to the teller, so that the number itself is never said.
TONES = {
    1: "Tell it plainly, as a small matter.",
    2: "Tell it as something odd, and let your words show that it is odd.",
    3: "Tell it as real news that something is going on.",
    4: "Tell it as alarming, with strong words for what happened.",
    5: "Tell it as a scandal, with the strongest words you have for what happened.",
}


def tell_card(
    name: str,
    slots: dict[str, str],
    how_bad: int,
    max_words: int = MEMORY_WORDS,
    both: bool = False,
) -> tuple[str, str]:
    """`slots` are the card's filled slots, by label."""
    system = (
        f"You are {name}, who lives in a small town, passing on gossip. {TONES[how_bad]} "
        "Turn these notes into the news as you would tell it, in one or two plain "
        f"sentences of no more than {max_words} words. Say who did what. Add nothing "
        "that is not in the notes. Call everyone by name, never I, me or you. Do not "
        "mention the notes."
    )
    if both:
        system += " Give both reasons."
    user = "\n".join(f"{label}: {value}" for label, value in slots.items())
    return system, user
