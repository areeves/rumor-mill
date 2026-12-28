import random
from pathlib import Path

import typer
from openai import OpenAIError
from rich.console import Console
from rich.markup import escape

from . import interest as scoring
from . import prompts, report
from .absorb import CONDITIONS, NEWS, OLD
from .absorb import absorb as absorb_samples
from .config import Settings
from .fade import AFTER, ALONE
from .fade import NEWS as FADE_NEWS
from .fade import fade as fade_chains
from .llm import OpenAICompatibleLLM
from .mix import mix as mix_stories
from .scenario import load_mix_scenario, load_scenario, load_town_scenario
from .simulation import simulate
from .store import RunLog
from .topology import chain
from .town import CUT_WORDS, Interest, spread

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Watch a rumor mutate as it spreads.")
console = Console()

RUNS = typer.Option(Path("runs"), help="Where run logs are kept.")


@app.command()
def run(
    scenario: Path = typer.Option(Path("scenarios/missing_pie.yaml"), help="Scenario file."),
    length: int = typer.Option(None, min=2, help="Use only the first N characters."),
    mishear: float = typer.Option(0.15, min=0, max=1, help="Chance each word is lost."),
    temperature: float = typer.Option(0.9, min=0, help="Temperature for retelling."),
    memory_words: int = typer.Option(
        prompts.MEMORY_WORDS, min=1, help="Most words a listener remembers."
    ),
    seed: int = typer.Option(None, help="Random if omitted."),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show what was said and heard."),
    runs: Path = RUNS,
) -> None:
    """Pass one event down a chain of characters."""
    town = load_scenario(scenario)
    if length:
        town.characters = town.characters[:length]
    seed = random.randrange(2**31) if seed is None else seed
    settings = Settings()
    llm = OpenAICompatibleLLM(settings, seed=seed)
    log = RunLog.create(
        runs,
        {
            "scenario": town.model_dump(),
            "model": settings.llm_model,
            "seed": seed,
            "prompt_version": prompts.VERSION,
            "mishear": mishear,
            "temperature": temperature,
            "memory_words": memory_words,
        },
    )
    console.print(f"[dim]{town.title} | {settings.llm_model} | seed {seed}[/]")

    versions = []
    try:
        for version in simulate(
            town,
            llm,
            chain(town.characters),
            rng=random.Random(seed),
            mishear_rate=mishear,
            tell_temperature=temperature,
            memory_words=memory_words,
        ):
            log.append(version)
            versions.append(version)
            report.show_version(console, version, verbose=verbose)
    except (OpenAIError, RuntimeError) as error:
        console.print(f"[red]Model call failed:[/] {error}")
        console.print(f"Partial run saved in {log.path}")
        raise typer.Exit(1)

    console.print()
    report.show_summary(console, versions)
    console.print(f"[dim]{llm.calls} model calls. Saved in {log.path}[/]")


@app.command()
def mix(
    scenario: Path = typer.Option(Path("scenarios/two_events.yaml"), help="Scenario file."),
    samples: int = typer.Option(10, min=1, help="Number of listeners."),
    temperature: float = typer.Option(0.7, min=0, help="Temperature for remembering."),
    seed: int = typer.Option(None, help="Random if omitted."),
    runs: Path = typer.Option(Path("runs/mix"), help="Where run logs are kept."),
) -> None:
    """Show listeners two events and see whether their memories muddle them."""
    stories = load_mix_scenario(scenario)
    seed = random.randrange(2**31) if seed is None else seed
    settings = Settings()
    llm = OpenAICompatibleLLM(settings, seed=seed)
    log = RunLog.create(
        runs,
        {
            "scenario": stories.model_dump(),
            "model": settings.llm_model,
            "seed": seed,
            "mix_version": prompts.MIX_VERSION,
            "temperature": temperature,
            "memory_words": prompts.MEMORY_WORDS,
        },
    )
    console.print(f"[dim]{stories.title} | {settings.llm_model} | seed {seed}[/]")
    try:
        for sample in mix_stories(stories, llm, samples=samples, temperature=temperature):
            with (log.path / "samples.jsonl").open("a", encoding="utf-8") as f:
                f.write(sample.model_dump_json() + "\n")
            console.print(
                f"\n[bold]{sample.id}.[/] [dim]words kept from each event: "
                f"{sample.kept[0]} and {sample.kept[1]}[/]"
            )
            console.print(escape(sample.text))
    except (OpenAIError, RuntimeError) as error:
        console.print(f"[red]Model call failed:[/] {error}")
        console.print(f"Partial run saved in {log.path}")
        raise typer.Exit(1)
    console.print(f"\n[dim]{llm.calls} model calls. Saved in {log.path}[/]")


