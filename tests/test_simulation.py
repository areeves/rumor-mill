import random
from pathlib import Path

from rumor_mill import prompts
from rumor_mill.absorb import CONDITIONS, absorb
from rumor_mill.fade import AFTER, ALONE, fade
from rumor_mill.interest import Stakes, classify, reach
from rumor_mill.llm import clean
from rumor_mill.mix import mix
from rumor_mill.noise import mishear, similarity
from rumor_mill.scenario import load_mix_scenario, load_scenario, load_town_scenario
from rumor_mill.simulation import compress, simulate, strip_address
from rumor_mill.topology import chain
from rumor_mill.town import Interest, split_reading, spread

SCENARIO = Path(__file__).parent.parent / "scenarios" / "missing_pie.yaml"


class FakeLLM:
    def __init__(self):
        self.prompts = []

    def complete(self, system, user, *, temperature):
        self.prompts.append(system + user)
        return f"reply {len(self.prompts)}"


def run_chain():
    town = load_scenario(SCENARIO)
    llm = FakeLLM()
    versions = list(simulate(town, llm, chain(town.characters), rng=random.Random(1)))
    return town, llm, versions


def test_chain_reaches_everyone_and_links_parents():
    town, llm, versions = run_chain()
    assert [v.holder for v in versions] == [c.name for c in town.characters]
    assert [v.parent_id for v in versions] == [None, *range(len(town.characters) - 1)]
    assert len(llm.prompts) == 2 * (len(town.characters) - 1)


def test_only_the_witness_sees_the_original():
    town, llm, _ = run_chain()
    assert [i for i, p in enumerate(llm.prompts) if town.event in p] == [0]


def test_recall_is_not_told_who_is_involved():
    town = load_scenario(SCENARIO)
    speaker, listener = town.characters[:2]
    text = "".join(prompts.recall(speaker, listener, "a pie is gone"))
    assert speaker.name not in text and listener.name not in text


def test_noise_and_cleanup():
    assert mishear("a b c", 0, random.Random(1)) == "a b c"
    assert mishear("a b c", 1, random.Random(1)) == "..."
    assert similarity("The pie!", "the pie") == 1
    assert similarity("pie", "goat") == 0
    assert clean('<think>hmm</think>\n "Hello\nthere" ') == "Hello there"
    assert clean("News: The pie is gone.") == "The pie is gone."
    assert clean("Good news: pie.") == "Good news: pie."
    assert clean("A draft of it. </think> The pie is gone.") == "The pie is gone."
    assert clean("The pie is gone. </think>") == "The pie is gone."
    assert clean("</think>") == ""


def test_leading_address_is_not_heard():
    assert strip_address("Bert, the pie is gone.", "Bert") == "The pie is gone."
    assert strip_address("Bert's pie is gone.", "Bert") == "Bert's pie is gone."
    assert strip_address("The pie, Bert, is gone.", "Bert") == "The pie, Bert, is gone."

    class Addressing:
        def complete(self, system, user, *, temperature):
            return "Bert, the pie is gone."

    town = load_scenario(SCENARIO)
    pairs = list(chain(town.characters))[:1]
    version = list(simulate(town, Addressing(), pairs, rng=random.Random(1)))[1]
    assert version.told == "Bert, the pie is gone."
    assert version.heard == "The pie is gone."


def test_compress_ends_cleanly():
    assert compress("A dog ran. It hid.", 5) == "A dog ran. It hid."
    assert compress("A dog ran. It hid well.", 5) == "A dog ran."
    assert compress("A dog ran, then it hid well.", 5) == "A dog ran."
    assert compress("one two three four", 3) == "one two three."
    assert compress('He said "run!" Then he hid.', 4) == 'He said "run!"'
    # A gap from mishearing does not end a sentence.
    assert compress("The dog took a... red pie, and left.", 6) == "The dog took a... red pie."


def test_compress_keeps_titles_with_names():
    text = "The mayor fell. A neighbor, Mr. Grimes, found the goat."
    assert compress(text, 7) == "The mayor fell."
    assert compress("We saw Mr. Grimes run off.", 3) == "We saw."
    assert compress("Ask Dr. Hale. She knows.", 3) == "Ask Dr. Hale."


def test_only_the_capped_memory_is_carried_forward():
    class Rambling:
        def __init__(self):
            self.prompts = []

        def complete(self, system, user, *, temperature):
            self.prompts.append(user)
            return "The dog ran. The mayor followed it home."

    town = load_scenario(SCENARIO)
    llm = Rambling()
    pairs = list(chain(town.characters))[:2]
    versions = list(simulate(town, llm, pairs, rng=random.Random(1), memory_words=3))
    assert versions[0].text == town.event
    assert versions[1].text == "The dog ran."
    assert versions[1].recalled == "The dog ran. The mayor followed it home."
    # The second speaker is prompted with the cut memory only.
    assert llm.prompts[2].endswith("this news: The dog ran.")


