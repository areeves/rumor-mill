import random
import time
from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape

from . import interest as scoring
from . import prompts, report, worker
from .absorb import NEWS, OLD
from .card import CARD_TEMPERATURE
from .config import Settings
from .fade import NEWS as FADE_NEWS
from .scenario import load_mix_scenario, load_scenario, load_town_scenario
from .store import RunLog
from .town import CUT_WORDS

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Watch a rumor mutate as it spreads.")
console = Console()

RUNS = typer.Option(Path("runs"), help="Where run logs are kept.")


@app.command()
def run(
    ctx: typer.Context,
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
    meta = {
        "scenario": town.model_dump(),
        "model": Settings().llm_model,
        "seed": seed,
        "prompt_version": prompts.VERSION,
        "mishear": mishear,
        "temperature": temperature,
        "memory_words": memory_words,
    }
    _launch(ctx, "run", runs, meta, verbose=verbose)

@app.command()
def mix(
    ctx: typer.Context,
    scenario: Path = typer.Option(Path("scenarios/two_events.yaml"), help="Scenario file."),
    samples: int = typer.Option(10, min=1, help="Number of listeners."),
    temperature: float = typer.Option(0.7, min=0, help="Temperature for remembering."),
    seed: int = typer.Option(None, help="Random if omitted."),
    runs: Path = typer.Option(Path("runs/mix"), help="Where run logs are kept."),
) -> None:
    """Show listeners two events and see whether their memories muddle them."""
    stories = load_mix_scenario(scenario)
    seed = random.randrange(2**31) if seed is None else seed
    meta = {
        "scenario": stories.model_dump(),
        "model": Settings().llm_model,
        "seed": seed,
        "mix_version": prompts.MIX_VERSION,
        "temperature": temperature,
        "memory_words": prompts.MEMORY_WORDS,
        "samples": samples,
    }
    _launch(ctx, "mix", runs, meta)

@app.command()
def town(
    ctx: typer.Context,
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
    scores_meta = {}
    if interest:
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
    meta = {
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
    }
    _launch(ctx, "town", runs, meta)

@app.command()
def absorb(
    ctx: typer.Context,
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
    meta = {
        "scenario": people.model_dump(),
        "person": person,
        "model": Settings().llm_model,
        "seed": seed,
        "town_version": prompts.TOWN_VERSION,
        "temperature": temperature,
        "samples": samples,
        "news": news,
        "old": old,
        "memory_words": prompts.MEMORY_WORDS,
        "cut_words": CUT_WORDS,
    }
    _launch(ctx, "absorb", runs, meta)

@app.command()
def fade(
    ctx: typer.Context,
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
    meta = {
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
    }
    _launch(ctx, "fade", runs, meta)

@app.command()
def card(
    ctx: typer.Context,
    scenario: Path = typer.Option(Path("scenarios/town.yaml"), help="Scenario file."),
    chains: int = typer.Option(10, min=1, help="Number of chains."),
    length: int = typer.Option(8, min=2, help="People in each chain."),
    news: str = typer.Option(FADE_NEWS, help="Pattern showing the second rumor survived."),
    temperature: float = typer.Option(0.7, min=0, help="Temperature for retelling."),
    seed: int = typer.Option(None, help="Random if omitted."),
    runs: Path = typer.Option(Path("runs/card"), help="Where run logs are kept."),
) -> None:
    """Pass the second rumor on as a card of slots, changing one slot per person."""
    people = load_town_scenario(scenario)
    if len(people.rumors) < 2:
        raise typer.BadParameter("the scenario needs two rumors")
    if length > len(people.people):
        raise typer.BadParameter("--length is more than the number of people")
    seed = random.randrange(2**31) if seed is None else seed
    meta = {
        "scenario": people.model_dump(),
        "model": Settings().llm_model,
        "seed": seed,
        "card_version": prompts.CARD_VERSION,
        "temperature": temperature,
        "card_temperature": CARD_TEMPERATURE,
        "chains": chains,
        "length": length,
        "news": news,
        "memory_words": prompts.MEMORY_WORDS,
        "cut_words": CUT_WORDS,
    }
    _launch(ctx, "card", runs, meta)


init_app = typer.Typer(
    no_args_is_help=True,
    help="Create a run for `work` to do later. Takes the same options; calls no model.",
)
app.add_typer(init_app, name="init")
for command in (run, mix, town, absorb, fade, card):
    init_app.command()(command)


def _launch(ctx: typer.Context, kind: str, runs: Path, meta: dict, verbose: bool = False) -> None:
    """Create the run, then do it now unless the command was given under `init`."""
    created = RunLog.create(runs, {"kind": kind, **meta})
    if ctx.parent and ctx.parent.info_name == "init":
        typer.echo(created.path.name)  # only the ID, so that a script can keep it
        return
    try:
        outcome = worker.attempt(created, console, _load_embedder, verbose=verbose)
    except worker.Stopped:
        outcome = None
    if outcome != worker.DONE:
        console.print(f"Carry on with: work {created.path.name}")
        raise typer.Exit(1)


@app.command()
def work(
    ids: list[str] = typer.Argument(None, help="Runs to do; every unfinished one if omitted."),
    watch: bool = typer.Option(False, "--watch", help="Stay running and pick up new runs."),
    retry_failed: bool = typer.Option(False, "--retry-failed", help="Try failed runs again."),
    runs: Path = RUNS,
) -> None:
    """Start or carry on unfinished runs, one at a time."""
    if retry_failed:
        for found in RunLog.all(runs):
            if found.status()["state"] == "failed" and (not ids or found.path.name in ids):
                found.save_status(state="stopped", failures=0)
    unknown = set(ids or []) - {found.path.name for found in RunLog.all(runs)}
    if unknown:
        raise typer.BadParameter(f"no run called {', '.join(sorted(unknown))}")
    tried: set[str] = set()  # one go each, until there is nothing else to do
    other_model: set[str] = set()
    failed = False
    try:
        with worker.stop_signals():  # also while waiting
            while True:
                outcome = _work_once(runs, ids, tried, other_model)
                failed = failed or outcome == worker.FAILED
                if outcome is None:
                    if not watch:
                        break
                    time.sleep(30)
                    tried.clear()
                elif outcome == worker.UNAVAILABLE:
                    if not watch:
                        raise typer.Exit(1)
                    time.sleep(30)
    except worker.Stopped as stopped:
        console.print(f"Stopped by {stopped}.")
        raise typer.Exit(130)
    if failed:
        raise typer.Exit(1)


def _work_once(
    runs: Path, ids: list[str] | None, tried: set[str], other_model: set[str]
) -> str | None:
    """Do the oldest run that needs doing. None if there is none."""
    model = Settings().llm_model
    for found in RunLog.all(runs):
        name = found.path.name
        if (ids and name not in ids) or name in tried:
            continue
        if found.status()["state"] in ("done", "failed"):
            continue
        if found.meta()["model"] != model:
            if name not in other_model:
                console.print(f"Skipping {name}: it needs {found.meta()['model']}, not {model}.")
                other_model.add(name)
            continue
        outcome = worker.attempt(found, console, _load_embedder)
        if outcome != worker.UNAVAILABLE:
            tried.add(name)
        return outcome
    return None


@app.command()
def status(runs: Path = RUNS) -> None:
    """List runs and how far each has got."""
    for found in RunLog.all(runs):
        state, meta = found.status(), found.meta()
        error = f"  {state['error']}" if state.get("error") else ""
        console.print(
            escape(
                f"{found.path.name}  {meta['kind']:6} seed {meta['seed']:<10} "
                f"{state['state']:8} {state['calls']:4} calls{error}"
            ),
            soft_wrap=True,
        )


def _load_embedder() -> scoring.Embed:
    return _embedder(Settings())


def _embedder(settings: Settings) -> scoring.Embed:
    try:
        return scoring.local_embedder(settings.embed_model, settings.embed_cache)
    except (OSError, ValueError) as error:
        raise RuntimeError(f"Could not load the embedding model: {error}") from error


@app.command()
def stakes(
    scenario: Path = typer.Option(Path("scenarios/town.yaml"), help="Scenario file."),
) -> None:
    """Show how much each person has at stake in each rumor. Needs no model server."""
    people = load_town_scenario(scenario)
    try:
        measure = scoring.Stakes(_embedder(Settings()))
    except RuntimeError as error:
        console.print(f"[red]{escape(str(error))}[/]")
        raise typer.Exit(1)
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
