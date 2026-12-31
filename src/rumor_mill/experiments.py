"""Do a run, going only by what its meta.json says."""

import random
from collections import Counter

from rich.markup import escape

from . import interest as scoring
from . import report
from .absorb import CONDITIONS, absorb
from .card import card
from .fade import AFTER, ALONE, fade
from .llm import LLM
from .mix import mix
from .models import MixScenario, Scenario, TownScenario
from .simulation import simulate
from .store import RunLog
from .topology import chain
from .town import Interest, spread


def simulated(meta: dict, llm: LLM, run: RunLog, console, embed, verbose: bool) -> None:
    town = Scenario.model_validate(meta["scenario"])
    versions = []
    for version in simulate(
        town,
        llm,
        chain(town.characters),
        rng=random.Random(meta["seed"]),
        mishear_rate=meta["mishear"],
        tell_temperature=meta["temperature"],
        memory_words=meta["memory_words"],
    ):
        run.add_result(version.model_dump_json())
        versions.append(version)
        report.show_version(console, version, verbose=verbose)
    console.print()
    report.show_summary(console, versions)


def mixed(meta: dict, llm: LLM, run: RunLog, console, embed, verbose: bool) -> None:
    stories = MixScenario.model_validate(meta["scenario"])
    for sample in mix(
        stories,
        llm,
        samples=meta["samples"],
        temperature=meta["temperature"],
        memory_words=meta["memory_words"],
    ):
        run.add_result(sample.model_dump_json())
        console.print(
            f"\n[bold]{sample.id}.[/] [dim]words kept from each event: "
            f"{sample.kept[0]} and {sample.kept[1]}[/]"
        )
        console.print(escape(sample.text))


def townsfolk(meta: dict, llm: LLM, run: RunLog, console, embed, verbose: bool) -> None:
    people = TownScenario.model_validate(meta["scenario"])
    listening = None
    if "interest" in meta:
        settings = meta["interest"]
        listening = Interest(embed(), settings["quiet_below"], settings["loud_above"])
    rumor = 0
    reached: dict[int, set[str]] = {}
    for reading in spread(
        people,
        llm,
        tell=meta["tell"],
        firsthand=meta["firsthand"],
        interest=listening,
        background=meta["background"],
        temperature=meta["temperature"],
    ):
        run.add_result(reading.model_dump_json())
        if reading.rumor != rumor:
            rumor = reading.rumor
            console.print(f"\n[bold]Rumor {rumor}:[/] {escape(people.rumors[rumor - 1])}")
        source = f" [dim](from {escape(reading.source)})[/]" if reading.source else ""
        console.print(f"[bold]{escape(reading.holder)}[/]{source}: {escape(reading.text)}")
        reached.setdefault(reading.rumor, set()).add(reading.holder)
        if reading.tells is not None:
            console.print(
                f"  [dim]stake rank {reading.stake_rank:.2f}, "
                f"{(reading.agreement or 'one version').lower()}, tells {reading.tells}[/]"
            )
    if listening:
        console.print()
        for number, names in reached.items():
            console.print(f"Rumor {number} reached {len(names)} of {len(people.people)} people.")


def absorbed(meta: dict, llm: LLM, run: RunLog, console, embed, verbose: bool) -> None:
    people = TownScenario.model_validate(meta["scenario"])
    person = next(p for p in people.people if p.name == meta["person"])
    counts = {condition: [0, 0, 0] for condition in CONDITIONS}  # readings, news, old
    try:
        for result in absorb(
            people,
            person,
            llm,
            samples=meta["samples"],
            news=meta["news"],
            old=meta["old"],
            temperature=meta["temperature"],
        ):
            run.add_result(result.model_dump_json())
            count = counts[result.condition]
            count[0] += 1
            count[1] += result.has_news
            count[2] += result.has_old
            mark = "news kept" if result.has_news else "news lost"
            console.print(f"\n[bold]{result.sample}. {result.condition}[/] [dim]{mark}[/]")
            console.print(escape(result.text))
    finally:  # worth seeing even if the run stopped early
        console.print()
        for condition, (total, kept, came_in) in counts.items():
            console.print(
                f"{condition:18} news kept {kept:2} of {total:2}, "
                f"first rumor in {came_in:2} of {total:2}"
            )


def faded(meta: dict, llm: LLM, run: RunLog, console, embed, verbose: bool) -> None:
    people = TownScenario.model_validate(meta["scenario"])
    length, separate = meta["length"], meta["separate"]
    closest = scoring.Stakes(embed()) if meta.get("one_fact") else None
    unsplit = 0
    # For each condition and position: readings of the second rumor, and matches.
    counts = {condition: [[0, 0] for _ in range(length)] for condition in (AFTER, ALONE)}
    try:
        for reading in fade(
            people,
            llm,
            chains=meta["chains"],
            length=length,
            news=meta["news"],
            temperature=meta["temperature"],
            separate=separate,
            reasons_only=meta["reasons_only"],
            one_fact=closest,
        ):
            unsplit += separate and not reading.why
            run.add_result(reading.model_dump_json())
            if reading.rumor == 2:
                count = counts[reading.condition][reading.position - 1]
                count[0] += 1
                count[1] += reading.has_news
            console.print(
                f"\n[bold]Chain {reading.chain}, {reading.condition}, rumor {reading.rumor}, "
                f"{escape(reading.holder)}[/]"
            )
            console.print(escape(reading.text))
    finally:
        console.print("\nReadings that still match the news (a rough word match):")
        for position, person in enumerate(people.people[:length]):
            line = f"{position + 1:2}. {escape(person.name):8}"
            for condition, found in counts.items():
                total, kept = found[position]
                line += f"  {condition} {kept:2} of {total:2}"
            console.print(line)
        if separate:
            console.print(f"Replies that did not split into two parts: {unsplit}")


def carded(meta: dict, llm: LLM, run: RunLog, console, embed, verbose: bool) -> None:
    people = TownScenario.model_validate(meta["scenario"])
    length = meta["length"]
    counts = [[0, 0] for _ in range(length)]  # readings, matches
    changes: Counter[str] = Counter()
    try:
        for reading in card(
            people,
            llm,
            chains=meta["chains"],
            length=length,
            rng=random.Random(meta["seed"]),
            news=meta["news"],
            temperature=meta["temperature"],
            card_temperature=meta["card_temperature"],
            memory_words=meta["memory_words"],
        ):
            run.add_result(reading.model_dump_json())
            count = counts[reading.position - 1]
            count[0] += 1
            count[1] += reading.has_news
            changes[reading.change] += 1
            console.print(f"\n[bold]Chain {reading.chain}, {escape(reading.holder)}[/]")
            filled = " | ".join(
                ("; ".join(v) if isinstance(v, list) else str(v)) or "-"
                for v in reading.filled.model_dump().values()
            )
            console.print(f"[dim]card: {escape(filled)}[/]")
            console.print(
                f"[dim]change: {escape(reading.change)}, how bad now {reading.card.how_bad}[/]"
            )
            console.print(escape(reading.text))
    finally:
        console.print("\nReadings that still match the news (a rough word match):")
        for position, person in enumerate(people.people[:length]):
            total, kept = counts[position]
            console.print(f"{position + 1:2}. {escape(person.name):8}  {kept:2} of {total:2}")
        console.print("Changes: " + (", ".join(f"{k} {n}" for k, n in sorted(changes.items())) or "none"))


EXPERIMENTS = {
    "run": simulated,
    "mix": mixed,
    "town": townsfolk,
    "absorb": absorbed,
    "fade": faded,
    "card": carded,
}
