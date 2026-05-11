"""Tests for `erabot scan`."""
import json
from pathlib import Path

from typer.testing import CliRunner

from erabot.main import app

runner = CliRunner()


def test_scan_emits_json_for_detected_llm_code(tmp_path: Path, monkeypatch):
    f = tmp_path / "example.py"
    f.write_text("print('placeholder')\n")
    monkeypatch.setattr(
        "erabot.commands.scan.scan_files",
        lambda files: [{
            "file_path": "example.py",
            "line": 3,
            "provider": "openai",
            "method_name": "create",
            "model": "gpt-4",
        }],
    )

    result = runner.invoke(app, ["scan", str(tmp_path), "--format", "json"])
    assert result.exit_code == 0, result.stdout
    payload = json.loads(result.stdout)
    assert any(f.get("model") == "gpt-4" for f in payload)


def test_scan_emits_sarif_for_detected_llm_code(tmp_path: Path, monkeypatch):
    f = tmp_path / "example.py"
    f.write_text("print('placeholder')\n")
    monkeypatch.setattr(
        "erabot.commands.scan.scan_files",
        lambda files: [{
            "file_path": "example.py",
            "line": 3,
            "provider": "openai",
            "method_name": "create",
            "model": "gpt-4",
            "file_content": "client.chat.completions.create(model='gpt-4')",
        }],
    )

    result = runner.invoke(app, ["scan", str(tmp_path), "--format", "sarif"])
    assert result.exit_code == 0, result.stdout

    payload = json.loads(result.stdout)
    run = payload["runs"][0]
    location = run["results"][0]["locations"][0]["physicalLocation"]

    assert payload["$schema"].endswith("sarif-schema-2.1.0.json")
    assert payload["version"] == "2.1.0"
    assert isinstance(payload["runs"], list)
    assert run["tool"]["driver"]["name"] == "erabot"
    assert run["tool"]["driver"]["rules"][0]["id"] == "erabot.openai.create"
    assert run["results"][0]["ruleId"].startswith("erabot.openai.")
    assert run["results"][0]["message"]["text"]
    assert location["artifactLocation"]["uri"] == "example.py"
    assert location["region"]["startLine"] == 3
    assert "file_content" not in json.dumps(payload)


def test_scan_emits_empty_sarif_for_empty_directory(tmp_path: Path):
    result = runner.invoke(app, ["scan", str(tmp_path), "--format", "sarif"])
    assert result.exit_code == 0, result.stdout

    payload = json.loads(result.stdout)
    run = payload["runs"][0]
    assert payload["version"] == "2.1.0"
    assert run["tool"]["driver"]["name"] == "erabot"
    assert run["tool"]["driver"]["rules"] == []
    assert run["results"] == []


def test_scan_table_format_default(tmp_path: Path, monkeypatch):
    f = tmp_path / "example.py"
    f.write_text("print('placeholder')\n")
    monkeypatch.setattr(
        "erabot.commands.scan.scan_files",
        lambda files: [{
            "file_path": "example.py",
            "line": 2,
            "provider": "anthropic",
            "method_name": "create",
            "model": "claude-3-opus-20240229",
        }],
    )

    result = runner.invoke(app, ["scan", str(tmp_path)])
    assert result.exit_code == 0
    assert "claude-3-opus" in result.stdout
    assert "anthropic" in result.stdout


def test_scan_empty_directory(tmp_path: Path):
    result = runner.invoke(app, ["scan", str(tmp_path)])
    assert result.exit_code == 0
    assert "No LLM SDK calls detected" in result.stdout


def test_scan_nonexistent_path_exits_1(tmp_path: Path):
    result = runner.invoke(app, ["scan", str(tmp_path / "does-not-exist")])
    assert result.exit_code != 0
