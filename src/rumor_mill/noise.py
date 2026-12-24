import random
import re

GAP = "..."


def mishear(text: str, rate: float, rng: random.Random) -> str:
    """Replace each word with a gap with probability `rate`."""
    words = [GAP if rng.random() < rate else w for w in text.split()]
    return re.sub(r"(\.\.\. )+\.\.\.", GAP, " ".join(words))


def similarity(a: str, b: str) -> float:
    """Jaccard overlap of the words used. Crude, but free and repeatable."""
    x, y = (set(re.findall(r"[a-z0-9']+", s.lower())) for s in (a, b))
    return len(x & y) / len(x | y) if x | y else 1.0
