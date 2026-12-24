"""Prompts for the two halves of a hop, and for shortening a long memory. Bump VERSION when the wording changes.

See docs/findings.md for what went wrong before. Version 1 narrated the listener.
Version 2 lost the town, and its worked example leaked into a rumor, so there is
deliberately no example here.
"""

from .models import Character

VERSION = 5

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


def shorten(memory: str, max_words: int = MEMORY_WORDS) -> tuple[str, str]:
    system = (
        f"Rewrite this piece of town gossip in no more than {max_words} words. "
        "Cover the whole of it, including what comes last: merge and condense "
        "rather than leaving the end off. " + ANCHOR +
        "Reply with only the rewritten news."
    )
    return system, memory
