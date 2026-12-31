"""Do a run, going only by what its meta.json says."""

import random
from collections import Counter

from rich.markup import escape

from . import report
from .card import card
from .fade import AFTER, ALONE, fade
from .llm import LLM
from .models import Scenario, TownScenario
from .simulation import simulate
from .store import RunLog
from .topology import chain
from .town import spread


def simulated(meta: dict, llm: LLM, run: RunLog, console, verbose: bool) -> None:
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


def townsfolk(meta: dict, llm: LLM, run: RunLog, console, verbose: bool) -> None:
    people = TownScenario.model_validate(meta["scenario"])
    rumor = 0
    for reading in spread(people, llm, temperature=meta["temperature"]):
        run.add_result(reading.model_dump_json())
        if reading.rumor != rumor:
            rumor = reading.rumor
            console.print(f"\n[bold]Rumor {rumor}:[/] {escape(people.rumors[rumor - 1])}")
        console.print(f"[bold]{escape(reading.holder)}[/]: {escape(reading.text)}")


def faded(meta: dict, llm: LLM, run: RunLog, console, verbose: bool) -> None:
    people = TownScenario.model_validate(meta["scenario"])
    length = meta["length"]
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
        ):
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


def carded(meta: dict, llm: LLM, run: RunLog, console, verbose: bool) -> None:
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
    "town": townsfolk,
    "fade": faded,
    "card": carded,
}


def unsupported(meta: dict) -> str | None:
    """Why a run made by an older version can no longer be done, or None if it can.

    Without this, one queued with a removed option would be done without it.
    """
    if meta["kind"] not in EXPERIMENTS:
        return f"there is no {meta['kind']} command any more"
    gone = ("tell", "interest", "separate", "reasons_only", "one_fact")
    if any(meta.get(key) for key in gone) or meta.get("background") is False:
        return "it used an option that has been removed"
    return None
