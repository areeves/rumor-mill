import random
from pathlib import Path

from rumor_mill import prompts
from rumor_mill.llm import clean
from rumor_mill.noise import mishear, similarity
from rumor_mill.scenario import load_scenario
from rumor_mill.simulation import simulate, strip_address, trim_start
from rumor_mill.topology import chain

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


def test_trim_drops_from_the_front():
    assert trim_start("A dog ran. It hid.", 5) == "A dog ran. It hid."
    assert trim_start("A dog ran. It hid well.", 5) == "It hid well."
    assert trim_start("one two three four", 3) == "Two three four"
    # A gap from mishearing does not end a sentence.
    assert trim_start("A dog ran. The dog took a... red pie.", 6) == "The dog took a... red pie."


class Scripted:
    """Recalls a long memory and answers requests to shorten it with `summary`."""

    def __init__(self, summary):
        self.summary = summary
        self.prompts = []

    def complete(self, system, user, *, temperature):
        self.prompts.append(user)
        if system.startswith("Rewrite"):
            return self.summary
        return "The dog ran. The mayor followed it home."


def two_hops(llm, memory_words):
    town = load_scenario(SCENARIO)
    pairs = list(chain(town.characters))[:2]
    return list(
        simulate(town, llm, pairs, rng=random.Random(1), memory_words=memory_words)
    )


def test_a_long_memory_is_summarized_and_only_that_is_carried_forward():
    llm = Scripted("Mayor chased dog.")
    version = two_hops(llm, 3)[1]
    assert version.recalled == "The dog ran. The mayor followed it home."
    assert version.summary == version.text == "Mayor chased dog."
    assert llm.prompts[2] == version.recalled
    assert llm.prompts[3].endswith("this news: Mayor chased dog.")


def test_a_summary_that_is_still_too_long_is_trimmed():
    version = two_hops(Scripted("The mayor chased the dog."), 3)[1]
    assert version.text == "Chased the dog."


def test_a_short_memory_is_not_summarized():
    version = two_hops(Scripted("unused"), 30)[1]
    assert version.summary is None and version.text == version.recalled
