import random
from pathlib import Path

import typer
from openai import OpenAIError
from rich.console import Console
from rich.markup import escape

from . import prompts, report
from .config import Settings
from .llm import OpenAICompatibleLLM
from .mix import mix as mix_stories
from .scenario import load_mix_scenario, load_scenario
from .simulation import simulate
from .store import RunLog
from .topology import chain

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
