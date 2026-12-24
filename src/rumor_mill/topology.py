"""Who talks to whom. Add new shapes (graph, rounds, ...) here."""

from collections.abc import Iterator

from .models import Character


def chain(characters: list[Character]) -> Iterator[tuple[Character, Character]]:
    yield from zip(characters, characters[1:])
