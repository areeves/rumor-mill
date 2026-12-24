from rich.console import Console
from rich.markup import escape
from rich.panel import Panel

from .models import Version


def show_version(console: Console, v: Version, *, verbose: bool = False) -> None:
    if v.parent_id is None:
        console.print(Panel(escape(v.text), title=f"What {v.holder} saw"))
        return
    # Runs recorded before entity tracking only have word overlap.
    if v.kept is None:
        measure = f"overlap {v.similarity:.0%}"
    else:
        measure = f"kept: {', '.join(v.kept) or 'nothing'}"
        if v.new:
            measure += f" | new: {', '.join(v.new)}"
    console.print(f"\n[bold]{v.id}. {escape(v.holder)}[/] [dim]{escape(measure)}[/]")
    if verbose:
        console.print(f"[dim]told:  {escape(v.told or '')}\nheard: {escape(v.heard or '')}[/]")
    if verbose and v.recalled and v.recalled != v.text:
        console.print(f"[dim]before cut: {escape(v.recalled)}[/]")
    console.print(escape(v.text))


def show_summary(console: Console, versions: list[Version]) -> None:
    first, last = versions[0], versions[-1]
    console.print(Panel(escape(first.text), title="What happened"))
    console.print(Panel(escape(last.text), title=f"What {last.holder} believes"))
    if first.kept:
        console.print("[bold]Last hop to mention each original:[/]")
        for label in first.kept:
            hop = max(v.id for v in versions if label in (v.kept or []))
            console.print(f"  {escape(label)}: {hop} of {last.id}")
