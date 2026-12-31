import random
import time
from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape

from . import prompts, report, worker
from .card import CARD_TEMPERATURE
from .config import Settings
from .experiments import unsupported
from .fade import NEWS as FADE_NEWS
from .scenario import load_scenario, load_town_scenario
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
def town(
    ctx: typer.Context,
    scenario: Path = typer.Option(Path("scenarios/town.yaml"), help="Scenario file."),
    temperature: float = typer.Option(0.7, min=0, help="Temperature for readings."),
    seed: int = typer.Option(None, help="Random if omitted."),
    runs: Path = typer.Option(Path("runs/town"), help="Where run logs are kept."),
) -> None:
    """See what the same news means to people who know different things."""
    people = load_town_scenario(scenario)
    seed = random.randrange(2**31) if seed is None else seed
    meta = {
        "scenario": people.model_dump(),
        "model": Settings().llm_model,
        "seed": seed,
        "town_version": prompts.TOWN_VERSION,
        "temperature": temperature,
        "memory_words": prompts.MEMORY_WORDS,
        "cut_words": CUT_WORDS,
    }
    _launch(ctx, "town", runs, meta)

@app.command()
def fade(
    ctx: typer.Context,
    scenario: Path = typer.Option(Path("scenarios/town.yaml"), help="Scenario file."),
    chains: int = typer.Option(10, min=1, help="Chains per condition."),
    length: int = typer.Option(8, min=2, help="People in each chain."),
    news: str = typer.Option(FADE_NEWS, help="Pattern showing the second rumor survived."),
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
    seed = random.randrange(2**31) if seed is None else seed
    meta = {
        "scenario": people.model_dump(),
        "model": Settings().llm_model,
        "seed": seed,
        "town_version": prompts.TOWN_VERSION,
        "temperature": temperature,
        "chains": chains,
        "length": length,
        "news": news,
        "memory_words": prompts.MEMORY_WORDS,
        "cut_words": CUT_WORDS,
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
for command in (run, town, fade, card):
    init_app.command()(command)


def _launch(ctx: typer.Context, kind: str, runs: Path, meta: dict, verbose: bool = False) -> None:
    """Create the run, then do it now unless the command was given under `init`."""
    created = RunLog.create(runs, {"kind": kind, **meta})
    if ctx.parent and ctx.parent.info_name == "init":
        typer.echo(created.path.name)  # only the ID, so that a script can keep it
        return
    try:
        outcome = worker.attempt(created, console, verbose=verbose)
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
    skipped: set[str] = set()
    failed = False
    try:
        with worker.stop_signals():  # also while waiting
            while True:
                outcome = _work_once(runs, ids, tried, skipped)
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
    runs: Path, ids: list[str] | None, tried: set[str], skipped: set[str]
) -> str | None:
    """Do the oldest run that needs doing. None if there is none."""
    model = Settings().llm_model
    for found in RunLog.all(runs):
        name = found.path.name
        if (ids and name not in ids) or name in tried:
            continue
        if found.status()["state"] in ("done", "failed"):
            continue
        meta = found.meta()
        why_not = unsupported(meta)
        if not why_not and meta["model"] != model:
            why_not = f"it needs {meta['model']}, not {model}"
        if why_not:
            if name not in skipped:
                console.print(f"Skipping {name}: {why_not}.")
                skipped.add(name)
            continue
        outcome = worker.attempt(found, console)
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
