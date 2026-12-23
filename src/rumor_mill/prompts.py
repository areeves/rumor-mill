from .models import Character


def tell(speaker: Character, listener: Character, memory: str) -> tuple[str, str]:
    system = (
        f"You are {speaker.name}, a resident of a small town. About you: {speaker.traits}\n"
        "You love to gossip. Speak in your own voice, casually. "
        "Reply with only the words you say, in at most two sentences. "
        "Do not add warnings or say that you are unsure."
    )
    user = f"You are chatting with {listener.name}. Pass on this news: {memory}"
    return system, user


def recall(speaker: Character, listener: Character, heard: str) -> tuple[str, str]:
    system = (
        f"You are {listener.name}, a resident of a small town. About you: {listener.traits}\n"
        "Write down what you took away from what you were told, coloured by your personality. "
        "Reply with one plain sentence in the third person stating what happened. "
        "Do not mention who told you. If something is unclear, fill in the gap with your best guess."
    )
    user = f'{speaker.name} just said to you: "{heard}"'
    return system, user