def test_mix_gives_each_listener_both_events_in_turn():
    class Echo:
        def complete(self, system, user, *, temperature):
            return "Marta found the mayor's basket."

    stories = load_mix_scenario(SCENARIO.parent / "two_events.yaml")
    samples = list(mix(stories, Echo(), samples=2))
    assert samples[0].heard == stories.events
    assert samples[1].heard == stories.events[::-1]
    # "Marta" and "found" come from the first event, "mayor" and "basket" from the second.
    assert samples[0].kept == [2, 2]


def test_town_readings_join_memory_and_can_be_passed_on():
    town = load_town_scenario(SCENARIO.parent / "town.yaml")
    first, second = town.people[:2]

    llm = FakeLLM()
    readings = list(spread(town, llm))
    assert len(readings) == len(town.rumors) * len(town.people)
    assert all(r.heard == town.rumors[r.rumor - 1] for r in readings)
    later = readings[len(town.people)]
    assert later.holder == first.name
    assert later.memory == [*first.knows, readings[0].text]

    chained = list(spread(town, FakeLLM(), tell=1, background=False))
    assert chained[0].heard == town.rumors[0]
    assert chained[1].holder == second.name
    assert chained[1].heard == chained[0].text
    assert chained[1].memory == []
    assert chained[len(town.people)].heard == town.rumors[1]


def test_telling_two_people_lets_versions_meet():
    town = load_town_scenario(SCENARIO.parent / "town.yaml")
    town.rumors = town.rumors[:1]
    names = [p.name for p in town.people]
    readings = list(spread(town, FakeLLM(), tell=2, background=False))

    assert [(r.holder, r.source) for r in readings[:5]] == [
        (names[0], None),
        (names[1], names[0]),
        (names[2], names[0]),
        (names[2], names[1]),
        (names[3], names[1]),
    ]
    assert len(readings) == 2 * len(names) - 2
    # The third person reads the second telling against the first.
    assert readings[3].heard == readings[1].text
    assert readings[3].memory == [readings[2].text]
    # They pass on their last reading.
    later = [r for r in readings if r.source == names[2]]
    assert [r.heard for r in later] == [readings[3].text] * 2


def test_firsthand_people_hear_later_rumors_as_they_are():
    town = load_town_scenario(SCENARIO.parent / "town.yaml")
    names = [p.name for p in town.people]
    readings = list(spread(town, FakeLLM(), tell=2, firsthand=4, background=False))

    def direct(number):
        return [(r.holder, r.heard) for r in readings if r.rumor == number and not r.source]

    assert direct(1) == [(names[0], town.rumors[0])]
    assert direct(2) == [(names[i], town.rumors[1]) for i in (0, 5, 10, 15)]
    # They hear only the rumor itself, not their tellers as well.
    for i in (5, 10, 15):
        assert sum(r.rumor == 2 and r.holder == names[i] for r in readings) == 1


def one_way(texts):
    """An embedder that finds everything equally close, so every stake ranks 1."""
    return [[1.0] for _ in texts]


class Judge(FakeLLM):
    """A FakeLLM that answers comparisons with a fixed label."""

    def __init__(self, label):
        super().__init__()
        self.label = label

    def complete(self, system, user, *, temperature):
        if system.startswith("You compare"):
            return self.label
        return super().complete(system, user, temperature=temperature)


def test_interested_people_tell_three():
    town = load_town_scenario(SCENARIO.parent / "town.yaml")
    town.rumors = town.rumors[:1]
    names = [p.name for p in town.people]
    readings = list(spread(town, Judge("CONFLICTS."), interest=Interest(one_way)))

    # One version, stake rank 1: score 0.5, so three are told.
    assert (readings[0].tells, readings[0].agreement) == (3, None)
    fourth = [r for r in readings if r.holder == names[3]]
    assert [r.source for r in fourth] == names[:3]
    assert {r.agreement for r in fourth} == {"CONFLICTS"}
    assert fourth[0].judgements == ["CONFLICTS."]


def test_a_rumor_nobody_cares_about_dies():
    town = load_town_scenario(SCENARIO.parent / "town.yaml")
    listening = Interest(one_way, quiet_below=2, loud_above=3)
    readings = list(spread(town, Judge("SAME"), interest=listening, firsthand=2))

    # The first hearer still tells one person, who tells nobody. The second rumor
    # starts again from each of its two witnesses.
    names = [p.name for p in town.people]
    assert [(r.rumor, r.holder, r.tells) for r in readings] == [
        (1, names[0], 1),
        (1, names[1], 0),
        (2, names[0], 1),
        (2, names[1], 0),
        (2, names[10], 1),
        (2, names[11], 0),
    ]


