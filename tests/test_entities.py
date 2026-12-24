import random
from pathlib import Path

from rumor_mill.entities import mentioned, track
from rumor_mill.scenario import load_scenario
from rumor_mill.simulation import simulate
from rumor_mill.topology import chain

SCENARIO = Path(__file__).parent.parent / "scenarios" / "missing_pie.yaml"


def test_whole_words_and_plurals():
    terms = {"pie": ["pie"], "fox": ["fox"]}
    assert mentioned("Two PIES and some foxes.", terms) == ["pie", "fox"]
    assert mentioned("A piece of foxglove.", terms) == []


def test_the_event_contains_every_original_and_no_newcomer():
    town = load_scenario(SCENARIO)
    assert track(town.event, town) == (list(town.entities), [])


def test_each_memory_is_tracked():
    class Fixed:
        def complete(self, system, user, *, temperature):
            return "The librarian's goats ate the pie."

    town = load_scenario(SCENARIO)
    pairs = list(chain(town.characters))[:1]
    version = list(simulate(town, Fixed(), pairs, rng=random.Random(1)))[1]
    assert version.kept == ["pie"]
    assert version.new == ["librarian", "goat"]