@app.command()
def town(
    scenario: Path = typer.Option(Path("scenarios/town.yaml"), help="Scenario file."),
    pass_on: bool = typer.Option(
        False, "--chain", help="Pass each reading on, not the original rumor."
    ),
    tell: int = typer.Option(
        0, min=0, help="Pass each reading to the next N people. 1 is the same as --chain."
    ),
    firsthand: int = typer.Option(
        1,
        min=1,
        help="With --tell, --chain or --interest: how many hear each later rumor as it really is.",
    ),
    interest: bool = typer.Option(
        False, "--interest", help="Let each person's interest decide how many they tell."
    ),
    quiet_below: float = typer.Option(
        scoring.QUIET_BELOW, min=0, help="With --interest: lower scores tell nobody. 0 for never."
    ),
    loud_above: float = typer.Option(
        scoring.LOUD_ABOVE, min=0, help="With --interest: scores from here tell three."
    ),
    background: bool = typer.Option(True, help="Give people their own facts."),
    temperature: float = typer.Option(0.7, min=0, help="Temperature for readings."),
    seed: int = typer.Option(None, help="Random if omitted."),
    runs: Path = typer.Option(Path("runs/town"), help="Where run logs are kept."),
) -> None:
    """See what the same news means to people who know different things."""
    if pass_on and tell > 1:
        raise typer.BadParameter("use either --chain or --tell, not both")
    if interest and (tell or pass_on):
        raise typer.BadParameter("--interest decides who is told; drop --tell and --chain")
    if interest and not background:
        raise typer.BadParameter("--interest needs people's own facts")
    tell = tell or int(pass_on)
    people = load_town_scenario(scenario)
    if firsthand > 1 and not (tell or interest):
        raise typer.BadParameter("--firsthand needs --tell, --chain or --interest")
    if firsthand > len(people.people):
        raise typer.BadParameter("--firsthand is more than the number of people")
    seed = random.randrange(2**31) if seed is None else seed
    settings = Settings()
    llm = OpenAICompatibleLLM(settings, seed=seed)
    listening, scores_meta = None, {}
    if interest:
        listening = Interest(_embedder(settings), quiet_below, loud_above)
        scores_meta = {
            "interest": {
                "embed_model": settings.embed_model,
                "judge_version": prompts.JUDGE_VERSION,
                "ambiguity": scoring.AMBIGUITY,
                "one_version": scoring.ONE_VERSION,
                "quiet_below": quiet_below,
                "loud_above": loud_above,
            }
        }
    log = RunLog.create(
        runs,
        {
            **scores_meta,
            "scenario": people.model_dump(),
            "model": settings.llm_model,
            "seed": seed,
            "town_version": prompts.TOWN_VERSION,
            "temperature": temperature,
            "tell": tell,
            "firsthand": firsthand,
            "background": background,
            "memory_words": prompts.MEMORY_WORDS,
            "cut_words": CUT_WORDS,
        },
    )
    console.print(f"[dim]{people.title} | {settings.llm_model} | seed {seed}[/]")
    rumor = 0
    reached: dict[int, set[str]] = {}
    try:
        for reading in spread(
            people,
            llm,
            tell=tell,
            firsthand=firsthand,
            interest=listening,
            background=background,
            temperature=temperature,
        ):
            with (log.path / "readings.jsonl").open("a", encoding="utf-8") as f:
                f.write(reading.model_dump_json() + "\n")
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
    except (OpenAIError, RuntimeError) as error:
        console.print(f"[red]Model call failed:[/] {error}")
        console.print(f"Partial run saved in {log.path}")
        raise typer.Exit(1)
    if interest:
        console.print()
        for number, names in reached.items():
            console.print(f"Rumor {number} reached {len(names)} of {len(people.people)} people.")
    console.print(f"\n[dim]{llm.calls} model calls. Saved in {log.path}[/]")


