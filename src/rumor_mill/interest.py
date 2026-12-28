"""How many people someone tells, going by how much the news interests them.

Stake: how close what they heard is to the facts they started with, by embedding
similarity, ranked against how everyone's facts compare with the original rumor.
Ambiguity: whether the versions they heard agree, as classified by the model.
Their product decides whether they tell nobody, one person or three.
"""

from collections.abc import Callable, Sequence
from itertools import combinations

from . import prompts
from .llm import LLM

Embed = Callable[[list[str]], list[list[float]]]

# How unsettled each kind of news leaves someone, 0 to 1.
AMBIGUITY = {"SAME": 0.25, "ADDS": 0.5, "CONFLICTS": 1.0}
# With one version there is nothing to compare it with.
ONE_VERSION = 0.5
# A score below QUIET_BELOW tells nobody; from LOUD_ABOVE, tells LOUD people.
QUIET_BELOW = 0.05
LOUD_ABOVE = 0.35
LOUD = 3


def local_embedder(model: str, cache_dir: str | None = None) -> Embed:
    """A small CPU embedding model, downloaded on first use."""
    from fastembed import TextEmbedding  # slow to import, and only needed here

    encoder = TextEmbedding(model, cache_dir=cache_dir)
    return lambda texts: [vector.tolist() for vector in encoder.embed(texts)]


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    norm = (sum(x * x for x in a) * sum(y * y for y in b)) ** 0.5
    return sum(x * y for x, y in zip(a, b)) / norm if norm else 0.0


class Stakes:
    """Embedding similarity between news and what someone knows."""

    def __init__(self, embed: Embed):
        self.embed = embed
        self.vectors: dict[str, list[float]] = {}

    def _vector(self, text: str) -> list[float]:
        if text not in self.vectors:
            self.vectors[text] = self.embed([text])[0]
        return self.vectors[text]

    def stake(self, news: Sequence[str], facts: Sequence[str]) -> float:
        """The closest any version of the news comes to any one fact."""
        return max(cosine(self._vector(n), self._vector(f)) for n in news for f in facts)


def rank(value: float, reference: Sequence[float]) -> float:
    """The share of `reference` that is no higher than `value`, 0 to 1."""
    return sum(other <= value for other in reference) / len(reference)


def classify(reply: str) -> str:
    """The first label in a reply; ADDS, the middle one, if there is none."""
    words = (word.strip(".,:;!\"'*").upper() for word in reply.split())
    return next((w for w in words if w in AMBIGUITY), "ADDS")


def compare(llm: LLM, versions: Sequence[str]) -> tuple[str | None, list[str]]:
    """The sharpest difference between any two versions, and the raw replies."""
    found, replies = None, []
    for first, second in combinations(versions, 2):
        reply = llm.complete(*prompts.judge(first, second), temperature=0)
        replies.append(reply)
        label = classify(reply)
        if found is None or AMBIGUITY[label] > AMBIGUITY[found]:
            found = label
        if found == "CONFLICTS":
            break
    return found, replies


def reach(score: float, quiet_below: float = QUIET_BELOW, loud_above: float = LOUD_ABOVE) -> int:
    """How many of the next people someone with this score tells."""
    if score < quiet_below:
        return 0
    return LOUD if score >= loud_above else 1