def test_scoring():
    assert classify("**Conflicts.**") == "CONFLICTS"
    assert classify("I cannot tell") == "ADDS"
    assert [reach(s) for s in (0.0, 0.05, 0.34, 0.35)] == [0, 1, 1, 3]
    stakes = Stakes(lambda texts: [[1.0, 0.0] if "milk" in t else [0.0, 1.0] for t in texts])
    assert stakes.stake(["milk"], ["owls", "more milk"]) == 1.0
    assert stakes.stake(["milk"], ["owls"]) == 0.0


def test_absorb_varies_what_the_listener_holds():
    town = load_town_scenario(SCENARIO.parent / "town.yaml")
    person = town.people[0]
    llm = FakeLLM()
    results = list(absorb(town, person, llm, samples=2))

    assert [r.condition for r in results] == list(CONDITIONS) * 2
    assert len(llm.prompts) == 2 * (1 + len(CONDITIONS))
    memories = {r.condition: r.memory for r in results[:4]}
    earlier = results[0].earlier
    assert memories["facts and earlier"] == [*person.knows, earlier]
    assert memories["facts only"] == person.knows
    assert memories["earlier only"] == [earlier]
    assert memories["nothing"] == []
    assert results[4].earlier != earlier


def test_absorb_counts_words_from_each_rumor():
    town = load_town_scenario(SCENARIO.parent / "town.yaml")

    class Shop:
        def complete(self, system, user, *, temperature):
            return "Marta kept her shop CLOSED because of the mayor."

    result = next(absorb(town, town.people[0], Shop(), samples=1))
    assert result.has_news and result.has_old


def test_fade_runs_each_chain_with_and_without_the_first_rumor():
    town = load_town_scenario(SCENARIO.parent / "town.yaml")
    llm = FakeLLM()
    readings = list(fade(town, llm, chains=2, length=3))

    assert len(llm.prompts) == 2 * 3 * 3
    one = [r for r in readings if r.chain == 1]
    after = [r for r in one if r.condition == AFTER]
    alone = [r for r in one if r.condition == ALONE]
    assert [(r.rumor, r.position) for r in after] == [
        (1, 1), (1, 2), (1, 3), (2, 1), (2, 2), (2, 3)
    ]
    assert [(r.rumor, r.position) for r in alone] == [(2, 1), (2, 2), (2, 3)]
    assert alone[0].heard == town.rumors[1]
    assert alone[1].heard == alone[0].text
    assert alone[0].memory == town.people[0].knows
    assert after[3].memory == [*town.people[0].knows, after[0].text]


def test_split_reading_divides_news_from_reason():
    assert split_reading("**NEWS:** The shop stayed shut. WHY: A cold.", "Agnes") == (
        "The shop stayed shut.",
        "A cold.",
    )
    assert split_reading("The shop stayed shut.", "Agnes") == ("The shop stayed shut.", "")


def test_separate_parts_are_passed_on_and_only_the_news_is_matched():
    town = load_town_scenario(SCENARIO.parent / "town.yaml")

    class TwoParts:
        def complete(self, system, user, *, temperature):
            assert "WHY:" in user
            return "NEWS: A basket was seen. WHY: The shop is closed."

    readings = list(fade(town, TwoParts(), chains=1, length=2, separate=True))
    passed = "What happened: A basket was seen. Possible reason: The shop is closed."
    assert readings[1].heard == passed
    assert not any(r.has_news for r in readings)


def test_reasons_only_passes_each_guess_on():
    town = load_town_scenario(SCENARIO.parent / "town.yaml")
    llm = FakeLLM()
    readings = list(fade(town, llm, chains=1, length=2, reasons_only=True))

    assert all("what do you think is behind it" in p.lower() for p in llm.prompts)
    assert readings[1].heard == readings[0].text
    assert readings[1].why is None


def test_one_fact_shows_the_closest_fact_and_keeps_rumors_apart():
    town = load_town_scenario(SCENARIO.parent / "town.yaml")
    first, second = town.people[:2]
    favourites = {first.knows[2], second.knows[1]}
    # Whatever is heard is closest to each person's favourite fact.
    embed = lambda texts: [
        [0.0, 1.0] if t in {k for p in town.people for k in p.knows} - favourites else [1.0, 0.0]
        for t in texts
    ]
    llm = FakeLLM()
    readings = list(fade(town, llm, chains=1, length=2, one_fact=Stakes(embed)))

    after = [r for r in readings if r.condition == AFTER]
    alone = [r for r in readings if r.condition == ALONE]
    assert alone[0].memory == [first.knows[2]]
    assert alone[1].memory == [second.knows[1]]
    assert after[2].memory == [first.knows[2], after[0].text]
    prompt = llm.prompts[2]  # Agnes on the second rumor, after the first
    assert f"Rumors you heard earlier:\n- {after[0].text}" in prompt
    assert first.knows[0] not in prompt


def test_one_fact_without_earlier_readings_differs_only_in_the_facts():
    assert prompts.interpret("Agnes", ["A."], "News.") == prompts.interpret(
        "Agnes", ["A."], "News.", rumors=[]
    )
