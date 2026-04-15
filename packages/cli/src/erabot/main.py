"""erabot — Open-source LLM cost scanner."""

import typer
from rich.console import Console

from . import __version__
from .commands import scan, audit, apply

console = Console()
app = typer.Typer(
    name="erabot",
    help="Find LLM cost waste in any codebase. https://erabot.ai",
    no_args_is_help=True,
    rich_markup_mode="rich",
)

app.command(name="scan", help="Scan a local file or directory for LLM SDK calls.")(scan.scan)
app.command(name="audit", help="Scan + upload to api.erabot.ai for full audit.")(audit.audit)
app.command(name="apply", help="Apply agent-instructions.md via Claude Code.")(apply.apply)


@app.command(name="version", help="Show version.")
def version():
    console.print(f"erabot [bold]{__version__}[/bold]")


if __name__ == "__main__":
    app()
