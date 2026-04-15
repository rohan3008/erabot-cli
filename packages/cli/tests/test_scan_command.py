"""Tests for `erabot scan`."""
import json
from pathlib import Path

from typer.testing import CliRunner

from erabot.main import app

runner = CliRunner()


def test_scan_emits_json_for_detected_llm_code(tmp_path: Path):
    f = tmp_path / "example.py"
    f.write_text(
        "from openai import OpenAI\n"
        "client = OpenAI()\n"
        "client.chat.completions.create(model='gpt-4', messages=[])\n"
    )
    result = runner.invoke(app, ["scan", str(tmp_path), "--format", "json"])
    assert result.exit_code == 0, result.stdout
    payload = json.loads(result.stdout)
    assert any(f.get("model") == "gpt-4" for f in payload)


def test_scan_table_format_default(tmp_path: Path):
    f = tmp_path / "example.py"
    f.write_text(
        "from anthropic import Anthropic\n"
        "Anthropic().messages.create(model='claude-3-opus-20240229', messages=[])\n"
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
