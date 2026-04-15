"""`erabot audit` — scan locally + upload to api.erabot.ai for full audit."""

from __future__ import annotations

from pathlib import Path

import httpx
import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from ..client import ErabotAPIClient, ErabotAPIError
from ..config import Config

console = Console()


def _concat_files(path: Path) -> str:
    """Concatenate all source files into a single paste with file headers.

    MVP approach — the /api/scans/submit endpoint accepts paste source.
    A v0.2 improvement uploads as zip to preserve file structure.
    """
    if path.is_file():
        return path.read_text()

    parts: list[str] = []
    for f in sorted(path.rglob("*")):
        if f.is_file() and f.suffix in {".py", ".ts", ".tsx", ".js", ".jsx"}:
            try:
                parts.append(f"# --- {f.relative_to(path)} ---\n{f.read_text()}")
            except (OSError, UnicodeDecodeError):
                continue
    return "\n\n".join(parts)


def audit(
    path: Path = typer.Argument(..., help="File or directory to audit"),
    output: Path = typer.Option(
        Path("agent-instructions.md"),
        "--output",
        "-o",
        help="Where to save the agent-instructions.md output",
    ),
):
    """Upload code to api.erabot.ai, run the full audit, download agent-instructions.md."""
    cfg = Config.from_env()
    if not cfg.api_key:
        console.print(
            "[red]ERABOT_API_KEY is not set.[/red]\n"
            "Sign up at https://erabot.ai to get a free key, then export it:\n"
            "  export ERABOT_API_KEY=erabot_..."
        )
        raise typer.Exit(1)

    if not path.exists():
        console.print(f"[red]Path not found:[/red] {path}")
        raise typer.Exit(1)

    code = _concat_files(path)
    if not code.strip():
        console.print(f"[yellow]No supported source files found at[/yellow] {path}")
        raise typer.Exit(1)

    client = ErabotAPIClient(
        api_url=cfg.api_url,
        api_key=cfg.api_key,
        httpx_client=httpx.Client(timeout=60.0),
    )

    with Progress(SpinnerColumn(), TextColumn("{task.description}"), console=console) as progress:
        task = progress.add_task(description="Uploading to erabot.ai…", total=None)
        try:
            job = client.submit_paste_scan(code=code)
            job_id = job.get("job_id")
            progress.update(task, description=f"Scanning (job {job_id})…")
            result = client.poll_scan(job_id)
            if result.get("status") != "complete":
                console.print(f"[red]Scan failed:[/red] {result.get('error_message', 'unknown error')}")
                raise typer.Exit(2)
            progress.update(task, description="Downloading agent-instructions.md…")
            md = client.download_agent_instructions(job_id)
        except ErabotAPIError as e:
            console.print(f"[red]API error:[/red] {e}")
            raise typer.Exit(3)
        finally:
            client.close()

    output.write_text(md)
    console.print(f"[green]✓[/green] Wrote {len(md):,} bytes to [bold]{output}[/bold]")
    console.print(f"Apply with: [cyan]erabot apply {output}[/cyan]")