@app.command()
def absorb(
    scenario: Path = typer.Option(Path("scenarios/town.yaml"), help="Scenario file."),
    person: str = typer.Option(None, help="Who listens. The first person if omitted."),
    samples: int = typer.Option(20, min=1, help="Readings per condition."),
    news: str = typer.Option(NEWS, help="Pattern showing the second rumor survived."),
    old: str = typer.Option(OLD, help="Pattern showing the first rumor came in."),
    temperature: float = typer.Option(0.7, min=0, help="Temperature for readings."),
    seed: int = typer.Option(None, help="Random if omitted."),
    runs: Path = typer.Option(Path("runs/absorb"), help="Where run logs are kept."),
) -> None:
    """See whether the first rumor swallows the second on its first hearing."""
    people = load_town_scenario(scenario)
    if len(people.rumors) < 2:
        raise typer.BadParameter("the scenario needs two rumors")
    found = {p.name: p for p in people.people}
    person = person or people.people[0].name
    if person not in found:
        raise typer.BadParameter(f"no one called {person}; choose from {', '.join(found)}")
    seed = random.randrange(2**31) if seed is None else seed
    settings = Settings()
    llm = OpenAICompatibleLLM(settings, seed=seed)
    log = RunLog.create(
        runs,
        {
            "scenario": people.model_dump(),
            "person": person,
            "model": settings.llm_model,
            "seed": seed,
            "town_version": prompts.TOWN_VERSION,
            "temperature": temperature,
            "samples": samples,
            "news": news,
            "old": old,
            "memory_words": prompts.MEMORY_WORDS,
            "cut_words": CUT_WORDS,
        },
    )
    console.print(f"[dim]{person} | {settings.llm_model} | seed {seed}[/]")
    counts = {condition: [0, 0, 0] for condition in CONDITIONS}  # readings, news, old
    failed = False
    try:
        for result in absorb_samples(
            people,
            found[person],
            llm,
            samples=samples,
            news=news,
            old=old,
            temperature=temperature,
        ):
            with (log.path / "samples.jsonl").open("a", encoding="utf-8") as f:
                f.write(result.model_dump_json() + "\n")
            count = counts[result.condition]
            count[0] += 1
            count[1] += result.has_news
            count[2] += result.has_old
            mark = "news kept" if result.has_news else "news lost"
            console.print(f"\n[bold]{result.sample}. {result.condition}[/] [dim]{mark}[/]")
            console.print(escape(result.text))
    except (OpenAIError, RuntimeError) as error:
        console.print(f"[red]Model call failed:[/] {error}")
        failed = True
    console.print()
    for condition, (total, kept, came_in) in counts.items():
        console.print(
            f"{condition:18} news kept {kept:2} of {total:2}, first rumor in {came_in:2} of {total:2}"
        )
    console.print(f"\n[dim]{llm.calls} model calls. Saved in {log.path}[/]")
    if failed:
        raise typer.Exit(1)


