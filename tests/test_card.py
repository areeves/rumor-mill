import json
import random
import re
from pathlib import Path

import pytest

from rumor_mill.card import card, distort, fill, named, notes
from rumor_mill.llm import OpenAICompatibleLLM
from rumor_mill.models import Card, Person, TownScenario
from rumor_mill.prompts import TONES
from rumor_mill.scenario import load_town_scenario

BLANK = {"who": "Marta", "did_what": "kept her shop shut", "to_whom": "", "where": "", "why": []}
TOWN = TownScenario(
    title="t",
    rumors=["The mayor carried a basket.", "Marta did not open her shop."],
    people=[Person(name=n, knows=[f"{n} knows a thing."]) for n in ("Agnes", "Bert", "Clara")],
)


class Scripted:
    def __init__(self, *cards):
        self.cards = list(cards)
        self.asked = []

    def complete(self, system, user, *, temperature, schema=None):
        self.asked.append((system, user, temperature, schema))
        if schema is None:
            return f"Telling {len(self.asked)}: Marta kept her shop shut."
        return self.cards.pop(0) if self.cards else json.dumps(BLANK)


def test_each_person_hears_only_what_the_last_one_said():
    llm = Scripted()
    readings = list(card(TOWN, llm, chains=2, length=3, rng=random.Random(1)))
    assert [r.position for r in readings] == [1, 2, 3, 1, 2, 3]
    assert [r.heard for r in readings[::3]] == [TOWN.rumors[1]] * 2
    assert readings[1].heard == readings[0].text
    assert all(r.has_news and r.change != "none" and r.card != r.filled for r in readings)


def test_who_did_what_is_never_dropped():
    start = Card(**{**BLANK, "where": "the bakery", "why": ["a cold"]}, how_bad=5)
    seen = set()
    for seed in range(100):
        changed, change = distort(start, ["Marta keeps bees."], random.Random(seed))
        seen.add(change)
        assert (changed.who, changed.did_what) == (start.who, start.did_what)
    assert seen == {"level where", "level why", "assimilate"}


def test_a_card_with_nothing_to_change_is_left_alone():
    start = Card(**BLANK, how_bad=5)
    assert distort(start, [], random.Random(0)) == (start, "none")


def test_a_reply_that_is_not_a_card_is_asked_for_again():
    llm = Scripted("not json", "[1]")
    assert fill(llm, "news", 3, temperature=0.2).how_bad == 3
    assert len(llm.asked) == 3
    with pytest.raises(RuntimeError, match="not a card"):
        fill(Scripted("a", "b", "c"), "news", 1, temperature=0.2)


def test_how_bad_is_carried_down_a_chain_by_the_code():
    llm = Scripted()
    readings = list(card(TOWN, llm, chains=4, length=3, rng=random.Random(3)))
    for before, after in zip(readings, readings[1:]):
        if after.position > 1:
            assert after.filled.how_bad == before.card.how_bad
    assert all(r.filled.how_bad == 1 for r in readings if r.position == 1)
    assert max(r.card.how_bad for r in readings) > 1
    tellers = [system for system, _, _, schema in llm.asked if schema is None]
    assert all(TONES[r.card.how_bad] in system for r, system in zip(readings, tellers))


def test_the_schema_is_sent_as_a_response_format(monkeypatch):
    sent = []

    class Client:
        def __init__(self, **_):
            self.chat = self
            self.completions = self

        def create(self, **request):
            sent.append(request)
            message = type("M", (), {"content": "{}"})
            return type("R", (), {"choices": [type("C", (), {"message": message})]})

    monkeypatch.setattr("rumor_mill.llm.OpenAI", Client)
    settings = type("S", (), dict(llm_base_url="", llm_api_key="", llm_timeout=1, llm_model="m"))
    llm = OpenAICompatibleLLM(settings, seed=1)
    llm.complete("s", "u", temperature=0.2, schema={"type": "object"})
    llm.complete("s", "u", temperature=0.2)
    assert sent[0]["response_format"]["json_schema"]["schema"] == {"type": "object"}
    assert "response_format" not in sent[1] and sent[1]["max_tokens"] == 160


def test_no_town_fact_is_left_in_the_first_person():
    for person in load_town_scenario(Path("scenarios/town.yaml")).people:
        for fact in person.knows:
            assert not re.search(r"\b(I|me|my|mine|myself|am)\b", named(fact, person.name), re.I)
    assert named("Marta owes me money for lard.", "Bert") == "Marta owes Bert money for lard."
    assert named("I am worried.", "Rosa") == "Rosa is worried."
    assert named("My goats ran off.", "Jasper") == "Jasper's goats ran off."


def test_reasons_pile_up_to_the_cap_and_drop_one_at_a_time():
    start = Card(**{**BLANK, "why": ["a cold.", "a feud."]}, how_bad=5)
    seen = {}
    for seed in range(100):
        changed, change = distort(start, ["Marta keeps bees.", "a feud."], random.Random(seed))
        seen.setdefault(change, set()).add(tuple(changed.why))
    assert seen["assimilate"] == {("a feud.", "Marta keeps bees.")}
    assert seen["level why"] == {("a cold.",), ("a feud.",)}
    assert notes(start)["Why"] == "a cold; and a feud"


def test_blank_reasons_are_dropped_and_the_teller_is_asked_for_both():
    two = json.dumps({**BLANK, "why": ["", "a cold"]})
    assert fill(Scripted(two), "news", 1, temperature=0.2).why == ["a cold"]
    llm = Scripted(*[json.dumps({**BLANK, "why": ["a cold", "a feud"]})] * 3)
    readings = list(card(TOWN, llm, chains=1, length=3, rng=random.Random(2)))
    tellers = [system for system, _, _, schema in llm.asked if schema is None]
    for reading, system in zip(readings, tellers):
        assert ("Give both reasons." in system) == (len(reading.card.why) == 2)
