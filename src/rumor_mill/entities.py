"""Which people and things a memory mentions: a free, repeatable drift measure."""

import re

from .models import Scenario


def mentioned(text: str, terms: dict[str, list[str]]) -> list[str]:
    """Labels from `terms` with any of their words in `text`, plurals included."""
    found = []
    for label, words in terms.items():
        pattern = "|".join(re.escape(w) for w in words)
        if re.search(rf"\b(?:{pattern})(?:s|es)?\b", text, re.IGNORECASE):
            found.append(label)
    return found


def track(text: str, scenario: Scenario) -> tuple[list[str], list[str]]:
    """The original entities still mentioned, and the newcomers that have arrived."""
    return mentioned(text, scenario.entities), mentioned(text, scenario.newcomers)
