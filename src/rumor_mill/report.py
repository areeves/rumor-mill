from rich.console import Console
from rich.markup import escape
from rich.panel import Panel

from .models import Version


def show_version(console: Console, v: Version, *, verbose: bool = False) -> None:
    if v.parent_id is None:
        console.print(Panel(escape(v.text), title=f"What {v.holder} saw"))
        return
    console.print(f"\n[bold]{v.id}. {escape(v.holder)}[/] [dim]overlap {v.similarity:.0%}[/]")
    if verbose:
        console.print(f"[dim]told:  {escape(v.told or '')}\nheard: {escape(v.heard or '')}[/]")
    if verbose and v.recalled and v.recalled != v.text:
        console.print(f"[dim]recalled: {escape(v.recalled)}[/]")
        if v.summary and v.summary != v.text:
            console.print(f"[dim]summary:  {escape(v.summary)}[/]")
    console.print(escape(v.text))


def show_summary(console: Console, versions: list[Version]) -> None:
    first, last = versions[0], versions[-1]
    console.print(Panel(escape(first.text), title="What happened"))
    console.print(Panel(escape(last.text), title=f"What {last.holder} believes"))
