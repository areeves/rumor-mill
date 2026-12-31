import random
from pathlib import Path

from rumor_mill import prompts
from rumor_mill.fade import AFTER, ALONE, fade
from rumor_mill.llm import clean
from rumor_mill.noise import mishear, similarity
from rumor_mill.scenario import load_scenario, load_town_scenario
from rumor_mill.simulation import compress, simulate, strip_address
from rumor_mill.topology import chain
from rumor_mill.town import spread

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


def test_town_readings_join_memory_and_can_be_passed_down_a_chain():
    town = load_town_scenario(SCENARIO.parent / "town.yaml")
    first, second = town.people[:2]

    llm = FakeLLM()
    readings = list(spread(town, llm))
    assert len(readings) == len(town.rumors) * len(town.people)
    assert all(r.heard == town.rumors[r.rumor - 1] for r in readings)
    later = readings[len(town.people)]
    assert later.holder == first.name
    assert later.memory == [*first.knows, readings[0].text]

    chained = list(spread(town, FakeLLM(), chain=True))
    assert chained[0].heard == town.rumors[0]
    assert chained[1].holder == second.name
    assert chained[1].heard == chained[0].text
    assert chained[1].memory == second.knows
    assert chained[len(town.people)].heard == town.rumors[1]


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
