"""`erabot apply` — wraps `claude-code apply agent-instructions.md`."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import typer
from rich.console import Console

console = Console()


def apply(
    instructions: Path = typer.Argument(
        Path("agent-instructions.md"),
        help="Path to agent-instructions.md (default: ./agent-instructions.md)",
    ),
):
    """Apply the erabot audit via Claude Code."""
    if not instructions.exists():
        console.print(f"[red]File not found:[/red] {instructions}")
        console.print("Run [cyan]erabot audit <path>[/cyan] first.")
        raise typer.Exit(1)

    claude_code = shutil.which("claude-code")
    if claude_code is None:
        console.print(
            "[red]claude-code CLI not found in PATH.[/red]\n"
            "Install instructions: https://docs.claude.com/claude-code\n"
            f"Or apply [bold]{instructions}[/bold] manually."
        )
        raise typer.Exit(1)

    console.print(f"Applying [bold]{instructions}[/bold] via claude-code…")
    result = subprocess.run([claude_code, "apply", str(instructions)], check=False)
    raise typer.Exit(result.returncode)
