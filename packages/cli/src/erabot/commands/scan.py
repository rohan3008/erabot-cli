"""`erabot scan` — local scan, no network."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from erabot_scanner import scan_files

console = Console()


def _read_files(path: Path) -> list[dict]:
    """Load .py/.ts/.tsx/.js/.jsx files into the scanner's input contract."""
    if not path.exists():
        console.print(f"[red]Path not found:[/red] {path}")
        raise typer.Exit(1)

    files: list[dict] = []
    if path.is_file():
        files.append({"path": str(path), "content": path.read_text()})
        return files

    for f in path.rglob("*"):
        if f.is_file() and f.suffix in {".py", ".ts", ".tsx", ".js", ".jsx"}:
            try:
                files.append({"path": str(f.relative_to(path)), "content": f.read_text()})
            except (OSError, UnicodeDecodeError):
                # Skip unreadable / binary files silently.
                continue
    return files


def scan(
    path: Path = typer.Argument(..., help="File or directory to scan"),
    format: str = typer.Option("table", "--format", "-f", help="Output format: table | json"),
):
    """Scan for LLM SDK call sites. Pure static analysis — no network."""
    files = _read_files(path)
    findings = scan_files(files)

    if format == "json":
        typer.echo(json.dumps(findings, indent=2, default=str))
        return

    if not findings:
        console.print("[yellow]No LLM SDK calls detected.[/yellow]")
        return

    table = Table(title=f"Detected {len(findings)} LLM call site(s)")
    table.add_column("File", overflow="fold")
    table.add_column("Line", justify="right")
    table.add_column("Provider")
    table.add_column("Model")
    for f in findings:
        table.add_row(
            str(f.get("file_path", "")),
            str(f.get("line", "")),
            str(f.get("provider", "-")),
            str(f.get("model", "-") or "-"),
        )
    console.print(table)