@app.command()
def fade(
    scenario: Path = typer.Option(Path("scenarios/town.yaml"), help="Scenario file."),
    chains: int = typer.Option(10, min=1, help="Chains per condition."),
    length: int = typer.Option(8, min=2, help="People in each chain."),
    news: str = typer.Option(FADE_NEWS, help="Pattern showing the second rumor survived."),
    separate: bool = typer.Option(
        False, "--separate", help="Keep the news apart from the reason given for it."
    ),
    reasons_only: bool = typer.Option(
        False, "--reasons-only", help="Pass on only what each person thinks is behind the news."
    ),
    one_fact: bool = typer.Option(
        False, "--one-fact", help="Give each listener only the fact closest to what they heard."
    ),
    temperature: float = typer.Option(0.7, min=0, help="Temperature for readings."),
    seed: int = typer.Option(None, help="Random if omitted."),
    runs: Path = typer.Option(Path("runs/fade"), help="Where run logs are kept."),
) -> None:
    """Follow the second rumor down many short chains to see where its news is lost."""
    people = load_town_scenario(scenario)
    if len(people.rumors) < 2:
        raise typer.BadParameter("the scenario needs two rumors")
    if length > len(people.people):
        raise typer.BadParameter("--length is more than the number of people")
    if separate and reasons_only:
        raise typer.BadParameter("use either --separate or --reasons-only, not both")
    if one_fact and (separate or reasons_only):
        raise typer.BadParameter("--one-fact does not combine with --separate or --reasons-only")
    seed = random.randrange(2**31) if seed is None else seed
    settings = Settings()
    llm = OpenAICompatibleLLM(settings, seed=seed)
    closest = scoring.Stakes(_embedder(settings)) if one_fact else None
    log = RunLog.create(
        runs,
        {
            "scenario": people.model_dump(),
            "model": settings.llm_model,
            "seed": seed,
            "town_version": prompts.TOWN_VERSION,
            "temperature": temperature,
            "chains": chains,
            "length": length,
            "news": news,
            "memory_words": prompts.MEMORY_WORDS,
            "cut_words": CUT_WORDS,
            "separate": separate,
            **(
                {"separate_version": prompts.SEPARATE_VERSION, "part_words": prompts.PART_WORDS}
                if separate
                else {}
            ),
            "reasons_only": reasons_only,
            **({"reason_version": prompts.REASON_VERSION} if reasons_only else {}),
            "one_fact": one_fact,
            **(
                {"one_fact_version": prompts.ONE_FACT_VERSION, "embed_model": settings.embed_model}
                if one_fact
                else {}
            ),
        },
    )
    console.print(f"[dim]{people.title} | {settings.llm_model} | seed {seed}[/]")
    unsplit = 0
    # For each condition and position: readings of the second rumor, and matches.
    counts = {condition: [[0, 0] for _ in range(length)] for condition in (AFTER, ALONE)}
    failed = False
    try:
        for reading in fade_chains(
            people,
            llm,
            chains=chains,
            length=length,
            news=news,
            temperature=temperature,
            separate=separate,
            reasons_only=reasons_only,
            one_fact=closest,
        ):
            unsplit += separate and not reading.why
            with (log.path / "readings.jsonl").open("a", encoding="utf-8") as f:
                f.write(reading.model_dump_json() + "\n")
            if reading.rumor == 2:
                count = counts[reading.condition][reading.position - 1]
                count[0] += 1
                count[1] += reading.has_news
            console.print(
                f"\n[bold]Chain {reading.chain}, {reading.condition}, rumor {reading.rumor}, "
                f"{escape(reading.holder)}[/]"
            )
            console.print(escape(reading.text))
    except (OpenAIError, RuntimeError) as error:
        console.print(f"[red]Model call failed:[/] {error}")
        failed = True
    console.print("\nReadings that still match the news (a rough word match):")
    for position, person in enumerate(people.people[:length]):
        line = f"{position + 1:2}. {escape(person.name):8}"
        for condition, found in counts.items():
            total, kept = found[position]
            line += f"  {condition} {kept:2} of {total:2}"
        console.print(line)
    if separate:
        console.print(f"Replies that did not split into two parts: {unsplit}")
    console.print(f"\n[dim]{llm.calls} model calls. Saved in {log.path}[/]")
    if failed:
        raise typer.Exit(1)


def _embedder(settings: Settings) -> scoring.Embed:
    try:
        return scoring.local_embedder(settings.embed_model, settings.embed_cache)
    except (OSError, ValueError) as error:
        console.print(f"[red]Could not load the embedding model:[/] {escape(str(error))}")
        raise typer.Exit(1)


@app.command()
def stakes(
    scenario: Path = typer.Option(Path("scenarios/town.yaml"), help="Scenario file."),
) -> None:
    """Show how much each person has at stake in each rumor. Needs no model server."""
    people = load_town_scenario(scenario)
    measure = scoring.Stakes(_embedder(Settings()))
    for rumor in people.rumors:
        found = {p.name: measure.stake([rumor], p.knows) for p in people.people}
        console.print(f"\n[bold]{escape(rumor)}[/]")
        for name, value in sorted(found.items(), key=lambda item: -item[1]):
            rank = scoring.rank(value, list(found.values()))
            console.print(f"{escape(name):8} similarity {value:.3f}  rank {rank:.2f}")


@app.command()
def show(
    path: Path = typer.Argument(None, help="A run directory. Latest if omitted."),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
    runs: Path = RUNS,
) -> None:
    """Replay a saved run."""
    log = RunLog(path) if path else RunLog.latest(runs)
    if log is None or not log.versions_file.exists():
        console.print("No saved run found.")
        raise typer.Exit(1)
    for version in log.read():
        report.show_version(console, version, verbose=verbose)
