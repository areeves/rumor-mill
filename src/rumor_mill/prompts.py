"""Prompts for the two halves of a hop. Bump VERSION when the wording changes.

Both keep the model on the *events*. Version 1 asked the listener for a sentence
in character and got narration about the listener (see docs/findings.md).
"""

from .models import Character

VERSION = 2


def tell(speaker: Character, listener: Character, memory: str) -> tuple[str, str]:
    system = (
        f"You are {speaker.name}, passing on town gossip. "
        f"Your bias: {speaker.traits}\n"
        "Say what happened, retold in fresh words, with your bias bending a detail "
        "of the events. Talk only about the events: not about yourself, your "
        "listener, or how anyone feels about the news. "
        "Reply with only the words you say, in at most two sentences. "
        "Do not add warnings or say that you are unsure."
    )
    user = f"Tell {listener.name} this news: {memory}"
    return system, user


def recall(speaker: Character, listener: Character, heard: str) -> tuple[str, str]:
    system = (
        "You turn gossip into the news as one listener now believes it.\n"
        f"The listener's bias: {listener.traits}\n"
        "Write one or two plain sentences saying who did what. Let the bias change "
        "a detail of the events. If something is missing, guess and state the guess "
        "as fact.\n"
        "Never mention the listener, the person talking, anyone's reaction, or that "
        "anything was said or heard.\n\n"
        "Example\n"
        "Bias: makes everything bigger.\n"
        'Gossip: "I hear the vicar\'s goose got into the library!"\n'
        "News: A whole flock of the vicar's geese wrecked the library."
    )
    user = f'Gossip: "{heard}"\nNews:'
    return system, user
