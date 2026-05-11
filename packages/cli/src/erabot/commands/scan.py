"""`erabot scan` — local scan, no network."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from erabot_scanner import scan_files

console = Console()


def _sarif_rule_id(finding: dict) -> str:
    """Build a stable SARIF rule id for a detected SDK call site."""
    provider = finding.get("provider") or "unknown"
    method = finding.get("method_name") or "call"
    return f"erabot.{provider}.{method}"


def _findings_to_sarif(findings: list[dict]) -> dict:
    rules: dict[str, dict] = {}
    results: list[dict] = []

    for finding in findings:
        rule_id = _sarif_rule_id(finding)
        provider = finding.get("provider") or "unknown"
        method = finding.get("method_name") or "call"
        model = finding.get("model") or "unknown model"

        if rule_id not in rules:
            rules[rule_id] = {
                "id": rule_id,
                "name": f"{provider} {method}",
                "shortDescription": {
                    "text": "LLM SDK call site detected",
                },
                "fullDescription": {
                    "text": "erabot detected an LLM SDK call site during static analysis.",
                },
                "defaultConfiguration": {
                    "level": "note",
                },
            }

        results.append({
            "ruleId": rule_id,
            "level": "note",
            "message": {
                "text": f"LLM SDK call detected for {provider} using {model}.",
            },
            "locations": [{
                "physicalLocation": {
                    "artifactLocation": {
                        "uri": str(finding.get("file_path", "")),
                    },
                    "region": {
                        "startLine": int(finding.get("line") or 1),
                    },
                },
            }],
            "properties": {
                "provider": provider,
                "method": method,
                "model": model,
            },
        })

    return {
        "$schema": "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/master/Schemata/sarif-schema-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {
                "driver": {
                    "name": "erabot",
                    "informationUri": "https://github.com/rohan3008/erabot-cli",
                    "rules": list(rules.values()),
                },
            },
            "results": results,
        }],
    }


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
    format: str = typer.Option("table", "--format", "-f", help="Output format: table | json | sarif"),
):
    """Scan for LLM SDK call sites. Pure static analysis — no network."""
    format = format.lower()
    if format not in {"table", "json", "sarif"}:
        raise typer.BadParameter("format must be one of: table, json, sarif")

    files = _read_files(path)
    findings = scan_files(files)

    if format == "json":
        typer.echo(json.dumps(findings, indent=2, default=str))
        return

    if format == "sarif":
        typer.echo(json.dumps(_findings_to_sarif(findings), indent=2))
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
